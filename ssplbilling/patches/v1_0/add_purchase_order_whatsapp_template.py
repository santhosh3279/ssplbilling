import frappe

from ssplbilling.setup import add_purchase_order_whatsapp_template


def execute():
	"""Add the WhatsApp template used when a Purchase Order is sent from the print window."""
	# The new Usage Area option must exist before the template can be saved
	frappe.reload_doc("ssplbilling", "doctype", "sspl_whatsapp_template_user")
	frappe.reload_doc("ssplbilling", "doctype", "sspl_whatsapp_template")
	add_purchase_order_whatsapp_template()
