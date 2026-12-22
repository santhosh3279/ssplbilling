<template>
  <!-- Text is 1.25x the standard sizes (11, 12, 14, 16px) -->
  <div class="flex min-h-0 flex-col text-[20px] bg-[var(--color-bg)] text-[var(--color-text)]">
    <header class="z-40 flex shrink-0 flex-wrap items-center justify-between gap-3 border-b border-[var(--color-border)] bg-[var(--color-surface)] px-6 py-3">
      <div class="flex items-center gap-3">
        <button type="button" class="rounded-lg px-3 py-1.5 text-[15px] text-[var(--color-text-muted)] hover:bg-[var(--color-surface-raised)] hover:text-[var(--color-text)]" @click="router.push('/reports')">&larr; Back</button>
        <div>
          <div class="flex items-center gap-3">
            <h1 class="text-[17.5px] font-bold">Revenue &amp; Expenses</h1>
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

    <!-- The app shell clips overflow, so the page scrolls here -->
    <main class="flex-1 overflow-auto p-6">
      <div class="mx-auto w-full max-w-6xl">
      <p v-if="exportError" role="alert" class="mb-4 text-[var(--color-danger)]">{{ exportError }}</p>
      <div v-if="loading" class="flex h-64 items-center justify-center text-[var(--color-text-muted)]">Loading revenue and expenses…</div>
      <div v-else-if="error" role="alert" class="rounded-xl bg-[var(--color-danger)]/10 p-6 text-[var(--color-danger)]">
        <p>{{ error }}</p>
        <button type="button" class="mt-3 font-semibold underline" @click="fetchData">Try Again</button>
      </div>
      <template v-else-if="loadedFilters">
        <!-- Revenue - expenses = net profit -->
        <dl class="flex flex-wrap rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)]">
          <div class="min-w-40 flex-1 px-5 py-4">
            <dt class="text-[15px] text-[var(--color-text-muted)]">Revenue</dt>
            <dd class="mt-1 text-[20px] font-bold tabular-nums text-[var(--color-success)]">{{ formatCurrency(totals.revenue) }}</dd>
          </div>
          <div class="min-w-40 flex-1 px-5 py-4">
            <dt class="text-[15px] text-[var(--color-text-muted)]">Expenses</dt>
            <dd class="mt-1 text-[20px] font-bold tabular-nums text-[var(--color-danger)]">{{ formatCurrency(totals.expense) }}</dd>
          </div>
          <div class="min-w-40 flex-1 px-5 py-4">
            <dt class="text-[15px] text-[var(--color-text-muted)]">{{ totals.net < 0 ? 'Net Loss' : 'Net Profit' }}</dt>
            <dd class="mt-1 text-[20px] font-bold tabular-nums" :class="totals.net < 0 ? 'text-[var(--color-danger)]' : 'text-[var(--color-success)]'">{{ formatCurrency(Math.abs(totals.net)) }}</dd>
          </div>
          <div class="min-w-40 flex-1 px-5 py-4">
            <dt class="text-[15px] text-[var(--color-text-muted)]">Net Margin</dt>
            <dd class="mt-1 text-[20px] font-bold tabular-nums">{{ formatPercent(totals.net) }}</dd>
          </div>
        </dl>

        <div class="mt-5 overflow-x-auto rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)]">
          <table class="w-full text-[15px]">
            <thead class="bg-[var(--color-surface-raised)]">
              <tr>
                <th class="px-4 py-3 text-left">Account</th>
                <th class="px-4 py-3 text-right">Amount</th>
                <th class="whitespace-nowrap px-4 py-3 text-right">% of Revenue</th>
              </tr>
            </thead>
            <tbody v-for="section in sections" :key="section.key">
              <template v-for="group in section.groups" :key="group.name">
                <tr class="border-t border-[var(--color-border)] font-semibold">
                  <td class="px-4 py-3">{{ group.name }}</td>
                  <td class="px-4 py-3 text-right tabular-nums">{{ formatCurrency(group.amount) }}</td>
                  <td class="px-4 py-3 text-right tabular-nums">{{ formatPercent(group.amount) }}</td>
                </tr>
                <template v-for="row in group.accounts" :key="row.account">
                  <tr class="bg-[var(--color-bg)] hover:bg-[var(--color-surface-raised)]">
                    <td class="p-0">
                      <button type="button" class="w-full py-2 pl-8 pr-4 text-left" :aria-expanded="isOpen(row.account)" @click="toggle(row.account)">{{ isOpen(row.account) ? '▾' : '▸' }} {{ row.account }}</button>
                    </td>
                    <td class="whitespace-nowrap px-4 py-2 text-right tabular-nums" :class="{ 'text-[var(--color-danger)]': row.amount < 0 }">{{ formatCurrency(row.amount) }}</td>
                    <td class="px-4 py-2 text-right tabular-nums text-[var(--color-text-muted)]">{{ formatPercent(row.amount) }}</td>
                  </tr>
                  <template v-if="isOpen(row.account)">
                    <tr v-for="entry in detail(row.account).rows" :key="entry.name" class="bg-[var(--color-bg)] align-top">
                      <td class="py-1.5 pl-14 pr-4">
                        <span class="tabular-nums">{{ formatDMY(entry.posting_date) }}</span>
                        <a :href="voucherUrl(entry)" target="_blank" rel="noopener noreferrer" class="mx-2 whitespace-nowrap text-[var(--color-info)] underline">{{ entry.voucher_no }}</a>
                        <span>{{ entry.party || entry.against }}</span>
                        <p class="max-w-2xl whitespace-pre-wrap text-[13.75px] text-[var(--color-text-muted)]">{{ [entry.voucher_type, entry.cost_center, entry.remarks].filter(Boolean).join(' · ') }}</p>
                      </td>
                      <td class="whitespace-nowrap px-4 py-1.5 text-right tabular-nums" :class="{ 'text-[var(--color-danger)]': entry.amount < 0 }">{{ formatCurrency(entry.amount) }}</td>
                      <td></td>
                    </tr>
                    <tr v-if="detailMessage(row.account)" class="bg-[var(--color-bg)]">
                      <td colspan="3" class="py-2 pl-14 pr-4">
                        <span :class="detail(row.account).error ? 'text-[var(--color-danger)]' : 'text-[var(--color-text-muted)]'">{{ detailMessage(row.account) }}</span>
                        <button v-if="!detail(row.account).loading" type="button" class="ml-2 text-[var(--color-info)] underline" @click="loadDetail(row.account)">{{ detail(row.account).error ? 'Try Again' : 'Load more' }}</button>
                      </td>
                    </tr>
                  </template>
                </template>
              </template>
              <tr class="border-y-2 border-[var(--color-border)] font-bold">
                <td class="px-4 py-3">{{ section.totalLabel }}</td>
                <td class="px-4 py-3 text-right tabular-nums">{{ formatCurrency(section.amount) }}</td>
                <td class="px-4 py-3 text-right tabular-nums">{{ formatPercent(section.amount) }}</td>
              </tr>
            </tbody>
            <tfoot class="bg-[var(--color-surface-raised)] font-bold">
              <tr>
                <td class="px-4 py-3">{{ totals.net < 0 ? 'Net Loss' : 'Net Profit' }}</td>
                <td class="px-4 py-3 text-right tabular-nums">{{ formatCurrency(Math.abs(totals.net)) }}</td>
                <td class="px-4 py-3 text-right tabular-nums">{{ formatPercent(totals.net) }}</td>
              </tr>
            </tfoot>
          </table>
        </div>
        <p class="mt-3 px-1 text-[13.75px] text-[var(--color-text-muted)]">From ledger entries by posting date, whether or not the money has been received or paid. Negative amounts reduce the total, such as returns, reversals or stock gains.</p>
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
import { getRevenueExpenseReport, getRevenueExpenseVouchers } from '../api.js'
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
const [monthStart, monthEnd] = monthRange(0)
const fromDate = ref(monthStart)
const toDate = ref(monthEnd)
const loadedFilters = ref(null)
const accounts = ref([])
let requestId = 0

// "|| 0" also turns -0 into 0
const round = value => Math.round(value * 100) / 100 || 0
const sumAmounts = rows => round(rows.reduce((sum, row) => sum + row.amount, 0))

function buildSection(key, totalLabel, rootType) {
  const groups = new Map()
  for (const row of accounts.value) {
    if (row.root_type !== rootType || !row.amount) continue
    if (!groups.has(row.group)) groups.set(row.group, [])
    groups.get(row.group).push(row)
  }
  const list = [...groups].map(([name, rows]) => ({
    name,
    amount: sumAmounts(rows),
    accounts: rows.sort((a, b) => b.amount - a.amount),
  }))
  // Direct income / expenses come before indirect ones
  list.sort((a, b) => a.name.localeCompare(b.name))
  return { key, totalLabel, groups: list, amount: sumAmounts(list) }
}
const sections = computed(() => [
  buildSection('revenue', 'Total Revenue', 'Income'),
  buildSection('expense', 'Total Expenses', 'Expense'),
])
const totals = computed(() => {
  const [revenue, expense] = sections.value.map(section => section.amount)
  return { revenue, expense, net: round(revenue - expense) }
})

// ── Drilldown: account → vouchers ──
const details = ref({})
const detail = account => details.value[account] || { rows: [] }
const isOpen = account => !!detail(account).open

function toggle(account) {
  if (!details.value[account]) details.value[account] = { rows: [], open: false, loaded: false, loading: false, has_more: false, error: '' }
  const state = details.value[account]
  state.open = !state.open
  if (state.open && !state.loaded) loadDetail(account)
}

function detailMessage(account) {
  const state = detail(account)
  if (state.loading) return 'Loading…'
  if (state.error) return state.error
  return state.has_more ? `First ${state.rows.length} entries shown.` : ''
}

async function loadDetail(account) {
  const state = details.value[account]
  if (!loadedFilters.value || !state || state.loading) return
  state.loading = true
  state.error = ''
  const currentRequest = requestId
  const { company, from, to } = loadedFilters.value
  try {
    const result = await getRevenueExpenseVouchers({ company, account, from_date: from, to_date: to, start: state.rows.length })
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
  accounts.value = []
  details.value = {}
  loadedFilters.value = null
  companyName.value = localStorage.getItem('wb-company') || ''
  if (!companyName.value || !fromDate.value || !toDate.value || fromDate.value > toDate.value) {
    loading.value = false
    error.value = !companyName.value ? 'Select a billing company before running this report.' : 'Select a valid date range.'
    return
  }
  const filters = { company: companyName.value, from: fromDate.value, to: toDate.value }
  loading.value = true
  const loadStarted = performance.now()
  loadSeconds.value = 0
  loadTimer = setInterval(() => {
    loadSeconds.value = (performance.now() - loadStarted) / 1000
  }, 100)
  try {
    const result = await getRevenueExpenseReport({ company: filters.company, from_date: filters.from, to_date: filters.to })
    if (currentRequest !== requestId) return
    accounts.value = result.accounts
    loadedFilters.value = filters
  } catch (e) {
    if (currentRequest === requestId) error.value = e.message || 'Failed to load revenue and expenses'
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
const percentOfRevenue = value => (totals.value.revenue > 0 ? value / totals.value.revenue : null)
function formatPercent(value) {
  const share = percentOfRevenue(value)
  return share === null ? '–' : `${(Math.round(share * 1000) / 10 || 0).toFixed(1)}%`
}

async function exportToExcel() {
  if (loading.value || exporting.value || error.value || !loadedFilters.value) return
  exporting.value = true
  exportError.value = ''
  try {
    const { company, from, to } = loadedFilters.value
    const workbook = new ExcelJS.Workbook()
    const sheet = workbook.addWorksheet('Revenue and Expenses')
    sheet.columns = [{ width: 55 }, { width: 22 }, { width: 16 }]
    sheet.addRow([company])
    sheet.addRow([`Revenue & Expenses: ${formatDMY(from)} to ${formatDMY(to)}`])
    sheet.addRow([])
    const addRow = (label, amount, bold) => {
      const row = sheet.addRow([label, amount, percentOfRevenue(amount)])
      row.getCell(2).numFmt = '#,##0.00;[Red]-#,##0.00'
      row.getCell(3).numFmt = '0.0%'
      if (bold) row.font = { bold: true }
      return row
    }
    sheet.addRow(['Account', 'Amount', '% of Revenue']).font = { bold: true }
    for (const section of sections.value) {
      for (const group of section.groups) {
        addRow(group.name, group.amount, true)
        for (const row of group.accounts) addRow(row.account, row.amount).getCell(1).alignment = { indent: 2 }
      }
      addRow(section.totalLabel, section.amount, true)
      sheet.addRow([])
    }
    addRow(totals.value.net < 0 ? 'Net Loss' : 'Net Profit', totals.value.net, true)
    const buffer = await workbook.xlsx.writeBuffer()
    const url = URL.createObjectURL(new Blob([buffer], { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' }))
    const link = document.createElement('a')
    link.href = url
    link.download = `RevenueExpenses_${from}_to_${to}.xlsx`
    link.click()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  } catch (e) {
    exportError.value = e.message || 'Failed to export'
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
