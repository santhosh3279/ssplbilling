import json
import frappe
from erpnext.controllers.accounts_controller import get_taxes_and_charges as _erpnext_tax_rows
from ssplbilling.api.party_address import set_party_address


def _set_manual_due_date(pi, due_date):
    """Put a hand-picked due date on `pi`, in place of the supplier's payment terms.

    ERPNext resets due_date to the latest payment_schedule row on every validate, so the
    schedule is replaced with one full-amount row on the chosen date (ERPNext fills in the
    amounts). ignore_default_payment_terms_template stops it refetching the supplier's
    terms, and marks the date as manual for _apply_due_date.
    """
    pi.due_date = due_date
    pi.payment_terms_template = ""
    pi.ignore_default_payment_terms_template = 1
    pi.set("payment_schedule", [{"due_date": due_date, "invoice_portion": 100}])


def _credit_days_due_date(pi):
    """Supplier invoice date + the supplier's Credit Days (0 when unset), or None when ERPNext
    has a Payment Terms Template for the supplier, its group or the company, which takes
    precedence. The entry (posting) date counts only when the bill has no invoice date."""
    from erpnext.accounts.party import get_payment_terms_template
    from frappe.utils import add_days, cint, getdate

    days = cint(frappe.get_cached_doc("Supplier", pi.supplier).get("custom_credit_days"))
    if get_payment_terms_template(pi.supplier, "Supplier", pi.company):
        return None
    return getdate(add_days(pi.bill_date or pi.posting_date, max(days, 0)))


def _suggested_due_date(pi):
    """Credit days due date for a draft on the Purchase Desk, or None when the supplier has
    payment terms, the date was picked by hand, or the bill is a debit note."""
    if pi.docstatus != 0 or pi.is_return or not pi.supplier or pi.get("ignore_default_payment_terms_template"):
        return None
    return _credit_days_due_date(pi)


def _apply_due_date(pi):
    """Recompute due_date from the supplier's credit days or payment terms.

    ERPNext validates a Purchase Invoice's due date against `bill_date or posting_date`
    (accounts_controller.validate_due_date), so a bill dated later than the draft's
    existing due date is rejected outright. Neither create nor update touched due_date,
    which made "Due Date cannot be before Supplier Invoice Date" unavoidable on any edit
    that moved the bill date forward.

    get_due_date is ERPNext's own resolver: it honours the supplier's Payment Terms
    Template (falling back to the Supplier Group's), counts from bill_date when present,
    and clamps the result to posting_date.

    A due date picked on the Purchase Desk is kept, unless the supplier changed or the
    bill date moved past it.
    """
    from erpnext.accounts.party import get_due_date
    from frappe.utils import getdate

    if not pi.supplier:
        return

    if pi.get("ignore_default_payment_terms_template"):
        same_supplier = pi.supplier == frappe.db.get_value("Purchase Invoice", pi.name, "supplier")
        if same_supplier and pi.due_date and getdate(pi.due_date) >= getdate(pi.bill_date or pi.posting_date):
            _set_manual_due_date(pi, pi.due_date)
            return
        pi.ignore_default_payment_terms_template = 0

    pi.due_date = _credit_days_due_date(pi) or get_due_date(
        pi.posting_date,
        "Supplier",
        pi.supplier,
        pi.company,
        pi.bill_date,
    )
    # A schedule built against the old due date fails its own validation, so let
    # ERPNext rebuild it (same approach as cashier_api's Sales Invoice submit).
    if pi.get("payment_schedule"):
        pi.payment_schedule = []


def _get_item_tax_rate(item_code):
    """Return the effective tax rate (%) for an item from its Item Tax Template."""
    today = frappe.utils.today()
    tax_rows = frappe.get_all(
        "Item Tax",
        filters={"parent": item_code, "parenttype": "Item"},
        fields=["item_tax_template", "valid_from"],
        order_by="valid_from desc",
    )
    template_name = None
    for row in tax_rows:
        if not row.valid_from or str(row.valid_from) <= today:
            template_name = row.item_tax_template
            break

    if not template_name:
        return 0.0

    details = frappe.get_all(
        "Item Tax Template Detail",
        filters={"parent": template_name},
        fields=["tax_rate"],
    )
    return float(sum(d.tax_rate or 0 for d in details)) / 2


@frappe.whitelist()
def get_item_details(item_code, price_list="Standard Buying", warehouse=None):
    """Look up item by code or barcode. Returns item details + stock + rate."""
    barcode_item = frappe.db.get_value("Item Barcode", {"barcode": item_code}, "parent")
    if barcode_item:
        item_code = barcode_item

    if not frappe.db.exists("Item", item_code):
        return {"found": False, "item_code": item_code}

    item = frappe.get_cached_doc("Item", item_code)
    wh = warehouse or frappe.db.get_single_value("Stock Settings", "default_warehouse") or ""

    rate = frappe.db.get_value(
        "Item Price",
        {"batch_no": ["is", "not set"], "item_code": item_code, "price_list": price_list, "buying": 1, "uom": item.stock_uom},
        "price_list_rate",
    ) or frappe.db.get_value(
        "Item Price",
        {"batch_no": ["is", "not set"], "item_code": item_code, "price_list": price_list, "buying": 1},
        "price_list_rate",
    ) or item.last_purchase_rate or 0

    # Fetch UOM conversions
    uoms = frappe.get_all(
        "UOM Conversion Detail",
        filters={"parent": item_code},
        fields=["uom", "conversion_factor"],
    )

    # Fetch all buying price list rates for this item (including per-UOM)
    all_rates = frappe.get_all(
        "Item Price",
        filters={"batch_no": ["is", "not set"], "item_code": item_code, "buying": 1},
        fields=["price_list", "price_list_rate", "uom"],
    )

    uom_price_lists = {}
    for r in all_rates:
        pl = r.price_list
        uom_key = r.uom or ""
        if uom_key:
            uom_price_lists.setdefault(pl, {})[uom_key] = float(r.price_list_rate or 0)

    stock_qty = 0
    if wh:
        stock_qty = (
            frappe.db.get_value("Bin", {"item_code": item_code, "warehouse": wh}, "actual_qty")
            or 0
        )

    return {
        "found": True,
        "item_code": item.item_code,
        "item_name": item.item_name,
        "uom": item.stock_uom,
        "uoms": [{"uom": u.uom, "conversion_factor": float(u.conversion_factor or 1)} for u in uoms],
        "uom_price_lists": uom_price_lists,
        "rate": float(rate),
        "stock_qty": float(stock_qty),
        "warehouse": wh,
        "tax_rate": _get_item_tax_rate(item.item_code),
    }


@frappe.whitelist()
def search_items(query, price_list="Standard Buying"):
    """Search items by code, name, or barcode. Returns list of matches."""
    if not query or len(query) < 1:
        return []

    barcode_item = frappe.db.get_value("Item Barcode", {"barcode": query}, "parent")
    if barcode_item:
        return [get_item_details(barcode_item, price_list)]

    items = frappe.get_all(
        "Item",
        or_filters={
            "item_code": ["like", f"%{query}%"],
            "item_name": ["like", f"%{query}%"],
        },
        filters={"disabled": 0, "is_purchase_item": 1},
        fields=["item_code", "item_name", "stock_uom as uom", "last_purchase_rate"],
        limit=20,
        order_by="item_name asc",
    )

    wh = frappe.db.get_single_value("Stock Settings", "default_warehouse") or ""
    for item in items:
        item["rate"] = float(
            frappe.db.get_value(
                "Item Price",
                {"batch_no": ["is", "not set"], "item_code": item["item_code"], "price_list": price_list, "buying": 1},
                "price_list_rate",
            )
            or item.get("last_purchase_rate")
            or 0
        )
        item["stock_qty"] = float(
            frappe.db.get_value("Bin", {"item_code": item["item_code"], "warehouse": wh}, "actual_qty")
            or 0
        ) if wh else 0
        item["warehouse"] = wh
        item["found"] = True
        item["tax_rate"] = _get_item_tax_rate(item["item_code"])

    return items


@frappe.whitelist()
def get_item_insight(item_code, supplier=None, warehouse=None):
    """Get stock across warehouses, last purchase from supplier, all price list rates."""
    wh = warehouse or frappe.db.get_single_value("Stock Settings", "default_warehouse") or ""
    item_info = frappe.db.get_value("Item", item_code, ["item_name", "stock_uom"], as_dict=True) or {}

    stock = frappe.get_all(
        "Bin",
        filters={"item_code": item_code},
        fields=["warehouse", "actual_qty", "reserved_qty", "projected_qty"],
    )
    for s in stock:
        s["actual_qty"] = float(s["actual_qty"] or 0)
        s["reserved_qty"] = float(s["reserved_qty"] or 0)

    previous_purchases = []
    if supplier:
        rows = frappe.db.sql(
            """
            SELECT pi.name, pi.posting_date as date, pii.rate, pii.qty, pii.discount_percentage as discount
            FROM `tabPurchase Invoice Item` pii
            JOIN `tabPurchase Invoice` pi ON pi.name = pii.parent
            WHERE pii.item_code = %s AND pi.supplier = %s AND pi.docstatus = 1
            ORDER BY pi.posting_date DESC, pi.creation DESC
            LIMIT 5
            """,
            (item_code, supplier),
            as_dict=True,
        )
        for r in rows:
            previous_purchases.append({
                "name": r.name,
                "date": str(r.date),
                "rate": float(r.rate),
                "qty": float(r.qty),
                "discount": float(r.discount or 0),
            })

    price_lists = frappe.get_all(
        "Item Price",
        filters={"batch_no": ["is", "not set"], "item_code": item_code, "buying": 1},
        fields=["price_list as name", "price_list_rate as rate", "currency"],
        order_by="price_list_rate asc",
    )
    for pl in price_lists:
        pl["rate"] = float(pl["rate"] or 0)

    return {
        "item_name": item_info.get("item_name"),
        "uom": item_info.get("stock_uom"),
        "stock": stock,
        "previous_purchases": previous_purchases,
        "price_lists": price_lists,
    }


@frappe.whitelist()
def get_agreed_rates(supplier):
	"""Agreed net rates (per stock UOM) of every item from a supplier, keyed by item code.
	Kept in the Item's Supplier Agreed Rates table (Item Agreed Rate rows)."""
	if not supplier:
		return {}
	rows = frappe.get_all(
		"Item Agreed Rate",
		filters={"parenttype": "Item", "parentfield": "custom_agreed_rates", "supplier": supplier},
		fields=["parent", "rate", "remarks"],
		order_by="idx asc",
	)
	out = {}
	for r in rows:
		out.setdefault(r.parent, {"rate": float(r.rate or 0), "remarks": r.remarks or ""})
	return out


@frappe.whitelist()
def set_agreed_rate(supplier, item_code, rate, remarks=None):
	"""Set the agreed net rate (per stock UOM) of an item from a supplier in the Item's Supplier
	Agreed Rates table. A rate of 0 or less removes the supplier's row."""
	rate = float(rate or 0)
	item = frappe.get_doc("Item", item_code)
	item.check_permission("write")
	rows = [r for r in item.get("custom_agreed_rates") or [] if r.supplier == supplier]
	for extra in rows[1:] if rate > 0 else rows:
		item.remove(extra)
	if rate > 0:
		row = rows[0] if rows else item.append("custom_agreed_rates", {"supplier": supplier})
		row.rate = rate
		if remarks is not None:
			row.remarks = remarks
	item.save()
	if rate <= 0:
		return None
	return {"rate": rate, "remarks": (rows[0] if rows else row).remarks or ""}


# Extra charge rows the purchase screen sends (freight, packing, loading, other), keyed by the
# description it uses, with the keywords get_purchase_invoice matches when reading them back.
_CHARGE_KEYWORDS = {
    "freight": ("freight",),
    "packing": ("packing",),
    "tax paid": ("tax paid", "loading"),
    "other charges": ("other",),
}
# SSPL Billing Settings field holding each charge's account (what General Settings copies into
# the browser's localStorage).
_CHARGE_SETTINGS_FIELD = {
    "freight": "freight",
    "packing": "packing_charge",
    "tax paid": "tax_paid_on_purchase",
    "other charges": "other_charges",
}


def _apply_bill_discount(pi, data):
    """Bill-level discount, the way the screen totals it: a percentage wins; otherwise the
    typed amount. Requests without `discount_amount` (older clients) leave the amount alone."""
    pct = frappe.utils.flt(data.get("discount_percentage"))
    pi.additional_discount_percentage = pct if pct > 0 else 0
    if "discount_amount" in data:
        amount = frappe.utils.flt(data.get("discount_amount"))
        pi.discount_amount = 0 if pct > 0 else max(amount, 0)


def _append_extra_charges(pi, charges, previous_taxes=()):
    """Append freight/packing/loading/other rows. The screen only knows a charge's account when
    it is in that browser's settings; without one, reuse the account the bill's existing row of
    the same kind used, then the SSPL Billing Settings account (in the bill's company), and only
    then refuse — never silently drop the charge."""
    from ssplbilling.api.dashboard_api import _discount_account_for_company

    for row in charges or []:
        row = dict(row)
        if not row.get("account_head"):
            kind = (row.get("description") or "").strip().lower()
            keywords = _CHARGE_KEYWORDS.get(kind, ())
            previous = next(
                (
                    t for t in previous_taxes
                    if t.get("charge_type") == "Actual"
                    and any(k in (t.get("description") or "").lower() for k in keywords)
                    and t.get("account_head")
                ),
                None,
            )
            account = previous["account_head"] if previous else None
            if not account and _CHARGE_SETTINGS_FIELD.get(kind):
                configured = frappe.db.get_single_value("SSPL Billing Settings", _CHARGE_SETTINGS_FIELD[kind])
                account = _discount_account_for_company(configured, pi.company) if configured else None
            if not account:
                frappe.throw(
                    frappe._("No account is set for the {0} charge. Set it in SSPL Billing Settings and save again.").format(
                        frappe.bold(row.get("description") or "extra")
                    )
                )
            row["account_head"] = account
        pi.append("taxes", row)


def _find_duplicate_supplier_bill(supplier, bill_no, company=None, posting_date=None, invoice_name=None):
    """Name of another live Purchase Invoice with this supplier bill no in the same company and
    fiscal year, or None. Returns and the bill's own mirrored copy are not duplicates."""
    bill_no = (bill_no or "").strip()
    if not supplier or not bill_no:
        return None
    company = company or frappe.defaults.get_user_default("Company")
    filters = {"supplier": supplier, "bill_no": bill_no, "docstatus": ["<", 2], "is_return": 0}
    if company:
        filters["company"] = company
    if invoice_name:
        filters["name"] = ["!=", invoice_name]
    try:
        from erpnext.accounts.utils import get_fiscal_year

        fy = get_fiscal_year(posting_date or frappe.utils.today(), company=company, as_dict=True)
        filters["posting_date"] = ["between", [fy.year_start_date, fy.year_end_date]]
    except Exception:
        pass
    has_mirror = frappe.get_meta("Purchase Invoice").has_field("custom_mirrored")
    own_mirror = frappe.db.get_value("Purchase Invoice", invoice_name, "custom_mirrored") if (
        has_mirror and invoice_name
    ) else None
    for row in frappe.get_all(
        "Purchase Invoice", filters=filters, fields=["name", "custom_mirrored"] if has_mirror else ["name"]
    ):
        is_mirror_pair = invoice_name and (row.get("custom_mirrored") == invoice_name or row.name == own_mirror)
        if not is_mirror_pair:
            return row.name
    return None


def _validate_unique_supplier_bill(pi):
    if pi.is_return:
        return
    duplicate = _find_duplicate_supplier_bill(pi.supplier, pi.bill_no, pi.company, pi.posting_date, pi.name)
    if duplicate:
        frappe.throw(
            frappe._("Supplier Invoice No {0} is already used in Purchase Invoice {1}").format(
                frappe.bold(pi.bill_no), frappe.bold(duplicate)
            ),
            title=frappe._("Duplicate Supplier Invoice No"),
        )


@frappe.whitelist()
def check_supplier_bill_no(supplier, bill_no, company=None, posting_date=None, invoice_name=None):
    """Live check from the Purchase Invoice screen: which invoice already uses this supplier bill no."""
    return {"duplicate": _find_duplicate_supplier_bill(supplier, bill_no, company, posting_date, invoice_name)}


@frappe.whitelist()
def create_purchase_invoice(data=None, **kwargs):
    """Create Purchase Invoice in Draft."""
    if not data:
        data = frappe.form_dict.get("data")
    if isinstance(data, str):
        data = json.loads(data)

    if not data.get("supplier"):
        frappe.throw("Supplier is required")
    if not data.get("items"):
        frappe.throw("At least one item is required")

    pi = frappe.new_doc("Purchase Invoice")
    set_party_address(pi, "Supplier", data["supplier"], data.get("supplier_address"), "supplier")
    if data.get("company"):
        pi.company = data["company"]
    pi.bill_no = data.get("bill_no")
    pi.bill_date = data.get("bill_date")
    pi.posting_date = data.get("date") or frappe.utils.today()
    pi.set_posting_time = 1
    pi.posting_time = frappe.utils.nowtime()
    _apply_due_date(pi)
    pi.naming_series = data.get("naming_series", "PINV-.YY.-")
    pi.is_return = data.get("is_return", 0)
    pi.update_stock = 1
    if data.get("set_warehouse"):
        pi.set_warehouse = data["set_warehouse"]
    if data.get("cost_center"):
        pi.cost_center = data["cost_center"]

    pi.custom_remarks = data.get("custom_remarks") or ""
    if "custom_mirrored" in data and not _in_mirrored_series(pi):
        pi.custom_mirrored = data.get("custom_mirrored") or ""

    _apply_bill_discount(pi, data)

    for item in data["items"]:
        disc = float(item.get("discount_percentage") or 0)
        price_list_rate = float(item.get("price_list_rate") or item["rate"])
        # Let ERPNext calculate percentage discounts using its field precision.
        # A separately rounded net rate can make validation clear the percentage.
        rate = 0 if disc > 0 else float(item["rate"])
        qty = float(item["qty"])
        if pi.is_return:
            qty = -abs(qty)
        row = {
            "item_code": item["item_code"],
            "qty": qty,
            "uom": item.get("uom") or "",
            "price_list_rate": price_list_rate,
            "discount_percentage": disc,
            "rate": rate,
        }
        if frappe.get_meta("Purchase Invoice Item").has_field("allow_zero_valuation_rate"):
            row["allow_zero_valuation_rate"] = 1
        if item.get("warehouse"):
            row["warehouse"] = item["warehouse"]
        cost_center = item.get("cost_center") or data.get("cost_center") or ""
        if cost_center:
            row["cost_center"] = cost_center
        if item.get("expense_account"):
            row["expense_account"] = item["expense_account"]
        if item.get("batch_no"):
            # Batch fields instead of a bundle: ERPNext builds the bundle on submit
            row["batch_no"] = item["batch_no"]
            row["use_serial_batch_fields"] = 1
        pi.append("items", row)

    if data.get("tax_template"):
        pi.taxes_and_charges = data["tax_template"]
        pi.set("taxes", _erpnext_tax_rows("Purchase Taxes and Charges Template", data["tax_template"]) or [])
        is_inclusive = data.get("is_inclusive", 0)
        if data.get("cost_center") or is_inclusive:
            for tax in pi.taxes:
                if data.get("cost_center") and not tax.cost_center:
                    tax.cost_center = data["cost_center"]
                if is_inclusive and "GST" in (tax.account_head or ""):
                    tax.included_in_print_rate = 1

    # Append extra charge rows from taxes key (freight, packing, loading, other)
    _append_extra_charges(pi, data.get("taxes"))

    # Fill company_gstin before India Compliance's before_validate derives place_of_supply;
    # otherwise it falls back to the supplier GSTIN and an inter-state bill reads as intra-state.
    pi.set_missing_values()
    _validate_unique_supplier_bill(pi)
    pi.insert()

    # Save incentive_system if the field exists
    if frappe.get_meta("Purchase Invoice").has_field("incentive_system"):
        for row in data.get("incentive_system") or []:
            pi.append("incentive_system", {
                "employee": row.get("employee"),
                "role": row.get("role"),
                "points": row.get("points") or 0,
            })
        if data.get("incentive_system"):
            pi.save(ignore_permissions=True)

    # The mirror is created after submit, in the background (submit_purchase_invoice).
    return {
        "invoice_name": pi.name,
        "grand_total": float(pi.grand_total),
        "status": "Draft",
    }


@frappe.whitelist()
def get_tax_templates():
    """Return available Purchase Taxes and Charges Templates."""
    return frappe.get_all(
        "Purchase Taxes and Charges Template",
        filters={"disabled": 0},
        fields=["name"],
        order_by="name asc"
    )


@frappe.whitelist()
def get_naming_series():
    """Get available naming series for Purchase Invoice."""
    try:
        prop_value = frappe.db.get_value(
            "Property Setter",
            {"doc_type": "Purchase Invoice", "field_name": "naming_series", "property": "options"},
            "value",
        )
        if prop_value:
            return [s.strip() for s in prop_value.split("\n") if s.strip()]
    except Exception:
        pass

    try:
        meta = frappe.get_meta("Purchase Invoice")
        series_field = meta.get_field("naming_series")
        if series_field and series_field.options:
            return [s.strip() for s in series_field.options.split("\n") if s.strip()]
    except Exception:
        pass

    return ["PINV-.YY.-"]


@frappe.whitelist()
def get_next_bill_no(naming_series="PINV-.YY.-"):
    """Get the next number in the naming series."""
    try:
        from ssplbilling.api.salesinvoice_api import peek_naming_series
        next_no = peek_naming_series(naming_series)
    except Exception:
        return naming_series + "???"
    # Mirrored series skip numbers whose bill or mirror name is taken (name_mirrored_purchase_invoice).
    try:
        from ssplbilling.api.automatic_entries_api import get_automatic_entries
        from ssplbilling.api.purchase_mirror_api import should_mirror_purchase_invoice
        if next_no and should_mirror_purchase_invoice(naming_series, get_automatic_entries()):
            next_no = _peek_free_mirrored_name(naming_series)
    except Exception:
        pass
    return next_no


def _peek_free_mirrored_name(naming_series):
    """Next free name in a mirrored series, skipping taken numbers like
    name_mirrored_purchase_invoice does, without consuming the counter."""
    from frappe.model.naming import parse_naming_series

    offset = 0

    def read_only_counter(key, digits):
        current = frappe.db.sql("SELECT current FROM `tabSeries` WHERE name = %s", (key,))
        current = frappe.utils.cint(current[0][0]) if current else 0
        return ("%0" + str(digits) + "d") % (current + 1 + offset)

    for _ in range(1000):
        name = parse_naming_series(naming_series, number_generator=read_only_counter)
        if not _purchase_name_taken(name):
            break
        offset += 1
    return name


@frappe.whitelist()
def get_purchase_invoices(query="", limit=20, posting_date=None, show_submitted=False, naming_series=None, draft_only=False, company=None):
    """List Purchase Invoices for modification.
    
    draft_only=True  → only Draft invoices (docstatus=0).
    draft_only=False → all non-cancelled invoices for the date.
    posting_date="all" → every date: drafts first, then submitted bills up to today.
    """
    filters = [["docstatus", "!=", 2]]
    if company:
        filters.append(["company", "=", company])
    draft_only = frappe.parse_json(draft_only)
    if not query and not draft_only and posting_date != "all":
        date_filter = posting_date or frappe.utils.today()
        filters.append(["posting_date", "=", date_filter])
    if draft_only:
        filters.append(["docstatus", "=", 0])
    
    # The sidebar sends its selected series comma-joined ("A-,B-"): match any of them.
    series_list = [s.strip() for s in (naming_series or "").split(",") if s.strip()]
    if series_list:
        filters.append(["naming_series", "in", series_list])
    else:
        # Only the purchase series this user may work with; an empty list means none.
        from ssplbilling.api.dashboard_api import get_allowed_series
        res = get_allowed_series(doctype="Purchase Invoice")
        allowed = res.get("allowed_series") if isinstance(res, dict) else res
        if not allowed:
            return []
        filters.append(["naming_series", "in", allowed])

    or_filters = []
    if query:
        import re
        flexible_query = "%" + "%".join(re.findall(r'[A-Za-z]+|\d+', query)) + "%"
        or_filters = [
            ["name", "like", flexible_query],
            ["supplier_name", "like", f"%{query}%"]
        ]

    def fetch(extra_filters, cap, order_by="posting_date desc, name desc"):
        return frappe.get_all(
            "Purchase Invoice",
            filters=filters + extra_filters,
            or_filters=or_filters,
            fields=["name", "supplier", "supplier_name", "posting_date", "grand_total", "rounded_total", "status", "modified", "creation", "docstatus", "company", "custom_mirrored"],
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
        inv["customer_name"] = inv.get("supplier_name", "")
    return invoices


@frappe.whitelist()
def get_purchase_invoice(invoice_name):
    """Fetch a Purchase Invoice with its items."""
    pi = frappe.get_doc("Purchase Invoice", invoice_name)
    cost_center = pi.cost_center or (pi.items[0].cost_center if pi.items else "")


    is_inclusive = 0

    def _actual_charge(keyword):
        for t in pi.taxes:
            if t.charge_type == "Actual" and keyword.lower() in (t.description or "").lower():
                return float(t.tax_amount or 0)
        return 0.0

    is_inclusive = 0
    if pi.taxes:
        if any(t.included_in_print_rate for t in pi.taxes):
            is_inclusive = 1

    address = {}
    if pi.supplier_address:
        address = (
            frappe.db.get_value(
                "Address", pi.supplier_address, ["address_line1", "city", "state"], as_dict=True
            )
            or {}
        )
    supplier = (
        frappe.db.get_value("Supplier", pi.supplier, ["gstin", "mobile_no", "email_id"], as_dict=True) or {}
    )

    freight_amount = _actual_charge("freight")
    packing_amount = _actual_charge("packing")
    loading_amount = _actual_charge("tax paid") or _actual_charge("loading")
    other_charges_amount = _actual_charge("other")

    incentive_system = []
    if frappe.get_meta("Purchase Invoice").has_field("incentive_system"):
        incentive_system = [
            {
                "employee": row.employee,
                "employee_name": frappe.db.get_value("Employee", row.employee, "employee_name") if row.employee else "",
                "role": row.role,
                "points": float(row.points or 0),
            }
            for row in (pi.incentive_system or [])
        ]

    return {
        "name": pi.name,
        "company": pi.company,
        "supplier": pi.supplier,
        "supplier_address": pi.supplier_address or "",
        "supplier_name": pi.supplier_name,
        "customer_name": pi.supplier_name,
        "custom_remarks": pi.get("custom_remarks") or "",
        "bill_no": pi.bill_no or "",
        "bill_date": str(pi.bill_date) if pi.bill_date else "",
        "state": address.get("state") or "",
        "address_line1": address.get("address_line1") or "",
        "city": address.get("city") or "",
        "supplier_gstin": pi.get("supplier_gstin") or supplier.get("gstin") or "",
        "supplier_mobile": supplier.get("mobile_no") or "",
        "supplier_email": supplier.get("email_id") or "",
        "posting_date": str(pi.posting_date),
        "due_date": str(pi.due_date) if pi.due_date else "",
        "credit_due_date": str(_suggested_due_date(pi) or ""),
        "posting_time": str(pi.posting_time) if pi.posting_time else "",
        "naming_series": pi.naming_series or "",
        "is_return": pi.is_return,
        "custom_mirrored": str(pi.get("custom_mirrored") or ""),
        "discount_percentage": float(pi.additional_discount_percentage or 0),
        "additional_discount_amount": float(pi.discount_amount or 0),
        "price_list": pi.buying_price_list or "",
        "payment_mode": "Cash",
        "freight_amount": freight_amount,
        "packing_amount": packing_amount,
        "loading_amount": loading_amount,
        "other_charges_amount": other_charges_amount,
        "grand_total": float(pi.grand_total or 0),
        "rounded_total": float(pi.get("rounded_total") or pi.grand_total or 0),
        "tax_template": pi.taxes_and_charges or "",
        "is_inclusive": is_inclusive,
        "cost_center": cost_center or "",
        "set_warehouse": pi.set_warehouse or "",
        "docstatus": pi.docstatus,
        "status": pi.status,
        "items": [
            {
                "item_code": item.item_code,
                "item_name": item.item_name,
                "uom": item.uom or item.stock_uom or "",
                "qty": float(item.qty),
                "price_list_rate": float(item.price_list_rate or item.rate or 0),
                "rate": float(item.rate),
                "discount": float(item.discount_percentage or 0),
                "warehouse": item.warehouse or "",
                "cost_center": item.cost_center or "",
                "tax_rate": _get_item_tax_rate(item.item_code),
                "batch_no": item.batch_no or "",
                "deleted": False,
            }
            for item in pi.items
        ],
        "incentive_system": incentive_system,
    }


@frappe.whitelist()
def update_purchase_invoice(data=None, **kwargs):
    """Update an existing Draft Purchase Invoice."""
    if not data: data = frappe.form_dict.get("data")
    if isinstance(data, str): data = json.loads(data)

    invoice_name = data.get("invoice_name")
    pi = frappe.get_doc("Purchase Invoice", invoice_name)
    _block_mirror_bill(pi, "Edit")
    if data.get("company"):
        pi.company = data["company"]
    
    supplier_address = data.get("supplier_address", pi.supplier_address if pi.supplier == data["supplier"] else None)
    set_party_address(pi, "Supplier", data["supplier"], supplier_address, "supplier")

    pi.is_return = data.get("is_return", 0)
    pi.update_stock = 1
    pi.cost_center = data.get("cost_center")
    if data.get("set_warehouse"):
        pi.set_warehouse = data["set_warehouse"]
    pi.bill_no = data.get("bill_no")
    pi.bill_date = data.get("bill_date")
    pi.posting_date = data.get("date") or frappe.utils.today()
    pi.set_posting_time = 1
    _apply_due_date(pi)

    pi.custom_remarks = data.get("custom_remarks") or ""
    # A mirrored bill's link is set by its mirror job, never typed in.
    if "custom_mirrored" in data and not _in_mirrored_series(pi):
        pi.custom_mirrored = data.get("custom_mirrored") or ""

    # Do not overwrite posting_time if it's already set on existing document,
    # unless it's explicitly passed in data.
    if not pi.posting_time:
        pi.posting_time = frappe.utils.nowtime()
    
    _apply_bill_discount(pi, data)
    # The charge rows below are rebuilt; keep the old ones to recover their accounts.
    previous_taxes = [t.as_dict() for t in pi.taxes]
    if data.get("tax_template"):
        pi.taxes_and_charges = data["tax_template"]
    elif "tax_template" in data:
        pi.taxes_and_charges = ""
    if data.get("tax_template"):
        pi.taxes_and_charges = data["tax_template"]
        pi.set("taxes", _erpnext_tax_rows("Purchase Taxes and Charges Template", data["tax_template"]) or [])
        is_inclusive = data.get("is_inclusive", 0)
        if data.get("cost_center") or is_inclusive:
            for tax in pi.taxes:
                if data.get("cost_center") and not tax.cost_center:
                    tax.cost_center = data["cost_center"]
                if is_inclusive and "GST" in (tax.account_head or ""):
                    tax.included_in_print_rate = 1
    else:
        pi.taxes = []
    pi.items = []
    for item in data["items"]:
        disc = float(item.get("discount_percentage") or 0)
        price_list_rate = float(item.get("price_list_rate") or item["rate"])
        # Let ERPNext calculate percentage discounts using its field precision.
        # A separately rounded net rate can make validation clear the percentage.
        rate = 0 if disc > 0 else float(item["rate"])
        qty = float(item["qty"])
        if pi.is_return:
            qty = -abs(qty)
        row = {
            "item_code": item["item_code"],
            "qty": qty,
            "uom": item.get("uom") or "",
            "price_list_rate": price_list_rate,
            "discount_percentage": disc,
            "rate": rate,
            "warehouse": item.get("warehouse"),
        }
        if frappe.get_meta("Purchase Invoice Item").has_field("allow_zero_valuation_rate"):
            row["allow_zero_valuation_rate"] = 1
        cost_center = item.get("cost_center") or data.get("cost_center") or ""
        if cost_center:
            row["cost_center"] = cost_center
        if item.get("expense_account"):
            row["expense_account"] = item["expense_account"]
        if item.get("batch_no"):
            # Batch fields instead of a bundle: ERPNext builds the bundle on submit
            row["batch_no"] = item["batch_no"]
            row["use_serial_batch_fields"] = 1
        pi.append("items", row)

    # Append extra charge rows from taxes key (freight, packing, loading, other)
    _append_extra_charges(pi, data.get("taxes"), previous_taxes)

    _validate_unique_supplier_bill(pi)
    pi.save()

    # Save incentive_system if the field exists
    if frappe.get_meta("Purchase Invoice").has_field("incentive_system"):
        pi.set("incentive_system", [])
        for row in data.get("incentive_system") or []:
            pi.append("incentive_system", {
                "employee": row.get("employee"),
                "role": row.get("role"),
                "points": row.get("points") or 0,
            })
        pi.save(ignore_permissions=True)

    return {"invoice_name": pi.name, "grand_total": float(pi.grand_total)}


@frappe.whitelist()
def update_supplier_bill_no(invoice_name, bill_no, bill_date=None, custom_remarks=None):
    """Change the supplier bill no, date and remarks of a Purchase Invoice, including a submitted one."""
    bill_no = (bill_no or "").strip()
    if not bill_no:
        frappe.throw("Supplier Invoice No is mandatory.")

    pi = frappe.get_doc("Purchase Invoice", invoice_name)
    if pi.docstatus == 2:
        frappe.throw("Cannot change the supplier bill details of a cancelled invoice.")

    bill_date = frappe.utils.getdate(bill_date) if bill_date else pi.bill_date
    old_remarks = pi.get("custom_remarks") or ""
    remarks = old_remarks if custom_remarks is None else custom_remarks.strip()

    def result():
        return {
            "invoice_name": pi.name,
            "bill_no": pi.bill_no,
            "bill_date": str(pi.bill_date or ""),
            "custom_remarks": pi.get("custom_remarks") or "",
        }

    if pi.bill_no == bill_no and pi.bill_date == bill_date and old_remarks == remarks:
        return result()

    bill_details_changed = pi.bill_no != bill_no or pi.bill_date != bill_date
    pi.bill_no = bill_no
    pi.bill_date = bill_date
    pi.custom_remarks = remarks
    if bill_details_changed:
        _validate_unique_supplier_bill(pi)
    pi.validate_supplier_invoice()
    pi.save()

    # Keep the mirrored copy of this invoice on the same supplier bill details
    mirrored = pi.get("custom_mirrored")
    if (
        bill_details_changed
        and mirrored
        and frappe.db.exists("Purchase Invoice", {"name": mirrored, "docstatus": ["<", 2]})
    ):
        mirror = frappe.get_doc("Purchase Invoice", mirrored)
        mirror.bill_no = bill_no
        mirror.bill_date = bill_date
        mirror.save(ignore_permissions=True)

    return result()


@frappe.whitelist()
def is_purchase_mirror_series(naming_series):
	"""Check whether a naming series or invoice name has purchase mirroring configured in Automatic Entries."""
	if not naming_series:
		return {"is_mirror_series": False}
	try:
		from ssplbilling.api.automatic_entries_api import get_automatic_entries
		from ssplbilling.api.purchase_mirror_api import should_mirror_purchase_invoice

		ae = get_automatic_entries()
		is_mirror = bool(should_mirror_purchase_invoice(naming_series, ae))
		return {"is_mirror_series": is_mirror}
	except Exception:
		return {"is_mirror_series": False}


@frappe.whitelist()
def submit_purchase_invoice(invoice_name):
	"""Submit a Draft Purchase Invoice."""
	if not invoice_name:
		frappe.throw("Invoice Name is required")

	pi = frappe.get_doc("Purchase Invoice", invoice_name)
	if pi.docstatus == 0:
		_block_mirror_bill(pi, "Submit")
		pi.submit()
		is_mirror_series = _in_mirrored_series(pi)
		mirror_queued = False
		if is_mirror_series:
			try:
				item_codes = list({item.item_code for item in pi.items if item.item_code})
				if item_codes:
					map_items_as_gst_item(item_codes)
			except Exception:
				frappe.log_error(title="Purchase mirror: map items as GST items failed", message=frappe.get_traceback())

			from ssplbilling.api.purchase_mirror_api import queue_purchase_mirror

			# Mirrored in the background once this request commits, like sales bills; a
			# failure is logged as a Mirror Invoice Error and never blocks this submit.
			mirror_queued = queue_purchase_mirror(pi)
		return {
			"name": pi.name,
			"status": "Submitted",
			"is_mirror_series": is_mirror_series,
			"mirror_queued": mirror_queued,
			"mirrored_invoice": _mirror_link(pi),
		}
	elif pi.docstatus == 1:
		return {
			"name": pi.name,
			"status": "Already Submitted",
			"mirrored_invoice": _mirror_link(pi),
		}
	else:
		frappe.throw(f"Invoice {invoice_name} is already cancelled")

@frappe.whitelist()
def delete_purchase_invoice(invoice_name):
    """Delete a Draft Purchase Invoice, and its draft mirror with it."""
    pi = frappe.get_doc("Purchase Invoice", invoice_name)
    _block_mirror_bill(pi, "Delete")
    if pi.docstatus == 0:
        from ssplbilling.api.purchase_mirror_api import delete_purchase_mirror_draft

        delete_purchase_mirror_draft(pi)
    frappe.delete_doc("Purchase Invoice", invoice_name)
    return {"status": "Deleted"}


def _mirror_link(pi):
    """`custom_mirrored`, or None. Old bills carry the field default "0" for no link."""
    link = (pi.get("custom_mirrored") or "").strip()
    return None if link in ("", "0") else link


def _in_mirrored_series(pi):
    """Whether `pi` is an original bill whose series is set for purchase mirroring."""
    from ssplbilling.api.automatic_entries_api import get_automatic_entries
    from ssplbilling.api.purchase_mirror_api import _mirrors_purchase_bill

    return _mirrors_purchase_bill(pi, get_automatic_entries())


def _block_mirror_bill(pi, action):
    """Mirror bills change only through their original bill."""
    from ssplbilling.api.purchase_mirror_api import is_purchase_mirror

    if pi.docstatus == 0 and is_purchase_mirror(pi):
        frappe.throw(
            f"{pi.name} is the mirror of {pi.custom_mirrored} and follows it. "
            f"{action} {pi.custom_mirrored} instead."
        )


@frappe.whitelist()
def update_purchase_remarks(invoice_name, custom_remarks=None):
	"""Change the remarks of a draft or submitted Purchase Invoice without touching anything else."""
	pi = frappe.get_doc("Purchase Invoice", invoice_name)
	pi.check_permission("write")
	if pi.docstatus == 2:
		frappe.throw("Cannot change the remarks of a cancelled invoice.")
	remarks = (custom_remarks or "").strip()
	if (pi.get("custom_remarks") or "") != remarks:
		frappe.db.set_value("Purchase Invoice", pi.name, "custom_remarks", remarks)
	return {"invoice_name": pi.name, "custom_remarks": remarks}


@frappe.whitelist()
def update_purchase_due_date(invoice_name, due_date):
	"""Change the due date of a draft Purchase Invoice."""
	if not due_date:
		frappe.throw("Due Date is required.")

	pi = frappe.get_doc("Purchase Invoice", invoice_name)
	pi.check_permission("write")
	if pi.docstatus != 0:
		frappe.throw("Due Date can be changed only on a draft invoice.")
	if pi.is_return:
		frappe.throw("A debit note has no due date.")
	_block_mirror_bill(pi, "Edit")

	due_date = frappe.utils.getdate(due_date)
	# ERPNext skips its own check once the payment terms are overridden
	earliest = frappe.utils.getdate(pi.bill_date or pi.posting_date)
	if due_date < earliest:
		frappe.throw(f"Due Date cannot be before the bill date {earliest.strftime('%d/%m/%Y')}.")

	if pi.due_date != due_date:
		_set_manual_due_date(pi, due_date)
		pi.save()
	return {"invoice_name": pi.name, "due_date": str(pi.due_date)}


@frappe.whitelist()
def submit_purchase_desk(invoice_name, allocations=None, custom_remarks=None, due_date=None):
	"""Purchase Desk submit: submit the bill, link its supplier to the items and reconcile the
	chosen debit notes / payments against it, all in one request and one transaction.

	If reconciliation fails the whole request rolls back and the bill stays a draft, so a bill
	is never left submitted but unlinked. Supplier linking is best-effort and never blocks."""
	if isinstance(allocations, str):
		allocations = json.loads(allocations)

	# An unsaved remark or due date edit on the desk goes in with the submit, in the same transaction
	if custom_remarks is not None:
		update_purchase_remarks(invoice_name, custom_remarks)
	# No date from the desk: the supplier's current credit days still apply
	due_date = due_date or _suggested_due_date(frappe.get_doc("Purchase Invoice", invoice_name))
	if due_date:
		update_purchase_due_date(invoice_name, due_date)

	result = submit_purchase_invoice(invoice_name)
	if result.get("status") != "Submitted":
		frappe.throw(f"Invoice {invoice_name} is already submitted")

	pi = frappe.get_doc("Purchase Invoice", invoice_name)

	item_codes = list({item.item_code for item in pi.items if item.item_code})
	if item_codes and pi.supplier:
		sp = "sp_" + frappe.generate_hash(length=10)
		frappe.db.savepoint(sp)
		try:
			link_supplier_to_items(pi.supplier, item_codes)
			frappe.db.release_savepoint(sp)
		except Exception:
			frappe.db.rollback(save_point=sp)
			frappe.log_error(title="Purchase Desk: link supplier to items failed", message=frappe.get_traceback())

	if allocations:
		from ssplbilling.api.reconcile_api import post_reconciliation

		for alloc in allocations:
			alloc["invoice_type"] = "Purchase Invoice"
			alloc["invoice_name"] = pi.name
		post_reconciliation("Supplier", pi.supplier, allocations, company=pi.company)

	return result


@frappe.whitelist()
def link_supplier_to_items(supplier, items):
    """
    Link a supplier to multiple items in the Item Master (Item Supplier table).
    `items` can be a JSON string or list of item codes.

    Adds only the missing Item Supplier rows directly; a full Item save per item ran every
    Item validation and hook and took about a second for a 30-item bill.
    """
    if isinstance(items, str):
        items = json.loads(items)

    if not supplier or not items:
        return {"status": "error", "message": "Supplier and items are required"}

    if not frappe.db.exists("Supplier", supplier):
        return {"status": "error", "message": f"Supplier {supplier} not found"}

    item_codes = set(frappe.get_all("Item", filters={"name": ["in", list(set(items))]}, pluck="name"))
    if not item_codes:
        return {"status": "success", "linked_count": 0}

    already_linked = set(
        frappe.get_all(
            "Item Supplier",
            filters={"parenttype": "Item", "parent": ["in", list(item_codes)], "supplier": supplier},
            pluck="parent",
        )
    )
    missing = sorted(item_codes - already_linked)
    if not missing:
        return {"status": "success", "linked_count": 0}

    max_idx = dict(
        frappe.get_all(
            "Item Supplier",
            filters={"parenttype": "Item", "parent": ["in", missing]},
            fields=["parent", {"MAX": "idx", "as": "idx"}],
            group_by="parent",
            as_list=True,
        )
    )
    for item_code in missing:
        frappe.get_doc(
            {
                "doctype": "Item Supplier",
                "parent": item_code,
                "parenttype": "Item",
                "parentfield": "supplier_items",
                "idx": (max_idx.get(item_code) or 0) + 1,
                "supplier": supplier,
                "supplier_part_no": "",
            }
        ).db_insert()
        frappe.clear_document_cache("Item", item_code)

    return {"status": "success", "linked_count": len(missing)}


@frappe.whitelist()
def map_items_as_gst_item(items):
	"""Enable custom_is_gst_item (GST Item checkbox) in the Item Master for multiple items.

	One update for the unmarked items instead of a full Item save per item."""
	if isinstance(items, str):
		items = json.loads(items)

	if not items:
		return {"status": "error", "message": "Items are required"}

	rows = frappe.get_all(
		"Item", filters={"name": ["in", list(set(items))]}, fields=["name", "custom_is_gst_item"]
	)
	to_mark = [r.name for r in rows if not r.custom_is_gst_item]
	if to_mark:
		# modified is bumped so the item delta sync picks up the new flag
		frappe.db.set_value("Item", {"name": ["in", to_mark]}, "custom_is_gst_item", 1)
		for item_code in to_mark:
			frappe.clear_document_cache("Item", item_code)

	return {
		"status": "success",
		"updated_count": len(to_mark),
		"already_marked": len(rows) - len(to_mark),
		"total": len(items),
	}


@frappe.whitelist()
def update_item_order_quantities(item_code, min_order_qty, max_order_qty, safety_stock=None, custom_max_stock=None):
	"""Update min_order_qty, custom_max_order_qty, custom_max_stock, and safety_stock in Item Master."""
	if not item_code:
		frappe.throw("Item Code is required")

	doc = frappe.get_doc("Item", item_code)
	doc.min_order_qty = frappe.utils.flt(min_order_qty)
	doc.custom_max_order_qty = frappe.utils.flt(max_order_qty)
	if custom_max_stock is not None:
		doc.custom_max_stock = frappe.utils.flt(custom_max_stock)
	if safety_stock is not None:
		doc.safety_stock = frappe.utils.flt(safety_stock)
	doc.flags.ignore_permissions = True
	doc.save()
	return {"status": "success", "message": "Updated successfully"}


@frappe.whitelist()
def update_items_order_quantities(items):
	"""Update min_order_qty, custom_max_order_qty, custom_max_stock, and safety_stock in bulk for multiple items."""
	if isinstance(items, str):
		items = json.loads(items)

	if not items:
		return {"status": "error", "message": "Items are required"}

	for item in items:
		item_code = item.get("item_code")
		if not item_code:
			continue

		if frappe.db.exists("Item", item_code):
			doc = frappe.get_doc("Item", item_code)
			doc.min_order_qty = frappe.utils.flt(item.get("min_order_qty"))
			
			if "custom_max_stock" in item:
				doc.custom_max_stock = frappe.utils.flt(item.get("custom_max_stock"))
			if "custom_max_order_qty" in item:
				doc.custom_max_order_qty = frappe.utils.flt(item.get("custom_max_order_qty"))

			if item.get("safety_stock") is not None:
				doc.safety_stock = frappe.utils.flt(item.get("safety_stock"))
			# Pack size / schemes only when sent (Stock Status Report); schemes replace the whole table.
			from ssplbilling.api.item_api import _set_ordering_fields

			_set_ordering_fields(doc, item)
			doc.flags.ignore_permissions = True
			doc.save()

	return {"status": "success", "message": "Updated all items successfully"}


@frappe.whitelist()
def get_stock_report_filters(company=None):
	"""Returns list of warehouses and suppliers for the filters."""
	wh_filters = {"disabled": 0}
	if company:
		wh_filters["company"] = company
	warehouses = frappe.get_all("Warehouse", filters=wh_filters, fields=["name"], order_by="name asc")
	# Only suppliers linked to at least one item (Item Supplier), the link the supplier filter matches on.
	suppliers = frappe.db.sql(
		"""
		SELECT s.name, s.supplier_name
		FROM `tabSupplier` s
		WHERE s.disabled = 0
			AND EXISTS (
				SELECT 1 FROM `tabItem Supplier` isup
				WHERE isup.supplier = s.name AND isup.parenttype = 'Item'
			)
		ORDER BY s.supplier_name ASC
		""",
		as_dict=True,
	)
	return {
		"warehouses": [w.name for w in warehouses],
		"suppliers": [{"id": s.name, "name": s.supplier_name} for s in suppliers],
		# All enabled suppliers, with or without items: the dropdown heading shows "listed of total".
		"total_suppliers": frappe.db.count("Supplier", {"disabled": 0}),
	}


def _parse_supplier_list(supplier):
	"""Supplier filter arrives as a JSON list of ids, a list, or a single id. Returns a list of ids."""
	if not supplier:
		return []
	if isinstance(supplier, str):
		s = supplier.strip()
		if s.startswith("["):
			try:
				supplier = json.loads(s)
			except ValueError:
				supplier = [s]
		else:
			supplier = [s]
	return [str(x).strip() for x in supplier if x and str(x).strip()]


# Sales blocks returned per item for the Suggest panel's month-count variables:
# sales_30d (MAS1..MAS12, WAS1..WAS12, HMS1..HMS12) and sales_7d (HWS1..HWS12).
SALES_30D_BUCKETS = 12
SALES_7D_BUCKETS = 52


@frappe.whitelist()
def get_stock_report_data(
	company=None, warehouse=None, supplier=None, negative_only=False, avg_months=6, week_months=12
):
	"""Returns stock report data (one row per item, stock summed across warehouses) with
	actual stock = book stock + draft purchase qty - draft sales qty, and weekly and monthly average sales qty.

	Weekly average = net qty sold in the last 28 days / 4.
	Monthly average = net qty sold in the last (avg_months * 30) days / avg_months (default 6).
	Highest weekly = largest net qty sold in any one 7-day week of the last week_months months (default 12).
	Highest monthly = largest net qty sold in any one calendar month of the last avg_months calendar
	months (the current, partial month counts as one of them).
	Returns are netted off (return invoices carry negative qty).
	Avg order / last order come from Purchase Invoices only (see _add_purchase_order_stats).
	sales_30d / sales_7d = net qty per 30-day / 7-day block counted back from today ([0] = the latest),
	SALES_30D_BUCKETS / SALES_7D_BUCKETS blocks.
	Last-year / two-years-ago demand and the seasonal forecast come from _add_seasonal_stats.
	"""
	conditions = []
	values = {}

	query = """
		SELECT
			bin.item_code,
			item.item_name,
			item.stock_uom,
			SUM(bin.actual_qty) as actual_stock,
			item.safety_stock,
			item.custom_max_stock as max_stock,
			item.min_order_qty,
			item.custom_pack_size as pack_size,
			item.disabled,
			(SELECT GROUP_CONCAT(supplier SEPARATOR ', ') FROM `tabItem Supplier` WHERE parent = bin.item_code) as suppliers
		FROM
			`tabBin` bin
		INNER JOIN
			`tabItem` item ON bin.item_code = item.item_code
		INNER JOIN
			`tabWarehouse` wh ON bin.warehouse = wh.name
	"""

	if company:
		conditions.append("wh.company = %(company)s")
		values["company"] = company

	if warehouse:
		conditions.append("bin.warehouse = %(warehouse)s")
		values["warehouse"] = warehouse

	suppliers = _parse_supplier_list(supplier)
	if suppliers:
		conditions.append("""
			bin.item_code IN (
				SELECT parent FROM `tabItem Supplier` WHERE supplier IN %(suppliers)s
			)
		""")
		values["suppliers"] = tuple(suppliers)

	if conditions:
		query += " WHERE " + " AND ".join(conditions)

	query += " GROUP BY bin.item_code, item.item_name, item.stock_uom, item.safety_stock, item.custom_max_stock, item.min_order_qty, item.custom_pack_size, item.disabled"

	query += " ORDER BY bin.item_code ASC"

	data = frappe.db.sql(query, values, as_dict=True)

	# Actual stock = book stock + draft purchase qty - draft sales qty (same figure billing uses),
	# summed over the warehouses in scope.
	from ssplbilling.api.stock_utils import get_draft_invoice_qtys_batch, get_draft_purchase_qtys_batch

	if warehouse:
		scope = [warehouse]
	elif company:
		scope = frappe.get_all("Warehouse", filters={"company": company}, pluck="name")
	else:
		scope = None
	def _per_item(qtys):
		out = {}
		for (item_code, _wh), qty in qtys.items():
			out[item_code] = out.get(item_code, 0.0) + qty
		return out

	draft_purchase = _per_item(get_draft_purchase_qtys_batch(scope))
	draft_sales = _per_item(get_draft_invoice_qtys_batch(scope))
	for row in data:
		row["book_stock"] = frappe.utils.flt(row.actual_stock, 3)
		row["draft_purchase"] = frappe.utils.flt(draft_purchase.get(row.item_code, 0.0), 3)
		row["draft_sales"] = frappe.utils.flt(draft_sales.get(row.item_code, 0.0), 3)
		row["actual_stock"] = frappe.utils.flt(row.book_stock + row.draft_purchase - row.draft_sales, 3)

	# convert javascript/frontend boolean to python boolean/int
	if str(negative_only).lower() in ["true", "1"]:
		data = [row for row in data if row.actual_stock < 0]
	if not data:
		return data

	avg_months = max(1, frappe.utils.cint(avg_months) or 6)
	week_months = max(1, frappe.utils.cint(week_months) or 12)
	today = frappe.utils.getdate()
	sales_values = {
		"from_month": frappe.utils.add_days(today, -30 * avg_months),
		"from_week": frappe.utils.add_days(today, -28),
		"from_high_week": frappe.utils.add_months(today, -week_months),
		"today": today,
		"from_cal_month": frappe.utils.get_first_day(frappe.utils.add_months(today, -(avg_months - 1))),
		"from_30d_buckets": frappe.utils.add_days(today, -30 * SALES_30D_BUCKETS + 1),
		"from_7d_buckets": frappe.utils.add_days(today, -7 * SALES_7D_BUCKETS + 1),
	}
	# Company / warehouse / supplier scope of the sales queries (this one and _add_seasonal_stats).
	scope_conditions = []
	scope_values = {}
	if company:
		scope_conditions.append("si.company = %(company)s")
		scope_values["company"] = company
	if warehouse:
		scope_conditions.append("sii.warehouse = %(warehouse)s")
		scope_values["warehouse"] = warehouse
	if suppliers:
		# Only the suppliers' items: reads their invoice lines via the item_code index, not the whole period.
		scope_conditions.append(
			"sii.item_code IN (SELECT parent FROM `tabItem Supplier` WHERE supplier IN %(suppliers)s)"
		)
		scope_values["suppliers"] = tuple(suppliers)
	sales_conditions = [
		"si.docstatus = 1",
		"si.posting_date BETWEEN LEAST(%(from_month)s, %(from_high_week)s, %(from_cal_month)s,"
		" %(from_30d_buckets)s, %(from_7d_buckets)s) AND %(today)s",
		*scope_conditions,
	]
	sales_values.update(scope_values)

	sales = frappe.db.sql(
		f"""
		SELECT
			sii.item_code,
			si.posting_date >= %(from_month)s as in_avg_window,
			CASE WHEN si.posting_date >= %(from_cal_month)s
				THEN DATE_FORMAT(si.posting_date, '%%Y-%%m') ELSE '' END as cal_month,
			si.posting_date >= %(from_week)s as in_week_window,
			CASE WHEN si.posting_date >= %(from_high_week)s
				THEN FLOOR(DATEDIFF(%(today)s, si.posting_date) / 7) ELSE -1 END as week_bucket,
			CASE WHEN si.posting_date >= %(from_30d_buckets)s
				THEN FLOOR(DATEDIFF(%(today)s, si.posting_date) / 30) ELSE -1 END as bucket_30d,
			CASE WHEN si.posting_date >= %(from_7d_buckets)s
				THEN FLOOR(DATEDIFF(%(today)s, si.posting_date) / 7) ELSE -1 END as bucket_7d,
			SUM(sii.stock_qty) as qty
		FROM `tabSales Invoice Item` sii
		INNER JOIN `tabSales Invoice` si ON sii.parent = si.name
		WHERE {" AND ".join(sales_conditions)}
		GROUP BY sii.item_code, in_avg_window, in_week_window, cal_month, week_bucket, bucket_30d, bucket_7d
		""",
		sales_values,
		as_dict=True,
	)
	# Per item: net qty in the monthly-average window, per calendar month, in the last 28 days,
	# and per 7-day week (counted back from today) of the last week_months months.
	month_totals = {}
	month_buckets = {}
	week_totals = {}
	week_buckets = {}
	buckets_30d = {}
	buckets_7d = {}
	for r in sales:
		qty = frappe.utils.flt(r.qty)
		if r.in_avg_window:
			month_totals[r.item_code] = month_totals.get(r.item_code, 0.0) + qty
		if r.cal_month:
			mb = month_buckets.setdefault(r.item_code, {})
			mb[r.cal_month] = mb.get(r.cal_month, 0.0) + qty
		if r.in_week_window:
			week_totals[r.item_code] = week_totals.get(r.item_code, 0.0) + qty
		if r.week_bucket >= 0:
			wb = week_buckets.setdefault(r.item_code, {})
			wb[r.week_bucket] = wb.get(r.week_bucket, 0.0) + qty
		if 0 <= r.bucket_30d < SALES_30D_BUCKETS:
			b = buckets_30d.setdefault(r.item_code, [0.0] * SALES_30D_BUCKETS)
			b[int(r.bucket_30d)] += qty
		if 0 <= r.bucket_7d < SALES_7D_BUCKETS:
			b = buckets_7d.setdefault(r.item_code, [0.0] * SALES_7D_BUCKETS)
			b[int(r.bucket_7d)] += qty

	for row in data:
		mb = month_buckets.get(row.item_code, {})
		wb = week_buckets.get(row.item_code, {})
		row["weekly_avg_sales"] = frappe.utils.flt(week_totals.get(row.item_code, 0.0) / 4, 2)
		row["monthly_avg_sales"] = frappe.utils.flt(month_totals.get(row.item_code, 0.0) / avg_months, 2)
		# Highest single week (last week_months) / month (last avg_months); a period with no sales counts as 0.
		row["highest_weekly_sales"] = frappe.utils.flt(max([0.0, *wb.values()]), 2)
		row["highest_monthly_sales"] = frappe.utils.flt(max([0.0, *mb.values()]), 2)
		# Net qty per 30-day / 7-day block counted back from today ([0] = the latest): Suggest's MAS<n> etc.
		row["sales_30d"] = [
			frappe.utils.flt(q, 3) for q in buckets_30d.get(row.item_code, [0.0] * SALES_30D_BUCKETS)
		]
		row["sales_7d"] = [
			frappe.utils.flt(q, 3) for q in buckets_7d.get(row.item_code, [0.0] * SALES_7D_BUCKETS)
		]

	_add_seasonal_stats(data, today, scope_conditions, scope_values)
	_add_purchase_order_stats(data, company, warehouse, suppliers, sales_values["from_month"])
	_add_ordering_params(data, suppliers)

	# Best sellers first: highest monthly sale, then highest weekly sale, then item code.
	data.sort(key=lambda r: (-r.highest_monthly_sales, -r.highest_weekly_sales, r.item_code))
	return data


# Last-year sales blocks returned per item for the Suggest panel's L<y>Y<n>M<±o> variables: 30-day blocks around
# today's date 1 … LY_YEARS years ago, LY_BLOCKS_BACK before it and LY_BLOCKS_AHEAD after it.
LY_YEARS = 2
LY_BLOCKS_BACK = 12
LY_BLOCKS_AHEAD = 12


def _add_seasonal_stats(data, today, scope_conditions, scope_values):
	"""Sets last-year demand figures on each row, for the Suggest panel's seasonal formulas.

	last_year_30d = per year back (index 0 = last year, 1 = two years ago), net qty per 30-day block around
	                today's date that year (A). Block k is at index k + LY_BLOCKS_BACK, k from -LY_BLOCKS_BACK
	                to LY_BLOCKS_AHEAD: block 0 = A-29 … A (the MAS1 window, a year back), block 1 = A+1 … A+30
	                (the coming month), block -1 = A-59 … A-30.
	yoy_growth       = last 90 days / the same 90 days last year (blocks -2 … 0), kept within 0.5 to 2
	                   (1 when last year's 90 days sold nothing)
	forecast_monthly = expected monthly sale over the coming 3 months. With ly_3m / l2y_3m = blocks 1 … 3 of
	                   last year / two years ago, / 3: when the item was selling a year ago (has_last_year;
	                   a 0 in ly_3m is then a real off season), (0.6 * ly_3m + 0.4 * l2y_3m) * yoy_growth if two
	                   years ago sold in that window, else ly_3m * yoy_growth.
	                   Otherwise monthly_avg_sales (too new, or idle last year: last year's figures don't apply)
	has_last_year    = 1 when the item has an invoice in blocks -2 … 3 of last year (about 90 days either side)
	Returns are netted off. Reads only those years' windows, not the time in between.
	"""
	flt = frappe.utils.flt
	count = LY_BLOCKS_BACK + 1 + LY_BLOCKS_AHEAD
	values = {**scope_values}
	blocks_sql = []
	for y in range(1, LY_YEARS + 1):
		anchor = frappe.utils.add_years(today, -y)
		values[f"a{y}"] = anchor
		values[f"from{y}"] = frappe.utils.add_days(anchor, -30 * LY_BLOCKS_BACK - 29)
		values[f"to{y}"] = frappe.utils.add_days(anchor, 30 * LY_BLOCKS_AHEAD)
		blocks_sql.append(
			f"CASE WHEN si.posting_date BETWEEN %(from{y})s AND %(to{y})s"
			f" THEN -FLOOR(DATEDIFF(%(a{y})s, si.posting_date) / 30) END as b{y}"
		)
	conditions = [
		"si.docstatus = 1",
		f"si.posting_date BETWEEN %(from{LY_YEARS})s AND %(to1)s",
		*scope_conditions,
	]
	rows = frappe.db.sql(
		f"""
		SELECT sii.item_code, {", ".join(blocks_sql)}, SUM(sii.stock_qty) as qty
		FROM `tabSales Invoice Item` sii
		INNER JOIN `tabSales Invoice` si ON sii.parent = si.name
		WHERE {" AND ".join(conditions)}
		GROUP BY sii.item_code, {", ".join(f"b{y}" for y in range(1, LY_YEARS + 1))}
		""",
		values,
		as_dict=True,
	)
	by_item = {}
	had_last_year = set()
	for r in rows:
		years = by_item.setdefault(r.item_code, [[0.0] * count for _ in range(LY_YEARS)])
		for y in range(1, LY_YEARS + 1):
			k = r.get(f"b{y}")
			if k is None:
				continue
			k = int(k)
			if -LY_BLOCKS_BACK <= k <= LY_BLOCKS_AHEAD:
				years[y - 1][k + LY_BLOCKS_BACK] += flt(r.qty)
				if y == 1 and -2 <= k <= 3:
					had_last_year.add(r.item_code)

	def span(blocks, first, last):
		return sum(blocks[k + LY_BLOCKS_BACK] for k in range(first, last + 1))

	for row in data:
		years = by_item.get(row.item_code) or [[0.0] * count for _ in range(LY_YEARS)]
		ly_3m = span(years[0], 1, 3) / 3
		l2y_3m = span(years[1], 1, 3) / 3
		ly_recent = span(years[0], -2, 0)
		recent = sum(flt(q) for q in (row.get("sales_30d") or [])[:3])
		growth = min(2.0, max(0.5, recent / ly_recent)) if ly_recent > 0 else 1.0
		has_last_year = 1 if row.item_code in had_last_year else 0
		if has_last_year:
			forecast = ((0.6 * ly_3m + 0.4 * l2y_3m) if l2y_3m > 0 else ly_3m) * growth
		else:
			forecast = flt(row.get("monthly_avg_sales"))
		row["last_year_30d"] = [[flt(q, 3) for q in blocks] for blocks in years]
		row["yoy_growth"] = flt(growth, 2)
		row["forecast_monthly"] = flt(max(0.0, forecast), 2)
		row["has_last_year"] = has_last_year


def _add_purchase_order_stats(data, company, warehouse, suppliers, from_date):
	"""Sets avg_order_qty and last_order_* on each row, from submitted, non-return Purchase Invoices only.

	An order is one invoice: its lines for the item are summed (stock qty).
	avg_order_qty = mean order qty over invoices posted on or after from_date (the Avg Months window).
	last_order_qty / _date / _supplier / _invoice = the item's latest invoice, however old.
	"""
	conditions = ["pi.docstatus = 1", "pi.is_return = 0"]
	values = {"from_date": from_date}
	if company:
		conditions.append("pi.company = %(company)s")
		values["company"] = company
	if warehouse:
		conditions.append("pii.warehouse = %(warehouse)s")
		values["warehouse"] = warehouse
	if suppliers:
		conditions.append("pii.item_code IN (SELECT parent FROM `tabItem Supplier` WHERE supplier IN %(suppliers)s)")
		values["suppliers"] = tuple(suppliers)

	orders = frappe.db.sql(
		f"""
		SELECT item_code, invoice, supplier, posting_date, qty, rn FROM (
			SELECT
				pii.item_code,
				pi.name as invoice,
				pi.supplier,
				pi.posting_date,
				SUM(pii.stock_qty) as qty,
				ROW_NUMBER() OVER (
					PARTITION BY pii.item_code
					ORDER BY pi.posting_date DESC, pi.posting_time DESC, pi.name DESC
				) as rn
			FROM `tabPurchase Invoice Item` pii
			INNER JOIN `tabPurchase Invoice` pi ON pii.parent = pi.name
			WHERE {" AND ".join(conditions)}
			GROUP BY pii.item_code, pi.name, pi.supplier, pi.posting_date, pi.posting_time
		) t
		WHERE rn = 1 OR posting_date >= %(from_date)s
		""",
		values,
		as_dict=True,
	)

	from_date = frappe.utils.getdate(from_date)
	last = {}
	window = {}
	for o in orders:
		if o.rn == 1:
			last[o.item_code] = o
		if frappe.utils.getdate(o.posting_date) >= from_date:
			window.setdefault(o.item_code, []).append(frappe.utils.flt(o.qty))

	for row in data:
		qtys = window.get(row.item_code)
		row["avg_order_qty"] = frappe.utils.flt(sum(qtys) / len(qtys), 2) if qtys else 0.0
		lo = last.get(row.item_code)
		row["last_order_qty"] = frappe.utils.flt(lo.qty, 2) if lo else 0.0
		row["last_order_date"] = str(lo.posting_date) if lo else None
		row["last_order_supplier"] = lo.supplier if lo else None
		row["last_order_invoice"] = lo.invoice if lo else None


@frappe.whitelist()
def get_supplier_ordering_params(supplier):
	"""Lead time / order cycle days (0 = not set) and Suggest formulas ("" = not set) of one supplier.
	Suggest reads them fresh on each click, so a supplier edited after the report loaded is picked up."""
	p = (
		frappe.db.get_value(
			"Supplier",
			supplier,
			[
				"custom_lead_time_days",
				"custom_order_cycle_days",
				"custom_suggest_safety_formula",
				"custom_suggest_min_order_formula",
			],
			as_dict=True,
		)
		or {}
	)
	return {
		"lead_time_days": frappe.utils.cint(p.get("custom_lead_time_days")),
		"order_cycle_days": frappe.utils.cint(p.get("custom_order_cycle_days")),
		"safety_formula": (p.get("custom_suggest_safety_formula") or "").strip(),
		"min_order_formula": (p.get("custom_suggest_min_order_formula") or "").strip(),
	}


@frappe.whitelist(methods=["POST"])
def set_supplier_ordering_params(
	supplier, lead_time_days=None, order_cycle_days=None, safety_formula=None, min_order_formula=None
):
	"""Writes one supplier's lead time / order cycle days and Suggest formulas (Suggest panel); a value
	left out is kept. Returns the saved values, as get_supplier_ordering_params does."""
	doc = frappe.get_doc("Supplier", supplier)
	doc.check_permission("write")
	for key, value in (("custom_lead_time_days", lead_time_days), ("custom_order_cycle_days", order_cycle_days)):
		if value is not None and value != "":
			doc.set(key, max(0, frappe.utils.cint(value)))
	for key, value in (
		("custom_suggest_safety_formula", safety_formula),
		("custom_suggest_min_order_formula", min_order_formula),
	):
		if value is not None:
			doc.set(key, str(value).strip()[:500])
	doc.save()
	return get_supplier_ordering_params(supplier)


def _add_ordering_params(data, suppliers):
	"""Sets what the report's Suggest button needs on each row. Suggest runs for one supplier at a time,
	so the fields are filled only when exactly one supplier is selected (else order_supplier is None).

	order_supplier = the selected supplier.
	lead_time_days / order_cycle_days = its custom fields (0 = not set).
	schemes = all of the item's active Item Scheme rows valid today (shown in the Schemes column);
	Suggest uses only those for order_supplier or for any supplier.
	"""
	supplier = suppliers[0] if len(suppliers) == 1 else None
	p = get_supplier_ordering_params(supplier) if supplier else {}
	for row in data:
		row["order_supplier"] = supplier
		row["lead_time_days"] = p.get("lead_time_days", 0)
		row["order_cycle_days"] = p.get("order_cycle_days", 0)

	item_codes = [row.item_code for row in data]
	today = frappe.utils.getdate()
	schemes = {}
	for sc in frappe.get_all(
		"Item Scheme",
		filters={
			"parenttype": "Item",
			"parentfield": "custom_item_schemes",
			"parent": ["in", item_codes],
			"active": 1,
		},
		fields=[
			"parent",
			"supplier",
			"scheme_type",
			"min_qty",
			"free_qty",
			"discount_value",
			"valid_from",
			"valid_to",
		],
		order_by="min_qty asc",
	):
		if sc.valid_from and frappe.utils.getdate(sc.valid_from) > today:
			continue
		if sc.valid_to and frappe.utils.getdate(sc.valid_to) < today:
			continue
		schemes.setdefault(sc.parent, []).append(sc)

	for row in data:
		row["schemes"] = [
			{
				"supplier": sc.supplier,
				"scheme_type": sc.scheme_type,
				"min_qty": frappe.utils.flt(sc.min_qty),
				"free_qty": frappe.utils.flt(sc.free_qty),
				"discount_value": frappe.utils.flt(sc.discount_value),
			}
			for sc in schemes.get(row.item_code, [])
		]


def _purchase_name_taken(name):
	"""A bill name is free only when neither it nor its mirror name (`<name>/`) is used."""
	from ssplbilling.api.automatic_entries_api import mirror_name_for

	return bool(
		frappe.db.exists("Purchase Invoice", name)
		or frappe.db.exists("Purchase Invoice", mirror_name_for(name))
	)


def name_mirrored_purchase_invoice(doc, method=None, ae=None):
	"""Autoname for a bill in a mirrored purchase series. Named like sales bills: the bill keeps
	the plain series name and its mirror is `<name>/`, so numbers whose bill or mirror name is
	already taken (including older bills that carry the "/" themselves) are skipped."""
	if doc.doctype != "Purchase Invoice":
		return
	if doc.name:
		return

	if ae is None:
		try:
			from ssplbilling.api.automatic_entries_api import get_automatic_entries
			ae = get_automatic_entries()
		except Exception:
			return

	from ssplbilling.api.purchase_mirror_api import should_mirror_purchase_invoice

	naming_series = doc.naming_series
	if not naming_series or not ae or not should_mirror_purchase_invoice(naming_series, ae):
		return

	from frappe.model.naming import make_autoname

	# The series counter can fall behind bills already saved, so skip numbers that are taken.
	for _ in range(1000):
		name = make_autoname(naming_series, doc=doc)
		if not _purchase_name_taken(name):
			break
	doc.name = name
