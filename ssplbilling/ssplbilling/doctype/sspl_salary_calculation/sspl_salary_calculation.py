# Copyright (c) 2026, SSPL and contributors
# For license information, please see license.txt

"""Salary equations, and what they give for an employee and month.

The Single stores only the equations. Variables are measured from attendance each time:
short hours / overtime by hours_pay (the module that feeds the real Salary Slip), day
cuts by the hrms rules restated in day_cut, and HRMSDAYS by hrms' own slip code on a slip
that is never saved. Nothing here writes to a Salary Slip; the slip's amount is only
shown beside the result.
"""

import re

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_days, cint, date_diff, flt, get_first_day, get_last_day, getdate

from ssplbilling.api.hours_pay import get_hours_pay_days, get_shifts, overtime_multiplier, sum_hours_pay
from ssplbilling.api.payroll_api import _assignments, _company, _employees, _slips
from ssplbilling.api.salary_formula import FUNCTIONS, FormulaError, compile_formula

DOCTYPE = "SSPL Salary Calculation"

# (name, label, description): the legend, and the names an equation may use.
VARIABLES = [
	("MONTHLY", "Monthly Salary", "Base of the Salary Structure Assignment; when that is 0, the structure's fixed earnings"),
	("DAYS", "Total Days", "Days in the month (without holidays when Payroll Settings leaves them out)"),
	("WORKDAYS", "Working Days", "Days in the month that are not holidays"),
	("HOLIDAYS", "Holidays", "Holiday List days, weekly offs included, while employed"),
	("PRESENT", "Present", "Days marked Present or Work From Home"),
	("ABSENT", "Absent", "Days marked Absent"),
	("HALF", "Half Days", "Half Days whose other half is absent (count, so one half day = 1)"),
	("UNMARKED", "Unmarked", "Days with no attendance that are not holidays; 0 when Payroll Settings treats them as Present"),
	("LWP", "Unpaid Leave", "Days of unpaid leave (part days for half-day and partially paid leave)"),
	("LEAVE", "Paid Leave", "Days On Leave that are not cut"),
	("OUTSIDE", "Not Employed", "Days before joining or after relieving"),
	("HRMSDAYS", "hrms Payment Days", "Payment days as the Salary Slip counts them"),
	("SHORT", "Short Days", "Hours missing on short days, as days (hours / shift hours)"),
	("SHORTH", "Short Hours", "The same in hours"),
	("OT", "Overtime Days", "Overtime as days (hours / shift hours), holiday work included"),
	("OTH", "Overtime Hours", "The same in hours"),
	("HOLOT", "Holiday Overtime Days", "The part of OT worked on holidays"),
	("OTRATE", "Overtime Rate", "Overtime Rate Multiplier in SSPL HRMS"),
	("WORKEDH", "Worked Hours", "Hours worked in the whole month"),
	("SHIFTH", "Shift Hours", "Average shift length over the month, in hours"),
	("YEARS", "Years of Service", "Full years since joining, at the month end"),
]
VARIABLE_NAMES = frozenset(v[0] for v in VARIABLES)

DEFAULT_EQUATIONS = [
	("PAYDAYS", "Payment Days", "Info", "DAYS - OUTSIDE - ABSENT - HALF * 0.5 - UNMARKED - LWP"),
	("DAYRATE", "Daily Rate", "Info", "MONTHLY / DAYS"),
	("DAYSPAY", "Days Pay", "Earning", "DAYRATE * PAYDAYS"),
	("OTPAY", "Overtime Pay", "Earning", "DAYRATE * OT * OTRATE"),
	("SHORTCUT", "Short Hours", "Deduction", "DAYRATE * SHORT"),
]


def _payroll_rules():
	rules = frappe.get_cached_value(
		"Payroll Settings",
		None,
		(
			"payroll_based_on",
			"include_holidays_in_total_working_days",
			"consider_marked_attendance_on_holidays",
			"daily_wages_fraction_for_half_day",
			"consider_unmarked_attendance_as",
		),
		as_dict=True,
	)
	include = cint(rules.include_holidays_in_total_working_days)
	return frappe._dict(
		based_on=rules.payroll_based_on,
		include_holidays=include,
		marks_on_holidays=include and cint(rules.consider_marked_attendance_on_holidays),
		half_fraction=flt(rules.daily_wages_fraction_for_half_day) or 0.5,
		unmarked_absent=rules.consider_unmarked_attendance_as == "Absent",
	)


def day_cut(att, is_holiday, rules, leave_types):
	"""(absent, unpaid leave, unmarked) shares of one day, as hrms deducts them when
	payroll is based on Attendance. `att` is None for a day with no attendance;
	`leave_types` holds only the unpaid / partially paid ones."""
	if not att:
		return 0.0, 0.0, 1.0 if rules.unmarked_absent and not is_holiday else 0.0

	marks_count = not is_holiday or rules.marks_on_holidays
	absent = lwp = 0.0
	if att.status == "Absent" and marks_count:
		absent = 1.0
	if att.status == "Half Day" and att.half_day_status == "Absent" and marks_count:
		absent = rules.half_fraction

	leave = leave_types.get(att.leave_type) if att.leave_type else None
	if leave and att.status in ("Half Day", "On Leave"):
		if marks_count or (att.status == "On Leave" and leave.include_holiday):
			lwp = 1.0 if att.status == "On Leave" else 1 - rules.half_fraction
			if leave.is_ppl:
				lwp *= flt(leave.fraction_of_daily_salary_per_leave) or 1
	return absent, lwp, 0.0


class SSPLSalaryCalculation(Document):
	def validate(self):
		for row in self.equations:
			row.variable = (row.variable or "").strip().upper()
			row.formula = (row.formula or "").strip()
		compile_equations(self.equations)


def compile_equations(rows):
	"""[(name, label, type, evaluate)] in order. Throws naming the row that is wrong."""
	names = set(VARIABLE_NAMES)
	out = []
	for idx, row in enumerate(rows, 1):
		name = (row.get("variable") or "").strip().upper()
		if not re.fullmatch(r"[A-Z_][A-Z0-9_]*", name):
			frappe.throw(
				_("Row {0}: Name must be letters, digits or _, and start with a letter").format(idx),
				title=_("Equation"),
			)
		if name in FUNCTIONS or name in names:
			frappe.throw(_("Row {0}: name {1} is already used").format(idx, name), title=_("Equation"))
		try:
			evaluate = compile_formula(row.get("formula"), names)
		except FormulaError as e:
			frappe.throw(
				_("Row {0} ({1}): {2}").format(idx, name, frappe.utils.escape_html(str(e))), title=_("Equation")
			)
		out.append((name, row.get("label") or name, row.get("type") or "Info", evaluate))
		names.add(name)
	return out


def run_equations(compiled, variables):
	"""Results in order plus earnings, deductions and net. An equation that gives no
	number stops the calculation with FormulaError."""
	values = dict(variables)
	results, earnings, deductions = [], 0.0, 0.0
	for name, label, kind, evaluate in compiled:
		try:
			value = evaluate(values)
		except FormulaError as e:
			raise FormulaError(f"{name} {e}") from None
		if kind != "Info":
			value = flt(value, 2)
		values[name] = value
		earnings += value if kind == "Earning" else 0
		deductions += value if kind == "Deduction" else 0
		results.append({"name": name, "label": label, "type": kind, "value": flt(value, 3)})
	return {
		"results": results,
		"earnings": flt(earnings, 2),
		"deductions": flt(deductions, 2),
		"net": flt(earnings - deductions, 2),
	}


def measure(employee, start, end):
	"""(variables, day rows, notes, salary slip) of one employee's month."""
	emp = frappe.db.get_value("Employee", employee, ["company", "date_of_joining"], as_dict=True)
	rules = _payroll_rules()
	notes = []

	slip = frappe.new_doc("Salary Slip")
	slip.update({"employee": employee, "company": emp.company, "start_date": start, "end_date": end})
	slip.get_working_days_details()

	hours = get_hours_pay_days([employee], start, end)[employee]
	counts = sum_hours_pay(hours)
	days, v = _measure_days(slip, rules, hours, start, end)

	assignment = _assignments([employee], emp.company, end).get(employee)
	monthly = flt(assignment.base) if assignment else 0.0
	if not assignment:
		notes.append(_("No Salary Structure Assignment for this month, so MONTHLY is 0."))
	elif not monthly:
		monthly = _fixed_earnings(assignment.salary_structure)
		notes.append(_("Base is 0 on the Salary Structure Assignment, so MONTHLY uses the structure's fixed earnings."))
	if counts["no_shift_days"]:
		notes.append(
			_("{0} day(s) have no shift, so short hours and overtime were not checked on them.").format(
				counts["no_shift_days"]
			)
		)
	if rules.based_on != "Attendance":
		notes.append(
			_("Payroll Settings is based on {0}: HRMSDAYS does not follow attendance.").format(rules.based_on)
		)
	if end > getdate():
		notes.append(_("Month not finished: days still to come have no attendance yet."))

	joined = getdate(emp.date_of_joining) if emp.date_of_joining else None
	v.update(
		MONTHLY=monthly,
		DAYS=flt(slip.total_working_days),
		HRMSDAYS=flt(slip.payment_days, 3),
		SHORT=counts["short_days"],
		SHORTH=counts["short_hours"],
		OT=counts["overtime_days"],
		OTH=counts["overtime_hours"],
		OTRATE=overtime_multiplier(),
		YEARS=max(0, end.year - joined.year - ((end.month, end.day) < (joined.month, joined.day)))
		if joined
		else 0,
	)
	paid = _slips([employee], emp.company, start, end).get(employee)
	return {name: flt(v[name]) for name in VARIABLE_NAMES}, days, notes, paid


def _measure_days(slip, rules, hours, start, end):
	holidays = {getdate(d) for d in slip.get_holidays_for_employee(start, end)}
	joined, relieved = getdate(slip.actual_start_date), getdate(slip.actual_end_date)
	if slip.joining_date and slip.joining_date > end:
		joined = add_days(end, 1)
	if slip.relieving_date and slip.relieving_date < start:
		relieved = add_days(start, -1)
	shifts = get_shifts(slip.employee, start, end)
	leave_types = {
		row.name: row
		for row in frappe.get_all(
			"Leave Type",
			or_filters={"is_ppl": 1, "is_lwp": 1},
			fields=["name", "is_ppl", "fraction_of_daily_salary_per_leave", "include_holiday"],
		)
	}
	attendance = {
		getdate(row.attendance_date): row
		for row in frappe.get_all(
			"Attendance",
			filters={
				"docstatus": 1,
				"employee": slip.employee,
				"attendance_date": ["between", [start, end]],
			},
			fields=["attendance_date", "status", "half_day_status", "leave_type", "working_hours"],
		)
	}

	v = dict.fromkeys(VARIABLE_NAMES, 0.0)
	rows = []
	for offset in range(date_diff(end, start) + 1):
		day = getdate(add_days(start, offset))
		att = attendance.get(day)
		is_holiday = day in holidays
		shift, shift_hours = shifts[day]
		counted = rules.include_holidays or not is_holiday
		v["WORKDAYS"] += 0 if is_holiday else 1
		row = {
			"date": str(day),
			"holiday": is_holiday,
			"shift": shift,
			"shift_hours": shift_hours,
			"worked_hours": flt(att.working_hours) if att else 0,
			"paid_day": 0,
			"short_hours": 0,
			"overtime_hours": 0,
		}
		rows.append(row)
		if day < joined or day > relieved:
			row["status"] = _("Before joining") if day < joined else _("After relieving")
			v["OUTSIDE"] += 1 if counted else 0
			continue

		status = att.status if att else None
		row["status"] = status or (_("Holiday") if is_holiday else _("Unmarked"))
		absent, lwp, unmarked = day_cut(att, is_holiday, rules, leave_types)
		row["paid_day"] = flt((1 if counted else 0) - absent - lwp - unmarked, 3)
		v["HOLIDAYS"] += 1 if is_holiday else 0
		v["PRESENT"] += 1 if status in ("Present", "Work From Home") else 0
		v["ABSENT"] += 1 if absent and status == "Absent" else 0
		v["HALF"] += 1 if absent and status == "Half Day" else 0
		v["LEAVE"] += 1 if status == "On Leave" and not lwp else 0
		v["LWP"] += lwp
		v["UNMARKED"] += unmarked
		v["WORKEDH"] += row["worked_hours"]

		result = hours.get(day)
		if result:
			row["short_hours"] = flt(result.short_hours, 2)
			row["overtime_hours"] = flt(result.overtime_hours, 2)
			v["HOLOT"] += result.overtime_days if is_holiday else 0

	lengths = [h for _shift, h in shifts.values() if h]
	v["SHIFTH"] = flt(sum(lengths) / len(lengths), 2) if lengths else 0
	v["HOLOT"] = flt(v["HOLOT"], 3)
	v["WORKEDH"] = flt(v["WORKEDH"], 2)
	return rows, v


def _fixed_earnings(structure):
	rows = frappe.get_all(
		"Salary Detail",
		filters={
			"parenttype": "Salary Structure",
			"parent": structure,
			"parentfield": "earnings",
			"depends_on_payment_days": 1,
			"amount_based_on_formula": 0,
			"statistical_component": 0,
		},
		pluck="amount",
	)
	return sum(flt(amount) for amount in rows)


def _prepare(equations, month):
	# Salaries of any employee are read below without per-record checks.
	frappe.has_permission(DOCTYPE, "read", throw=True)
	start = getdate(get_first_day(month))
	return compile_equations(frappe.parse_json(equations) or []), start, getdate(get_last_day(start))


@frappe.whitelist()
def get_variables():
	frappe.has_permission(DOCTYPE, "read", throw=True)
	return {
		"variables": [{"name": n, "label": label, "description": d} for n, label, d in VARIABLES],
		"defaults": [
			{"variable": n, "label": label, "type": kind, "formula": formula}
			for n, label, kind, formula in DEFAULT_EQUATIONS
		],
	}


@frappe.whitelist(methods=["POST"])
def calculate_employee(equations, employee, month):
	"""One employee's month with the equations on screen, saved or not."""
	compiled, start, end = _prepare(equations, month)
	frappe.has_permission("Employee", "read", employee, throw=True)
	variables, days, notes, slip = measure(employee, start, end)
	out = {"variables": variables, "days": days, "notes": notes, "slip": slip, "error": None}
	try:
		out.update(run_equations(compiled, variables))
	except FormulaError as e:
		out["error"] = str(e)
	return out


@frappe.whitelist(methods=["POST"])
def calculate_all(equations, month, company=None):
	"""One line per employee payroll covers that month."""
	compiled, start, end = _prepare(equations, month)
	rows = []
	for emp in _employees(_company(company), start, end):
		row = {"employee": emp.employee, "employee_name": emp.employee_name, "error": None}
		rows.append(row)
		try:
			variables, _days, _notes, slip = measure(emp.employee, start, end)
			row["slip_net"] = flt(slip.net_pay) if slip else None
			row.update(run_equations(compiled, variables))
		except (FormulaError, frappe.ValidationError) as e:
			frappe.clear_messages()
			row["error"] = frappe.utils.strip_html(str(e))
	return {
		"columns": [{"name": name, "label": label, "type": kind} for name, label, kind, _fn in compiled],
		"rows": rows,
	}


def ensure_default_equations():
	"""after_migrate: give a never-saved form the equations that match the Salary Slip rules."""
	doc = frappe.get_doc(DOCTYPE)
	if doc.equations:
		return
	for name, label, kind, formula in DEFAULT_EQUATIONS:
		doc.append("equations", {"variable": name, "label": label, "type": kind, "formula": formula})
	doc.save(ignore_permissions=True)
