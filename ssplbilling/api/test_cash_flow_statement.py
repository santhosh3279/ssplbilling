from unittest import TestCase

import frappe

from ssplbilling.api.cash_flow_statement import _split_amount, classify_account


def line(name, groups, root_type, account_type="", party_type=""):
	account = frappe._dict(account_name=name, root_type=root_type, account_type=account_type)
	return classify_account(account, groups, party_type)


class TestCashFlowStatement(TestCase):
	def test_operating_accounts(self):
		self.assertEqual(line("Debtors", ["Accounts Receivable"], "Asset", "Receivable"), "customers")
		self.assertEqual(line("NCK UPI", ["UPI", "Current Assets"], "Asset", "Temporary"), "customers")
		self.assertEqual(line("Cheques in Hand", ["Current Assets"], "Asset", "Bank"), "customers")
		self.assertEqual(line("Cheques Issued", ["Current Liabilities"], "Liability", "Bank"), "suppliers")
		creditors = ("Creditors", ["Accounts Payable"], "Liability", "Payable")
		self.assertEqual(line(*creditors, "Supplier"), "suppliers")
		self.assertEqual(line(*creditors, "Employee"), "employees")
		self.assertEqual(line("ESI PAYMENTS", ["Indirect Expenses"], "Expense"), "employees")
		self.assertEqual(line("Office Rent", ["Indirect Expenses"], "Expense"), "expenses")
		self.assertEqual(line("GST Expense", ["Indirect Expenses"], "Expense", "Tax"), "taxes")

	def test_investing_ignores_unreliable_account_type(self):
		self.assertEqual(line("KSFE CHITTY", ["Investments"], "Asset", "Temporary"), "investments")
		self.assertEqual(line("Bank Interest", ["Indirect Income"], "Income"), "interest_received")

	def test_financing(self):
		self.assertEqual(line("CAR LOAN", ["SECURED LOANS", "Loans (Liabilities)"], "Liability"), "borrowings")
		self.assertEqual(line("CAR LOAN", ["LOANS", "Indirect Expenses"], "Expense"), "borrowings")
		self.assertEqual(line("GOLD LOAN INTEREST", ["INTEREST PAYMENTS"], "Expense"), "interest_paid")
		self.assertEqual(line("Shareholders Funds", ["Capital Account"], "Liability"), "capital")

	def test_untyped_bank_and_coin_accounts_stay_separate(self):
		self.assertEqual(line("UCO LBY", ["Bank Accounts"], "Asset"), "other_bank")
		self.assertEqual(line("COINS RS 5", ["Coins", "Cash In Hand"], "Asset"), "other_bank")

	def test_borrowings_are_shown_gross(self):
		self.assertEqual(
			_split_amount("borrowings", 500, 200), [("borrowings_in", 500), ("borrowings_out", -200)]
		)
		self.assertEqual(_split_amount("customers", 500, 200), [("customers", 300)])
