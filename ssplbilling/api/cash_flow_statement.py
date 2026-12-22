"""Cash Flow Statement (direct method) built from the General Ledger.

Every voucher that moves cash balances, so credit minus debit of its other-side
entries equals the cash it brought in. Placing those entries on statement lines by
account therefore always adds up to the change in cash.
"""

import re

import frappe
from frappe.utils import cint, flt

from ssplbilling.api.cheque_api import ISSUED_ACCOUNT, RECEIVED_ACCOUNT
from ssplbilling.api.reports_api import _check_revenue_expense_access

PAGE_SIZE = 100
EXPORT_PAGE_SIZE = 10000
OPENING_LINE = "opening"
# Vouchers that also post to Temporary Accounts bring in opening balances. They are kept
# whole on their own line, as their loan or supplier entries are not cash flows.
_OPENING_SQL = "(leg.voucher_type, leg.voucher_no) IN %(opening_vouchers)s"
# Shown gross: credits as "<line>_in", debits as "<line>_out".
GROSS_LINES = ("fixed_assets", "investments", "borrowings")

EMPLOYEE_ACCOUNT = re.compile(
	r"\b(salary|salaries|wages?|esi|epf|pf|provident|bonus|staff|employees?)\b", re.IGNORECASE
)
TAX_ACCOUNT = re.compile(r"\b(gst|tax|taxes)\b", re.IGNORECASE)
INTEREST_ACCOUNT = re.compile(r"\binterest\b", re.IGNORECASE)


@frappe.whitelist()
def get_cash_flow_statement(company, from_date, to_date, previous_from, previous_to):
	"""Statement amounts per line and account, plus cash balances, for two periods."""
	_check_revenue_expense_access(company, from_date, to_date)
	_check_revenue_expense_access(company, previous_from, previous_to)
	context = _get_context(company)
	params = {
		**context.params,
		"from_date": from_date,
		"to_date": to_date,
		"previous_from": previous_from,
		"previous_to": previous_to,
	}
	totals = {}
	for period, start, end in (
		("current", from_date, to_date),
		("previous", previous_from, previous_to),
	):
		rows = frappe.db.sql(
			f"""SELECT IF({_OPENING_SQL}, '', leg.account) AS account,
				IF({_OPENING_SQL}, '', COALESCE(leg.party_type, '')) AS party_type,
				SUM(leg.credit) AS credit, SUM(leg.debit) AS debit
			{_entries_sql()}
			GROUP BY 1, 2""",
			{**params, "start_date": start, "end_date": end},
			as_dict=True,
		)
		for row in rows:
			for line, amount in _split_amount(_line_for(context, row), row.credit, row.debit):
				entry = totals.setdefault(
					(line, row.account),
					{"line": line, "account": row.account, "current": 0, "previous": 0},
				)
				entry[period] += amount

	balances = frappe.db.sql(
		f"""SELECT gle.account,
			SUM(IF(gle.posting_date < %(from_date)s, gle.debit - gle.credit, 0)) AS opening,
			SUM(IF(gle.posting_date <= %(to_date)s, gle.debit - gle.credit, 0)) AS closing,
			SUM(IF(gle.posting_date < %(previous_from)s, gle.debit - gle.credit, 0)) AS previous_opening,
			SUM(IF(gle.posting_date <= %(previous_to)s, gle.debit - gle.credit, 0)) AS previous_closing
		FROM `tabGL Entry` gle
		WHERE gle.company = %(company)s AND gle.is_cancelled = 0 AND gle.account IN %(cash_accounts)s
			AND gle.posting_date <= GREATEST(%(to_date)s, %(previous_to)s) AND {_included_voucher_sql()}
		GROUP BY gle.account ORDER BY gle.account""",
		params,
		as_dict=True,
	)
	for row in balances:
		row.account_type = context.accounts[row.account].account_type
		for field in ("opening", "closing", "previous_opening", "previous_closing"):
			row[field] = flt(row[field], 2)
	return {
		"lines": [
			{**row, "current": flt(row["current"], 2), "previous": flt(row["previous"], 2)}
			for row in totals.values()
		],
		"balances": balances,
	}


@frappe.whitelist()
def get_cash_flow_vouchers(company, from_date, to_date, line=None, account=None, start=0):
	"""One page of ledger entries: those behind one account of a line, or all of them for export."""
	_check_revenue_expense_access(company, from_date, to_date)
	context = _get_context(company)
	page_size = PAGE_SIZE if line else EXPORT_PAGE_SIZE
	params = {
		**context.params,
		"start_date": from_date,
		"end_date": to_date,
		"account": account,
		"start": max(0, cint(start)),
		"limit": page_size + 1,
	}
	source, condition = _entries_sql(), ""
	if line:
		# Few entries are wanted, so start from them instead of from all cash vouchers.
		source = _matching_entries_sql()
	if line == OPENING_LINE:
		condition = f"AND {_OPENING_SQL}"
	elif line:
		if account not in context.accounts:
			frappe.throw("Select an account belonging to the company")
		condition = f"AND NOT {_OPENING_SQL} AND leg.account = %(account)s"
		if line.endswith("_in"):
			condition += " AND leg.credit != 0"
		elif line.endswith("_out"):
			condition += " AND leg.debit != 0"
		if _is_payable(context.accounts[account]):
			operator = "=" if line == "employees" else "!="
			condition += f" AND COALESCE(leg.party_type, '') {operator} 'Employee'"
	rows = frappe.db.sql(
		f"""SELECT leg.name, leg.posting_date, leg.voucher_type, leg.voucher_no, leg.account,
			leg.party_type, leg.party, leg.against, leg.cost_center, leg.remarks, leg.credit, leg.debit,
			{_OPENING_SQL} AS is_opening
		{source}
		{condition}
		ORDER BY leg.posting_date, leg.creation, leg.name LIMIT %(limit)s OFFSET %(start)s""",
		params,
		as_dict=True,
	)
	entries = []
	for row in rows[:page_size]:
		row.line = OPENING_LINE if row.is_opening else _line_for(context, row)
		if row.line in GROSS_LINES:
			row.line += "_in" if row.credit else "_out"
		row.amount = flt(flt(row.credit) - flt(row.debit), 2)
		for field in ("credit", "debit", "is_opening", "party_type"):
			row.pop(field)
		entries.append(row)
	return {"entries": entries, "has_more": len(rows) > page_size}


def classify_account(account, groups, party_type=""):
	"""Statement line of an other-side account. `groups` are its parent group names.

	Groups decide before account_type, which is unreliable on hand-made accounts.
	"""
	name = account.account_name
	groups = [group.lower() for group in groups]

	def under(text):
		return any(text in group for group in groups)

	if name == RECEIVED_ACCOUNT:
		return "customers"
	if name == ISSUED_ACCOUNT:
		return "suppliers"
	if party_type == "Employee":
		return "employees"
	if _is_payable(account):
		return "suppliers"
	if account.account_type == "Receivable":
		return "customers"
	if account.root_type == "Asset":
		if under("bank accounts") or under("cash in hand"):
			return "other_bank"
		if under("fixed assets"):
			return "fixed_assets"
		if under("investments"):
			return "investments"
		if under("loans and advances") or under("deposits"):
			return "loans_given"
		if under("tax assets"):
			return "taxes"
		# UPI / card collections reach the bank from here
		return "customers" if under("upi") else "other_operating"
	if account.root_type == "Income":
		return "interest_received" if INTEREST_ACCOUNT.search(name) else "other_income"
	if INTEREST_ACCOUNT.search(name) or under("interest payments"):
		return "interest_paid"
	if under("loans"):
		return "borrowings"
	if account.root_type == "Equity" or under("capital account"):
		return "capital"
	if under("duties and taxes") or TAX_ACCOUNT.search(name):
		return "taxes"
	if account.root_type == "Expense":
		return "employees" if EMPLOYEE_ACCOUNT.search(name) else "expenses"
	return "other_operating"


def _is_payable(account):
	return account.account_type == "Payable"


def _line_for(context, row):
	if not row.account:
		return OPENING_LINE
	account = context.accounts[row.account]
	return classify_account(account, _group_names(context, account), row.party_type or "")


def _group_names(context, account):
	names = []
	parent = context.accounts.get(account.parent_account)
	while parent:
		names.append(parent.account_name)
		parent = context.accounts.get(parent.parent_account)
	return names


def _split_amount(line, credit, debit):
	if line in GROSS_LINES:
		return [
			(f"{line}_{side}", amount)
			for side, amount in (("in", flt(credit)), ("out", -flt(debit)))
			if amount
		]
	return [(line, flt(credit) - flt(debit))]


def _get_context(company):
	"""Accounts of the company and the query parameters that say what counts as cash."""
	accounts = {
		account.name: account
		for account in frappe.get_all(
			"Account",
			filters={"company": company},
			fields=["name", "account_name", "parent_account", "root_type", "account_type", "is_group"],
		)
	}
	context = frappe._dict(accounts=accounts)
	leaves = [account for account in accounts.values() if not account.is_group]
	cash = [
		account.name
		for account in leaves
		if account.account_type in ("Cash", "Bank")
		and account.account_name not in (RECEIVED_ACCOUNT, ISSUED_ACCOUNT)
	]
	opening = [
		account.name
		for account in leaves
		if "Temporary Accounts" in _group_names(context, account)
	]
	opening_vouchers = frappe.db.sql(
		"""SELECT DISTINCT voucher_type, voucher_no FROM `tabGL Entry`
		WHERE company = %(company)s AND is_cancelled = 0 AND account IN %(accounts)s""",
		{"company": company, "accounts": opening or [""]},
	)
	# Pending cheques are not cash yet: the same rule as
	# reports_api._cashflow_cleared_cheque_condition, resolved once instead of per entry.
	pending = frappe.db.sql(
		"""SELECT payment_entry, clearance_entry FROM `tabSSPL Cheque`
		WHERE company = %s AND (status != 'Cleared' OR clearance_date IS NULL)""",
		company,
	)
	uncleared = frappe.db.sql_list(
		"""SELECT pe.name FROM `tabPayment Entry` pe
		WHERE pe.company = %(company)s AND LOWER(pe.mode_of_payment) LIKE '%%cheque%%'
			AND pe.clearance_date IS NULL
			AND NOT EXISTS (
				SELECT 1 FROM `tabSSPL Cheque` cheque
				WHERE cheque.company = %(company)s AND cheque.payment_entry = pe.name
					AND cheque.status = 'Cleared' AND cheque.clearance_date IS NOT NULL
			)""",
		{"company": company},
	)
	# An empty IN () is invalid SQL
	context.params = {
		"company": company,
		"cash_accounts": cash or [""],
		"opening_vouchers": opening_vouchers or (("", ""),),
		"excluded_payments": [row[0] for row in pending if row[0]] + uncleared or [""],
		"excluded_journals": [row[1] for row in pending if row[1]] or [""],
	}
	return context


def _included_voucher_sql():
	return """NOT (gle.voucher_type = 'Payment Entry' AND gle.voucher_no IN %(excluded_payments)s)
		AND NOT (gle.voucher_type = 'Journal Entry' AND gle.voucher_no IN %(excluded_journals)s)"""


def _entries_sql():
	"""Other-side entries (`leg`) of the cash vouchers dated start_date to end_date."""
	return f"""FROM (
			SELECT DISTINCT gle.voucher_type, gle.voucher_no FROM `tabGL Entry` gle
			WHERE gle.company = %(company)s AND gle.is_cancelled = 0
				AND gle.account IN %(cash_accounts)s
				AND gle.posting_date BETWEEN %(start_date)s AND %(end_date)s
				AND {_included_voucher_sql()}
		) voucher
		INNER JOIN `tabGL Entry` leg
			ON leg.voucher_type = voucher.voucher_type AND leg.voucher_no = voucher.voucher_no
			AND leg.company = %(company)s AND leg.is_cancelled = 0
			AND leg.account NOT IN %(cash_accounts)s"""


def _matching_entries_sql():
	"""The same entries as _entries_sql, ending in a WHERE clause that takes more conditions."""
	return f"""FROM `tabGL Entry` leg
		WHERE leg.company = %(company)s AND leg.is_cancelled = 0
			AND leg.account NOT IN %(cash_accounts)s
			AND leg.posting_date BETWEEN %(start_date)s AND %(end_date)s
			AND EXISTS (
				SELECT 1 FROM `tabGL Entry` gle
				WHERE gle.voucher_type = leg.voucher_type AND gle.voucher_no = leg.voucher_no
					AND gle.company = %(company)s AND gle.is_cancelled = 0
					AND gle.account IN %(cash_accounts)s AND {_included_voucher_sql()}
			)"""
