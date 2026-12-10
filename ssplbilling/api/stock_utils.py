import frappe
import json

def _draft_item_rows(parent_doctype, child_doctype):
	"""Item rows of all draft invoices of `parent_doctype`.

	The child table has no docstatus index, so filtering it directly scans every invoice line ever
	posted (~0.2-1 s, on every save). Starting from the parent's drafts and joining on the indexed
	`parent` column reads only the draft lines (~5 ms)."""
	return frappe.db.sql(
		f"""SELECT child.item_code, child.warehouse, child.qty
		   FROM `tab{parent_doctype}` parent
		   JOIN `tab{child_doctype}` child
		     ON child.parent = parent.name AND child.parenttype = %(parenttype)s
		   WHERE parent.docstatus = 0""",
		{"parenttype": parent_doctype},
		as_dict=True,
	)


def get_draft_invoice_qtys_from_redis():
	"""Fetch draft invoice quantities from Redis cache. If not present, query database and cache it."""
	cache_key = "ssplbilling:draft_invoice_qtys"
	cached = frappe.cache().get_value(cache_key)
	if cached is not None:
		try:
			return json.loads(cached)
		except Exception:
			pass

	# Cache miss: query database for all draft Sales Invoices
	rows = _draft_item_rows("Sales Invoice", "Sales Invoice Item")
	
	qtys = {}
	for r in rows:
		if not r.item_code or not r.warehouse:
			continue
		key = f"{r.item_code}:{r.warehouse}"
		qtys[key] = qtys.get(key, 0.0) + float(r.qty or 0)

	frappe.cache().set_value(cache_key, json.dumps(qtys))
	return qtys

def get_draft_purchase_qtys_from_redis():
	"""Fetch draft purchase invoice quantities from Redis cache. If not present, query database and cache it."""
	cache_key = "ssplbilling:draft_purchase_qtys"
	cached = frappe.cache().get_value(cache_key)
	if cached is not None:
		try:
			return json.loads(cached)
		except Exception:
			pass

	# Cache miss: query database for all draft Purchase Invoices
	rows = _draft_item_rows("Purchase Invoice", "Purchase Invoice Item")
	
	qtys = {}
	for r in rows:
		if not r.item_code or not r.warehouse:
			continue
		key = f"{r.item_code}:{r.warehouse}"
		qtys[key] = qtys.get(key, 0.0) + float(r.qty or 0)

	frappe.cache().set_value(cache_key, json.dumps(qtys))
	return qtys

def get_draft_invoice_qty(item_code, warehouse=None):
	"""Return the sum of quantities of an item in draft Sales Invoices using Redis cache."""
	qtys_raw = get_draft_invoice_qtys_from_redis()
	total = 0.0
	for k, v in qtys_raw.items():
		parts = k.split(":")
		if len(parts) == 2:
			ic, wh = parts
			if ic == item_code:
				if not warehouse or wh == warehouse:
					total += float(v)
	return total

def get_draft_purchase_qty(item_code, warehouse=None):
	"""Return the sum of quantities of an item in draft Purchase Invoices using Redis cache."""
	qtys_raw = get_draft_purchase_qtys_from_redis()
	total = 0.0
	for k, v in qtys_raw.items():
		parts = k.split(":")
		if len(parts) == 2:
			ic, wh = parts
			if ic == item_code:
				if not warehouse or wh == warehouse:
					total += float(v)
	return total

def get_draft_invoice_qtys_batch(warehouse=None):
	"""Return a map of {(item_code, warehouse): qty} for draft Sales Invoices from Redis cache."""
	qtys_raw = get_draft_invoice_qtys_from_redis()
	qtys = {}
	for k, v in qtys_raw.items():
		parts = k.split(":")
		if len(parts) == 2:
			item_code, wh = parts
			if not warehouse:
				qtys[(item_code, wh)] = float(v)
			elif isinstance(warehouse, (list, tuple, set)):
				if wh in warehouse:
					qtys[(item_code, wh)] = float(v)
			elif wh == warehouse:
				qtys[(item_code, wh)] = float(v)
	return qtys

def get_draft_purchase_qtys_batch(warehouse=None):
	"""Return a map of {(item_code, warehouse): qty} for draft Purchase Invoices from Redis cache."""
	qtys_raw = get_draft_purchase_qtys_from_redis()
	qtys = {}
	for k, v in qtys_raw.items():
		parts = k.split(":")
		if len(parts) == 2:
			item_code, wh = parts
			if not warehouse:
				qtys[(item_code, wh)] = float(v)
			elif isinstance(warehouse, (list, tuple, set)):
				if wh in warehouse:
					qtys[(item_code, wh)] = float(v)
			elif wh == warehouse:
				qtys[(item_code, wh)] = float(v)
	return qtys

def get_item_available_stock(item_code, warehouse, draft_qtys=None, purchase_qtys=None):
	"""Compute the live available qty (Bin actual_qty minus draft invoice qty plus draft purchase qty) for one
	item+warehouse, plus the item's total draft (redis) qty across all warehouses.

	The warehouse-scoped draft quantities and Bin valuation rate let warehouse-scoped client caches
	recompute `redis_stock` / `valuation_rate` exactly as get_all_items_detailed would."""
	if draft_qtys is None:
		draft_qtys = get_draft_invoice_qtys_from_redis()
	if purchase_qtys is None:
		purchase_qtys = get_draft_purchase_qtys_from_redis()
	bin_row = frappe.db.get_value(
		"Bin", {"item_code": item_code, "warehouse": warehouse}, ["actual_qty", "valuation_rate"], as_dict=True
	) or {}
	return _available_stock_payload(
		item_code,
		warehouse,
		bin_row,
		_index_qtys_by_item(draft_qtys).get(item_code, {}),
		_index_qtys_by_item(purchase_qtys).get(item_code, {}),
	)


def _index_qtys_by_item(qtys_raw):
	"""{item_code: {warehouse: qty}} from a raw "item:warehouse" -> qty draft map, built in one pass.

	Broadcasts used to rescan the whole raw map six times per bill line; with many open drafts
	that made the after-commit stock broadcast grow with draft count x bill lines."""
	by_item = {}
	for key, qty in qtys_raw.items():
		parts = key.split(":")
		if len(parts) != 2:
			continue
		by_warehouse = by_item.setdefault(parts[0], {})
		by_warehouse[parts[1]] = by_warehouse.get(parts[1], 0.0) + float(qty)
	return by_item


def _available_stock_payload(item_code, warehouse, bin_row, draft_by_warehouse, purchase_by_warehouse):
	"""stock_update payload for one item+warehouse from its Bin row and per-warehouse draft maps."""
	if warehouse:
		draft_qty = draft_by_warehouse.get(warehouse, 0.0)
		draft_purchase_qty = purchase_by_warehouse.get(warehouse, 0.0)
	else:
		draft_qty = sum(draft_by_warehouse.values())
		draft_purchase_qty = sum(purchase_by_warehouse.values())
	return {
		"item_code": item_code,
		"warehouse": warehouse,
		"qty": float(bin_row.get("actual_qty") or 0) - draft_qty + draft_purchase_qty,
		"redis_stock": sum(draft_by_warehouse.values()),
		"redis_purchase_stock": sum(purchase_by_warehouse.values()),
		"draft_qty": draft_qty,
		"draft_purchase_qty": draft_purchase_qty,
		# Per-warehouse drafts let all-warehouse caches sum only their company's warehouses.
		"draft_by_warehouse": dict(draft_by_warehouse),
		"draft_purchase_by_warehouse": dict(purchase_by_warehouse),
		"valuation_rate": float(bin_row.get("valuation_rate") or 0),
	}

def publish_stock_update(item_code, warehouse):
	"""Broadcast the live stock/redis-stock figures for an item+warehouse to all clients after commit."""
	if item_code and warehouse:
		_queue_stock_pairs([(item_code, warehouse)])


def publish_stock_ledger_update(doc, method=None):
	"""Doc event (Stock Ledger Entry after_insert): queue a stock update for the entry's item+warehouse.

	Covers every stock movement (Stock Entry, Delivery Note, Purchase Receipt, Stock Reconciliation,
	repack, invoice submit/cancel), so client item caches can rely on realtime updates instead of
	refetching."""
	if not doc or not doc.item_code or not doc.warehouse:
		return
	_queue_stock_pairs([(doc.item_code, doc.warehouse)])
	if doc.get("batch_no") or doc.get("serial_and_batch_bundle") or doc.get("has_batch_no"):
		queue_batch_qty_invalidation([doc.item_code])


def _pending_state():
	"""This transaction's queued stock broadcast, created with its after-commit/rollback hooks."""
	state = getattr(frappe.local, "_sspl_stock_pending", None)
	if state is None:
		state = frappe.local._sspl_stock_pending = {"pairs": {}, "caches": set(), "batch_items": set()}
		frappe.db.after_commit.add(_flush_stock_updates)
		frappe.db.after_rollback.add(_discard_stock_updates)
	return state


def _drop_batch_qty_cache(item_codes):
	from ssplbilling.api.batch_api import batch_qty_cache_key

	for item_code in item_codes:
		frappe.cache().delete_value(batch_qty_cache_key(item_code))


def queue_batch_qty_invalidation(item_codes):
	"""Drop the items' Redis batch qty now and again after commit (or rollback), in case a read later
	in this transaction rebuilt it from uncommitted ledger rows. The after-commit stock_update_batch
	names them in `batch_items`, so clients refresh their cached batch lists."""
	item_codes = [ic for ic in item_codes if ic]
	if not item_codes:
		return
	_drop_batch_qty_cache(item_codes)
	_pending_state()["batch_items"].update(item_codes)


def _queue_stock_pairs(pairs, stale_cache_key=None):
	"""Collect (item_code, warehouse) pairs touched in this transaction; one stock_update_batch
	covering all of them goes out after commit, when the Bin holds the final quantity.

	A submit used to send three batches (on_update, on_submit and the Stock Ledger Entries);
	every hook and ledger entry of the transaction now lands in the same message. Nothing is
	sent on rollback. `stale_cache_key` names a draft-qty cache to drop again before the
	figures are computed (and on rollback), in case it was rebuilt from uncommitted rows."""
	state = _pending_state()
	state["pairs"].update(dict.fromkeys(pairs))
	if stale_cache_key:
		state["caches"].add(stale_cache_key)


def _flush_stock_updates():
	state = getattr(frappe.local, "_sspl_stock_pending", None)
	frappe.local._sspl_stock_pending = None
	if not state:
		return
	for key in state["caches"]:
		frappe.cache().delete_value(key)
	batch_items = sorted(state.get("batch_items") or ())
	_drop_batch_qty_cache(batch_items)
	if state["pairs"] or batch_items:
		frappe.publish_realtime(
			"stock_update_batch",
			{"updates": _stock_payloads(state["pairs"]), "batch_items": batch_items},
			after_commit=False,
		)


def _discard_stock_updates():
	state = getattr(frappe.local, "_sspl_stock_pending", None)
	frappe.local._sspl_stock_pending = None
	for key in (state or {}).get("caches", ()):
		frappe.cache().delete_value(key)
	_drop_batch_qty_cache((state or {}).get("batch_items", ()))


def _iter_item_warehouse_pairs(doc):
	"""Yield (item_code, warehouse) for every line on the doc AND on its pre-save
	version. Including the pre-save rows means a line removed by a draft edit still
	triggers a rebroadcast, so the freed stock for the removed item+warehouse is
	pushed to clients even though it is no longer on the current doc."""
	docs = [doc]
	before = doc.get_doc_before_save() if hasattr(doc, "get_doc_before_save") else None
	if before is not None:
		docs.append(before)
	for d in docs:
		for row in d.get("items", []):
			if row.item_code and row.warehouse:
				yield row.item_code, row.warehouse

def _publish_stock_updates_for_doc(doc, stale_cache_key=None):
	"""Queue stock updates for every distinct item+warehouse touched by a document,
	spanning both its current and pre-save line items."""
	if doc is None:
		return
	pairs = list(dict.fromkeys(_iter_item_warehouse_pairs(doc)))
	if not pairs:
		return
	_queue_stock_pairs(pairs, stale_cache_key)
	# Public catalogues receive an invalidation, never private draft bill details.
	from ssplbilling.api.offer_sync import queue_catalogue_stock_invalidation
	queue_catalogue_stock_invalidation([item_code for item_code, _ in pairs])


def _stock_payloads(pairs):
	"""stock_update payloads for many (item_code, warehouse) pairs, sent as one
	stock_update_batch message: a 70-line bill used to fan out into 70 socket messages,
	and every client re-ran its reactive item lists once per message."""
	pairs = list(pairs)
	if not pairs:
		return []
	draft_by_item = _index_qtys_by_item(get_draft_invoice_qtys_from_redis())
	purchase_by_item = _index_qtys_by_item(get_draft_purchase_qtys_from_redis())
	# One Bin query for the whole bill instead of one per line.
	bins = {
		(b.item_code, b.warehouse): b
		for b in frappe.get_all(
			"Bin",
			filters={
				"item_code": ["in", list({ic for ic, _ in pairs})],
				"warehouse": ["in", list({wh for _, wh in pairs})],
			},
			fields=["item_code", "warehouse", "actual_qty", "valuation_rate"],
		)
	}
	return [
		_available_stock_payload(
			ic, wh, bins.get((ic, wh)) or {}, draft_by_item.get(ic, {}), purchase_by_item.get(ic, {})
		)
		for ic, wh in pairs
	]

def publish_stock_updates(doc, method=None):
	"""Doc event handler: broadcast live stock figures for every item on a stock document."""
	_publish_stock_updates_for_doc(doc)

def clear_draft_invoice_qtys_cache(doc=None, method=None):
	"""Invalidate the draft invoice quantities cache in Redis and, after commit, broadcast the
	resulting live stock/redis-stock figures for every item on the invoice to all clients."""
	frappe.cache().delete_value("ssplbilling:draft_invoice_qtys")
	# Reads later in this transaction may rebuild the cache from uncommitted rows; the
	# queued flush (or rollback) drops it again so the next read uses committed data.
	_publish_stock_updates_for_doc(doc, "ssplbilling:draft_invoice_qtys")

def clear_draft_purchase_qtys_cache(doc=None, method=None):
	"""Invalidate the draft purchase quantities cache in Redis and, after commit, broadcast the
	resulting live stock/redis-stock figures for every item on the purchase invoice to all clients."""
	frappe.cache().delete_value("ssplbilling:draft_purchase_qtys")
	# Reads later in this transaction may rebuild the cache from uncommitted rows; the
	# queued flush (or rollback) drops it again so the next read uses committed data.
	_publish_stock_updates_for_doc(doc, "ssplbilling:draft_purchase_qtys")

