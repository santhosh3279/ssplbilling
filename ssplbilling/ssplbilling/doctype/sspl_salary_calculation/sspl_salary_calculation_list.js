// Copyright (c) 2026, SSPL and contributors
// For license information, please see license.txt

frappe.listview_settings["SSPL Salary Calculation"] = {
	onload(listview) {
		listview.page.add_inner_button(__("Calculate Month"), () => {
			frappe.prompt(
				[
					{
						fieldname: "month",
						fieldtype: "Date",
						label: __("Month (any date in it)"),
						reqd: 1,
						default: frappe.datetime.add_months(frappe.datetime.month_start(), -1),
					},
					{
						fieldname: "company",
						fieldtype: "Link",
						options: "Company",
						label: __("Company"),
						reqd: 1,
						default: frappe.defaults.get_user_default("Company"),
					},
				],
				(values) => {
					frappe.call({
						method: "ssplbilling.ssplbilling.doctype.sspl_salary_calculation.sspl_salary_calculation.calculate_month",
						args: values,
						freeze: true,
						freeze_message: __("Calculating..."),
						callback({ message }) {
							const failed = message.failed.map(
								(f) =>
									`<li>${frappe.utils.escape_html(f.employee_name || f.employee)}: ${frappe.utils.escape_html(
										frappe.utils.strip_html(f.error)
									)}</li>`
							);
							frappe.msgprint({
								title: __("Calculate Month"),
								indicator: failed.length ? "orange" : "green",
								message:
									__("{0} employee(s) calculated.", [message.done]) +
									(failed.length ? `<br>${__("Failed")}:<ul>${failed.join("")}</ul>` : ""),
							});
							listview.refresh();
						},
					});
				},
				__("Calculate salary for all employees"),
				__("Calculate")
			);
		});
	},
};
