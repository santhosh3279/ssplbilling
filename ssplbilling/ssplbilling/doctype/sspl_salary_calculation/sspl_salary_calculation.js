// Copyright (c) 2026, SSPL and contributors
// For license information, please see license.txt

frappe.ui.form.on("SSPL Salary Calculation", {
	refresh(frm) {
		if (frm.is_new()) return;
		frm.add_custom_button(__("Recalculate"), () => {
			// Saving recalculates; an unchanged form would otherwise refuse to save.
			frm.dirty();
			frm.save();
		});
	},
});
