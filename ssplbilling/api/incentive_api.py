import json

import frappe
from frappe.utils import flt


@frappe.whitelist()
def get_incentive_system(doctype, docname):
	doc = frappe.get_doc(doctype, docname)
	return [
		{
			"name": r.name,
			"employee": r.employee,
			"employee_name": frappe.db.get_value("Employee", r.employee, "employee_name") if r.employee else "",
			"role": r.role,
			"points": r.points,
		}
		for r in (doc.incentive_system or [])
	]


@frappe.whitelist()
def save_incentive_system(doctype, docname, rows):
	if isinstance(rows, str):
		rows = json.loads(rows)
	doc = frappe.get_doc(doctype, docname)
	doc.set("incentive_system", [])
	for row in rows:
		doc.append(
			"incentive_system",
			{
				"employee": row.get("employee"),
				"role": row.get("role"),
				"points": row.get("points") or 0,
			},
		)
	doc.save(ignore_permissions=True)
	frappe.db.commit()
	return [
		{
			"name": r.name,
			"employee": r.employee,
			"employee_name": frappe.db.get_value("Employee", r.employee, "employee_name") if r.employee else "",
			"role": r.role,
			"points": r.points,
		}
		for r in doc.incentive_system
	]


@frappe.whitelist()
def search_employees(query):
	return frappe.get_all(
		"Employee",
		filters=[["employee_name", "like", f"%{query}%"], ["status", "=", "Active"]],
		fields=["name", "employee_name", "designation"],
		limit=10,
	)


@frappe.whitelist()
def get_incentive_buckets():
	"""Incentive Rule buckets: series list, amount range (max 0 = no limit) and weightage %."""
	from ssplbilling.incentive_utils import split_series

	return [
		{
			"series": split_series(b.series),
			"min_amount": flt(b.min_amount),
			"max_amount": flt(b.max_amount),
			"weightage": flt(b.weightage),
		}
		for b in frappe.get_cached_doc("Incentive Rule").get("incentive_buckets") or []
	]


# Bill sources for the Incentive Entry page: (doctype, extra filters, amount field, detail field)
_BILL_SOURCES = (
	("Sales Invoice", {}, "grand_total", "customer_name"),
	("Purchase Invoice", {}, "grand_total", "supplier_name"),
	("Stock Entry", {"purpose": "Material Transfer"}, "total_outgoing_value", None),
)

# Newest unposted bills returned per naming series. Capped per series (not per doctype) so a
# busy series never crowds a quiet one out of the list.
BILLS_PER_SERIES = 100

# Only bills posted in the last BILL_DAYS days (today included) are offered for incentive entry.
BILL_DAYS = 30


@frappe.whitelist()
def get_unposted_bills(user=None, cost_center=None, with_counts=False):
	"""Submitted bills of the last BILL_DAYS days with no Invoice Incentive yet, limited to series listed in an Incentive
	Bucket that the user may access, whose amount falls in a bucket of their series.

	The bucket ranges are applied in SQL and posted bills are dropped before the per-series cap,
	so the cap counts only eligible bills.

	with_counts: return {"bills": [...], "counts": {series: pending bills}} instead of the list;
	counts are every pending bill of the series, not just the ones returned."""
	from frappe.query_builder import Criterion, Order

	from ssplbilling.api.dashboard_api import get_allowed_series
	from ssplbilling.incentive_utils import rule_series, split_series

	rule = frappe.get_doc("Incentive Rule")
	series_in_rule = rule_series(rule)
	if not series_in_rule:
		return {"bills": [], "counts": {}} if frappe.utils.cint(with_counts) else []

	posted = frappe.get_all("Invoice Incentive", filters={"docstatus": ["in", [0, 1]]}, pluck="inv_no")
	posted_set = set(filter(None, posted))

	since = frappe.utils.add_days(frappe.utils.nowdate(), -(BILL_DAYS - 1))
	bills = []
	counts = {}
	for doctype, extra, amount_field, detail_field in _BILL_SOURCES:
		allowed = get_allowed_series(doctype=doctype, user=user)
		series = series_in_rule
		if allowed.get("user_allowed_string") != "ALL":
			allowed_set = set(allowed.get("allowed_series") or [])
			series = [s for s in series if s in allowed_set]
		if not series:
			continue

		dt = frappe.qb.DocType(doctype)
		amount = dt[amount_field]

		# A bill whose amount is in no bucket of its series earns nothing — same range test as
		# incentive_utils.match_bucket: min < amount <= max, max 0 = no limit.
		ranges = []
		for bucket in rule.get("incentive_buckets") or []:
			bucket_series = [s for s in split_series(bucket.series) if s in series]
			if not bucket_series:
				continue
			cond = dt.naming_series.isin(bucket_series) & (amount > flt(bucket.min_amount))
			if flt(bucket.max_amount):
				cond = cond & (amount <= flt(bucket.max_amount))
			ranges.append(cond)
		if not ranges:
			continue

		query = (
			frappe.qb.from_(dt)
			.select(dt.name, dt.posting_date.as_("date"), amount.as_("amount"), dt.naming_series)
			.where(dt.docstatus == 1)
			.where(dt.posting_date >= since)
			.where(Criterion.any(ranges))
			.orderby(dt.posting_date, order=Order.desc)
			.orderby(dt.name, order=Order.desc)
		)
		for field, value in extra.items():
			query = query.where(dt[field] == value)
		if cost_center and doctype != "Stock Entry":
			query = query.where(dt.cost_center == cost_center)
		if detail_field:
			query = query.select(dt[detail_field].as_("detail"))

		per_series = {}
		for bill in query.run(as_dict=True):
			if bill.name in posted_set:
				continue
			counts[bill.naming_series] = counts.get(bill.naming_series, 0) + 1
			count = per_series.get(bill.naming_series, 0)
			if count >= BILLS_PER_SERIES:
				continue
			per_series[bill.naming_series] = count + 1
			bills.append(
				{
					"name": bill.name,
					"doctype": doctype,
					"naming_series": bill.naming_series,
					"date": str(bill.date),
					"amount": float(bill.amount or 0),
					"detail": (bill.get("detail") or "") if detail_field else "Material Transfer",
				}
			)

	bills.sort(key=lambda x: x["date"], reverse=True)
	if frappe.utils.cint(with_counts):
		return {"bills": bills, "counts": counts}
	return bills


@frappe.whitelist()
def calculate_bill_incentive(doctype, name):
	from ssplbilling.incentive_utils import _get_percentage, _get_amount
	doc = frappe.get_doc(doctype, name)
	rule = frappe.get_single("Incentive Rule")
	percentage = _get_percentage(doc, rule)
	amount = _get_amount(doc)
	
	total_points = 0.0
	if percentage and amount:
		total_points = (float(percentage) / 100.0) * float(amount)
		
	return {
		"doctype": doctype,
		"name": name,
		"amount": float(amount or 0),
		"percentage": float(percentage or 0),
		"total_points": float(total_points)
	}



@frappe.whitelist()
def get_incentive_series():
	"""Naming series of Sales Invoice, Purchase Invoice and Stock Entry for the Incentive Rule series picker."""
	series = []
	for doctype in ("Sales Invoice", "Purchase Invoice", "Stock Entry"):
		field = frappe.get_meta(doctype).get_field("naming_series")
		options = (field.options or "").split("\n") if field else []
		used = frappe.get_all(doctype, distinct=True, pluck="naming_series")
		for value in [*options, *used]:
			value = (value or "").strip()
			if value and value not in series:
				series.append(value)
	return series
