"""Mark Half Day Below Hours and Auto Checkin Hours moved from eSSL Sync Settings to
SSPL HRMS. The old values are still rows in tabSingles (removing a field from a Single
leaves them behind), so they are copied over and then dropped."""

import frappe

FIELDS = ("mark_half_day_below_hours", "auto_checkin_hours")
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
		if row.value not in (None, ""):
			frappe.db.set_single_value(NEW, row.field, row.value)
	frappe.qb.from_(singles).delete().where((singles.doctype == OLD) & singles.field.isin(FIELDS)).run()
	frappe.clear_cache(doctype=OLD)
	frappe.clear_cache(doctype=NEW)
