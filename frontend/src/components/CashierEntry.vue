<template>
  <div
    class="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-[2px]"
  >
    <div class="flex h-[100dvh] w-full flex-col overflow-hidden md:block md:h-auto md:w-[800px] md:rounded-2xl bg-[var(--color-surface)] shadow-2xl border border-[var(--color-border)]">

      <!-- Header -->
      <div class="flex items-center justify-between shrink-0 border-b border-[var(--color-border)] px-3 pb-2 pt-[max(0.5rem,env(safe-area-inset-top))] md:pt-2">
        <div>
          <div class="text-xs font-bold uppercase tracking-widest md:text-[20px] text-[var(--color-text-muted)]">{{ title }}</div>
          <div class="text-xl font-bold md:text-3xl text-[var(--color-text)]">BOX Cash Entry</div>
        </div>
        <div class="flex shrink-0 items-center gap-3">
          <span v-if="form.time" class="font-mono text-base md:text-2xl text-[var(--color-text)]">{{ form.time }}</span>
          <button
            class="rounded-lg border border-[var(--color-border)] bg-[var(--color-surface-raised)] px-3 py-2 text-sm md:px-1.5 md:py-0.75 md:text-xl text-[var(--color-text)] transition hover:brightness-110 active:scale-95"
            @click="$emit('close')"
          >
            ✕ Close
          </button>
        </div>
      </div>

      <!-- Body -->
      <div class="min-h-0 flex-1 p-3 space-y-2.5 overflow-y-auto md:max-h-[80vh]">

        <!-- Row 1: Date (read-only) + Opening/Closing (read-only) -->
        <div class="grid grid-cols-1 gap-1.5 md:grid-cols-2 md:gap-2">
          <div class="flex items-center justify-between gap-2">
            <label class="text-xs font-bold uppercase tracking-wider md:text-[20px] text-[var(--color-text-muted)] w-20 shrink-0 md:w-[120px]">Date</label>
            <div class="min-w-0 flex-1 rounded-lg border border-[var(--color-border)] bg-[var(--color-surface-raised)]/50 px-1 py-0.5 text-base md:text-2xl text-[var(--color-text)] font-mono opacity-80 text-right">
              {{ displayDate }}
            </div>
          </div>
          <div class="flex items-center justify-between gap-2">
            <label class="text-xs font-bold uppercase tracking-wider md:text-[20px] text-[var(--color-text-muted)] w-20 shrink-0 md:w-[120px]">Type</label>
            <div class="min-w-0 flex-1 rounded-lg border border-[var(--color-border)] bg-[var(--color-surface-raised)]/50 px-1 py-0.5 text-base md:text-2xl text-[var(--color-text)] font-mono opacity-80 text-right">
              {{ form.opening_or_closing }}
            </div>
          </div>
        </div>

        <!-- Row 2: Cash Account + User -->
        <div class="grid grid-cols-1 gap-1.5 md:grid-cols-2 md:gap-2">
          <div class="flex items-center justify-between gap-2">
            <label class="text-xs font-bold uppercase tracking-wider md:text-[20px] text-[var(--color-text-muted)] w-20 shrink-0 md:w-[120px]">Account</label>
            <div class="min-w-0 flex-1 rounded-lg border border-[var(--color-border)] bg-[var(--color-surface-raised)]/50 px-1 py-0.5 text-base md:text-2xl font-mono truncate text-right"
                 :class="form.cash ? 'text-[var(--color-text)]' : 'text-[var(--color-text-muted)] italic'">
              {{ form.cash || (loadingSettings ? 'Loading…' : 'Not configured') }}
            </div>
          </div>
          <div class="flex items-center justify-between gap-2">
            <label class="text-xs font-bold uppercase tracking-wider md:text-[20px] text-[var(--color-text-muted)] w-20 shrink-0 md:w-[120px]">User</label>
            <div class="min-w-0 flex-1 rounded-lg border border-[var(--color-border)] bg-[var(--color-surface-raised)]/50 px-1 py-0.5 text-base md:text-2xl text-[var(--color-text)] font-mono truncate text-right" :title="form.user">
              {{ form.user }}
            </div>
          </div>
        </div>

        <!-- Row 3: Cash Ledger Balance (read-only) + Difference (computed) -->
        <div class="grid grid-cols-1 gap-1.5 md:grid-cols-2 md:gap-2">
          <div class="flex items-center justify-between gap-2">
            <label class="text-xs font-bold uppercase tracking-wider md:text-[20px] text-[var(--color-text-muted)] w-20 shrink-0 md:w-[120px]">Balance</label>
            <div class="min-w-0 flex-1 rounded-lg border border-[var(--color-border)] bg-[var(--color-surface-raised)]/50 px-1.5 py-0.5 text-base md:text-2xl font-mono text-right flex items-center justify-end gap-1.5"
                 :class="loadingBalance ? 'text-[var(--color-text-muted)] italic' : (ledgerBalance >= 0 ? 'text-[var(--color-success)]' : 'text-[var(--color-danger)]')">
              <span v-if="loadingBalance">Fetching…</span>
              <template v-else>
                <span>{{ Math.abs(ledgerBalance).toLocaleString('en-IN', { minimumFractionDigits: 2 }) }}</span>
                <span class="ml-0.5 text-xs md:text-[20px]">{{ ledgerBalance >= 0 ? 'DR' : 'CR' }}</span>
              </template>
            </div>
            <button
              v-if="canUpdateBalance"
              type="button"
              title="Recalculate the ledger balance at a selected time"
              class="shrink-0 rounded-lg bg-[var(--color-warning)]/20 px-3 py-2 text-sm font-bold text-[var(--color-warning)] transition hover:bg-[var(--color-warning)]/30 active:scale-95 md:py-1 md:text-lg"
              @click="showBalanceUpdate = true"
            >
              Update
            </button>
          </div>
          <div class="flex items-center justify-between gap-2">
            <label class="text-xs font-bold uppercase tracking-wider md:text-[20px] text-[var(--color-text-muted)] w-20 shrink-0 md:w-[120px]">Diff</label>
            <div class="min-w-0 flex-1 rounded-lg border border-[var(--color-border)] bg-[var(--color-surface-raised)]/50 px-1 py-0.5 text-base md:text-2xl font-mono text-right"
                 :class="difference >= 0 ? 'text-[var(--color-success)]' : 'text-[var(--color-danger)]'">
              {{ difference.toLocaleString('en-IN', { minimumFractionDigits: 2 }) }}
            </div>
          </div>
        </div>

        <!-- Locked status banner -->
        <div v-if="isLocked" class="rounded-xl bg-[var(--color-info)]/10 border border-[var(--color-info)]/30 p-4 text-center">
          <div class="text-sm font-black uppercase tracking-wider text-[var(--color-info)] mb-1">
            🔒 This session is locked
          </div>
          <div class="font-mono text-lg font-black text-[var(--color-text)]">
            Day Close has been finalized.
          </div>
        </div>

        <!-- Contra Entry status banner -->
        <div v-else-if="contraName" class="rounded-xl bg-[var(--color-success)]/10 border border-[var(--color-success)]/30 p-4 text-center">
          <div class="text-sm font-black uppercase tracking-wider text-[var(--color-success)] mb-1">
            ✓ Adjusted via Contra
          </div>
          <div class="font-mono text-2xl font-black text-[var(--color-text)]">
            {{ contraName }}
          </div>
        </div>

        <!-- Denomination Section -->
        <div>
          <div class="mb-1.5 text-xs font-bold uppercase tracking-wider md:text-[20px] text-[var(--color-text-muted)] border-t border-[var(--color-border)] pt-2">
            BOX Cash Denomination
          </div>
          <div class="grid grid-cols-1 gap-x-3 gap-y-3 md:grid-cols-[3fr_2fr] md:gap-y-1">
            <!-- Left column: denominations -->
            <div class="space-y-1">
              <div v-for="(d, i) in denominations" :key="d" class="flex items-center gap-1">
                <label class="w-9 shrink-0 text-right text-lg md:w-14 md:text-2xl font-semibold text-[var(--color-text)]">{{ d }}</label>
                <span class="text-[var(--color-text-muted)] text-xl">×</span>
                <!-- Addition box (UI only): "10+5-3" → count 12 -->
                <input
                  :ref="el => { if (el) addInputRefs[i] = el }"
                  v-model="addExpr[d]"
                  type="text"
                  :inputmode="isPhone ? 'tel' : 'numeric'"
                  placeholder="1+5-2…"
                  :disabled="!!contraName || isLocked"
                  class="min-w-0 flex-1 rounded-lg border border-[var(--color-border)] bg-[var(--color-surface-raised)] px-2 py-2 text-base font-mono md:px-0.5 md:py-0.5 md:text-xl text-[var(--color-text)] placeholder-[var(--color-text-muted)]/30 outline-none focus:border-[var(--color-info)] disabled:opacity-60 disabled:cursor-not-allowed"
                  @input="onAddExprInput(d)"
                  @keydown.enter.prevent="onAddEnter(i)"
                  @keydown.down.prevent="addInputRefs[i + 1]?.focus()"
                  @keydown.up.prevent="addInputRefs[i - 1]?.focus()"
                  @focus="caretToEnd($event.target)"
                />
                <span class="w-12 shrink-0 text-right text-base md:w-16 md:text-2xl font-semibold font-mono text-[var(--color-text)]">
                  = {{ form.denominations[d] || 0 }}
                </span>
                <span class="w-24 shrink-0 text-right text-sm md:w-32 md:text-xl text-[var(--color-text-muted)] font-mono">
                  {{ ((form.denominations[d] || 0) * d).toLocaleString('en-IN', { minimumFractionDigits: 2 }) }}
                </span>
              </div>
            </div>

            <!-- Right column: total -->
            <div class="flex flex-col items-center justify-center rounded-xl bg-[var(--color-surface-raised)]/30 border border-[var(--color-border)] p-2 gap-0.5">
              <div class="text-xs font-bold uppercase tracking-wider md:text-[20px] text-[var(--color-text-muted)]">BOX Total</div>
              <div class="text-4xl font-black md:text-6xl text-[var(--color-success)] font-mono">
                {{ total.toLocaleString('en-IN', { minimumFractionDigits: 2 }) }}
              </div>
            </div>
          </div>
        </div>

        <!-- Error -->
        <div v-if="saveError" class="rounded-lg bg-[var(--color-danger)]/10 border border-[var(--color-danger)]/30 px-2 py-1 text-xl text-[var(--color-danger)]">
          {{ saveError }}
        </div>
      </div>

      <!-- Footer -->
      <div class="flex shrink-0 items-center justify-between gap-2 border-t border-[var(--color-border)] px-3 pt-2 pb-[max(0.5rem,env(safe-area-inset-bottom))] md:pb-2 bg-[var(--color-surface-raised)]/10">
        <!-- Phone: the BOX Total block is below the fold, so keep the running total next to Save -->
        <div class="min-w-0 flex-1 md:hidden">
          <div class="text-xs text-[var(--color-text-muted)]">{{ isLocked ? '🔒 Locked' : contraName ? 'Adjusted' : savedName ? 'Saved total' : 'BOX Total' }}</div>
          <div class="truncate font-mono text-base font-bold text-[var(--color-success)]">{{ total.toLocaleString('en-IN', { minimumFractionDigits: 2 }) }}</div>
        </div>
        <div v-if="isLocked" class="hidden text-xl md:block text-[var(--color-info)] font-mono font-bold">🔒 Locked (Day Closed)</div>
        <div v-else-if="contraName" class="hidden text-xl md:block text-[var(--color-success)] font-mono font-bold">Adjusted via {{ contraName }}</div>
        <div v-else-if="savedName" class="hidden text-xl md:block text-[var(--color-success)] font-mono font-bold">Saved: {{ savedName }}</div>
        <div v-else class="hidden text-xl md:block text-[var(--color-text-muted)] font-medium">Fill denominations and save</div>
        <div class="flex shrink-0 gap-1.5">
          <button
            class="rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] px-4 py-2.5 text-base md:px-2 md:py-1 md:text-lg font-bold text-[var(--color-text)] hover:bg-[var(--color-surface-raised)] transition active:scale-95"
            @click="$emit('close')"
          >
            Cancel
          </button>
          <button
            class="rounded-lg bg-[var(--color-info)] px-5 py-2.5 text-base md:px-2.5 md:py-1 md:text-lg font-bold text-[var(--color-text-on-highlight)] hover:brightness-110 active:scale-95 transition disabled:opacity-50 disabled:active:scale-100"
            :disabled="saving || !form.cash || !!contraName || isLocked"
            @click="handleSave"
          >
            <span v-if="saving">Saving…</span>
            <span v-else>💾 Save</span>
          </button>
        </div>
      </div>
    </div>

    <!-- Mid-Day balance update: typed confirmation -->
    <CashierBalanceUpdateModal
      v-if="showBalanceUpdate"
      :session="form.opening_or_closing"
      :date="form.date"
      :user="form.user"
      @close="showBalanceUpdate = false"
      @saved="onBalanceUpdated"
    />
  </div>
</template>

<script setup>
import { reactive, ref, computed, onMounted, onUnmounted, watch, onBeforeUpdate, nextTick } from 'vue'
import { session } from '../session'
import { frappeGet, frappePost } from '../api.js'

import { formatDMY } from '../utils/date'
import { serverToday, serverNowTime } from '../services/serverTime'
import { isMobileDevice } from '../utils/device'
import { getFrappeSocket } from '../services/frappeSocket.js'
import CashierBalanceUpdateModal from './CashierBalanceUpdateModal.vue'
const props = defineProps({
  title: {
    type: String,
    default: 'Cashier Opening',
  },
  date: {
    type: String,
    default: () => serverToday(),
  },
})

const emit = defineEmits(['close', 'saved'])

// Phone 'numeric' keypads can lack + and -; the dial pad has at least +
const isPhone = isMobileDevice()

const denominations = [500, 200, 100, 50, 20, 10, 5, 2, 1]
const addInputRefs = ref([])
onBeforeUpdate(() => { addInputRefs.value = [] })

// UI-only addition boxes: "10+5-3" adds and takes away into the denomination count. Not saved.
// Spaces and commas between numbers count as plus.
const addExpr = reactive(Object.fromEntries(denominations.map(d => [d, ''])))

function onAddExprInput(d) {
  const terms = [...String(addExpr[d] || '').matchAll(/([+\-\s,]*)(\d+)/g)]
  if (!terms.length) {
    form.denominations[d] = null
    return
  }
  const sum = terms.reduce((s, [, signs, n]) => {
    const minus = (signs.match(/-/g) || []).length % 2 === 1
    return s + (minus ? -1 : 1) * parseInt(n, 10)
  }, 0)
  // A note count cannot go below zero
  form.denominations[d] = sum > 0 ? sum : null
}

// Moving into a box keeps what is there and puts the cursor after it, ready to type "+5" or "-2"
function caretToEnd(el) {
  const end = el.value.length
  el.setSelectionRange(end, end)
}

function onAddEnter(index) {
  if (index < denominations.length - 1) {
    addInputRefs.value[index + 1]?.focus()
  } else {
    handleSave()
  }
}


function formatDate(dateStr) {
  return formatDMY(dateStr, "")
}

// Saved time arrives as "9:05:00"; show it as "09:05"
function toHHMM(value) {
  const [h, m] = String(value || '').split(':')
  return h && m ? `${h.padStart(2, '0')}:${m.padStart(2, '0')}` : ''
}

function currentTime() {
  return serverNowTime().slice(0, 5)
}

const form = reactive({
  date: props.date,
  time: serverNowTime().slice(0, 5),
  opening_or_closing: 'Opening',
  cash: '',
  user: '',
  denominations: Object.fromEntries(denominations.map(d => [d, null])),
})

const displayDate = ref(formatDate(form.date))

watch(() => form.date, (newVal) => {
  displayDate.value = formatDate(newVal)
  fetchExistingRecord()
})

const loadingSettings = ref(false)
const loadingBalance = ref(false)
const ledgerBalance = ref(0)
const saving = ref(false)
const saveError = ref('')
const savedName = ref('')
const contraName = ref('')
const isLocked = ref(false)

const total = computed(() =>
  denominations.reduce((s, d) => s + (Number(form.denominations[d]) || 0) * d, 0),
)

const difference = computed(() => total.value - ledgerBalance.value)

// ── Load cash account and existing record ────────────────────────────────────
onMounted(async () => {
  form.user = localStorage.getItem('wb-inherited-user') || session.user.value || ''

  // Set opening_or_closing based on title
  const t = props.title || ''
  if (t.includes('Mid-Day-1') || t.includes('Mid Day 1')) {
    form.opening_or_closing = 'Mid-Day-1'
  } else if (t.includes('Mid-Day-2') || t.includes('Mid Day 2')) {
    form.opening_or_closing = 'Mid-Day-2'
  } else if (t.includes('Closing')) {
    form.opening_or_closing = 'Closing'
  } else {
    form.opening_or_closing = 'Opening'
  }

  // Use wb-cash — resolved GL account saved by GeneralSettings sync.
  // If it lacks the company tag (no " - "), fetch the full account name from ERPNext.
  let cashAccount = localStorage.getItem('wb-cash') || ''
  if (cashAccount && !cashAccount.includes(' - ')) {
    try {
      const res = await frappeGet('frappe.client.get_list', {
        doctype: 'Account',
        filters: JSON.stringify({ account_name: cashAccount, account_type: 'Cash', is_group: 0 }),
        fields: ['name'],
        limit_page_length: 1,
      })
      if (res?.[0]?.name) {
        cashAccount = res[0].name
        localStorage.setItem('wb-cash', cashAccount)
      }
    } catch (e) {
      console.warn('[CahierEntry] Could not resolve cash account with company tag:', e)
    }
  }
  form.cash = cashAccount

  await fetchExistingRecord()

  nextTick(() => {
    addInputRefs.value[0]?.focus()
  })
})

async function fetchExistingRecord() {
  try {
    const existing = await frappeGet('ssplbilling.api.cahierlog_api.get_cashier_opening', {
      date: form.date,
      user: form.user,
      opening_or_closing: form.opening_or_closing
    })
    denominations.forEach(d => { addExpr[d] = '' })

    // With no record the API returns an empty object, so test for a name
    if (existing?.name) {
      savedName.value = existing.name
      form.time = toHHMM(existing.time)
      // Always use wb-cash (resolved GL account) — never let the stored record override it
      form.cash = localStorage.getItem('wb-cash') || existing.cash || form.cash
      ledgerBalance.value = parseFloat(existing.cash_ledger_balance || 0)
      isLocked.value = existing.is_locked === 1
      
      // Load denominations
      denominations.forEach(d => {
        form.denominations[d] = existing[d] ? parseInt(existing[d]) : null
        // Seed the addition box with the saved count so it stays editable
        addExpr[d] = form.denominations[d] ? String(form.denominations[d]) : ''
      })
    } else {
      // No existing record: reset state
      savedName.value = ''
      form.time = currentTime()
      isLocked.value = false
      denominations.forEach(d => {
        form.denominations[d] = null
      })
    }
    await fetchContraEntry()

    // Opening and Closing follow the ledger until locked or adjusted.
    // A saved Mid-Day entry keeps the balance of its first save; the Update button recalculates it.
    const followsLedger = ['Opening', 'Closing'].includes(form.opening_or_closing)
    if (!existing?.name || (followsLedger && !isLocked.value && !contraName.value)) {
      await fetchLedgerBalance()
    }
  } catch (e) {
    console.warn('[CahierEntry] fetchExistingRecord failed:', e)
  }
}

async function fetchContraEntry() {
  if (!form.cash || !form.date) return
  try {
    const res = await frappeGet('ssplbilling.api.cahierlog_api.get_day_contras', {
      account: form.cash,
      date: form.date
    })
    contraName.value = res?.[form.opening_or_closing] || ''
  } catch (e) {
    console.warn('[CahierEntry] fetchContraEntry failed:', e)
  }
}

async function fetchLedgerBalance() {
  if (!form.cash) return
  loadingBalance.value = true
  try {
    const res = await frappeGet('ssplbilling.api.cahierlog_api.get_session_ledger_balance', {
      account: form.cash,
      date: form.date,
      opening_or_closing: form.opening_or_closing,
    })
    ledgerBalance.value = res.balance ?? 0
  } catch (e) {
    console.warn('[CahierEntry] get_session_ledger_balance failed:', e)
  } finally {
    loadingBalance.value = false
  }
}

// ── Update the balance of a saved Mid-Day entry ──────────────────────────────
const showBalanceUpdate = ref(false)
const canUpdateBalance = computed(() =>
  form.opening_or_closing.startsWith('Mid-Day')
  && !!savedName.value && !contraName.value && !isLocked.value && !saving.value,
)

// Only the balance and time are replaced, so counts typed but not saved yet stay in place
function onBalanceUpdated({ new_balance, time }) {
  showBalanceUpdate.value = false
  ledgerBalance.value = new_balance
  if (time) form.time = time
  emit('saved', { total: total.value, name: savedName.value })
}

// ── Live balance: an unsaved Mid-Day entry follows the ledger ────────────────
// A cash posting pushes ledger_balances; the timer covers a dropped socket.
const LIVE_REFRESH_MS = 15000
const isLive = computed(() =>
  form.opening_or_closing.startsWith('Mid-Day')
  && !savedName.value && !contraName.value && !isLocked.value && !saving.value,
)
let liveTimer = null
let liveSocket = null
let liveRequest = 0

async function refreshLive() {
  if (!isLive.value || !form.cash || document.hidden) return
  const request = ++liveRequest
  try {
    const res = await frappeGet('ssplbilling.api.cahierlog_api.get_session_ledger_balance', {
      account: form.cash,
      date: form.date,
      opening_or_closing: form.opening_or_closing,
    })
    // Drop the answer if a newer one is on its way or the entry was saved meanwhile
    if (request !== liveRequest || !isLive.value) return
    ledgerBalance.value = res.balance ?? 0
    form.time = currentTime()
  } catch (e) {
    console.warn('[CahierEntry] live balance refresh failed:', e)
  }
}

function onLedgerBalances(data) {
  if (data?.ledgers?.some(l => l.name === form.cash)) refreshLive()
}

onMounted(() => {
  liveSocket = getFrappeSocket()
  liveSocket?.on('ledger_balances', onLedgerBalances)
  liveTimer = setInterval(refreshLive, LIVE_REFRESH_MS)
  document.addEventListener('visibilitychange', refreshLive)
})

onUnmounted(() => {
  liveSocket?.off('ledger_balances', onLedgerBalances)
  clearInterval(liveTimer)
  document.removeEventListener('visibilitychange', refreshLive)
})

// ── Watch for type changes ──────────────────────────────────────────────────
watch(() => form.opening_or_closing, async () => {
  if (loadingSettings.value) return 
  await fetchExistingRecord()
})

// ── Save ─────────────────────────────────────────────────────────────────────
async function handleSave() {
  saveError.value = ''
  saving.value = true
  try {
    const d = form.denominations
    const res = await frappePost('ssplbilling.api.cahierlog_api.save_cashier_opening', {
      date: form.date,
      cash: form.cash,
      cash_ledger_balance: ledgerBalance.value,
      opening_or_closing: form.opening_or_closing,
      user: form.user,
      difference: difference.value,
      d500: d[500] || 0,
      d200: d[200] || 0,
      d100: d[100] || 0,
      d50:  d[50]  || 0,
      d20:  d[20]  || 0,
      d10:  d[10]  || 0,
      d5:   d[5]   || 0,
      d2:   d[2]   || 0,
      d1:   d[1]   || 0,
      total: total.value,
    })
    
    // Pull the value from response (ensure sync with doctype)
    savedName.value = res.name
    form.time = toHHMM(res.time)
    form.cash = res.cash
    ledgerBalance.value = parseFloat(res.cash_ledger_balance || 0)
    denominations.forEach(d => {
      form.denominations[d] = res[d] ? parseInt(res[d]) : null
    })
    
    emit('saved', { total: total.value, name: res.name })
    emit('close')
  } catch (e) {
    saveError.value = e.message || 'Save failed'
  } finally {
    saving.value = false
  }
}
</script>