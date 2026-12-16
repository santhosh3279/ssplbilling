<template>
  <!-- Wraps a From/To pair: the arrow at each end moves both dates together by one day. -->
  <div class="flex">
    <button
      type="button"
      :disabled="!from || !to"
      title="Move both dates back one day"
      aria-label="Move both dates back one day"
      :class="buttonClass"
      @click="move(-1)"
    >
      <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="m11 17-5-5 5-5M18 17l-5-5 5-5" /></svg>
    </button>
    <slot />
    <button
      type="button"
      :disabled="!from || !to"
      title="Move both dates forward one day"
      aria-label="Move both dates forward one day"
      :class="buttonClass"
      @click="move(1)"
    >
      <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="m6 17 5-5-5-5M13 17l5-5-5-5" /></svg>
    </button>
  </div>
</template>

<script setup>
import { onBeforeUnmount } from 'vue'
import { addDaysISO } from '../services/serverTime'

// Both are YYYY-MM-DD
const from = defineModel('from', { type: String, default: '' })
const to = defineModel('to', { type: String, default: '' })

// Fired once the clicks settle, so stepping several days loads the page only once
const emit = defineEmits(['shift'])
const SETTLE_MS = 250

const buttonClass = 'flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-[var(--color-info)]/20 text-[var(--color-info)] transition hover:bg-[var(--color-info)] hover:text-[var(--color-text-on-highlight)] active:scale-95 disabled:pointer-events-none disabled:opacity-40'

let timer = null

function move(days) {
  if (!from.value || !to.value) return
  from.value = addDaysISO(from.value, days)
  to.value = addDaysISO(to.value, days)
  clearTimeout(timer)
  timer = setTimeout(() => emit('shift'), SETTLE_MS)
}

onBeforeUnmount(() => clearTimeout(timer))
</script>
