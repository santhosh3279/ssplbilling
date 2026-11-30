// Copyright (c) 2026, SSPL and contributors
// For license information, please see license.txt

frappe.ui.form.on("Incentive Rule", {
	refresh(frm) {
		// Series picker lists every Sales Invoice, Purchase Invoice and Stock Entry naming series
		frappe.call("ssplbilling.api.incentive_api.get_incentive_series").then((r) => {
			frm.fields_dict.series_incentives.grid.update_docfield_property(
				"series",
				"options",
				r.message || []
			);
		});
	},
});
