import frappe

from ssplbilling.setup import add_outstanding_whatsapp_template


def execute():
	"""Add the WhatsApp template used by the Outstanding Balance report's WhatsApp button."""
	# The new Usage Area option must exist before the template can be saved
	frappe.reload_doc("ssplbilling", "doctype", "sspl_whatsapp_template_user")
	frappe.reload_doc("ssplbilling", "doctype", "sspl_whatsapp_template")
	add_outstanding_whatsapp_template()
