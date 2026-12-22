"""
Shared settings, input checks, tables, file storage and inventory rules for BloodLink.

This is a record-management simulation. It does not make clinical
compatibility or medical eligibility decisions.
"""

import csv
import json
import os
import re
from datetime import date, datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DONOR_CSV = os.path.join(BASE_DIR, "donors.csv")
HOSPITAL_CSV = os.path.join(BASE_DIR, "hospitals.csv")
JSON_FILE = os.path.join(BASE_DIR, "bloodlink_data.json")
REPORT_DIR = os.path.join(BASE_DIR, "reports")

BLOOD_GROUPS = ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"]
UNIT_STATUSES = ["Available", "Reserved", "Issued", "Expired"]
PRIORITIES = ["Routine", "Urgent", "Emergency"]

# Allowed unit status changes. Issued and Expired are final.
UNIT_TRANSITIONS = {
    "Available": {"Reserved", "Issued", "Expired"},
    "Reserved": {"Available", "Issued", "Expired"},
    "Issued": set(),
    "Expired": set(),
}

# Allowed appointment status changes.
APPOINTMENT_TRANSITIONS = {
    "Scheduled": {"Completed", "Cancelled"},
    "Completed": set(),
    "Cancelled": set(),
}

DONOR_FIELDS = ["name", "age", "contact", "blood_group", "last_donation_date"]
HOSPITAL_FIELDS = ["name", "contact_person", "contact", "address"]
JSON_KEYS = ["units", "appointments", "donations", "requests", "issues"]

DATE_ERROR = "Use the format YYYY-MM-DD."
GROUP_ERROR = "Use one of: " + ", ".join(BLOOD_GROUPS)
CONTACT_ERROR = "Enter at least 7 digits (+ - ( ) and spaces allowed)."


def today_iso():
    return date.today().isoformat()


# ---------- Parsers: return the cleaned value, or None if invalid ----------

def parse_text(text):
    return text


def parse_age(text):
    if text.isdigit() and 1 <= int(text) <= 120:
        return int(text)
    return None


def make_int_parser(low, high):
    def parser(text):
        if text.isdigit() and low <= int(text) <= high:
            return int(text)
        return None
    return parser


def parse_contact(text):
    digits = sum(ch.isdigit() for ch in text)
    allowed = all(ch.isdigit() or ch in "+-() " for ch in text)
    return text if allowed and digits >= 7 else None


def parse_blood_group(text):
    group = text.upper()
    return group if group in BLOOD_GROUPS else None


def parse_date(text):
    try:
        return datetime.strptime(text, "%Y-%m-%d").date().isoformat()
    except ValueError:
        return None


def parse_time(text):
    try:
        return datetime.strptime(text, "%H:%M").strftime("%H:%M")
    except ValueError:
        return None


def parse_choice(options):
    def parser(text):
        for option in options:
            if option.lower() == text.lower():
                return option
        return None
    return parser


# ---------- Input helpers ----------

def ask_value(prompt, parser, error, required=True):
    """Ask until the parser accepts the input. Blank is allowed only when not required."""
    while True:
        raw = input(prompt).strip()
        if not raw:
            if required:
                print("  This field is required.")
                continue
            return ""
        value = parser(raw)
        if value is not None:
            return value
        print(f"  {error}")


def ask_new_id(prompt, records, label):
    """Ask for an ID that is not already used."""
    while True:
        key = input(prompt).strip().upper()
        if not key:
            print("  This field is required.")
        elif key in records:
            print(f"  That {label} ID already exists.")
        else:
            return key


def ask_existing(prompt, records, label):
    """Ask for an ID that is already recorded."""
    while True:
        key = input(prompt).strip().upper()
        if key in records:
            return key
        if not key:
            print("  This field is required.")
        else:
            print(f"  No {label} with that ID.")


def update_value(record, key, label, parser):
    """Ask for a new value. Blank keeps the current value."""
    current = record.get(key, "")
    raw = input(f"  {label} [{current}]: ").strip()
    if not raw:
        return
    value = parser(raw)
    if value is None:
        print(f"  {label} not changed (invalid value).")
    else:
        record[key] = value


def show_menu(title, labels, zero_label):
    print(f"\n=== {title} ===")
    for i, label in enumerate(labels, start=1):
        print(f"  {i}. {label}")
    print(f"  0. {zero_label}")
    while True:
        choice = input("Choose an option: ").strip()
        if choice.isdigit() and 0 <= int(choice) <= len(labels):
            return int(choice)
        print("  Invalid option.")


# ---------- Tables ----------

def format_table(headers, rows, footer=True):
    if not rows:
        return ["  No matching records."]
    widths = [len(str(h)) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(str(cell)))
    lines = [
        "  " + "  ".join(str(h).ljust(widths[i]) for i, h in enumerate(headers)),
        "  " + "  ".join("-" * w for w in widths),
    ]
    for row in rows:
        lines.append("  " + "  ".join(str(c).ljust(widths[i]) for i, c in enumerate(row)))
    if footer:
        lines.append(f"  {len(rows)} record(s)")
    return lines


def print_table(headers, rows, footer=True):
    for line in format_table(headers, rows, footer):
        print(line)


def safe_name(text):
    return re.sub(r"[^A-Za-z0-9_-]", "_", text)


# ---------- Storage (section D uses these too) ----------

def new_state():
    return {key: {} for key in ["donors", "hospitals"] + JSON_KEYS}


def load_all():
    """Donors and hospitals come from CSV files; everything else from the JSON file."""
    state = new_state()
    legacy = {}
    if os.path.exists(JSON_FILE):
        with open(JSON_FILE, "r", encoding="utf-8") as f:
            legacy = json.load(f)
    for key in JSON_KEYS:
        state[key] = legacy.get(key, {})

    if os.path.exists(DONOR_CSV):
        with open(DONOR_CSV, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                record = {k: row[k] for k in DONOR_FIELDS}
                record["age"] = int(record["age"])
                state["donors"][row["donor_id"]] = record
    else:
        state["donors"] = legacy.get("donors", {})

    if os.path.exists(HOSPITAL_CSV):
        with open(HOSPITAL_CSV, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                state["hospitals"][row["hospital_id"]] = {k: row[k] for k in HOSPITAL_FIELDS}
    else:
        state["hospitals"] = legacy.get("hospitals", {})
    return state


def save_all(state):
    with open(DONOR_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["donor_id"] + DONOR_FIELDS)
        for donor_id, d in sorted(state["donors"].items()):
            writer.writerow([donor_id] + [d[k] for k in DONOR_FIELDS])

    with open(HOSPITAL_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["hospital_id"] + HOSPITAL_FIELDS)
        for hospital_id, h in sorted(state["hospitals"].items()):
            writer.writerow([hospital_id] + [h[k] for k in HOSPITAL_FIELDS])

    with open(JSON_FILE, "w", encoding="utf-8") as f:
        json.dump({k: state[k] for k in JSON_KEYS}, f, indent=2)


# ---------- Inventory rules ----------

def unit_is_usable(unit):
    """Only Available units that have not passed their expiry date can be issued."""
    return unit["status"] == "Available" and unit["expiry_date"] >= today_iso()


def available_units(state, blood_group=None):
    items = [
        (k, u) for k, u in state["units"].items()
        if unit_is_usable(u) and (blood_group is None or u["blood_group"] == blood_group)
    ]
    return sorted(items, key=lambda item: item[1]["expiry_date"])


def next_unit_id(state):
    n = len(state["units"]) + 1
    while f"U{n:04d}" in state["units"]:
        n += 1
    return f"U{n:04d}"


def change_unit_status(unit, new_status):
    """Returns (ok, message). Applies the change only when the transition is allowed."""
    if new_status == unit["status"]:
        return True, ""
    if new_status in UNIT_TRANSITIONS[unit["status"]]:
        unit["status"] = new_status
        return True, ""
    return False, f"Cannot change status from {unit['status']} to {new_status}."


def clean_reservations(state):
    """Drop unit IDs from request reservations when the unit is no longer Reserved."""
    for req in state["requests"].values():
        req["reserved_unit_ids"] = [
            u for u in req["reserved_unit_ids"]
            if u in state["units"] and state["units"][u]["status"] == "Reserved"
        ]


def expire_old_units(state, announce=True):
    """Mark Available or Reserved units whose expiry date is before today as Expired."""
    today = today_iso()
    count = 0
    for unit in state["units"].values():
        if unit["status"] in ("Available", "Reserved") and unit["expiry_date"] < today:
            unit["status"] = "Expired"
            count += 1
    clean_reservations(state)
    if count:
        save_all(state)
    if announce:
        print(f"  {count} unit(s) marked as Expired.")


# ---------- Request rules ----------

def request_pending(req):
    return req["units_requested"] - req["issued_units"]


def request_status(req):
    if req["issued_units"] >= req["units_requested"]:
        return "Fulfilled"
    if req["issued_units"] > 0:
        return "Partially Issued"
    return "Pending"
