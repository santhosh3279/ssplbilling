"""Website customer catalogue pricing and draft Sales Order checkout."""

import json

import frappe
from frappe.utils import add_days, flt, today

from ssplbilling.api.discount_rule_api import get_rule_price_lists
from ssplbilling.api.offer_api import get_offer_details


def _customer_context():
	user = frappe.session.user
	if user == "Guest" or frappe.get_cached_value("User", user, "user_type") != "Website User":
		frappe.throw("Sign in as a Website User to order.", frappe.PermissionError)

	permissions = frappe.get_all(
		"User Permission",
		filters={"user": user, "allow": "Customer"},
		fields=["for_value", "applicable_for"],
	)
	customers = {p.for_value for p in permissions if not p.applicable_for}
	if len(customers) > 1:
		frappe.throw("Your account is linked to multiple Customers. Contact an administrator.", frappe.PermissionError)
	customer_name = next(iter(customers), None)

	links = frappe.get_all(
		"Portal User",
		filters={"user": user, "parenttype": "Customer", "parentfield": "portal_users"},
		fields=["parent"],
		order_by="creation asc",
		limit=1,
	)
	customer_name = customer_name or (links[0].parent if links else None)
	if not customer_name:
		contacts = frappe.get_all(
			"Contact Email", filters={"email_id": user}, fields=["parent"], limit=20
		)
		for contact in contacts:
			customer_name = frappe.db.get_value(
				"Dynamic Link",
				{"parenttype": "Contact", "parent": contact.parent, "link_doctype": "Customer"},
				"link_name",
			)
			if customer_name:
				break
	if not customer_name:
		frappe.throw("Your account is not linked to a Customer.")

	customer = frappe.db.get_value(
		"Customer", customer_name, ["customer_name", "default_price_list", "disabled"], as_dict=True
	)
	if not customer or customer.disabled:
		frappe.throw("The linked Customer is unavailable.")
	if not customer.default_price_list:
		frappe.throw("Set a default price list on the linked Customer before ordering.")

	return {
		"customer": customer_name,
		"customer_name": customer.customer_name,
		"price_list": customer.default_price_list,
	}


def _is_system_user():
	return frappe.session.user != "Guest" and frappe.get_cached_value("User", frappe.session.user, "user_type") == "System User"


def _order_context(customer=None, price_list=None):
	if not _is_system_user():
		# Website users cannot override their linked customer or its price list.
		return _customer_context()
	frappe.has_permission("Sales Order", "create", throw=True)
	if not customer:
		frappe.throw("Select a customer for this order.")
	doc = frappe.get_doc("Customer", customer)
	doc.check_permission("read")
	if doc.disabled:
		frappe.throw("The selected customer is disabled.")
	price_list = price_list or doc.default_price_list
	if not price_list:
		frappe.throw("Select a selling price list.")
	prices = frappe.get_doc("Price List", price_list)
	prices.check_permission("read")
	if not prices.enabled or not prices.selling:
		frappe.throw("Select an enabled selling price list.")
	return {"customer": doc.name, "customer_name": doc.customer_name, "price_list": prices.name}


@frappe.whitelist()
def get_system_order_context(customer, price_list=None):
	if not _is_system_user():
		frappe.throw("System User access required.", frappe.PermissionError)
	return _order_context(customer, price_list)


@frappe.whitelist()
def get_order_options(query=""):
	if not _is_system_user():
		frappe.throw("System User access required.", frappe.PermissionError)
	frappe.has_permission("Sales Order", "create", throw=True)
	query = (query or "").strip()[:100]
	return {
		"customers": frappe.get_list("Customer", filters={"disabled": 0},
			or_filters={"name": ["like", "%" + query + "%"], "customer_name": ["like", "%" + query + "%"]},
			fields=["name", "customer_name", "default_price_list"], order_by="customer_name", limit_page_length=30),
		"price_lists": frappe.get_list("Price List", filters={"enabled": 1, "selling": 1},
			fields=["name"], order_by="name", limit_page_length=0),
	}


def _order_price(item_code, price_list, barcode=None):
	item = frappe.get_cached_doc("Item", item_code)
	if item.disabled or not item.is_sales_item:
		return item, item.stock_uom, None

	barcode_uom = None
	if barcode:
		barcode_uom = frappe.db.get_value(
			"Item Barcode", {"parent": item_code, "barcode": barcode}, "uom"
		)
	prices = frappe.get_all(
		"Item Price",
		filters={"batch_no": ["is", "not set"], "item_code": item_code, "price_list": price_list, "selling": 1},
		fields=["uom", "price_list_rate"],
	)
	if not prices and item.variant_of:
		# Like ERPNext, a variant without its own Item Price uses its template's.
		prices = frappe.get_all(
			"Item Price",
			filters={"batch_no": ["is", "not set"], "item_code": item.variant_of, "price_list": price_list, "selling": 1},
			fields=["uom", "price_list_rate"],
		)
	for uom in (barcode_uom, item.stock_uom, None, ""):
		for price in prices:
			if (price.uom or None) == (uom or None):
				return item, price.uom or item.stock_uom, flt(price.price_list_rate)
	if len(prices) == 1:
		return item, prices[0].uom or item.stock_uom, flt(prices[0].price_list_rate)
	return item, item.stock_uom, None


@frappe.whitelist()
def get_customer_offer(pageaddress, customer=None, price_list=None):
	context = _order_context(customer, price_list)
	offer = get_offer_details(pageaddress)
	if not offer:
		return None

	price_list = context["price_list"]
	offer["price_lists"] = [{"price_list": price_list}]
	for row in [line for item in offer["items"] for line in [item, *item.get("variants", [])]]:
		_, row["order_uom"], row["order_rate"] = _order_price(
			row["itemcode"], price_list, row.get("barcode")
		)
		row["prices"] = ([{"price_list": price_list, "rate": row["order_rate"]}]
			if row["order_rate"] is not None else [])
		for barcode in row["barcode_prices"]:
			_, _, rate = _order_price(row["itemcode"], price_list, barcode.get("barcode"))
			barcode["prices"] = {price_list: rate}
	return {"offer": offer, "customer": context["customer"], "price_list": price_list}



@frappe.whitelist(allow_guest=True)
def search_catalogue_items(query, start=0, customer=None, price_list=None, all_items=0):
	"""Search enabled catalogue items (or all items for system users); resolve order prices only for logged-in users."""
	from frappe.utils import cint
	from ssplbilling.api.offer_api import _catalogue_stock

	query = (query or "").strip()[:100]
	if not query:
		return {"items": [], "has_more": False}
	context = None
	if frappe.session.user != "Guest" and frappe.get_cached_value("User", frappe.session.user, "user_type") == "Website User":
		context = _customer_context()
	elif _is_system_user() and customer:
		context = _order_context(customer, price_list)

	include_all = bool(cint(all_items)) and _is_system_user()
	escaped_query = "%" + query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
	start_offset = max(0, cint(start))
	# Items under an active discount rule (directly, through their template, or by item group) sort first.
	rule_labels, rule_groups = _discount_rule_lookup(context["price_list"] if context else None)
	params = {"query": escaped_query, "start": start_offset,
		"rule_codes": tuple(rule_labels) or ("",), "rule_groups": tuple(rule_groups) or ("",)}

	if include_all:
		rows = frappe.db.sql("""
			SELECT DISTINCT
				COALESCE(catalogue.pageaddress, '') AS pageaddress,
				COALESCE(catalogue.heading, '') AS heading,
				item.name AS item_code,
				item.item_name,
				item.image,
				item.stock_uom,
				IF(line.itemcode = item.name, COALESCE(line.barcode, ''), '') AS barcode,
				item.variant_of,
				item.item_group,
				(item.name IN %(rule_codes)s OR COALESCE(item.variant_of, '') IN %(rule_codes)s
					OR item.item_group IN %(rule_groups)s) AS has_discount
			FROM `tabItem` item
			LEFT JOIN `tabOffer-Item` line
				ON (line.itemcode = item.name OR line.itemcode = item.variant_of)
				AND line.parenttype = 'Offer-Items'
				AND line.parentfield = 'items'
				AND COALESCE(line.disabled, 0) = 0
			LEFT JOIN `tabOffer-Items` catalogue
				ON catalogue.name = line.parent
				AND COALESCE(catalogue.pageaddress, '') != ''
			WHERE item.disabled = 0 AND item.is_sales_item = 1 AND item.has_variants = 0
				AND (item.name LIKE %(query)s OR item.item_name LIKE %(query)s
					OR (line.itemname IS NOT NULL AND line.itemname LIKE %(query)s)
					OR (line.barcode IS NOT NULL AND line.barcode LIKE %(query)s)
					OR EXISTS (SELECT 1 FROM `tabItem Barcode` barcode
						WHERE barcode.parent = item.name AND barcode.barcode LIKE %(query)s))
			ORDER BY has_discount DESC, item.item_name, item.name, catalogue.pageaddress, line.barcode
			LIMIT 31 OFFSET %(start)s
		""", params, as_dict=True)
	else:
		rows = frappe.db.sql("""
			SELECT DISTINCT catalogue.pageaddress, catalogue.heading, item.name AS item_code,
				item.item_name, item.image, item.stock_uom,
				IF(item.name = line.itemcode, line.barcode, '') AS barcode,
				item.variant_of, item.item_group,
				(item.name IN %(rule_codes)s OR COALESCE(item.variant_of, '') IN %(rule_codes)s
					OR item.item_group IN %(rule_groups)s) AS has_discount
			FROM `tabOffer-Item` line
			INNER JOIN `tabOffer-Items` catalogue ON catalogue.name = line.parent
			INNER JOIN `tabItem` item ON item.name = line.itemcode OR item.variant_of = line.itemcode
			WHERE line.parenttype = 'Offer-Items' AND line.parentfield = 'items'
				AND COALESCE(line.disabled, 0) = 0 AND item.disabled = 0 AND item.is_sales_item = 1
				AND item.has_variants = 0
				AND COALESCE(catalogue.pageaddress, '') != ''
				AND (item.name LIKE %(query)s OR item.item_name LIKE %(query)s
					OR line.itemname LIKE %(query)s OR line.barcode LIKE %(query)s
					OR EXISTS (SELECT 1 FROM `tabItem Barcode` barcode
						WHERE barcode.parent = item.name AND barcode.barcode LIKE %(query)s))
			ORDER BY has_discount DESC, item.item_name, item.name, catalogue.pageaddress, line.barcode
			LIMIT 31 OFFSET %(start)s
		""", params, as_dict=True)

	has_more = len(rows) > 30
	rows = rows[:30]
	stock = _catalogue_stock(list({row.item_code for row in rows}))
	for row in rows:
		row.available_stock = stock.get(row.item_code)
		row.order_rate = None
		row.order_uom = row.stock_uom
		row.has_discount = 1 if row.has_discount else 0
		row.discount_desc = (rule_labels.get(row.item_code) or rule_labels.get(row.variant_of or "")
			or rule_groups.get(row.item_group)) if row.has_discount else None
		row.pop("item_group", None)
		if not row.barcode and hasattr(frappe.db, "get_value"):
			row.barcode = frappe.db.get_value("Item Barcode", {"parent": row.item_code}, "barcode") or ""
		if context:
			_, row.order_uom, row.order_rate = _order_price(row.item_code, context["price_list"], row.barcode or None)
	return {"items": rows, "has_more": has_more}


def _catalogue_rules(price_list):
	"""Read enabled rules under server authority for a website customer."""
	rules = frappe.get_all(
		"Discount Rule", filters={"enabled": 1},
		fields=["name", "rule_name", "price_list", "discount_type", "applies_to",
			"product_group", "min_quantity", "free_quantity", "recursive", "apply_in_all_uom",
			"percentage_discount", "custom_logic_type", "start_date", "end_date"],
		order_by="rule_name asc", ignore_permissions=True,
	)
	active = []
	current = today()
	rule_price_lists = get_rule_price_lists([r.name for r in rules])
	for rule in rules:
		rule["price_lists"] = rule_price_lists.get(rule.name) or ([rule.price_list] if rule.price_list else [])
		if rule.price_lists and price_list not in rule.price_lists:
			continue
		if rule.start_date and str(rule.start_date) > current:
			continue
		if rule.end_date and str(rule.end_date) < current:
			continue
		rule["items"] = frappe.get_all(
			"Discount Rule Item", filters={"parent": rule.name},
			fields=["item_code"], ignore_permissions=True,
		)
		rule["custom_logic_rows"] = frappe.get_all(
			"Discount Rule Custom Logic", filters={"parent": rule.name},
			fields=["min_quantity", "nos", "percentage"], ignore_permissions=True,
		)
		rule["x_to_y_table"] = frappe.get_all(
			"Discount Rule X to Y", filters={"parent": rule.name},
			fields=["item_code", "min_quantity", "free_item_code", "free_item_quantity", "free_item_price"],
			ignore_permissions=True,
		)
		active.append(rule)
	return active


def _num(value):
	value = flt(value)
	return str(int(value)) if value.is_integer() else str(value)


def _rule_label(rule):
	"""Short offer text for a catalogue card, e.g. "Buy 10 Get 1 Free" or "5% Off"."""
	kind = rule.discount_type
	if kind == "Product Discount":
		return f"Buy {_num(rule.min_quantity)} Get {_num(rule.free_quantity)} Free"
	if kind in ("Percentage Discount", "Custom Logic") and rule.custom_logic_rows:
		if kind == "Custom Logic" and rule.custom_logic_type == "Product":
			return " | ".join(f"Buy {_num(r.min_quantity)} Get {_num(r.nos)} Free" for r in rule.custom_logic_rows)
		return " | ".join(f"Qty {_num(r.min_quantity)}+: {_num(r.percentage)}% Off" for r in rule.custom_logic_rows)
	if kind == "Percentage Discount":
		label = f"{_num(rule.percentage_discount)}% Off"
		return f"{label} (Min Qty: {_num(rule.min_quantity)})" if flt(rule.min_quantity) > 0 else label
	return rule.rule_name or "Offer"


def _discount_rule_lookup(price_list=None):
	"""Offer text keyed by item code (rule items and X to Y items) and by product group, first rule wins."""
	codes, groups = {}, {}
	for rule in _catalogue_rules(price_list):
		label = _rule_label(rule)
		if rule.discount_type == "X to Y product discount":
			for entry in rule.x_to_y_table:
				if entry.item_code:
					codes.setdefault(entry.item_code, f"Buy {_num(entry.min_quantity or 1)} Get "
						f"{_num(entry.free_item_quantity or 1)} {entry.free_item_code or 'Free'}")
		elif rule.applies_to == "Item Code":
			for entry in rule["items"]:
				if entry.item_code:
					codes.setdefault(entry.item_code, label)
		elif rule.applies_to == "Product Group" and rule.product_group:
			groups.setdefault(rule.product_group, label)
	return codes, groups


def _stock_uom_and_factor(item_code, uom):
	"""The item's stock UOM and the conversion factor of uom to it (1 when unknown)."""
	item = frappe.get_cached_doc("Item", item_code)
	if not uom or uom == item.stock_uom:
		return item.stock_uom, 1
	factor = next((flt(row.conversion_factor) for row in item.uoms if row.uom == uom), 0)
	return item.stock_uom, factor or 1


def _apply_catalogue_rules(lines, price_list):
	rules = _catalogue_rules(price_list)
	priced = []
	for line in lines:
		line["requested_qty"] = line["qty"]
		line["discount_percentage"] = 0
		line["is_free_item"] = 0
		priced.append(line)
		# A rule naming a template also covers its variants.
		codes = {line["item_code"].lower(), (line.get("variant_of") or "").lower()} - {""}
		for rule in rules:
			matching_x_to_y = next((entry for entry in rule.x_to_y_table
				if (entry.item_code or "").lower() in codes), None)
			if rule.discount_type == "X to Y product discount":
				matches = matching_x_to_y is not None
			elif rule.applies_to == "Item Code":
				matches = any((entry.item_code or "").lower() in codes for entry in rule["items"])
			elif rule.applies_to == "Product Group":
				matches = line["item_group"] == rule.product_group
			else:
				matches = False
			if not matches:
				continue

			qty = line["requested_qty"]
			# Apply Rule in All UOM: thresholds count stock units, free quantity is given in the stock UOM
			free_uom = line.get("uom")
			if rule.apply_in_all_uom:
				free_uom, factor = _stock_uom_and_factor(line["item_code"], line.get("uom"))
				qty = flt(qty * factor)
			kind = rule.discount_type
			if kind == "Product Discount":
				minimum, free = flt(rule.min_quantity), flt(rule.free_quantity)
				free_qty = 0
				if minimum > 0 and free > 0 and qty >= minimum:
					free_qty = int(qty // minimum) * free if rule.recursive else free
				if free_qty:
					priced.append({**line, "qty": free_qty, "requested_qty": 0, "rate": 0,
						"amount": 0, "discount_percentage": 0, "is_free_item": 1, "uom": free_uom,
						"source_item_code": line["item_code"]})
			elif kind == "X to Y product discount" and matching_x_to_y:
				minimum = flt(matching_x_to_y.min_quantity) or 1
				free_qty = int(qty // minimum) * flt(matching_x_to_y.free_item_quantity or 1)
				if free_qty > 0 and matching_x_to_y.free_item_code:
					free_item = frappe.get_cached_doc("Item", matching_x_to_y.free_item_code)
					if free_item.disabled or not free_item.is_sales_item:
						frappe.throw(f"Free item {free_item.name} is unavailable.")
					free_rate = flt(matching_x_to_y.free_item_price)
					priced.append({"pageaddress": line["pageaddress"], "item_code": free_item.name,
						"item_name": free_item.item_name, "image": free_item.image, "item_group": free_item.item_group,
						"qty": free_qty, "requested_qty": 0, "uom": free_item.stock_uom,
						"rate": free_rate, "amount": flt(free_qty * free_rate),
						"discount_percentage": 0, "is_free_item": 1,
						"source_item_code": line["item_code"]})
			elif kind in ("Percentage Discount", "Custom Logic"):
				rows = sorted((row for row in rule.custom_logic_rows if qty >= flt(row.min_quantity)),
					key=lambda row: flt(row.min_quantity), reverse=True)
				if kind == "Custom Logic" and rule.custom_logic_type == "Product":
					free_qty = flt(rows[0].nos) if rows else 0
					if free_qty > 0:
						priced.append({**line, "qty": free_qty, "requested_qty": 0, "rate": 0,
							"amount": 0, "discount_percentage": 0, "is_free_item": 1, "uom": free_uom,
							"source_item_code": line["item_code"]})
				else:
					percent = (flt(rows[0].percentage) if rows else 0) if kind == "Custom Logic" or rule.custom_logic_rows else (
						flt(rule.percentage_discount) if qty >= flt(rule.min_quantity) else 0)
					line["discount_percentage"] = max(0, min(100, percent))
					line["amount"] = flt(line["requested_qty"] * line["rate"] * (1 - line["discount_percentage"] / 100))
			break
	for line in priced:
		line.pop("item_group", None)
		line.pop("variant_of", None)
	return priced


def _preview(items, customer=None, price_list=None):
	context = _order_context(customer, price_list)
	if isinstance(items, str):
		try:
			items = json.loads(items)
		except (TypeError, ValueError):
			frappe.throw("Invalid cart.")
	if not isinstance(items, list) or not items or len(items) > 100:
		frappe.throw("Cart must contain 1 to 100 items.")

	lines = []
	seen = set()
	for entry in items:
		if not isinstance(entry, dict):
			frappe.throw("Invalid cart item.")
		pageaddress = entry.get("pageaddress") or ""
		item_code = entry.get("item_code")
		qty = entry.get("qty")
		if not isinstance(pageaddress, str) or not isinstance(item_code, str) or not item_code:
			frappe.throw("Invalid cart item.")
		if isinstance(qty, bool) or not isinstance(qty, int) or not 1 <= qty <= 10000:
			frappe.throw("Quantity must be a whole number from 1 to 10000.")
		key = (pageaddress, item_code)
		if key in seen:
			frappe.throw("Cart contains a duplicate item.")
		seen.add(key)

		barcode = None
		if pageaddress:
			offer_name = frappe.db.get_value("Offer-Items", {"pageaddress": pageaddress}, "name")
			if not offer_name:
				frappe.throw(f"Catalogue for {item_code} is unavailable.")
			offer_item = frappe.db.get_value(
				"Offer-Item",
				{"parent": offer_name, "parenttype": "Offer-Items", "parentfield": "items", "itemcode": item_code, "disabled": 0},
				["barcode"], as_dict=True,
			)
			if not offer_item:
				# A variant is in the catalogue through its template's row.
				variant_of = frappe.db.get_value("Item", item_code, "variant_of")
				if not variant_of or not frappe.db.exists("Offer-Item", {"parent": offer_name, "parenttype": "Offer-Items",
						"parentfield": "items", "itemcode": variant_of, "disabled": 0}):
					frappe.throw(f"{item_code} is no longer in the catalogue.")
			barcode = offer_item.barcode if offer_item else None
		else:
			if not _is_system_user():
				frappe.throw("Non-catalogue items can only be ordered by System Users.")
			barcode = frappe.db.get_value("Item Barcode", {"parent": item_code}, "barcode")
		item, uom, rate = _order_price(item_code, context["price_list"], barcode)
		if item.has_variants:
			frappe.throw(f"{item_code} is a template. Order one of its variants.")
		if rate is None:
			frappe.throw(f"{item_code} is unavailable in {context['price_list']}.")
		lines.append({
			"pageaddress": pageaddress,
			"item_code": item_code,
			"item_name": item.item_name,
			"item_group": item.item_group,
			"variant_of": item.variant_of,
			"image": item.image,
			"qty": qty,
			"uom": uom,
			"rate": rate,
			"amount": flt(qty * rate),
		})

	priced = _apply_catalogue_rules(lines, context["price_list"])
	subtotal = flt(sum(line["requested_qty"] * line["rate"] for line in priced)
		+ sum(line["amount"] for line in priced if line["is_free_item"] and line["rate"]))
	total = flt(sum(line["amount"] for line in priced))
	return {
		**context,
		"items": priced,
		"subtotal": subtotal,
		"discount_total": flt(subtotal - total),
		"total": total,
	}


@frappe.whitelist()
def get_cart_preview(items, customer=None, price_list=None):
	return _preview(items, customer, price_list)


@frappe.whitelist()
def place_order(items, customer=None, price_list=None):
	preview = _preview(items, customer, price_list)
	settings = frappe.get_cached_doc("SSPL Billing Settings", "SSPL Billing Settings")
	company = settings.online_order_company
	series = settings.online_order_series
	warehouse = settings.online_order_warehouse
	cost_center = settings.online_order_cost_center
	if not all((company, series, warehouse, cost_center)):
		frappe.throw("Complete Company, Sales Order Series, Source Warehouse, and Cost Center in Online Order Settings.")
	if frappe.db.get_value("Warehouse", warehouse, "company") != company or frappe.db.get_value("Warehouse", warehouse, "is_group"):
		frappe.throw("The Online Order Settings warehouse must be a stock warehouse in the selected company.")
	if frappe.db.get_value("Cost Center", cost_center, "company") != company or frappe.db.get_value("Cost Center", cost_center, "is_group"):
		frappe.throw("The Online Order Settings cost center must be a leaf cost center in the selected company.")

	order = frappe.new_doc("Sales Order")
	order.company = company
	order.set_warehouse = warehouse
	order.naming_series = series
	order.cost_center = cost_center
	order.customer = preview["customer"]
	order.selling_price_list = preview["price_list"]
	order.transaction_date = today()
	order.delivery_date = add_days(today(), 7)
	order.order_type = "Sales"
	order.ignore_pricing_rule = 1  # Custom catalogue discounts are applied to each item below.
	for line in preview["items"]:
		order.append("items", {
			"item_code": line["item_code"],
			"warehouse": warehouse,
			"cost_center": cost_center,
			"qty": line["qty"],
			"uom": line["uom"],
			"rate": line["rate"],
			"price_list_rate": line["rate"],
			"discount_percentage": line["discount_percentage"],
			"is_free_item": line["is_free_item"],
			"delivery_date": order.delivery_date,
		})
	# ERPNext also checks permissions inside Sales Order validation, so the
	# insert must run as Administrator. Restore the original session data because
	# frappe.set_user replaces its sid and would log the website user out.
	user = frappe.session.user
	session_data = frappe.session.copy()
	if _is_system_user():
		order.insert()
	else:
		try:
			frappe.set_user("Administrator")
			order.insert(ignore_permissions=True)
		finally:
			frappe.set_user(user)
			frappe.session.clear()
			frappe.session.update(session_data)
	frappe.db.set_value("Sales Order", order.name, "owner", user, update_modified=False)
	return {"order_name": order.name, "total": flt(order.grand_total)}
