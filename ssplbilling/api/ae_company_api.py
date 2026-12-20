"""AE Company panel: are the Alternative Company (Automatic Entries) mirrors complete and in step?

Mirrors are made by automatic_entries_api (sales, `<name>/`) and purchase_mirror_api
(purchase, `<name>/` linked both ways through `custom_mirrored`). This module only reads them
and reports; creating or retrying a mirror goes through the existing retry endpoints.

- Missing: a submitted bill in a mirror series with no live mirror in the alternative company.
- Mismatch: a pair whose customer / supplier, date, quantity or total differ.
- Orphan: a submitted mirror whose source bill is cancelled or gone (cancelling a source never
  cancels its mirror, except through Modify Submitted).
- UPI / Card: bills in the Mandatory UPI/Card Mirror Series paid by UPI or card. Those are
  mirrored by hand from the cashier (conversion series, named from the series), and such a
  mirror stores no link to its source, so these bills are listed as "check", never as missing.
"""

import re

import frappe
from frappe.utils import add_to_date, flt, get_datetime, get_first_day, getdate, now_datetime, today

from ssplbilling.api.automatic_entries_api import (
	_conversion_mirror_series,
	_sales_mirror_series,
	get_automatic_entries,
	mirror_name_for,
	should_mirror_sales_invoice,
)
from ssplbilling.api.purchase_mirror_api import _mirrors_purchase_bill, _purchase_mirror_series

TILE_ID = "ae-company"
# Fallback when the user has no SSPL Dashboard Tile Access record, like the page's role routes.
ROLES = {"System Manager", "Accounts Manager", "Accounts User"}
# Mirrors are made in a background job after the source commits; younger bills are "pending".
PENDING_MINUTES = 10
# The mirror uses the alternative company's own tax template, so totals may differ by rounding.
TOTAL_TOLERANCE = 1.0
QTY_TOLERANCE = 0.001
# A hand-made conversion mirror may use another price list or tax setting: match within 1%.
UPI_MATCH_SHARE = 0.01
MAX_DAYS = 400
CHUNK = 500

SI_FIELDS = [
	"name",
	"company",
	"customer as party",
	"customer_name as party_name",
	"posting_date",
	"grand_total",
	"rounded_total",
	"total_qty",
	"outstanding_amount",
	"docstatus",
	"is_return",
	"naming_series",
	"creation",
]
PI_FIELDS = [
	"name",
	"company",
	"supplier as party",
	"supplier_name as party_name",
	"posting_date",
	"grand_total",
	"rounded_total",
	"total_qty",
	"outstanding_amount",
	"docstatus",
	"is_return",
	"naming_series",
	"bill_no",
	"creation",
]


def _guard():
	"""Same gate as the page: when the user has SSPL Dashboard Tile Access it must grant the
	ae-company tile (shops give most users System Manager, so roles alone say nothing);
	without tile access an accounts / system role is enough."""
	user = frappe.session.user
	if user in ("Administrator", "admin"):
		return
	from ssplbilling.api.dashboard_api import get_allowed_tiles

	access = get_allowed_tiles()
	if access.get("configured"):
		allowed = TILE_ID in (access.get("tiles") or [])
	else:
		allowed = bool(ROLES & set(frappe.get_roles(user)))
	if not allowed:
		frappe.throw("You are not permitted to use the AE Company panel.", frappe.PermissionError)


def _date_range(from_date, to_date):
	to_date = getdate(to_date or today())
	from_date = getdate(from_date or get_first_day(to_date))
	if from_date > to_date:
		frappe.throw("From date is after To date.")
	if (to_date - from_date).days > MAX_DAYS:
		frappe.throw(f"Pick a range of at most {MAX_DAYS} days.")
	return from_date, to_date


def _split(value):
	return {v.strip() for v in re.split(r"[,\n]", value or "") if v.strip()}


def _like_filters(prefixes, fields):
	return [[f, "like", f"{p}%"] for p in sorted(prefixes) for f in fields]


def _fetch_by_names(doctype, names, fields, extra=None):
	rows = {}
	names = list(names)
	for i in range(0, len(names), CHUNK):
		filters = {"name": ["in", names[i : i + CHUNK]]}
		filters.update(extra or {})
		for r in frappe.get_all(doctype, filters=filters, fields=fields, limit_page_length=0):
			rows[r.name] = r
	return rows


def _total(row):
	return flt(row.rounded_total) or flt(row.grand_total)


def _is_pending(row, cutoff):
	return get_datetime(row.creation) > cutoff


def _brief(row):
	return {
		"name": row.name,
		"company": row.company,
		"party": row.party,
		"party_name": row.party_name or row.party,
		"posting_date": str(row.posting_date),
		"total": _total(row),
		"total_qty": flt(row.total_qty),
		"outstanding": flt(row.outstanding_amount),
		"docstatus": row.docstatus,
		"is_return": row.is_return,
		"bill_no": row.get("bill_no") or "",
	}


def _compare(src, mirror):
	"""Differences that matter between a source and its mirror, as short labels."""
	diffs = []
	if src.party != mirror.party:
		diffs.append("Party")
	if str(src.posting_date) != str(mirror.posting_date):
		diffs.append("Date")
	if abs(flt(src.total_qty) - flt(mirror.total_qty)) > QTY_TOLERANCE:
		diffs.append("Qty")
	if abs(_total(src) - _total(mirror)) > TOTAL_TOLERANCE:
		diffs.append("Total")
	if int(src.is_return or 0) != int(mirror.is_return or 0):
		diffs.append("Return flag")
	return diffs


def _pair_row(kind, src, mirror, reason, diffs=None):
	return {
		"kind": kind,
		"reason": reason,
		"diffs": diffs or [],
		"source": _brief(src) if src else None,
		"mirror": _brief(mirror) if mirror else None,
	}


# --------------------------------------------------------------------------- sales


def _sales_audit(ae, from_date, to_date, cutoff, out):
	alt = ae.alternative_company
	prefixes = _sales_mirror_series(ae) | _conversion_mirror_series(ae)
	stats = out["overview"]["sales"]
	if not prefixes:
		return

	sources = [
		s
		for s in frappe.get_all(
			"Sales Invoice",
			filters={
				"docstatus": ["in", [1, 2]],
				"company": ["!=", alt],
				"posting_date": ["between", [from_date, to_date]],
			},
			or_filters=_like_filters(prefixes, ["naming_series"]),
			fields=SI_FIELDS,
			limit_page_length=0,
		)
		if should_mirror_sales_invoice(s.naming_series, ae, s.company)
	]
	mirrors = _fetch_by_names("Sales Invoice", {mirror_name_for(s.name) for s in sources}, SI_FIELDS)
	seen_orphans = set()

	for s in sources:
		m = mirrors.get(mirror_name_for(s.name))
		if m and m.company == s.company:
			m = None
		if s.docstatus == 2:
			if m and m.docstatus == 1:
				seen_orphans.add(m.name)
				out["orphans"].append(_pair_row("sales", s, m, "Source cancelled, mirror still submitted"))
			continue

		stats["expected"] += 1
		if not m:
			if _is_pending(s, cutoff):
				stats["pending"] += 1
			else:
				out["missing"].append(_pair_row("sales", s, None, "No mirror"))
		elif m.docstatus == 2:
			out["missing"].append(_pair_row("sales", s, m, "Mirror cancelled"))
		elif m.docstatus == 0:
			out["mismatches"].append(_pair_row("sales", s, m, "Mirror is a draft", ["Draft"]))
		else:
			stats["mirrored"] += 1
			diffs = _compare(s, m)
			if diffs:
				out["mismatches"].append(_pair_row("sales", s, m, "Values differ", diffs))
			elif abs(flt(s.outstanding_amount) - flt(m.outstanding_amount)) > TOTAL_TOLERANCE:
				out["payment_gaps"].append(_pair_row("sales", s, m, "Outstanding differs"))

	# Mirrors whose source is cancelled or gone, whatever the source's series is now. The
	# source name is the mirror name with its trailing slash toggled (mirror_name_for). A
	# mirror with no source is reported only when it is in an automatic series or ends in a
	# slash: hand-made conversion mirrors are named from their series and link to nothing.
	auto_prefixes = _sales_mirror_series(ae)
	alt_mirrors = [
		m
		for m in frappe.get_all(
			"Sales Invoice",
			filters={"docstatus": 1, "company": alt, "posting_date": ["between", [from_date, to_date]]},
			fields=SI_FIELDS,
			limit_page_length=0,
		)
		if m.name not in seen_orphans
	]
	src_rows = _fetch_by_names("Sales Invoice", {mirror_name_for(m.name) for m in alt_mirrors}, SI_FIELDS)
	for m in alt_mirrors:
		s = src_rows.get(mirror_name_for(m.name))
		if s and s.company == m.company:
			s = None
		if s:
			if s.docstatus == 2:
				out["orphans"].append(_pair_row("sales", s, m, "Source cancelled, mirror still submitted"))
		elif m.name.endswith("/") or any((m.naming_series or "").startswith(p) for p in auto_prefixes):
			out["orphans"].append(_pair_row("sales", None, m, "Source bill not found"))

	stats["missing"] = sum(1 for r in out["missing"] if r["kind"] == "sales")


def _upi_audit(ae, from_date, to_date, cutoff, out):
	"""UPI / Card bills of the mandatory series that have no `<name>/` mirror. A hand-made
	conversion mirror carries no link, so a same-customer same-total bill in the alternative
	company is offered as a possible match."""
	alt = ae.alternative_company
	prefixes = _split(ae.get("mandatory_upi_mirror_series"))
	meta = frappe.get_meta("Sales Invoice")
	if not prefixes or not (meta.has_field("custom_upi_amount") and meta.has_field("custom_card_amount")):
		return

	rows = frappe.get_all(
		"Sales Invoice",
		filters={
			"docstatus": 1,
			"company": ["!=", alt],
			"posting_date": ["between", [from_date, to_date]],
		},
		or_filters=_like_filters(prefixes, ["naming_series"]),
		fields=[*SI_FIELDS, "custom_upi_amount", "custom_card_amount"],
		limit_page_length=0,
	)
	rows = [
		r
		for r in rows
		if (flt(r.custom_upi_amount) + flt(r.custom_card_amount)) > 0.01
		and any(r.naming_series == p or r.naming_series.startswith(p) for p in prefixes)
		# Bills of an automatic mirror series are checked in Missing already.
		and not should_mirror_sales_invoice(r.naming_series, ae, r.company)
		and not _is_pending(r, cutoff)
	]
	linked = _fetch_by_names(
		"Sales Invoice", {mirror_name_for(r.name) for r in rows}, ["name", "company", "docstatus"]
	)
	rows = [
		r
		for r in rows
		if not ((m := linked.get(mirror_name_for(r.name))) and m.company != r.company and m.docstatus != 2)
	]
	if not rows:
		return

	# Possible hand-made mirrors: conversion-series bills in the alternative company that are
	# not themselves the automatic mirror of a bill in another company.
	conversion = _conversion_mirror_series(ae)
	candidates = []
	if conversion:
		candidates = frappe.get_all(
			"Sales Invoice",
			filters={
				"docstatus": ["<", 2],
				"company": alt,
				"customer": ["in", list({r.party for r in rows})],
				"posting_date": [">=", from_date],
			},
			or_filters=_like_filters(conversion, ["naming_series"]),
			fields=SI_FIELDS,
			order_by="posting_date asc, creation asc",
			limit_page_length=0,
		)
		paired = _fetch_by_names(
			"Sales Invoice", {mirror_name_for(c.name) for c in candidates}, ["name", "company"]
		)
		candidates = [
			c for c in candidates if not ((p := paired.get(mirror_name_for(c.name))) and p.company != alt)
		]
	used = set()
	for r in sorted(rows, key=lambda x: (str(x.posting_date), x.name)):
		match = next(
			(
				c
				for c in candidates
				if c.name not in used
				and c.party == r.party
				and getdate(c.posting_date) >= getdate(r.posting_date)
				and abs(_total(c) - _total(r)) <= max(TOTAL_TOLERANCE, _total(r) * UPI_MATCH_SHARE)
			),
			None,
		)
		if match:
			used.add(match.name)
		row = _pair_row("upi", r, match, "Possible manual mirror" if match else "No mirror found")
		row["upi"] = flt(r.custom_upi_amount)
		row["card"] = flt(r.custom_card_amount)
		out["upi"].append(row)


# --------------------------------------------------------------------------- purchase


def _purchase_link(row):
	link = (row.get("custom_mirrored") or "").strip()
	return "" if link in ("", "0") else link


def _purchase_audit(ae, from_date, to_date, cutoff, out):
	alt = ae.alternative_company
	prefixes = _purchase_mirror_series(ae)
	stats = out["overview"]["purchase"]
	if not prefixes or not frappe.get_meta("Purchase Invoice").has_field("custom_mirrored"):
		return
	fields = [*PI_FIELDS, "custom_mirrored"]

	sources = [
		s
		for s in frappe.get_all(
			"Purchase Invoice",
			filters={
				"docstatus": ["in", [1, 2]],
				"company": ["!=", alt],
				"posting_date": ["between", [from_date, to_date]],
			},
			or_filters=_like_filters(prefixes, ["naming_series", "name"]),
			fields=fields,
			limit_page_length=0,
		)
		if _mirrors_purchase_bill(s, ae)
	]
	wanted = set()
	for s in sources:
		wanted.update(n for n in (_purchase_link(s), mirror_name_for(s.name)) if n)
	mirrors = _fetch_by_names("Purchase Invoice", wanted, fields, {"company": alt})
	seen_orphans = set()

	for s in sources:
		# Same pairing rule as find_purchase_mirror: the slash name counts only when it is
		# unlinked or links back. Cancelled mirrors are kept here so they can be reported.
		found = [
			m
			for n in (_purchase_link(s), mirror_name_for(s.name))
			if n and (m := mirrors.get(n)) and _purchase_link(m) in ("", s.name)
		]
		m = next((x for x in found if x.docstatus < 2), None) or (found[0] if found else None)
		if s.docstatus == 2:
			if m and m.docstatus == 1:
				seen_orphans.add(m.name)
				out["orphans"].append(_pair_row("purchase", s, m, "Source cancelled, mirror still submitted"))
			continue

		stats["expected"] += 1
		if not m:
			if _is_pending(s, cutoff):
				stats["pending"] += 1
			else:
				out["missing"].append(_pair_row("purchase", s, None, "No mirror"))
		elif m.docstatus == 2:
			out["missing"].append(_pair_row("purchase", s, m, "Mirror cancelled"))
		elif m.docstatus == 0:
			out["mismatches"].append(_pair_row("purchase", s, m, "Mirror is a draft", ["Draft"]))
		else:
			stats["mirrored"] += 1
			diffs = _compare(s, m)
			if (s.bill_no or "") != (m.bill_no or ""):
				diffs.append("Supplier bill no")
			# Purchase payments are not mirrored, so outstanding is not compared.
			if diffs:
				out["mismatches"].append(_pair_row("purchase", s, m, "Values differ", diffs))

	alt_mirrors = [
		m
		for m in frappe.get_all(
			"Purchase Invoice",
			filters={
				"docstatus": 1,
				"company": alt,
				"posting_date": ["between", [from_date, to_date]],
				"custom_mirrored": ["not in", ["", "0"]],
			},
			fields=fields,
			limit_page_length=0,
		)
		if m.name not in seen_orphans
	]
	partners = _fetch_by_names("Purchase Invoice", {_purchase_link(m) for m in alt_mirrors}, fields)
	for m in alt_mirrors:
		s = partners.get(_purchase_link(m))
		if not s:
			out["orphans"].append(_pair_row("purchase", None, m, "Source bill not found"))
		elif s.docstatus == 2:
			out["orphans"].append(_pair_row("purchase", s, m, "Source cancelled, mirror still submitted"))
		elif _purchase_link(s) != m.name:
			out["orphans"].append(
				_pair_row(
					"purchase", s, m, "Source links to another bill (Modify Submitted, Fix Mirror Links)"
				)
			)

	stats["missing"] = sum(1 for r in out["missing"] if r["kind"] == "purchase")


# --------------------------------------------------------------------------- totals


def _alt_totals(alt, from_date, to_date):
	def total(doctype, field, extra=""):
		return flt(
			frappe.db.sql(
				f"""select coalesce(sum(`{field}`), 0) from `tab{doctype}`
				where docstatus = 1 and company = %s and posting_date between %s and %s {extra}""",
				(alt, from_date, to_date),
			)[0][0]
		)

	return {
		"sales": total("Sales Invoice", "grand_total"),
		"purchase": total("Purchase Invoice", "grand_total"),
		"receipts": total("Payment Entry", "paid_amount", "and payment_type = 'Receive'"),
	}


def _open_error_counts():
	counts = {}
	for r in frappe.get_all(
		"Mirror Invoice Error", filters={"status": "Open"}, fields=["stage"], limit_page_length=0
	):
		counts[r.stage] = counts.get(r.stage, 0) + 1
	return counts


# --------------------------------------------------------------------------- endpoints


@frappe.whitelist()
def get_audit(from_date=None, to_date=None):
	"""Everything the panel shows for the period: overview counts, missing mirrors,
	mismatched pairs, orphan mirrors, payment differences and UPI / Card bills to check."""
	_guard()
	from_date, to_date = _date_range(from_date, to_date)
	ae = get_automatic_entries()
	alt = ae.alternative_company or ""
	out = {
		"from_date": str(from_date),
		"to_date": str(to_date),
		"config": {
			"alternative_company": alt,
			"sales_series": sorted(_sales_mirror_series(ae)),
			"conversion_series": sorted(_conversion_mirror_series(ae)),
			"purchase_series": sorted(_purchase_mirror_series(ae)),
			"upi_series": sorted(_split(ae.get("mandatory_upi_mirror_series"))),
			"pending_minutes": PENDING_MINUTES,
			"total_tolerance": TOTAL_TOLERANCE,
		},
		"overview": {
			"sales": {"expected": 0, "mirrored": 0, "missing": 0, "pending": 0},
			"purchase": {"expected": 0, "mirrored": 0, "missing": 0, "pending": 0},
			"errors": _open_error_counts(),
			"alt_totals": {},
		},
		"missing": [],
		"mismatches": [],
		"orphans": [],
		"payment_gaps": [],
		"upi": [],
	}
	if not alt:
		return out

	cutoff = add_to_date(now_datetime(), minutes=-PENDING_MINUTES)
	_sales_audit(ae, from_date, to_date, cutoff, out)
	_purchase_audit(ae, from_date, to_date, cutoff, out)
	_upi_audit(ae, from_date, to_date, cutoff, out)
	out["overview"]["alt_totals"] = _alt_totals(alt, from_date, to_date)
	for key in ("missing", "mismatches", "orphans", "payment_gaps"):
		out[key].sort(
			key=lambda r: ((r["source"] or r["mirror"])["posting_date"], (r["source"] or r["mirror"])["name"])
		)
	return out


@frappe.whitelist()
def get_errors(status="Open", limit=500):
	"""Mirror Invoice Error rows, newest first."""
	_guard()
	filters = {} if status == "All" else {"status": status}
	return frappe.get_all(
		"Mirror Invoice Error",
		filters=filters,
		fields=[
			"name",
			"status",
			"stage",
			"reference_doctype",
			"reference_name",
			"mirror_invoice",
			"company",
			"user",
			"error",
			"creation",
		],
		order_by="creation desc",
		limit_page_length=min(int(limit or 500), 2000),
	)


@frappe.whitelist()
def get_error_traceback(name):
	_guard()
	return frappe.db.get_value("Mirror Invoice Error", name, "traceback") or ""


@frappe.whitelist(methods=["POST"])
def resolve_error(name):
	"""Mark one Mirror Invoice Error resolved by hand (e.g. payments posted manually)."""
	_guard()
	frappe.db.set_value("Mirror Invoice Error", name, "status", "Resolved")
	return {"name": name, "status": "Resolved"}


@frappe.whitelist(methods=["POST"])
def retry_error(name):
	"""Retry the bill mirror behind a Mirror Invoice Error. Only bill stages can be retried:
	the sales retry stops at an existing mirror bill and never re-posts its payments, so
	Mirror Payments and e-Invoice rows are fixed by hand and marked resolved."""
	_guard()
	err = frappe.get_doc("Mirror Invoice Error", name)
	if err.stage == "Mirror Bill":
		from ssplbilling.api.automatic_entries_api import retry_mirror_bill

		result = retry_mirror_bill(err.reference_name)
	elif err.stage == "Purchase Mirror Bill":
		from ssplbilling.api.purchase_mirror_api import retry_purchase_mirror_bill

		result = retry_purchase_mirror_bill(err.reference_name)
	else:
		frappe.throw(f"{err.stage} errors cannot be retried here. Fix them by hand, then mark resolved.")

	# "exists" also covers a cancelled or draft mirror (the sales retry checks the name
	# only); that is not fixed, so the error stays open.
	doctype = "Purchase Invoice" if err.stage == "Purchase Mirror Bill" else "Sales Invoice"
	mirror = result.get("invoice_name")
	docstatus = frappe.db.get_value(doctype, mirror, "docstatus") if mirror else None
	if result.get("status") in ("created", "exists") and docstatus == 1:
		frappe.db.set_value("Mirror Invoice Error", name, "status", "Resolved")
	elif result.get("status") == "exists":
		result["status"] = "cancelled" if docstatus == 2 else "draft"
	return result
