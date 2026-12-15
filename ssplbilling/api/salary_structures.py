"""The two ways employees are paid, as hrms Salary Structures. An employee's group is the
structure on their Salary Structure Assignment.

Monthly (30 days): `base` is the month's salary, Sundays included. Day rate = base / 30
in a month of any length.
    Monthly Salary - Absent Deduction - Short Hours Deduction + Overtime Pay + Sunday Pay

Daily Wage: `base` is one day's salary; Sundays and absent days are simply not paid.
    Daily Wages - Short Hours Deduction + Overtime Pay + Sunday Pay

A Sunday (any Holiday List day) worked earns one whole day's salary, so these use the
overtime of weekdays only. The counts come from ssplbilling.api.salary_slip_days, and
hours are already day equivalents (hours / that day's shift hours). None of the
components depends on hrms' payment days.
"""

import frappe

from ssplbilling.api.hours_pay import (
	OVERTIME_COMPONENT,
	SHORT_HOURS_COMPONENT,
	_ensure_component,
	ensure_hours_pay_components,
)

MONTH_DAYS = 30

MONTHLY_COMPONENT = "Monthly Salary"
DAILY_COMPONENT = "Daily Wages"
SUNDAY_COMPONENT = "Sunday Pay"
ABSENT_COMPONENT = "Absent Deduction"

MONTHLY_RATE = f"base / {MONTH_DAYS}"
DAILY_RATE = "base"


def _formulas(rate):
	overtime = f"{rate} * custom_weekday_overtime_days * custom_overtime_multiplier"
	return {
		MONTHLY_COMPONENT: f"{rate} * custom_salary_days",
		DAILY_COMPONENT: f"{rate} * custom_weekdays_worked",
		OVERTIME_COMPONENT: overtime,
		SUNDAY_COMPONENT: f"{rate} * custom_holidays_worked",
		ABSENT_COMPONENT: f"{rate} * custom_unpaid_days",
		SHORT_HOURS_COMPONENT: f"{rate} * custom_short_hours_days",
	}


# name -> (day rate, earnings, deductions)
STRUCTURES = {
	"Monthly (30 days)": (
		MONTHLY_RATE,
		(MONTHLY_COMPONENT, OVERTIME_COMPONENT, SUNDAY_COMPONENT),
		(ABSENT_COMPONENT, SHORT_HOURS_COMPONENT),
	),
	"Daily Wage": (
		DAILY_RATE,
		(DAILY_COMPONENT, OVERTIME_COMPONENT, SUNDAY_COMPONENT),
		(SHORT_HOURS_COMPONENT,),
	),
}


def ensure_salary_components():
	"""after_migrate: the components of the two structures, created once."""
	monthly, daily = _formulas(MONTHLY_RATE), _formulas(DAILY_RATE)
	for name, abbr, kind, description, formula in (
		(MONTHLY_COMPONENT, "MSAL", "Earning", "Month's salary, Sundays included.", monthly[MONTHLY_COMPONENT]),
		(DAILY_COMPONENT, "DWG", "Earning", "Day salary for each weekday worked.", daily[DAILY_COMPONENT]),
		(SUNDAY_COMPONENT, "SUNP", "Earning", "One day's salary for each Sunday or holiday worked.", monthly[SUNDAY_COMPONENT]),
		(ABSENT_COMPONENT, "ABSD", "Deduction", "One day's salary for each unpaid day.", monthly[ABSENT_COMPONENT]),
	):
		_ensure_component(name, abbr, kind, description, formula)


def create_structures():
	"""Create and submit both structures for each company with active employees. The
	company's abbreviation joins the name only when there are several such companies."""
	ensure_hours_pay_components()
	ensure_salary_components()
	companies = frappe.get_all("Employee", filters={"status": "Active"}, pluck="company", distinct=True)
	companies = [c for c in companies if c]
	for company in companies:
		abbr, currency = frappe.get_cached_value("Company", company, ["abbr", "default_currency"])
		for title, (rate, earnings, deductions) in STRUCTURES.items():
			name = title if len(companies) == 1 else f"{title} - {abbr}"
			if frappe.db.exists("Salary Structure", name):
				continue
			formulas = _formulas(rate)
			doc = frappe.new_doc("Salary Structure")
			doc.update(
				{"company": company, "currency": currency, "payroll_frequency": "Monthly", "is_active": "Yes"}
			)
			for table, components in (("earnings", earnings), ("deductions", deductions)):
				for component in components:
					doc.append(
						table,
						{
							"salary_component": component,
							"abbr": frappe.db.get_value(
								"Salary Component", component, "salary_component_abbr"
							),
							"amount_based_on_formula": 1,
							"formula": formulas[component],
						},
					)
			doc.insert(ignore_permissions=True, set_name=name)
			doc.submit()
