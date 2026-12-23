// Layouts of the profit and loss statement and the balance sheet.
// Line keys come from ssplbilling/api/financial_statements.py.
const PROFIT_AND_LOSS = [
  {
    title: 'Income',
    total: 'Total income',
    lines: { sales: 'Revenue from operations', other_income: 'Other income' },
  },
  {
    title: 'Expenses',
    total: 'Total expenses',
    lines: {
      cost_of_goods: 'Cost of goods sold and other direct expenses',
      employees: 'Employee benefits expense',
      finance_costs: 'Finance costs',
      depreciation: 'Depreciation, amortisation and impairment',
      other_expenses: 'Other expenses',
    },
  },
]

const EQUITY_AND_LIABILITIES = [
  {
    title: 'Owners’ funds',
    total: 'Total owners’ funds',
    lines: {
      capital: 'Capital',
      reserves: 'Reserves and surplus',
      surplus: 'Profit / (loss) not yet transferred to capital',
      opening: 'Opening balances not yet allocated (temporary accounts)',
    },
  },
  {
    title: 'Loans',
    total: 'Total loans',
    lines: { secured_loans: 'Secured loans', unsecured_loans: 'Unsecured loans', other_loans: 'Other loans' },
  },
  {
    title: 'Current liabilities',
    total: 'Total current liabilities',
    lines: {
      payables: 'Trade payables',
      cheques_issued: 'Cheques issued, not yet cleared',
      taxes_payable: 'Duties and taxes',
      other_liabilities: 'Other current liabilities',
    },
  },
]

const ASSETS = [
  {
    title: 'Non-current assets',
    total: 'Total non-current assets',
    lines: { fixed_assets: 'Fixed assets', investments: 'Investments' },
  },
  {
    title: 'Current assets',
    total: 'Total current assets',
    lines: {
      inventories: 'Inventories',
      receivables: 'Trade receivables',
      cash: 'Cash and bank balances',
      cheques_in_hand: 'Cheques in hand',
      upi: 'UPI and card collections to be settled',
      loans_given: 'Loans, advances and deposits',
      tax_assets: 'Taxes recoverable',
      other_assets: 'Other current assets',
    },
  },
]

const PERIODS = ['current', 'previous']
// "|| 0" also turns -0 into 0
const round = value => Math.round(value * 100) / 100 || 0
const combine = (a, b, sign = 1) => Object.fromEntries(PERIODS.map(period => [period, round(a[period] + sign * b[period])]))
const add = items => items.reduce((total, item) => combine(total, item), { current: 0, previous: 0 })

function buildLine(key, label, entries) {
  const accounts = entries
    .filter(entry => entry.line === key && (entry.current || entry.previous))
    .sort((a, b) => Math.abs(b.current) - Math.abs(a.current))
  // An entry without an account is a computed figure: nothing to open
  return { type: 'line', key, label, accounts: accounts.filter(entry => entry.account), ...add(accounts) }
}

/** Rows of the sections that have figures, and the total of them all. */
function buildSections(layout, entries) {
  const rows = []
  const totals = layout.map(section => {
    const lines = Object.entries(section.lines)
      .map(([key, label]) => buildLine(key, label, entries))
      .filter(line => line.current || line.previous || line.accounts.length)
    const total = add(lines)
    if (lines.length) rows.push({ type: 'heading', key: section.title, label: section.title }, ...lines, { type: 'total', key: section.total, label: section.total, ...total })
    return total
  })
  return { rows, total: add(totals), totals }
}

/** Rows: 'heading' and 'part' (titles), 'line' (with accounts), 'total', 'grand'. */
export function buildProfitAndLoss(entries) {
  const { rows, totals: [income, expenses] } = buildSections(PROFIT_AND_LOSS, entries)
  const beforeTax = combine(income, expenses, -1)
  const tax = buildLine('income_tax', 'Income tax', entries)
  if (tax.accounts.length) rows.push({ type: 'total', key: 'before_tax', label: 'Profit / (loss) before tax', result: true, ...beforeTax }, tax)
  rows.push({ type: 'grand', key: 'profit', label: 'Profit / (loss) for the period', result: true, ...combine(beforeTax, tax, -1) })
  return { rows, balanced: true }
}

export function buildBalanceSheet(entries) {
  const sources = buildSections(EQUITY_AND_LIABILITIES, entries)
  const assets = buildSections(ASSETS, entries)
  return {
    rows: [
      { type: 'part', key: 'sources', label: 'Equity and liabilities' },
      ...sources.rows,
      { type: 'grand', key: 'sources_total', label: 'Total equity and liabilities', ...sources.total },
      { type: 'part', key: 'assets', label: 'Assets' },
      ...assets.rows,
      { type: 'grand', key: 'assets_total', label: 'Total assets', ...assets.total },
    ],
    // Allow for paise lost in rounding each account
    balanced: PERIODS.every(period => Math.abs(sources.total[period] - assets.total[period]) < 1),
  }
}
