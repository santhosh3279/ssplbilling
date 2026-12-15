from datetime import datetime
from unittest import TestCase

import frappe

from ssplbilling.api.salary_slip_days import day_cut, day_worked, format_punches, salary_days

LEAVES = {
	"LWP": frappe._dict(is_ppl=0, fraction_of_daily_salary_per_leave=0, include_holiday=0),
	"LWP Sundays": frappe._dict(is_ppl=0, fraction_of_daily_salary_per_leave=0, include_holiday=1),
}


def _att(status, **kw):
	return frappe._dict({"status": status, "half_day_status": None, "leave_type": None, **kw})


class TestSalarySlipDays(TestCase):
	def cut(self, att, holiday=False, **rules):
		rules = frappe._dict({"marks_on_holidays": 1, "half_fraction": 0.5, "unmarked_absent": True, **rules})
		return day_cut(att, holiday, rules, LEAVES)

	def test_unmarked(self):
		self.assertEqual(self.cut(None), (0, 0, 1))
		self.assertEqual(self.cut(None, holiday=True), (0, 0, 0))
		self.assertEqual(self.cut(None, unmarked_absent=False), (0, 0, 0))

	def test_marked(self):
		self.assertEqual(self.cut(_att("Present")), (0, 0, 0))
		self.assertEqual(self.cut(_att("Absent")), (1, 0, 0))
		self.assertEqual(self.cut(_att("Absent"), holiday=True, marks_on_holidays=0), (0, 0, 0))
		self.assertEqual(self.cut(_att("Half Day", half_day_status="Absent")), (0.5, 0, 0))
		self.assertEqual(self.cut(_att("Half Day", half_day_status="Present")), (0, 0, 0))

	def test_leave(self):
		self.assertEqual(self.cut(_att("On Leave", leave_type="LWP")), (0, 1, 0))
		self.assertEqual(self.cut(_att("On Leave", leave_type="Casual Leave")), (0, 0, 0))
		off = {"holiday": True, "marks_on_holidays": 0}
		self.assertEqual(self.cut(_att("On Leave", leave_type="LWP"), **off), (0, 0, 0))
		self.assertEqual(self.cut(_att("On Leave", leave_type="LWP Sundays"), **off), (0, 1, 0))

	def test_day_worked(self):
		for status, weekday, holiday in (
			("Present", 1, 1),
			("Work From Home", 1, 1),
			("Half Day", 0.5, 1),
			("Absent", 0, 0),
			("On Leave", 0, 0),
		):
			with self.subTest(status):
				self.assertEqual(day_worked(_att(status), False), weekday)
				self.assertEqual(day_worked(_att(status), True), holiday)
		self.assertEqual(day_worked(None, False), 0)

	def test_salary_days(self):
		for period in (28, 30, 31):
			self.assertEqual(salary_days(period, period), 30)
		self.assertEqual(salary_days(16, 31), 16)
		self.assertEqual(salary_days(30, 31), 30)
		self.assertEqual(salary_days(0, 30), 0)

	def test_punches(self):
		def at(hour, minute, device="192.168.1.1"):
			return datetime(2026, 11, 10, hour, minute), device

		self.assertEqual(format_punches([]), "")
		self.assertEqual(format_punches([at(9, 35)]), "09:35")
		self.assertEqual(
			format_punches([at(9, 35), at(12, 0), at(12, 30), at(15, 54)]), "09:35 - 12:00, 12:30 - 15:54"
		)
		self.assertEqual(
			format_punches([at(9, 35, "MANUAL"), at(18, 0, "10.0.0.1-AUTO")]), "09:35 (manual) - 18:00 (auto)"
		)
