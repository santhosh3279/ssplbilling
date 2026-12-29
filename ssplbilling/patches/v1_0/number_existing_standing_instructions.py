"""Give Standing Instructions saved before the SI No field existed a number, oldest first."""

import frappe

from ssplbilling.ssplbilling.doctype.sspl_cheque.sspl_cheque import next_si_no


def execute():
	names = frappe.get_all(
		"SSPL Cheque",
		filters={"instrument_type": "SI", "si_no": ["is", "not set"]},
		pluck="name",
		order_by="creation asc, name asc",
	)
	for name in names:
		frappe.db.set_value("SSPL Cheque", name, "si_no", next_si_no(), update_modified=False)
