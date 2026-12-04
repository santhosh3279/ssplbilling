# Copyright (c) 2026, SSPL and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class SSPLStockOrderSupplier(Document):
	"""A supplier whose items the Stock Based Order tab checks against their Min (safety) stock."""

	def validate(self):
		if frappe.db.exists(
			"SSPL Stock Order Supplier",
			{"supplier": self.supplier, "company": self.company, "name": ["!=", self.name]},
		):
			frappe.throw(_("{0} is already in Stock Based Order for {1}").format(self.supplier, self.company))
