# Copyright (c) 2026, SSPL and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class SSPLHRMS(Document):
	def validate(self):
		if self.overtime_rate_multiplier is not None and self.overtime_rate_multiplier < 0:
			frappe.throw(_("Overtime Rate Multiplier cannot be negative"))
		if self.overtime_minimum_minutes is not None and self.overtime_minimum_minutes < 0:
			frappe.throw(_("Overtime Minimum Minutes cannot be negative"))
