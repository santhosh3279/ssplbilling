<template>
  <div
    class="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-[2px]"
    @click.self="$emit('close')"
  >
    <div class="w-[540px] overflow-hidden rounded-2xl bg-slate-800 shadow-2xl border border-slate-600">

      <!-- Header -->
      <div class="flex items-center justify-between border-b border-slate-700 px-6 py-4">
        <div>
          <div class="text-[10px] font-bold uppercase tracking-widest text-slate-500">{{ title }}</div>
          <div class="text-base font-bold text-white">BOX Cash Entry</div>
        </div>
        <button
          class="rounded-lg border border-slate-600 bg-slate-700 px-3 py-1.5 text-xs text-slate-300 transition hover:bg-slate-600"
          @click="$emit('close')"
        >
          ✕ Close
        </button>
      </div>

      <!-- Body -->
      <div class="p-6 space-y-5 max-h-[80vh] overflow-y-auto">

        <!-- Row 1: Date (read-only) + Time + Opening/Closing (read-only) -->
        <div class="grid grid-cols-3 gap-4">
          <div>
            <label class="mb-1 block text-[10px] font-bold uppercase tracking-wider text-slate-500">Date</label>
            <div class="rounded-lg border border-slate-600 bg-slate-700/50 px-3 py-2 text-sm text-slate-300 font-mono">
              {{ form.date }}
            </div>
          </div>
          <div>
            <label class="mb-1 block text-[10px] font-bold uppercase tracking-wider text-slate-500">Time</label>
            <input
              v-model="form.time"
              type="time"
              class="w-full rounded-lg border border-slate-600 bg-slate-700 px-3 py-2 text-sm font-mono text-white outline-none [color-scheme:dark] focus:border-blue-500"
              @input="timeEdited = true"
            />
          </div>
          <div>
            <label class="mb-1 block text-[10px] font-bold uppercase tracking-wider text-slate-500">Opening or Closing</label>
            <div class="rounded-lg border border-slate-600 bg-slate-700/50 px-3 py-2 text-sm text-slate-300 font-mono">
              {{ form.opening_or_closing }}
            </div>
          </div>
        </div>

        <!-- Row 2: Cash Account (read-only) + User (read-only) -->
        <div class="grid grid-cols-2 gap-4">
          <div>
            <label class="mb-1 block text-[10px] font-bold uppercase tracking-wider text-slate-500">Cash Account</label>
            <div class="rounded-lg border border-slate-600 bg-slate-700/50 px-3 py-2 text-sm font-mono"
                 :class="form.cash ? 'text-slate-200' : 'text-slate-500 italic'">
              {{ form.cash || (loadingSettings ? 'Loading…' : 'Not configured') }}
            </div>
          </div>
          <div>
            <label class="mb-1 block text-[10px] font-bold uppercase tracking-wider text-slate-500">User</label>
            <div class="rounded-lg border border-slate-600 bg-slate-700/50 px-3 py-2 text-sm text-slate-300 font-mono">
              {{ form.user }}
            </div>
          </div>
        </div>

        <!-- Row 3: Cash Ledger Balance (editable/refreshable) + Difference (computed) -->
        <div class="grid grid-cols-2 gap-4">
          <div>
            <div class="flex items-center justify-between mb-1">
              <label class="text-[10px] font-bold uppercase tracking-wider text-slate-500">Cash Ledger Balance</label>
              <button 
                @click="fetchLedgerBalance"
                class="text-[10px] font-bold uppercase text-sky-400 hover:text-sky-300 transition-colors"
                title="Refresh from GL"
              >
                ↻ Refresh
              </button>
            </div>
            <div class="relative">
              <input
                v-model.number="ledgerBalance"
                type="number"
                class="w-full rounded-lg border border-slate-600 bg-slate-700/50 px-3 py-2 text-sm font-mono text-sky-300 outline-none focus:border-sky-500 transition-all"
                :class="loadingBalance ? 'opacity-50 italic' : ''"
                placeholder="0.00"
              />
              <div v-if="loadingBalance" class="absolute right-3 top-1/2 -translate-y-1/2">
                <div class="h-3 w-3 animate-spin rounded-full border border-sky-400 border-t-transparent"></div>
              </div>
            </div>
          </div>
          <div>
            <label class="mb-1 block text-[10px] font-bold uppercase tracking-wider text-slate-500">Difference</label>
            <div class="rounded-lg border border-slate-600 bg-slate-700/50 px-3 py-2 text-sm font-mono"
                 :class="difference >= 0 ? 'text-emerald-400' : 'text-red-400'">
              {{ difference.toLocaleString('en-IN', { minimumFractionDigits: 2 }) }}
            </div>
          </div>
        </div>

        <!-- Denomination Section -->
        <div>
          <div class="mb-3 text-[10px] font-bold uppercase tracking-wider text-slate-500 border-t border-slate-700 pt-4">
            BOX Cash Denomination
          </div>
          <div class="grid grid-cols-2 gap-x-6 gap-y-2">
            <!-- Left column: denominations -->
            <div class="space-y-2">
              <div v-for="d in denominations" :key="d" class="flex items-center gap-2">
                <label class="w-12 shrink-0 text-right text-sm font-semibold text-slate-300">{{ d }}</label>
                <span class="text-slate-500 text-xs">×</span>
                <input
                  v-model.number="form.denominations[d]"
                  type="number"
                  min="0"
                  placeholder="0"
                  class="w-full rounded-lg border border-slate-600 bg-slate-700 px-3 py-1.5 text-sm text-white placeholder-slate-500 outline-none focus:border-blue-500"
                />
                <span class="w-20 shrink-0 text-right text-xs text-slate-400 font-mono">
                  {{ ((form.denominations[d] || 0) * d).toLocaleString('en-IN', { minimumFractionDigits: 2 }) }}
                </span>
              </div>
            </div>

            <!-- Right column: total -->
            <div class="flex flex-col items-center justify-center rounded-xl bg-slate-700/50 border border-slate-600 p-4 gap-1">
              <div class="text-[10px] font-bold uppercase tracking-wider text-slate-500">BOX Total</div>
              <div class="text-3xl font-black text-emerald-400 font-mono">
                {{ total.toLocaleString('en-IN', { minimumFractionDigits: 2 }) }}
              </div>
            </div>
          </div>
        </div>

        <!-- Error -->
        <div v-if="saveError" class="rounded-lg bg-red-900/40 border border-red-700 px-4 py-2 text-sm text-red-300">
          {{ saveError }}
        </div>
      </div>

      <!-- Footer -->
      <div class="flex items-center justify-between border-t border-slate-700 px-6 py-4">
        <div v-if="savedName" class="text-xs text-emerald-400 font-mono">Saved: {{ savedName }}</div>
        <div v-else class="text-xs text-slate-600">Fill denominations and save</div>
        <div class="flex gap-3">
          <button
            class="rounded-lg border border-slate-600 px-4 py-2 text-sm text-slate-300 hover:bg-slate-700"
            @click="$emit('close')"
          >
            Cancel
          </button>
          <button
            class="rounded-lg bg-blue-600 px-5 py-2 text-sm font-semibold text-white hover:bg-blue-700 active:scale-95 transition disabled:opacity-50"
            :disabled="saving || !form.cash"
            @click="handleSave"
          >
            <span v-if="saving">Saving…</span>
            <span v-else>💾 Save</span>
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { reactive, ref, computed, onMounted, watch } from 'vue'
import { session } from '../session'
import { frappeGet, frappePost } from '../api.js'
import { serverNowTime } from '../services/serverTime'

const props = defineProps({
  title: {
    type: String,
    default: 'Cashier Opening',
  },
})

const emit = defineEmits(['close', 'saved'])

const denominations = [500, 200, 100, 50, 20, 10, 5, 2, 1]

// Saved time arrives as "9:05:00"; <input type="time"> needs "09:05"
function toTimeInput(value) {
  const [h, m] = String(value || '').split(':')
  return h && m ? `${h.padStart(2, '0')}:${m.padStart(2, '0')}` : ''
}

// Until the operator picks a time, a new entry is stamped with the moment it is saved
const timeEdited = ref(false)

function currentTime() {
  return serverNowTime().slice(0, 5)
}

const form = reactive({
  date: new Date().toLocaleDateString('en-CA'), // YYYY-MM-DD
  time: serverNowTime().slice(0, 5),
  opening_or_closing: 'Opening',
  cash: '',
  user: '',
  denominations: Object.fromEntries(denominations.map(d => [d, null])),
})

const loadingSettings = ref(true)
const loadingBalance = ref(false)
const ledgerBalance = ref(0)
const saving = ref(false)
const saveError = ref('')
const savedName = ref('')

const total = computed(() =>
  denominations.reduce((s, d) => s + (Number(form.denominations[d]) || 0) * d, 0),
)

const difference = computed(() => total.value - ledgerBalance.value)

// ── Load cash account and existing record ────────────────────────────────────
onMounted(async () => {
  form.user = session.user.value || ''
  // Set opening_or_closing based on title if appropriate
  if (props.title.includes('Closing')) {
    form.opening_or_closing = 'Closing'
  } else if (props.title.includes('Mid-Day')) {
    form.opening_or_closing = 'Mid-Day Closing'
  } else {
    form.opening_or_closing = 'Opening'
  }

  // 1. Try fetch from API to get most accurate current settings
  try {
    const data = await frappeGet('ssplbilling.api.dashboard_api.get_billing_settings')

    // Resolution priority matches Cashierpage: user default -> series default -> any
    const userDefaults = data.user_defaults || {}
    const defaultSeries = localStorage.getItem('wb-series') || ''
    const seriesConfig = (data.billing_series || []).find(s => s.series === defaultSeries)
      || (data.billing_series || [])[0]

    const cashAccount = userDefaults.cash
      || seriesConfig?.cash_account
      || (data.billing_series || []).map(s => s.cash_account).find(Boolean)
      || localStorage.getItem('wb-cash')
      || ''

    form.cash = cashAccount
    if (cashAccount) {
      localStorage.setItem('wb-cash', cashAccount)
    }

    // Always fetch record (which might overwrite balance) OR fetch live balance
    await fetchExistingRecord()
    
    // If fetchExistingRecord didn't find anything, it already calls fetchLedgerBalance.
    // But if we still have no balance and we HAVE a cash account, force a fetch.
    if (!savedName.value && form.cash) {
      await fetchLedgerBalance()
    }

  } catch (e) {
    console.warn('[CahierEntry] Initialization failed:', e)
    // Absolute last resort fallback to localStorage
    form.cash = localStorage.getItem('wb-cash') || ''
  } finally {
    loadingSettings.value = false
  }
})

async function fetchExistingRecord() {
  try {
    const existing = await frappeGet('ssplbilling.api.cahierlog_api.get_cashier_opening', {
      date: form.date,
      user: form.user,
      opening_or_closing: form.opening_or_closing
    })
    
    if (existing) {
      savedName.value = existing.name
      form.time = toTimeInput(existing.time)
      form.cash = existing.cash
      ledgerBalance.value = parseFloat(existing.cash_ledger_balance || 0)
      
      // Load denominations
      denominations.forEach(d => {
        form.denominations[d] = existing[d] ? parseInt(existing[d]) : null
      })
    } else {
      // Clear for new entry
      savedName.value = ''
      form.time = currentTime()
      timeEdited.value = false
      denominations.forEach(d => {
        form.denominations[d] = null
      })
      // Fetch live balance for the new type entry
      await fetchLedgerBalance()
    }
  } catch (e) {
    console.warn('[CahierEntry] fetchExistingRecord failed:', e)
  }
}

async function fetchLedgerBalance() {
  if (!form.cash) {
    ledgerBalance.value = 0
    return
  }
  loadingBalance.value = true
  try {
    const res = await frappeGet('ssplbilling.api.cahierlog_api.get_cash_ledger_balance', { account: form.cash })
    ledgerBalance.value = res.balance ?? 0
    
    if (res.error) {
      console.warn('[CahierEntry] Balance fetch error:', res.error)
    }
  } catch (e) {
    console.warn('[CahierEntry] get_cash_ledger_balance failed:', e)
    ledgerBalance.value = 0
  } finally {
    loadingBalance.value = false
  }
}

// ── Watchers ────────────────────────────────────────────────────────────────
watch(() => form.opening_or_closing, async () => {
  await fetchExistingRecord()
})

watch(() => form.cash, async (newCash) => {
  if (newCash && !savedName.value) {
    await fetchLedgerBalance()
  }
})

// ── Save ─────────────────────────────────────────────────────────────────────
async function handleSave() {
  saveError.value = ''
  saving.value = true
  if (!savedName.value && !timeEdited.value) form.time = currentTime()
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
      time: form.time,
    })
    
    // Pull the value from response (ensure sync with doctype)
    savedName.value = res.name
    form.time = toTimeInput(res.time)
    form.cash = res.cash
    ledgerBalance.value = parseFloat(res.cash_ledger_balance || 0)
    denominations.forEach(d => {
      form.denominations[d] = res[d] ? parseInt(res[d]) : null
    })
    
    emit('saved', { total: total.value, name: res.name })
  } catch (e) {
    saveError.value = e.message || 'Save failed'
  } finally {
    saving.value = false
  }
}
</script>
