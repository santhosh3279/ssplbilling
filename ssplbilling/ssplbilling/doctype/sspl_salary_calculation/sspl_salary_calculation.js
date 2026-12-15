// Copyright (c) 2026, SSPL and contributors
// For license information, please see license.txt

const SALARY_CALC = "ssplbilling.ssplbilling.doctype.sspl_salary_calculation.sspl_salary_calculation.";
const esc = (value) => frappe.utils.escape_html(String(value ?? ""));
const num = (value) => (value === null || value === undefined ? "" : format_number(value, null, 2));
const days = (value) => parseFloat((value || 0).toFixed(3));

frappe.ui.form.on("SSPL Salary Calculation", {
	async refresh(frm) {
		frm.add_custom_button(__("Calculate"), () => calculate_employee(frm));
		frm.add_custom_button(__("All Employees"), () => calculate_all(frm));
		frm.add_custom_button(__("Default Equations"), () => restore_defaults(frm));
		if (!frm.salary_legend) {
			const { message } = await frappe.call(SALARY_CALC + "get_variables");
			frm.salary_legend = message;
		}
		show_variables(frm);
	},
	employee: (frm) => frm.doc.employee && frm.doc.month && calculate_employee(frm),
	month: (frm) => frm.doc.employee && frm.doc.month && calculate_employee(frm),
});

function equations(frm) {
	return (frm.doc.equations || []).map(({ variable, label, type, formula }) => ({
		variable,
		label,
		type,
		formula,
	}));
}

function table(head, rows, max_height) {
	return `<div style="overflow:auto;${max_height ? `max-height:${max_height}px` : ""}"><table class="table table-bordered table-sm">
		<thead><tr>${head.map((h) => `<th>${h}</th>`).join("")}</tr></thead>
		<tbody>${rows.join("")}</tbody></table></div>`;
}

// `values`: the last calculated employee's, shown beside each variable.
function show_variables(frm, values) {
	const rows = frm.salary_legend.variables.map(
		(v) => `<tr class="salary-variable" data-name="${esc(v.name)}" style="cursor:pointer">
			<td><code>${esc(v.name)}</code></td><td>${esc(v.label)}</td>
			<td class="text-muted">${esc(v.description)}</td>
			<td class="text-right">${values ? days(values[v.name]) : ""}</td></tr>`
	);
	const wrapper = frm.get_field("variables_html").$wrapper;
	wrapper.html(
		table([__("Variable"), __("Name"), __("Description"), __("Value")], rows, 340) +
			`<p class="text-muted">${__("Use + - * / ( ), min(a, b), max(a, b), round(a), floor(a), ceil(a), sqrt(a) and if(x, a, b): a when x is above 0, else b.")}
			${__("Examples")}: <code>MONTHLY / 26</code>, <code>if(UNMARKED - 2, UNMARKED, 0)</code>, <code>max(OT - SHORT, 0) * DAYRATE</code></p>`
	);
	// mousedown, not click: the equation cell must keep its focus and caret.
	wrapper.find(".salary-variable").on("mousedown", function (event) {
		event.preventDefault();
		insert_variable($(this).attr("data-name"));
	});
}

function insert_variable(name) {
	const input = document.activeElement;
	// Grid inputs carry no field name themselves; the cell around them does.
	if (!input || input.tagName !== "INPUT" || !input.closest('[data-fieldname="formula"]')) {
		frappe.show_alert({ message: __("Click an Equation cell first"), indicator: "orange" });
		return;
	}
	input.setRangeText(name, input.selectionStart, input.selectionEnd, "end");
	$(input).trigger("input").trigger("change");
}

function restore_defaults(frm) {
	frappe.confirm(__("Replace the equations on screen with the default ones?"), () => {
		frm.clear_table("equations");
		frm.salary_legend.defaults.forEach((row) => frm.add_child("equations", row));
		frm.refresh_field("equations");
		frm.dirty();
	});
}

async function calculate_employee(frm) {
	if (!frm.doc.employee || !frm.doc.month) {
		frappe.msgprint(__("Choose an Employee and a Month first"));
		return;
	}
	const { message: r } = await frappe.call({
		method: SALARY_CALC + "calculate_employee",
		args: { equations: equations(frm), employee: frm.doc.employee, month: frm.doc.month },
		type: "POST",
		freeze: true,
	});
	if (!r) return;

	let html = r.notes.map((n) => `<p class="text-warning">${esc(n)}</p>`).join("");
	if (r.error) {
		html += `<p class="text-danger">${esc(r.error)}</p>`;
	} else {
		const rows = r.results.map(
			(x) => `<tr><td><code>${esc(x.name)}</code></td><td>${esc(x.label)}</td><td>${__(x.type)}</td>
				<td class="text-right">${x.type === "Info" ? days(x.value) : num(x.value)}</td></tr>`
		);
		const total = (label, value) =>
			`<tr><th colspan="3">${label}</th><th class="text-right">${num(value)}</th></tr>`;
		rows.push(total(__("Net Pay"), r.net));
		if (r.slip) {
			rows.push(total(`${__("Salary Slip")} ${esc(r.slip.name)}`, r.slip.net_pay));
			rows.push(total(__("Difference (slip − equations)"), r.slip.net_pay - r.net));
		}
		html += table([__("Name"), __("Label"), __("Type"), __("Value")], rows);
	}
	html += `<h5>${__("Day by day")}</h5>`;
	html += table(
		[__("Date"), __("Status"), __("Shift"), __("Shift Hrs"), __("Worked"), __("Paid Day"), __("Short Hrs"), __("OT Hrs")],
		r.days.map(
			(d) => `<tr><td>${esc(moment(d.date).format("DD-MM-YYYY ddd"))}</td>
				<td>${esc(d.status)}${d.holiday && d.worked_hours ? ` (${__("Holiday")})` : ""}</td><td>${esc(d.shift)}</td>
				${["shift_hours", "worked_hours", "paid_day", "short_hours", "overtime_hours"]
					.map((key) => `<td class="text-right">${key === "paid_day" ? days(d[key]) : days(d[key]) || ""}</td>`)
					.join("")}</tr>`
		)
	);
	frm.get_field("result_html").$wrapper.html(html);
	show_variables(frm, r.variables);
	frm.scroll_to_field("result_html");
}

async function calculate_all(frm) {
	if (!frm.doc.month) {
		frappe.msgprint(__("Choose a Month first"));
		return;
	}
	const { message: r } = await frappe.call({
		method: SALARY_CALC + "calculate_all",
		args: { equations: equations(frm), month: frm.doc.month },
		type: "POST",
		freeze: true,
		freeze_message: __("Calculating..."),
	});
	if (!r) return;
	const right = (value) => `<td class="text-right">${value}</td>`;
	const rows = r.rows.map((row) => {
		const name = `<td>${esc(row.employee_name)}<br><small class="text-muted">${esc(row.employee)}</small></td>`;
		if (row.error) {
			return `<tr>${name}<td colspan="${r.columns.length + 2}" class="text-danger">${esc(row.error)}</td></tr>`;
		}
		const cells = row.results.map((x) => right(x.type === "Info" ? days(x.value) : num(x.value)));
		return `<tr>${name}${cells.join("")}${right(`<b>${num(row.net)}</b>`)}${right(num(row.slip_net))}</tr>`;
	});
	const total = r.rows.reduce((sum, row) => sum + (row.net || 0), 0);
	rows.push(`<tr><th colspan="${r.columns.length + 1}">${__("Total")}</th>
		<th class="text-right">${num(total)}</th><th></th></tr>`);
	frm.get_field("result_html").$wrapper.html(
		table([__("Employee"), ...r.columns.map((c) => esc(c.label)), __("Net Pay"), __("Salary Slip")], rows)
	);
	frm.scroll_to_field("result_html");
}
