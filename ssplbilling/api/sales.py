import frappe
import json
import re
from erpnext.controllers.accounts_controller import get_taxes_and_charges as _erpnext_tax_rows
from india_compliance.gst_india.constants import STATE_NUMBERS

@frappe.whitelist()
def get_sales_invoices(query="", limit=100, posting_date=None, naming_series=None, draft_only=False, company=None):
    """List Sales Invoices for the sidebar bill panel."""
    draft_only = frappe.parse_json(draft_only)

    filters = [["docstatus", "!=", 2]]
    if company:
        filters.append(["company", "=", company])

    # posting_date "all" lists every date (the Sales Invoice panel's All dates view)
    if not query and not draft_only and posting_date != "all":
        filters.append(["posting_date", "=", posting_date or frappe.utils.today()])

    if draft_only:
        filters.append(["docstatus", "=", 0])

    if naming_series:
        if isinstance(naming_series, str) and "," in naming_series:
            naming_series = [s.strip() for s in naming_series.split(",") if s.strip()]
        
        if isinstance(naming_series, (list, tuple)):
            filters.append(["naming_series", "in", naming_series])
        else:
            filters.append(["naming_series", "=", naming_series])

    or_filters = []
    if query:
        flexible_query = "%" + "%".join(re.findall(r'[A-Za-z]+|\d+', query)) + "%"
        or_filters = [
            ["name", "like", flexible_query],
            ["customer_name", "like", f"%{query}%"],
            ["custom_customer_name", "like", f"%{query}%"]
        ]

    def fetch(extra_filters, cap, order_by="posting_date desc, name desc"):
        return frappe.get_all(
            "Sales Invoice",
            filters=filters + extra_filters,
            or_filters=or_filters,
            fields=["name", "customer", "customer_name", "posting_date", "grand_total", "rounded_total", "outstanding_amount", "status", "modified", "creation", "docstatus", "custom_customer_name", "mop", "company"],
            limit=cap,
            order_by=order_by,
        )

    if posting_date == "all" and not query:
        # All dates view: every draft (by date, newest created first), then every submitted bill of
        # today, then the latest `limit` submitted bills of past dates
        invoices = fetch([["docstatus", "=", 0]], 0, "posting_date desc, creation desc, name desc")
        if not draft_only:
            today = frappe.utils.today()
            invoices += fetch([["docstatus", "=", 1], ["posting_date", "=", today]], 0)
            invoices += fetch([["docstatus", "=", 1], ["posting_date", "<", today]], int(limit))
    else:
        invoices = fetch([], int(limit))

    for inv in invoices:
        inv["grand_total"] = float(inv["grand_total"] or 0)
        inv["rounded_total"] = float(inv.get("rounded_total") or inv.get("grand_total") or 0)
        inv["outstanding_amount"] = float(inv["outstanding_amount"] or 0)

    return invoices

@frappe.whitelist()
def check_invoice_exists(invoice_name):
    if not invoice_name:
        return {"exists": False}
    return {"exists": bool(frappe.db.exists("Sales Invoice", invoice_name.strip()))}


@frappe.whitelist()
def post_sales_invoice(payload):
    if isinstance(payload, str):
        payload = json.loads(payload)

    doc = frappe.new_doc("Sales Invoice")
    doc.naming_series = payload.get("series")

    _apply_payload_to_doc(doc, payload)

    custom_invoice_no = (payload.get("custom_invoice_no") or payload.get("custom_name") or "").strip()
    if custom_invoice_no:
        if len(custom_invoice_no) > 16:
            frappe.throw(frappe._("Custom invoice number must be 16 characters or fewer to meet GST requirements."))
        if frappe.db.exists("Sales Invoice", custom_invoice_no):
            frappe.throw(frappe._("Sales Invoice {0} already exists.").format(custom_invoice_no))
        doc.insert(set_name=custom_invoice_no, ignore_permissions=True)
    else:
        doc.insert(ignore_permissions=True)

    return {"status": "success", "name": doc.name}


def _preserve_percentage_rate(row, item):
    """Represent the frontend gross rate as a margin before ERPNext discounts it."""
    discount = frappe.utils.flt(item.get("discount"))
    if item.get("gross_rate") is None or not discount:
        return  # Keep the contract for older clients that only send a net rate.
    row.discount_percentage = discount
    gross_rate = frappe.utils.flt(item["gross_rate"], row.precision("rate_with_margin"))
    # ERPNext clears discounts when the price-list rate is zero.
    if not row.price_list_rate:
        row.price_list_rate = gross_rate
    row.margin_type = "Amount"
    row.margin_rate_or_amount = gross_rate - row.price_list_rate
    row.rate_with_margin = gross_rate
    # Match ERPNext's discount-amount rounding so validation keeps the percentage.
    row.discount_amount = frappe.utils.flt(
        gross_rate * row.discount_percentage / 100, row.precision("discount_amount")
    )
    row.rate = frappe.utils.flt(gross_rate - row.discount_amount, row.precision("rate"))


def _apply_payload_to_doc(doc, payload):
    """Shared helper: populate a Sales Invoice doc from the given payload dict."""
    if payload.get("company"):
        doc.company = payload.get("company")
    doc.customer = payload.get("customer")
    doc.mop = payload.get("mop")
    doc.update_stock = frappe.utils.cint(payload.get("update_stock", 1))
    doc.set_posting_time = 1
    doc.posting_date = payload.get("posting_date") or frappe.utils.nowdate()
    # On an edit the posting date can move forward while due_date / payment_schedule
    # still hold the values derived at creation time, which trips
    # "Due Date cannot be before Posting Date". Clear both so set_payment_schedule()
    # re-derives them against the new posting date.
    doc.due_date = None
    if doc.get("payment_schedule"):
        doc.payment_schedule = []
    doc.selling_price_list = payload.get("price_list")
    doc.cost_center = payload.get("cost_center")
    doc.ignore_pricing_rule = 1

    discount_pct = frappe.utils.flt(payload.get("discount_pct"))
    discount_amt = frappe.utils.flt(payload.get("discount_amt"))
    doc.additional_discount_percentage = discount_pct if discount_pct > 0 else 0
    doc.discount_amount = discount_amt if discount_amt > 0 else 0

    # The client no longer refreshes the customer before saving, so resolve the address
    # here: default to the customer's latest address (same pick as
    # customersearch_api.get_customer_full) and take the state from the Address itself.
    customer_address = payload.get("customer_address") or None
    address_from_payload = bool(customer_address)
    if not customer_address and doc.customer:
        customer_address = frappe.db.get_value(
            "Dynamic Link",
            {"link_doctype": "Customer", "link_name": doc.customer, "parenttype": "Address"},
            "parent",
            order_by="modified desc",
        )
    state_name = payload.get("place_of_supply") or ""
    if customer_address:
        address_state = frappe.db.get_value("Address", customer_address, "state")
        if address_state is not None:
            state_name = address_state
    if state_name and state_name in STATE_NUMBERS:
        doc.place_of_supply = f"{STATE_NUMBERS[state_name]}-{state_name}"
    else:
        doc.place_of_supply = state_name or None

    doc.is_return = frappe.utils.cint(payload.get("is_return"))
    doc.customer_rate_multiplier = frappe.utils.cint(payload.get("customer_rate_multiplier"))
    doc.taxes_and_charges = payload.get("tax_template")

    cost_center = payload.get("cost_center")
    warehouse = payload.get("warehouse")
    income_account = payload.get("income_account")

    # Frappe's update_if_missing only fills None fields. Clear all values derived
    # from the previous party/address before asking it to populate the new one.
    if address_from_payload and not frappe.db.exists("Dynamic Link", {
        "parent": customer_address,
        "parenttype": "Address",
        "link_doctype": "Customer",
        "link_name": doc.customer,
    }):
        frappe.throw(f"Address {customer_address} is not linked to customer {doc.customer}")
    doc.customer_address = customer_address
    doc.shipping_address_name = None
    doc.contact_person = None
    doc.customer_name = None
    doc.address_display = None
    doc.shipping_address = None
    doc.contact_display = None
    doc.contact_mobile = None
    doc.contact_email = None
    doc.tax_category = None

    # The GST fields are fetch_from customer_address, and _validate_links() skips
    # the refresh entirely when that link is empty. A customer without a linked
    # Address therefore kept the previous party's GSTIN next to an Unregistered
    # category, which india_compliance rejects with "GST Category cannot be
    # Unregistered for party with GSTIN". Clear them too: when an address is
    # re-derived the fetch refills both (it runs before the validate hooks), and
    # when there is none they stay empty, which validates cleanly.
    for fieldname in ("billing_address_gstin", "gst_category", "tax_id"):
        if doc.meta.has_field(fieldname):
            doc.set(fieldname, None)

    doc.set("items", [])
    for item in payload.get("items", []):
        rate = frappe.utils.flt(item.get("rate"))
        price_list_rate = frappe.utils.flt(item.get("price_list_rate", rate))
        item_row = {
            "item_code": item.get("item_code"),
            "qty": item.get("qty"),
            "uom": item.get("uom"),
            "rate": rate,
            "price_list_rate": price_list_rate,
            "discount_percentage": frappe.utils.flt(item.get("discount")),
            "warehouse": warehouse,
            "income_account": income_account,
            "cost_center": cost_center,
        }
        if frappe.utils.cint(item.get("is_free_item")) == 1:
            item_row["is_free_item"] = 1
        if item.get("batch_no"):
            # Batch fields instead of a bundle: ERPNext builds the bundle on submit
            item_row["batch_no"] = item["batch_no"]
            item_row["use_serial_batch_fields"] = 1
        if frappe.get_meta("Sales Invoice Item").has_field("allow_zero_valuation_rate"):
            item_row["allow_zero_valuation_rate"] = 1
        doc.append("items", item_row)

    # set_missing_values() and calculate_taxes_and_totals() are left to the controller's
    # validate(): it runs both on insert/save, and calling them here too doubled the
    # per-row get_item_details() lookups (~half the save time on large bills).
    if doc.taxes_and_charges:
        doc.set("taxes", _erpnext_tax_rows("Sales Taxes and Charges Template", doc.taxes_and_charges) or [])

    for charge in payload.get("additional_charges", []):
        amt = frappe.utils.flt(charge.get("tax_amount"))
        if amt == 0:
            continue
        doc.append("taxes", {
            "charge_type": charge.get("charge_type", "Actual"),
            "account_head": charge.get("account_head"),
            "tax_amount": amt,
            "description": charge.get("description", ""),
            "cost_center": cost_center or None,
        })

    is_inclusive = frappe.utils.cint(payload.get("is_inclusive_tax"))
    if cost_center or is_inclusive == 1:
        for tax in doc.get("taxes", []):
            if cost_center and not tax.cost_center:
                tax.cost_center = cost_center
            if is_inclusive == 1 and tax.account_head and "GST" in tax.account_head.upper():
                tax.included_in_print_rate = 1

    for row, item in zip(doc.items, payload.get("items", [])):
        _preserve_percentage_rate(row, item)

    if payload.get("custom_customer_name"):
        doc.custom_customer_name = payload.get("custom_customer_name")
    if payload.get("custom_address_line1"):
        doc.custom_address_line1 = payload.get("custom_address_line1")
    if payload.get("custom_address_line2"):
        doc.custom_address_line2 = payload.get("custom_address_line2")
    if payload.get("custom_mobile_number"):
        doc.custom_mobile_number = payload.get("custom_mobile_number")
    if payload.get("custom_remarks"):
        doc.custom_remarks = payload.get("custom_remarks")

    doc.set("incentive_system", [])
    for row in payload.get("incentive_rows", []):
        if row.get("employee") and row.get("role"):
            doc.append("incentive_system", {
                "employee": row.get("employee"),
                "role": row.get("role"),
                "points": frappe.utils.flt(row.get("points") or 0),
            })


@frappe.whitelist()
def update_sales_invoice(invoice_name, payload):
    """Update an existing draft Sales Invoice with new payload."""
    if isinstance(payload, str):
        payload = json.loads(payload)

    doc = frappe.get_doc("Sales Invoice", invoice_name)
    if doc.docstatus != 0:
        frappe.throw(f"Cannot update a submitted or cancelled invoice: {invoice_name}")

    _apply_payload_to_doc(doc, payload)
    doc.save(ignore_permissions=True)

    return {"status": "success", "name": doc.name}
