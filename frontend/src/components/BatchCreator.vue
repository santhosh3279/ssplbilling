<template>
  <div
    v-if="show"
    :class="layerClass"
    class="fixed inset-0 flex items-center justify-center bg-black/70 backdrop-blur-sm px-4"
  >
    <div class="w-[720px] max-w-[95vw] bg-[var(--color-bg)] border border-[var(--color-border)] rounded-2xl shadow-2xl overflow-hidden flex flex-col">
      <!-- Header -->
      <div class="px-[20px] py-[12px] bg-[var(--color-surface)] border-b border-[var(--color-border)] flex justify-between items-center">
        <div>
          <h3 class="text-4xl font-bold text-[var(--color-text)]">New Batch</h3>
          <p class="text-2xl text-[var(--color-text-muted)]">{{ itemCode }} — {{ itemName }}</p>
        </div>
        <button
          type="button"
          @click="$emit('close')"
          class="text-[var(--color-text-muted)] hover:text-[var(--color-text)] transition-colors px-[16px] py-[8px] hover:bg-[var(--color-surface-raised)] rounded-full text-4xl leading-none"
          aria-label="Close"
        >&times;</button>
      </div>

      <!-- Form -->
      <div class="px-[20px] py-[16px] space-y-[16px]">
        <!-- MRP mode: the MRP is asked instead of a Batch ID, which is made from it -->
        <div v-if="mrpMode" class="space-y-[4px]">
          <label class="text-2xl font-bold text-[var(--color-text-muted)] uppercase tracking-wider px-[20px]">MRP *</label>
          <input
            ref="mrpInput"
            v-model="form.prices[mrpPriceList]"
            type="number"
            min="0"
            step="any"
            data-testid="batch-creator-mrp"
            class="w-full rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] px-[20px] py-[12px] text-right font-mono text-3xl text-[var(--color-text)] outline-none focus:border-[var(--color-info)] transition-all"
            placeholder="Enter MRP..."
          />
          <p class="px-[20px] text-xl text-[var(--color-text-muted)]">
            Batch: <span class="font-mono">{{ batchLabel(mrpBatchId, itemCode) || '—' }}</span>
          </p>
          <p v-if="mrpIdTaken" class="px-[20px] text-xl font-bold text-[var(--color-danger)]">
            This batch already exists. Change the MRP or set an Expiry Date.
          </p>
        </div>

        <div v-else class="space-y-[4px]">
          <label class="text-2xl font-bold text-[var(--color-text-muted)] uppercase tracking-wider px-[20px]">
            Batch ID{{ createNewBatch ? '' : ' *' }}
          </label>
          <input
            ref="batchIdInput"
            v-model="form.batch_id"
            type="text"
            class="w-full rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] px-[20px] py-[12px] font-mono text-3xl text-[var(--color-text)] outline-none focus:border-[var(--color-info)] transition-all"
            :placeholder="createNewBatch ? 'Blank = next number from the series' : 'Enter batch number...'"
          />
        </div>

        <div class="grid grid-cols-2 gap-[16px]">
          <div class="space-y-[4px]">
            <label class="text-2xl font-bold text-[var(--color-text-muted)] uppercase tracking-wider px-[20px]">Mfg Date</label>
            <input
              v-model="form.manufacturing_date"
              type="date"
              class="w-full rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] px-[20px] py-[12px] text-3xl text-[var(--color-text)] outline-none focus:border-[var(--color-info)] transition-all"
            />
          </div>
          <div class="space-y-[4px]">
            <label class="text-2xl font-bold text-[var(--color-text-muted)] uppercase tracking-wider px-[20px]">Expiry Date</label>
            <input
              v-model="form.expiry_date"
              type="date"
              class="w-full rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] px-[20px] py-[12px] text-3xl text-[var(--color-text)] outline-none focus:border-[var(--color-info)] transition-all"
            />
            <p v-if="hasExpiryDate && shelfLifeInDays && !form.expiry_date" class="px-[20px] text-xl text-[var(--color-text-muted)]">
              Blank = Mfg Date + {{ shelfLifeInDays }} days
            </p>
          </div>
        </div>

        <div v-if="priceLists.length && !mrpMode" class="space-y-[4px]">
          <label class="text-2xl font-bold text-[var(--color-text-muted)] uppercase tracking-wider px-[20px]">Batch Selling Price</label>
          <div class="grid grid-cols-2 gap-[12px]">
            <label v-for="pl in priceLists" :key="pl" class="flex items-center gap-[10px] rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] px-[16px] py-[6px]">
              <span class="min-w-0 flex-1 truncate text-xl text-[var(--color-text-muted)]" :title="pl">{{ pl }}</span>
              <input
                v-model="form.prices[pl]"
                type="number"
                min="0"
                step="any"
                placeholder="normal"
                class="w-[140px] bg-transparent text-right font-mono text-2xl text-[var(--color-text)] outline-none"
              />
            </label>
          </div>
          <p class="px-[20px] text-xl text-[var(--color-text-muted)]">Blank = the item's normal price is used for this batch.</p>
        </div>

        <p v-if="supplier" class="px-[20px] text-xl text-[var(--color-text-muted)]">Supplier: {{ supplier }}</p>
        <p v-if="error" class="px-[20px] text-2xl font-bold text-[var(--color-danger)]">{{ error }}</p>
      </div>

      <!-- Footer -->
      <div class="px-[20px] py-[12px] bg-[var(--color-surface)] border-t border-[var(--color-border)] flex gap-[8px]">
        <button
          type="button"
          @click="$emit('close')"
          class="flex-1 rounded-xl py-[12px] text-2xl font-bold uppercase tracking-widest text-[var(--color-text-muted)] bg-[var(--color-surface-raised)] border border-[var(--color-border)] hover:bg-[var(--color-midlight)] transition-all active:scale-95"
        >Cancel</button>
        <button
          type="button"
          @click="save"
          :disabled="!canSave || isSaving"
          class="flex-[2] rounded-xl py-[12px] text-2xl font-bold uppercase tracking-widest text-[var(--color-text-on-highlight)] bg-[var(--color-info)] hover:bg-[var(--color-info)]/80 transition-all active:scale-95 disabled:opacity-50 disabled:pointer-events-none"
        >
          {{ isSaving ? 'Creating…' : 'Create Batch' }}
          <kbd class="ml-1 rounded border border-current px-1.5 py-0.5 font-mono text-xl opacity-70">Enter</kbd>
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, nextTick } from 'vue'
import { frappePost } from '../api.js'
import { useSubwindowWatcher } from '../services/shortcutManager'
import { serverToday } from '../services/serverTime'
import { mrpBatchId as makeMrpBatchId, batchLabel } from '../utils/batch'

const props = defineProps({
  show: Boolean,
  itemCode: { type: String, required: true },
  itemName: { type: String, default: '' },
  supplier: { type: String, default: '' },
  // Item settings: without auto-create the batch ID must be typed
  createNewBatch: { type: [Number, Boolean], default: 0 },
  hasExpiryDate: { type: [Number, Boolean], default: 0 },
  shelfLifeInDays: { type: Number, default: 0 },
  // Selling price lists this batch can get its own price in
  priceLists: { type: Array, default: () => [] },
  // Prices to start with, e.g. { MRP: 120 } when the batch exists because the MRP changed
  initialPrices: { type: Object, default: () => ({}) },
  // Batch ID to start with, e.g. MRP-120-<item> when the MRP changed
  initialBatchId: { type: String, default: '' },
  // Stacking layer, raised when opened over another sub-window
  layerClass: { type: String, default: 'z-[80]' },
  // Ask only the MRP (in this price list) instead of a Batch ID; the ID is always MRP-<mrp>[-<expiry>]-<item>,
  // even when the item numbers its batches itself
  mrpMode: { type: Boolean, default: false },
  mrpPriceList: { type: String, default: 'MRP' },
  // Batch IDs the item already has, so an MRP batch ID that exists is caught before saving
  existingIds: { type: Array, default: () => [] },
})

const emit = defineEmits(['close', 'created'])

useSubwindowWatcher(computed(() => props.show), {
  ESCAPE: () => emit('close'),
  ENTER: () => save(),
  END: () => save(),
})

const batchIdInput = ref(null)
const mrpInput = ref(null)
const form = ref({ batch_id: '', manufacturing_date: '', expiry_date: '', prices: {} })
const error = ref('')
const isSaving = ref(false)

const mrpRate = computed(() => Number(form.value.prices[props.mrpPriceList]) || 0)
const mrpBatchId = computed(() => makeMrpBatchId(mrpRate.value, form.value.expiry_date, props.itemCode))

const mrpIdTaken = computed(() => props.mrpMode && !!mrpBatchId.value && props.existingIds.includes(mrpBatchId.value))

const canSave = computed(() => props.mrpMode
  ? mrpRate.value > 0 && !mrpIdTaken.value
  : !!props.createNewBatch || !!form.value.batch_id.trim())

async function save() {
  if (!canSave.value || isSaving.value) return
  if (form.value.expiry_date && form.value.manufacturing_date && form.value.expiry_date < form.value.manufacturing_date) {
    error.value = 'Expiry Date is before Mfg Date'
    return
  }
  const prices = {}
  for (const [pl, v] of Object.entries(form.value.prices)) {
    const n = Number(v)
    if (v !== '' && v != null && !(n >= 0)) {
      error.value = `Enter a valid price for ${pl}`
      return
    }
    if (n > 0) prices[pl] = n
  }
  error.value = ''
  isSaving.value = true
  try {
    const batch = await frappePost('ssplbilling.api.batch_api.create_batch', {
      item_code: props.itemCode,
      batch_id: props.mrpMode ? mrpBatchId.value : form.value.batch_id.trim(),
      manufacturing_date: form.value.manufacturing_date,
      expiry_date: form.value.expiry_date,
      supplier: props.supplier,
      prices,
    }, { silent: true })
    emit('created', batch)
  } catch (e) {
    error.value = e.message || 'Failed to create batch'
  } finally {
    isSaving.value = false
  }
}

watch(() => props.show, (open) => {
  if (!open) return
  form.value = { batch_id: props.initialBatchId, manufacturing_date: serverToday(), expiry_date: '', prices: { ...props.initialPrices } }
  error.value = ''
  nextTick(() => {
    const el = props.mrpMode ? mrpInput.value : batchIdInput.value
    el?.focus()
    el?.select?.()
  })
}, { immediate: true })
</script>
