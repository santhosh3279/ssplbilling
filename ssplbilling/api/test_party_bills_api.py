import frappe
from frappe.tests import UnitTestCase

from ssplbilling.api.party_bills_api import (
	build_voucher_rows,
	get_bill_status,
	get_journal_accounts,
	get_party_bills,
	get_party_journal_accounts,
	get_party_vouchers,
	get_payment_account,
	matches_column_filters,
	unlink_voucher_reference,
)


class TestPartyBillStatus(UnitTestCase):
	def test_status_from_amounts(self):
		self.assertEqual(get_bill_status(0, 0, 100, 100), "Draft")
		self.assertEqual(get_bill_status(0, 1, -100, 0), "Draft")
		self.assertEqual(get_bill_status(1, 1, -100, -100), "Return")
		self.assertEqual(get_bill_status(1, 0, 100, 100), "Unpaid")
		self.assertEqual(get_bill_status(1, 0, 100, 40), "Partly Paid")
		self.assertEqual(get_bill_status(1, 0, 100, 0), "Paid")
		self.assertEqual(get_bill_status(1, 0, 100, -5), "Paid")

	def test_all_parties_needs_both_dates(self):
		for dates in ({}, {"from_date": "2026-01-01"}, {"to_date": "2026-01-01"}):
			with self.assertRaises(frappe.ValidationError):
				get_party_bills("Customer", **dates)
			with self.assertRaises(frappe.ValidationError):
				get_party_vouchers("Customer", **dates)

	def test_column_filters(self):
		row = {
			"name": "SI-0042",
			"party_name": "Sri Murugan Stores",
			"bill_no": "",
			"posting_date": "2026-12-05",
			"due_date": "",
			"total": 1250.5,
			"paid": 0.0,
			"outstanding": -300.0,
		}
		passing = (
			{},
			{"name": "0042", "party_name": "stores MURUGAN"},
			{"posting_date": "5/12"},
			{"posting_date": "05-12-2026"},
			{"total": "1,250"},
			{"total": ">1000"},
			{"total": "<=1250.5"},
			{"total": "1000-1300"},
			{"total": ">"},
			{"outstanding": "300"},
			{"outstanding": "<0"},
		)
		failing = (
			{"name": "0042", "party_name": "kumar"},
			{"bill_no": "1"},
			{"due_date": "12"},
			{"total": "250"},
			{"total": "<1000"},
			{"total": "abc"},
		)
		for filters in passing:
			self.assertTrue(matches_column_filters(row, filters), filters)
		for filters in failing:
			self.assertFalse(matches_column_filters(row, filters), filters)
		with self.assertRaises(frappe.ValidationError):
			matches_column_filters(row, {"owner": "x"})

	def test_link_accounts(self):
		self.assertEqual(get_payment_account("Receive", "Debtors", "Cash"), "Cash")
		self.assertEqual(get_payment_account("Pay", "Bank", "Creditors"), "Bank")

		lines = [
			frappe._dict(account="Bank", debit=90, credit=0),
			frappe._dict(account="Discount", debit=10, credit=0),
			frappe._dict(account="Bank", debit=5, credit=0),
			frappe._dict(account="Round Off", debit=0, credit=5),
			frappe._dict(account="Debtors", debit=0, credit=100),
		]
		self.assertEqual(get_journal_accounts(lines, "Debtors", True), "Bank, Discount")
		moved = [
			frappe._dict(account="Debtors", debit=50, credit=0),
			frappe._dict(account="Debtors", debit=0, credit=50),
		]
		self.assertEqual(get_journal_accounts(moved, "Debtors", True), "")

	def test_party_journal_accounts(self):
		def line(account, debit, credit, party=None):
			party_type = "Customer" if party else None
			return frappe._dict(
				account=account, debit=debit, credit=credit, party_type=party_type, party=party
			)

		lines = [
			line("Bank", 100, 0),
			line("Debtors", 0, 60, "A"),
			line("Debtors", 0, 40, "B"),
			line("Debtors", 30, 0, "C"),
			line("Round Off", 0, 30),
		]
		self.assertEqual(get_party_journal_accounts(lines, "Customer", "A"), "Bank")
		self.assertEqual(get_party_journal_accounts(lines, "Customer", "C"), "Round Off")
		self.assertEqual(get_party_journal_accounts(lines, "Supplier", "A"), "")
		moved = [line("Debtors", 50, 0, "A"), line("Debtors", 0, 50, "A")]
		self.assertEqual(get_party_journal_accounts(moved, "Customer", "A"), "")

	def test_voucher_rows(self):
		def entry(voucher, against, amount, party="A"):
			return frappe._dict(
				voucher_type=voucher[0],
				voucher_no=voucher[1],
				against_voucher_type=against[0],
				against_voucher_no=against[1],
				party=party,
				posting_date="2026-12-01",
				amount=amount,
			)

		pay, journal, contra = ("Payment Entry", "P1"), ("Journal Entry", "J1"), ("Journal Entry", "J2")
		bill, other_bill = ("Sales Invoice", "S1"), ("Sales Invoice", "S2")
		pay_to_journal = entry(pay, journal, -30)
		pay_self, journal_self = entry(pay, pay, -20), entry(journal, journal, 100)
		rows = build_voucher_rows(
			[
				entry(pay, bill, -50),
				pay_to_journal,
				pay_self,
				journal_self,
				entry(contra, bill, 70),
				entry(contra, other_bill, -70),
				entry(contra, other_bill, -5, party="B"),
			],
			[pay_to_journal, pay_self, journal_self],
		)
		by_key = {(row["voucher_no"], row["party"]): row for row in rows}
		self.assertEqual(len(rows), 4)

		self.assertEqual((by_key["P1", "A"]["amount"], by_key["P1", "A"]["unlinked"]), (100, 20))
		self.assertEqual([r["linked_no"] for r in by_key["P1", "A"]["references"]], ["S1", "J1"])

		# The journal shows the payment linked to it, with the pair that unlinks it
		self.assertEqual((by_key["J1", "A"]["amount"], by_key["J1", "A"]["unlinked"]), (100, 70))
		link = by_key["J1", "A"]["references"][0]
		self.assertEqual((link["linked_no"], link["voucher_no"], link["reference_name"]), ("P1", "P1", "J1"))

		# Nets to zero, shown as the amount moved; other parties stay in their own row
		self.assertEqual((by_key["J2", "A"]["amount"], by_key["J2", "A"]["unlinked"]), (70, 0))
		self.assertEqual(by_key["J2", "B"]["amount"], 5)

	def test_unlink_reference_rejects_other_doctypes(self):
		with self.assertRaises(frappe.ValidationError):
			unlink_voucher_reference("Sales Invoice", "X", "Sales Invoice", "Y")
		with self.assertRaises(frappe.ValidationError):
			unlink_voucher_reference("Payment Entry", "X", "User", "Administrator")
