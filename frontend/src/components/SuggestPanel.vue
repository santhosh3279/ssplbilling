<template>
  <div class="fixed inset-0 z-[60] flex items-center justify-center bg-black/40" @mousedown.self="emit('close')">
    <div
      class="flex max-h-[92vh] w-[min(72rem,96vw)] flex-col overflow-hidden rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] shadow-2xl"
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

      <div class="grid flex-1 grid-cols-1 gap-5 overflow-y-auto px-5 py-4 lg:grid-cols-[1fr_32.5rem]">
        <!-- Formulas and options -->
        <div class="space-y-4">
          <div v-for="f in FORMULA_FIELDS" :key="f.key" class="space-y-1">
            <label class="block text-base font-semibold uppercase tracking-wider text-[var(--color-text-muted)]">{{ f.label }} =</label>
            <input
              :ref="el => (formulaInputs[f.key] = el)"
              v-model="settings[f.key]"
              type="text"
              spellcheck="false"
              autocomplete="off"
              :data-testid="`stock-suggest-${f.key}`"
              :placeholder="f.placeholder"
              class="w-full rounded-lg border bg-[var(--color-bg)] px-2 py-1.5 font-mono text-2xl text-[var(--color-text)] focus:outline-none"
              :class="compiled[f.key].error ? 'border-[var(--color-danger)]' : 'border-[var(--color-border)] focus:border-[var(--color-info)]'"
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
                class="rounded-md border px-2 py-0.5 text-base"
                :class="isPreset(f.key, p)
                  ? 'border-[var(--color-info)] bg-[var(--color-info)]/20 font-semibold text-[var(--color-text)]'
                  : 'border-[var(--color-border)] text-[var(--color-text-muted)] hover:bg-[var(--color-surface-raised)] hover:text-[var(--color-text)]'"
                :title="`${p.formula}\n${p.desc}${p.supplier ? '\n(needs exactly one supplier selected)' : ''}`"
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
            <div v-if="!supplierParams" class="text-lg text-[var(--color-text-muted)]">Reading lead time / order cycle…</div>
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
            Raise Min Ord to a scheme's min qty when that is at most {{ Math.round((SCHEME_STRETCH - 1) * 100) }}% more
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
              <span>Safety <b>{{ preview.values.safety_stock }}</b></span>
              <span>Min Ord <b>{{ preview.values.min_order_qty }}</b></span>
              <span>Max <b>{{ preview.values.max_stock }}</b></span>
              <span v-if="preview.scheme" class="font-sans text-lg text-[var(--color-success)]">scheme {{ schemeLabel(preview.scheme) }}</span>
            </div>
          </div>

          <p v-if="!visibleFields.length" class="text-lg text-[var(--color-danger)]">
            Safety Stock, Max Stock and Min Ord are all hidden: show at least one in Columns.
          </p>
          <p v-else-if="visibleFields.length < 3" class="text-base text-[var(--color-text-muted)]">
            Only the shown columns are filled: {{ visibleFields.map(f => FIELD_LABELS[f]).join(', ') }}.
          </p>
        </div>

        <!-- Legend -->
        <div>
          <div class="mb-1 text-base font-semibold uppercase tracking-wider text-[var(--color-text-muted)]">Variables (click to insert)</div>
          <table class="w-full border-collapse text-left">
            <tbody class="divide-y divide-[var(--color-border)]">
              <tr
                v-for="v in SUGGEST_VARIABLES"
                :key="v.name"
                class="cursor-pointer hover:bg-[var(--color-surface-raised)]"
                :title="v.desc(months)"
                @mousedown.prevent="insertVariable(v.name)"
              >
                <td class="py-1 pr-2 font-mono text-[1.40625rem] font-bold text-[var(--color-info)]">{{ v.name }}</td>
                <td class="py-1 pr-2">
                  <div class="text-xl text-[var(--color-text)]">{{ v.label }}</div>
                  <div class="text-[1.09375rem] text-[var(--color-text-muted)]">{{ v.desc(months) }}</div>
                </td>
                <td class="py-1 text-right font-mono text-[1.40625rem] tabular-nums text-[var(--color-text)]">
                  {{ previewRow ? fmt(variableValue(v, effectivePreviewRow, { supplier })) : '' }}
                </td>
              </tr>
            </tbody>
          </table>
          <p class="mt-2 text-sm text-[var(--color-text-muted)]">
            Use + − * / ( ), min(a, b), max(a, b), sqrt(a) and if(x, a, b) (a when x is above 0, else b).
            Examples: <span class="font-mono">HMS * 1.2</span>, <span class="font-mono">max(HWS * LT / 7, WAS)</span>,
            <span class="font-mono">if(SCHEME, SCHEME, HMS * 1.2)</span>. The last column shows the preview item's values.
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
  SUGGEST_VARIABLES, SCHEME_STRETCH, FORMULA_PRESETS, compileFormula, suggestRow, schemeLabel, usesScheme, variableValue
} from '../utils/suggestFormula.js'

const props = defineProps({
  itemCount: { type: Number, default: 0 },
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
  { key: 'safety', label: 'Safety Stock', placeholder: 'e.g. HWS * LT / 7' },
  { key: 'minOrd', label: 'Min Ord', placeholder: 'e.g. HMS * 1.2' },
]
const FIELD_LABELS = { safety_stock: 'Safety Stock', max_stock: 'Max Stock', min_order_qty: 'Min Ord' }
const ROUND_OPTIONS = [
  { value: 1, label: '1' },
  { value: 5, label: "5's" },
  { value: 10, label: "10's" },
  { value: 'pack', label: 'Pack size' },
]

// Formulas and options are remembered per browser.
const SETTINGS_KEY = 'wb-stock-suggest-settings'
const DEFAULTS = { safety: 'HWS', minOrd: 'HMS * 1.2', round: 1, useSchemes: true, skipNoSales: true }

function loadSettings() {
  try {
    const saved = JSON.parse(localStorage.getItem(SETTINGS_KEY) || '{}')
    const s = { ...DEFAULTS, ...(saved && typeof saved === 'object' ? saved : {}) }
    if (!ROUND_OPTIONS.some(o => o.value === s.round)) s.round = DEFAULTS.round
    return s
  } catch {
    return { ...DEFAULTS }
  }
}

const settings = ref(loadSettings())
watch(settings, v => localStorage.setItem(SETTINGS_KEY, JSON.stringify(v)), { deep: true })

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
  if (p) paramDraft.value = { lead_time_days: p.lead_time_days || 0, order_cycle_days: p.order_cycle_days || 0 }
}, { immediate: true })

function draftDays(key) {
  const n = Math.floor(Number(paramDraft.value[key]))
  return Number.isFinite(n) && n > 0 ? n : 0
}

const paramsDirty = computed(() => !!props.supplierParams &&
  PARAM_FIELDS.some(p => draftDays(p.key) !== (props.supplierParams[p.key] || 0)))

watch(paramDraft, () => { paramMsg.value = '' }, { deep: true })

async function saveParams() {
  if (!props.supplier || !paramsDirty.value || paramSaving.value) return true
  paramSaving.value = true
  paramError.value = false
  try {
    const saved = await frappePost('ssplbilling.api.purchase_api.set_supplier_ordering_params', {
      supplier: props.supplier,
      lead_time_days: draftDays('lead_time_days'),
      order_cycle_days: draftDays('order_cycle_days'),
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
  props.itemCount > 0 && props.visibleFields.length > 0 && !compiled.value.safety.error && !compiled.value.minOrd.error)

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

// The preview row with the drafted lead time / order cycle, so the preview follows unsaved edits.
const effectivePreviewRow = computed(() => {
  if (!props.previewRow || !props.supplier || !props.supplierParams) return props.previewRow
  return { ...props.previewRow, lead_time_days: draftDays('lead_time_days'), order_cycle_days: draftDays('order_cycle_days') }
})

const preview = computed(() => {
  if (!props.previewRow) return {}
  const err = compiled.value.safety.error || compiled.value.minOrd.error
  if (err) return { error: err }
  const res = suggestRow(effectivePreviewRow.value, options())
  if (res.skip === 'sales') return { skip: 'no sales' }
  if (res.skip === 'invalid') return { skip: 'formula gives no number (division by zero?)' }
  return res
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
