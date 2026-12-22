"""Section D: saving, loading and report generation."""

import os

from common import (
    REPORT_DIR, ask_existing, expire_old_units, format_table, load_all, request_pending,
    request_status, safe_name, save_all, show_menu, today_iso, available_units,
    DONOR_CSV, HOSPITAL_CSV, JSON_FILE,
)
from section_a import donor_rows
from section_b import request_rows, appointment_rows
from section_c import (
    ask_days, inventory_rows, monthly_rows, near_expiry_rows, totals_rows,
)


def write_report(filename, title, sections):
    """sections: list of (heading, headers, rows). Prints the report and saves it as text."""
    lines = [title, "=" * len(title), f"Generated: {today_iso()}", ""]
    for heading, headers, rows in sections:
        lines.append(heading)
        lines.append("-" * len(heading))
        lines.extend(format_table(headers, rows, footer=False))
        lines.append("")
    os.makedirs(REPORT_DIR, exist_ok=True)
    path = os.path.join(REPORT_DIR, filename)
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print("\n".join(lines))
    print(f"  Report saved to: {path}")


def donor_history_report(state):
    donor_id = ask_existing("Donor ID: ", state["donors"], "donor")
    donor = state["donors"][donor_id]
    donations = [
        (k, d["collection_date"], d["blood_group"], d["units_collected"], ", ".join(d["unit_ids"]))
        for k, d in sorted(state["donations"].items()) if d["donor_id"] == donor_id
    ]
    appointments = appointment_rows(
        {k: a for k, a in state["appointments"].items() if a["donor_id"] == donor_id})
    write_report(
        f"donor_{safe_name(donor_id)}_history.txt",
        f"Donor history: {donor['name']} ({donor_id})",
        [
            ("Donations", ["Donation ID", "Collected", "Blood group", "Units", "Unit IDs"], donations),
            ("Appointments", ["Appointment ID", "Donor ID", "Date", "Time", "Status"], appointments),
        ],
    )


def hospital_history_report(state):
    hospital_id = ask_existing("Hospital ID: ", state["hospitals"], "hospital")
    hospital = state["hospitals"][hospital_id]
    requests = {k: r for k, r in state["requests"].items() if r["hospital_id"] == hospital_id}
    issues = [
        (k, i["request_id"], ", ".join(i["unit_ids"]), i["issue_date"], i["staff_id"])
        for k, i in sorted(state["issues"].items()) if i["hospital_id"] == hospital_id
    ]
    write_report(
        f"hospital_{safe_name(hospital_id)}_history.txt",
        f"Hospital request history: {hospital['name']} ({hospital_id})",
        [
            ("Requests", ["Request ID", "Hospital", "Blood group", "Requested", "Issued",
                          "Pending", "Priority", "Requested on", "Status"],
             request_rows(state, requests)),
            ("Issues", ["Issue ID", "Request ID", "Unit IDs", "Issue date", "Staff ID"], issues),
        ],
    )


def stock_report(state):
    write_report("stock_by_blood_group.txt", "Blood-group stock report",
                 [("Stock by blood group", *inventory_rows(state))])


def near_expiry_report(state):
    days = ask_days()
    write_report(f"near_expiry_{days}_days.txt", f"Units expiring within {days} day(s)",
                 [("Near-expiry units", *near_expiry_rows(state, days))])


def monthly_report(state):
    write_report("monthly_trends.txt", "Monthly donation and issue report",
                 [("Monthly trends", *monthly_rows(state))])


def overall_report(state):
    reqs = list(state["requests"].values())
    units = list(state["units"].values())
    rows = [
        ("Registered donors", len(state["donors"])),
        ("Completed donations", len(state["donations"])),
        ("Collected units", len(units)),
        ("Available units (usable)", len(available_units(state))),
        ("Reserved units", sum(1 for u in units if u["status"] == "Reserved")),
        ("Issued units", sum(1 for u in units if u["status"] == "Issued")),
        ("Expired units", sum(1 for u in units if u["status"] == "Expired")),
        ("Hospital requests", len(reqs)),
        ("Pending requests (not fulfilled)", sum(1 for r in reqs if request_status(r) != "Fulfilled")),
        ("Units still needed", sum(request_pending(r) for r in reqs if request_status(r) != "Fulfilled")),
    ]
    write_report("overall_report.txt", "BloodLink overall report",
                 [("Overall summary", ["Measure", "Value"], rows)])


def reload_data(state):
    state.clear()
    state.update(load_all())
    expire_old_units(state, announce=False)
    print("  Data reloaded from files.")


def data_menu(state):
    print(f"\n  Data files: {DONOR_CSV}, {HOSPITAL_CSV}, {JSON_FILE}")
    print(f"  Reports folder: {REPORT_DIR}")
    while True:
        choice = show_menu("Reports & data", [
            "Save all data now",
            "Reload data from files",
            "Donor donation-history report",
            "Hospital request-history report",
            "Blood-group stock report",
            "Near-expiry report",
            "Monthly donation report",
            "Overall report",
        ], "Back")
        if choice == 0:
            return
        if choice == 1:
            save_all(state)
            print("  Data saved to CSV and JSON files.")
        elif choice == 2:
            reload_data(state)
        elif choice == 3:
            donor_history_report(state)
        elif choice == 4:
            hospital_history_report(state)
        elif choice == 5:
            stock_report(state)
        elif choice == 6:
            near_expiry_report(state)
        elif choice == 7:
            monthly_report(state)
        elif choice == 8:
            overall_report(state)
