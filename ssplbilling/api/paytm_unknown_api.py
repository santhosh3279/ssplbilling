"""Paytm payments the system did not start (static QR, soundbox, links made in the Paytm dashboard).

payment_webhook() hands any notification whose order is not an SSPL Paytm Transaction to
record_unknown_payment(), which keeps it as an SSPL Paytm Unknown Payment. The Paytm Unknown
Payments page lists them; staff either delete one or turn it into a Receipt Payment Entry by
picking the From and To ledgers.

The webhook is a guest endpoint, so a record is only marked verified when Paytm's order status
API confirms it (PG orders) or its checksum is valid. Receipting an unverified one needs an
explicit override.
"""

import json

import frappe
from frappe import _
from frappe.utils import flt, getdate, now_datetime

from ssplbilling.api.paytm_api import (
	PG_STATUS_PATH,
	_ecr_sign_fields,
	_post_pg,
	_require_desk_user,
	_valid_phone,
)

DOCTYPE = "SSPL Paytm Unknown Payment"
LOG_DOCTYPE = "SSPL Paytm Webhook Log"
SUCCESS_STATUSES = ("TXN_SUCCESS", "SUCCESS", "S")
LIST_FIELDS = [
	"name",
	"received_at",
	"amount",
	"status",
	"verified",
	"verification",
	"paytm_order_id",
	"paytm_txn_id",
	"rrn",
	"pay_method",
	"txn_date",
	"tid",
	"payment_entry",
	"party_type",
	"party",
	"paid_to",
	"reference_no",
]

# Payload keys (lower case, no underscores; PG form posts and JSON bodies spell them differently)
# in display order. Keys not listed are shown under their own name, so a field Paytm starts
# sending (e.g. a payer name) appears without a code change.
PAYTM_LABELS = {
	"custid": "Paytm customer id",
	"status": "Paytm status",
	"respcode": "Response code",
	"respmsg": "Response message",
	"txnamount": "Txn amount",
	"refundamt": "Refund amount",
	"currency": "Currency",
	"txntype": "Txn type",
	"paymentmode": "Payment mode",
	"bankname": "Bank name",
	"gatewayname": "Gateway",
	"txndatetime": "Txn time",
	"txndate": "Txn date",
	"capturetime": "Capture time",
	"orderid": "Order id",
	"txnid": "Txn id",
	"banktxnid": "Bank ref (RRN)",
	"preauthid": "Pre-auth id",
	"posid": "POS ID sent by Paytm",
	"udf1": "UDF 1",
	"mercunqref": "Merchant ref",
	"merchuniqref": "Merchant ref",
	"mid": "Merchant id (MID)",
}
# cmd is Frappe's own form key; comments is returned apart as the payer's note
PAYTM_HIDDEN = {"cmd", "checksumhash", "checksum", "signature", "head", "comments"}


def _payload_details(payload):
	"""(payer's UPI note, [{label, value}] of every filled field) of a stored notification."""
	try:
		data = json.loads(payload or "")
	except ValueError:
		return "", []
	if not isinstance(data, dict):
		return "", []
	body = data.get("body") if isinstance(data.get("body"), dict) else data
	order = list(PAYTM_LABELS)
	found = []
	for key, value in body.items():
		norm = key.lower().replace("_", "")
		if norm in PAYTM_HIDDEN or value in (None, "", {}, []):
			continue
		if isinstance(value, dict | list):
			value = json.dumps(value, default=str)
		rank = order.index(norm) if norm in PAYTM_LABELS else len(order)
		found.append((rank, PAYTM_LABELS.get(norm, key), str(value)))
	found.sort(key=lambda f: f[0])
	note = str(body.get("comments") or "").strip()
	return note if note != "-" else "", [{"label": label, "value": value} for _r, label, value in found]


def _attach_details(rows):
	"""Swap each row's raw payload for the payer note and the readable Paytm fields."""
	for r in rows:
		r.payer_note, r.paytm_fields = _payload_details(r.pop("payload", None))


def _party_names(pairs):
	"""{(party_type, party): display name} for the given pairs."""
	names = {}
	for party_type, field in (
		("Customer", "customer_name"),
		("Supplier", "supplier_name"),
		("Employee", "employee_name"),
	):
		ids = {party for pt, party in pairs if pt == party_type and party}
		if ids:
			for d in frappe.get_all(party_type, filters={"name": ("in", list(ids))}, fields=["name", field]):
				names[(party_type, d.name)] = d.get(field)
	return names


def _first(body, *keys):
	for k in keys:
		v = body.get(k)
		if v not in (None, ""):
			return str(v).strip()
	return ""


def _parse(body):
	"""Pull what the page needs out of either payload shape: PG form fields (ORDERID, TXNAMOUNT in
	rupees) or ECR JSON (merchantTransactionId, transactionAmount in paise)."""
	info = body.get("resultInfo") if isinstance(body.get("resultInfo"), dict) else {}
	if body.get("TXNAMOUNT") or body.get("txnAmount"):
		amount = flt(_first(body, "TXNAMOUNT", "txnAmount"))
	elif body.get("transactionAmount"):
		amount = flt(body.get("transactionAmount")) / 100
	else:
		amount = flt(_first(body, "amount", "AMOUNT"))
	return {
		"paytm_order_id": _first(body, "ORDERID", "orderId", "merchantTransactionId", "linkOrderId"),
		"paytm_txn_id": _first(body, "TXNID", "txnId", "acquirementId"),
		"rrn": _first(body, "BANKTXNID", "bankTxnId", "retrievalReferenceNo", "rrn"),
		"pay_method": _first(body, "PAYMENTMODE", "paymentMode", "payMethod"),
		"txn_date": _first(body, "TXNDATE", "txnDate", "transactionDateTime"),
		"tid": _first(body, "paytmTid", "TID", "tid"),
		"mid": _first(body, "MID", "mid", "paytmMid"),
		"amount": amount,
		"status": (_first(body, "STATUS", "status") or info.get("resultStatus") or "").upper(),
	}


def _checksum_ok(settings, data, body, raw):
	"""True / False when the payload carries a checksum, None when it carries none. Unknown orders
	can be PG or ECR, so every shape is tried with both keys."""
	from paytmchecksum import verifySignature

	head = data.get("head") or {}
	checksum = head.get("checksum") or head.get("signature") or body.get("CHECKSUMHASH")
	if not checksum:
		return None
	if "head" in data:
		shapes = [_ecr_sign_fields(body)]
		if '"body":' in raw:
			shapes.append(raw[raw.index('"body":') + 7 : raw.rindex("}")].strip())
	else:
		shapes = [{k: v for k, v in body.items() if k != "CHECKSUMHASH"}]
	keys = [
		k
		for k in (
			settings.get_password("merchant_key", raise_exception=False),
			settings.get_password("edc_merchant_key", raise_exception=False),
		)
		if k
	]
	for key in keys:
		for signed in shapes:
			try:
				if verifySignature(signed, key, checksum):
					return True
			except Exception:
				continue
	return False


def _pg_status(settings, order_id):
	"""Paytm's own word on a PG order: the status body, or None when the call fails."""
	try:
		res = _post_pg(settings, PG_STATUS_PATH, {"mid": settings.merchant_id, "orderId": order_id})
	except Exception:
		return None
	return res.get("body") or {}


def _apply_pg_status(fields, rb):
	"""Overwrite the payload's claims with the status API's answer. Returns the Paytm status."""
	info = rb.get("resultInfo") or {}
	status = (info.get("resultStatus") or "").upper()
	if status == "TXN_SUCCESS":
		fields["amount"] = flt(rb.get("txnAmount")) or fields["amount"]
		fields["paytm_txn_id"] = rb.get("txnId") or fields["paytm_txn_id"]
		fields["rrn"] = rb.get("bankTxnId") or fields["rrn"]
		fields["pay_method"] = rb.get("paymentMode") or fields["pay_method"]
		fields["txn_date"] = rb.get("txnDate") or fields["txn_date"]
	return status


def _known_elsewhere(fields):
	"""A payment the system did start but whose payload the webhook could not match to its order."""
	for field in ("paytm_txn_id", "rrn"):
		value = fields.get(field)
		if value and frappe.db.exists("SSPL Paytm Transaction", {field: value}):
			return True
	return False


def _existing(fields):
	for field in ("paytm_txn_id", "rrn"):
		value = fields.get(field)
		if value:
			name = frappe.db.get_value(DOCTYPE, {field: value}, "name")
			if name:
				return name
	return None


def record_unknown_payment(raw, data, body):
	"""Called by payment_webhook() for an order it does not know. Never raises: Paytm retries any
	non-200 reply. Forged, failed or duplicate notifications are dropped; anything unreadable is
	logged so the payload shape can be traced."""
	try:
		return _record(raw, data, body)
	except Exception:
		frappe.db.rollback()
		frappe.log_error(
			title="Paytm unknown payment not recorded", message=f"{frappe.get_traceback()}\n\n{raw[:5000]}"
		)
		return "error"


def _record(raw, data, body):
	settings = frappe.get_cached_doc("SSPL Paytm Settings")
	fields = _parse(body)
	if fields["mid"] and settings.merchant_id and fields["mid"] != settings.merchant_id:
		frappe.log_error(title="Paytm webhook MID mismatch", message=raw[:5000])
		return "rejected"

	checksum = _checksum_ok(settings, data, body, raw)
	if checksum is False:
		frappe.log_error(title="Paytm webhook checksum mismatch", message=raw[:5000])
		return "rejected"

	verified, verification = 0, "Checksum valid" if checksum else "Not verified"
	if checksum:
		verified = 1
	# Paytm EDC sales carry a TID and live on the ECR API; everything else is a PG order
	if fields["paytm_order_id"] and not fields["tid"] and settings.merchant_id:
		rb = _pg_status(settings, fields["paytm_order_id"])
		if rb is None:
			verification = f"{verification}; status check failed"
		else:
			status = _apply_pg_status(fields, rb)
			if status == "TXN_SUCCESS":
				verified, verification = 1, "Confirmed by Paytm status API"
			elif status:
				fields["status"] = status
				verified, verification = 0, f"Paytm status: {status}"

	if fields["status"] and fields["status"] not in SUCCESS_STATUSES:
		return "not paid"
	if not fields["amount"] or not (fields["paytm_txn_id"] or fields["rrn"]):
		frappe.log_error(title="Paytm webhook unknown order", message=raw[:5000])
		return "unreadable"
	if _known_elsewhere(fields):
		return "known"
	if _existing(fields):
		return "duplicate"

	doc = frappe.get_doc(
		{
			"doctype": DOCTYPE,
			"received_at": now_datetime(),
			"amount": fields["amount"],
			"status": "Open",
			"verified": verified,
			"verification": verification,
			"paytm_order_id": fields["paytm_order_id"],
			"paytm_txn_id": fields["paytm_txn_id"],
			"rrn": fields["rrn"],
			"pay_method": fields["pay_method"],
			"txn_date": fields["txn_date"],
			"tid": fields["tid"],
			# form posts are stored as JSON too, so the page can show them field by field
			"payload": (raw if raw.strip().startswith("{") else json.dumps(data, indent=1, default=str))[:60000],
		}
	)
	doc.insert(ignore_permissions=True)
	frappe.publish_realtime("paytm_unknown_payment", {"name": doc.name}, after_commit=True)
	return "recorded"


def log_webhook(raw, data, body, result, txn=None):
	"""Keep every notification payment_webhook() receives, with what it did with it, for the
	Webhook Log view. Never raises and commits on its own: a log failure must not cost a payment."""
	try:
		fields = _parse(body)
		ref_doctype, ref_name = None, None
		if txn:
			ref_doctype, ref_name = "SSPL Paytm Transaction", txn.name
			fields["amount"] = flt(txn.amount) or fields["amount"]
			fields["status"] = txn.status
		elif result in ("recorded", "duplicate"):
			ref_doctype, ref_name = DOCTYPE, _existing(fields)
		elif result == "known":
			for field in ("paytm_txn_id", "rrn"):
				if fields.get(field):
					ref_name = frappe.db.get_value("SSPL Paytm Transaction", {field: fields[field]}, "name")
					if ref_name:
						ref_doctype = "SSPL Paytm Transaction"
						break
		doc = frappe.get_doc(
			{
				"doctype": LOG_DOCTYPE,
				"received_at": now_datetime(),
				"result": result,
				"amount": fields["amount"],
				"paytm_status": fields["status"],
				"order_id": fields["paytm_order_id"],
				"paytm_txn_id": fields["paytm_txn_id"],
				"rrn": fields["rrn"],
				"pay_method": fields["pay_method"],
				"tid": fields["tid"],
				"ref_doctype": ref_doctype if ref_name else None,
				"ref_name": ref_name,
				"payload": (raw if raw.strip().startswith("{") else json.dumps(data, indent=1, default=str))[:60000],
			}
		)
		doc.insert(ignore_permissions=True)
		frappe.db.commit()
		frappe.publish_realtime("paytm_webhook_log", {"name": doc.name})
	except Exception:
		frappe.db.rollback()
		frappe.log_error(title="Paytm webhook log not saved", message=frappe.get_traceback())


@frappe.whitelist()
def get_webhook_logs(limit=500, date=None):
	"""Every webhook hit, newest first, for the Webhook Log view, each marked with whether its
	money is already booked (see _mark_linked). date (YYYY-MM-DD) limits it to hits received that day."""
	_require_desk_user()
	rows = frappe.get_all(
		LOG_DOCTYPE,
		filters=_day_filter(date),
		fields=[
			"name",
			"received_at",
			"result",
			"amount",
			"paytm_status",
			"order_id",
			"paytm_txn_id",
			"rrn",
			"pay_method",
			"tid",
			"ref_doctype",
			"ref_name",
			"payload",
		],
		order_by="creation desc",
		limit_page_length=frappe.utils.cint(limit) or 500,
	)
	_attach_details(rows)
	_mark_linked(rows)
	_mark_party(rows)
	return rows


def _day_filter(date):
	"""received_at filter for one day (YYYY-MM-DD), or none."""
	if not date:
		return {}
	day = getdate(date)
	return {"received_at": ("between", [f"{day} 00:00:00", f"{day} 23:59:59.999999"])}


def _device_pos():
	"""{tid: POS ID}, {device_name: POS ID} and {POS ID: device_name} (the shop's name for the
	machine, set in SSPL Paytm Settings) of every SSPL Paytm Device (a handful of machines)."""
	devices = frappe.get_all(
		"SSPL Paytm Device", filters={"pos_id": ("is", "set")}, fields=["tid", "device_name", "pos_id"]
	)
	return (
		{d.tid: d.pos_id for d in devices if d.tid},
		{d.device_name: d.pos_id for d in devices if d.device_name},
		{d.pos_id: d.device_name for d in devices if d.device_name},
	)


def _pos_for(devices, tid, order_id):
	"""POS ID of a payment: its machine's by TID, else the POS ID its Paytm order id ends with
	(static QR / soundbox orders are <yyyymmddhhmmss><seq><POS ID>)."""
	if tid and devices.get(tid):
		return devices[tid]
	order_id = order_id or ""
	return next((p for p in set(devices.values()) if order_id.endswith(p)), None)


def _mark_linked(rows):
	"""Set linked (1 booked, 0 still to book, None no payment to book, e.g. failed or its unknown
	payment deleted) and linked_to / linked_doctype on each row. A system order is booked once its Sales Invoice is submitted or its receipt Payment
	Entry exists; an unknown payment once it is receipted."""
	txn_names = {r.ref_name for r in rows if r.ref_doctype == "SSPL Paytm Transaction" and r.ref_name}
	unknown_names = {r.ref_name for r in rows if r.ref_doctype == DOCTYPE and r.ref_name}
	txns = {
		t.name: t
		for t in frappe.get_all(
			"SSPL Paytm Transaction",
			filters={"name": ("in", list(txn_names))},
			fields=["name", "status", "sales_invoice", "payment_entry", "device_name"],
		)
	} if txn_names else {}
	devices, name_pos, pos_name = _device_pos()
	invoices = {t.sales_invoice for t in txns.values() if t.sales_invoice}
	invoice_status = dict(
		frappe.get_all(
			"Sales Invoice", filters={"name": ("in", list(invoices))}, fields=["name", "docstatus"], as_list=True
		)
	) if invoices else {}
	unknowns = {
		u.name: u
		for u in frappe.get_all(
			DOCTYPE, filters={"name": ("in", list(unknown_names))}, fields=["name", "status", "payment_entry"]
		)
	} if unknown_names else {}

	for r in rows:
		r.linked, r.linked_doctype, r.linked_to = None, None, None
		t = txns.get(r.ref_name) if r.ref_doctype == "SSPL Paytm Transaction" else None
		# POS ID the hit came from: the system order's posId (EDC orders keep the machine's name),
		# else the machine's by TID / order id
		r.pos_id = (t and (name_pos.get(t.device_name) or t.device_name)) or _pos_for(
			devices, r.tid, r.order_id
		)
		r.pos_name = pos_name.get(r.pos_id)
		r.txn_status = t.status if t else None
		if r.result not in ("matched", "recorded", "duplicate", "known"):
			continue
		u = unknowns.get(r.ref_name) if r.ref_doctype == DOCTYPE else None
		if t:
			if t.status != "Success":
				continue
			if t.payment_entry:
				r.linked, r.linked_doctype, r.linked_to = 1, "Payment Entry", t.payment_entry
			elif t.sales_invoice:
				r.linked = 1 if invoice_status.get(t.sales_invoice) == 1 else 0
				r.linked_doctype, r.linked_to = "Sales Invoice", t.sales_invoice
			else:
				r.linked = 0
		elif u:
			r.linked = 1 if u.status == "Receipted" else 0
			if u.payment_entry:
				r.linked_doctype, r.linked_to = "Payment Entry", u.payment_entry


def _mark_party(rows):
	"""Set party_type, party, party_name and party_mobile: who the money is from as this system knows
	it (Paytm never names the payer). A system order gives its receipt's customer or its bill's; an
	unknown payment gives the From ledger once it is receipted."""
	txn_names = {r.ref_name for r in rows if r.ref_doctype == "SSPL Paytm Transaction" and r.ref_name}
	unknown_names = {r.ref_name for r in rows if r.ref_doctype == DOCTYPE and r.ref_name}
	txns = {
		t.name: t
		for t in frappe.get_all(
			"SSPL Paytm Transaction",
			filters={"name": ("in", list(txn_names))},
			fields=["name", "customer", "customer_mobile", "sales_invoice"],
		)
	} if txn_names else {}
	bills = {t.sales_invoice for t in txns.values() if t.sales_invoice}
	invoices = {
		i.name: i
		for i in frappe.get_all(
			"Sales Invoice",
			filters={"name": ("in", list(bills))},
			fields=["name", "customer", "customer_name", "contact_mobile"],
		)
	} if bills else {}
	unknowns = {
		u.name: u
		for u in frappe.get_all(
			DOCTYPE, filters={"name": ("in", list(unknown_names))}, fields=["name", "party_type", "party"]
		)
	} if unknown_names else {}

	for r in rows:
		r.party_type = r.party = r.party_name = r.party_mobile = None
		if r.ref_doctype == "SSPL Paytm Transaction" and r.ref_name in txns:
			t = txns[r.ref_name]
			bill = invoices.get(t.sales_invoice) or frappe._dict()
			r.party = t.customer or bill.customer
			r.party_type = "Customer" if r.party else None
			r.party_name = bill.customer_name if r.party == bill.customer else None
			r.party_mobile = _valid_phone(t.customer_mobile) or _valid_phone(bill.contact_mobile) or None
		elif r.ref_doctype == DOCTYPE and r.ref_name in unknowns:
			r.party_type, r.party = unknowns[r.ref_name].party_type, unknowns[r.ref_name].party
	names = _party_names({(r.party_type, r.party) for r in rows})
	for r in rows:
		r.party_name = r.party_name or names.get((r.party_type, r.party)) or r.party


@frappe.whitelist()
def get_webhook_log(name):
	_require_desk_user()
	return frappe.get_doc(LOG_DOCTYPE, name).as_dict()


@frappe.whitelist()
def get_unknown_payments(status=None, limit=200, date=None):
	"""Rows for the left panel, newest first, plus the default To ledger (Paytm UPI account).
	date (YYYY-MM-DD) limits it to payments received that day; each row gets its machine's pos_id
	(by TID, else order id) and pos_name."""
	_require_desk_user()
	filters = _day_filter(date)
	if status:
		filters["status"] = status
	rows = frappe.get_all(
		DOCTYPE,
		filters=filters,
		fields=[*LIST_FIELDS, "payload"],
		order_by="creation desc",
		limit_page_length=frappe.utils.cint(limit) or 200,
	)
	_attach_details(rows)
	names = _party_names({(r.party_type, r.party) for r in rows})
	devices, _, pos_name = _device_pos()
	for r in rows:
		r.party_name = names.get((r.party_type, r.party)) or r.party
		r.pos_id = _pos_for(devices, r.tid, r.paytm_order_id)
		r.pos_name = pos_name.get(r.pos_id)
	return {
		"rows": rows,
		"pos_names": pos_name,
		"upi_account": frappe.db.get_single_value("SSPL Paytm Settings", "upi_account"),
		# default To ledger: the machine's counter UPI ledger, else the No POS ID dump account
		"pos_accounts": {
			d.pos_id: d.upi_account
			for d in frappe.get_all(
				"SSPL Paytm Device",
				filters={"pos_id": ("is", "set"), "upi_account": ("is", "set")},
				fields=["pos_id", "upi_account"],
			)
		},
		"no_pos_account": frappe.db.get_single_value("SSPL Paytm Settings", "no_pos_account"),
	}


@frappe.whitelist()
def get_unknown_payment(name):
	_require_desk_user()
	return frappe.get_doc(DOCTYPE, name).as_dict()


@frappe.whitelist(methods=["POST"])
def recheck_unknown_payment(name):
	"""Ask Paytm's status API again, e.g. after a status call failed when the webhook arrived."""
	_require_desk_user()
	doc = frappe.get_doc(DOCTYPE, name)
	if doc.status != "Open":
		frappe.throw(_("Only an open payment can be re-checked"))
	if not doc.paytm_order_id or doc.tid:
		frappe.throw(_("Paytm has no status lookup for this payment (card machine sale or no order id)"))
	settings = frappe.get_cached_doc("SSPL Paytm Settings")
	rb = _pg_status(settings, doc.paytm_order_id)
	if rb is None:
		frappe.throw(_("Paytm status check failed; see Error Log"))
	fields = {k: doc.get(k) for k in ("amount", "paytm_txn_id", "rrn", "pay_method", "txn_date")}
	status = _apply_pg_status(fields, rb)
	if status == "TXN_SUCCESS":
		doc.update(fields)
		doc.verified, doc.verification = 1, "Confirmed by Paytm status API"
	else:
		doc.verified, doc.verification = 0, f"Paytm status: {status or 'no reply'}"
	doc.save(ignore_permissions=True)
	return doc.as_dict()


@frappe.whitelist(methods=["POST"])
def delete_unknown_payment(name):
	_require_desk_user()
	status = frappe.db.get_value(DOCTYPE, name, "status", for_update=True)
	if status != "Open":
		frappe.throw(_("A receipted payment cannot be deleted; cancel its Payment Entry instead"))
	frappe.delete_doc(DOCTYPE, name, ignore_permissions=True)
	return {"deleted": name}


def _receipt_links(allocations, party_type, party, company, amount):
	"""Split the OutstandingBillsModal picks into (Payment Entry references, Payment / Journal Entry
	picks to reconcile once the receipt exists). Bills are read again here and must be submitted,
	belong to the party and still have that much open: staff are at the page, so a bill that moved
	stops the receipt instead of being dropped silently. A receipt settles debit items only: a
	customer's bills, or a supplier's debit notes (negative outstanding)."""
	rows = frappe.parse_json(allocations) if allocations else []
	if not isinstance(rows, list):
		frappe.throw(_("Invalid allocations"))
	bill_type = {"Customer": "Sales Invoice", "Supplier": "Purchase Invoice"}.get(party_type)
	refs, others, total = {}, [], 0
	for a in rows:
		doctype, name = a.get("reference_doctype"), a.get("reference_name")
		allocated = abs(flt(a.get("allocated_amount"), 2))
		if not allocated:
			continue
		total += allocated
		if doctype in ("Payment Entry", "Journal Entry") and party_type != "Account":
			others.append(
				{"reference_doctype": doctype, "reference_name": name, "allocated_amount": allocated}
			)
			continue
		if not bill_type or doctype != bill_type or name in refs:
			frappe.throw(_("Cannot link {0} {1}").format(doctype, name))
		bill = frappe.db.get_value(
			doctype,
			{"name": name, "docstatus": 1, party_type.lower(): party, "company": company},
			["grand_total", "outstanding_amount"],
			as_dict=True,
		)
		if not bill:
			frappe.throw(_("{0} is not a submitted bill of {1} in {2}").format(name, party, company))
		sign = 1 if doctype == "Sales Invoice" else -1
		still_open = max(0, sign * flt(bill.outstanding_amount, 2))
		if allocated > still_open + 0.005:
			frappe.throw(
				_("{0} has only ₹{1} open, not ₹{2}. Open the bills again.").format(name, still_open, allocated)
			)
		refs[name] = {
			"reference_doctype": doctype,
			"reference_name": name,
			"total_amount": bill.grand_total,
			"outstanding_amount": bill.outstanding_amount,
			"allocated_amount": sign * allocated,
		}
	if flt(total, 2) > flt(amount, 2) + 0.005:
		frappe.throw(_("Linked ₹{0} is more than the payment ₹{1}").format(flt(total, 2), flt(amount, 2)))
	return list(refs.values()), others


def _link_entries(party_type, party, pe_name, others):
	"""Reconcile the saved receipt with the picked Payment / Journal Entries, as the Payment page
	does. The receipt stands whatever happens; returns [{name, reason}] of the links not made."""
	from ssplbilling.api.reconcile_api import reconcile_new_payment

	if not others:
		return []
	try:
		skipped = reconcile_new_payment(party_type, party, pe_name, others)["skipped"]
		frappe.db.commit()
		return skipped
	except Exception as e:
		frappe.db.rollback()
		frappe.log_error(title="Paytm receipt: reconciliation failed", message=frappe.get_traceback())
		return [{"name": o["reference_name"], "reason": str(e)} for o in others]


@frappe.whitelist(methods=["POST"])
def create_receipt(
	name,
	party_type,
	party,
	paid_to,
	reference_no=None,
	remarks=None,
	allow_unverified=0,
	company=None,
	cost_center=None,
	allocations=None,
):
	"""Submit the Payment Entry for an unknown payment, once: the row lock stops a double click from
	booking it twice. From an Account it is an Internal Transfer (both must be Bank / Cash, as on the
	Payment / Receipt page); from a Customer / Supplier / Employee it is a Receive. Company and cost
	center are the operator's defaults, as on the Payment / Receipt page; the entry is posted on the
	day Paytm took the money. allocations are the OutstandingBillsModal picks (see _receipt_links);
	links to other entries that could not be made come back in skipped_links."""
	from ssplbilling.api.paymentv2_api import _build_and_submit_payment_entry

	_require_desk_user()
	row = frappe.db.get_value(
		DOCTYPE, name, ["status", "payment_entry", "verified"], as_dict=True, for_update=True
	)
	if not row:
		frappe.throw(_("Payment {0} not found").format(name))
	if row.status != "Open" or row.payment_entry:
		frappe.throw(_("A receipt was already created: {0}").format(row.payment_entry))
	if not row.verified and not frappe.utils.cint(allow_unverified):
		frappe.throw(_("This payment is not verified by Paytm. Confirm it in the Paytm dashboard first."))
	if not party or not paid_to:
		frappe.throw(_("Select both From and To ledgers"))
	if party_type == "Account" and party == paid_to:
		frappe.throw(_("From and To ledgers must differ"))

	company = company or frappe.defaults.get_user_default("company") or frappe.defaults.get_global_default(
		"company"
	)
	if cost_center and frappe.db.get_value("Cost Center", cost_center, "company") != company:
		frappe.throw(_("Cost center {0} does not belong to {1}").format(cost_center, company))

	doc = frappe.get_doc(DOCTYPE, name)
	reference_no = (reference_no or "").strip() or doc.rrn or doc.paytm_txn_id or doc.name
	posting_date = _txn_posting_date(doc)
	is_transfer = party_type == "Account"
	references, others = _receipt_links(allocations, party_type, party, company, doc.amount)
	pe_name = _build_and_submit_payment_entry(
		{
			"payment_type": "Internal Transfer" if is_transfer else "Receive",
			"party_type": None if is_transfer else party_type,
			"party": party,
			"amount": doc.amount,
			"mop_account": paid_to,
			# same fallback as the cashier desk when no Mode of Payment maps to the account
			"mode_of_payment": frappe.db.get_value(
				"Mode of Payment Account", {"default_account": paid_to}, "parent"
			)
			or "Cash",
			"reference_no": reference_no,
			"posting_date": posting_date,
			"reference_date": posting_date,
			"company": company,
			"cost_center": cost_center or None,
			"references": references,
			"remarks": (
				f"Paytm {doc.pay_method or 'payment'} {doc.paytm_txn_id or doc.rrn} ({doc.name})"
				+ (f": {remarks.strip()}" if remarks and remarks.strip() else "")
			),
			# keeps these remarks instead of ERPNext's generated "Amount INR ... received from ..."
			"Custom Remarks": 1,
		}
	)
	doc.update(
		{
			"status": "Receipted",
			"payment_entry": pe_name,
			"party_type": party_type,
			"party": party,
			"paid_to": paid_to,
			"reference_no": reference_no,
		}
	)
	doc.save(ignore_permissions=True)
	frappe.db.commit()
	skipped = _link_entries(party_type, party, pe_name, others)

	try:
		from ssplbilling.api.automatic_entries_api import mirror_standalone_payment_entry

		mirror_standalone_payment_entry(frappe.get_doc("Payment Entry", pe_name))
		frappe.db.commit()
	except Exception:
		frappe.db.rollback()
		frappe.log_error(frappe.get_traceback(), "Automatic Entries: payment mirror failed")

	return {**{k: doc.get(k) for k in LIST_FIELDS}, "skipped_links": skipped}


def _txn_posting_date(doc):
	"""The day Paytm took the money: its txn date ("2026-10-23 16:25:27", sometimes with ".0"),
	else the day the payment reached us. Never later than today, which ERPNext would refuse."""
	for value in (doc.txn_date, doc.received_at):
		try:
			if value:
				return min(frappe.utils.getdate(str(value).replace("T", " ")[:10]), frappe.utils.getdate())
		except Exception:
			continue
	return frappe.utils.getdate()


# ---------------------------------------------------------------------------
# Daily UPI sweep: one Journal Entry a day moving each counter's UPI money into the Paytm
# clearing account, as staff did by hand (Dr PAYTM NCK UPI, Cr NCK / SS1 / CTR UPI). Each counter
# ledger is credited by its balance on that day, so after the sweep it reads zero; the Paytm total
# of the day's UPI hits is shown next to it as a check. Card payments are left out.
# ---------------------------------------------------------------------------

NO_POS = "__none__"
SWEEP_REF = "PAYTM-SWEEP-{0}"


def _is_card(pay_method):
	pm = (pay_method or "").upper()
	return "CARD" in pm or pm in ("CC", "DC", "EMI")


def _sweep_ledgers():
	"""Clearing account and [{account, label, pos_ids}] the sweep credits: every enabled machine
	with a UPI ledger, plus the No POS ID dump account. Machines sharing a ledger are one line."""
	settings = frappe.get_cached_doc("SSPL Paytm Settings")
	lines = {}
	for d in settings.get("devices") or []:
		if not d.enabled or not d.get("upi_account"):
			continue
		line = lines.setdefault(d.upi_account, {"account": d.upi_account, "labels": [], "pos_ids": []})
		line["labels"].append(d.device_name or d.pos_id or d.tid)
		if d.pos_id:
			line["pos_ids"].append(d.pos_id)
	if settings.get("no_pos_account"):
		line = lines.setdefault(
			settings.no_pos_account, {"account": settings.no_pos_account, "labels": [], "pos_ids": []}
		)
		line["labels"].append("No POS ID")
		line["pos_ids"].append(NO_POS)
	for line in lines.values():
		line["label"] = " + ".join(line.pop("labels"))
	return settings.get("sweep_account"), list(lines.values())


def _balance_on(account, date):
	"""Closing balance (debit - credit) of a ledger at the end of date."""
	return flt(
		frappe.db.sql(
			"""select sum(debit) - sum(credit) from `tabGL Entry`
			where account = %s and posting_date <= %s and is_cancelled = 0""",
			(account, date),
		)[0][0],
		2,
	)


def _paytm_upi_totals(date):
	"""{POS ID or NO_POS: amount} of the day's successful UPI payments, as the page totals them:
	only hits with money to book (linked is not None), each linked record once, card left out."""
	rows = frappe.get_all(
		LOG_DOCTYPE,
		filters=_day_filter(date),
		fields=["name", "result", "amount", "order_id", "pay_method", "tid", "ref_doctype", "ref_name"],
	)
	_mark_linked(rows)
	totals, seen = {}, set()
	for r in rows:
		if r.linked is None or _is_card(r.pay_method):
			continue
		key = f"{r.ref_doctype}:{r.ref_name}" if r.ref_name else r.name
		if key in seen:
			continue
		seen.add(key)
		pos = r.pos_id or NO_POS
		totals[pos] = flt(totals.get(pos)) + flt(r.amount)
	return totals


def _sweeps_on(date):
	return frappe.get_all(
		"Journal Entry",
		filters={"cheque_no": SWEEP_REF.format(getdate(date)), "docstatus": ("<", 2)},
		fields=["name", "docstatus", "total_debit", "creation"],
		order_by="creation",
	)


@frappe.whitelist()
def get_sweep_preview(date):
	"""What the sweep for date would post: each counter ledger's balance on that day (the amount
	credited) beside the Paytm UPI total of its machines, plus sweeps already posted for the day."""
	_require_desk_user()
	date = getdate(date)
	clearing, ledgers = _sweep_ledgers()
	totals = _paytm_upi_totals(date)
	lines = []
	for line in ledgers:
		lines.append(
			{
				**line,
				"balance": _balance_on(line["account"], date),
				"paytm": flt(sum(flt(totals.get(p)) for p in line["pos_ids"]), 2),
			}
		)
	# Paytm money from machines with no UPI ledger set, so staff see what the sweep cannot cover
	mapped = {p for line in ledgers for p in line["pos_ids"]}
	unmapped = {p: flt(v, 2) for p, v in totals.items() if p not in mapped and v}
	return {
		"date": str(date),
		"clearing_account": clearing,
		"company": frappe.db.get_value("Account", clearing, "company") if clearing else None,
		"lines": lines,
		"unmapped": unmapped,
		"sweeps": _sweeps_on(date),
	}


@frappe.whitelist(methods=["POST"])
def create_sweep_je(date, accounts, expected_total=None, cost_center=None):
	"""Post the sweep for date: Dr clearing account, Cr each chosen counter ledger by its balance on
	that day (a negative balance is debited back). Amounts are read again here, never taken from the
	page; expected_total (what the page showed) refuses the post when they moved meanwhile."""
	_require_desk_user()
	date = getdate(date)
	if date > getdate():
		frappe.throw(_("Cannot sweep a future day"))
	accounts = frappe.parse_json(accounts) if isinstance(accounts, str) else accounts
	clearing, ledgers = _sweep_ledgers()
	if not clearing:
		frappe.throw(_("Set the Paytm Clearing Account in SSPL Paytm Settings"))
	allowed = {line["account"]: line for line in ledgers}
	chosen = [a for a in dict.fromkeys(accounts or []) if a in allowed]
	if not chosen:
		frappe.throw(_("Pick at least one UPI ledger to sweep"))

	# serialise double clicks / two operators on the same clearing account
	frappe.db.sql("select name from `tabAccount` where name = %s for update", clearing)
	company = frappe.db.get_value("Account", clearing, "company")
	lines = []
	for account in chosen:
		acc = frappe.db.get_value("Account", account, ["company", "is_group", "disabled"], as_dict=True)
		if not acc or acc.is_group or acc.disabled:
			frappe.throw(_("{0} is not a ledger that can be posted to").format(account))
		if acc.company != company:
			frappe.throw(
				_("{0} belongs to {1}, the clearing account to {2}").format(account, acc.company, company)
			)
		if account == clearing:
			frappe.throw(_("{0} is the clearing account itself").format(account))
		amount = _balance_on(account, date)
		if amount:
			lines.append((allowed[account], amount))
	if not lines:
		frappe.throw(_("Nothing to sweep: the chosen ledgers are already at zero on {0}").format(date))
	total = flt(sum(a for _l, a in lines), 2)
	if expected_total is not None and abs(total - flt(expected_total)) > 0.005:
		frappe.throw(
			_("Ledger balances changed to ₹{0} since the page loaded (₹{1}). Refresh and check again.").format(
				total, flt(expected_total, 2)
			)
		)

	if not cost_center or frappe.db.get_value("Cost Center", cost_center, "company") != company:
		cost_center = frappe.get_cached_value("Company", company, "cost_center")
	remark = f"Paytm UPI sweep {date}: " + " · ".join(f"{line['label']} {amount:,.2f}" for line, amount in lines)

	je = frappe.new_doc("Journal Entry")
	je.voucher_type = "Journal Entry"
	je.company = company
	je.posting_date = date
	je.cheque_no = SWEEP_REF.format(date)
	je.cheque_date = date
	je.user_remark = remark
	for line, amount in lines:
		je.append(
			"accounts",
			{
				"account": line["account"],
				"debit_in_account_currency": -amount if amount < 0 else 0,
				"credit_in_account_currency": amount if amount > 0 else 0,
				"cost_center": cost_center,
				"user_remark": remark,
			},
		)
	if total:
		je.append(
			"accounts",
			{
				"account": clearing,
				"debit_in_account_currency": total if total > 0 else 0,
				"credit_in_account_currency": -total if total < 0 else 0,
				"cost_center": cost_center,
				"user_remark": remark,
			},
		)
	je.insert()
	je.submit()
	frappe.db.commit()
	return {"journal_entry": je.name, "total": total}
