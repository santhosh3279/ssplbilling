<template>
  <div class="fixed inset-x-0 top-0 flex h-[100dvh] flex-col bg-[var(--color-bg)] text-[var(--color-text)]">
    <header class="z-20 shrink-0 border-b border-[var(--color-border)] bg-[var(--color-surface)] px-3 pb-2 pt-[max(0.75rem,env(safe-area-inset-top))] shadow-sm">
      <div class="flex items-center gap-2">
        <button type="button" aria-label="Back" class="rounded-lg px-3 py-2 text-lg" @click="router.push('/')">←</button>
        <div class="min-w-0 flex-1">
          <h1 class="truncate text-base font-bold leading-tight">Cashier Management</h1>
          <div class="truncate text-xs text-[var(--color-text-muted)]">
            {{ companyName }}<template v-if="inheritedUser"> ({{ inheritedUser }})</template>
          </div>
        </div>
        <button
          type="button"
          aria-label="Refresh"
          :disabled="refreshing"
          class="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border border-[var(--color-border)] active:bg-[var(--color-surface-raised)] disabled:opacity-50"
          @click="refresh"
        >
          <svg :class="{ 'animate-spin': refreshing }" xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12a9 9 0 1 1-9-9c2.52 0 4.93 1 6.74 2.74L21 8"/><path d="M21 3v5h-5"/></svg>
        </button>
      </div>

      <!-- Date: fill turns amber on a past date -->
      <div class="mt-2 flex items-center gap-2">
        <button type="button" aria-label="Previous day" class="h-10 w-10 shrink-0 rounded-lg border border-[var(--color-border)] text-xl active:bg-[var(--color-surface-raised)]" @click="shiftDate(-1)">‹</button>
        <div
          class="flex min-w-0 flex-1 items-center justify-center gap-1 rounded-lg px-1 py-0.5"
          :class="isToday ? 'bg-[var(--color-success)]/20' : 'bg-[var(--color-warning)]/20'"
        >
          <span class="truncate text-sm font-bold tabular-nums">{{ formatDateDisplay(currentDate) }}</span>
          <DatePickerButton v-model="currentDate" :max="serverToday()" label="Choose cashier date" />
        </div>
        <button
          v-if="!isToday"
          type="button"
          class="h-10 shrink-0 rounded-lg border border-[var(--color-border)] px-2 text-xs font-bold active:bg-[var(--color-surface-raised)]"
          @click="currentDate = serverToday()"
        >Today</button>
        <button type="button" aria-label="Next day" :disabled="isToday" class="h-10 w-10 shrink-0 rounded-lg border border-[var(--color-border)] text-xl active:bg-[var(--color-surface-raised)] disabled:opacity-30" @click="shiftDate(1)">›</button>
      </div>

      <div class="mt-2 grid grid-cols-4 gap-1 rounded-lg bg-[var(--color-bg)] p-1" role="tablist">
        <button
          v-for="t in TABS"
          :key="t.id"
          type="button"
          role="tab"
          :aria-selected="tab === t.id"
          class="rounded-md py-2 text-sm font-bold"
          :class="tab === t.id ? 'bg-[var(--color-highlight)] text-[var(--color-text-on-highlight)]' : 'text-[var(--color-text-muted)]'"
          @click="tab = t.id"
        >{{ t.label }}</button>
      </div>
    </header>

    <!-- ==================== SUMMARY ==================== -->
    <main v-if="tab === 'summary'" class="min-h-0 flex-1 space-y-3 overflow-y-auto p-3 pb-[max(1rem,env(safe-area-inset-bottom))]">
      <section class="rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-3">
        <div class="text-xs font-bold text-[var(--color-text-muted)]">{{ isToday ? 'Live cash ledger' : 'Date closing balance' }}</div>
        <div class="font-mono text-3xl font-bold tabular-nums" :class="signClass(liveLedgerBalance)">
          {{ liveLedgerLoading ? '…' : balance(liveLedgerBalance) }}
        </div>
        <div class="truncate text-xs text-[var(--color-text-muted)]">{{ liveLedgerAccount || '—' }}</div>
        <div class="mt-2 flex justify-between border-t border-[var(--color-border)] pt-2 text-sm">
          <span class="text-[var(--color-text-muted)]">Total sales <b class="font-mono text-[var(--color-text)]">{{ money(totalSales, 0) }}</b></span>
          <span class="text-[var(--color-text-muted)]">Bills <b class="font-mono text-[var(--color-text)]">{{ filteredBills.length }}</b></span>
        </div>
      </section>

      <section v-for="s in sessions" :key="s.title" class="rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-3">
        <div class="flex items-center justify-between gap-2">
          <h2 class="text-base font-bold">{{ s.label }}</h2>
          <div class="flex items-center gap-2">
            <!-- Closing only: same rules as the desktop Action column -->
            <template v-if="s.label === 'Closing'">
              <template v-if="Math.abs(s.diff) >= 0.01 || dayContras['Closing']">
                <span v-if="Math.abs(liveLedgerBalance - closingTotal) < 0.01 || dayContras['Closing']" class="rounded-lg bg-[var(--color-success)]/20 px-3 py-2 text-sm font-bold text-[var(--color-success)]">✓ Adjusted</span>
                <button v-else type="button" class="rounded-lg bg-[var(--color-warning)]/20 px-3 py-2 text-sm font-bold text-[var(--color-warning)]" @click="openContra('Closing', s.diff)">Contra</button>
              </template>
              <template v-else>
                <span v-if="closingLocked === 1" class="rounded-lg bg-[var(--color-info)]/20 px-3 py-2 text-sm font-bold text-[var(--color-info)]">🔒 Locked</span>
                <button v-else type="button" :disabled="dayCloseLoading" class="rounded-lg bg-[var(--color-success)]/20 px-3 py-2 text-sm font-bold text-[var(--color-success)] disabled:opacity-50" @click="handleDayClose">
                  {{ dayCloseLoading ? 'Locking…' : 'Day Close' }}
                </button>
              </template>
            </template>
            <button v-if="s.canUpdate" type="button" class="rounded-lg bg-[var(--color-warning)]/20 px-3 py-2 text-sm font-bold text-[var(--color-warning)]" @click="balanceUpdateSession = s.title">Update</button>
            <button type="button" class="rounded-lg border border-[var(--color-border)] px-3 py-2 text-sm font-bold active:bg-[var(--color-surface-raised)]" @click="openModal(s.title)">Record</button>
          </div>
        </div>
        <dl class="mt-2 space-y-1 font-mono text-base tabular-nums">
          <div class="flex justify-between"><dt class="font-sans text-sm text-[var(--color-text-muted)]">BOX</dt><dd class="font-bold">{{ money(s.box) }}</dd></div>
          <div class="flex justify-between"><dt class="font-sans text-sm text-[var(--color-text-muted)]">Ledger</dt><dd class="font-bold">{{ balance(s.ledger) }}</dd></div>
          <div class="flex justify-between"><dt class="font-sans text-sm text-[var(--color-text-muted)]">Difference</dt><dd class="font-bold" :class="s.pending || s.diff === 0 ? 'text-[var(--color-text-muted)]' : signClass(s.diff)">{{ s.pending ? '—' : money(s.diff) }}</dd></div>
        </dl>
      </section>

      <section class="rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-3">
        <h2 class="text-base font-bold">UPI</h2>
        <dl class="mt-2 space-y-1 font-mono text-base tabular-nums">
          <div class="flex justify-between"><dt class="font-sans text-sm text-[var(--color-text-muted)]">Opening</dt><dd class="font-bold">{{ upiLoading ? '…' : balance(upiOpening) }}</dd></div>
          <div class="flex justify-between"><dt class="font-sans text-sm text-[var(--color-text-muted)]">Closing</dt><dd class="font-bold">{{ upiLoading ? '…' : balance(upiClosing) }}</dd></div>
          <div class="flex justify-between"><dt class="font-sans text-sm text-[var(--color-text-muted)]">Day's debit</dt><dd class="font-bold">{{ upiLoading ? '…' : money(upiDebit) }}</dd></div>
        </dl>
      </section>

      <button type="button" class="w-full rounded-xl bg-[var(--color-success)]/20 py-3 text-sm font-bold text-[var(--color-success)]" @click="exportToExcel">Export Daily Cashier Report</button>
    </main>

    <!-- ==================== BILLS ==================== -->
    <template v-else-if="tab === 'bills'">
      <main class="min-h-0 flex-1 overflow-y-auto p-3">
        <!-- Series filter: none selected = all -->
        <div v-if="availableSeries.length > 1" class="mb-3 flex flex-wrap gap-2">
          <button
            v-for="s in availableSeries"
            :key="s"
            type="button"
            :aria-pressed="selectedSeries.includes(s)"
            class="rounded-lg px-3 py-2 font-mono text-xs font-bold"
            :class="selectedSeries.includes(s) ? 'bg-[var(--color-highlight)] text-[var(--color-text-on-highlight)]' : 'bg-[var(--color-surface-raised)]'"
            @click="toggleSeries(s)"
          >{{ s }}</button>
        </div>
        <div v-if="billsLoading" class="py-16 text-center text-sm text-[var(--color-text-muted)]">Loading bills…</div>
        <div v-else-if="!filteredBills.length" class="py-16 text-center text-sm text-[var(--color-text-muted)]">No bills on this date</div>
        <ul v-else class="space-y-2">
          <li v-for="bill in filteredBills" :key="bill.name" class="rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-3">
            <div class="flex items-start justify-between gap-2">
              <div class="min-w-0">
                <div class="truncate text-base font-bold">{{ bill.name }}</div>
                <div class="truncate text-sm text-[var(--color-text-muted)]">{{ bill.customer }}</div>
              </div>
              <div class="shrink-0 font-mono text-lg font-bold tabular-nums">{{ money(bill.grand_total, 0) }}</div>
            </div>
            <div class="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-sm">
              <span v-for="m in split(billAmounts(bill))" :key="m.label" :class="m.cls">{{ m.label }} <b class="font-mono">{{ money(m.amount, 0) }}</b></span>
            </div>
          </li>
        </ul>
      </main>
      <footer v-if="filteredBills.length" class="shrink-0 border-t border-[var(--color-border)] bg-[var(--color-surface)] px-3 pb-[max(0.75rem,env(safe-area-inset-bottom))] pt-2">
        <div class="flex justify-between text-base font-bold">
          <span>Total · {{ filteredBills.length }} bills</span>
          <span class="font-mono tabular-nums">{{ money(totalSales, 0) }}</span>
        </div>
        <div class="flex flex-wrap gap-x-4 text-sm">
          <span v-for="m in split(billTotals)" :key="m.label" :class="m.cls">{{ m.label }} <b class="font-mono">{{ money(m.amount, 0) }}</b></span>
        </div>
      </footer>
    </template>

    <!-- ==================== CASH / UPI LEDGER ==================== -->
    <template v-else>
      <main class="min-h-0 flex-1 overflow-y-auto">
        <div class="flex justify-between gap-2 bg-[var(--color-surface-raised)] px-3 py-2 text-sm font-bold">
          <span class="truncate">Opening <span class="font-normal text-[var(--color-text-muted)]">{{ ledger.account }}</span></span>
          <span class="shrink-0 font-mono tabular-nums">{{ balance(ledger.opening) }}</span>
        </div>
        <div v-if="ledger.loading" class="py-16 text-center text-sm text-[var(--color-text-muted)]">Loading entries…</div>
        <div v-else-if="!ledger.entries.length" class="py-16 text-center text-sm text-[var(--color-text-muted)]">No entries on this date</div>
        <ul v-else class="divide-y divide-[var(--color-border)]">
          <li v-for="(entry, i) in ledger.entries" :key="i" class="flex items-start justify-between gap-2 px-3 py-2">
            <div class="min-w-0">
              <div class="truncate text-sm font-bold">{{ entry.voucher_no }}</div>
              <div class="truncate text-xs text-[var(--color-text-muted)]">{{ entry.time }}<template v-if="entry.party"> · {{ entry.party }}</template></div>
            </div>
            <div class="shrink-0 text-right font-mono tabular-nums">
              <div v-if="entry.debit > 0" class="text-base font-bold text-[var(--color-success)]">+{{ money(entry.debit) }}</div>
              <div v-if="entry.credit > 0" class="text-base font-bold text-[var(--color-danger)]">−{{ money(entry.credit) }}</div>
              <div class="text-xs text-[var(--color-text-muted)]">{{ balance(entry.balance) }}</div>
            </div>
          </li>
        </ul>
      </main>
      <footer v-if="ledger.entries.length" class="shrink-0 border-t border-[var(--color-border)] bg-[var(--color-surface)] px-3 pb-[max(0.75rem,env(safe-area-inset-bottom))] pt-2">
        <div class="flex justify-between text-base font-bold">
          <span>Closing</span>
          <span class="font-mono tabular-nums">{{ balance(ledger.closing) }}</span>
        </div>
        <div class="flex justify-between font-mono text-sm tabular-nums">
          <span class="text-[var(--color-success)]">DR {{ money(ledger.debit) }}</span>
          <span class="text-[var(--color-danger)]">CR {{ money(ledger.credit) }}</span>
        </div>
      </footer>
    </template>

    <BoxCashSubwindow
      v-if="showBoxCash"
      :title="modalTitle"
      :date="currentDate"
      @close="showBoxCash = false"
      @saved="onBoxCashSaved"
    />

    <CahierContraModal
      v-if="showContraModal"
      :cash-account="localStorage.getItem('wb-cash') || ''"
      :diff="contraDiff"
      :entry-type="contraEntryType"
      :date="currentDate"
      :company="companyName"
      @close="showContraModal = false"
      @saved="onContraSaved"
    />

    <!-- Mid-Day balance update: typed confirmation -->
    <CashierBalanceUpdateModal
      v-if="balanceUpdateSession"
      :session="balanceUpdateSession"
      :date="currentDate"
      :user="targetUser"
      @close="balanceUpdateSession = ''"
      @saved="onBalanceUpdated"
    />

    <div v-if="contraSuccessMsg" role="status" class="fixed inset-x-3 bottom-6 z-[70] rounded-xl bg-[var(--color-success)] px-4 py-3 text-sm font-bold text-[var(--color-text-on-highlight)] shadow-2xl">
      {{ contraSuccessMsg }}
    </div>
  </div>
</template>

<script setup>
// Phone layout of CashierManagement.vue; data and actions live in useCashierManagement
import { ref, computed } from 'vue'
import { useRouter } from 'vue-router'
import DatePickerButton from '../components/DatePickerButton.vue'
import BoxCashSubwindow from '../components/CashierEntry.vue'
import CahierContraModal from '../components/CashierContraModal.vue'
import CashierBalanceUpdateModal from '../components/CashierBalanceUpdateModal.vue'
import { useCashierManagement } from '../composables/useCashierManagement'
import { serverToday } from '../services/serverTime'

const router = useRouter()
const localStorage = window.localStorage

const {
  showBoxCash, modalTitle, inheritedUser, companyName, currentDate, isToday, shiftDate, formatDateDisplay,
  upiOpening, upiClosing, upiLoading, upiDebit,
  liveLedgerBalance, liveLedgerLoading, liveLedgerAccount,
  showContraModal, contraEntryType, contraDiff, contraSuccessMsg,
  openingTotal, openingLedger, md1Total, md1Ledger, md1Saved, md2Total, md2Ledger, md2Saved, closingTotal, closingLedger, closingLocked,
  dayContras, dayCloseLoading, handleDayClose,
  cashLedgerEntries, cashLedgerOpening, cashLedgerEntriesLoading,
  upiLedgerEntries, upiLedgerOpening, upiLedgerLoading,
  billsLoading, selectedSeries, availableSeries, filteredBills, billTotals, totalSales, getMopAmount,
  exportToExcel, openModal, onBoxCashSaved, openContra, onContraSaved, refreshEverything,
  targetUser, balanceUpdateSession, md1CanUpdate, md2CanUpdate, onBalanceUpdated,
} = useCashierManagement()

const TABS = [
  { id: 'summary', label: 'Summary' },
  { id: 'bills', label: 'Bills' },
  { id: 'cash', label: 'Cash' },
  { id: 'upi', label: 'UPI' },
]
const tab = ref('summary')

const refreshing = ref(false)
async function refresh() {
  refreshing.value = true
  try {
    await refreshEverything()
  } finally {
    refreshing.value = false
  }
}

const sessions = computed(() => [
  { label: 'Opening', title: 'Cashier Opening', box: openingTotal.value, ledger: openingLedger.value },
  { label: 'Mid-Day-1', title: 'Mid-Day-1', box: md1Total.value, ledger: md1Ledger.value, pending: !md1Saved.value, canUpdate: md1CanUpdate.value },
  { label: 'Mid-Day-2', title: 'Mid-Day-2', box: md2Total.value, ledger: md2Ledger.value, pending: !md2Saved.value, canUpdate: md2CanUpdate.value },
  { label: 'Closing', title: 'Closing', box: closingTotal.value, ledger: closingLedger.value },
].map(s => ({ ...s, diff: s.box - s.ledger })))

const ledger = computed(() => {
  const cash = tab.value === 'cash'
  const entries = cash ? cashLedgerEntries.value : upiLedgerEntries.value
  const opening = cash ? cashLedgerOpening.value : upiLedgerOpening.value
  return {
    account: localStorage.getItem(cash ? 'wb-cash' : 'wb-upi') || '—',
    loading: cash ? cashLedgerEntriesLoading.value : upiLedgerLoading.value,
    entries,
    opening,
    closing: entries.at(-1)?.balance ?? opening,
    debit: entries.reduce((s, e) => s + e.debit, 0),
    credit: entries.reduce((s, e) => s + e.credit, 0),
  }
})

function toggleSeries(s) {
  selectedSeries.value = selectedSeries.value.includes(s)
    ? selectedSeries.value.filter(x => x !== s)
    : [...selectedSeries.value, s]
}

function billAmounts(bill) {
  return {
    cash: getMopAmount(bill, 'cash'),
    upi: getMopAmount(bill, 'upi'),
    card: getMopAmount(bill, 'card'),
    discount: bill.discount_amount || 0,
    credit: getMopAmount(bill, 'credit'),
  }
}

// Payment split with the empty modes left out
function split(a) {
  return [
    { label: 'Cash', amount: a.cash, cls: 'text-[var(--color-success)]' },
    { label: 'UPI', amount: a.upi, cls: 'text-[var(--color-success)]' },
    { label: 'Card', amount: a.card, cls: 'text-[var(--color-info)]' },
    { label: 'Disc', amount: a.discount, cls: 'text-[var(--color-warning)]' },
    { label: 'Unpaid', amount: a.credit, cls: 'text-[var(--color-danger)]' },
  ].filter(m => m.amount > 0)
}

function money(n, decimals = 2) {
  return (n || 0).toLocaleString('en-IN', { minimumFractionDigits: decimals, maximumFractionDigits: 2 })
}

function balance(n) {
  return `${money(Math.abs(n || 0))} ${n >= 0 ? 'DR' : 'CR'}`
}

function signClass(n) {
  return n >= 0 ? 'text-[var(--color-success)]' : 'text-[var(--color-danger)]'
}
</script>
