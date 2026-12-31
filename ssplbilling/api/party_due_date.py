"""Clears a party's Payment Due Date (custom_payment_due_date) once its balance is paid.

GL Entries are collected per transaction and checked once after commit: part-way through a voucher
the balance can touch zero without being paid (an invoice and its payment post separate rows), and
a failure here must never stop the payment itself.
"""

import frappe
from frappe.utils import flt

PARTY_TYPES = ("Customer", "Supplier", "Employee")
# Same cut-off as get_outstanding_customers_report: anything smaller is not listed as outstanding
SETTLED_BELOW = 0.005


def on_gl_entry(doc, method=None):
	if doc.party_type not in PARTY_TYPES or not doc.party:
		return
	pending = getattr(frappe.local, "_sspl_due_date_pending", None)
	if pending is None:
		pending = frappe.local._sspl_due_date_pending = {}
		frappe.db.after_commit.add(_flush)
		frappe.db.after_rollback.add(_discard)
	# A repost replaces rows already counted in the balance, so it is no change to it
	change = 0 if doc.flags.from_repost else flt(doc.debit) - flt(doc.credit)
	key = (doc.party_type, doc.party)
	pending[key] = pending.get(key, 0) + change


def _discard():
	frappe.local._sspl_due_date_pending = None


def _flush():
	pending = getattr(frappe.local, "_sspl_due_date_pending", None)
	frappe.local._sspl_due_date_pending = None
	cleared = False
	for (party_type, party), change in (pending or {}).items():
		try:
			cleared = _clear_if_paid(party_type, party, change) or cleared
		except Exception:
			frappe.log_error(title=f"Could not clear due date of {party_type} {party}")
			cleared = True
	if cleared:
		# The voucher is already committed; this is a small transaction of its own
		frappe.db.commit()


def _clear_if_paid(party_type, party, change):
	"""Clear the date when the balance is now nil, or went past nil to the other side (overpaid).
	The balance is taken over all companies, as the party has one date for all of them."""
	if not frappe.db.get_value(party_type, party, "custom_payment_due_date"):
		return False
	debit, credit = frappe.get_all(
		"GL Entry",
		filters={"party_type": party_type, "party": party, "is_cancelled": 0},
		fields=[{"SUM": "debit"}, {"SUM": "credit"}],
		as_list=True,
	)[0]
	balance = flt(debit) - flt(credit)
	before = balance - change
	overpaid = abs(before) > SETTLED_BELOW and before * balance < 0
	if abs(balance) > SETTLED_BELOW and not overpaid:
		return False
	frappe.db.set_value(party_type, party, "custom_payment_due_date", None)
	return True
