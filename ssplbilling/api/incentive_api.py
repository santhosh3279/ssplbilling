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


@frappe.whitelist()
def get_unposted_bills(user=None, cost_center=None):
	"""Submitted bills with no Invoice Incentive yet, limited to series listed in an Incentive
	Bucket that the user may access, whose amount falls in a bucket of their series."""
	from ssplbilling.api.dashboard_api import get_allowed_series
	from ssplbilling.incentive_utils import match_bucket, rule_series

	rule = frappe.get_doc("Incentive Rule")
	series_in_rule = rule_series(rule)
	if not series_in_rule:
		return []

	posted = frappe.get_all("Invoice Incentive", filters={"docstatus": ["in", [0, 1]]}, pluck="inv_no")
	posted_set = set(filter(None, posted))

	bills = []
	for doctype, extra, amount_field, detail_field in _BILL_SOURCES:
		allowed = get_allowed_series(doctype=doctype, user=user)
		series = series_in_rule
		if allowed.get("user_allowed_string") != "ALL":
			allowed_set = set(allowed.get("allowed_series") or [])
			series = [s for s in series if s in allowed_set]
		if not series:
			continue

		filters = {"docstatus": 1, "naming_series": ["in", series], **extra}
		if cost_center and doctype != "Stock Entry":
			filters["cost_center"] = cost_center
		fields = ["name", "posting_date as date", f"{amount_field} as amount", "naming_series"]
		if detail_field:
			fields.append(f"{detail_field} as detail")

		for bill in frappe.get_all(doctype, filters=filters, fields=fields, order_by="posting_date desc", limit=100):
			if bill.name in posted_set:
				continue
			# A bill whose amount is in no bucket of its series earns nothing — skip it
			_listed, bucket = match_bucket(rule, bill.naming_series, bill.amount)
			if not bucket:
				continue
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
