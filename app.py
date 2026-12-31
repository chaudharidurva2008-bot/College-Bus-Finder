"""College Campus Bus Tracking System.  Run with:  streamlit run app.py"""
import hmac
import json
import os
from datetime import datetime

import streamlit as st

# ---------- Settings you can change ----------
DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "buses.json")
# Configure these outside source control (environment variables or deployment secrets).
ADMIN_USER = os.getenv("ADMIN_USER") or st.secrets.get("ADMIN_USER")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD") or st.secrets.get("ADMIN_PASSWORD")
MAP_LINK = "https://maps.app.goo.gl/ArNfxRezqrSfz8Bn8"
COLLEGE = "Matoshri College of Engineering & Research Centre, Nashik"
# Right-click your college in Google Maps to copy these two numbers.
CAMPUS_LAT = None
CAMPUS_LON = None

# Each spot: a letter for the map, its landmark, and an illustrative position
SPOTS = {
    "Main Gate": {"letter": "G", "landmark": "College Main Gate", "move": (-0.0008, 0.0)},
    "Near Library": {"letter": "L", "landmark": "College Library", "move": (0.0, -0.0006)},
    "Parking Behind Building": {"letter": "P", "landmark": "Back of College Building", "move": (0.0008, 0.0004)},
    "Near Workshop": {"letter": "W", "landmark": "College Workshop", "move": (0.0006, -0.0007)},
    "Open Ground": {"letter": "R", "landmark": "Campus Open Ground", "move": (-0.0001, 0.0007)},
}
STATUSES = ["Location updated", "Arriving soon", "Not updated", "Out of service"]


# ---------- Saving and loading ----------
def save_buses(buses):
    with open(DATA_FILE, "w") as file:
        json.dump(buses, file, indent=4)


def current_time():
    return datetime.now().strftime("%d %b %Y, %I:%M %p")


def make_bus(number, name, spot, status):
    """Create one bus as a dictionary."""
    return {"number": number, "name": name, "spot": spot,
            "status": status, "updated": current_time()}


def load_buses():
    # First run: create the file with sample buses
    if not os.path.exists(DATA_FILE):
        samples = [("1", "Tapi", "Main Gate"), ("2", "Kashi", "Near Library"),
                   ("3", "Kaveri", "Near Workshop"), ("4", "Krishna", "Parking Behind Building"),
                   ("5", "Godavari", "Open Ground"), ("6", "Banganga", "Main Gate")]
        buses = []
        for number, name, spot in samples:
            buses.append(make_bus(number, name, spot, "Location updated"))
        save_buses(buses)
    try:
        with open(DATA_FILE) as file:
            return json.load(file)
    except (OSError, ValueError):
        st.error("buses.json is damaged. Delete it and refresh to restore sample data.")
        st.stop()


# ---------- Searching ----------
def clean(text):
    """'Ban Ganga' and 'banganga' become the same."""
    return text.lower().replace(" ", "")


def search_buses(buses, number, name):
    results = []
    for bus in buses:
        number_ok = number.strip() == "" or bus["number"] == number.strip()
        name_ok = clean(name) == "" or clean(bus["name"]) == clean(name)
        if number_ok and name_ok:
            results.append(bus)
    return results


def clear_search():
    st.session_state["number"] = ""
    st.session_state["name"] = ""


# ---------- Displaying ----------
def show_bus(bus):
    with st.container(border=True):
        st.subheader(f"🚌 Bus {bus['number']}: {bus['name']}")
        st.write(f"**Current location:** {bus['spot']}")
        st.write(f"**Nearest landmark:** {SPOTS[bus['spot']]['landmark']}")
        st.write(f"**Last updated:** {bus['updated']}")
        if bus["status"] in ["Location updated", "Arriving soon"]:
            st.success(bus["status"])
        else:
            st.warning(bus["status"])


def show_map(buses, selected=None):
    """Draw a simple campus map. 'selected' is the spot to highlight."""
    marks = {}
    for spot in SPOTS:
        numbers = []
        for bus in buses:
            if bus["spot"] == spot:
                numbers.append(bus["number"])
        arrow = ">>" if spot == selected else "  "
        marks[SPOTS[spot]["letter"]] = f"{arrow}[{SPOTS[spot]['letter']}] {','.join(numbers) or '-'}"

    st.code(f"""
 {marks['W']:<16}{marks['P']}
    Workshop        Parking
        +------------------+
        | COLLEGE BUILDING |
        +------------------+
 {marks['L']:<16}{marks['R']}
    Library         Open Ground

         {marks['G']}
           MAIN GATE
""", language=None)
    st.caption("Numbers are bus numbers. >> marks your bus. Positions are illustrative.")

    if CAMPUS_LAT is not None and CAMPUS_LON is not None:
        spots = [selected] if selected else list(SPOTS)
        points = []
        for spot in spots:
            north, east = SPOTS[spot]["move"]
            points.append({"lat": CAMPUS_LAT + north, "lon": CAMPUS_LON + east})
        st.map(points, zoom=16, size=12, color="#0B3D91")
    st.link_button("📍 Open college in Google Maps", MAP_LINK, width="stretch")


# ---------- Pages ----------
def home_page(buses):
    st.header("Welcome to College Bus Tracking System")
    st.write("Find your bus. Know your location. Travel without confusion.")

    mode = st.radio("Tracking mode", ["Demo", "Live"], horizontal=True)
    if mode == "Live":
        st.warning("Live tracking is not connected. It needs a GPS device on each bus "
                   "that sends its location to this app. Choose Demo to see buses.")
        return
    st.info("Demo mode: locations are sample or admin-entered, not real GPS.")

    number = st.text_input("Search by bus number", key="number", placeholder="Example: 3")
    name = st.text_input("Search by bus name", key="name", placeholder="Example: Kaveri")
    st.button("🔍 Search", type="primary", width="stretch")
    st.button("Clear search", on_click=clear_search, width="stretch")

    if number.strip() or name.strip():
        results = search_buses(buses, number, name)
        if not results:
            st.error("Sorry! No bus found. Please check the bus number or bus name.")
        for bus in results:
            show_bus(bus)
            show_map(buses, bus["spot"])


def all_buses_page(buses):
    st.header("All buses")
    st.button("🔄 Refresh", width="stretch")
    if not buses:
        st.info("No buses registered yet.")
    for bus in buses:
        show_bus(bus)


def map_page(buses):
    st.header("Campus map")
    st.write(COLLEGE)
    spot = st.selectbox("Choose a parking spot", list(SPOTS))
    show_map(buses, spot)
    found = False
    for bus in buses:
        if bus["spot"] == spot:
            st.write(f"🚌 Bus {bus['number']}: {bus['name']}")
            found = True
    if not found:
        st.write("No bus is parked here.")


# ---------- Admin ----------
def admin_login():
    if not ADMIN_USER or not ADMIN_PASSWORD:
        st.error(
            "Admin login is not configured. Set ADMIN_USER and ADMIN_PASSWORD "
            "as environment variables or in .streamlit/secrets.toml."
        )
        return

    with st.form("login"):
        user = st.text_input("Username")
        password = st.text_input("Password", type="password")
        if st.form_submit_button("Log in", width="stretch"):
            user_ok = hmac.compare_digest(user, ADMIN_USER)
            password_ok = hmac.compare_digest(password, ADMIN_PASSWORD)
            if user_ok and password_ok:
                st.session_state["logged_in"] = True
                st.rerun()
            else:
                st.error("Wrong username or password.")


def bus_form(buses, old_bus=None):
    """One form for both adding (old_bus is None) and editing."""
    key = old_bus["number"] if old_bus else "new"
    with st.form(f"form_{key}"):
        number = st.text_input("Bus number", old_bus["number"] if old_bus else "", key=f"number_{key}").strip()
        name = st.text_input("Bus name", old_bus["name"] if old_bus else "", key=f"name_{key}").strip()
        spot = st.selectbox("Location / landmark", list(SPOTS),
                            list(SPOTS).index(old_bus["spot"]) if old_bus else 0, key=f"spot_{key}")
        status = st.selectbox("Status", STATUSES,
                              STATUSES.index(old_bus["status"]) if old_bus else 0, key=f"status_{key}")
        if not st.form_submit_button("Save bus", type="primary", width="stretch"):
            return

    if not number.isdecimal() or name == "":
        st.error("Enter a number using digits only, and a bus name.")
        return
    for bus in buses:
        if bus is not old_bus and (bus["number"] == number or clean(bus["name"]) == clean(name)):
            st.error("Another bus already uses this number or name.")
            return

    new_bus = make_bus(number, name, spot, status)
    if old_bus:
        buses[buses.index(old_bus)] = new_bus
    else:
        buses.append(new_bus)
    save_buses(buses)
    st.session_state["message"] = f"Bus {number} saved."
    st.rerun()


def delete_bus(buses, bus):
    sure = st.checkbox(f"Yes, delete bus {bus['number']}", key=f"sure_{bus['number']}")
    if st.button("🗑️ Delete bus", disabled=not sure, width="stretch"):
        buses.remove(bus)
        save_buses(buses)
        st.session_state["message"] = "Bus deleted."
        st.rerun()


def admin_page(buses):
    st.header("Admin dashboard")
    if not st.session_state.get("logged_in"):
        admin_login()
        return
    if st.button("Log out"):
        st.session_state["logged_in"] = False
        st.rerun()
    if "message" in st.session_state:
        st.success(st.session_state.pop("message"))

    view, add, edit = st.tabs(["View", "Add", "Edit / Delete"])
    with view:
        st.dataframe(buses, hide_index=True)
    with add:
        bus_form(buses)
    with edit:
        if not buses:
            st.info("No buses to edit.")
            return
        labels = []
        for bus in buses:
            labels.append(f"{bus['number']} - {bus['name']}")
        choice = st.selectbox("Select a bus", labels)
        selected = buses[labels.index(choice)]
        bus_form(buses, selected)
        delete_bus(buses, selected)


def main():
    st.set_page_config(page_title="College Bus Tracker", page_icon="🚌")
    st.title("🚌 College Bus Tracking System")
    page = st.radio("Menu", ["Home", "All buses", "Map", "Admin"], horizontal=True)
    st.divider()
    buses = load_buses()
    if page == "Home":
        home_page(buses)
    elif page == "All buses":
        all_buses_page(buses)
    elif page == "Map":
        map_page(buses)
    else:
        admin_page(buses)


main()
