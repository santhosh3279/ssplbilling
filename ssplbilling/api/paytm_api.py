"""Paytm EDC (card machine) integration for the cashier desk.

Flow: cashier presses "POS" -> send_to_device() pushes the amount to the machine's TID
-> customer pays on the machine (UPI QR or card) -> Paytm calls payment_webhook() and/or
the page polls get_status() -> the result fills the UPI or Card box; the cashier submits.

Dynamic UPI QR (channel "QR"): create_qr() asks Paytm PG for a QR bound to an order id and
amount, the cashier page shows it, and the same get_status()/webhook path confirms the payment
through the PG v3 order status API.

Customer receipts (no invoice) on the Paytm receipt page:
- payment link (channel "Link"): create_payment_link() asks Paytm for a fixed-amount link bound to
  our order id (linkOrderId), so the same PG order status API and webhook confirm it;
- receipt QR (channel "QR" with a customer): create_receipt_qr(), a dynamic QR valid for 10 minutes;
- receipt link (channel "Link"): create_receipt_qr(as_link=1), a payment link sent to the customer's
  WhatsApp; a receipt QR is made and sent instead when Paytm refuses the link;
- payment request (channel "Link", order id PRQ...): send_payment_request() has Paytm send a
  payment request for our order id (merchantOrderId) to the customer's phone from the operator's
  POS ID, and returns its payment URL; the same PG order status API and webhook confirm it;
- machine receipt (channel "EDC" with a customer): send_receipt_to_device() pushes the amount to
  the operator's card machine, which opens on its UPI QR; the EDC status API and webhook confirm it.
Unlike the cashier's EDC/QR payments, which submit_invoice_with_payment() enters, a successful
receipt creates and submits its own Receipt Payment Entry against the customer (_make_receipt).
"""

import base64
import functools
import io
import json
import re

import frappe
import requests
from frappe import _
from frappe.utils import flt, now_datetime

# Matches Paytm's ECR sample (head.version 3.1, amount in paise). The production host is the
# older paytm.in one, which does answer ECR requests.
EDC_BASE_URL = {
	"Staging": "https://securestage.paytmpayments.com",
	"Production": "https://securegw-edc.paytm.in",
}
EDC_SALE_PATH = "/ecr/payment/request"
EDC_STATUS_PATH = "/ecr/V2/payment/status"
EDC_VOID_PATH = "/ecr/void"
EDC_CHANNEL_ID = "EDC"
EDC_VERSION = "3.1"
# autoAccept opens the payment on the machine without an accept/reject prompt;
# paymentMode QR opens straight on the UPI QR (ALL would ask the customer to choose)
EDC_EXTENDED_INFO = {"autoAccept": "True", "paymentMode": "QR"}
REQUEST_TIMEOUT = 20

# Paytm PG (online) APIs used by the dynamic UPI QR; signed with the PG Merchant Key
PG_BASE_URL = {
	"Staging": "https://securegw-stage.paytmpayments.in",
	"Production": "https://securegw.paytmpayments.in",
}
PG_QR_CREATE_PATH = "/paymentservices/qr/create"
PG_STATUS_PATH = "/v3/order/status"
# order status resultCode once Paytm has closed an unpaid QR order ("ORDER IS CLOSE.")
PG_ORDER_CLOSED = "810"

# Paytm payment link APIs; signed with the PG Merchant Key, head carries tokenType "AES"
LINK_BASE_URL = {
	"Staging": "https://securestage.paytmpayments.com",
	"Production": "https://secure.paytmpayments.com",
}
LINK_CREATE_PATH = "/link/create"
LINK_EXPIRE_PATH = "/link/expire"
# Payment request sent to the customer's phone; same host as links, head is {clientId, version, signature}
PAYMENT_REQUEST_PATH = "/order/sendpaymentrequest"
PAYMENT_REQUEST_PREFIX = "PRQ"
# What the customer reads on Paytm's link page (max 30 characters)
LINK_DESCRIPTION = "Payment to Sundaram and Sons"

CARD_PAY_METHODS = ("CARD", "CREDIT_CARD", "DEBIT_CARD", "EMI", "CC", "DC")
PG_CHANNELS = ("QR", "Link")
# customer receipts (no invoice): payment link / request, receipt QR, card machine
RECEIPT_CHANNELS = ("QR", "Link", "EDC")
RECEIPT_LABELS = {"Link": "payment link", "QR": "UPI QR", "EDC": "card machine"}
# The scheduler keeps asking Paytm about unpaid links this many days old
LINK_REFRESH_DAYS = 15
# Paytm expires a dynamic QR order 10 minutes after it is created (longer needs Paytm to enable it);
# the scheduler stops asking about an unpaid receipt QR after a day
QR_EXPIRY_SECONDS = 600
RECEIPT_QR_REFRESH_DAYS = 1


def _settings():
	settings = frappe.get_cached_doc("SSPL Paytm Settings")
	if not settings.enabled:
		frappe.throw(_("Paytm integration is disabled in SSPL Paytm Settings"))
	if not settings.merchant_id:
		frappe.throw(_("Merchant ID is missing in SSPL Paytm Settings"))
	return settings


def _signing_key(settings):
	key = settings.get_password("edc_merchant_key", raise_exception=False) or settings.get_password(
		"merchant_key", raise_exception=False
	)
	if not key:
		frappe.throw(_("Merchant Key is missing in SSPL Paytm Settings"))
	return key


def _pg_key(settings):
	key = settings.get_password("merchant_key", raise_exception=False)
	if not key:
		frappe.throw(_("Merchant Key is missing in SSPL Paytm Settings"))
	return key


def _is_pg(txn):
	"""QR and payment link orders live on Paytm PG; EDC orders on the card machine (ECR) API."""
	return txn.channel in PG_CHANNELS


def _require_desk_user():
	"""Payment links expose customer phones and amounts; portal (catalogue) users get none of it."""
	if (
		frappe.session.user == "Guest"
		or frappe.get_cached_value("User", frappe.session.user, "user_type") != "System User"
	):
		frappe.throw(_("Not permitted"), frappe.PermissionError)


def _key_for(settings, txn):
	return _pg_key(settings) if _is_pg(txn) else _signing_key(settings)


def _post_pg(settings, path, body, head=None):
	"""PG variant of _post(): head carries "signature" instead of the EDC checksum fields."""
	from paytmchecksum import generateSignature

	body_str = json.dumps(body, separators=(",", ":"))
	head = {**(head or {}), "signature": generateSignature(body_str, _pg_key(settings))}
	payload = '{"head":' + json.dumps(head, separators=(",", ":")) + ',"body":' + body_str + "}"
	res = requests.post(
		PG_BASE_URL[settings.environment] + path,
		data=payload,
		headers={"Content-Type": "application/json"},
		timeout=REQUEST_TIMEOUT,
	)
	if not res.ok:
		# Paytm explains rejections (e.g. 403 "Unauthorized Access") in a JSON resultInfo
		try:
			msg = (res.json().get("resultInfo") or {}).get("resultMsg")
		except ValueError:
			msg = None
		if msg:
			raise Exception(f"HTTP {res.status_code}: {msg}")
	res.raise_for_status()
	return res.json()


def _post_link(settings, path, body):
	"""Payment link variant of _post_pg(): head is {tokenType, signature}, and rejections come back
	as HTTP 200 with resultInfo.resultStatus FAILED (checked by the caller)."""
	from paytmchecksum import generateSignature

	body_str = json.dumps(body, separators=(",", ":"))
	head = {"tokenType": "AES", "signature": generateSignature(body_str, _pg_key(settings))}
	payload = '{"head":' + json.dumps(head, separators=(",", ":")) + ',"body":' + body_str + "}"
	res = requests.post(
		LINK_BASE_URL[settings.environment] + path,
		data=payload,
		headers={"Content-Type": "application/json"},
		timeout=REQUEST_TIMEOUT,
	)
	res.raise_for_status()
	return res.json()


def _ecr_sign_fields(body):
	# merchantExtendedInfo is signed as if its fields were top level; extendInfo is left out of
	# the checksum (both verified against Paytm, which rejects the other forms)
	fields = {}
	for k, v in body.items():
		if k == "merchantExtendedInfo":
			fields.update({ik: str(iv) for ik, iv in v.items()})
		elif not isinstance(v, dict | list):
			fields[k] = str(v)
	return fields


def _post(settings, path, body):
	"""ECR checksums cover the body's flat fields (sorted, "|"-joined by PaytmChecksum), not the
	JSON text; verified against Paytm, which rejects a signature over the JSON string."""
	from paytmchecksum import generateSignature

	body_str = json.dumps(body, separators=(",", ":"))
	head = {
		"requestTimeStamp": now_datetime().strftime("%Y-%m-%d %H:%M:%S"),
		"channelId": EDC_CHANNEL_ID,
		"checksum": generateSignature(_ecr_sign_fields(body), _signing_key(settings)),
		"version": EDC_VERSION,
	}
	payload = '{"head":' + json.dumps(head, separators=(",", ":")) + ',"body":' + body_str + "}"
	res = requests.post(
		EDC_BASE_URL[settings.environment] + path,
		data=payload,
		headers={"Content-Type": "application/json"},
		timeout=REQUEST_TIMEOUT,
	)
	res.raise_for_status()
	return res.json()


def _machine_user(user=None):
	"""The user whose machines apply: an inherited user (frontend `wb-inherited-user`) only for
	Administrator/admin, as in get_allowed_tiles; everyone else always gets their own."""
	current_user = frappe.session.user
	if user and current_user in ("Administrator", "admin"):
		return user
	return current_user


def _user_devices(settings, user=None):
	"""Machines a cashier may use: only rows assigned to them in SSPL Paytm Settings."""
	target = _machine_user(user)
	return [d for d in settings.devices if d.enabled and d.user == target]


def _device_for(settings, tid, user=None):
	for row in _user_devices(settings, user):
		if row.tid == tid:
			return row
	frappe.throw(_("Card machine with TID {0} is not assigned to you or is disabled").format(tid))


def _paytm_bill_no(invoice_name):
	"""Bill number as Paytm sees it: a series set up for mirroring (Automatic Entries) keeps its
	letters, any other series sends only its digits, e.g. EOW05855 -> 05855."""
	from ssplbilling.api.automatic_entries_api import (
		_conversion_mirror_series,
		_sales_mirror_series,
		get_automatic_entries,
	)

	entries = get_automatic_entries()
	naming_series = frappe.db.get_value("Sales Invoice", invoice_name, "naming_series") or ""
	if naming_series.split(".")[0] in _sales_mirror_series(entries) | _conversion_mirror_series(entries):
		return re.sub(r"[^A-Za-z0-9]", "", invoice_name)
	return re.sub(r"\D", "", invoice_name)


@frappe.whitelist()
def get_devices(user=None):
	"""Enabled card machines assigned to this user, for the cashier page; never returns any key."""
	settings = frappe.get_cached_doc("SSPL Paytm Settings")
	if not settings.enabled:
		return {"enabled": False, "qr_enabled": False, "devices": []}
	return {
		"enabled": True,
		"qr_enabled": bool(settings.qr_enabled),
		"devices": [
			{"device_name": d.device_name, "tid": d.tid, "pos_id": d.pos_id, "user": d.user}
			for d in _user_devices(settings, user)
		],
	}


def _valid_phone(phone):
	"""Last 10 digits of a mobile number, or "" for a missing one or a placeholder such as
	9999999999 (all one digit)."""
	digits = re.sub(r"\D", "", phone or "")[-10:]
	return digits if len(digits) == 10 and len(set(digits)) > 1 else ""


def _invoice_contact(invoice_name):
	si = frappe.db.get_value(
		"Sales Invoice", invoice_name, ["customer", "customer_name", "contact_mobile"], as_dict=True
	)
	phone = _valid_phone(si.contact_mobile) or _valid_phone(
		frappe.db.get_value("Customer", si.customer, "mobile_no")
	)
	return si.customer_name, phone


@frappe.whitelist()
def get_invoice_contact(invoice_name):
	"""Customer name and a real phone number for the Paytm request; phone is "" when the bill only
	has a placeholder, so the cashier page can ask for one."""
	customer_name, phone = _invoice_contact(invoice_name)
	return {"customer_name": customer_name, "phone": phone}


@frappe.whitelist()
def get_invoice_whatsapp(invoice_name):
	"""Number to send a bill's UPI pay link to: the customer's saved WhatsApp number, else the
	bill's contact mobile, else the customer's mobile."""
	_require_desk_user()
	from ssplbilling.api.print_preview_api import get_party_saved_whatsapp

	customer = frappe.db.get_value("Sales Invoice", invoice_name, "customer")
	if not customer:
		frappe.throw(_("Sales Invoice {0} not found").format(invoice_name))
	return _valid_phone(get_party_saved_whatsapp("Customer", customer)) or _invoice_contact(invoice_name)[1]


@frappe.whitelist()
def send_to_device(invoice_name, amount, tid, pay_mode="QR", user=None, phone=None):
	"""Push the amount to the card machine; returns the order id to poll.
	pay_mode QR opens the machine on the UPI QR, CARD on card entry. The customer's name and phone
	(the cashier-entered phone wins over the bill's) go in extendInfo, echoed back by Paytm."""
	settings = _settings()
	if pay_mode not in ("QR", "CARD"):
		frappe.throw(_("Payment mode must be QR or CARD"))
	device = _device_for(settings, tid, user)
	amount = flt(amount, 2)
	if amount <= 0:
		frappe.throw(_("Amount must be greater than 0"))
	if not frappe.db.exists("Sales Invoice", invoice_name):
		frappe.throw(_("Sales Invoice {0} not found").format(invoice_name))

	now = now_datetime()
	customer_name, bill_phone = _invoice_contact(invoice_name)
	phone = _valid_phone(phone) or bill_phone
	# ECR ids are plain alphanumeric in Paytm's sample; invoice series carry "-" and "/"
	bill_no = _paytm_bill_no(invoice_name)
	order_id = f"{bill_no[:30]}{now.strftime('%y%m%d%H%M%S%f')[:15]}"
	txn_datetime = now.strftime("%Y-%m-%d %H:%M:%S")

	txn = frappe.get_doc(
		{
			"doctype": "SSPL Paytm Transaction",
			"order_id": order_id,
			"sales_invoice": invoice_name,
			"amount": amount,
			"status": "Pending",
			"device_name": device.device_name,
			"tid": tid,
			"transaction_datetime": txn_datetime,
			# kept so the bill's UPI / Card Payment Entry remark can name the number
			"customer_mobile": phone or None,
		}
	).insert(ignore_permissions=True)

	_push_to_device(settings, txn, bill_no, pay_mode, customer_name, phone)
	return {"order_id": order_id, "device_name": device.device_name, "status": "Pending"}


def _push_to_device(settings, txn, reference_no, pay_mode, customer_name=None, phone=None):
	"""Send a new EDC row's amount to its card machine; marks the row Failed (committed) and throws
	when Paytm cannot be reached or refuses. The payment itself is still pending afterwards."""
	body = {
		"paytmMid": settings.merchant_id,
		"paytmTid": txn.tid,
		"transactionDateTime": txn.transaction_datetime,
		"merchantTransactionId": txn.order_id,
		"merchantReferenceNo": reference_no,
		"transactionAmount": str(round(flt(txn.amount) * 100)),  # paise
		"merchantExtendedInfo": {**EDC_EXTENDED_INFO, "paymentMode": pay_mode},
	}
	extend_info = {k: v for k, v in {"customerName": customer_name, "phoneNumber": phone}.items() if v}
	if extend_info:
		body["extendInfo"] = extend_info
	try:
		res = _post(settings, EDC_SALE_PATH, body)
	except Exception as e:
		_update_txn(txn, "Failed", {"error": str(e)}, str(e))
		frappe.db.commit()
		frappe.log_error(title="Paytm EDC sale request failed", message=frappe.get_traceback())
		frappe.throw(_("Could not reach Paytm: {0}").format(e))

	info = (res.get("body") or {}).get("resultInfo") or {}
	status = (info.get("resultStatus") or "").upper()
	# The machine has only accepted the request here; the payment itself is still pending.
	if status in ("FAIL", "F", "FAILURE"):
		_update_txn(txn, "Failed", res, info.get("resultMsg"))
		frappe.db.commit()
		frappe.throw(_("Paytm rejected the request: {0}").format(info.get("resultMsg") or status))

	_update_txn(txn, "Pending", res, info.get("resultMsg"))


@frappe.whitelist()
def create_qr(invoice_name, amount, mobile=None, user=None, as_link=0):
	"""Create a Paytm dynamic UPI QR for the amount; returns the QR image and the order id to poll.
	mobile is the customer's WhatsApp number when the cashier sends the QR's pay link to them.
	posId is the POS ID of the cashier's machine (SSPL Paytm Device), else QR POS ID, else the
	user id; that machine's TID is kept on the row.

	as_link (with a mobile) makes a Paytm payment link for the bill instead: an https link the
	customer taps in WhatsApp to pay in any UPI app, without the Rs 2000 cap UPI apps put on a
	QR picture scanned from the gallery. Its QR image is the link's, so it still scans at the
	counter. When Paytm refuses the link, a dynamic QR is made as before."""
	settings = _settings()
	if not settings.qr_enabled:
		frappe.throw(_("Dynamic QR is disabled in SSPL Paytm Settings"))
	amount = flt(amount, 2)
	if amount <= 0:
		frappe.throw(_("Amount must be greater than 0"))
	if not frappe.db.exists("Sales Invoice", invoice_name):
		frappe.throw(_("Sales Invoice {0} not found").format(invoice_name))

	now = now_datetime()
	# Paytm order ids allow only letters, digits, "_", "-" and "@" (max 50); series often contain "/"
	order_id = f"{_paytm_bill_no(invoice_name)[:40]}-{now.strftime('%H%M%S%f')[:9]}"
	device = next(iter(_user_devices(settings, user)), None)
	pos_id = (
		(device and device.pos_id)
		or settings.qr_pos_id
		or re.sub(r"[^A-Za-z0-9_]", "_", frappe.session.user)[:20]
	)

	row = {
		"doctype": "SSPL Paytm Transaction",
		"order_id": order_id,
		"sales_invoice": invoice_name,
		"amount": amount,
		"status": "Pending",
		"channel": "QR",
		"customer_mobile": _valid_phone(mobile) or None,
		"device_name": pos_id,
		"tid": device.tid if device else None,
		"transaction_datetime": now.strftime("%Y-%m-%d %H:%M:%S"),
	}
	if frappe.utils.cint(as_link) and row["customer_mobile"]:
		link = _bill_link(settings, frappe.get_doc({**row, "channel": "Link"}).insert(ignore_permissions=True))
		if link:
			return link
		# the failed link keeps its order id
		order_id = row["order_id"] = f"{order_id[:46]}-Q"
	txn = frappe.get_doc(row).insert(ignore_permissions=True)

	rb = _request_qr(settings, txn)
	return {
		"order_id": order_id,
		"status": "Pending",
		"qr_image": rb.get("image") or _qr_png(rb.get("qrData")),
		"qr_data": rb.get("qrData"),
		"channel": "QR",
		"pos_id": pos_id,
		"tid": txn.tid,
	}


def _bill_link(settings, txn):
	"""Get the Paytm payment link of a new bill Link row (its order id is the linkOrderId) and
	return create_qr's answer for it, or None (row marked Failed) when Paytm will not make it."""
	inv = frappe.db.get_value("Sales Invoice", txn.sales_invoice, ["customer", "customer_name"], as_dict=True)
	txn.link_description = LINK_DESCRIPTION
	if not _try_link(settings, txn, inv.customer_name or inv.customer):
		return None
	return {
		"order_id": txn.order_id,
		"status": "Pending",
		"qr_image": _qr_png(txn.short_url),
		"short_url": txn.short_url,
		"channel": "Link",
		"pos_id": txn.device_name,
		"tid": txn.tid,
	}


def _try_link(settings, txn, customer_name):
	"""_request_link for callers that fall back to a QR: False (row marked Failed) when Paytm refuses."""
	try:
		_request_link(settings, txn, customer_name, description=LINK_DESCRIPTION)
		return True
	except frappe.ValidationError:
		frappe.clear_messages()
		frappe.log_error(title="Paytm link failed, sending a QR", message=frappe.get_traceback())
		return False


def _request_link(settings, txn, customer_name, send_sms=False, description=None):
	"""Ask Paytm for a fixed-amount payment link for a new Link row, bound to its order id
	(linkOrderId) so the PG status API and the webhook find it. Marks the row Failed (committed)
	and throws when Paytm refuses; sets link_id and short_url on success. description is what the
	customer sees on Paytm's page (max 30 characters), when it is not the row's link_description."""
	body = {
		"mid": settings.merchant_id,
		"linkType": "FIXED",
		"linkName": re.sub(r"[^A-Za-z0-9]", "", customer_name or "")[:64] or "Payment",
		"linkDescription": description or txn.link_description,
		"amount": flt(txn.amount, 2),
		"linkOrderId": txn.order_id,
		"singleTransactionOnly": True,
		"sendSms": bool(send_sms),
		"sendEmail": False,
	}
	if settings.payment_notification_url:
		body["statusCallbackUrl"] = settings.payment_notification_url
	if txn.customer_mobile:
		body["customerContact"] = {"customerName": customer_name, "customerMobile": txn.customer_mobile}
	try:
		res = _post_link(settings, LINK_CREATE_PATH, body)
	except Exception as e:
		_update_txn(txn, "Failed", {"error": str(e)}, str(e))
		frappe.db.commit()
		frappe.log_error(title="Paytm link create failed", message=frappe.get_traceback())
		frappe.throw(_("Could not reach Paytm: {0}").format(e))

	rb = res.get("body") or {}
	info = rb.get("resultInfo") or {}
	if (info.get("resultStatus") or "").upper() != "SUCCESS" or not rb.get("shortUrl"):
		msg = info.get("resultMessage") or info.get("resultMsg") or "no link returned"
		_update_txn(txn, "Failed", res, msg)
		frappe.db.commit()
		frappe.throw(_("Paytm could not create the link: {0}").format(msg))

	txn.link_id = str(rb.get("linkId") or "")
	txn.short_url = rb["shortUrl"]
	_update_txn(txn, "Pending", res, info.get("resultMessage"))


def _request_qr(settings, txn):
	"""Ask Paytm PG for the dynamic QR of a new QR row; marks the row Failed (committed) and throws
	when Paytm refuses. Returns Paytm's response body (image, qrData)."""
	body = {
		"mid": settings.merchant_id,
		"orderId": txn.order_id,
		"amount": f"{flt(txn.amount):.2f}",  # rupees, unlike the EDC paise amount
		"businessType": "UPI_QR_CODE",
		"posId": txn.device_name,
	}
	try:
		res = _post_pg(
			settings, PG_QR_CREATE_PATH, body, {"clientId": settings.qr_client_id or "C11", "version": "v1"}
		)
	except Exception as e:
		_update_txn(txn, "Failed", {"error": str(e)}, str(e))
		frappe.db.commit()
		frappe.log_error(title="Paytm QR create failed", message=frappe.get_traceback())
		frappe.throw(_("Could not reach Paytm: {0}").format(e))

	rb = res.get("body") or {}
	info = rb.get("resultInfo") or {}
	# The base64 image is large; keep it out of the stored response
	stored = {**res, "body": {k: v for k, v in rb.items() if k != "image"}}
	if (info.get("resultStatus") or "").upper() != "SUCCESS" or not (rb.get("image") or rb.get("qrData")):
		_update_txn(txn, "Failed", stored, info.get("resultMsg"))
		frappe.db.commit()
		frappe.throw(
			_("Paytm could not create the QR: {0}").format(info.get("resultMsg") or "no QR returned")
		)

	txn.qr_data = rb.get("qrData")
	_update_txn(txn, "Pending", stored, info.get("resultMsg"))
	return rb


def _qr_png(data):
	"""Base64 PNG of the UPI string, for when Paytm returns qrData without an image."""
	from pyqrcode import create as qrcreate

	buf = io.BytesIO()
	qrcreate(data).png(buf, scale=8, quiet_zone=2)
	return base64.b64encode(buf.getvalue()).decode()


@frappe.whitelist(methods=["POST"])
def create_payment_link(customer, amount, description=None, mobile=None, send_sms=0):
	"""Create a fixed-amount Paytm payment link for a customer receipt; returns the link row.
	The link carries our order id (linkOrderId) so status checks and the webhook find it."""
	_require_desk_user()
	settings = _settings()
	amount = flt(amount, 2)
	if amount <= 0:
		frappe.throw(_("Amount must be greater than 0"))
	customer_name = frappe.db.get_value("Customer", customer, "customer_name")
	if not customer_name:
		frappe.throw(_("Customer {0} not found").format(customer))
	if not settings.upi_account:
		frappe.throw(_("Set the UPI Account in SSPL Paytm Settings; link payments are received into it"))

	mobile = _valid_phone(mobile) or _valid_phone(frappe.db.get_value("Customer", customer, "mobile_no"))
	if frappe.utils.cint(send_sms) and not mobile:
		frappe.throw(_("A valid mobile number is needed to send the link by SMS"))
	# linkDescription is limited to 30 characters, linkName to 64
	description = (description or "").strip()[:30] or LINK_DESCRIPTION
	now = now_datetime()
	order_id = f"LNK{now.strftime('%y%m%d%H%M%S%f')[:16]}"

	txn = frappe.get_doc(
		{
			"doctype": "SSPL Paytm Transaction",
			"order_id": order_id,
			"amount": amount,
			"status": "Pending",
			"channel": "Link",
			"customer": customer,
			"customer_mobile": mobile,
			"link_description": description,
			"transaction_datetime": now.strftime("%Y-%m-%d %H:%M:%S"),
		}
	).insert(ignore_permissions=True)

	_request_link(settings, txn, customer_name, send_sms=frappe.utils.cint(send_sms))
	return _txn_result(txn)


@frappe.whitelist(methods=["POST"])
def send_payment_request(
	customer,
	amount,
	mobile,
	pos_id,
	tid=None,
	description=None,
	company=None,
	cost_center=None,
	upi_account=None,
):
	"""Have Paytm send a payment request for a customer receipt to the customer's phone, from the
	operator's POS ID (wb-posid; wb-tid is kept on the row). Returns the row with the payment URL
	in short_url. Confirmed and receipted like a payment link (channel "Link", no link_id)."""
	_require_desk_user()
	settings = _settings()
	amount = flt(amount, 2)
	if amount <= 0:
		frappe.throw(_("Amount must be greater than 0"))
	if not frappe.db.exists("Customer", customer):
		frappe.throw(_("Customer {0} not found").format(customer))
	mobile = _valid_phone(mobile)
	if not mobile:
		frappe.throw(_("A valid 10-digit mobile number is needed to send a payment request"))
	pos_id = (pos_id or "").strip()
	if not pos_id:
		frappe.throw(_("No POS ID: assign a card machine with a POS ID to this user in SSPL Paytm Settings"))
	upi_account = upi_account or settings.upi_account
	if not upi_account:
		frappe.throw(_("Set the UPI Account in SSPL Paytm Settings; payment requests are received into it"))
	_validate_receipt_accounts(upi_account, company, cost_center)

	now = now_datetime()
	txn = frappe.get_doc(
		{
			"doctype": "SSPL Paytm Transaction",
			"order_id": f"{PAYMENT_REQUEST_PREFIX}{now.strftime('%y%m%d%H%M%S%f')[:16]}",
			"amount": amount,
			"status": "Pending",
			"channel": "Link",
			"customer": customer,
			"customer_mobile": mobile,
			"link_description": (description or "").strip()[:140],
			"upi_account": upi_account,
			"company": company or None,
			"cost_center": cost_center or None,
			"device_name": pos_id,
			"tid": (tid or "").strip() or None,
			"transaction_datetime": now.strftime("%Y-%m-%d %H:%M:%S"),
		}
	).insert(ignore_permissions=True)

	body = {
		"mid": settings.merchant_id,
		"merchantOrderId": txn.order_id,
		"amount": f"{amount:.2f}",
		"posId": pos_id,
		"userPhoneNo": mobile,
	}
	try:
		res = _post_payment_request(settings, body)
	except Exception as e:
		_update_txn(txn, "Failed", {"error": str(e)}, str(e))
		frappe.db.commit()
		frappe.log_error(title="Paytm payment request failed", message=frappe.get_traceback())
		frappe.throw(_("Could not reach Paytm: {0}").format(e))

	rb = res.get("body") or {}
	info = rb.get("resultInfo") or {}
	if (info.get("resultStatus") or "").upper() != "SUCCESS" or not rb.get("paymentUrl"):
		msg = info.get("resultMsg") or "no payment URL returned"
		_update_txn(txn, "Failed", res, msg)
		frappe.db.commit()
		frappe.throw(_("Paytm could not send the payment request: {0}").format(msg))

	txn.short_url = rb["paymentUrl"]
	_update_txn(txn, "Pending", res, info.get("resultMsg"))
	return _txn_result(txn)


def _post_payment_request(settings, body):
	"""Payment request variant of _post_link(): head is {clientId, version, signature}; rejections
	come back as HTTP 200 with resultInfo.resultStatus FAILURE (checked by the caller)."""
	from paytmchecksum import generateSignature

	body_str = json.dumps(body, separators=(",", ":"))
	head = {
		"clientId": settings.qr_client_id or "C11",
		"version": "v1",
		"signature": generateSignature(body_str, _pg_key(settings)),
	}
	payload = '{"head":' + json.dumps(head, separators=(",", ":")) + ',"body":' + body_str + "}"
	res = requests.post(
		LINK_BASE_URL[settings.environment] + PAYMENT_REQUEST_PATH,
		data=payload,
		headers={"Content-Type": "application/json"},
		timeout=REQUEST_TIMEOUT,
	)
	res.raise_for_status()
	return res.json()


@frappe.whitelist()
def get_customer_whatsapp(customer):
	"""Customer's number for the receipt form: its saved WhatsApp number, else its mobile."""
	_require_desk_user()
	from ssplbilling.api.print_preview_api import get_party_mobile, get_party_saved_whatsapp

	return _valid_phone(get_party_saved_whatsapp("Customer", customer)) or _valid_phone(
		get_party_mobile("Customer", customer)
	)


@frappe.whitelist(methods=["POST"])
def create_receipt_qr(
	customer,
	amount,
	description=None,
	mobile=None,
	company=None,
	cost_center=None,
	upi_account=None,
	user=None,
	allocations=None,
	as_link=0,
):
	"""Dynamic UPI QR for a customer receipt (no invoice), shown on screen or shared with the
	customer. Valid for QR_EXPIRY_SECONDS; once paid it gets its Receipt Payment Entry like a link.

	company, cost_center and upi_account are the operator's defaults (wb-company, wb-cost-center,
	wb-upi). They are stored on the row because the Payment Entry is made later, by the webhook or
	the page's polling; upi_account falls back to the UPI Account in SSPL Paytm Settings.

	posId is chosen as in create_qr (cashier desk): the POS ID of the user's machine (SSPL Paytm
	Device), else QR POS ID, else the user id; that machine's TID is kept on the row.

	as_link (with a mobile) makes a Paytm payment link instead, receipted the same way. When Paytm
	refuses it, the QR is made as before: the answer's channel says which one it is."""
	_require_desk_user()
	settings = _settings()
	as_link = frappe.utils.cint(as_link)
	if not as_link and not settings.qr_enabled:
		frappe.throw(_("Dynamic QR is disabled in SSPL Paytm Settings"))
	amount = flt(amount, 2)
	if amount <= 0:
		frappe.throw(_("Amount must be greater than 0"))
	if not frappe.db.exists("Customer", customer):
		frappe.throw(_("Customer {0} not found").format(customer))
	upi_account = upi_account or settings.upi_account
	if not upi_account:
		frappe.throw(_("Set the UPI Account in SSPL Paytm Settings; QR receipts are received into it"))
	_validate_receipt_accounts(upi_account, company, cost_center)
	allocations = _clean_allocations(allocations, customer, amount)
	device = next(iter(_user_devices(settings, user)), None)
	pos_id = (
		(device and device.pos_id)
		or settings.qr_pos_id
		or re.sub(r"[^A-Za-z0-9_]", "_", frappe.session.user)[:20]
	)

	now = now_datetime()
	stamp = now.strftime("%y%m%d%H%M%S%f")[:16]
	row = {
		"doctype": "SSPL Paytm Transaction",
		"order_id": f"RQR{stamp}",
		"amount": amount,
		"status": "Pending",
		"channel": "QR",
		"customer": customer,
		"customer_mobile": _valid_phone(mobile)
		or _valid_phone(frappe.db.get_value("Customer", customer, "mobile_no")),
		"link_description": (description or "").strip()[:140],
		"upi_account": upi_account,
		"company": company or None,
		"cost_center": cost_center or None,
		"allocations": allocations,
		"device_name": pos_id,
		"tid": device.tid if device else None,
		"transaction_datetime": now.strftime("%Y-%m-%d %H:%M:%S"),
	}
	if as_link:
		if not row["customer_mobile"]:
			frappe.throw(_("A valid 10-digit mobile number is needed to send a payment link"))
		link = frappe.get_doc({**row, "order_id": f"LNK{stamp}", "channel": "Link"}).insert(
			ignore_permissions=True
		)
		customer_name = frappe.db.get_value("Customer", customer, "customer_name") or customer
		# the remarks stay on our row: they are for the Payment Entry, not the customer
		if _try_link(settings, link, customer_name):
			return {**_txn_result(link), "pos_id": pos_id, "tid": link.tid}
		if not settings.qr_enabled:
			frappe.throw(_("Paytm could not create the link: {0}").format(link.result_message))
	txn = frappe.get_doc(row).insert(ignore_permissions=True)
	rb = _request_qr(settings, txn)
	return {
		**_txn_result(txn),
		"qr_image": rb.get("image") or _qr_png(rb.get("qrData")),
		"pos_id": pos_id,
		"tid": txn.tid,
	}


@frappe.whitelist()
def get_receipt_qr(order_id):
	"""QR image of an unpaid receipt QR, to show it again after the page is reloaded."""
	_require_desk_user()
	txn = frappe.get_doc("SSPL Paytm Transaction", order_id)
	if not _is_receipt(txn) or txn.channel != "QR" or not txn.qr_data:
		frappe.throw(_("No QR stored for {0}").format(order_id))
	return {**_txn_result(txn), "qr_image": _qr_png(txn.qr_data)}


@frappe.whitelist(methods=["POST"])
def send_receipt_to_device(
	customer,
	amount,
	tid=None,
	description=None,
	mobile=None,
	company=None,
	cost_center=None,
	upi_account=None,
	user=None,
	allocations=None,
):
	"""Customer receipt (no invoice) paid on the card machine: the amount goes to the user's machine,
	which opens on its UPI QR. Once paid it gets its Receipt Payment Entry like a receipt QR.
	tid defaults to the user's first assigned machine; the accounts are as in create_receipt_qr."""
	_require_desk_user()
	settings = _settings()
	amount = flt(amount, 2)
	if amount <= 0:
		frappe.throw(_("Amount must be greater than 0"))
	if not frappe.db.exists("Customer", customer):
		frappe.throw(_("Customer {0} not found").format(customer))
	if not tid:
		device = next(iter(_user_devices(settings, user)), None)
		if not device:
			frappe.throw(_("No card machine is assigned to you in SSPL Paytm Settings"))
		tid = device.tid
	device = _device_for(settings, tid, user)
	upi_account = upi_account or settings.upi_account
	if not upi_account:
		frappe.throw(_("Set the UPI Account in SSPL Paytm Settings; machine receipts are received into it"))
	_validate_receipt_accounts(upi_account, company, cost_center)
	allocations = _clean_allocations(allocations, customer, amount)

	now = now_datetime()
	# ECR ids are plain alphanumeric
	order_id = f"REC{now.strftime('%y%m%d%H%M%S%f')[:16]}"
	phone = _valid_phone(mobile) or _valid_phone(frappe.db.get_value("Customer", customer, "mobile_no"))
	txn = frappe.get_doc(
		{
			"doctype": "SSPL Paytm Transaction",
			"order_id": order_id,
			"amount": amount,
			"status": "Pending",
			"channel": "EDC",
			"customer": customer,
			"customer_mobile": phone,
			"link_description": (description or "").strip()[:140],
			"upi_account": upi_account,
			"company": company or None,
			"cost_center": cost_center or None,
			"allocations": allocations,
			"device_name": device.device_name,
			"tid": tid,
			"transaction_datetime": now.strftime("%Y-%m-%d %H:%M:%S"),
		}
	).insert(ignore_permissions=True)
	customer_name = frappe.db.get_value("Customer", customer, "customer_name") or customer
	_push_to_device(settings, txn, order_id, "QR", customer_name, phone)
	return _txn_result(txn)


@frappe.whitelist()
def get_invoice_qr(order_id):
	"""QR image of a bill's unpaid QR, to show it again when the cashier opens it from the queue."""
	_require_desk_user()
	txn = frappe.get_doc("SSPL Paytm Transaction", order_id)
	data = txn.qr_data if txn.channel == "QR" else txn.short_url if txn.channel == "Link" else None
	if not txn.sales_invoice or not data:
		frappe.throw(_("No QR stored for {0}").format(order_id))
	return {**_txn_result(txn), "qr_image": _qr_png(data), "pos_id": txn.device_name, "tid": txn.tid}


def _validate_receipt_accounts(upi_account, company, cost_center):
	"""Fail at QR creation, not after the customer has paid, when the receipt cannot be posted."""
	acc = frappe.db.get_value("Account", upi_account, ["company", "is_group", "disabled"], as_dict=True)
	if not acc or acc.is_group or acc.disabled:
		frappe.throw(_("UPI account {0} is not a usable ledger account").format(upi_account))
	if company and acc.company != company:
		frappe.throw(_("UPI account {0} does not belong to company {1}").format(upi_account, company))
	if cost_center:
		cc_company = frappe.db.get_value("Cost Center", cost_center, "company")
		if not cc_company:
			frappe.throw(_("Cost Center {0} not found").format(cost_center))
		if cc_company != (company or acc.company):
			frappe.throw(
				_("Cost Center {0} does not belong to company {1}").format(cost_center, company or acc.company)
			)


ALLOCATION_DOCTYPES = ("Sales Invoice", "Payment Entry", "Journal Entry")


def _clean_allocations(allocations, customer, amount):
	"""Bills / unlinked entries picked on the Paytm Receipt page (OutstandingBillsModal rows), checked
	and kept as JSON on the row: _make_receipt applies them once the receipt is paid, which can be
	much later. Each must be a submitted document of this customer; together at most the amount."""
	rows = frappe.parse_json(allocations) if allocations else []
	if not rows:
		return None
	if not isinstance(rows, list):
		frappe.throw(_("Invalid allocations"))
	clean = []
	for a in rows:
		doctype, name = a.get("reference_doctype"), a.get("reference_name")
		allocated = abs(flt(a.get("allocated_amount"), 2))
		if allocated <= 0:
			continue
		if doctype not in ALLOCATION_DOCTYPES or not name:
			frappe.throw(_("Cannot link {0} {1}").format(doctype, name))
		if doctype == "Sales Invoice":
			ok = frappe.db.exists(doctype, {"name": name, "docstatus": 1, "customer": customer})
		elif doctype == "Payment Entry":
			ok = frappe.db.exists(
				doctype, {"name": name, "docstatus": 1, "party_type": "Customer", "party": customer}
			)
		else:
			ok = frappe.db.exists(
				"Journal Entry Account",
				{"parent": name, "docstatus": 1, "party_type": "Customer", "party": customer},
			)
		if not ok:
			frappe.throw(_("{0} {1} is not a submitted entry of {2}").format(doctype, name, customer))
		clean.append(
			{
				"reference_doctype": doctype,
				"reference_name": name,
				"total_amount": flt(a.get("total_amount"), 2),
				"outstanding_amount": flt(a.get("outstanding_amount"), 2),
				"allocated_amount": allocated,
				"_row": a.get("_row"),
			}
		)
	# net of credit notes (negative outstanding), as Payment & Receipt Entry allows a bill plus its return
	net = sum((-1 if a["outstanding_amount"] < 0 else 1) * a["allocated_amount"] for a in clean)
	if net > flt(amount, 2) + 0.01:
		frappe.throw(_("Linked amount is more than the receipt amount {0}").format(flt(amount, 2)))
	return json.dumps(clean) if clean else None


def _live_invoice_refs(allocations):
	"""Sales Invoice links re-read at receipt time: the bill may have been paid since the QR was made,
	so each allocation is clamped to what is outstanding now (credit notes keep their minus sign)."""
	refs = []
	for a in allocations:
		if a.get("reference_doctype") != "Sales Invoice":
			continue
		inv = frappe.db.get_value(
			"Sales Invoice",
			{"name": a["reference_name"], "docstatus": 1},
			["grand_total", "outstanding_amount"],
			as_dict=True,
		)
		outstanding = flt(inv.outstanding_amount, 2) if inv else 0
		if not outstanding:
			continue
		sign = 1 if outstanding > 0 else -1
		refs.append(
			{
				"reference_doctype": "Sales Invoice",
				"reference_name": a["reference_name"],
				"total_amount": inv.grand_total,
				"outstanding_amount": outstanding,
				"allocated_amount": sign * min(abs(flt(a.get("allocated_amount"))), abs(outstanding)),
			}
		)
	return refs


def _reconcile_allocations(txn, pe_name, allocations, company):
	"""Unlinked Payment / Journal Entries picked for the receipt, reconciled against the new Payment
	Entry as Payment & Receipt Entry does. A failure is logged and never undoes the receipt.
	Returns the allocations that were reconciled."""
	from ssplbilling.api.reconcile_api import post_reconciliation

	picked = [a for a in allocations if a.get("reference_doctype") in ("Payment Entry", "Journal Entry")]
	# what the bill links left of the new entry; reconcile checks against this
	unallocated = flt(frappe.db.get_value("Payment Entry", pe_name, "unallocated_amount"), 2)
	if not picked or unallocated <= 0:
		return []
	cross = [
		{
			"payment_type": "Payment Entry",
			"payment_name": pe_name,
			"reference_row": None,
			"invoice_type": a["reference_doctype"],
			"invoice_name": a["reference_name"],
			"amount": flt(a.get("allocated_amount")),
			"unreconciled_amount": unallocated,
		}
		for a in picked
	]
	frappe.db.savepoint("paytm_link_reconcile")
	try:
		post_reconciliation("Customer", txn.customer, json.dumps(cross), company=company)
		return picked
	except Exception:
		frappe.db.rollback(save_point="paytm_link_reconcile")
		frappe.log_error(title="Paytm receipt: reconciliation failed", message=frappe.get_traceback())
		return []


def _is_receipt(txn):
	"""Receipt rows (payment link, receipt QR) belong to a customer, not a bill; a successful one
	creates its own Payment Entry. Cashier EDC/QR rows carry a sales_invoice instead."""
	return bool(txn.customer) and not txn.sales_invoice


def _qr_expires_in(channel, status, creation):
	if channel != "QR" or status != "Pending" or not creation:
		return 0
	age = (now_datetime() - frappe.utils.get_datetime(creation)).total_seconds()
	return max(0, int(QR_EXPIRY_SECONDS - age))


@frappe.whitelist()
def get_payment_links(limit=100, status=None, cost_center=None, tids=None, date=None):
	"""Payment links, receipt QRs and machine receipts, newest first, for the left panel of the
	Paytm receipt page.

	cost_center keeps the operator's cost center only; tids (JSON list) keeps rows made on those
	card machines (Send to Machine and receipt QRs carry the machine's TID); date keeps that
	one day."""
	_require_desk_user()
	filters = {
		"channel": ("in", RECEIPT_CHANNELS),
		"customer": ("is", "set"),
		"sales_invoice": ("is", "not set"),
	}
	if status:
		filters["status"] = status
	if cost_center:
		filters["cost_center"] = cost_center
	if tids is not None:
		tids = [t for t in (frappe.parse_json(tids) or []) if t]
		if not tids:
			return []
		filters["tid"] = ("in", tids)
	if date:
		filters["creation"] = ("between", [date, date])
	rows = frappe.get_all(
		"SSPL Paytm Transaction",
		filters=filters,
		fields=[
			"order_id",
			"channel",
			"creation",
			"status",
			"amount",
			"customer",
			"customer_mobile",
			"link_description",
			"short_url",
			"payment_entry",
			"pay_method",
			"rrn",
			"paytm_txn_id",
			"result_message",
			"transaction_datetime",
			"owner",
			"qr_data",
			"device_name",
			"allocations",
		],
		order_by="creation desc",
		limit_page_length=frappe.utils.cint(limit) or 100,
	)
	for r in rows:
		r.expires_in = _qr_expires_in(r.channel, r.status, r.pop("creation"))
		# a receipt QR's link is its UPI string, what scanning the QR gives
		qr_data = r.pop("qr_data")
		r.pay_url = qr_data if r.channel == "QR" else ""
		r.allocations = frappe.parse_json(r.allocations) if r.allocations else []
	return rows



@frappe.whitelist(methods=["POST"])
def retry_link_receipt(order_id):
	"""Create the Payment Entry for a paid link or receipt QR whose automatic receipt failed."""
	_require_desk_user()
	txn = frappe.get_doc("SSPL Paytm Transaction", order_id)
	if not _is_receipt(txn) or txn.status != "Success":
		frappe.throw(_("Only a paid payment link or receipt QR can get a receipt"))
	if not txn.payment_entry:
		_make_receipt(txn)
		if not txn.payment_entry:
			frappe.db.commit()
			frappe.throw(_("Payment Entry could not be created; see Error Log"))
		txn.result_message = None
		txn.save(ignore_permissions=True)
	return _txn_result(txn)


def refresh_pending_links():
	"""Scheduler: re-read unpaid receipts from Paytm so one paid after the page was closed (and
	whose webhook was missed) still gets its receipt. One row failing never stops the rest."""
	settings = frappe.get_cached_doc("SSPL Paytm Settings")
	if not settings.enabled or not settings.merchant_id:
		return
	now = now_datetime()
	qr_since = frappe.utils.add_days(now, -RECEIPT_QR_REFRESH_DAYS)
	rows = frappe.get_all(
		"SSPL Paytm Transaction",
		filters={
			"channel": ("in", RECEIPT_CHANNELS),
			"customer": ("is", "set"),
			"sales_invoice": ("is", "not set"),
			"status": "Pending",
			"creation": (">=", frappe.utils.add_days(now, -LINK_REFRESH_DAYS)),
		},
		fields=["name", "channel", "creation"],
	)
	# Paytm has no QR void: a QR cancelled on the page can still be scanned until it expires
	rows += frappe.get_all(
		"SSPL Paytm Transaction",
		filters={
			"channel": "QR",
			"customer": ("is", "set"),
			"sales_invoice": ("is", "not set"),
			"status": "Cancelled",
			"creation": (">=", frappe.utils.add_to_date(now, seconds=-2 * QR_EXPIRY_SECONDS)),
		},
		fields=["name", "channel", "creation"],
	)
	# nor a payment request, and expiring a payment link can fail: a stopped one may still be paid
	rows += frappe.get_all(
		"SSPL Paytm Transaction",
		filters={
			"channel": "Link",
			"customer": ("is", "set"),
			"sales_invoice": ("is", "not set"),
			"status": "Cancelled",
			"creation": (">=", frappe.utils.add_days(now, -RECEIPT_QR_REFRESH_DAYS)),
		},
		fields=["name", "channel", "creation"],
	)
	for row in rows:
		order_id = row.name
		if row.channel == "QR" and row.creation < qr_since:
			# long past Paytm's QR expiry: stop asking
			frappe.db.set_value("SSPL Paytm Transaction", order_id, "status", "Cancelled")
			frappe.db.commit()
			continue
		try:
			_refresh_from_paytm(frappe.get_doc("SSPL Paytm Transaction", order_id))
			frappe.db.commit()
		except frappe.QueryDeadlockError:
			# the webhook or the page updated this row meanwhile: the next run checks it again
			frappe.db.rollback()
		except Exception:
			frappe.db.rollback()
			frappe.log_error(title="Paytm link refresh failed", message=frappe.get_traceback())


def _expire_link(txn):
	settings = _settings()
	try:
		res = _post_link(settings, LINK_EXPIRE_PATH, {"mid": settings.merchant_id, "linkId": txn.link_id})
	except Exception:
		frappe.log_error(title="Paytm link expire failed", message=frappe.get_traceback())
		return
	info = (res.get("body") or {}).get("resultInfo") or {}
	msg = info.get("resultMessage") or info.get("resultMsg") or info.get("resultStatus") or "no reply"
	txn.db_set("result_message", f"Expire: {msg}")


def _make_receipt(txn):
	"""Submit the Receipt Payment Entry for a paid link or receipt QR, once: the row lock makes the webhook and
	the page's polling agree on who creates it. Runs as the link's creator, since the webhook
	request is a Guest. A failure is logged and leaves the link Success without an entry."""
	from ssplbilling.api.paymentv2_api import _build_and_submit_payment_entry

	if frappe.db.get_value("SSPL Paytm Transaction", txn.name, "payment_entry", for_update=True):
		return
	settings = frappe.get_cached_doc("SSPL Paytm Settings")
	# rows from before these fields existed use the settings account and the default company
	upi_account = txn.get("upi_account") or settings.upi_account
	session_user = frappe.session.user
	frappe.db.savepoint("paytm_link_receipt")
	try:
		if session_user == "Guest":
			frappe.set_user(txn.owner)
		company = txn.get("company") or frappe.db.get_value("Account", upi_account, "company")
		data = {
			"payment_type": "Receive",
			"party_type": "Customer",
			"party": txn.customer,
			"amount": txn.amount,
			"mop_account": upi_account,
			"company": company,
			"cost_center": txn.get("cost_center"),
			# same fallback as the cashier desk when no Mode of Payment maps to the account
			"mode_of_payment": frappe.db.get_value(
				"Mode of Payment Account", {"default_account": upi_account}, "parent"
			)
			or "Cash",
			"reference_no": txn.rrn or txn.paytm_txn_id or txn.order_id,
			"reference_date": frappe.utils.today(),
			"remarks": f"Paytm {RECEIPT_LABELS.get(txn.channel, 'UPI QR')} {txn.order_id}: "
			f"{txn.link_description or ''}".strip()
			+ (f" · Mobile {txn.customer_mobile}" if txn.customer_mobile else ""),
		}
		# bills / entries picked on the Paytm Receipt page
		allocations = frappe.parse_json(txn.get("allocations")) if txn.get("allocations") else []
		refs = _live_invoice_refs(allocations)
		pe_name = None
		applied = []
		if refs:
			# a bill link that no longer fits must not stop the customer's money being receipted
			frappe.db.savepoint("paytm_link_refs")
			try:
				pe_name = _build_and_submit_payment_entry({**data, "references": refs})
				applied = refs
			except Exception:
				frappe.db.rollback(save_point="paytm_link_refs")
				frappe.log_error(title="Paytm receipt: bill links dropped", message=frappe.get_traceback())
		if not pe_name:
			pe_name = _build_and_submit_payment_entry(data)
		txn.payment_entry = pe_name
		applied += _reconcile_allocations(txn, pe_name, allocations, company)
		if allocations:
			# keep only what was actually linked, so the page does not show dropped bills
			txn.allocations = json.dumps(applied) if applied else None
		try:
			from ssplbilling.api.automatic_entries_api import mirror_standalone_payment_entry

			frappe.db.savepoint("paytm_link_mirror")
			mirror_standalone_payment_entry(frappe.get_doc("Payment Entry", pe_name))
		except Exception:
			frappe.db.rollback(save_point="paytm_link_mirror")
			frappe.log_error(frappe.get_traceback(), "Automatic Entries: payment mirror failed")
	except Exception:
		frappe.db.rollback(save_point="paytm_link_receipt")
		frappe.log_error(title="Paytm link receipt failed", message=frappe.get_traceback())
		txn.result_message = _("Paid, but the Payment Entry could not be created; see Error Log")
	finally:
		if frappe.session.user != session_user:
			frappe.set_user(session_user)


def _retry_on_row_conflict(fn):
	"""Run a request again when another request changed the same Paytm order under it.

	The webhook, the page's polling (get_status / get_qr_queue) and Cancel can refresh one order at
	the same moment. Both read the row, ask Paytm and save; the second save finds the row changed
	since its transaction began and MariaDB refuses it (1020, raised as QueryDeadlockError). Its
	transaction is stale, so it is rolled back whole and the request run once more on fresh rows,
	where it usually finds the payment already recorded. Only for requests that own their
	transaction: cashier submit calls the refresh too and must never be rolled back from here."""

	@functools.wraps(fn)
	def wrapper(*args, **kwargs):
		try:
			return fn(*args, **kwargs)
		except frappe.QueryDeadlockError:
			frappe.db.rollback()
			return fn(*args, **kwargs)

	return wrapper


@frappe.whitelist(methods=["POST"])
@_retry_on_row_conflict
def get_status(order_id):
	"""Ask Paytm for the payment status and return the result for the cashier page."""
	txn = frappe.get_doc("SSPL Paytm Transaction", order_id)
	if txn.status == "Pending":
		_refresh_from_paytm(txn)
	return _txn_result(txn)


@frappe.whitelist(methods=["POST"])
@_retry_on_row_conflict
def get_qr_queue():
	"""This cashier's Paytm requests today (screen QR, phone pay link, card machine) whose bill is
	still a draft, oldest first: Pending ones (re-checked with Paytm, dropped once older than the QR
	expiry) and paid ones waiting to be posted. Only the newest request per bill is kept."""
	_require_desk_user()
	names = frappe.get_all(
		"SSPL Paytm Transaction",
		filters={
			"channel": ("in", ("QR", "EDC", "Link")),
			"sales_invoice": ("is", "set"),
			"owner": frappe.session.user,
			"status": ("in", ("Pending", "Success")),
			"creation": (">=", frappe.utils.today()),
		},
		pluck="name",
		order_by="creation desc",
	)
	rows, seen = [], set()
	for name in names:
		txn = frappe.get_doc("SSPL Paytm Transaction", name)
		if txn.sales_invoice in seen:
			continue
		inv = frappe.db.get_value(
			"Sales Invoice", txn.sales_invoice, ["docstatus", "customer", "customer_name"], as_dict=True
		)
		if not inv or inv.docstatus != 0:
			continue
		if txn.status == "Pending":
			_refresh_from_paytm(txn)
			age = (now_datetime() - frappe.utils.get_datetime(txn.creation)).total_seconds()
			if txn.status == "Pending" and txn.channel != "Link" and age > QR_EXPIRY_SECONDS:
				continue
		if txn.status not in ("Pending", "Success"):
			continue
		seen.add(txn.sales_invoice)
		row = _txn_result(txn)
		row.update(
			customer=inv.customer,
			customer_name=inv.customer_name,
			customer_mobile=txn.customer_mobile,
			device_name=txn.device_name,
			tid=txn.tid,
		)
		rows.append(row)
	return rows[::-1]


@frappe.whitelist()
@_retry_on_row_conflict
def cancel(order_id):
	"""Stop waiting on this order: clear the request off the card machine, then mark it Cancelled.
	A payment that completed before the void is kept (status re-read after the void)."""
	_require_desk_user()
	txn = frappe.get_doc("SSPL Paytm Transaction", order_id)
	if txn.status == "Pending":
		_refresh_from_paytm(txn)
	if txn.status == "Pending" and txn.channel == "Link" and txn.link_id:
		_expire_link(txn)
		_refresh_from_paytm(txn)
	elif txn.status == "Pending" and not _is_pg(txn):
		_void_on_machine(txn)
		_refresh_from_paytm(txn)
	if txn.status == "Pending":
		txn.db_set("status", "Cancelled")
	return _txn_result(txn)


def expire_bill_links(invoice_name):
	"""Expire the bill's unpaid Paytm pay links once the bill is submitted: unlike a QR, a link
	stays payable for days. One paid meanwhile is kept and logged, as a late payment is. Never
	raises, so the submit it follows is not undone."""
	for order_id in frappe.get_all(
		"SSPL Paytm Transaction",
		filters={"sales_invoice": invoice_name, "channel": "Link", "status": "Pending"},
		pluck="name",
	):
		try:
			txn = frappe.get_doc("SSPL Paytm Transaction", order_id)
			_refresh_from_paytm(txn)
			if txn.status == "Pending" and txn.link_id:
				_expire_link(txn)
				_refresh_from_paytm(txn)
			if txn.status == "Pending":
				txn.db_set("status", "Cancelled")
			elif txn.status == "Success":
				frappe.log_error(
					title="Paytm late payment on submitted bill",
					message=f"{txn.order_id} ({invoice_name}): Rs {txn.amount} paid through the pay link "
					"while the bill was submitted. Check the invoice is not paid twice.",
				)
		except Exception:
			frappe.log_error(title="Paytm bill link expire failed", message=frappe.get_traceback())


def _void_on_machine(txn):
	settings = _settings()
	body = {
		"paytmMid": settings.merchant_id,
		"paytmTid": txn.tid,
		"merchantTransactionId": txn.order_id,
		"transactionDateTime": txn.transaction_datetime,
	}
	try:
		res = _post(settings, EDC_VOID_PATH, body)
	except Exception:
		frappe.log_error(title="Paytm EDC void failed", message=frappe.get_traceback())
		return
	info = (res.get("body") or {}).get("resultInfo") or {}
	txn.db_set("result_message", f"Void: {info.get('resultMsg') or info.get('resultStatus') or 'no reply'}")


@frappe.whitelist(allow_guest=True, methods=["POST"])
@_retry_on_row_conflict
def payment_webhook():
	"""Paytm payment notification. The payload is only used to find the order: the status
	is always re-read from Paytm's status API before anything is marked paid."""
	raw = frappe.request.get_data(as_text=True) or ""
	try:
		data = json.loads(raw) if raw.strip().startswith("{") else dict(frappe.form_dict)
	except ValueError:
		data = dict(frappe.form_dict)
	body = data.get("body") if isinstance(data.get("body"), dict) else data

	order_id = str(
		body.get("merchantTransactionId")
		or body.get("ORDERID")
		or body.get("orderId")
		or body.get("linkOrderId")
		or ""
	).strip()
	link_id = str(body.get("linkId") or body.get("LINKID") or "").strip()
	if (not order_id or not frappe.db.exists("SSPL Paytm Transaction", order_id)) and link_id:
		# a link payment may be reported under Paytm's own order id; find it by the link
		order_id = frappe.db.get_value("SSPL Paytm Transaction", {"link_id": link_id}, "name") or ""
	if not order_id or not frappe.db.exists("SSPL Paytm Transaction", order_id):
		# a payment the system did not start (static QR, soundbox, dashboard link): kept for the
		# Paytm Unknown Payments page. Always 200, so Paytm does not keep retrying it.
		from ssplbilling.api.paytm_unknown_api import log_webhook, record_unknown_payment

		result = record_unknown_payment(raw, data, body)
		frappe.db.commit()
		log_webhook(raw, data, body, result)
		return {"status": result}

	settings = frappe.get_cached_doc("SSPL Paytm Settings")
	txn = frappe.get_doc("SSPL Paytm Transaction", order_id)
	head = data.get("head") or {}
	checksum = head.get("checksum") or head.get("signature") or body.get("CHECKSUMHASH")
	if checksum:
		from paytmchecksum import verifySignature

		# PG JSON payloads are signed over the raw "body" text exactly as Paytm sent it
		if not _is_pg(txn) and "head" in data:
			signed = _ecr_sign_fields(body)
		elif "head" in data and '"body":' in raw:
			signed = raw[raw.index('"body":') + 7 : raw.rindex("}")].strip()
		else:
			signed = {k: v for k, v in body.items() if k != "CHECKSUMHASH"}
		if not verifySignature(signed, _key_for(settings, txn), checksum):
			frappe.log_error(title="Paytm webhook checksum mismatch", message=raw[:5000])

	# Cancelled rows are re-checked too: the customer can still pay on the machine after
	# the cashier stopped waiting, and that payment must not be silently dropped.
	# A receipt the customer failed to pay can still be retried and paid on the same order.
	if txn.status in ("Pending", "Cancelled") or (_is_receipt(txn) and txn.status == "Failed"):
		was_cancelled = txn.status == "Cancelled"
		_refresh_from_paytm(txn)
		if was_cancelled and txn.status == "Success":
			frappe.log_error(
				title="Paytm late payment on cancelled order",
				message=f"{txn.order_id} ({txn.sales_invoice}): Rs {txn.amount} paid after the cashier "
				"stopped waiting. Check the invoice is not paid twice.",
			)
	frappe.db.commit()
	from ssplbilling.api.paytm_unknown_api import log_webhook

	log_webhook(raw, data, body, "matched", txn)
	return {"status": "ok"}


def _refresh_from_paytm(txn):
	if _is_pg(txn):
		return _refresh_qr(txn)
	settings = _settings()
	body = {
		"paytmMid": settings.merchant_id,
		"paytmTid": txn.tid,
		"transactionDateTime": txn.transaction_datetime,
		"merchantTransactionId": txn.order_id,
	}
	try:
		res = _post(settings, EDC_STATUS_PATH, body)
	except Exception:
		_log_status_failure(txn, "Paytm EDC status check failed")
		return

	rb = res.get("body") or {}
	info = rb.get("resultInfo") or {}
	status = (info.get("resultStatus") or "").upper()
	if status in ("SUCCESS", "S", "TXN_SUCCESS"):
		new_status = "Success"
	elif status in ("FAIL", "F", "FAILURE", "TXN_FAILURE"):
		new_status = "Failed"
	else:
		new_status = txn.status  # still waiting (Pending) or already Cancelled locally

	txn.pay_method = rb.get("payMethod") or rb.get("paymentMode") or txn.pay_method
	txn.paytm_txn_id = rb.get("acquirementId") or rb.get("txnId") or txn.paytm_txn_id
	txn.rrn = rb.get("retrievalReferenceNo") or rb.get("rrn") or rb.get("bankTxnId") or txn.rrn
	txn.auth_code = rb.get("authCode") or txn.auth_code
	if new_status == "Success" and rb.get("transactionAmount"):
		_check_amount(txn, flt(rb.get("transactionAmount")) / 100)
	_update_txn(txn, new_status, res, info.get("resultMsg"))


def _refresh_qr(txn):
	settings = _settings()
	try:
		res = _post_pg(settings, PG_STATUS_PATH, {"mid": settings.merchant_id, "orderId": txn.order_id})
	except Exception:
		_log_status_failure(txn, "Paytm QR status check failed")
		return

	rb = res.get("body") or {}
	info = rb.get("resultInfo") or {}
	status = (info.get("resultStatus") or "").upper()
	# Before the customer scans, Paytm can answer TXN_FAILURE ("Invalid Order Id") for an order
	# with no payment attempt yet; only a failure that carries a txnId is a real failed payment.
	message = info.get("resultMsg")
	# a payment link (not a payment request) can be tried again until it expires
	retryable = txn.channel == "Link" and bool(txn.sales_invoice or txn.link_id)
	if status == "TXN_SUCCESS":
		new_status = "Success"
	elif status == "TXN_FAILURE" and retryable:
		# one failed attempt does not end the link: keep waiting (or stopped), show why it failed
		new_status = txn.status
	elif status == "TXN_FAILURE" and info.get("resultCode") == PG_ORDER_CLOSED and _is_receipt(txn):
		# Paytm closed the unpaid order at QR expiry: nothing failed, the customer just did not pay
		new_status, message = "Cancelled", _("QR expired unpaid")
	elif status == "TXN_FAILURE" and rb.get("txnId"):
		new_status = "Failed"
	else:
		new_status = txn.status

	txn.pay_method = rb.get("paymentMode") or txn.pay_method
	txn.paytm_txn_id = rb.get("txnId") or txn.paytm_txn_id
	txn.rrn = rb.get("bankTxnId") or txn.rrn
	if new_status == "Success" and rb.get("txnAmount"):
		_check_amount(txn, flt(rb.get("txnAmount")))  # rupees
	_update_txn(txn, new_status, res, message)


def _log_status_failure(txn, title):
	# The page polls every few seconds; log only the first failure per order
	cache_key = f"paytm_status_failed:{txn.order_id}"
	if not frappe.cache.get_value(cache_key):
		frappe.cache.set_value(cache_key, 1, expires_in_sec=3600)
		frappe.log_error(title=title, message=frappe.get_traceback())


def _check_amount(txn, paid):
	if abs(paid - flt(txn.amount)) > 0.01:
		frappe.log_error(
			title="Paytm amount mismatch",
			message=f"{txn.order_id}: requested {txn.amount}, Paytm reports {paid}",
		)
		txn.amount = paid


def _update_txn(txn, status, response, message=None):
	was_open = txn.status in ("Pending", "Cancelled")
	txn.status = status
	txn.response = json.dumps(response, indent=1, default=str)
	if message:
		txn.result_message = message
	if status == "Success" and _is_receipt(txn) and not txn.payment_entry:
		_make_receipt(txn)
	txn.save(ignore_permissions=True)
	if was_open and status in ("Success", "Failed"):
		frappe.publish_realtime(
			"paytm_payment_update", _txn_result(txn), user=txn.owner, after_commit=True
		)


def _txn_result(txn):
	method = (txn.pay_method or "").upper()
	return {
		"order_id": txn.order_id,
		"channel": txn.channel or "EDC",
		"sales_invoice": txn.sales_invoice,
		"status": txn.status,
		"amount": flt(txn.amount),
		"mode": "card" if not _is_pg(txn) and method in CARD_PAY_METHODS else "upi",
		"pay_method": txn.pay_method,
		"reference_no": txn.rrn or txn.paytm_txn_id or txn.auth_code or txn.order_id,
		"message": txn.result_message,
		"customer": txn.customer,
		"short_url": txn.short_url,
		"payment_entry": txn.payment_entry,
		"expires_in": _qr_expires_in(txn.channel, txn.status, txn.creation),
	}
