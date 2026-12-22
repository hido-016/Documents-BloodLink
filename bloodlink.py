"""
BloodLink - Blood Bank Donor & Inventory Management System

Main program. Open this file in Python IDLE and press F5.
Keep all the BloodLink .py files in the same folder:
  common.py     shared rules, validation and storage
  section_a.py  donors, hospitals, blood inventory
  section_b.py  appointments, donations, requests, issues
  section_c.py  analytics
  section_d.py  reports and data saving/loading

Records are saved to donors.csv, hospitals.csv and bloodlink_data.json.
This is a record-management simulation. It makes no clinical compatibility
or donor eligibility decisions.
"""

from common import expire_old_units, load_all, save_all, show_menu
import section_a
import section_b
import section_c
import section_d


def main():
    state = load_all()
    expire_old_units(state, announce=False)
    print("Welcome to BloodLink - Blood Bank Donor & Inventory Management")
    while True:
        choice = show_menu("Main menu", [
            "Donors",
            "Hospitals",
            "Blood inventory",
            "Donations, requests & issues",
            "Analytics",
            "Reports & data",
        ], "Exit")
        if choice == 0:
            save_all(state)
            print("Data saved. Goodbye.")
            break
        if choice == 1:
            section_a.donors_menu(state)
        elif choice == 2:
            section_a.hospitals_menu(state)
        elif choice == 3:
            section_a.inventory_menu(state)
        elif choice == 4:
            section_b.donations_menu(state)
        elif choice == 5:
            section_c.analytics_menu(state)
        elif choice == 6:
            section_d.data_menu(state)


if __name__ == "__main__":
    main()
