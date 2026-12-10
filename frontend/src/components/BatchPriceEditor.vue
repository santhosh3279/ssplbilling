<template>
  <div v-if="data.is_batch" class="mt-6 rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-4 shadow-sm">
    <div class="mb-3 flex flex-wrap items-center justify-between gap-3">
      <div>
        <h3 class="text-lg font-bold uppercase tracking-wider text-[var(--color-text-muted)]">Batch Prices</h3>
        <p class="text-sm text-[var(--color-text-muted)]">
          Per {{ data.stock_uom }}. A blank cell means the batch sells at the normal price above. Clear a cell to remove its batch price.
        </p>
      </div>
      <div class="flex items-center gap-3">
        <select
          v-if="data.batches.length"
          v-model="selectedBatch"
          data-testid="plu-batch-select"
          class="cursor-pointer rounded-lg border border-[var(--color-border)] bg-[var(--color-surface-raised)] px-3 py-2 text-sm font-semibold text-[var(--color-text)] outline-none focus:bg-[var(--color-focus)] focus:text-[var(--color-text-on-focus)]"
          title="Show one batch's prices only"
        >
          <option value="">All Batches ({{ data.batches.length }})</option>
          <option v-for="b in data.batches" :key="b.batch_no" :value="b.batch_no">
            {{ b.batch_no }}{{ b.expiry_date ? ` · exp ${b.expiry_date}` : '' }} · {{ b.qty }}
          </option>
        </select>
        <span v-if="message" class="text-sm font-semibold" :class="messageError ? 'text-[var(--color-danger)]' : 'text-[var(--color-success)]'">{{ message }}</span>
        <button
          type="button"
          data-testid="plu-batch-prices-save"
          @click="save"
          :disabled="!dirtyRows.length || saving"
          class="rounded-lg bg-[var(--color-info)] px-5 py-2 text-sm font-bold text-[var(--color-text-on-highlight)] transition-all hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-40"
        >
          {{ saving ? 'Saving…' : `Save Batch Prices${dirtyRows.length ? ` (${dirtyRows.length})` : ''}` }}
        </button>
      </div>
    </div>

    <p v-if="loading" class="py-4 text-center text-sm text-[var(--color-text-muted)]">Loading batches…</p>
    <p v-else-if="!data.batches.length" class="py-4 text-center text-sm italic text-[var(--color-text-muted)]">No batches yet. Batches are created when stock is received.</p>
    <div v-else class="max-h-80 overflow-auto rounded-lg border border-[var(--color-border)] custom-scrollbar">
      <table class="w-full border-collapse text-left text-lg">
        <thead class="sticky top-0 z-10 bg-[var(--color-surface-raised)]">
          <tr class="text-sm font-bold uppercase text-[var(--color-text-muted)]">
            <th class="sticky left-0 bg-[var(--color-surface-raised)] px-3 py-2">Batch</th>
            <th class="px-3 py-2">Expiry</th>
            <th class="px-3 py-2 text-right">Stock</th>
            <th v-for="pl in data.price_lists" :key="pl.name" class="min-w-[140px] px-3 py-2 text-right" :title="pl.name">
              <div class="truncate">{{ pl.name }}</div>
              <div class="text-[11px] font-normal">{{ pl.selling ? 'Sell' : '' }}{{ pl.selling && pl.buying ? ' / ' : '' }}{{ pl.buying ? 'Buy' : '' }}</div>
            </th>
          </tr>
        </thead>
        <tbody class="divide-y divide-[var(--color-border)] font-mono">
          <tr v-for="b in visibleBatches" :key="b.batch_no">
            <td class="sticky left-0 bg-[var(--color-surface)] px-3 py-1.5 font-bold text-[var(--color-text)]">{{ b.batch_no }}</td>
            <td class="px-3 py-1.5 text-sm text-[var(--color-text-muted)]">{{ b.expiry_date || '—' }}</td>
            <td class="px-3 py-1.5 text-right text-[var(--color-text)]">{{ b.qty }}</td>
            <td v-for="pl in data.price_lists" :key="pl.name" class="px-2 py-1 text-right">
              <input
                v-model="draft[key(b.batch_no, pl.name)]"
                type="number"
                min="0"
                step="any"
                placeholder="normal"
                class="w-full rounded border bg-[var(--color-bg)] px-2 py-1 text-right text-lg text-[var(--color-text)] outline-none focus:border-[var(--color-info)]"
                :class="isDirty(b.batch_no, pl.name) ? 'border-[var(--color-warning)]' : 'border-[var(--color-border)]'"
              />
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { fetchBatchPrices, saveBatchPrices } from '../api.js'

const props = defineProps({
  itemCode: { type: String, default: '' },
})

const data = ref({ is_batch: 0, price_lists: [], batches: [] })
const draft = ref({})
const original = ref({})
const loading = ref(false)
const saving = ref(false)
const message = ref('')
const messageError = ref(false)

// Batch picked in the header dropdown; blank shows every batch
const selectedBatch = ref('')
const visibleBatches = computed(() =>
  selectedBatch.value ? data.value.batches.filter(b => b.batch_no === selectedBatch.value) : data.value.batches
)

const SEP = '\u0000'
const key = (batch, pl) => `${batch}${SEP}${pl}`
const norm = v => (v === '' || v == null ? 0 : Number(v))

function isDirty(batch, pl) {
  const k = key(batch, pl)
  return norm(draft.value[k]) !== norm(original.value[k])
}

const dirtyRows = computed(() => {
  const out = []
  for (const b of data.value.batches) {
    for (const pl of data.value.price_lists) {
      if (isDirty(b.batch_no, pl.name)) out.push({ batch_no: b.batch_no, price_list: pl.name, rate: norm(draft.value[key(b.batch_no, pl.name)]) })
    }
  }
  return out
})

async function load() {
  message.value = ''
  if (!props.itemCode) {
    data.value = { is_batch: 0, price_lists: [], batches: [] }
    return
  }
  loading.value = true
  try {
    const res = await fetchBatchPrices(props.itemCode)
    data.value = res || { is_batch: 0, price_lists: [], batches: [] }
    const vals = {}
    for (const b of data.value.batches) {
      for (const [pl, rate] of Object.entries(b.prices || {})) vals[key(b.batch_no, pl)] = rate
    }
    if (!data.value.batches.some(b => b.batch_no === selectedBatch.value)) selectedBatch.value = ''
    original.value = { ...vals }
    draft.value = { ...vals }
  } catch (e) {
    data.value = { is_batch: 0, price_lists: [], batches: [] }
  } finally {
    loading.value = false
  }
}

async function save() {
  const rows = dirtyRows.value
  if (!rows.length || saving.value) return
  if (rows.some(r => !(r.rate >= 0))) {
    message.value = 'Prices cannot be negative.'
    messageError.value = true
    return
  }
  saving.value = true
  message.value = ''
  try {
    const res = await saveBatchPrices(props.itemCode, rows)
    message.value = `Saved ${res?.changed ?? rows.length} batch price(s).`
    messageError.value = false
    await load()
    message.value = `Saved ${res?.changed ?? rows.length} batch price(s).`
  } catch (e) {
    message.value = e.message || 'Failed to save batch prices.'
    messageError.value = true
  } finally {
    saving.value = false
  }
}

watch(() => props.itemCode, load, { immediate: true })
</script>
