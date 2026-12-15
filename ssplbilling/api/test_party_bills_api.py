from frappe.tests import UnitTestCase

from ssplbilling.api.party_bills_api import get_bill_status


class TestPartyBillStatus(UnitTestCase):
	def test_status_from_amounts(self):
		self.assertEqual(get_bill_status(0, 0, 100, 100), "Draft")
		self.assertEqual(get_bill_status(0, 1, -100, 0), "Draft")
		self.assertEqual(get_bill_status(1, 1, -100, -100), "Return")
		self.assertEqual(get_bill_status(1, 0, 100, 100), "Unpaid")
		self.assertEqual(get_bill_status(1, 0, 100, 40), "Partly Paid")
		self.assertEqual(get_bill_status(1, 0, 100, 0), "Paid")
		self.assertEqual(get_bill_status(1, 0, 100, -5), "Paid")
