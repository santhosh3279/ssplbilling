import frappe
from frappe.utils import flt

OLD_FIELDS = (
	"sales",
	"wholesale",
	"purchase",
	"store_transfer",
	"store_transfer_bill_limit",
	"wholesale_pricelist_1",
	"wholesale_pricelist_2",
	"wholesale_pricelist_3",
)
OLD_CHILD_DOCTYPES = ("Incentive Rule Series Detail", "Incentive Rule Detail")


def execute():
	"""Incentive Rule now uses Incentive Buckets (series + min / max / weightage).

	Old Series Incentives rows are grouped into buckets by their (min, max, weightage);
	the Retail / Wholesale / Purchase / Store Transfer % and Pricelist Incentives are dropped.
	"""
	if frappe.db.table_exists("Incentive Rule Series Detail"):
		old_rows = frappe.db.sql(
			"""select series, amount, max_amount, weightage from `tabIncentive Rule Series Detail`
			where parent = 'Incentive Rule' order by idx""",
			as_dict=True,
		)
		if old_rows:
			groups = {}
			for r in old_rows:
				key = (flt(r.amount), flt(r.max_amount), flt(r.weightage))
				series = (r.series or "").strip()
				if series and series not in groups.setdefault(key, []):
					groups[key].append(series)
			rule = frappe.get_single("Incentive Rule")
			if not rule.get("incentive_buckets"):
				for (lo, hi, weightage), series in groups.items():
					rule.append(
						"incentive_buckets",
						{"series": ", ".join(series), "min_amount": lo, "max_amount": hi, "weightage": weightage},
					)
				rule.flags.ignore_validate = True
				rule.flags.ignore_mandatory = True
				rule.save(ignore_permissions=True)

	frappe.db.delete("Singles", {"doctype": "Incentive Rule", "field": ["in", OLD_FIELDS]})

	for doctype in OLD_CHILD_DOCTYPES:
		if frappe.db.exists("DocType", doctype):
			frappe.delete_doc("DocType", doctype, force=True, ignore_missing=True)
		frappe.db.sql_ddl(f"drop table if exists `tab{doctype}`")
