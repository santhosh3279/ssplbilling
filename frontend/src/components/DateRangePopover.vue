<template>
  <!-- From / To range with one in-page calendar: choosing From moves straight on to To.
       (Native date pickers cannot be chained: showPicker() needs a recent click.) -->
  <div ref="rootRef" class="relative">
    <div class="flex items-center rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] px-1 text-xs font-black uppercase tracking-widest text-[var(--color-text)] whitespace-nowrap">
      <button
        v-for="field in ['from', 'to']"
        :key="field"
        :ref="el => (triggers[field] = el)"
        type="button"
        class="rounded-lg px-3 py-1.5 transition-colors"
        :class="active === field ? 'bg-[var(--color-highlight)] text-[var(--color-text-on-highlight)]' : 'hover:bg-[var(--color-surface-raised)]'"
        :aria-label="`${label} ${field}`"
        :aria-expanded="active === field"
        @click="active === field ? close() : open(field)"
      >
        {{ formatDMY(props[field]) || (field === 'from' ? 'From' : 'To') }}
      </button>
      <button
        v-if="from || to"
        type="button"
        class="px-2 text-2xl leading-none text-[var(--color-text-muted)] hover:text-[var(--color-danger)]"
        title="Clear date filter"
        aria-label="Clear date filter"
        @click="clear"
      >
        ×
      </button>
    </div>

    <div
      v-if="active"
      ref="panelRef"
      role="dialog"
      :aria-label="`${label} ${active}`"
      class="absolute left-0 top-full z-30 mt-2 w-72 rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] p-3 text-[var(--color-text)] shadow-2xl"
    >
      <div class="mb-2 text-center text-xs font-black uppercase tracking-widest text-[var(--color-text-muted)]">
        Select {{ active }} date
      </div>
      <div class="mb-2 flex items-center justify-between font-bold">
        <button type="button" class="h-8 w-8 rounded-lg hover:bg-[var(--color-surface-raised)]" aria-label="Previous year" @click="shiftMonth(-12)">«</button>
        <button type="button" class="h-8 w-8 rounded-lg hover:bg-[var(--color-surface-raised)]" aria-label="Previous month" @click="shiftMonth(-1)">‹</button>
        <span class="flex-1 text-center text-sm">{{ monthTitle }}</span>
        <button type="button" class="h-8 w-8 rounded-lg hover:bg-[var(--color-surface-raised)]" aria-label="Next month" @click="shiftMonth(1)">›</button>
        <button type="button" class="h-8 w-8 rounded-lg hover:bg-[var(--color-surface-raised)]" aria-label="Next year" @click="shiftMonth(12)">»</button>
      </div>
      <div class="grid grid-cols-7 gap-y-1 text-center text-sm">
        <span v-for="d in WEEKDAYS" :key="d" class="text-xs font-bold text-[var(--color-text-muted)]">{{ d }}</span>
        <button
          v-for="iso in days"
          :key="iso"
          type="button"
          :data-date="iso"
          :disabled="isDisabled(iso)"
          :tabindex="iso === cursor ? 0 : -1"
          :aria-label="formatDMY(iso)"
          class="h-8 rounded-lg font-semibold disabled:cursor-not-allowed disabled:opacity-25 focus:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-info)]"
          :class="dayClass(iso)"
          @click="pick(iso)"
        >
          {{ Number(iso.slice(8)) }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { formatDMY } from '../utils/date'
import { addDaysISO, parseCalendarDate, serverToday, toLocalISO } from '../services/serverTime'

const props = defineProps({
  from: { type: String, default: '' }, // ISO; '' = open end
  to: { type: String, default: '' },
  label: { type: String, default: 'Date' },
})
const emit = defineEmits(['change'])

const WEEKDAYS = ['Su', 'Mo', 'Tu', 'We', 'Th', 'Fr', 'Sa']
const ARROW_DAYS = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7 }

const rootRef = ref(null)
const panelRef = ref(null)
const triggers = reactive({ from: null, to: null })
const active = ref('') // '', 'from' or 'to'
const cursor = ref(serverToday()) // focused day; its month is the one shown

const monthTitle = computed(() =>
  parseCalendarDate(cursor.value).toLocaleDateString('en-IN', { month: 'long', year: 'numeric' })
)
// Six full weeks, so the panel height never jumps between months
const days = computed(() => {
  const first = `${cursor.value.slice(0, 7)}-01`
  const start = addDaysISO(first, -parseCalendarDate(first).getDay())
  return Array.from({ length: 42 }, (_, i) => addDaysISO(start, i))
})

function isDisabled(iso) {
  return active.value === 'to' && !!props.from && iso < props.from
}

function dayClass(iso) {
  if (iso === props.from || iso === props.to) {
    return 'bg-[var(--color-highlight)] text-[var(--color-text-on-highlight)]'
  }
  return [
    props.from && props.to && iso > props.from && iso < props.to ? 'bg-[var(--color-highlight)]/20' : 'enabled:hover:bg-[var(--color-surface-raised)]',
    iso === serverToday() ? 'text-[var(--color-info)] underline' : '',
    iso.slice(0, 7) !== cursor.value.slice(0, 7) ? 'opacity-50' : '',
  ]
}

function focusCursor() {
  nextTick(() => panelRef.value?.querySelector(`[data-date="${cursor.value}"]`)?.focus())
}

function open(field) {
  active.value = field
  cursor.value = props[field] || (field === 'to' && props.from) || serverToday()
  focusCursor()
}

function close({ refocus = true } = {}) {
  const field = active.value
  active.value = ''
  if (refocus && field) triggers[field]?.focus()
}

function pick(iso) {
  if (active.value === 'from') {
    // An old To before the new From would give an empty range
    emit('change', { from: iso, to: props.to && props.to < iso ? '' : props.to })
    nextTick(() => open('to'))
  } else {
    emit('change', { from: props.from, to: iso })
    close()
  }
}

function clear() {
  close({ refocus: false })
  emit('change', { from: '', to: '' })
}

function shiftMonth(count) {
  const d = parseCalendarDate(cursor.value)
  const day = d.getDate()
  d.setDate(1)
  d.setMonth(d.getMonth() + count)
  d.setDate(Math.min(day, new Date(d.getFullYear(), d.getMonth() + 1, 0).getDate()))
  cursor.value = toLocalISO(d)
}

// Capture phase: while open, Escape and arrows must not reach the page's own shortcuts
function onKeydown(e) {
  if (!active.value) return
  if (e.key === 'Escape') {
    close()
  } else if (e.key in ARROW_DAYS) {
    const next = addDaysISO(cursor.value, ARROW_DAYS[e.key])
    if (!isDisabled(next)) cursor.value = next
    focusCursor()
  } else {
    return
  }
  e.preventDefault()
  e.stopImmediatePropagation()
}

function onPointerDown(e) {
  if (active.value && !rootRef.value?.contains(e.target)) close({ refocus: false })
}

onMounted(() => {
  window.addEventListener('keydown', onKeydown, true)
  document.addEventListener('pointerdown', onPointerDown, true)
})
onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKeydown, true)
  document.removeEventListener('pointerdown', onPointerDown, true)
})
</script>
