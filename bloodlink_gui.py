"""
BloodLink - desktop window version (tkinter, included with Python).

Run it in IDLE with F5, or from a terminal with:  python bloodlink_gui.py
It uses the same data files and rules as the text version (bloodlink.py).

Structure:
  * Plain functions (save_donor, record_donation, issue, ...) change the data
    and raise ValueError with a readable message if something is wrong.
  * The App class only builds windows and calls those functions.
"""

import os
import tkinter as tk
from tkinter import messagebox, ttk

import common as c
import section_a as sa
import section_b as sb
import section_c as sc
import section_d as sd


# ---------- Validation helpers ----------

def need(value, parser, error, required=True):
    """Return the parsed value, '' for an empty optional field, or raise ValueError."""
    raw = value.strip()
    if not raw:
        if required:
            raise ValueError("A required field is empty.")
        return ""
    parsed = parser(raw)
    if parsed is None:
        raise ValueError(error)
    return parsed


def parse_ids(text, limit):
    ids = [part.strip().upper() for part in text.split(",") if part.strip()]
    if not ids or len(set(ids)) != len(ids) or len(ids) > limit:
        raise ValueError(f"Enter 1 to {limit} different Unit IDs, separated by commas.")
    return ids


# ---------- Logic (no windows here, so it can be tested) ----------

def save_donor(s, v):
    did = need(v["donor_id"], c.parse_text, "Enter a Donor ID.").upper()
    fields = {
        "name": need(v["name"], c.parse_text, "Enter a name."),
        "age": need(v["age"], c.parse_age, "Age must be a whole number from 1 to 120."),
        "contact": need(v["contact"], c.parse_contact, c.CONTACT_ERROR),
        "blood_group": need(v["blood_group"], c.parse_blood_group, c.GROUP_ERROR),
    }
    last = need(v["last_donation"], c.parse_date, c.DATE_ERROR, required=False)
    if did in s["donors"]:
        s["donors"][did].update(fields)
        if last:
            s["donors"][did]["last_donation_date"] = last
        return f"Donor {did} updated."
    fields["last_donation_date"] = last
    s["donors"][did] = fields
    return f"Donor {did} registered."


def save_hospital(s, v):
    hid = need(v["hospital_id"], c.parse_text, "Enter a Hospital ID.").upper()
    fields = {
        "name": need(v["name"], c.parse_text, "Enter a hospital name."),
        "contact_person": need(v["contact_person"], c.parse_text, "Enter a contact person."),
        "contact": need(v["contact"], c.parse_contact, c.CONTACT_ERROR),
        "address": need(v["address"], c.parse_text, "Enter an address."),
    }
    if hid in s["hospitals"]:
        s["hospitals"][hid].update(fields)
        return f"Hospital {hid} updated."
    s["hospitals"][hid] = fields
    return f"Hospital {hid} added."


def add_unit(s, v):
    uid = need(v["unit_id"], c.parse_text, "Enter a Unit ID.").upper()
    if uid in s["units"]:
        raise ValueError("That Unit ID already exists.")
    group = need(v["blood_group"], c.parse_blood_group, c.GROUP_ERROR)
    collected = need(v["collection_date"], c.parse_date, c.DATE_ERROR)
    expiry = need(v["expiry_date"], c.parse_date, c.DATE_ERROR)
    if expiry < collected:
        raise ValueError("Expiry date cannot be before the collection date.")
    location = need(v["location"], c.parse_text, "Enter a storage location.")
    s["units"][uid] = {
        "blood_group": group, "collection_date": collected, "expiry_date": expiry,
        "location": location,
        "status": "Expired" if expiry < c.today_iso() else "Available",
        "donation_id": "",
    }
    return f"Unit {uid} added."


def record_donation(s, v):
    did = need(v["donation_id"], c.parse_text, "Enter a Donation ID.").upper()
    if did in s["donations"]:
        raise ValueError("That Donation ID already exists.")
    donor_id = need(v["donor_id"], c.parse_text, "Enter a Donor ID.").upper()
    if donor_id not in s["donors"]:
        raise ValueError("No donor with that ID.")
    donor = s["donors"][donor_id]
    collected = need(v["collected"], c.parse_date, c.DATE_ERROR)
    if collected > c.today_iso():
        raise ValueError("Collection date cannot be in the future.")
    group = need(v["blood_group"], c.parse_blood_group, c.GROUP_ERROR, required=False) or donor["blood_group"]
    count = need(v["units"], c.make_int_parser(1, 10), "Units must be a number from 1 to 10.")
    expiry = need(v["expiry"], c.parse_date, c.DATE_ERROR)
    if expiry < collected:
        raise ValueError("Expiry date cannot be before the collection date.")
    location = need(v["location"], c.parse_text, "Enter a storage location.")

    appt_id = v["appointment_id"].strip().upper()
    if appt_id:
        appt = s["appointments"].get(appt_id)
        if appt is None or appt["status"] != "Scheduled" or appt["donor_id"] != donor_id:
            raise ValueError("That appointment cannot be linked (not found, not scheduled, or for another donor).")

    status = "Expired" if expiry < c.today_iso() else "Available"
    unit_ids = []
    for _ in range(count):
        uid = c.next_unit_id(s)
        s["units"][uid] = {
            "blood_group": group, "collection_date": collected, "expiry_date": expiry,
            "location": location, "status": status, "donation_id": did,
        }
        unit_ids.append(uid)
    s["donations"][did] = {
        "donor_id": donor_id, "collection_date": collected, "blood_group": group,
        "units_collected": count, "unit_ids": unit_ids, "appointment_id": appt_id,
    }
    if not donor["last_donation_date"] or collected > donor["last_donation_date"]:
        donor["last_donation_date"] = collected
    if appt_id:
        s["appointments"][appt_id]["status"] = "Completed"
    return f"Donation {did} recorded. Units: {', '.join(unit_ids)}"


def record_request(s, v):
    rid = need(v["request_id"], c.parse_text, "Enter a Request ID.").upper()
    if rid in s["requests"]:
        raise ValueError("That Request ID already exists.")
    hid = need(v["hospital_id"], c.parse_text, "Enter a Hospital ID.").upper()
    if hid not in s["hospitals"]:
        raise ValueError("No hospital with that ID. Add the hospital first.")
    group = need(v["blood_group"], c.parse_blood_group, c.GROUP_ERROR)
    units = need(v["units"], c.make_int_parser(1, 50), "Units must be a number from 1 to 50.")
    rdate = need(v["request_date"], c.parse_date, c.DATE_ERROR, required=False) or c.today_iso()
    priority = need(v["priority"], c.parse_choice(c.PRIORITIES), "Choose a priority.")
    s["requests"][rid] = {
        "hospital_id": hid, "blood_group": group, "units_requested": units,
        "request_date": rdate, "priority": priority, "issued_units": 0,
        "reserved_unit_ids": [], "issue_ids": [],
    }
    return f"Request {rid} recorded."


def reserve_units(s, v):
    c.expire_old_units(s, announce=False)
    rid = need(v["request_id"], c.parse_text, "Enter a Request ID.").upper()
    req = s["requests"].get(rid)
    if req is None:
        raise ValueError("No request with that ID.")
    if c.request_status(req) == "Fulfilled":
        raise ValueError("This request is already fulfilled.")
    remaining = c.request_pending(req) - len(req["reserved_unit_ids"])
    if remaining <= 0:
        raise ValueError("Enough units are already reserved or issued for this request.")
    ids = parse_ids(v["unit_ids"], remaining)
    for uid in ids:
        u = s["units"].get(uid)
        if u is None or not c.unit_is_usable(u) or u["blood_group"] != req["blood_group"]:
            raise ValueError(f"Unit {uid} is not available for this request.")
    for uid in ids:
        u = s["units"][uid]
        c.change_unit_status(u, "Reserved")
        u["reserved_for"] = rid
        req["reserved_unit_ids"].append(uid)
    return f"Reserved: {', '.join(ids)}"


def issue_units(s, v):
    c.expire_old_units(s, announce=False)
    iid = need(v["issue_id"], c.parse_text, "Enter an Issue ID.").upper()
    if iid in s["issues"]:
        raise ValueError("That Issue ID already exists.")
    rid = need(v["request_id"], c.parse_text, "Enter a Request ID.").upper()
    req = s["requests"].get(rid)
    if req is None:
        raise ValueError("No request with that ID.")
    if c.request_status(req) == "Fulfilled":
        raise ValueError("This request is already fulfilled.")
    ids = parse_ids(v["unit_ids"], c.request_pending(req))
    for uid in ids:
        u = s["units"].get(uid)
        if u is None:
            raise ValueError(f"Unit {uid} does not exist.")
        reserved_here = u["status"] == "Reserved" and u.get("reserved_for") == rid
        usable_now = c.unit_is_usable(u) and u["blood_group"] == req["blood_group"]
        if not (reserved_here or usable_now):
            raise ValueError(f"Unit {uid} cannot be issued for this request "
                             f"(not available, expired, wrong blood group, or reserved for another request).")
    issue_date = need(v["issue_date"], c.parse_date, c.DATE_ERROR, required=False) or c.today_iso()
    if issue_date > c.today_iso():
        raise ValueError("Issue date cannot be in the future.")
    staff = need(v["staff_id"], c.parse_text, "Enter a staff ID.")

    for uid in ids:
        u = s["units"][uid]
        c.change_unit_status(u, "Issued")
        u["reserved_for"] = None
        u["issued_to"] = rid
    req["reserved_unit_ids"] = [u for u in req["reserved_unit_ids"] if u not in ids]
    req["issued_units"] += len(ids)
    req["issue_ids"].append(iid)
    s["issues"][iid] = {
        "request_id": rid, "hospital_id": req["hospital_id"], "blood_group": req["blood_group"],
        "unit_ids": ids, "issue_date": issue_date, "staff_id": staff,
    }
    return f"Issued {len(ids)} unit(s). Request {rid} is now {c.request_status(req)}."


def schedule_appointment(s, v):
    aid = need(v["appointment_id"], c.parse_text, "Enter an Appointment ID.").upper()
    if aid in s["appointments"]:
        raise ValueError("That Appointment ID already exists.")
    did = need(v["donor_id"], c.parse_text, "Enter a Donor ID.").upper()
    if did not in s["donors"]:
        raise ValueError("No donor with that ID.")
    appt_date = need(v["date"], c.parse_date, c.DATE_ERROR)
    if appt_date < c.today_iso():
        raise ValueError("Appointment date cannot be in the past.")
    appt_time = need(v["time"], c.parse_time, "Use the time format HH:MM.")
    s["appointments"][aid] = {"donor_id": did, "date": appt_date, "time": appt_time, "status": "Scheduled"}
    return f"Appointment {aid} scheduled."


def set_appointment_status(s, aid, new_status):
    if aid is None:
        raise ValueError("Select an appointment in the table first.")
    appt = s["appointments"][aid]
    if new_status not in c.APPOINTMENT_TRANSITIONS[appt["status"]]:
        raise ValueError(f"Cannot change from {appt['status']} to {new_status}.")
    appt["status"] = new_status
    return f"Appointment {aid} set to {new_status}."


def discard_unit(s, uid):
    if uid is None:
        raise ValueError("Select a unit in the table first.")
    unit = s["units"][uid]
    if unit["status"] == "Expired":
        raise ValueError(f"Unit {uid} is already Expired.")
    ok, message = c.change_unit_status(unit, "Expired")
    if not ok:
        raise ValueError(message)
    c.clean_reservations(s)
    return f"Unit {uid} discarded as Expired."


def filter_units(s, group="", expiry="", location="", status=""):
    loc = location.strip().lower()
    return {
        k: u for k, u in s["units"].items()
        if (not group or u["blood_group"] == group)
        and (not expiry or u["expiry_date"] <= expiry)
        and (not loc or loc in u["location"].lower())
        and (not status or u["status"] == status)
    }


def filter_donors(s, term):
    term = term.strip().lower()
    if not term:
        return s["donors"]
    return {
        k: d for k, d in s["donors"].items()
        if term in k.lower() or term in d["name"].lower() or term == d["blood_group"].lower()
    }


ANALYTICS = [
    "Totals", "Blood-group inventory", "Units nearing expiry", "Lowest available inventory",
    "Request counts", "Top donors", "Monthly trends", "Top requesting hospitals",
]


def analytics_result(s, choice, days):
    if choice == "Totals":
        return sc.totals_rows(s)
    if choice == "Blood-group inventory":
        return sc.inventory_rows(s)
    if choice == "Units nearing expiry":
        return sc.near_expiry_rows(s, days)
    if choice == "Lowest available inventory":
        return sc.lowest_available_rows(s)
    if choice == "Request counts":
        return sc.request_counts_rows(s)
    if choice == "Top donors":
        return sc.top_donor_rows(s)
    if choice == "Monthly trends":
        return sc.monthly_rows(s)
    return sc.top_hospital_rows(s)


# ---------- Widgets ----------

class Table(ttk.Frame):
    def __init__(self, master, headers, on_select=None):
        super().__init__(master)
        self.tree = ttk.Treeview(self, show="headings", selectmode="browse")
        scroll = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.set_columns(headers)
        if on_select:
            self.tree.bind("<<TreeviewSelect>>", on_select)

    def set_columns(self, headers):
        self.tree.configure(columns=headers)
        for h in headers:
            self.tree.heading(h, text=h)
            self.tree.column(h, width=max(90, 9 * len(h)), anchor="w")

    def fill(self, rows):
        self.tree.delete(*self.tree.get_children())
        for row in rows:
            self.tree.insert("", "end", values=row)

    def selected_id(self):
        sel = self.tree.selection()
        return str(self.tree.item(sel[0])["values"][0]) if sel else None


class Form(ttk.LabelFrame):
    def __init__(self, master, title, fields, button, command, choices=None):
        super().__init__(master, text=title, padding=8)
        choices = choices or {}
        self.widgets = {}
        for row, (key, label) in enumerate(fields):
            ttk.Label(self, text=label).grid(row=row, column=0, sticky="w", pady=2)
            if key in choices:
                widget = ttk.Combobox(self, values=choices[key], state="readonly", width=26)
            else:
                widget = ttk.Entry(self, width=28)
            widget.grid(row=row, column=1, sticky="ew", pady=2, padx=(6, 0))
            self.widgets[key] = widget
        ttk.Button(self, text=button, command=command).grid(
            row=len(fields), column=0, columnspan=2, pady=(10, 0), sticky="ew")

    def values(self):
        return {k: w.get().strip() for k, w in self.widgets.items()}

    def fill(self, key, value):
        widget = self.widgets[key]
        if isinstance(widget, ttk.Combobox):
            widget.set(value)
        else:
            widget.delete(0, "end")
            widget.insert(0, value)


# ---------- Main window ----------

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("BloodLink - Blood Bank Donor & Inventory")
        self.geometry("1200x700")
        self.s = c.load_all()
        c.expire_old_units(self.s, announce=False)

        self.status_var = tk.StringVar(value=f"Data folder: {c.BASE_DIR}")
        ttk.Label(self, textvariable=self.status_var, anchor="w", relief="sunken").pack(
            side="bottom", fill="x")
        toolbar = ttk.Frame(self, padding=(6, 4))
        toolbar.pack(side="top", fill="x")
        ttk.Button(toolbar, text="Save now", command=self.save_now).pack(side="left", padx=2)
        ttk.Button(toolbar, text="Reload from files", command=self.reload).pack(side="left", padx=2)
        ttk.Button(toolbar, text="Mark expired units", command=self.mark_expired).pack(side="left", padx=2)

        self.notebook = ttk.Notebook(self, padding=6)
        self.notebook.pack(fill="both", expand=True)
        self.build_donors()
        self.build_hospitals()
        self.build_inventory()
        self.build_donations()
        self.build_analytics()
        self.build_reports()

        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.refresh_all()

    # --- shared actions ---

    def act(self, fn, *args):
        try:
            message = fn(self.s, *args)
        except ValueError as err:
            messagebox.showerror("Please check", str(err))
            return
        except KeyError:
            messagebox.showerror("Please check", "That record could not be found.")
            return
        c.save_all(self.s)
        self.refresh_all()
        self.status_var.set(message or "Saved.")

    def save_now(self):
        c.save_all(self.s)
        self.status_var.set("All data saved to the CSV and JSON files.")

    def reload(self):
        self.s.clear()
        self.s.update(c.load_all())
        c.expire_old_units(self.s, announce=False)
        self.refresh_all()
        self.status_var.set("Data reloaded from files.")

    def mark_expired(self):
        before = sum(1 for u in self.s["units"].values() if u["status"] == "Expired")
        c.expire_old_units(self.s, announce=False)
        after = sum(1 for u in self.s["units"].values() if u["status"] == "Expired")
        self.refresh_all()
        self.status_var.set(f"{after - before} unit(s) marked as Expired.")

    def on_close(self):
        c.save_all(self.s)
        self.destroy()

    def refresh_all(self):
        self.refresh_donors()
        self.refresh_hospitals()
        self.refresh_units()
        self.refresh_donations()
        self.refresh_requests()
        self.refresh_appointments()
        self.refresh_issues()

    # --- donors ---

    def build_donors(self):
        frame = ttk.Frame(self.notebook, padding=6)
        self.notebook.add(frame, text="Donors")
        self.donor_form = Form(
            frame, "Register or update donor",
            [("donor_id", "Donor ID"), ("name", "Name"), ("age", "Age (1-120)"),
             ("contact", "Contact number"), ("blood_group", "Blood group"),
             ("last_donation", "Last donation (YYYY-MM-DD)")],
            "Save donor", lambda: self.act(save_donor, self.donor_form.values()),
            choices={"blood_group": c.BLOOD_GROUPS})
        self.donor_form.pack(side="left", anchor="n", padx=(0, 10))
        right = ttk.Frame(frame)
        right.pack(side="left", fill="both", expand=True)
        search = ttk.Frame(right)
        search.pack(fill="x", pady=(0, 6))
        ttk.Label(search, text="Search (ID, name or blood group):").pack(side="left")
        self.donor_search = ttk.Entry(search, width=30)
        self.donor_search.pack(side="left", padx=6)
        self.donor_search.bind("<KeyRelease>", lambda e: self.refresh_donors())
        self.donor_table = Table(right, sa.DONOR_HEADERS, on_select=self.load_donor)
        self.donor_table.pack(fill="both", expand=True)
        ttk.Label(right, text="Click a donor to load it into the form for editing.").pack(anchor="w", pady=4)

    def refresh_donors(self):
        rows = sa.donor_rows(filter_donors(self.s, self.donor_search.get()))
        self.donor_table.fill(rows)

    def load_donor(self, _event=None):
        did = self.donor_table.selected_id()
        if did is None or did not in self.s["donors"]:
            return
        d = self.s["donors"][did]
        for key, value in [("donor_id", did), ("name", d["name"]), ("age", str(d["age"])),
                           ("contact", d["contact"]), ("blood_group", d["blood_group"]),
                           ("last_donation", d["last_donation_date"])]:
            self.donor_form.fill(key, value)

    # --- hospitals ---

    def build_hospitals(self):
        frame = ttk.Frame(self.notebook, padding=6)
        self.notebook.add(frame, text="Hospitals")
        self.hospital_form = Form(
            frame, "Add or update hospital",
            [("hospital_id", "Hospital ID"), ("name", "Hospital name"),
             ("contact_person", "Contact person"), ("contact", "Contact number"),
             ("address", "Address")],
            "Save hospital", lambda: self.act(save_hospital, self.hospital_form.values()))
        self.hospital_form.pack(side="left", anchor="n", padx=(0, 10))
        self.hospital_table = Table(frame, sa.HOSPITAL_HEADERS, on_select=self.load_hospital)
        self.hospital_table.pack(side="left", fill="both", expand=True)

    def refresh_hospitals(self):
        self.hospital_table.fill(sa.hospital_rows(self.s["hospitals"]))

    def load_hospital(self, _event=None):
        hid = self.hospital_table.selected_id()
        if hid is None or hid not in self.s["hospitals"]:
            return
        h = self.s["hospitals"][hid]
        for key, value in [("hospital_id", hid), ("name", h["name"]),
                           ("contact_person", h["contact_person"]),
                           ("contact", h["contact"]), ("address", h["address"])]:
            self.hospital_form.fill(key, value)

    # --- inventory ---

    def build_inventory(self):
        frame = ttk.Frame(self.notebook, padding=6)
        self.notebook.add(frame, text="Blood inventory")
        left = ttk.Frame(frame)
        left.pack(side="left", anchor="n", padx=(0, 10))

        filters = ttk.LabelFrame(left, text="Filter units", padding=8)
        filters.pack(fill="x", pady=(0, 8))
        ttk.Label(filters, text="Blood group").grid(row=0, column=0, sticky="w")
        self.f_group = ttk.Combobox(filters, values=[""] + c.BLOOD_GROUPS, state="readonly", width=24)
        self.f_group.grid(row=0, column=1, pady=2)
        ttk.Label(filters, text="Expires on/before").grid(row=1, column=0, sticky="w")
        self.f_expiry = ttk.Entry(filters, width=26)
        self.f_expiry.grid(row=1, column=1, pady=2)
        ttk.Label(filters, text="Location contains").grid(row=2, column=0, sticky="w")
        self.f_location = ttk.Entry(filters, width=26)
        self.f_location.grid(row=2, column=1, pady=2)
        ttk.Label(filters, text="Status").grid(row=3, column=0, sticky="w")
        self.f_status = ttk.Combobox(filters, values=[""] + c.UNIT_STATUSES, state="readonly", width=24)
        self.f_status.grid(row=3, column=1, pady=2)
        ttk.Button(filters, text="Apply filter", command=self.refresh_units).grid(
            row=4, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        ttk.Button(filters, text="Clear filter", command=self.clear_unit_filter).grid(
            row=5, column=0, columnspan=2, sticky="ew")

        self.unit_form = Form(
            left, "Add blood unit",
            [("unit_id", "Unit ID"), ("blood_group", "Blood group"),
             ("collection_date", "Collected (YYYY-MM-DD)"), ("expiry_date", "Expires (YYYY-MM-DD)"),
             ("location", "Storage location")],
            "Add unit", lambda: self.act(add_unit, self.unit_form.values()),
            choices={"blood_group": c.BLOOD_GROUPS})
        self.unit_form.pack(fill="x")
        ttk.Button(left, text="Discard selected unit as Expired",
                   command=lambda: self.act(discard_unit, self.unit_table.selected_id())).pack(
            fill="x", pady=(8, 0))

        self.unit_table = Table(frame, sa.UNIT_HEADERS)
        self.unit_table.pack(side="left", fill="both", expand=True)

    def refresh_units(self):
        units = filter_units(
            self.s, group=self.f_group.get(), expiry=self.f_expiry.get().strip(),
            location=self.f_location.get(), status=self.f_status.get())
        self.unit_table.fill(sa.unit_rows(units))

    def clear_unit_filter(self):
        self.f_group.set("")
        self.f_status.set("")
        self.f_expiry.delete(0, "end")
        self.f_location.delete(0, "end")
        self.refresh_units()

    # --- donations, requests, reservations, issues, appointments ---

    def build_donations(self):
        frame = ttk.Frame(self.notebook, padding=6)
        self.notebook.add(frame, text="Donations, requests & issues")
        inner = ttk.Notebook(frame)
        inner.pack(fill="both", expand=True)

        # Donations
        donation_tab = ttk.Frame(inner, padding=6)
        inner.add(donation_tab, text="Record donation")
        self.donation_form = Form(
            donation_tab, "Record donation (creates units)",
            [("donation_id", "Donation ID"), ("donor_id", "Donor ID"),
             ("collected", "Collection date (YYYY-MM-DD)"),
             ("blood_group", "Blood group (blank = donor's)"), ("units", "Units collected (1-10)"),
             ("expiry", "Expiry date for units (YYYY-MM-DD)"), ("location", "Storage location"),
             ("appointment_id", "Appointment ID (optional)")],
            "Record donation", lambda: self.act(record_donation, self.donation_form.values()),
            choices={"blood_group": c.BLOOD_GROUPS})
        self.donation_form.pack(side="left", anchor="n", padx=(0, 10))
        self.donation_table = Table(donation_tab, sb.DONATION_HEADERS)
        self.donation_table.pack(side="left", fill="both", expand=True)

        # Requests
        request_tab = ttk.Frame(inner, padding=6)
        inner.add(request_tab, text="Hospital requests")
        self.request_form = Form(
            request_tab, "Record hospital request",
            [("request_id", "Request ID"), ("hospital_id", "Hospital ID"),
             ("blood_group", "Blood group"), ("units", "Units needed (1-50)"),
             ("request_date", "Request date (blank = today)"), ("priority", "Priority")],
            "Record request", lambda: self.act(record_request, self.request_form.values()),
            choices={"blood_group": c.BLOOD_GROUPS, "priority": c.PRIORITIES})
        self.request_form.pack(side="left", anchor="n", padx=(0, 10))
        self.request_table = Table(request_tab, sb.REQUEST_HEADERS)
        self.request_table.pack(side="left", fill="both", expand=True)

        # Reservations and issues
        issue_tab = ttk.Frame(inner, padding=6)
        inner.add(issue_tab, text="Reserve & issue")
        left = ttk.Frame(issue_tab)
        left.pack(side="left", anchor="n", padx=(0, 10))
        self.reserve_form = Form(
            left, "Reserve units for a request",
            [("request_id", "Request ID"), ("unit_ids", "Unit IDs (comma-separated)")],
            "Reserve units", lambda: self.act(reserve_units, self.reserve_form.values()))
        self.reserve_form.pack(fill="x", pady=(0, 10))
        self.issue_form = Form(
            left, "Process issue transaction",
            [("issue_id", "Issue ID"), ("request_id", "Request ID"),
             ("unit_ids", "Unit IDs (comma-separated)"),
             ("issue_date", "Issue date (blank = today)"), ("staff_id", "Staff ID")],
            "Issue units", lambda: self.act(issue_units, self.issue_form.values()))
        self.issue_form.pack(fill="x")
        self.issue_table = Table(issue_tab, sb.ISSUE_HEADERS)
        self.issue_table.pack(side="left", fill="both", expand=True)

        # Appointments
        appt_tab = ttk.Frame(inner, padding=6)
        inner.add(appt_tab, text="Appointments")
        self.appt_form = Form(
            appt_tab, "Schedule appointment",
            [("appointment_id", "Appointment ID"), ("donor_id", "Donor ID"),
             ("date", "Date (YYYY-MM-DD)"), ("time", "Time (HH:MM)")],
            "Schedule", lambda: self.act(schedule_appointment, self.appt_form.values()))
        self.appt_form.pack(side="left", anchor="n", padx=(0, 10))
        right = ttk.Frame(appt_tab)
        right.pack(side="left", fill="both", expand=True)
        buttons = ttk.Frame(right)
        buttons.pack(fill="x", pady=(0, 6))
        ttk.Button(buttons, text="Mark selected completed",
                   command=lambda: self.act(set_appointment_status, self.appt_table.selected_id(), "Completed")).pack(side="left")
        ttk.Button(buttons, text="Cancel selected",
                   command=lambda: self.act(set_appointment_status, self.appt_table.selected_id(), "Cancelled")).pack(side="left", padx=6)
        self.appt_table = Table(right, sb.APPOINTMENT_HEADERS)
        self.appt_table.pack(fill="both", expand=True)

    def refresh_donations(self):
        self.donation_table.fill(sb.donation_rows(self.s["donations"]))
        self.refresh_appointments_table_only()

    def refresh_requests(self):
        self.request_table.fill(sb.request_rows(self.s, self.s["requests"]))

    def refresh_issues(self):
        self.issue_table.fill(sb.issue_rows(self.s["issues"]))

    def refresh_appointments(self):
        self.refresh_appointments_table_only()

    def refresh_appointments_table_only(self):
        self.appt_table.fill(sb.appointment_rows(self.s["appointments"]))

    # --- analytics ---

    def build_analytics(self):
        frame = ttk.Frame(self.notebook, padding=6)
        self.notebook.add(frame, text="Analytics")
        top = ttk.Frame(frame)
        top.pack(fill="x", pady=(0, 8))
        ttk.Label(top, text="Show:").pack(side="left")
        self.analytics_choice = ttk.Combobox(top, values=ANALYTICS, state="readonly", width=32)
        self.analytics_choice.set(ANALYTICS[0])
        self.analytics_choice.pack(side="left", padx=6)
        ttk.Label(top, text="Days ahead (near expiry):").pack(side="left", padx=(12, 0))
        self.analytics_days = ttk.Spinbox(top, from_=0, to=365, width=6)
        self.analytics_days.set("7")
        self.analytics_days.pack(side="left", padx=6)
        ttk.Button(top, text="Show", command=self.show_analytics).pack(side="left", padx=6)
        self.analytics_table = Table(frame, ["Measure", "Value"])
        self.analytics_table.pack(fill="both", expand=True)

    def show_analytics(self):
        try:
            days = int(self.analytics_days.get())
        except ValueError:
            days = 7
        c.expire_old_units(self.s, announce=False)
        headers, rows = analytics_result(self.s, self.analytics_choice.get(), days)
        self.analytics_table.set_columns(headers)
        self.analytics_table.fill(rows)
        self.status_var.set(f"Showing: {self.analytics_choice.get()}")

    # --- reports ---

    def build_reports(self):
        frame = ttk.Frame(self.notebook, padding=12)
        self.notebook.add(frame, text="Reports")
        ttk.Label(frame, text=f"Reports are saved as text files in:\n{c.REPORT_DIR}").pack(anchor="w", pady=(0, 10))
        ttk.Button(frame, text="Overall report", command=lambda: self.report(sd.overall_report)).pack(anchor="w", pady=3)
        ttk.Button(frame, text="Blood-group stock report", command=lambda: self.report(sd.stock_report)).pack(anchor="w", pady=3)
        ttk.Button(frame, text="Monthly donation report", command=lambda: self.report(sd.monthly_report)).pack(anchor="w", pady=3)
        row = ttk.Frame(frame)
        row.pack(anchor="w", pady=3)
        ttk.Button(row, text="Near-expiry report, days ahead:",
                   command=self.near_expiry_report).pack(side="left")
        self.report_days = ttk.Spinbox(row, from_=0, to=365, width=6)
        self.report_days.set("7")
        self.report_days.pack(side="left", padx=6)

    def report(self, fn):
        c.expire_old_units(self.s, announce=False)
        fn(self.s)
        self.status_var.set(f"Report saved in {c.REPORT_DIR}")
        messagebox.showinfo("Report saved", f"Saved in:\n{c.REPORT_DIR}")

    def near_expiry_report(self):
        try:
            days = int(self.report_days.get())
        except ValueError:
            messagebox.showerror("Please check", "Days ahead must be a whole number.")
            return
        c.expire_old_units(self.s, announce=False)
        sd.write_report(f"near_expiry_{days}_days.txt", f"Units expiring within {days} day(s)",
                        [("Near-expiry units", *sc.near_expiry_rows(self.s, days))])
        self.status_var.set(f"Near-expiry report saved in {c.REPORT_DIR}")
        messagebox.showinfo("Report saved", f"Saved in:\n{c.REPORT_DIR}")


if __name__ == "__main__":
    App().mainloop()
