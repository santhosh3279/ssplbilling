<template>
  <div class="flex min-h-screen flex-col bg-[var(--color-bg)]">
    <!-- Top Bar -->
    <header class="sticky top-0 z-40 border-b border-[var(--color-border)] bg-[var(--color-surface)] px-6 py-3">
      <div class="flex items-center justify-between">
        <div class="flex items-center gap-3">
          <button
            class="rounded-lg px-3 py-1.5 text-[1.09375rem] text-[var(--color-text-muted)] hover:bg-[var(--color-surface-raised)] hover:text-[var(--color-text)] transition-colors"
            @click="goBack"
          >
            &larr; Back
          </button>
          <div>
            <h1 class="text-[1.40625rem] font-bold text-[var(--color-text)] uppercase tracking-wider">Outstanding Balance - {{ partyType === 'Customer' ? 'Customers' : (partyType === 'Supplier' ? 'Suppliers' : 'Employees') }}</h1>
            <p class="text-[0.9375rem] text-[var(--color-text-muted)]">{{ partyType === 'Customer' ? 'Receivable balance per customer' : (partyType === 'Supplier' ? 'Payable balance per supplier' : 'Outstanding balance per employee') }} as on a given date</p>
          </div>
        </div>
        <div class="flex items-center gap-4">
          <div class="flex items-center gap-2">
            <label class="text-[1.25rem] font-semibold uppercase tracking-wider text-[var(--color-text-muted)]">Party Type</label>
            <select
              v-model="partyType"
              class="rounded-lg border border-[var(--color-border)] bg-[var(--color-surface-raised)] px-2 py-1.5 text-[1.40625rem] text-[var(--color-text)] focus:border-[var(--color-info)] focus:outline-none cursor-pointer"
              @change="fetchData"
            >
              <option value="Customer">Customer</option>
              <option value="Supplier">Supplier</option>
              <option value="Employee">Employee</option>
            </select>
          </div>
          <div class="flex items-center gap-2">
            <label class="text-[1.25rem] font-semibold uppercase tracking-wider text-[var(--color-text-muted)]">As On</label>
            <input
              v-model="asOnDate"
              type="date"
              class="rounded-lg border border-[var(--color-border)] bg-[var(--color-surface-raised)] px-2 py-1.5 text-[1.40625rem] text-[var(--color-text)] focus:border-[var(--color-info)] focus:outline-none"
              @change="fetchData"
            />
          </div>
          <button
            type="button"
            class="flex items-center gap-2 rounded-lg border border-[var(--color-border)] px-4 py-2 text-[1.09375rem] font-semibold active:scale-95 transition-all"
            :class="showFilters || activeFilterCount
              ? 'bg-[var(--color-highlight)] text-[var(--color-text-on-highlight)]'
              : 'bg-[var(--color-surface)] text-[var(--color-text-muted)] hover:text-[var(--color-text)] hover:bg-[var(--color-surface-raised)]'"
            :aria-expanded="showFilters"
            @click="showFilters = !showFilters"
          >
            Filter<span v-if="activeFilterCount"> ({{ activeFilterCount }})</span>
          </button>
          <button
            class="flex items-center gap-2 rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] px-4 py-2 text-[1.09375rem] font-semibold text-[var(--color-text-muted)] hover:text-[var(--color-text)] hover:bg-[var(--color-surface-raised)] active:scale-95 transition-all disabled:opacity-50 disabled:cursor-not-allowed"
            :disabled="loading"
            @click="fetchData"
          >
            <span :class="{ 'animate-spin': loading }" class="inline-block">🔄</span> Refresh
          </button>
          <button
            class="flex items-center gap-2 rounded-lg bg-[var(--color-info)] px-4 py-2 text-[1.09375rem] font-semibold text-[var(--color-text-on-highlight)] hover:bg-[var(--color-info)] active:scale-95 transition-all shadow-lg disabled:opacity-50 disabled:cursor-not-allowed"
            :disabled="!filteredRows.length"
            @click="exportToExcel"
          >
            <span>⬇</span> Export Excel
          </button>
        </div>
      </div>

      <!-- Automatic due date reminder -->
      <div
        v-if="partyType === 'Customer' && reminder"
        class="mt-3 flex flex-wrap items-center gap-x-5 gap-y-2 border-t border-[var(--color-border)] pt-3 text-[1.09375rem] text-[var(--color-text)]"
      >
        <label class="flex items-center gap-2 font-semibold" :class="reminder.can_edit ? 'cursor-pointer' : 'opacity-60'">
          <input
            type="checkbox"
            class="h-5 w-5"
            :checked="reminder.enabled"
            :disabled="!reminder.can_edit"
            @change="toggleReminder"
          />
          Send WhatsApp reminder automatically on due date
        </label>
        <label class="flex items-center gap-2 text-[var(--color-text-muted)]">
          after
          <input
            type="time"
            v-model="reminderTime"
            :disabled="!reminder.can_edit"
            :class="filterInputClass"
            @blur="saveReminderTime"
            @keydown.enter.prevent="saveReminderTime"
          />
        </label>
        <span v-if="reminder.enabled" class="text-[var(--color-text-muted)]">From session: {{ reminder.session }}</span>
        <details v-if="reminder.last_result" class="text-[var(--color-text-muted)]">
          <summary class="cursor-pointer">Last run {{ formatDMY(reminder.last_run.slice(0, 10), '') }} {{ reminder.last_run.slice(11) }}</summary>
          <p class="max-h-40 overflow-auto whitespace-pre-wrap">{{ reminder.last_result }}</p>
        </details>
        <span v-if="reminderError" role="alert" class="font-semibold text-[var(--color-danger)]">{{ reminderError }}</span>
      </div>

      <!-- Filters -->
      <div v-if="showFilters" class="mt-3 flex flex-wrap items-end gap-4 border-t border-[var(--color-border)] pt-3">
        <label class="flex flex-col gap-1 text-[0.9375rem] font-semibold uppercase tracking-wider text-[var(--color-text-muted)]">
          Name / Phone
          <input v-model="filters.search" type="text" placeholder="Search…" :class="filterInputClass" class="w-56" />
        </label>
        <label class="flex flex-col gap-1 text-[0.9375rem] font-semibold uppercase tracking-wider text-[var(--color-text-muted)]">
          Balance
          <select v-model="filters.balance" :class="filterInputClass">
            <option value="">All</option>
            <option value="dr">Debit (Dr)</option>
            <option value="cr">Credit (Cr)</option>
          </select>
        </label>
        <label class="flex flex-col gap-1 text-[0.9375rem] font-semibold uppercase tracking-wider text-[var(--color-text-muted)]">
          Min Amount
          <input v-model="filters.minAmount" type="number" min="0" placeholder="0" :class="filterInputClass" class="w-32" />
        </label>
        <label class="flex flex-col gap-1 text-[0.9375rem] font-semibold uppercase tracking-wider text-[var(--color-text-muted)]">
          Due Date
          <select v-model="filters.due" :class="filterInputClass">
            <option value="">All</option>
            <option value="overdue">Overdue</option>
            <option value="today">Due today</option>
            <option value="upcoming">Upcoming</option>
            <option value="unset">Not set</option>
          </select>
        </label>
        <button
          type="button"
          class="rounded-lg px-3 py-2 text-[1.09375rem] font-semibold text-[var(--color-danger)] hover:bg-[var(--color-surface-raised)] disabled:opacity-40 disabled:cursor-not-allowed"
          :disabled="!activeFilterCount"
          @click="clearFilters"
        >
          Clear
        </button>
      </div>
    </header>

    <main class="flex-1 overflow-auto p-6">
      <div v-if="loading" class="flex h-64 items-center justify-center">
        <div class="flex flex-col items-center gap-3">
          <div class="h-10 w-10 animate-spin rounded-full border-4 border-[var(--color-border)] border-t-violet-500"></div>
          <p class="text-[1.09375rem] text-[var(--color-text-muted)] font-medium">Fetching outstanding balances...</p>
        </div>
      </div>

      <div v-else-if="error" class="mx-auto max-w-md rounded-2xl bg-[var(--color-danger)]/20 border border-[var(--color-danger)]/30 p-8 text-center">
        <div class="text-[2.8125rem] mb-4">⚠️</div>
        <h3 class="text-[1.40625rem] font-bold text-[var(--color-danger)] mb-2">Failed to load report</h3>
        <p class="text-[1.09375rem] text-[var(--color-danger)]/80 mb-6">{{ error }}</p>
        <button
          @click="fetchData"
          class="rounded-xl bg-[var(--color-danger)]/20 px-6 py-2 text-[1.09375rem] font-semibold text-[var(--color-danger)] hover:bg-[var(--color-danger)]/30 transition-colors"
        >
          Try Again
        </button>
      </div>

      <div v-else-if="rows.length === 0" class="flex h-96 items-center justify-center text-center">
        <div class="max-w-xs">
          <div class="mb-6 inline-flex h-20 w-20 items-center justify-center rounded-3xl bg-[var(--color-surface)] text-[2.8125rem] border border-[var(--color-border)] shadow-inner">
            📭
          </div>
          <h3 class="text-[1.40625rem] font-bold text-[var(--color-text)] mb-1">No outstanding balances</h3>
          <p class="text-[1.09375rem] text-[var(--color-text-muted)] leading-relaxed">No {{ partyType === 'Customer' ? 'customers' : (partyType === 'Supplier' ? 'suppliers' : 'employees') }} have an outstanding balance as on {{ asOnDate }}.</p>
        </div>
      </div>

      <div v-else-if="filteredRows.length === 0" class="flex h-96 flex-col items-center justify-center gap-4 text-center">
        <h3 class="text-[1.40625rem] font-bold text-[var(--color-text)]">No rows match the filters</h3>
        <button
          type="button"
          class="rounded-lg border border-[var(--color-border)] px-4 py-2 text-[1.09375rem] font-semibold text-[var(--color-text)] hover:bg-[var(--color-surface-raised)]"
          @click="clearFilters"
        >
          Clear filters
        </button>
      </div>

      <div v-else class="w-full">
        <!-- Summary Cards -->
        <div class="grid grid-cols-1 md:grid-cols-3 gap-6 mb-8 max-w-5xl mx-auto">
          <div class="bg-[var(--color-surface)] border border-[var(--color-border)] p-6 rounded-2xl shadow-sm">
            <p class="text-[0.9375rem] font-semibold text-[var(--color-text-muted)] uppercase tracking-widest mb-1">Total Debit (Dr)</p>
            <p class="text-[2.34375rem] font-black text-[var(--color-danger)]">
              {{ formatCurrency(totalDebit) }}
            </p>
          </div>
          <div class="bg-[var(--color-surface)] border border-[var(--color-border)] p-6 rounded-2xl shadow-sm">
            <p class="text-[0.9375rem] font-semibold text-[var(--color-text-muted)] uppercase tracking-widest mb-1">Total Credit (Cr)</p>
            <p class="text-[2.34375rem] font-black text-[var(--color-success)]">
              {{ formatCurrency(totalCredit) }}
            </p>
          </div>
          <div class="bg-[var(--color-surface)] border border-[var(--color-border)] p-6 rounded-2xl shadow-sm">
            <p class="text-[0.9375rem] font-semibold text-[var(--color-text-muted)] uppercase tracking-widest mb-1">{{ partyType === 'Customer' ? 'Customers' : (partyType === 'Supplier' ? 'Suppliers' : 'Employees') }} with Balance</p>
            <p class="text-[2.34375rem] font-black text-[var(--color-text)]">{{ filteredRows.length }}</p>
          </div>
        </div>

        <!-- Data Table -->
        <div class="overflow-x-auto rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] shadow-xl">
          <table class="w-full text-left whitespace-nowrap border-separate border-spacing-0">
            <thead>
              <tr class="bg-[var(--color-surface-raised)]/50 border-b border-[var(--color-border)]">
                <th class="w-12 px-2 py-2 text-[1.40625rem] font-bold text-[var(--color-text-muted)] uppercase tracking-wider text-center">S.No</th>
                <th class="px-3 py-2 text-[1.40625rem] font-bold text-[var(--color-text-muted)] uppercase tracking-wider">{{ partyType === 'Customer' ? 'Customer' : (partyType === 'Supplier' ? 'Supplier' : 'Employee') }}</th>
                <th class="px-3 py-2 text-[1.40625rem] font-bold text-[var(--color-text-muted)] uppercase tracking-wider">Phone Number</th>
                <th class="px-3 py-2 text-right text-[1.40625rem] font-bold text-[var(--color-text-muted)] uppercase tracking-wider">Debit (Dr)</th>
                <th class="px-3 py-2 text-right text-[1.40625rem] font-bold text-[var(--color-text-muted)] uppercase tracking-wider">Credit (Cr)</th>
                <th class="px-3 py-2 text-[1.40625rem] font-bold text-[var(--color-text-muted)] uppercase tracking-wider">Last Transaction</th>
                <th class="px-3 py-2 text-[1.40625rem] font-bold text-[var(--color-text-muted)] uppercase tracking-wider">Due Date</th>
                <th v-if="showReminderColumn" class="px-3 py-2 text-center text-[1.40625rem] font-bold text-[var(--color-text-muted)] uppercase tracking-wider" title="Automatic reminder on the due date">Remind</th>
                <th class="px-3 py-2 text-center text-[1.40625rem] font-bold text-[var(--color-text-muted)] uppercase tracking-wider">WhatsApp</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-700/50">
              <tr
                v-for="(row, idx) in filteredRows"
                :key="row.customer"
                :data-row-index="idx"
                class="transition-all hover:bg-[var(--color-surface-raised)]/30 cursor-pointer"
                :class="{
                  'bg-[var(--color-focus)] text-[var(--color-text-on-focus)] font-bold': focusedRowIdx === idx,
                  'text-[var(--color-text)]': focusedRowIdx !== idx
                }"
                @click="focusedRowIdx = idx"
              >
                <td class="w-12 px-2 py-2 font-mono text-[1.40625rem] text-center" :class="focusedRowIdx === idx ? 'text-[var(--color-text-on-focus)]' : 'text-[var(--color-text-muted)]'">{{ idx + 1 }}</td>
                <td class="min-w-64 whitespace-normal px-3 py-2">
                  <span class="text-[1.40625rem] font-semibold" :class="focusedRowIdx === idx ? 'text-[var(--color-text-on-focus)]' : 'text-[var(--color-text)]'">{{ row.customer_name }}</span>
                </td>
                <td class="px-3 py-2 font-mono text-[18.75px]" :class="focusedRowIdx === idx ? 'text-[var(--color-text-on-focus)]/70' : 'text-[var(--color-text-muted)]'">
                  {{ row.phone_number || '—' }}
                </td>
                <td class="px-3 py-2 text-right font-mono text-[1.5625rem] font-bold">
                  <span v-if="row.outstanding_amount > 0" :class="focusedRowIdx === idx ? 'text-[var(--color-text-on-focus)]' : 'text-[var(--color-danger)]'">
                    {{ formatCurrency(row.outstanding_amount) }}
                  </span>
                  <span v-else :class="focusedRowIdx === idx ? 'text-[var(--color-text-on-focus)]/50' : 'text-[var(--color-text-muted)]'">—</span>
                </td>
                <td class="px-3 py-2 text-right font-mono text-[1.5625rem] font-bold">
                  <span v-if="row.outstanding_amount < 0" :class="focusedRowIdx === idx ? 'text-[var(--color-text-on-focus)]' : 'text-[var(--color-success)]'">
                    {{ formatCurrency(Math.abs(row.outstanding_amount)) }}
                  </span>
                  <span v-else :class="focusedRowIdx === idx ? 'text-[var(--color-text-on-focus)]/50' : 'text-[var(--color-text-muted)]'">—</span>
                </td>
                <td class="px-3 py-2 text-[1.40625rem]" :class="focusedRowIdx === idx ? 'text-[var(--color-text-on-focus)]' : 'text-[var(--color-text-muted)]'">{{ formatDMY(row.last_transaction_date, '') }}</td>
                <td class="px-3 py-2 text-[1.40625rem]">
                  <div class="flex items-center gap-2" @click.stop="focusedRowIdx = idx">
                    <span
                      class="w-36"
                      :class="focusedRowIdx === idx ? 'text-[var(--color-text-on-focus)]' : (isOverdue(row) ? 'font-bold text-[var(--color-danger)]' : 'text-[var(--color-text)]')"
                      :title="isOverdue(row) ? 'Overdue' : ''"
                    >{{ formatDMY(row.due_date, '—') }}</span>
                    <DatePickerButton
                      :model-value="row.due_date"
                      :label="`Due date for ${row.customer_name}`"
                      :disabled="savingDue.has(row.customer)"
                      :class="{ '!text-[var(--color-text-on-focus)]': focusedRowIdx === idx }"
                      min="2000-01-01"
                      max="2099-12-31"
                      @update:model-value="saveDueDate(row, $event)"
                    />
                    <button
                      v-if="row.due_date"
                      type="button"
                      class="px-1 text-[1.875rem] leading-none disabled:opacity-40"
                      :class="focusedRowIdx === idx ? 'text-[var(--color-text-on-focus)]' : 'text-[var(--color-text-muted)] hover:text-[var(--color-danger)]'"
                      title="Clear due date"
                      :aria-label="`Clear due date for ${row.customer_name}`"
                      :disabled="savingDue.has(row.customer)"
                      @click="saveDueDate(row, '')"
                    >×</button>
                  </div>
                </td>
                <td v-if="showReminderColumn" class="px-3 py-2 text-center" @click.stop="focusedRowIdx = idx">
                  <input
                    type="checkbox"
                    class="h-5 w-5 cursor-pointer disabled:cursor-not-allowed disabled:opacity-40"
                    :checked="row.auto_reminder"
                    :disabled="!row.due_date || savingRemind.has(row.customer)"
                    :title="row.due_date ? 'Remind on the due date' : 'Set a due date first'"
                    :aria-label="`Automatic reminder for ${row.customer_name}`"
                    @change="toggleRowReminder(row, $event)"
                  />
                </td>
                <td class="px-3 py-2 text-center">
                  <button
                    type="button"
                    class="rounded-lg bg-[#128C7E] px-3 py-1.5 text-[1.09375rem] font-semibold text-white hover:brightness-110 active:scale-95 transition-all"
                    :title="`Send balance to ${row.customer_name} on WhatsApp`"
                    @click.stop="openWhatsApp(row, idx)"
                  >
                    Send
                  </button>
                </td>
              </tr>
            </tbody>
            <tfoot>
              <tr class="bg-[var(--color-bg)]/50 border-t border-[var(--color-border)] font-black uppercase tracking-wider">
                <td class="w-12 px-2 py-1.5"></td>
                <td class="px-3 py-1.5 text-[1.40625rem]">GRAND TOTAL</td>
                <td class="px-3 py-1.5"></td>
                <td class="px-3 py-1.5 text-right font-mono text-[1.875rem] text-[var(--color-danger)]">{{ formatCurrency(totalDebit) }}</td>
                <td class="px-3 py-1.5 text-right font-mono text-[1.875rem] text-[var(--color-success)]">{{ formatCurrency(totalCredit) }}</td>
                <td v-if="showReminderColumn" class="px-3 py-1.5"></td>
                <td class="px-3 py-1.5"></td>
                <td class="px-3 py-1.5"></td>
                <td class="px-3 py-1.5"></td>
              </tr>
            </tfoot>
          </table>
        </div>
      </div>
    </main>

    <!-- WhatsApp preview -->
    <div
      v-if="wa"
      class="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
      @click.self="closeWhatsApp"
    >
      <div role="dialog" aria-modal="true" aria-label="Send balance on WhatsApp" class="w-full max-w-lg rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] p-6 shadow-2xl">
        <h2 class="text-[1.40625rem] font-bold text-[var(--color-text)]">Send balance on WhatsApp</h2>
        <p class="mb-4 text-[1.09375rem] text-[var(--color-text-muted)]">
          {{ wa.row.customer_name }}
        </p>

        <label v-if="wa.preview" class="mb-4 block text-[0.9375rem] font-semibold uppercase tracking-wider text-[var(--color-text-muted)]">
          Mobile Number
          <input
            ref="phoneInputRef"
            v-model="wa.phone"
            type="tel"
            inputmode="tel"
            autocomplete="off"
            placeholder="Enter mobile number"
            class="mt-1 block w-full rounded-lg border border-[var(--color-border)] bg-[var(--color-surface-raised)] px-3 py-2 font-mono text-[1.40625rem] text-[var(--color-text)] focus:border-[var(--color-info)] focus:outline-none disabled:opacity-60"
            :disabled="wa.sending || !!wa.sentTo"
            @keydown.enter.prevent="sendWhatsApp"
          />
          <span class="mt-1 block font-normal normal-case tracking-normal">{{ waPhoneNote }}</span>
        </label>

        <p v-if="wa.loading" class="py-8 text-center text-[1.09375rem] text-[var(--color-text-muted)]">Preparing message…</p>
        <pre v-if="wa.preview" class="max-h-80 overflow-auto whitespace-pre-wrap rounded-xl bg-[var(--color-surface-raised)] p-4 font-sans text-[1.25rem] text-[var(--color-text)]">{{ wa.preview.text }}</pre>
        <p v-if="wa.error" class="mt-3 whitespace-pre-wrap text-[1.09375rem] font-semibold text-[var(--color-danger)]">{{ wa.error }}</p>
        <p v-if="wa.sentTo" class="mt-3 text-[1.09375rem] font-semibold text-[var(--color-success)]">Sent to +{{ wa.sentTo }}</p>

        <div class="mt-6 flex justify-end gap-3">
          <button
            type="button"
            class="rounded-lg border border-[var(--color-border)] px-4 py-2 text-[1.09375rem] font-semibold text-[var(--color-text)] hover:bg-[var(--color-surface-raised)] disabled:opacity-50"
            :disabled="wa.sending"
            @click="closeWhatsApp"
          >
            {{ wa.sentTo ? 'Close' : 'Cancel' }}
          </button>
          <button
            v-if="!wa.sentTo"
            ref="sendBtnRef"
            type="button"
            class="rounded-lg bg-[#128C7E] px-4 py-2 text-[1.09375rem] font-semibold text-white hover:brightness-110 disabled:opacity-50 disabled:cursor-not-allowed"
            :disabled="!wa.preview || !waPhoneValid || wa.sending"
            @click="sendWhatsApp"
          >
            {{ wa.sending ? 'Sending…' : 'Send' }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { serverToday } from '../services/serverTime'
import { ref, reactive, computed, watch, nextTick, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { frappeGet, frappePost, getOutstandingCustomersReport, updatePartyDueDate, getDueReminderSettings, saveDueReminderSettings, setCustomerReminder } from '../api.js'
import { getWhatsAppSessionId } from '../session.js'
import { useSubwindowWatcher } from '../services/shortcutManager'
import { devCall } from '../utils/devMock.js'
import DatePickerButton from '../components/DatePickerButton.vue'
import { utils, writeFile } from 'xlsx'

import { formatDMY } from '../utils/date'
const router = useRouter()

// Opened from the dashboard tile or the Reports page; a user with only the tile cannot open Reports
function goBack() {
  if (window.history.state?.back) router.back()
  else router.push('/')
}

const loading = ref(false)
const error = ref('')
const rows = ref([])
const asOnDate = ref(serverToday())
const partyType = ref('Customer')
const focusedRowIdx = ref(-1)

const showFilters = ref(false)
const filters = reactive({ search: '', balance: '', minAmount: '', due: '' })
const filterInputClass = 'rounded-lg border border-[var(--color-border)] bg-[var(--color-surface-raised)] px-2 py-1.5 text-[1.25rem] font-normal normal-case tracking-normal text-[var(--color-text)] focus:border-[var(--color-info)] focus:outline-none'
const activeFilterCount = computed(() => Object.values(filters).filter((v) => String(v).trim() !== '').length)

function clearFilters() {
  Object.assign(filters, { search: '', balance: '', minAmount: '', due: '' })
}

function isOverdue(row) {
  return !!row.due_date && row.due_date < serverToday()
}

const filteredRows = computed(() => {
  const search = filters.search.trim().toLowerCase()
  const min = Number(filters.minAmount) || 0
  const today = serverToday()
  const matches = rows.value.filter((r) => {
    if (search && !`${r.customer} ${r.customer_name} ${r.phone_number}`.toLowerCase().includes(search)) return false
    if (filters.balance === 'dr' && r.outstanding_amount <= 0) return false
    if (filters.balance === 'cr' && r.outstanding_amount >= 0) return false
    if (Math.abs(r.outstanding_amount) < min) return false
    if (filters.due === 'unset') return !r.due_date
    if (filters.due && !r.due_date) return false
    if (filters.due === 'overdue') return r.due_date < today
    if (filters.due === 'today') return r.due_date === today
    if (filters.due === 'upcoming') return r.due_date > today
    return true
  })
  // Oldest due date first; equal dates keep the report's order (largest balance first)
  if (filters.due === 'overdue' || filters.due === 'upcoming') {
    matches.sort((a, b) => a.due_date.localeCompare(b.due_date))
  }
  return matches
})

watch(filters, () => {
  focusedRowIdx.value = filteredRows.value.length > 0 ? 0 : -1
})

const totalDebit = computed(() => filteredRows.value.reduce((sum, r) => sum + (r.outstanding_amount > 0 ? r.outstanding_amount : 0), 0))
const totalCredit = computed(() => filteredRows.value.reduce((sum, r) => sum + (r.outstanding_amount < 0 ? Math.abs(r.outstanding_amount) : 0), 0))

// Party type and date the rows on screen were loaded with; row actions use these, not the pickers
let loaded = { partyType: 'Customer', asOnDate: '' }
let fetchId = 0

async function fetchData() {
  const id = ++fetchId
  const request = { partyType: partyType.value, asOnDate: asOnDate.value }
  loading.value = true
  error.value = ''
  try {
    const res = await getOutstandingCustomersReport(request.asOnDate, request.partyType)
    if (id !== fetchId) return
    loaded = request
    rows.value = res.rows || []
    focusedRowIdx.value = filteredRows.value.length > 0 ? 0 : -1
  } catch (e) {
    if (id === fetchId) error.value = e.message || 'Failed to fetch outstanding balances report'
  } finally {
    if (id === fetchId) loading.value = false
  }
}

// ── Due date ──
const savingDue = reactive(new Set())

async function saveDueDate(row, dueDate) {
  if (dueDate === row.due_date || savingDue.has(row.customer)) return
  savingDue.add(row.customer)
  try {
    const res = await updatePartyDueDate(loaded.partyType, row.customer, dueDate)
    row.due_date = res.due_date
    // A due date filter can drop the row, leaving the focus past the end
    focusedRowIdx.value = Math.min(focusedRowIdx.value, filteredRows.value.length - 1)
  } catch (e) {
    alert(`Could not save the due date for ${row.customer_name}:\n${e.message}`)
  } finally {
    savingDue.delete(row.customer)
  }
}

// ── Automatic due date reminder (customers only) ──
const reminder = ref(null) // { enabled, time, session, last_run, last_result, can_edit }
const reminderError = ref('')
const reminderTime = ref('') // what the time box shows; reminder.time is what is saved
const savingRemind = reactive(new Set())
const showReminderColumn = computed(() => partyType.value === 'Customer')

async function loadReminder() {
  try {
    reminder.value = await getDueReminderSettings()
    reminderTime.value = reminder.value.time
  } catch (e) {
    // The report itself works without it
    console.error('Could not load the reminder settings', e)
  }
}

// One save at a time, in order: leaving the time box for the checkbox starts two
let reminderSaves = Promise.resolve()

function saveReminder(change) {
  reminderSaves = reminderSaves.then(async () => {
    const next = { enabled: reminder.value.enabled, time: reminder.value.time, ...change }
    if (next.enabled === reminder.value.enabled && next.time === reminder.value.time) return
    reminderError.value = ''
    try {
      reminder.value = await saveDueReminderSettings(next.enabled, next.time, getWhatsAppSessionId())
    } catch (e) {
      reminderError.value = e.message || 'Could not save the reminder settings'
      reminderTime.value = reminder.value.time
    }
  })
  return reminderSaves
}

async function toggleReminder(e) {
  const box = e.target
  await saveReminder({ enabled: box.checked, time: reminderTime.value || reminder.value.time })
  // On failure the box goes back to what is saved
  box.checked = reminder.value.enabled
}

// On leaving the box or Enter, not on change: that fires for every half-typed time (11 passes 01)
function saveReminderTime() {
  if (!reminderTime.value) reminderTime.value = reminder.value.time
  else saveReminder({ time: reminderTime.value })
}

async function toggleRowReminder(row, e) {
  const box = e.target
  savingRemind.add(row.customer)
  try {
    row.auto_reminder = (await setCustomerReminder(row.customer, box.checked)).auto_reminder
  } catch (err) {
    box.checked = row.auto_reminder
    alert(`Could not save the reminder setting for ${row.customer_name}:\n${err.message}`)
  } finally {
    savingRemind.delete(row.customer)
  }
}

// ── WhatsApp balance message ──
const wa = ref(null) // { row, args, loading, preview, phone, sending, error, sentTo }
const sendBtnRef = ref(null)

const phoneInputRef = ref(null)

const waPhoneValid = computed(() => String(wa.value?.phone || '').replace(/\D/g, '').length >= 10)
const waPhoneNote = computed(() => {
  const p = wa.value?.preview
  if (p && !p.enabled) return 'WhatsApp is disabled for this customer. Type a number to send to it once.'
  if (p && !p.phone) return 'No number on file. Type one to send to it once.'
  return 'A changed number is used for this message only, not saved.'
})

async function openWhatsApp(row, idx) {
  focusedRowIdx.value = idx
  const args = { party_type: loaded.partyType, party: row.customer, as_on_date: loaded.asOnDate }
  const company = localStorage.getItem('wb-company')
  if (company) args.company = company
  wa.value = { row, args, loading: true, preview: null, phone: '', sending: false, error: '', sentTo: '' }
  const state = wa.value
  try {
    state.preview = await frappeGet('ssplbilling.api.whatsapp_api.preview_outstanding_balance', args)
    // A disabled customer's saved number is not offered; the operator types one
    state.phone = state.preview.enabled ? state.preview.phone : ''
  } catch (e) {
    state.error = e.message || 'Could not prepare the message'
  } finally {
    state.loading = false
  }
  await nextTick()
  if (wa.value === state) (state.phone ? sendBtnRef : phoneInputRef).value?.focus()
}

async function sendWhatsApp() {
  const state = wa.value
  if (!state?.preview || !waPhoneValid.value || state.sending || state.sentTo) return
  state.sending = true
  state.error = ''
  try {
    const method = 'ssplbilling.api.whatsapp_api.send_outstanding_balance'
    const args = { ...state.args, phone: state.phone, session_id: getWhatsAppSessionId() }
    const sent = await devCall(method, args, () => frappePost(method, args, { silent: true }))
    state.sentTo = sent.phone
  } catch (e) {
    state.error = e.message || 'WhatsApp send failed'
  } finally {
    state.sending = false
  }
}

function closeWhatsApp() {
  if (!wa.value?.sending) wa.value = null
}

useSubwindowWatcher(computed(() => !!wa.value), { ESCAPE: closeWhatsApp })

function formatCurrency(val) {
  return new Intl.NumberFormat('en-IN', { maximumFractionDigits: 0 }).format(val || 0)
}

function exportToExcel() {
  if (!filteredRows.value.length) return

  const labelCode = partyType.value === 'Customer' ? 'Customer Code' : (partyType.value === 'Supplier' ? 'Supplier Code' : 'Employee Code')
  const labelName = partyType.value === 'Customer' ? 'Customer Name' : (partyType.value === 'Supplier' ? 'Supplier Name' : 'Employee Name')
  const sheetTitle = partyType.value === 'Customer' ? 'Outstanding Customers' : (partyType.value === 'Supplier' ? 'Outstanding Suppliers' : 'Outstanding Employees')

  const headers = ['S.No', labelCode, labelName, 'Phone Number', 'Debit (Dr)', 'Credit (Cr)', 'Last Transaction Date', 'Due Date']
  const data = filteredRows.value.map((r, idx) => {
    const isCr = (r.outstanding_amount || 0) < 0
    const amt = Math.abs(Math.round(r.outstanding_amount || 0))
    return [
      idx + 1,
      r.customer,
      r.customer_name,
      r.phone_number || '',
      isCr ? '' : amt,
      isCr ? amt : '',
      formatDMY(r.last_transaction_date, ''),
      formatDMY(r.due_date, ''),
    ]
  })
  data.push(['', '', 'GRAND TOTAL', '', Math.round(totalDebit.value || 0), Math.round(totalCredit.value || 0), '', ''])

  const wb = utils.book_new()
  const ws = utils.aoa_to_sheet([headers, ...data])
  ws['!cols'] = [{ wch: 8 }, { wch: 20 }, { wch: 35 }, { wch: 18 }, { wch: 20 }, { wch: 20 }, { wch: 18 }, { wch: 14 }]
  utils.book_append_sheet(wb, ws, sheetTitle)

  writeFile(wb, `Outstanding${partyType.value}s_asOn_${asOnDate.value}.xlsx`)
}

function scrollToRow(idx) {
  const el = document.querySelector(`[data-row-index="${idx}"]`)
  if (el) {
    el.scrollIntoView({ block: 'nearest', behavior: 'smooth' })
  }
}

function handleKeyDown(e) {
  if (filteredRows.value.length === 0 || loading.value || wa.value) return
  // Arrow keys belong to the filter boxes and date pickers while one has focus
  if (e.target instanceof Element && e.target.closest('input:not([type=checkbox]), select, textarea')) return

  if (e.key === 'ArrowDown') {
    e.preventDefault()
    if (focusedRowIdx.value === -1) {
      focusedRowIdx.value = 0
    } else {
      focusedRowIdx.value = Math.min(focusedRowIdx.value + 1, filteredRows.value.length - 1)
    }
    scrollToRow(focusedRowIdx.value)
  } else if (e.key === 'ArrowUp') {
    e.preventDefault()
    if (focusedRowIdx.value === -1) {
      focusedRowIdx.value = 0
    } else {
      focusedRowIdx.value = Math.max(focusedRowIdx.value - 1, 0)
    }
    scrollToRow(focusedRowIdx.value)
  }
}

onMounted(() => {
  fetchData()
  loadReminder()
  window.addEventListener('keydown', handleKeyDown)
})

onUnmounted(() => {
  window.removeEventListener('keydown', handleKeyDown)
})
</script>

<style scoped>
.overflow-x-auto {
  scrollbar-width: thin;
  scrollbar-color: var(--color-border) transparent;
}
.overflow-x-auto::-webkit-scrollbar {
  height: 6px;
}
.overflow-x-auto::-webkit-scrollbar-track {
  background: transparent;
}
.overflow-x-auto::-webkit-scrollbar-thumb {
  background-color: var(--color-border);
  border-radius: 20px;
}
</style>
