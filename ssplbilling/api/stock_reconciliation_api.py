import json
import frappe
from frappe import _
from frappe.utils import flt, nowdate, nowtime

@frappe.whitelist()
def get_items_for_reconciliation(warehouse=None):
    """Get all items with their current stock for a warehouse."""
    if not warehouse:
        warehouse = frappe.db.get_single_value("Stock Settings", "default_warehouse")
    
    if not warehouse:
        frappe.throw(_("Please provide a warehouse or set a default warehouse in Stock Settings"))

    # Get all items that have stock in this warehouse or are active
    items = frappe.db.sql("""
        SELECT 
            i.item_code, 
            i.item_name, 
            i.stock_uom as uom,
            IFNULL(b.actual_qty, 0) as current_qty,
            COALESCE(NULLIF(b.valuation_rate, 0), NULLIF(i.valuation_rate, 0), NULLIF(i.standard_rate, 0), 0) as current_valuation_rate
        FROM 
            `tabItem` i
        LEFT JOIN 
            `tabBin` b ON i.item_code = b.item_code AND b.warehouse = %s
        WHERE 
            i.disabled = 0 AND i.is_stock_item = 1
        ORDER BY 
            i.item_name ASC
    """, (warehouse,), as_dict=1)

    for item in items:
        item.current_qty = flt(item.current_qty)
        item.current_valuation_rate = flt(item.current_valuation_rate)
        item.qty = item.current_qty  # Default target qty to current qty
        item.valuation_rate = item.current_valuation_rate  # Default target rate to current valuation rate

    return _split_by_batch(items, warehouse)


def _split_by_batch(items, warehouse):
    """Batch items are counted per batch, so each batch with stock gets its own row."""
    from erpnext.stock.doctype.batch.batch import get_batch_qty

    batch_items = set(frappe.get_all("Item", filters={"has_batch_no": 1}, pluck="name"))
    out = []
    for item in items:
        if item.item_code not in batch_items:
            out.append(item)
            continue
        qty = {}
        for row in get_batch_qty(item_code=item.item_code, warehouse=warehouse, for_stock_levels=True) or []:
            qty[row.get("batch_no")] = qty.get(row.get("batch_no"), 0) + flt(row.get("qty"))
        for batch_no, batch_qty in sorted(qty.items()):
            if not batch_qty:
                continue
            row = frappe._dict(item)
            row.batch_no = batch_no
            row.current_qty = row.qty = batch_qty
            out.append(row)
    return out


def _fallback_valuation_rate(item_code, warehouse, company):
    """Rate per stock UOM for a row entered without one; 0 when none is known.

    ERPNext's own fallback never reaches the buying price here: it only runs for a blank rate,
    and remove_items_with_no_change fills a blank rate with the current one (0) first.
    """
    rate = flt(frappe.db.get_value("Bin", {"item_code": item_code, "warehouse": warehouse}, "valuation_rate"))
    if rate:
        return rate

    item = frappe.db.get_value(
        "Item", item_code, ["valuation_rate", "standard_rate", "stock_uom"], as_dict=True
    )
    if not item:
        return 0
    if flt(item.valuation_rate):
        return flt(item.valuation_rate)

    # Only a price in the stock UOM and company currency is comparable to a valuation rate
    prices = frappe.get_all(
        "Item Price",
        filters={"batch_no": ["is", "not set"], 
            "item_code": item_code,
            "buying": 1,
            "currency": frappe.get_cached_value("Company", company, "default_currency"),
            "price_list_rate": [">", 0],
        },
        fields=["price_list", "price_list_rate", "uom"],
        order_by="modified desc",
    )
    prices = [p for p in prices if not p.uom or p.uom == item.stock_uom]
    if prices:
        default_list = frappe.db.get_single_value("Buying Settings", "buying_price_list")
        price = next((p for p in prices if p.price_list == default_list), prices[0])
        return flt(price.price_list_rate)
    return flt(item.standard_rate)


def _append_item(sr, item, warehouse, valuation_rate):
    row = {
        "item_code": item["item_code"],
        "warehouse": item.get("warehouse") or warehouse,
        "qty": flt(item["qty"]),
        "valuation_rate": valuation_rate,
    }
    if item.get("batch_no"):
        # Batch fields instead of a bundle: ERPNext builds the bundle on submit
        row["batch_no"] = item["batch_no"]
        row["use_serial_batch_fields"] = 1
    if row["qty"] and not row["valuation_rate"]:
        row["valuation_rate"] = _fallback_valuation_rate(row["item_code"], row["warehouse"], sr.company)
    sr.append("items", row)

@frappe.whitelist()
def create_stock_reconciliation(data=None, **kwargs):
    """Create a Stock Reconciliation document in Draft."""
    if not data:
        data = frappe.form_dict.get("data")
    if isinstance(data, str):
        data = json.loads(data)

    if not data.get("items"):
        frappe.throw(_("At least one item is required"))

    sr = frappe.new_doc("Stock Reconciliation")
    sr.posting_date = data.get("posting_date") or nowdate()
    sr.posting_time = data.get("posting_time") or nowtime()
    sr.company = data.get("company") or frappe.db.get_single_value("Global Defaults", "default_company")
    sr.purpose = data.get("purpose") or "Stock Reconciliation"
    sr.custom_remarks = data.get("remarks") or ""
    sr.set_posting_time = 1

    for item in data["items"]:
        _append_item(sr, item, data.get("warehouse"), flt(item.get("valuation_rate") or item.get("current_valuation_rate") or 0))

    sr.insert()
    return {
        "name": sr.name,
        "status": "Draft",
    }

@frappe.whitelist()
def update_stock_reconciliation(data=None, **kwargs):
    """Update an existing Draft Stock Reconciliation."""
    if not data:
        data = frappe.form_dict.get("data")
    if isinstance(data, str):
        data = json.loads(data)

    name = data.get("name")
    if not name:
        frappe.throw(_("Stock Reconciliation name is required for update"))
        
    sr = frappe.get_doc("Stock Reconciliation", name)
    if sr.docstatus != 0:
        frappe.throw(_("Only Draft Stock Reconciliations can be updated"))

    sr.posting_date = data.get("posting_date") or sr.posting_date
    sr.posting_time = data.get("posting_time") or sr.posting_time
    sr.purpose = data.get("purpose") or sr.purpose
    if "remarks" in data:
        sr.custom_remarks = data.get("remarks") or ""
    if data.get("company"):
        sr.company = data["company"]
    
    sr.items = []
    for item in data["items"]:
        _append_item(sr, item, data.get("warehouse"), flt(item.get("valuation_rate") or 0))
    
    sr.save()
    return {"name": sr.name, "status": "Draft"}

@frappe.whitelist()
def get_stock_reconciliation_purposes():
    """Get all available purposes for Stock Reconciliation."""
    meta = frappe.get_meta("Stock Reconciliation")
    options = meta.get_field("purpose").options
    if options:
        return [o.strip() for o in options.split("\n") if o.strip()]
    return ["Stock Reconciliation", "Opening Stock"]

@frappe.whitelist()
def get_stock_reconciliations(query="", limit=20, posting_date=None, docstatus=None):
    """List Stock Reconciliations. `limit=0` lists all of them."""
    filters = {}
    if docstatus is not None:
        filters["docstatus"] = docstatus
    else:
        filters["docstatus"] = ["<", 2]
        
    if posting_date:
        filters["posting_date"] = posting_date
        
    kwargs = dict(
        filters=filters,
        fields=["name", "posting_date", "company", "modified", "docstatus"],
        limit=int(limit),
        order_by="modified desc",
    )
    if query:
        kwargs["or_filters"] = {
            "name": ["like", f"%{query}%"],
        }
    entries = frappe.get_all("Stock Reconciliation", **kwargs)
    for entry in entries:
        entry["customer_name"] = entry.get("company")
        if not posting_date:
            # The list spans dates, so each row shows its own
            entry["customer_name"] = f"{frappe.utils.formatdate(entry.posting_date, 'dd-MM-yyyy')} {entry.company or ''}"
    return entries

@frappe.whitelist()
def get_stock_reconciliation(name):
    """Fetch a Stock Reconciliation with its items."""
    doc = frappe.get_all("Stock Reconciliation", 
        filters={"name": name},
        fields=["name", "posting_date", "company", "docstatus", "purpose", "custom_remarks"]
    )
    if not doc:
        frappe.throw(_("Stock Reconciliation {0} not found").format(name))
    
    sr = doc[0]
    items = frappe.get_all("Stock Reconciliation Item",
        filters={"parent": name},
        fields=["item_code", "item_name", "warehouse", "stock_uom", "qty", "valuation_rate", "current_qty", "current_valuation_rate", "batch_no"],
        order_by="idx asc"
    )

    return {
        "name": sr.name,
        "posting_date": str(sr.posting_date),
        "purpose": sr.purpose,
        "remarks": sr.custom_remarks or "",
        "company": sr.company,
        "docstatus": sr.docstatus,
        "items": [
            {
                "item_code": item.item_code,
                "item_name": item.item_name,
                "warehouse": item.warehouse,
                "uom": item.stock_uom,
                "qty": flt(item.qty),
                "valuation_rate": flt(item.valuation_rate),
                "current_qty": flt(item.current_qty),
                "current_valuation_rate": flt(item.current_valuation_rate),
                "batch_no": item.batch_no or "",
            }
            for item in items
        ],
    }

@frappe.whitelist()
def submit_stock_reconciliation(name):
    """Submit a Draft Stock Reconciliation."""
    if not name:
        frappe.throw(_("Stock Reconciliation name is required"))
    
    sr = frappe.get_doc("Stock Reconciliation", name)
    if sr.docstatus == 0:
        # Keep the draft's own date; without the flag ERPNext resets it to now on submit
        sr.set_posting_time = 1
        # Drafts saved without a rate would be refused on submit
        for row in sr.items:
            if row.qty and not row.valuation_rate and not row.allow_zero_valuation_rate:
                row.valuation_rate = _fallback_valuation_rate(row.item_code, row.warehouse, sr.company)
        sr.submit()
        return {"name": sr.name, "status": "Submitted"}
    elif sr.docstatus == 1:
        return {"name": sr.name, "status": "Already Submitted"}
    else:
        frappe.throw(_("Stock Reconciliation {0} is already cancelled").format(name))
