"""Print an uploaded document straight to a CUPS printer.

The upload is read from the multipart request body into memory, converted to PDF
when it is an image, and handed to CUPS over IPP. Nothing is written to the
database or the file system: no File doc, no attachment, no print log.
"""

import io
import json

import frappe
from frappe import _
from frappe.utils import cint

MAX_UPLOAD_BYTES = 25 * 1024 * 1024
MAX_COPIES = 50
IMAGE_EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif", ".tif", ".tiff")
# IPP `sides` keywords for printers with a duplexer
AUTO_SIDES = ("two-sided-long-edge", "two-sided-short-edge")
# Manual duplex: the page parity printed in each pass
MANUAL_PASSES = ("front", "back")
PREVIEW_WIDTH = 1000


def _require_user():
	if frappe.session.user == "Guest":
		frappe.throw(_("Login required"), frappe.PermissionError)


def _read_upload():
	upload = frappe.request.files.get("file") if frappe.request else None
	if not upload:
		frappe.throw(_("No file uploaded"))
	raw = upload.stream.read(MAX_UPLOAD_BYTES + 1)
	if not raw:
		frappe.throw(_("The uploaded file is empty"))
	if len(raw) > MAX_UPLOAD_BYTES:
		frappe.throw(_("File is larger than {0} MB").format(MAX_UPLOAD_BYTES // (1024 * 1024)))
	return upload.filename, raw


def _image_to_pdf(raw):
	from PIL import Image, ImageOps, ImageSequence

	try:
		img = Image.open(io.BytesIO(raw))
		# Browsers show photos turned by their EXIF orientation: print (and crop) them the same way
		frames = [ImageOps.exif_transpose(frame).convert("RGB") for frame in ImageSequence.Iterator(img)]
	except Exception:
		frappe.throw(_("Could not read the image file"))
	buf = io.BytesIO()
	frames[0].save(buf, "PDF", resolution=150, save_all=True, append_images=frames[1:])
	return buf.getvalue()


def _to_pdf(filename, raw):
	name = (filename or "").lower()
	if raw[:5] == b"%PDF-":
		return raw
	if name.endswith(IMAGE_EXTENSIONS):
		return _image_to_pdf(raw)
	frappe.throw(_("Only PDF and image files can be printed"))


def _page_number(value, label):
	try:
		number = int(value)
	except TypeError, ValueError:
		frappe.throw(_("{0} must be a whole number").format(label))
	if number < 1:
		frappe.throw(_("{0} must be 1 or more").format(label))
	return number


def _select_pages(pdf_bytes, page_from, page_to):
	"""Return (pdf_bytes, total_pages, printed_pages) keeping only pages page_from..page_to (1-based)."""
	from pypdf import PdfReader, PdfWriter

	try:
		reader = PdfReader(io.BytesIO(pdf_bytes))
		total = len(reader.pages)
	except Exception:
		frappe.throw(_("Could not read the PDF file"))

	if not page_from and not page_to:
		return pdf_bytes, total, total

	start = _page_number(page_from or 1, _("From page"))
	end = _page_number(page_to or start, _("To page"))
	if start > end:
		frappe.throw(_("From page ({0}) is after To page ({1})").format(start, end))
	if end > total:
		frappe.throw(_("The document has only {0} page(s)").format(total))
	if start == 1 and end == total:
		return pdf_bytes, total, total

	writer = PdfWriter()
	for index in range(start - 1, end):
		writer.add_page(reader.pages[index])
	buf = io.BytesIO()
	writer.write(buf)
	return buf.getvalue(), total, end - start + 1


def _parse_crop(crop):
	"""`crop` is JSON {left, top, right, bottom}: fractions 0-1 of the page as displayed, top-left origin."""
	if not crop:
		return None
	try:
		data = json.loads(crop) if isinstance(crop, str) else crop
		box = [float(data[k]) for k in ("left", "top", "right", "bottom")]
	except Exception:
		frappe.throw(_("Invalid crop area"))
	left, top, right, bottom = (min(max(v, 0.0), 1.0) for v in box)
	if right - left < 0.01 or bottom - top < 0.01:
		frappe.throw(_("The crop area is too small"))
	if left <= 0 and top <= 0 and right >= 1 and bottom >= 1:
		return None
	return left, top, right, bottom


def _crop_pages(pdf_bytes, crop):
	"""Shrink every page's boxes to the crop area. Content stays vector; rotated pages are handled."""
	from pypdf import PdfReader, PdfWriter
	from pypdf.generic import RectangleObject

	left, top, right, bottom = crop
	reader = PdfReader(io.BytesIO(pdf_bytes))
	writer = PdfWriter()
	for page in reader.pages:
		box = page.cropbox
		x0, y0, x1, y1 = float(box.left), float(box.bottom), float(box.right), float(box.top)
		w, h = x1 - x0, y1 - y0
		rotation = (page.rotation or 0) % 360
		# Map fractions of the displayed (rotated) page back to unrotated PDF space (y grows upward)
		if rotation == 90:
			rect = (x0 + top * w, y0 + left * h, x0 + bottom * w, y0 + right * h)
		elif rotation == 180:
			rect = (x1 - right * w, y0 + top * h, x1 - left * w, y0 + bottom * h)
		elif rotation == 270:
			rect = (x1 - bottom * w, y1 - right * h, x1 - top * w, y1 - left * h)
		else:
			rect = (x0 + left * w, y1 - bottom * h, x0 + right * w, y1 - top * h)
		new_box = RectangleObject(rect)
		page.mediabox = new_box
		page.cropbox = new_box
		page.trimbox = new_box
		page.bleedbox = new_box
		page.artbox = new_box
		writer.add_page(page)
	buf = io.BytesIO()
	writer.write(buf)
	return buf.getvalue()


def _manual_duplex_pass(pdf_bytes, copies, which, reverse):
	"""One pass of manual duplex as a single job holding every copy.

	front = odd pages, back = even pages; an odd page count gets a blank back so the sheets
	stay in step. `reverse` prints the back pass last sheet first, for printers whose output
	stack comes out the other way round when it is put back in the tray.
	"""
	from pypdf import PdfReader, PdfWriter

	reader = PdfReader(io.BytesIO(pdf_bytes))
	pages = list(reader.pages)
	writer = PdfWriter()
	order = []
	for _copy in range(copies):
		for sheet in range(0, len(pages), 2):
			order.append(sheet if which == "front" else sheet + 1)
	if which == "back" and reverse:
		order.reverse()
	for index in order:
		if index < len(pages):
			writer.add_page(pages[index])
		else:
			last = pages[-1]
			writer.add_blank_page(width=float(last.mediabox.width), height=float(last.mediabox.height))
	buf = io.BytesIO()
	writer.write(buf)
	return buf.getvalue(), len(order)


def _send_pdf(server_doc, cups_name, pdf_bytes, job_name, sides=None, fit=False):
	"""send_pdf_to_cups plus the `sides` and scaling job attributes."""
	from printer_server_configuration.printer_server_configuration.utils import cups_utils as cups

	op_attrs = [
		*cups._base_attrs(server_doc, cups._make_printer_uri(server_doc, cups_name)),
		(cups.TAG_MIMETYPE, "document-format", "application/pdf"),
	]
	job_attrs = [(cups.TAG_NAME, "job-name", job_name)]
	if sides:
		job_attrs.append((cups.TAG_KEYWORD, "sides", sides))
	if fit:
		# print-scaling for CUPS 2.3+, fit-to-page for older CUPS: either enlarges a cropped area
		job_attrs.append((cups.TAG_KEYWORD, "print-scaling", "fit"))
		job_attrs.append((cups.TAG_BOOLEAN, "fit-to-page", True))
	status, groups = cups._send(
		server_doc,
		f"/printers/{cups_name}",
		cups.OP_PRINT_JOB,
		op_attrs,
		extra_groups=[(cups.TAG_JOB, job_attrs)],
		document=pdf_bytes,
	)
	if status > 0x00FF:
		frappe.throw(_("CUPS error: 0x{0:04x}").format(status))
	return groups[0].get("job-id") if groups else None


def _printer_docs(printer):
	printer_doc = frappe.get_cached_doc("Printer", printer)
	server_doc = frappe.get_cached_doc("Printer Server", printer_doc.printer_server)
	return printer_doc, server_doc


@frappe.whitelist()
def get_printer_sides(printer):
	"""IPP `sides-supported` of a printer: tells whether it can print both sides by itself."""
	from printer_server_configuration.printer_server_configuration.utils import cups_utils as cups

	_require_user()
	printer_doc, server_doc = _printer_docs(printer)
	name = printer_doc.cups_printer_name
	try:
		_status, groups = cups._send(
			server_doc,
			f"/printers/{name}",
			cups.OP_GET_PRINTER_ATTRIBUTES,
			[
				*cups._base_attrs(server_doc, cups._make_printer_uri(server_doc, name)),
				(cups.TAG_KEYWORD, "requested-attributes", "sides-supported"),
			],
		)
	except Exception:
		return {"sides": ["one-sided"], "duplex": False}
	sides = []
	for group in groups:
		value = group.get("sides-supported")
		if value:
			sides = value if isinstance(value, list) else [value]
	return {"sides": sides or ["one-sided"], "duplex": any(s in AUTO_SIDES for s in sides)}


@frappe.whitelist(methods=["POST"])
def render_page(page=1):
	"""PNG preview of one page of the multipart `file` field, for drawing the crop area. Nothing is stored."""
	import base64

	_require_user()
	filename, raw = _read_upload()
	pdf_bytes = _to_pdf(filename, raw)
	try:
		import pypdfium2 as pdfium
	except ImportError:
		frappe.throw(_("PDF preview is not available on this server (pypdfium2 missing)"))

	try:
		doc = pdfium.PdfDocument(pdf_bytes)
	except Exception:
		frappe.throw(_("Could not read the PDF file"))
	try:
		total = len(doc)
		index = min(max(_page_number(page, _("Page")), 1), total) - 1
		pdf_page = doc[index]
		width = pdf_page.get_width()
		image = pdf_page.render(scale=PREVIEW_WIDTH / max(width, 1)).to_pil()
		buf = io.BytesIO()
		image.convert("RGB").save(buf, "PNG", optimize=True)
	finally:
		doc.close()
	return {
		"page": index + 1,
		"total_pages": total,
		"image": "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode(),
	}


@frappe.whitelist(methods=["POST"])
def print_uploaded_file(
	printer,
	copies=1,
	page_from=None,
	page_to=None,
	crop=None,
	fit=1,
	sides=None,
	duplex_pass=None,
	reverse_back=0,
):
	"""Send the multipart `file` field to `printer` (a Printer doc name).

	`page_from` / `page_to` (1-based, inclusive) limit printing to those pages; both empty = all pages.
	`crop` (JSON fractions, see _parse_crop) cuts every printed page to that area; `fit` enlarges it to the sheet.
	`sides` is an IPP keyword for printers with a duplexer. `duplex_pass` (front / back) is manual
	duplex on a one-sided printer: front prints the odd pages, back the even pages after the stack is flipped.
	"""
	_require_user()
	filename, raw = _read_upload()

	copies = max(1, min(int(copies or 1), MAX_COPIES))
	if sides and sides not in AUTO_SIDES:
		frappe.throw(_("Unknown two-sided mode {0}").format(sides))
	if duplex_pass and duplex_pass not in MANUAL_PASSES:
		frappe.throw(_("Unknown duplex pass {0}").format(duplex_pass))
	crop_box = _parse_crop(crop)

	pdf_bytes = _to_pdf(filename, raw)
	pdf_bytes, total_pages, printed_pages = _select_pages(pdf_bytes, page_from, page_to)
	if crop_box:
		pdf_bytes = _crop_pages(pdf_bytes, crop_box)

	printer_doc, server_doc = _printer_docs(printer)
	job_name = (filename or "document")[:100]
	fit_page = bool(crop_box) and bool(cint(fit))

	def send(data):
		return _send_pdf(server_doc, printer_doc.cups_printer_name, data, job_name, sides=sides, fit=fit_page)

	job_id = None
	sheet_pages = None
	if duplex_pass:
		if duplex_pass == "back" and printed_pages < 2:
			frappe.throw(_("A single page has no back side to print"))
		data, sheet_pages = _manual_duplex_pass(pdf_bytes, copies, duplex_pass, cint(reverse_back))
		job_id = send(data)
	else:
		for _i in range(copies):
			job_id = send(pdf_bytes)

	return {
		"success": True,
		"cups_job_id": job_id,
		"copies": copies,
		"printer": printer_doc.printer_name,
		"total_pages": total_pages,
		"printed_pages": printed_pages,
		"duplex_pass": duplex_pass,
		"pass_pages": sheet_pages,
		"cropped": bool(crop_box),
	}


@frappe.whitelist(methods=["POST"])
def count_pages():
	"""Return the page count of the multipart `file` field (PDF or image). Nothing is stored."""
	_require_user()
	filename, raw = _read_upload()
	_pdf, total, _printed = _select_pages(_to_pdf(filename, raw), None, None)
	return {"total_pages": total}
