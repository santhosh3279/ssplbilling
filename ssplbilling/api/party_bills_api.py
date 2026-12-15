"""Party Bills: every bill of one customer / supplier with its payment status."""

import operator
import re

import frappe
from frappe.utils import cint, date_diff, flt, getdate, today

from ssplbilling.api.modify_submitted_api import unlink_voucher

PARTY_DOCTYPES = {
	"Customer": ("Sales Invoice", "customer", "customer_name"),
	"Supplier": ("Purchase Invoice", "supplier", "supplier_name"),
}
BILL_STATUSES = ("Draft", "Unpaid", "Partly Paid", "Paid", "Return")
UNLINKABLE_DOCTYPES = ("Payment Entry", "Journal Entry")
TOLERANCE = 0.005
MAX_LIMIT = 1000
TEXT_COLUMNS = ("name", "party_name", "bill_no")
DATE_COLUMNS = ("posting_date", "due_date")
AMOUNT_COLUMNS = ("total", "paid", "outstanding")
AMOUNT_OPERATORS = {">": operator.gt, ">=": operator.ge, "<": operator.lt, "<=": operator.le}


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


def _amount_matches(value, text):
	"""`>500`, `<=500`, `100-500`, or plain digits the amount starts with."""
	text = re.sub(r"[,₹\s]", "", text)
	if text in ("", "-", *AMOUNT_OPERATORS):
		return True  # still typing
	if match := re.fullmatch(r"([<>]=?)(-?\d+\.?\d*)", text):
		return AMOUNT_OPERATORS[match[1]](flt(value, 2), float(match[2]))
	if match := re.fullmatch(r"(\d+\.?\d*)-(\d+\.?\d*)", text):
		return float(match[1]) <= flt(value, 2) <= float(match[2])
	# Returns are negative; typing the digits alone still finds them
	return f"{flt(value, 2):.2f}".startswith(text) or f"{abs(flt(value, 2)):.2f}".startswith(text)


def matches_column_filters(row, column_filters):
	"""Whether a bill row passes every filter typed under the table headings."""
	for column, text in column_filters.items():
		text = str(text or "").strip().casefold()
		if not text:
			continue
		if column in AMOUNT_COLUMNS:
			if not _amount_matches(row[column], text):
				return False
		elif column in DATE_COLUMNS:
			# Compared as shown on screen: dd/mm/yyyy
			shown = "/".join(reversed(row[column].split("-")))
			if re.sub(r"[-.]", "/", text) not in shown:
				return False
		elif column in TEXT_COLUMNS:
			value = row[column].casefold()
			if not all(word in value for word in text.split()):
				return False
		else:
			frappe.throw("Unknown column filter.")
	return True


@frappe.whitelist()
def get_party_bills(
	party_type: str,
	party: str | None = None,
	status: str | None = None,
	from_date: str | None = None,
	to_date: str | None = None,
	company: str | None = None,
	limit: int = 200,
	column_filters: str | dict | None = None,
):
	"""Return the party's bills newest first, plus count / amount / outstanding per status.

	Without `party`, bills of every party of that type are returned; both dates are then required.

	`status` narrows only the returned rows ("Pending" = Unpaid + Partly Paid); the summary
	always covers every bill in the date range that passes `column_filters` (text typed under
	the table headings, by row key). Cancelled bills are left out.
	"""
	if party_type not in PARTY_DOCTYPES:
		frappe.throw("Party type must be Customer or Supplier.")
	if status and status != "Pending" and status not in BILL_STATUSES:
		frappe.throw("Unknown bill status.")
	if not party and not (from_date and to_date):
		frappe.throw("Set both From and To dates to see the bills of all parties.")
	frappe.has_permission(party_type, "read", doc=party or None, throw=True)

	doctype, party_field, name_field = PARTY_DOCTYPES[party_type]
	company = company or frappe.defaults.get_global_default("company")

	filters = [["docstatus", "<", 2], ["company", "=", company]]
	if party:
		filters.append([party_field, "=", party])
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
		party_field,
		name_field,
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
	column_filters = frappe.parse_json(column_filters) or {}
	rows = []
	matched = 0

	for bill in bills:
		# Outstanding is kept against the rounded total; it is 0 when rounding is disabled
		total = flt(bill.rounded_total) or flt(bill.grand_total)
		bill_status = get_bill_status(bill.docstatus, bill.is_return, total, bill.outstanding_amount)
		# A draft has no ledger entries yet, so nothing is owed on it
		outstanding = 0.0 if bill_status == "Draft" else flt(bill.outstanding_amount, 2)
		row = {
			"name": bill.name,
			"party_name": bill.get(name_field) or bill.get(party_field) or "",
			"posting_date": str(bill.posting_date),
			"due_date": str(bill.due_date or ""),
			"bill_no": bill.get("bill_no") or "",
			"is_return": cint(bill.is_return),
			"status": bill_status,
			"total": flt(total, 2),
			"paid": 0.0 if bill_status == "Draft" else flt(total - outstanding, 2),
			"outstanding": outstanding,
			"overdue_days": 0,
		}
		if not matches_column_filters(row, column_filters):
			continue

		bucket = summary[bill_status]
		bucket["count"] += 1
		bucket["total"] += total
		bucket["outstanding"] += outstanding

		if bill_status not in wanted:
			continue
		matched += 1
		if len(rows) >= limit:
			continue
		if bill_status in ("Unpaid", "Partly Paid") and bill.due_date:
			row["overdue_days"] = max(date_diff(current_date, bill.due_date), 0)
		rows.append(row)

	for bucket in summary.values():
		bucket["total"] = flt(bucket["total"], 2)
		bucket["outstanding"] = flt(bucket["outstanding"], 2)

	return {
		"party_name": (frappe.db.get_value(party_type, party, name_field) or party) if party else "",
		"company": company,
		"doctype": doctype,
		"rows": rows,
		"matched": matched,
		"summary": summary,
	}


def _get_bill(doctype, name, for_update=False):
	if doctype not in ("Sales Invoice", "Purchase Invoice"):
		frappe.throw("Only Sales Invoice and Purchase Invoice are supported.")
	doc = frappe.get_doc(doctype, name, for_update=for_update)
	doc.check_permission("read")
	return doc


def _can_unlink():
	return all(frappe.has_permission("Unreconcile Payment", ptype) for ptype in ("create", "submit"))


def _get_linked_vouchers(doc):
	"""Vouchers allocated against the bill, from the ledger that decides its outstanding."""
	if doc.docstatus != 1:
		return []
	links = frappe.db.sql(
		"""
		SELECT voucher_type, voucher_no, MAX(posting_date) AS posting_date,
			ABS(SUM(amount_in_account_currency)) AS amount
		FROM `tabPayment Ledger Entry`
		WHERE delinked = 0
			AND company = %s
			AND against_voucher_type = %s
			AND against_voucher_no = %s
			AND NOT (voucher_type = %s AND voucher_no = %s)
		GROUP BY voucher_type, voucher_no
		HAVING amount > %s
		ORDER BY posting_date DESC, voucher_no DESC
		""",
		(doc.company, doc.doctype, doc.name, doc.doctype, doc.name, TOLERANCE),
		as_dict=True,
	)
	return [
		{
			"voucher_type": link.voucher_type,
			"voucher_no": link.voucher_no,
			"posting_date": str(link.posting_date),
			"amount": flt(link.amount, 2),
			# Return bills share this list but only these two can be unreconciled
			"can_unlink": link.voucher_type in UNLINKABLE_DOCTYPES,
		}
		for link in links
	]


@frappe.whitelist()
def get_bill_details(doctype: str, name: str):
	"""Return the item lines and linked payments / journals of one bill for the expanded row."""
	doc = _get_bill(doctype, name)
	return {
		"items": [
			{
				"item_code": row.item_code or "",
				"item_name": row.item_name or "",
				"qty": flt(row.qty),
				"uom": row.uom or "",
				"rate": flt(row.rate),
				"amount": flt(row.amount),
			}
			for row in doc.items
		],
		"links": _get_linked_vouchers(doc),
		"can_unlink": _can_unlink(),
	}


@frappe.whitelist(methods=["POST"])
def unlink_bill_voucher(doctype: str, name: str, voucher_type: str, voucher_no: str):
	"""Unlink one Payment / Journal Entry from a submitted bill and return the new outstanding."""
	if voucher_type not in UNLINKABLE_DOCTYPES:
		frappe.throw("Only Payment Entries and Journal Entries can be unlinked.")
	if not _can_unlink():
		frappe.throw("You are not allowed to unlink payments.", frappe.PermissionError)
	# Row lock, so two users unlinking the same entry cannot both go through
	doc = _get_bill(doctype, name, for_update=True)
	if doc.docstatus != 1:
		frappe.throw("Only submitted bills have linked payments.")
	unlink_voucher(doc, voucher_type, voucher_no)
	return {"outstanding": flt(frappe.db.get_value(doctype, name, "outstanding_amount"), 2)}
