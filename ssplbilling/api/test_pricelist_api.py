from datetime import date
from unittest import TestCase

import frappe

from ssplbilling.api.pricelist_api import purchase_rate_change


def change(purchases, prices_updated_on):
	rows = [
		frappe._dict(rate=rate, posting_date=date(2026, 12, day), entered_on=date(2026, 12, day))
		for day, rate in purchases
	]
	result = purchase_rate_change(rows, date(2026, 12, prices_updated_on))
	return result and result["direction"]


class TestPurchaseRateChange(TestCase):
	def test_change_after_price_update(self):
		self.assertEqual(change([(1, 100), (10, 110)], 5), "up")
		self.assertEqual(change([(1, 100), (10, 90)], 5), "down")
		# Still outdated when the new rate repeats
		self.assertEqual(change([(1, 100), (10, 110), (12, 110)], 5), "up")

	def test_prices_updated_with_or_after_the_change(self):
		self.assertIsNone(change([(1, 100), (10, 110)], 10))
		self.assertIsNone(change([(1, 100), (10, 110)], 11))

	def test_rate_back_to_the_priced_one(self):
		self.assertIsNone(change([(1, 100), (10, 110), (12, 100)], 5))

	def test_prices_older_than_every_purchase(self):
		self.assertEqual(change([(5, 100), (10, 110)], 1), "up")
		self.assertIsNone(change([(5, 100)], 1))

	def test_conversion_rounding_is_ignored(self):
		self.assertIsNone(change([(1, 100), (10, 100.05)], 5))
