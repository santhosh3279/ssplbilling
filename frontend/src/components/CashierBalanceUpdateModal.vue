<template>
  <div class="fixed inset-0 z-[200] flex items-center justify-center bg-black/80 p-3 backdrop-blur-sm">
    <form
      role="alertdialog"
      aria-modal="true"
      aria-labelledby="balance-update-title"
      class="max-h-full w-full max-w-[560px] overflow-y-auto rounded-2xl border-[6px] border-[color-mix(in_srgb,var(--color-danger)_70%,black_30%)] bg-[color-mix(in_srgb,var(--color-bg)_70%,var(--color-danger)_30%)] p-5 text-[var(--color-text)] shadow-2xl md:p-8"
      @submit.prevent="confirmUpdate"
    >
      <div class="text-center">
        <div class="text-4xl">⚠️</div>
        <h3 id="balance-update-title" class="mt-2 text-2xl font-bold">Update {{ session }} balance?</h3>
        <p class="mt-2 text-base text-[var(--color-text-muted)]">
          The saved ledger balance will be replaced with the cash ledger balance at the selected time.
        </p>
      </div>

      <div class="mt-4 flex flex-wrap items-center justify-between gap-3 text-lg">
        <label for="balance-update-time">Time on {{ formatDMY(date, '') }}</label>
        <div class="ml-auto flex items-stretch gap-2">
          <input
            id="balance-update-time"
            v-model="time"
            type="time"
            :max="maxTime"
            class="rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2 font-mono text-xl font-bold text-[var(--color-text)] outline-none focus:border-[var(--color-focus)]"
            @input="onTimeInput"
          />
          <button
            type="button"
            title="Use the current time; the date stays the same"
            :disabled="saving"
            class="rounded-xl bg-[var(--color-info)] px-4 py-2 text-lg font-bold text-[var(--color-text-on-highlight)] transition hover:brightness-110 active:scale-95 disabled:opacity-40"
            @click="useCurrentTime"
          >NOW</button>
        </div>
      </div>

      <div v-if="loading" class="py-8 text-center text-[var(--color-text-muted)]">Calculating…</div>
      <dl v-else-if="preview" class="mt-4 space-y-2 rounded-xl bg-[var(--color-surface)] p-4 text-lg">
        <div class="flex justify-between gap-3"><dt class="text-[var(--color-text-muted)]">Balance as at</dt><dd class="text-right font-mono font-bold">{{ asAt }}</dd></div>
        <div class="flex flex-wrap items-center justify-between gap-x-3"><dt class="text-[var(--color-text-muted)]">Saved balance <span class="whitespace-nowrap font-mono text-base font-bold text-[var(--color-text)]">({{ savedAt }})</span></dt><dd class="ml-auto whitespace-nowrap font-mono text-[1.5em] font-bold leading-tight">{{ balance(preview.saved_balance) }}</dd></div>
        <div class="flex flex-wrap items-center justify-between gap-x-3"><dt class="text-[var(--color-text-muted)]">New balance</dt><dd class="ml-auto whitespace-nowrap font-mono text-[1.5em] font-bold leading-tight">{{ balance(preview.new_balance) }}</dd></div>
        <div class="flex flex-wrap items-center justify-between gap-x-3"><dt class="text-[var(--color-text-muted)]">New difference</dt><dd class="ml-auto whitespace-nowrap font-mono text-[1.5em] font-bold leading-tight">{{ money(preview.new_difference) }}</dd></div>
      </dl>

      <label class="mt-4 block text-center text-base">
        Type <b>UPDATE</b> to confirm
        <input
          ref="input"
          v-model="typed"
          type="text"
          autocomplete="off"
          autocapitalize="characters"
          spellcheck="false"
          class="mt-2 w-full rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-3 text-center font-mono text-xl font-bold tracking-widest text-[var(--color-text)] outline-none focus:border-[var(--color-focus)]"
        />
      </label>

      <div v-if="error" role="alert" class="mt-3 rounded-lg bg-[var(--color-surface)] px-3 py-2 text-[var(--color-danger)]">{{ error }}</div>

      <div class="mt-5 flex gap-3">
        <button
          type="button"
          class="flex-1 rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] py-3 text-lg font-bold hover:bg-[var(--color-surface-raised)]"
          @click="emit('close')"
        >Cancel (Esc)</button>
        <button
          type="submit"
          :disabled="!canUpdate"
          class="flex-1 rounded-xl bg-[var(--color-warning)] py-3 text-lg font-bold text-[var(--color-text-on-highlight)] disabled:cursor-not-allowed disabled:opacity-40"
        >{{ saving ? 'Updating…' : 'Update' }}</button>
      </div>
    </form>
  </div>
</template>

<script setup>
// Typed confirmation for replacing the ledger balance stored with a saved Mid-Day entry
import { ref, computed, onMounted } from 'vue'
import { frappeGet, frappePost } from '../api.js'
import { useShortcuts } from '../services/shortcutManager'
import { formatDMY } from '../utils/date'
import { serverToday, serverNowTime } from '../services/serverTime'

const props = defineProps({
  session: { type: String, required: true },
  date: { type: String, required: true },
  user: { type: String, required: true },
})
const emit = defineEmits(['close', 'saved'])

const input = ref(null)
const typed = ref('')
const preview = ref(null)
const loading = ref(true)
const saving = ref(false)
const error = ref('')

// Starts at the entry time; it is sent only after the user picks another one
const time = ref('')
const timePicked = ref(false)
const maxTime = ref(latestTime())

// Today cannot go past the current time; an earlier date has no limit
function latestTime() {
  return props.date === serverToday() ? serverNowTime().slice(0, 5) : undefined
}

function args() {
  const a = { date: props.date, opening_or_closing: props.session, user: props.user }
  if (timePicked.value) a.time = time.value
  return a
}
const canUpdate = computed(() => typed.value.trim() === 'UPDATE' && !!preview.value && !loading.value && !saving.value)

// as_of is "YYYY-MM-DD HH:MM:SS"
const asAt = computed(() => {
  const [day, clock] = preview.value.as_of.split(' ')
  return `${formatDMY(day, '')} ${clock.slice(0, 5)}`
})

// Time alone, or with its date when the entry was made on a later day
const savedAt = computed(() => {
  const [day, clock] = preview.value.saved_at.split(' ')
  return day === props.date ? clock.slice(0, 5) : `${formatDMY(day, '')} ${clock.slice(0, 5)}`
})

useShortcuts({ ESCAPE: () => emit('close') }, 'subwindow')

let request = 0
async function loadPreview() {
  const current = ++request
  loading.value = true
  preview.value = null
  error.value = ''
  try {
    const res = await frappeGet('ssplbilling.api.cahierlog_api.get_mid_day_balance_preview', args())
    if (current !== request) return
    preview.value = res
    // An entry made on a later day has no time of its own on this date
    const [day, clock] = res.as_of.split(' ')
    if (!timePicked.value && day === props.date) time.value = clock.slice(0, 5)
  } catch (e) {
    if (current === request) error.value = e.message || 'Could not calculate the balance'
  } finally {
    if (current === request) loading.value = false
  }
}

function onTimeInput() {
  timePicked.value = true
  if (time.value) return loadPreview()
  // Cleared or half typed: drop the shown balance and any answer on its way
  request++
  loading.value = false
  preview.value = null
  error.value = 'Select a time'
}

// Current clock time on the entry date; the date itself does not change
function useCurrentTime() {
  // The limit was set when the window opened, so move it along with the clock
  maxTime.value = latestTime()
  time.value = serverNowTime().slice(0, 5)
  onTimeInput()
  input.value?.focus()
}

onMounted(() => {
  input.value?.focus()
  loadPreview()
})

async function confirmUpdate() {
  if (!canUpdate.value) return
  saving.value = true
  error.value = ''
  try {
    const res = await frappePost('ssplbilling.api.cahierlog_api.update_mid_day_balance', args())
    emit('saved', { new_balance: res.new_balance, time: timePicked.value ? time.value : '' })
  } catch (e) {
    error.value = e.message || 'Update failed'
  } finally {
    saving.value = false
  }
}

function money(n) {
  return (n || 0).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}

function balance(n) {
  return `${money(Math.abs(n || 0))} ${n >= 0 ? 'DR' : 'CR'}`
}
</script>
