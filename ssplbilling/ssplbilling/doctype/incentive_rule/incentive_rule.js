// Copyright (c) 2026, SSPL and contributors
// For license information, please see license.txt

function split_series(value) {
	return (value || "")
		.replace(/\n/g, ",")
		.split(",")
		.map((s) => s.trim())
		.filter(Boolean);
}

frappe.ui.form.on("Incentive Bucket", {
	// Pick several series for one bucket — they share its min / max / weightage
	select_series(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		const current = split_series(row.series);
		frappe.call("ssplbilling.api.incentive_api.get_incentive_series").then((r) => {
			const all = r.message || [];
			const options = [...new Set([...all, ...current])].map((s) => ({
				label: s,
				value: s,
				checked: current.includes(s),
			}));
			const dialog = new frappe.ui.Dialog({
				title: __("Select Series"),
				fields: [{ fieldname: "series", fieldtype: "MultiCheck", columns: 3, options }],
				primary_action_label: __("Set"),
				primary_action(values) {
					frappe.model.set_value(cdt, cdn, "series", (values.series || []).join(", "));
					dialog.hide();
				},
			});
			dialog.show();
		});
	},
});
