# Copyright (c) 2026, SSPL and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt


class IncentiveRule(Document):
	def validate(self):
		from ssplbilling.api.incentive_api import get_incentive_series
		from ssplbilling.incentive_utils import split_series

		known = set(get_incentive_series())
		ranges = {}  # series -> [(min, max, row idx)]
		for row in self.get("incentive_buckets") or []:
			series = split_series(row.series)
			if not series:
				frappe.throw(_("Row {0}: add at least one series").format(row.idx))
			unknown = [s for s in series if s not in known]
			if unknown:
				frappe.throw(_("Row {0}: unknown series {1}").format(row.idx, ", ".join(unknown)))
			if len(set(series)) != len(series):
				frappe.throw(_("Row {0}: a series is listed twice").format(row.idx))
			# Normalise to "A, B, C"
			row.series = ", ".join(series)

			lo, hi = flt(row.min_amount), flt(row.max_amount)
			if hi and lo >= hi:
				frappe.throw(_("Row {0}: Maximum Amount must be above Minimum Amount").format(row.idx))

			for s in series:
				for other_lo, other_hi, other_idx in ranges.get(s, []):
					# Ranges are (lo, hi]; hi 0 = no limit
					if (not other_hi or lo < other_hi) and (not hi or other_lo < hi):
						frappe.throw(
							_("Row {0}: amount range for series {1} overlaps row {2}").format(
								row.idx, s, other_idx
							)
						)
				ranges.setdefault(s, []).append((lo, hi, row.idx))
