<template>
  <table class="w-full">
    <thead>
      <tr class="border-y border-[var(--color-text)] align-bottom">
        <th class="py-2 text-left">Particulars</th>
        <th v-for="heading in headings" :key="heading" class="w-60 py-2 pl-4 text-right">{{ heading }}<br /><span class="font-normal">Amount in ₹</span></th>
      </tr>
    </thead>
    <tbody>
      <template v-for="row in rows" :key="row.key">
        <tr v-if="row.type === 'part'"><td colspan="3" class="pt-6 font-bold uppercase">{{ row.label }}</td></tr>
        <tr v-else-if="row.type === 'heading'"><td colspan="3" class="pb-1 pt-5 font-bold">{{ row.label }}</td></tr>
        <template v-else-if="row.type === 'line'">
          <tr class="hover:bg-[var(--color-surface-raised)]">
            <td>
              <button v-if="row.accounts.length" type="button" class="w-full py-1.5 pl-5 text-left" :aria-expanded="!!open[row.key]" @click="open[row.key] = !open[row.key]">{{ row.label }} <span class="text-[var(--color-text-muted)]">{{ open[row.key] ? '▾' : '▸' }}</span></button>
              <span v-else class="block py-1.5 pl-5">{{ row.label }}</span>
            </td>
            <td class="amount">{{ formatAmount(row.current) }}</td>
            <td class="amount">{{ formatAmount(row.previous) }}</td>
          </tr>
          <template v-if="open[row.key]">
            <tr v-for="entry in row.accounts" :key="entry.account" class="bg-[var(--color-bg)] text-[13.75px]">
              <td><button type="button" class="w-full py-1 pl-10 text-left text-[var(--color-info)] underline" @click="emit('open-account', entry.account)">{{ entry.account }}</button></td>
              <td class="amount">{{ formatAmount(entry.current) }}</td>
              <td class="amount">{{ formatAmount(entry.previous) }}</td>
            </tr>
          </template>
        </template>
        <tr v-else class="font-bold">
          <td class="py-2">{{ row.label }}</td>
          <td v-for="period in ['current', 'previous']" :key="period" class="amount" :class="row.result && amountClass(row[period])">
            <span class="ruled" :class="{ double: row.type === 'grand' }">{{ formatAmount(row[period]) }}</span>
          </td>
        </tr>
      </template>
    </tbody>
  </table>
</template>

<script setup>
import { ref } from 'vue'

// Rows come from utils/financialStatements.js
defineProps({
  rows: { type: Array, required: true },
  headings: { type: Array, required: true },
  formatAmount: { type: Function, required: true },
  amountClass: { type: Function, required: true },
})
const emit = defineEmits(['open-account'])
const open = ref({})
</script>

<style scoped>
.amount {
  padding: 0.375rem 0 0.375rem 1rem;
  text-align: right;
  vertical-align: top;
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
}
/* Ruled totals, as in printed accounts */
.ruled {
  display: inline-block;
  min-width: 10rem;
  padding: 0.125rem 0;
  border-top: 1px solid var(--color-text);
}
.double {
  border-bottom: 3px double var(--color-text);
}
</style>
