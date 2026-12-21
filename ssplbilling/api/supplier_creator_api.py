import json
import frappe

from ssplbilling.api.party_bank_api import party_bank_accounts, sync_party_bank_accounts


def _resolve_gst_category(gstin):
	return "Registered Regular" if (gstin or "").strip() else "Unregistered"


def _sync_whatsapp_to_contact(supplier_id, whatsapp):
	"""Write WhatsApp number as the second row in the linked Contact's phone_nos table."""
	contact_name = frappe.db.get_value(
		"Dynamic Link",
		{"link_doctype": "Supplier", "link_name": supplier_id, "parenttype": "Contact"},
		"parent",
	)
	if not contact_name:
		return
	contact = frappe.get_doc("Contact", contact_name)
	if len(contact.phone_nos) > 1:
		contact.phone_nos[1].phone = whatsapp
		contact.phone_nos[1].is_primary_mobile_no = 0
	elif whatsapp:
		contact.append("phone_nos", {"phone": whatsapp, "is_primary_mobile_no": 0})
	contact.save(ignore_permissions=True)


def _set_pricelist_percentages(sup, percentages):
	"""Rebuild the Supplier's pricelist percentage rows, skipping blank entries."""
	sup.set("custom_pricelist_percentages", [])
	for p in percentages or []:
		if p.get("pricelist") and p.get("percentage") not in (None, ""):
			sup.append("custom_pricelist_percentages", {
				"pricelist": p["pricelist"],
				"percentage": str(p["percentage"]),
			})


def _set_day_params(sup, data):
	"""Credit days (purchase due date) and the lead time / order cycle used by the Stock Status
	Report's Suggest; kept when the caller omits them."""
	for key in ("custom_credit_days", "custom_lead_time_days", "custom_order_cycle_days"):
		if key in data:
			sup.set(key, max(0, frappe.utils.cint(data.get(key))))


@frappe.whitelist()
def get_supplier_groups():
	"""Return all active Supplier Groups for dropdown population."""
	return frappe.get_all(
		"Supplier Group",
		filters={"is_group": 0},
		fields=["name"],
		order_by="name asc",
	)


@frappe.whitelist()
def create_supplier_full(data):
	"""Create a Supplier with optional Address in one server-side call."""
	if isinstance(data, str):
		data = json.loads(data)

	supplier_name = (data.get("supplier_name") or data.get("new_supplier_name") or data.get("new_name") or "").strip()
	if not supplier_name:
		frappe.throw("Supplier Name is required")

	address_line1 = (data.get("address_line1") or "").strip()

	sup = frappe.new_doc("Supplier")
	sup.supplier_name = supplier_name
	sup.supplier_print_name = data.get("supplier_print_name") or ""
	sup.supplier_type = data.get("supplier_type") or "Individual"
	sup.supplier_group = data.get("supplier_group") or "All Supplier Groups"
	sup.mobile_no = data.get("mobile") or ""
	sup.email_id = data.get("email") or ""
	sup.gstin = data.get("gstin") or ""
	sup.gst_category = _resolve_gst_category(sup.gstin)
	sup.disabled = 1 if data.get("disabled") else 0
	_set_pricelist_percentages(sup, data.get("pricelist_percentages"))
	_set_day_params(sup, data)
	sup.insert(ignore_permissions=True)

	if "bank_accounts" in data:
		sync_party_bank_accounts("Supplier", sup.name, data["bank_accounts"])

	if address_line1:
		addr = frappe.new_doc("Address")
		addr.address_title = supplier_name
		addr.address_type = "Billing"
		addr.address_line1 = address_line1
		addr.address_line2 = data.get("address_line2") or ""
		addr.city = data.get("city") or ""
		addr.pincode = data.get("pincode") or ""
		addr.state = data.get("state") or ""
		addr.country = "India"
		addr.gstin = data.get("gstin") or ""
		addr.append("links", {"link_doctype": "Supplier", "link_name": sup.name})
		addr.insert(ignore_permissions=True)

	primary_party = (data.get("primary_party") or "").strip()
	primary_role = (data.get("primary_party_role") or "").strip()
	if primary_party:
		link_doc = frappe.get_doc({
			"doctype": "Party Link",
			"primary_party": primary_party,
			"primary_role": primary_role,
			"secondary_party": sup.name,
			"secondary_role": "Supplier",
			"type": "Supplier",
		})
		link_doc.insert(ignore_permissions=True)

	if data.get("whatsapp"):
		_sync_whatsapp_to_contact(sup.name, data["whatsapp"])

	return {
		"name": sup.name,
		"supplier_name": sup.supplier_name,
	}


@frappe.whitelist()
def get_supplier_details(supplier):
	"""Return Supplier fields + linked Address in one call."""
	sup = frappe.get_doc("Supplier", supplier)

	result = {
		"name": sup.name,
		"supplier_name": sup.supplier_name,
		"supplier_print_name": sup.supplier_print_name or "",
		"supplier_type": sup.supplier_type or "Individual",
		"supplier_group": sup.supplier_group or "",
		"mobile": sup.mobile_no or "",
		"email": sup.email_id or "",
		"gstin": sup.gstin or "",
		"gst_category": sup.gst_category or _resolve_gst_category(sup.gstin),
		"whatsapp": "",
		"address_name": "",
		"address_line1": "",
		"address_line2": "",
		"city": "",
		"pincode": "",
		"state": "",
		"primary_party": "",
		"primary_party_role": "",
		"disabled": sup.disabled or 0,
		"custom_credit_days": sup.get("custom_credit_days") or 0,
		"custom_lead_time_days": sup.get("custom_lead_time_days") or 0,
		"custom_order_cycle_days": sup.get("custom_order_cycle_days") or 0,
		"pricelist_percentages": [
			{"pricelist": row.pricelist, "percentage": float(row.percentage or 0)}
			for row in sup.get("custom_pricelist_percentages") or []
		],
		"bank_accounts": party_bank_accounts("Supplier", supplier),
	}

	# Fetch WhatsApp from Contact phone_nos row 1
	contact_name = frappe.db.get_value(
		"Dynamic Link",
		{"link_doctype": "Supplier", "link_name": supplier, "parenttype": "Contact"},
		"parent",
	)
	if contact_name:
		wa = frappe.db.get_value(
			"Contact Phone",
			{"parent": contact_name, "is_primary_mobile_no": 0},
			"phone",
			order_by="idx asc",
		)
		result["whatsapp"] = wa or ""

	address_name = frappe.db.get_value(
		"Dynamic Link",
		{"link_doctype": "Supplier", "link_name": supplier, "parenttype": "Address"},
		"parent",
	)
	if address_name:
		addr = frappe.get_doc("Address", address_name)
		result.update({
			"address_name": addr.name,
			"address_line1": addr.address_line1 or "",
			"address_line2": addr.address_line2 or "",
			"city": addr.city or "",
			"pincode": addr.pincode or "",
			"state": addr.state or "",
		})

	# Fetch Primary Party link
	links = frappe.get_all(
		"Party Link",
		fields=["primary_party", "primary_role"],
		filters={"secondary_party": supplier, "secondary_role": "Supplier"},
		limit=1
	)
	if links:
		result["primary_party"] = links[0].primary_party
		result["primary_party_role"] = links[0].primary_role

	return result


@frappe.whitelist()
def get_supplier_pricelist_percentages(supplier):
	"""Return only the Supplier's pricelist percentage rows (used by the price list override)."""
	rows = frappe.get_all(
		"Item Price List Percentage",
		filters={"parenttype": "Supplier", "parent": supplier},
		fields=["pricelist", "percentage"],
		order_by="idx asc",
	)
	return [{"pricelist": r.pricelist, "percentage": float(r.percentage or 0)} for r in rows]


@frappe.whitelist()
def update_supplier_full(data):
	"""Update Supplier + Address in one call."""
	if isinstance(data, str):
		data = json.loads(data)

	supplier_id = data.get("name")
	if not supplier_id:
		frappe.throw("Supplier name is required")

	address_line1 = (data.get("address_line1") or "").strip()

	new_supplier_name = (data.get("supplier_name") or data.get("new_supplier_name") or data.get("new_name") or "").strip()
	if new_supplier_name and supplier_id != new_supplier_name:
		# DB collation is case-insensitive: a case-only rename matches this same record.
		existing = frappe.db.exists("Supplier", new_supplier_name)
		if existing and existing != supplier_id:
			frappe.throw(f"Supplier with name '{new_supplier_name}' already exists.")
		from frappe.model.rename_doc import rename_doc as _rename_doc
		_rename_doc("Supplier", supplier_id, new_supplier_name, ignore_permissions=True)
		supplier_id = new_supplier_name

	sup = frappe.get_doc("Supplier", supplier_id)
	sup.supplier_name = new_supplier_name or sup.supplier_name
	sup.supplier_print_name = data.get("supplier_print_name") or ""
	sup.supplier_type = data.get("supplier_type") or sup.supplier_type or "Individual"
	sup.supplier_group = data.get("supplier_group") or sup.supplier_group or "All Supplier Groups"
	sup.mobile_no = data.get("mobile") or ""
	sup.email_id = data.get("email") or ""
	sup.gstin = data.get("gstin") or ""
	sup.gst_category = _resolve_gst_category(sup.gstin)
	sup.disabled = 1 if data.get("disabled") else 0
	if "pricelist_percentages" in data:
		_set_pricelist_percentages(sup, data["pricelist_percentages"])
	_set_day_params(sup, data)
	sup.save(ignore_permissions=True)

	if "bank_accounts" in data:
		sync_party_bank_accounts("Supplier", supplier_id, data["bank_accounts"])

	if "whatsapp" in data:
		_sync_whatsapp_to_contact(supplier_id, data.get("whatsapp") or "")

	# Handle Party Link modification / deletion
	primary_party = data.get("primary_party", "").strip()
	primary_role = data.get("primary_party_role", "").strip()

	existing_link_name = frappe.db.get_value(
		"Party Link",
		{"secondary_party": supplier_id, "secondary_role": "Supplier"},
		"name"
	)

	if existing_link_name:
		if not primary_party:
			frappe.delete_doc("Party Link", existing_link_name, ignore_permissions=True)
		else:
			link_doc = frappe.get_doc("Party Link", existing_link_name)
			if link_doc.primary_party != primary_party or link_doc.primary_role != primary_role:
				link_doc.primary_party = primary_party
				link_doc.primary_role = primary_role
				link_doc.save(ignore_permissions=True)
	else:
		if primary_party:
			link_doc = frappe.get_doc({
				"doctype": "Party Link",
				"primary_party": primary_party,
				"primary_role": primary_role,
				"secondary_party": supplier_id,
				"secondary_role": "Supplier",
				"type": "Supplier",
			})
			link_doc.insert(ignore_permissions=True)

	# A blank address leaves any existing linked address unchanged.
	if address_line1:
		address_name = data.get("address_name") or frappe.db.get_value(
			"Dynamic Link",
			{"link_doctype": "Supplier", "link_name": supplier_id, "parenttype": "Address"},
			"parent",
		)

		if address_name:
			addr = frappe.get_doc("Address", address_name)
			addr.address_line1 = address_line1
			addr.address_line2 = data.get("address_line2") or ""
			addr.city = data.get("city") or addr.city
			addr.pincode = data.get("pincode") or ""
			addr.state = data.get("state") or ""
			addr.gstin = data.get("gstin") or ""
			addr.save(ignore_permissions=True)
		else:
			addr = frappe.new_doc("Address")
			addr.address_title = sup.supplier_name
			addr.address_type = "Billing"
			addr.address_line1 = address_line1
			addr.address_line2 = data.get("address_line2") or ""
			addr.city = data.get("city") or ""
			addr.pincode = data.get("pincode") or ""
			addr.state = data.get("state") or ""
			addr.gstin = data.get("gstin") or ""
			addr.country = "India"
			addr.append("links", {"link_doctype": "Supplier", "link_name": supplier_id})
			addr.insert(ignore_permissions=True)

	return {
		"name": sup.name,
		"supplier_name": sup.supplier_name,
	}


@frappe.whitelist()
def search_suppliers(query=""):
	"""Search suppliers by name."""
	filters = [["supplier_name", "like", f"%{query}%"]] if query else []
	return frappe.get_all("Supplier", filters=filters, fields=["name", "supplier_name"], limit=30)


@frappe.whitelist()
def get_outstanding_purchase_invoices(supplier):
	"""Return outstanding vouchers (bills + journal entries) for a supplier.
	Delegates to the shared implementation in payment_api."""
	from ssplbilling.api.payment_api import get_outstanding_invoices as _impl
	return _impl(supplier, "Supplier")
