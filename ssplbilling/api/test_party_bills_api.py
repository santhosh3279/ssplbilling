import frappe
from frappe.tests import UnitTestCase

from ssplbilling.api.party_bills_api import get_bill_status, get_party_bills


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
