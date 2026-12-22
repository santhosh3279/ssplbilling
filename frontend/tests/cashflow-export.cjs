const assert = require('node:assert/strict')
const ExcelJS = require('exceljs')
const { load } = require('./cashflow-context.cjs')

let blob
let failExport = false
const { run } = load({
  // ExcelJS checks instanceof Array; normalize arrays crossing the VM boundary.
  ExcelJS: { Workbook: class extends ExcelJS.Workbook {
    addWorksheet(...args) {
      const sheet = super.addWorksheet(...args)
      const addRow = sheet.addRow.bind(sheet)
      sheet.addRow = values => addRow(Array.from(values))
      return sheet
    }
  } },
  Blob, URL: { createObjectURL: value => { blob = value; return 'blob:test' } },
  document: { createElement: () => ({ click: () => {} }) },
  getCashFlowStatement: async () => ({
    lines: [
      { line: 'customers', account: 'Debtors', current: 1000, previous: 0 },
      { line: 'suppliers', account: 'Creditors', current: -400, previous: 0 },
    ],
    balances: [{ account: 'Cash', account_type: 'Cash', opening: 50, closing: 650, previous_opening: 0, previous_closing: 50 }],
  }),
  getCashFlowVouchers: async ({ start, line }) => {
    assert.equal(line, undefined)
    if (failExport) return { entries: [], has_more: true }
    return start === 0
      ? { entries: [{ posting_date: '2026-12-01', line: 'customers', account: 'Debtors', voucher_type: 'Payment Entry', voucher_no: 'PE-1', amount: 1000 }], has_more: true }
      : { entries: [{ posting_date: '2026-12-02', line: 'suppliers', account: 'Creditors', voucher_type: 'Payment Entry', voucher_no: 'PE-2', amount: -400 }], has_more: false }
  },
})

;(async () => {
  await run('fetchData()')
  await run('exportToExcel()')
  assert.equal(run('exportError.value'), '')
  const workbook = new ExcelJS.Workbook()
  await workbook.xlsx.load(await blob.arrayBuffer())
  assert.deepEqual(workbook.worksheets.map(sheet => sheet.name), ['Cash Flow Statement', 'Vouchers'])
  const [statement, vouchers] = workbook.worksheets
  const find = label => {
    let found
    statement.eachRow(row => { if (row.getCell(1).value === label) found = row })
    return found
  }
  assert.equal(find('Payments to suppliers').getCell(2).value, -400)
  assert.equal(find('Debtors').hidden, true)
  assert.equal(find('Net cash from / (used in) operating activities (A)').getCell(2).value, 600)
  assert.equal(find('Cash and cash equivalents at the end of the period').getCell(2).value, 650)
  assert.equal(vouchers.rowCount, 4)
  assert.equal(vouchers.getRow(3).getCell(2).value, 'Payments to suppliers')
  assert.equal(vouchers.lastRow.getCell(9).value, 600)

  blob = null
  failExport = true
  await run('exportToExcel()')
  assert.match(run('exportError.value'), /Incomplete voucher response/)
  assert.equal(blob, null)
  console.log('Cash flow statement and voucher worksheets, paging and export failure passed')
})().catch(error => { console.error(error); process.exitCode = 1 })
