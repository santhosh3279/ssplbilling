"""SSPL Employee Shift used to hold only the extra shifts, with the Shift Assignment as
the main one. It now holds every shift an employee works, all equal, so the assigned
shift is added to each saved list that leaves it out."""

import frappe


def execute():
	if not frappe.db.table_exists("SSPL Employee Shift"):
		return
	employees = set(frappe.get_all("SSPL Employee Shift", pluck="employee"))
	for employee in employees:
		assigned = frappe.db.get_value(
			"Shift Assignment",
			{"employee": employee, "status": "Active", "docstatus": 1},
			"shift_type",
			order_by="start_date desc",
		)
		if not assigned:
			continue
		if frappe.db.exists("SSPL Employee Shift", {"employee": employee, "shift_type": assigned}):
			continue
		frappe.get_doc({"doctype": "SSPL Employee Shift", "employee": employee, "shift_type": assigned}).insert(
			ignore_permissions=True
		)
