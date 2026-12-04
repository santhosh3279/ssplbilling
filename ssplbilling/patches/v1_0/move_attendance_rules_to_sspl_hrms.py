"""Auto Checkin Hours moved from eSSL Sync Settings to SSPL HRMS. The old value is
still a row in tabSingles (removing a field from a Single leaves it behind), so it is
copied over and then dropped.

Mark Half Day Below Hours became Mark Half Day Below % of Shift in SSPL HRMS. An hours
threshold has no single percent equivalent (shifts differ), so it is dropped, not
copied: the new setting starts at 0 (off) and is set by hand."""

import frappe

FIELDS = ("mark_half_day_below_hours", "auto_checkin_hours")
COPIED = ("auto_checkin_hours",)
OLD = "eSSL Sync Settings"
NEW = "SSPL HRMS"


def execute():
	singles = frappe.qb.DocType("Singles")
	rows = (
		frappe.qb.from_(singles)
		.select(singles.field, singles.value)
		.where((singles.doctype == OLD) & singles.field.isin(FIELDS))
	).run(as_dict=True)
	for row in rows:
		if row.field in COPIED and row.value not in (None, ""):
			frappe.db.set_single_value(NEW, row.field, row.value)
	frappe.qb.from_(singles).delete().where((singles.doctype == OLD) & singles.field.isin(FIELDS)).run()
	frappe.clear_cache(doctype=OLD)
	frappe.clear_cache(doctype=NEW)
