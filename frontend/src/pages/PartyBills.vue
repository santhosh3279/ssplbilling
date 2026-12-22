<template>
  <div class="flex h-screen flex-col bg-[var(--color-bg)] text-[var(--color-text)]">
    <header class="flex shrink-0 flex-wrap items-center gap-3 border-b border-[var(--color-border)] bg-[var(--color-surface)] px-4 py-3">
      <button
        type="button"
        class="rounded-lg px-3 py-1.5 text-[15px] text-[var(--color-text-muted)] hover:bg-[var(--color-midlight)] hover:text-[var(--color-text)]"
        @click="router.push('/')"
      >
        &larr; Back
      </button>
      <h1 class="text-[22.5px] font-normal uppercase tracking-tight">Party Bills</h1>

      <button
        type="button"
        data-testid="party-bills-pick"
        class="flex min-w-64 flex-1 items-center justify-between gap-3 rounded-lg border border-[var(--color-border)] bg-[var(--color-surface-raised)] px-4 py-2 text-left hover:bg-[var(--color-midlight)] md:max-w-xl"
        @click="showPartySearch = true"
      >
        <span v-if="party" class="truncate text-[17.5px] font-bold">
          {{ partyName }}
          <span class="ml-2 text-[15px] font-normal text-[var(--color-text-muted)]">{{ partyType }}</span>
        </span>
        <span v-else class="text-[17.5px] text-[var(--color-text-muted)]">Select customer or supplier</span>
        <kbd class="shrink-0 font-mono text-[13.75px] text-[var(--color-text-muted)]">F2</kbd>
      </button>

      <button
        v-for="type in PARTY_TYPES"
        :key="type"
        type="button"
        :data-testid="`party-bills-all-${type.toLowerCase()}`"
        :aria-pressed="allParties && partyType === type"
        class="rounded-lg px-4 py-2 text-[17.5px] font-bold"
        :class="allParties && partyType === type
          ? 'bg-[var(--color-highlight)] text-[var(--color-text-on-highlight)]'
          : 'bg-[var(--color-surface-raised)] hover:bg-[var(--color-midlight)]'"
        @click="selectAll(type)"
      >
        All {{ type.toLowerCase() }}s
      </button>

      <div class="ml-auto flex flex-wrap items-center gap-2 text-[15px]">
        <DateRangeShift v-model:from="fromDate" v-model:to="toDate" class="items-center gap-2" @shift="reload">
          <label class="flex items-center gap-2 text-[var(--color-text-muted)]">
            From
            <input v-model="fromDate" type="date" :max="toDate || undefined" :class="inputClass" @change="reload" />
          </label>
          <label class="flex items-center gap-2 text-[var(--color-text-muted)]">
            To
            <input v-model="toDate" type="date" :min="fromDate || undefined" :class="inputClass" @change="reload" />
          </label>
        </DateRangeShift>
        <button v-if="allParties" type="button" :class="buttonClass" @click="setToday">Today</button>
        <button v-else-if="fromDate || toDate" type="button" :class="buttonClass" @click="clearDates">All dates</button>
        <button type="button" :class="buttonClass" :disabled="!hasSelection || loading" @click="refresh">Refresh</button>
      </div>
    </header>

    <main class="text-[20px] flex min-h-0 flex-1 flex-col gap-4 p-4">
      <div class="flex shrink-0 flex-wrap gap-x-4 gap-y-2">
        <div class="flex shrink-0 gap-1" role="group" aria-label="View">
          <button
            v-for="option in VIEWS"
            :key="option.key"
            type="button"
            :data-testid="`party-bills-view-${option.key}`"
            :aria-pressed="view === option.key"
            class="whitespace-nowrap rounded-lg px-4 py-2 text-[17.5px] font-bold"
            :class="view === option.key
              ? 'bg-[var(--color-highlight)] text-[var(--color-text-on-highlight)]'
              : 'bg-[var(--color-surface)] hover:bg-[var(--color-midlight)]'"
            @click="setView(option.key)"
          >
            {{ option.label }}
          </button>
        </div>

        <!-- Last 12 months; each sets From / To to that whole month. Shown before a party is picked too -->
        <div class="flex min-w-80 flex-1 flex-wrap gap-1" role="group" aria-label="Month">
          <button
            v-for="month in months"
            :key="month.from"
            type="button"
            :data-testid="`party-bills-month-${month.from.slice(0, 7)}`"
            :aria-pressed="isMonthSelected(month)"
            class="flex-1 whitespace-nowrap rounded-lg px-1.5 py-1.5 text-[15px] font-bold"
            :class="isMonthSelected(month)
              ? 'bg-[var(--color-highlight)] text-[var(--color-text-on-highlight)]'
              : 'bg-[var(--color-surface)] hover:bg-[var(--color-midlight)]'"
            @click="setMonth(month)"
          >
            {{ month.label }}
          </button>
        </div>
      </div>

      <div v-if="!hasSelection" class="flex flex-1 flex-col items-center justify-center gap-4 text-center">
        <p class="text-[17.5px] text-[var(--color-text-muted)]">Select a party, or use All customers / All suppliers above to see everything between two dates.</p>
        <button
          ref="selectButton"
          type="button"
          class="rounded-lg bg-[var(--color-highlight)] px-6 py-2.5 font-bold text-[var(--color-text-on-highlight)] hover:brightness-105"
          @click="showPartySearch = true"
        >
          Select party
        </button>
      </div>

      <!-- A new key on every reload, so it always starts from the current party and dates -->
      <PartyVouchers
        v-else-if="view === 'vouchers'"
        ref="vouchers"
        :key="vouchersKey"
        :party-type="partyType"
        :party="party"
        :from-date="fromDate"
        :to-date="toDate"
        :paused="showPartySearch"
        @party-name="partyName = $event"
      />

      <template v-else>
        <!-- Status filters, each with its own count and amount -->
        <div class="grid shrink-0 grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
          <button
            v-for="tab in tabs"
            :key="tab.key"
            type="button"
            :data-testid="`party-bills-tab-${tab.key || 'all'}`"
            :aria-pressed="status === tab.key"
            class="rounded-xl px-4 py-3 text-left transition-colors"
            :class="status === tab.key
              ? 'bg-[var(--color-highlight)] text-[var(--color-text-on-highlight)]'
              : 'bg-[var(--color-surface)] hover:bg-[var(--color-midlight)]'"
            @click="setStatus(tab.key)"
          >
            <span class="flex items-baseline justify-between gap-2">
              <span class="font-bold">{{ tab.label }}</span>
              <span class="font-mono text-[15px]">{{ tab.count }}</span>
            </span>
            <span class="mt-1 block truncate font-mono text-[20px] font-bold">₹{{ money(tab.amount) }}</span>
            <span class="block text-[13.75px] opacity-70">{{ tab.note }}</span>
          </button>
        </div>

        <div v-if="error" role="alert" class="flex shrink-0 items-center justify-between rounded-lg bg-[var(--color-surface)] px-4 py-3 text-[var(--color-danger)]">
          <span>{{ error }}</span>
          <button type="button" class="underline" @click="loadBills">Try again</button>
        </div>

        <p v-if="notice" role="status" class="shrink-0 rounded-lg bg-[var(--color-surface)] px-4 py-3 text-[var(--color-success)]">{{ notice }}</p>

        <div ref="tableBox" class="min-h-0 flex-1 overflow-auto rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)]" :aria-busy="loading">
          <table class="w-full whitespace-nowrap text-left">
            <thead class="sticky top-0 z-10 bg-[var(--color-surface-raised)] text-[15px] text-[var(--color-text-muted)]">
              <tr>
                <th class="px-4 py-2">Date</th>
                <th class="px-4 py-2">Bill No</th>
                <th v-if="allParties" class="px-4 py-2">{{ partyType }}</th>
                <th v-if="partyType === 'Supplier'" class="px-4 py-2">Supplier Bill No</th>
                <th class="px-4 py-2">Status</th>
                <th class="px-4 py-2">Due Date</th>
                <th class="px-4 py-2 text-right">Amount</th>
                <th class="px-4 py-2 text-right">Paid</th>
                <th class="px-4 py-2 text-right">Balance</th>
                <th class="px-4 py-2"><span class="sr-only">Actions</span></th>
              </tr>
              <tr>
                <th v-for="col in filterColumns" :key="col.key" class="px-2 pb-2 font-normal">
                  <input
                    v-if="col.label"
                    v-model="columnFilters[col.key]"
                    type="text"
                    autocomplete="off"
                    :data-testid="`party-bills-filter-${col.key}`"
                    :aria-label="`Filter ${col.label}`"
                    :placeholder="col.hint || 'Filter'"
                    :title="col.title"
                    class="w-full min-w-28 rounded border border-[var(--color-border)] bg-[var(--color-surface)] px-2 py-1 text-[15px] text-[var(--color-text)] placeholder:text-[var(--color-text-muted)] focus:bg-[var(--color-midlight)] focus:outline-none"
                    :class="{ 'text-right': col.amount }"
                    @input="onFilterInput"
                    @keydown.enter.prevent="reload"
                    @keydown.down.prevent="$event.target.blur()"
                  />
                  <select
                    v-else
                    :value="status"
                    data-testid="party-bills-filter-status"
                    aria-label="Filter Status"
                    class="w-full min-w-36 rounded border border-[var(--color-border)] bg-[var(--color-surface)] py-1 pl-2 pr-8 text-[15px] text-[var(--color-text)] focus:bg-[var(--color-midlight)] focus:outline-none"
                    @change="setStatus($event.target.value)"
                  >
                    <option v-for="option in STATUS_OPTIONS" :key="option.key" :value="option.key">{{ option.label }}</option>
                  </select>
                </th>
                <th class="px-2 pb-2 text-right">
                  <button v-if="hasColumnFilters || status" type="button" :class="buttonClass" @click="clearColumnFilters">Clear</button>
                </th>
              </tr>
            </thead>
            <tbody :class="{ 'opacity-50': loading }">
              <template v-for="(row, idx) in rows" :key="row.name">
                <tr
                  :data-row-index="idx"
                  class="cursor-pointer border-t border-[var(--color-border)] text-[17.5px]"
                  :class="focusedIdx === idx
                    ? 'bg-[var(--color-focus)] text-[var(--color-text-on-focus)]'
                    : 'hover:bg-[var(--color-midlight)]'"
                  @click="toggleRow(idx)"
                >
                  <td class="px-4 py-2 font-mono">{{ formatDMY(row.posting_date) }}</td>
                  <td class="px-4 py-2 font-bold">
                    <button type="button" :aria-expanded="openName === row.name" @click.stop="toggleRow(idx)">
                      <span class="mr-1 inline-block w-4 text-[13.75px]">{{ openName === row.name ? '▼' : '▶' }}</span>{{ row.name }}
                    </button>
                  </td>
                  <td v-if="allParties" class="max-w-md truncate px-4 py-2" :title="row.party_name">{{ row.party_name }}</td>
                  <td v-if="partyType === 'Supplier'" class="px-4 py-2">{{ row.bill_no || '—' }}</td>
                  <td class="px-4 py-2 font-bold" :class="focusedIdx === idx ? '' : STATUS_COLORS[row.status]">
                    {{ row.status === 'Draft' && row.is_return ? 'Draft Return' : row.status }}
                  </td>
                  <td class="px-4 py-2">
                    <span class="font-mono">{{ formatDMY(row.due_date, '—') }}</span>
                    <span v-if="row.overdue_days" class="ml-2 text-[15px]">{{ row.overdue_days }} days late</span>
                    <span
                      v-else-if="row.days_to_due != null"
                      class="ml-2 text-[15px]"
                      :class="focusedIdx === idx ? '' : 'text-[var(--color-success)]'"
                    >
                      {{ row.days_to_due === 0 ? 'Due today' : `${row.days_to_due} ${row.days_to_due === 1 ? 'day' : 'days'} to due date` }}
                    </span>
                  </td>
                  <td class="px-4 py-2 text-right font-mono">{{ money(row.total) }}</td>
                  <td class="px-4 py-2 text-right font-mono">{{ row.paid ? money(row.paid) : '—' }}</td>
                  <td class="px-4 py-2 text-right font-mono font-bold">{{ row.outstanding ? money(row.outstanding) : '—' }}</td>
                  <td class="px-4 py-2 text-right">
                    <button
                      v-if="canOpenDraft(row)"
                      type="button"
                      class="rounded bg-[var(--color-highlight)] px-3 py-1 text-[15px] font-bold text-[var(--color-text-on-highlight)]"
                      @click.stop="router.push({ path: '/sales', query: { invoice: row.name } })"
                    >
                      Edit draft
                    </button>
                  </td>
                </tr>
                <tr v-if="openName === row.name" class="bg-[var(--color-bg)]">
                  <td :colspan="columnCount" class="px-8 py-3">
                    <p v-if="itemsLoading" class="text-[var(--color-text-muted)]">Loading bill details…</p>
                    <p v-else-if="itemsError" role="alert" class="text-[var(--color-danger)]">{{ itemsError }}</p>
                    <template v-else>
                      <table class="w-full text-[16.25px]">
                        <thead class="text-left text-[15px] text-[var(--color-text-muted)]">
                          <tr>
                            <th class="px-2 py-1">Item Code</th>
                            <th class="px-2 py-1">Item Name</th>
                            <th class="px-2 py-1 text-right">Qty</th>
                            <th class="px-2 py-1 text-right">Rate</th>
                            <th class="px-2 py-1 text-right">Amount</th>
                          </tr>
                        </thead>
                        <tbody>
                          <tr v-for="(item, i) in items" :key="i" class="border-t border-[var(--color-border)]">
                            <td class="px-2 py-1 font-mono">{{ item.item_code }}</td>
                            <td class="whitespace-normal px-2 py-1">{{ item.item_name }}</td>
                            <td class="px-2 py-1 text-right font-mono">{{ fmtQty(item.qty) }} {{ item.uom }}</td>
                            <td class="px-2 py-1 text-right font-mono">{{ money(item.rate) }}</td>
                            <td class="px-2 py-1 text-right font-mono">{{ money(item.amount) }}</td>
                          </tr>
                        </tbody>
                      </table>

                      <section v-if="row.status !== 'Draft'" class="mt-4 border-t border-[var(--color-border)] pt-3">
                        <h2 class="px-2 font-bold">Linked payments and journals</h2>
                        <p v-if="!links.length" class="px-2 py-1 text-[var(--color-text-muted)]">Nothing linked to this bill.</p>
                        <table v-else class="text-[16.25px]">
                          <thead class="text-left text-[15px] text-[var(--color-text-muted)]">
                            <tr>
                              <th class="px-2 py-1">Date</th>
                              <th class="px-2 py-1">Type</th>
                              <th class="px-2 py-1">Voucher No</th>
                              <th class="px-2 py-1">Account</th>
                              <th class="px-2 py-1 text-right">Amount</th>
                              <th class="px-2 py-1"><span class="sr-only">Actions</span></th>
                            </tr>
                          </thead>
                          <tbody>
                            <tr v-for="link in links" :key="link.voucher_type + link.voucher_no">
                              <td class="px-2 py-1 font-mono">{{ formatDMY(link.posting_date) }}</td>
                              <td class="px-2 py-1">{{ link.voucher_type }}</td>
                              <td class="px-2 py-1 font-bold">{{ link.voucher_no }}</td>
                              <td class="whitespace-normal px-2 py-1">{{ link.account || '—' }}</td>
                              <td class="px-2 py-1 text-right font-mono">{{ money(link.amount) }}</td>
                              <td class="px-2 py-1">
                                <button
                                  v-if="canUnlink && link.can_unlink"
                                  type="button"
                                  class="rounded bg-[var(--color-danger)] px-3 py-1 text-[15px] font-bold text-white disabled:opacity-50"
                                  :disabled="unlinking"
                                  @click="pendingUnlink = { bill: row.name, ...link }"
                                >
                                  Unlink
                                </button>
                              </td>
                            </tr>
                          </tbody>
                        </table>
                      </section>
                    </template>
                  </td>
                </tr>
              </template>
              <tr v-if="!rows.length && !error">
                <td :colspan="columnCount" class="px-4 py-16 text-center text-[var(--color-text-muted)]">
                  {{ loading ? 'Loading bills…' : hasColumnFilters ? 'No bills match these filters.' : 'No bills match this status and date range.' }}
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <footer class="flex shrink-0 items-center justify-between text-[15px] text-[var(--color-text-muted)]">
          <span>Showing {{ rows.length }} of {{ matched }} bills<template v-if="company"> in {{ company }}</template></span>
          <button v-if="rows.length < matched && limit < MAX_ROWS" type="button" :class="buttonClass" :disabled="loading" @click="showMore">
            Show more
          </button>
          <span v-else-if="rows.length < matched">{{ allParties ? 'Use a shorter date range to see the rest' : 'Set a date range to see older bills' }}</span>
          <span v-else>↑ ↓ move, Enter items, F2 change party</span>
        </footer>
      </template>
    </main>

    <CustomerSearchModal
      :show="showPartySearch"
      title="Select Party"
      subtitle="Search customers and suppliers"
      :allowed-types="['Customer', 'Supplier']"
      initial-type="All"
      :skip-date-filter="true"
      @close="showPartySearch = false"
      @select="selectParty"
    />

    <Warning
      :show="!!pendingUnlink"
      title="Unlink from bill"
      :message="unlinkMessage"
      confirm-label="Yes, unlink"
      @close="pendingUnlink = null"
      @confirm="confirmUnlink"
    />
  </div>
</template>

<script setup>
import DateRangeShift from '../components/DateRangeShift.vue'
import { computed, nextTick, onMounted, onUnmounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { fetchBillDetails, fetchPartyBills, unlinkBillVoucher } from '../api.js'
import CustomerSearchModal from '../components/CustomerSearchModal.vue'
import PartyVouchers from '../components/PartyVouchers.vue'
import Warning from '../components/Warning.vue'
import { canAccessTile } from '../composables/usePermission'
import { isSubwindowActive, useShortcuts } from '../services/shortcutManager'
import { formatDMY } from '../utils/date'
import { fmtQty } from '../utils/qty.js'

const PARTY_TYPES = ['Customer', 'Supplier']
const VIEWS = [
  { key: 'bills', label: 'Bills' },
  { key: 'vouchers', label: 'Payments & Journals' },
]
const PAGE_SIZE = 200
const MAX_ROWS = 1000 // same cap as party_bills_api.MAX_LIMIT
const STATUS_COLORS = {
  Draft: 'text-[var(--color-warning)]',
  Unpaid: 'text-[var(--color-danger)]',
  'Partly Paid': 'text-[var(--color-danger)]',
  Paid: 'text-[var(--color-success)]',
  Return: 'text-[var(--color-info)]',
}
const inputClass =
  'rounded-lg border border-[var(--color-border)] bg-[var(--color-surface-raised)] px-2 py-1.5 text-[20px] text-[var(--color-text)] focus:bg-[var(--color-midlight)] focus:outline-none'
const buttonClass =
  'rounded-lg bg-[var(--color-surface-raised)] px-3 py-1.5 text-[15px] font-bold text-[var(--color-text)] hover:bg-[var(--color-midlight)] disabled:opacity-50'

const route = useRoute()
const router = useRouter()

const view = ref('bills')
const vouchers = ref(null)
const vouchersKey = ref(0)
const showPartySearch = ref(false)
const partyType = ref('Customer')
const party = ref('')
const partyName = ref('')
const allParties = ref(false) // every customer / supplier between the two dates, no single party
const hasSelection = computed(() => allParties.value || !!party.value)
const selectButton = ref(null)
const status = ref('')
const fromDate = ref('')
const toDate = ref('')
const limit = ref(PAGE_SIZE)

const rows = ref([])
const matched = ref(0)
const summary = ref({})
const doctype = ref('')
const company = ref('')
const loading = ref(false)
const error = ref('')
const focusedIdx = ref(-1)
const tableBox = ref(null)

const openName = ref('')
const items = ref([])
const links = ref([])
const canUnlink = ref(false) // Unreconcile Payment permission, checked again on the server
const itemsLoading = ref(false)
const itemsError = ref('')

const pendingUnlink = ref(null)
const unlinking = ref(false)
const notice = ref('')

const unlinkMessage = computed(() => {
  const link = pendingUnlink.value
  if (!link) return ''
  return `Unlink ${link.voucher_type} ${link.voucher_no} (₹${money(link.amount)}) from bill ${link.bill}? The entry is not cancelled; its amount becomes unallocated and the bill balance goes up.`
})

const columnCount = computed(() => 8 + (partyType.value === 'Supplier' ? 1 : 0) + (allParties.value ? 1 : 0))

// Same keys as the status tabs, so the two stay in step; "Fully unpaid" has no tab of its own
const STATUS_OPTIONS = [
  { key: '', label: 'All' },
  { key: 'Pending', label: 'Unpaid, incl. partly' },
  { key: 'Unpaid', label: 'Fully unpaid' },
  { key: 'Partly Paid', label: 'Partly Paid' },
  { key: 'Paid', label: 'Paid' },
  { key: 'Draft', label: 'Draft' },
  { key: 'Return', label: 'Returns' },
]

// Filter boxes under the headings, in column order; Status gets the dropdown above
const columnFilters = ref({})
const AMOUNT_FILTER = { amount: true, hint: 'e.g. >500', title: 'Type an amount, >500, <500 or 100-500' }
const filterColumns = computed(() => [
  { key: 'posting_date', label: 'Date', hint: 'dd/mm/yyyy' },
  { key: 'name', label: 'Bill No' },
  ...(allParties.value ? [{ key: 'party_name', label: partyType.value }] : []),
  ...(partyType.value === 'Supplier' ? [{ key: 'bill_no', label: 'Supplier Bill No' }] : []),
  { key: 'status' },
  { key: 'due_date', label: 'Due Date', hint: 'dd/mm/yyyy' },
  { key: 'total', label: 'Amount', ...AMOUNT_FILTER },
  { key: 'paid', label: 'Paid', ...AMOUNT_FILTER },
  { key: 'outstanding', label: 'Balance', ...AMOUNT_FILTER },
])
const activeColumnFilters = computed(() =>
  Object.fromEntries(Object.entries(columnFilters.value).filter(([, text]) => text?.trim())),
)
const hasColumnFilters = computed(() => Object.keys(activeColumnFilters.value).length > 0)

let filterTimer = null

function onFilterInput() {
  clearTimeout(filterTimer)
  filterTimer = setTimeout(reload, 300)
}

function clearColumnFilters() {
  columnFilters.value = {}
  status.value = ''
  reload()
}

const tabs = computed(() => {
  const sum = (keys, field) => keys.reduce((acc, key) => acc + (summary.value[key]?.[field] || 0), 0)
  const tab = (key, label, keys, field, note, amountKeys = keys) => ({
    key,
    label,
    note,
    count: sum(keys, 'count'),
    amount: sum(amountKeys, field),
  })
  return [
    // Lists every bill, but its amount is billed value only: drafts and returns have their own tabs
    tab('', 'All', ['Draft', 'Unpaid', 'Partly Paid', 'Paid', 'Return'], 'total', 'Paid + unpaid bills', [
      'Unpaid',
      'Partly Paid',
      'Paid',
    ]),
    tab('Pending', 'Unpaid', ['Unpaid', 'Partly Paid'], 'outstanding', 'Balance, incl. partly paid'),
    tab('Partly Paid', 'Partly Paid', ['Partly Paid'], 'outstanding', 'Balance left'),
    tab('Paid', 'Paid', ['Paid'], 'total', 'Bill amount'),
    tab('Draft', 'Draft', ['Draft'], 'total', 'Bill amount, not submitted'),
    tab('Return', 'Returns', ['Return'], 'total', 'Return amount'),
  ]
})

function money(value) {
  return Number(value || 0).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}

function canOpenDraft(row) {
  return row.status === 'Draft' && !row.is_return && doctype.value === 'Sales Invoice' && canAccessTile('sales')
}

let requestId = 0

async function loadBills() {
  if (!hasSelection.value) return
  const current = ++requestId
  loading.value = true
  error.value = ''
  closeItems()
  try {
    const res = await fetchPartyBills({
      partyType: partyType.value,
      party: party.value,
      status: status.value,
      fromDate: fromDate.value,
      toDate: toDate.value,
      limit: limit.value,
      columnFilters: activeColumnFilters.value,
    })
    if (current !== requestId) return
    rows.value = res.rows || []
    matched.value = res.matched || 0
    summary.value = res.summary || {}
    doctype.value = res.doctype
    company.value = res.company || ''
    partyName.value = res.party_name
    if (focusedIdx.value < 0 || focusedIdx.value >= rows.value.length) focusedIdx.value = rows.value.length ? 0 : -1
  } catch (e) {
    if (current !== requestId) return
    // Never leave another filter's bills on screen under the new filter
    rows.value = []
    matched.value = 0
    summary.value = {}
    error.value = e.message || 'Could not load the bills.'
  } finally {
    if (current === requestId) loading.value = false
  }
}

function reload() {
  clearTimeout(filterTimer)
  limit.value = PAGE_SIZE
  focusedIdx.value = -1
  notice.value = ''
  syncUrl()
  return refresh()
}

function refresh() {
  if (view.value === 'bills') return loadBills()
  // Drop a bills request still running, it may be for another party
  requestId++
  loading.value = false
  vouchersKey.value++
}

function setView(key) {
  if (view.value === key) return
  view.value = key
  reload()
}

// Kept in the URL so refresh, or Back from a draft, returns to the same list
function syncUrl() {
  if (!hasSelection.value) return
  const query = { type: partyType.value }
  if (allParties.value) query.all = '1'
  else query.party = party.value
  if (fromDate.value) query.from = fromDate.value
  if (toDate.value) query.to = toDate.value
  if (view.value !== 'bills') query.view = view.value
  router.replace({ query })
}

function toISO(d) {
  return [d.getFullYear(), d.getMonth() + 1, d.getDate()].map((n) => String(n).padStart(2, '0')).join('-')
}

function todayISO() {
  return toISO(new Date())
}

const MONTH_NAMES = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
const now = new Date()
const months = Array.from({ length: 12 }, (_, i) => {
  const first = new Date(now.getFullYear(), now.getMonth() - 11 + i, 1)
  return {
    label: `${MONTH_NAMES[first.getMonth()]} '${String(first.getFullYear()).slice(2)}`,
    from: toISO(first),
    to: toISO(new Date(first.getFullYear(), first.getMonth() + 1, 0)), // day 0 = last day of the month
  }
})

function isMonthSelected(month) {
  return fromDate.value === month.from && toDate.value === month.to
}

function setMonth(month) {
  fromDate.value = month.from
  toDate.value = month.to
  reload()
}

function setToday() {
  fromDate.value = toDate.value = todayISO()
  reload()
}

function selectAll(type) {
  // All parties always needs both dates; start from today when they are empty
  const today = todayISO()
  if (!toDate.value) toDate.value = fromDate.value > today ? fromDate.value : today
  if (!fromDate.value) fromDate.value = toDate.value
  setParty(type, '', '')
}

/** An empty name means all parties of that type. */
function setParty(type, name, label) {
  partyType.value = type
  party.value = name
  allParties.value = !name
  columnFilters.value = {}
  partyName.value = label || name
  rows.value = []
  matched.value = 0
  summary.value = {}
  reload()
}

function selectParty(item) {
  showPartySearch.value = false
  setParty(item.type, item.name, item.label)
}

function setStatus(key) {
  status.value = key
  reload()
}

function clearDates() {
  fromDate.value = ''
  toDate.value = ''
  reload()
}

function showMore() {
  limit.value = Math.min(limit.value + PAGE_SIZE, MAX_ROWS)
  loadBills()
}

let itemsRequestId = 0

function closeItems() {
  itemsRequestId++
  openName.value = ''
  items.value = []
  links.value = []
}

async function toggleRow(idx) {
  const row = rows.value[idx]
  if (!row) return
  focusedIdx.value = idx
  if (openName.value === row.name) return closeItems()
  closeItems()
  const current = itemsRequestId
  openName.value = row.name
  itemsLoading.value = true
  itemsError.value = ''
  try {
    const res = await fetchBillDetails(doctype.value, row.name)
    if (current !== itemsRequestId) return
    items.value = res.items || []
    links.value = res.links || []
    canUnlink.value = !!res.can_unlink
  } catch (e) {
    if (current === itemsRequestId) itemsError.value = e.message || 'Could not load the bill details.'
  } finally {
    if (current === itemsRequestId) itemsLoading.value = false
  }
}

async function confirmUnlink() {
  const link = pendingUnlink.value
  pendingUnlink.value = null
  if (!link || unlinking.value) return
  unlinking.value = true
  notice.value = ''
  itemsError.value = ''
  const selection = () => `${partyType.value}|${party.value}`
  const forSelection = selection()
  try {
    const res = await unlinkBillVoucher(doctype.value, link.bill, link.voucher_type, link.voucher_no)
    if (selection() !== forSelection) return
    await loadBills()
    notice.value = `${link.voucher_no} unlinked from ${link.bill}. Bill balance is now ₹${money(res.outstanding)}.`
    // The bill may have left the current tab (Paid to Unpaid); reopen it only if still listed
    const idx = rows.value.findIndex((row) => row.name === link.bill)
    if (idx >= 0) await toggleRow(idx)
  } catch (e) {
    if (selection() === forSelection) itemsError.value = e.message || 'Could not unlink the entry.'
  } finally {
    unlinking.value = false
  }
}

function handleKeydown(e) {
  if (view.value !== 'bills') return // PartyVouchers has its own keys
  if (showPartySearch.value || pendingUnlink.value || isSubwindowActive() || e.defaultPrevented) return
  // Date fields and focused buttons keep their own arrow / Enter behaviour
  if (e.target?.closest?.('input, select, textarea, [role="dialog"]')) return
  if (!rows.value.length) return
  if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
    e.preventDefault()
    const step = e.key === 'ArrowDown' ? 1 : -1
    focusedIdx.value = Math.min(Math.max(focusedIdx.value + step, 0), rows.value.length - 1)
    nextTick(() => {
      tableBox.value?.querySelector(`[data-row-index="${focusedIdx.value}"]`)?.scrollIntoView({ block: 'nearest' })
    })
  } else if (e.key === 'Enter' && !e.target?.closest?.('button, a')) {
    e.preventDefault()
    toggleRow(focusedIdx.value)
  }
}

// The shortcut manager swallows unregistered function keys, so F2 has to go through it
useShortcuts({
  F2: () => {
    if (!pendingUnlink.value && !vouchers.value?.pendingUnlink) showPartySearch.value = true
  },
})

onMounted(() => {
  window.addEventListener('keydown', handleKeydown)
  const { type, party: name, all, from, to, view: savedView } = route.query
  if (savedView === 'vouchers') view.value = savedView
  fromDate.value = String(from || '')
  toDate.value = String(to || '')
  if (name && PARTY_TYPES.includes(type)) setParty(type, String(name))
  else if (all && PARTY_TYPES.includes(type)) selectAll(type)
  else selectButton.value?.focus() // Enter opens the party search
})

onUnmounted(() => {
  clearTimeout(filterTimer)
  window.removeEventListener('keydown', handleKeydown)
})
</script>
