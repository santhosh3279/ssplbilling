from datetime import datetime
from unittest import TestCase

from ssplbilling.api.pricelist_api import unpriced_items


class TestUnpricedItems(TestCase):
	def test_only_items_not_priced_since_the_bill(self):
		entered = datetime(2026, 12, 20, 15)
		updated_on = {
			"OLD": datetime(2026, 12, 19, 23),
			"SAME DAY": datetime(2026, 12, 20, 9),
			"LATER": datetime(2026, 12, 21),
			"NEVER BOUGHT": datetime(2026, 12, 1),
		}
		codes = [*updated_on, "NO PRICE"]
		self.assertEqual(
			unpriced_items(codes, updated_on, {"OLD": 100, "SAME DAY": 100, "NO PRICE": 50}, entered),
			{"OLD": 100, "NEVER BOUGHT": None, "NO PRICE": 50},
		)
