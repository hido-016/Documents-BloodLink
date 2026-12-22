"""Section A: donor, hospital and blood-inventory records."""

from common import (
    CONTACT_ERROR, DATE_ERROR, GROUP_ERROR, BLOOD_GROUPS,
    ask_existing, ask_new_id, ask_value, change_unit_status, clean_reservations,
    expire_old_units, parse_age, parse_blood_group, parse_contact, parse_date,
    parse_text, print_table, save_all, show_menu, today_iso, unit_is_usable, update_value,
)

DONOR_HEADERS = ["Donor ID", "Name", "Age", "Contact", "Blood group", "Last donation"]
HOSPITAL_HEADERS = ["Hospital ID", "Name", "Contact person", "Contact", "Address"]
UNIT_HEADERS = ["Unit ID", "Blood group", "Collected", "Expires", "Storage location", "Status"]


# ---------- Row builders (also used by sections B, C and D) ----------

def donor_rows(donors):
    return [
        (k, d["name"], d["age"], d["contact"], d["blood_group"], d["last_donation_date"] or "-")
        for k, d in sorted(donors.items())
    ]


def hospital_rows(hospitals):
    return [
        (k, h["name"], h["contact_person"], h["contact"], h["address"])
        for k, h in sorted(hospitals.items())
    ]


def unit_rows(units):
    ordered = sorted(units.items(), key=lambda item: item[1]["expiry_date"])
    return [
        (k, u["blood_group"], u["collection_date"], u["expiry_date"], u["location"], u["status"])
        for k, u in ordered
    ]


# ---------- Donors ----------

def register_donor(state):
    print("\n-- Register donor --")
    donor_id = ask_new_id("Donor ID: ", state["donors"], "donor")
    donor = {}
    donor["name"] = ask_value("Name: ", parse_text, "Enter a name.")
    donor["age"] = ask_value("Age (1-120): ", parse_age, "Enter a whole number from 1 to 120.")
    donor["contact"] = ask_value("Contact number: ", parse_contact, CONTACT_ERROR)
    donor["blood_group"] = ask_value("Blood group (e.g. O+): ", parse_blood_group, GROUP_ERROR)
    donor["last_donation_date"] = ask_value(
        "Last donation date (YYYY-MM-DD, blank if none): ", parse_date, DATE_ERROR, required=False)
    state["donors"][donor_id] = donor
    save_all(state)
    print("  Donor registered.")


def display_donors(state):
    print("\n-- All donors --")
    print_table(DONOR_HEADERS, donor_rows(state["donors"]))


def search_donors(state):
    print("\n-- Search donors --")
    term = input("Search by ID, name or blood group: ").strip().lower()
    if not term:
        print("  Enter something to search for.")
        return
    matches = {
        k: d for k, d in state["donors"].items()
        if term in k.lower() or term in d["name"].lower() or term == d["blood_group"].lower()
    }
    print_table(DONOR_HEADERS, donor_rows(matches))


def update_donor(state):
    print("\n-- Update donor --")
    donor_id = ask_existing("Donor ID to update: ", state["donors"], "donor")
    donor = state["donors"][donor_id]
    print("  Press Enter to keep the current value.")
    update_value(donor, "name", "Name", parse_text)
    update_value(donor, "age", "Age", parse_age)
    update_value(donor, "contact", "Contact number", parse_contact)
    update_value(donor, "blood_group", "Blood group", parse_blood_group)
    update_value(donor, "last_donation_date", "Last donation date", parse_date)
    save_all(state)
    print("  Donor updated.")


def donors_menu(state):
    while True:
        choice = show_menu("Donors", ["Register donor", "Display all donors",
                                      "Search donors", "Update donor"], "Back")
        if choice == 0:
            return
        if choice == 1:
            register_donor(state)
        elif choice == 2:
            display_donors(state)
        elif choice == 3:
            search_donors(state)
        elif choice == 4:
            update_donor(state)


# ---------- Hospitals ----------

def add_hospital(state):
    print("\n-- Add hospital --")
    hospital_id = ask_new_id("Hospital ID: ", state["hospitals"], "hospital")
    hospital = {}
    hospital["name"] = ask_value("Hospital name: ", parse_text, "Enter a name.")
    hospital["contact_person"] = ask_value("Contact person: ", parse_text, "Enter a name.")
    hospital["contact"] = ask_value("Contact number: ", parse_contact, CONTACT_ERROR)
    hospital["address"] = ask_value("Address: ", parse_text, "Enter an address.")
    state["hospitals"][hospital_id] = hospital
    save_all(state)
    print("  Hospital added.")


def display_hospitals(state):
    print("\n-- All hospitals --")
    print_table(HOSPITAL_HEADERS, hospital_rows(state["hospitals"]))


def search_hospitals(state):
    print("\n-- Search hospitals --")
    term = input("Search by ID, name or contact person: ").strip().lower()
    if not term:
        print("  Enter something to search for.")
        return
    matches = {
        k: h for k, h in state["hospitals"].items()
        if term in k.lower() or term in h["name"].lower() or term in h["contact_person"].lower()
    }
    print_table(HOSPITAL_HEADERS, hospital_rows(matches))


def update_hospital(state):
    print("\n-- Update hospital --")
    hospital_id = ask_existing("Hospital ID to update: ", state["hospitals"], "hospital")
    hospital = state["hospitals"][hospital_id]
    print("  Press Enter to keep the current value.")
    update_value(hospital, "name", "Hospital name", parse_text)
    update_value(hospital, "contact_person", "Contact person", parse_text)
    update_value(hospital, "contact", "Contact number", parse_contact)
    update_value(hospital, "address", "Address", parse_text)
    save_all(state)
    print("  Hospital updated.")


def hospitals_menu(state):
    while True:
        choice = show_menu("Hospitals", ["Add hospital", "Display all hospitals",
                                         "Search hospitals", "Update hospital"], "Back")
        if choice == 0:
            return
        if choice == 1:
            add_hospital(state)
        elif choice == 2:
            display_hospitals(state)
        elif choice == 3:
            search_hospitals(state)
        elif choice == 4:
            update_hospital(state)


# ---------- Blood inventory ----------

def add_unit(state):
    print("\n-- Add blood unit --")
    unit_id = ask_new_id("Unit ID: ", state["units"], "unit")
    unit = {}
    unit["blood_group"] = ask_value("Blood group (e.g. O+): ", parse_blood_group, GROUP_ERROR)
    unit["collection_date"] = ask_value("Collection date (YYYY-MM-DD): ", parse_date, DATE_ERROR)
    unit["expiry_date"] = ask_value("Expiry date (YYYY-MM-DD): ", parse_date, DATE_ERROR)
    if unit["expiry_date"] < unit["collection_date"]:
        print("  Expiry date cannot be before the collection date.")
        return
    unit["location"] = ask_value("Storage location: ", parse_text, "Enter a location.")
    # A unit entered with an expiry date already in the past is recorded as Expired.
    unit["status"] = "Expired" if unit["expiry_date"] < today_iso() else "Available"
    unit["donation_id"] = ""
    state["units"][unit_id] = unit
    save_all(state)
    print(f"  Unit added with status: {unit['status']}.")


def display_units(state):
    print("\n-- All blood units (sorted by expiry date) --")
    print_table(UNIT_HEADERS, unit_rows(state["units"]))


def search_available_units(state):
    expire_old_units(state, announce=False)
    print("\n-- Search available units (press Enter to skip a filter) --")
    group = ask_value("Blood group: ", parse_blood_group, GROUP_ERROR, required=False)
    expiry = ask_value("Expiring on or before (YYYY-MM-DD): ", parse_date, DATE_ERROR, required=False)
    location = input("Storage location contains: ").strip().lower()
    matches = {
        k: u for k, u in state["units"].items()
        if unit_is_usable(u)
        and (not group or u["blood_group"] == group)
        and (not expiry or u["expiry_date"] <= expiry)
        and (not location or location in u["location"].lower())
    }
    print_table(UNIT_HEADERS, unit_rows(matches))


def update_unit(state):
    print("\n-- Update blood unit --")
    unit_id = ask_existing("Unit ID to update: ", state["units"], "unit")
    unit = state["units"][unit_id]
    print(f"  Current status: {unit['status']}.")
    print("  Reserved and Issued are set through the reservation and issue options.")
    print("  Press Enter to keep the current value.")
    update_value(unit, "location", "Storage location", parse_text)
    old_expiry = unit["expiry_date"]
    update_value(unit, "expiry_date", "Expiry date", parse_date)
    if unit["expiry_date"] < unit["collection_date"]:
        print("  Expiry cannot be before the collection date. Expiry date reverted.")
        unit["expiry_date"] = old_expiry
    if input("  Discard this unit as Expired? (y/N): ").strip().lower() == "y":
        ok, message = change_unit_status(unit, "Expired")
        if ok:
            clean_reservations(state)
            print("  Unit marked as Expired.")
        else:
            print(f"  {message}")
    save_all(state)
    print("  Unit updated.")


def inventory_menu(state):
    while True:
        choice = show_menu("Blood inventory", [
            "Add blood unit",
            "Display all units",
            "Search available units",
            "Update unit (location, expiry, discard)",
            "Mark expired units",
        ], "Back")
        if choice == 0:
            return
        if choice == 1:
            add_unit(state)
        elif choice == 2:
            display_units(state)
        elif choice == 3:
            search_available_units(state)
        elif choice == 4:
            update_unit(state)
        elif choice == 5:
            expire_old_units(state)
