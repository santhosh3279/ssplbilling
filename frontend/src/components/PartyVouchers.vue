<template>
  <div v-if="error" role="alert" class="flex shrink-0 items-center justify-between rounded-lg bg-[var(--color-surface)] px-4 py-3 text-[var(--color-danger)]">
    <span>{{ error }}</span>
    <button type="button" class="underline" @click="load">Reload</button>
  </div>
  <p v-if="notice" role="status" class="shrink-0 rounded-lg bg-[var(--color-surface)] px-4 py-3 text-[var(--color-success)]">{{ notice }}</p>

  <div ref="tableBox" class="min-h-0 flex-1 overflow-auto rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)]" :aria-busy="loading">
    <table class="w-full whitespace-nowrap text-left">
      <thead class="sticky top-0 z-10 bg-[var(--color-surface-raised)] text-[15px] text-[var(--color-text-muted)]">
        <tr>
          <th class="px-4 py-2">Date</th>
          <th class="px-4 py-2">Entry No</th>
          <th v-if="!party" class="px-4 py-2">{{ partyType }}</th>
          <th class="px-4 py-2">Type</th>
          <th class="px-4 py-2">Linked to</th>
          <th class="px-4 py-2">Account</th>
          <th class="px-4 py-2 text-right">Amount</th>
          <th class="px-4 py-2 text-right">Not linked</th>
        </tr>
      </thead>
      <tbody :class="{ 'opacity-50': loading }">
        <template v-for="(row, idx) in rows" :key="rowKey(row)">
          <tr
            :data-row-index="idx"
            data-testid="party-vouchers-row"
            class="cursor-pointer border-t border-[var(--color-border)] text-[17.5px]"
            :class="focusedIdx === idx
              ? 'bg-[var(--color-focus)] text-[var(--color-text-on-focus)]'
              : 'hover:bg-[var(--color-midlight)]'"
            @click="toggleRow(idx)"
          >
            <td class="px-4 py-2 font-mono">{{ formatDMY(row.posting_date) }}</td>
            <td class="px-4 py-2 font-bold">
              <button type="button" :aria-expanded="openKey === rowKey(row)" @click.stop="toggleRow(idx)">
                <span class="mr-1 inline-block w-4 text-[13.75px]">{{ openKey === rowKey(row) ? '▼' : '▶' }}</span>{{ row.voucher_no }}
              </button>
            </td>
            <td v-if="!party" class="max-w-md truncate px-4 py-2" :title="row.party_name">{{ row.party_name }}</td>
            <td class="px-4 py-2">{{ typeLabel(row) }}</td>
            <td class="px-4 py-2">{{ linkedLabel(row) }}</td>
            <td class="max-w-md truncate px-4 py-2" :title="row.account">{{ row.account || '—' }}</td>
            <td class="px-4 py-2 text-right font-mono">{{ money(row.amount) }}</td>
            <td class="px-4 py-2 text-right font-mono font-bold">{{ row.unlinked ? money(row.unlinked) : '—' }}</td>
          </tr>
          <tr v-if="openKey === rowKey(row)" class="bg-[var(--color-bg)]">
            <td :colspan="columnCount" class="px-8 py-3">
              <p v-if="!row.references.length" class="text-[var(--color-text-muted)]">Nothing linked to this entry.</p>
              <table v-else class="text-[16.25px]">
                <thead class="text-left text-[15px] text-[var(--color-text-muted)]">
                  <tr>
                    <th class="px-2 py-1">Linked to</th>
                    <th class="px-2 py-1">Type</th>
                    <th class="px-2 py-1 text-right">Amount</th>
                    <th class="px-2 py-1"><span class="sr-only">Actions</span></th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="link in row.references" :key="link.voucher_no + link.linked_type + link.linked_no + link.reference_name">
                    <td class="px-2 py-1 font-bold">{{ link.linked_no }}</td>
                    <td class="px-2 py-1">{{ link.linked_type }}</td>
                    <td class="px-2 py-1 text-right font-mono">{{ money(link.amount) }}</td>
                    <td class="px-2 py-1">
                      <button
                        v-if="canUnlink"
                        type="button"
                        data-testid="party-vouchers-unlink"
                        class="rounded bg-[var(--color-danger)] px-3 py-1 text-[15px] font-bold text-white disabled:opacity-50"
                        :disabled="unlinking || loading"
                        @click="pendingUnlink = { row, link }"
                      >
                        Unlink
                      </button>
                    </td>
                  </tr>
                </tbody>
              </table>
            </td>
          </tr>
        </template>
        <tr v-if="!rows.length && !error">
          <td :colspan="columnCount" class="px-4 py-16 text-center text-[var(--color-text-muted)]">
            {{ loading ? 'Loading entries…' : 'No payments or journals in this date range.' }}
          </td>
        </tr>
      </tbody>
    </table>
  </div>

  <footer class="flex shrink-0 items-center justify-between text-[15px] text-[var(--color-text-muted)]">
    <span>Showing {{ rows.length }} of {{ matched }} submitted entries<template v-if="company"> in {{ company }}</template></span>
    <button
      v-if="rows.length < matched && limit < MAX_ROWS"
      type="button"
      class="rounded-lg bg-[var(--color-surface-raised)] px-3 py-1.5 text-[15px] font-bold text-[var(--color-text)] hover:bg-[var(--color-midlight)] disabled:opacity-50"
      :disabled="loading"
      @click="showMore"
    >
      Show more
    </button>
    <span v-else-if="rows.length < matched">Use a shorter date range to see the rest</span>
    <span v-else>↑ ↓ move, Enter links, F2 change party</span>
  </footer>

  <Warning
    :show="!!pendingUnlink"
    title="Unlink reference"
    :message="unlinkMessage"
    confirm-label="Yes, unlink"
    @close="pendingUnlink = null"
    @confirm="confirmUnlink"
  />
</template>

<script setup>
// Payments & Journals tab of Party Bills. The page remounts it when the party or dates change.
import { computed, nextTick, onMounted, onUnmounted, ref } from 'vue'
import { fetchPartyVouchers, unlinkVoucherReference } from '../api.js'
import { isSubwindowActive } from '../services/shortcutManager'
import { formatDMY } from '../utils/date'
import Warning from './Warning.vue'

const props = defineProps({
  partyType: { type: String, required: true },
  party: { type: String, default: '' }, // empty = all parties
  fromDate: { type: String, default: '' },
  toDate: { type: String, default: '' },
  paused: Boolean, // a dialog of the page is open, leave the keys to it
})
const emit = defineEmits(['party-name'])

const PAGE_SIZE = 200
const MAX_ROWS = 1000 // same cap as party_bills_api.MAX_LIMIT

const rows = ref([])
const matched = ref(0)
const company = ref('')
const canUnlink = ref(false) // Unreconcile Payment permission, checked again on the server
const limit = ref(PAGE_SIZE)
const loading = ref(false)
const error = ref('')
const notice = ref('')
const focusedIdx = ref(-1)
const openKey = ref('')
const tableBox = ref(null)
const pendingUnlink = ref(null)
const unlinking = ref(false)

defineExpose({ pendingUnlink }) // the page must not open its party search over the confirmation

const columnCount = computed(() => (props.party ? 7 : 8))

const unlinkMessage = computed(() => {
  if (!pendingUnlink.value) return ''
  const { row, link } = pendingUnlink.value
  return `Unlink ${row.voucher_type} ${row.voucher_no} from ${link.linked_type} ${link.linked_no} (₹${money(link.amount)})? Neither is cancelled; both balances are recalculated.`
})

function money(value) {
  return Number(value || 0).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}

// One journal can have a row for each of several parties
function rowKey(row) {
  return [row.voucher_type, row.voucher_no, row.party].join('|')
}

function typeLabel(row) {
  if (row.voucher_type === 'Journal Entry') return 'Journal'
  return row.payment_type === 'Pay' ? 'Payment (paid)' : 'Payment (received)'
}

function linkedLabel(row) {
  const names = row.references.map((link) => link.linked_no)
  if (!names.length) return '—'
  return names.slice(0, 2).join(', ') + (names.length > 2 ? ` +${names.length - 2} more` : '')
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    const res = await fetchPartyVouchers({ ...props, limit: limit.value })
    rows.value = res.rows || []
    matched.value = res.matched || 0
    company.value = res.company || ''
    canUnlink.value = !!res.can_unlink
    if (props.party) emit('party-name', res.party_name)
    if (focusedIdx.value < 0 || focusedIdx.value >= rows.value.length) focusedIdx.value = rows.value.length ? 0 : -1
  } catch (e) {
    rows.value = []
    matched.value = 0
    error.value = e.message || 'Could not load the payments and journals.'
  } finally {
    loading.value = false
  }
}

function showMore() {
  limit.value = Math.min(limit.value + PAGE_SIZE, MAX_ROWS)
  load()
}

function toggleRow(idx) {
  const row = rows.value[idx]
  if (!row) return
  focusedIdx.value = idx
  openKey.value = openKey.value === rowKey(row) ? '' : rowKey(row)
}

async function confirmUnlink() {
  const pending = pendingUnlink.value
  pendingUnlink.value = null
  if (!pending || unlinking.value) return
  unlinking.value = true
  notice.value = ''
  error.value = ''
  try {
    await unlinkVoucherReference(pending.link)
    await load() // the row stays open, without the removed link
    notice.value = `${pending.row.voucher_no} unlinked from ${pending.link.linked_no}.`
  } catch (e) {
    error.value = e.message || 'Could not unlink the entry.'
  } finally {
    unlinking.value = false
  }
}

function handleKeydown(e) {
  if (props.paused || pendingUnlink.value || isSubwindowActive() || e.defaultPrevented) return
  if (e.target?.closest?.('input, select, textarea, [role="dialog"]')) return
  if (!rows.value.length) return
  if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
    e.preventDefault()
    const step = e.key === 'ArrowDown' ? 1 : -1
    focusedIdx.value = Math.min(Math.max(focusedIdx.value + step, 0), rows.value.length - 1)
    nextTick(() => {
      tableBox.value?.querySelector(`[data-row-index="${focusedIdx.value}"]`)?.scrollIntoView({ block: 'nearest' })
    })
  } else if (e.key === 'Enter' && !e.target?.closest?.('button, a')) {
    e.preventDefault()
    toggleRow(focusedIdx.value)
  }
}

onMounted(() => {
  window.addEventListener('keydown', handleKeydown)
  load()
})
onUnmounted(() => window.removeEventListener('keydown', handleKeydown))
</script>
