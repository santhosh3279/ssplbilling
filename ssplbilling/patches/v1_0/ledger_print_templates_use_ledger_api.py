import re

import frappe

# The party-ledger Print Templates (document_type empty, document_name "<party>||<from>||...")
# ran their own SQL on `tabGL Entry`: raw GL rows instead of the consolidated-by-voucher rows of
# the General Ledger page, and no company filter. Their data block becomes one call to
# get_ledger_for_print, the page's own engine; the layout below it is left alone.

TEMPLATE_FIELDS = ("template_content", "custom_pdf_template")

# From the `if party_type == 'Account'` tag through the `set opening_balance = ...` tag.
DATA_BLOCK = re.compile(
	r"\{%(?P<ws>-?)\s*if party_type == 'Account'\s*-?%\}.*?"
	r"\{%-?\s*set opening_balance = \(ob\[0\]\.d or 0\) - \(ob\[0\]\.c or 0\)\s*-?%\}",
	re.S,
)


def replacement(ws):
	tag = "{%" + ws + " {} " + ws + "%}"
	lines = [
		"set L = get_ledger_for_print(document_name)",
		"set entries = L.entries",
		"set opening_balance = L.opening_balance",
		"set party_label = L.label",
		"set from_date = L.from_date",
		"set to_date = L.to_date",
	]
	return "\n".join(tag.replace("{}", line) for line in lines)


# A consolidated voucher row can carry both a debit and a credit. The PDF and thermal layouts
# print it as a Dr line then a Cr line, but both lines showed the balance after the credit:
# the Dr line now shows the balance before the credit (`bal + credit`).
PDF_DEBIT_BALANCE = re.compile(r'("credit":\s*None,\s*"balance":\s*)rns\.bal(?!\s*\+)')
THERMAL_DEBIT_BALANCE = re.compile(
	r"(format\(e\.debit\) \}\}\[R\]Bal: )"
	r"\{\{ '\{:,\.2f\}'\.format\(ns\.bal \| abs\) \}\} \{\{ 'Dr' if ns\.bal >= 0 else 'Cr' \}\}"
)
THERMAL_DEBIT_BALANCE_NEW = (
	r"\1{{ '{:,.2f}'.format((ns.bal + (e.credit or 0)) | abs) }} "
	r"{{ 'Dr' if ns.bal + (e.credit or 0) >= 0 else 'Cr' }}"
)


def rewrite(text):
	if not text:
		return text
	if "tabGL Entry" in text:
		text = DATA_BLOCK.sub(lambda m: replacement(m.group("ws")), text, count=1)
	if "get_ledger_for_print" in text:
		text = PDF_DEBIT_BALANCE.sub(r"\1rns.bal + (e.credit or 0)", text)
		text = THERMAL_DEBIT_BALANCE.sub(THERMAL_DEBIT_BALANCE_NEW, text)
	return text


def execute():
	if not frappe.db.exists("DocType", "Print Template"):
		return
	names = [
		t.name
		for t in frappe.get_all("Print Template", fields=["name", "document_type"])
		if not t.document_type
	]
	for name in names:
		values = frappe.db.get_value("Print Template", name, list(TEMPLATE_FIELDS), as_dict=True)
		changed = {}
		for field in TEMPLATE_FIELDS:
			new = rewrite(values.get(field))
			if new != values.get(field):
				changed[field] = new
		if changed:
			frappe.db.set_value("Print Template", name, changed, update_modified=False)
