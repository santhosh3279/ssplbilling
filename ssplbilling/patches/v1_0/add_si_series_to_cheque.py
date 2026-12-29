"""Standing Instructions have their own document series. A series list saved in Document Naming
Settings (a Property Setter) hides the one in the doctype, so add the SI series there too."""

import frappe

from ssplbilling.ssplbilling.doctype.sspl_cheque.sspl_cheque import SI_SERIES_PREFIX


def execute():
	setter = frappe.db.get_value(
		"Property Setter",
		{"doc_type": "SSPL Cheque", "field_name": "naming_series", "property": "options"},
		["name", "value"],
		as_dict=True,
	)
	if not setter:
		return
	options = (setter.value or "").split("\n")
	if any(o.strip().startswith(SI_SERIES_PREFIX) for o in options):
		return
	frappe.db.set_value("Property Setter", setter.name, "value", "\n".join([*options, "SI-.####"]))
	frappe.clear_cache(doctype="SSPL Cheque")
