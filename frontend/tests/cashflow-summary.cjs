const assert = require('node:assert/strict')
const { load } = require('./cashflow-context.cjs')

const lines = [
  ['customers', 'Debtors', 1000, 800], ['suppliers', 'Creditors', -600, -500],
  ['investments_out', 'Chitty', -100, 0], ['borrowings_in', 'Loan', 300, 0], ['borrowings_out', 'Loan', -50, 0],
].map(([line, account, current, previous]) => ({ line, account, current, previous }))
const cashRow = { account: 'Cash', account_type: 'Cash', opening: 200, closing: 650, previous_opening: 0, previous_closing: 200 }
const bankRow = { account: 'Bank', account_type: 'Bank', opening: 100, closing: 200, previous_opening: 0, previous_closing: 100 }

;(async () => {
  const requests = []
  const voucherCalls = []
  let result = { lines, balances: [cashRow, bankRow] }
  const { run } = load({
    getCashFlowStatement: async args => { requests.push(args); return result },
    getCashFlowVouchers: async args => { voucherCalls.push(args); return { entries: [{ name: `gle-${args.start}` }], has_more: args.start === 0 } },
  })
  const json = code => JSON.parse(run(`JSON.stringify(${code})`))

  // Opens on the financial year, stated up to today, against the whole previous year
  await run('fetchData()')
  assert.equal(run('error.value'), '')
  assert.deepEqual({ ...requests[0] }, { company: 'Company', from_date: '2026-04-01', to_date: '2026-12-22', previous_from: '2025-04-01', previous_to: '2026-03-31' })
  assert.equal(run('periodTitle.value'), 'For the period 1 April 2026 to 22 December 2026')
  assert.equal(json('columnHeadings.value')[1], 'Year ended 31 Mar 2026')

  // A + B + C = change in cash; an empty D is left out
  assert.deepEqual(json('sections.value.map(s => [s.letter, s.current, s.previous])'), [['A', 400, 300], ['B', -100, 0], ['C', 250, 0]])
  assert.deepEqual(json('cash.value.current'), { net: 550, opening: 300, closing: 850 })
  assert.equal(run('balanced.value'), true)
  assert.match(run('netLabel.value'), /\(A \+ B \+ C\)$/)
  assert.deepEqual(json('components.value.map(g => g.label)'), ['Cash in hand', 'Balances with banks'])
  assert.equal(run('formatAmount(-123456.5)'), '(1,23,456.50)')
  assert.equal(run('formatAmount(0)'), '–')

  // Opening a line shows its accounts; opening an account fetches and pages its vouchers
  run("toggle('customers')")
  assert.equal(voucherCalls.length, 0)
  run("toggle('customers', 'Debtors')")
  await new Promise(resolve => setImmediate(resolve))
  await run("loadDetail('customers', 'Debtors')")
  assert.deepEqual(voucherCalls.map(call => [call.line, call.account, call.start]), [['customers', 'Debtors', 0], ['customers', 'Debtors', 1]])
  assert.equal(run("canLoadMore('customers', 'Debtors')"), false)

  // Previous period: same number of whole months, or of days
  assert.deepEqual(json("previousPeriod('2026-11-01', '2026-11-30')"), ['2026-10-01', '2026-10-31'])
  assert.deepEqual(json("previousPeriod('2026-04-01', '2027-03-31')"), ['2025-04-01', '2026-03-31'])
  assert.deepEqual(json("previousPeriod('2026-12-10', '2026-12-12')"), ['2026-12-07', '2026-12-09'])
  assert.deepEqual(json("previousPeriod('2026-12-22', '2026-12-22')"), ['2026-12-21', '2026-12-21'])

  // Other movements add section D, and a mismatch is flagged
  result = { lines: [...lines, { line: 'opening', account: '', current: 75, previous: 0 }], balances: [cashRow, bankRow] }
  await run('fetchData()')
  assert.match(run('netLabel.value'), /\(A \+ B \+ C \+ D\)$/)
  assert.equal(run('balanced.value'), false)

  await run("fromDate.value = '2027-05-01'; fetchData()")
  assert.equal(run('error.value'), 'Select a valid date range.')
  console.log('Cash flow statement sections, totals, periods and drilldown passed')
})().catch(error => { console.error(error); process.exitCode = 1 })
