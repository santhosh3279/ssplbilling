import frappe
from frappe.utils import flt, getdate


def _batch_item(item_code):
	item = frappe.db.get_value(
		"Item",
		item_code,
		["name", "item_name", "has_batch_no", "create_new_batch", "has_expiry_date", "shelf_life_in_days"],
		as_dict=True,
	)
	if not item:
		frappe.throw(f"Item {item_code} not found")
	if not item.has_batch_no:
		frappe.throw(f"Item {item_code} is not batch tracked")
	return item


# Per-item batch stock in Redis: {batch_no: {warehouse: qty}}. Dropped on every batch Stock Ledger
# Entry (stock_utils.queue_batch_qty_invalidation); the expiry is only a safety net.
BATCH_QTY_CACHE_TTL = 6 * 60 * 60


def batch_qty_cache_key(item_code):
	return f"ssplbilling:batch_qty:{item_code}"


def get_batch_qty_map(item_code):
	"""{batch_no: {warehouse: qty}} for every batch of an item, from Redis or the stock ledger.

	for_stock_levels keeps expired batches in the totals, so every listed batch shows its real stock."""
	key = batch_qty_cache_key(item_code)
	cached = frappe.cache().get_value(key)
	if cached is not None:
		return cached

	from erpnext.stock.doctype.batch.batch import get_batch_qty

	qty_map = {}
	for row in get_batch_qty(item_code=item_code, for_stock_levels=True) or []:
		by_warehouse = qty_map.setdefault(row.get("batch_no"), {})
		wh = row.get("warehouse")
		by_warehouse[wh] = by_warehouse.get(wh, 0) + flt(row.get("qty"))
	frappe.cache().set_value(key, qty_map, expires_in_sec=BATCH_QTY_CACHE_TTL)
	return qty_map


def _warehouse_scope(warehouse):
	"""Warehouses a batch qty counts in: None for all, the warehouse itself, or a group's leaves."""
	if not warehouse:
		return None
	row = frappe.db.get_value("Warehouse", warehouse, ["lft", "rgt", "is_group"], as_dict=True)
	if not row or not row.is_group:
		return {warehouse}
	return set(
		frappe.get_all("Warehouse", filters={"lft": [">=", row.lft], "rgt": ["<=", row.rgt]}, pluck="name")
	)


@frappe.whitelist()
def get_item_batches(item_code, warehouse=None):
	"""Enabled batches of an item, newest first, with stock in the warehouse (all warehouses when blank).
	Batch stock comes from the Redis batch qty cache; the batch list and prices are read live."""
	item = _batch_item(item_code)
	batches = frappe.get_all(
		"Batch",
		filters={"item": item_code, "disabled": 0},
		fields=["name", "manufacturing_date", "expiry_date", "supplier", "creation"],
		order_by="creation desc",
	)

	scope = _warehouse_scope(warehouse)
	qty = {
		batch_no: sum(q for wh, q in by_warehouse.items() if scope is None or wh in scope)
		for batch_no, by_warehouse in get_batch_qty_map(item_code).items()
	}

	from ssplbilling.api.pricelist_api import get_batch_price_map

	prices = get_batch_price_map(item_code, [b.name for b in batches])
	today = getdate()
	return {
		"item_code": item.name,
		"item_name": item.item_name,
		"create_new_batch": item.create_new_batch,
		"has_expiry_date": item.has_expiry_date,
		"shelf_life_in_days": item.shelf_life_in_days,
		# Selling lists a new batch can be priced in
		"selling_price_lists": frappe.get_all(
			"Price List", filters={"enabled": 1, "selling": 1}, pluck="name", order_by="name"
		),
		"batches": [
			{
				"batch_no": b.name,
				"manufacturing_date": str(b.manufacturing_date) if b.manufacturing_date else "",
				"expiry_date": str(b.expiry_date) if b.expiry_date else "",
				"expired": bool(b.expiry_date and getdate(b.expiry_date) < today),
				"supplier": b.supplier or "",
				"qty": qty.get(b.name, 0),
				"prices": prices.get(b.name, {}),
			}
			for b in batches
		],
	}


@frappe.whitelist()
def create_batch(item_code, batch_id=None, manufacturing_date=None, expiry_date=None, supplier=None, prices=None):
	"""Create a Batch. A blank batch_id is numbered by the item's series, which needs Automatically
	Create New Batch on the item; a blank expiry is set by Batch from the item's shelf life.
	prices: optional {price_list: rate} saved as this batch's prices."""
	item = _batch_item(item_code)
	batch_id = (batch_id or "").strip()
	if not batch_id and not item.create_new_batch:
		frappe.throw("Batch ID is required: the item does not create batch numbers automatically")
	if batch_id and frappe.db.exists("Batch", batch_id):
		frappe.throw(f"Batch {batch_id} already exists")

	batch = frappe.new_doc("Batch")
	batch.item = item_code
	batch.batch_id = batch_id or None
	batch.manufacturing_date = manufacturing_date or None
	batch.expiry_date = expiry_date or None
	batch.supplier = supplier or None
	batch.insert()

	from ssplbilling.api.pricelist_api import set_batch_price

	saved = {}
	for price_list, rate in (frappe.parse_json(prices) or {}).items():
		if float(rate or 0) > 0:
			set_batch_price(item_code, batch.name, price_list, rate)
			saved[price_list] = float(rate)
	return {
		"batch_no": batch.name,
		"manufacturing_date": str(batch.manufacturing_date) if batch.manufacturing_date else "",
		"expiry_date": str(batch.expiry_date) if batch.expiry_date else "",
		"expired": False,
		"supplier": batch.supplier or "",
		"qty": 0,
		"prices": saved,
	}
