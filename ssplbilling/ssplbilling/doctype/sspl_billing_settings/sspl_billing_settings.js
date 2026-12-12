// Copyright (c) 2026, SSPL and contributors
// For license information, please see license.txt

const HEADER_ACCOUNT_FIELDS = [
	"discount_account",
	"short_or_excess_account",
	"freight",
	"tax_paid_on_purchase",
	"packing_charge",
	"loading",
	"other_charges",
	"round_off",
];
const USER_ROW_FIELDS = ["cash", "upi", "card", "bank", "income_account", "warehouse", "cost_center"];

frappe.ui.form.on("SSPL Billing Settings", {
	setup(frm) {
		set_company_queries(frm);
	},
	async refresh(frm) {
		await load_primary_company(frm);
		load_series_options(frm);
		load_tax_template_options(frm);
	},
});

// Primary company = Global Defaults' default company. The Automatic Entries
// "Alternative Company" only receives mirror bills, so its accounts and tax
// templates stay out of these pickers.
async function load_primary_company(frm) {
	if (frm._primary_company !== undefined) return;
	frm._primary_company =
		(await frappe.db.get_single_value("Global Defaults", "default_company")) || "";
}

function company_filter(company) {
	return company ? { filters: { company } } : {};
}

function set_company_queries(frm) {
	// Header accounts and Visible Accounts: primary company.
	HEADER_ACCOUNT_FIELDS.forEach((field) => {
		frm.set_query(field, () => company_filter(frm._primary_company));
	});
	frm.set_query("account", "visible_accounts", () => company_filter(frm._primary_company));

	// Online Order: the section's own Company, else primary.
	["online_order_warehouse", "online_order_cost_center"].forEach((field) => {
		frm.set_query(field, (doc) =>
			company_filter(doc.online_order_company || frm._primary_company)
		);
	});

	// User Series rows: the row's Company, since some users bill in the
	// alternative company; a row without one falls back to primary.
	USER_ROW_FIELDS.forEach((field) => {
		frm.set_query(field, "user_series", (doc, cdt, cdn) => {
			const row = locals[cdt][cdn];
			return company_filter(row.company || frm._primary_company);
		});
	});
}

// Also refresh options when a row's detail form is opened (popup edit)
frappe.ui.form.on("SSPL Billing Series", {
	form_render(frm) {
		load_series_options(frm);
		load_tax_template_options(frm);
	},
});

function load_series_options(frm) {
	frappe.call({
		method: "ssplbilling.api.SaleEntry_api.get_naming_series",
		args: {
			doctypes: ["Sales Invoice", "Purchase Invoice", "Sales Order", "Purchase Order", "Quotation"]
		},
		callback(r) {
			const series = r.message;
			if (!series || !series.length) return;

			const options = "\n" + series.join("\n");

			// 1. Patch Frappe's global meta cache so every future grid row
			//    render picks up the options without another API call.
			const docfield = frappe.meta.get_docfield("SSPL Billing Series", "series");
			if (docfield) docfield.options = options;

			// 2. Update the live grid's field definition.
			frm.fields_dict["billing_series"].grid.update_docfield_property(
				"series",
				"options",
				options
			);

			// 3. Re-render existing rows so they show the populated dropdown.
			frm.fields_dict["billing_series"].grid.refresh();
		},
	});
}

function load_tax_template_options(frm) {
	// Billing series bill in the primary company: list only its templates.
	const filters = frm._primary_company ? { company: frm._primary_company } : {};
	Promise.all([
		frappe.db.get_list("Sales Taxes and Charges Template", { fields: ["name"], filters, limit: 0, order_by: "name asc" }),
		frappe.db.get_list("Purchase Taxes and Charges Template", { fields: ["name"], filters, limit: 0, order_by: "name asc" }),
	]).then(([salesTemplates, purchaseTemplates]) => {
		const names = [
			...salesTemplates.map((t) => t.name),
			...purchaseTemplates.map((t) => t.name),
		];
		const options = "\n" + names.join("\n");

		// 1. Patch Frappe's global meta cache.
		const docfield = frappe.meta.get_docfield("SSPL Billing Series", "tax_template");
		if (docfield) docfield.options = options;

		// 2. Update the live grid's field definition.
		frm.fields_dict["billing_series"].grid.update_docfield_property(
			"tax_template",
			"options",
			options
		);

		// 3. Re-render existing rows.
		frm.fields_dict["billing_series"].grid.refresh();
	});
}
