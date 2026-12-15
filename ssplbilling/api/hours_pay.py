"""Hours-based pay on top of hrms' day-based Salary Slip: short hours and overtime.

Per counted day (Present / Work From Home with recorded hours), against that day's
shift length:

    worked >= Full Day %    → full day, no cut (SSPL HRMS, default 90)
    worked <  Full Day %    → paid worked / shift of a day; the rest is "short"
    worked >  shift         → the extra is overtime, if it reaches SSPL HRMS'
                              Overtime Minimum Minutes
    holiday worked          → every hour is overtime (Holiday Work = All hours as
                              overtime) or nothing (Ignore); never a short cut

Both are summed in *day equivalents* (hours / shift hours), because shift lengths
differ per employee and per day. Before hrms validates a slip, the sums go into
custom fields on Salary Slip, and two salary components turn them into money:

    Short Hours Deduction  base / total_working_days * custom_short_hours_days
    Overtime Pay           base / total_working_days * custom_overtime_days
                                * custom_overtime_multiplier

so daily rate = base / working days and hourly rate = daily rate / shift hours.
hrms' payment-days logic stays untouched; Half Day and leave are already handled
there. A day with no hours (one lone punch, a manual mark) has nothing to measure.

Shift per day: the employee's active Shift Assignment covering the date, else
Employee.default_shift, else SSPL HRMS' Default Shift Type.

A Full Day % of 0 turns the short-hours cut off.
"""

import frappe
from frappe.utils import add_days, cint, date_diff, flt, getdate
from hrms.utils.holiday_list import get_holiday_dates_between_range

SETTINGS_DOCTYPE = "SSPL HRMS"
DEFAULT_FULL_DAY_PERCENT = 90
COUNTED_STATUSES = ("Present", "Work From Home")
HOLIDAY_ALL_OVERTIME = "All hours as overtime"

SHORT_HOURS_COMPONENT = "Short Hours Deduction"
SHORT_HOURS_ABBR = "SHD"
SHORT_HOURS_FORMULA = "base / total_working_days * custom_short_hours_days if total_working_days else 0"

OVERTIME_COMPONENT = "Overtime Pay"
OVERTIME_ABBR = "OTP"
OVERTIME_FORMULA = (
	"base / total_working_days * custom_overtime_days * custom_overtime_multiplier "
	"if total_working_days else 0"
)


def _rule():
	doc = frappe.get_cached_doc(SETTINGS_DOCTYPE)
	return frappe._dict(
		default_shift_type=doc.get("default_shift_type"),
		full_day_percent=flt(doc.get("full_day_percent"))
		if doc.get("full_day_percent") is not None
		else DEFAULT_FULL_DAY_PERCENT,
		overtime=bool(cint(doc.get("enable_overtime"))),
		multiplier=flt(doc.get("overtime_rate_multiplier"), 2)
		if doc.get("overtime_rate_multiplier") is not None
		else 1.0,
		minimum_hours=cint(doc.get("overtime_minimum_minutes")) / 60.0,
		holiday_overtime=(doc.get("holiday_work") or HOLIDAY_ALL_OVERTIME) == HOLIDAY_ALL_OVERTIME,
	)


def _seconds(value):
	"""Shift Type times come back as timedelta; tolerate 'HH:MM:SS' strings too."""
	if value is None:
		return None
	if hasattr(value, "total_seconds"):
		return value.total_seconds()
	h, m, *s = (cint(p) for p in str(value).split(":"))
	return h * 3600 + m * 60 + (s[0] if s else 0)


def _shift_hours(shift_type, cache):
	if shift_type not in cache:
		times = frappe.get_cached_value("Shift Type", shift_type, ["start_time", "end_time"])
		hours = 0.0
		if times:
			start, end = (_seconds(t) for t in times)
			if start is not None and end is not None:
				span = end - start
				if span <= 0:
					# Night shift that crosses midnight
					span += 24 * 3600
				hours = span / 3600.0
		cache[shift_type] = hours
	return cache[shift_type]


def _assignments(employees, start, end):
	rows = frappe.get_all(
		"Shift Assignment",
		filters={
			"docstatus": 1,
			"status": "Active",
			"employee": ["in", employees],
			"start_date": ["<=", end],
		},
		or_filters=[["end_date", "is", "not set"], ["end_date", ">=", start]],
		fields=["employee", "shift_type", "start_date", "end_date"],
		order_by="start_date desc",
	)
	out = {}
	for row in rows:
		out.setdefault(row.employee, []).append(row)
	return out


def _shift_for(day, assignments, default_shift, fallback):
	for row in assignments:
		if getdate(row.start_date) <= day and (not row.end_date or getdate(row.end_date) >= day):
			return row.shift_type
	return default_shift or fallback


def shift_hours_on(employee, day):
	"""Length in hours of the shift the employee works on `day`, or 0 when none is found
	(same lookup as the payroll: Shift Assignment, Employee default, SSPL HRMS default)."""
	day = getdate(day)
	shift = _shift_for(
		day,
		_assignments([employee], day, day).get(employee, []),
		frappe.db.get_value("Employee", employee, "default_shift"),
		_rule().default_shift_type,
	)
	return _shift_hours(shift, {}) if shift else 0.0


def _empty():
	return {
		"short_days": 0.0,
		"short_hours": 0.0,
		"short_day_count": 0,
		"overtime_days": 0.0,
		"overtime_hours": 0.0,
		"overtime_day_count": 0,
		"no_shift_days": 0,
	}


def get_shifts(employee, start, end):
	"""{date: (shift type or None, shift hours)} for every day of the period."""
	start, end = getdate(start), getdate(end)
	assignments = _assignments([employee], start, end).get(employee, [])
	default_shift = frappe.db.get_value("Employee", employee, "default_shift")
	fallback = _rule().default_shift_type
	cache = {}
	out = {}
	for offset in range(date_diff(end, start) + 1):
		day = getdate(add_days(start, offset))
		shift = _shift_for(day, assignments, default_shift, fallback)
		out[day] = (shift, _shift_hours(shift, cache) if shift else 0.0)
	return out


def overtime_multiplier():
	return _rule().multiplier


def get_hours_pay_days(employees, start, end):
	"""{employee: {date: result}} for the counted days that have recorded hours.

	result: short_days / short_hours / overtime_days / overtime_hours (unrounded), and
	no_shift when the day could not be measured. get_hours_pay sums these for the
	Salary Slip and SSPL Salary Calculation lists them, so both always agree."""
	employees = list(employees or [])
	if not employees:
		return {}
	start, end = getdate(start), getdate(end)
	rule = _rule()

	attendance = frappe.get_all(
		"Attendance",
		filters={
			"docstatus": 1,
			"employee": ["in", employees],
			"status": ["in", COUNTED_STATUSES],
			"attendance_date": ["between", [start, end]],
			"working_hours": [">", 0],
		},
		fields=["employee", "attendance_date", "working_hours"],
	)
	assignments = _assignments(employees, start, end)
	defaults = dict(
		frappe.get_all(
			"Employee", filters={"name": ["in", employees]}, fields=["name", "default_shift"], as_list=True
		)
	)
	holidays = {}
	hours_cache = {}

	out = {e: {} for e in employees}
	for row in attendance:
		emp = row.employee
		day = getdate(row.attendance_date)
		if emp not in holidays:
			holidays[emp] = {
				getdate(d)
				for d in get_holiday_dates_between_range(
					emp, start, end, raise_exception_for_holiday_list=False
				)
			}
		is_holiday = day in holidays[emp]
		if is_holiday and not (rule.overtime and rule.holiday_overtime):
			continue

		result = frappe._dict(
			short_days=0.0, short_hours=0.0, overtime_days=0.0, overtime_hours=0.0, no_shift=False
		)
		out[emp][day] = result

		shift = _shift_for(day, assignments.get(emp, []), defaults.get(emp), rule.default_shift_type)
		shift_hours = _shift_hours(shift, hours_cache) if shift else 0
		if not shift_hours:
			result.no_shift = True
			continue

		worked = flt(row.working_hours)
		if is_holiday:
			extra = worked
		else:
			if worked < shift_hours * rule.full_day_percent / 100.0:
				result.short_days = 1 - worked / shift_hours
				result.short_hours = shift_hours - worked
				continue
			extra = worked - shift_hours

		if rule.overtime and extra > 0 and extra >= rule.minimum_hours:
			result.overtime_days = extra / shift_hours
			result.overtime_hours = extra
	return out


def sum_hours_pay(days):
	"""Totals of one employee's get_hours_pay_days results."""
	counts = _empty()
	for result in days.values():
		counts["no_shift_days"] += 1 if result.no_shift else 0
		for kind in ("short", "overtime"):
			counts[f"{kind}_days"] += result[f"{kind}_days"]
			counts[f"{kind}_hours"] += result[f"{kind}_hours"]
			counts[f"{kind}_day_count"] += 1 if result[f"{kind}_hours"] else 0
	for key in ("short_days", "overtime_days"):
		counts[key] = flt(counts[key], 3)
	for key in ("short_hours", "overtime_hours"):
		counts[key] = flt(counts[key], 2)
	return counts


def get_hours_pay(employees, start, end):
	"""{employee: counts} for the period.

	short_days / overtime_days   day equivalents (hours / that day's shift hours)
	short_hours / overtime_hours raw hours
	*_day_count                  how many days contributed
	no_shift_days                counted days skipped because no shift was found
	"""
	return {emp: sum_hours_pay(days) for emp, days in get_hours_pay_days(employees, start, end).items()}


def set_hours_pay_on_slip(doc, method=None):
	"""Salary Slip before_validate: fill the fields the two component formulas read."""
	if doc.docstatus != 0 or doc.get("salary_slip_based_on_timesheet"):
		return
	if not (doc.employee and doc.start_date and doc.end_date):
		return
	counts = get_hours_pay([doc.employee], doc.start_date, doc.end_date).get(doc.employee) or _empty()
	doc.custom_short_hours_days = counts["short_days"]
	doc.custom_short_hours = counts["short_hours"]
	doc.custom_overtime_days = counts["overtime_days"]
	doc.custom_overtime_hours = counts["overtime_hours"]
	doc.custom_overtime_multiplier = _rule().multiplier


def _ensure_component(name, abbr, component_type, description, formula):
	if frappe.db.exists("Salary Component", name):
		return
	if frappe.db.exists("Salary Component", {"salary_component_abbr": abbr}):
		return
	doc = frappe.new_doc("Salary Component")
	doc.salary_component = name
	doc.salary_component_abbr = abbr
	doc.type = component_type
	doc.description = description
	doc.depends_on_payment_days = 0
	doc.remove_if_zero_valued = 1
	doc.amount_based_on_formula = 1
	doc.formula = formula
	doc.insert(ignore_permissions=True)


SETTINGS_DEFAULTS = {
	"full_day_percent": DEFAULT_FULL_DAY_PERCENT,
	"enable_overtime": 1,
	"overtime_rate_multiplier": 1,
	"overtime_minimum_minutes": 30,
	"holiday_work": HOLIDAY_ALL_OVERTIME,
}


def _ensure_settings_defaults():
	"""A Single has no tabSingles row for a field it never saved (never-saved doc, or a
	field added later), so its default reads as empty. Write each missing default once;
	a value somebody set, 0 included, has a row and is left alone."""
	singles = frappe.qb.DocType("Singles")
	present = set(
		(
			frappe.qb.from_(singles)
			.select(singles.field)
			.where((singles.doctype == SETTINGS_DOCTYPE) & singles.field.isin(list(SETTINGS_DEFAULTS)))
		).run(pluck=True)
	)
	for field, value in SETTINGS_DEFAULTS.items():
		if field not in present:
			frappe.db.set_single_value(SETTINGS_DOCTYPE, field, value)


def ensure_hours_pay_components():
	"""after_migrate: both components, created once. A component's formula is copied
	into a Salary Structure when it is added there; the operator still adds them to
	each structure (and gives them an account)."""
	_ensure_settings_defaults()
	_ensure_component(
		SHORT_HOURS_COMPONENT,
		SHORT_HOURS_ABBR,
		"Deduction",
		"Pay for the hours a day fell short of the SSPL HRMS Full Day % of its shift.",
		SHORT_HOURS_FORMULA,
	)
	_ensure_component(
		OVERTIME_COMPONENT,
		OVERTIME_ABBR,
		"Earning",
		"Hours worked beyond the shift (and on holidays), at the SSPL HRMS overtime rate.",
		OVERTIME_FORMULA,
	)
