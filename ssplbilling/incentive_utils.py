import frappe
from frappe.utils import flt

from ssplbilling.api.ledger_sync import queue_ledger_update


def calculate_incentive_points(doc, method=None):
	"""Calculate and persist points in Incentive System child table on submit."""
	if not getattr(doc, "incentive_system", None):
		return

	rows = doc.incentive_system
	n = len(rows)
	if n == 0:
		return

	rule = frappe.get_single("Incentive Rule")
	
	ref_doc = doc
	if doc.doctype == "Invoice Incentive":
		ref_doctype = None
		if frappe.db.exists("Sales Invoice", doc.inv_no):
			ref_doctype = "Sales Invoice"
		elif frappe.db.exists("Purchase Invoice", doc.inv_no):
			ref_doctype = "Purchase Invoice"
		elif frappe.db.exists("Stock Entry", doc.inv_no):
			ref_doctype = "Stock Entry"
		
		if ref_doctype:
			ref_doc = frappe.get_doc(ref_doctype, doc.inv_no)
		else:
			return

	percentage = _get_percentage(ref_doc, rule)

	if not percentage:
		return

	amount = _get_amount(ref_doc)
	if not amount:
		return

	total_points = flt(percentage) / 100 * flt(amount)

	biller_row = next((r for r in rows if r.role == "Biller"), None)

	if biller_row and n > 1:
		biller_points = flt(total_points / (2 * n), 2)
		remaining = total_points - biller_points
		others_each = flt(remaining / (n - 1), 2)

		for row in rows:
			points = biller_points if row.role == "Biller" else others_each
			row.points = points
			frappe.db.set_value("Incentive System", row.name, "points", points)
	else:
		per_person = flt(total_points / n, 2)
		for row in rows:
			row.points = per_person
			frappe.db.set_value("Incentive System", row.name, "points", per_person)

	_update_employee_totals(doc, multiplier=1)


def cancel_linked_invoice_incentives(doc, method=None):
	"""Cancel submitted Invoice Incentive entries linked to a cancelled bill.

	Hooked to on_cancel of Sales Invoice, Purchase Invoice and Stock Entry.
	Cancelling the Invoice Incentive fires its own on_cancel hook
	(reverse_incentive_points), which rolls back employee totals.
	"""
	entries = frappe.get_all(
		"Invoice Incentive",
		filters={"inv_no": doc.name, "docstatus": 1},
		pluck="name",
	)
	for name in entries:
		incentive = frappe.get_doc("Invoice Incentive", name)
		incentive.flags.ignore_permissions = True
		incentive.cancel()


def reverse_incentive_points(doc, method=None):
	"""Reverse employee incentive totals on document cancellation."""
	if not getattr(doc, "incentive_system", None):
		return
	if not doc.incentive_system:
		return
	_update_employee_totals(doc, multiplier=-1)


def _update_employee_totals(doc, multiplier):
	"""Add or subtract points from each employee's total and recompute balance."""
	for row in doc.incentive_system:
		if not row.employee or not flt(row.points):
			continue

		current = frappe.db.get_value(
			"Employee", row.employee, ["total_incentive", "redeemed_incentive"], as_dict=True
		)
		if not current:
			continue

		new_total = flt(current.total_incentive) + multiplier * flt(row.points)
		new_balance = new_total - flt(current.redeemed_incentive)

		frappe.db.set_value(
			"Employee",
			row.employee,
			{"total_incentive": flt(new_total, 2), "balance_incentive": flt(new_balance, 2)},
		)
		# set_value skips Employee hooks; refresh the cached ledger row (balance_incentive).
		queue_ledger_update([row.employee])


def split_series(value):
	"""Series names of an Incentive Bucket's comma / newline separated Series field."""
	parts = (value or "").replace("\n", ",").split(",")
	return [p.strip() for p in parts if p.strip()]


def rule_series(rule):
	"""Every naming series listed in any Incentive Bucket, in order."""
	series = []
	for bucket in rule.get("incentive_buckets") or []:
		for value in split_series(bucket.series):
			if value not in series:
				series.append(value)
	return series


def match_bucket(rule, series, amount):
	"""Return (listed, bucket) for a bill's series and amount.

	listed: the series appears in at least one Incentive Bucket.
	bucket: the bucket listing the series whose range holds the amount
	(min < amount <= max; max 0 = no limit), else None.
	"""
	series = (series or "").strip()
	amount = flt(amount)
	listed = False
	if not series:
		return listed, None
	for bucket in rule.get("incentive_buckets") or []:
		if series not in split_series(bucket.series):
			continue
		listed = True
		if amount > flt(bucket.min_amount) and (not flt(bucket.max_amount) or amount <= flt(bucket.max_amount)):
			return True, bucket
	return listed, None


def _get_percentage(doc, rule):
	"""Weightage % of the Incentive Bucket matching the bill's series and amount, else None."""
	_listed, bucket = match_bucket(rule, doc.get("naming_series"), _get_amount(doc))
	if bucket and flt(bucket.weightage):
		return flt(bucket.weightage)
	return None


def _get_amount(doc):
	doctype = doc.doctype
	if doctype in ("Sales Invoice", "Purchase Invoice"):
		return doc.grand_total
	if doctype == "Stock Entry":
		return doc.total_amount or doc.total_outgoing_value
	return None


INCENTIVE_BILL_DOCTYPES = ("Sales Invoice", "Purchase Invoice", "Stock Entry")


def publish_incentive_bills_update(doc, method=None):
	"""Doc event: tell open Incentive Entry pages to reload their unposted-bills list.

	Fires when a bill in an Incentive Rule series is submitted or cancelled, and when an
	Invoice Incentive is created, submitted, cancelled or deleted (a draft already hides its
	bill). Bills outside every bucket series are skipped — they never appear on the page."""
	if not doc or not doc.name:
		return

	if doc.doctype in INCENTIVE_BILL_DOCTYPES:
		if doc.doctype == "Stock Entry" and doc.get("purpose") != "Material Transfer":
			return
		series = doc.get("naming_series")
		if not series or series not in rule_series(frappe.get_cached_doc("Incentive Rule")):
			return
		inv_no = doc.name
	else:
		inv_no = doc.get("inv_no")

	frappe.publish_realtime(
		"incentive_bills_update",
		{"doctype": doc.doctype, "name": doc.name, "inv_no": inv_no, "event": method},
		after_commit=True,
	)
