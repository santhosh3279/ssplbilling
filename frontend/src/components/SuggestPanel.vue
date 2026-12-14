<template>
  <div class="fixed inset-0 z-[60] flex items-center justify-center bg-black/40" @mousedown.self="emit('close')">
    <div
      class="flex max-h-[92vh] w-[min(84rem,96vw)] flex-col overflow-hidden rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] shadow-2xl"
      data-testid="stock-suggest-panel"
      @keydown.esc.stop.prevent="emit('close')"
    >
      <!-- Header -->
      <div class="flex items-start justify-between border-b border-[var(--color-border)] px-5 py-3">
        <div>
          <h2 class="text-xl font-bold text-[var(--color-text)]">Suggest Order Quantities</h2>
          <p class="text-base text-[var(--color-text-muted)]">
            Fills {{ itemCount.toLocaleString('en-IN') }} item{{ itemCount === 1 ? '' : 's' }} as unsaved edits: review, then Save.
            <template v-if="supplier"> Supplier: <span class="font-semibold text-[var(--color-text)]">{{ supplierName }}</span></template>
          </p>
        </div>
        <button type="button" class="text-2xl leading-none text-[var(--color-text-muted)] hover:text-[var(--color-text)]" @click="emit('close')">✕</button>
      </div>

      <div class="grid min-h-0 flex-1 grid-cols-1 gap-5 overflow-y-auto px-5 py-4 lg:grid-cols-[1fr_44rem] lg:overflow-hidden">
        <!-- Formulas and options -->
        <div class="space-y-4 lg:min-h-0 lg:overflow-y-auto">
          <div v-for="f in FORMULA_FIELDS" :key="f.key" class="space-y-1">
            <label class="block text-base font-semibold uppercase tracking-wider text-[var(--color-text-muted)]">
              {{ f.label }} =
              <span v-if="lastField === f.key" class="ml-1 normal-case tracking-normal text-[var(--color-info)]">◂ variables insert here</span>
            </label>
            <input
              :ref="el => (formulaInputs[f.key] = el)"
              v-model="settings[f.key]"
              type="text"
              spellcheck="false"
              autocomplete="off"
              :data-testid="`stock-suggest-${f.key}`"
              :placeholder="f.placeholder"
              class="w-full rounded-lg border px-2 py-1.5 font-mono text-2xl text-[var(--color-text)] focus:outline-none"
              :class="[
                compiled[f.key].error ? 'border-[var(--color-danger)]' : 'border-[var(--color-border)] focus:border-[var(--color-info)]',
                lastField === f.key ? 'bg-[var(--color-info)]/15' : 'bg-[var(--color-bg)]',
              ]"
              @focus="lastField = f.key"
              @keydown.enter.prevent="apply"
            />
            <p v-if="compiled[f.key].error" class="text-base text-[var(--color-danger)]">{{ compiled[f.key].error }}</p>
            <!-- One-click formulas from inventory theory -->
            <div class="flex flex-wrap gap-1.5" :data-testid="`stock-suggest-presets-${f.key}`">
              <button
                v-for="p in FORMULA_PRESETS[f.key]"
                :key="p.name"
                type="button"
                class="rounded-md border px-2 py-0.5 text-base disabled:cursor-not-allowed disabled:opacity-40"
                :class="isPreset(f.key, p)
                  ? 'border-[var(--color-info)] bg-[var(--color-info)]/20 font-semibold text-[var(--color-text)]'
                  : 'border-[var(--color-border)] text-[var(--color-text-muted)] enabled:hover:bg-[var(--color-surface-raised)] enabled:hover:text-[var(--color-text)]'"
                :disabled="p.supplier && !supplier"
                :title="`${p.formula}\n${p.desc}${p.supplier ? (supplier ? '\n(uses the selected supplier\'s LT / CYCLE)' : '\n(needs exactly one supplier selected in the filter)') : ''}`"
                @click="usePreset(f.key, p)"
              >{{ p.name }}</button>
            </div>
            <p v-if="activePreset(f.key)" class="text-sm text-[var(--color-text-muted)]">{{ activePreset(f.key).desc }}</p>
          </div>

          <!-- Selected supplier's lead time / order cycle (LT / CYCLE): saved to the Supplier -->
          <div v-if="supplier" class="rounded-lg border border-[var(--color-border)] px-3 py-2" data-testid="stock-suggest-supplier-params">
            <div class="mb-1 text-base font-semibold uppercase tracking-wider text-[var(--color-text-muted)]">
              Supplier ordering: {{ supplierName || supplier }}
            </div>
            <div v-if="!supplierParams" class="text-lg text-[var(--color-text-muted)]">Reading lead time / order cycle / formulas…</div>
            <div v-else class="flex flex-wrap items-end gap-3">
              <label v-for="p in PARAM_FIELDS" :key="p.key" class="flex flex-col text-base text-[var(--color-text-muted)]">
                {{ p.label }} (days)
                <input
                  v-model.number="paramDraft[p.key]"
                  type="number"
                  min="0"
                  step="1"
                  :data-testid="`stock-suggest-${p.key}`"
                  class="w-28 rounded-lg border border-[var(--color-border)] bg-[var(--color-bg)] px-2 py-1 font-mono text-xl text-[var(--color-text)] focus:border-[var(--color-info)] focus:outline-none"
                  @keydown.enter.prevent.stop="saveParams"
                />
              </label>
              <button
                type="button"
                data-testid="stock-suggest-save-supplier"
                class="rounded-lg border border-[var(--color-info)] px-3 py-1 text-lg font-semibold text-[var(--color-text)] hover:bg-[var(--color-info)]/20 disabled:cursor-not-allowed disabled:opacity-50"
                :disabled="!paramsDirty || paramSaving"
                @click="saveParams"
              >{{ paramSaving ? 'Saving…' : 'Save to supplier' }}</button>
              <span v-if="paramMsg" class="text-base" :class="paramError ? 'text-[var(--color-danger)]' : 'text-[var(--color-success)]'">{{ paramMsg }}</span>
              <span v-else-if="paramsDirty" class="text-base text-[var(--color-text-muted)]">Unsaved: Apply saves it first</span>
            </div>
          </div>

          <div class="rounded-lg bg-[var(--color-surface-raised)] px-3 py-2 text-lg text-[var(--color-text)]">
            <span class="font-semibold uppercase tracking-wider text-[var(--color-text-muted)]">Max Stock =</span>
            <span class="font-mono"> Safety Stock + Min Ord</span>
          </div>

          <div class="space-y-1">
            <span class="block text-base font-semibold uppercase tracking-wider text-[var(--color-text-muted)]">Round up to</span>
            <div class="flex flex-wrap gap-2">
              <label
                v-for="opt in ROUND_OPTIONS"
                :key="opt.value"
                class="flex cursor-pointer items-center gap-2 rounded-lg border px-3 py-1 text-lg select-none"
                :class="settings.round === opt.value
                  ? 'border-[var(--color-info)] bg-[var(--color-info)]/20 font-semibold text-[var(--color-text)]'
                  : 'border-[var(--color-border)] text-[var(--color-text-muted)] hover:bg-[var(--color-surface-raised)]'"
              >
                <input v-model="settings.round" type="radio" name="suggest-round" :value="opt.value" class="sr-only" />
                {{ opt.label }}
              </label>
            </div>
          </div>

          <label
            class="flex items-center gap-3 text-lg text-[var(--color-text)] select-none"
            :class="formulaUsesScheme ? 'opacity-50' : 'cursor-pointer'"
            :title="formulaUsesScheme ? 'A formula uses SCHEME, so it decides how schemes count' : undefined"
          >
            <input v-model="settings.useSchemes" type="checkbox" class="h-5 w-5" :disabled="formulaUsesScheme" />
            Raise Min Ord to the next scheme slab (e.g. 20 with schemes 12 / 24 / 48 → 24)
            <span v-if="formulaUsesScheme" class="text-base text-[var(--color-text-muted)]">(off: formula uses SCHEME)</span>
          </label>
          <label class="flex cursor-pointer items-center gap-3 text-lg text-[var(--color-text)] select-none">
            <input v-model="settings.skipNoSales" type="checkbox" class="h-5 w-5" />
            Skip items with no sales (keep their current values)
          </label>

          <!-- Preview on the focused row -->
          <div v-if="previewRow" class="rounded-lg border border-[var(--color-border)] px-3 py-2" data-testid="stock-suggest-preview">
            <div class="text-base text-[var(--color-text-muted)]">
              Preview: <span class="font-semibold text-[var(--color-text)]">{{ previewRow.item_code }}</span> — {{ previewRow.item_name }}
            </div>
            <div v-if="preview.error" class="text-lg text-[var(--color-danger)]">{{ preview.error }}</div>
            <div v-else-if="preview.skip" class="text-lg text-[var(--color-text-muted)]">Skipped: {{ preview.skip }}</div>
            <div v-else class="flex flex-wrap gap-x-5 font-mono text-xl text-[var(--color-text)]">
              <span v-for="fld in previewFields" :key="fld" data-testid="stock-suggest-preview-value">
                <span class="font-sans">{{ SHORT_LABELS[fld] }}</span>
                <span class="text-[var(--color-text-muted)]"> {{ fmt(previewRow[fld]) }} → </span>
                <b :class="fmt(previewRow[fld]) === fmt(preview.values[fld]) ? '' : 'text-[var(--color-info)]'">{{ fmt(preview.values[fld]) }}</b>
              </span>
              <span v-if="preview.scheme" class="font-sans text-lg text-[var(--color-success)]">scheme {{ schemeLabel(preview.scheme) }}{{ preview.schemeMet ? ' (already earned)' : '' }}</span>
            </div>
          </div>

          <!-- What Apply will do across all the items -->
          <div
            v-if="summary"
            class="rounded-lg bg-[var(--color-surface-raised)] px-3 py-2 text-lg text-[var(--color-text)]"
            data-testid="stock-suggest-summary"
          >
            Apply will change <b>{{ summary.changed.toLocaleString('en-IN') }}</b>
            <span class="text-[var(--color-text-muted)]">
              · {{ summary.same.toLocaleString('en-IN') }} unchanged
              <template v-if="summary.noSales"> · skip {{ summary.noSales.toLocaleString('en-IN') }} with no sales</template>
            </span>
            <span v-if="summary.invalid" class="text-[var(--color-danger)]">
              · {{ summary.invalid.toLocaleString('en-IN') }} give no number (division by zero?)
            </span>
          </div>

          <p v-if="!visibleFields.length" class="text-lg text-[var(--color-danger)]">
            Safety Stock, Max Stock and Min Ord are all hidden: show at least one in Columns.
          </p>
          <p v-else-if="visibleFields.length < 3" class="text-base text-[var(--color-text-muted)]">
            Only the shown columns are filled: {{ visibleFields.map(f => FIELD_LABELS[f]).join(', ') }}.
          </p>
        </div>

        <!-- Legend: only the table scrolls (on wide screens) -->
        <div class="flex flex-col lg:min-h-0">
          <div class="mb-1 text-base font-semibold uppercase tracking-wider text-[var(--color-text-muted)]">
            Variables (click to insert into
            <span class="text-[var(--color-info)]">{{ FORMULA_FIELDS.find(f => f.key === lastField)?.label }}</span>)
          </div>
          <div class="lg:min-h-0 lg:flex-1 lg:overflow-y-auto" data-testid="stock-suggest-variables-scroll">
          <table class="w-full border-collapse border border-[var(--color-border)] text-left" data-testid="stock-suggest-variables">
            <thead class="sticky top-0 z-10 bg-[var(--color-surface-raised)] text-base font-semibold uppercase tracking-wider text-[var(--color-text-muted)]">
              <tr>
                <th class="border border-[var(--color-border)] px-2 py-1">Variable</th>
                <th class="border border-[var(--color-border)] px-2 py-1">Name</th>
                <th class="border border-[var(--color-border)] px-2 py-1">Description</th>
                <th class="border border-[var(--color-border)] px-2 py-1 text-right">Value</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="v in SUGGEST_VARIABLES"
                :key="v.name"
                class="cursor-pointer align-top hover:bg-[var(--color-surface-raised)]"
                :title="v.desc(months)"
                @mousedown.prevent="insertVariable(v.name)"
              >
                <td class="border border-[var(--color-border)] px-2 py-1 font-mono text-xl font-bold text-[var(--color-info)]">{{ v.name }}</td>
                <td class="border border-[var(--color-border)] px-2 py-1 text-lg text-[var(--color-text)]">{{ v.label }}</td>
                <td class="border border-[var(--color-border)] px-2 py-1 text-base text-[var(--color-text-muted)]">{{ v.desc(months) }}</td>
                <td class="border border-[var(--color-border)] px-2 py-1 text-right font-mono text-xl tabular-nums text-[var(--color-text)]">
                  {{ previewRow ? fmt(variableValue(v, effectivePreviewRow, { supplier })) : '' }}
                </td>
              </tr>
            </tbody>
          </table>
          </div>
          <p class="mt-2 text-sm text-[var(--color-text-muted)]">
            Use + − * / ( ), min(a, b), max(a, b), sqrt(a) and if(x, a, b) (a when x is above 0, else b).
            Examples: <span class="font-mono">HMS6 * 1.2</span>, <span class="font-mono">max(HWS12 * LT / 7, WAS1)</span>,
            <span class="font-mono">if(SCHEME, SCHEME, HMS6 * 1.2)</span>, <span class="font-mono">max(FCST, MAS3) * LT / 30</span>. The last column shows the preview item's values.
          </p>
        </div>
      </div>

      <!-- Footer -->
      <div class="flex items-center justify-end gap-3 border-t border-[var(--color-border)] px-5 py-3">
        <button
          type="button"
          class="rounded-lg px-4 py-2 text-lg text-[var(--color-text-muted)] hover:bg-[var(--color-surface-raised)] hover:text-[var(--color-text)]"
          @click="emit('close')"
        >Cancel</button>
        <button
          type="button"
          data-testid="stock-suggest-apply"
          class="rounded-lg bg-[var(--color-info)] px-5 py-2 text-lg font-semibold text-white hover:bg-[var(--color-info)]/80 disabled:cursor-not-allowed disabled:opacity-50"
          :disabled="!canApply || paramSaving"
          @click="apply"
        >Apply to {{ itemCount.toLocaleString('en-IN') }} item{{ itemCount === 1 ? '' : 's' }} <kbd class="ml-1 text-sm opacity-70">Enter</kbd></button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, nextTick } from 'vue'
import { frappePost } from '../api.js'
import {
  SUGGEST_VARIABLES, FORMULA_PRESETS, compileFormula, suggestRow, schemeLabel, usesScheme, variableValue
} from '../utils/suggestFormula.js'

const props = defineProps({
  itemCount: { type: Number, default: 0 },
  // The rows Apply fills, for the summary line.
  rows: { type: Array, default: () => [] },
  previewRow: { type: Object, default: null },
  avgMonths: { type: Number, default: 6 },
  weekMonths: { type: Number, default: 12 },
  // The one selected supplier ('' when none or several) and its lead time / order cycle (null while loading).
  supplier: { type: String, default: '' },
  supplierName: { type: String, default: '' },
  supplierParams: { type: Object, default: null },
  visibleFields: { type: Array, default: () => [] },
})
const emit = defineEmits(['close', 'apply', 'supplier-params'])

const FORMULA_FIELDS = [
  { key: 'safety', label: 'Safety Stock', placeholder: 'e.g. HWS12 * LT / 7' },
  { key: 'minOrd', label: 'Min Ord', placeholder: 'e.g. HMS6 * 1.2' },
]
const FIELD_LABELS = { safety_stock: 'Safety Stock', max_stock: 'Max Stock', min_order_qty: 'Min Ord' }
const SHORT_LABELS = { safety_stock: 'Safety', min_order_qty: 'Min Ord', max_stock: 'Max' }
const FIELD_ORDER = ['safety_stock', 'min_order_qty', 'max_stock']
const ROUND_OPTIONS = [
  { value: 1, label: '1' },
  { value: 5, label: "5's" },
  { value: 10, label: "10's" },
  { value: 'pack', label: 'Pack size' },
]

// Formulas are saved on the Supplier (filled in when its params arrive; these defaults until it has some).
// The other options are remembered per browser.
const SETTINGS_KEY = 'wb-stock-suggest-settings'
const OPTION_KEYS = ['round', 'useSchemes', 'skipNoSales']
const DEFAULTS = { safety: 'HWS12', minOrd: 'HMS6 * 1.2', round: 1, useSchemes: true, skipNoSales: true }

function loadSettings() {
  const s = { ...DEFAULTS }
  try {
    const saved = JSON.parse(localStorage.getItem(SETTINGS_KEY) || '{}')
    for (const k of OPTION_KEYS) if (saved && typeof saved === 'object' && k in saved) s[k] = saved[k]
    if (!ROUND_OPTIONS.some(o => o.value === s.round)) s.round = DEFAULTS.round
  } catch {
    // keep the defaults
  }
  return s
}

const settings = ref(loadSettings())
watch(settings, v => localStorage.setItem(SETTINGS_KEY,
  JSON.stringify(Object.fromEntries(OPTION_KEYS.map(k => [k, v[k]])))), { deep: true })

// Lead time / order cycle of the selected supplier, editable here. The draft drives the checks and the
// preview; Save (or Apply) writes it to the Supplier and the parent copies it onto the report rows.
const PARAM_FIELDS = [
  { key: 'lead_time_days', label: 'Lead Time' },
  { key: 'order_cycle_days', label: 'Order Cycle' },
]
const paramDraft = ref({ lead_time_days: 0, order_cycle_days: 0 })
const paramSaving = ref(false)
const paramMsg = ref('')
const paramError = ref(false)

watch(() => props.supplierParams, p => {
  if (!p) return
  paramDraft.value = { lead_time_days: p.lead_time_days || 0, order_cycle_days: p.order_cycle_days || 0 }
  settings.value.safety = p.safety_formula || DEFAULTS.safety
  settings.value.minOrd = p.min_order_formula || DEFAULTS.minOrd
}, { immediate: true })

const normFormula = f => String(f || '').trim().replace(/\s+/g, ' ')

function draftDays(key) {
  const n = Math.floor(Number(paramDraft.value[key]))
  return Number.isFinite(n) && n > 0 ? n : 0
}

// Days or formulas differ from what the Supplier has (a supplier with no formulas saved counts as changed).
const paramsDirty = computed(() => !!props.supplierParams && (
  PARAM_FIELDS.some(p => draftDays(p.key) !== (props.supplierParams[p.key] || 0))
  || normFormula(settings.value.safety) !== normFormula(props.supplierParams.safety_formula)
  || normFormula(settings.value.minOrd) !== normFormula(props.supplierParams.min_order_formula)))

watch(paramDraft, () => { paramMsg.value = '' }, { deep: true })
watch(() => [settings.value.safety, settings.value.minOrd], () => { paramMsg.value = '' })

async function saveParams() {
  if (!props.supplier || !paramsDirty.value || paramSaving.value) return true
  try {
    compileFormula(settings.value.safety)
    compileFormula(settings.value.minOrd)
  } catch {
    paramError.value = true
    paramMsg.value = 'Fix the formula before saving'
    return false
  }
  paramSaving.value = true
  paramError.value = false
  try {
    const saved = await frappePost('ssplbilling.api.purchase_api.set_supplier_ordering_params', {
      supplier: props.supplier,
      lead_time_days: draftDays('lead_time_days'),
      order_cycle_days: draftDays('order_cycle_days'),
      safety_formula: normFormula(settings.value.safety),
      min_order_formula: normFormula(settings.value.minOrd),
    })
    emit('supplier-params', saved)
    paramMsg.value = 'Saved'
    return true
  } catch {
    paramError.value = true
    paramMsg.value = 'Could not save the supplier'
    return false
  } finally {
    paramSaving.value = false
  }
}

const months = computed(() => ({ avgMonths: props.avgMonths, weekMonths: props.weekMonths }))
const SUPPLIER_VARS = new Set(SUGGEST_VARIABLES.filter(v => v.supplier).map(v => v.name))

function compileOne(src) {
  let c
  try {
    c = compileFormula(src)
  } catch (e) {
    return { error: e.message }
  }
  const needsSupplier = [...c.vars].filter(v => SUPPLIER_VARS.has(v))
  if (needsSupplier.length) {
    if (!props.supplier) return { error: `${needsSupplier.join(' / ')} needs exactly one supplier selected` }
    if (!props.supplierParams) return { error: 'Reading the supplier\'s lead time / order cycle…' }
    if (needsSupplier.includes('LT') && !draftDays('lead_time_days')) {
      return { error: `Enter Lead Time for supplier ${props.supplierName || props.supplier} above` }
    }
    if (needsSupplier.includes('CYCLE') && !draftDays('order_cycle_days')) {
      return { error: `Enter Order Cycle for supplier ${props.supplierName || props.supplier} above` }
    }
  }
  return { compiled: c }
}

const compiled = computed(() => ({
  safety: compileOne(settings.value.safety),
  minOrd: compileOne(settings.value.minOrd),
}))

const formulaUsesScheme = computed(() =>
  usesScheme({ safety: compiled.value.safety.compiled, minOrd: compiled.value.minOrd.compiled }))

const canApply = computed(() =>
  !!props.supplierParams && props.itemCount > 0 && props.visibleFields.length > 0 && !compiled.value.safety.error && !compiled.value.minOrd.error)

function options() {
  return {
    safety: compiled.value.safety.compiled,
    minOrd: compiled.value.minOrd.compiled,
    round: settings.value.round,
    useSchemes: settings.value.useSchemes,
    skipNoSales: settings.value.skipNoSales,
    supplier: props.supplier,
    text: { safety: settings.value.safety.trim(), minOrd: settings.value.minOrd.trim() },
  }
}

// A row with the drafted lead time / order cycle, so preview and summary follow unsaved edits
// (Apply saves the draft to the Supplier, and the parent copies it onto the rows, first).
function withDraft(row) {
  if (!row || !props.supplier || !props.supplierParams) return row
  return { ...row, lead_time_days: draftDays('lead_time_days'), order_cycle_days: draftDays('order_cycle_days') }
}
const effectivePreviewRow = computed(() => withDraft(props.previewRow))

const formulaError = computed(() => compiled.value.safety.error || compiled.value.minOrd.error)

const preview = computed(() => {
  if (!props.previewRow) return {}
  if (formulaError.value) return { error: formulaError.value }
  const res = suggestRow(effectivePreviewRow.value, options())
  if (res.skip === 'sales') return { skip: 'no sales' }
  if (res.skip === 'invalid') return { skip: 'formula gives no number (division by zero?)' }
  return res
})

// The fields shown as current → new: the ones Apply fills, or all three when none is shown.
const previewFields = computed(() => {
  const shown = FIELD_ORDER.filter(f => props.visibleFields.includes(f))
  return shown.length ? shown : FIELD_ORDER
})

// What Apply will do over every row: changed / unchanged (in the shown fields) / skipped.
const summary = computed(() => {
  if (formulaError.value || !props.rows.length || !props.visibleFields.length) return null
  const opts = options()
  const s = { changed: 0, same: 0, noSales: 0, invalid: 0 }
  for (const row of props.rows) {
    const res = suggestRow(withDraft(row), opts)
    if (res.skip === 'sales') s.noSales++
    else if (res.skip === 'invalid') s.invalid++
    else if (props.visibleFields.some(f => fmt(row[f]) !== fmt(res.values[f]))) s.changed++
    else s.same++
  }
  return s
})

function fmt(n) {
  return Number(Number(n || 0).toFixed(2))
}

// Inserts a variable at the caret of the formula last focused.
const formulaInputs = {}
const lastField = ref('safety')
function insertVariable(name) {
  const key = lastField.value
  const el = formulaInputs[key]
  const text = settings.value[key] || ''
  const start = el?.selectionStart ?? text.length
  const end = el?.selectionEnd ?? text.length
  const before = text.slice(0, start)
  const pad = before && !/[\s(+\-*/,]$/.test(before) ? ' ' : ''
  settings.value[key] = `${before}${pad}${name}${text.slice(end)}`
  nextTick(() => {
    if (!el) return
    const caret = start + pad.length + name.length
    el.focus()
    el.setSelectionRange(caret, caret)
  })
}

// Presets: compare without spaces or case, so a re-typed preset still counts as that preset.
const norm = t => String(t || '').replace(/\s+/g, '').toUpperCase()
function isPreset(key, p) {
  return norm(settings.value[key]) === norm(p.formula)
}
function activePreset(key) {
  return FORMULA_PRESETS[key].find(p => isPreset(key, p)) || null
}
function usePreset(key, p) {
  settings.value[key] = p.formula
  lastField.value = key
  nextTick(() => formulaInputs[key]?.focus())
}

async function apply() {
  if (!canApply.value || paramSaving.value) return
  if (paramsDirty.value && !(await saveParams())) return
  emit('apply', options())
}

onMounted(() => nextTick(() => formulaInputs.safety?.focus()))
</script>
