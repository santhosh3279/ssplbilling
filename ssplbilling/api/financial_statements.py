"""Profit and loss statement and balance sheet built from the General Ledger."""

import re

import frappe
from frappe.utils import flt

from ssplbilling.api.cash_flow_statement import EMPLOYEE_ACCOUNT, INTEREST_ACCOUNT, _group_names
from ssplbilling.api.cheque_api import ISSUED_ACCOUNT, RECEIVED_ACCOUNT
from ssplbilling.api.reports_api import _check_revenue_expense_access

DEPRECIATION_ACCOUNT = re.compile(r"depreciation|amorti[sz]ation|impairment", re.IGNORECASE)
INCOME_TAX_ACCOUNT = re.compile(r"\bincome tax\b", re.IGNORECASE)
RESERVES_ACCOUNT = re.compile(r"reserve|surplus|retained", re.IGNORECASE)
# Profit that no Period Closing Voucher has moved to capital yet; it has no account.
SURPLUS_LINE = "surplus"
# Balance sheet lines on the assets side. All others are equity and liabilities.
ASSET_LINES = (
	"fixed_assets",
	"investments",
	"inventories",
	"receivables",
	"cash",
	"cheques_in_hand",
	"upi",
	"loans_given",
	"tax_assets",
	"other_assets",
)


@frappe.whitelist()
def get_financial_statements(company, from_date, to_date, previous_from, previous_to):
	"""Profit and loss for two periods and the balance sheet at the end of each, per line and account."""
	_check_revenue_expense_access(company, from_date, to_date)
	_check_revenue_expense_access(company, previous_from, previous_to)
	accounts = {
		account.name: account
		for account in frappe.get_all(
			"Account",
			filters={"company": company},
			fields=["name", "account_name", "parent_account", "root_type"],
		)
	}
	context = frappe._dict(accounts=accounts)
	# Closing vouchers zero out the year's income and expenses, so they stay out of the
	# profit but count in the balances. Nearly every entry is read, and grouping through the
	# account index is then several times slower than a plain table scan.
	rows = frappe.db.sql(
		"""SELECT account,
			SUM(IF(posting_date BETWEEN %(from_date)s AND %(to_date)s
				AND voucher_type != 'Period Closing Voucher', credit - debit, 0)) AS movement,
			SUM(IF(posting_date BETWEEN %(previous_from)s AND %(previous_to)s
				AND voucher_type != 'Period Closing Voucher', credit - debit, 0)) AS previous_movement,
			SUM(IF(posting_date <= %(to_date)s, credit - debit, 0)) AS balance,
			SUM(IF(posting_date <= %(previous_to)s, credit - debit, 0)) AS previous_balance
		FROM `tabGL Entry` USE INDEX ()
		WHERE company = %(company)s AND is_cancelled = 0
			AND posting_date <= GREATEST(%(to_date)s, %(previous_to)s)
		GROUP BY account""",
		{
			"company": company,
			"from_date": from_date,
			"to_date": to_date,
			"previous_from": previous_from,
			"previous_to": previous_to,
		},
		as_dict=True,
	)
	profit_and_loss, balance_sheet = [], []
	surplus = {"line": SURPLUS_LINE, "account": "", "current": 0, "previous": 0}
	for row in rows:
		account = accounts[row.account]
		groups = _group_names(context, account)
		if account.root_type in ("Income", "Expense"):
			sign = 1 if account.root_type == "Income" else -1
			profit_and_loss.append(
				{
					"line": profit_and_loss_line(account, groups),
					"account": row.account,
					"current": flt(sign * row.movement, 2),
					"previous": flt(sign * row.previous_movement, 2),
				}
			)
			surplus["current"] += flt(row.balance)
			surplus["previous"] += flt(row.previous_balance)
			continue
		line = balance_sheet_line(account, groups)
		sign = -1 if line in ASSET_LINES else 1
		balance_sheet.append(
			{
				"line": line,
				"account": row.account,
				"current": flt(sign * row.balance, 2),
				"previous": flt(sign * row.previous_balance, 2),
			}
		)
	surplus["current"] = flt(surplus["current"], 2)
	surplus["previous"] = flt(surplus["previous"], 2)
	return {"profit_and_loss": profit_and_loss, "balance_sheet": [*balance_sheet, surplus]}


# Both go by group and name: account_type is unreliable on hand-made accounts.
def profit_and_loss_line(account, groups):
	"""Statement line of an income or expense account. `groups` are its parent group names."""
	name = account.account_name
	groups = [group.strip().lower() for group in groups]
	if account.root_type == "Income":
		return "sales" if "direct income" in groups else "other_income"
	if INCOME_TAX_ACCOUNT.search(name):
		return "income_tax"
	if "direct expenses" in groups or "stock expenses" in groups:
		return "cost_of_goods"
	if INTEREST_ACCOUNT.search(name) or "interest payments" in groups:
		return "finance_costs"
	if DEPRECIATION_ACCOUNT.search(name):
		return "depreciation"
	return "employees" if EMPLOYEE_ACCOUNT.search(name) else "other_expenses"


def balance_sheet_line(account, groups):
	"""Statement line of an asset, liability or equity account."""
	name = account.account_name
	groups = [group.strip().lower() for group in groups]

	def under(*texts):
		return any(text in group for group in groups for text in texts)

	if name == RECEIVED_ACCOUNT:
		return "cheques_in_hand"
	if name == ISSUED_ACCOUNT:
		return "cheques_issued"
	if under("temporary accounts"):
		return "opening"
	if account.root_type == "Asset":
		for line, texts in (
			("fixed_assets", ["fixed assets"]),
			("investments", ["investments"]),
			("inventories", ["stock assets"]),
			("receivables", ["accounts receivable"]),
			("cash", ["bank accounts", "cash in hand"]),
			("upi", ["upi"]),
			("loans_given", ["loans and advances", "deposits"]),
			("tax_assets", ["tax assets"]),
		):
			if under(*texts):
				return line
		return "other_assets"
	if account.root_type == "Equity" or under("capital account"):
		return "reserves" if RESERVES_ACCOUNT.search(name) else "capital"
	if under("loans"):
		# "unsecured loans" contains "secured loans", so compare whole names
		names = [name.strip().lower(), *groups]
		if "unsecured loans" in names:
			return "unsecured_loans"
		return "secured_loans" if "secured loans" in names else "other_loans"
	if under("accounts payable"):
		return "payables"
	if under("duties and taxes"):
		return "taxes_payable"
	return "other_liabilities"
