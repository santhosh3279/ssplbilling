import json
import frappe
from frappe import _
from erpnext.controllers.accounts_controller import get_taxes_and_charges as _erpnext_tax_rows
from ssplbilling.api.stock_utils import get_draft_invoice_qty
from ssplbilling.api.discount_rule_api import get_rule_price_lists


def _apply_tax_template(doc, template_name, doctype, cost_center="", is_inclusive=0):
    """Populate doc.taxes from an ERPNext tax template using the official helper.

    Uses erpnext.controllers.accounts_controller.get_taxes_and_charges which
    copies every field from the template row and strips system/child-table fields,
    rather than manually copying a subset of fields.
    """
    doc.taxes_and_charges = template_name
    rows = _erpnext_tax_rows(doctype, template_name) or []
    doc.set("taxes", rows)
    if cost_center or is_inclusive:
        for tax in doc.taxes:
            if cost_center and not tax.cost_center:
                tax.cost_center = cost_center
            if is_inclusive and "GST" in (tax.account_head or ""):
                tax.included_in_print_rate = 1

def enforce_ignore_pricing_rule(doc, method=None):
    """Always keep ignore_pricing_rule=1 on Sales Invoice before save."""
    doc.ignore_pricing_rule = 1

def sync_gst_category(doc, method=None):
    """Sync the latest gst_category from Customer/Supplier master on validation."""
    party_type = None
    party_field = None
    if doc.doctype in ("Sales Invoice", "Sales Order", "Quotation"):
        party_type = "Customer"
        party_field = "customer" if doc.doctype != "Quotation" else "party_name"
    elif doc.doctype in ("Purchase Invoice", "Purchase Order"):
        party_type = "Supplier"
        party_field = "supplier"

    if party_type and party_field:
        party = doc.get(party_field)
        if party:
            latest_gst_category = frappe.db.get_value(party_type, party, "gst_category")
            if latest_gst_category:
                doc.gst_category = latest_gst_category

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
def get_item_details(item_code, price_list="Standard Selling", warehouse=None):
    """Look up item by code or barcode. Returns item details + stock + rate."""
    barcode_item = frappe.db.get_value("Item Barcode", {"barcode": item_code}, "parent")
    if barcode_item:
        item_code = barcode_item

    if not frappe.db.exists("Item", item_code):
        # Case-insensitive fallback
        canonical = frappe.db.get_value("Item", {"item_code": ["like", item_code]}, "item_code")
        if canonical:
            item_code = canonical
        else:
            return {"found": False, "item_code": item_code}

    item = frappe.get_cached_doc("Item", item_code)
    wh = warehouse or frappe.db.get_single_value("Stock Settings", "default_warehouse") or ""

    rate = frappe.db.get_value(
        "Item Price",
        {"batch_no": ["is", "not set"], "item_code": item_code, "price_list": price_list, "selling": 1},
        "price_list_rate",
    ) or item.standard_rate or 0

    stock_qty = 0
    if wh:
        stock_qty = (
            frappe.db.get_value("Bin", {"item_code": item_code, "warehouse": wh}, "actual_qty")
            or 0
        )
        stock_qty = float(stock_qty) - get_draft_invoice_qty(item_code, wh)

    return {
        "found": True,
        "item_code": item.item_code,
        "item_name": item.item_name,
        "uom": item.stock_uom,
        "rate": float(rate),
        "stock_qty": float(stock_qty),
        "warehouse": wh,
        "tax_rate": _get_item_tax_rate(item.item_code),
    }


@frappe.whitelist()
def search_items(query, price_list="Standard Selling"):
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
        filters={"disabled": 0, "is_sales_item": 1},
        fields=["item_code", "item_name", "stock_uom as uom", "standard_rate"],
        limit=20,
        order_by="item_name asc",
    )

    wh = frappe.db.get_single_value("Stock Settings", "default_warehouse") or ""
    for item in items:
        item["rate"] = float(
            frappe.db.get_value(
                "Item Price",
                {"batch_no": ["is", "not set"], "item_code": item["item_code"], "price_list": price_list, "selling": 1},
                "price_list_rate",
            )
            or item.get("standard_rate")
            or 0
        )
        item["stock_qty"] = (
            float(
                frappe.db.get_value("Bin", {"item_code": item["item_code"], "warehouse": wh}, "actual_qty")
                or 0
            ) - get_draft_invoice_qty(item["item_code"], wh)
        ) if wh else 0
        item["warehouse"] = wh
        item["found"] = True
        item["tax_rate"] = _get_item_tax_rate(item["item_code"])

    return items


@frappe.whitelist()
def get_item_insight(item_code, customer=None, warehouse=None, price_list=None):
    """Get stock across warehouses, last purchase by customer, all price list rates."""
    wh = warehouse or frappe.db.get_single_value("Stock Settings", "default_warehouse") or ""
    item_info = frappe.db.get_value("Item", item_code, ["item_name", "stock_uom"], as_dict=True) or {}

    stock = frappe.get_all(
        "Bin",
        filters={"item_code": item_code},
        fields=["warehouse", "actual_qty", "reserved_qty", "projected_qty"],
    )
    for s in stock:
        s["actual_qty"] = float(s["actual_qty"] or 0) - get_draft_invoice_qty(item_code, s.warehouse)
        s["reserved_qty"] = float(s["reserved_qty"] or 0)

    previous_purchases = []
    if customer:
        rows = frappe.db.sql(
            """
            SELECT si.name, si.posting_date as date, sii.rate, sii.qty, sii.discount_percentage as discount
            FROM `tabSales Invoice Item` sii
            JOIN `tabSales Invoice` si ON si.name = sii.parent
            WHERE sii.item_code = %s AND si.customer = %s AND si.docstatus = 1
            ORDER BY si.posting_date DESC, si.creation DESC
            LIMIT 5
            """,
            (item_code, customer),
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

    selling_pls = frappe.get_all(
        "Item Price",
        filters={"batch_no": ["is", "not set"], "item_code": item_code, "selling": 1},
        fields=["price_list as name", "price_list_rate as rate", "currency"],
        order_by="price_list_rate asc",
    )
    buying_pls = frappe.get_all(
        "Item Price",
        filters={"batch_no": ["is", "not set"], "item_code": item_code, "buying": 1},
        fields=["price_list as name", "price_list_rate as rate", "currency"],
        order_by="price_list_rate asc",
    )
    price_lists = []
    for pl in buying_pls:
        price_lists.append({"name": pl["name"], "rate": float(pl["rate"] or 0), "currency": pl["currency"], "type": "buying"})
    for pl in selling_pls:
        price_lists.append({"name": pl["name"], "rate": float(pl["rate"] or 0), "currency": pl["currency"], "type": "selling"})

    return {
        "item_name": item_info.get("item_name"),
        "uom": item_info.get("stock_uom"),
        "stock": stock,
        "previous_purchases": previous_purchases,
        "price_lists": price_lists,
    }


@frappe.whitelist()
def create_sales_invoice(data=None, **kwargs):
    """Create Sales Invoice in Draft."""
    if not data:
        data = frappe.form_dict.get("data")
    if not data:
        fd = dict(frappe.form_dict)
        fd.pop("cmd", None)
        if fd.get("customer"):
            data = fd
    if isinstance(data, str):
        data = json.loads(data)

    if not data.get("customer"):
        frappe.throw("Customer is required")
    if not data.get("items"):
        frappe.throw("At least one item is required")

    si = frappe.new_doc("Sales Invoice")
    si.customer = data["customer"]
    if data.get("customer_address"):
        si.customer_address = data["customer_address"]
    si.posting_date = data.get("date") or frappe.utils.today()
    si.set_posting_time = 1
    si.naming_series = data.get("naming_series", "SINV-.YY.-")
    si.is_return = data.get("is_return", 0)
    si.update_stock = 1
    if data.get("price_list"):
        si.selling_price_list = data["price_list"]
    if data.get("cost_center"):
        si.cost_center = data["cost_center"]

    if float(data.get("additional_discount_amount") or 0) > 0:
        si.discount_amount = float(data["additional_discount_amount"])
        si.apply_discount_on = "Net Total"
    elif data.get("discount_percentage"):
        si.additional_discount_percentage = float(data["discount_percentage"])

    for item in data["items"]:
        disc = float(item.get("discount_percentage") or 0)
        price_list_rate = float(item.get("price_list_rate") or item["rate"])
        rate = float(item["rate"]) if not disc else round(price_list_rate * (1 - disc / 100), 9)
        qty = float(item["qty"])
        if si.is_return:
            qty = -abs(qty)
        row = {
            "item_code": item["item_code"],
            "qty": qty,
            "price_list_rate": price_list_rate,
            "discount_percentage": disc,
            "rate": rate,
        }
        if frappe.get_meta("Sales Invoice Item").has_field("allow_zero_valuation_rate"):
            row["allow_zero_valuation_rate"] = 1
        if item.get("warehouse"):
            row["warehouse"] = item["warehouse"]
        cost_center = item.get("cost_center") or data.get("cost_center") or ""
        if cost_center:
            row["cost_center"] = cost_center
        if item.get("income_account"):
            row["income_account"] = item["income_account"]
        si.append("items", row)

    if data.get("tax_template"):
        _apply_tax_template(
            si, 
            data["tax_template"], 
            "Sales Taxes and Charges Template", 
            data.get("cost_center", ""),
            is_inclusive=data.get("is_inclusive", 0)
        )

    if data.get("taxes"):
        for tax in data["taxes"]:
            si.append("taxes", {
                "charge_type": tax.get("charge_type", "Actual"),
                "account_head": tax.get("account_head"),
                "description": tax.get("description", "Taxes and Charges"),
                "tax_amount": float(tax.get("tax_amount", 0)),
                "cost_center": tax.get("cost_center") or data.get("cost_center") or "",
            })
    elif data.get("freight_amount") and data.get("freight_account"):
        # Fallback for explicit freight fields if 'taxes' array not present
        si.append("taxes", {
            "charge_type": "Actual",
            "account_head": data["freight_account"],
            "description": "Freight Charges",
            "tax_amount": float(data["freight_amount"]),
            "cost_center": data.get("cost_center") or "",
        })

    for row in data.get("incentive_system") or []:
        si.append("incentive_system", {
            "employee": row.get("employee"),
            "role": row.get("role"),
            "points": row.get("points") or 0,
        })

    # Custom address fields
    si.custom_customer_name = data.get("custom_customer_name") or ""
    si.custom_address_line1 = data.get("custom_address_line1") or ""
    si.custom_address_line2 = data.get("custom_address_line2") or ""
    si.custom_mobile_number = data.get("custom_mobile_number") or ""
    si.custom_remarks = data.get("custom_remarks") or ""

    si.ignore_pricing_rule = 1
    si.flags.ignore_pricing_rule = True
    si.due_date = frappe.utils.today()
    if str(si.due_date) < str(si.posting_date):
        si.due_date = si.posting_date
    if si.get("payment_schedule"):
        si.payment_schedule = []
    si.insert()
    si.db_set("ignore_pricing_rule", 1, update_modified=False)
    if data.get("price_list"):
        si.db_set("selling_price_list", data["price_list"], update_modified=False)

    return {
        "invoice_name": si.name,
        "grand_total": float(si.grand_total),
        "status": "Draft",
        "payment_mode": data.get("payment_mode", "Cash"),
    }


@frappe.whitelist()
def delete_sales_invoice(invoice_name):
    frappe.delete_doc("Sales Invoice", invoice_name)
    return {"status": "Deleted"}

@frappe.whitelist()
def get_naming_series(doctypes=None):
    """Get available naming series for specified DocTypes. Defaults to Sales Invoice."""
    if not doctypes:
        doctypes = ["Sales Invoice"]
    if isinstance(doctypes, str):
        if doctypes.startswith("["):
            doctypes = json.loads(doctypes)
        else:
            doctypes = [doctypes]

    def _get_series_for_doctype(doctype):
        try:
            prop_value = frappe.db.get_value(
                "Property Setter",
                {"doc_type": doctype, "field_name": "naming_series", "property": "options"},
                "value",
            )
            if prop_value:
                return [s.strip() for s in prop_value.split("\n") if s.strip()]
        except Exception:
            pass
        try:
            meta = frappe.get_meta(doctype)
            sf = meta.get_field("naming_series")
            if sf and sf.options:
                return [s.strip() for s in sf.options.split("\n") if s.strip()]
        except Exception:
            pass
        return []

    all_series = []
    for dt in doctypes:
        all_series.extend(_get_series_for_doctype(dt))

    # Return unique sorted series. Fallback if none found.
    result = sorted(list(set(all_series)))
    return result if result else ["SINV-.YY.-"]


@frappe.whitelist()
def get_next_bill_no(naming_series="SINV-.YY.-"):
    """Get the next number in the naming series."""
    try:
        from frappe.model.naming import parse_naming_series
        return parse_naming_series(naming_series)
    except Exception:
        return naming_series + "???"


@frappe.whitelist()
def update_sales_invoice(data=None, **kwargs):
    """Update an existing Draft Sales Invoice."""
    if not data: data = frappe.form_dict.get("data")
    if isinstance(data, str): data = json.loads(data)

    invoice_name = data.get("invoice_name")
    si = frappe.get_doc("Sales Invoice", invoice_name)
    
    if si.customer != data["customer"]:
        si.customer = data["customer"]
        si.customer_address = data.get("customer_address")
        si.shipping_address_name = None
        si.contact_person = None
        si.contact_display = None
        si.contact_mobile = None
        si.contact_email = None
        si.address_display = None
        si.tax_category = None
        si.gst_category = None
        si.billing_address_gstin = None
        si.customer_name = None
        si.place_of_supply = None
    elif data.get("customer_address"):
        si.customer_address = data["customer_address"]

    si.is_return = data.get("is_return", 0)
    if data.get("price_list"):
        si.selling_price_list = data["price_list"]
    
    # Update posting_date if provided
    if data.get("date"):
        si.posting_date = data["date"] or si.posting_date
    si.set_posting_time = 1

    if float(data.get("additional_discount_amount") or 0) > 0:
        si.discount_amount = float(data["additional_discount_amount"])
        si.additional_discount_percentage = 0
        si.apply_discount_on = "Net Total"
    else:
        si.discount_amount = 0
        si.additional_discount_percentage = float(data.get("discount_percentage", 0))
    
    if data.get("cost_center"):
        si.cost_center = data["cost_center"]

    si.items = []
    for item in data["items"]:
        disc = float(item.get("discount_percentage") or 0)
        price_list_rate = float(item.get("price_list_rate") or item["rate"])
        rate = float(item["rate"]) if not disc else round(price_list_rate * (1 - disc / 100), 9)
        qty = float(item["qty"])
        if si.is_return:
            qty = -abs(qty)
        row = {
            "item_code": item["item_code"],
            "qty": qty,
            "price_list_rate": price_list_rate,
            "discount_percentage": disc,
            "rate": rate,
        }
        if frappe.get_meta("Sales Invoice Item").has_field("allow_zero_valuation_rate"):
            row["allow_zero_valuation_rate"] = 1
        if item.get("warehouse"):
            row["warehouse"] = item["warehouse"]
        cost_center = item.get("cost_center") or data.get("cost_center") or ""
        if cost_center:
            row["cost_center"] = cost_center
        if item.get("income_account"):
            row["income_account"] = item["income_account"]
        si.append("items", row)

    if data.get("tax_template"):
        _apply_tax_template(
            si, 
            data["tax_template"], 
            "Sales Taxes and Charges Template", 
            data.get("cost_center", ""),
            is_inclusive=data.get("is_inclusive", 0)
        )

    if data.get("taxes"):
        if not data.get("tax_template"):
            si.taxes = []
        for tax in data["taxes"]:
            si.append("taxes", {
                "charge_type": tax.get("charge_type", "Actual"),
                "account_head": tax.get("account_head"),
                "description": tax.get("description", "Taxes and Charges"),
                "tax_amount": float(tax.get("tax_amount", 0)),
                "cost_center": tax.get("cost_center") or data.get("cost_center") or "",
            })
    elif data.get("freight_amount") and data.get("freight_account"):
        # Fallback for explicit freight fields if 'taxes' array not present
        si.taxes = []
        si.append("taxes", {
            "charge_type": "Actual",
            "account_head": data["freight_account"],
            "description": "Freight Charges",
            "tax_amount": float(data["freight_amount"]),
            "cost_center": data.get("cost_center") or "",
        })
    elif not data.get("tax_template"):
        # No template, no explicit taxes, no freight — clear the table
        si.taxes = []

    si.set("incentive_system", [])
    for row in data.get("incentive_system") or []:
        si.append("incentive_system", {
            "employee": row.get("employee"),
            "role": row.get("role"),
            "points": row.get("points") or 0,
        })

    # Custom address fields
    si.custom_customer_name = data.get("custom_customer_name") or ""
    si.custom_address_line1 = data.get("custom_address_line1") or ""
    si.custom_address_line2 = data.get("custom_address_line2") or ""
    si.custom_mobile_number = data.get("custom_mobile_number") or ""
    si.custom_remarks = data.get("custom_remarks") or ""

    si.ignore_pricing_rule = 1
    si.flags.ignore_pricing_rule = True
    si.due_date = frappe.utils.today()
    if str(si.due_date) < str(si.posting_date):
        si.due_date = si.posting_date
    if si.get("payment_schedule"):
        si.payment_schedule = []
    si.save()
    si.db_set("ignore_pricing_rule", 1, update_modified=False)
    if data.get("price_list"):
        si.db_set("selling_price_list", data["price_list"], update_modified=False)
    return {"invoice_name": si.name, "grand_total": float(si.grand_total)}


@frappe.whitelist()
def get_discount_rules():
    """Fetch all enabled Discount Rule entries with their child lines."""
    rules = frappe.get_all(
        "Discount Rule",
        filters={"enabled": 1},
        fields=[
            "name", "rule_name", "price_list", "discount_type", "applies_to",
            "product_group", "min_quantity", "free_quantity", "recursive", "apply_in_all_uom",
            "percentage_discount", "custom_logic_type", "start_date", "end_date", "enabled",
        ],
        order_by="rule_name asc",
    )
    price_lists = get_rule_price_lists([r["name"] for r in rules])
    for rule in rules:
        rule["price_lists"] = price_lists.get(rule["name"], [])
        rule["items"] = frappe.get_all(
            "Discount Rule Item",
            filters={"parent": rule["name"]},
            fields=["item_code", "item_name", "uom"],
            order_by="idx asc",
        ) if rule.get("applies_to") == "Item Code" else []

        rule["custom_logic_rows"] = frappe.get_all(
            "Discount Rule Custom Logic",
            filters={"parent": rule["name"]},
            fields=["min_quantity", "nos", "percentage"],
            order_by="idx asc",
        ) if rule.get("discount_type") == "Custom Logic" else []

        rule["x_to_y_table"] = frappe.get_all(
            "Discount Rule X to Y",
            filters={"parent": rule["name"]},
            fields=["item_code", "item_name", "min_quantity", "free_item_code", "free_item_name", "free_item_quantity", "free_item_price"],
            order_by="idx asc",
        ) if rule.get("discount_type") == "X to Y product discount" else []
    return rules


@frappe.whitelist()
def get_sync_metadata(company=None):
    """Fetch Sales/Purchase Tax Templates, Price Lists, Cost Centers and Warehouses for synchronization."""
    tax_filters = {"disabled": 0}
    cost_filters = {"disabled": 0, "is_group": 0}
    warehouse_filters = {"disabled": 0, "is_group": 0}

    if company:
        tax_filters["company"] = company
        cost_filters["company"] = company
        warehouse_filters["company"] = company

    sales_taxes = frappe.get_all("Sales Taxes and Charges Template", filters=tax_filters, fields=["name"])
    purchase_taxes = frappe.get_all("Purchase Taxes and Charges Template", filters=tax_filters, fields=["name"])
    price_lists = frappe.get_all("Price List", filters={"enabled": 1}, fields=["name", "buying"])
    cost_centers = frappe.get_all("Cost Center", filters=cost_filters, fields=["name"])
    warehouses = frappe.get_all("Warehouse", filters=warehouse_filters, fields=["name"])

    return {
        "sales_tax_template": [t.name for t in sales_taxes],
        "sales_tax_templates": [t.name for t in sales_taxes],
        "purchase_tax_templates": [t.name for t in purchase_taxes],
        "price_lists": [p.name for p in price_lists],
        "purchase_price_lists": [p.name for p in price_lists if p.buying],
        "cost_centers": [c.name for c in cost_centers],
        "warehouses": [w.name for w in warehouses],
    }


@frappe.whitelist()
def submit_sales_invoice(invoice_name):
    """Submit a Draft Sales Invoice (docstatus 0 → 1)."""
    if not invoice_name or not frappe.db.exists("Sales Invoice", invoice_name):
        frappe.throw("Sales Invoice not found")

    si = frappe.get_doc("Sales Invoice", invoice_name)
    if si.docstatus != 0:
        frappe.throw("Invoice is already submitted or cancelled")

    si.flags.ignore_permissions = True
    si.submit()

    return {"invoice_name": si.name, "docstatus": si.docstatus}


def set_suffix_for_original_invoice(doc, method=None):
    if doc.doctype != "Sales Invoice":
        return
    if doc.name:
        return

    try:
        from ssplbilling.api.automatic_entries_api import get_automatic_entries, _sales_mirror_series
        ae = get_automatic_entries()
    except Exception:
        return

    if not ae or not ae.alternative_company:
        return

    naming_series = doc.naming_series
    if not naming_series:
        return

    allowed = _sales_mirror_series(ae)
    should_suffix = False
    for prefix in allowed:
        if naming_series == prefix or naming_series.startswith(prefix):
            should_suffix = True
            break

    if should_suffix:
        from frappe.model.naming import make_autoname
        generated_name = make_autoname(naming_series, doc=doc)
        if not generated_name.endswith("/"):
            doc.name = f"{generated_name}/"



