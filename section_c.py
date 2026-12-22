"""Section C: donation and inventory analytics."""

from datetime import date, timedelta

from common import (
    BLOOD_GROUPS, make_int_parser, available_units, expire_old_units, print_table,
    request_pending, request_status, show_menu,
)


def totals_rows(state):
    completed_appts = sum(1 for a in state["appointments"].values() if a["status"] == "Completed")
    rows = [
        ("Registered donors", len(state["donors"])),
        ("Completed donations", len(state["donations"])),
        ("Completed appointments", completed_appts),
        ("Units collected", len(state["units"])),
    ]
    return ["Measure", "Value"], rows


def inventory_rows(state):
    rows = []
    for group in BLOOD_GROUPS:
        counts = {"Available": 0, "Reserved": 0, "Issued": 0, "Expired": 0}
        for u in state["units"].values():
            if u["blood_group"] == group:
                counts[u["status"]] += 1
        rows.append((group, counts["Available"], counts["Reserved"], counts["Issued"], counts["Expired"]))
    return ["Blood group", "Available", "Reserved", "Issued", "Expired"], rows


def near_expiry_rows(state, days):
    today = date.today()
    now = today.isoformat()
    cutoff = (today + timedelta(days=days)).isoformat()
    items = [
        (k, u) for k, u in state["units"].items()
        if u["status"] in ("Available", "Reserved") and now <= u["expiry_date"] <= cutoff
    ]
    items.sort(key=lambda item: item[1]["expiry_date"])
    rows = [(k, u["blood_group"], u["expiry_date"], u["location"], u["status"]) for k, u in items]
    return ["Unit ID", "Blood group", "Expires", "Storage location", "Status"], rows


def lowest_available_rows(state):
    counts = [(g, len(available_units(state, g))) for g in BLOOD_GROUPS]
    lowest = min(n for _, n in counts)
    rows = [(g, n, "<- lowest" if n == lowest else "") for g, n in sorted(counts, key=lambda r: r[1])]
    return ["Blood group", "Usable units", "Note"], rows


def request_counts_rows(state):
    reqs = list(state["requests"].values())
    received = len(reqs)
    fulfilled = sum(1 for r in reqs if request_status(r) == "Fulfilled")
    partial = sum(1 for r in reqs if request_status(r) == "Partially Issued")
    pending_units = sum(request_pending(r) for r in reqs if request_status(r) != "Fulfilled")
    rows = [
        ("Requests received", received),
        ("Fulfilled", fulfilled),
        ("Partially issued", partial),
        ("Pending (not fulfilled)", received - fulfilled),
        ("Units still needed", pending_units),
    ]
    return ["Measure", "Value"], rows


def top_donor_rows(state, limit=5):
    counts = {}
    for d in state["donations"].values():
        counts[d["donor_id"]] = counts.get(d["donor_id"], 0) + 1
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:limit]
    rows = [
        (donor_id, state["donors"].get(donor_id, {}).get("name", "(unknown)"), n)
        for donor_id, n in ranked
    ]
    return ["Donor ID", "Name", "Donations"], rows


def monthly_rows(state):
    months = {}

    def bucket(month):
        return months.setdefault(month, {"donations": 0, "collected": 0, "issued": 0})

    for d in state["donations"].values():
        b = bucket(d["collection_date"][:7])
        b["donations"] += 1
        b["collected"] += d["units_collected"]
    for i in state["issues"].values():
        bucket(i["issue_date"][:7])["issued"] += len(i["unit_ids"])
    rows = [
        (month, v["donations"], v["collected"], v["issued"])
        for month, v in sorted(months.items())
    ]
    return ["Month", "Donations", "Units collected", "Units issued"], rows


def top_hospital_rows(state, limit=5):
    counts = {}
    for r in state["requests"].values():
        entry = counts.setdefault(r["hospital_id"], {"requests": 0, "units": 0})
        entry["requests"] += 1
        entry["units"] += r["units_requested"]
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1]["requests"], kv[0]))[:limit]
    rows = [
        (hid, state["hospitals"].get(hid, {}).get("name", "(unknown)"), v["requests"], v["units"])
        for hid, v in ranked
    ]
    return ["Hospital ID", "Name", "Requests", "Units requested"], rows


def ask_days():
    raw = input("  Look ahead how many days? (blank for 7): ").strip()
    if not raw:
        return 7
    days = make_int_parser(0, 365)(raw)
    if days is None:
        print("  Invalid number; using 7.")
        return 7
    return days


def show(title, headers_rows, footer=True):
    headers, rows = headers_rows
    print(f"\n-- {title} --")
    print_table(headers, rows, footer)


def analytics_menu(state):
    while True:
        choice = show_menu("Analytics", [
            "Totals (donors and donations)",
            "Blood-group inventory summary",
            "Units nearing expiry",
            "Lowest available inventory",
            "Request counts (received, fulfilled, pending)",
            "Top donors",
            "Monthly donation and issue trends",
            "Top requesting hospitals",
            "All of the above",
        ], "Back")
        if choice == 0:
            return
        expire_old_units(state, announce=False)
        if choice in (1, 9):
            show("Totals", totals_rows(state), footer=False)
        if choice in (2, 9):
            show("Blood-group inventory summary", inventory_rows(state))
        if choice in (3, 9):
            days = ask_days()
            show(f"Units expiring within {days} day(s)", near_expiry_rows(state, days))
        if choice in (4, 9):
            show("Lowest available inventory", lowest_available_rows(state))
        if choice in (5, 9):
            show("Request counts", request_counts_rows(state), footer=False)
        if choice in (6, 9):
            show("Top donors", top_donor_rows(state))
        if choice in (7, 9):
            show("Monthly donation and issue trends", monthly_rows(state))
        if choice in (8, 9):
            show("Top requesting hospitals", top_hospital_rows(state))
