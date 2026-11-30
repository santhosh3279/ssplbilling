# Copyright (c) 2026, SSPL and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document


class SSPLEmployeeShift(Document):
	def validate(self):
		duplicate = frappe.db.exists(
			"SSPL Employee Shift",
			{"employee": self.employee, "shift_type": self.shift_type, "name": ("!=", self.name)},
		)
		if duplicate:
			frappe.throw(f"{self.employee_name or self.employee} already has shift {self.shift_type}")
