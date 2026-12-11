<template>
  <!-- Pick a Paytm Unknown Payment (static QR / soundbox / dashboard link) to pay an amount -->
  <div
    v-if="show"
    ref="rootEl"
    tabindex="-1"
    data-testid="paytm-unknown-picker"
    class="fixed inset-0 z-[210] flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm outline-none"
    @keydown="onKey"
  >
    <div class="w-full max-w-3xl bg-[var(--color-surface)] rounded-2xl shadow-2xl overflow-hidden border border-[var(--color-border)]">
      <div class="p-5 border-b border-[var(--color-border)] flex justify-between items-center">
        <div>
          <h3 class="text-sm font-bold uppercase tracking-widest text-[var(--color-text)]">Link Paytm Unknown Payment</h3>
          <p class="mt-1 text-xs font-bold text-[var(--color-text-muted)]">
            For {{ label }} ₹{{ fmt(amount) }} · same amount listed first
          </p>
        </div>
        <button @click="$emit('close')" class="text-[var(--color-text-muted)] hover:text-[var(--color-text)] transition-colors">
          <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M18 6 6 18"/><path d="m6 6 12 12"/></svg>
        </button>
      </div>
      <div class="flex flex-wrap items-center gap-2 border-b border-[var(--color-border)] p-3">
        <select
          v-model="posFilter"
          data-testid="paytm-unknown-pos"
          class="min-w-0 flex-1 rounded-lg border border-[var(--color-border)] bg-[var(--color-surface-raised)] px-3 py-1.5 text-sm font-bold text-[var(--color-text)] outline-none focus:bg-[var(--color-focus)] focus:text-[var(--color-text-on-focus)]"
        >
          <option value="">All POS IDs ({{ rows.length }})</option>
          <option v-for="p in posOptions" :key="p.id" :value="p.id">{{ posLabel(p.id) }} ({{ p.count }})</option>
        </select>
        <div class="flex items-center gap-1">
          <button
            @click="shiftDay(-1)"
            title="Previous day"
            class="rounded-md bg-[var(--color-surface-raised)] px-2.5 py-1.5 text-sm font-bold text-[var(--color-text)] hover:bg-[var(--color-midlight)]"
          >◀</button>
          <input
            type="date"
            :value="day"
            data-testid="paytm-unknown-date"
            @change="setDay($event.target.value)"
            class="rounded-lg border border-[var(--color-border)] bg-[var(--color-surface-raised)] px-3 py-1.5 text-center text-sm font-bold text-[var(--color-text)] outline-none focus:bg-[var(--color-focus)] focus:text-[var(--color-text-on-focus)]"
          />
          <button
            @click="shiftDay(1)"
            title="Next day"
            class="rounded-md bg-[var(--color-surface-raised)] px-2.5 py-1.5 text-sm font-bold text-[var(--color-text)] hover:bg-[var(--color-midlight)]"
          >▶</button>
          <button
            @click="setDay('')"
            title="Open payments of every day"
            class="rounded-md px-2.5 py-1.5 text-sm font-bold transition-all"
            :class="day ? 'bg-[var(--color-surface-raised)] text-[var(--color-text)] hover:bg-[var(--color-midlight)]' : 'bg-[var(--color-focus)] text-[var(--color-text-on-focus)]'"
          >All dates</button>
        </div>
      </div>
      <div class="max-h-[60vh] overflow-y-auto p-3 space-y-1.5">
        <div v-if="loading" class="p-6 text-center text-sm font-bold text-[var(--color-text-muted)]">Loading…</div>
        <div v-else-if="error" class="p-6 text-center text-sm font-bold text-[var(--color-danger)]">{{ error }}</div>
        <div v-else-if="!visible.length" class="p-6 text-center text-sm font-bold text-[var(--color-text-muted)]">
          No open Paytm unknown payments{{ day ? ` on ${formatDMY(day)}` : '' }}{{ posFilter ? ` for ${posLabel(posFilter)}` : '' }}.
        </div>
        <button
          v-for="(r, i) in visible"
          :key="r.name"
          :data-unknown-idx="i"
          :data-testid="`paytm-unknown-row-${r.name}`"
          :disabled="!r.verified"
          :title="r.verified ? '' : 'Not verified by Paytm: confirm it on the Paytm Unknown Payments page first'"
          class="w-full flex items-center gap-4 rounded-xl border px-4 py-2.5 text-left transition-all disabled:opacity-40 disabled:cursor-not-allowed"
          :class="i === idx
            ? 'bg-[var(--color-focus)]/25 border-[var(--color-focus)]'
            : 'bg-[var(--color-bg)] border-[var(--color-border)] hover:bg-[var(--color-surface-raised)]'"
          @mouseenter="idx = i"
          @click="pick(r)"
        >
          <div class="w-28 text-right font-mono text-lg font-black"
            :class="sameAmount(r) ? 'text-[var(--color-success)]' : 'text-[var(--color-text)]'">
            ₹{{ fmt(r.amount) }}
          </div>
          <div class="flex-1 min-w-0">
            <div class="text-sm font-bold text-[var(--color-text)] truncate">
              {{ r.pay_method || 'Paytm' }} · {{ r.rrn || r.paytm_txn_id || r.paytm_order_id || r.name }}
            </div>
            <div class="text-xs font-bold text-[var(--color-text-muted)] truncate">
              {{ fmtTime(r.received_at) }}<span v-if="r.pos_name || r.tid"> · {{ r.pos_name || r.tid }}</span>
            </div>
          </div>
          <span class="shrink-0 rounded-md px-2 py-0.5 text-[10px] font-black uppercase tracking-wider"
            :class="r.verified ? 'bg-[var(--color-success)]/20 text-[var(--color-success)]' : 'bg-[var(--color-danger)]/20 text-[var(--color-danger)]'">
            {{ r.verified ? 'Verified' : 'Not verified' }}
          </span>
        </button>
      </div>
      <div class="px-5 py-3 border-t border-[var(--color-border)] text-center text-[10px] uppercase tracking-widest text-[var(--color-text-muted)] font-bold">
        ↑ ↓ select · Enter link · Esc back
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, nextTick } from 'vue'
import { frappeGet } from '../api.js'
import { formatDMY } from '../utils/date'

// Lists open Paytm Unknown Payments (same amount first) and emits the verified one picked.
// The parent books it; this window only lists and picks. Filtered by POS ID (default the user's,
// wb-posid) and by the day received (default today; "All dates" clears it).
const props = defineProps({
  show: Boolean,
  // what is being paid, e.g. "UPI", and its amount: rows of this amount come first
  label: { type: String, default: '' },
  amount: { type: Number, default: 0 },
  // payment names not to offer, e.g. one already linked to another mode of the same bill
  exclude: { type: Array, default: () => [] },
})

const emit = defineEmits(['pick', 'close'])

const rootEl = ref(null)
const rows = ref([])
const loading = ref(false)
const error = ref('')
const idx = ref(0)

// Local YYYY-MM-DD (toISOString would shift to UTC)
const ymd = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
const day = ref('')

// pos_id: the machine the payment came through (by TID / order id); none for static QR etc.
const NO_POS = '__none__'
// POS ID assigned to this user (user defaults, synced to wb-posid), read each time the window opens
const myPos = ref('')
const posFilter = ref('')
const posNames = ref({})
const posLabel = (id) => (id === NO_POS ? 'No POS ID' : posNames.value[id] ? `${posNames.value[id]} (${id})` : id)
// the user's and the chosen POS ID stay listed (count 0) when they have no payments
const posOptions = computed(() => {
  const counts = {}
  for (const id of [myPos.value, posFilter.value]) if (id) counts[id] = 0
  for (const r of rows.value) {
    const id = r.pos_id || NO_POS
    counts[id] = (counts[id] || 0) + 1
  }
  return Object.keys(counts)
    .sort((a, b) => (a === NO_POS) - (b === NO_POS) || a.localeCompare(b))
    .map((id) => ({ id, count: counts[id] }))
})
const visible = computed(() => rows.value.filter((r) => !posFilter.value || (r.pos_id || NO_POS) === posFilter.value))

function firstVerified() {
  const first = visible.value.findIndex((r) => r.verified)
  idx.value = first === -1 ? 0 : first
}
watch(posFilter, () => {
  firstVerified()
  nextTick(() => rootEl.value?.focus())
})

function setDay(v) {
  day.value = v || ''
  load()
}

function shiftDay(days) {
  const [y, m, d] = (day.value || ymd(new Date())).split('-').map(Number)
  setDay(ymd(new Date(y, m - 1, d + days)))
}

function onKey(e) {
  if (e.key === 'Escape') {
    e.preventDefault()
    e.stopPropagation()
    emit('close')
    return
  }
  // the POS select and date input keep their own arrow / Enter keys
  if (['SELECT', 'INPUT'].includes(e.target?.tagName)) return
  if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
    e.preventDefault()
    move(e.key === 'ArrowDown' ? 1 : -1)
  } else if (e.key === 'Enter') {
    e.preventDefault()
    pick(visible.value[idx.value])
  }
}

function fmt(val) {
  return Number(val || 0).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}

function fmtTime(v) {
  if (!v) return ''
  const [d, t] = String(v).split(' ')
  return `${formatDMY(d)} ${(t || '').slice(0, 5)}`
}

function sameAmount(r) {
  return Math.abs(Number(r.amount) - props.amount) <= 0.01
}

async function load() {
  rows.value = []
  error.value = ''
  idx.value = 0
  loading.value = true
  nextTick(() => rootEl.value?.focus())
  try {
    const args = { status: 'Open', limit: 300 }
    if (day.value) args.date = day.value
    const res = await frappeGet('ssplbilling.api.paytm_unknown_api.get_unknown_payments', args)
    posNames.value = { ...posNames.value, ...(res?.pos_names || {}) }
    const list = (res?.rows || []).filter(r => !r.payment_entry && !props.exclude.includes(r.name))
    // same amount first, then newest; verified ahead of unverified within each
    list.sort((a, b) => (sameAmount(b) - sameAmount(a)) || (b.verified - a.verified))
    rows.value = list
    firstVerified()
  } catch (e) {
    error.value = e.message || 'Could not load Paytm unknown payments'
  } finally {
    loading.value = false
    nextTick(() => rootEl.value?.focus())
  }
}

function move(dir) {
  const list = visible.value
  if (!list.length) return
  let i = idx.value
  // step over unverified rows, which cannot be linked
  for (let n = 0; n < list.length; n++) {
    i = Math.min(Math.max(i + dir, 0), list.length - 1)
    if (list[i].verified) break
  }
  if (list[i].verified) idx.value = i
  nextTick(() => rootEl.value?.querySelector(`[data-unknown-idx="${idx.value}"]`)?.scrollIntoView({ block: 'nearest' }))
}

function pick(row) {
  if (row?.verified) emit('pick', row)
}

watch(() => props.show, (val) => {
  if (!val) return
  day.value = ymd(new Date())
  myPos.value = localStorage.getItem('wb-posid') || ''
  posFilter.value = myPos.value
  load()
}, { immediate: true })
</script>
