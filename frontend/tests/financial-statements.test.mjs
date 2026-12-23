import assert from 'node:assert/strict'
import { createRequire } from 'node:module'
import ExcelJS from 'exceljs'
import { buildProfitAndLoss, buildBalanceSheet } from '../src/utils/financialStatements.js'

const { load } = createRequire(import.meta.url)('./cashflow-context.cjs')
const entry = (line, account, current, previous = 0) => ({ line, account, current, previous })
const find = (rows, key) => rows.find(row => row.key === key)

const profitEntries = [
  entry('sales', 'Sales', 1000, 500), entry('other_income', 'Interest', 50),
  entry('cost_of_goods', 'COGS', 700, 600), entry('employees', 'Salary', 100), entry('other_expenses', 'Unused', 0),
]
const profit = buildProfitAndLoss(profitEntries)
assert.deepEqual([find(profit.rows, 'profit').current, find(profit.rows, 'profit').previous], [250, -100])
assert.equal(find(profit.rows, 'other_expenses'), undefined)
assert.equal(find(profit.rows, 'before_tax'), undefined)
const taxed = buildProfitAndLoss([...profitEntries, entry('income_tax', 'Income Tax', 50)])
assert.equal(find(taxed.rows, 'before_tax').current, 250)
assert.equal(find(taxed.rows, 'profit').current, 200)

const balanceEntries = [
  entry('capital', 'Capital', 300, 300), entry('surplus', '', 250), entry('payables', 'Creditors', 100),
  entry('inventories', 'Stock', 600, 300), entry('cash', 'Cash', 50),
]
const sheet = buildBalanceSheet(balanceEntries)
assert.equal(sheet.balanced, true)
assert.equal(find(sheet.rows, 'assets_total').current, 650)
assert.equal(find(sheet.rows, 'sources_total').previous, 300)
assert.deepEqual(find(sheet.rows, 'surplus').accounts, [])
assert.equal(find(sheet.rows, 'surplus').current, 250)
assert.equal(buildBalanceSheet([...balanceEntries, entry('cash', 'Bank', 5)]).balanced, false)

// The page: tab titles, ledger drilldown and export of the open tab only
// ExcelJS checks instanceof Array; normalize arrays crossing the VM boundary.
class Workbook extends ExcelJS.Workbook {
  addWorksheet(...args) {
    const worksheet = super.addWorksheet(...args)
    const addRow = worksheet.addRow.bind(worksheet)
    worksheet.addRow = values => addRow(Array.from(values))
    return worksheet
  }
}
let blob
const link = { click: () => {} }
const events = []
const { run } = load({
  ExcelJS: { Workbook }, buildProfitAndLoss, buildBalanceSheet, Blob,
  URL: { createObjectURL: value => { blob = value; return 'blob:test' } },
  document: { createElement: () => link },
  window: { dispatchEvent: event => events.push(event.detail) },
  CustomEvent: class { constructor(type, { detail }) { this.detail = detail } },
  getCashFlowStatement: async () => ({ lines: [], balances: [] }),
  getCashFlowVouchers: async () => assert.fail('Only the cash flow export needs vouchers'),
  getFinancialStatements: async () => ({ profit_and_loss: profitEntries, balance_sheet: balanceEntries }),
})
await run('fetchData()')
assert.equal(run('statement.value'), null)
run("selectTab('balance_sheet')")
assert.equal(run('periodTitle.value'), 'As at 22 December 2026')
assert.equal(run('columnHeadings.value[1]'), 'As at 31 Mar 2026')
run("openLedger('Stock')")
assert.deepEqual({ ...events[0] }, { party: 'Stock', party_type: 'Account', label: 'Stock', from: '2026-04-01', to: '2026-12-22' })

for (const [tab, name, file, label, value] of [
  ['balance_sheet', 'Balance Sheet', 'BalanceSheet_as_at_2026-12-22.xlsx', 'Total assets', 650],
  ['profit_and_loss', 'Profit and Loss Statement', 'ProfitandLossStatement_2026-04-01_to_2026-12-22.xlsx', 'Profit / (loss) for the period', 250],
]) {
  run(`selectTab('${tab}')`)
  await run('exportToExcel()')
  assert.equal(run('exportError.value'), '')
  assert.equal(link.download, file)
  const workbook = new ExcelJS.Workbook()
  await workbook.xlsx.load(await blob.arrayBuffer())
  assert.deepEqual(workbook.worksheets.map(item => item.name), [name])
  let found
  workbook.worksheets[0].eachRow(row => { if (row.getCell(1).value === label) found = row })
  assert.equal(found.getCell(2).value, value)
}
console.log('Profit and loss, balance sheet, tabs and their exports passed')
