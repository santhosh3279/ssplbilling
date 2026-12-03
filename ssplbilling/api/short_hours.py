"""Short-hours pay cut: a day worked below the full-day share of its shift is paid by
the hours actually worked.

    worked >= Full Day Percent of shift  → full day, no cut
    worked <  that                       → paid worked / shift of a day

The unpaid share of every such day is summed into Salary Slip.custom_short_hours_days (set
before hrms validates the slip), and the "Short Hours Deduction" component turns it
into money with its formula — base / total_working_days * custom_short_hours_days — so the
cut is its own line on the slip and hrms' payment-days logic stays untouched.

Only Present / Work From Home days with recorded hours count. Half Day and leave are
already handled by hrms through payment days; a day with no hours (one lone punch, a
manual mark) has nothing to measure; a holiday worked is never cut.

Shift per day: the employee's active Shift Assignment covering the date, else
Employee.default_shift, else Default Shift Type in eSSL Sync Settings.
"""

import frappe
from frappe.utils import cint, flt, getdate
from hrms.utils.holiday_list import get_holiday_dates_between_range

SETTINGS_DOCTYPE = "eSSL Sync Settings"
SHORT_HOURS_COMPONENT = "Short Hours Deduction"
SHORT_HOURS_ABBR = "SHD"
SHORT_HOURS_FORMULA = "base / total_working_days * custom_short_hours_days if total_working_days else 0"
DEFAULT_FULL_DAY_PERCENT = 90
COUNTED_STATUSES = ("Present", "Work From Home")


def _rule():
	doc = frappe.get_cached_doc(SETTINGS_DOCTYPE)
	percent = flt(doc.get("full_day_percent")) or DEFAULT_FULL_DAY_PERCENT
	return percent, doc.get("default_shift_type")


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


def get_short_hours(employees, start, end):
	"""{employee: {short_days, short_hours, short_day_count, no_shift_days}} for the period.

	short_days       unpaid share of a day, summed (0.33 + 0.10 …)
	short_hours      hours missing against the shift on those days
	short_day_count  how many days fell below the full-day share
	no_shift_days    counted days skipped because no shift could be found
	"""
	employees = list(employees or [])
	if not employees:
		return {}
	start, end = getdate(start), getdate(end)
	percent, fallback = _rule()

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

	out = {
		e: {"short_days": 0.0, "short_hours": 0.0, "short_day_count": 0, "no_shift_days": 0}
		for e in employees
	}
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
		if day in holidays[emp]:
			continue

		shift = _shift_for(day, assignments.get(emp, []), defaults.get(emp), fallback)
		shift_hours = _shift_hours(shift, hours_cache) if shift else 0
		if not shift_hours:
			out[emp]["no_shift_days"] += 1
			continue

		worked = flt(row.working_hours)
		if worked >= shift_hours * percent / 100.0:
			continue
		out[emp]["short_days"] += 1 - worked / shift_hours
		out[emp]["short_hours"] += shift_hours - worked
		out[emp]["short_day_count"] += 1

	for counts in out.values():
		counts["short_days"] = flt(counts["short_days"], 3)
		counts["short_hours"] = flt(counts["short_hours"], 2)
	return out


def set_short_hours_on_slip(doc, method=None):
	"""Salary Slip before_validate: fill the fields the deduction formula reads."""
	if doc.docstatus != 0 or doc.get("salary_slip_based_on_timesheet"):
		return
	if not (doc.employee and doc.start_date and doc.end_date):
		return
	counts = get_short_hours([doc.employee], doc.start_date, doc.end_date).get(doc.employee, {})
	doc.custom_short_hours_days = counts.get("short_days", 0)
	doc.custom_short_hours = counts.get("short_hours", 0)


def ensure_short_hours_component():
	"""after_migrate: the deduction component, created once. Its formula is copied
	into a Salary Structure when the component is added there; the operator still adds
	it to each structure (and gives it an account)."""
	if frappe.db.exists("Salary Component", SHORT_HOURS_COMPONENT):
		return
	if frappe.db.exists("Salary Component", {"salary_component_abbr": SHORT_HOURS_ABBR}):
		return
	doc = frappe.new_doc("Salary Component")
	doc.salary_component = SHORT_HOURS_COMPONENT
	doc.salary_component_abbr = SHORT_HOURS_ABBR
	doc.type = "Deduction"
	doc.description = "Pay for the hours a day fell short of the full-day share of its shift."
	doc.depends_on_payment_days = 0
	doc.remove_if_zero_valued = 1
	doc.amount_based_on_formula = 1
	doc.formula = SHORT_HOURS_FORMULA
	doc.insert(ignore_permissions=True)
