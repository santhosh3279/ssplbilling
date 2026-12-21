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
			"days_to_due": None,  # 0 = due today; None when late, settled or without a due date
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
			days_late = date_diff(current_date, bill.due_date)
			if days_late > 0:
				row["overdue_days"] = days_late
			else:
				row["days_to_due"] = -days_late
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


def get_payment_account(payment_type, paid_from, paid_to):
	"""Our own cash / bank account in a Payment Entry; the other end is the party account."""
	return (paid_from if payment_type == "Pay" else paid_to) or ""


def get_journal_accounts(lines, party_account, bill_side_is_credit):
	"""Accounts on the other side of a journal from the line that settles the bill.

	Empty when the journal only moves an amount within the party account.
	"""
	side = "debit" if bill_side_is_credit else "credit"
	accounts = [line.account for line in lines if flt(line.get(side)) > 0 and line.account != party_account]
	return ", ".join(dict.fromkeys(accounts))


def get_party_journal_accounts(lines, party_type, party):
	"""Accounts on the other side of a journal from one party; empty when the party nets to zero."""
	own = [line for line in lines if line.party_type == party_type and line.party == party]
	net = sum(flt(line.debit) - flt(line.credit) for line in own)
	if abs(net) <= TOLERANCE:
		return ""
	own_accounts = {line.account for line in own}
	others = [line for line in lines if line.account not in own_accounts]
	return get_journal_accounts(others, None, net < 0)


def _get_payment_accounts(names):
	"""{Payment Entry: our cash / bank account}."""
	if not names:
		return {}
	return {
		entry.name: get_payment_account(entry.payment_type, entry.paid_from, entry.paid_to)
		for entry in frappe.get_all(
			"Payment Entry",
			filters={"name": ["in", names]},
			fields=["name", "payment_type", "paid_from", "paid_to"],
			limit_page_length=0,
		)
	}


def _get_journal_lines(names):
	"""{Journal Entry: its account lines in order}."""
	lines = {}
	if not names:
		return lines
	for line in frappe.get_all(
		"Journal Entry Account",
		filters={"parent": ["in", names], "parenttype": "Journal Entry"},
		fields=["parent", "account", "party_type", "party", "debit", "credit"],
		order_by="parent, idx",
		limit_page_length=0,
	):
		lines.setdefault(line.parent, []).append(line)
	return lines


def _get_link_accounts(doc, links):
	"""{(voucher type, voucher no): account the money went to or came from}."""
	payments = _get_payment_accounts(
		[link.voucher_no for link in links if link.voucher_type == "Payment Entry"]
	)
	accounts = {("Payment Entry", name): account for name, account in payments.items()}

	journals = [link for link in links if link.voucher_type == "Journal Entry"]
	lines = _get_journal_lines([link.voucher_no for link in journals])
	is_sales = doc.doctype == "Sales Invoice"
	party_account = doc.debit_to if is_sales else doc.credit_to
	for link in journals:
		# Ledger amounts are negative when they reduce a bill: credit for sales, debit for purchase
		accounts["Journal Entry", link.voucher_no] = get_journal_accounts(
			lines.get(link.voucher_no, []), party_account, (link.signed_amount < 0) == is_sales
		)
	return accounts


def _get_linked_vouchers(doc):
	"""Vouchers allocated against the bill, from the ledger that decides its outstanding."""
	if doc.docstatus != 1:
		return []
	links = frappe.db.sql(
		"""
		SELECT voucher_type, voucher_no, MAX(posting_date) AS posting_date,
			SUM(amount_in_account_currency) AS signed_amount,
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
	accounts = _get_link_accounts(doc, links)
	return [
		{
			"voucher_type": link.voucher_type,
			"voucher_no": link.voucher_no,
			"posting_date": str(link.posting_date),
			"amount": flt(link.amount, 2),
			"account": accounts.get((link.voucher_type, link.voucher_no), ""),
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


def build_voucher_rows(outgoing, incoming):
	"""One row per payment / journal and party, with every link it has.

	`outgoing`: ledger sums of the vouchers themselves, per document they are booked against.
	`incoming`: ledger sums booked against a payment / journal, its own unlinked part included.
	A link is stored on the voucher that points at the other document, so each reference
	carries the `voucher_*` / `reference_*` pair needed to unlink it from either end.
	"""
	rows = {}
	for entry in outgoing:
		key = (entry.voucher_type, entry.voucher_no, entry.party)
		row = rows.setdefault(
			key,
			{
				"voucher_type": entry.voucher_type,
				"voucher_no": entry.voucher_no,
				"party": entry.party,
				"posting_date": str(entry.posting_date),
				"debit": 0.0,
				"credit": 0.0,
				"unlinked": 0.0,
				"references": [],
			},
		)
		row["debit" if entry.amount > 0 else "credit"] += abs(flt(entry.amount))
		if (entry.against_voucher_type, entry.against_voucher_no) != key[:2]:
			_add_reference(row, entry, entry.against_voucher_type, entry.against_voucher_no)

	for entry in incoming:
		row = rows.get((entry.against_voucher_type, entry.against_voucher_no, entry.party))
		if not row:
			continue
		row["unlinked"] += flt(entry.amount)
		if (entry.voucher_type, entry.voucher_no) != (row["voucher_type"], row["voucher_no"]):
			_add_reference(row, entry, entry.voucher_type, entry.voucher_no)

	for row in rows.values():
		debit, credit = row.pop("debit"), row.pop("credit")
		# A journal moving an amount between two bills nets to zero, so show the moved amount
		amount = max(debit, credit) if row["voucher_type"] == "Journal Entry" else abs(debit - credit)
		row["amount"] = flt(amount, 2)
		row["unlinked"] = flt(abs(row["unlinked"]), 2)
	return list(rows.values())


def _add_reference(row, entry, linked_type, linked_no):
	if abs(flt(entry.amount)) <= TOLERANCE:
		return
	row["references"].append(
		{
			"linked_type": linked_type,
			"linked_no": linked_no,
			"amount": flt(abs(entry.amount), 2),
			"voucher_type": entry.voucher_type,
			"voucher_no": entry.voucher_no,
			"reference_doctype": entry.against_voucher_type,
			"reference_name": entry.against_voucher_no,
		}
	)


def _get_ledger_sums(conditions, values):
	return frappe.db.sql(
		f"""
		SELECT voucher_type, voucher_no, against_voucher_type, against_voucher_no, party,
			MAX(posting_date) AS posting_date, SUM(amount_in_account_currency) AS amount
		FROM `tabPayment Ledger Entry`
		WHERE delinked = 0 AND company = %(company)s AND party_type = %(party_type)s AND {conditions}
		GROUP BY voucher_type, voucher_no, against_voucher_type, against_voucher_no, party
		ORDER BY posting_date DESC, voucher_no DESC, against_voucher_no
		""",
		values,
		as_dict=True,
	)


def _get_readable_vouchers(company, party_type, party, from_date, to_date):
	"""Submitted payments / journals the user may read: {(doctype, name): payment type}."""
	filters = [["docstatus", "=", 1], ["company", "=", company]]
	if from_date:
		filters.append(["posting_date", ">=", getdate(from_date)])
	if to_date:
		filters.append(["posting_date", "<=", getdate(to_date)])

	readable = {}
	if frappe.has_permission("Payment Entry", "read"):
		payment_filters = [*filters, ["party_type", "=", party_type]]
		if party:
			payment_filters.append(["party", "=", party])
		for doc in frappe.get_list(
			"Payment Entry", filters=payment_filters, fields=["name", "payment_type"], limit_page_length=0
		):
			readable["Payment Entry", doc.name] = doc.payment_type
	if frappe.has_permission("Journal Entry", "read"):
		for name in frappe.get_list("Journal Entry", filters=filters, pluck="name", limit_page_length=0):
			readable["Journal Entry", name] = ""
	return readable


@frappe.whitelist()
def get_party_vouchers(
	party_type: str,
	party: str | None = None,
	from_date: str | None = None,
	to_date: str | None = None,
	company: str | None = None,
	limit: int = 200,
):
	"""Return submitted Payment and Journal Entries of a party, newest first, with their links.

	Without `party`, entries of every party of that type are returned; both dates are then required.
	"""
	if party_type not in PARTY_DOCTYPES:
		frappe.throw("Party type must be Customer or Supplier.")
	if not party and not (from_date and to_date):
		frappe.throw("Set both From and To dates to see the entries of all parties.")
	frappe.has_permission(party_type, "read", doc=party or None, throw=True)

	name_field = PARTY_DOCTYPES[party_type][2]
	company = company or frappe.defaults.get_global_default("company")
	values = {
		"company": company,
		"party_type": party_type,
		"party": party,
		"from_date": getdate(from_date) if from_date else None,
		"to_date": getdate(to_date) if to_date else None,
		"doctypes": UNLINKABLE_DOCTYPES,
	}
	party_condition = " AND party = %(party)s" if party else ""
	date_condition = (" AND posting_date >= %(from_date)s" if from_date else "") + (
		" AND posting_date <= %(to_date)s" if to_date else ""
	)
	rows = build_voucher_rows(
		_get_ledger_sums("voucher_type IN %(doctypes)s" + party_condition + date_condition, values),
		# No dates here: an entry may be linked from one posted outside the range
		_get_ledger_sums("against_voucher_type IN %(doctypes)s" + party_condition, values),
	)

	readable = _get_readable_vouchers(company, party_type, party, from_date, to_date)
	rows = [row for row in rows if (row["voucher_type"], row["voucher_no"]) in readable]
	matched = len(rows)
	rows = rows[: min(max(cint(limit), 1), MAX_LIMIT)]

	names = dict(
		frappe.get_all(
			party_type,
			filters={"name": ["in", list({row["party"] for row in rows} | ({party} if party else set()))]},
			fields=["name", name_field],
			as_list=True,
			limit_page_length=0,
		)
	)
	payment_accounts = _get_payment_accounts(
		[row["voucher_no"] for row in rows if row["voucher_type"] == "Payment Entry"]
	)
	journal_lines = _get_journal_lines(
		list({row["voucher_no"] for row in rows if row["voucher_type"] == "Journal Entry"})
	)
	for row in rows:
		if row["voucher_type"] == "Payment Entry":
			row["account"] = payment_accounts.get(row["voucher_no"], "")
		else:
			row["account"] = get_party_journal_accounts(
				journal_lines.get(row["voucher_no"], []), party_type, row["party"]
			)
		row["party_name"] = names.get(row["party"]) or row["party"]
		row["payment_type"] = readable[row["voucher_type"], row["voucher_no"]]

	return {
		"party_name": (names.get(party) or party) if party else "",
		"company": company,
		"rows": rows,
		"matched": matched,
		"can_unlink": _can_unlink(),
	}


@frappe.whitelist(methods=["POST"])
def unlink_voucher_reference(voucher_type: str, voucher_no: str, reference_doctype: str, reference_name: str):
	"""Unlink a submitted Payment / Journal Entry from one bill, payment or journal it points at."""
	if voucher_type not in UNLINKABLE_DOCTYPES:
		frappe.throw("Only Payment Entries and Journal Entries can be unlinked.")
	if reference_doctype not in ("Sales Invoice", "Purchase Invoice", *UNLINKABLE_DOCTYPES):
		frappe.throw("This reference cannot be unlinked here.")
	if not _can_unlink():
		frappe.throw("You are not allowed to unlink payments.", frappe.PermissionError)
	# Reference first, the same lock order as unlink_bill_voucher
	reference = frappe.get_doc(reference_doctype, reference_name, for_update=True)
	reference.check_permission("read")
	voucher = frappe.get_doc(voucher_type, voucher_no, for_update=True)
	voucher.check_permission("read")
	if voucher.docstatus != 1 or reference.docstatus != 1:
		frappe.throw("Only submitted entries can be unlinked.")
	unlink_voucher(reference, voucher_type, voucher_no)
	return {"ok": True}
