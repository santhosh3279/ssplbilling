<template>
  <div class="fixed inset-0 z-[200] flex items-center justify-center bg-black/50 p-4">
    <div class="flex max-h-[92vh] w-full max-w-6xl flex-col overflow-hidden rounded-2xl bg-[var(--color-surface)] text-[var(--color-text)] shadow-2xl">
      <header class="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--color-border)] px-5 py-3">
        <div class="min-w-0">
          <h2 class="truncate text-xl font-bold">{{ supplierName }}</h2>
          <p class="text-xs text-[var(--color-text-muted)]">Auto PO · {{ scopeLabel }}</p>
          <p class="mt-0.5 font-mono text-xs text-[var(--color-text-muted)]" data-testid="auto-po-forecast-formula">
            <template v-if="!formula">Forecast formula: reading…</template>
            <template v-else-if="!formula.safety_formula || !formula.min_order_formula">Forecast formula: not set (Stock Status Report → Suggest)</template>
            <template v-else>
              Safety = {{ formula.safety_formula }} · Min Ord = {{ formula.min_order_formula }} · Max = Safety + Min Ord
              <template v-if="formula.lead_time_days || formula.order_cycle_days"> · LT {{ formula.lead_time_days || 0 }}d · CYCLE {{ formula.order_cycle_days || 0 }}d</template>
            </template>
          </p>
        </div>
        <div class="flex items-center gap-4">
          <span v-if="forecastMsg" class="max-w-xs text-xs font-semibold" :class="forecastError ? 'text-[var(--color-danger)]' : 'text-[var(--color-success)]'">{{ forecastMsg }}</span>
          <button
            class="rounded-lg border border-[var(--color-border)] px-3 py-1.5 text-sm font-bold uppercase tracking-wider hover:bg-[var(--color-surface-raised)] disabled:opacity-50"
            :disabled="loading || forecasting || savingForecast || !rows.length"
            title="Re-run the supplier's Suggest formulas on current sales and preview Safety Stock, Min Order and Max Stock (shown in italics, nothing saved yet)"
            data-testid="auto-po-update-forecast"
            @click="updateForecast"
          >
            {{ forecasting ? 'Updating…' : 'Update Forecast' }}
          </button>
          <template v-if="preview">
            <button
              class="rounded-lg bg-[var(--color-success)] px-3 py-1.5 text-sm font-bold uppercase tracking-wider text-[var(--color-text-on-highlight)] hover:brightness-110 disabled:opacity-50"
              :disabled="savingForecast"
              title="Save the italic values to Safety Stock, Min Order Qty and Max Stock of every item"
              data-testid="auto-po-save-forecast"
              @click="saveForecast"
            >
              {{ savingForecast ? 'Saving…' : `Save Forecast (${preview.size})` }}
            </button>
            <button
              class="rounded-lg px-2 py-1.5 text-sm font-semibold text-[var(--color-text-muted)] hover:bg-[var(--color-surface-raised)] disabled:opacity-50"
              :disabled="savingForecast"
              title="Drop the previewed values"
              @click="discardForecast"
            >
              Discard
            </button>
          </template>
          <label class="flex cursor-pointer items-center gap-2 text-sm font-semibold">
            <input v-model="showZero" type="checkbox" class="h-4 w-4 accent-[var(--color-info)]" />
            Show 0 qty items ({{ zeroCount }})
          </label>
          <button class="rounded-lg px-2 py-1 font-semibold text-[var(--color-text-muted)] hover:bg-[var(--color-surface-raised)]" @click="emit('close')">✕</button>
        </div>
      </header>

      <div class="min-h-[12rem] flex-1 overflow-auto">
        <div v-if="loading" class="p-6 text-sm text-[var(--color-text-muted)] animate-pulse">Loading items…</div>
        <div v-else-if="error" class="p-6 text-sm font-semibold text-[var(--color-danger)]">{{ error }}</div>
        <div v-else-if="!visibleRows.length" class="p-6 text-sm text-[var(--color-text-muted)]">{{ emptyText }}</div>
        <table v-else class="w-full text-left">
          <thead class="sticky top-0 bg-[var(--color-surface-raised)] text-xs uppercase tracking-wider text-[var(--color-text-muted)]">
            <tr>
              <th class="px-3 py-2">#</th>
              <th class="px-3 py-2">Item</th>
              <th class="px-3 py-2 text-right">Stock</th>
              <th class="px-3 py-2 text-right">Safety</th>
              <th class="px-3 py-2 text-right">Max Stock</th>
              <th class="px-3 py-2 text-right">Min Order</th>
              <th class="w-40 px-3 py-2 text-right">Order Qty</th>
              <th class="px-3 py-2">UOM</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="(r, i) in visibleRows"
              :key="r.item_code"
              class="border-b border-[var(--color-border)]/50"
              :class="focusedCode === r.item_code
                ? 'bg-[var(--color-info)] text-[var(--color-text-on-highlight)]'
                : orderQty(r) > 0 ? '' : 'opacity-60'"
            >
              <td class="px-3 py-1.5 font-mono text-sm">{{ i + 1 }}</td>
              <td class="px-3 py-1.5">
                <div class="font-bold">{{ r.item_name }}</div>
                <div class="font-mono text-xs opacity-70">{{ r.item_code }}</div>
              </td>
              <td class="px-3 py-1.5 text-right font-mono">{{ fmt(r.stock) }}</td>
              <td class="px-3 py-1.5 text-right font-mono">
                {{ fmt(r.safety_stock) }}
                <span v-if="preview?.has(r.item_code)" class="ml-1 italic opacity-75">→ {{ fmt(preview.get(r.item_code).safety_stock) }}</span>
              </td>
              <td class="px-3 py-1.5 text-right font-mono">
                {{ fmt(r.max_stock) }}
                <span v-if="preview?.has(r.item_code)" class="ml-1 italic opacity-75">→ {{ fmt(preview.get(r.item_code).max_stock) }}</span>
              </td>
              <td class="px-3 py-1.5 text-right font-mono">
                {{ fmt(r.min_order_qty) }}
                <span v-if="preview?.has(r.item_code)" class="ml-1 italic opacity-75">→ {{ fmt(preview.get(r.item_code).min_order_qty) }}</span>
              </td>
              <td class="px-3 py-1.5">
                <input
                  :ref="el => { qtyInputs[i] = el }"
                  v-model="r.qty"
                  type="number"
                  min="0"
                  step="any"
                  class="w-full rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] px-2 py-1 text-right font-mono text-xl font-bold text-[var(--color-text)] outline-none"
                  @focus="focusedCode = r.item_code; $event.target.select()"
                  @blur="focusedCode = ''"
                  @keydown.enter.prevent="focusQty(i + 1)"
                  @keydown.down.prevent="focusQty(i + 1)"
                  @keydown.up.prevent="focusQty(i - 1)"
                />
              </td>
              <td class="px-3 py-1.5 text-sm">{{ r.uom }}</td>
            </tr>
          </tbody>
        </table>
      </div>

      <footer class="flex flex-wrap items-center justify-between gap-3 border-t border-[var(--color-border)] px-5 py-3">
        <span class="text-sm font-semibold">{{ orderRows.length }} item{{ orderRows.length === 1 ? '' : 's' }} to order</span>
        <div class="flex gap-3">
          <button class="rounded-lg bg-[var(--color-surface-raised)] px-5 py-2 text-sm font-bold uppercase tracking-wider hover:brightness-110" @click="emit('close')">Cancel (Esc)</button>
          <button
            class="rounded-lg bg-[var(--color-info)] px-8 py-2 text-sm font-bold uppercase tracking-wider text-[var(--color-text-on-highlight)] shadow-md hover:bg-[var(--color-info)]/80 active:scale-95 disabled:opacity-50"
            :disabled="loading || !orderRows.length"
            @click="generate"
          >
            Generate (F8)
          </button>
        </div>
      </footer>
    </div>

    <!-- Pack size and schemes of the highlighted row: this supplier's (or any supplier's) active schemes valid today -->
    <aside
      v-if="focusedRow && (focusedSchemes.length || focusedPack)"
      class="fixed bottom-6 right-6 z-[210] w-80 rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-4 text-[var(--color-text)] shadow-2xl"
      data-testid="auto-po-scheme-popup"
    >
      <p class="truncate font-bold">{{ focusedRow.item_name }}</p>
      <p v-if="focusedPack" class="mt-1 flex items-baseline justify-between gap-2" data-testid="auto-po-pack-size">
        <span class="text-xs font-bold uppercase tracking-wider text-[var(--color-text-muted)]">Pack Size</span>
        <span class="font-mono text-lg font-bold">{{ fmt(focusedPack) }} {{ focusedRow.uom }}</span>
      </p>
      <p v-if="focusedSchemes.length" class="mt-2 text-xs font-bold uppercase tracking-wider text-[var(--color-text-muted)]">Schemes</p>
      <ul v-if="focusedSchemes.length" class="mt-1 space-y-1.5">
        <li
          v-for="(s, k) in focusedSchemes"
          :key="k"
          class="rounded-lg px-2 py-1"
          :class="orderQty(focusedRow) >= s.min_qty ? 'bg-[var(--color-success)]/15' : 'bg-[var(--color-surface-raised)]'"
        >
          <div class="flex items-baseline justify-between gap-2">
            <span class="font-mono text-lg font-bold">{{ schemeLabel(s) }}</span>
            <span v-if="orderQty(focusedRow) >= s.min_qty" class="text-xs font-semibold text-[var(--color-success)]">earned</span>
          </div>
          <div class="text-xs text-[var(--color-text-muted)]">
            {{ s.supplier ? 'This supplier' : 'Any supplier' }}<template v-if="s.valid_to"> · till {{ s.valid_to }}</template>
            <template v-if="s.remarks"> · {{ s.remarks }}</template>
          </div>
        </li>
      </ul>
    </aside>
  </div>
</template>

<script setup>
import { ref, computed, nextTick, onMounted, onUnmounted } from 'vue'
import { frappeGet } from '../api.js'
import { refreshItemCache, lookupBillableItem } from '../services/itemCache.js'
import { useSubwindowWatcher } from '../services/shortcutManager'
import { reorderQty } from '../utils/reorderQty'
import { computeSupplierForecast, saveForecastValues } from '../utils/forecastUpdate'
import { schemeLabel } from '../utils/suggestFormula.js'
import { serverToday } from '../services/serverTime'

const props = defineProps({
  supplier: { type: String, required: true },
  supplierName: { type: String, default: '' },
})
// generate: [{ item_code, qty }] with every qty above 0
// forecast-updated: Save Forecast wrote Safety / Min Order / Max Stock to the Item master
const emit = defineEmits(['close', 'generate', 'forecast-updated'])

useSubwindowWatcher(computed(() => true))

const company = localStorage.getItem('wb-company') || ''
const storedWarehouse = localStorage.getItem('wb-warehouse') || ''
const warehouse = storedWarehouse === 'None' ? '' : storedWarehouse
const scopeLabel = [company, warehouse || 'All warehouses'].filter(Boolean).join(' · ')

const rows = ref([])
const loading = ref(true)
const error = ref('')
const showZero = ref(false)
const focusedCode = ref('')
const qtyInputs = []

const orderQty = r => Number(r.qty) || 0
const fmt = v => (Number(v) || 0).toLocaleString('en-IN', { maximumFractionDigits: 3 })

// Hidden by the suggested qty, so a row does not vanish while its qty is being cleared or typed;
// a qty typed on a 0 row keeps that row visible when the 0 rows are hidden again
const visibleRows = computed(() => rows.value.filter(r => showZero.value || r.suggested > 0 || orderQty(r) > 0))
const zeroCount = computed(() => rows.value.filter(r => !(r.suggested > 0)).length)
const orderRows = computed(() => rows.value.filter(r => orderQty(r) > 0))

// item_code → active schemes valid today that apply to this supplier (blank supplier = any), lowest slab first
const schemesByItem = ref({})
const focusedRow = computed(() => rows.value.find(r => r.item_code === focusedCode.value) || null)
const focusedSchemes = computed(() => (focusedRow.value && schemesByItem.value[focusedRow.value.item_code]) || [])
// item_code → Pack Size (custom_pack_size) of this supplier's items, only where set
const packByItem = ref({})
const focusedPack = computed(() => (focusedRow.value && packByItem.value[focusedRow.value.item_code]) || 0)

async function loadPackSizes() {
  try {
    const list = await frappeGet('frappe.client.get_list', {
      doctype: 'Item',
      fields: JSON.stringify(['name', 'custom_pack_size']),
      filters: JSON.stringify([['Item Supplier', 'supplier', '=', props.supplier], ['custom_pack_size', '>', 0]]),
      limit_page_length: 0,
    })
    packByItem.value = Object.fromEntries((list || []).map(i => [i.name, Number(i.custom_pack_size) || 0]))
  } catch {
    packByItem.value = {} // hint only
  }
}

async function loadSchemes(codes) {
  if (!codes.length) return
  try {
    const all = await frappeGet('ssplbilling.api.item_api.get_items_schemes', { item_codes: JSON.stringify(codes) })
    const today = serverToday()
    const out = {}
    for (const [code, list] of Object.entries(all || {})) {
      const valid = (list || [])
        .filter(s => s.active && (!s.supplier || s.supplier === props.supplier))
        .filter(s => (!s.valid_from || s.valid_from <= today) && (!s.valid_to || s.valid_to >= today))
        .sort((a, b) => a.min_qty - b.min_qty)
      if (valid.length) out[code] = valid
    }
    schemesByItem.value = out
  } catch {
    schemesByItem.value = {} // popup is a hint only; the order still works without it
  }
}

const emptyText = computed(() => {
  if (!rows.value.length) return 'No items are linked to this supplier.'
  if (!rows.value.some(r => r.safety_stock > 0 || r.max_stock > 0 || r.min_order_qty > 0)) {
    return 'None of these items has a Safety Stock, Max Stock or Min Order Qty set. Tick "Show 0 qty items" to enter quantities.'
  }
  return 'Nothing to order: stock is above the set levels. Tick "Show 0 qty items" to enter quantities.'
})

function stockOf(item) {
  if (warehouse) return Number(item.stock) || 0
  return (item.warehouse_stock || []).reduce((sum, w) => sum + (Number(w.qty) || 0), 0)
}

async function load() {
  try {
    const [codes] = await Promise.all([
      frappeGet('ssplbilling.api.purchase_order_api.get_supplier_items', { supplier: props.supplier }),
      refreshItemCache('Purchase', null, warehouse || 'None'),
    ])
    rows.value = (codes || [])
      .map(code => lookupBillableItem(code))
      .filter(Boolean)
      .map(item => {
        const stock = stockOf(item)
        const suggested = reorderQty({
          stock,
          safetyStock: item.safety_stock,
          maxStock: item.custom_max_stock,
          minOrderQty: item.min_order_qty,
        })
        return {
          item_code: item.item_code,
          item_name: item.item_name || item.item_code,
          uom: item.uom || 'Nos',
          stock,
          safety_stock: Number(item.safety_stock) || 0,
          max_stock: Number(item.custom_max_stock) || 0,
          min_order_qty: Number(item.min_order_qty) || 0,
          suggested,
          qty: suggested,
        }
      })
      .sort((a, b) => a.item_name.localeCompare(b.item_name))
    loadSchemes(rows.value.map(r => r.item_code))
    loadPackSizes()
  } catch (e) {
    error.value = e.message || 'Could not load items'
  } finally {
    loading.value = false
    nextTick(() => focusQty(0))
  }
}

// Update Forecast: previews fresh Safety / Min Order / Max Stock for the listed items (italics next to the
// current values); Save Forecast writes them to the Item master and re-suggests each row's qty (a qty the
// user typed is kept)
const forecasting = ref(false)
const savingForecast = ref(false)
// Map item_code → { safety_stock, min_order_qty, max_stock } from the last Update Forecast, not saved yet
const preview = ref(null)
// Supplier's saved Suggest formulas / LT / CYCLE, shown in the header (null while reading)
const formula = ref(null)

async function loadFormula() {
  try {
    formula.value = await frappeGet('ssplbilling.api.purchase_api.get_supplier_ordering_params', { supplier: props.supplier })
  } catch {
    formula.value = {}
  }
}
const forecastMsg = ref('')
const forecastError = ref(false)

async function updateForecast() {
  if (forecasting.value || savingForecast.value || loading.value) return
  forecasting.value = true
  forecastMsg.value = ''
  forecastError.value = false
  preview.value = null
  try {
    const { values, noSales, invalid, params } = await computeSupplierForecast(props.supplier, rows.value.map(r => r.item_code))
    formula.value = params
    const skipped = [noSales && `${noSales} without sales`, invalid && `${invalid} with no result`].filter(Boolean).join(', ')
    forecastError.value = !values.size
    forecastMsg.value = `Forecast for ${values.size} item${values.size === 1 ? '' : 's'}${skipped ? ` · skipped ${skipped}` : ''}${values.size ? ' · not saved' : ''}`
    if (values.size) preview.value = values
  } catch (e) {
    forecastError.value = true
    forecastMsg.value = e.message || 'Could not update the forecast'
  } finally {
    forecasting.value = false
  }
}

async function saveForecast() {
  const values = preview.value
  if (!values?.size || savingForecast.value) return
  savingForecast.value = true
  forecastError.value = false
  try {
    await saveForecastValues(values)
    for (const r of rows.value) {
      const v = values.get(r.item_code)
      if (!v) continue
      const typed = orderQty(r) !== r.suggested
      r.safety_stock = v.safety_stock
      r.max_stock = v.max_stock
      r.min_order_qty = v.min_order_qty
      r.suggested = reorderQty({ stock: r.stock, safetyStock: v.safety_stock, maxStock: v.max_stock, minOrderQty: v.min_order_qty })
      if (!typed) r.qty = r.suggested
    }
    preview.value = null
    forecastMsg.value = `Saved ${values.size} item${values.size === 1 ? '' : 's'}`
    // Item cache catches up first, so the page underneath re-reads the new levels
    await refreshItemCache('Purchase', null, warehouse || 'None', true).catch(() => {})
    emit('forecast-updated')
  } catch (e) {
    forecastError.value = true
    forecastMsg.value = e.message || 'Could not save the forecast'
  } finally {
    savingForecast.value = false
  }
}

function discardForecast() {
  preview.value = null
  forecastMsg.value = ''
  forecastError.value = false
}

function focusQty(i) {
  if (i >= 0 && i < visibleRows.value.length) qtyInputs[i]?.focus()
}

function generate() {
  if (loading.value || !orderRows.value.length) return
  emit('generate', orderRows.value.map(r => ({ item_code: r.item_code, qty: orderQty(r) })))
}

// Capture: the page underneath has its own F2 / F8 / Esc
function onKeydown(e) {
  if (!['F2', 'F8', 'Escape'].includes(e.key)) return
  e.preventDefault()
  e.stopImmediatePropagation()
  if (e.key === 'F8') generate()
  else if (e.key === 'Escape') emit('close')
}

onMounted(() => {
  document.activeElement?.blur()
  window.addEventListener('keydown', onKeydown, true)
  load()
  loadFormula()
})
onUnmounted(() => window.removeEventListener('keydown', onKeydown, true))
</script>
