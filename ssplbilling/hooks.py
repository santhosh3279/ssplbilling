app_name = "ssplbilling"
app_title = "Ssplbilling"
app_publisher = "SSPL"
app_description = "Billing and custom app for Sundaram and Sons Private Ltd."
app_email = "santhosh.sundaran007@gmail.com"
app_license = "mit"

website_route_rules = [
	{"from_route": "/frontend/<path:path>", "to_route": "frontend"},
	{"from_route": "/tvlivedisplay/<path:path>", "to_route": "frontend"},
	{"from_route": "/tvmat/<path:path>", "to_route": "frontend"},
	{"from_route": "/catalogue/<path:path>", "to_route": "frontend"},
	{"from_route": "/tvdisplay", "to_route": "frontend"},
	{"from_route": "/displaycatalogue", "to_route": "frontend"},
]

# "Block ERPNext Desk" in SSPL Dashboard Tile Access
before_request = ["ssplbilling.desk_access.block_desk_request"]
page_renderer = ["ssplbilling.desk_access.BlockedDeskPage"]

fixtures = [
	{
		"dt": "Custom Field",
		"filters": [
			["dt", "in", ["Item", "Employee", "Sales Invoice", "Purchase Invoice", "Stock Entry", "Customer", "Supplier", "Quotation", "Barcode Items"]],
			[
				"fieldname",
				"in",
				[
					"item_print_name",
					"custom_is_gst_item",
					"custom_max_stock",
					"custom_max_order_qty",
					"incentive_section",
					"incentive_system",
					"total_incentive",
					"redeemed_incentive",
					"balance_incentive",
					"customer_print_name",
					"supplier_print_name",
					"custom_address_section",
					"custom_customer_name",
					"custom_address_line1",
					"custom_address_line2",
					"custom_mobile_number",
					"custom_remarks",
					"customer_rate_multiplier",
					"custom_half_tax_discount",
					"mop",
					"custom_mirrored",
					"custom_text",
					"custom_discount_rule",
				],
			],
		],
	}
]


# Apps
# ------------------

# required_apps = []

# Each item in the list will be shown as an app in the apps page
# add_to_apps_screen = [
# 	{
# 		"name": "ssplbilling",
# 		"logo": "/assets/ssplbilling/logo.png",
# 		"title": "Ssplbilling",
# 		"route": "/ssplbilling",
# 		"has_permission": "ssplbilling.api.permission.has_app_permission"
# 	}
# ]

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/ssplbilling/css/ssplbilling.css"
# app_include_js = "/assets/ssplbilling/js/ssplbilling.js"

# include js, css files in header of web template
# web_include_css = "/assets/ssplbilling/css/ssplbilling.css"
# web_include_js = "/assets/ssplbilling/js/ssplbilling.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "ssplbilling/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
doctype_js = {"Salary Slip": "public/js/salary_slip.js"}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "ssplbilling/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# automatically load and sync documents of this doctype from downstream apps
# importable_doctypes = [doctype_1]

# Jinja
# ----------

# add methods and filters to jinja environment
# get_ledger_for_print: party-ledger Print Templates read the same data as the General Ledger page
# get_party_history_for_print: the party history Print Template reads the history modal's rows
jinja = {
	"methods": [
		"ssplbilling.api.ledger_api.get_ledger_for_print",
		"ssplbilling.api.itemsearch_api.get_party_history_for_print",
	],
}

# Installation
# ------------

# before_install = "ssplbilling.install.before_install"
after_install = "ssplbilling.setup.after_install"

# Uninstallation
# ------------

after_migrate = ["ssplbilling.setup.after_migrate"]
# before_uninstall = "ssplbilling.uninstall.before_uninstall"
# after_uninstall = "ssplbilling.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "ssplbilling.utils.before_app_install"
# after_app_install = "ssplbilling.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "ssplbilling.utils.before_app_uninstall"
# after_app_uninstall = "ssplbilling.utils.after_app_uninstall"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "ssplbilling.notifications.get_notification_config"

# Permissions
# -----------
# Permissions evaluated in scripted ways

# permission_query_conditions = {
# 	"Event": "frappe.desk.doctype.event.event.get_permission_query_conditions",
# }
#
# has_permission = {
# 	"Event": "frappe.desk.doctype.event.event.has_permission",
# }

# Document Events
# ---------------
# Hook on document methods and events

doc_events = {
	"Stock Ledger Entry": {
		"after_insert": [
			"ssplbilling.api.offer_sync.publish_catalogue_stock_update",
			"ssplbilling.api.stock_utils.publish_stock_ledger_update",
		],
	},
	"Sales Invoice": {
		"autoname": "ssplbilling.api.SaleEntry_api.set_suffix_for_original_invoice",
		"before_insert": "ssplbilling.api.SaleEntry_api.enforce_ignore_pricing_rule",
		"before_save": "ssplbilling.api.SaleEntry_api.enforce_ignore_pricing_rule",
		"validate": "ssplbilling.api.SaleEntry_api.sync_gst_category",
		"after_insert": "ssplbilling.api.panel_sync.publish_bill_panel_update",
		"on_update": [
			"ssplbilling.api.stock_utils.clear_draft_invoice_qtys_cache",
			"ssplbilling.api.panel_sync.publish_bill_panel_update",
		],
		"before_submit": "ssplbilling.api.e_invoice_api.before_submit",
		"on_submit": [
			"ssplbilling.api.stock_utils.clear_draft_invoice_qtys_cache",
			"ssplbilling.api.ledger_utils.publish_ledger_balance_updates",
			"ssplbilling.api.panel_sync.publish_bill_panel_update",
			"ssplbilling.api.e_invoice_api.on_submit",
			"ssplbilling.incentive_utils.publish_incentive_bills_update",
		],
		"on_cancel": [
			"ssplbilling.incentive_utils.cancel_linked_invoice_incentives",
			"ssplbilling.api.stock_utils.clear_draft_invoice_qtys_cache",
			"ssplbilling.api.ledger_utils.publish_ledger_balance_updates",
			"ssplbilling.api.panel_sync.publish_bill_panel_update",
			"ssplbilling.incentive_utils.publish_incentive_bills_update",
		],
		"on_trash": [
			"ssplbilling.api.stock_utils.clear_draft_invoice_qtys_cache",
			"ssplbilling.api.panel_sync.publish_bill_panel_update",
		],
	},
	"Purchase Invoice": {
		"autoname": "ssplbilling.api.purchase_api.name_mirrored_purchase_invoice",
		"validate": "ssplbilling.api.SaleEntry_api.sync_gst_category",
		"after_insert": "ssplbilling.api.panel_sync.publish_bill_panel_update",
		"on_update": [
			"ssplbilling.api.stock_utils.clear_draft_purchase_qtys_cache",
			"ssplbilling.api.panel_sync.publish_bill_panel_update",
		],
		"on_submit": [
			"ssplbilling.api.stock_utils.clear_draft_purchase_qtys_cache",
			"ssplbilling.api.stock_utils.publish_stock_updates",
			"ssplbilling.api.ledger_utils.publish_ledger_balance_updates",
			"ssplbilling.api.panel_sync.publish_bill_panel_update",
			"ssplbilling.incentive_utils.publish_incentive_bills_update",
		],
		"on_cancel": [
			"ssplbilling.incentive_utils.cancel_linked_invoice_incentives",
			"ssplbilling.api.stock_utils.clear_draft_purchase_qtys_cache",
			"ssplbilling.api.stock_utils.publish_stock_updates",
			"ssplbilling.api.ledger_utils.publish_ledger_balance_updates",
			"ssplbilling.api.panel_sync.publish_bill_panel_update",
			"ssplbilling.incentive_utils.publish_incentive_bills_update",
		],
		"on_trash": [
			"ssplbilling.api.stock_utils.clear_draft_purchase_qtys_cache",
			"ssplbilling.api.panel_sync.publish_bill_panel_update",
		],
	},
	"Sales Order": {
		"validate": "ssplbilling.api.SaleEntry_api.sync_gst_category",
		"after_insert": "ssplbilling.api.panel_sync.publish_bill_panel_update",
		"on_update": "ssplbilling.api.panel_sync.publish_bill_panel_update",
		"on_submit": "ssplbilling.api.panel_sync.publish_bill_panel_update",
		"on_cancel": "ssplbilling.api.panel_sync.publish_bill_panel_update",
		"on_trash": "ssplbilling.api.panel_sync.publish_bill_panel_update",
	},
	"Purchase Order": {
		"validate": "ssplbilling.api.SaleEntry_api.sync_gst_category",
		"after_insert": "ssplbilling.api.panel_sync.publish_bill_panel_update",
		"on_update": "ssplbilling.api.panel_sync.publish_bill_panel_update",
		"on_submit": "ssplbilling.api.panel_sync.publish_bill_panel_update",
		"on_cancel": "ssplbilling.api.panel_sync.publish_bill_panel_update",
		"on_trash": "ssplbilling.api.panel_sync.publish_bill_panel_update",
	},
	"Quotation": {
		"validate": "ssplbilling.api.SaleEntry_api.sync_gst_category",
		"after_insert": "ssplbilling.api.panel_sync.publish_bill_panel_update",
		"on_update": "ssplbilling.api.panel_sync.publish_bill_panel_update",
		"on_submit": "ssplbilling.api.panel_sync.publish_bill_panel_update",
		"on_cancel": "ssplbilling.api.panel_sync.publish_bill_panel_update",
		"on_trash": "ssplbilling.api.panel_sync.publish_bill_panel_update",
	},
	"Item": {
		"after_insert": "ssplbilling.api.offer_sync.publish_item_offer_update",
		"on_update": "ssplbilling.api.offer_sync.publish_item_offer_update",
		"on_trash": "ssplbilling.api.offer_sync.publish_item_offer_update",
	},
	"Customer": {
		# customer_update is kept for tabs still running the pre-ledger_update build.
		"after_insert": ["ssplbilling.api.customersearch_api.publish_customer_update", "ssplbilling.api.ledger_sync.on_ledger_change"],
		"on_update": ["ssplbilling.api.customersearch_api.publish_customer_update", "ssplbilling.api.ledger_sync.on_ledger_change"],
		"on_trash": ["ssplbilling.api.customersearch_api.publish_customer_update", "ssplbilling.api.ledger_sync.on_ledger_change"],
		"after_rename": "ssplbilling.api.ledger_sync.on_ledger_rename",
	},
	"Supplier": {
		"after_insert": "ssplbilling.api.ledger_sync.on_ledger_change",
		"on_update": "ssplbilling.api.ledger_sync.on_ledger_change",
		"on_trash": "ssplbilling.api.ledger_sync.on_ledger_change",
		"after_rename": "ssplbilling.api.ledger_sync.on_ledger_rename",
	},
	"Salary Slip": {
		"before_validate": [
			"ssplbilling.api.hours_pay.set_hours_pay_on_slip",
			"ssplbilling.api.salary_slip_days.set_day_counts_on_slip",
		],
		"validate": "ssplbilling.api.salary_slip_days.set_days_on_slip",
	},
	"Employee": {
		"after_insert": "ssplbilling.api.ledger_sync.on_ledger_change",
		"on_update": "ssplbilling.api.ledger_sync.on_ledger_change",
		"on_trash": "ssplbilling.api.ledger_sync.on_ledger_change",
		"after_rename": "ssplbilling.api.ledger_sync.on_ledger_rename",
	},
	"Account": {
		"after_insert": "ssplbilling.api.ledger_sync.on_ledger_change",
		"on_update": "ssplbilling.api.ledger_sync.on_ledger_change",
		"on_trash": "ssplbilling.api.ledger_sync.on_ledger_change",
		"after_rename": "ssplbilling.api.ledger_sync.on_ledger_rename",
	},
	"Address": {
		"on_update": "ssplbilling.api.ledger_sync.on_linked_party_change",
		"on_trash": "ssplbilling.api.ledger_sync.on_linked_party_change",
	},
	"Contact": {
		"on_update": "ssplbilling.api.ledger_sync.on_linked_party_change",
		"on_trash": "ssplbilling.api.ledger_sync.on_linked_party_change",
	},
	"Party Link": {
		"after_insert": "ssplbilling.api.ledger_sync.on_party_link_change",
		"on_update": "ssplbilling.api.ledger_sync.on_party_link_change",
		"on_trash": "ssplbilling.api.ledger_sync.on_party_link_change",
	},
	"SSPL Billing Settings": {
		"on_update": "ssplbilling.api.ledger_sync.on_billing_settings_change",
	},
	"Item Attribute": {
		"on_update": "ssplbilling.api.item_api.publish_item_attribute_update",
		"on_trash": "ssplbilling.api.item_api.publish_item_attribute_update",
	},
	"Discount Rule": {
		"after_insert": "ssplbilling.api.discount_rule_api.publish_discount_rule_update",
		"on_update": "ssplbilling.api.discount_rule_api.publish_discount_rule_update",
		"on_trash": "ssplbilling.api.discount_rule_api.publish_discount_rule_update",
	},
	"Offer-Items": {
		"after_insert": "ssplbilling.api.offer_sync.publish_offer_items_update",
		"on_update": "ssplbilling.api.offer_sync.publish_offer_items_update",
		"on_trash": "ssplbilling.api.offer_sync.publish_offer_items_update",
	},
	"GL Entry": {
		# Payment Due Date of a customer / supplier / employee goes once the balance is paid
		"on_submit": "ssplbilling.api.party_due_date.on_gl_entry",
	},
	"Payment Entry": {
		"on_submit": [
			"ssplbilling.api.ledger_utils.publish_ledger_balance_updates",
			"ssplbilling.api.automatic_entries_api.queue_desk_payment_mirror",
		],
		"on_cancel": "ssplbilling.api.ledger_utils.publish_ledger_balance_updates",
	},
	"Journal Entry": {
		"on_submit": "ssplbilling.api.ledger_utils.publish_ledger_balance_updates",
		"on_cancel": "ssplbilling.api.ledger_utils.publish_ledger_balance_updates",
	},
	"Stock Entry": {
		"on_submit": "ssplbilling.incentive_utils.publish_incentive_bills_update",
		"on_cancel": [
			"ssplbilling.incentive_utils.cancel_linked_invoice_incentives",
			"ssplbilling.incentive_utils.publish_incentive_bills_update",
		],
	},
	"Invoice Incentive": {
		"after_insert": "ssplbilling.incentive_utils.publish_incentive_bills_update",
		"on_submit": [
			"ssplbilling.incentive_utils.calculate_incentive_points",
			"ssplbilling.incentive_utils.publish_incentive_bills_update",
		],
		"on_cancel": [
			"ssplbilling.incentive_utils.reverse_incentive_points",
			"ssplbilling.incentive_utils.publish_incentive_bills_update",
		],
		"on_trash": "ssplbilling.incentive_utils.publish_incentive_bills_update",
	},
	"Item Price": {
		"on_update": "ssplbilling.api.pricelist_api.on_item_price_update",
		"on_trash": "ssplbilling.api.pricelist_api.on_item_price_update",
	},
	"Price List": {
		"on_update": "ssplbilling.api.pricelist_api.on_price_list_update",
		"on_trash": "ssplbilling.api.pricelist_api.on_price_list_update",
		"after_rename": "ssplbilling.api.pricelist_api.on_price_list_rename",
	},
}


# Scheduled Tasks
# ---------------

# Kept by `bench clear-cache` / migrate: each entry is a gateway lookup that is slow to redo
persistent_cache_keys = ["ssplbilling:wa_lid_phones:*"]

scheduler_events = {
	"all": [
		"ssplbilling.api.mqtt_api.ensure_mqtt_connected"
	],
	"daily": [
		"ssplbilling.ssplbilling.doctype.version_purge_settings.version_purge_settings.daily_purge",
		# AI Chat Excel exports are kept a week
		"ssplbilling.api.ai_chat_export.delete_old_exports",
		# Pay Standing Instructions whose due date has arrived
		"ssplbilling.api.cheque_api.process_due_standing_instructions",
	],
	"cron": {
		# Pull the eSSL attendance devices and create Employee Checkin / Attendance.
		# Idempotent, so a missed or repeated tick costs nothing.
		"*/10 * * * *": [
			"ssplbilling.api.essl_attendance_api.run_auto_sync",
			# Paytm payment links are often paid long after the page is closed
			"ssplbilling.api.paytm_api.refresh_pending_links",
			# Daily auto reconcile, once per day after the time set in SSPL Billing Settings
			"ssplbilling.api.reconcile_api.run_scheduled_auto_reconcile",
		],
		# Restart WhatsApp sessions the OpenWA gateway left failed / disconnected
		"*/5 * * * *": [
			"ssplbilling.api.whatsapp_api.auto_reconnect_sessions",
			# SSPL WhatsApp Schedule sends (daily sales summary, ...)
			"ssplbilling.api.whatsapp_scheduler.run_due_schedules",
			# Balance reminder to customers on their Payment Due Date (Outstanding Balance report)
			"ssplbilling.api.due_reminder_api.run_due_reminders",
			# Look up the numbers behind @lid chats so a number search finds every chat
			"ssplbilling.api.whatsapp_api.warm_lid_phones",
		],
	}
}

# Testing
# -------

# before_tests = "ssplbilling.install.before_tests"

# Extend DocType Class
# ------------------------------
#
# Specify custom mixins to extend the standard doctype controller.
# extend_doctype_class = {
# 	"Task": "ssplbilling.custom.task.CustomTaskMixin"
# }

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "ssplbilling.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "ssplbilling.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["ssplbilling.utils.before_request"]
# after_request = ["ssplbilling.utils.after_request"]

# Job Events
# ----------
# before_job = ["ssplbilling.utils.before_job"]
# after_job = ["ssplbilling.utils.after_job"]

# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{doctype_1}",
# 		"filter_by": "{filter_by}",
# 		"redact_fields": ["{field_1}", "{field_2}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_2}",
# 		"filter_by": "{filter_by}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_3}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{doctype_4}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"ssplbilling.auth.validate"
# ]

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

# Translation
# ------------
# List of apps whose translatable strings should be excluded from this app's translations.
# ignore_translatable_strings_from = []

