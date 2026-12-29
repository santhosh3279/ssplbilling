"""Cheque register — Option A clearing-account flow.

Received cheque : Dr Cheques in Hand  / Cr Debtors   (Payment Entry, on handover)
                  Dr Bank             / Cr Cheques in Hand (Journal Entry, on clearance)
Issued cheque   : Dr Creditors        / Cr Cheques Issued  (Payment Entry, on handover)
                  Dr Cheques Issued   / Cr Bank            (Journal Entry, on clearance)

The bank ledger is only touched by the clearance Journal Entry, on the date
the cheque is actually processed at the bank.

Standing Instructions (instrument_type "SI") use the same flow, but carry their
bank account from creation and are cleared automatically on their due date
(cheque_date) by process_due_standing_instructions().
"""

import json

import frappe

RECEIVED_ACCOUNT = "Cheques in Hand"
ISSUED_ACCOUNT = "Cheques Issued"
NO_BANK = "__none__"  # bank filter value: cheques with no bank account chosen yet
RECONCILE_DOCTYPES = ("Payment Entry", "Journal Entry")


def _company(company=None):
    return company or frappe.defaults.get_global_default("company")


def _get_or_create_clearing_account(direction, company=None):
    """Return the clearing account for the direction, creating it on first use."""
    company = _company(company)
    account_name = RECEIVED_ACCOUNT if direction == "Received" else ISSUED_ACCOUNT
    root_type = "Asset" if direction == "Received" else "Liability"

    existing = frappe.db.get_value("Account", {"account_name": account_name, "company": company})
    if existing:
        return existing

    parent_label = "Current Assets" if root_type == "Asset" else "Current Liabilities"
    parent = frappe.db.get_value(
        "Account", {"account_name": parent_label, "company": company, "is_group": 1}
    )
    if not parent:
        parent = frappe.db.get_value(
            "Account",
            {"root_type": root_type, "company": company, "is_group": 1},
            order_by="lft asc",
        )
    if not parent:
        frappe.throw(f"Could not find a parent account to create '{account_name}' under")

    acc = frappe.get_doc(
        {
            "doctype": "Account",
            "account_name": account_name,
            "parent_account": parent,
            "company": company,
            "root_type": root_type,
            # account_type Bank so Payment Entry accepts it as paid_from/paid_to
            "account_type": "Bank",
            "is_group": 0,
        }
    )
    acc.insert(ignore_permissions=True)
    return acc.name


def _make_payment_entry(cheque, references, posting_date):
    """Party ↔ clearing account Payment Entry created when the cheque changes hands."""
    from erpnext.accounts.party import get_party_account

    company = cheque.company or _company()
    clearing = _get_or_create_clearing_account(cheque.direction, company)
    party_account = get_party_account(cheque.party_type, cheque.party, company)

    pe = frappe.new_doc("Payment Entry")
    pe.company = company
    pe.payment_type = "Receive" if cheque.direction == "Received" else "Pay"
    pe.party_type = cheque.party_type
    pe.party = cheque.party
    pe.posting_date = posting_date
    pe.paid_amount = cheque.amount
    pe.received_amount = cheque.amount
    # SI ref no is optional; bank-type entries still need a reference, so use the SI's own name
    pe.reference_no = cheque.cheque_no or cheque.name
    pe.reference_date = cheque.cheque_date
    pe.paid_from_account_currency = "INR"
    pe.paid_to_account_currency = "INR"
    pe.source_exchange_rate = 1.0
    pe.target_exchange_rate = 1.0
    if frappe.db.exists("Mode of Payment", "Cheque"):
        pe.mode_of_payment = "Cheque"

    if cheque.direction == "Received":
        pe.paid_from = party_account
        pe.paid_to = clearing
    else:
        pe.paid_from = clearing
        pe.paid_to = party_account

    label = "Standing Instruction" if cheque.instrument_type == "SI" else "Cheque"
    ref = f" {cheque.cheque_no}" if cheque.cheque_no else ""
    pe.remarks = f"{label}{ref} {cheque.direction.lower()} — {cheque.name}"

    # Only invoices go in the Payment Entry's references; picked unlinked Payment / Journal
    # Entries are reconciled against it after submit (see _reconcile_entries).
    for ref in references:
        if ref.get("reference_doctype") in RECONCILE_DOCTYPES:
            continue
        pe.append(
            "references",
            {
                "reference_doctype": ref.get("reference_doctype"),
                "reference_name": ref.get("reference_name"),
                "total_amount": float(ref.get("total_amount") or 0),
                "outstanding_amount": float(ref.get("outstanding_amount") or 0),
                "allocated_amount": float(ref.get("allocated_amount") or 0),
            },
        )

    pe.insert()
    pe.submit()
    return pe


def _reconcile_entries(cheque, pe_name, references):
    """Reconcile the unlinked Payment / Journal Entries picked in the allocation modal against
    the new Payment Entry. A failure is logged and never undoes the cheque.
    Returns True when nothing failed."""
    from ssplbilling.api.reconcile_api import post_reconciliation

    picked = [r for r in references if r.get("reference_doctype") in RECONCILE_DOCTYPES]
    if not picked:
        return True
    unallocated = frappe.utils.flt(frappe.db.get_value("Payment Entry", pe_name, "unallocated_amount"), 2)
    if unallocated <= 0:
        return False
    cross = [
        {
            "payment_type": "Payment Entry",
            "payment_name": pe_name,
            "reference_row": None,
            "invoice_type": r["reference_doctype"],
            "invoice_name": r["reference_name"],
            "amount": abs(frappe.utils.flt(r.get("allocated_amount"))),
            "unreconciled_amount": unallocated,
        }
        for r in picked
    ]
    frappe.db.savepoint("cheque_reconcile")
    try:
        post_reconciliation(cheque.party_type, cheque.party, json.dumps(cross), company=cheque.company)
        return True
    except Exception:
        frappe.db.rollback(save_point="cheque_reconcile")
        frappe.log_error(title=f"Cheque {cheque.name}: reconciliation failed", message=frappe.get_traceback())
        return False


@frappe.whitelist()
def create_cheque(data=None, **kwargs):
    """Register a cheque and post the party ↔ clearing-account Payment Entry."""
    if not data:
        data = frappe.form_dict.get("data") or dict(frappe.form_dict)
    if isinstance(data, str):
        data = json.loads(data)

    direction = data.get("direction")
    if direction not in ("Received", "Issued"):
        frappe.throw("direction must be 'Received' or 'Issued'")

    party_type = data.get("party_type") or ("Customer" if direction == "Received" else "Supplier")
    party = data.get("party")
    amount = float(data.get("amount") or 0)
    cheque_no = (data.get("cheque_no") or "").strip()
    cheque_date = data.get("cheque_date")

    if not party:
        frappe.throw("party is required")
    if amount <= 0:
        frappe.throw("amount must be greater than zero")
    if not cheque_date:
        frappe.throw("cheque_date is required")

    instrument_type = data.get("instrument_type") or "Cheque"
    if instrument_type not in ("Cheque", "SI"):
        frappe.throw("instrument_type must be 'Cheque' or 'SI'")
    bank_account = data.get("bank_account") or None
    auto_pay = 0 if str(data.get("auto_pay", 1)).lower() in ("0", "false") else 1
    if instrument_type == "Cheque" and not cheque_no:
        frappe.throw("cheque_no is required")
    if instrument_type == "SI" and not bank_account:
        frappe.throw("bank_account is required for a Standing Instruction")

    posting_date = frappe.utils.today()
    if party_type == "Customer":
        party_name_field = "customer_name"
    elif party_type == "Supplier":
        party_name_field = "supplier_name"
    elif party_type == "Employee":
        party_name_field = "employee_name"
    else:
        party_name_field = "name"
    party_name = frappe.db.get_value(party_type, party, party_name_field) or party
    company = data.get("company") or _company()

    cheque = frappe.get_doc(
        {
            "doctype": "SSPL Cheque",
            "company": company,
            "instrument_type": instrument_type,
            "auto_pay": auto_pay if instrument_type == "SI" else 0,
            "direction": direction,
            "party_type": party_type,
            "party": party,
            "party_name": party_name,
            "cheque_no": cheque_no,
            "cheque_date": cheque_date,
            "bank_name": data.get("bank_name") or "",
            "amount": amount,
            "status": "Pending",
            "remarks": data.get("remarks") or "",
            # SI: the paying bank; Cheque: optional deposit / issuing bank, prefilled on settle
            "bank_account": bank_account,
        }
    ).insert()

    references = data.get("references") or []
    if isinstance(references, str):
        references = json.loads(references)
    pe = _make_payment_entry(cheque, references, posting_date)
    cheque.db_set("payment_entry", pe.name)

    result = {"cheque": cheque.name, "si_no": cheque.si_no, "payment_entry": pe.name}
    if not _reconcile_entries(cheque, pe.name, references):
        result["reconcile_failed"] = 1

    # An auto-pay SI already due is paid now; later ones wait for the daily scheduler.
    if instrument_type == "SI" and auto_pay and frappe.utils.getdate(cheque_date) <= frappe.utils.getdate():
        cleared = clear_cheque(cheque.name, bank_account, cheque_date)
        result["status"] = cleared["status"]
        result["clearance_entry"] = cleared["clearance_entry"]

    return result


def _bank_filter(bank_account):
    """Filter value for our bank account; NO_BANK selects cheques without one."""
    return ["is", "not set"] if bank_account == NO_BANK else bank_account


@frappe.whitelist()
def get_cheques(
    status="Pending", direction="All", party=None, company=None, limit=200, bank_account=None,
    from_date=None, to_date=None,
):
    """List cheques for the register, plus pending totals for the summary cards.

    bank_account limits both the list and the totals to one of our banks.
    from_date / to_date (either may be blank) limit only the list, by cheque date.
    """
    filters = {}
    if from_date and to_date:
        filters["cheque_date"] = ["between", [from_date, to_date]]
    elif from_date:
        filters["cheque_date"] = [">=", from_date]
    elif to_date:
        filters["cheque_date"] = ["<=", to_date]

    if status == "Today":
        filters["status"] = "Pending"
        # Due by today, narrowed further by the date range when one is given
        today = frappe.utils.today()
        due_by = min(to_date, today) if to_date else today
        filters["cheque_date"] = ["between", [from_date, due_by]] if from_date else ["<=", due_by]
    elif status and status != "All":
        filters["status"] = status
    if direction and direction != "All":
        filters["direction"] = direction
    if party:
        filters["party"] = party
    if company:
        filters["company"] = company
    if bank_account:
        filters["bank_account"] = _bank_filter(bank_account)

    rows = frappe.get_all(
        "SSPL Cheque",
        filters=filters,
        fields=[
            "name", "instrument_type", "si_no", "auto_pay", "direction", "status",
            "party_type", "party", "party_name", "cheque_no", "cheque_date", "bank_name", "amount",
            "payment_entry", "clearance_entry", "clearance_date", "bank_account",
            "remarks", "creation",
        ],
        order_by="cheque_date desc, creation desc",
        limit=int(limit),
    )

    # Total row for a chosen date range: covers every matching cheque, not only the rows within limit
    range_total = None
    if from_date or to_date:
        range_total = {"received_total": 0.0, "issued_total": 0.0, "count": 0}
        for c in frappe.get_all("SSPL Cheque", filters=filters, fields=["direction", "amount"], limit=0):
            key = "received_total" if c.direction == "Received" else "issued_total"
            range_total[key] += float(c.amount or 0)
            range_total["count"] += 1

    bank_condition = ""
    if bank_account == NO_BANK:
        bank_condition = " AND IFNULL(bank_account, '') = ''"
    elif bank_account:
        bank_condition = " AND bank_account = %(bank_account)s"

    summary = {"received_total": 0.0, "received_count": 0, "issued_total": 0.0, "issued_count": 0}
    
    pending_query = "SELECT direction, SUM(amount) AS total, COUNT(*) AS cnt FROM `tabSSPL Cheque` WHERE status = 'Pending'"
    pending_query += bank_condition
    pending_args = {"bank_account": bank_account}
    if company:
        pending_query += " AND company = %(company)s"
        pending_args["company"] = company
    pending_query += " GROUP BY direction"
    
    pending = frappe.db.sql(pending_query, pending_args, as_dict=True)
    for p in pending:
        key = "received" if p.direction == "Received" else "issued"
        summary[f"{key}_total"] = float(p.total or 0)
        summary[f"{key}_count"] = int(p.cnt or 0)

    # Cheques due today (Pending and cheque_date <= today), split by direction:
    # due_today_* = issued, received_due_today_* = received (shown in brackets)
    due_today_query = (
        "SELECT direction, SUM(amount) AS total, COUNT(*) AS cnt FROM `tabSSPL Cheque` "
        "WHERE status = 'Pending' AND cheque_date <= %(today)s"
    )
    due_today_query += bank_condition
    due_today_args = {"today": frappe.utils.today(), "bank_account": bank_account}
    if company:
        due_today_query += " AND company = %(company)s"
        due_today_args["company"] = company
    due_today_query += " GROUP BY direction"

    summary.update(
        {"due_today_total": 0.0, "due_today_count": 0, "received_due_today_total": 0.0, "received_due_today_count": 0}
    )
    for d in frappe.db.sql(due_today_query, due_today_args, as_dict=True):
        prefix = "received_due_today" if d.direction == "Received" else "due_today"
        summary[f"{prefix}_total"] = float(d.total or 0)
        summary[f"{prefix}_count"] = int(d.cnt or 0)

    # Our bank accounts used on any cheque / SI, for the bank balance dropdown
    bank_filters = {"bank_account": ["is", "set"]}
    if company:
        bank_filters["company"] = company
    banks = frappe.get_all(
        "SSPL Cheque", filters=bank_filters, pluck="bank_account", distinct=True, order_by="bank_account asc"
    )

    return {"range_total": range_total, "cheques": rows, "summary": summary, "banks": banks}


@frappe.whitelist()
def clear_cheque(name, bank_account, clearance_date=None):
    """Settle a pending cheque: move it from the clearing account into the bank ledger."""
    doc = frappe.get_doc("SSPL Cheque", name)
    if doc.status != "Pending":
        frappe.throw(f"Cheque {name} is {doc.status}; only Pending cheques can be cleared")
    if not bank_account:
        frappe.throw("bank_account is required")

    clearance_date = clearance_date or frappe.utils.today()
    if frappe.utils.getdate(clearance_date) < frappe.utils.getdate(doc.cheque_date):
        frappe.throw(f"Clearance date cannot be before the cheque date ({doc.cheque_date})")

    company = doc.company or _company()
    clearing = _get_or_create_clearing_account(doc.direction, company)

    je = frappe.new_doc("Journal Entry")
    je.voucher_type = "Bank Entry"
    je.company = company
    je.posting_date = clearance_date
    je.cheque_no = doc.cheque_no or doc.name
    je.cheque_date = doc.cheque_date
    label = "Standing Instruction" if doc.instrument_type == "SI" else "Cheque"
    ref = f" {doc.cheque_no}" if doc.cheque_no else ""
    je.user_remark = f"{label}{ref} ({doc.party_name or doc.party}) cleared — {doc.name}"

    if doc.direction == "Received":
        je.append("accounts", {"account": bank_account, "debit_in_account_currency": doc.amount})
        je.append("accounts", {"account": clearing, "credit_in_account_currency": doc.amount})
    else:
        je.append("accounts", {"account": clearing, "debit_in_account_currency": doc.amount})
        je.append("accounts", {"account": bank_account, "credit_in_account_currency": doc.amount})

    je.insert()
    je.submit()

    # Update the linked Payment Entry posting date to the clearance date
    if doc.payment_entry:
        frappe.db.set_value("Payment Entry", doc.payment_entry, "posting_date", clearance_date)
        frappe.db.sql(
            "UPDATE `tabGL Entry` SET posting_date = %s WHERE voucher_type = 'Payment Entry' AND voucher_no = %s",
            (clearance_date, doc.payment_entry),
        )
        frappe.db.sql(
            "UPDATE `tabPayment Ledger Entry` SET posting_date = %s WHERE voucher_type = 'Payment Entry' AND voucher_no = %s",
            (clearance_date, doc.payment_entry),
        )

    doc.db_set("clearance_entry", je.name)
    doc.db_set("clearance_date", clearance_date)
    doc.db_set("bank_account", bank_account)
    doc.db_set("status", "Cleared")

    return {"cheque": doc.name, "status": "Cleared", "clearance_entry": je.name}


def process_due_standing_instructions():
    """Daily scheduler: pay every pending auto-pay SI whose due date has arrived, posted on its due date."""
    due = frappe.get_all(
        "SSPL Cheque",
        filters={
            "instrument_type": "SI",
            "auto_pay": 1,
            "status": "Pending",
            "cheque_date": ["<=", frappe.utils.today()],
        },
        fields=["name", "bank_account", "cheque_date"],
        order_by="cheque_date asc",
    )
    for row in due:
        try:
            if not row.bank_account:
                frappe.throw(f"Standing Instruction {row.name} has no bank account")
            clear_cheque(row.name, row.bank_account, row.cheque_date)
            frappe.db.commit()
        except Exception:
            frappe.db.rollback()
            frappe.log_error(title=f"Standing Instruction {row.name} auto-pay failed")


@frappe.whitelist()
def set_si_auto_pay(name, auto_pay):
    """Switch a pending SI between Auto (scheduler pays it) and Manual (settled like a cheque).

    Switching to Auto when the due date has already arrived pays it now.
    """
    doc = frappe.get_doc("SSPL Cheque", name)
    if doc.instrument_type != "SI":
        frappe.throw(f"{name} is not a Standing Instruction")
    if doc.status != "Pending":
        frappe.throw(f"Standing Instruction {name} is {doc.status}; only Pending ones can be changed")

    auto_pay = 0 if str(auto_pay).lower() in ("0", "false") else 1
    doc.db_set("auto_pay", auto_pay)

    result = {"cheque": doc.name, "auto_pay": auto_pay, "status": doc.status}
    if auto_pay and frappe.utils.getdate(doc.cheque_date) <= frappe.utils.getdate():
        if not doc.bank_account:
            frappe.throw(f"Standing Instruction {name} has no bank account")
        cleared = clear_cheque(doc.name, doc.bank_account, doc.cheque_date)
        result["status"] = cleared["status"]
        result["clearance_entry"] = cleared["clearance_entry"]
    return result


def _revert_pending_cheque(name, new_status):
    """Cancel the handover Payment Entry (restores party outstanding) and set final status."""
    doc = frappe.get_doc("SSPL Cheque", name)
    if doc.status != "Pending":
        frappe.throw(f"Cheque {name} is {doc.status}; only Pending cheques can be marked {new_status}")

    if doc.payment_entry:
        pe = frappe.get_doc("Payment Entry", doc.payment_entry)
        if pe.docstatus == 1:
            pe.cancel()

    doc.db_set("status", new_status)
    return {"cheque": doc.name, "status": new_status}


@frappe.whitelist()
def bounce_cheque(name):
    return _revert_pending_cheque(name, "Bounced")


@frappe.whitelist()
def cancel_cheque(name):
    return _revert_pending_cheque(name, "Cancelled")


@frappe.whitelist()
def get_bank_accounts():
    """Bank/Cash accounts for the settle dialog, excluding the two clearing accounts."""
    return frappe.get_all(
        "Account",
        filters={
            "company": _company(),
            "is_group": 0,
            "disabled": 0,
            "account_type": ["in", ["Bank", "Cash"]],
            "account_name": ["not in", [RECEIVED_ACCOUNT, ISSUED_ACCOUNT]],
        },
        fields=["name", "account_name", "account_type"],
        order_by="account_type asc, name asc",
    )


@frappe.whitelist()
def get_cheque_parties(status=None, company=None, bank_account=None):
    """Return list of unique parties that have registered cheques, optionally filtered by status and bank."""
    filters = {}
    if bank_account:
        filters["bank_account"] = _bank_filter(bank_account)
    if company:
        filters["company"] = company

    if status == "Today":
        filters["status"] = "Pending"
        filters["cheque_date"] = frappe.utils.today()
    elif status and status != "All":
        filters["status"] = status

    res = frappe.get_all(
        "SSPL Cheque",
        filters=filters,
        fields=["party", "party_name"],
        order_by="party_name asc",
    )

    seen = set()
    unique = []
    for r in res:
        if r.party and r.party not in seen:
            seen.add(r.party)
            unique.append(r)
    return unique
