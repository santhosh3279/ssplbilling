import frappe
from frappe.tests import UnitTestCase

from ssplbilling.api.party_bills_api import get_bill_status, get_party_bills, matches_column_filters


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
