# -*- coding: utf-8 -*-
# Copyright (c) 2026, SSPL and contributors
# For license information, please see license.txt

"""Preview wrapper around Print Template.preview_pdf.

An A5 Portrait Custom PDF is rendered sideways on purpose: the printer server
lays the A5 page rotated 90° counter-clockwise onto the top half of an A4 sheet
so it can be printed on A4 stock. That is right for the printer and unreadable
on screen, so the preview copy carries a 90° clockwise page rotation to bring it
back upright. Only the preview is touched; the bytes sent to CUPS are untouched.
"""

import base64
import io
import json
import os
import re
import zipfile
from urllib.parse import quote

import frappe


def needs_clockwise_preview(doc):
	return (
		doc.format_type == "Custom PDF"
		and (doc.custom_pdf_page_size or "A4") == "A5"
		and (doc.custom_pdf_orientation or "Portrait") == "Portrait"
	)


def rotate_pdf_clockwise(pdf_bytes, degrees=90):
	from pypdf import PdfReader, PdfWriter

	reader = PdfReader(io.BytesIO(pdf_bytes))
	writer = PdfWriter()
	for page in reader.pages:
		page.rotate(degrees)
		writer.add_page(page)

	stream = io.BytesIO()
	writer.write(stream)
	return stream.getvalue()


@frappe.whitelist()
def preview_print_template_pdf(print_template, document_name=None):
	"""Base64 PDF for the print preview, upright for A5 Portrait templates."""
	doc = frappe.get_doc("Print Template", print_template)
	doc.check_permission("read")

	b64 = doc.preview_pdf(document_name)
	if not b64 or not needs_clockwise_preview(doc):
		return b64

	try:
		return base64.b64encode(rotate_pdf_clockwise(base64.b64decode(b64))).decode()
	except Exception:
		# A preview that cannot be rotated is still a usable preview.
		frappe.log_error(frappe.get_traceback(), "Offer/A5 preview rotation failed")
		return b64


@frappe.whitelist()
def get_print_page_count(print_template, document_name=None):
	"""Page count of the rendered PDF, for the print button. None for non-PDF templates."""
	doc = frappe.get_doc("Print Template", print_template)
	doc.check_permission("read")
	if doc.format_type not in ("PDF", "Custom PDF"):
		return None

	from pypdf import PdfReader

	try:
		if doc.format_type == "Custom PDF":
			# Our Custom PDF templates paginate in Jinja: one fixed-height, overflow-hidden
			# .page box per printed page. Counting them skips wkhtmltopdf, which takes up
			# to ~20s on a long A5 bill against ~0.1s for the Jinja render.
			pages = count_page_boxes(doc.preview(document_name) or "")
			if pages:
				return pages
		return len(PdfReader(io.BytesIO(base64.b64decode(doc.preview_pdf(document_name)))).pages)
	except Exception:
		# The count is a hint on the button; a failed render must not block printing.
		frappe.log_error(frappe.get_traceback(), "Print page count failed")
		return None


HTML_COMMENT = re.compile(r"<!--.*?-->", re.S)
CLASS_ATTR = re.compile(r"""class\s*=\s*["']([^"']*)["']""")


def count_page_boxes(html):
	"""Elements carrying the exact "page" class; 0 when the template does not use them."""
	html = HTML_COMMENT.sub("", html)
	return sum(1 for classes in CLASS_ATTR.findall(html) if "page" in classes.split())


@frappe.whitelist()
def preview_print_template_file(print_template, document_name=None, doctype=None):
	"""Serve the preview PDF as a file named "<party> - <bill number>.pdf".

	The modal used to open a blob URL, which downloads under a random UUID. This
	returns the same bytes as a real response instead, so Content-Disposition
	carries a name the operator can find on disk.
	"""
	try:
		pdf = base64.b64decode(preview_print_template_pdf(print_template, document_name))
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Print preview failed")
		# Same fallback the modal used to do client-side: Frappe's own printview.
		frappe.local.response["type"] = "redirect"
		frappe.local.response["location"] = (
			"/printview?doctype={}&name={}&format={}&trigger_print=0".format(
				quote(doctype or ""), quote(document_name or ""), quote(print_template or "")
			)
		)
		return

	frappe.local.response.filename = build_preview_filename(
		doctype or frappe.db.get_value("Print Template", print_template, "document_type"),
		document_name,
		print_template,
	)
	frappe.local.response.filecontent = pdf
	frappe.local.response.type = "pdf"


# Party field per doctype, most specific first: the printed name beats the link.
PARTY_FIELDS = (
	"customer_name",
	"supplier_name",
	"party_name",
	"customer",
	"supplier",
	"party",
	"title",
)


def get_party_name(doctype, document_name):
	"""The party a document is billed to, or "" when the doctype has no party."""
	if not doctype or not document_name or not frappe.db.exists("DocType", doctype):
		return ""

	meta = frappe.get_meta(doctype)
	for fieldname in PARTY_FIELDS:
		if not meta.has_field(fieldname):
			continue
		value = frappe.db.get_value(doctype, document_name, fieldname)
		if value and value != document_name:
			return str(value)
	return ""


def build_preview_filename(doctype, document_name, print_template):
	"""<party> - <bill number>.pdf, dropping either half when it is unknown."""
	history = parse_party_history_name(doctype, document_name)
	if history:
		noun = "Sales History" if history["party_type"] == "Customer" else "Purchase History"
		return "{}.pdf".format(scrub_filename(f"{history['party']} - {noun}")[:120])
	bill_number = document_name or print_template
	parts = [p for p in (get_party_name(doctype, document_name), bill_number) if p]
	# Long customer names are trimmed so the header stays a sane length.
	return "{}.pdf".format(scrub_filename(" - ".join(parts))[:120])


def scrub_filename(name):
	"""Keep the document name recognisable but safe in a Content-Disposition header."""
	cleaned = re.sub(r'[\\/:*?"<>|\r\n]+', "-", str(name)).strip(" .")
	return cleaned or "preview"


# Party link field per doctype, so the WhatsApp lookup knows whose number to fetch.
PARTY_LINK_FIELDS = (
	("customer", "Customer"),
	("supplier", "Supplier"),
)

# Bare numbers in this database are Indian 10-digit mobiles with no country code.
DEFAULT_COUNTRY_CODE = "91"


# A party ledger has no document of its own: the print window gets an empty doctype and a
# document_name of "<party>||<from date>||<to date>||<party type>" (see GeneralLedger.vue).
LEDGER_NAME_SEPARATOR = "||"

# A party purchase history (PartyHistoryModal.vue) is printed the same way, with a name of
# "PARTY_HISTORY||<party type>||<party>||<view mode>||<limit>||<current items key>||<company>".
PARTY_HISTORY_PREFIX = "PARTY_HISTORY" + LEDGER_NAME_SEPARATOR
PARTY_HISTORY_VIEW_MODES = ("invoice", "item", "not-today", "today")


def parse_party_history_name(doctype, document_name):
	"""{party, party_type, view_mode, limit, items_key, company} when (doctype, document_name) is
	a party purchase history, else None."""
	if doctype or not str(document_name or "").startswith(PARTY_HISTORY_PREFIX):
		return None
	parts = (str(document_name)[len(PARTY_HISTORY_PREFIX) :].split(LEDGER_NAME_SEPARATOR) + [""] * 6)[:6]
	party_type, party, view_mode, limit, items_key, company = (p.strip() for p in parts)
	if party_type not in ("Customer", "Supplier") or not party or not frappe.db.exists(party_type, party):
		frappe.throw("Party not found")
	return {
		"party": party,
		"party_type": party_type,
		"view_mode": view_mode if view_mode in PARTY_HISTORY_VIEW_MODES else "not-today",
		"limit": frappe.utils.cint(limit) or 50,
		"items_key": items_key,
		"company": company,
	}


def parse_party_name(doctype, document_name):
	"""{party, party_type, ...} for a party ledger or a party purchase history, else None."""
	return parse_party_history_name(doctype, document_name) or parse_ledger_name(doctype, document_name)


def parse_ledger_name(doctype, document_name):
	"""{party, from_date, to_date, party_type, company} when (doctype, document_name) is a party
	ledger, else None. company is the one selected on screen (wb-company), "" when not given."""
	if doctype or LEDGER_NAME_SEPARATOR not in (document_name or ""):
		return None
	if str(document_name).startswith(PARTY_HISTORY_PREFIX):
		return None
	parts = (str(document_name).split(LEDGER_NAME_SEPARATOR) + [""] * 5)[:5]
	party, from_date, to_date, party_type, company = (p.strip() for p in parts)
	party_type = party_type or "Customer"
	if not party or not frappe.db.exists("DocType", party_type) or not frappe.db.exists(party_type, party):
		frappe.throw("Party not found")
	return {
		"party": party,
		"from_date": from_date,
		"to_date": to_date,
		"party_type": party_type,
		"company": company,
	}


def check_document_read(doctype, document_name):
	"""Throw unless the user may read the document; for a party ledger or history, the party.
	Returns the party ledger, None for anything else (a history included)."""
	party_doc = parse_party_name(doctype, document_name)
	if party_doc:
		frappe.has_permission(party_doc["party_type"], "read", doc=party_doc["party"], throw=True)
	else:
		frappe.has_permission(doctype, "read", doc=document_name, throw=True)
	return parse_ledger_name(doctype, document_name)


def get_party_link(doctype, document_name):
	"""(party doctype, party) a document is billed to, or (None, None)."""
	party_doc = parse_party_name(doctype, document_name)
	if party_doc:
		return party_doc["party_type"], party_doc["party"]
	meta = frappe.get_meta(doctype)
	for fieldname, party_doctype in PARTY_LINK_FIELDS:
		if not meta.has_field(fieldname):
			continue
		value = frappe.db.get_value(doctype, document_name, fieldname)
		if value:
			return party_doctype, value

	# Payment Entry / Journal Entry style generic party
	if meta.has_field("party") and meta.has_field("party_type"):
		party_type, party = frappe.db.get_value(doctype, document_name, ["party_type", "party"])
		if party and party_type:
			return party_type, party

	return None, None


def _party_contact(party_doctype, party):
	return frappe.db.get_value(
		"Dynamic Link",
		{"link_doctype": party_doctype, "link_name": party, "parenttype": "Contact"},
		"parent",
	)


def get_party_saved_whatsapp(party_doctype, party):
	"""The WhatsApp number stored on the party, without the mobile fallback.

	Customer/Supplier creation in this app stores the WhatsApp number on the linked
	Contact as a Contact Phone row with is_primary_mobile_no = 0 (see CustomerCreator
	and customersearch_api).
	"""
	contact_name = _party_contact(party_doctype, party)
	if not contact_name:
		return ""
	return (
		frappe.db.get_value("Contact Phone", {"parent": contact_name, "is_primary_mobile_no": 0}, "phone")
		or ""
	)


def get_party_mobile(party_doctype, party):
	"""The party's mobile number: its own mobile_no, else its Contact's primary mobile.

	mobile_no on Customer / Supplier is fetched from the primary contact, so it reads empty
	when no primary contact is set even though the linked Contact has a mobile.
	"""
	if frappe.get_meta(party_doctype).has_field("mobile_no"):
		mobile = frappe.db.get_value(party_doctype, party, "mobile_no")
		if mobile:
			return mobile
	contact_name = _party_contact(party_doctype, party)
	if contact_name:
		return frappe.db.get_value("Contact", contact_name, "mobile_no") or ""
	return ""


def get_party_whatsapp(party_doctype, party):
	"""WhatsApp number for a party: the stored WhatsApp number, else the mobile number."""
	return get_party_saved_whatsapp(party_doctype, party) or get_party_mobile(party_doctype, party)


def normalize_whatsapp_number(phone):
	"""Digits only, with a country code — the form wa.me / web.whatsapp.com expect."""
	digits = re.sub(r"\D", "", str(phone or ""))
	if not digits:
		return ""
	if digits.startswith("00"):
		digits = digits[2:]
	if len(digits) == 11 and digits.startswith("0"):
		digits = digits[1:]
	if len(digits) == 10:
		digits = DEFAULT_COUNTRY_CODE + digits
	return digits


@frappe.whitelist()
def get_whatsapp_recipient(doctype, document_name):
	"""Party name and WhatsApp number for a bill, for the share button in the print modal.

	An empty phone is a valid answer: the modal then opens WhatsApp with no chat
	preselected so the operator searches the contact themselves.
	"""
	party_doc = parse_party_name(doctype, document_name)
	if not party_doc and (not doctype or not document_name or not frappe.db.exists(doctype, document_name)):
		frappe.throw("Document not found")

	check_document_read(doctype, document_name)

	party_doctype, party = get_party_link(doctype, document_name)
	phone = normalize_whatsapp_number(get_party_whatsapp(party_doctype, party)) if party else ""
	if party_doc:
		name_field = "customer_name" if party_doctype == "Customer" else "supplier_name"
		meta = frappe.get_meta(party_doctype)
		party_name = frappe.db.get_value(party_doctype, party, name_field) if meta.has_field(name_field) else ""
		return {"party": party_name or party, "phone": phone, "amount": 0.0}

	meta = frappe.get_meta(doctype)
	amount = None
	for fieldname in ("rounded_total", "grand_total"):
		if meta.has_field(fieldname):
			amount = frappe.db.get_value(doctype, document_name, fieldname)
			if amount:
				break

	return {
		"party": get_party_name(doctype, document_name) or party or "",
		"phone": phone,
		"amount": float(amount or 0),
	}


# Companion Chrome extension, shipped as source in the app repo. Zipped on request so the
# download always matches the installed app instead of a checked-in binary going stale.
EXTENSION_FOLDER = ("chrome-extension", "whatsapp-tab")


def get_extension_path():
	app_root = os.path.dirname(frappe.get_app_path("ssplbilling"))
	return os.path.join(app_root, *EXTENSION_FOLDER)


@frappe.whitelist()
def download_whatsapp_extension():
	"""Serve the SSPL WhatsApp Tab extension as a zip for Chrome's "Load unpacked"."""
	folder = get_extension_path()
	if not os.path.isdir(folder):
		frappe.throw("Extension folder is missing from this installation")

	# Chrome rejects the whole extension over a malformed manifest, and the operator only finds
	# out at "Load unpacked". Checking here keeps a broken build from ever leaving the server.
	manifest_path = os.path.join(folder, "manifest.json")
	try:
		with open(manifest_path, encoding="utf-8") as manifest_file:
			json.load(manifest_file)
	except FileNotFoundError:
		frappe.throw("Extension manifest.json is missing from this installation")
	except json.JSONDecodeError as e:
		frappe.throw(f"Extension manifest.json is not valid JSON ({e}); the app needs repairing")

	buffer = io.BytesIO()
	with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
		for root, _dirs, files in os.walk(folder):
			for filename in files:
				full_path = os.path.join(root, filename)
				# Everything sits under one top-level folder, so unzipping cannot scatter
				# files and the folder is ready to hand to "Load unpacked" as it is.
				arcname = os.path.join(
					EXTENSION_FOLDER[-1], os.path.relpath(full_path, folder)
				)
				archive.write(full_path, arcname)

	frappe.local.response.filename = "sspl-whatsapp-tab.zip"
	frappe.local.response.filecontent = buffer.getvalue()
	frappe.local.response.type = "binary"
