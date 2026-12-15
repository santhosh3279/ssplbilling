"""Maps eSSL device user ids to Employee records and turns device punches into
Employee Checkin + Attendance documents.

The sync is idempotent by design: every run re-reads a small overlapping window
(see Lookback Days in eSSL Sync Settings) and skips anything already recorded, so
the 10-minute scheduler tick can run forever without duplicating a single punch.
"""

import json
from datetime import timedelta

import frappe
from frappe.utils import flt, get_datetime, getdate, now_datetime

from ssplbilling.api.essl_machine_api import (
	ESSL_MACHINE_DOCTYPE,
	connect_machine,
	get_inactive_machine_rows,
	get_machine_rows,
)
from ssplbilling.api.hours_pay import shift_hours_on

MAPPING_DOCTYPE = "eSSL Employee Mapping"
SETTINGS_DOCTYPE = "eSSL Sync Settings"
HR_SETTINGS_DOCTYPE = "SSPL HRMS"

# Punches the operator deleted on purpose. The sync re-reads an overlapping window
# every run, so without this a deleted checkin returns on the next tick.
IGNORED_DOCTYPE = "eSSL Ignored Checkin"

# Window used the very first time a machine is synced (it has no watermark yet).
# Without this a fresh device dumps years of logs and back-dates thousands of
# Attendance records — the manual sync takes an explicit from_date for backfills.
DEFAULT_INITIAL_DAYS = 7

# Checkins this sync fabricates for a day with a punch missing carry this suffix on
# device_id. It is the only way to tell a stand-in apart from a real punch, so the
# cleanup below can withdraw one once the real punch turns up.
AUTO_CHECKIN_SUFFIX = "-AUTO"

# device_id stamped on a punch somebody typed in on the attendance page.
MANUAL_DEVICE_ID = "MANUAL"


def _settings():
	doc = frappe.get_cached_doc(SETTINGS_DOCTYPE)
	hr = frappe.get_cached_doc(HR_SETTINGS_DOCTYPE)
	return {
		"enable_auto_sync": bool(doc.enable_auto_sync),
		"lookback_days": int(doc.lookback_days or 2),
		"create_checkins": bool(doc.create_checkins),
		"create_attendance": bool(doc.create_attendance),
		# The attendance rules live in SSPL HRMS (the HR settings page). doc.get()
		# rather than an attribute — a doc cached before migrate lacks the fields.
		"mark_half_day_below_percent": flt(hr.get("mark_half_day_below_percent")),
		"auto_checkin_hours": flt(hr.get("auto_checkin_hours")),
	}


@frappe.whitelist()
def get_sync_settings():
	return _settings()


# ─────────────────────────── mapping CRUD ───────────────────────────


@frappe.whitelist()
def get_mappings():
	"""Every device-user-id to Employee mapping, with the employee's current status."""
	rows = frappe.get_all(
		MAPPING_DOCTYPE,
		fields=["name", "machine_user_id", "employee", "employee_name", "machine", "enabled"],
		order_by="machine_user_id asc",
	)
	employees = {
		e.name: e
		for e in frappe.get_all("Employee", fields=["name", "employee_name", "status", "designation"])
	}
	for row in rows:
		emp = employees.get(row.employee)
		row["employee_name"] = (emp and emp.employee_name) or row.employee_name
		row["employee_status"] = (emp and emp.status) or "Unknown"
		row["designation"] = (emp and emp.designation) or ""
	return rows


@frappe.whitelist()
def save_mapping(data):
	"""Create or update one mapping. Pass name to update, omit it to create."""
	if isinstance(data, str):
		data = json.loads(data)

	if data.get("name") and frappe.db.exists(MAPPING_DOCTYPE, data["name"]):
		doc = frappe.get_doc(MAPPING_DOCTYPE, data["name"])
	else:
		doc = frappe.new_doc(MAPPING_DOCTYPE)

	doc.machine_user_id = str(data.get("machine_user_id") or "").strip()
	doc.employee = data.get("employee")
	doc.machine = data.get("machine") or None
	doc.enabled = 1 if data.get("enabled", 1) else 0
	doc.save(ignore_permissions=True)

	return {"name": doc.name, "employee_name": doc.employee_name}


@frappe.whitelist()
def delete_mapping(name):
	frappe.delete_doc(MAPPING_DOCTYPE, name, ignore_permissions=True)
	return {"deleted": name}


def _mapping_index():
	"""{(machine_user_id, machine or None): employee_row}. A mapping with no machine
	is the fallback used by every device."""
	index = {}
	rows = frappe.get_all(
		MAPPING_DOCTYPE,
		filters={"enabled": 1},
		fields=["machine_user_id", "employee", "machine"],
	)
	employees = {
		e.name: e
		for e in frappe.get_all(
			"Employee", filters={"status": "Active"}, fields=["name", "employee_name", "company"]
		)
	}
	for row in rows:
		emp = employees.get(row.employee)
		if not emp:
			# Left/Inactive employees never receive attendance
			continue
		index[(str(row.machine_user_id), row.machine or None)] = emp
	return index


def _resolve_employee(index, user_id, machine):
	return index.get((str(user_id), machine)) or index.get((str(user_id), None))


# ─────────────────────────── device users ───────────────────────────


@frappe.whitelist()
def get_device_users(machine=None):
	"""Read the user list off the devices so unmapped ids can be spotted and mapped."""
	index = _mapping_index()
	users = []
	results = []

	for row in get_machine_rows(machine):
		summary = {"machine": row.name, "ip_address": row.ip_address, "store": row.store, "users": 0, "error": None}
		conn = None
		try:
			conn = connect_machine(row)
			for user in conn.get_users() or []:
				emp = _resolve_employee(index, user.user_id, row.name)
				users.append(
					{
						"machine": row.name,
						"store": row.store,
						"user_id": str(user.user_id),
						"device_name": user.name or "",
						"employee": emp.name if emp else None,
						"employee_name": emp.employee_name if emp else None,
					}
				)
				summary["users"] += 1
		except Exception as e:
			summary["error"] = str(e) or e.__class__.__name__
		finally:
			if conn:
				try:
					conn.disconnect()
				except Exception:
					pass
		results.append(summary)

	users.sort(key=lambda u: (u["employee"] is not None, int(u["user_id"]) if u["user_id"].isdigit() else 0))
	return {"machines": results, "users": users}


@frappe.whitelist()
def auto_map_by_name(machine=None):
	"""Map device users to employees whose name matches the name stored on the device.

	Only exact (case/space-insensitive) matches are taken, and only when the name
	belongs to exactly one Active employee — anything ambiguous is left for a human.
	"""
	device = get_device_users(machine)
	employees = frappe.get_all("Employee", filters={"status": "Active"}, fields=["name", "employee_name"])

	by_name = {}
	for emp in employees:
		key = " ".join((emp.employee_name or "").lower().split())
		by_name.setdefault(key, []).append(emp.name)

	created = []
	skipped = []

	for user in device["users"]:
		if user["employee"]:
			continue
		key = " ".join((user["device_name"] or "").lower().split())
		matches = by_name.get(key) or []
		if len(matches) != 1:
			skipped.append(
				{
					"user_id": user["user_id"],
					"device_name": user["device_name"],
					"reason": "No matching employee" if not matches else "Name matches more than one employee",
				}
			)
			continue

		doc = frappe.new_doc(MAPPING_DOCTYPE)
		doc.machine_user_id = user["user_id"]
		doc.employee = matches[0]
		doc.enabled = 1
		doc.insert(ignore_permissions=True)
		created.append({"user_id": user["user_id"], "employee": matches[0], "employee_name": user["device_name"]})

	frappe.db.commit()
	return {"created": created, "skipped": skipped, "machines": device["machines"]}


# ─────────────────────────── the sync itself ───────────────────────────


def _is_ignored(employee, timestamp):
	"""True when this exact punch was deleted by hand and must stay gone."""
	return bool(frappe.db.exists(IGNORED_DOCTYPE, {"employee": employee, "time": timestamp}))


def _ignored_stamps_for_window(employees, window_start):
	"""{(employee, datetime)} of every deleted punch from window_start onwards.

	Read once per sync — a backfill walks thousands of punches and a db.exists per
	punch would be one query each.
	"""
	if not employees:
		return set()
	rows = frappe.get_all(
		IGNORED_DOCTYPE,
		filters={
			"employee": ("in", list(employees)),
			"time": (">=", f"{window_start} 00:00:00"),
		},
		fields=["employee", "time"],
	)
	return {(row.employee, get_datetime(row.time)) for row in rows}


def _create_checkin(employee, timestamp, machine):
	if _is_ignored(employee, timestamp):
		return False
	if frappe.db.exists("Employee Checkin", {"employee": employee, "time": timestamp}):
		return False
	doc = frappe.new_doc("Employee Checkin")
	doc.employee = employee
	doc.time = timestamp
	doc.device_id = machine
	# hrms builds its own Attendance from checkins via Shift Type auto-attendance;
	# this sync writes Attendance itself, so the two must not both act on the punch.
	doc.skip_auto_attendance = 1
	doc.insert(ignore_permissions=True)
	return True


def _real_stamps_for_day(employee, day, fallback):
	"""(real punches, synthetic checkin rows) for one employee-day, across every device.

	Machines are synced one at a time, so the stamps a single device just returned are
	only part of the day whenever two devices log the same employee (a mapping with no
	machine is the fallback for all of them). Pairing has to run over the whole day or
	the second machine's partial total overwrites the first machine's.
	"""
	rows = frappe.get_all(
		"Employee Checkin",
		filters={
			"employee": employee,
			"time": ("between", (f"{day} 00:00:00", f"{day} 23:59:59.999999")),
		},
		fields=["name", "time", "device_id"],
		order_by="time asc",
	)
	if not rows:
		# create_checkins is off, so there is nothing to read back — this machine's own
		# stamps are all the day has.
		return sorted(fallback), []

	real = []
	synthetic = []
	for row in rows:
		if (row.device_id or "").endswith(AUTO_CHECKIN_SUFFIX):
			synthetic.append(row)
		else:
			real.append(get_datetime(row.time))
	return real, synthetic


def _missing_checkin_stamp(real, auto_hours):
	"""Where the entry that nobody punched belongs, or None.

	An odd punch count means one entry is missing from the middle of the day: the
	employee punched out for a break and never punched back in, so every punch after
	that break pairs up shifted by one. The stand-in goes Auto Checkin Hours after the
	exit that opens the widest break — for 09:30 / 12:00 / 20:00 with two hours set
	that is 14:00, and the day pairs as 09:30-12:00 plus 14:00-20:00.

	Only the odd-indexed gaps can hold it. The day opens with an entry, so those are
	the gaps that follow a completed pair — a break. The even-indexed ones are the
	worked periods themselves, and dropping an entry inside one would split a stretch
	the employee actually worked.
	"""
	if not auto_hours or len(real) % 2 == 0 or len(real) < 3:
		# One lone punch has no break to place an entry in, so it keeps the span (0.0h)
		# it had before this setting existed.
		return None

	breaks = range(1, len(real) - 1, 2)
	widest = max(breaks, key=lambda i: real[i + 1] - real[i])
	stamp = real[widest] + timedelta(hours=auto_hours)
	if stamp >= real[widest + 1]:
		# The break is shorter than Auto Checkin Hours, so the stand-in would land after
		# the punch it is meant to precede. Leave the day on its span instead.
		return None
	return stamp


def _resolve_auto_checkin(employee, real, synthetic, machine, auto_hours, create_checkins):
	"""Write the missing entry punch, and withdraw a stand-in that is no longer wanted.
	Returns (effective synthetic stamp or None, whether a row was created)."""
	if not create_checkins:
		# Nothing is written to Employee Checkin at all, so there is no stand-in to
		# write and none of this employee's rows are this sync's to withdraw.
		return None, False

	desired = _missing_checkin_stamp(real, auto_hours)

	kept = None
	for row in synthetic:
		if desired and get_datetime(row.time) == desired:
			kept = desired
			continue
		# The real punch arrived (or the setting changed) — a stale stand-in would flip
		# the parity and corrupt every pair after it.
		frappe.delete_doc("Employee Checkin", row.name, ignore_permissions=True, force=True)

	if not desired or kept:
		return desired, False

	if not _create_checkin(employee, desired, f"{machine}{AUTO_CHECKIN_SUFFIX}"):
		# Something else already holds that timestamp, so no stand-in row exists.
		# Returning it anyway would hand the caller a stamp with nothing behind it and
		# the day would flip between paired and span on alternate ticks.
		return None, False

	return desired, True


def _paired_hours(stamps):
	"""Sum of entry/exit pairs — even index is an entry, odd index is its exit. The
	14:00 / 14:30 lunch punches of a 09:00-20:30 day are excluded instead of paid."""
	total = 0.0
	for entry, exit_time in zip(stamps[0::2], stamps[1::2], strict=False):
		if exit_time > entry:
			total += (exit_time - entry).total_seconds()
	return flt(total / 3600.0, 2)


def _day_hours(stamps):
	"""Paired hours when the punches pair up. An odd count is a missing punch that the
	auto checkin could not place, and pairing would silently drop the last stamp — so
	the day falls back to its first-to-last span, which is what this sync did for every
	day before pairing existed."""
	if len(stamps) < 2:
		return 0.0
	if len(stamps) % 2 == 0:
		return _paired_hours(stamps)
	return flt((stamps[-1] - stamps[0]).total_seconds() / 3600.0, 2)


# Statuses this sync assigns itself. Anything else on an existing record was set
# by a human (or by Leave Application) and is never overwritten by a later tick.
SYNC_OWNED_STATUSES = ("Present", "Half Day")


def _half_day_below_hours(employee, day, settings):
	"""Mark Half Day Below % of Shift turned into hours for this employee's shift that
	day. 0 (never Half Day) when the setting is off or no shift is found."""
	percent = settings["mark_half_day_below_percent"]
	if not percent:
		return 0.0
	return shift_hours_on(employee, day) * percent / 100.0


def _attendance_status(hours, half_day_below):
	if half_day_below and hours < half_day_below:
		return "Half Day"
	return "Present"


def _upsert_attendance(employee, emp_row, day, in_time, out_time, hours, half_day_below, overwrite_window=False):
	"""Insert (and submit) Attendance for the day, or widen/update the existing record's
	in/out window. `hours` is the worked total for the whole day (see _day_hours) —
	it is deliberately not derived from the in/out window, because the middle punches
	that the window hides are exactly what the pairing subtracts. Returns 'created',
	'updated' or None."""
	existing = frappe.db.get_value(
		"Attendance",
		{"employee": employee, "attendance_date": day, "docstatus": ("<", 2)},
		["name", "in_time", "out_time", "working_hours", "status", "docstatus", "leave_type"],
		as_dict=True,
	)

	if existing:
		old_in = get_datetime(existing.in_time) if existing.in_time else None
		old_out = get_datetime(existing.out_time) if existing.out_time else None
		if overwrite_window:
			new_in = in_time
			new_out = out_time
		else:
			new_in = min([t for t in (in_time, old_in) if t], default=None)
			new_out = max([t for t in (out_time, old_out) if t], default=None)
		new_hours = flt(hours, 2)
		# The hours have to be compared too: a lunch pair recorded after the first tick
		# changes the total without moving either end of the window.
		if new_in == old_in and new_out == old_out and flt(existing.working_hours, 2) == new_hours:
			return None
		# Submitted Attendance cannot be re-saved through the ORM, so the window is
		# widened or overwritten with a direct field update.
		values = {"in_time": new_in, "out_time": new_out, "working_hours": new_hours}
		# A mid-day tick stamps the status from a partial window (9am-2pm looks like a
		# Half Day); once the evening punch widens the window the status has to follow,
		# or the employee stays Half Day for a full shift.
		if existing.status in SYNC_OWNED_STATUSES:
			values["status"] = _attendance_status(new_hours, half_day_below)
			# hrms cuts the missing half only when half_day_status is "Absent". Its own
			# validate sets that on insert, but this direct update skips validate. A day
			# with leave on it keeps what the Leave Application decided.
			if not existing.leave_type:
				values["half_day_status"] = "Absent" if values["status"] == "Half Day" else None
				values["modify_half_day_status"] = 0
		frappe.db.set_value(
			"Attendance",
			existing.name,
			values,
			update_modified=False,
		)
		return "updated"

	status = _attendance_status(hours, half_day_below)

	doc = frappe.new_doc("Attendance")
	doc.employee = employee
	doc.attendance_date = day
	doc.status = status
	doc.company = emp_row.company or frappe.defaults.get_global_default("company")
	doc.in_time = in_time
	doc.out_time = out_time
	doc.working_hours = hours
	doc.insert(ignore_permissions=True)
	doc.submit()
	return "created"


def _sync_machine(row, settings, from_date=None):
	"""Pull one device and write the documents. Never raises — the caller reports
	the error row and moves to the next machine."""
	summary = {
		"machine": row.name,
		"ip_address": row.ip_address,
		"store": row.store,
		"logs": 0,
		"mapped": 0,
		"unmapped_ids": [],
		"checkins_created": 0,
		"auto_checkins_created": 0,
		"attendance_created": 0,
		"attendance_updated": 0,
		"skipped_future": 0,
		"skipped_ignored": 0,
		"error": None,
	}

	if from_date:
		window_start = getdate(from_date)
	elif row.last_sync:
		window_start = frappe.utils.add_days(getdate(row.last_sync), -settings["lookback_days"])
	else:
		window_start = frappe.utils.add_days(getdate(now_datetime()), -DEFAULT_INITIAL_DAYS)

	index = _mapping_index()
	now = now_datetime()
	unmapped = set()
	touched_employees = set()
	# {(employee, date): [timestamps]}
	per_day = {}

	conn = None
	try:
		conn = connect_machine(row)
		for att in conn.get_attendance() or []:
			stamp = att.timestamp
			if stamp.date() < window_start:
				continue
			if stamp > now:
				# Devices with a wrong clock emit logs dated in the future; recording
				# them would create Attendance for days that have not happened yet.
				summary["skipped_future"] += 1
				continue

			summary["logs"] += 1
			emp = _resolve_employee(index, att.user_id, row.name)
			if not emp:
				unmapped.add(str(att.user_id))
				continue

			summary["mapped"] += 1
			per_day.setdefault((emp.name, stamp.date()), []).append(stamp)
			touched_employees.add(emp.name)
	except Exception as e:
		summary["error"] = str(e) or e.__class__.__name__
		return summary
	finally:
		if conn:
			try:
				conn.disconnect()
			except Exception:
				pass

	summary["unmapped_ids"] = sorted(unmapped)

	# Drop the deliberately deleted punches before anything reads them. _create_checkin
	# blocks the write, but _real_stamps_for_day falls back to these raw stamps when the
	# day has no checkin rows left — without this, deleting every punch of a day would
	# keep the checkins gone and still rebuild Attendance from them.
	ignored = _ignored_stamps_for_window(touched_employees, window_start)
	if ignored:
		for key in list(per_day):
			employee = key[0]
			kept = [s for s in per_day[key] if (employee, get_datetime(s)) not in ignored]
			summary["skipped_ignored"] += len(per_day[key]) - len(kept)
			if kept:
				per_day[key] = kept
			else:
				del per_day[key]

	employees = {e.name: e for e in frappe.get_all("Employee", fields=["name", "company"])}

	for (employee, day), stamps in per_day.items():
		try:
			stamps.sort()
			if settings["create_checkins"]:
				for stamp in stamps:
					if _create_checkin(employee, stamp, row.name):
						summary["checkins_created"] += 1

			day_stamps, synthetic = _real_stamps_for_day(employee, day, stamps)
			auto_stamp, auto_created = _resolve_auto_checkin(
				employee,
				day_stamps,
				synthetic,
				row.name,
				settings["auto_checkin_hours"],
				settings["create_checkins"],
			)
			if auto_stamp:
				# The stand-in belongs in the middle of the day, so the list is re-sorted
				# rather than appended to.
				day_stamps = sorted([*day_stamps, auto_stamp])
			if auto_created:
				summary["auto_checkins_created"] += 1

			if not day_stamps:
				continue

			if settings["create_attendance"]:
				action = _upsert_attendance(
					employee,
					employees.get(employee) or frappe._dict({"company": None}),
					day,
					day_stamps[0],
					day_stamps[-1],
					_day_hours(day_stamps),
					_half_day_below_hours(employee, day, settings),
				)
				if action == "created":
					summary["attendance_created"] += 1
				elif action == "updated":
					summary["attendance_updated"] += 1
		except Exception:
			frappe.log_error(
				title=f"eSSL attendance sync failed for {employee} on {day}",
				message=frappe.get_traceback(),
			)

	frappe.db.set_value(ESSL_MACHINE_DOCTYPE, row.name, "last_sync", now, update_modified=False)
	return summary


@frappe.whitelist()
def sync_attendance(machine=None, from_date=None):
	"""Pull the devices and create the documents. Safe to call repeatedly — a punch
	already recorded is skipped rather than duplicated."""
	settings = _settings()
	results = []

	for row in get_machine_rows(machine, active_only=True):
		try:
			results.append(_sync_machine(row, settings, from_date))
		except Exception as e:
			frappe.log_error(title=f"eSSL sync failed for {row.name}", message=frappe.get_traceback())
			results.append({"machine": row.name, "ip_address": row.ip_address, "error": str(e)})
		# Commit per machine so one dead device does not throw away the progress
		# already made on the others.
		frappe.db.commit()

	counters = (
		"logs",
		"mapped",
		"checkins_created",
		"auto_checkins_created",
		"attendance_created",
		"attendance_updated",
		"skipped_future",
		"skipped_ignored",
	)
	totals = {key: sum(r.get(key) or 0 for r in results) for key in counters}
	unmapped = sorted({uid for r in results for uid in (r.get("unmapped_ids") or [])})

	return {
		"synced_at": frappe.utils.now(),
		"machines": results,
		"skipped_inactive": get_inactive_machine_rows(machine),
		"totals": totals,
		"unmapped_ids": unmapped,
	}


def run_auto_sync():
	"""Scheduler entry point — runs every 10 minutes (see hooks.py)."""
	try:
		if not _settings()["enable_auto_sync"]:
			return
		sync_attendance()
	except Exception:
		frappe.log_error(title="eSSL auto attendance sync failed", message=frappe.get_traceback())


# ─────────────────────────── attendance read ───────────────────────────


def _stamp_on(day, value):
	"""'HH:MM' from the form becomes a full datetime on the attendance date. A value
	that already carries a date is taken as is."""
	if not value:
		return None
	value = str(value)
	return get_datetime(f"{day} {value}:00" if len(value) <= 5 else value)


def _worked_hours(in_time, out_time):
	if in_time and out_time and out_time > in_time:
		return flt((out_time - in_time).total_seconds() / 3600.0, 2)
	return 0.0


@frappe.whitelist()
def create_manual_attendance(data):
	"""Create one Attendance record by hand, for days the devices never captured.

	Unlike the device sync this respects the status the user picked and refuses to
	touch a day that already has a record — correcting an existing day is an edit,
	not a create.
	"""
	if isinstance(data, str):
		data = json.loads(data)

	employee = data.get("employee")
	attendance_date = data.get("attendance_date")
	if not employee or not attendance_date:
		frappe.throw("Employee and date are required")

	attendance_date = getdate(attendance_date)
	if attendance_date > getdate(now_datetime()):
		frappe.throw("Attendance cannot be dated in the future")

	existing = frappe.db.get_value(
		"Attendance",
		{"employee": employee, "attendance_date": attendance_date, "docstatus": ("<", 2)},
		"name",
	)
	if existing:
		frappe.throw(f"Attendance {existing} already exists for this employee on {attendance_date}")

	emp = frappe.db.get_value("Employee", employee, ["name", "employee_name", "company"], as_dict=True)
	if not emp:
		frappe.throw(f"Employee {employee} not found")

	in_time = _stamp_on(attendance_date, data.get("in_time"))
	out_time = _stamp_on(attendance_date, data.get("out_time"))
	hours = _worked_hours(in_time, out_time)

	doc = frappe.new_doc("Attendance")
	doc.employee = employee
	doc.attendance_date = attendance_date
	doc.status = data.get("status") or "Present"
	doc.company = emp.company or frappe.defaults.get_global_default("company")
	doc.in_time = in_time
	doc.out_time = out_time
	doc.working_hours = hours
	doc.insert(ignore_permissions=True)
	doc.submit()

	return {
		"name": doc.name,
		"employee": doc.employee,
		"employee_name": emp.employee_name,
		"attendance_date": str(doc.attendance_date),
		"status": doc.status,
	}


@frappe.whitelist()
def update_attendance(data):
	"""Edit one Attendance record.

	Attendance is submittable, so a submitted record cannot simply be re-saved: it is
	cancelled and replaced by an amendment (name gains a -1 suffix) which keeps the
	audit trail intact. Drafts are edited in place.
	"""
	if isinstance(data, str):
		data = json.loads(data)

	name = data.get("name")
	if not name:
		frappe.throw("Attendance id is required")

	old = frappe.get_doc("Attendance", name)
	if old.docstatus == 2:
		frappe.throw(f"Attendance {name} is cancelled and can no longer be edited")

	day = getdate(data.get("attendance_date") or old.attendance_date)
	if day > getdate(now_datetime()):
		frappe.throw("Attendance cannot be dated in the future")

	employee = data.get("employee") or old.employee
	# Moving the record onto a day/employee that already has one would break the
	# one-record-per-employee-per-day rule hrms enforces.
	clash = frappe.db.get_value(
		"Attendance",
		{
			"employee": employee,
			"attendance_date": day,
			"docstatus": ("<", 2),
			"name": ("!=", name),
		},
		"name",
	)
	if clash:
		frappe.throw(f"Attendance {clash} already exists for this employee on {day}")

	in_time = _stamp_on(day, data.get("in_time"))
	out_time = _stamp_on(day, data.get("out_time"))
	status = data.get("status") or old.status
	company = old.company or frappe.db.get_value("Employee", employee, "company")

	if old.docstatus == 0:
		old.employee = employee
		old.attendance_date = day
		old.status = status
		old.in_time = in_time
		old.out_time = out_time
		old.working_hours = _worked_hours(in_time, out_time)
		old.save(ignore_permissions=True)
		return {"name": old.name, "amended": False}

	old.cancel()

	doc = frappe.new_doc("Attendance")
	doc.amended_from = old.name
	doc.employee = employee
	doc.attendance_date = day
	doc.status = status
	doc.company = company
	doc.in_time = in_time
	doc.out_time = out_time
	doc.working_hours = _worked_hours(in_time, out_time)
	doc.insert(ignore_permissions=True)
	doc.submit()

	return {"name": doc.name, "amended": True, "replaced": old.name}


@frappe.whitelist()
def delete_attendance(name):
	"""Cancel (when submitted) and delete one Attendance record."""
	doc = frappe.get_doc("Attendance", name)
	if doc.docstatus == 1:
		doc.cancel()
	frappe.delete_doc("Attendance", name, ignore_permissions=True, force=True)
	return {"deleted": name}


@frappe.whitelist()
def get_attendance_records(from_date=None, to_date=None, employee=None):
	"""Attendance rows for the page. Cancelled records are left out."""
	filters = {"docstatus": ("<", 2)}
	if from_date and to_date:
		filters["attendance_date"] = ("between", [getdate(from_date), getdate(to_date)])
	elif from_date:
		filters["attendance_date"] = (">=", getdate(from_date))
	elif to_date:
		filters["attendance_date"] = ("<=", getdate(to_date))
	if employee:
		filters["employee"] = employee

	rows = frappe.get_all(
		"Attendance",
		filters=filters,
		fields=[
			"name",
			"employee",
			"employee_name",
			"attendance_date",
			"status",
			"in_time",
			"out_time",
			"working_hours",
			"docstatus",
			"shift",
		],
		order_by="attendance_date desc, employee_name asc",
		limit_page_length=2000,
	)

	# The shift each day was worked on, matched from its punches (see shift_resolver)
	from ssplbilling.api.shift_resolver import ShiftContext

	if rows:
		ctx = ShiftContext({r.employee for r in rows}, from_date, to_date)
		for row in rows:
			name = ctx.resolve(row.employee, row.attendance_date, row.in_time, row.out_time, row.shift)
			row.update(ctx.info(name))
	return rows


# ─────────────────────────── checkins behind a day ───────────────────────────


def _recompute_attendance_for_day(employee, day):
	"""Rebuild one day's Attendance from whatever checkins it now holds.

	The device sync only revisits days inside its lookback window, so a punch added by
	hand to an older day would otherwise never reach the Attendance record it belongs
	to. Returns 'created', 'updated' or None.
	"""
	settings = _settings()
	real, synthetic = _real_stamps_for_day(employee, day, [])
	auto_stamp, _created = _resolve_auto_checkin(
		employee, real, synthetic, MANUAL_DEVICE_ID, settings["auto_checkin_hours"], settings["create_checkins"]
	)
	stamps = sorted([*real, auto_stamp]) if auto_stamp else real
	if not stamps or not settings["create_attendance"]:
		if not stamps and settings["create_attendance"]:
			existing = frappe.db.get_value(
				"Attendance",
				{"employee": employee, "attendance_date": day, "docstatus": ("<", 2)},
				"name",
			)
			if existing:
				doc = frappe.get_doc("Attendance", existing)
				if doc.docstatus == 1:
					doc.cancel()
				frappe.delete_doc("Attendance", existing, ignore_permissions=True, force=True)
				return "deleted"
		return None

	emp_row = frappe.db.get_value("Employee", employee, ["name", "company"], as_dict=True)
	return _upsert_attendance(
		employee,
		emp_row or frappe._dict({"company": None}),
		day,
		stamps[0],
		stamps[-1],
		_day_hours(stamps),
		_half_day_below_hours(employee, day, settings),
		overwrite_window=True,
	)


@frappe.whitelist()
def get_employee_checkins(employee, date):
	"""Every punch recorded for one employee on one day, earliest first."""
	rows = frappe.get_all(
		"Employee Checkin",
		filters={
			"employee": employee,
			"time": ("between", (f"{getdate(date)} 00:00:00", f"{getdate(date)} 23:59:59.999999")),
		},
		fields=["name", "time", "device_id", "log_type"],
		order_by="time asc",
	)
	for row in rows:
		# The stand-in the sync writes for a missed punch is not a real reading, and the
		# list has to say so — its only marker is the device_id suffix.
		row["auto"] = 1 if (row.get("device_id") or "").endswith(AUTO_CHECKIN_SUFFIX) else 0
	return rows


@frappe.whitelist()
def get_employee_checkin_days(employee, from_date, to_date=None):
	"""Every punch one employee made across a range, earliest first.

	The chart draws the worked stretches between the punches, so it needs the punches
	themselves — the Attendance record only carries the outer in/out window and the
	break in the middle is invisible in it.
	"""
	rows = frappe.get_all(
		"Employee Checkin",
		filters={
			"employee": employee,
			"time": (
				"between",
				(f"{getdate(from_date)} 00:00:00", f"{getdate(to_date or from_date)} 23:59:59.999999"),
			),
		},
		fields=["name", "time", "device_id"],
		order_by="time asc",
		limit_page_length=0,
	)
	return [
		{
			"date": str(getdate(row.time)),
			"time": str(row.time),
			"auto": 1 if (row.device_id or "").endswith(AUTO_CHECKIN_SUFFIX) else 0,
		}
		for row in rows
	]


@frappe.whitelist()
def get_checkin_counts(from_date, to_date=None):
	"""[{employee, date, count}] for the range — one row per employee-day with punches.

	Counted in SQL so the page can show the number beside every employee without
	pulling thousands of checkin rows into the browser.
	"""
	from frappe.query_builder.functions import Count, Date

	table = frappe.qb.DocType("Employee Checkin")
	day = Date(table.time).as_("date")
	query = (
		frappe.qb.from_(table)
		.select(table.employee, day, Count(table.name).as_("count"))
		.where(table.time >= f"{getdate(from_date)} 00:00:00")
		.where(table.time <= f"{getdate(to_date or from_date)} 23:59:59.999999")
		.groupby(table.employee, day)
	)
	rows = query.run(as_dict=True)
	for row in rows:
		row["date"] = str(row["date"])
	return rows


@frappe.whitelist()
def create_employee_checkin(employee, date, time):
	"""Add a punch by hand, then rebuild the day's Attendance around it.

	Written with skip_auto_attendance like every checkin this app creates, so hrms
	shift processing stays out of a day this sync owns.
	"""
	if not employee or not date or not time:
		frappe.throw("Employee, date and time are required")

	day = getdate(date)
	stamp = _stamp_on(day, time)
	if not stamp:
		frappe.throw("A valid time is required")
	if stamp > now_datetime():
		frappe.throw("A checkin cannot be dated in the future")
	if not frappe.db.exists("Employee", employee):
		frappe.throw(f"Employee {employee} not found")

	# Typing the time back in is the undo for a deletion — drop the tombstone so
	# _create_checkin is not blocked by the operator's own earlier delete.
	for ignored in frappe.get_all(IGNORED_DOCTYPE, filters={"employee": employee, "time": stamp}):
		frappe.delete_doc(IGNORED_DOCTYPE, ignored.name, ignore_permissions=True, force=True)

	if not _create_checkin(employee, stamp, MANUAL_DEVICE_ID):
		frappe.throw(f"A checkin already exists for this employee at {stamp}")

	action = _recompute_attendance_for_day(employee, day)
	return {"employee": employee, "time": str(stamp), "attendance": action}


@frappe.whitelist()
def delete_employee_checkin(name):
	"""Delete a checkin, and rebuild the day's Attendance around what remains."""
	if not name:
		frappe.throw("Checkin name is required")

	if not frappe.db.exists("Employee Checkin", name):
		frappe.throw(f"Checkin {name} not found")

	checkin = frappe.get_doc("Employee Checkin", name)
	employee = checkin.employee
	stamp = get_datetime(checkin.time)
	day = getdate(checkin.time)

	# Tombstone first: the sync re-reads this day on every tick, so without a marker
	# the punch is back within minutes.
	if not _is_ignored(employee, stamp):
		ignored = frappe.new_doc(IGNORED_DOCTYPE)
		ignored.employee = employee
		ignored.time = stamp
		ignored.device_id = checkin.device_id or ""
		ignored.deleted_by = frappe.session.user
		ignored.insert(ignore_permissions=True)

	frappe.delete_doc("Employee Checkin", name, ignore_permissions=True, force=True)

	action = _recompute_attendance_for_day(employee, day)
	return {"deleted": name, "attendance": action}


@frappe.whitelist()
def get_employee_holidays(employee, from_date, to_date=None):
	"""Holidays of the employee's Holiday List inside the range, for the attendance chart.

	The list is the employee's own, else the company default, else any Holiday List
	that covers the range — many sites keep one yearly list and never link it.
	Returns {"holiday_list": name or None, "days": [{date, weekly_off, description}]}.
	"""
	from_date = getdate(from_date)
	to_date = getdate(to_date or from_date)

	holiday_list = None
	emp = frappe.db.get_value("Employee", employee, ["holiday_list", "company"], as_dict=True) if employee else None
	if emp:
		holiday_list = emp.holiday_list or (
			frappe.db.get_value("Company", emp.company, "default_holiday_list") if emp.company else None
		)
	if not holiday_list:
		holiday_list = frappe.db.get_value(
			"Holiday List",
			{"from_date": ("<=", to_date), "to_date": (">=", from_date)},
			"name",
			order_by="from_date desc",
		)
	if not holiday_list:
		return {"holiday_list": None, "days": []}

	rows = frappe.get_all(
		"Holiday",
		filters={"parent": holiday_list, "holiday_date": ("between", [from_date, to_date])},
		fields=["holiday_date", "weekly_off", "description"],
		order_by="holiday_date asc",
		limit_page_length=0,
	)
	return {
		"holiday_list": holiday_list,
		"days": [
			{
				"date": str(r.holiday_date),
				"weekly_off": 1 if r.weekly_off else 0,
				"description": frappe.utils.strip_html(r.description or ""),
			}
			for r in rows
		],
	}


def _attendance_days(from_date, to_date, employees):
	"""One row per employee-day (not cancelled) with its punch window, for shift matching."""
	filters = {"docstatus": ("<", 2), "employee": ("in", employees)}
	if from_date and to_date:
		filters["attendance_date"] = ("between", [getdate(from_date), getdate(to_date)])
	elif from_date:
		filters["attendance_date"] = (">=", getdate(from_date))
	elif to_date:
		filters["attendance_date"] = ("<=", getdate(to_date))
	return frappe.get_all(
		"Attendance",
		filters=filters,
		fields=["employee", "attendance_date", "in_time", "out_time", "shift"],
		limit_page_length=0,
	)


@frappe.whitelist()
def get_attendance_summary(from_date=None, to_date=None, group_by="date", employee=None):
	"""Attendance counts and working hours per day or per employee, for the bar chart.

	Aggregated in SQL on purpose: get_attendance_records caps at 2000 rows, which
	would silently clip the oldest days of a wide range and draw wrong bars.
	"""
	if group_by not in ("date", "employee"):
		frappe.throw("group_by must be 'date' or 'employee'")

	from frappe.query_builder.functions import Count, Sum, Min, Max

	table = frappe.qb.DocType("Attendance")
	key_columns = [table.attendance_date] if group_by == "date" else [table.employee, table.employee_name]

	query = frappe.qb.from_(table).select(
		*key_columns,
		table.status,
		Count(table.name).as_("count"),
		Sum(table.working_hours).as_("hours"),
		Min(table.in_time).as_("in_time"),
		Max(table.out_time).as_("out_time"),
		Min(table.shift).as_("shift"),
	)
	query = query.where(table.docstatus < 2)
	if from_date:
		query = query.where(table.attendance_date >= getdate(from_date))
	if to_date:
		query = query.where(table.attendance_date <= getdate(to_date))
	if employee:
		query = query.where(table.employee == employee)

	for column in key_columns:
		query = query.groupby(column)
	query = query.groupby(table.status)
	query = query.orderby(table.attendance_date if group_by == "date" else table.employee_name)

	rows = query.run(as_dict=True)

	from ssplbilling.api.shift_resolver import ShiftContext

	buckets = {}
	order = []
	for row in rows:
		if group_by == "date":
			key = str(row.attendance_date)
			label = key
		else:
			key = row.employee
			label = row.employee_name or row.employee
		if key not in buckets:
			buckets[key] = {
				"key": key,
				"label": label,
				"total": 0,
				"hours": 0.0,
				"counts": {},
				"shift": None,
				"shift_start": None,
				"shift_end": None,
				"in_time": None,
				"out_time": None,
				"_explicit_shift": None,
			}
			order.append(key)
		bucket = buckets[key]
		bucket["counts"][row.status or "Unknown"] = bucket["counts"].get(row.status or "Unknown", 0) + row.count
		bucket["total"] += row.count
		bucket["hours"] = flt(bucket["hours"] + flt(row.hours), 2)
		# The rows are split by status, so the day's window is the widest across them
		if row.in_time and (not bucket["in_time"] or str(row.in_time) < bucket["in_time"]):
			bucket["in_time"] = str(row.in_time)
		if row.out_time and (not bucket["out_time"] or str(row.out_time) > bucket["out_time"]):
			bucket["out_time"] = str(row.out_time)
		bucket["_explicit_shift"] = bucket["_explicit_shift"] or row.shift

	if group_by == "date" and employee:
		# One employee's days: each day carries the shift it was worked on, matched from
		# its own punches, so the chart measures every day against the right shift end.
		ctx = ShiftContext([employee], from_date, to_date)
		for bucket in buckets.values():
			name = ctx.resolve(
				employee, bucket["key"], bucket["in_time"], bucket["out_time"], bucket["_explicit_shift"]
			)
			bucket.update(ctx.info(name))
	elif group_by == "employee" and buckets:
		# Days per shift for every employee, from the same per-day matching
		ctx = ShiftContext(list(buckets), from_date, to_date)
		for day in _attendance_days(from_date, to_date, list(buckets)):
			name = ctx.resolve(day.employee, day.attendance_date, day.in_time, day.out_time, day.shift)
			counts = buckets[day.employee].setdefault("shift_days", {})
			counts[name or "No shift"] = counts.get(name or "No shift", 0) + 1
		for key, bucket in buckets.items():
			bucket.update(ctx.info(ctx.primary(key, to_date)))

	for bucket in buckets.values():
		bucket.pop("_explicit_shift", None)

	statuses = sorted({r.status or "Unknown" for r in rows})
	return {
		"group_by": group_by,
		"statuses": statuses,
		"buckets": [buckets[k] for k in order],
	}
