"""Pick the shift an attendance day was worked on.

An employee's shifts are listed in SSPL Employee Shift, all equal — none is the default.
hrms refuses two assignments whose timings overlap, and every shift here overlaps, so
the list cannot live in Shift Assignment. An employee with no list falls back to the
Shift Assignment running on that date.

A day is matched to the candidate whose start is closest to the first punch plus whose
end is closest to the last punch. Several shifts share a start time (09:30 / 09:45), so
the end does most of the deciding. When the last punch cannot be trusted (one punch, or
today still running) only the start is compared. An exact tie goes to the shift listed
first.
"""

from datetime import datetime, timedelta

import frappe
from frappe.utils import get_datetime, getdate, today


def _hours(value):
	"""timedelta / time / datetime / 'HH:MM[:SS]' / 'YYYY-MM-DD HH:MM:SS' → hours, or None."""
	if value is None or value == "":
		return None
	if isinstance(value, timedelta):
		return value.total_seconds() / 3600
	if isinstance(value, datetime):
		return value.hour + value.minute / 60 + value.second / 3600
	if hasattr(value, "hour"):
		return value.hour + value.minute / 60 + value.second / 3600
	text = str(value).strip()
	if " " in text:
		text = text.split(" ")[1]
	parts = text.split(":")
	try:
		return int(parts[0]) + int(parts[1]) / 60 + (float(parts[2]) if len(parts) > 2 else 0) / 3600
	except (ValueError, IndexError):
		return None


def get_shift_types():
	"""{name: {start_time, end_time, start, end}} with string times and float hours."""
	out = {}
	for st in frappe.get_all("Shift Type", fields=["name", "start_time", "end_time"]):
		out[st.name] = {
			"start_time": str(st.start_time) if st.start_time else None,
			"end_time": str(st.end_time) if st.end_time else None,
			"start": _hours(st.start_time),
			"end": _hours(st.end_time),
		}
	return out


class ShiftContext:
	"""Prefetched assignments and extra shifts for a set of employees and a date range."""

	def __init__(self, employees=None, from_date=None, to_date=None):
		self.shift_types = get_shift_types()

		filters = {"docstatus": 1, "status": "Active"}
		if employees:
			filters["employee"] = ("in", list(employees))
		if to_date:
			filters["start_date"] = ("<=", getdate(to_date))
		self.assignments = {}
		for row in frappe.get_all(
			"Shift Assignment",
			filters=filters,
			fields=["employee", "shift_type", "start_date", "end_date"],
			order_by="start_date desc",
			limit_page_length=0,
		):
			if from_date and row.end_date and getdate(row.end_date) < getdate(from_date):
				continue
			self.assignments.setdefault(row.employee, []).append(row)

		extra_filters = {"employee": ("in", list(employees))} if employees else {}
		self.extras = {}
		for row in frappe.get_all(
			"SSPL Employee Shift",
			filters=extra_filters,
			fields=["employee", "shift_type"],
			order_by="creation asc",
			limit_page_length=0,
		):
			self.extras.setdefault(row.employee, []).append(row.shift_type)

	def primary(self, employee, day):
		"""The assignment running on `day`, latest start first; else the latest one at all."""
		rows = self.assignments.get(employee) or []
		day = getdate(day) if day else None
		for row in rows:
			if day is None:
				return row.shift_type
			if getdate(row.start_date) <= day and (not row.end_date or getdate(row.end_date) >= day):
				return row.shift_type
		return rows[0].shift_type if rows else None

	def candidates(self, employee, day):
		listed = self.extras.get(employee) or []
		source = listed if listed else [self.primary(employee, day)]
		names = []
		for name in source:
			if name and name in self.shift_types and name not in names:
				names.append(name)
		return names

	def resolve(self, employee, day, in_time=None, out_time=None, explicit=None):
		"""Shift name for one attendance day, or None."""
		if explicit and explicit in self.shift_types:
			return explicit
		names = self.candidates(employee, day)
		if len(names) <= 1:
			return names[0] if names else self.primary(employee, day)

		in_h = _hours(get_datetime(in_time)) if in_time else None
		if in_h is None:
			return names[0]
		out_h = _hours(get_datetime(out_time)) if out_time else None
		# One punch, or today still running: the last punch is not the end of the day
		if out_h is None or abs(out_h - in_h) < 1 / 60 or (day and str(getdate(day)) == today()):
			out_h = None

		def score(name):
			st = self.shift_types[name]
			value = abs((st["start"] or 0) - in_h)
			if out_h is not None:
				value += abs((st["end"] or 0) - out_h)
			return value

		# min() keeps the first of equal scores — the shift listed first
		return min(names, key=score)

	def info(self, name):
		st = self.shift_types.get(name) if name else None
		return {
			"shift": name,
			"shift_start": st["start_time"] if st else None,
			"shift_end": st["end_time"] if st else None,
		}
