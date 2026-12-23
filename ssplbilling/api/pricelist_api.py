import frappe
import json

@frappe.whitelist()
def get_item_prices(item_code):
	"""Fetch all Item Price records for an item including per-UOM rates."""
	if not item_code or not frappe.db.exists("Item", item_code):
		return {"prices": [], "uoms": [], "stock_uom": "Nos"}

	item = frappe.get_cached_doc("Item", item_code)
	stock_uom = item.stock_uom or "Nos"
	uoms = [
		{"uom": row.uom, "conversion_factor": float(row.conversion_factor or 1)}
		for row in item.uoms
	]

	price_lists = frappe.get_all("Price List", filters={"enabled": 1}, fields=["name", "buying", "selling"])

	# Fetch all item prices including per-UOM entries
	item_prices = frappe.get_all(
		"Item Price",
		filters={"batch_no": ["is", "not set"], "item_code": item_code},
		fields=["price_list", "price_list_rate", "uom", "name"],
	)

	# Map: price_list → uom_key → {rate, name}
	price_map = {}
	for p in item_prices:
		pl = p.price_list
		uom_key = p.uom or ""
		price_map.setdefault(pl, {})[uom_key] = {
			"rate": float(p.price_list_rate or 0),
			"name": p.name,
		}

	results = []
	for pl in price_lists:
		pl_data = price_map.get(pl.name, {})
		base = pl_data.get("") or pl_data.get(stock_uom) or {}
		base_rate = base.get("rate", 0.0) if isinstance(base, dict) else 0.0

		uom_rates = {}
		for u in uoms:
			entry = pl_data.get(u["uom"])
			uom_rates[u["uom"]] = entry["rate"] if entry else 0.0

		results.append({
			"price_list": pl.name,
			"buying": bool(pl.buying),
			"selling": bool(pl.selling),
			"rate": base_rate,
			"uom_rates": uom_rates,
			"exists": bool(pl_data),
			"item_price_name": base.get("name") if isinstance(base, dict) else None,
		})

	pricelist_percentages = []
	if item.get("custom_pricelist_percentages"):
		pricelist_percentages = [
			{"pricelist": row.pricelist, "percentage": row.percentage}
			for row in item.custom_pricelist_percentages
		]

	# Get tax rate
	tax_rate = 0.0
	item_tax_template = frappe.db.get_value("Item Tax", {"parent": item_code}, "item_tax_template")
	if item_tax_template:
		details = frappe.get_all("Item Tax Template Detail", filters={"parent": item_tax_template}, fields=["tax_rate"])
		tax_rate = sum(float(d.tax_rate or 0) for d in details) / 2

	return {
		"prices": results,
		"uoms": uoms,
		"stock_uom": stock_uom,
		"item_name": item.item_name,
		"pricelist_percentages": pricelist_percentages,
		"hsn_sac": item.gst_hsn_code,
		"tax_rate": tax_rate
	}

@frappe.whitelist()
def update_item_price(item_code, price_list, rate, uom=""):
	"""Update or create an Item Price record, optionally scoped to a UOM."""
	rate = float(rate)
	filters = {"item_code": item_code, "price_list": price_list, "batch_no": ["is", "not set"]}
	if uom:
		filters["uom"] = uom

	existing_name = frappe.db.get_value("Item Price", filters, "name")

	if existing_name:
		# Bump modified: the item cache's delta sync finds changed prices by it
		frappe.db.set_value("Item Price", existing_name, "price_list_rate", rate)
	else:
		doc = frappe.new_doc("Item Price")
		doc.item_code = item_code
		doc.price_list = price_list
		doc.price_list_rate = rate
		if uom:
			doc.uom = uom
		doc.flags.ignore_permissions = True
		doc.insert()
		existing_name = doc.name

	return existing_name

@frappe.whitelist()
def update_multiple_prices(item_code, prices):
	"""Update base rate and per-UOM rates for multiple price lists."""
	if isinstance(prices, str):
		prices = json.loads(prices)

	updated = []
	realtime_events = []
	for p in prices:
		# Update base rate if changed
		if float(p.get("rate", 0)) != float(p.get("original_rate", p.get("rate", 0))):
			name = update_item_price(item_code, p["price_list"], p["rate"], uom="")
			updated.append(name)
			realtime_events.append({
				"item_code": item_code,
				"price_list": p["price_list"],
				"rate": float(p["rate"]),
				"uom": "",
			})

		# Update per-UOM rates
		for uom, rate in (p.get("uom_rates") or {}).items():
			orig = (p.get("original_uom_rates") or {}).get(uom, 0)
			if float(rate) != float(orig):
				name = update_item_price(item_code, p["price_list"], rate, uom=uom)
				updated.append(name)
				realtime_events.append({
					"item_code": item_code,
					"price_list": p["price_list"],
					"rate": float(rate),
					"uom": uom,
				})

	# frappe.db.set_value (used in update_item_price) bypasses document events,
	# so we publish the realtime events explicitly here after the DB write.
	for event in realtime_events:
		frappe.publish_realtime("item_price_update", event, after_commit=True)

	return updated


@frappe.whitelist()
def save_item_pricelist_percentages(item_code, percentages):
	"""Save price list markup percentages to the Item's custom percentages child table."""
	if isinstance(percentages, str):
		percentages = json.loads(percentages)

	if not item_code or not frappe.db.exists("Item", item_code):
		frappe.throw(f"Item {item_code} not found")

	item = frappe.get_doc("Item", item_code)
	item.set("custom_pricelist_percentages", [])

	for p in percentages:
		if p.get("pricelist") and p.get("percentage") is not None:
			item.append("custom_pricelist_percentages", {
				"pricelist": p["pricelist"],
				"percentage": str(p["percentage"])
			})

	item.flags.ignore_permissions = True
	item.save()
	return {"status": "success"}


def on_item_price_update(doc, method=None):
	"""Publish a realtime update for the parent Item when its Price changes."""
	# A batch price must not reach clients as the item's normal rate.
	if doc.get("item_code") and not doc.get("batch_no"):
		is_deleted = (method == "on_trash") or doc.flags.get("in_trash")
		rate = 0.0 if is_deleted else float(doc.price_list_rate or 0)
		frappe.publish_realtime(
			"item_price_update",
			{
				"item_code": doc.item_code,
				"price_list": doc.price_list,
				"rate": rate,
				"uom": doc.uom or ""
			},
			after_commit=True
		)




def on_price_list_update(doc, method=None):
	"""Doc event (Price List on_update / on_trash): tell clients how the list changed so cached items
	can add, drop or re-flag its rates without a reload. Item caches only carry enabled lists."""
	before = doc.get_doc_before_save() if method == "on_update" else None
	frappe.publish_realtime(
		"price_list_update",
		{
			"name": doc.name,
			"enabled": 0 if method == "on_trash" else int(doc.enabled or 0),
			"was_enabled": int(before.enabled or 0) if before else 0,
			"buying": int(doc.buying or 0),
			"selling": int(doc.selling or 0),
			"deleted": int(method == "on_trash"),
		},
		after_commit=True,
	)


def on_price_list_rename(doc, method=None, old=None, new=None, merge=False):
	"""Doc event (Price List after_rename): clients rename the list in place, or drop + refetch on merge."""
	frappe.publish_realtime(
		"price_list_update",
		{"name": new, "old_name": old, "merge": int(bool(merge)), "enabled": int(doc.enabled or 0),
			"buying": int(doc.buying or 0), "selling": int(doc.selling or 0)},
		after_commit=True,
	)


@frappe.whitelist()
def get_price_list_rates(price_list):
	"""Every Item Price of one enabled price list as compact [item_code, uom, rate] rows, for clients
	adding a newly enabled list to their item cache (same rows get_all_items_detailed would use)."""
	pl = frappe.db.get_value("Price List", price_list, ["name", "enabled", "buying", "selling"], as_dict=True)
	if not pl or not pl.enabled:
		return {"name": price_list, "enabled": 0, "rates": []}
	rows = frappe.get_all(
		"Item Price",
		filters={"batch_no": ["is", "not set"], "price_list": price_list},
		fields=["item_code", "uom", "price_list_rate"],
		as_list=True,
	)
	return {
		"name": pl.name,
		"enabled": 1,
		"buying": int(pl.buying or 0),
		"selling": int(pl.selling or 0),
		"rates": [[code, uom or "", float(rate or 0)] for code, uom, rate in rows],
	}


@frappe.whitelist()
def set_item_competitive_item(item_code, competitive_item=None):
	"""Link the Item to a Competitive Item (empty clears it). Saved through the doc so Item hooks fire."""
	if competitive_item and not frappe.db.exists("Competitive Item", competitive_item):
		frappe.throw(f"Competitive Item {competitive_item} not found")
	item = frappe.get_doc("Item", item_code)
	item.custom_competitive_item = competitive_item or None
	item.save()
	return item.custom_competitive_item or ""


# ---------------------------------------------------------------------------
# Batch-wise prices
# ---------------------------------------------------------------------------
# A batch price is an Item Price with batch_no set, always in the stock UOM (uom blank).
# Normal-rate reads across the app filter batch_no "not set", so these rows never leak into them.


def get_batch_price_map(item_code, batch_nos=None):
	"""{batch_no: {price_list: rate}} for the item's batch prices in enabled price lists."""
	filters = {"item_code": item_code, "batch_no": ["is", "set"]}
	if batch_nos is not None:
		if not batch_nos:
			return {}
		filters["batch_no"] = ["in", list(batch_nos)]
	enabled = set(frappe.get_all("Price List", filters={"enabled": 1}, pluck="name"))
	out = {}
	for r in frappe.get_all("Item Price", filters=filters, fields=["batch_no", "price_list", "price_list_rate", "uom"]):
		if r.price_list in enabled:
			out.setdefault(r.batch_no, {})[r.price_list] = float(r.price_list_rate or 0)
	return out


def set_batch_price(item_code, batch_no, price_list, rate):
	"""Create, update or (rate blank / 0) delete one batch price. Returns True when something changed."""
	rate = float(rate or 0)
	name = frappe.db.get_value(
		"Item Price", {"item_code": item_code, "price_list": price_list, "batch_no": batch_no}, "name"
	)
	if not rate:
		if name:
			frappe.delete_doc("Item Price", name)
			return True
		return False
	if name:
		doc = frappe.get_doc("Item Price", name)
		if float(doc.price_list_rate or 0) == rate:
			return False
		doc.price_list_rate = rate
		doc.save()
		return True
	frappe.get_doc({
		"doctype": "Item Price",
		"item_code": item_code,
		"price_list": price_list,
		"batch_no": batch_no,
		"price_list_rate": rate,
	}).insert()
	return True


@frappe.whitelist()
def get_batch_prices(item_code):
	"""Every enabled batch of the item with its price per enabled price list."""
	from erpnext.stock.doctype.batch.batch import get_batch_qty

	item = frappe.db.get_value("Item", item_code, ["name", "has_batch_no", "stock_uom"], as_dict=True)
	if not item or not item.has_batch_no:
		return {"is_batch": 0, "price_lists": [], "batches": []}
	price_lists = frappe.get_all(
		"Price List", filters={"enabled": 1}, fields=["name", "buying", "selling"], order_by="selling desc, name"
	)
	batches = frappe.get_all(
		"Batch",
		filters={"item": item_code, "disabled": 0},
		fields=["name", "expiry_date", "creation"],
		order_by="creation desc",
	)
	qty = {}
	for row in get_batch_qty(item_code=item_code, for_stock_levels=True) or []:
		qty[row.get("batch_no")] = qty.get(row.get("batch_no"), 0) + float(row.get("qty") or 0)
	prices = get_batch_price_map(item_code)
	return {
		"is_batch": 1,
		"stock_uom": item.stock_uom,
		"price_lists": [{"name": p.name, "buying": int(p.buying or 0), "selling": int(p.selling or 0)} for p in price_lists],
		"batches": [
			{
				"batch_no": b.name,
				"expiry_date": str(b.expiry_date) if b.expiry_date else "",
				"created": str(b.creation.date()) if b.creation else "",
				"qty": qty.get(b.name, 0),
				"prices": prices.get(b.name, {}),
			}
			for b in batches
		],
	}


@frappe.whitelist()
def save_batch_prices(item_code, rows):
	"""rows: [{batch_no, price_list, rate}]. A blank or 0 rate removes that batch price."""
	rows = frappe.parse_json(rows) or []
	frappe.has_permission("Item Price", "write", throw=True)
	valid = set(frappe.get_all("Batch", filters={"item": item_code}, pluck="name"))
	changed = 0
	for r in rows:
		if r.get("batch_no") not in valid:
			frappe.throw(f"Batch {r.get('batch_no')} does not belong to {item_code}")
		if set_batch_price(item_code, r["batch_no"], r["price_list"], r.get("rate")):
			changed += 1
	return {"changed": changed}


@frappe.whitelist()
def get_batch_price_lookup(item_codes):
	"""{item_code: {batch_no: {price_list: rate}}} for a bill's batch items, so a loaded bill reprices
	its batch rows from their batch prices."""
	codes = [c for c in (frappe.parse_json(item_codes) or []) if c][:500]
	if not codes:
		return {}
	enabled = set(frappe.get_all("Price List", filters={"enabled": 1}, pluck="name"))
	out = {}
	for r in frappe.get_all(
		"Item Price",
		filters={"item_code": ["in", codes], "batch_no": ["is", "set"]},
		fields=["item_code", "batch_no", "price_list", "price_list_rate"],
	):
		if r.price_list in enabled:
			out.setdefault(r.item_code, {}).setdefault(r.batch_no, {})[r.price_list] = float(r.price_list_rate or 0)
	return out


@frappe.whitelist()
def get_priced_purchase_rates(item_codes, company, invoice=None):
	"""{item_code: rate} the purchase rate (net, per stock UOM) selling prices were last set against.

	For the purchase bill `invoice`, or a new one. Leaves out items whose selling prices (MRP aside)
	were updated since that bill was entered, and items never bought before it.
	"""
	frappe.has_permission("Purchase Invoice", "read", throw=True)
	item_codes = frappe.parse_json(item_codes)
	price_lists = [
		name
		for name in frappe.get_all("Price List", filters={"enabled": 1, "selling": 1}, pluck="name")
		if name.strip().lower() != "mrp"
	]
	if not item_codes or not price_lists:
		return {}

	# An unsaved bill has only its series for a name
	entered = invoice and frappe.db.get_value("Purchase Invoice", invoice, "creation")
	entered = entered or frappe.utils.now_datetime()
	updated_on = dict(
		frappe.get_all(
			"Item Price",
			filters={"item_code": ["in", item_codes], "price_list": ["in", price_lists]},
			fields=["item_code", {"MAX": "modified"}],
			group_by="item_code",
			as_list=True,
		)
	)
	purchases = {}
	for row in frappe.db.sql(
		"""SELECT pii.item_code, DATE(pi.creation) AS entered_on,
			pii.rate / COALESCE(NULLIF(pii.conversion_factor, 0), 1) AS rate
		FROM `tabPurchase Invoice Item` pii
		INNER JOIN `tabPurchase Invoice` pi ON pi.name = pii.parent
		WHERE pii.item_code IN %(item_codes)s AND pi.company = %(company)s
			AND pi.docstatus = 1 AND pi.is_return = 0 AND pii.rate > 0 AND pi.creation < %(entered)s
		ORDER BY pi.creation, pii.idx""",
		{"item_codes": item_codes, "company": company, "entered": entered},
		as_dict=True,
	):
		purchases.setdefault(row.item_code, []).append(row)

	rates = {}
	for item_code, rows in purchases.items():
		if item_code in updated_on:
			rate = priced_purchase_rate(rows, updated_on[item_code].date(), entered.date())
			if rate:
				rates[item_code] = rate
	return rates


def priced_purchase_rate(purchases, prices_updated_on, bill_entered_on):
	"""The rate in force when selling prices were last updated, or None when that covers the bill.

	`purchases` are the earlier ones, oldest first. Prices are often updated while a bill is still
	being typed, so an update on the day a bill was entered covers that bill.
	"""
	if prices_updated_on >= bill_entered_on:
		return None
	known = [row for row in purchases if row.entered_on <= prices_updated_on]
	return (known[-1] if known else purchases[0]).rate
