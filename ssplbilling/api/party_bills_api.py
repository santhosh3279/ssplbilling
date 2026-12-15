"""Party Bills: every bill of one customer / supplier with its payment status."""

import frappe
from frappe.utils import cint, date_diff, flt, getdate, today

PARTY_DOCTYPES = {
	"Customer": ("Sales Invoice", "customer", "customer_name"),
	"Supplier": ("Purchase Invoice", "supplier", "supplier_name"),
}
BILL_STATUSES = ("Draft", "Unpaid", "Partly Paid", "Paid", "Return")
TOLERANCE = 0.005
MAX_LIMIT = 1000


def get_bill_status(docstatus, is_return, total, outstanding):
	"""Payment status from the amounts. ERPNext's own `status` is not used because "Overdue"
	hides whether a bill is partly paid."""
	if cint(docstatus) == 0:
		return "Draft"
	if cint(is_return):
		return "Return"
	if flt(outstanding) <= TOLERANCE:
		return "Paid"
	if flt(outstanding) < flt(total) - TOLERANCE:
		return "Partly Paid"
	return "Unpaid"


@frappe.whitelist()
def get_party_bills(
	party_type: str,
	party: str,
	status: str | None = None,
	from_date: str | None = None,
	to_date: str | None = None,
	company: str | None = None,
	limit: int = 200,
):
	"""Return the party's bills newest first, plus count / amount / outstanding per status.

	`status` narrows only the returned rows ("Pending" = Unpaid + Partly Paid); the summary
	always covers every bill in the date range. Cancelled bills are left out.
	"""
	if party_type not in PARTY_DOCTYPES:
		frappe.throw("Party type must be Customer or Supplier.")
	if status and status != "Pending" and status not in BILL_STATUSES:
		frappe.throw("Unknown bill status.")
	frappe.has_permission(party_type, "read", doc=party, throw=True)

	doctype, party_field, name_field = PARTY_DOCTYPES[party_type]
	company = company or frappe.defaults.get_global_default("company")

	filters = [[party_field, "=", party], ["docstatus", "<", 2], ["company", "=", company]]
	if from_date:
		filters.append(["posting_date", ">=", getdate(from_date)])
	if to_date:
		filters.append(["posting_date", "<=", getdate(to_date)])

	fields = [
		"name",
		"posting_date",
		"due_date",
		"docstatus",
		"is_return",
		"grand_total",
		"rounded_total",
		"outstanding_amount",
	]
	if doctype == "Purchase Invoice":
		fields.append("bill_no")

	# get_list keeps the user's own document permissions
	bills = frappe.get_list(
		doctype,
		filters=filters,
		fields=fields,
		order_by="posting_date desc, creation desc",
		limit_page_length=0,
	)

	summary = {key: {"count": 0, "total": 0.0, "outstanding": 0.0} for key in BILL_STATUSES}
	wanted = {"Unpaid", "Partly Paid"} if status == "Pending" else {status} if status else set(BILL_STATUSES)
	limit = min(max(cint(limit), 1), MAX_LIMIT)
	current_date = today()
	rows = []
	matched = 0

	for bill in bills:
		# Outstanding is kept against the rounded total; it is 0 when rounding is disabled
		total = flt(bill.rounded_total) or flt(bill.grand_total)
		bill_status = get_bill_status(bill.docstatus, bill.is_return, total, bill.outstanding_amount)
		# A draft has no ledger entries yet, so nothing is owed on it
		outstanding = 0.0 if bill_status == "Draft" else flt(bill.outstanding_amount, 2)

		bucket = summary[bill_status]
		bucket["count"] += 1
		bucket["total"] += total
		bucket["outstanding"] += outstanding

		if bill_status not in wanted:
			continue
		matched += 1
		if len(rows) >= limit:
			continue
		overdue_days = 0
		if bill_status in ("Unpaid", "Partly Paid") and bill.due_date:
			overdue_days = max(date_diff(current_date, bill.due_date), 0)
		rows.append(
			{
				"name": bill.name,
				"posting_date": str(bill.posting_date),
				"due_date": str(bill.due_date or ""),
				"bill_no": bill.get("bill_no") or "",
				"is_return": cint(bill.is_return),
				"status": bill_status,
				"total": flt(total, 2),
				"paid": 0.0 if bill_status == "Draft" else flt(total - outstanding, 2),
				"outstanding": outstanding,
				"overdue_days": overdue_days,
			}
		)

	for bucket in summary.values():
		bucket["total"] = flt(bucket["total"], 2)
		bucket["outstanding"] = flt(bucket["outstanding"], 2)

	return {
		"party_name": frappe.db.get_value(party_type, party, name_field) or party,
		"company": company,
		"doctype": doctype,
		"rows": rows,
		"matched": matched,
		"summary": summary,
	}


@frappe.whitelist()
def get_bill_items(doctype: str, name: str):
	"""Return the item lines of one bill for the expanded row."""
	if doctype not in ("Sales Invoice", "Purchase Invoice"):
		frappe.throw("Only Sales Invoice and Purchase Invoice are supported.")
	doc = frappe.get_doc(doctype, name)
	doc.check_permission("read")
	return [
		{
			"item_code": row.item_code or "",
			"item_name": row.item_name or "",
			"qty": flt(row.qty),
			"uom": row.uom or "",
			"rate": flt(row.rate),
			"amount": flt(row.amount),
		}
		for row in doc.items
	]
