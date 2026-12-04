# Copyright (c) 2026, SSPL and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt


class SSPLHRMS(Document):
	def validate(self):
		for field in ("full_day_percent", "mark_half_day_below_percent"):
			if not 0 <= flt(self.get(field)) <= 100:
				frappe.throw(_("{0} must be between 0 and 100").format(self.meta.get_label(field)))
		if flt(self.full_day_percent) and flt(self.mark_half_day_below_percent) > flt(self.full_day_percent):
			frappe.throw(_("Mark Half Day Below % of Shift cannot be above Full Day % of Shift"))
		if self.overtime_rate_multiplier is not None and self.overtime_rate_multiplier < 0:
			frappe.throw(_("Overtime Rate Multiplier cannot be negative"))
		if self.overtime_minimum_minutes is not None and self.overtime_minimum_minutes < 0:
			frappe.throw(_("Overtime Minimum Minutes cannot be negative"))
