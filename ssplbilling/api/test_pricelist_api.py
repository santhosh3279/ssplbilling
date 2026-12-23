from datetime import date
from unittest import TestCase

import frappe

from ssplbilling.api.pricelist_api import priced_purchase_rate


def priced(purchases, prices_updated_on, bill_entered_on=20):
	rows = [frappe._dict(rate=rate, entered_on=date(2026, 12, day)) for day, rate in purchases]
	return priced_purchase_rate(rows, date(2026, 12, prices_updated_on), date(2026, 12, bill_entered_on))


class TestPricedPurchaseRate(TestCase):
	def test_rate_when_prices_were_last_updated(self):
		self.assertEqual(priced([(1, 100), (10, 110)], 5), 100)
		self.assertEqual(priced([(1, 100), (10, 110)], 11), 110)

	def test_update_on_the_day_of_a_purchase_covers_it(self):
		self.assertEqual(priced([(1, 100), (10, 110)], 10), 110)

	def test_prices_updated_since_the_bill(self):
		self.assertIsNone(priced([(1, 100)], 20))
		self.assertIsNone(priced([(1, 100)], 21))

	def test_prices_older_than_every_purchase(self):
		self.assertEqual(priced([(5, 100), (10, 110)], 1), 100)
