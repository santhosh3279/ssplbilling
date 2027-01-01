"""OpenWA (self-hosted WhatsApp HTTP gateway) integration.

OpenWA runs beside the bench (Docker, port 2785) and holds the linked WhatsApp sessions listed in
SSPL WhatsApp Settings. ERPNext only ever talks to it from here, so the API key never reaches a
browser. A user works through the session assigned to them in Users per Session, else through the
shared row (the session no user is assigned to); see _session_row().

Linking: the WhatsApp Link page adds, edits and removes session rows and links each one: connect()
creates and starts it on the gateway, get_status() returns the QR to scan, disconnect() stops it and
logout() unlinks the number. get_status() / refresh_sessions() mirror a session's state onto its row.

Sending: send_document() takes the bill PDF the print dialog already rendered and hands it to
OpenWA's send-document route. Every send is recorded in SSPL WhatsApp Log. OpenWA answers 201
once it has accepted the message, which is not a delivery receipt.

Chat (WhatsApp Chat page): list_chats() / get_messages() read the linked account's chats live from
the gateway; send_chat_message() / send_chat_file() reply in them, optionally quoting a message;
edit_chat_message() changes a sent text; get_chat_media() fetches an attachment for preview or download.
Open to System Managers and to
users whose SSPL Dashboard Tile Access grants the whatsapp-chat tile.
"""

import base64
import binascii
import hashlib
import hmac
import re
import secrets
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import quote, urlparse

import frappe
import requests
from frappe import _
from frappe.utils import get_datetime, now_datetime
from redis.exceptions import LockError

from ssplbilling.api.dashboard_api import get_allowed_tiles
from ssplbilling.api.print_preview_api import (
	DEFAULT_COUNTRY_CODE,
	build_preview_filename,
	check_document_read,
	get_party_link,
	get_party_mobile,
	get_party_name,
	get_party_saved_whatsapp,
	get_party_whatsapp,
	normalize_whatsapp_number,
	parse_party_history_name,
	parse_party_name,
	preview_print_template_pdf,
	scrub_filename,
)

SETTINGS_DOCTYPE = "SSPL WhatsApp Settings"
SESSION_DOCTYPE = "SSPL WhatsApp Session"
LOG_DOCTYPE = "SSPL WhatsApp Log"

REQUEST_TIMEOUT = 20
TIMEOUT_CODE = "timeout"
# OpenWA answered 429 (its throttler: 10 a second, 100 a minute, 1000 an hour, shared by every caller).
# Reads then wait out the window here instead of hitting the gateway again, which only keeps it busy.
RATE_LIMIT_CODE = "rate_limited"
RATE_LIMIT_KEY = "ssplbilling:wa_rate_limited:"
RATE_LIMIT_DEFAULT_SECONDS = 60
RATE_LIMIT_MAX_SECONDS = 3600
# The print dialog asks on open; a dead gateway must not hold the dialog up
STATE_TIMEOUT = 3

# The operator waits on the Check button, so a stalled gateway must give up quickly
SAVE_CHECK_TIMEOUT = 8

# Customer / Supplier `whatsapp_status` values. A number is checked only when an operator acts
# (saves the party, presses Check, or sends it a bill); nothing checks in the background. Once
# Valid it is trusted until a send to it fails or the number is changed.
NOT_CHECKED = "Not Checked"
VALID = "Valid"
INVALID = "Invalid"
STATUS_DOCTYPES = ("Customer", "Supplier")

# OpenWA wire values for session status (lowercase)
READY = "ready"
QR_READY = "qr_ready"
DISCONNECTED = "disconnected"
FAILED = "failed"

# auto_reconnect_sessions: OpenWA's lastError while it is still retrying a dropped connection itself
GATEWAY_RECONNECTING = "Reconnecting after a dropped connection"
# Longer than the gateway's 5-minute backoff cap, so its own retries get first go
STALE_DISCONNECT = timedelta(minutes=10)
# Start returns once the browser engine has launched
START_TIMEOUT = 60
# Wait after the 1st, 2nd, ... restart in a row that did not bring the session back. Once these run
# out the session is left down for a person to look at, so a crash loop never becomes a stream of
# logins WhatsApp could flag. A session that has stayed ready for STABLE_FOR starts over.
RESTART_BACKOFF = (timedelta(minutes=5), timedelta(minutes=15), timedelta(minutes=30), timedelta(minutes=60))
MAX_RESTARTS = len(RESTART_BACKOFF) + 1
STABLE_FOR = timedelta(hours=1)
RESTARTS_CACHE_KEY = "sspl_whatsapp_restarts"


class OpenWAError(frappe.ValidationError):
	def __init__(self, status_code, message, code=None):
		super().__init__(message)
		self.status_code = status_code
		self.code = code


def _rate_limit_key(base_url):
	return RATE_LIMIT_KEY + hashlib.sha1(base_url.encode()).hexdigest()[:16]


def _retry_after(res):
	"""Seconds until OpenWA takes calls again: NestJS throttler sends Retry-After (or one per window)."""
	waits = []
	for name, value in res.headers.items():
		if name.lower().startswith("retry-after"):
			try:
				waits.append(int(float(value)))
			except TypeError, ValueError:
				pass
	wait = max(waits) if waits else RATE_LIMIT_DEFAULT_SECONDS
	return min(max(wait, 1), RATE_LIMIT_MAX_SECONDS)


def _rate_limited_error(seconds):
	return OpenWAError(
		429,
		_("WhatsApp gateway is busy (too many requests). Retrying in about {0}s.").format(seconds),
		RATE_LIMIT_CODE,
	)


def _require_manager():
	frappe.only_for("System Manager")


def _require_desk_user():
	"""Portal (catalogue) logins can read their own bills but must not drive the business number."""
	if (
		frappe.session.user == "Guest"
		or frappe.get_cached_value("User", frappe.session.user, "user_type") != "System User"
	):
		frappe.throw(_("Not permitted"), frappe.PermissionError)


def _settings():
	return frappe.get_single(SETTINGS_DOCTYPE)


def _error_message(res):
	"""OpenWA errors are NestJS-shaped; `message` is a string or a list of field errors."""
	try:
		body = res.json()
	except ValueError:
		return (res.text or res.reason or "").strip()[:300], None
	message = body.get("message") if isinstance(body, dict) else None
	if isinstance(message, list):
		message = "; ".join(str(m) for m in message)
	return str(message or res.reason), body.get("code") if isinstance(body, dict) else None


def _call(settings, method, path, json=None, params=None, timeout=REQUEST_TIMEOUT, raw=False):
	base_url = (settings.base_url or "").rstrip("/")
	api_key = settings.get_password("api_key", raise_exception=False)
	if not base_url or not api_key:
		frappe.throw(_("Set the OpenWA Gateway URL and API Key first"))

	# While throttled, reads (polling, history, search) stop here; sends still try the gateway
	cooldown_key = _rate_limit_key(base_url)
	if method == "GET":
		until = frappe.cache.get_value(cooldown_key)
		left = int(until - time.time()) if until else 0
		if left > 0:
			raise _rate_limited_error(left)

	try:
		res = requests.request(
			method,
			f"{base_url}/api{path}",
			headers={"X-API-Key": api_key},
			json=json,
			params=params,
			timeout=timeout,
		)
	except requests.Timeout as e:
		# Connected (or tried to) but no reply in time: the gateway is up but busy, not unreachable
		raise OpenWAError(
			0,
			_("OpenWA at {0} is slow to respond (no reply in {1}s). Try again shortly.").format(
				base_url, timeout
			),
			TIMEOUT_CODE,
		) from e
	except requests.RequestException as e:
		raise OpenWAError(0, _("Cannot reach OpenWA at {0}: {1}").format(base_url, e)) from e

	if not res.ok:
		message, code = _error_message(res)
		if res.status_code == 401:
			message = _("OpenWA rejected the API key")
		elif res.status_code == 429:
			wait = _retry_after(res)
			frappe.cache.set_value(cooldown_key, time.time() + wait, expires_in_sec=wait)
			raise _rate_limited_error(wait)
		raise OpenWAError(res.status_code, message, code)

	if raw:
		return res

	try:
		return res.json()
	except ValueError:
		return {}


def _session_users(settings, session_name):
	"""Users assigned to a session in the Users per Session table; none means it is the shared one."""
	return [r.user for r in settings.session_users if r.session_name == session_name]


def _session_row(settings, user=None):
	"""The session row a user sends and chats through: the one assigned to them, else the shared
	one (assigned to no user)."""
	user = user or frappe.session.user
	assigned = next((r.session_name for r in settings.session_users if r.user == user), None)
	if assigned:
		return next((r for r in settings.sessions if r.session_name == assigned), None)
	return next((r for r in settings.sessions if not _session_users(settings, r.session_name)), None)


# Same rule as dashboard_api.get_allowed_tiles: only these may work under another user's settings
INHERIT_USERS = ("Administrator", "admin")


def _inheritable_user(user=None):
	"""`user` when the caller may take on that user's settings, else the caller."""
	if user and frappe.session.user in INHERIT_USERS:
		return user
	return frappe.session.user


# {{name}} placeholders in an SSPL WhatsApp Template
TEMPLATE_DOCTYPE = "SSPL WhatsApp Template"
TEMPLATE_PLACEHOLDER = re.compile(r"\{\{\s*([a-zA-Z0-9_.-]+)\s*\}\}")

# Places that send a WhatsApp message. Each SSPL WhatsApp Template names the area it is sent from and
# who sends it (All Users, or its listed users), and its form lists the area's fields. A new place:
# add it to TEMPLATE_AREA_FIELDS and to the Usage Area options of SSPL WhatsApp Template, and look
# its template up with _area_template.
AREA_UPI_PAY_LINK = "Cashier Desk - UPI Pay Link"
AREA_BILL_UPI_LINK = "Cashier Desk - Bill + UPI Link"
AREA_RECEIPT_PAY_LINK = "Paytm Receipt - Pay Link"
AREA_BILL_SENDING = "Bill Sending (Print Window)"
AREA_LEDGER_SENDING = "Ledger Sending (Print Window)"
AREA_PURCHASE_ORDER_SENDING = "Purchase Order Sending (Print Window)"
AREA_OUTSTANDING_BALANCE = "Outstanding Balance (Report)"
# Seeded as the area's template (setup.py), and sent when the area has none
OUTSTANDING_BALANCE_MESSAGE = """Dear {{party_name}},

Your account balance with {{company}} as on {{as_on_date}} is {{amount}} ({{balance_note}}).
Due date: {{due_date}}

Please contact us if you find any difference.

Thanks and Regards,
{{company}}"""
PAY_LINK_FIELDS = [
	("link", "Pay link (or QR data)"),
	("amount", "Amount"),
	("valid_minutes", "Minutes the QR stays valid"),
	("customer_name", "Customer name"),
]
# area: its own placeholders, the doctypes whose fields it also fills (the first is the usual one),
# and a note shown with the fields
TEMPLATE_AREA_FIELDS = {
	AREA_UPI_PAY_LINK: {
		"fields": [*PAY_LINK_FIELDS, ("bill_no", "Bill number")],
		"doctypes": ["Sales Invoice"],
		"note": "",
	},
	AREA_BILL_UPI_LINK: {
		"fields": [*PAY_LINK_FIELDS, ("bill_no", "Bill number")],
		"doctypes": ["Sales Invoice"],
		"note": "PDF caption. Blank: UPI Pay Link's template",
	},
	AREA_RECEIPT_PAY_LINK: {"fields": PAY_LINK_FIELDS, "doctypes": ["Customer"], "note": ""},
	AREA_BILL_SENDING: {
		"fields": [],
		"doctypes": ["Sales Invoice", "Purchase Invoice", "Stock Entry", "Loading Receipt", "SSPL Cheque"],
		"note": "PDF caption. Any field of the document being sent",
	},
	AREA_LEDGER_SENDING: {
		"fields": [
			("party", "Party ID"),
			("party_name", "Party name"),
			("party_type", "Party type (Customer / Supplier)"),
			("from_date", "Ledger from date"),
			("to_date", "Ledger to date"),
			("closing_balance", "Closing balance on to date"),
		],
		"doctypes": ["Customer", "Supplier"],
		"note": "PDF caption",
	},
	AREA_PURCHASE_ORDER_SENDING: {
		"fields": [],
		"doctypes": ["Purchase Order"],
		"note": "PDF caption sent to the supplier. Any field of the purchase order",
	},
	AREA_OUTSTANDING_BALANCE: {
		"fields": [
			("party", "Party ID"),
			("party_name", "Party name"),
			("party_type", "Party type (Customer / Supplier / Employee)"),
			("amount", "Balance amount"),
			("balance_type", "Dr / Cr"),
			("balance_note", "payable by you / payable to you"),
			("as_on_date", "Balance as on date"),
			("due_date", "Due date set in the report"),
			("company", "Company"),
		],
		"doctypes": ["Customer", "Supplier", "Employee"],
		"note": "A line whose placeholders are all blank (e.g. no due date) is left out",
	},
}


@frappe.whitelist()
def get_template_fields(usage_area, doctype=None):
	"""Placeholders an SSPL WhatsApp Template written for usage_area can use: the area's own, then
	every field of `doctype` (one of the area's doctypes, default the first)."""
	spec = TEMPLATE_AREA_FIELDS.get(usage_area)
	if not spec:
		return None
	doctype = doctype if doctype in spec["doctypes"] else spec["doctypes"][0]
	fields = [{"placeholder": key, "label": _(label)} for key, label in spec["fields"]]
	own = {f["placeholder"] for f in fields}
	if frappe.db.exists("DocType", doctype):
		meta = frappe.get_meta(doctype)
		if "name" not in own:
			fields.append({"placeholder": "name", "label": _("ID")})
		fields += [
			{"placeholder": df.fieldname, "label": _(df.label or df.fieldname)}
			for df in meta.fields
			if df.fieldtype not in NO_VALUE_FIELDTYPES and df.fieldname not in own
		]
	return {
		"note": _(spec["note"]) if spec["note"] else "",
		"own_count": len(spec["fields"]),
		"doctype": doctype,
		"doctypes": [d for d in spec["doctypes"] if frappe.db.exists("DocType", d)],
		"fields": fields,
	}


def _area_template(area, user=None):
	"""SSPL WhatsApp Template for `area`: the one listing the user, else the area's All Users one."""
	user = user or frappe.session.user
	own = frappe.get_all(
		TEMPLATE_DOCTYPE,
		filters=[["usage_area", "=", area], ["SSPL WhatsApp Template User", "user", "=", user]],
		pluck="name",
		limit=1,
	)
	if own:
		return own[0]
	return frappe.db.get_value(TEMPLATE_DOCTYPE, {"usage_area": area, "all_users": 1}) or ""


def _render_template(template_name, values):
	"""Message of the SSPL WhatsApp Template named template_name, each {{placeholder}} filled from
	values (unknown ones left as written). None when no name is set or the template is missing, so
	the caller sends its own text."""
	if not template_name:
		return None
	message = frappe.db.get_value("SSPL WhatsApp Template", template_name, "message")
	if not message:
		frappe.log_error(
			title="WhatsApp template not found", message=f"No SSPL WhatsApp Template {template_name!r}"
		)
		return None
	return TEMPLATE_PLACEHOLDER.sub(
		lambda m: str(values[m.group(1)]) if values.get(m.group(1)) not in (None, "") else m.group(0), message
	)


# field types with no value of their own to put in a message
NO_VALUE_FIELDTYPES = {
	"Section Break", "Column Break", "Tab Break", "HTML", "Button", "Image", "Fold", "Heading",
	"Table", "Table MultiSelect", "Attach", "Attach Image", "Password", "Signature", "Geolocation",
}


def _doc_values(doctype, name):
	"""Every plain field of the document, formatted as the desk shows it (currency, dates…), keyed by
	fieldname, plus name, so a template can use {{grand_total}}, {{posting_date}} or any other field."""
	if not doctype or not name or not frappe.db.exists(doctype, name):
		return {}
	doc = frappe.get_doc(doctype, name)
	values = {"name": doc.name}
	for df in doc.meta.fields:
		if df.fieldtype in NO_VALUE_FIELDTYPES:
			continue
		value = doc.get(df.fieldname)
		if value in (None, ""):
			continue
		values[df.fieldname] = frappe.format_value(value, df, doc) if df.fieldtype != "Data" else value
	return values


def _linked_row(settings, message=None, session_id=None):
	"""The current user's session row, which must already be linked on the gateway.

	`session_id` is the one the browser stored at login (see get_my_session). It is only trusted
	when it is still this user's session, so a browser can never send through someone else's.
	Administrator may also use the session of the user whose settings it inherits."""
	row = _session_row(settings)
	if session_id and (not row or session_id != row.session_id):
		inherited = frappe.session.user in INHERIT_USERS and next(
			(r for r in settings.sessions if r.session_id == session_id), None
		)
		if not inherited:
			frappe.throw(_("Your WhatsApp session has changed. Reload the page and try again."))
		row = inherited
	if not row or not row.session_id:
		frappe.throw(
			message
			or _(
				"No WhatsApp session is linked for you. Ask an administrator to assign one in SSPL WhatsApp Settings."
			)
		)
	return row


def _managed_row(settings, session_name):
	"""A session row picked on the WhatsApp Link page."""
	row = next((r for r in settings.sessions if r.session_name == session_name), None)
	if not row:
		frappe.throw(_("No session named {0} in SSPL WhatsApp Settings").format(session_name))
	return row


def _store_session(row, session):
	"""Mirror the gateway's view of the session onto its row."""
	values = {
		"session_id": session.get("id") or "",
		"status": session.get("status") or "",
		"phone": session.get("phone") or "",
		"push_name": session.get("pushName") or "",
	}
	frappe.db.set_value(SESSION_DOCTYPE, row.name, values, update_modified=False)
	row.update(values)


def _fetch_session(settings, row):
	"""The row's session as OpenWA reports it, or None when it does not exist there."""
	if row.session_id:
		try:
			return _call(settings, "GET", f"/sessions/{row.session_id}")
		except OpenWAError as e:
			if e.status_code != 404:
				raise

	# Stored id missing or stale (session deleted on the dashboard): look it up by name
	found = _call(settings, "GET", "/sessions", params={"name": row.session_name})
	return found[0] if found else None


def _status_payload(settings, row, session):
	payload = {
		"session_name": row.session_name,
		"status": session.get("status") if session else "not_created",
		"session_id": (session or {}).get("id") or "",
		"phone": (session or {}).get("phone") or "",
		"push_name": (session or {}).get("pushName") or "",
		"engine_loaded": bool((session or {}).get("engineLoaded")),
		"last_error": (session or {}).get("lastError") or "",
		"restriction": (session or {}).get("restriction"),
		"qr": "",
	}

	if session and session.get("status") == QR_READY:
		try:
			payload["qr"] = _call(settings, "GET", f"/sessions/{session['id']}/qr").get("qrCode") or ""
		except OpenWAError as e:
			# 400 = the QR rotated out or the scan just landed; the next poll catches up
			if e.status_code != 400:
				raise
	return payload


def _use_stored_history(e):
	"""True when a live /history read failed in a way the stored /messages copy can cover."""
	return e.status_code == 501 or e.code == TIMEOUT_CODE


def _guarded(fn):
	"""Turn gateway failures into a clean message for the page."""
	try:
		return fn()
	except OpenWAError as e:
		if e.status_code == 429:
			# Expected and temporary: answer 429 with no popup or Error Log, so the page backs off quietly
			raise frappe.RateLimitExceededError(str(e)) from e
		frappe.throw(str(e), title=_("OpenWA"))


@frappe.whitelist()
def get_settings():
	_require_manager()
	settings = _settings()
	return {
		"base_url": settings.base_url,
		# The key itself never leaves the server
		"has_api_key": bool(settings.get_password("api_key", raise_exception=False)),
		"sessions": [
			{
				"session_name": r.session_name,
				"users": _session_users(settings, r.session_name),
				"status": r.status or "",
				"phone": r.phone or "",
				"push_name": r.push_name or "",
				"auto_reconnect": bool(r.auto_reconnect),
			}
			for r in settings.sessions
		],
		# Users a session can be assigned to on the WhatsApp Link page
		"users": frappe.get_all(
			"User",
			filters={"enabled": 1, "user_type": "System User"},
			fields=["name", "full_name"],
			order_by="full_name asc",
		),
	}


def _parse_users(users):
	if isinstance(users, str):
		users = frappe.parse_json(users) if users.strip() else []
	return [u for u in dict.fromkeys(users or []) if u]


def _set_session_users(settings, session_name, users):
	"""Make `users` exactly the Users per Session rows of `session_name`. A user moved here from
	another session leaves that one, since each user has one session."""
	moved = set(users)
	keep = [r for r in settings.session_users if r.session_name != session_name and r.user not in moved]
	settings.set("session_users", [])
	for r in keep:
		settings.append("session_users", {"user": r.user, "session_name": r.session_name})
	for user in users:
		settings.append("session_users", {"user": user, "session_name": session_name})


@frappe.whitelist(methods=["POST"])
def add_session(session_name, users=None, auto_reconnect=1):
	"""Add a session row; it is created on the gateway by its first connect()."""
	_require_manager()
	settings = _settings()
	settings.append(
		"sessions", {"session_name": (session_name or "").strip(), "auto_reconnect": int(auto_reconnect)}
	)
	_set_session_users(settings, session_name.strip(), _parse_users(users))
	settings.save()
	return get_settings()


@frappe.whitelist(methods=["POST"])
def update_session(session_name, users=None, auto_reconnect=1):
	"""Change who works through a session and whether Auto Reconnect restarts it."""
	_require_manager()
	settings = _settings()
	row = _managed_row(settings, session_name)
	row.auto_reconnect = int(auto_reconnect)
	_set_session_users(settings, session_name, _parse_users(users))
	settings.save()
	return get_settings()


@frappe.whitelist(methods=["POST"])
def remove_session(session_name):
	"""Drop a session row and its users. The gateway keeps the session; unlink it first to free
	the number."""
	_require_manager()
	settings = _settings()
	settings.remove(_managed_row(settings, session_name))
	settings.set("session_users", [r for r in settings.session_users if r.session_name != session_name])
	settings.save()
	return get_settings()


# POST because it mirrors the gateway's status onto the settings, and Frappe only commits writes
# made during unsafe requests
@frappe.whitelist(methods=["POST"])
def get_status(session_name):
	_require_manager()

	def run():
		settings = _settings()
		row = _managed_row(settings, session_name)
		session = _fetch_session(settings, row)
		if session:
			_store_session(row, session)
		return _status_payload(settings, row, session)

	return _guarded(run)


@frappe.whitelist(methods=["POST"])
def connect(session_name):
	"""Create the session on the gateway if needed and start it; the QR follows via get_status()."""
	_require_manager()

	def run():
		settings = _settings()
		row = _managed_row(settings, session_name)
		session = _fetch_session(settings, row)
		if not session:
			session = _call(settings, "POST", "/sessions", json={"name": row.session_name})

		# engineLoaded, not status: "disconnected" also covers an engine still backing off
		if not session.get("engineLoaded"):
			try:
				session = _call(settings, "POST", f"/sessions/{session['id']}/start", timeout=START_TIMEOUT)
			except OpenWAError as e:
				# 400 = already started / starting, which is what we wanted
				if e.status_code != 400 or "maximum concurrent" in str(e).lower():
					raise
				session = _call(settings, "GET", f"/sessions/{session['id']}")

		_store_session(row, session)
		# A person pressed Connect, so Auto Reconnect's backoff starts over
		frappe.cache.hdel(RESTARTS_CACHE_KEY, row.session_name)
		if settings.webhook_url:
			try:
				_register_webhook(settings, session["id"])
			except OpenWAError as e:
				# Live updates are a nicety; the chat page still polls without them
				frappe.logger("whatsapp").warning(
					f"WhatsApp webhook not registered for {row.session_name}: {e}"
				)
		return _status_payload(settings, row, session)

	return _guarded(run)


@frappe.whitelist(methods=["POST"])
def disconnect(session_name):
	"""Stop the engine. The pairing is kept, so connect() resumes without a scan."""
	_require_manager()

	def run():
		settings = _settings()
		row = _managed_row(settings, session_name)
		session = _fetch_session(settings, row)
		if session and session.get("engineLoaded"):
			session = _call(settings, "POST", f"/sessions/{session['id']}/stop")
		if session:
			_store_session(row, session)
		return _status_payload(settings, row, session)

	return _guarded(run)


@frappe.whitelist(methods=["POST"])
def logout(session_name):
	"""Unlink this device from the WhatsApp account. The next connect needs a fresh QR scan."""
	_require_manager()

	def run():
		settings = _settings()
		row = _managed_row(settings, session_name)
		session = _fetch_session(settings, row)
		if not session:
			return _status_payload(settings, row, None)
		if not session.get("engineLoaded"):
			frappe.throw(_("Connect the session first — WhatsApp can only unlink a running session"))
		try:
			_call(settings, "POST", f"/sessions/{session['id']}/logout", timeout=START_TIMEOUT)
		except OpenWAError as e:
			# Torn down locally but WhatsApp did not confirm; the phone may still list the device
			if e.code != "SESSION_LOGOUT_INCOMPLETE":
				raise
			frappe.msgprint(
				_(
					"Logged out here, but WhatsApp did not confirm. Remove the device from Linked Devices on the phone."
				)
			)
		session = _call(settings, "GET", f"/sessions/{session['id']}")
		_store_session(row, session)
		return _status_payload(settings, row, session)

	return _guarded(run)


@frappe.whitelist()
def list_gateway_sessions():
	"""Names of the sessions that exist on the gateway, for the Session Name dropdowns."""
	_require_manager()
	return _guarded(
		lambda: sorted(s.get("name") for s in _call(_settings(), "GET", "/sessions") if s.get("name"))
	)


@frappe.whitelist()
def get_gateway_session(session_name):
	"""A gateway session's id, status, number and profile, to fill a row picked in the settings form."""
	_require_manager()

	def run():
		found = _call(_settings(), "GET", "/sessions", params={"name": session_name})
		session = found[0] if found else {}
		return {
			"session_id": session.get("id") or "",
			"status": session.get("status") or "",
			"phone": session.get("phone") or "",
			"push_name": session.get("pushName") or "",
		}

	return _guarded(run)


@frappe.whitelist(methods=["POST"])
def refresh_sessions():
	"""Mirror every row's session from the gateway, for the settings form."""
	_require_manager()

	def run():
		settings = _settings()
		for row in settings.sessions:
			session = _fetch_session(settings, row)
			if session:
				_store_session(row, session)
				row.session_id = session.get("id") or ""

	return _guarded(run)


def _down_long_enough(session):
	"""A disconnected session the gateway has given up on, not one mid-way through its own backoff
	(which writes `disconnected` too, and waits up to 5 minutes between tries)."""
	if (session.get("lastError") or "").startswith(GATEWAY_RECONNECTING):
		return False
	updated = session.get("updatedAt")
	if not updated:
		return True
	since = datetime.now(timezone.utc) - datetime.fromisoformat(updated.replace("Z", "+00:00"))
	return since > STALE_DISCONNECT


def _needs_restart(session):
	"""Only a linked session the gateway has stopped trying with. `action_required`, a restriction or
	an unlinked session (no number) needs a person on the OpenWA dashboard, not a restart."""
	if not session or not session.get("phone") or session.get("restriction"):
		return False
	if session.get("engineLoaded"):
		return False
	status = session.get("status")
	return status == FAILED or (status == DISCONNECTED and _down_long_enough(session))


def auto_reconnect_sessions():
	"""Scheduler: restart sessions that went offline and stayed there.

	OpenWA retries a dropped connection by itself, but a session whose browser engine crashed
	(`failed`) or whose retries ran out (`disconnected`) stays down until someone presses Start.
	A deliberate Stop on the dashboard also reads `disconnected`, so untick Auto Reconnect on a row
	to keep it stopped."""
	settings = _settings()
	if not settings.base_url or not settings.get_password("api_key", raise_exception=False):
		return

	logger = frappe.logger("whatsapp")
	for row in settings.sessions:
		if not row.auto_reconnect:
			continue
		try:
			session = _fetch_session(settings, row)
			restarts = frappe.cache.hget(RESTARTS_CACHE_KEY, row.session_name)
			# Up for a while since the last restart: back from a one-off, not flapping
			if (
				restarts
				and (session or {}).get("status") == READY
				and now_datetime() - get_datetime(restarts["last"]) > STABLE_FOR
			):
				frappe.cache.hdel(RESTARTS_CACHE_KEY, row.session_name)
				restarts = None
			if not _needs_restart(session):
				continue

			restarts = restarts or {"count": 0, "next": None}
			if restarts["count"] >= MAX_RESTARTS:
				continue
			if restarts["next"] and now_datetime() < get_datetime(restarts["next"]):
				continue
			restarts["count"] += 1
			restarts["last"] = str(now_datetime())
			if restarts["count"] < MAX_RESTARTS:
				restarts["next"] = str(now_datetime() + RESTART_BACKOFF[restarts["count"] - 1])
			else:
				frappe.log_error(
					title=_("WhatsApp session {0} keeps going offline").format(row.session_name),
					message=_(
						"Auto Reconnect has now restarted it {0} times without it staying up, and stops "
						"trying after this one. Check the session on the OpenWA dashboard; once it has "
						"been ready for an hour Auto Reconnect resumes."
					).format(MAX_RESTARTS),
				)
			frappe.cache.hset(RESTARTS_CACHE_KEY, row.session_name, restarts)

			logger.info(
				f"Restarting WhatsApp session {row.session_name} ({session.get('status')}), "
				f"attempt {restarts['count']} of {MAX_RESTARTS}"
			)
			try:
				session = _call(settings, "POST", f"/sessions/{session['id']}/start", timeout=START_TIMEOUT)
			except OpenWAError as e:
				# The gateway answers once the engine is up; a slow launch still carries on there
				if not isinstance(e.__cause__, requests.Timeout):
					raise
				continue
			_store_session(row, session)
		except OpenWAError as e:
			logger.warning(f"WhatsApp session {row.session_name} could not be restarted: {e}")


@frappe.whitelist()
def get_my_session(user=None):
	"""The session the logged-in user sends through: their own row, else the shared one.
	Administrator gets the session of `user`, the user whose settings it inherits."""
	_require_desk_user()
	settings = _settings()
	row = _session_row(settings, _inheritable_user(user))
	if not row:
		return None
	return {
		"session_name": row.session_name,
		"session_id": row.session_id or "",
		"shared": not _session_users(settings, row.session_name),
	}


# ─── Live chat updates: OpenWA pushes message events here instead of the page polling for them ───

WEBHOOK_METHOD = "ssplbilling.api.whatsapp_api.openwa_webhook"
# Named, not "*": only what the chat page shows. message.edited is accepted by every OpenWA version
# and simply never fires where the gateway does not forward edits.
WEBHOOK_EVENTS = ["message.received", "message.sent", "message.ack", "message.revoked", "message.edited"]
CHAT_EVENT = "whatsapp_chat_event"


def _webhook_target(settings):
	return f"{(settings.webhook_url or '').strip().rstrip('/')}/api/method/{WEBHOOK_METHOD}"


def _webhook_secret(settings):
	"""The signing secret, created (and saved) the first time a webhook is registered."""
	secret = settings.get_password("webhook_secret", raise_exception=False)
	if not secret:
		secret = secrets.token_urlsafe(32)
		settings.webhook_secret = secret
		settings.flags.ignore_permissions = True
		settings.save()
	return secret


def _register_webhook(settings, session_id):
	"""Create or update this session's webhook on the gateway; safe to repeat."""
	target = _webhook_target(settings)
	body = {"url": target, "events": WEBHOOK_EVENTS, "secret": _webhook_secret(settings)}
	existing = _call(settings, "GET", f"/sessions/{session_id}/webhooks")
	hooks = existing if isinstance(existing, list) else (existing or {}).get("webhooks") or []
	mine = next((h for h in hooks if (h.get("url") or "").rstrip("/") == target), None)
	if mine:
		saved = _call(settings, "PUT", f"/sessions/{session_id}/webhooks/{mine['id']}", json=body)
	else:
		saved = _call(settings, "POST", f"/sessions/{session_id}/webhooks", json=body)
	return (saved or {}).get("id") or (mine or {}).get("id")


def _test_webhook(settings, session_id, webhook_id):
	"""Have OpenWA send its test push to ERPNext now; returns (ok, what to tell the person)."""
	res = _call(settings, "POST", f"/sessions/{session_id}/webhooks/{webhook_id}/test", timeout=30) or {}
	code = res.get("statusCode")
	if res.get("success"):
		return True, _("Live updates working: OpenWA reached ERPNext and the signature matched.")
	error = res.get("error") or ""
	if "not allowed" in error.lower():
		hint = _(
			"OpenWA blocks this private address. Add SSRF_ALLOWED_HOSTS={0} to the OpenWA container's "
			"environment and restart it."
		).format(urlparse(_webhook_target(settings)).hostname)
	elif code == 401:
		hint = _("ERPNext rejected the signature. Press Live Updates again to resend the secret.")
	elif code in (403, 404) or (code and 300 <= code < 400):
		hint = _(
			"Something other than ERPNext answered ({0}): use the direct ERPNext port, not one behind a "
			"login proxy."
		).format(code)
	elif code:
		hint = _("ERPNext answered HTTP {0}. Check the Error Log.").format(code)
	else:
		hint = _("OpenWA could not reach {0}: {1}. Check 'ERPNext URL for OpenWA' and the port.").format(
			settings.webhook_url, error or _("no answer")
		)
	return False, _("Live updates not working. {0}").format(hint)


@frappe.whitelist(methods=["POST"])
def register_webhook(session_name):
	"""WhatsApp Link page: point this session's message events at ERPNext."""
	_require_manager()

	def run():
		settings = _settings()
		if not (settings.webhook_url or "").strip():
			frappe.throw(_("Set 'ERPNext URL for OpenWA' in SSPL WhatsApp Settings first"))
		row = _managed_row(settings, session_name)
		session = _fetch_session(settings, row)
		if not session:
			frappe.throw(
				_("Session {0} is not on the gateway yet; press Link Number first").format(session_name)
			)
		webhook_id = _register_webhook(settings, session["id"])
		if webhook_id:
			ok, message = _test_webhook(settings, session["id"], webhook_id)
		else:
			ok, message = False, _("Webhook saved, but OpenWA returned no id to test it with.")
		return {"url": _webhook_target(settings), "ok": ok, "message": message}

	return _guarded(run)


def _event_chat_id(data):
	chat_id = data.get("chatId")
	if not chat_id and data.get("from") is not None:
		chat_id = data.get("to") if data.get("fromMe") else data.get("from")
	return chat_id or ""


def _refresh_list_cache(session_id, event, data):
	"""Drop this session's cached chat lists, but first patch a new or sent message into the page's
	list (list_chats' default limit) and keep it, so the reload every push triggers costs no gateway
	call. Anything this cannot patch exactly (a chat not in the list, an edit or a deletion that may
	change the preview, a payload without a time) is simply dropped and read fresh, as before."""
	key = f"ssplbilling:wa_list:{session_id}:{LIST_DEFAULT_LIMIT}"
	patched = None
	try:
		if event in ("message.received", "message.sent"):
			patched = _patched_chat_list(frappe.cache.get_value(key), data)
	except Exception:
		patched = None
	frappe.cache.delete_keys(f"ssplbilling:wa_list:{session_id}:")
	if patched is not None:
		frappe.cache.set_value(key, patched, expires_in_sec=LIST_CACHE_SECONDS)


def _patched_chat_list(cached, data):
	"""A copy of OpenWA's raw chat list with `data` (a message.received / message.sent payload) as its
	chat's last message, that chat first; None when the message cannot be placed."""
	chat_id = _event_chat_id(data)
	timestamp = frappe.utils.cint(data.get("timestamp"))
	if not cached or not chat_id or not timestamp:
		return None
	# Copies: get_value may hand back the worker's in-memory cached object
	chats = [dict(c) for c in cached]
	index = next((i for i, c in enumerate(chats) if c.get("id") == chat_id), None)
	if index is None:
		return None
	chat = chats.pop(index)
	chat["timestamp"] = max(frappe.utils.cint(chat.get("timestamp")), timestamp)
	# As OpenWA lists it: a location's body is a base64 map thumbnail, so the preview is a pin
	chat["lastMessage"] = "📍" if data.get("type") == "location" else (data.get("body") or None)
	chat["lastMessageType"] = data.get("type") or None
	if not data.get("fromMe"):
		chat["unreadCount"] = frappe.utils.cint(chat.get("unreadCount")) + 1
	return [chat, *chats]


@frappe.whitelist(allow_guest=True, methods=["POST"])
def openwa_webhook():
	"""Receiver for OpenWA's signed webhook pushes. Makes no gateway call: it refreshes this session's
	cached chat list and tells the session's chat pages what changed, over the realtime socket."""
	settings = _settings()
	secret = settings.get_password("webhook_secret", raise_exception=False)
	body = frappe.request.get_data() or b""
	sent = frappe.get_request_header("X-OpenWA-Signature") or ""
	expected = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest() if secret else ""
	if not expected or not hmac.compare_digest(sent, expected):
		frappe.local.response["http_status_code"] = 401
		return {"ok": False}

	try:
		payload = frappe.parse_json(body.decode() or "{}")
	except ValueError:
		return {"ok": False}
	session_id = payload.get("sessionId") or ""
	row = next((r for r in settings.sessions if r.session_id and r.session_id == session_id), None)
	# Always 200 once signed: an unknown session or event is nothing to retry
	if not row or payload.get("event") not in WEBHOOK_EVENTS:
		return {"ok": True}

	data = payload.get("data") or {}
	# A tick changes no chat-list field: leave the cache so the next poll of any tab stays free
	if payload["event"] != "message.ack":
		_refresh_list_cache(session_id, payload["event"], data)
		frappe.cache.delete_value(f"ssplbilling:wa_search:{session_id}:chats")
	# Ids and the tick only, never the message text
	message = {
		"session_id": session_id,
		"event": payload["event"],
		"chat_id": _event_chat_id(data),
		"message_id": data.get("messageId") or data.get("revokedId") or data.get("id") or "",
		"status": data.get("status") or "",
	}
	users = _session_users(settings, row.session_name)
	if users:
		for user in {*users, *INHERIT_USERS}:
			frappe.publish_realtime(CHAT_EVENT, message, user=user)
	else:
		# The shared session: every desk user may chat through it; pages ignore other sessions' ids
		frappe.publish_realtime(CHAT_EVENT, message)
	return {"ok": True}


@frappe.whitelist()
def get_gateway_state(session_id=None):
	"""Whether this user's bills can go out through OpenWA right now. Called by the print dialog."""
	settings = _settings()
	try:
		row = _linked_row(settings, session_id=session_id)
	except frappe.ValidationError:
		return {"ready": False}
	try:
		session = _call(settings, "GET", f"/sessions/{row.session_id}", timeout=STATE_TIMEOUT)
	except frappe.ValidationError:
		return {"ready": False}
	return {"ready": session.get("status") == READY}


def _whatsapp_id(settings, row, number, timeout=REQUEST_TIMEOUT):
	"""Canonical chat id when the (normalized) number has a WhatsApp account, else None."""
	check = _call(settings, "GET", f"/sessions/{row.session_id}/contacts/check/{number}", timeout=timeout)
	if not check.get("exists"):
		return None
	return check.get("whatsappId") or f"{number}@c.us"


def _chat_id(settings, row, phone):
	number = normalize_whatsapp_number(phone)
	if not number:
		frappe.throw(_("No WhatsApp number"))
	chat_id = _whatsapp_id(settings, row, number)
	if not chat_id:
		frappe.throw(_("{0} is not on WhatsApp").format(number))
	return number, chat_id


def _message_id(value):
	"""OpenWA returns messageId either as a string or as the whatsapp-web.js id object
	({fromMe, remote, id, _serialized}); the log's Data field takes only the string."""
	if isinstance(value, dict):
		value = value.get("_serialized") or value.get("id")
	return str(value) if value else None


def _log(phone, message_type, content, status, message_id=None, error=None, reference=None):
	reference_doctype, reference_name = reference or (None, None)
	message_id = _message_id(message_id)
	frappe.get_doc(
		{
			"doctype": LOG_DOCTYPE,
			"phone": phone,
			"message_type": message_type,
			"content": content,
			"status": status,
			"message_id": message_id,
			"error": error,
			"reference_doctype": reference_doctype,
			"reference_name": reference_name,
		}
	).insert(ignore_permissions=True)


def _is_number_failure(error):
	"""Whether a failed send says something about the recipient rather than the gateway.

	OpenWA refuses a recipient it cannot resolve with 400. Everything else (gateway unreachable,
	bad key, session not ready, timeouts, 5xx) is the gateway's problem and says nothing about
	the number. A 400 about the session is the gateway's too.
	"""
	if not isinstance(error, OpenWAError):
		# Our own refusals before the gateway was asked, e.g. "not on WhatsApp"
		return True
	return error.status_code == 400 and "session" not in str(error).lower()


def _send(phone, message_type, route, body, content, reference=None, chat_id=None, on_failure=None, row=None):
	"""Send and log through `row`, by default the current user's session. `chat_id` skips the
	WhatsApp lookup when the caller already did it.
	`on_failure(error)` runs with the original error before the failure is reported."""
	settings = _settings()
	row = row or _linked_row(settings)
	if not row.session_id:
		frappe.throw(_("Session {0} is not linked yet").format(row.session_name))

	number = normalize_whatsapp_number(phone)
	try:
		if not chat_id:
			number, chat_id = _chat_id(settings, row, phone)
		result = _call(
			settings,
			"POST",
			f"/sessions/{row.session_id}/messages/{route}",
			json={"chatId": chat_id, **body},
		)
	except frappe.ValidationError as e:
		_log(number, message_type, content, "Failed", error=str(e), reference=reference)
		if on_failure:
			on_failure(e)
		# The failure is worth keeping even though the request is about to roll back
		frappe.db.commit()
		frappe.throw(str(e), title=_("WhatsApp send failed"))

	_log(number, message_type, content, "Sent", message_id=result.get("messageId"), reference=reference)
	return {"phone": number, "message_id": _message_id(result.get("messageId"))}


@frappe.whitelist(methods=["POST"])
def send_test(session_name, phone, text):
	_require_manager()
	row = _managed_row(_settings(), session_name)
	return _send(phone, "Text", "send-text", {"text": text}, text, row=row)


@frappe.whitelist(methods=["POST"])
def send_document(doctype, document_name, pdf_base64, filename, caption="", session_id=None):
	"""Send a bill PDF the print dialog already rendered to the party's WhatsApp.

	The number is looked up here from the bill's party, never taken from the caller, so the
	business number can only ever message the party a bill belongs to. A missing number, one with
	no WhatsApp account, or one WhatsApp refused on sending comes back as `needs_number` instead of
	an error, so the dialog can ask for a new one and store it on the party with
	save_party_whatsapp(). A party with no WhatsApp number is sent to its mobile number, which is
	then stored as its WhatsApp number (`saved_from_mobile`).
	"""
	_require_desk_user()
	check_document_read(doctype, document_name)
	settings = _settings()
	row = _linked_row(settings, session_id=session_id)

	party_doctype, party = get_party_link(doctype, document_name)
	if not party:
		frappe.throw(_("This document has no customer or supplier to send it to"))
	reference = _send_reference(doctype, document_name)
	if not _party_whatsapp_enabled(party_doctype, party):
		# The saved number is not to be used: ask every time, see send_document_to_number()
		return {"needs_number": True, "party_type": party_doctype, "reason": "disabled", "phone": ""}
	number = normalize_whatsapp_number(get_party_saved_whatsapp(party_doctype, party))
	# No WhatsApp number stored: try the mobile, and keep it as the WhatsApp number once a bill
	# reaches it, so the next bill finds it without the fallback
	from_mobile = not number
	if from_mobile:
		number = normalize_whatsapp_number(get_party_mobile(party_doctype, party))
	if not number:
		return {"needs_number": True, "party_type": party_doctype, "reason": "missing", "phone": ""}

	if _party_number_valid(party_doctype, party, number):
		chat_id = f"{number}@c.us"
	else:
		try:
			chat_id = _whatsapp_id(settings, row, number)
		except OpenWAError as e:
			frappe.throw(str(e), title=_("WhatsApp send failed"))
		_record_party_status(party_doctype, party, number, VALID if chat_id else INVALID)
		if not chat_id:
			# Kept although the request returns normally: Frappe commits POSTs
			return {"needs_number": True, "party_type": party_doctype, "reason": "invalid", "phone": number}

	body = _bill_body(pdf_base64, filename, caption)
	number_failure = {}

	def on_failure(error):
		# A send refused over the recipient is the one thing that makes a Valid number worth
		# checking again; a gateway outage says nothing about the number, so it stays as it was
		if _is_number_failure(error):
			_record_party_status(party_doctype, party, number, NOT_CHECKED)
			number_failure["error"] = str(error)

	try:
		sent = _send(
			number,
			"Document",
			"send-document",
			body,
			caption,
			reference=reference,
			chat_id=chat_id,
			on_failure=on_failure,
			row=row,
		)
	except frappe.ValidationError:
		if not number_failure:
			raise
		# The number itself was refused: let the dialog ask for a new one instead of erroring.
		# The failure is already logged and committed by _send.
		frappe.clear_messages()
		return {
			"needs_number": True,
			"party_type": party_doctype,
			"reason": "failed",
			"phone": number,
			"error": number_failure["error"],
		}

	# Saved only after the bill went through, so a mobile WhatsApp refused never becomes the
	# stored WhatsApp number. The bill is already sent: a Contact that will not save is logged,
	# not reported as a failed send.
	if from_mobile:
		frappe.db.savepoint("save_whatsapp_from_mobile")
		try:
			_set_contact_whatsapp(party_doctype, party, number)
		except Exception:
			frappe.db.rollback(save_point="save_whatsapp_from_mobile")
			frappe.log_error(title=f"Could not save WhatsApp number for {party_doctype} {party}")
			from_mobile = False
	return {**sent, "saved_from_mobile": from_mobile}


@frappe.whitelist(methods=["POST"])
def send_receipt_pay_link(order_id, session_id=None, with_bill=0, print_template=None):
	"""Send a pending Paytm receipt's pay link to the customer's WhatsApp: a receipt or bill QR's
	picture, a payment request's Paytm paymentUrl, or a receipt's or bill's Paytm payment link
	(create_receipt_qr / create_qr as_link). with_bill sends the bill PDF first, rendered with print_template when given (see
	_bill_pdf).

	The number and link are read from the row, never taken from the caller, so this can only
	message the number the receipt was made for."""
	_require_desk_user()
	from ssplbilling.api.paytm_api import _qr_expires_in

	txn = frappe.db.get_value(
		"SSPL Paytm Transaction",
		order_id,
		["order_id", "channel", "status", "customer", "sales_invoice", "customer_mobile", "amount", "short_url", "qr_data", "creation"],
		as_dict=True,
	)
	is_qr = bool(txn) and txn.channel == "QR"
	is_bill_link = bool(txn) and txn.channel == "Link" and bool(txn.sales_invoice)
	is_link = bool(txn) and txn.channel == "Link"
	# a bill's QR or pay link (cashier desk) carries the invoice instead of the customer
	if txn and (is_qr or is_bill_link) and txn.sales_invoice:
		txn.customer = frappe.db.get_value("Sales Invoice", txn.sales_invoice, "customer")
	elif txn and txn.sales_invoice:
		txn.customer = None
	if not txn or not txn.customer or not (is_qr or is_link):
		frappe.throw(_("{0} is not a Paytm receipt QR or payment link").format(order_id))
	if txn.status != "Pending" or not (txn.qr_data if is_qr else txn.short_url):
		frappe.throw(_("Only a pending receipt can be sent"))
	minutes_left = _qr_expires_in("QR", txn.status, txn.creation) // 60 if is_qr else 0
	if is_qr and minutes_left <= 0:
		frappe.throw(_("This QR has expired; generate a new one"))
	if not txn.customer_mobile:
		frappe.throw(_("The receipt has no mobile number"))
	return _send_pay_link(txn, minutes_left, with_bill, session_id, print_template=print_template)


@frappe.whitelist(methods=["POST"])
def send_mock_pay_link(
	invoice_name, mobile, amount, order_id, with_bill=0, session_id=None, print_template=None
):
	"""Dev only (developer_mode): send a pay-link message for a browser-side mock Paytm order
	(frontend utils/devMock.js) so the real WhatsApp / template output can be checked. The link is
	an unpayable placeholder."""
	_require_desk_user()
	if not frappe.conf.developer_mode:
		frappe.throw(_("Mock pay links can only be sent with developer_mode on"))
	if not str(order_id).startswith("MOCK-"):
		frappe.throw(_("Only mock orders can be sent this way"))
	frappe.has_permission("Sales Invoice", "read", doc=invoice_name, throw=True)
	txn = frappe._dict(
		order_id=order_id,
		sales_invoice=invoice_name,
		customer=frappe.db.get_value("Sales Invoice", invoice_name, "customer"),
		customer_mobile=mobile,
		amount=frappe.utils.flt(amount, 2),
		channel="QR",
		qr_data=f"https://example.invalid/mock-pay/{order_id}",
	)
	if not txn.customer or not mobile:
		frappe.throw(_("Mock pay link needs a bill and a mobile number"))
	return _send_pay_link(txn, 10, with_bill, session_id, test=True, print_template=print_template)


def _send_pay_link(txn, minutes_left, with_bill, session_id, test=False, print_template=None):
	"""Build the pay-link message (WhatsApp template for the usage area, else the built-in text) and
	send it. A QR goes as its picture with the message as caption, after the bill PDF for Bill + QR:
	UPI apps refuse an unsigned upi:// link opened from a chat but pay the same QR scanned from the
	gallery (only up to Rs 2000). A payment request or bill pay link goes as text with its https
	Paytm link, which opens Paytm's page to pay in any UPI app, after the bill PDF for Bill + Link."""
	is_qr = txn.channel == "QR"
	settings = _settings()
	row = _linked_row(settings, session_id=session_id)
	customer_name = frappe.db.get_value("Customer", txn.customer, "customer_name") or txn.customer
	amount = frappe.utils.fmt_money(txn.amount, precision=2)
	hide_bill_no = bool(txn.sales_invoice) and _hide_bill_no(txn.sales_invoice)
	if is_qr and txn.sales_invoice and not hide_bill_no:
		text = _(
			"Dear {0}, please pay Rs. {1} for bill {2} to Sundaram and Sons by scanning this QR in any UPI app (valid for {3} minutes)"
		).format(customer_name, amount, txn.sales_invoice, max(1, minutes_left))
	elif is_qr:
		text = _(
			"Dear {0}, please pay Rs. {1} to Sundaram and Sons by scanning this QR in any UPI app (valid for {2} minutes)"
		).format(customer_name, amount, max(1, minutes_left))
	elif txn.sales_invoice and not hide_bill_no:
		text = _("Dear {0}, please pay Rs. {1} for bill {2} to Sundaram and Sons using this link: {3}").format(
			customer_name, amount, txn.sales_invoice, txn.short_url
		)
	else:
		text = _("Dear {0}, please pay Rs. {1} to Sundaram and Sons using this Paytm link: {2}").format(
			customer_name, amount, txn.short_url
		)
	# the WhatsApp template set for this usage area replaces the built-in text when it can be used;
	# Bill + Link falls back to the plain pay link's template
	with_bill = frappe.utils.cint(with_bill) and txn.sales_invoice
	if not txn.sales_invoice:
		template_name = _area_template(AREA_RECEIPT_PAY_LINK)
	elif with_bill:
		template_name = _area_template(AREA_BILL_UPI_LINK) or _area_template(AREA_UPI_PAY_LINK)
	else:
		template_name = _area_template(AREA_UPI_PAY_LINK)
	text = (
		_render_template(
			template_name,
			{
				# any field of the bill (or of the customer, for a receipt), then the pay link's own
				**(
					_doc_values("Sales Invoice", txn.sales_invoice)
					if txn.sales_invoice
					else _doc_values("Customer", txn.customer)
				),
				**({"name": ""} if hide_bill_no else {}),
				"customer_name": customer_name,
				"amount": amount,
				"bill_no": "" if hide_bill_no else txn.sales_invoice or "",
				"valid_minutes": max(1, minutes_left) if is_qr else "",
				"link": txn.qr_data if is_qr else txn.short_url,
			},
		)
		or text
	)
	# a template written for the QR picture may leave the link out; a link message needs it
	if not is_qr and txn.short_url not in text:
		text = f"{text}\n{txn.short_url}"
	reference = ("Sales Invoice", txn.sales_invoice) if test else ("SSPL Paytm Transaction", txn.order_id)
	if with_bill:
		frappe.has_permission("Sales Invoice", "read", doc=txn.sales_invoice, throw=True)
		pdf_base64, filename = _bill_pdf(txn.sales_invoice, print_template, hide_bill_no)
		_send(
			txn.customer_mobile,
			"Document",
			"send-document",
			_bill_body(pdf_base64, filename, ""),
			filename,
			reference=reference,
			row=row,
		)
	if is_qr:
		from ssplbilling.api.paytm_api import _qr_png

		return _send(
			txn.customer_mobile,
			"Image",
			"send-image",
			{
				"base64": _qr_png(txn.qr_data),
				"mimetype": "image/png",
				"filename": f"pay-qr-{txn.order_id}.png",
				"caption": text[:1024],
			},
			text,
			reference=reference,
			row=row,
		)
	return _send(
		txn.customer_mobile,
		"Text",
		"send-text",
		{"text": text},
		text,
		reference=reference,
		row=row,
	)


BILL_PDF_TYPES = ("PDF", "Custom PDF")


def _bill_pdf_templates(user=None):
	"""Print Templates that render a Sales Invoice as a PDF and the user may print with, chosen the
	way the print dialog (PrintOptionsModal.vue) chooses them: the formats of the user's printers
	in SSPL Printer Setting (theirs and those open to everyone), then of their rows in SSPL Billing
	Settings' printer table (else its rows with no user). No such format: every PDF template."""
	from ssplbilling.api.dashboard_api import get_printer_records

	user = user or frappe.session.user
	pdf_templates = frappe.get_all(
		"Print Template",
		filters={"document_type": "Sales Invoice", "format_type": ["in", BILL_PDF_TYPES]},
		pluck="name",
		order_by="name",
	)
	records = get_printer_records()
	legacy = frappe.get_cached_doc("SSPL Billing Settings").get("table_vycb") or []
	legacy_rows = [r for r in legacy if r.user == user] or [r for r in legacy if not r.user]
	allowed = [r["template"] for r in records if r["user"] == user]
	allowed += [r["template"] for r in records if not r["user"]]
	allowed += [r.template for r in legacy_rows]
	# dict keeps the first place of each, so the dialog's order survives
	allowed = [t for t in dict.fromkeys(allowed) if t in pdf_templates]
	return allowed or pdf_templates


def _default_bill_template(invoice_name, templates):
	"""The bill series' print template (SSPL Billing Settings) when it is one of `templates`, else
	the first of them."""
	naming_series = frappe.db.get_value("Sales Invoice", invoice_name, "naming_series")
	settings = frappe.get_cached_doc("SSPL Billing Settings")
	series_template = next(
		(r.print_format for r in settings.billing_series if r.series == naming_series and r.print_format), None
	)
	if series_template in templates:
		return series_template
	return templates[0] if templates else None


def _hide_bill_no(invoice_name):
	"""Whether a message about this bill must leave its number out: an alternative company is set
	in Automatic Entries but the bill's series is not one it mirrors."""
	from ssplbilling.api.automatic_entries_api import get_automatic_entries, should_mirror_sales_invoice

	ae = get_automatic_entries()
	if not ae.alternative_company:
		return False
	# by series alone, so a bill already in the alternative company keeps its number when its
	# series is a mirrored one
	naming_series = frappe.db.get_value("Sales Invoice", invoice_name, "naming_series")
	return not should_mirror_sales_invoice(naming_series, ae)


@frappe.whitelist()
def get_bill_print_templates(invoice_name):
	"""PDF print templates the user may send Bill + Link in, and the one it picks by default."""
	_require_desk_user()
	frappe.has_permission("Sales Invoice", "read", doc=invoice_name, throw=True)
	templates = _bill_pdf_templates()
	return {"templates": templates, "default": _default_bill_template(invoice_name, templates)}


def _bill_pdf(invoice_name, print_template=None, hide_bill_no=False):
	"""Base64 PDF of a sales bill and its file name: print_template when the user may send in it
	(see _bill_pdf_templates), else the default (see _default_bill_template). hide_bill_no leaves
	the bill number out of the file name."""
	templates = _bill_pdf_templates()
	if print_template in templates:
		template = print_template
	else:
		template = _default_bill_template(invoice_name, templates)
	if not template:
		frappe.throw(_("No PDF print template for Sales Invoice; send the link only"))
	pdf_base64 = preview_print_template_pdf(template, invoice_name)
	if not pdf_base64:
		frappe.throw(_("Could not render bill {0} with {1}").format(invoice_name, template))
	if hide_bill_no:
		party = get_party_name("Sales Invoice", invoice_name) or "Bill"
		filename = "{}.pdf".format(scrub_filename(party)[:120])
	else:
		filename = build_preview_filename("Sales Invoice", invoice_name, template)
	return pdf_base64, filename


@frappe.whitelist()
def get_document_caption(doctype, document_name, session_id=None):
	"""Caption for sending a bill / document on WhatsApp, from the SSPL WhatsApp Template for Bill
	Sending (or Ledger / Purchase Order Sending), filled with the document's fields. "" when no template is
	set or usable, so the print modal keeps its built-in caption. Never None: Frappe then leaves
	`message` out of the response and the browser would take the empty object as the caption.
	session_id is no longer needed and only kept so older clients still call it."""
	ledger = check_document_read(doctype, document_name)
	if parse_party_history_name(doctype, document_name):
		# No template area for a purchase history: the print modal's own caption is used
		return ""
	if ledger:
		template_name = _area_template(AREA_LEDGER_SENDING)
		return (_render_template(template_name, _ledger_values(ledger)) if template_name else None) or ""
	# No fallback to Bill Sending: those are worded for customers, with fields an order does not have
	area = AREA_PURCHASE_ORDER_SENDING if doctype == "Purchase Order" else AREA_BILL_SENDING
	template_name = _area_template(area)
	return _render_template(template_name, _doc_values(doctype, document_name)) or ""


def _send_reference(doctype, document_name):
	"""(doctype, name) a sent document is logged against; a party ledger or purchase history is
	logged against its party."""
	party_doc = parse_party_name(doctype, document_name)
	return (party_doc["party_type"], party_doc["party"]) if party_doc else (doctype, document_name)


def _ledger_values(ledger):
	"""Placeholders for a party ledger caption: every field of the party, plus the ledger's
	party / party_name / party_type, its date range and its closing balance on to_date in the
	ledger's company (the default company when none is given, as on the General Ledger page)."""
	party_type, party = ledger["party_type"], ledger["party"]
	values = _doc_values(party_type, party)
	name_field = {"Customer": "customer_name", "Supplier": "supplier_name"}.get(party_type)
	values.update(
		{
			"party": party,
			"party_name": values.get(name_field) or party,
			"party_type": party_type,
		}
	)
	for key in ("from_date", "to_date"):
		if ledger[key]:
			values[key] = frappe.utils.formatdate(ledger[key])
	company = (
		ledger.get("company")
		or frappe.defaults.get_user_default("company")
		or frappe.defaults.get_global_default("company")
	)
	filters = {"party_type": party_type, "party": party, "is_cancelled": 0}
	if company:
		filters["company"] = company
	if ledger["to_date"]:
		filters["posting_date"] = ("<=", ledger["to_date"])
	totals = frappe.get_all(
		"GL Entry", filters=filters, fields=[{"SUM": "debit"}, {"SUM": "credit"}], as_list=True
	)
	debit, credit = (totals[0] if totals else (0, 0)) or (0, 0)
	values["closing_balance"] = frappe.utils.fmt_money(
		frappe.utils.flt(debit) - frappe.utils.flt(credit), currency=frappe.defaults.get_global_default("currency")
	)
	return values


def _bill_body(pdf_base64, filename, caption):
	try:
		head = base64.b64decode(pdf_base64[:8], validate=True)
	except (binascii.Error, TypeError):
		head = b""
	if not head.startswith(b"%PDF"):
		frappe.throw(_("The bill is not a PDF"))
	return {
		"base64": pdf_base64,
		"mimetype": "application/pdf",
		"filename": filename,
		"caption": (caption or "")[:1024],
	}


def _party_whatsapp_enabled(party_doctype, party):
	"""Only customers carry the switch; suppliers always use their saved number."""
	if party_doctype != "Customer":
		return True
	enabled = frappe.db.get_value("Customer", party, "whatsapp_enabled")
	# A row from before the field existed reads None: that is the default, enabled
	return enabled is None or bool(frappe.utils.cint(enabled))


@frappe.whitelist(methods=["POST"])
def send_document_to_number(doctype, document_name, phone, pdf_base64, filename, caption="", session_id=None):
	"""Send a bill to a number the operator typed, for a customer whose WhatsApp is disabled.

	The number is used for this one send only: it is not written to the customer, its contact or
	its WhatsApp status. Allowed only when the bill's customer has WhatsApp disabled, so the
	party's saved number is never bypassed this way.
	"""
	_require_desk_user()
	check_document_read(doctype, document_name)
	settings = _settings()
	row = _linked_row(settings, session_id=session_id)
	party_doctype, party = get_party_link(doctype, document_name)
	if not party or _party_whatsapp_enabled(party_doctype, party):
		frappe.throw(_("This customer's WhatsApp is enabled; send to the saved number instead"))

	number = normalize_whatsapp_number(phone)
	if not number or len(number) < 11:
		frappe.throw(_("Enter a full mobile number"))
	body = _bill_body(pdf_base64, filename, caption)
	return _send(
		number,
		"Document",
		"send-document",
		body,
		caption,
		reference=_send_reference(doctype, document_name),
		row=row,
	)


def _render_lines(message, values):
	"""message with its {{placeholder}}s filled. A line whose placeholders are all blank is dropped;
	a blank one beside a filled one becomes "-", so a party never reads a raw placeholder."""
	lines = []
	for line in message.splitlines():
		keys = TEMPLATE_PLACEHOLDER.findall(line)
		if keys and all(values.get(k) in (None, "") for k in keys):
			continue
		lines.append(
			TEMPLATE_PLACEHOLDER.sub(
				lambda m: str(values[m.group(1)]) if values.get(m.group(1)) not in (None, "") else "-", line
			)
		)
	return "\n".join(lines).strip()


def _outstanding_message(party_type, party, as_on_date=None, company=None):
	"""Outstanding balance message for a party, and the number it goes to. The balance is summed the
	way get_outstanding_customers_report does, so the message always agrees with the report."""
	_require_desk_user()
	if party_type not in ("Customer", "Supplier", "Employee"):
		frappe.throw(_("Not a customer, supplier or employee"))
	if not frappe.db.exists(party_type, party):
		frappe.throw(_("{0} {1} not found").format(_(party_type), party))
	frappe.has_permission(party_type, "read", doc=party, throw=True)

	as_on_date = frappe.utils.getdate(as_on_date or frappe.utils.today())
	filters = {
		"party_type": party_type,
		"party": party,
		"is_cancelled": 0,
		"posting_date": ("<=", as_on_date),
	}
	if company:
		filters["company"] = company
	totals = frappe.get_all(
		"GL Entry",
		filters=filters,
		fields=["company", {"SUM": "debit"}, {"SUM": "credit"}],
		group_by="company",
		order_by="company",
		as_list=True,
	)
	by_company = {c: frappe.utils.flt(frappe.utils.flt(d) - frappe.utils.flt(cr), 2) for c, d, cr in totals}
	balance = frappe.utils.flt(sum(by_company.values()), 2)
	if not balance:
		frappe.throw(_("{0} has no outstanding balance").format(party))

	values = _doc_values(party_type, party)
	due_date = frappe.db.get_value(party_type, party, "custom_payment_due_date")
	# With no company picked the balance covers them all, so name every one it is made up of
	companies = [c for c, amount in by_company.items() if amount]
	currency = frappe.get_cached_value(
		"Company", companies[0], "default_currency"
	) or frappe.defaults.get_global_default("currency")
	values.update(
		{
			"party": party,
			"party_name": values.get(f"{party_type.lower()}_name") or party,
			"party_type": party_type,
			"amount": frappe.utils.fmt_money(abs(balance), currency=currency),
			"balance_type": "Dr" if balance > 0 else "Cr",
			"balance_note": _("payable by you") if balance > 0 else _("payable to you"),
			"as_on_date": frappe.utils.formatdate(as_on_date),
			"due_date": frappe.utils.formatdate(due_date) if due_date else "",
			"company": " & ".join(companies),
		}
	)
	template_name = _area_template(AREA_OUTSTANDING_BALANCE)
	message = template_name and frappe.db.get_value(TEMPLATE_DOCTYPE, template_name, "message")

	if party_type == "Employee":
		phone = frappe.db.get_value("Employee", party, "cell_number")
	else:
		phone = get_party_whatsapp(party_type, party)
	return {
		"text": _render_lines(message or OUTSTANDING_BALANCE_MESSAGE, values),
		"phone": normalize_whatsapp_number(phone),
		"party_name": values["party_name"],
		"enabled": _party_whatsapp_enabled(party_type, party),
	}


@frappe.whitelist()
def preview_outstanding_balance(party_type, party, as_on_date=None, company=None):
	"""The message send_outstanding_balance would send, for the report's confirm window."""
	return _outstanding_message(party_type, party, as_on_date, company)


@frappe.whitelist(methods=["POST"])
def send_outstanding_balance(
	party_type, party, as_on_date=None, company=None, session_id=None, phone=None
):
	"""Send a party its outstanding balance. Balance and text are worked out here, never taken from the
	caller. `phone` is the number the operator typed in the confirm window: it is used for this send
	only and never stored on the party. Without it the party's saved number is used, unless the
	customer has WhatsApp disabled."""
	msg = _outstanding_message(party_type, party, as_on_date, company)
	saved = msg["phone"] if msg["enabled"] else ""
	number = normalize_whatsapp_number(phone) or saved
	if not number:
		if not msg["enabled"]:
			frappe.throw(_("WhatsApp is disabled for this customer"))
		frappe.throw(_("No WhatsApp or mobile number on file for {0}").format(msg["party_name"]))
	if len(number) < 11:
		frappe.throw(_("Enter a full mobile number"))
	is_saved = number == saved
	row = _linked_row(_settings(), session_id=session_id)
	return _send_outstanding_text(party_type, party, number, msg["text"], row, is_saved=is_saved)


def _send_outstanding_text(party_type, party, number, text, row, is_saved=True, on_error=None):
	"""Send an _outstanding_message text. `is_saved` says number is the party's own saved one.
	`on_error(error)` gets the original error of a failed send."""

	def on_failure(error):
		# A typed number says nothing about the party's saved one
		if is_saved and _is_number_failure(error):
			_record_party_status(party_type, party, number, NOT_CHECKED)
		if on_error:
			on_error(error)

	return _send(
		number,
		"Text",
		"send-text",
		{"text": text},
		text,
		reference=(party_type, party),
		chat_id=f"{number}@c.us" if is_saved and _party_number_valid(party_type, party, number) else None,
		on_failure=on_failure,
		row=row,
	)


@frappe.whitelist()
def check_whatsapp_number(phone):
	"""Whether a number has a WhatsApp account, for forms that take a WhatsApp number."""
	_require_desk_user()
	number = normalize_whatsapp_number(phone)
	if not number:
		return {"phone": "", "exists": False}
	settings = _settings()
	row = _linked_row(settings, _("No WhatsApp number is linked to check against"))
	return _guarded(lambda: {"phone": number, "exists": bool(_whatsapp_id(settings, row, number))})


def _set_contact_whatsapp(party_doctype, party, number):
	"""Store the WhatsApp number where this app keeps it: the party Contact's non-primary phone row
	(see get_party_whatsapp). A party without a Contact gets one."""
	contact_name = frappe.db.get_value(
		"Dynamic Link",
		{"link_doctype": party_doctype, "link_name": party, "parenttype": "Contact"},
		"parent",
	)
	if contact_name:
		contact = frappe.get_doc("Contact", contact_name)
	else:
		name_field = "customer_name" if party_doctype == "Customer" else "supplier_name"
		contact = frappe.get_doc(
			{
				"doctype": "Contact",
				"first_name": frappe.db.get_value(party_doctype, party, name_field) or party,
				"links": [{"link_doctype": party_doctype, "link_name": party}],
			}
		)

	# Stored the way the customer and supplier forms store it: bare 10 digits for Indian numbers
	if number.startswith(DEFAULT_COUNTRY_CODE) and len(number) == len(DEFAULT_COUNTRY_CODE) + 10:
		number = number[len(DEFAULT_COUNTRY_CODE) :]

	row = next((p for p in contact.phone_nos if not p.is_primary_mobile_no), None)
	if row:
		row.phone = number
	else:
		contact.append("phone_nos", {"phone": number, "is_primary_mobile_no": 0})
	contact.save(ignore_permissions=True)


@frappe.whitelist(methods=["POST"])
def save_party_whatsapp(doctype, document_name, phone, session_id=None):
	"""Verify a number on WhatsApp and store it as the bill party's WhatsApp number."""
	_require_desk_user()
	check_document_read(doctype, document_name)
	party_doctype, party = get_party_link(doctype, document_name)
	if not party:
		frappe.throw(_("This document has no customer or supplier"))
	frappe.has_permission(party_doctype, "write", doc=party, throw=True)

	number = normalize_whatsapp_number(phone)
	if not number or len(number) < 11:
		frappe.throw(_("Enter a full mobile number"))
	settings = _settings()
	row = _linked_row(settings, _("No WhatsApp number is linked to check against"), session_id=session_id)
	try:
		exists = bool(_whatsapp_id(settings, row, number))
	except OpenWAError as e:
		frappe.throw(str(e), title=_("OpenWA"))
	if not exists:
		frappe.throw(_("{0} is not on WhatsApp").format(number))

	_set_contact_whatsapp(party_doctype, party, number)
	_record_party_status(party_doctype, party, number, VALID)
	return {"phone": number, "party": party}


def _record_party_status(party_doctype, party, number, status):
	if party_doctype not in STATUS_DOCTYPES:
		return
	frappe.db.set_value(
		party_doctype,
		party,
		{
			"whatsapp_status": status,
			"whatsapp_verified_number": number or "",
			"whatsapp_checked_on": now_datetime(),
		},
		update_modified=False,
	)


def _party_number_valid(party_doctype, party, number):
	"""Valid only for the number that was checked; an edited number has to be checked again."""
	if party_doctype not in STATUS_DOCTYPES:
		return False
	status, checked = frappe.db.get_value(
		party_doctype, party, ["whatsapp_status", "whatsapp_verified_number"]
	) or (None, None)
	return status == VALID and normalize_whatsapp_number(checked) == number


def _recorded_status(party_doctype, party, number):
	"""The stored status, if it was recorded for this number; any other number is Not Checked."""
	status, checked = frappe.db.get_value(
		party_doctype, party, ["whatsapp_status", "whatsapp_verified_number"]
	) or (None, None)
	if status and normalize_whatsapp_number(checked) == number:
		return status
	return NOT_CHECKED


def check_party_whatsapp(party_doctype, party, force=False):
	"""Check a party's saved WhatsApp number and record the result on the party.

	Called from the Check button only; saving a party never checks. A number already Valid is not
	checked again unless `force`. A gateway that is down or unlinked never blocks the caller and
	never changes the recorded status, since it says nothing about the number; the reason is
	returned instead.
	"""
	if not _party_whatsapp_enabled(party_doctype, party):
		# A disabled number is never used, so it is not checked either
		return {"status": NOT_CHECKED, "phone": "", "error": "", "disabled": True}
	number = normalize_whatsapp_number(get_party_whatsapp(party_doctype, party))
	if not number:
		_record_party_status(party_doctype, party, "", NOT_CHECKED)
		return {"status": NOT_CHECKED, "phone": "", "error": ""}
	if not force and _party_number_valid(party_doctype, party, number):
		return {"status": VALID, "phone": number, "error": ""}

	settings = _settings()
	row = _session_row(settings)
	if not row or not row.session_id or not settings.get_password("api_key", raise_exception=False):
		return {
			"status": _recorded_status(party_doctype, party, number),
			"phone": number,
			"error": _("No WhatsApp number is linked to check with"),
		}
	try:
		exists = bool(_whatsapp_id(settings, row, number, timeout=SAVE_CHECK_TIMEOUT))
	except OpenWAError as e:
		return {"status": _recorded_status(party_doctype, party, number), "phone": number, "error": str(e)}

	status = VALID if exists else INVALID
	_record_party_status(party_doctype, party, number, status)
	return {"status": status, "phone": number, "error": ""}


@frappe.whitelist()
def get_party_whatsapp_status(party_doctype, party):
	_require_desk_user()
	if party_doctype not in STATUS_DOCTYPES:
		frappe.throw(_("Not a customer or supplier"))
	frappe.has_permission(party_doctype, "read", doc=party, throw=True)
	status, checked, checked_on = frappe.db.get_value(
		party_doctype, party, ["whatsapp_status", "whatsapp_verified_number", "whatsapp_checked_on"]
	) or (None, None, None)
	return {
		"enabled": _party_whatsapp_enabled(party_doctype, party),
		"status": status or NOT_CHECKED,
		"verified_number": checked or "",
		"checked_on": checked_on,
		"phone": normalize_whatsapp_number(get_party_whatsapp(party_doctype, party)),
	}


@frappe.whitelist(methods=["POST"])
def verify_party_whatsapp(party_doctype, party):
	"""The Check button: check the saved number now, even if it was Valid before."""
	_require_desk_user()
	if party_doctype not in STATUS_DOCTYPES:
		frappe.throw(_("Not a customer or supplier"))
	frappe.has_permission(party_doctype, "write", doc=party, throw=True)
	return check_party_whatsapp(party_doctype, party, force=True)


# ── Chat ─────────────────────────────────────────────────────────────────────────────────────────

CHAT_TILE = "whatsapp-chat"
# Status, channel and broadcast "chats" are not conversations anyone replies in
CHAT_KINDS = ("individual", "group")
# Shorter than the page's 15s chat list poll, so one tab still sees fresh data every poll
LIST_CACHE_SECONDS = 10
# The chat page asks for this many; the webhook keeps this list current (see _refresh_list_cache)
LIST_DEFAULT_LIMIT = 200
# send-image shows a picture inline; anything else goes as a document
IMAGE_MIMETYPES = ("image/jpeg", "image/png", "image/webp")


def _require_chat_user():
	"""The chat reads every conversation on the business number, so it needs an explicit grant."""
	_require_desk_user()
	if "System Manager" in frappe.get_roles():
		return
	if CHAT_TILE not in (get_allowed_tiles().get("tiles") or []):
		frappe.throw(_("WhatsApp Chat is not enabled for you"), frappe.PermissionError)


def _chat_settings(session_id=None):
	"""The settings and the current user's linked session row the chat reads through."""
	settings = _settings()
	return settings, _linked_row(settings, session_id=session_id)


def _chat_path(row, chat_id, suffix=""):
	return f"/sessions/{row.session_id}/messages/{quote(chat_id, safe='@.')}{suffix}"


def _media_info(media):
	if not media:
		return None
	return {"mimetype": media.get("mimetype") or "", "filename": media.get("filename") or ""}


def _quoted_info(quoted):
	if not quoted or not quoted.get("id"):
		return None
	return {"id": quoted["id"], "body": quoted.get("body") or ""}


def _live_message(m):
	return {
		"id": m.get("id"),
		"body": m.get("body") or "",
		"type": m.get("type") or "text",
		"from_me": bool(m.get("fromMe")),
		"timestamp": m.get("timestamp") or 0,
		"author": m.get("author") if m.get("isGroup") else "",
		"media": _media_info(m.get("media")),
		"quoted": _quoted_info(m.get("quotedMessage")),
		"status": "",
	}


def _stored_message(m):
	return {
		"id": m.get("waMessageId") or m.get("id"),
		"body": m.get("body") or "",
		"type": m.get("type") or "text",
		"from_me": m.get("direction") == "outgoing",
		"timestamp": m.get("timestamp") or 0,
		"author": m.get("chatName") or m.get("author") or "",
		"media": _media_info((m.get("metadata") or {}).get("media")),
		"quoted": _quoted_info((m.get("metadata") or {}).get("quotedMessage")),
		"status": m.get("status") or "",
	}


@frappe.whitelist()
def list_chats(limit=LIST_DEFAULT_LIMIT, session_id=None):
	_require_chat_user()

	def run():
		settings, row = _chat_settings(session_id)
		limit_ = min(frappe.utils.cint(limit) or LIST_DEFAULT_LIMIT, 1000)
		# Every open chat tab polls this; tabs and users on the same session share one gateway call
		key = f"ssplbilling:wa_list:{row.session_id}:{limit_}"
		chats = frappe.cache.get_value(key)
		if chats is None:
			chats = _call(settings, "GET", f"/sessions/{row.session_id}/chats", params={"limit": limit_})
			frappe.cache.set_value(key, chats, expires_in_sec=LIST_CACHE_SECONDS)
		return [
			_chat_summary(c)
			for c in chats
			if (c.get("kind") or "individual") in CHAT_KINDS and not c.get("archived")
		]

	return _guarded(run)


def _chat_summary(c):
	return {
		"id": c.get("id"),
		"name": c.get("name") or c.get("id", "").split("@")[0],
		"is_group": c.get("kind") == "group",
		"unread": c.get("unreadCount") or 0,
		"timestamp": c.get("timestamp") or 0,
		"last_message": c.get("lastMessage") or "",
		"last_type": c.get("lastMessageType") or "",
		"pinned": bool(c.get("pinned")),
		"archived": bool(c.get("archived")),
	}


# OpenWA answers at most 1000 rows a call; this many pages covers any real business number
SEARCH_PAGE = 1000
SEARCH_MAX_PAGES = 20
# Typing fires a search per pause, so the full chat list is kept briefly instead of re-read each time
SEARCH_CACHE_SECONDS = 60
SEARCH_RESULT_LIMIT = 50
# The phone's saved contacts are a long list (some numbers hold 19,000+ rows, 10-15s to read), so they are
# kept for hours; warm_lid_phones() re-reads them in the background before they expire.
CONTACTS_MAX_PAGES = 40
CONTACTS_CACHE_SECONDS = 6 * 3600
CONTACTS_REFRESH_SECONDS = 2 * 3600
# One read at a time per session: each keystroke starting its own would burn the gateway's quota
CONTACTS_LOCK_SECONDS = 180
CONTACTS_LOCK_WAIT = 25
# A privacy id's phone number never changes, so each one is looked up once and kept (a Redis hash per
# session, listed in hooks.persistent_cache_keys so `bench migrate` keeps it). Opening a chat records
# its number; warm_lid_phones() fills in the rest in the background so a number search finds them all.
# OpenWA rate-limits this server (X-RateLimit-* headers: 10 a second, 100 a minute, 1000 an hour),
# shared with bill sends and the chat's polling, so the backfill is small and stops while quota is low.
LID_PHONE_HASH = "ssplbilling:wa_lid_phones:"
LID_WARM_BATCH = 25
# Keep this much of the gateway's hourly / per-minute quota for bills and the chat page
LID_WARM_RESERVE_LONG = 400
LID_WARM_RESERVE_MEDIUM = 40
LID_WARM_PAUSE_SECONDS = 0.3
# A number search makes at most two gateway calls, each kept short so typing stays responsive
NUMBER_LOOKUP_TIMEOUT = 5


def _all_chats(settings, row):
	key = f"ssplbilling:wa_search:{row.session_id}:chats"
	chats = frappe.cache.get_value(key)
	if chats is not None:
		return chats
	chats = _read_pages(settings, row, "chats", SEARCH_MAX_PAGES)
	frappe.cache.set_value(key, chats, expires_in_sec=SEARCH_CACHE_SECONDS)
	return chats


def _read_pages(settings, row, resource, max_pages):
	rows = []
	for page in range(max_pages):
		batch = _call(
			settings,
			"GET",
			f"/sessions/{row.session_id}/{resource}",
			params={"limit": SEARCH_PAGE, "offset": page * SEARCH_PAGE},
		)
		if not isinstance(batch, list):
			break
		rows.extend(batch)
		if len(batch) < SEARCH_PAGE:
			break
	return rows


def _saved_contacts(settings, row, max_age=CONTACTS_CACHE_SECONDS):
	"""[id, name, number] of every contact saved on the phone; re-read when older than `max_age`."""
	key = f"ssplbilling:wa_search:{row.session_id}:contacts"

	def cached():
		# Not from the request's own copy: another request may have filled it while this one waited
		stored = frappe.cache.get_value(key, use_local_cache=False)
		return stored["contacts"] if stored and time.time() - stored["at"] < max_age else None

	contacts = cached()
	if contacts is not None:
		return contacts
	lock = frappe.cache.lock(
		frappe.cache.make_key(f"{key}:lock"), timeout=CONTACTS_LOCK_SECONDS, blocking_timeout=CONTACTS_LOCK_WAIT
	)
	if not lock.acquire():
		raise OpenWAError(0, _("Saved contacts are still loading. Try again shortly."), TIMEOUT_CODE)
	try:
		contacts = cached()
		if contacts is None:
			contacts = [
				[c["id"], c["name"], str(c.get("number") or c["id"].split("@")[0])]
				for c in _read_pages(settings, row, "contacts", CONTACTS_MAX_PAGES)
				if c.get("isMyContact") and c.get("name") and (c.get("id") or "").endswith("@c.us")
			]
			frappe.cache.set_value(
				key, {"at": time.time(), "contacts": contacts}, expires_in_sec=CONTACTS_CACHE_SECONDS
			)
		return contacts
	finally:
		try:
			lock.release()
		except LockError:
			# Ran past the lock's own timeout; it is already gone
			pass


def _lid_phone_key(row):
	return f"{LID_PHONE_HASH}{row.session_id}"


def _known_lid_phones(row):
	"""@lid chat id -> phone ("" where WhatsApp keeps the number hidden)."""
	try:
		stored = frappe.cache.hgetall(_lid_phone_key(row)) or {}
	except Exception:
		return {}
	# Redis hands the field names back as bytes
	return {k.decode() if isinstance(k, bytes) else k: v for k, v in stored.items()}


def _remember_lid_phone(row, lid, phone):
	# One field per chat, so the page and the backfill job never overwrite each other's lookups
	frappe.cache.hset(_lid_phone_key(row), lid, phone or "")


def _quota_left(res, window):
	try:
		return int(res.headers.get(f"X-RateLimit-Remaining-{window}"))
	except TypeError, ValueError:
		return None


def warm_lid_phones():
	"""Scheduler: look up the phone number behind @lid chats nobody has opened yet, a few per run.

	Most one-to-one chats are keyed by an @lid privacy id, so without this a number search only finds
	chats whose number was already seen. Each run resolves at most LID_WARM_BATCH chats across all
	linked sessions and stops early when the gateway's remaining quota drops to the reserve.
	It also keeps each session's saved contacts read, so a contact search does not wait for them."""

	settings = _settings()
	if not settings.base_url or not settings.get_password("api_key", raise_exception=False):
		return

	logger = frappe.logger("whatsapp")
	for row in settings.sessions:
		if not row.session_id:
			continue
		try:
			_saved_contacts(settings, row, max_age=CONTACTS_REFRESH_SECONDS)
		except OpenWAError as e:
			logger.info(f"WhatsApp contacts not read for {row.session_name}: {e}")

	budget = LID_WARM_BATCH
	for row in settings.sessions:
		if budget <= 0 or not row.session_id:
			continue
		try:
			known = _known_lid_phones(row)
			todo = [
				c["id"]
				for c in _all_chats(settings, row)
				if (c.get("id") or "").endswith("@lid") and c.get("kind") == "individual" and c["id"] not in known
			]
			for lid in todo[:budget]:
				res = _call(
					settings,
					"GET",
					f"/sessions/{row.session_id}/contacts/{quote(lid, safe='@.')}/phone",
					timeout=NUMBER_LOOKUP_TIMEOUT,
					raw=True,
				)
				budget -= 1
				_remember_lid_phone(row, lid, (res.json() or {}).get("phone") or "")
				long_left, medium_left = _quota_left(res, "long"), _quota_left(res, "medium")
				if (long_left is not None and long_left <= LID_WARM_RESERVE_LONG) or (
					medium_left is not None and medium_left <= LID_WARM_RESERVE_MEDIUM
				):
					return
				time.sleep(LID_WARM_PAUSE_SECONDS)
		except OpenWAError as e:
			# A session that is not ready (or a busy gateway) is tried again next run
			logger.info(f"WhatsApp number backfill skipped {row.session_name}: {e}")
		except ValueError:
			continue


def _newest(chats):
	return sorted(chats, key=lambda c: c.get("timestamp") or 0, reverse=True)[:SEARCH_RESULT_LIMIT]


def _fold(text):
	"""Lowercase, no accents, single spaces, as the page's own filter does."""
	import unicodedata

	text = unicodedata.normalize("NFD", str(text or ""))
	text = "".join(ch for ch in text if not unicodedata.combining(ch))
	return re.sub(r"\s+", " ", text.lower()).strip()


def _search_terms(query):
	"""(folded text, digits when the query is a number); ("", "") when it is too short to search."""
	q = _fold(query)
	if len(q) < 2:
		return "", ""
	if not re.fullmatch(r"[\d\s+()-]+", q):
		return q, ""
	# "098765 43210" and "+91 98765 43210" both mean 9876543210; numbers carry the country code, never a 0
	digits = re.sub(r"\D", "", q).lstrip("0")
	return (q, digits) if len(digits) >= 4 else ("", "")


@frappe.whitelist()
def search_contacts(query, session_id=None):
	"""Contacts saved on the phone whose name or number matches, with or without a chat.

	Separate from search_chats so a first, slow read of the contact list never holds up chat hits.
	A contact that already has a chat comes back as that chat (its title can differ from the saved
	name); the rest come back as new chats.
	"""
	_require_chat_user()
	q, digits = _search_terms(query)
	if not q:
		return []

	def run():
		settings, row = _chat_settings(session_id)
		hits = [
			c for c in _saved_contacts(settings, row) if (digits and digits in c[2]) or q in _fold(c[1])
		]
		if not hits:
			return []
		hits.sort(key=lambda c: _fold(c[1]))

		phones = _known_lid_phones(row)
		by_number, by_name = {}, {}
		for c in _all_chats(settings, row):
			if (c.get("kind") or "individual") != "individual":
				continue
			cid = c.get("id") or ""
			number = phones.get(cid) if cid.endswith("@lid") else cid.split("@")[0]
			if number:
				by_number[number] = c
			else:
				# Number not known (yet): the chat's title is the saved name
				by_name[_fold(c.get("name"))] = c

		chats, new = {}, []
		for cid, name, number in hits:
			chat = by_number.get(number) or by_name.get(_fold(name))
			if chat:
				chats[chat["id"]] = chat
			elif len(new) < SEARCH_RESULT_LIMIT:
				new.append({**_chat_summary({"id": cid, "name": name}), "number": number, "is_new": True})
		return [_chat_summary(c) for c in _newest(chats.values())] + new

	return _guarded(run)


@frappe.whitelist()
def search_chats(query, session_id=None):
	"""Every chat on the number that matches, not only the newest ones the list loads.

	OpenWA has no chat search, so the whole chat list is paged in and matched here; archived chats
	are included and flagged. A name matches the chat's name. A number matches the chat's real phone
	number where it is known (phone-based ids, and @lid privacy ids already looked up by opening the
	chat). A whole number is also checked with WhatsApp: its contact name finds the chat, and a person
	there is no chat with yet comes back as a new chat.
	"""
	_require_chat_user()
	q, digits = _search_terms(query)
	if not q:
		return []

	def run():
		settings, row = _chat_settings(session_id)
		chats = [c for c in _all_chats(settings, row) if (c.get("kind") or "individual") in CHAT_KINDS]

		if not digits:
			hits = [c for c in chats if q in _fold(c.get("name"))]
			return [_chat_summary(c) for c in _newest(hits)]

		phones = _known_lid_phones(row)

		def number_of(c):
			cid = c.get("id") or ""
			if not cid.endswith("@lid"):
				return cid.split("@")[0]
			# An unsaved contact's chat is named by its number ("+91 70700 22222"): those digits count too
			name = c.get("name") or ""
			from_name = re.sub(r"\D", "", name) if re.fullmatch(r"[\d\s+()-]+", name) else ""
			return phones.get(cid) or from_name

		hits = [c for c in chats if digits in number_of(c) or digits in _fold(c.get("name"))]

		# A whole number: ask WhatsApp who it is. Its id is phone-based (@c.us) while most chats use a
		# privacy id (@lid), so the chat is found by the contact's name, which is also the chat's name.
		number = normalize_whatsapp_number(digits) if len(digits) >= 10 else ""
		new_chat = None
		if number and not any(number_of(c).endswith(number[-10:]) for c in hits):
			try:
				wa_id = _whatsapp_id(settings, row, number, timeout=NUMBER_LOOKUP_TIMEOUT)
			except OpenWAError:
				wa_id = None
			if wa_id:
				names = set()
				try:
					contact = _call(
						settings,
						"GET",
						f"/sessions/{row.session_id}/contacts/{quote(wa_id, safe='@.')}",
						timeout=NUMBER_LOOKUP_TIMEOUT,
					)
					names = {_fold(contact.get(f)) for f in ("name", "pushName")} - {""}
				except OpenWAError:
					pass
				seen = {c.get("id") for c in hits}
				named = [
					c
					for c in chats
					if c.get("kind") != "group" and c.get("id") not in seen and _fold(c.get("name")) in names
				]
				named += [c for c in chats if c.get("id") == wa_id and c.get("id") not in seen]
				hits += named
				if not named:
					new_chat = {
						"id": wa_id,
						"name": "+" + number,
						"is_group": False,
						"unread": 0,
						"timestamp": 0,
						"last_message": "",
						"last_type": "",
						"pinned": False,
						"archived": False,
						"is_new": True,
					}

		result = [_chat_summary(c) for c in _newest(hits)]
		if new_chat:
			result.append(new_chat)
		return result

	return _guarded(run)


@frappe.whitelist()
def get_chat_phone(chat_id, session_id=None):
	"""Phone number behind a one-to-one chat. Most chats are keyed by an @lid privacy id, whose digits
	are not the number, so ask OpenWA to map it. Empty for groups or when WhatsApp keeps it hidden
	(never None: the client would get the whole response object instead)."""
	_require_chat_user()
	if chat_id.endswith("@c.us"):
		return chat_id.split("@")[0]
	if not chat_id.endswith("@lid"):
		return ""

	def run():
		settings, row = _chat_settings(session_id)
		res = _call(settings, "GET", f"/sessions/{row.session_id}/contacts/{quote(chat_id, safe='@.')}/phone")
		phone = res.get("phone") or ""
		# Lets a later number search match this chat without asking the gateway again
		_remember_lid_phone(row, chat_id, phone)
		return phone

	return _guarded(run)


def _apply_receipts(settings, row, chat_id, messages):
	"""Live history carries no ack, so take sent/delivered/read from the rows OpenWA stored.

	Only messages the gateway has seen have a row: anything sent while it was linked, from ERPNext
	or the phone. Older messages keep no receipt.
	"""
	if not any(m["from_me"] for m in messages):
		return
	try:
		stored = _call(
			settings,
			"GET",
			f"/sessions/{row.session_id}/messages",
			params={"chatId": chat_id, "direction": "outgoing", "limit": 100, "inlineMedia": "false"},
		)
	except OpenWAError:
		# Receipts are a nicety; the thread still shows without them
		return
	status = {m.get("waMessageId"): m.get("status") for m in stored.get("messages") or []}
	for m in messages:
		if m["from_me"]:
			m["status"] = status.get(m["id"], "")


@frappe.whitelist()
def get_messages(chat_id, limit=50, session_id=None, receipts=1):
	"""Newest `limit` messages of a chat, oldest first. `receipts=0` skips the sent/delivered/read
	lookup (a second gateway call), so the page's frequent polls ask for it only now and then."""
	_require_chat_user()
	limit = min(frappe.utils.cint(limit) or 50, 100)

	def run():
		settings, row = _chat_settings(session_id)
		try:
			history = _call(settings, "GET", _chat_path(row, chat_id, "/history"), params={"limit": limit})
			messages = _merge_hd_pairs([_live_message(m) for m in history])
			if frappe.utils.cint(receipts):
				_apply_receipts(settings, row, chat_id, messages)
			return messages
		except OpenWAError as e:
			# Only whatsapp-web.js reads history live; Baileys answers 501, so use what OpenWA stored.
			# A live read that times out (big chat, session still syncing) falls back the same way.
			if not _use_stored_history(e):
				raise
		stored = _call(
			settings,
			"GET",
			f"/sessions/{row.session_id}/messages",
			params={"chatId": chat_id, "limit": limit, "orderBy": "timestamp", "inlineMedia": "false"},
		)
		return _merge_hd_pairs([_stored_message(m) for m in reversed(stored.get("messages") or [])])

	return _guarded(run)


def _merge_hd_pairs(messages):
	"""Show a photo sent in HD once. WhatsApp sends it as two messages in the same second, the
	full-size copy and then a standard one, and its own apps draw them as one bubble; the gateway
	returns both with nothing linking them. So a run of exactly two images from the same sender in
	the same second, with at most one caption, keeps only the first (the HD copy in every case seen).
	Two different photos sent in the same second would be shown as one: an accepted trade-off.

	`messages` is oldest first. Each message gets `depth`, its position from the newest in the
	unfiltered history, because media download and forwarding look the message up by depth."""
	total = len(messages)
	for i, m in enumerate(messages):
		m["depth"] = total - i

	def same_shot(a, b):
		return (
			a["type"] == b["type"] == "image"
			and a["from_me"] == b["from_me"]
			and a["author"] == b["author"]
			and a["timestamp"]
			and a["timestamp"] == b["timestamp"]
			and (not a["body"] or not b["body"] or a["body"] == b["body"])
		)

	merged = []
	i = 0
	while i < total:
		run = i + 1
		while run < total and same_shot(messages[i], messages[run]):
			run += 1
		if run - i == 2:
			first, second = messages[i], messages[i + 1]
			first["body"] = first["body"] or second["body"]
			merged.append(first)
		else:
			merged.extend(messages[i:run])
		i = run
	return merged


@frappe.whitelist(methods=["POST"])
def mark_chat_read(chat_id, session_id=None):
	_require_chat_user()
	settings, row = _chat_settings(session_id)
	try:
		_call(settings, "POST", f"/sessions/{row.session_id}/chats/read", json={"chatId": chat_id})
	except OpenWAError:
		# Unread counts are cosmetic; a failed receipt must not break opening the chat
		pass
	return True


@frappe.whitelist()
def resolve_chat(phone, session_id=None):
	"""Chat id for a new conversation with a number, or an error when it is not on WhatsApp."""
	_require_chat_user()
	return _guarded(
		lambda: dict(zip(("phone", "chat_id"), _chat_id(*_chat_settings(session_id), phone), strict=True))
	)


def _chat_send(chat_id, message_type, route, body, content, session_id=None):
	settings, row = _chat_settings(session_id)
	phone = chat_id.split("@")[0]
	try:
		result = _call(settings, "POST", f"/sessions/{row.session_id}/messages/{route}", json=body)
	except OpenWAError as e:
		_log(phone, message_type, content, "Failed", error=str(e))
		frappe.db.commit()
		frappe.throw(str(e), title=_("WhatsApp send failed"))
	_log(phone, message_type, content, "Sent", message_id=result.get("messageId"))
	return {"message_id": _message_id(result.get("messageId")), "timestamp": result.get("timestamp")}


@frappe.whitelist(methods=["POST"])
def send_chat_message(chat_id, text, session_id=None, quoted_message_id=None):
	_require_chat_user()
	text = (text or "").strip()
	if not text:
		frappe.throw(_("Type a message"))
	body = {"chatId": chat_id, "text": text[:4096]}
	if quoted_message_id:
		body["quotedMessageId"] = quoted_message_id
	return _chat_send(chat_id, "Text", "send-text", body, text, session_id)


@frappe.whitelist(methods=["POST"])
def edit_chat_message(chat_id, message_id, text, session_id=None):
	"""Change the text of a message this account sent. WhatsApp allows it for about 15 minutes."""
	_require_chat_user()
	text = (text or "").strip()
	if not text:
		frappe.throw(_("Type a message"))
	settings, row = _chat_settings(session_id)
	phone = chat_id.split("@")[0]
	content = f"Edited {message_id}: {text}"
	try:
		_call(
			settings,
			"POST",
			f"/sessions/{row.session_id}/messages/edit",
			json={"chatId": chat_id, "messageId": message_id, "body": text[:4096]},
		)
	except OpenWAError as e:
		_log(phone, "Text", content, "Failed", error=str(e))
		frappe.db.commit()
		message = str(e)
		if e.status_code == 403:
			message = _("WhatsApp refused the edit. Only your own recent messages (about 15 minutes) can be edited.")
		elif e.status_code == 404:
			message = _("The message was not found among the latest messages of this chat")
		frappe.throw(message, title=_("WhatsApp edit failed"))
	_log(phone, "Text", content, "Sent", message_id=message_id)
	return True


@frappe.whitelist(methods=["POST"])
def send_chat_file(
	chat_id, file_base64, mimetype, filename, caption="", session_id=None, quoted_message_id=None
):
	_require_chat_user()
	is_image = mimetype in IMAGE_MIMETYPES
	body = {
		"chatId": chat_id,
		"base64": file_base64,
		"mimetype": mimetype or "application/octet-stream",
		"filename": filename,
		"caption": (caption or "")[:1024],
	}
	if quoted_message_id:
		body["quotedMessageId"] = quoted_message_id
	return _chat_send(
		chat_id,
		"Image" if is_image else "Document",
		"send-image" if is_image else "send-document",
		body,
		caption or filename,
		session_id,
	)


# WhatsApp Web lets one forward go to at most five chats
MAX_FORWARD_TARGETS = 5


# When the gateway's own forward crashes, the content is sent again through these routes
# (message type -> send route, log type). Anything else with a body goes as text.
RESEND_MEDIA_ROUTES = {
	"image": ("send-image", "Image"),
	"video": ("send-video", "Document"),
	"audio": ("send-audio", "Document"),
	"voice": ("send-audio", "Document"),
	"ptt": ("send-audio", "Document"),
	"document": ("send-document", "Document"),
	"sticker": ("send-sticker", "Document"),
}
VOICE_TYPES = ("voice", "ptt")


class ResendError(Exception):
	"""The forwarded message's content could not be rebuilt to send again."""


def _source_message(settings, row, chat_id, message_id, depth):
	"""The message being forwarded, read back from the source chat, or None."""
	limit = min(max(depth, 1), 100)
	try:
		history = _call(settings, "GET", _chat_path(row, chat_id, "/history"), params={"limit": limit})
		found = next((m for m in history if m.get("id") == message_id), None)
		return _live_message(found) if found else None
	except OpenWAError as e:
		# Baileys reads no live history, and a live read can time out; fall back to what OpenWA stored
		if not _use_stored_history(e):
			raise
	stored = _call(
		settings,
		"GET",
		f"/sessions/{row.session_id}/messages",
		params={"chatId": chat_id, "limit": 100, "orderBy": "timestamp", "inlineMedia": "false"},
	)
	found = next(
		(m for m in stored.get("messages") or [] if (m.get("waMessageId") or m.get("id")) == message_id), None
	)
	return _stored_message(found) if found else None


def _resend_payload(settings, row, chat_id, message_id, depth):
	"""(route, log type, body without chatId, log content) to send the message's content again.

	Raises OpenWAError or ResendError when the content cannot be rebuilt.
	"""
	source = _source_message(settings, row, chat_id, message_id, depth)
	if not source:
		raise ResendError(_("The message to forward is no longer in the chat history"))
	text = source["body"]
	if source["type"] not in RESEND_MEDIA_ROUTES:
		if not text:
			raise ResendError(_("This kind of message cannot be forwarded"))
		return "send-text", "Text", {"text": text[:4096]}, text
	media = _stored_media(settings, row, chat_id, message_id) or _live_media(
		settings, row, chat_id, message_id, depth
	)
	if not media:
		raise ResendError(_("The attachment could not be downloaded to forward it"))
	route, log_type = RESEND_MEDIA_ROUTES[source["type"]]
	filename = media["filename"] or (source["media"] or {}).get("filename") or f"whatsapp-{source['type']}"
	body = {
		"base64": media["data"],
		"mimetype": media["mimetype"] or (source["media"] or {}).get("mimetype") or "application/octet-stream",
		"filename": filename,
	}
	if text and source["type"] in ("image", "video", "document"):
		body["caption"] = text[:1024]
	if source["type"] in VOICE_TYPES:
		body["ptt"] = True
	return route, log_type, body, text or filename


@frappe.whitelist(methods=["POST"])
def forward_chat_message(from_chat_id, message_id, to_chat_ids, depth=0, session_id=None):
	"""Forward one message to up to five chats; returns {chat_id: error or ""} per target.

	If OpenWA's forward crashes (a 5xx from inside the WhatsApp engine), the message's text or
	attachment is sent again instead; it then arrives without WhatsApp's "Forwarded" label.
	`depth` is the message's position from the newest in the open thread (1 = newest).
	"""
	_require_chat_user()
	targets = frappe.parse_json(to_chat_ids) if isinstance(to_chat_ids, str) else to_chat_ids
	targets = list(dict.fromkeys(t for t in targets or [] if t))
	if not targets:
		frappe.throw(_("Pick a chat to forward to"))
	if len(targets) > MAX_FORWARD_TARGETS:
		frappe.throw(_("You can forward to at most {0} chats at once").format(MAX_FORWARD_TARGETS))
	settings, row = _chat_settings(session_id)
	depth = frappe.utils.cint(depth)
	results = {}
	# Once the native forward crashes it will crash for every target, so skip it after that
	native_ok = True
	resend = None
	for chat_id in targets:
		phone = chat_id.split("@")[0]
		if native_ok:
			body = {"fromChatId": from_chat_id, "toChatId": chat_id, "messageId": message_id}
			try:
				result = _call(settings, "POST", f"/sessions/{row.session_id}/messages/forward", json=body)
				_log(phone, "Text", f"Forwarded {message_id}", "Sent", message_id=result.get("messageId"))
				results[chat_id] = ""
				continue
			except OpenWAError as e:
				if e.status_code < 500:
					_log(phone, "Text", f"Forwarded {message_id}", "Failed", error=str(e))
					results[chat_id] = str(e)
					continue
				native_ok = False
		try:
			resend = resend or _resend_payload(settings, row, from_chat_id, message_id, max(depth, 1))
		except (OpenWAError, ResendError) as e:
			# The content is the same for every target, so the rest fail alike
			error = str(e) or _("The message could not be forwarded")
			for t in targets:
				if t not in results:
					_log(t.split("@")[0], "Text", f"Forwarded {message_id}", "Failed", error=error)
					results[t] = error
			break
		route, log_type, payload, content = resend
		try:
			result = _call(
				settings,
				"POST",
				f"/sessions/{row.session_id}/messages/{route}",
				json={"chatId": chat_id, **payload},
				timeout=90,
			)
		except OpenWAError as e:
			_log(phone, log_type, f"Forwarded (resent): {content}", "Failed", error=str(e))
			results[chat_id] = str(e)
			continue
		_log(phone, log_type, f"Forwarded (resent): {content}", "Sent", message_id=result.get("messageId"))
		results[chat_id] = ""
	if all(results.values()):
		frappe.db.commit()
		frappe.throw(next(iter(results.values())), title=_("WhatsApp forward failed"))
	return results


def _stored_media(settings, row, chat_id, message_id):
	"""The copy OpenWA kept of a message it saw while linked, or None."""
	try:
		res = _call(
			settings,
			"GET",
			_chat_path(row, chat_id, f"/{quote(message_id, safe='@.')}/media"),
			timeout=60,
			raw=True,
		)
	except OpenWAError as e:
		if e.status_code == 404:
			return None
		raise
	content_type = (res.headers.get("content-type") or "").split(";")[0].strip()
	return {
		# Archived rows come back as a bare attachment; the page sniffs the bytes for those
		"mimetype": "" if content_type == "application/octet-stream" else content_type,
		"filename": "",
		"data": base64.b64encode(res.content).decode(),
	}


def _live_media(settings, row, chat_id, message_id, depth):
	"""Download one message's media from the phone through live history.

	History downloads media oldest first against a per-response budget, so the window is sized to
	start at the wanted message and it is served before anything newer can use the budget up.
	"""
	try:
		history = _call(
			settings,
			"GET",
			_chat_path(row, chat_id, "/history"),
			params={"limit": min(max(depth, 1), 100), "includeMedia": "true"},
			timeout=90,
		)
	except OpenWAError as e:
		# Baileys reads no live history
		if e.status_code == 501:
			return None
		raise
	media = next((m.get("media") for m in history if m.get("id") == message_id), None)
	if not media or not media.get("data"):
		return None
	return {
		"mimetype": media.get("mimetype") or "",
		"filename": media.get("filename") or "",
		"data": media["data"],
	}


@frappe.whitelist()
def get_chat_media(chat_id, message_id, depth=0, session_id=None):
	"""A message's attachment as {mimetype, filename, data (base64)}.

	`depth` is the message's position counted from the newest in the open thread (1 = newest).
	"""
	_require_chat_user()

	def run():
		settings, row = _chat_settings(session_id)
		media = _stored_media(settings, row, chat_id, message_id) or _live_media(
			settings, row, chat_id, message_id, frappe.utils.cint(depth)
		)
		if not media:
			# WhatsApp drops media from its servers after a while; the phone may still hold it
			frappe.throw(_("This attachment could not be downloaded. Open it on the phone instead."))
		return media

	return _guarded(run)
