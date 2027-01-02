import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.custom.doctype.property_setter.property_setter import make_property_setter

from ssplbilling.api.hours_pay import ensure_hours_pay_components
from ssplbilling.api.salary_structures import ensure_salary_components

CUSTOM_FIELDS = {
	"Landed Cost Taxes and Charges": [
		{
			"fieldname": "custom_distribute_by",
			"label": "Distribute By",
			"fieldtype": "Select",
			"options": "\nQty\nAmount\nDistribute Manually",
			"insert_after": "base_amount",
			"description": "How the billing app splits this charge over the items. Vouchers mixing methods are saved as Distribute Manually.",
		},
	],
	"Account": [
		{
			"fieldname": "custom_show_in_ledger_search",
			"label": "Show in Ledger Search",
			"fieldtype": "Check",
			"insert_after": "account_type",
			"default": "0",
			"description": "Update this account's balance live in billing ledger search. All accounts are listed there; the others refresh every few minutes.",
		},
	],
	"Item": [
		{
			"fieldname": "custom_pricelist_percentages",
			"label": "Pricelist Percentages",
			"fieldtype": "Table",
			"options": "Item Price List Percentage",
			"insert_after": "custom_max_stock",
		},
		{
			"fieldname": "custom_competitive_item",
			"label": "Competitive Item",
			"fieldtype": "Link",
			"options": "Competitive Item",
			"insert_after": "custom_pricelist_percentages",
		},
		{
			"fieldname": "custom_max_stock",
			"label": "Max Stock",
			"fieldtype": "Float",
			"insert_after": "safety_stock",
		},
		{
			"fieldname": "custom_max_order_qty",
			"label": "Max Order Qty",
			"fieldtype": "Float",
			"insert_after": "min_order_qty",
		},
		{
			"fieldname": "custom_pack_size",
			"label": "Pack Size",
			"fieldtype": "Float",
			"insert_after": "custom_max_order_qty",
			"non_negative": 1,
			"description": "Units per case. Suggested order quantities round up to a multiple of this.",
		},
		{
			"fieldname": "custom_item_schemes",
			"label": "Schemes",
			"fieldtype": "Table",
			"options": "Item Scheme",
			"insert_after": "custom_pack_size",
		},
		{
			"fieldname": "custom_agreed_rates",
			"label": "Supplier Agreed Rates",
			"fieldtype": "Table",
			"options": "Item Agreed Rate",
			"insert_after": "custom_item_schemes",
			"description": "Net rate after discount, per stock UOM, agreed with each supplier. Purchase Invoice rows billed above it turn red (Alt+A there sets it).",
		},
	],
	"Employee": [
		{
			"fieldname": "custom_payment_due_date",
			"label": "Payment Due Date",
			"fieldtype": "Date",
			"insert_after": "cell_number",
			"description": "Date the outstanding balance is expected by. Set from the Outstanding Balance report.",
		},
	],
	"Customer": [
		{
			"fieldname": "custom_payment_due_date",
			"label": "Payment Due Date",
			"fieldtype": "Date",
			"insert_after": "payment_terms",
			"description": "Date the outstanding balance is expected by. Set from the Outstanding Balance report.",
		},
		{
			"fieldname": "custom_due_reminder_off",
			"label": "No Automatic Due Reminder",
			"fieldtype": "Check",
			"default": "0",
			"insert_after": "custom_payment_due_date",
			"description": "Leaves this customer out of the automatic WhatsApp reminder sent on the Payment Due Date.",
		},
		{
			"fieldname": "custom_due_reminder_sent_for",
			"label": "Due Reminder Handled For",
			"fieldtype": "Date",
			"insert_after": "custom_due_reminder_off",
			"read_only": 1,
			"no_copy": 1,
			"description": "The due date the automatic reminder last went out for, so it is sent once. A new due date sends again.",
		},
		{
			"fieldname": "customer_print_name",
			"fieldtype": "Data",
			"label": "Customer Print Name",
			"insert_after": "customer_name",
			"translatable": 0,
		},
		{
			"fieldname": "pricelist_multiplication_factor",
			"label": "Pricelist multiplication factor",
			"fieldtype": "Float",
			"insert_after": "default_price_list",
		},
		{
			"fieldname": "customer_discount_percentage",
			"label": "Discount %",
			"fieldtype": "Percent",
			"insert_after": "pricelist_multiplication_factor",
			"description": "Bill discount the billing pages fill in when this customer is picked.",
		},
		{
			"fieldname": "whatsapp_enabled",
			"label": "WhatsApp Enabled",
			"fieldtype": "Check",
			"default": "1",
			"insert_after": "customer_print_name",
			"description": "Untick to stop using the saved WhatsApp number: sending a bill then asks for a number every time and keeps none.",
		},
		{
			"fieldname": "whatsapp_status",
			"label": "WhatsApp Status",
			"fieldtype": "Select",
			"options": "Not Checked\nValid\nInvalid",
			"default": "Not Checked",
			"insert_after": "whatsapp_enabled",
			"read_only": 1,
			"in_standard_filter": 1,
			"description": "Checked when the party is saved, on Check, or when a bill is sent. Stays Valid until a send fails or the number changes.",
		},
		{
			"fieldname": "whatsapp_verified_number",
			"label": "WhatsApp Number Checked",
			"fieldtype": "Data",
			"insert_after": "whatsapp_status",
			"read_only": 1,
		},
		{
			"fieldname": "whatsapp_checked_on",
			"label": "WhatsApp Checked On",
			"fieldtype": "Datetime",
			"insert_after": "whatsapp_verified_number",
			"read_only": 1,
		},
	],
	"Quotation": [
		{
			"fieldname": "custom_address_section",
			"fieldtype": "Section Break",
			"label": "Custom Address",
			"insert_after": "customer_name",
			"collapsible": 1,
		},
		{
			"fieldname": "custom_customer_name",
			"fieldtype": "Data",
			"label": "Custom Customer Name",
			"insert_after": "custom_address_section",
			"translatable": 0,
		},
		{
			"fieldname": "custom_address_line1",
			"fieldtype": "Data",
			"label": "Address Line 1",
			"insert_after": "custom_customer_name",
			"translatable": 0,
		},
		{
			"fieldname": "custom_address_line2",
			"fieldtype": "Data",
			"label": "Address Line 2",
			"insert_after": "custom_address_line1",
			"translatable": 0,
		},
		{
			"fieldname": "custom_mobile_number",
			"fieldtype": "Data",
			"label": "Mobile Number",
			"insert_after": "custom_address_line2",
			"translatable": 0,
		},
		{
			"fieldname": "custom_remarks",
			"fieldtype": "Small Text",
			"label": "Remarks",
			"insert_after": "custom_mobile_number",
		},
		{
			"fieldname": "customer_rate_multiplier",
			"fieldtype": "Check",
			"label": "Customer Rate Multiplier",
			"insert_after": "custom_remarks",
			"default": "1",
		},
		{
			"fieldname": "custom_half_tax_discount",
			"fieldtype": "Check",
			"label": "Half Tax Discount",
			"insert_after": "customer_rate_multiplier",
			"default": "0",
		},
	],
	"Supplier": [
		{
			"fieldname": "custom_payment_due_date",
			"label": "Payment Due Date",
			"fieldtype": "Date",
			"insert_after": "custom_credit_days",
			"description": "Date the outstanding balance is expected by. Set from the Outstanding Balance report.",
		},
		{
			"fieldname": "supplier_print_name",
			"fieldtype": "Data",
			"label": "Supplier Print Name",
			"insert_after": "supplier_name",
			"translatable": 0,
		},
		{
			"fieldname": "whatsapp_status",
			"label": "WhatsApp Status",
			"fieldtype": "Select",
			"options": "Not Checked\nValid\nInvalid",
			"default": "Not Checked",
			"insert_after": "supplier_print_name",
			"read_only": 1,
			"in_standard_filter": 1,
			"description": "Checked when the party is saved, on Check, or when a bill is sent. Stays Valid until a send fails or the number changes.",
		},
		{
			"fieldname": "whatsapp_verified_number",
			"label": "WhatsApp Number Checked",
			"fieldtype": "Data",
			"insert_after": "whatsapp_status",
			"read_only": 1,
		},
		{
			"fieldname": "whatsapp_checked_on",
			"label": "WhatsApp Checked On",
			"fieldtype": "Datetime",
			"insert_after": "whatsapp_verified_number",
			"read_only": 1,
		},
		{
			"fieldname": "custom_pricelist_percentages",
			"label": "Pricelist Percentages",
			"fieldtype": "Table",
			"options": "Item Price List Percentage",
			"insert_after": "whatsapp_checked_on",
		},
		{
			"fieldname": "custom_credit_days",
			"label": "Credit Days",
			"fieldtype": "Int",
			"insert_after": "payment_terms",
			"non_negative": 1,
			"description": "Purchase bill due date = supplier bill date + these days. Not used when a Payment Terms Template is set.",
		},
		{
			"fieldname": "custom_stock_ordering_section",
			"label": "Stock Ordering",
			"fieldtype": "Section Break",
			"insert_after": "custom_pricelist_percentages",
		},
		{
			"fieldname": "custom_lead_time_days",
			"label": "Lead Time (Days)",
			"fieldtype": "Int",
			"insert_after": "custom_stock_ordering_section",
			"non_negative": 1,
			"description": "Days from placing an order to goods received.",
		},
		{
			"fieldname": "custom_suggest_safety_formula",
			"label": "Safety Stock Formula",
			"fieldtype": "Small Text",
			"insert_after": "custom_lead_time_days",
			"description": "Stock Status Report Suggest formula for this supplier's items, e.g. HWS. Set from the Suggest panel.",
		},
		{
			"fieldname": "custom_stock_ordering_cb",
			"fieldtype": "Column Break",
			"insert_after": "custom_lead_time_days",
		},
		{
			"fieldname": "custom_order_cycle_days",
			"label": "Order Cycle (Days)",
			"fieldtype": "Int",
			"insert_after": "custom_stock_ordering_cb",
			"non_negative": 1,
			"description": "Days between orders to this supplier (7 = weekly, 30 = monthly).",
		},
		{
			"fieldname": "custom_suggest_min_order_formula",
			"label": "Min Order Formula",
			"fieldtype": "Small Text",
			"insert_after": "custom_order_cycle_days",
			"description": "Stock Status Report Suggest formula for this supplier's items, e.g. HMS * 1.2. Set from the Suggest panel.",
		},
	],
	"Sales Invoice": [
		{
			"fieldname": "mop",
			"label": "MOP",
			"fieldtype": "Select",
			"options": "Cash\nCredit",
			"insert_after": "customer_name",
		},
		{
			"fieldname": "custom_remarks",
			"fieldtype": "Small Text",
			"label": "Remarks",
			"insert_after": "custom_mobile_number",
		},
		{
			"fieldname": "custom_upi_amount",
			"fieldtype": "Currency",
			"label": "UPI Amount",
			"insert_after": "mop",
			"read_only": 1,
			"no_copy": 1,
			"allow_on_submit": 1,
			"description": "UPI received when the bill was settled at the cashier / POS; copied to its alternate-company bill.",
		},
		{
			"fieldname": "custom_card_amount",
			"fieldtype": "Currency",
			"label": "Card Amount",
			"insert_after": "custom_upi_amount",
			"read_only": 1,
			"no_copy": 1,
			"allow_on_submit": 1,
			"description": "Card received when the bill was settled at the cashier / POS; copied to its alternate-company bill.",
		},
	],
	"Stock Reconciliation": [
		{
			"fieldname": "custom_remarks",
			"fieldtype": "Small Text",
			"label": "Remarks",
			"insert_after": "difference_amount",
		},
	],
	"Purchase Invoice": [
		{
			"fieldname": "custom_remarks",
			"fieldtype": "Small Text",
			"label": "Remarks",
			"insert_after": "supplier_name",
			"allow_on_submit": 1,
		},
		{
			"fieldname": "custom_mirrored",
			"fieldtype": "Data",
			"label": "Mirrored Invoice Number",
			"insert_after": "is_return",
			"allow_on_submit": 1,
			"in_list_view": 1,
			"in_standard_filter": 1,
		},
	],
	# hrms evaluates the structure's formulas when an assignment is saved, with no slip
	# yet. These stand for a full month without absence or overtime, only so that the
	# formulas resolve; the Salary Slip's fields of the same name override them.
	"Salary Structure Assignment": [
		{
			"fieldname": fieldname,
			"fieldtype": "Float",
			"label": label,
			"insert_after": "base",
			"default": default,
			"hidden": 1,
			"read_only": 1,
			"print_hide": 1,
			"no_copy": 1,
		}
		for fieldname, label, default in (
			("custom_short_hours_days", "Short Hours (Days)", "0"),
			("custom_overtime_days", "Overtime (Days)", "0"),
			("custom_overtime_multiplier", "Overtime Rate Multiplier", "0"),
			("custom_salary_days", "Salary Days (of 30)", "30"),
			("custom_unpaid_days", "Unpaid Days", "0"),
			("custom_weekdays_worked", "Weekdays Worked", "26"),
			("custom_holidays_worked", "Sundays / Holidays Worked", "0"),
			("custom_weekday_overtime_days", "Weekday Overtime (Days)", "0"),
		)
	],
	# Filled by ssplbilling.api.hours_pay before hrms validates the slip; the Short
	# Hours Deduction and Overtime Pay component formulas read them.
	"Salary Slip": [
		{
			"fieldname": "custom_short_hours_days",
			"fieldtype": "Float",
			"label": "Short Hours (Days)",
			"description": "Unpaid share of the days worked below the full-day share of the shift",
			"insert_after": "payment_days",
			"read_only": 1,
			"precision": "3",
		},
		{
			"fieldname": "custom_short_hours",
			"fieldtype": "Float",
			"label": "Short Hours",
			"description": "Hours missing against the shift on those days",
			"insert_after": "custom_short_hours_days",
			"read_only": 1,
			"precision": "2",
		},
		{
			"fieldname": "custom_overtime_days",
			"fieldtype": "Float",
			"label": "Overtime (Days)",
			"description": "Overtime hours as day equivalents (hours / that day's shift hours)",
			"insert_after": "custom_short_hours",
			"read_only": 1,
			"precision": "3",
		},
		{
			"fieldname": "custom_overtime_hours",
			"fieldtype": "Float",
			"label": "Overtime Hours",
			"insert_after": "custom_overtime_days",
			"read_only": 1,
			"precision": "2",
		},
		{
			"fieldname": "custom_overtime_multiplier",
			"fieldtype": "Float",
			"label": "Overtime Rate Multiplier",
			"description": "Copied from SSPL HRMS when the slip is calculated",
			"insert_after": "custom_overtime_hours",
			"read_only": 1,
			"precision": "2",
		},
		# Filled by ssplbilling.api.salary_slip_days before hrms validates the slip; the
		# Monthly (30 days) and Daily Wage structures read them.
		{
			"fieldname": "custom_salary_days",
			"fieldtype": "Float",
			"label": "Salary Days (of 30)",
			"description": "30 for a full month of any length, fewer when the employee joined or left in it",
			"insert_after": "custom_overtime_multiplier",
			"read_only": 1,
			"precision": "3",
		},
		{
			"fieldname": "custom_unpaid_days",
			"fieldtype": "Float",
			"label": "Unpaid Days",
			"description": "Absent, unmarked, half days and unpaid leave",
			"insert_after": "custom_salary_days",
			"read_only": 1,
			"precision": "3",
		},
		{
			"fieldname": "custom_weekdays_worked",
			"fieldtype": "Float",
			"label": "Weekdays Worked",
			"description": "Days worked that are not holidays; a half day is 0.5",
			"insert_after": "custom_unpaid_days",
			"read_only": 1,
			"precision": "3",
		},
		{
			"fieldname": "custom_holidays_worked",
			"fieldtype": "Float",
			"label": "Sundays / Holidays Worked",
			"description": "Each counts as a full day",
			"insert_after": "custom_weekdays_worked",
			"read_only": 1,
			"precision": "3",
		},
		{
			"fieldname": "custom_weekday_overtime_days",
			"fieldtype": "Float",
			"label": "Weekday Overtime (Days)",
			"description": "Overtime without the hours worked on holidays",
			"insert_after": "custom_holidays_worked",
			"read_only": 1,
			"precision": "3",
		},
		{
			"fieldname": "custom_weekday_overtime_hours",
			"fieldtype": "Float",
			"label": "Weekday Overtime Hours",
			"description": "The same in hours",
			"insert_after": "custom_weekday_overtime_days",
			"read_only": 1,
			"precision": "2",
		},
		# Filled by ssplbilling.api.salary_slip_days after hrms has calculated the slip.
		{
			"fieldname": "custom_attendance_tab",
			"fieldtype": "Tab Break",
			"label": "Attendance & Calculation",
			"insert_after": "payment_days_calculation_help",
		},
		{
			"fieldname": "custom_calculation_details",
			"fieldtype": "Small Text",
			"label": "Calculation",
			"insert_after": "custom_attendance_tab",
			"read_only": 1,
			"no_copy": 1,
		},
		{
			"fieldname": "custom_attendance_days",
			"fieldtype": "Table",
			"label": "Attendance Days",
			"options": "SSPL Salary Slip Day",
			"insert_after": "custom_calculation_details",
			"read_only": 1,
			"no_copy": 1,
		},
	],
}


# Mirrors allTiles in frontend/src/pages/Dashboard.vue — (tile_id, tile_label, bucket).
# Add a row here when a new tile is added to the dashboard.
DASHBOARD_TILES = [
	# Sale
	("sales", "Sales Invoice", "Sale"),
	("mobile-bill", "Mobile Bill", "Sale"),
	("quotation", "Quotation", "Sale"),
	("cashier", "Cashier Desk", "Sale"),
	("cashier-mobile", "Cashier Mobile", "Sale"),
	("pos", "POS Billing", "Sale"),
	("sales-order", "Sales Order", "Sale"),
	("Cashier-Management", "Cashier Management", "Sale"),
	("cancellation", "Cancellation", "Sale"),
	("modifysubmitted", "Modify Submitted Bill", "Sale"),
	# Purchase
	("purchase-invoice", "Purchase Invoice", "Purchase"),
	("purchase-order", "Purchase Order", "Purchase"),
	("purchase-submit", "Purchase Desk", "Purchase"),
	# Stock
	("stock-reconciliation", "Stock Reconciliation", "Stock"),
	("store-transfer", "Store Transfer", "Stock"),
	("repack", "Repack Entry", "Stock"),
	("land-cost-voucher", "Landed Cost Voucher", "Stock"),
	("stock-check", "Stock Check", "Stock"),
	# Accounts
	("expense", "Cash Box Entry", "Accounts"),
	("single-entry", "Single Entry", "Accounts"),
	("payment", "Payment Receipt", "Accounts"),
	("paytm-link", "Paytm Receipt", "Accounts"),
	("paytm-unknown", "Paytm Unknown Payments", "Accounts"),
	("bank-statement", "Bank Statement", "Accounts"),
	("unreconciled", "Unreconciled Entries", "Accounts"),
	("payment-reconciliation", "Payment Reconciliation", "Accounts"),
	("journal-contra", "Journal Contra", "Accounts"),
	("cheques", "Cheque Register", "Accounts"),
	("outstanding-bills", "Outstanding", "Accounts"),
	("incentive-redeem", "Incentive Redeem", "Accounts"),
	("incentive-entry", "Incentive Entry", "Accounts"),
	("account-tree", "Chart of Accounts", "Accounts"),
	# Ledger View
	("stock-ledger", "Stock", "Ledger View"),
	("ledger", "Customer Ledger", "Ledger View"),
	("incentive-ledger", "Incentive Ledger", "Ledger View"),
	("general-ledger", "General Ledger", "Ledger View"),
	("party-bills", "Party Bills", "Ledger View"),
	# SSPL Special
	("loading-receipt", "Loading Receipt", "SSPL Special"),
	("customer-enquiry", "Customer Enquiry", "SSPL Special"),
	("parcel-address", "Parcel Address", "SSPL Special"),
	("pricing-rules", "Discount Rules", "SSPL Special"),
	("naming-settings", "Naming Settings", "SSPL Special"),
	("barcode-print", "Print Barcodes", "SSPL Special"),
	("item-barcode", "Item Barcodes", "SSPL Special"),
	("catelogue", "TV Display", "SSPL Special"),
	("catalogueviewer", "Catalogue Viewer", "SSPL Special"),
	("offer-display", "Offer Display", "SSPL Special"),
	("hrms", "HRMS Dashboard", "SSPL Special"),
	("employee", "Employee Directory", "SSPL Special"),
	("essl-machines", "eSSL Machines", "SSPL Special"),
	("create-user", "Create User", "SSPL Special"),
	("whatsapp-link", "WhatsApp Link", "SSPL Special"),
	("whatsapp-chat", "WhatsApp Chat", "SSPL Special"),
	("competitive", "Competitive Items", "SSPL Special"),
	("ai-chat", "AI Chat", "SSPL Special"),
	("order-reminder", "Order Reminder", "SSPL Special"),
	("ae-company", "AE Company", "SSPL Special"),
	("document-print", "Document Print", "SSPL Special"),
	("daily-report", "Daily Report", "Report"),
	("reports", "Reports", "Report"),
	("store-sale-report", "Store Sale Report", "Report"),
	("cost-center-sale-report", "Cost Center Sale Report", "Report"),
	("stock-status-report", "Stock Status Report", "Report"),
	("outstanding-customers-report", "Outstanding Customers", "Report"),
	("batch-reports", "Batch Reports", "Report"),
]


def sync_dashboard_tiles():
	"""Upsert SSPL Dashboard Tile records from DASHBOARD_TILES. Never deletes,
	so tiles removed from the list stay selectable until removed manually."""
	from ssplbilling.api.license_api import get_tile_tier

	if not frappe.db.exists("DocType", "SSPL Dashboard Tile"):
		return
	for tile_id, tile_label, bucket in DASHBOARD_TILES:
		# Lowest license tier that unlocks the tile; blank for free tiles.
		license_tier = get_tile_tier(tile_id)[1] or ""
		if frappe.db.exists("SSPL Dashboard Tile", tile_id):
			frappe.db.set_value(
				"SSPL Dashboard Tile",
				tile_id,
				{"tile_label": tile_label, "bucket": bucket, "license_tier": license_tier},
				update_modified=False,
			)
		else:
			frappe.get_doc(
				{
					"doctype": "SSPL Dashboard Tile",
					"tile_id": tile_id,
					"tile_label": tile_label,
					"bucket": bucket,
					"license_tier": license_tier,
				}
			).insert(ignore_permissions=True)


def sync_offer_print_template():
	"""Seed the editable catalogue Print Template for the offer page export.

	Only inserted when missing, so desk edits to the layout survive migrations.
	Print Template belongs to the printer_server_configuration app; nothing is
	seeded when that app is not installed.
	"""
	from ssplbilling.api.offer_api import OFFER_PRINT_TEMPLATE, get_default_catalog_html

	if not frappe.db.exists("DocType", "Offer-Items"):
		return
	if not frappe.db.exists("DocType", "Print Template"):
		return
	if frappe.db.exists("Print Template", OFFER_PRINT_TEMPLATE):
		return

	html = get_default_catalog_html()
	if not html:
		return

	frappe.get_doc(
		{
			"doctype": "Print Template",
			"template_name": OFFER_PRINT_TEMPLATE,
			"source_type": "DocType",
			"document_type": "Offer-Items",
			"format_type": "Custom PDF",
			"custom_pdf_page_size": "A4",
			"custom_pdf_orientation": "Portrait",
			"custom_pdf_template": html,
		}
	).insert(ignore_permissions=True)



def sync_party_history_print_template():
	"""Seed the Print Template the party history modal prints through (Custom PDF, A4).

	No document type: like the party ledger templates, it reads its data from document_name
	through get_party_history_for_print. Only inserted when missing, so desk edits survive.
	"""
	from ssplbilling.api.itemsearch_api import PARTY_HISTORY_PRINT_TEMPLATE

	if not frappe.db.exists("DocType", "Print Template"):
		return
	if frappe.db.exists("Print Template", PARTY_HISTORY_PRINT_TEMPLATE):
		return

	path = frappe.get_app_path("ssplbilling", "templates", "print", "party_history.html")
	with open(path, encoding="utf-8") as template_file:
		html = template_file.read()

	frappe.get_doc(
		{
			"doctype": "Print Template",
			"template_name": PARTY_HISTORY_PRINT_TEMPLATE,
			"source_type": "DocType",
			"format_type": "Custom PDF",
			"custom_pdf_page_size": "A4",
			"custom_pdf_orientation": "Portrait",
			# Custom PDF ignores the template's @page margin and prints edge to edge without these
			"custom_pdf_margin_top": "15mm",
			"custom_pdf_margin_bottom": "20mm",
			"custom_pdf_margin_left": "15mm",
			"custom_pdf_margin_right": "15mm",
			"custom_pdf_template": html,
		}
	).insert(ignore_permissions=True)


INVOICE_EMAIL_TEMPLATE = "SSPL Invoice"

# Rendered by email_api.get_email_content with the bill's fields and the bill as doc.
# doc.get() keeps one template working for every doctype the print window mails.
INVOICE_EMAIL_SUBJECT = (
	'{{ doc.doctype }} {{ doc.name }}{% if doc.get("company") %} - {{ doc.get("company") }}{% endif %}'
)

INVOICE_EMAIL_HTML = """\
{%- set party = doc.get("customer_name") or doc.get("supplier_name") or doc.get("party_name") -%}
{%- set date_field = "posting_date" if doc.get("posting_date") else "transaction_date" -%}
<p>Dear {{ party or "Customer" }},</p>
<p>
	Please find attached {{ doc.doctype }} <b>{{ doc.name }}</b>
	{%- if doc.get(date_field) %} dated {{ doc.get_formatted(date_field) }}{% endif %}.
</p>
{%- if doc.get("grand_total") %}
<table cellpadding="4" style="border-collapse: collapse;">
	<tr>
		<td>Bill Amount</td>
		<td style="text-align: right;"><b>{{ doc.get_formatted("rounded_total" if doc.get("rounded_total") else "grand_total") }}</b></td>
	</tr>
	{%- if doc.get("docstatus") == 1 and doc.get("outstanding_amount") %}
	<tr>
		<td>Balance Due</td>
		<td style="text-align: right;"><b>{{ doc.get_formatted("outstanding_amount") }}</b></td>
	</tr>
	{%- endif %}
</table>
{%- endif %}
<p>For any query about this bill, reply to this email.</p>
<p>Thank you for your business.<br>Regards,<br>{{ doc.get("company") or "" }}</p>
{{ email_signature or "" }}
"""


def sync_invoice_email_template():
	"""Seed the bill Email Template and make it the Bill Sending template.

	The template is only inserted when missing, so desk edits survive migrations, and
	is only assigned when Bill Sending has no template yet, so a chosen one is kept.
	"""
	from ssplbilling.ssplbilling.doctype.sspl_email_settings.sspl_email_settings import AREA_BILL_SENDING

	if not frappe.db.exists("Email Template", INVOICE_EMAIL_TEMPLATE):
		frappe.get_doc(
			{
				"doctype": "Email Template",
				"name": INVOICE_EMAIL_TEMPLATE,
				"subject": INVOICE_EMAIL_SUBJECT,
				"use_html": 1,
				"response_html": INVOICE_EMAIL_HTML,
			}
		).insert(ignore_permissions=True)

	if not frappe.db.exists("DocType", "SSPL Email Settings"):
		return
	settings = frappe.get_single("SSPL Email Settings")
	row = next((r for r in settings.template_usages if r.usage_area == AREA_BILL_SENDING), None)
	if row and row.email_template:
		return
	if row:
		row.email_template = INVOICE_EMAIL_TEMPLATE
	else:
		settings.append(
			"template_usages", {"usage_area": AREA_BILL_SENDING, "email_template": INVOICE_EMAIL_TEMPLATE}
		)
	settings.save(ignore_permissions=True)


PURCHASE_ORDER_WHATSAPP_TEMPLATE = "SSPL Purchase Order"
PURCHASE_ORDER_WHATSAPP_MESSAGE = """Dear {{supplier_name}},

Please find attached our Purchase Order {{name}} dated {{transaction_date}}.
Order value: {{grand_total}}

Kindly confirm the order and the expected delivery date.

Thanks and Regards,
{{company}}"""


def add_purchase_order_whatsapp_template():
	"""Seed the Purchase Order Sending template. Runs once (install or patch), so a template edited or
	deleted on the desk stays that way; an All Users template already set for the area is kept."""
	from ssplbilling.api.whatsapp_api import AREA_PURCHASE_ORDER_SENDING, TEMPLATE_DOCTYPE

	if frappe.db.exists(TEMPLATE_DOCTYPE, PURCHASE_ORDER_WHATSAPP_TEMPLATE) or frappe.db.exists(
		TEMPLATE_DOCTYPE, {"usage_area": AREA_PURCHASE_ORDER_SENDING, "all_users": 1}
	):
		return
	frappe.get_doc(
		{
			"doctype": TEMPLATE_DOCTYPE,
			"template_name": PURCHASE_ORDER_WHATSAPP_TEMPLATE,
			"usage_area": AREA_PURCHASE_ORDER_SENDING,
			"all_users": 1,
			"message": PURCHASE_ORDER_WHATSAPP_MESSAGE,
		}
	).insert(ignore_permissions=True)


OUTSTANDING_WHATSAPP_TEMPLATE = "SSPL Outstanding Balance"


def add_outstanding_whatsapp_template():
	"""Seed the Outstanding Balance template. Runs once (install or patch), like the Purchase Order one."""
	from ssplbilling.api.whatsapp_api import (
		AREA_OUTSTANDING_BALANCE,
		OUTSTANDING_BALANCE_MESSAGE,
		TEMPLATE_DOCTYPE,
	)

	if frappe.db.exists(TEMPLATE_DOCTYPE, OUTSTANDING_WHATSAPP_TEMPLATE) or frappe.db.exists(
		TEMPLATE_DOCTYPE, {"usage_area": AREA_OUTSTANDING_BALANCE, "all_users": 1}
	):
		return
	frappe.get_doc(
		{
			"doctype": TEMPLATE_DOCTYPE,
			"template_name": OUTSTANDING_WHATSAPP_TEMPLATE,
			"usage_area": AREA_OUTSTANDING_BALANCE,
			"all_users": 1,
			"message": OUTSTANDING_BALANCE_MESSAGE,
		}
	).insert(ignore_permissions=True)


def backfill_mirrored_purchase_invoices():
	"""Set custom_mirrored with mirrored invoice name on existing mirrored purchase invoices."""
	if not frappe.db.has_column("Purchase Invoice", "custom_mirrored"):
		return
	try:
		frappe.db.sql("ALTER TABLE `tabPurchase Invoice` MODIFY `custom_mirrored` varchar(140)")
	except Exception:
		pass
	frappe.db.sql("""
		UPDATE `tabPurchase Invoice` pi1
		JOIN `tabPurchase Invoice` pi2
		ON (CONCAT(pi2.name, '/') = pi1.name OR CONCAT(pi1.name, '/') = pi2.name)
		AND pi1.name != pi2.name
		SET pi1.custom_mirrored = pi2.name, pi2.custom_mirrored = pi1.name
		WHERE pi1.docstatus = 1 AND pi2.docstatus = 1
	""")


def allow_supplier_bill_no_edit_after_submit():
	"""Let the supplier bill no and date on a submitted Purchase Invoice be corrected."""
	for fieldname in ("bill_no", "bill_date"):
		make_property_setter(
			"Purchase Invoice", fieldname, "allow_on_submit", 1, "Check", validate_fields_for_doctype=False
		)


def after_install():
	create_custom_fields(CUSTOM_FIELDS, ignore_validate=True)
	sync_dashboard_tiles()
	sync_offer_print_template()
	sync_party_history_print_template()
	sync_invoice_email_template()
	backfill_mirrored_purchase_invoices()
	allow_supplier_bill_no_edit_after_submit()
	ensure_hours_pay_components()
	add_purchase_order_whatsapp_template()
	add_outstanding_whatsapp_template()
	ensure_salary_components()


def after_migrate():
	create_custom_fields(CUSTOM_FIELDS, ignore_validate=True)
	sync_dashboard_tiles()
	sync_offer_print_template()
	sync_party_history_print_template()
	sync_invoice_email_template()
	backfill_mirrored_purchase_invoices()
	allow_supplier_bill_no_edit_after_submit()
	ensure_hours_pay_components()
	ensure_salary_components()
