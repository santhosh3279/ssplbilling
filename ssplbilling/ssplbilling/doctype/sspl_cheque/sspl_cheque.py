# Copyright (c) 2026, SSPL and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from frappe.utils import money_in_words

PRINT_NAME_FIELDS = {
	"Customer": "customer_print_name",
	"Supplier": "supplier_print_name",
}


SI_SERIES_PREFIX = "SI-"  # series starting with this are for Standing Instructions, the rest for cheques


class SSPLCheque(Document):
	def before_insert(self):
		self.set_naming_series()

	def set_naming_series(self):
		"""Use the first series meant for this instrument type; keep a matching one already chosen."""
		is_si = self.instrument_type == "SI"

		def fits(series):
			return bool(series) and series.startswith(SI_SERIES_PREFIX) == is_si

		if fits(self.naming_series):
			return
		options = [o.strip() for o in self.meta.get_naming_series_options()]
		self.naming_series = next((o for o in options if fits(o)), None)
		if not self.naming_series:
			frappe.throw(
				f"Add a series {'starting with' if is_si else 'not starting with'} '{SI_SERIES_PREFIX}' "
				"for SSPL Cheque in Document Naming Settings"
			)

	def validate(self):
		if self.amount:
			self.amount_in_words = money_in_words(self.amount, "INR")
		else:
			self.amount_in_words = ""
		self.set_print_name()

	def set_print_name(self):
		"""Copy the party's print name; leave empty when the party doctype has no such field."""
		fieldname = PRINT_NAME_FIELDS.get(self.party_type)
		if not (fieldname and self.party and frappe.get_meta(self.party_type).has_field(fieldname)):
			self.print_name = ""
			return
		self.print_name = frappe.db.get_value(self.party_type, self.party, fieldname) or ""
