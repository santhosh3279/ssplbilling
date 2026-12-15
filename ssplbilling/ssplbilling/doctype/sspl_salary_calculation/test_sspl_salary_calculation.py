# Copyright (c) 2026, SSPL and contributors
# For license information, please see license.txt

import re
from unittest import TestCase

import frappe

from ssplbilling.api.salary_formula import FormulaError, compile_formula
from ssplbilling.ssplbilling.doctype.sspl_salary_calculation.sspl_salary_calculation import (
	DEFAULT_EQUATIONS,
	VARIABLE_NAMES,
	compile_equations,
	day_cut,
	run_equations,
)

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


class TestEquations(TestCase):
	def value(self, source, **values):
		return compile_formula(source, set(values))(values)

	def test_arithmetic(self):
		self.assertEqual(self.value("2 + 3 * 4 - 6 / 2"), 11)
		self.assertEqual(self.value("-(2 - 5) * +2"), 6)
		self.assertEqual(self.value("monthly / Days", MONTHLY=15000, DAYS=30), 500)

	def test_functions(self):
		self.assertEqual(self.value("if(X, 10 / X, 7)", X=0), 7)
		self.assertEqual(self.value("min(3, 1, 2) + MAX(4, 5)"), 6)
		self.assertEqual(self.value("sqrt(-4) + round(2.5) + floor(1.9) + ceil(1.1)"), 6)

	def test_errors(self):
		for source, message in (
			("", "Enter an equation"),
			("FOO * 2", 'Unknown variable "FOO"'),
			("(1 + 2", 'Missing ")"'),
			("1 2", "Unexpected"),
			("1 +", "ends too early"),
			("sqrt(1, 2)", "takes 1 value"),
			("1 / 0", "no number"),
			("__import__(1)", "Unknown function"),
			("X.y", "Unexpected"),
		):
			with self.subTest(source), self.assertRaisesRegex(FormulaError, re.escape(message)):
				self.value(source, X=1)

	def test_default_equations(self):
		rows = [dict(zip(("variable", "label", "type", "formula"), e, strict=True)) for e in DEFAULT_EQUATIONS]
		values = dict.fromkeys(VARIABLE_NAMES, 0)
		values.update(MONTHLY=15000, DAYS=30, UNMARKED=2, SHORT=0.234, OT=1.154, OTRATE=1)
		self.assertEqual(run_equations(compile_equations(rows), values)["net"], 14460)

	def test_row_order_and_names(self):
		later = [{"variable": "A", "formula": "B"}, {"variable": "B", "formula": "1"}]
		for rows in (later, [{"variable": "DAYS", "formula": "1"}], [{"variable": "IF", "formula": "1"}]):
			with self.assertRaises(frappe.ValidationError):
				compile_equations(rows)
