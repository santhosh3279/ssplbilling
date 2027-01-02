"""Automatic WhatsApp balance reminder on a customer's Payment Due Date.

Switched on, timed and watched from the Outstanding Balance report; the settings live in SSPL
WhatsApp Settings. run_due_reminders() runs every 5 minutes from hooks.py and, once the set time has
passed, queues send_due_reminders(). That messages each customer whose custom_payment_due_date is
today and who still owes the main company money. The alternative company's balance is left out of both
the check and the message.

Sent once per due date: custom_due_reminder_sent_for takes the due date, committed before the send,
so a crash can skip a reminder but never repeat one. Changing the due date makes it send again. Only
today's date counts, never older ones, so switching this on does not message every overdue customer.
"""

import time

import frappe
from frappe import _
from frappe.utils import cint, get_time, getdate, now_datetime

from ssplbilling.api import whatsapp_api as wa
from ssplbilling.api.reconcile_api import AUTO_RECONCILE_SETTINGS_ROLES as SETTINGS_ROLES

SETTINGS = "SSPL WhatsApp Settings"
DEFAULT_TIME = "10:00:00"
# Same cut-off as get_outstanding_customers_report
SETTLED_BELOW = 0.005
# Spaced out: the gateway takes 100 calls a minute from everyone, and WhatsApp flags bursts
SECONDS_BETWEEN_SENDS = 3
WAITING = "Waiting: "


def _config():
	# Uncast: a cast Time reads midnight and "never set" alike, and an unset Datetime as year 1
	values = frappe.db.get_singles_dict(SETTINGS)
	return frappe._dict(
		enabled=bool(cint(values.get("due_reminder_enabled"))),
		time=get_time(values.get("due_reminder_time") or DEFAULT_TIME),
		session=values.get("due_reminder_session") or "",
		last_run=values.get("due_reminder_last_run") or "",
		last_result=values.get("due_reminder_last_result") or "",
	)


@frappe.whitelist()
def get_due_reminder_settings():
	wa._require_desk_user()
	frappe.has_permission("Customer", "read", throw=True)
	config = _config()
	return {
		"enabled": config.enabled,
		"time": config.time.strftime("%H:%M"),
		"session": config.session,
		"last_run": str(config.last_run)[:16],
		"last_result": config.last_result,
		"can_edit": bool(set(SETTINGS_ROLES) & set(frappe.get_roles())),
	}


@frappe.whitelist(methods=["POST"])
def save_due_reminder_settings(enabled, send_time=None, session_id=None):
	"""Switch the reminders on or off and set their time. They go out from the WhatsApp session of
	whoever switches them on."""
	frappe.only_for(SETTINGS_ROLES)
	enabled = cint(enabled)
	values = {
		"due_reminder_enabled": enabled,
		"due_reminder_time": get_time(send_time or DEFAULT_TIME).strftime("%H:%M:%S"),
	}
	if enabled and not _config().enabled:
		values["due_reminder_session"] = wa._linked_row(wa._settings(), session_id=session_id).session_name
	frappe.db.set_single_value(SETTINGS, values)
	return get_due_reminder_settings()


@frappe.whitelist(methods=["POST"])
def set_customer_reminder(customer, enabled):
	"""Include a customer in the automatic reminders, or leave it out."""
	wa._require_desk_user()
	if not frappe.db.exists("Customer", customer):
		frappe.throw(_("Customer {0} not found").format(customer))
	frappe.has_permission("Customer", "write", doc=customer, throw=True)
	enabled = bool(cint(enabled))
	frappe.db.set_value("Customer", customer, "custom_due_reminder_off", 0 if enabled else 1)
	return {"customer": customer, "auto_reminder": enabled}


# --------------------------------------------------------------------------- sending


def _due_customers(today, customer=None):
	"""Customers due today and not yet handled, whatever their balance."""
	filters = {"custom_payment_due_date": today, "custom_due_reminder_off": 0}
	if customer:
		filters["name"] = customer
	rows = frappe.get_all(
		"Customer", filters=filters, fields=["name", "custom_due_reminder_sent_for"], order_by="name"
	)
	return [
		r.name
		for r in rows
		if not r.custom_due_reminder_sent_for or getdate(r.custom_due_reminder_sent_for) != today
	]


def _main_company():
	"""The site's default company; the other one is the Automatic Entries alternative company."""
	return frappe.db.get_single_value("Global Defaults", "default_company") or frappe.throw(
		_("Set the Default Company in Global Defaults")
	)


def _owes(customer):
	debit, credit = frappe.get_all(
		"GL Entry",
		filters={
			"party_type": "Customer",
			"party": customer,
			"company": _main_company(),
			"is_cancelled": 0,
			"posting_date": ("<=", getdate()),
		},
		fields=[{"SUM": "debit"}, {"SUM": "credit"}],
		as_list=True,
	)[0]
	return (debit or 0) - (credit or 0) > SETTLED_BELOW


def _should_run():
	config = _config()
	return config.enabled and now_datetime().time() >= config.time


def run_due_reminders():
	"""Scheduler entry point (cron every 5 minutes, see hooks.py)."""
	if not _should_run() or not any(_owes(c) for c in _due_customers(getdate())):
		return
	frappe.enqueue(
		f"{__name__}.send_due_reminders",
		queue="long",
		job_id="sspl-due-reminders",
		deduplicate=True,
	)


def _mark(customer, due_date):
	frappe.db.set_value(
		"Customer", customer, "custom_due_reminder_sent_for", due_date, update_modified=False
	)
	frappe.db.commit()


def _save_result(text, waiting=False):
	"""Add to today's results, so a later run does not hide an earlier failure. A "waiting" line only
	stands until the next run."""
	now = now_datetime()
	config = _config()
	lines = []
	if config.last_run and getdate(config.last_run) == now.date():
		lines = [line for line in config.last_result.splitlines() if not line.startswith(WAITING)]
	text = "\n".join([*lines, f"{WAITING if waiting else ''}{now:%H:%M} {text}"])
	frappe.db.set_single_value(
		SETTINGS,
		{"due_reminder_last_run": now, "due_reminder_last_result": text},
		update_modified=False,
	)
	frappe.db.commit()


def _ready_row():
	"""The session row to send through; throws when it cannot send right now."""
	settings = wa._settings()
	row = wa._managed_row(settings, _config().session)
	session = wa._fetch_session(settings, row)
	if not session or session.get("status") != wa.READY:
		frappe.throw(_("WhatsApp session {0} is not connected").format(row.session_name))
	return row


def _remind(customer, today, row):
	"""Message one customer. Returns (error, stop): stop when the gateway, not the number, failed."""
	msg = wa._outstanding_message("Customer", customer, today, _main_company())
	_mark(customer, today)
	if not msg["enabled"]:
		return _("WhatsApp is disabled"), False
	if len(msg["phone"]) < 11:
		return _("no mobile number"), False

	failure = []
	try:
		wa._send_outstanding_text(
			"Customer", customer, msg["phone"], msg["text"], row, on_error=failure.append
		)
		frappe.db.commit()
		return None, False
	except Exception as e:
		if not failure:
			raise
		error = failure[0]
		if wa._is_number_failure(error):
			return str(e), False
		# A timed out or 5xx send may have gone through, so only one that surely did not is tried again
		unreachable = error.status_code == 0 and error.code != wa.TIMEOUT_CODE
		if unreachable or error.status_code in (400, 401, 404, 429):
			_mark(customer, None)
		return str(e), True


def send_due_reminders():
	today = getdate()
	customers = [c for c in _due_customers(today) if _owes(c)]
	if not customers:
		return
	sent, errors = 0, []
	try:
		row = _ready_row()
	except Exception as e:
		# Nobody is marked, so the next tick tries again
		frappe.db.rollback()
		frappe.clear_messages()
		_save_result(_("{0} to send. {1}").format(len(customers), e), waiting=True)
		return

	for i, customer in enumerate(customers):
		if i:
			time.sleep(SECONDS_BETWEEN_SENDS)
		# Fresh look: it may be switched off, paid or moved to another date while this runs
		frappe.db.commit()
		if not _should_run() or getdate() != today:
			break
		if not _due_customers(today, customer) or not _owes(customer):
			continue
		try:
			error, stop = _remind(customer, today, row)
		except Exception as e:
			frappe.db.rollback()
			_mark(customer, today)
			frappe.log_error(title=f"Due reminder failed for {customer}")
			error, stop = str(e), False
		frappe.clear_messages()
		if error:
			errors.append(f"{customer}: {error}")
		else:
			sent += 1
		if stop:
			break

	if sent or errors:
		_save_result("\n".join([_("Sent {0}, not sent {1}").format(sent, len(errors)), *errors]))
