# Copyright (c) 2026, SSPL and contributors
# For license information, please see license.txt

"""One employee, one month: why each day was paid or cut, and what that makes in money.

A view of the payroll, not a second payroll. Payment Days come from hrms' own Salary
Slip code (run on a slip that is never saved) and short hours / overtime from hours_pay,
the module that feeds the real slip. The day rows restate the hrms rules per day, as
hrms only keeps monthly totals; if their sum ever differs, Notes says so.

Every save recalculates everything. The Salary Slip stays the document that pays.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_days, cint, date_diff, flt, get_first_day, get_last_day, getdate, now_datetime

from ssplbilling.api.hours_pay import (
	OVERTIME_COMPONENT,
	SHORT_HOURS_COMPONENT,
	get_hours_pay_days,
	get_shifts,
	overtime_multiplier,
	sum_hours_pay,
)
from ssplbilling.api.payroll_api import (
	_assignments,
	_company,
	_employees,
	_period,
	_slips,
	_structures_with_component,
)

DOCTYPE = "SSPL Salary Calculation"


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
	def autoname(self):
		self.name = f"{self.employee}-{getdate(self.start_date).strftime('%Y-%m')}"

	def validate(self):
		self.start_date = get_first_day(self.start_date)
		self.end_date = get_last_day(self.start_date)
		self.calculate()

	def calculate(self):
		self._notes = []
		self.employee_name, self.company = frappe.db.get_value(
			"Employee", self.employee, ["employee_name", "company"]
		)
		rules = _payroll_rules()
		slip = self._unsaved_slip()
		hours = get_hours_pay_days([self.employee], self.start_date, self.end_date)[self.employee]

		self._set_days(slip, rules, hours)
		self._set_totals(slip, rules, hours)
		self._set_salary()
		self._compare_with_slip()

		self.calculated_on = now_datetime()
		self.notes = "\n".join(self._notes)

	def _unsaved_slip(self):
		slip = frappe.new_doc("Salary Slip")
		slip.employee = self.employee
		slip.company = self.company
		slip.start_date = getdate(self.start_date)
		slip.end_date = getdate(self.end_date)
		slip.get_working_days_details()
		return slip

	def _set_days(self, slip, rules, hours):
		start, end = getdate(self.start_date), getdate(self.end_date)
		holidays = {getdate(d) for d in slip.get_holidays_for_employee(slip.start_date, slip.end_date)}
		joined, relieved = getdate(slip.actual_start_date), getdate(slip.actual_end_date)
		if slip.joining_date and slip.joining_date > end:
			joined = add_days(end, 1)
		shifts = get_shifts(self.employee, start, end)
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
					"employee": self.employee,
					"attendance_date": ["between", [start, end]],
				},
				fields=["attendance_date", "status", "half_day_status", "leave_type", "working_hours"],
			)
		}

		self.set("days", [])
		totals = frappe._dict(holidays=0, present=0, half=0, absent=0.0, lwp=0.0, unmarked=0.0, outside=0)
		for offset in range(date_diff(end, start) + 1):
			day = getdate(add_days(start, offset))
			att = attendance.get(day)
			is_holiday = day in holidays
			shift, shift_hours = shifts[day]
			row = self.append(
				"days",
				{
					"date": day,
					"day_type": f"{day:%a}" + (" (Holiday)" if is_holiday else ""),
					"shift_type": shift,
					"shift_hours": shift_hours,
					"worked_hours": flt(att.working_hours) if att else 0,
				},
			)
			counted = rules.include_holidays or not is_holiday

			if day < joined or day > relieved:
				row.status = "Not Employed"
				row.paid_day = 0
				row.remark = _("Before joining") if day < joined else _("After relieving")
				totals.outside += 1 if counted else 0
				continue

			row.status = att.status if att else ("Holiday" if is_holiday else "Unmarked")
			absent, lwp, unmarked = day_cut(att, is_holiday, rules, leave_types)
			row.paid_day = flt((1 if counted else 0) - absent - lwp - unmarked, 3)
			totals.holidays += 1 if is_holiday else 0
			totals.present += 1 if att and att.status in ("Present", "Work From Home") else 0
			totals.half += 1 if att and att.status == "Half Day" else 0
			totals.absent += absent
			totals.lwp += lwp
			totals.unmarked += unmarked

			result = hours.get(day)
			if result:
				row.short_days = flt(result.short_days, 3)
				row.overtime_days = flt(result.overtime_days, 3)
				row.overtime_hours = flt(result.overtime_hours, 2)
			row.remark = self._remark(row, att, is_holiday, counted, (absent, lwp, unmarked), result)

		self.holidays = totals.holidays
		self.present_days = totals.present
		self.half_days = totals.half
		self.absent_days = totals.absent
		self.unpaid_leave_days = totals.lwp
		self.unmarked_days = totals.unmarked
		self.outside_days = totals.outside
		self.day_rows_total = flt(sum(flt(row.paid_day) for row in self.days), 3)

	def _remark(self, row, att, is_holiday, counted, cuts, result):
		absent, lwp, unmarked = cuts
		parts = []
		if unmarked:
			parts.append(_("No attendance"))
		if absent:
			parts.append(_("Absent") if att.status == "Absent" else _("Half day absent"))
		if lwp:
			parts.append(_("Unpaid leave"))
		elif att and att.leave_type:
			parts.append(_("Paid leave"))
		if is_holiday and not (absent or lwp):
			parts.append(_("Paid holiday") if counted else _("Holiday, not a working day"))
		if result and result.short_hours:
			parts.append(_("Short {0}h").format(flt(result.short_hours, 2)))
		if result and result.overtime_hours:
			parts.append(_("Overtime {0}h").format(flt(result.overtime_hours, 2)))
		if result and result.no_shift:
			parts.append(_("No shift, hours not checked"))
		return ", ".join(parts)

	def _set_totals(self, slip, rules, hours):
		self.total_working_days = slip.total_working_days
		self.payment_days = flt(slip.payment_days, 3)
		if abs(self.payment_days - self.day_rows_total) > 0.005:
			if rules.based_on == "Attendance":
				self._notes.append(
					_("Day rows add up to {0}, but hrms counts {1} payment days. Pay uses the hrms figure.").format(
						self.day_rows_total, self.payment_days
					)
				)
			else:
				self._notes.append(
					_("Payroll Settings is based on {0}, so hrms ignores the attendance cuts in the day rows.").format(
						rules.based_on
					)
				)
		if getdate(self.end_date) > getdate():
			self._notes.append(_("Month not finished: days still to come have no attendance yet."))

		counts = sum_hours_pay(hours)
		self.short_days = counts["short_days"]
		self.short_hours = counts["short_hours"]
		self.overtime_days = counts["overtime_days"]
		self.overtime_hours = counts["overtime_hours"]
		self.overtime_multiplier = overtime_multiplier()
		if counts["no_shift_days"]:
			self._notes.append(
				_("{0} day(s) have no shift, so short hours and overtime were not checked on them.").format(
					counts["no_shift_days"]
				)
			)

	def _set_salary(self):
		assignment = _assignments([self.employee], self.company, self.end_date).get(self.employee)
		self.salary_structure = assignment.salary_structure if assignment else None
		self.monthly_salary = flt(assignment.base) if assignment else 0
		if not assignment:
			self._notes.append(_("No Salary Structure Assignment for this month, so pay is 0."))
		elif not self.monthly_salary:
			self.monthly_salary = self._fixed_earnings()
			self._notes.append(
				_(
					"Base is 0 on the Salary Structure Assignment. The structure's fixed earnings are used here, but on the Salary Slip the short hours and overtime formulas use Base and will give 0."
				)
			)

		self.daily_rate = (
			flt(self.monthly_salary) / flt(self.total_working_days) if flt(self.total_working_days) else 0
		)
		self.days_pay = flt(self.daily_rate * self.payment_days, 2)
		self.short_hours_deduction = flt(self.daily_rate * self.short_days, 2)
		self.overtime_pay = flt(self.daily_rate * self.overtime_days * self.overtime_multiplier, 2)
		self.calculated_pay = flt(self.days_pay - self.short_hours_deduction + self.overtime_pay, 2)

		if self.salary_structure:
			for days, component in (
				(self.short_days, SHORT_HOURS_COMPONENT),
				(self.overtime_days, OVERTIME_COMPONENT),
			):
				if days and not _structures_with_component([self.salary_structure], component):
					self._notes.append(
						_("Salary Structure {0} has no {1} component, so the Salary Slip leaves it out.").format(
							self.salary_structure, component
						)
					)

	def _fixed_earnings(self):
		rows = frappe.get_all(
			"Salary Detail",
			filters={
				"parenttype": "Salary Structure",
				"parent": self.salary_structure,
				"parentfield": "earnings",
				"depends_on_payment_days": 1,
				"amount_based_on_formula": 0,
				"statistical_component": 0,
			},
			pluck="amount",
		)
		return sum(flt(amount) for amount in rows)

	def _compare_with_slip(self):
		slip = _slips([self.employee], self.company, self.start_date, self.end_date).get(self.employee)
		self.salary_slip = slip.name if slip else None
		self.slip_payment_days = slip.payment_days if slip else 0
		self.slip_net_pay = slip.net_pay if slip else 0
		self.slip_difference = flt(flt(slip.net_pay) - self.calculated_pay, 2) if slip else 0
		if slip and abs(flt(slip.payment_days) - self.payment_days) > 0.005:
			self._notes.append(
				_("Salary Slip {0} has {1} payment days: attendance or settings changed after it was made.").format(
					slip.name, flt(slip.payment_days)
				)
			)


@frappe.whitelist(methods=["POST"])
def calculate_month(month, company=None):
	"""Create or recalculate the sheet of every employee payroll covers in `month`
	('YYYY-MM-DD' or 'YYYY-MM'). One employee's failure does not stop the others."""
	frappe.has_permission(DOCTYPE, "create", throw=True)
	frappe.has_permission(DOCTYPE, "write", throw=True)
	start, end = _period(str(month)[:7])
	company = _company(company)
	done, failed = 0, []
	for emp in _employees(company, start, end):
		frappe.db.savepoint("salary_calculation")
		try:
			name = frappe.db.exists(DOCTYPE, {"employee": emp.employee, "start_date": start})
			doc = frappe.get_doc(DOCTYPE, name) if name else frappe.new_doc(DOCTYPE)
			if not name:
				doc.employee = emp.employee
				doc.start_date = start
			doc.save()
			done += 1
		except Exception as e:
			frappe.db.rollback(save_point="salary_calculation")
			frappe.clear_messages()
			frappe.log_error(title=f"Salary calculation failed: {emp.employee} {start}")
			failed.append({"employee": emp.employee, "employee_name": emp.employee_name, "error": str(e)})
	return {"done": done, "failed": failed}
