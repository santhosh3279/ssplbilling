<template>
  <div class="flex min-h-0 flex-col text-[15px] bg-[var(--color-bg)] text-[var(--color-text)]">
    <header class="z-40 flex shrink-0 flex-wrap items-center justify-between gap-3 border-b border-[var(--color-border)] bg-[var(--color-surface)] px-6 py-3">
      <div class="flex items-center gap-3">
        <button type="button" class="rounded-lg px-3 py-1.5 text-[15px] text-[var(--color-text-muted)] hover:bg-[var(--color-surface-raised)] hover:text-[var(--color-text)]" @click="router.push('/reports')">&larr; Back</button>
        <div>
          <div class="flex items-center gap-3">
            <h1 class="text-[17.5px] font-bold">{{ activeTab.label }}</h1>
            <span v-if="loadSeconds !== null" role="status" class="text-[13.75px] tabular-nums text-[var(--color-text-muted)]">
              {{ loading ? 'Loading' : error ? 'Load failed after' : 'Loaded in' }} {{ loadSeconds.toFixed(1) }}s
            </span>
          </div>
          <p class="text-[13.75px] text-[var(--color-text-muted)]">{{ companyName }}</p>
        </div>
      </div>

      <div class="flex flex-wrap items-center gap-3">
        <div class="flex overflow-hidden rounded-lg border border-[var(--color-border)]">
          <button
            v-for="preset in presets"
            :key="preset.label"
            type="button"
            class="px-3 py-2 text-[15px]"
            :class="isActivePreset(preset) ? 'bg-[var(--color-info)] font-semibold text-[var(--color-text-on-highlight)]' : 'hover:bg-[var(--color-surface-raised)]'"
            :aria-pressed="isActivePreset(preset)"
            @click="applyPreset(preset)"
          >
            {{ preset.label }}
          </button>
        </div>
        <DateRangeShift v-model:from="fromDate" v-model:to="toDate" class="flex items-center gap-2" @shift="fetchData">
          <input v-model="fromDate" type="date" aria-label="From date" class="rounded-lg border border-[var(--color-border)] bg-[var(--color-bg)] px-2 py-1.5 text-[15px]" @change="fetchData" />
          <span class="text-[15px] text-[var(--color-text-muted)]">to</span>
          <input v-model="toDate" type="date" aria-label="To date" class="rounded-lg border border-[var(--color-border)] bg-[var(--color-bg)] px-2 py-1.5 text-[15px]" @change="fetchData" />
        </DateRangeShift>
        <button type="button" class="rounded-lg border border-[var(--color-border)] px-4 py-2 text-[15px] font-semibold hover:bg-[var(--color-surface-raised)] disabled:opacity-50" :disabled="loading" @click="fetchData">Refresh</button>
        <button type="button" class="rounded-lg bg-[var(--color-info)] px-4 py-2 text-[15px] font-semibold text-[var(--color-text-on-highlight)] disabled:opacity-50" :disabled="loading || exporting || !!error || !loadedFilters" @click="exportToExcel">
          {{ exporting ? 'Exporting…' : 'Export Excel' }}
        </button>
      </div>
    </header>

    <div role="tablist" aria-label="Financial statements" class="flex shrink-0 justify-center gap-1 border-b border-[var(--color-border)] bg-[var(--color-surface)] px-6 py-2">
      <button
        v-for="option in TABS"
        :key="option.id"
        type="button"
        role="tab"
        class="rounded-lg px-4 py-2 text-[15px]"
        :class="tab === option.id ? 'bg-[var(--color-info)] font-semibold text-[var(--color-text-on-highlight)]' : 'hover:bg-[var(--color-surface-raised)]'"
        :aria-selected="tab === option.id"
        @click="selectTab(option.id)"
      >
        {{ option.label }}
      </button>
    </div>

    <!-- The app shell clips overflow, so the page scrolls here -->
    <main class="flex-1 overflow-auto p-6">
      <p v-if="exportError" role="alert" class="mx-auto mb-4 max-w-5xl text-[var(--color-danger)]">{{ exportError }}</p>
      <div v-if="loading" class="flex h-64 items-center justify-center text-[var(--color-text-muted)]">Preparing financial statements…</div>
      <div v-else-if="error" role="alert" class="mx-auto max-w-5xl rounded-xl bg-[var(--color-danger)]/10 p-6 text-[var(--color-danger)]">
        <p>{{ error }}</p>
        <button type="button" class="mt-3 font-semibold underline" @click="fetchData">Try Again</button>
      </div>
      <article v-else-if="loadedFilters" class="mx-auto max-w-5xl border border-[var(--color-border)] bg-[var(--color-surface)] px-10 py-8">
        <header class="mb-6 text-center">
          <h2 class="text-[20px] font-bold uppercase">{{ loadedFilters.company }}</h2>
          <p class="mt-1 text-[17.5px] font-bold">{{ activeTab.label }}</p>
          <p class="mt-1">{{ periodTitle }}</p>
        </header>

        <FinancialStatementTable v-if="statement" :key="tab" :rows="statement.rows" :headings="columnHeadings" :format-amount="formatAmount" :amount-class="flowClass" @open-account="openLedger" />
        <table v-else class="w-full">
          <thead>
            <tr class="border-y border-[var(--color-text)] align-bottom">
              <th class="py-2 text-left">Particulars</th>
              <th v-for="heading in columnHeadings" :key="heading" class="w-60 py-2 pl-4 text-right">{{ heading }}<br /><span class="font-normal">Amount in ₹</span></th>
            </tr>
          </thead>
          <tbody>
            <template v-for="section in sections" :key="section.key">
              <tr><td colspan="3" class="pb-1 pt-5 font-bold">{{ section.title }}</td></tr>
              <template v-for="line in section.lines" :key="line.key">
                <tr class="hover:bg-[var(--color-surface-raised)]">
                  <td><button type="button" class="w-full py-1.5 pl-5 text-left" :aria-expanded="isOpen(line.key)" @click="toggle(line.key)">{{ line.label }} <span class="text-[var(--color-text-muted)]">{{ isOpen(line.key) ? '▾' : '▸' }}</span></button></td>
                  <td class="amount" :class="flowClass(line.current)">{{ formatAmount(line.current) }}</td>
                  <td class="amount" :class="flowClass(line.previous)">{{ formatAmount(line.previous) }}</td>
                </tr>
                <template v-if="isOpen(line.key)">
                  <template v-for="row in line.accounts" :key="row.account">
                    <tr class="bg-[var(--color-bg)] text-[13.75px]">
                      <td><button type="button" class="w-full py-1 pl-10 text-left" :aria-expanded="isOpen(line.key, row.account)" @click="toggle(line.key, row.account)">{{ isOpen(line.key, row.account) ? '▾' : '▸' }} {{ row.account || 'Opening balance journals' }}</button></td>
                      <td class="amount" :class="flowClass(row.current)">{{ formatAmount(row.current) }}</td>
                      <td class="amount" :class="flowClass(row.previous)">{{ formatAmount(row.previous) }}</td>
                    </tr>
                    <template v-if="isOpen(line.key, row.account)">
                      <tr v-for="entry in detail(line.key, row.account).rows" :key="entry.name" class="bg-[var(--color-bg)] align-top text-[13.75px]">
                        <td class="py-1 pl-16">
                          <span class="tabular-nums">{{ formatDMY(entry.posting_date) }}</span>
                          <a :href="voucherUrl(entry)" target="_blank" rel="noopener noreferrer" class="mx-2 whitespace-nowrap text-[var(--color-info)] underline">{{ entry.voucher_no }}</a>
                          <span>{{ entry.party || (row.account ? entry.against : entry.account) }}</span>
                          <p v-if="entry.remarks" class="whitespace-pre-wrap text-[var(--color-text-muted)]">{{ entry.remarks }}</p>
                        </td>
                        <td class="amount" :class="flowClass(entry.amount)">{{ formatAmount(entry.amount) }}</td>
                        <td></td>
                      </tr>
                      <tr v-if="detailMessage(line.key, row.account)" class="bg-[var(--color-bg)] text-[13.75px]">
                        <td colspan="3" class="py-1 pl-16">
                          <span :class="detail(line.key, row.account).error ? 'text-[var(--color-danger)]' : 'text-[var(--color-text-muted)]'">{{ detailMessage(line.key, row.account) }}</span>
                          <button v-if="canLoadMore(line.key, row.account)" type="button" class="ml-2 text-[var(--color-info)] underline" @click="loadDetail(line.key, row.account)">{{ detail(line.key, row.account).error ? 'Try Again' : 'Load more' }}</button>
                        </td>
                      </tr>
                    </template>
                  </template>
                </template>
              </template>
              <tr class="font-bold">
                <td class="py-2">{{ section.totalLabel }}</td>
                <td class="amount" :class="flowClass(section.current)"><span class="subtotal">{{ formatAmount(section.current) }}</span></td>
                <td class="amount" :class="flowClass(section.previous)"><span class="subtotal">{{ formatAmount(section.previous) }}</span></td>
              </tr>
            </template>

            <tr class="font-bold">
              <td class="pb-1.5 pt-6">{{ netLabel }}</td>
              <td class="amount !pt-6" :class="flowClass(cash.current.net)">{{ formatAmount(cash.current.net) }}</td>
              <td class="amount !pt-6" :class="flowClass(cash.previous.net)">{{ formatAmount(cash.previous.net) }}</td>
            </tr>
            <tr>
              <td class="py-1.5">Cash and cash equivalents at the beginning of the period</td>
              <td class="amount">{{ formatAmount(cash.current.opening) }}</td>
              <td class="amount">{{ formatAmount(cash.previous.opening) }}</td>
            </tr>
            <tr class="font-bold">
              <td class="py-1.5">Cash and cash equivalents at the end of the period</td>
              <td class="amount"><span class="grand-total">{{ formatAmount(cash.current.closing) }}</span></td>
              <td class="amount"><span class="grand-total">{{ formatAmount(cash.previous.closing) }}</span></td>
            </tr>

            <tr><td colspan="3" class="pb-1 pt-8 font-bold">Components of cash and cash equivalents</td></tr>
            <template v-for="group in components" :key="group.label">
              <tr><td colspan="3" class="py-1 pl-5">{{ group.label }}</td></tr>
              <tr v-for="row in group.rows" :key="row.account" class="text-[13.75px]">
                <td class="py-1 pl-10">{{ row.account }}</td>
                <td class="amount">{{ formatAmount(row.closing) }}</td>
                <td class="amount">{{ formatAmount(row.previous_closing) }}</td>
              </tr>
            </template>
            <tr class="font-bold">
              <td class="py-2">Total</td>
              <td class="amount"><span class="grand-total">{{ formatAmount(cash.current.closing) }}</span></td>
              <td class="amount"><span class="grand-total">{{ formatAmount(cash.previous.closing) }}</span></td>
            </tr>
          </tbody>
        </table>

        <p v-if="!(statement || { balanced }).balanced" role="alert" class="mt-6 bg-[var(--color-danger)]/10 p-3 text-[var(--color-danger)]">{{ activeTab.mismatch }}</p>
        <p class="mt-6 text-[13.75px] text-[var(--color-text-muted)]">{{ activeTab.note }}</p>
      </article>
    </main>
  </div>
</template>

<script setup>
import DateRangeShift from '../components/DateRangeShift.vue'
import { serverToday, serverCalendarDate, toLocalISO, addDaysISO } from '../services/serverTime'
import { formatDMY } from '../utils/date'
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { getCashFlowStatement, getCashFlowVouchers, getFinancialStatements } from '../api.js'
import { buildProfitAndLoss, buildBalanceSheet } from '../utils/financialStatements.js'
import FinancialStatementTable from '../components/FinancialStatementTable.vue'
import ExcelJS from 'exceljs'

const TABS = [
  {
    id: 'cash_flow',
    label: 'Cash Flow Statement',
    mismatch: 'The lines above do not add up to the change in cash. Some vouchers may have unequal debits and credits.',
    note: 'Prepared by the direct method. Figures in brackets are cash paid out. Pending cheques are excluded until cleared.',
  },
  {
    id: 'profit_and_loss',
    label: 'Profit and Loss Statement',
    note: 'Year-end closing vouchers are excluded. Figures in brackets are losses or reversals. Select an account to open its ledger.',
  },
  {
    id: 'balance_sheet',
    label: 'Balance Sheet',
    mismatch: 'Assets do not equal equity and liabilities. Some vouchers may have unequal debits and credits.',
    note: 'Figures in brackets are balances opposite to the usual side. Cash and bank balances are as per the ledger, so they can differ from the cash flow statement, which leaves out pending cheques and some bank and coin accounts. Select an account to open its ledger.',
  },
]

// Cash flow layout. Line keys come from ssplbilling/api/cash_flow_statement.py.
const LAYOUT = [
  {
    key: 'operating',
    letter: 'A',
    title: 'A. Cash flows from operating activities',
    total: 'Net cash from / (used in) operating activities (A)',
    lines: {
      customers: 'Receipts from customers',
      suppliers: 'Payments to suppliers',
      employees: 'Payments to employees',
      expenses: 'Payments for other expenses',
      other_income: 'Other income',
      other_operating: 'Other operating receipts / (payments)',
      taxes: 'Taxes (paid) / refunded',
    },
  },
  {
    key: 'investing',
    letter: 'B',
    title: 'B. Cash flows from investing activities',
    total: 'Net cash from / (used in) investing activities (B)',
    lines: {
      fixed_assets_out: 'Purchase of fixed assets',
      fixed_assets_in: 'Proceeds from sale of fixed assets',
      investments_out: 'Investments made',
      investments_in: 'Proceeds from investments',
      loans_given: 'Loans, advances and deposits (given) / returned',
      interest_received: 'Interest received',
    },
  },
  {
    key: 'financing',
    letter: 'C',
    title: 'C. Cash flows from financing activities',
    total: 'Net cash from / (used in) financing activities (C)',
    lines: {
      capital: 'Capital introduced / (withdrawn)',
      borrowings_in: 'Proceeds from borrowings',
      borrowings_out: 'Repayment of borrowings',
      interest_paid: 'Interest paid',
    },
  },
  {
    key: 'other',
    letter: 'D',
    title: 'D. Other movements in cash',
    total: 'Net other movements (D)',
    optional: true,
    lines: {
      opening: 'Opening balances brought into the books',
      other_bank: 'Transfers from / (to) bank and coin accounts not counted as cash',
    },
  },
]

const router = useRouter()
const loading = ref(false)
const error = ref('')
const exporting = ref(false)
const exportError = ref('')
const loadSeconds = ref(null)
let loadTimer = null
function stopLoadTimer() {
  clearInterval(loadTimer)
  loadTimer = null
}
const companyName = ref(localStorage.getItem('wb-company') || '')
const [yearStart, yearEnd] = financialYear()
const fromDate = ref(yearStart)
const toDate = ref(yearEnd)
const loadedFilters = ref(null)
const lineRows = ref([])
const balances = ref([])
const financials = ref({ profit_and_loss: [], balance_sheet: [] })
const tab = ref('cash_flow')
const activeTab = computed(() => TABS.find(option => option.id === tab.value))
let requestId = 0

// "|| 0" also turns -0 into 0
const round = value => Math.round(value * 100) / 100 || 0
const sum = (rows, field) => round(rows.reduce((total, row) => total + row[field], 0))
const withTotals = rows => ({ current: sum(rows, 'current'), previous: sum(rows, 'previous') })

const sections = computed(() =>
  LAYOUT.map(section => {
    const lines = Object.entries(section.lines)
      .map(([key, label]) => {
        const accounts = lineRows.value
          .filter(row => row.line === key && (row.current || row.previous))
          .sort((a, b) => Math.abs(b.current) - Math.abs(a.current))
        return { key, label, accounts, ...withTotals(accounts) }
      })
      .filter(line => line.accounts.length)
    return { ...section, totalLabel: section.total, lines, ...withTotals(lines) }
  }).filter(section => section.lines.length || !section.optional),
)
const netLabel = computed(() => `Net increase / (decrease) in cash and cash equivalents (${sections.value.map(section => section.letter).join(' + ')})`)
const cash = computed(() => {
  const net = withTotals(sections.value)
  return {
    current: { net: net.current, opening: sum(balances.value, 'opening'), closing: sum(balances.value, 'closing') },
    previous: { net: net.previous, opening: sum(balances.value, 'previous_opening'), closing: sum(balances.value, 'previous_closing') },
  }
})
// Allow for paise lost in rounding each account
const balanced = computed(() => Object.values(cash.value).every(period => Math.abs(period.opening + period.net - period.closing) < 1))
const components = computed(() =>
  [
    { label: 'Cash in hand', type: 'Cash' },
    { label: 'Balances with banks', type: 'Bank' },
  ]
    .map(group => ({ ...group, rows: balances.value.filter(row => row.account_type === group.type && (row.closing || row.previous_closing)) }))
    .filter(group => group.rows.length),
)

// Null on the cash flow tab, which has its own table
const statement = computed(() => {
  if (tab.value === 'profit_and_loss') return buildProfitAndLoss(financials.value.profit_and_loss)
  return tab.value === 'balance_sheet' ? buildBalanceSheet(financials.value.balance_sheet) : null
})
function selectTab(id) {
  tab.value = id
  exportError.value = ''
}
function openLedger(account) {
  const { from, to } = loadedFilters.value
  window.dispatchEvent(new CustomEvent('wb-open-general-ledger', { detail: { party: account, party_type: 'Account', label: account, from, to } }))
}

const longDate = iso => new Date(`${iso}T00:00:00`).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' })
const shortDate = iso => new Date(`${iso}T00:00:00`).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' })
const isFullYear = (from, to) => from.endsWith('-04-01') && to === `${Number(from.slice(0, 4)) + 1}-03-31`
const periodTitle = computed(() => {
  const { from, to } = loadedFilters.value
  if (tab.value === 'balance_sheet') return `As at ${longDate(to)}`
  if (isFullYear(from, to)) return `For the year ended ${longDate(to)}`
  return from === to ? `For ${longDate(to)}` : `For the period ${longDate(from)} to ${longDate(to)}`
})
const columnHeadings = computed(() => {
  const { from, to, previousFrom, previousTo } = loadedFilters.value
  return [[from, to], [previousFrom, previousTo]].map(([start, end]) => {
    if (tab.value === 'balance_sheet') return `As at ${shortDate(end)}`
    if (isFullYear(start, end)) return `Year ended ${shortDate(end)}`
    return start === end ? shortDate(end) : `${shortDate(start)} to ${shortDate(end)}`
  })
})

/** The period just before: as many whole months, or else as many days. */
function previousPeriod(from, to) {
  const start = new Date(`${from}T00:00:00`)
  const end = new Date(`${to}T00:00:00`)
  const nextDay = new Date(end.getFullYear(), end.getMonth(), end.getDate() + 1)
  const previousTo = addDaysISO(from, -1)
  if (start.getDate() === 1 && nextDay.getDate() === 1) {
    const months = (nextDay.getFullYear() - start.getFullYear()) * 12 + nextDay.getMonth() - start.getMonth()
    return [toLocalISO(new Date(start.getFullYear(), start.getMonth() - months, 1)), previousTo]
  }
  return [addDaysISO(from, -Math.round((nextDay - start) / 86400000)), previousTo]
}

// ── Drilldown: statement line → accounts → vouchers ──
const details = ref({})
const detailKey = (line, account) => JSON.stringify([line, account])
const detail = (line, account) => details.value[detailKey(line, account)] || { rows: [] }
const isOpen = (line, account) => !!detail(line, account).open

function toggle(line, account) {
  const key = detailKey(line, account)
  if (!details.value[key]) details.value[key] = { rows: [], open: false, loaded: false, loading: false, has_more: false, error: '' }
  const state = details.value[key]
  state.open = !state.open
  // The accounts of a line are already here; only vouchers are fetched
  if (account !== undefined && state.open && !state.loaded) loadDetail(line, account)
}

const canLoadMore = (line, account) => {
  const state = detail(line, account)
  return !state.loading && !!(state.error || state.has_more)
}
function detailMessage(line, account) {
  const state = detail(line, account)
  if (state.loading) return 'Loading…'
  if (state.error) return state.error
  if (state.has_more) return `First ${state.rows.length} entries shown.`
  return state.loaded && !state.rows.length ? 'No entries in the current period.' : ''
}

async function loadDetail(line, account) {
  const state = details.value[detailKey(line, account)]
  if (!loadedFilters.value || !state || state.loading) return
  state.loading = true
  state.error = ''
  const currentRequest = requestId
  const { company, from, to } = loadedFilters.value
  try {
    const result = await getCashFlowVouchers({ company, from_date: from, to_date: to, line, account, start: state.rows.length })
    if (currentRequest !== requestId) return
    state.rows.push(...result.entries)
    state.has_more = !!result.has_more
    state.loaded = true
  } catch (e) {
    if (currentRequest === requestId) state.error = e.message || 'Failed to load vouchers'
  } finally {
    state.loading = false
  }
}

function voucherUrl(entry) {
  return `/app/${encodeURIComponent(entry.voucher_type.toLowerCase().replaceAll(' ', '-'))}/${encodeURIComponent(entry.voucher_no)}`
}

async function fetchData() {
  const currentRequest = ++requestId
  stopLoadTimer()
  loadSeconds.value = null
  error.value = ''
  exportError.value = ''
  lineRows.value = []
  balances.value = []
  financials.value = { profit_and_loss: [], balance_sheet: [] }
  details.value = {}
  loadedFilters.value = null
  companyName.value = localStorage.getItem('wb-company') || ''
  if (!companyName.value || !fromDate.value || !toDate.value || fromDate.value > toDate.value) {
    loading.value = false
    error.value = !companyName.value ? 'Select a billing company before running the statements.' : 'Select a valid date range.'
    return
  }
  const [previousFrom, previousTo] = previousPeriod(fromDate.value, toDate.value)
  // A period still running is stated up to today
  const today = serverToday()
  const to = fromDate.value <= today && toDate.value > today ? today : toDate.value
  const filters = { company: companyName.value, from: fromDate.value, to, previousFrom, previousTo }
  loading.value = true
  const loadStarted = performance.now()
  loadSeconds.value = 0
  loadTimer = setInterval(() => {
    loadSeconds.value = (performance.now() - loadStarted) / 1000
  }, 100)
  try {
    const args = { company: filters.company, from_date: filters.from, to_date: filters.to, previous_from: previousFrom, previous_to: previousTo }
    const [result, statements] = await Promise.all([getCashFlowStatement(args), getFinancialStatements(args)])
    if (currentRequest !== requestId) return
    lineRows.value = result.lines
    balances.value = result.balances
    financials.value = statements
    loadedFilters.value = filters
  } catch (e) {
    if (currentRequest === requestId) error.value = e.message || 'Failed to load the financial statements'
  } finally {
    if (currentRequest === requestId) {
      stopLoadTimer()
      loadSeconds.value = (performance.now() - loadStarted) / 1000
      loading.value = false
    }
  }
}

const presets = [
  { label: 'Today', range: () => [serverToday(), serverToday()] },
  { label: 'Yesterday', range: () => [addDaysISO(serverToday(), -1), addDaysISO(serverToday(), -1)] },
  { label: 'This Month', range: () => monthRange(0) },
  { label: 'Last Month', range: () => monthRange(-1) },
  { label: 'FY', range: financialYear },
]
function monthRange(offset) {
  const now = serverCalendarDate()
  const year = now.getFullYear()
  const month = now.getMonth() + offset
  return [toLocalISO(new Date(year, month, 1)), toLocalISO(new Date(year, month + 1, 0))]
}
function financialYear() {
  const now = serverCalendarDate()
  const startYear = now.getMonth() < 3 ? now.getFullYear() - 1 : now.getFullYear()
  return [`${startYear}-04-01`, `${startYear + 1}-03-31`]
}
function isActivePreset(preset) {
  const [from, to] = preset.range()
  return fromDate.value === from && toDate.value === to
}
function applyPreset(preset) {
  ;[fromDate.value, toDate.value] = preset.range()
  fetchData()
}

/** Accounting style: outflows in brackets, nil as a dash. */
function formatAmount(value) {
  const amount = round(Number(value) || 0)
  if (!amount) return '–'
  const text = new Intl.NumberFormat('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(Math.abs(amount))
  return amount < 0 ? `(${text})` : text
}

/** Green for cash in, red for cash out. Balances are not movements, so they stay plain. */
function flowClass(value) {
  const amount = round(Number(value) || 0)
  if (!amount) return ''
  return amount > 0 ? 'text-[var(--color-success)]' : 'text-[var(--color-danger)]'
}

async function exportToExcel() {
  if (loading.value || exporting.value || error.value || !loadedFilters.value) return
  exporting.value = true
  exportError.value = ''
  try {
    const { company, from, to } = loadedFilters.value
    // Kept from the start: the tab can be changed during the export
    const { id: tabId, label: title } = activeTab.value
    const financial = statement.value
    const numberFormat = '#,##0.00;(#,##0.00);"–"'
    const workbook = new ExcelJS.Workbook()
    const sheet = workbook.addWorksheet(title)
    sheet.columns = [{ width: 78 }, { width: 30 }, { width: 30 }]
    for (const [index, text] of [company, title, periodTitle.value].entries()) {
      const row = sheet.addRow([text])
      sheet.mergeCells(index + 1, 1, index + 1, 3)
      row.getCell(1).alignment = { horizontal: 'center' }
      row.font = { bold: index < 2, size: index ? 12 : 14 }
    }
    sheet.addRow([])
    const addRow = (label, current, previous, { bold = false, indent = 0, border } = {}) => {
      const row = sheet.addRow([label, current, previous])
      row.getCell(1).alignment = { indent }
      row.font = { bold }
      for (const index of [2, 3]) {
        row.getCell(index).numFmt = numberFormat
        if (border) row.getCell(index).border = { top: { style: 'thin' }, ...(border === 'double' ? { bottom: { style: 'double' } } : {}) }
      }
      return row
    }
    const heading = sheet.addRow(['Particulars', ...columnHeadings.value.map(text => `${text} (₹)`)])
    heading.font = { bold: true }
    for (const index of [2, 3]) heading.getCell(index).alignment = { horizontal: 'right', wrapText: true }
    sheet.properties.outlineProperties = { summaryBelow: false }
    // Accounts are grouped under their line and start collapsed
    const addAccounts = accounts => {
      for (const row of accounts) {
        const accountRow = addRow(row.account || 'Opening balance journals', row.current, row.previous, { indent: 3 })
        accountRow.outlineLevel = 1
        accountRow.hidden = true
      }
    }
    if (financial) addFinancialRows(sheet, financial.rows, addRow, addAccounts)
    else await addCashFlowRows(workbook, sheet, { company, from, to, numberFormat, addRow, addAccounts })

    const buffer = await workbook.xlsx.writeBuffer()
    const url = URL.createObjectURL(new Blob([buffer], { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' }))
    const link = document.createElement('a')
    link.href = url
    link.download = `${title.replaceAll(' ', '')}_${tabId === 'balance_sheet' ? `as_at_${to}` : `${from}_to_${to}`}.xlsx`
    link.click()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  } catch (e) {
    exportError.value = e.message || 'Failed to export the statement'
  } finally {
    exporting.value = false
  }
}

function addFinancialRows(sheet, rows, addRow, addAccounts) {
  for (const row of rows) {
    if (row.type === 'part' || row.type === 'heading') {
      sheet.addRow([])
      sheet.addRow([row.type === 'part' ? row.label.toUpperCase() : row.label]).font = { bold: true }
    } else if (row.type === 'line') {
      addRow(row.label, row.current, row.previous, { indent: 1 })
      addAccounts(row.accounts)
    } else {
      addRow(row.label, row.current, row.previous, { bold: true, border: row.type === 'grand' ? 'double' : 'single' })
    }
  }
}

async function addCashFlowRows(workbook, sheet, { company, from, to, numberFormat, addRow, addAccounts }) {
  for (const section of sections.value) {
    sheet.addRow([])
    sheet.addRow([section.title]).font = { bold: true }
    for (const line of section.lines) {
      addRow(line.label, line.current, line.previous, { indent: 1 })
      addAccounts(line.accounts)
    }
    addRow(section.totalLabel, section.current, section.previous, { bold: true, border: 'single' })
  }
  const { current, previous } = cash.value
  sheet.addRow([])
  addRow(netLabel.value, current.net, previous.net, { bold: true })
  addRow('Cash and cash equivalents at the beginning of the period', current.opening, previous.opening)
  addRow('Cash and cash equivalents at the end of the period', current.closing, previous.closing, { bold: true, border: 'double' })
  sheet.addRow([])
  sheet.addRow(['Components of cash and cash equivalents']).font = { bold: true }
  for (const group of components.value) {
    sheet.addRow([group.label]).getCell(1).alignment = { indent: 1 }
    for (const row of group.rows) addRow(row.account, row.closing, row.previous_closing, { indent: 3 })
  }
  addRow('Total', current.closing, previous.closing, { bold: true, border: 'double' })

  // Every entry behind the current period, whatever was expanded on screen
  const vouchers = workbook.addWorksheet('Vouchers')
  vouchers.columns = [14, 45, 45, 18, 26, 35, 28, 60, 20].map(width => ({ width }))
  vouchers.addRow(['Date', 'Statement Line', 'Account', 'Voucher Type', 'Voucher No', 'Party', 'Cost Center', 'Remarks', 'Amount']).font = { bold: true }
  vouchers.views = [{ state: 'frozen', ySplit: 1 }]
  const labels = Object.assign({}, ...LAYOUT.map(section => section.lines))
  let start = 0
  let total = 0
  let hasMore = true
  while (hasMore) {
    const result = await getCashFlowVouchers({ company, from_date: from, to_date: to, start })
    if (!Array.isArray(result.entries) || (result.has_more && !result.entries.length)) {
      throw new Error('Incomplete voucher response. Please retry the export.')
    }
    for (const entry of result.entries) {
      const row = vouchers.addRow([formatDMY(entry.posting_date), labels[entry.line] || entry.line, entry.account, entry.voucher_type, entry.voucher_no, entry.party || '', entry.cost_center || '', entry.remarks || '', entry.amount])
      row.getCell(9).numFmt = numberFormat
      total += entry.amount
    }
    start += result.entries.length
    hasMore = result.has_more
  }
  const totalRow = vouchers.addRow(['Total', '', '', '', '', '', '', '', round(total)])
  totalRow.font = { bold: true }
  totalRow.getCell(9).numFmt = numberFormat
}

onMounted(fetchData)
onUnmounted(() => {
  ++requestId
  stopLoadTimer()
})
</script>

<style scoped>
.amount {
  padding: 0.375rem 0 0.375rem 1rem;
  text-align: right;
  vertical-align: top;
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
}
/* Ruled totals, as in printed accounts */
.subtotal,
.grand-total {
  display: inline-block;
  min-width: 10rem;
  padding: 0.125rem 0;
  border-top: 1px solid var(--color-text);
}
.grand-total {
  border-bottom: 3px double var(--color-text);
}
</style>
