<template>
  <div class="flex h-screen flex-col text-[17.5px] bg-[var(--color-bg)] overflow-hidden text-[var(--color-text)]">
    <header class="shrink-0 flex flex-wrap items-center justify-between gap-3 border-b border-[var(--color-border)] bg-[var(--color-surface)] px-6 py-3">
      <div class="flex items-center gap-4">
        <button
          class="rounded-lg px-3 py-1.5 font-semibold text-[var(--color-text-muted)] hover:bg-[var(--color-surface-raised)] hover:text-[var(--color-text)] transition-colors"
          @click="router.push('/')"
        >
          &larr; Dashboard
        </button>
        <div>
          <h1 class="text-[22.5px] font-bold uppercase tracking-wider">AE Company</h1>
          <p class="text-[12.5px] text-[var(--color-text-muted)] uppercase tracking-widest font-medium">
            Mirror health · {{ config.alternative_company || 'Alternative Company not set' }}
          </p>
        </div>
      </div>
      <div class="flex flex-wrap items-end gap-3">
        <DateRangeShift v-model:from="fromDate" v-model:to="toDate" class="items-end gap-2" @shift="load">
          <label :class="labelCls">From<input v-model="fromDate" type="date" :class="dateCls" /></label>
          <label :class="labelCls">To<input v-model="toDate" type="date" :class="dateCls" /></label>
        </DateRangeShift>
        <button :class="[btnCls, 'h-10 bg-[var(--color-info)] text-[var(--color-text-on-highlight)]']" :disabled="loading" @click="load">
          {{ loading ? 'Checking…' : 'Check (F9)' }}
        </button>
      </div>
    </header>

    <nav class="shrink-0 flex gap-1 border-b border-[var(--color-border)] bg-[var(--color-surface)] px-3 pt-3">
      <button
        v-for="t in tabs"
        :key="t.key"
        class="flex items-center gap-2 rounded-t-lg px-4 py-2 font-bold uppercase tracking-wider transition-colors"
        :class="tab === t.key
          ? 'bg-[var(--color-info)] text-[var(--color-text-on-highlight)]'
          : 'text-[var(--color-text-muted)] hover:bg-[var(--color-surface-raised)] hover:text-[var(--color-text)]'"
        @click="tab = t.key"
      >
        {{ t.label }}
        <span v-if="t.count" class="rounded-full px-2 py-0.5 text-[12.5px] text-white" :class="t.warn ? 'bg-[var(--color-warning)]' : 'bg-[var(--color-danger)]'">{{ t.count }}</span>
      </button>
    </nav>

    <main class="flex-1 overflow-y-auto p-4">
      <div v-if="loadError" class="mb-4 rounded-xl bg-[var(--color-danger)]/15 p-4 font-semibold text-[var(--color-danger)]">{{ loadError }}</div>
      <div v-if="!loaded && loading" class="p-4 text-[var(--color-text-muted)] animate-pulse">Checking mirrors…</div>
      <div v-else-if="loaded && !config.alternative_company" class="mx-auto mt-16 max-w-lg text-center">
        <div class="text-6xl mb-3">🏢</div>
        <h2 class="text-[22.5px] font-bold">No Alternative Company set</h2>
        <p class="mt-1 text-[var(--color-text-muted)]">Set the Alternative Company and its series in Automatic Entries, then come back.</p>
      </div>

      <!-- OVERVIEW -->
      <section v-else-if="tab === 'overview' && loaded" class="space-y-5">
        <div class="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <button v-for="c in cards" :key="c.key" class="rounded-xl p-4 text-left shadow-sm transition hover:brightness-110" :class="c.cls" @click="c.tab && (tab = c.tab)">
            <div class="text-[12.5px] font-bold uppercase tracking-widest opacity-80">{{ c.label }}</div>
            <div class="mt-1 font-mono text-[32px] font-black leading-tight">{{ c.value }}</div>
            <div class="text-[15px] opacity-80">{{ c.sub }}</div>
          </button>
        </div>

        <div class="rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-4 shadow-sm">
          <h2 :class="sectionCls">{{ config.alternative_company }} · {{ formatDMY(audit.from_date) }} to {{ formatDMY(audit.to_date) }}</h2>
          <div class="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div v-for="t in altTotals" :key="t.label">
              <div class="text-[12.5px] font-bold uppercase tracking-wider text-[var(--color-text-muted)]">{{ t.label }}</div>
              <div class="font-mono text-[25px] font-bold">{{ money(t.value) }}</div>
            </div>
          </div>
        </div>

        <div class="rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-4 text-[15px] shadow-sm space-y-1">
          <h2 :class="sectionCls">Mirror setup (Automatic Entries)</h2>
          <div><b>Sales series:</b> {{ config.sales_series?.join(', ') || '—' }}</div>
          <div><b>Conversion series:</b> {{ config.conversion_series?.join(', ') || '—' }}</div>
          <div><b>Purchase series:</b> {{ config.purchase_series?.join(', ') || '—' }}</div>
          <div><b>Mandatory UPI/Card series:</b> {{ config.upi_series?.join(', ') || '—' }}</div>
          <div class="text-[var(--color-text-muted)]">
            Bills younger than {{ config.pending_minutes }} minutes are counted as pending, not missing. Totals may differ by up to {{ money(config.total_tolerance, 2) }} from tax rounding.
          </div>
        </div>
      </section>

      <!-- ERROR QUEUE -->
      <section v-else-if="tab === 'errors'" class="space-y-3">
        <div class="flex flex-wrap items-center gap-2">
          <button v-for="s in ['Open', 'Resolved', 'All']" :key="s" :class="chipCls(errorStatus === s)" @click="errorStatus = s; loadErrors()">{{ s }}</button>
          <span class="ml-2 text-[15px] text-[var(--color-text-muted)]">Retry works for bill errors only. Fix payment and e-Invoice errors by hand, then mark them resolved.</span>
        </div>
        <div v-if="!errors.length" class="p-6 text-center italic text-[var(--color-text-muted)]">No {{ errorStatus === 'All' ? '' : errorStatus.toLowerCase() }} mirror errors.</div>
        <div v-else class="overflow-x-auto rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] shadow-sm">
          <table class="w-full">
            <thead :class="theadCls">
              <tr>
                <th class="px-3 py-2 text-left">When</th>
                <th class="px-3 py-2 text-left">Stage</th>
                <th class="px-3 py-2 text-left">Source</th>
                <th class="px-3 py-2 text-left">Mirror</th>
                <th class="px-3 py-2 text-left">Error</th>
                <th class="px-3 py-2 text-right"></th>
              </tr>
            </thead>
            <tbody>
              <template v-for="e in errors" :key="e.name">
                <tr class="border-t border-[var(--color-border)]/50 align-top">
                  <td class="px-3 py-2 font-mono text-[15px] whitespace-nowrap">{{ formatDMYTime(e.creation) }}<div class="text-[12.5px] opacity-60">{{ e.user }}</div></td>
                  <td class="px-3 py-2"><span class="rounded-full px-2 py-0.5 text-[12.5px] font-bold" :class="e.status === 'Open' ? 'bg-[var(--color-danger)] text-white' : 'bg-[var(--color-surface-raised)]'">{{ e.stage }}</span></td>
                  <td class="px-3 py-2"><a :href="deskUrl(e.reference_doctype, e.reference_name)" target="_blank" :class="linkCls">{{ e.reference_name }}</a></td>
                  <td class="px-3 py-2 font-mono text-[15px]">{{ e.mirror_invoice || '—' }}</td>
                  <td class="px-3 py-2 text-[15px] max-w-xl">{{ e.error }}</td>
                  <td class="px-3 py-2">
                    <div class="flex justify-end gap-1.5">
                      <button v-if="e.status === 'Open' && RETRY_STAGES.includes(e.stage)" :class="[btnCls, 'bg-[var(--color-info)] text-[var(--color-text-on-highlight)]']" :disabled="busy" @click="retryError(e)">Retry</button>
                      <button :class="[btnCls, 'bg-[var(--color-surface-raised)]']" @click="toggleTraceback(e)">{{ tracebacks[e.name] !== undefined ? 'Hide' : 'Trace' }}</button>
                      <button v-if="e.status === 'Open'" :class="[btnCls, 'bg-[var(--color-success)] text-white']" :disabled="busy" @click="resolveError(e)">Resolved</button>
                    </div>
                  </td>
                </tr>
                <tr v-if="tracebacks[e.name] !== undefined">
                  <td colspan="6" class="px-3 pb-3">
                    <pre class="max-h-72 overflow-auto rounded-lg bg-[var(--color-surface-raised)] p-3 text-[12.5px]">{{ tracebacks[e.name] || 'Loading…' }}</pre>
                  </td>
                </tr>
              </template>
            </tbody>
          </table>
        </div>
      </section>

      <!-- MISSING MIRRORS -->
      <section v-else-if="tab === 'missing' && loaded" class="space-y-3">
        <div class="flex flex-wrap items-center gap-3">
          <p class="text-[15px] text-[var(--color-text-muted)]">Submitted bills in a mirror series with no live mirror in {{ config.alternative_company }}. Create makes the <code>&lt;name&gt;/</code> mirror and, for sales, its payments. A cancelled mirror is fixed in ERPNext.</p>
          <button v-if="creatable.length" :class="[btnCls, 'ml-auto bg-[var(--color-info)] text-[var(--color-text-on-highlight)]']" :disabled="busy" @click="createAll">
            {{ bulk ? `Creating ${bulk.done}/${bulk.total}…` : `Create all (${creatable.length})` }}
          </button>
        </div>
        <div v-if="!audit.missing.length" class="p-6 text-center font-semibold text-[var(--color-success)]">Every bill in the mirror series has its mirror. ✓</div>
        <PairTable v-else :rows="audit.missing" :show-mirror="false">
          <template #actions="{ row }">
            <button v-if="row.mirror" :class="[btnCls, 'bg-[var(--color-surface-raised)]']" title="Amend or replace the cancelled mirror in ERPNext" @click="openDesk(row.kind, row.mirror.name)">Open mirror</button>
            <button v-else :class="[btnCls, 'bg-[var(--color-info)] text-[var(--color-text-on-highlight)]']" :disabled="busy" @click="createMirror(row)">Create</button>
          </template>
        </PairTable>
      </section>

      <!-- MISMATCH AUDIT -->
      <section v-else-if="tab === 'mismatch' && loaded" class="space-y-6">
        <div>
          <h2 :class="[sectionCls, 'text-[var(--color-danger)]']">Orphan mirrors <span class="opacity-60">({{ audit.orphans.length }})</span></h2>
          <p class="mb-2 text-[15px] text-[var(--color-text-muted)]">A mirror still submitted though its source is cancelled or gone. Cancelling a bill does not cancel its mirror (only Modify Submitted does), so cancel these in ERPNext.</p>
          <div v-if="!audit.orphans.length" class="text-[15px] italic text-[var(--color-text-muted)]">None.</div>
          <PairTable v-else :rows="audit.orphans" />
        </div>
        <div>
          <h2 :class="[sectionCls, 'text-[var(--color-warning)]']">Values differ <span class="opacity-60">({{ audit.mismatches.length }})</span></h2>
          <p class="mb-2 text-[15px] text-[var(--color-text-muted)]">Party, date, quantity, supplier bill no or total (beyond {{ money(config.total_tolerance, 2) }}) differ between the bill and its mirror, or the mirror is still a draft.</p>
          <div v-if="!audit.mismatches.length" class="text-[15px] italic text-[var(--color-text-muted)]">None.</div>
          <PairTable v-else :rows="audit.mismatches" />
        </div>
        <div>
          <h2 :class="sectionCls">Outstanding differs · for info <span class="opacity-60">({{ audit.payment_gaps.length }})</span></h2>
          <p class="mb-2 text-[15px] text-[var(--color-text-muted)]">Sales pairs that match but whose balance due differs. Often expected: only payments through the Automatic Entries accounts are mirrored.</p>
          <div v-if="!audit.payment_gaps.length" class="text-[15px] italic text-[var(--color-text-muted)]">None.</div>
          <PairTable v-else :rows="audit.payment_gaps" />
        </div>
      </section>

      <!-- UPI / CARD CHECK -->
      <section v-else-if="tab === 'upi' && loaded" class="space-y-3">
        <p class="text-[15px] text-[var(--color-text-muted)]">
          Bills in the Mandatory UPI/Card series paid by UPI or card that have no linked mirror. Mirrors made from the cashier are named from a conversion series and keep no link to their bill,
          so a {{ config.alternative_company }} bill for the same customer and total is shown as a possible match. Check these; they are not counted as missing.
        </p>
        <div class="flex flex-wrap gap-2">
          <button v-for="f in UPI_FILTERS" :key="f.key" :class="chipCls(upiFilter === f.key)" @click="upiFilter = f.key">{{ f.label }} ({{ upiCount(f.key) }})</button>
        </div>
        <div v-if="!upiRows.length" class="p-6 text-center italic text-[var(--color-text-muted)]">Nothing to check.</div>
        <PairTable v-else :rows="upiRows" mirror-label="Possible match" show-upi>
          <template #actions="{ row }">
            <button v-if="!row.mirror" :class="[btnCls, 'bg-[var(--color-info)] text-[var(--color-text-on-highlight)]']" @click="mirrorInvoice = row.source.name">Mirror</button>
          </template>
        </PairTable>
      </section>
    </main>

    <BillMirrorCreator
      v-if="mirrorInvoice"
      :show="!!mirrorInvoice"
      :invoice-name="mirrorInvoice"
      @created="name => showToast(`Draft ${name} created in ${config.alternative_company}`)"
      @close="mirrorInvoice = ''; load()"
    />

    <div
      v-if="toast"
      class="fixed bottom-6 right-6 z-50 max-w-lg rounded-lg px-4 py-3 font-medium text-white shadow-lg"
      :class="toast.type === 'error' ? 'bg-[var(--color-danger)]' : 'bg-[var(--color-success)]'"
    >
      {{ toast.message }}
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted, defineComponent, h } from 'vue'
import { useRouter } from 'vue-router'
import { frappeGet, frappePost } from '../api.js'
import DateRangeShift from '../components/DateRangeShift.vue'
import BillMirrorCreator from '../components/BillMirrorCreator.vue'
import { serverToday } from '../services/serverTime'
import { useShortcuts } from '../services/shortcutManager'
import { formatDMY, formatDMYTime } from '../utils/date.js'

const router = useRouter()
const API = 'ssplbilling.api.ae_company_api'
const RETRY_STAGES = ['Mirror Bill', 'Purchase Mirror Bill']
const UPI_FILTERS = [
  { key: 'none', label: 'No mirror found' },
  { key: 'match', label: 'Possible match' },
  { key: 'all', label: 'All' },
]

const labelCls = 'flex flex-col gap-1 text-[12.5px] font-bold uppercase tracking-widest text-[var(--color-text-muted)]'
const dateCls = 'h-10 rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] px-3 font-mono text-[15px] font-bold text-[var(--color-text)] outline-none focus:border-[var(--color-info)]'
const btnCls = 'rounded-lg px-3 py-1.5 text-[15px] font-bold uppercase tracking-wider shadow-sm hover:brightness-110 active:scale-95 disabled:opacity-50'
const sectionCls = 'mb-1 text-[15px] font-bold uppercase tracking-widest'
const theadCls = 'bg-[var(--color-surface-raised)] text-[12.5px] uppercase tracking-wider text-[var(--color-text-muted)]'
const linkCls = 'font-mono text-[15px] font-bold text-[var(--color-info)] hover:underline'
// Selected = filled, never just an outline
const chipCls = on => [
  'rounded-lg px-3 py-1.5 text-[15px] font-bold transition-colors',
  on ? 'bg-[var(--color-info)] text-[var(--color-text-on-highlight)]' : 'bg-[var(--color-surface-raised)] text-[var(--color-text)] hover:brightness-110',
]

const today = serverToday()
const fromDate = ref(today.slice(0, 8) + '01')
const toDate = ref(today)
const tab = ref('overview')
const loading = ref(false)
const loaded = ref(false)
const loadError = ref('')
const busy = ref(false)
const bulk = ref(null)
const toast = ref(null)
const mirrorInvoice = ref('')
const upiFilter = ref('none')
const errorStatus = ref('Open')
const errors = ref([])
const tracebacks = reactive({})
const audit = ref({ overview: {}, config: {}, missing: [], mismatches: [], orphans: [], payment_gaps: [], upi: [] })
const config = computed(() => audit.value.config || {})

const money = (v, digits = 0) => (Number(v) || 0).toLocaleString('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: digits })
const deskUrl = (doctype, name) => `/app/${String(doctype || '').toLowerCase().replace(/ /g, '-')}/${encodeURIComponent(name)}`
const kindDoctype = kind => (kind === 'purchase' ? 'Purchase Invoice' : 'Sales Invoice')
const openDesk = (kind, name) => window.open(deskUrl(kindDoctype(kind), name), '_blank')
// A row whose mirror is cancelled cannot be re-created under the same name: fix it in ERPNext.
const creatable = computed(() => audit.value.missing.filter(r => !r.mirror))

function showToast(message, type = 'success') {
  toast.value = { message, type }
  setTimeout(() => { if (toast.value?.message === message) toast.value = null }, 4500)
}

const openErrors = computed(() => Object.values(audit.value.overview?.errors || {}).reduce((a, b) => a + b, 0))
const upiNone = computed(() => audit.value.upi.filter(r => !r.mirror).length)

const tabs = computed(() => [
  { key: 'overview', label: 'Overview' },
  { key: 'errors', label: 'Error Queue', count: openErrors.value },
  { key: 'missing', label: 'Missing Mirrors', count: audit.value.missing.length },
  { key: 'mismatch', label: 'Mismatch Audit', count: audit.value.orphans.length + audit.value.mismatches.length },
  { key: 'upi', label: 'UPI / Card Check', count: upiNone.value, warn: true },
])

function ratioCard(key, label, s, tabKey) {
  s = s || {}
  const bad = s.missing > 0
  return {
    key, label, tab: tabKey,
    value: `${s.mirrored || 0} / ${s.expected || 0}`,
    sub: [bad ? `${s.missing} missing` : 'all mirrored', s.pending ? `${s.pending} pending` : ''].filter(Boolean).join(' · '),
    cls: bad ? 'bg-[var(--color-danger)] text-white' : 'bg-[var(--color-surface)] border border-[var(--color-border)]',
  }
}

function countCard(key, label, value, sub, tabKey, badCls = 'bg-[var(--color-danger)] text-white') {
  return { key, label, value, sub, tab: tabKey, cls: value ? badCls : 'bg-[var(--color-surface)] border border-[var(--color-border)]' }
}

const cards = computed(() => {
  const o = audit.value.overview || {}
  const errorSub = Object.entries(o.errors || {}).map(([k, v]) => `${v} ${k}`).join(' · ') || 'none open'
  return [
    ratioCard('sales', 'Sales bills mirrored', o.sales, 'missing'),
    ratioCard('purchase', 'Purchase bills mirrored', o.purchase, 'missing'),
    countCard('errors', 'Open mirror errors', openErrors.value, errorSub, 'errors'),
    countCard('missing', 'Missing mirrors', audit.value.missing.length, 'bills with no live mirror', 'missing'),
    countCard('orphans', 'Orphan mirrors', audit.value.orphans.length, 'source cancelled or gone', 'mismatch'),
    countCard('mismatch', 'Pairs that differ', audit.value.mismatches.length, 'party, date, qty or total', 'mismatch', 'bg-[var(--color-warning)] text-white'),
    countCard('gaps', 'Outstanding differs', audit.value.payment_gaps.length, 'for info only', 'mismatch', 'bg-[var(--color-surface-raised)]'),
    countCard('upi', 'UPI / Card to check', upiNone.value, `${audit.value.upi.length - upiNone.value} have a possible match`, 'upi', 'bg-[var(--color-warning)] text-white'),
  ]
})

const altTotals = computed(() => {
  const t = audit.value.overview?.alt_totals || {}
  return [
    { label: 'Sales (submitted)', value: t.sales },
    { label: 'Purchase (submitted)', value: t.purchase },
    { label: 'Receipts', value: t.receipts },
  ]
})

const upiCount = key => (key === 'all' ? audit.value.upi.length : key === 'none' ? upiNone.value : audit.value.upi.length - upiNone.value)
const upiRows = computed(() => audit.value.upi.filter(r => upiFilter.value === 'all' || (upiFilter.value === 'none' ? !r.mirror : !!r.mirror)))

async function load() {
  if (!fromDate.value || !toDate.value) return
  loading.value = true
  loadError.value = ''
  try {
    const [data] = await Promise.all([
      frappeGet(`${API}.get_audit`, { from_date: fromDate.value, to_date: toDate.value }),
      loadErrors(),
    ])
    audit.value = data
    loaded.value = true
  } catch (e) {
    loadError.value = e.message || 'Could not check mirrors'
  } finally {
    loading.value = false
  }
}

async function loadErrors() {
  errors.value = (await frappeGet(`${API}.get_errors`, { status: errorStatus.value })) || []
}

async function toggleTraceback(e) {
  if (tracebacks[e.name] !== undefined) {
    delete tracebacks[e.name]
    return
  }
  tracebacks[e.name] = ''
  try {
    tracebacks[e.name] = (await frappeGet(`${API}.get_error_traceback`, { name: e.name })) || '(no traceback)'
  } catch (err) {
    tracebacks[e.name] = err.message
  }
}

function describeResult(res, source) {
  if (res?.status === 'created') {
    const note = res.payments_error ? ` — payments failed: ${res.payments_error}` : ''
    return { message: `Mirror ${res.invoice_name} created for ${source}${note}`, type: res.payments_error ? 'error' : 'success' }
  }
  if (res?.status === 'exists') return { message: `${source} already has mirror ${res.invoice_name}`, type: 'success' }
  if (res?.status === 'cancelled') return { message: `Mirror ${res.invoice_name} of ${source} is cancelled. Amend it in ERPNext.`, type: 'error' }
  if (res?.status === 'draft') return { message: `Mirror ${res.invoice_name} of ${source} is a draft. Submit it in ERPNext.`, type: 'error' }
  return { message: `${source} is not in a mirror series`, type: 'error' }
}

async function retryError(e) {
  busy.value = true
  try {
    const res = await frappePost(`${API}.retry_error`, { name: e.name }, { silent: true })
    const r = describeResult(res, e.reference_name)
    showToast(r.message, r.type)
    await load()
  } catch (err) {
    showToast(err.message || 'Retry failed', 'error')
  } finally {
    busy.value = false
  }
}

async function resolveError(e) {
  busy.value = true
  try {
    await frappePost(`${API}.resolve_error`, { name: e.name }, { silent: true })
    await load()
  } catch (err) {
    showToast(err.message || 'Could not mark resolved', 'error')
  } finally {
    busy.value = false
  }
}

function retryCall(row) {
  return row.kind === 'purchase'
    ? frappePost('ssplbilling.api.purchase_mirror_api.retry_purchase_mirror_bill', { invoice_name: row.source.name }, { silent: true })
    : frappePost('ssplbilling.api.automatic_entries_api.retry_mirror_bill', { sales_invoice_name: row.source.name }, { silent: true })
}

async function createMirror(row) {
  busy.value = true
  try {
    const r = describeResult(await retryCall(row), row.source.name)
    showToast(r.message, r.type)
    await load()
  } catch (err) {
    showToast(`${row.source.name}: ${err.message || 'mirror failed'}`, 'error')
  } finally {
    busy.value = false
  }
}

async function createAll() {
  const rows = [...creatable.value]
  if (!rows.length || !confirm(`Create mirrors for ${rows.length} bill(s) in ${config.value.alternative_company}?`)) return
  busy.value = true
  bulk.value = { done: 0, total: rows.length }
  const failed = []
  for (const row of rows) {
    try {
      const res = await retryCall(row)
      if (res?.status === 'not_configured') failed.push(`${row.source.name}: not in a mirror series`)
    } catch (err) {
      failed.push(`${row.source.name}: ${err.message || 'failed'}`)
    }
    bulk.value.done++
  }
  bulk.value = null
  busy.value = false
  showToast(failed.length ? `${failed.length} failed — ${failed[0]}` : `${rows.length} mirror(s) created`, failed.length ? 'error' : 'success')
  await load()
}

// Source / mirror pair table shared by every list on the page.
const PairTable = defineComponent({
  props: {
    rows: { type: Array, required: true },
    showMirror: { type: Boolean, default: true },
    mirrorLabel: { type: String, default: 'Mirror' },
    showUpi: { type: Boolean, default: false },
  },
  setup(props, { slots }) {
    const th = (text, right) => h('th', { class: `px-3 py-2 ${right ? 'text-right' : 'text-left'}` }, text)
    const doc = (row, d) => {
      if (!d) return h('span', { class: 'italic opacity-60' }, '—')
      return h('div', [
        h('a', { href: deskUrl(kindDoctype(row.kind), d.name), target: '_blank', class: linkCls }, d.name),
        h('div', { class: 'text-[12.5px] opacity-70' }, [
          d.docstatus === 2 ? 'Cancelled · ' : d.docstatus === 0 ? 'Draft · ' : '',
          formatDMY(d.posting_date),
          d.bill_no ? ` · bill ${d.bill_no}` : '',
        ].join('')),
      ])
    }
    const cell = (content, cls = '') => h('td', { class: `px-3 py-2 align-top ${cls}` }, content)
    const amount = (row, d, field = 'total') => {
      if (!d) return '—'
      const bad = field === 'total' ? row.diffs.includes('Total') : row.reason === 'Outstanding differs'
      return h('span', { class: `font-mono ${bad ? 'font-bold text-[var(--color-danger)]' : ''}` }, money(d[field], 2))
    }
    return () => h('div', { class: 'overflow-x-auto rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] shadow-sm' }, [
      h('table', { class: 'w-full text-[15px]' }, [
        h('thead', { class: theadCls }, h('tr', [
          th('Type'), th('Bill'), th('Party'), th('Total', true),
          props.showUpi ? th('UPI / Card', true) : null,
          props.showMirror ? th(props.mirrorLabel) : null,
          props.showMirror ? th('Mirror total', true) : null,
          th('Reason'), slots.actions ? th('') : null,
        ])),
        h('tbody', props.rows.map(row => {
          const party = row.source || row.mirror
          return h('tr', { key: `${row.kind}:${(row.source || row.mirror).name}`, class: 'border-t border-[var(--color-border)]/50' }, [
            cell(h('span', { class: 'rounded-full bg-[var(--color-surface-raised)] px-2 py-0.5 text-[12.5px] font-bold uppercase' }, row.kind === 'purchase' ? 'Purchase' : 'Sales')),
            cell(doc(row, row.source)),
            cell(h('div', [
              h('div', { class: `font-semibold ${row.diffs.includes('Party') ? 'text-[var(--color-danger)]' : ''}` }, party.party_name),
              row.diffs.includes('Party') && row.mirror && row.source ? h('div', { class: 'text-[12.5px] opacity-70' }, `mirror: ${row.mirror.party_name}`) : null,
            ])),
            cell(amount(row, row.source), 'text-right'),
            props.showUpi ? cell(h('span', { class: 'font-mono' }, `${money(row.upi, 2)} / ${money(row.card, 2)}`), 'text-right') : null,
            props.showMirror ? cell(doc(row, row.mirror)) : null,
            props.showMirror ? cell(amount(row, row.mirror), 'text-right') : null,
            cell(h('div', [
              h('div', { class: 'font-semibold' }, row.reason),
              row.reason === 'Outstanding differs'
                ? h('div', { class: 'text-[12.5px] opacity-70' }, `due ${money(row.source.outstanding, 2)} vs ${money(row.mirror.outstanding, 2)}`)
                : null,
              row.diffs.length
                ? h('div', { class: 'mt-1 flex flex-wrap gap-1' }, row.diffs.map(d => h('span', { class: 'rounded bg-[var(--color-warning)] px-1.5 py-0.5 text-[12.5px] font-bold text-white' }, d)))
                : null,
            ])),
            slots.actions ? cell(h('div', { class: 'flex justify-end' }, slots.actions({ row })), 'text-right') : null,
          ])
        })),
      ]),
    ])
  },
})

useShortcuts({
  ESCAPE: () => router.push('/'),
  F9: () => { if (!loading.value) load() },
})

onMounted(load)
</script>
