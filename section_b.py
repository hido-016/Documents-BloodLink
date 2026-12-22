"""Section B: appointments, donations, hospital requests, reservations and issues."""

from common import (
    APPOINTMENT_TRANSITIONS, DATE_ERROR, GROUP_ERROR, PRIORITIES,
    ask_existing, ask_new_id, ask_value, available_units, change_unit_status,
    expire_old_units, make_int_parser, next_unit_id, parse_blood_group, parse_choice,
    parse_date, parse_text, parse_time, print_table, request_pending, request_status,
    save_all, show_menu, today_iso, unit_is_usable,
)

APPOINTMENT_HEADERS = ["Appointment ID", "Donor ID", "Date", "Time", "Status"]
DONATION_HEADERS = ["Donation ID", "Donor ID", "Collected", "Blood group", "Units", "Unit IDs"]
REQUEST_HEADERS = ["Request ID", "Hospital", "Blood group", "Requested", "Issued",
                   "Pending", "Priority", "Requested on", "Status"]
ISSUE_HEADERS = ["Issue ID", "Request ID", "Unit IDs", "Issue date", "Staff ID"]
STOCK_HEADERS = ["Unit ID", "Blood group", "Expires", "Storage location"]


def appointment_rows(appointments):
    ordered = sorted(appointments.items(), key=lambda item: (item[1]["date"], item[1]["time"]))
    return [(k, a["donor_id"], a["date"], a["time"], a["status"]) for k, a in ordered]


def donation_rows(donations):
    return [
        (k, d["donor_id"], d["collection_date"], d["blood_group"],
         d["units_collected"], ", ".join(d["unit_ids"]))
        for k, d in sorted(donations.items())
    ]


def request_rows(state, requests):
    rows = []
    for k, r in sorted(requests.items()):
        hospital = state["hospitals"].get(r["hospital_id"], {}).get("name", "(unknown)")
        rows.append((k, hospital, r["blood_group"], r["units_requested"], r["issued_units"],
                     request_pending(r), r["priority"], r["request_date"], request_status(r)))
    return rows


def issue_rows(issues):
    return [
        (k, i["request_id"], ", ".join(i["unit_ids"]), i["issue_date"], i["staff_id"])
        for k, i in sorted(issues.items())
    ]


def ask_unit_ids(prompt, limit):
    raw = input(prompt).strip()
    ids = [part.strip().upper() for part in raw.split(",") if part.strip()]
    if not ids or len(set(ids)) != len(ids) or len(ids) > limit:
        print(f"  Enter 1 to {limit} different Unit IDs, separated by commas.")
        return None
    return ids


# ---------- Appointments ----------

def schedule_appointment(state):
    print("\n-- Schedule donation appointment --")
    appt_id = ask_new_id("Appointment ID: ", state["appointments"], "appointment")
    donor_id = ask_existing("Donor ID: ", state["donors"], "donor")
    appt_date = ask_value("Date (YYYY-MM-DD): ", parse_date, DATE_ERROR)
    if appt_date < today_iso():
        print("  Appointment date cannot be in the past.")
        return
    appt_time = ask_value("Time (HH:MM, 24-hour): ", parse_time, "Use the format HH:MM.")
    state["appointments"][appt_id] = {
        "donor_id": donor_id, "date": appt_date, "time": appt_time, "status": "Scheduled",
    }
    save_all(state)
    print("  Appointment scheduled.")


def update_appointment_status(state):
    print("\n-- Update appointment status --")
    appt_id = ask_existing("Appointment ID: ", state["appointments"], "appointment")
    appt = state["appointments"][appt_id]
    print(f"  Current status: {appt['status']}")
    new_status = ask_value("New status (Completed / Cancelled): ",
                           parse_choice(["Completed", "Cancelled"]),
                           "Enter Completed or Cancelled.")
    if new_status not in APPOINTMENT_TRANSITIONS[appt["status"]]:
        print(f"  Cannot change status from {appt['status']} to {new_status}.")
        return
    appt["status"] = new_status
    save_all(state)
    print("  Appointment updated.")


def display_appointments(state):
    print("\n-- All appointments --")
    print_table(APPOINTMENT_HEADERS, appointment_rows(state["appointments"]))


# ---------- Donations and inventory creation ----------

def record_donation(state):
    print("\n-- Record donation --")
    donation_id = ask_new_id("Donation ID: ", state["donations"], "donation")
    donor_id = ask_existing("Donor ID: ", state["donors"], "donor")
    donor = state["donors"][donor_id]

    collected = ask_value("Collection date (YYYY-MM-DD): ", parse_date, DATE_ERROR)
    if collected > today_iso():
        print("  Collection date cannot be in the future.")
        return

    raw_group = input(f"Blood group [{donor['blood_group']}]: ").strip()
    if raw_group:
        blood_group = parse_blood_group(raw_group)
        if blood_group is None:
            print(f"  {GROUP_ERROR}")
            return
    else:
        blood_group = donor["blood_group"]

    units_count = ask_value("Number of units collected (1-10): ", make_int_parser(1, 10),
                            "Enter a number from 1 to 10.")
    expiry = ask_value("Expiry date for these units (YYYY-MM-DD): ", parse_date, DATE_ERROR)
    if expiry < collected:
        print("  Expiry date cannot be before the collection date.")
        return
    location = ask_value("Storage location: ", parse_text, "Enter a location.")

    appt_id = input("Appointment ID to mark as Completed (blank if none): ").strip().upper()
    if appt_id:
        appt = state["appointments"].get(appt_id)
        if appt is None or appt["status"] != "Scheduled" or appt["donor_id"] != donor_id:
            print("  That appointment cannot be linked (not found, not scheduled, or other donor).")
            appt_id = ""

    status = "Expired" if expiry < today_iso() else "Available"
    unit_ids = []
    for _ in range(units_count):
        unit_id = next_unit_id(state)
        state["units"][unit_id] = {
            "blood_group": blood_group,
            "collection_date": collected,
            "expiry_date": expiry,
            "location": location,
            "status": status,
            "donation_id": donation_id,
        }
        unit_ids.append(unit_id)

    state["donations"][donation_id] = {
        "donor_id": donor_id,
        "collection_date": collected,
        "blood_group": blood_group,
        "units_collected": units_count,
        "unit_ids": unit_ids,
        "appointment_id": appt_id,
    }
    if not donor["last_donation_date"] or collected > donor["last_donation_date"]:
        donor["last_donation_date"] = collected
    if appt_id:
        state["appointments"][appt_id]["status"] = "Completed"

    save_all(state)
    print(f"  Donation recorded. Units created with status {status}: {', '.join(unit_ids)}")


def display_donations(state):
    print("\n-- All donations --")
    print_table(DONATION_HEADERS, donation_rows(state["donations"]))


# ---------- Hospital requests ----------

def record_request(state):
    print("\n-- Record hospital request --")
    request_id = ask_new_id("Request ID: ", state["requests"], "request")
    hospital_id = ask_existing("Hospital ID: ", state["hospitals"], "hospital")
    group = ask_value("Required blood group: ", parse_blood_group, GROUP_ERROR)
    units = ask_value("Number of units (1-50): ", make_int_parser(1, 50),
                      "Enter a number from 1 to 50.")
    request_date = ask_value("Request date (YYYY-MM-DD, blank for today): ", parse_date,
                             DATE_ERROR, required=False) or today_iso()
    priority = ask_value("Priority (Routine / Urgent / Emergency): ", parse_choice(PRIORITIES),
                         "Enter Routine, Urgent or Emergency.")
    state["requests"][request_id] = {
        "hospital_id": hospital_id,
        "blood_group": group,
        "units_requested": units,
        "request_date": request_date,
        "priority": priority,
        "issued_units": 0,
        "reserved_unit_ids": [],
        "issue_ids": [],
    }
    save_all(state)
    print("  Request recorded.")


# ---------- Availability, reservation and issue ----------

def check_availability(state):
    expire_old_units(state, announce=False)
    print("\n-- Check inventory availability --")
    group = ask_value("Blood group (blank for all): ", parse_blood_group, GROUP_ERROR,
                      required=False)
    items = available_units(state, group or None)
    print(f"  Usable units (Available and not expired): {len(items)}")
    rows = [(k, u["blood_group"], u["expiry_date"], u["location"]) for k, u in items]
    print_table(STOCK_HEADERS, rows)


def reserve_units(state):
    expire_old_units(state, announce=False)
    print("\n-- Reserve units for a request --")
    request_id = ask_existing("Request ID: ", state["requests"], "request")
    req = state["requests"][request_id]
    if request_status(req) == "Fulfilled":
        print("  This request is already fulfilled.")
        return
    remaining = request_pending(req) - len(req["reserved_unit_ids"])
    if remaining <= 0:
        print("  Enough units are already reserved or issued for this request.")
        return
    print(f"  Needs {request_pending(req)} unit(s) of {req['blood_group']}; "
          f"{len(req['reserved_unit_ids'])} already reserved.")
    items = available_units(state, req["blood_group"])
    print_table(STOCK_HEADERS, [(k, u["blood_group"], u["expiry_date"], u["location"]) for k, u in items])
    if not items:
        return
    ids = ask_unit_ids(f"Unit IDs to reserve (comma-separated, up to {remaining}): ", remaining)
    if ids is None:
        return
    for uid in ids:
        unit = state["units"].get(uid)
        if unit is None or not unit_is_usable(unit) or unit["blood_group"] != req["blood_group"]:
            print(f"  Unit {uid} is not available for this request.")
            return
    for uid in ids:
        unit = state["units"][uid]
        change_unit_status(unit, "Reserved")
        unit["reserved_for"] = request_id
        req["reserved_unit_ids"].append(uid)
    save_all(state)
    print(f"  Reserved: {', '.join(ids)}")


def issue_units(state):
    expire_old_units(state, announce=False)
    print("\n-- Process issue transaction --")
    issue_id = ask_new_id("Issue ID: ", state["issues"], "issue")
    request_id = ask_existing("Request ID: ", state["requests"], "request")
    req = state["requests"][request_id]
    if request_status(req) == "Fulfilled":
        print("  This request is already fulfilled.")
        return
    pending = request_pending(req)
    print(f"  Pending units: {pending}. Already reserved for this request: "
          f"{len(req['reserved_unit_ids'])}.")
    items = available_units(state, req["blood_group"])
    print_table(STOCK_HEADERS, [(k, u["blood_group"], u["expiry_date"], u["location"]) for k, u in items])
    ids = ask_unit_ids("Unit IDs to issue (comma-separated): ", pending)
    if ids is None:
        return

    for uid in ids:
        unit = state["units"].get(uid)
        if unit is None:
            print(f"  Unit {uid} does not exist.")
            return
        reserved_here = unit["status"] == "Reserved" and unit.get("reserved_for") == request_id
        usable_now = unit_is_usable(unit) and unit["blood_group"] == req["blood_group"]
        if not (reserved_here or usable_now):
            print(f"  Unit {uid} cannot be issued for this request (not available, expired, "
                  f"wrong blood group, or reserved for another request).")
            return

    issue_date = ask_value("Issue date (YYYY-MM-DD, blank for today): ", parse_date, DATE_ERROR,
                           required=False) or today_iso()
    if issue_date > today_iso():
        print("  Issue date cannot be in the future.")
        return
    staff_id = ask_value("Staff ID: ", parse_text, "Enter a staff ID.")

    for uid in ids:
        unit = state["units"][uid]
        change_unit_status(unit, "Issued")
        unit["reserved_for"] = None
        unit["issued_to"] = request_id
    req["reserved_unit_ids"] = [u for u in req["reserved_unit_ids"] if u not in ids]
    req["issued_units"] += len(ids)
    req["issue_ids"].append(issue_id)
    state["issues"][issue_id] = {
        "request_id": request_id,
        "hospital_id": req["hospital_id"],
        "blood_group": req["blood_group"],
        "unit_ids": ids,
        "issue_date": issue_date,
        "staff_id": staff_id,
    }
    save_all(state)
    print(f"  Issued {len(ids)} unit(s). Request status: {request_status(req)}.")


def request_summary(state):
    print("\n-- Request summary --")
    raw = input("Request ID (blank for all requests): ").strip().upper()
    if not raw:
        print_table(REQUEST_HEADERS, request_rows(state, state["requests"]))
        return
    req = state["requests"].get(raw)
    if req is None:
        print("  No request with that ID.")
        return
    print_table(REQUEST_HEADERS, request_rows(state, {raw: req}), footer=False)
    print(f"  Transaction status: {request_status(req)}")
    print(f"  Issue IDs: {', '.join(req['issue_ids']) or 'none'}")
    print(f"  Reserved unit IDs: {', '.join(req['reserved_unit_ids']) or 'none'}")


def donations_menu(state):
    while True:
        choice = show_menu("Donations, requests & issues", [
            "Schedule donation appointment",
            "Update appointment status",
            "Display appointments",
            "Record donation (creates units)",
            "Display donations",
            "Record hospital request",
            "Check inventory availability",
            "Reserve units for a request",
            "Process issue transaction",
            "Request summary",
        ], "Back")
        if choice == 0:
            return
        actions = {
            1: schedule_appointment,
            2: update_appointment_status,
            3: display_appointments,
            4: record_donation,
            5: display_donations,
            6: record_request,
            7: check_availability,
            8: reserve_units,
            9: issue_units,
            10: request_summary,
        }
        actions[choice](state)
