"""Bank statement import and posting for the Bank Statement page.

The page parses the bank's Excel in the browser (column mapping is the operator's) and sends the
lines to import_statement(), which keeps each new line as an SSPL Bank Statement Entry and then
matches every Pending line against the bank ledger's GL entries. Lines with no voucher stay
Pending; post_entry() books one against a counter ledger picked on the page: a Customer /
Supplier / Employee becomes a Payment Entry, an Account a Journal Entry.

Sign convention (see _side): a statement deposit is a debit on the bank ledger, a withdrawal a
credit. Every voucher posted here carries the entry's marker ([BST-00001]) and all its statement
columns in its remarks, which is what the first matching pass looks for.
"""

import hashlib
import json
import re

import frappe
from frappe import _
from frappe.query_builder.functions import Count, Max, Min, Sum
from frappe.utils import add_days, cint, flt, getdate, now_datetime

from ssplbilling.api.paytm_api import _require_desk_user

DOCTYPE = "SSPL Bank Statement Entry"
PARTY_TYPES = ("Customer", "Supplier", "Employee")
# Days a voucher's posting date may differ from the statement date for an amount + date match
DEFAULT_WINDOW = 3
# A voucher with the statement's own reference / cheque no may sit this far off (cheques clear late)
REF_WINDOW = 30
# A Pending cheque whose cheque no is on the statement line may clear this long after its date
CHEQUE_WINDOW = 90
LIST_FIELDS = [
	"name",
	"bank_account",
	"company",
	"posting_date",
	"reference_no",
	"description",
	"withdrawal",
	"deposit",
	"balance",
	"status",
	"voucher_type",
	"voucher_no",
	"match_basis",
	"counter_party_type",
	"counter_party",
	"import_batch",
	"row_data",
]


def _side(withdrawal, deposit):
	"""(signed amount on the bank ledger, amount): deposit is +debit, withdrawal is -credit."""
	net = flt(deposit, 2) - flt(withdrawal, 2)
	return net, abs(net)


def _text(value):
	return re.sub(r"\s+", " ", str(value or "")).strip()


def _ref_key(value):
	"""Reference / cheque no compared on letters and digits only, leading zeros dropped."""
	return re.sub(r"[^0-9A-Z]", "", str(value or "").upper()).lstrip("0")


def _ref_tokens(text):
	"""Words of a remark as reference keys, so a ref matches a whole token, never digits of an amount."""
	return {_ref_key(t) for t in re.split(r"[^0-9A-Za-z]+", text or "") if t}


def _marker(name):
	return f"[{name}]"


def _bank_account(bank_account):
	acc = frappe.db.get_value(
		"Account", bank_account, ["name", "company", "account_type", "is_group"], as_dict=True
	)
	if not acc or acc.is_group or acc.account_type != "Bank":
		frappe.throw(_("{0} is not a bank ledger").format(bank_account))
	return acc


def _dedupe_key(bank_account, row, occurrence):
	"""With a running balance, date + amounts + balance pin the line, whatever the narration export
	looked like; without one, narration and ref tell lines apart, and identical lines their order."""
	parts = [bank_account, str(row["posting_date"]), f"{row['withdrawal']:.2f}", f"{row['deposit']:.2f}"]
	if row["balance"] is not None:
		parts.append(f"{row['balance']:.2f}")
	else:
		parts += [row["reference_no"].upper(), row["description"].upper(), f"#{occurrence}"]
	return hashlib.sha1("|".join(parts).encode()).hexdigest()


def _clean_row(row):
	"""A statement line from the page, normalised, or None when it is no transaction (opening /
	closing / total lines, no date, nothing or both sides filled)."""
	try:
		posting_date = getdate(row.get("posting_date"))
	except Exception:
		return None
	if not posting_date:
		return None
	withdrawal, deposit = abs(flt(row.get("withdrawal"), 2)), abs(flt(row.get("deposit"), 2))
	if bool(withdrawal) == bool(deposit):
		return None
	balance = row.get("balance")
	extra = row.get("extra") or {}
	return {
		"posting_date": posting_date,
		"withdrawal": withdrawal,
		"deposit": deposit,
		"balance": flt(balance, 2) if balance not in (None, "") else None,
		"reference_no": _text(row.get("reference_no"))[:140],
		"description": _text(row.get("description")),
		"extra": {_text(k): _text(v) for k, v in extra.items() if _text(k) and _text(v)},
	}


@frappe.whitelist()
def get_bank_accounts():
	"""Bank ledgers for the page's selector, with how many lines of each are still Pending."""
	_require_desk_user()
	accounts = frappe.get_all(
		"Account",
		filters={"account_type": "Bank", "is_group": 0, "disabled": 0},
		fields=["name", "account_name", "company"],
		order_by="company, account_name",
	)
	bse = frappe.qb.DocType(DOCTYPE)
	pending = dict(
		frappe.qb.from_(bse)
		.select(bse.bank_account, Count(bse.name))
		.where(bse.status == "Pending")
		.groupby(bse.bank_account)
		.run()
	)
	for a in accounts:
		a.pending = pending.get(a.name, 0)
	return accounts


@frappe.whitelist()
def get_bank_balance(bank_account):
	"""Current ledger balance of the bank (debit - credit, every submitted voucher)."""
	_require_desk_user()
	account = _bank_account(bank_account)
	gle = frappe.qb.DocType("GL Entry")
	balance = (
		frappe.qb.from_(gle)
		.select(Sum(gle.debit) - Sum(gle.credit))
		.where((gle.account == account.name) & (gle.is_cancelled == 0))
		.run()
	)[0][0]
	return flt(balance, 2)


@frappe.whitelist(methods=["POST"])
def read_pdf(content, password=None):
	"""The rows of a PDF statement's tables as a grid of cell text, for the page's column mapping.

	content is the file as base64 (a data: URL is fine). Ruled tables are read as drawn; when none
	of them has a date column, words are placed under the column titles by position (_pdf_text_grid).
	Totals and repeated column titles come through too and are dropped by the page's mapping like
	Excel ones.
	"""
	import base64
	import io

	import pdfplumber
	from pdfminer.pdfdocument import PDFPasswordIncorrect
	from pdfplumber.utils.exceptions import PdfminerException

	_require_desk_user()
	data = base64.b64decode(content.split(",", 1)[-1])
	try:
		with pdfplumber.open(io.BytesIO(data), password=password or "") as pdf:
			grid = _pdf_grid(pdf, {})
			if not any(any("date" in c.lower() for c in row) for row in grid):
				grid = _pdf_text_grid(pdf)
	except PdfminerException as e:
		if e.args and isinstance(e.args[0], PDFPasswordIncorrect):
			frappe.throw(_("Wrong PDF password") if password else _("PDF password required"))
		frappe.throw(_("Could not read the PDF: {0}").format(e))
	if not grid:
		frappe.throw(_("No table found in the PDF (a scanned statement has no text to read)"))
	return grid


def _pdf_grid(pdf, settings):
	grid = []
	for page in pdf.pages:
		for table in page.extract_tables(settings):
			grid.extend([re.sub(r"\s+", " ", c or "").strip() for c in row] for row in table)
	return [row for row in grid if any(row)]


def _pdf_lines(page):
	"""The page's words grouped into printed lines, top to bottom, each line left to right."""
	lines = []
	for w in sorted(page.extract_words(), key=lambda w: (round(w["top"]), w["x0"])):
		if lines and abs(lines[-1][0]["top"] - w["top"]) < 3:
			lines[-1].append(w)
		else:
			lines.append([w])
	return [sorted(line, key=lambda w: w["x0"]) for line in lines]


def _pdf_header_cells(line):
	"""Column titles of a header line: words closer than about a space apart form one title."""
	cells = []
	for w in line:
		if cells and w["x0"] - cells[-1]["x1"] < (w["bottom"] - w["top"]) * 0.6:
			cells[-1].update(x1=w["x1"], text=f"{cells[-1]['text']} {w['text']}")
		else:
			cells.append({"x0": w["x0"], "x1": w["x1"], "text": w["text"]})
	return cells


def _pdf_text_grid(pdf):
	"""Grid of a statement printed without table lines.

	Each page's line holding a "date" title and at least three titles gives the columns (a page
	without one keeps the last page's); every later word goes to the column whose title it overlaps
	most (right-aligned amounts), or else the last title starting left of it (left-aligned text). Lines above the first header (bank address, account details) are left out.
	"""
	grid, cols = [], None
	for page in pdf.pages:
		for line in _pdf_lines(page):
			cells = _pdf_header_cells(line)
			if len(cells) >= 3 and any(re.search(r"date", c["text"], re.I) for c in cells):
				cols = cells
				grid.append([c["text"] for c in cols])
				continue
			if not cols:
				continue
			row = [""] * len(cols)
			for w in line:
				overlap = [min(w["x1"], c["x1"]) - max(w["x0"], c["x0"]) for c in cols]
				best = max(range(len(cols)), key=lambda i: overlap[i])
				if overlap[best] <= 0:
					# Between titles: text columns are left-aligned, so the last title starting to its left
					best = max([i for i, c in enumerate(cols) if c["x0"] <= w["x0"]] or [0])
				row[best] = f"{row[best]} {w['text']}".strip()
			grid.append(row)
	return grid


@frappe.whitelist(methods=["POST"])
def import_statement(bank_account, rows, file_name=None, window=DEFAULT_WINDOW):
	"""Keep each new statement line, skip lines already imported, then match the whole date range."""
	_require_desk_user()
	acc = _bank_account(bank_account)
	if isinstance(rows, str):
		rows = json.loads(rows)

	batch = f"{now_datetime().strftime('%Y-%m-%d %H:%M')} {file_name or ''}".strip()[:140]
	inserted, duplicates, skipped = 0, 0, 0
	dates = []
	seen = {}
	for raw in rows or []:
		row = _clean_row(raw)
		if not row:
			skipped += 1
			continue
		base = tuple(row[k] for k in ("posting_date", "withdrawal", "deposit", "reference_no", "description"))
		seen[base] = seen.get(base, 0) + 1
		key = _dedupe_key(bank_account, row, seen[base])
		dates.append(row["posting_date"])
		if frappe.db.exists(DOCTYPE, {"dedupe_key": key}):
			duplicates += 1
			continue
		frappe.get_doc(
			{
				"doctype": DOCTYPE,
				"bank_account": bank_account,
				"company": acc.company,
				"posting_date": row["posting_date"],
				"reference_no": row["reference_no"],
				"description": row["description"],
				"withdrawal": row["withdrawal"],
				"deposit": row["deposit"],
				"balance": row["balance"],
				"status": "Pending",
				"import_batch": batch,
				"dedupe_key": key,
				"row_data": json.dumps(row["extra"], indent=1, ensure_ascii=False) if row["extra"] else None,
			}
		).insert(ignore_permissions=True)
		inserted += 1

	result = {"inserted": inserted, "duplicates": duplicates, "skipped": skipped}
	if dates:
		result.update(_match(bank_account, min(dates), max(dates), window))
		result.update({"from_date": min(dates), "to_date": max(dates)})
		result["cheques"] = _cheque_hint_count(bank_account, min(dates), max(dates))
	frappe.db.commit()
	return result


@frappe.whitelist()
def get_entries(bank_account, from_date=None, to_date=None, status=None, limit=2000):
	_require_desk_user()
	filters = {"bank_account": bank_account}
	if from_date and to_date:
		filters["posting_date"] = ("between", [from_date, to_date])
	if status:
		filters["status"] = status
	rows = frappe.get_all(
		DOCTYPE,
		filters=filters,
		fields=LIST_FIELDS,
		# newest first, so the limit drops the oldest lines; the page shows them oldest first
		order_by="posting_date desc, creation desc",
		limit_page_length=cint(limit) or 2000,
	)
	# Pending lines that may be a Pending cheque / SI clearing: the best one as a hint
	hints = _cheque_candidates(rows, bank_account)
	for r in rows:
		if r.name in hints:
			r.cheque_hint = hints[r.name][0]["name"]
			r.cheque_count = len(hints[r.name])
	return rows


@frappe.whitelist(methods=["POST"])
def rematch(bank_account, from_date=None, to_date=None, window=DEFAULT_WINDOW):
	"""Re-run matching for the range, e.g. after vouchers were booked elsewhere or cancelled."""
	_require_desk_user()
	_bank_account(bank_account)
	if not (from_date and to_date):
		from_date, to_date = _statement_range(bank_account)
		if not from_date:
			return {"matched": 0, "reopened": 0, "pending": 0}
	result = _match(bank_account, getdate(from_date), getdate(to_date), window)
	result["cheques"] = _cheque_hint_count(bank_account, from_date, to_date)
	frappe.db.commit()
	return result


def _statement_range(bank_account):
	"""(first, last) posting date of the ledger's imported statement lines, (None, None) without any."""
	bse = frappe.qb.DocType(DOCTYPE)
	return (
		frappe.qb.from_(bse)
		.select(Min(bse.posting_date), Max(bse.posting_date))
		.where(bse.bank_account == bank_account)
		.run()[0]
	)


def _claimed(bank_account):
	"""Vouchers a Matched / Posted statement line of the ledger is linked to."""
	return {
		(r.voucher_type, r.voucher_no)
		for r in frappe.get_all(
			DOCTYPE,
			filters={"bank_account": bank_account, "status": ("in", ["Matched", "Posted"])},
			fields=["voucher_type", "voucher_no"],
		)
	}


PARTY_NAME_FIELDS = {"Customer": "customer_name", "Supplier": "supplier_name", "Employee": "employee_name"}


def _voucher_parties(bank_account, items):
	"""{voucher_no: name} of who each voucher is with: a Payment Entry's party (an Internal
	Transfer's other ledger); for a Journal Entry the party of the cheque / SI it clears, else of
	its rows, else its other ledger."""
	parties = {}
	pe_names = [key[1] for key, _, _ in items if key[0] == "Payment Entry"]
	if pe_names:
		for name, party_name, party, paid_from, paid_to in frappe.get_all(
			"Payment Entry",
			filters={"name": ("in", pe_names)},
			fields=["name", "party_name", "party", "paid_from", "paid_to"],
			as_list=True,
		):
			# an Internal Transfer has no party: the ledger on its other side
			parties[name] = party_name or party or (paid_to if paid_from == bank_account else paid_from)
	je_names = [key[1] for key, _, _ in items if key[0] == "Journal Entry"]
	if not je_names:
		return parties
	parties.update(
		frappe.get_all(
			"SSPL Cheque",
			filters={"clearance_entry": ("in", je_names)},
			fields=["clearance_entry", "party_name"],
			as_list=True,
		)
	)
	rows = frappe.get_all(
		"Journal Entry Account",
		filters={"parent": ("in", [n for n in je_names if not parties.get(n)]), "account": ("!=", bank_account)},
		fields=["parent", "account", "party_type", "party"],
		order_by="idx asc",
	)
	names = {}
	for party_type, field in PARTY_NAME_FIELDS.items():
		ids = list({r.party for r in rows if r.party_type == party_type and r.party})
		if ids:
			names.update(
				((party_type, n), label or n)
				for n, label in frappe.get_all(
					party_type, filters={"name": ("in", ids)}, fields=["name", field], as_list=True
				)
			)
	by_je = {}
	for r in rows:
		by_je.setdefault(r.parent, []).append(r)
	for je, je_rows in by_je.items():
		party = next((r for r in je_rows if r.party), None)
		if party:
			parties[je] = names.get((party.party_type, party.party), party.party)
		else:
			parties[je] = ", ".join(dict.fromkeys(r.account for r in je_rows))
	return parties


def _voucher_rows(bank_account, items):
	"""[(key, voucher, extra dict)] from _bank_vouchers as page rows, with who each is with."""
	parties = _voucher_parties(bank_account, items)
	return [
		{
			"voucher_type": key[0],
			"voucher_no": key[1],
			"posting_date": v["posting_date"],
			"amount": abs(v["net"]),
			"side": "deposit" if v["net"] > 0 else "withdrawal",
			"party": parties.get(key[1]),
			"remarks": _text(v["remarks"])[:160],
			**extra,
		}
		for key, v, extra in items
	]


def _bank_vouchers(bank_account, from_date, to_date):
	"""Every submitted voucher touching the bank ledger in the range, netted per voucher:
	{(voucher_type, voucher_no): {posting_date, net, amount, ref, remarks}}."""
	gle = frappe.qb.DocType("GL Entry")
	rows = (
		frappe.qb.from_(gle)
		.select(
			gle.voucher_type,
			gle.voucher_no,
			Max(gle.posting_date).as_("posting_date"),
			Sum(gle.debit).as_("debit"),
			Sum(gle.credit).as_("credit"),
			Max(gle.remarks).as_("remarks"),
		)
		.where(
			(gle.account == bank_account)
			& (gle.is_cancelled == 0)
			& (gle.posting_date >= from_date)
			& (gle.posting_date <= to_date)
		)
		.groupby(gle.voucher_type, gle.voucher_no)
		.run(as_dict=True)
	)
	refs = {}
	for doctype, field in (("Payment Entry", "reference_no"), ("Journal Entry", "cheque_no")):
		names = [r.voucher_no for r in rows if r.voucher_type == doctype]
		if names:
			for name, ref in frappe.get_all(
				doctype, filters={"name": ("in", names)}, fields=["name", field], as_list=True
			):
				refs[(doctype, name)] = ref
	vouchers = {}
	for r in rows:
		net = flt(r.debit, 2) - flt(r.credit, 2)
		if not net:
			continue
		key = (r.voucher_type, r.voucher_no)
		vouchers[key] = {
			"posting_date": getdate(r.posting_date),
			"net": net,
			"ref": _ref_key(refs.get(key)),
			"remarks": r.remarks or "",
			"tokens": _ref_tokens(r.remarks),
		}
	return vouchers


def _reopen_cancelled(bank_account):
	"""Matched / Posted lines whose voucher is no longer submitted go back to Pending."""
	rows = frappe.get_all(
		DOCTYPE,
		filters={"bank_account": bank_account, "status": ("in", ["Matched", "Posted"])},
		fields=["name", "voucher_type", "voucher_no"],
	)
	live = set()
	for doctype in {r.voucher_type for r in rows if r.voucher_type}:
		names = [r.voucher_no for r in rows if r.voucher_type == doctype and r.voucher_no]
		live.update(
			(doctype, n)
			for n in frappe.get_all(doctype, filters={"name": ("in", names), "docstatus": 1}, pluck="name")
		)
	reopened = 0
	for r in rows:
		if (r.voucher_type, r.voucher_no) not in live:
			frappe.db.set_value(
				DOCTYPE,
				r.name,
				{
					"status": "Pending",
					"voucher_type": None,
					"voucher_no": None,
					"match_basis": None,
					"counter_party_type": None,
					"counter_party": None,
				},
			)
			reopened += 1
	return reopened


def _match(bank_account, from_date, to_date, window=DEFAULT_WINDOW):
	"""Link Pending lines in the range to the bank ledger's vouchers, one voucher per line, in three
	passes: this page's marker in the voucher remarks, then the same reference / cheque no within
	REF_WINDOW days, then amount + side with the nearest posting date within window days."""
	window = max(0, cint(window))
	reopened = _reopen_cancelled(bank_account)
	pending = frappe.get_all(
		DOCTYPE,
		filters={
			"bank_account": bank_account,
			"status": "Pending",
			"posting_date": ("between", [from_date, to_date]),
		},
		fields=["name", "posting_date", "withdrawal", "deposit", "reference_no"],
		order_by="posting_date asc, creation asc",
	)
	if not pending:
		return {"matched": 0, "reopened": reopened, "pending": 0}

	span = max(window, REF_WINDOW)
	vouchers = _bank_vouchers(bank_account, add_days(from_date, -span), add_days(to_date, span))
	claimed = _claimed(bank_account)
	free = {k: v for k, v in vouchers.items() if k not in claimed}
	by_net = {}
	for k, v in free.items():
		by_net.setdefault(round(v["net"], 2), []).append(k)
	for p in pending:
		p.net = round(_side(p.withdrawal, p.deposit)[0], 2)
		p.ref = _ref_key(p.reference_no)
		p.posting_date = getdate(p.posting_date)

	found = {}

	def claim(p, key, basis):
		found[p.name] = (key, basis)
		free.pop(key)

	def candidates(p):
		"""Free vouchers with the line's amount on the same side of the bank ledger."""
		return [(k, free[k]) for k in by_net.get(p.net, ()) if k in free]

	def days(p, v):
		return abs((v["posting_date"] - p.posting_date).days)

	for p in pending:
		marker = _marker(p.name)
		key = next((k for k, v in free.items() if marker in v["remarks"]), None)
		if key:
			claim(p, key, "Remark marker")

	for p in pending:
		if p.name in found or len(p.ref) < 4:
			continue
		hits = [
			(days(p, v), k)
			for k, v in candidates(p)
			if days(p, v) <= REF_WINDOW
			and (v["ref"] == p.ref or p.ref in v["tokens"])
		]
		if hits:
			claim(p, min(hits)[1], "Reference no")

	# Nearest dates first across all lines, so a close match is never taken by a far one
	for gap in range(window + 1):
		for p in pending:
			if p.name in found:
				continue
			hits = sorted(k for k, v in candidates(p) if days(p, v) == gap)
			if hits:
				claim(p, hits[0], "Amount + date" if not gap else f"Amount, {gap} day(s) apart")

	for name, ((voucher_type, voucher_no), basis) in found.items():
		frappe.db.set_value(
			DOCTYPE,
			name,
			{
				"status": "Matched",
				"voucher_type": voucher_type,
				"voucher_no": voucher_no,
				"match_basis": basis,
			},
		)
	return {"matched": len(found), "reopened": reopened, "pending": len(pending) - len(found)}


def _cheque_candidates(lines, bank_account):
	"""Pending SSPL Cheques / SIs each Pending line may be the clearing of, best first:
	{line name: [candidate, ...]}. A candidate has the line's direction, company and amount and is
	dated on or before the line: up to CHEQUE_WINDOW days when its cheque no is the line's
	reference (or a word of its narration), REF_WINDOW days on amount alone. Only cheques meant
	for this bank ledger or for none; a cheque no match ranks first, then the nearest date."""
	lines = [line for line in lines if line.status == "Pending"]
	if not lines:
		return {}
	company = frappe.db.get_value("Account", bank_account, "company")
	default_company = frappe.defaults.get_global_default("company")
	dates = [getdate(line.posting_date) for line in lines]
	cheques = frappe.get_all(
		"SSPL Cheque",
		filters={
			"status": "Pending",
			"cheque_date": ("between", [add_days(min(dates), -CHEQUE_WINDOW), max(dates)]),
			"amount": ("in", list({_side(line.withdrawal, line.deposit)[1] for line in lines})),
		},
		fields=[
			"name",
			"company",
			"instrument_type",
			"direction",
			"party_type",
			"party",
			"party_name",
			"cheque_no",
			"cheque_date",
			"bank_name",
			"amount",
			"bank_account",
		],
	)
	cheques = [
		c
		for c in cheques
		if (c.company or default_company) == company and c.bank_account in (None, "", bank_account)
	]
	out = {}
	for line in lines:
		amount = _side(line.withdrawal, line.deposit)[1]
		direction = "Received" if flt(line.deposit) else "Issued"
		ref, tokens = _ref_key(line.reference_no), _ref_tokens(f"{line.reference_no} {line.description}")
		line_date = getdate(line.posting_date)
		found = []
		for c in cheques:
			if c.direction != direction or flt(c.amount, 2) != amount:
				continue
			days = (line_date - getdate(c.cheque_date)).days
			key = _ref_key(c.cheque_no)
			ref_hit = len(key) >= 4 and (key == ref or key in tokens)
			if days < 0 or days > (CHEQUE_WINDOW if ref_hit else REF_WINDOW):
				continue
			basis = "Cheque no" if ref_hit else "Amount"
			found.append(
				(
					(not ref_hit, days),
					{
						"name": c.name,
						"instrument_type": c.instrument_type,
						"party_type": c.party_type,
						"party": c.party,
						"party_name": c.party_name or c.party,
						"cheque_no": c.cheque_no,
						"cheque_date": c.cheque_date,
						"bank_name": c.bank_name,
						"bank_account": c.bank_account,
						"amount": c.amount,
						"basis": f"{basis}, {days} day(s) after cheque date" if days else f"{basis}, same day",
					},
				)
			)
		if found:
			out[line.name] = [c for _, c in sorted(found, key=lambda f: f[0])]
	return out


def _typo_amount(booked, actual):
	"""A booked amount that reads like a mistyped statement amount: a slipped decimal point,
	one wrong digit, two digits swapped, or a rupee of rounding."""
	booked, actual = abs(booked), abs(actual)
	if not booked or not actual or booked == actual:
		return False
	if abs(booked - actual) <= 1 or any(abs(booked * f - actual) < 0.005 for f in (10, 100, 0.1, 0.01)):
		return True
	a, b = f"{booked:.2f}", f"{actual:.2f}"
	if len(a) != len(b):
		return False
	diff = [i for i in range(len(a)) if a[i] != b[i]]
	# one wrong digit past the first (a wrong leading digit is just another amount)
	return (len(diff) == 1 and diff[0] > 0) or (
		len(diff) == 2 and a[diff[0]] == b[diff[1]] and a[diff[1]] == b[diff[0]]
	)


@frappe.whitelist()
def get_ledger_suspects(name, window=DEFAULT_WINDOW):
	"""Bank ledger vouchers no statement line has claimed that look like a wrong booking of this
	Pending line, best first: its reference no with another amount or side, its amount on the
	wrong side, a mistyped amount near its date, or its amount dated beyond the match window."""
	_require_desk_user()
	doc = frappe.get_doc(DOCTYPE, name)
	if doc.status != "Pending":
		return []
	window = max(0, cint(window))
	line_date = getdate(doc.posting_date)
	net = round(_side(doc.withdrawal, doc.deposit)[0], 2)
	ref = _ref_key(doc.reference_no)
	vouchers = _bank_vouchers(
		doc.bank_account, add_days(line_date, -REF_WINDOW), add_days(line_date, REF_WINDOW)
	)
	claimed = _claimed(doc.bank_account)

	def side(amount):
		return "deposit" if amount > 0 else "withdrawal"

	found = []
	for key, v in vouchers.items():
		if key in claimed:
			continue
		days = abs((v["posting_date"] - line_date).days)
		booked = round(v["net"], 2)
		ref_hit = len(ref) >= 4 and (v["ref"] == ref or ref in v["tokens"])
		if booked == net:
			if days <= window:
				reason = (0, "Fits this line: ↻ Re-match links it")
			elif ref_hit:
				reason = (0, f"Same ref no and amount, posted {days} day(s) apart")
			else:
				reason = (3, f"Same amount, posted {days} day(s) apart")
		elif ref_hit and booked == -net:
			reason = (0, f"Same ref no, booked as a {side(booked)} instead of a {side(net)}")
		elif ref_hit:
			reason = (0, f"Same ref no, booked ₹{abs(booked):,.2f} instead of ₹{abs(net):,.2f}")
		elif days > window:
			continue
		elif booked == -net:
			reason = (1, f"Same amount booked as a {side(booked)} instead of a {side(net)}")
		elif (booked > 0) == (net > 0) and _typo_amount(booked, net):
			reason = (2, f"Amount looks mistyped: booked ₹{abs(booked):,.2f} instead of ₹{abs(net):,.2f}")
		else:
			continue
		found.append((reason[0], days, key, v, reason[1]))
	found.sort(key=lambda f: (f[0], f[1]))
	return _voucher_rows(doc.bank_account, [(key, v, {"reason": reason}) for _, _, key, v, reason in found[:10]])


@frappe.whitelist()
def get_ledger_only(bank_account, from_date=None, to_date=None):
	"""Bank ledger vouchers in the statement's date range (the page's dates, else every imported
	line's) that no statement line is linked to: in the books but not in the bank, so a wrong or
	duplicate entry, or one the bank has not cleared yet. Oldest first."""
	_require_desk_user()
	_bank_account(bank_account)
	if not (from_date and to_date):
		from_date, to_date = _statement_range(bank_account)
		if not from_date:
			return []
	claimed = _claimed(bank_account)
	vouchers = _bank_vouchers(bank_account, getdate(from_date), getdate(to_date))
	items = sorted(
		((k, v) for k, v in vouchers.items() if k not in claimed),
		key=lambda kv: (kv[1]["posting_date"], kv[0][1]),
	)
	return _voucher_rows(bank_account, [(k, v, {"ref": v["ref"]}) for k, v in items])


def _cheque_hint_count(bank_account, from_date, to_date):
	"""Pending lines in the range that may be a Pending cheque / SI clearing."""
	lines = frappe.get_all(
		DOCTYPE,
		filters={
			"bank_account": bank_account,
			"status": "Pending",
			"posting_date": ("between", [from_date, to_date]),
		},
		fields=["name", "status", "posting_date", "withdrawal", "deposit", "reference_no", "description"],
	)
	return len(_cheque_candidates(lines, bank_account))


@frappe.whitelist()
def get_cheque_candidates(name):
	"""Pending cheques / SIs the statement line may be the clearing of, best first."""
	_require_desk_user()
	doc = frappe.get_doc(DOCTYPE, name)
	return _cheque_candidates([doc], doc.bank_account).get(name, [])


@frappe.whitelist(methods=["POST"])
def settle_cheque(name, cheque):
	"""Clear a Pending cheque / SI into the bank ledger on the statement date (cheque_api's
	clear_cheque) and post the line against its clearance Journal Entry, in one transaction."""
	_require_desk_user()
	status = frappe.db.get_value(DOCTYPE, name, "status", for_update=True)
	if not status:
		frappe.throw(_("Statement line {0} not found").format(name))
	if status != "Pending":
		frappe.throw(_("Statement line {0} is already {1}").format(name, status))
	frappe.db.get_value("SSPL Cheque", cheque, "status", for_update=True)

	doc = frappe.get_doc(DOCTYPE, name)
	candidates = _cheque_candidates([doc], doc.bank_account).get(name, [])
	match = next((c for c in candidates if c["name"] == cheque), None)
	if not match:
		frappe.throw(
			_("{0} is not a Pending cheque / SI with this line's side, amount and date").format(cheque)
		)

	from ssplbilling.api.cheque_api import clear_cheque

	cleared = clear_cheque(cheque, doc.bank_account, doc.posting_date)
	label = "SI" if match["instrument_type"] == "SI" else "Cheque"
	doc.update(
		{
			"status": "Posted",
			"voucher_type": "Journal Entry",
			"voucher_no": cleared["clearance_entry"],
			"match_basis": f"{label} {cheque} cleared",
			"counter_party_type": match["party_type"],
			"counter_party": match["party"],
		}
	)
	doc.save(ignore_permissions=True)
	frappe.db.commit()
	return {k: doc.get(k) for k in LIST_FIELDS}


def _remarks(doc, extra_remarks=None):
	"""Voucher remarks: the entry marker plus every statement column, so the line can be traced
	from the voucher and re-matched by its marker."""
	parts = [f"Bank statement {_marker(doc.name)} {doc.posting_date}"]
	if doc.description:
		parts.append(doc.description)
	if doc.reference_no:
		parts.append(f"Ref {doc.reference_no}")
	if doc.row_data:
		try:
			parts.extend(f"{k}: {v}" for k, v in json.loads(doc.row_data).items())
		except ValueError:
			pass
	if extra_remarks and extra_remarks.strip():
		parts.append(extra_remarks.strip())
	return " | ".join(parts)


def _cost_center(cost_center, company):
	if cost_center and frappe.db.get_value("Cost Center", cost_center, "company") == company:
		return cost_center
	return frappe.get_cached_value("Company", company, "cost_center")


def _bank_mode_of_payment(bank_account):
	return (
		frappe.db.get_value("Mode of Payment Account", {"default_account": bank_account}, "parent")
		or frappe.db.get_value("Mode of Payment", {"type": "Bank", "enabled": 1}, "name")
		or "Cash"
	)


@frappe.whitelist(methods=["POST"])
def post_entry(name, counter_type, counter, remarks=None, cost_center=None, references=None):
	"""Book one Pending line against the counter ledger, once: the row lock stops a double click
	from booking it twice. A Customer / Supplier / Employee gets a Payment Entry (Receive for a
	deposit, Pay for a withdrawal); an Account a Journal Entry (Contra Entry when it is another
	bank / cash ledger, else Bank Entry). Posted in the bank ledger's company on the statement date.

	references: the party's bills / unlinked entries picked in the page's allocation modal.
	Invoices go in the Payment Entry's references; picked Payment / Journal Entries are
	reconciled against it after submit (a failure there never undoes the posting)."""
	_require_desk_user()
	status = frappe.db.get_value(DOCTYPE, name, "status", for_update=True)
	if not status:
		frappe.throw(_("Statement line {0} not found").format(name))
	if status != "Pending":
		frappe.throw(_("Statement line {0} is already {1}").format(name, status))
	if not counter_type or not counter:
		frappe.throw(_("Select the counter ledger"))
	if isinstance(references, str):
		references = json.loads(references)
	references = references or []

	doc = frappe.get_doc(DOCTYPE, name)
	company = frappe.db.get_value("Account", doc.bank_account, "company")
	cost_center = _cost_center(cost_center, company)
	net, amount = _side(doc.withdrawal, doc.deposit)
	reference_no = doc.reference_no or doc.name
	text = _remarks(doc, remarks)
	if references and counter_type not in PARTY_TYPES:
		frappe.throw(_("Bill references need a Customer / Supplier / Employee counter ledger"))
	if sum(abs(flt(r.get("allocated_amount"))) for r in references) - amount > 0.005:
		frappe.throw(_("Allocated more than the line amount {0}").format(amount))

	reconcile_failed = False
	if counter_type in PARTY_TYPES:
		voucher_type = "Payment Entry"
		voucher_no = _post_payment_entry(
			doc, counter_type, counter, company, cost_center, net, amount, reference_no, text, references
		)
		from ssplbilling.api.cheque_api import _reconcile_entries

		party = frappe._dict(party_type=counter_type, party=counter, company=company, name=doc.name)
		reconcile_failed = not _reconcile_entries(party, voucher_no, references)
	elif counter_type == "Account":
		voucher_type = "Journal Entry"
		voucher_no = _post_journal_entry(doc, counter, company, cost_center, net, amount, reference_no, text)
	else:
		frappe.throw(_("Unknown counter ledger type {0}").format(counter_type))

	doc.update(
		{
			"status": "Posted",
			"voucher_type": voucher_type,
			"voucher_no": voucher_no,
			"match_basis": "Posted here",
			"counter_party_type": counter_type,
			"counter_party": counter,
		}
	)
	doc.save(ignore_permissions=True)
	frappe.db.commit()

	if voucher_type == "Payment Entry":
		try:
			from ssplbilling.api.automatic_entries_api import mirror_standalone_payment_entry

			mirror_standalone_payment_entry(frappe.get_doc("Payment Entry", voucher_no))
			frappe.db.commit()
		except Exception:
			frappe.db.rollback()
			frappe.log_error(frappe.get_traceback(), "Automatic Entries: payment mirror failed")

	result = {k: doc.get(k) for k in LIST_FIELDS}
	if reconcile_failed:
		result["reconcile_failed"] = 1
	return result


def _post_payment_entry(
	doc, party_type, party, company, cost_center, net, amount, reference_no, text, references=None
):
	from ssplbilling.api.cheque_api import RECONCILE_DOCTYPES
	from ssplbilling.api.paymentv2_api import _insert_payment_entry_with_retry

	return _insert_payment_entry_with_retry(
		{
			"payment_type": "Receive" if net > 0 else "Pay",
			"party_type": party_type,
			"party": party,
			"amount": amount,
			"mop_account": doc.bank_account,
			"mode_of_payment": _bank_mode_of_payment(doc.bank_account),
			"reference_no": reference_no,
			"reference_date": doc.posting_date,
			"posting_date": doc.posting_date,
			"company": company,
			"cost_center": cost_center,
			"remarks": text,
			# keeps these remarks instead of ERPNext's generated "Amount INR ... received from ..."
			"Custom Remarks": 1,
			# Payment / Journal Entry picks are reconciled after submit, not referenced
			"references": [
				r for r in references or [] if r.get("reference_doctype") not in RECONCILE_DOCTYPES
			],
		}
	)


def _post_journal_entry(doc, account, company, cost_center, net, amount, reference_no, text):
	acc = frappe.db.get_value(
		"Account", account, ["company", "account_type", "is_group", "disabled"], as_dict=True
	)
	if not acc or acc.is_group or acc.disabled:
		frappe.throw(_("{0} is not a ledger that can be posted to").format(account))
	if acc.company != company:
		frappe.throw(_("{0} belongs to {1}, the bank ledger to {2}").format(account, acc.company, company))
	if account == doc.bank_account:
		frappe.throw(_("Counter ledger must differ from the bank ledger"))
	if acc.account_type in ("Receivable", "Payable"):
		frappe.throw(
			_("{0} needs a party: pick the Customer / Supplier instead of the account").format(account)
		)

	je = frappe.new_doc("Journal Entry")
	je.voucher_type = "Contra Entry" if acc.account_type in ("Bank", "Cash") else "Bank Entry"
	je.company = company
	je.posting_date = doc.posting_date
	je.cheque_no = reference_no
	je.cheque_date = doc.posting_date
	je.user_remark = text
	bank_debit = amount if net > 0 else 0
	je.append(
		"accounts",
		{
			"account": doc.bank_account,
			"debit_in_account_currency": bank_debit,
			"credit_in_account_currency": amount - bank_debit,
			"cost_center": cost_center,
			# GL Entry remarks come from the row's user remark, which is what matching reads
			"user_remark": text,
		},
	)
	je.append(
		"accounts",
		{
			"account": account,
			"debit_in_account_currency": amount - bank_debit,
			"credit_in_account_currency": bank_debit,
			"cost_center": cost_center,
			"user_remark": text,
		},
	)
	je.insert()
	je.submit()
	return je.name


def _set_status(name, allowed_from, to, clear_voucher=False):
	status = frappe.db.get_value(DOCTYPE, name, "status", for_update=True)
	if status not in allowed_from:
		frappe.throw(_("Statement line {0} is {1}").format(name, status))
	values = {"status": to}
	if clear_voucher:
		values.update({"voucher_type": None, "voucher_no": None, "match_basis": None})
	frappe.db.set_value(DOCTYPE, name, values)
	frappe.db.commit()
	return frappe.db.get_value(DOCTYPE, name, LIST_FIELDS, as_dict=True)


@frappe.whitelist(methods=["POST"])
def set_ignored(name, ignored=1):
	"""Ignore a Pending line (nothing to book, e.g. booked in another ledger) or bring it back."""
	_require_desk_user()
	if cint(ignored):
		return _set_status(name, ("Pending",), "Ignored")
	return _set_status(name, ("Ignored",), "Pending")


@frappe.whitelist(methods=["POST"])
def unmatch(name):
	"""Send a wrongly matched line back to Pending; its voucher becomes free for other lines."""
	_require_desk_user()
	return _set_status(name, ("Matched",), "Pending", clear_voucher=True)


@frappe.whitelist(methods=["POST"])
def delete_entries(names):
	"""Delete Pending / Ignored lines (e.g. a wrong upload). Matched / Posted lines are kept."""
	_require_desk_user()
	if isinstance(names, str):
		names = json.loads(names)
	deleted = []
	for name in names or []:
		if frappe.db.get_value(DOCTYPE, name, "status", for_update=True) in ("Pending", "Ignored"):
			frappe.delete_doc(DOCTYPE, name, ignore_permissions=True)
			deleted.append(name)
	frappe.db.commit()
	return {"deleted": deleted}


@frappe.whitelist(methods=["POST"])
def cancel_ledger_entry(bank_account, voucher_type, voucher_no):
	"""Cancel a bank ledger voucher no statement line is linked to (a wrong or duplicate entry),
	under the user's own cancel permission. A cheque / SI clearance goes back to Pending with its
	cheque, and an auto-pay SI turns Manual so the daily run does not book it again."""
	_require_desk_user()
	_bank_account(bank_account)
	if voucher_type not in ("Payment Entry", "Journal Entry"):
		frappe.throw(_("Only a Payment Entry or Journal Entry can be cancelled here"))
	if (voucher_type, voucher_no) in _claimed(bank_account):
		frappe.throw(_("{0} is linked to a statement line: unmatch it first").format(voucher_no))
	if not frappe.db.exists(
		"GL Entry",
		{"voucher_type": voucher_type, "voucher_no": voucher_no, "account": bank_account, "is_cancelled": 0},
	):
		frappe.throw(_("{0} is not a live entry in {1}").format(voucher_no, bank_account))

	doc = frappe.get_doc(voucher_type, voucher_no)
	doc.cancel()

	result = {"voucher_type": voucher_type, "voucher_no": voucher_no, "cheque": None}
	if voucher_type == "Journal Entry":
		cheque = frappe.db.get_value(
			"SSPL Cheque",
			{"clearance_entry": voucher_no, "status": "Cleared"},
			["name", "instrument_type", "auto_pay"],
			as_dict=True,
		)
		if cheque:
			values = {"status": "Pending", "clearance_entry": None, "clearance_date": None}
			if cheque.instrument_type == "SI" and cheque.auto_pay:
				values["auto_pay"] = 0
			frappe.db.set_value("SSPL Cheque", cheque.name, values)
			result["cheque"] = cheque.name
			result["si_set_manual"] = bool(values.get("auto_pay") == 0)
	frappe.db.commit()
	return result
