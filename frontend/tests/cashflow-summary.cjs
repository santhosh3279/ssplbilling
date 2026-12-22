const assert = require('node:assert/strict')
const fs = require('node:fs')
const vm = require('node:vm')
const source = fs.readFileSync('src/pages/CashflowReport.vue', 'utf8')
  .split('<script setup>')[1].split('</script>')[0].replace(/^import .*$/gm, '')
const calls = []
const detailCalls = []
const fixedToday = '2026-09-30'
let clock = 0
const timers = new Set()
const context = vm.createContext({
  performance: { now: () => { clock += 250; return clock } },
  setInterval: callback => { timers.add(callback); return callback },
  clearInterval: timer => timers.delete(timer),
  Date: class extends Date { constructor(...args) { super(...(args.length ? args : [fixedToday + 'T12:00:00Z'])) } },
  getCashflowDetails: async args => { detailCalls.push(args); return args.group_by_account ? { groups: [{ counterpart_account: 'Debtors', inflow: 10, outflow: 5 }] } : { entries: [{ name: `gle-${args.start}` }], has_more: args.start === 0 } },
  formatDMY: value => value, serverToday: () => fixedToday, serverCalendarDate: () => new Date(fixedToday + 'T12:00:00'),
  ref: value => ({ value }), computed: getter => ({ get value() { return getter() } }),
  useRouter: () => ({}), onMounted: () => {}, onUnmounted: () => {},
  localStorage: { getItem: () => 'Company' },
  getCashflowReport: async (...args) => {
    calls.push(args)
    const rows = args[3] && args[1] === fixedToday
      ? [{ account: 'Bank', account_type: 'Bank', inflow: 900, outflow: 20 }]
      : args[3]
      ? [{ account: 'Till', account_type: 'Cash', inflow: 150, outflow: 40 },
         { account: 'Bank', account_type: 'Bank', inflow: 500, outflow: 20 }]
      : [{ account: 'Till', inflow: 10, outflow: 5 }]
    // Two cost centers per account; only the period call splits out transfers.
    const internal = args[3] ? [] : [
      { account: 'Till', inflow: 0, outflow: 30 }, { account: 'Till', inflow: 0, outflow: 10 },
      { account: 'Bank', inflow: 40, outflow: 0 }, { account: 'Idle', inflow: 0, outflow: 0 }]
    return { summary: rows, breakdown: rows, internal_summary: internal, internal_breakdown: internal }
  },
})
vm.runInContext(source, context)
;(async () => {
  await vm.runInContext("fromDate.value = '2026-09-01'; toDate.value = '2026-09-22'; fetchData()", context)
  assert.equal(vm.runInContext('loadSeconds.value', context), 0.25)
  assert.equal(timers.size, 0)
  assert.equal(vm.runInContext('totals.value.cash_balance', context), 590)
  assert.equal(vm.runInContext('totals.value.balance', context), 880)
  assert.equal(vm.runInContext('reportSummary.value.length', context), 5)
  assert.equal(vm.runInContext('reportSummary.value[4].label', context), 'Cash and Bank Balance')
  assert.match(vm.runInContext('reportSummary.value[3].description', context), /2026-09-22/)
  const balanceCalls = calls.filter(call => call[3])
  assert.deepEqual(balanceCalls[0], ['1000-01-01', '2026-09-22', 'Company', true])
  assert.deepEqual(balanceCalls[1], ['1000-01-01', fixedToday, 'Company', true])
  assert.match(vm.runInContext('reportSummary.value[4].description', context), /2026-09-30/)
  const row = name => vm.runInContext(`particulars.value.find(row => row.account === '${name}')`, context)
  // opening + in - out + transfers = closing
  assert.deepEqual([row('Till').opening, row('Till').transfers, row('Till').cash_balance], [145, -40, 110])
  assert.deepEqual([row('Bank').opening, row('Bank').transfers, row('Bank').cash_balance], [440, 40, 480])
  assert.equal(vm.runInContext('totals.value.opening', context), 585)
  assert.ok(Object.is(vm.runInContext('totals.value.transfers', context), 0))
  assert.equal(vm.runInContext('columns.value.length', context), 5)
  assert.equal(vm.runInContext('visibleAccounts.value.map(row => row.account).join()', context), 'Bank,Till')
  await vm.runInContext("fromDate.value = '2026-09-15'; fetchData()", context)
  assert.equal(vm.runInContext('totals.value.cash_balance', context), 590)
  const settle = () => new Promise(resolve => setImmediate(resolve))
  vm.runInContext("toggle('Till')", context); await settle()
  assert.equal(vm.runInContext("detail('Till').rows[0].counterpart_account", context), 'Debtors')
  assert.equal(detailCalls[0].from_date, '2026-09-15')
  assert.equal(detailCalls[0].to_date, '2026-09-22')
  assert.equal(detailCalls[0].flow, 'balance')
  vm.runInContext("toggle('Till', 'Debtors')", context); await settle()
  assert.match(vm.runInContext("detailMessage('Till', 'Debtors')", context), /First 1/)
  await vm.runInContext("loadDetail('Till', 'Debtors')", context)
  assert.equal(detailCalls[2].start, 1)
  assert.equal(vm.runInContext("detail('Till', 'Debtors').rows.length", context), 2)
  assert.equal(vm.runInContext("detailMessage('Till', 'Debtors')", context), '')
  // Collapsing and reopening uses the loaded rows
  vm.runInContext("toggle('Till'); toggle('Till')", context); await settle()
  assert.equal(detailCalls.length, 3)
  calls.length = 0
  await vm.runInContext("toDate.value = '2026-09-30'; fetchData()", context)
  assert.equal(calls.length, 2)
  assert.equal(vm.runInContext('totals.value.cash_balance', context), 880)
  console.log('Combined cash and bank total, To date, drilldown, and From-date independence passed')
})().catch(error => { console.error(error); process.exitCode = 1 })
