# Copyright (c) 2026, SSPL and contributors
# For license information, please see license.txt

from unittest import TestCase

import frappe

from ssplbilling.ssplbilling.doctype.sspl_salary_calculation.sspl_salary_calculation import day_cut

LEAVES = {
	"LWP": frappe._dict(is_ppl=0, fraction_of_daily_salary_per_leave=0, include_holiday=0),
	"LWP Sundays": frappe._dict(is_ppl=0, fraction_of_daily_salary_per_leave=0, include_holiday=1),
}


def _rules(**kw):
	return frappe._dict({"marks_on_holidays": 1, "half_fraction": 0.5, "unmarked_absent": True, **kw})


def _att(status, **kw):
	return frappe._dict({"status": status, "half_day_status": None, "leave_type": None, **kw})


class TestDayCut(TestCase):
	def cut(self, att, holiday=False, **rules):
		return day_cut(att, holiday, _rules(**rules), LEAVES)

	def test_unmarked(self):
		self.assertEqual(self.cut(None), (0, 0, 1))
		self.assertEqual(self.cut(None, holiday=True), (0, 0, 0))
		self.assertEqual(self.cut(None, unmarked_absent=False), (0, 0, 0))

	def test_present_and_absent(self):
		self.assertEqual(self.cut(_att("Present")), (0, 0, 0))
		self.assertEqual(self.cut(_att("Absent")), (1, 0, 0))
		self.assertEqual(self.cut(_att("Absent"), holiday=True), (1, 0, 0))
		self.assertEqual(self.cut(_att("Absent"), holiday=True, marks_on_holidays=0), (0, 0, 0))

	def test_half_day(self):
		self.assertEqual(self.cut(_att("Half Day", half_day_status="Absent")), (0.5, 0, 0))
		self.assertEqual(self.cut(_att("Half Day", half_day_status="Present")), (0, 0, 0))
		self.assertEqual(
			self.cut(_att("Half Day", half_day_status="Present", leave_type="LWP")), (0, 0.5, 0)
		)

	def test_leave(self):
		self.assertEqual(self.cut(_att("On Leave", leave_type="LWP")), (0, 1, 0))
		self.assertEqual(self.cut(_att("On Leave", leave_type="Casual Leave")), (0, 0, 0))
		off = {"holiday": True, "marks_on_holidays": 0}
		self.assertEqual(self.cut(_att("On Leave", leave_type="LWP"), **off), (0, 0, 0))
		self.assertEqual(self.cut(_att("On Leave", leave_type="LWP Sundays"), **off), (0, 1, 0))
