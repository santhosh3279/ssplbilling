<template>
  <!-- Item Scheme rows editor (Item form's Pack & Schemes tab, Stock Status Report's scheme editor).
       Rows are edited in place; Add / × change the v-model array. -->
  <div class="border border-[var(--color-border)] bg-[var(--color-surface)] shadow-sm">
    <table class="w-full border-collapse text-2xl">
      <thead>
        <tr class="divide-x divide-[var(--color-border)] border-b border-[var(--color-border)] bg-[var(--color-surface-raised)]">
          <th class="px-[10px] py-[5px] text-left font-bold uppercase text-[var(--color-text-muted)] w-20" title="Only active schemes are used">On</th>
          <th class="px-[10px] py-[5px] text-left font-bold uppercase text-[var(--color-text-muted)]" title="Blank = any supplier">Supplier</th>
          <th class="px-[10px] py-[5px] text-left font-bold uppercase text-[var(--color-text-muted)]">Type</th>
          <th class="px-[10px] py-[5px] text-left font-bold uppercase text-[var(--color-text-muted)] text-right" title="Buy at least this qty">Min Qty</th>
          <th class="px-[10px] py-[5px] text-left font-bold uppercase text-[var(--color-text-muted)] text-right" title="Free units, or the discount (% or amount)">Free / Disc</th>
          <th class="px-[10px] py-[5px] text-left font-bold uppercase text-[var(--color-text-muted)]">Valid From</th>
          <th class="px-[10px] py-[5px] text-left font-bold uppercase text-[var(--color-text-muted)]">Valid To</th>
          <th class="px-[10px] py-[5px] text-left font-bold uppercase text-[var(--color-text-muted)]">Remarks</th>
          <th class="w-16"></th>
        </tr>
      </thead>
      <tbody class="divide-y divide-[var(--color-border)]">
        <tr v-for="(row, idx) in rows" :key="idx" class="divide-x divide-[var(--color-border)] hover:bg-[var(--color-border)]/10 transition-colors" :class="row.active ? '' : 'opacity-60'">
          <td class="p-0 text-center">
            <input v-model="row.active" type="checkbox" :true-value="1" :false-value="0" class="h-6 w-6 accent-[var(--color-info)]" />
          </td>
          <td class="p-0">
            <select v-model="row.supplier" class="w-full bg-transparent px-[10px] py-[6px] text-2xl text-[var(--color-text)] outline-none focus:bg-[var(--color-info)]/10">
              <option value="">— Any supplier —</option>
              <option v-for="sup in supplierChoices" :key="sup" :value="sup">{{ sup }}</option>
            </select>
          </td>
          <td class="p-0">
            <select v-model="row.scheme_type" class="w-full bg-transparent px-[10px] py-[6px] text-2xl text-[var(--color-text)] outline-none focus:bg-[var(--color-info)]/10">
              <option v-for="t in SCHEME_TYPES" :key="t" :value="t">{{ t }}</option>
            </select>
          </td>
          <td class="p-0 w-36">
            <input v-model.number="row.min_qty" type="number" min="0" step="any" class="w-full bg-transparent px-[10px] py-[6px] text-2xl text-[var(--color-text)] outline-none focus:bg-[var(--color-info)]/10 text-right font-mono" placeholder="0" />
          </td>
          <td class="p-0 w-40">
            <input v-if="row.scheme_type === 'Free Qty'" v-model.number="row.free_qty" type="number" min="0" step="any" class="w-full bg-transparent px-[10px] py-[6px] text-2xl text-[var(--color-text)] outline-none focus:bg-[var(--color-info)]/10 text-right font-mono" placeholder="free" />
            <input v-else v-model.number="row.discount_value" type="number" min="0" step="any" class="w-full bg-transparent px-[10px] py-[6px] text-2xl text-[var(--color-text)] outline-none focus:bg-[var(--color-info)]/10 text-right font-mono" :placeholder="row.scheme_type === 'Discount %' ? '%' : '₹'" />
          </td>
          <td class="p-0">
            <input v-model="row.valid_from" type="date" class="w-full bg-transparent px-[10px] py-[6px] text-2xl text-[var(--color-text)] outline-none focus:bg-[var(--color-info)]/10" />
          </td>
          <td class="p-0">
            <input v-model="row.valid_to" type="date" class="w-full bg-transparent px-[10px] py-[6px] text-2xl text-[var(--color-text)] outline-none focus:bg-[var(--color-info)]/10" :class="row.valid_from && row.valid_to && row.valid_to < row.valid_from ? 'text-[var(--color-danger)]' : ''" />
          </td>
          <td class="p-0">
            <input v-model="row.remarks" type="text" class="w-full bg-transparent px-[10px] py-[6px] text-2xl text-[var(--color-text)] outline-none focus:bg-[var(--color-info)]/10" placeholder="Optional..." />
          </td>
          <td class="p-0 text-center">
            <button type="button" @click="rows.splice(idx, 1)" class="text-[var(--color-text-muted)] hover:text-[var(--color-danger)] transition-colors text-4xl font-bold leading-none w-full h-full py-[6px]">&times;</button>
          </td>
        </tr>
        <tr v-if="!rows.length">
          <td colspan="9" class="px-[10px] py-[12px] text-center text-2xl text-[var(--color-text-muted)] italic">
            No schemes
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const SCHEME_TYPES = ['Free Qty', 'Discount %', 'Discount Amount']

const rows = defineModel({ type: Array, default: () => [] })
const props = defineProps({
  // Suppliers offered besides "Any supplier"; any a row already names is added.
  suppliers: { type: Array, default: () => [] },
})

const supplierChoices = computed(() => [
  ...new Set([...props.suppliers, ...rows.value.map(r => r.supplier)].filter(Boolean)),
])

function addRow() {
  rows.value.push({
    active: 1, supplier: '', scheme_type: 'Free Qty', min_qty: '', free_qty: '', discount_value: '',
    valid_from: '', valid_to: '', remarks: '',
  })
}

defineExpose({ addRow })
</script>
