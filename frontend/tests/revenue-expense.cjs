const assert = require('node:assert/strict')
const fs = require('node:fs')
const vm = require('node:vm')
const ExcelJS = require('exceljs')
const source = fs.readFileSync('src/pages/RevenueExpenseReport.vue', 'utf8')
  .split('<script setup>')[1].split('</script>')[0].replace(/^import .*$/gm, '')
let blob
const voucherCalls = []
const context = vm.createContext({
  // ExcelJS checks instanceof Array; normalize arrays crossing the VM boundary.
  ExcelJS: { Workbook: class extends ExcelJS.Workbook {
    addWorksheet(...args) {
      const sheet = super.addWorksheet(...args)
      const addRow = sheet.addRow.bind(sheet)
      sheet.addRow = values => addRow(Array.from(values))
      return sheet
    }
  } }, Blob, setTimeout: () => {}, setInterval: () => 1, clearInterval: () => {}, performance,
  URL: { createObjectURL: value => { blob = value; return 'blob:test' } },
  document: { createElement: () => ({ click: () => {} }) },
  formatDMY: value => value, serverToday: () => '2026-12-22', addDaysISO: value => value,
  serverCalendarDate: () => new Date(2026, 11, 22, 12),
  toLocalISO: d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`,
  ref: value => ({ value }), computed: getter => ({ get value() { return getter() } }),
  useRouter: () => ({}), onMounted: () => {}, onUnmounted: () => {},
  localStorage: { getItem: () => 'Company' },
  getRevenueExpenseReport: async () => ({ accounts: [
    { account: 'Rent', root_type: 'Expense', group: 'Indirect Expenses', amount: 100 },
    { account: 'COGS', root_type: 'Expense', group: 'Direct Expenses', amount: 600 },
    { account: 'Stock Adjustment', root_type: 'Expense', group: 'Direct Expenses', amount: -50 },
    { account: 'Sales', root_type: 'Income', group: 'Direct Income', amount: 1000 },
    { account: 'Unused', root_type: 'Income', group: 'Indirect Income', amount: 0 },
  ] }),
  getRevenueExpenseVouchers: async args => {
    voucherCalls.push(args)
    return { entries: [{ name: `gle-${args.start}` }], has_more: args.start === 0 }
  },
})
vm.runInContext(source, context)
const run = code => vm.runInContext(code, context)
;(async () => {
  assert.equal(run('fromDate.value + toDate.value'), '2026-12-012026-12-31')
  await run('fetchData()')
  assert.equal(run('error.value'), '')
  assert.equal(run('JSON.stringify(totals.value)'), '{"revenue":1000,"expense":650,"net":350}')
  assert.equal(run("sections.value.map(s => s.groups.map(g => g.name)).join('|')"), 'Direct Income|Direct Expenses,Indirect Expenses')
  assert.equal(run('formatPercent(totals.value.net)'), '35.0%')
  run("toggle('Sales')")
  await new Promise(resolve => setImmediate(resolve))
  await run("loadDetail('Sales')")
  assert.deepEqual(voucherCalls.map(call => call.start), [0, 1])
  assert.equal(run("detail('Sales').rows.length"), 2)
  assert.equal(run("detailMessage('Sales')"), '')
  await run('exportToExcel()')
  assert.equal(run('exportError.value'), '')
  const workbook = new ExcelJS.Workbook()
  await workbook.xlsx.load(await blob.arrayBuffer())
  const last = workbook.worksheets[0].lastRow
  assert.deepEqual([last.getCell(1).value, last.getCell(2).value, last.getCell(3).value], ['Net Profit', 350, 0.35])
  await run("fromDate.value = '2027-01-01'; fetchData()")
  assert.equal(run('error.value'), 'Select a valid date range.')
  console.log('Revenue and expense totals, grouping, paging and export passed')
})().catch(error => { console.error(error); process.exitCode = 1 })
