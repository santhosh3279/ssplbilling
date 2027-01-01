// Balance shown when a saved bill is opened: ledgerCache getCustomerLedgerBalance / loadCustomerBalance.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const vm = require('node:vm')

const source = fs.readFileSync('src/services/ledgerCache.js', 'utf8')
  .replace(/^import .*\n/gm, '')
  .replace(/^export /gm, '')

function setup({ snapshot = null, respond }) {
  const requests = []
  const storage = new Map([['wb-company', 'A'], ['ae-alternative_company', 'B']])
  const context = vm.createContext({
    ref: value => ({ value }),
    toRaw: value => value,
    serverNow: () => new Date('2026-12-17T10:00:00Z'),
    serverToday: () => '2026-12-17',
    session: { checkWebsiteUser: async () => {}, isSystemUser: { value: true } },
    readLedgerSnapshot: async () => snapshot,
    writeLedgerSnapshot: async () => {},
    frappePost: async (method, args) => {
      requests.push(method.split('.').pop())
      return respond(method.split('.').pop(), args)
    },
    localStorage: { getItem: key => storage.get(key) ?? null, removeItem() {} },
    setTimeout, clearTimeout,
    console: { warn() {}, error() {} },
  })
  vm.runInContext(source, context)
  return { context, requests }
}

const snap = (ledgers, company = 'A') => ({
  context: JSON.stringify({ version: 2, company, alternative_company: 'B', cost_center: '' }),
  ledgers: JSON.stringify(ledgers),
  partyLinks: '{}',
  syncTs: '2026-12-17 09:59:00',
  syncedAt: new Date('2026-12-17T09:59:00Z').getTime(),
})
const cust = (name, balance) => ({ name, label: name, type: 'Customer', balance })

;(async () => {
  // Synced cache: no request, and a same-named supplier row is not picked.
  let t = setup({ snapshot: snap([{ ...cust('C', 9), type: 'Supplier' }, cust('C', 50), cust('New')]), respond: assert.fail })
  assert.equal(await t.context.getCustomerLedgerBalance('C'), 50)
  assert.equal(await t.context.getCustomerLedgerBalance('New'), 0, 'No postings in this company is zero')
  assert.equal(t.requests.length, 0)

  // Cache of another company is not used; only this customer is fetched, scoped to the company.
  t = setup({
    snapshot: snap([cust('C', 50)], 'Other'),
    respond: (_method, args) => {
      assert.equal(args.company, 'A')
      assert.equal(args.names, '["C"]')
      return { ledgers: [cust('C', 7)], removed: [] }
    },
  })
  assert.equal(await t.context.getCustomerLedgerBalance('C'), 7)
  assert.deepEqual(t.requests, ['get_ledgers_by_name'])

  // A disabled customer comes back in `removed`: unknown, not zero.
  t = setup({ snapshot: snap([cust('C', 50)]), respond: () => ({ ledgers: [], removed: ['X'] }) })
  assert.equal(await t.context.getCustomerLedgerBalance('X'), null)

  // Late answer for a customer the page has left is dropped; the old figure is cleared at once.
  let release
  t = setup({ respond: () => new Promise(resolve => { release = resolve }) })
  const id = { value: 'C' }
  const balance = { value: 123 }
  const loading = t.context.loadCustomerBalance(id, balance)
  assert.equal(balance.value, null)
  await new Promise(resolve => setImmediate(resolve))
  id.value = 'D'
  balance.value = 5
  release({ ledgers: [cust('C', 7)], removed: [] })
  await loading
  assert.equal(balance.value, 5)

  // A failed request leaves the balance hidden and does not throw.
  t = setup({ respond: () => { throw new Error('offline') } })
  balance.value = 1
  await t.context.loadCustomerBalance({ value: 'C' }, balance)
  assert.equal(balance.value, null)

  console.log('customer ledger balance: ok')
})().catch(error => { console.error(error); process.exit(1) })
