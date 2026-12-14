# Copyright (c) 2026, Sundaram and Sons Private Ltd and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class SupplierAgreedRate(Document):
	"""The net rate (after discount, per stock UOM) agreed with a supplier for an item.

	The Purchase Invoice screen marks a bill row red when the billed net rate is above it, so
	a supplier who bills more and sends a credit note later is caught on every bill."""

	def validate(self):
		if (self.rate or 0) <= 0:
			frappe.throw(_("Agreed Rate must be more than zero."))
		duplicate = frappe.db.get_value(
			"Supplier Agreed Rate",
			{"supplier": self.supplier, "item_code": self.item_code, "name": ["!=", self.name]},
		)
		if duplicate:
			frappe.throw(
				_("An agreed rate for {0} from {1} already exists: {2}").format(
					self.item_code, self.supplier, duplicate
				)
			)
