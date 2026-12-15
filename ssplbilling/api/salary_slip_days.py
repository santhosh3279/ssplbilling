"""Attendance & Calculation tab of the Salary Slip: one row per date with its punches and
how the day was paid, and the slip's arithmetic in words.

set_day_counts_on_slip runs before hrms validates and fills the counts that the Monthly
(30 days) and Daily Wage structures are paid by (see salary_structures). set_days_on_slip
runs after hrms, when amounts are final, and only explains them.

hrms keeps only monthly totals, so day_cut restates its rules per day; for a structure
paid by hrms' Payment Days the summary says so when the rows do not add up to it.
Submitting stores the rows with the slip, so later attendance edits do not alter them.
"""

import frappe
from frappe import _
from frappe.utils import add_days, cint, date_diff, flt, fmt_money, get_datetime, getdate

from ssplbilling.api.essl_attendance_api import AUTO_CHECKIN_SUFFIX, MANUAL_DEVICE_ID
from ssplbilling.api.hours_pay import (
	OVERTIME_COMPONENT,
	SHORT_HOURS_COMPONENT,
	get_hours_pay_days,
	get_shifts,
)
from ssplbilling.api.salary_structures import (
	ABSENT_COMPONENT,
	DAILY_COMPONENT,
	MONTH_DAYS,
	MONTHLY_COMPONENT,
	SUNDAY_COMPONENT,
)

MONTHLY = "Monthly"
DAILY = "Daily"
DAY_FIELDS = (
	"date",
	"day",
	"punches",
	"shift_type",
	"shift_hours",
	"worked_hours",
	"short_hours",
	"overtime_hours",
	"detail",
)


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


def format_punches(punches):
	"""[(datetime, device_id)] in time order -> "09:35 - 12:00, 12:30 - 15:54". An odd
	count cannot be paired reliably, so it is listed plainly."""
	texts = []
	for time, device in punches:
		text = f"{get_datetime(time):%H:%M}"
		if (device or "").endswith(AUTO_CHECKIN_SUFFIX):
			text += f" ({_('auto')})"
		elif device == MANUAL_DEVICE_ID:
			text += f" ({_('manual')})"
		texts.append(text)
	if len(texts) % 2:
		return ", ".join(texts)
	return ", ".join(f"{a} - {b}" for a, b in zip(texts[0::2], texts[1::2], strict=True))


def _punches(employee, start, end):
	out = {}
	for row in frappe.get_all(
		"Employee Checkin",
		filters={"employee": employee, "time": ["between", [start, f"{end} 23:59:59"]]},
		fields=["time", "device_id"],
		order_by="time asc",
	):
		out.setdefault(getdate(row.time), []).append((row.time, row.device_id))
	return out


def _attendance(employee, start, end):
	return {
		getdate(row.attendance_date): row
		for row in frappe.get_all(
			"Attendance",
			filters={
				"docstatus": 1,
				"employee": employee,
				"attendance_date": ["between", [start, end]],
			},
			fields=[
				"attendance_date",
				"status",
				"half_day_status",
				"leave_type",
				"working_hours",
				"in_time",
				"out_time",
			],
		)
	}


def _detail(att, is_holiday, cuts, result):
	absent, lwp, unmarked = cuts
	if not att:
		status = _("Holiday") if is_holiday else (_("No attendance") if unmarked else _("Unmarked, paid"))
	else:
		status = _(att.status)
		if is_holiday:
			status += f" ({_('Holiday')})"
	parts = [status]
	if lwp:
		parts.append(_("Unpaid leave"))
	elif att and att.leave_type:
		parts.append(_("Paid leave"))
	if result and result.short_hours:
		parts.append(_("Short"))
	if result and result.overtime_hours:
		parts.append(_("Overtime"))
	if result and result.no_shift:
		parts.append(_("No shift, hours not checked"))
	return ", ".join(parts)


def _measure(doc):
	"""(rows, counts) of the slip's period. Rows carry plain facts per day; how a day is
	paid depends on the slip's pay type and is settled in _paid_day."""
	rules = _payroll_rules()
	start, end = getdate(doc.start_date), getdate(doc.end_date)
	holidays = {getdate(d) for d in doc.get_holidays_for_employee(doc.start_date, doc.end_date)}
	joined, relieved = getdate(doc.actual_start_date), getdate(doc.actual_end_date)
	shifts = get_shifts(doc.employee, start, end)
	punches = _punches(doc.employee, start, end)
	attendance = _attendance(doc.employee, start, end)
	hours = get_hours_pay_days([doc.employee], start, end)[doc.employee]
	leave_types = {
		row.name: row
		for row in frappe.get_all(
			"Leave Type",
			or_filters={"is_ppl": 1, "is_lwp": 1},
			fields=["name", "is_ppl", "fraction_of_daily_salary_per_leave", "include_holiday"],
		)
	}

	counts = frappe._dict(
		outside=0.0,
		absent=0.0,
		lwp=0.0,
		unmarked=0.0,
		employed=0,
		unpaid=0.0,
		weekdays_worked=0.0,
		holidays_worked=0,
		weekday_overtime_days=0.0,
		weekday_overtime_hours=0.0,
	)
	rows = []
	for offset in range(date_diff(end, start) + 1):
		day = getdate(add_days(start, offset))
		att = attendance.get(day)
		is_holiday = day in holidays
		counted = 1 if rules.include_holidays or not is_holiday else 0
		shift, shift_hours = shifts[day]
		text = format_punches(punches.get(day, []))
		if not text and att:
			# Entered on the Attendance record itself, without punches
			text = format_punches([(t, MANUAL_DEVICE_ID) for t in (att.in_time, att.out_time) if t])
		row = frappe._dict(
			date=day,
			day=f"{day:%d} {_(f'{day:%a}')}",
			punches=text,
			shift_type=shift,
			shift_hours=shift_hours,
			worked_hours=flt(att.working_hours) if att else 0,
			is_holiday=is_holiday,
			employed=joined <= day <= relieved,
			worked=0.0,
			unpaid=0.0,
			hrms_paid=0.0,
		)
		rows.append(row)
		if not row.employed:
			row.detail = _("Before joining") if day < joined else _("After relieving")
			counts.outside += counted
			continue

		cuts = day_cut(att, is_holiday, rules, leave_types)
		row.hrms_paid = counted - sum(cuts)
		row.worked = day_worked(att, is_holiday)
		# A worked holiday is never also an absence, even when its mark is Half Day
		row.unpaid = 0.0 if is_holiday and row.worked else min(1.0, sum(cuts))
		result = hours.get(day)
		if result:
			row.short_hours = flt(result.short_hours, 2)
			row.overtime_hours = flt(result.overtime_hours, 2)
		row.detail = _detail(att, is_holiday, cuts, result)

		counts.employed += 1
		counts.absent += cuts[0]
		counts.lwp += cuts[1]
		counts.unmarked += cuts[2]
		counts.unpaid += row.unpaid
		if is_holiday:
			counts.holidays_worked += 1 if row.worked else 0
		else:
			counts.weekdays_worked += row.worked
			if result:
				counts.weekday_overtime_days += result.overtime_days
				counts.weekday_overtime_hours += result.overtime_hours
	return rows, counts, rules


def day_worked(att, is_holiday):
	"""Share of a day worked. A holiday counts as a whole day however short the work."""
	if not att or att.status not in ("Present", "Work From Home", "Half Day"):
		return 0.0
	return 0.5 if att.status == "Half Day" and not is_holiday else 1.0


def salary_days(employed, period_days):
	"""Days of a 30-day month the employee is on the rolls: 30 for a full month of any
	length, otherwise the calendar days employed."""
	return MONTH_DAYS if employed >= period_days else min(MONTH_DAYS, employed)


def set_day_counts_on_slip(doc, method=None):
	"""Salary Slip before_validate: the day counts the Monthly (30 days) and Daily Wage
	formulas read. Filled on every draft; structures that do not use them are unaffected.
	Like hours_pay, left as reviewed when the slip is submitted."""
	if doc.docstatus != 0 or doc.get("salary_slip_based_on_timesheet"):
		return
	if not (doc.employee and doc.start_date and doc.end_date):
		return
	_rows, counts, _rules = _measure(doc)
	period_days = date_diff(doc.end_date, doc.start_date) + 1
	doc.custom_salary_days = salary_days(counts.employed, period_days)
	doc.custom_unpaid_days = min(flt(counts.unpaid, 3), doc.custom_salary_days)
	doc.custom_weekdays_worked = flt(counts.weekdays_worked, 3)
	doc.custom_holidays_worked = counts.holidays_worked
	doc.custom_weekday_overtime_days = flt(counts.weekday_overtime_days, 3)
	doc.custom_weekday_overtime_hours = flt(counts.weekday_overtime_hours, 2)


def _pay_type(structure):
	"""MONTHLY / DAILY when the structure is built on our components, else None."""
	components = set(
		frappe.get_all(
			"Salary Detail",
			filters={"parenttype": "Salary Structure", "parent": structure},
			pluck="salary_component",
		)
	)
	if MONTHLY_COMPONENT in components:
		return MONTHLY
	return DAILY if DAILY_COMPONENT in components else None


def _paid_day(row, pay_type):
	if pay_type == DAILY:
		return row.worked
	if pay_type == MONTHLY:
		if not row.employed:
			return 0.0
		return 1 - row.unpaid + (row.worked if row.is_holiday else 0)
	return row.hrms_paid


def set_days_on_slip(doc, method=None):
	"""Salary Slip validate (after hrms' own): rebuild the day table and the summary."""
	if doc.get("salary_slip_based_on_timesheet") or not (doc.employee and doc.start_date and doc.end_date):
		return
	pay_type = _pay_type(doc.salary_structure) if doc.salary_structure else None
	if pay_type and doc.docstatus == 1 and doc.get("custom_attendance_days"):
		# Pay is settled by the counts reviewed on the draft, so the table stays too.
		return

	rows, counts, rules = _measure(doc)
	doc.set("custom_attendance_days", [])
	for row in rows:
		values = {k: row.get(k) for k in DAY_FIELDS}
		values["paid_day"] = flt(_paid_day(row, pay_type), 3)
		if pay_type and row.is_holiday and row.worked:
			values["overtime_hours"] = 0
			values["detail"] = _("Holiday worked, one extra day") if pay_type == MONTHLY else _("Holiday worked")
		elif pay_type == DAILY and row.employed and row.is_holiday:
			values["detail"] = _("Holiday, not paid")
		doc.append("custom_attendance_days", values)

	lines = _group_summary(doc, pay_type) if pay_type else _summary(doc, rules, counts)
	doc.custom_calculation_details = "\n".join(lines)


def _group_summary(doc, pay_type):
	def money(value):
		return fmt_money(flt(value), 2, doc.currency)

	assignment = getattr(doc, "_salary_structure_assignment", None) or {}
	base = flt(assignment.get("base"))
	rate = base / MONTH_DAYS if pay_type == MONTHLY else base
	if pay_type == MONTHLY:
		lines = [_("Day rate: {0} / {1} = {2}").format(money(base), MONTH_DAYS, money(rate))]
	else:
		lines = [_("Day salary: {0}").format(money(base))]
	if not base:
		lines.append(_("Note: Base is 0 on the Salary Structure Assignment, so this slip pays nothing."))

	def days_text(value):
		return _("{0} days").format(_number(value))

	overtime = _("{0}h = {1} days").format(
		_number(doc.custom_weekday_overtime_hours), _number(doc.custom_weekday_overtime_days)
	)
	if flt(doc.custom_overtime_multiplier) != 1:
		overtime += f" x {_number(doc.custom_overtime_multiplier)}"
	measured = {
		DAILY_COMPONENT: days_text(doc.custom_weekdays_worked),
		SUNDAY_COMPONENT: days_text(doc.custom_holidays_worked),
		ABSENT_COMPONENT: days_text(doc.custom_unpaid_days),
		SHORT_HOURS_COMPONENT: _("{0}h = {1} days").format(
			_number(doc.custom_short_hours), _number(doc.custom_short_hours_days)
		),
		OVERTIME_COMPONENT: overtime,
	}
	if flt(doc.custom_salary_days) != MONTH_DAYS:
		measured[MONTHLY_COMPONENT] = _("{0} days employed").format(_number(doc.custom_salary_days))

	for table, sign in (("earnings", "+"), ("deductions", "-")):
		for row in doc.get(table):
			if row.get("statistical_component") or row.get("do_not_include_in_total"):
				continue
			text = measured.get(row.salary_component)
			text = f"{text} x {money(rate)} = " if text else ""
			lines.append(f"{sign} {row.salary_component}: {text}{money(row.amount)}")
	lines.append(
		_("Net pay: {0} - {1} = {2}").format(
			money(doc.gross_pay), money(doc.total_deduction), money(doc.net_pay)
		)
	)
	return lines


def _number(value):
	return f"{flt(value, 3):g}"


def _summary(doc, rules, totals):
	def money(value):
		return fmt_money(flt(value), 2, doc.currency)

	total_days, payment_days = flt(doc.total_working_days), flt(doc.payment_days, 3)
	lines = []

	text = _("Payment days: {0} days").format(_number(total_days))
	for value, label in (
		(totals.outside, _("not employed")),
		(totals.absent, _("absent")),
		(totals.unmarked, _("no attendance")),
		(totals.lwp, _("unpaid leave")),
	):
		if value:
			text += f" - {_number(value)} {label}"
	from_rows = flt(sum(flt(row.paid_day) for row in doc.custom_attendance_days), 3)
	lines.append(f"{text} = {_number(from_rows)}")
	if abs(from_rows - payment_days) > 0.005:
		note = _("Note: this slip pays {0} days, but the day table adds up to {1}.").format(
			_number(payment_days), _number(from_rows)
		)
		if rules.based_on != "Attendance":
			note += " " + _("Payroll Settings is based on {0}, not Attendance.").format(rules.based_on)
		lines.append(note)

	hours_lines = {
		SHORT_HOURS_COMPONENT: (doc.get("custom_short_hours"), doc.get("custom_short_hours_days")),
		OVERTIME_COMPONENT: (doc.get("custom_overtime_hours"), doc.get("custom_overtime_days")),
	}
	on_slip = set()
	for table, sign in (("earnings", "+"), ("deductions", "-")):
		for row in doc.get(table):
			if row.get("statistical_component") or row.get("do_not_include_in_total"):
				continue
			on_slip.add(row.salary_component)
			line = f"{sign} {row.salary_component}: "
			prorated = flt(row.default_amount) / total_days * payment_days if total_days else 0
			if row.salary_component in hours_lines:
				hours, days = hours_lines[row.salary_component]
				line += _("{0}h = {1} days").format(_number(hours), _number(days)) + " = "
			elif (
				row.depends_on_payment_days
				and payment_days != total_days
				and abs(prorated - flt(row.amount)) < 1
			):
				line += f"{money(row.default_amount)} / {_number(total_days)} x {_number(payment_days)} = "
			lines.append(line + money(row.amount))
	for component, (hours, days) in hours_lines.items():
		if flt(days) and component not in on_slip:
			lines.append(
				_("Not on this slip: {0}, {1}h = {2} days (component missing in the Salary Structure, or Base is 0)").format(
					component, _number(hours), _number(days)
				)
			)
	lines.append(
		_("Net pay: {0} - {1} = {2}").format(
			money(doc.gross_pay), money(doc.total_deduction), money(doc.net_pay)
		)
	)
	return lines
