<template>
  <div class="flex min-h-0 flex-col bg-[var(--color-bg)] text-[var(--color-text)]">
    <header class="z-40 flex shrink-0 flex-wrap items-center justify-between gap-3 border-b border-[var(--color-border)] bg-[var(--color-surface)] px-6 py-3">
      <div class="flex items-center gap-3">
        <button type="button" class="rounded-lg px-3 py-1.5 text-sm text-[var(--color-text-muted)] hover:bg-[var(--color-surface-raised)] hover:text-[var(--color-text)]" @click="router.push('/reports')">&larr; Back</button>
        <div>
          <div class="flex items-center gap-3">
            <h1 class="text-lg font-bold">Cash Flow</h1>
            <span v-if="loadSeconds !== null" role="status" class="text-xs tabular-nums text-[var(--color-text-muted)]">
              {{ loading ? 'Loading' : error ? 'Load failed after' : 'Loaded in' }} {{ loadSeconds.toFixed(1) }}s
            </span>
          </div>
          <p class="text-xs text-[var(--color-text-muted)]">{{ companyName }}</p>
        </div>
      </div>

      <div class="flex flex-wrap items-center gap-3">
        <div class="flex overflow-hidden rounded-lg border border-[var(--color-border)]">
          <button
            v-for="preset in presets"
            :key="preset.label"
            type="button"
            class="px-3 py-2 text-sm"
            :class="isActivePreset(preset) ? 'bg-[var(--color-info)] font-semibold text-[var(--color-text-on-highlight)]' : 'hover:bg-[var(--color-surface-raised)]'"
            :aria-pressed="isActivePreset(preset)"
            @click="applyPreset(preset)"
          >
            {{ preset.label }}
          </button>
        </div>
        <DateRangeShift v-model:from="fromDate" v-model:to="toDate" class="flex items-center gap-2" @shift="fetchData">
          <input v-model="fromDate" type="date" aria-label="From date" class="rounded-lg border border-[var(--color-border)] bg-[var(--color-bg)] px-2 py-1.5 text-sm" @change="fetchData" />
          <span class="text-sm text-[var(--color-text-muted)]">to</span>
          <input v-model="toDate" type="date" aria-label="To date" class="rounded-lg border border-[var(--color-border)] bg-[var(--color-bg)] px-2 py-1.5 text-sm" @change="fetchData" />
        </DateRangeShift>
        <button type="button" class="rounded-lg border border-[var(--color-border)] px-4 py-2 text-sm font-semibold hover:bg-[var(--color-surface-raised)] disabled:opacity-50" :disabled="loading" @click="fetchData">Refresh</button>
        <button type="button" class="rounded-lg bg-[var(--color-info)] px-4 py-2 text-sm font-semibold text-[var(--color-text-on-highlight)] disabled:opacity-50" :disabled="loading || exporting || !!error || !loadedFilters" @click="exportToExcel">
          {{ exporting ? 'Exporting…' : 'Export Excel' }}
        </button>
      </div>
    </header>

    <!-- The app shell clips overflow, so the page scrolls here -->
    <main class="flex-1 overflow-auto p-6">
      <div class="mx-auto w-full max-w-7xl">
      <p v-if="exportError" role="alert" class="mb-4 text-[var(--color-danger)]">{{ exportError }}</p>
      <div v-if="loading" class="flex h-64 items-center justify-center text-[var(--color-text-muted)]">Loading cash flow report…</div>
      <div v-else-if="error" role="alert" class="rounded-xl bg-[var(--color-danger)]/10 p-6 text-[var(--color-danger)]">
        <p>{{ error }}</p>
        <button type="button" class="mt-3 font-semibold underline" @click="fetchData">Try Again</button>
      </div>
      <template v-else-if="loadedFilters">
        <!-- Opening + in - out ± transfers = closing -->
        <dl class="flex flex-wrap rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)]">
          <div v-for="column in columns" :key="column.key" class="min-w-40 flex-1 px-5 py-4">
            <dt class="text-sm text-[var(--color-text-muted)]">{{ column.label }}</dt>
            <dd class="mt-1 text-xl font-bold tabular-nums" :class="amountClass(column.key, totals[column.key])">{{ formatCurrency(totals[column.key]) }}</dd>
          </div>
        </dl>
        <p class="mt-2 flex flex-wrap gap-x-6 px-1 text-sm text-[var(--color-text-muted)]">
          <span>Net cash flow <b class="tabular-nums" :class="amountClass('netflow', totals.netflow)">{{ formatCurrency(totals.netflow) }}</b></span>
          <span v-if="loadedFilters.to !== loadedFilters.currentDate">Balance today ({{ formatDMY(loadedFilters.currentDate) }}) <b class="tabular-nums" :class="amountClass('balance', totals.balance)">{{ formatCurrency(totals.balance) }}</b></span>
        </p>

        <div class="mt-5 overflow-x-auto rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)]">
          <table class="w-full text-sm">
            <thead class="bg-[var(--color-surface-raised)]">
              <tr>
                <th class="px-4 py-3 text-left">Account</th>
                <th v-for="column in columns" :key="column.key" class="whitespace-nowrap px-4 py-3 text-right">{{ column.label }}</th>
              </tr>
            </thead>
            <tbody>
              <template v-for="row in visibleAccounts" :key="row.account">
                <tr class="border-t border-[var(--color-border)] font-semibold hover:bg-[var(--color-surface-raised)]">
                  <td class="p-0">
                    <button type="button" class="w-full px-4 py-3 text-left" :aria-expanded="isOpen(row.account)" @click="toggle(row.account)">{{ isOpen(row.account) ? '▾' : '▸' }} {{ row.account }}</button>
                  </td>
                  <td v-for="column in columns" :key="column.key" class="whitespace-nowrap px-4 py-3 text-right tabular-nums" :class="amountClass(column.key, row[column.key])">{{ formatAmount(row[column.key]) }}</td>
                </tr>
                <template v-if="isOpen(row.account)">
                  <template v-for="group in detail(row.account).rows" :key="group.counterpart_account">
                    <tr class="bg-[var(--color-bg)]">
                      <td class="p-0">
                        <button type="button" class="w-full py-2 pl-10 pr-4 text-left" :aria-expanded="isOpen(row.account, group.counterpart_account)" @click="toggle(row.account, group.counterpart_account)">{{ isOpen(row.account, group.counterpart_account) ? '▾' : '▸' }} {{ group.counterpart_account }}</button>
                      </td>
                      <td v-for="column in columns" :key="column.key" class="whitespace-nowrap px-4 py-2 text-right tabular-nums">{{ column.detail ? formatAmount(group[column.key]) : '' }}</td>
                    </tr>
                    <template v-if="isOpen(row.account, group.counterpart_account)">
                      <tr v-for="entry in detail(row.account, group.counterpart_account).rows" :key="entry.name" class="bg-[var(--color-bg)] align-top">
                        <td class="py-1.5 pl-16 pr-4">
                          <span class="tabular-nums">{{ formatDMY(entry.posting_date) }}</span>
                          <a :href="voucherUrl(entry)" target="_blank" rel="noopener noreferrer" class="mx-2 whitespace-nowrap text-[var(--color-info)] underline">{{ entry.voucher_no }}</a>
                          <span>{{ entry.party || entry.against }}</span>
                          <p class="max-w-2xl whitespace-pre-wrap text-xs text-[var(--color-text-muted)]">{{ [entry.voucher_type, entry.payment_type, entry.cost_center, entry.remarks].filter(Boolean).join(' · ') }}</p>
                        </td>
                        <td v-for="column in columns" :key="column.key" class="whitespace-nowrap px-4 py-1.5 text-right tabular-nums">{{ column.detail ? formatAmount(entry[column.detail]) : '' }}</td>
                      </tr>
                      <tr v-if="detailMessage(row.account, group.counterpart_account)" class="bg-[var(--color-bg)]">
                        <td :colspan="columns.length + 1" class="py-2 pl-16 pr-4">
                          <span :class="detail(row.account, group.counterpart_account).error ? 'text-[var(--color-danger)]' : 'text-[var(--color-text-muted)]'">{{ detailMessage(row.account, group.counterpart_account) }}</span>
                          <button v-if="!detail(row.account, group.counterpart_account).loading" type="button" class="ml-2 text-[var(--color-info)] underline" @click="loadDetail(row.account, group.counterpart_account)">{{ detail(row.account, group.counterpart_account).error ? 'Try Again' : 'Load more' }}</button>
                        </td>
                      </tr>
                    </template>
                  </template>
                  <tr v-if="detailMessage(row.account)" class="bg-[var(--color-bg)]">
                    <td :colspan="columns.length + 1" class="py-2 pl-10 pr-4">
                      <span :class="detail(row.account).error ? 'text-[var(--color-danger)]' : 'text-[var(--color-text-muted)]'">{{ detailMessage(row.account) }}</span>
                      <button v-if="detail(row.account).error" type="button" class="ml-2 text-[var(--color-info)] underline" @click="loadDetail(row.account)">Try Again</button>
                    </td>
                  </tr>
                </template>
              </template>
              <tr v-if="!visibleAccounts.length"><td :colspan="columns.length + 1" class="px-4 py-6 text-center text-[var(--color-text-muted)]">No cash or bank movement or balance.</td></tr>
            </tbody>
            <tfoot v-if="visibleAccounts.length" class="border-t-2 border-[var(--color-border)] font-bold">
              <tr>
                <td class="px-4 py-3">Total</td>
                <td v-for="column in columns" :key="column.key" class="whitespace-nowrap px-4 py-3 text-right tabular-nums" :class="amountClass(column.key, totals[column.key])">{{ formatCurrency(totals[column.key]) }}</td>
              </tr>
            </tfoot>
          </table>
        </div>
        <p class="mt-3 px-1 text-xs text-[var(--color-text-muted)]">Pending cheques are excluded. Money received from Temporary Accounts counts as cash in. Expanded accounts list receipts and payments, not transfers. Transfers include every Internal Transfer payment entry, even to expense or loan accounts, so the total may not be zero.</p>
      </template>
      </div>
    </main>
  </div>
</template>

<script setup>
import DateRangeShift from '../components/DateRangeShift.vue'
import { serverToday, serverCalendarDate, toLocalISO, addDaysISO } from '../services/serverTime'
import { formatDMY } from '../utils/date'
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { getCashflowReport, getCashflowDetails } from '../api.js'
import ExcelJS from 'exceljs'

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

// Amount fields of an account row. cash_balance = closing on the To date, balance = today.
const AMOUNTS = ['opening', 'inflow', 'outflow', 'transfers', 'netflow', 'cash_balance', 'balance']
const emptyAmounts = () => Object.fromEntries(AMOUNTS.map(field => [field, 0]))
// "|| 0" also turns -0 into 0
const round = value => Math.round(value * 100) / 100 || 0
const particulars = ref([])
const totals = ref(emptyAmounts())
// Rows of the Excel "Cash Flow" sheet
const reportSummary = computed(() => [
  { key: 'inflow', label: 'Cash Inflow', value: totals.value.inflow, description: 'Received during the selected period, including settlements from Temporary Accounts' },
  { key: 'outflow', label: 'Cash Outflow', value: totals.value.outflow, description: 'Paid during the selected period, excluding internal transfers' },
  { key: 'netflow', label: 'Net Cash Flow', value: totals.value.netflow, description: 'Inflow minus outflow; includes Temporary Account settlements and excludes pending cheques' },
  { key: 'cash_balance', label: 'Cash in Hand', value: totals.value.cash_balance, description: `Closing cash and bank balance as of ${loadedFilters.value?.to || toDate.value}, including opening balances` },
  { key: 'balance', label: 'Cash and Bank Balance', value: totals.value.balance, description: `Current cash and bank balance as of ${loadedFilters.value?.currentDate || serverToday()}, including opening balances` },
])
const loadedFilters = ref(null)
const today = serverToday()
const fromDate = ref(today)
const toDate = ref(today)
let requestId = 0

const visibleAccounts = computed(() => particulars.value.filter(row => AMOUNTS.some(field => row[field])))
// `detail` is the GL field shown on voucher rows; columns without it stay blank when drilling down.
const columns = computed(() => [
  { key: 'opening', label: 'Opening' },
  { key: 'inflow', label: 'Cash In', detail: 'debit' },
  { key: 'outflow', label: 'Cash Out', detail: 'credit' },
  ...(particulars.value.some(row => row.transfers) ? [{ key: 'transfers', label: 'Transfers' }] : []),
  { key: 'cash_balance', label: 'Closing' },
])

// ── Drilldown: account → counterparty accounts → vouchers ──
const details = ref({})
const detailKey = (account, counterpart) => JSON.stringify([account, counterpart])
const detail = (account, counterpart) => details.value[detailKey(account, counterpart)] || { rows: [] }
const isOpen = (account, counterpart) => !!detail(account, counterpart).open

function toggle(account, counterpart) {
  const key = detailKey(account, counterpart)
  if (!details.value[key]) details.value[key] = { rows: [], open: false, loaded: false, loading: false, has_more: false, error: '' }
  const state = details.value[key]
  state.open = !state.open
  if (state.open && !state.loaded) loadDetail(account, counterpart)
}

function detailMessage(account, counterpart) {
  const state = detail(account, counterpart)
  if (state.loading) return 'Loading…'
  if (state.error) return state.error
  if (state.has_more) return `First ${state.rows.length} vouchers shown.`
  if (counterpart === undefined && state.loaded && !state.rows.length) return 'No receipts or payments in this period.'
  return ''
}

/** Load an account's counterparties, or the next page of one counterparty's vouchers. */
async function loadDetail(account, counterpart) {
  const state = details.value[detailKey(account, counterpart)]
  if (!loadedFilters.value || !state || state.loading) return
  state.loading = true
  state.error = ''
  const currentRequest = requestId
  const { company, from, to } = loadedFilters.value
  const query = counterpart === undefined ? { group_by_account: 1 } : { counterpart, start: state.rows.length }
  try {
    const result = await getCashflowDetails({ company, account, from_date: from, to_date: to, flow: 'balance', ...query })
    if (currentRequest !== requestId) return
    state.rows.push(...(counterpart === undefined ? result.groups : result.entries))
    state.has_more = !!result.has_more
    state.loaded = true
  } catch (e) {
    if (currentRequest === requestId) state.error = e.message || 'Failed to load transactions'
  } finally {
    state.loading = false
  }
}

function voucherUrl(entry) {
  return `/app/${encodeURIComponent(entry.voucher_type.toLowerCase().replaceAll(' ', '-'))}/${encodeURIComponent(entry.voucher_no)}`
}

function buildAccounts(period, closing, current) {
  const accounts = new Map()
  // Breakdowns have one row per account and cost center, so amounts accumulate.
  const add = (rows, apply) => {
    for (const entry of rows || []) {
      if (!accounts.has(entry.account)) accounts.set(entry.account, { account: entry.account, ...emptyAmounts() })
      apply(accounts.get(entry.account), Number(entry.inflow) || 0, Number(entry.outflow) || 0)
    }
  }
  add(period.breakdown, (row, inflow, outflow) => { row.inflow += inflow; row.outflow += outflow })
  add(period.internal_breakdown, (row, inflow, outflow) => { row.transfers += inflow - outflow })
  add(closing.breakdown, (row, inflow, outflow) => { row.cash_balance += inflow - outflow })
  add(current.breakdown, (row, inflow, outflow) => { row.balance += inflow - outflow })
  for (const row of accounts.values()) {
    row.netflow = row.inflow - row.outflow
    row.opening = row.cash_balance - row.netflow - row.transfers
    for (const field of AMOUNTS) row[field] = round(row[field])
  }
  return [...accounts.values()].sort((a, b) => a.account.localeCompare(b.account))
}

async function fetchData() {
  const currentRequest = ++requestId
  stopLoadTimer()
  loadSeconds.value = null
  error.value = ''
  particulars.value = []
  details.value = {}
  totals.value = emptyAmounts()
  loadedFilters.value = null
  companyName.value = localStorage.getItem('wb-company') || ''
  if (!companyName.value || !fromDate.value || !toDate.value || fromDate.value > toDate.value) {
    loading.value = false
    error.value = !companyName.value ? 'Select a billing company before running Cash Flow.' : 'Select a valid date range.'
    return
  }
  const filters = { company: companyName.value, from: fromDate.value, to: toDate.value, currentDate: serverToday() }
  loading.value = true
  const loadStarted = performance.now()
  loadSeconds.value = 0
  loadTimer = setInterval(() => {
    loadSeconds.value = (performance.now() - loadStarted) / 1000
  }, 100)
  try {
    const closingRequest = getCashflowReport('1000-01-01', filters.to, filters.company, true)
    const [period, closing, current] = await Promise.all([
      getCashflowReport(filters.from, filters.to, filters.company),
      closingRequest,
      filters.to === filters.currentDate
        ? closingRequest
        : getCashflowReport('1000-01-01', filters.currentDate, filters.company, true),
    ])
    if (currentRequest !== requestId) return
    const rows = buildAccounts(period, closing, current)
    particulars.value = rows
    totals.value = Object.fromEntries(AMOUNTS.map(field => [field, round(rows.reduce((sum, row) => sum + row[field], 0))]))
    loadedFilters.value = filters
  } catch (e) {
    if (currentRequest === requestId) error.value = e.message || 'Failed to fetch cash flow report'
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

function formatCurrency(value) {
  return new Intl.NumberFormat('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(Number(value) || 0)
}
const formatAmount = value => (Number(value) ? formatCurrency(value) : '–')
function amountClass(key, value) {
  if (!value) return ''
  if (key === 'outflow' || value < 0) return 'text-[var(--color-danger)]'
  return key === 'inflow' ? 'text-[var(--color-success)]' : ''
}

async function exportToExcel() {
  if (loading.value || exporting.value || error.value || !loadedFilters.value) return
  exporting.value = true
  exportError.value = ''
  try {
    const filters = { ...loadedFilters.value }
    const accounts = particulars.value.map(row => ({ ...row }))
    const workbook = new ExcelJS.Workbook()
    const sheet = workbook.addWorksheet('Cash Flow')
    sheet.columns = [{ width: 28 }, { width: 24 }, { width: 90 }]
    sheet.addRow([filters.company])
    sheet.addRow([`Cash Flow: ${filters.from} to ${filters.to}`])
    sheet.addRow(['Cash and bank accounts; pending cheques excluded; amounts in company currency'])
    sheet.addRow([])
    sheet.addRow(['Summary', 'Amount', 'Details']).font = { bold: true }
    for (const summary of reportSummary.value) {
      const row = sheet.addRow([summary.label, summary.value, summary.description])
      row.getCell(2).numFmt = '#,##0.00;[Red]-#,##0.00'
    }
    const details = workbook.addWorksheet('Particulars')
    details.columns = [{ width: 55 }, { width: 24 }, { width: 24 }, { width: 24 }, { width: 24 }, { width: 24 }]
    details.addRow([filters.company])
    details.addRow([`Cash Flow: ${filters.from} to ${filters.to}`])
    details.addRow([`Cash and Bank Balance as of ${filters.currentDate}; Cash in Hand as of ${filters.to}`])
    details.addRow(['Amounts in company currency; closing balances include opening balances and transfers'])
    details.addRow(['Incoming Temporary Account transfers are included; other internal transfers and pending cheques are excluded'])
    details.addRow([])
    details.addRow(['Particulars', 'Cash Inflow', 'Cash Outflow', 'Net Cash Flow', 'Cash in Hand', 'Cash and Bank Balance']).font = { bold: true }
    for (const item of [...particulars.value, { account: 'Total', ...totals.value }]) {
      const row = details.addRow([item.account, item.inflow, item.outflow, item.netflow, item.cash_balance || 0, item.balance])
      for (const index of [2, 3, 4, 5, 6]) row.getCell(index).numFmt = '#,##0.00;[Red]-#,##0.00'
    }
    details.lastRow.font = { bold: true }
    // Fetch all pages, independently of which accounts were expanded on screen.
    await Promise.all(['inflow', 'outflow'].map(async flow => {
      const vouchers = workbook.addWorksheet(flow === 'inflow' ? 'Inflow Vouchers' : 'Outflow Vouchers')
      vouchers.columns = [14, 24, 28, 45, 55, 30, 30, 60, 24, 20].map(width => ({ width }))
      vouchers.addRow([filters.company])
      vouchers.addRow([`${filters.from} to ${filters.to}; amounts in company currency; pending cheques and internal transfers excluded except incoming Temporary Account settlements`])
      vouchers.addRow(['Date', 'Voucher Type', 'Voucher No', 'Cash / Bank Account', 'Counterparty Account', 'Party', 'Cost Center', 'Remarks', flow === 'inflow' ? 'Inflow' : 'Outflow', 'Payment Type']).font = { bold: true }
      vouchers.views = [{ state: 'frozen', ySplit: 3 }]
      let total = 0
      for (const account of accounts) {
        let start = 0
        let hasMore = true
        while (hasMore) {
          const result = await getCashflowDetails({ company: filters.company, account: account.account, from_date: filters.from, to_date: filters.to, flow, start })
          if (!Array.isArray(result.entries) || (result.has_more && !result.entries.length)) {
            throw new Error('Incomplete voucher response. Please retry the export.')
          }
          for (const entry of result.entries) {
            const amount = Number(flow === 'inflow' ? entry.debit : entry.credit) || 0
            const row = vouchers.addRow([entry.posting_date, entry.voucher_type, entry.voucher_no, account.account, entry.counterpart_account || entry.against || '', entry.party || '', entry.cost_center || '', entry.remarks || '', amount, entry.payment_type || ''])
            row.getCell(9).numFmt = '#,##0.00;[Red]-#,##0.00'
            total += amount
          }
          start += result.entries.length
          hasMore = result.has_more
        }
      }
      const totalRow = vouchers.addRow(['Total', '', '', '', '', '', '', '', total])
      totalRow.font = { bold: true }
      totalRow.getCell(9).numFmt = '#,##0.00;[Red]-#,##0.00'
    }))
    const buffer = await workbook.xlsx.writeBuffer()
    const url = URL.createObjectURL(new Blob([buffer], { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' }))
    const link = document.createElement('a')
    link.href = url
    link.download = `CashFlow_${filters.from}_to_${filters.to}.xlsx`
    link.click()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  } catch (e) {
    exportError.value = e.message || 'Failed to export Cash Flow'
  } finally {
    exporting.value = false
  }
}

onMounted(fetchData)
onUnmounted(() => {
  ++requestId
  stopLoadTimer()
})
</script>
