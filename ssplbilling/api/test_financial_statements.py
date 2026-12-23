from unittest import TestCase

import frappe

from ssplbilling.api.financial_statements import balance_sheet_line, profit_and_loss_line


def account(name, root_type):
	return frappe._dict(account_name=name, root_type=root_type)


class TestFinancialStatements(TestCase):
	def test_profit_and_loss_lines(self):
		for name, groups, root_type, line in (
			("NCK SALES", ["Direct Income", "Income"], "Income", "sales"),
			("Bank Interest", ["Indirect Income", "Income"], "Income", "other_income"),
			("Cost of Goods Sold", ["Stock Expenses", "Direct Expenses"], "Expense", "cost_of_goods"),
			("Salary", ["Indirect Expenses"], "Expense", "employees"),
			("GOLD LOAN INTEREST", ["INTEREST PAYMENTS", "Indirect Expenses"], "Expense", "finance_costs"),
			("Depreciation", ["Indirect Expenses"], "Expense", "depreciation"),
			("Income Tax", ["Indirect Expenses"], "Expense", "income_tax"),
			("GST Expense", ["Indirect Expenses"], "Expense", "other_expenses"),
			("CAR LOAN", ["LOANS", "Indirect Expenses"], "Expense", "other_expenses"),
		):
			self.assertEqual(profit_and_loss_line(account(name, root_type), groups), line, name)

	def test_balance_sheet_lines(self):
		current, loans = "Current Assets", "Loans (Liabilities)"
		for name, groups, root_type, line in (
			("KSFE CHITTY", ["Investments"], "Asset", "investments"),
			("COINS RS 5", ["Coins", "Cash In Hand", current], "Asset", "cash"),
			("NCK UPI", ["UPI ", current], "Asset", "upi"),
			("Cheques in Hand", [current], "Asset", "cheques_in_hand"),
			("Prepaid", [current], "Asset", "other_assets"),
			("Temporary Opening", ["Temporary Accounts"], "Asset", "opening"),
			("Cheques Issued", ["Current Liabilities"], "Liability", "cheques_issued"),
			("TERM LOAN", ["SECURED LOANS", loans], "Liability", "secured_loans"),
			("CAR LOAN", ["UNSECURED LOANS", loans], "Liability", "unsecured_loans"),
			("Bank Overdraft Account", [loans, "Current Liabilities"], "Liability", "other_loans"),
			("Shareholders Funds", ["Capital Account"], "Liability", "capital"),
			("Reserves and Surplus", ["Capital Account"], "Liability", "reserves"),
			("Capital", ["Equity"], "Equity", "capital"),
			("Creditors", ["Accounts Payable"], "Liability", "payables"),
			("TDS", ["Duties and Taxes"], "Liability", "taxes_payable"),
			("Stock Received But Not Billed", ["Stock Liabilities"], "Liability", "other_liabilities"),
		):
			self.assertEqual(balance_sheet_line(account(name, root_type), groups), line, name)
