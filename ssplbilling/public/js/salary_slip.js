// Copyright (c) 2026, SSPL and contributors
// For license information, please see license.txt

frappe.ui.form.on("Salary Slip", {
	refresh(frm) {
		if (frm.is_new() || frm.doc.docstatus !== 0) return;
		frm.add_custom_button(__("Refresh Attendance"), () => {
			// Saving recalculates the slip; an unchanged form would otherwise refuse to save.
			frm.dirty();
			frm.save();
		});
	},
});
