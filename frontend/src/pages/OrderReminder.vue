<template>
  <div class="flex h-screen flex-col text-[20px] bg-[var(--color-bg)] overflow-hidden">
    <header class="shrink-0 flex flex-wrap items-center justify-between gap-3 border-b border-[var(--color-border)] bg-[var(--color-surface)] px-6 py-3">
      <div class="flex items-center gap-4">
        <button
          class="rounded-lg px-3 py-1.5 text-[17.5px] font-semibold text-[var(--color-text-muted)] hover:bg-[var(--color-surface-raised)] hover:text-[var(--color-text)] transition-colors"
          @click="router.push('/')"
        >
          &larr; Dashboard
        </button>
        <div>
          <h1 class="text-[22.5px] font-bold text-[var(--color-text)] uppercase tracking-wider">Order Reminder</h1>
          <p class="text-[12.5px] text-[var(--color-text-muted)] uppercase tracking-widest font-medium">Suppliers to order from, and when</p>
        </div>
      </div>
      <div class="flex items-center gap-3">
        <select
          v-if="companies.length > 1"
          v-model="company"
          class="rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2 text-[17.5px] font-semibold text-[var(--color-text)] outline-none focus:border-[var(--color-info)]"
          @change="stockCheckedAt = ''; load()"
        >
          <option v-for="c in companies" :key="c" :value="c">{{ c }}</option>
        </select>
        <span v-else class="text-[17.5px] font-semibold text-[var(--color-text-muted)]">{{ company }}</span>
        <span class="hidden lg:inline text-[15px] text-[var(--color-text-muted)]">
          <kbd :class="kbdCls">F2</kbd> New
          <kbd :class="[kbdCls, 'ml-2']">F8</kbd> Save
          <kbd :class="[kbdCls, 'ml-2']">Esc</kbd> Back
        </span>
      </div>
    </header>

    <main class="flex-1 overflow-hidden grid grid-cols-1 text-[var(--color-text)]" :class="editing ? 'lg:grid-cols-[1fr_540px]' : ''">
      <!-- Reminder list -->
      <section class="flex flex-col overflow-hidden">
        <div class="flex gap-1 border-b border-[var(--color-border)] bg-[var(--color-surface)] px-3 pt-3">
          <button
            v-for="t in TABS"
            :key="t.key"
            class="flex items-center gap-2 rounded-t-lg px-4 py-2 text-[17.5px] font-bold uppercase tracking-wider transition-colors"
            :class="tab === t.key
              ? 'bg-[var(--color-info)] text-[var(--color-text-on-highlight)]'
              : 'text-[var(--color-text-muted)] hover:bg-[var(--color-surface-raised)] hover:text-[var(--color-text)]'"
            @click="tab = t.key"
          >
            {{ t.label }}
            <span
              v-if="t.key === 'periodic' && (counts.overdue || counts.due)"
              class="rounded-full bg-[var(--color-danger)] px-2 py-0.5 text-[12.5px] text-white"
            >{{ (counts.overdue || 0) + (counts.due || 0) }}</span>
            <span
              v-if="t.key === 'stock' && lowSupplierCount"
              class="rounded-full bg-[var(--color-danger)] px-2 py-0.5 text-[12.5px] text-white"
            >{{ lowSupplierCount }}</span>
          </button>
        </div>

        <div class="flex flex-wrap items-center gap-2 border-b border-[var(--color-border)] bg-[var(--color-surface)] p-3">
          <input ref="searchInput" v-model="query" :class="[inputCls, 'max-w-sm']" placeholder="Search supplier..." />
          <div v-if="tab === 'periodic'" class="flex flex-wrap gap-1.5 text-[15px] font-bold uppercase tracking-wider">
            <span v-if="counts.overdue" class="rounded-full bg-[var(--color-danger)] px-3 py-1 text-white">{{ counts.overdue }} overdue</span>
            <span v-if="counts.due" class="rounded-full bg-[var(--color-warning)] px-3 py-1 text-white">{{ counts.due }} due</span>
            <span v-if="counts.snoozed" class="rounded-full bg-[var(--color-surface-raised)] px-3 py-1 text-[var(--color-text-muted)]">{{ counts.snoozed }} snoozed</span>
          </div>
          <button
            class="ml-auto shrink-0 rounded-lg bg-[var(--color-info)] px-4 py-2 text-[17.5px] font-bold uppercase tracking-wider text-[var(--color-text-on-highlight)] hover:bg-[var(--color-info)]/80 active:scale-95"
            @click="newReminder"
          >
            + Add Supplier
          </button>
        </div>

        <div v-if="tab === 'periodic'" class="flex-1 overflow-y-auto p-4 space-y-5">
          <div v-if="loading"class="p-4 text-[17.5px] text-[var(--color-text-muted)] animate-pulse">Loading…</div>
          <div v-else-if="!reminders.length" class="mx-auto mt-16 max-w-md text-center">
            <div class="text-6xl mb-3">🗓️</div>
            <h2 class="text-[22.5px] font-bold">No order reminders yet</h2>
            <p class="mt-1 text-[17.5px] text-[var(--color-text-muted)]">Add a supplier and say how often you order from them. It shows up here on its ordering day.</p>
          </div>
          <div v-else-if="!groups.length" class="p-4 text-[17.5px] italic text-[var(--color-text-muted)]">No supplier matches "{{ query }}".</div>

          <div v-for="group in groups" :key="group.key">
            <h2 class="mb-2 flex items-center gap-2 text-[15px] font-bold uppercase tracking-widest" :class="group.titleCls">
              {{ group.title }}
              <span class="rounded-full bg-[var(--color-surface-raised)] px-2 py-0.5 text-[var(--color-text-muted)]">{{ group.rows.length }}</span>
            </h2>
            <div class="overflow-hidden rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] shadow-sm">
              <div
                v-for="r in group.rows"
                :key="r.name"
                class="flex flex-wrap items-center gap-x-4 gap-y-2 border-b border-[var(--color-border)]/50 px-4 py-3 last:border-b-0 cursor-pointer transition-colors"
                :class="form.name === r.name && editing
                  ? 'bg-[var(--color-info)] text-[var(--color-text-on-highlight)]'
                  : 'hover:bg-[var(--color-surface-raised)]'"
                @click="editReminder(r)"
              >
                <div class="min-w-0 flex-1 basis-56">
                  <div class="truncate text-[22.5px] font-bold">{{ r.supplier_name }}</div>
                  <div class="truncate text-[15px] opacity-70">
                    {{ r.schedule }}<template v-if="r.lead_days"> · remind {{ r.lead_days }}d before</template><template v-if="r.assigned_to"> · {{ userLabel(r.assigned_to) }}</template>
                  </div>
                  <div v-if="r.notes" class="truncate text-[15px] italic opacity-70">{{ r.notes }}</div>
                </div>

                <div class="w-44 shrink-0">
                  <div class="text-[12.5px] font-bold uppercase tracking-wider opacity-60">{{ r.status === 'disabled' ? 'Status' : 'Order on' }}</div>
                  <div class="font-mono font-bold">{{ r.status === 'disabled' ? 'Off' : fmtDate(r.due_date) }}</div>
                  <div class="text-[15px] font-bold" :class="form.name === r.name && editing ? '' : dueCls(r)">{{ dueText(r) }}</div>
                </div>

                <div class="w-48 shrink-0">
                  <div class="text-[12.5px] font-bold uppercase tracking-wider opacity-60">Last PO</div>
                  <template v-if="r.last_po">
                    <div class="font-mono font-bold">{{ fmtDate(r.last_po_date) }}<span v-if="r.last_po_is_draft" class="ml-1 text-[12.5px] uppercase opacity-70">draft</span></div>
                    <div class="font-mono text-[15px] opacity-70">{{ money(r.last_po_amount) }}</div>
                  </template>
                  <div v-else class="text-[17.5px] italic opacity-60">None</div>
                  <div v-if="r.last_action" class="truncate text-[12.5px] opacity-70" :title="r.last_note || ''">
                    {{ r.last_action }} {{ fmtDate(r.last_action_on) }}<template v-if="r.last_note"> · {{ r.last_note }}</template>
                  </div>
                </div>

                <div v-if="r.status !== 'disabled'" class="flex shrink-0 flex-wrap gap-1.5" @click.stop>
                  <button :class="[btnCls, 'bg-[var(--color-info)] text-[var(--color-text-on-highlight)]']" :disabled="busy" @click="createPo(r)">Create PO</button>
                  <button :class="[btnCls, 'bg-[var(--color-success)] text-white']" :disabled="busy" @click="markOrdered(r)">Ordered</button>
                  <button :class="[btnCls, 'bg-[var(--color-surface-raised)] text-[var(--color-text)]']" :disabled="busy" @click="skip(r)">Skip</button>
                  <button
                    v-if="r.status === 'due' || r.status === 'overdue'"
                    :class="[btnCls, 'bg-[var(--color-surface-raised)] text-[var(--color-text)]']"
                    :disabled="busy"
                    @click="snooze(r)"
                  >
                    Snooze
                  </button>
                </div>
              </div>
            </div>
          </div>
        </div>

        <!-- Stock based order: suppliers added here whose items are at or below Min (safety) stock -->
        <div v-else class="flex-1 overflow-y-auto p-4 space-y-5">
          <div class="flex flex-wrap items-center gap-3 rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-4 shadow-sm">
            <button
              class="shrink-0 rounded-lg bg-[var(--color-warning)] px-5 py-2 text-[17.5px] font-bold uppercase tracking-wider text-white shadow-md hover:brightness-110 active:scale-95 disabled:opacity-50"
              :disabled="stockChecking || !stockSuppliers.length"
              @click="checkStock"
            >
              {{ stockChecking ? 'Checking…' : 'Check Min Stock' }}
            </button>
            <div class="min-w-0 flex-1 text-[15px] text-[var(--color-text-muted)]">
              Checks the items linked to the {{ stockSuppliers.length }} supplier{{ stockSuppliers.length === 1 ? '' : 's' }} in this tab against their Min (safety) stock.
              <div class="font-semibold">
                {{ scopeLabel }}<template v-if="stockCheckedAt"> · checked at {{ stockCheckedAt }}</template>
              </div>
            </div>
          </div>

          <div v-if="loading" class="p-4 text-[17.5px] text-[var(--color-text-muted)] animate-pulse">Loading…</div>
          <div v-else-if="!stockSuppliers.length" class="mx-auto mt-16 max-w-md text-center">
            <div class="text-6xl mb-3">📦</div>
            <h2 class="text-[22.5px] font-bold">No stock based suppliers yet</h2>
            <p class="mt-1 text-[17.5px] text-[var(--color-text-muted)]">Add the suppliers you order from when stock runs low. Their items are checked against their Min stock here.</p>
          </div>
          <div v-else-if="!stockCheckedAt" class="text-[17.5px] italic text-[var(--color-text-muted)]">
            Press <b>Check Min Stock</b> to find suppliers with items at or below Min stock.
          </div>
          <div v-if="stockSuppliers.length && !stockGroups.length" class="p-4 text-[17.5px] italic text-[var(--color-text-muted)]">No supplier matches "{{ query }}".</div>

          <div v-for="group in stockGroups" :key="group.key">
            <h2 class="mb-2 flex items-center gap-2 text-[15px] font-bold uppercase tracking-widest" :class="group.titleCls">
              {{ group.title }}
              <span class="rounded-full bg-[var(--color-surface-raised)] px-2 py-0.5 text-[var(--color-text-muted)]">{{ group.rows.length }}</span>
            </h2>
            <div class="overflow-hidden rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] shadow-sm">
              <div v-for="s in group.rows" :key="s.supplier" class="border-b border-[var(--color-border)]/50 last:border-b-0">
                <div
                  class="flex flex-wrap items-center gap-x-4 gap-y-2 px-4 py-3 transition-colors cursor-pointer"
                  :class="form.name === s.name && editing
                    ? 'bg-[var(--color-info)] text-[var(--color-text-on-highlight)]'
                    : expanded[s.supplier] ? 'bg-[var(--color-surface-raised)]' : 'hover:bg-[var(--color-surface-raised)]'"
                  @click="editStockSupplier(s)"
                >
                  <div class="min-w-0 flex-1 basis-56">
                    <div class="flex items-center gap-2">
                      <span class="truncate text-[22.5px] font-bold">{{ s.supplier_name }}</span>
                      <span v-if="s.low.length" class="shrink-0 rounded-full bg-[var(--color-danger)] px-2.5 py-0.5 text-[15px] font-bold text-white">
                        {{ s.low.length }} item{{ s.low.length === 1 ? '' : 's' }} below min
                      </span>
                    </div>
                    <div v-if="s.low.length && !expanded[s.supplier]" class="truncate text-[15px] opacity-70">
                      {{ s.low.map(i => i.item_name).join(', ') }}
                    </div>
                    <div class="text-[15px] opacity-60">
                      {{ s.linked }} item{{ s.linked === 1 ? '' : 's' }} linked<template v-if="stockCheckedAt"> · {{ s.withMin }} with Min stock set</template>
                    </div>
                    <div v-if="s.notes" class="truncate text-[15px] italic opacity-70">{{ s.notes }}</div>
                  </div>
                  <div class="flex shrink-0 items-center gap-2" @click.stop>
                    <button :class="[btnCls, 'bg-[var(--color-info)] text-[var(--color-text-on-highlight)]']" :disabled="!s.linked" @click="createPo(s)">Create PO</button>
                    <button
                      v-if="s.low.length"
                      :class="[btnCls, 'bg-[var(--color-surface-raised)] text-[var(--color-text)]']"
                      @click="expanded[s.supplier] = !expanded[s.supplier]"
                    >
                      {{ expanded[s.supplier] ? 'Hide' : 'Items' }}
                    </button>
                  </div>
                </div>

                <table v-if="expanded[s.supplier]" class="w-full text-[17.5px]">
                  <thead class="bg-[var(--color-surface-raised)] text-[12.5px] uppercase tracking-wider text-[var(--color-text-muted)]">
                    <tr>
                      <th class="px-4 py-1.5 text-left">Item</th>
                      <th class="px-3 py-1.5 text-right">Stock</th>
                      <th class="px-3 py-1.5 text-right">Min</th>
                      <th class="px-3 py-1.5 text-right">Max</th>
                      <th class="px-4 py-1.5 text-right">Suggested</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="i in s.low" :key="i.item_code" class="border-t border-[var(--color-border)]/50">
                      <td class="px-4 py-1.5">
                        <div class="font-semibold">{{ i.item_name }}</div>
                        <div v-if="i.item_name !== i.item_code" class="font-mono text-[12.5px] opacity-60">{{ i.item_code }}</div>
                      </td>
                      <td class="px-3 py-1.5 text-right font-mono font-bold" :class="i.stock <= 0 ? 'text-[var(--color-danger)]' : 'text-[var(--color-warning)]'">{{ qtyFmt(i.stock) }}</td>
                      <td class="px-3 py-1.5 text-right font-mono">{{ qtyFmt(i.safety_stock) }}</td>
                      <td class="px-3 py-1.5 text-right font-mono">{{ i.max_stock ? qtyFmt(i.max_stock) : '—' }}</td>
                      <td class="px-4 py-1.5 text-right font-mono font-bold">{{ qtyFmt(i.suggested) }} <span class="text-[12.5px] font-normal opacity-60">{{ i.uom }}</span></td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        </div>
      </section>

      <!-- Editor -->
      <aside v-if="editing" class="overflow-y-auto border-t lg:border-t-0 lg:border-l border-[var(--color-border)] bg-[var(--color-surface)] p-5 space-y-4">
        <div class="flex items-center justify-between border-b border-[var(--color-border)] pb-3">
          <h2 class="text-[25px] font-bold">{{ editKind === 'stock' ? (form.name ? 'Edit Stock Supplier' : 'New Stock Supplier') : (form.name ? 'Edit Reminder' : 'New Reminder') }}</h2>
          <button class="rounded-lg px-2 py-1 text-[17.5px] font-semibold text-[var(--color-text-muted)] hover:bg-[var(--color-surface-raised)]" @click="closeEditor">✕</button>
        </div>

        <div class="relative">
          <label :class="labelCls">Supplier *</label>
          <input
            ref="supplierInput"
            v-model="supplierQuery"
            :class="inputCls"
            :disabled="!!form.name"
            placeholder="Type supplier name..."
            @input="searchSupplier"
            @keydown.down.prevent="supplierHighlight = Math.min(supplierHighlight + 1, supplierResults.length - 1)"
            @keydown.up.prevent="supplierHighlight = Math.max(supplierHighlight - 1, 0)"
            @keydown.enter.prevent="supplierResults[supplierHighlight] && pickSupplier(supplierResults[supplierHighlight])"
          />
          <div v-if="supplierResults.length" class="absolute z-20 mt-1 max-h-60 w-full overflow-y-auto rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] shadow-xl">
            <button
              v-for="(s, i) in supplierResults"
              :key="s.name"
              class="block w-full truncate px-3 py-2 text-left text-[17.5px] font-semibold"
              :class="i === supplierHighlight ? 'bg-[var(--color-info)] text-[var(--color-text-on-highlight)]' : 'hover:bg-[var(--color-surface-raised)]'"
              @click="pickSupplier(s)"
            >
              {{ s.label }}
            </button>
          </div>
        </div>

        <template v-if="editKind === 'periodic'">
        <div>
          <label :class="labelCls">Ordering Frequency</label>
          <div class="grid grid-cols-3 gap-1.5">
            <button v-for="f in FREQUENCIES" :key="f" :class="chipCls(form.frequency === f)" @click="form.frequency = f">{{ f }}</button>
          </div>
        </div>

        <div v-if="form.frequency === 'Weekly'">
          <label :class="labelCls">Ordering Days</label>
          <div class="grid grid-cols-7 gap-1">
            <button v-for="d in WEEKDAYS" :key="d" :class="chipCls(form.weekdays.includes(d))" @click="toggle(form.weekdays, d)">{{ d.slice(0, 3) }}</button>
          </div>
        </div>

        <div v-else-if="form.frequency === 'Monthly'">
          <label :class="labelCls">Days of Month</label>
          <div class="grid grid-cols-7 gap-1">
            <button v-for="d in 31" :key="d" :class="chipCls(form.month_days.includes(d))" @click="toggle(form.month_days, d)">{{ d }}</button>
          </div>
          <p class="mt-1 text-[15px] text-[var(--color-text-muted)]">29, 30 and 31 fall on the last day of a shorter month.</p>
        </div>

        <div v-else>
          <label :class="labelCls">Order Every (days)</label>
          <input v-model.number="form.interval_days" type="number" min="1" :class="[inputCls, 'font-mono text-[25px] font-bold']" placeholder="10" />
          <p class="mt-1 text-[15px] text-[var(--color-text-muted)]">Counted from the last order.</p>
        </div>

        <div class="grid grid-cols-2 gap-3">
          <div>
            <label :class="labelCls">Remind Before (days)</label>
            <input v-model.number="form.lead_days" type="number" min="0" :class="[inputCls, 'font-mono']" placeholder="0" />
          </div>
          <div>
            <label :class="labelCls">Start Date</label>
            <input v-model="form.start_date" type="date" :class="[inputCls, 'font-mono']" />
          </div>
        </div>

        <div>
          <label :class="labelCls">Assigned To</label>
          <select v-model="form.assigned_to" :class="inputCls">
            <option value="">Nobody</option>
            <option v-for="u in users" :key="u.name" :value="u.name">{{ u.full_name || u.name }}</option>
          </select>
        </div>
        </template>

        <div>
          <label :class="labelCls">Notes</label>
          <textarea v-model="form.notes" rows="2" :class="inputCls" placeholder="Minimum order, contact person, what to check..."></textarea>
        </div>

        <label v-if="editKind === 'periodic'" class="flex items-center gap-3 cursor-pointer">
          <input v-model="form.enabled" type="checkbox" class="h-5 w-5 accent-[var(--color-info)]" />
          <span class="text-[17.5px] font-semibold">Reminder active</span>
        </label>

        <div class="flex flex-wrap justify-end gap-3 pt-2">
          <button
            v-if="form.name"
            :disabled="busy"
            class="rounded-lg border border-[var(--color-danger)] px-5 py-2 text-[17.5px] font-bold uppercase tracking-wider text-[var(--color-danger)] hover:bg-[var(--color-danger)]/10 disabled:opacity-50"
            @click="remove"
          >
            Delete
          </button>
          <button
            :disabled="busy || !form.supplier"
            class="rounded-lg bg-[var(--color-info)] px-8 py-2 text-[17.5px] font-bold uppercase tracking-wider text-[var(--color-text-on-highlight)] shadow-md hover:bg-[var(--color-info)]/80 active:scale-95 disabled:opacity-50"
            @click="save"
          >
            {{ busy ? 'Saving…' : (form.name ? 'Update (F8)' : 'Create (F8)') }}
          </button>
        </div>
      </aside>
    </main>

    <AutoPoGenerator
      v-if="poReminder"
      :supplier="poReminder.supplier"
      :supplier-name="poReminder.supplier_name"
      @close="poReminder = null"
      @forecast-updated="stockCheckedAt && checkStock()"
      @generate="generatePo"
    />

    <div
      v-if="toast"
      class="fixed bottom-6 right-6 z-50 rounded-lg px-4 py-3 text-[17.5px] font-medium text-white shadow-lg"
      :class="toast.type === 'error' ? 'bg-[var(--color-danger)]' : 'bg-[var(--color-success)]'"
    >
      {{ toast.message }}
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, computed, watch, nextTick, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { frappeGet, frappePost } from '../api.js'
import AutoPoGenerator from '../components/AutoPoGenerator.vue'
import { serverToday } from '../services/serverTime'
import { refreshItemCache, lookupBillableItem } from '../services/itemCache.js'
import { reorderQty } from '../utils/reorderQty'

const router = useRouter()
const API = 'ssplbilling.api.order_reminder_api'
const FREQUENCIES = ['Weekly', 'Monthly', 'Every N Days']
const WEEKDAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
const UPCOMING_DAYS = 7
const TABS = [
  { key: 'periodic', label: 'Periodic Order' },
  { key: 'stock', label: 'Stock Based Order' },
]
// Same stock scope as the Auto PO window, so both show the same numbers
const storedWarehouse = localStorage.getItem('wb-warehouse') || ''
const warehouse = storedWarehouse === 'None' ? '' : storedWarehouse

const inputCls = 'w-full rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2 text-[var(--color-text)] outline-none focus:border-[var(--color-info)] disabled:opacity-60'
const labelCls = 'block text-[15px] font-semibold uppercase tracking-wider text-[var(--color-text-muted)] mb-1'
const kbdCls = 'rounded border border-[var(--color-border)] bg-[var(--color-surface-raised)] px-1 py-0.5 font-mono text-[var(--color-text)]'
const btnCls = 'rounded-lg px-3 py-1.5 text-[15px] font-bold uppercase tracking-wider shadow-sm hover:brightness-110 active:scale-95 disabled:opacity-50'
// Selected = filled, never just an outline
const chipCls = on => [
  'rounded-lg px-1 py-2 text-[17.5px] font-bold transition-colors',
  on ? 'bg-[var(--color-info)] text-[var(--color-text-on-highlight)]' : 'bg-[var(--color-surface-raised)] text-[var(--color-text)] hover:brightness-110',
]

const company = ref(localStorage.getItem('wb-company') || '')
const companies = ref([])
const reminders = ref([])
const counts = ref({})
const users = ref([])
const loading = ref(false)
const busy = ref(false)
const query = ref('')
const toast = ref(null)
const editing = ref(false)
const poReminder = ref(null) // reminder the Auto PO window is open for

const tab = ref(localStorage.getItem('wb-order-reminder-tab') === 'stock' ? 'stock' : 'periodic')
watch(tab, t => localStorage.setItem('wb-order-reminder-tab', t))
const stockSuppliers = ref([]) // suppliers of the Stock Based Order tab, with their item codes
const editKind = ref('periodic') // which tab the editor adds to / edits
watch(tab, () => { if (editing.value) closeEditor() })
const stockChecking = ref(false)
const stockCheckedAt = ref('')
const expanded = reactive({})

const searchInput = ref(null)
const supplierInput = ref(null)
const supplierQuery = ref('')
const supplierResults = ref([])
const supplierHighlight = ref(0)

const blankForm = () => ({
  name: '', supplier: '', frequency: 'Weekly', weekdays: [], month_days: [], interval_days: '',
  lead_days: 0, start_date: serverToday(), assigned_to: '', notes: '', enabled: true,
})
const form = reactive(blankForm())

function showToast(message, type = 'success') {
  toast.value = { message, type }
  setTimeout(() => { if (toast.value?.message === message) toast.value = null }, 3500)
}

const scopeLabel = computed(() => [company.value, warehouse || 'All warehouses'].filter(Boolean).join(' · '))
const qtyFmt = v => (Number(v) || 0).toLocaleString('en-IN', { maximumFractionDigits: 3 })
const userLabel = id => users.value.find(u => u.name === id)?.full_name || id
const money = v => (Number(v) || 0).toLocaleString('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 })
function fmtDate(iso) {
  if (!iso) return '—'
  const [y, m, d] = String(iso).split('-').map(Number)
  return new Date(y, m - 1, d).toLocaleDateString('en-IN', { weekday: 'short', day: '2-digit', month: 'short' })
}

function dueText(r) {
  if (r.status === 'disabled') return 'Reminder off'
  const n = r.days_to_due
  if (n == null) return ''
  const when = n === 0 ? 'Today' : n === 1 ? 'Tomorrow' : n > 1 ? `In ${n} days` : `${-n} day${n === -1 ? '' : 's'} late`
  return r.status === 'snoozed' ? `${when} · snoozed to ${fmtDate(r.snooze_until)}` : when
}
function dueCls(r) {
  if (r.status === 'overdue') return 'text-[var(--color-danger)]'
  if (r.status === 'due') return 'text-[var(--color-warning)]'
  return 'text-[var(--color-text-muted)]'
}

const groups = computed(() => {
  const q = query.value.trim().toLowerCase()
  const rows = q ? reminders.value.filter(r => r.supplier_name.toLowerCase().includes(q)) : reminders.value
  const byDue = (a, b) => (a.due_date || '').localeCompare(b.due_date || '') || a.supplier_name.localeCompare(b.supplier_name)
  const pick = fn => rows.filter(fn).sort(byDue)
  const soon = r => r.status === 'upcoming' && r.days_to_due != null && r.days_to_due <= UPCOMING_DAYS
  return [
    { key: 'overdue', title: 'Overdue', titleCls: 'text-[var(--color-danger)]', rows: pick(r => r.status === 'overdue') },
    { key: 'due', title: 'Order Now', titleCls: 'text-[var(--color-warning)]', rows: pick(r => r.status === 'due') },
    { key: 'snoozed', title: 'Snoozed', titleCls: 'text-[var(--color-text-muted)]', rows: pick(r => r.status === 'snoozed') },
    { key: 'soon', title: `Next ${UPCOMING_DAYS} Days`, titleCls: 'text-[var(--color-text)]', rows: pick(soon) },
    { key: 'later', title: 'Later', titleCls: 'text-[var(--color-text-muted)]', rows: pick(r => r.status === 'upcoming' && !soon(r)) },
    { key: 'disabled', title: 'Switched Off', titleCls: 'text-[var(--color-text-muted)]', rows: pick(r => r.status === 'disabled') },
  ].filter(g => g.rows.length)
})

const lowSupplierCount = computed(() => stockRows.value.filter(s => s.low.length).length)

const stockGroups = computed(() => {
  const q = query.value.trim().toLowerCase()
  const rows = q ? stockRows.value.filter(s => s.supplier_name.toLowerCase().includes(q)) : stockRows.value
  const byName = (a, b) => a.supplier_name.localeCompare(b.supplier_name)
  if (!stockCheckedAt.value) {
    return rows.length ? [{ key: 'all', title: 'Suppliers', titleCls: 'text-[var(--color-text)]', rows }] : []
  }
  return [
    {
      key: 'low', title: 'Below Min Stock', titleCls: 'text-[var(--color-danger)]',
      rows: rows.filter(s => s.low.length).sort((a, b) => b.low.length - a.low.length || byName(a, b)),
    },
    { key: 'ok', title: 'Stock OK', titleCls: 'text-[var(--color-text-muted)]', rows: rows.filter(s => !s.low.length).sort(byName) },
  ].filter(g => g.rows.length)
})

function stockOf(item) {
  if (warehouse) return Number(item.stock) || 0
  return (item.warehouse_stock || []).reduce((sum, w) => sum + (Number(w.qty) || 0), 0)
}

function stockItem(item) {
  const stock = stockOf(item)
  return {
    item_code: item.item_code,
    item_name: item.item_name || item.item_code,
    uom: item.uom || 'Nos',
    stock,
    safety_stock: Number(item.safety_stock) || 0,
    max_stock: Number(item.custom_max_stock) || 0,
    suggested: reorderQty({
      stock,
      safetyStock: item.safety_stock,
      maxStock: item.custom_max_stock,
      minOrderQty: item.min_order_qty,
    }),
  }
}

// Worked out from the item cache once checked; re-run when a check is done or the list changes
const stockRows = computed(() => {
  const checked = !!stockCheckedAt.value
  return stockSuppliers.value.map(s => {
    const items = checked ? s.items.map(code => lookupBillableItem(code)).filter(Boolean).map(stockItem) : []
    // Most short first: furthest below Min, then by name
    const low = items
      .filter(i => i.safety_stock > 0 && i.stock <= i.safety_stock)
      .sort((a, b) => (a.stock - a.safety_stock) - (b.stock - b.safety_stock) || a.item_name.localeCompare(b.item_name))
    return { ...s, linked: s.items.length, withMin: items.filter(i => i.safety_stock > 0).length, low }
  })
})

async function checkStock() {
  if (stockChecking.value) return
  stockChecking.value = true
  try {
    await Promise.all([loadStockSuppliers(), refreshItemCache('Purchase', null, warehouse || 'None')])
    stockCheckedAt.value = new Date().toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit', second: '2-digit' })
    const n = lowSupplierCount.value
    showToast(n ? `${n} supplier${n === 1 ? ' has' : 's have'} items below Min stock` : 'All items are above Min stock')
  } catch (e) {
    showToast(e.message || 'Could not check stock', 'error')
  } finally {
    stockChecking.value = false
  }
}

async function loadStockSuppliers() {
  stockSuppliers.value = (await frappeGet(`${API}.get_stock_suppliers`, { company: company.value })) || []
}

async function load() {
  loading.value = !reminders.value.length && !stockSuppliers.value.length
  try {
    const data = await frappeGet(`${API}.get_reminders`, { company: company.value })
    company.value = data.company
    companies.value = data.companies || []
    reminders.value = data.reminders || []
    counts.value = data.counts || {}
    await loadStockSuppliers()
  } catch (e) {
    showToast(e.message || 'Could not load reminders', 'error')
  } finally {
    loading.value = false
  }
}

function toggle(list, value) {
  const i = list.indexOf(value)
  if (i >= 0) list.splice(i, 1)
  else list.push(value)
}

function newReminder() {
  editKind.value = tab.value
  Object.assign(form, blankForm())
  supplierQuery.value = ''
  supplierResults.value = []
  editing.value = true
  nextTick(() => supplierInput.value?.focus())
}

function editReminder(r) {
  editKind.value = 'periodic'
  Object.assign(form, blankForm(), {
    name: r.name,
    supplier: r.supplier,
    frequency: r.frequency,
    weekdays: [...(r.weekday_list || [])],
    month_days: [...(r.month_day_list || [])],
    interval_days: r.interval_days || '',
    lead_days: r.lead_days || 0,
    start_date: r.start_date || serverToday(),
    assigned_to: r.assigned_to || '',
    notes: r.notes || '',
    enabled: !!r.enabled,
  })
  supplierQuery.value = r.supplier_name
  supplierResults.value = []
  editing.value = true
}

function editStockSupplier(s) {
  editKind.value = 'stock'
  Object.assign(form, blankForm(), { name: s.name, supplier: s.supplier, notes: s.notes || '' })
  supplierQuery.value = s.supplier_name
  supplierResults.value = []
  editing.value = true
}

function closeEditor() {
  editing.value = false
  supplierResults.value = []
}

let supplierTimer = null
function searchSupplier() {
  form.supplier = ''
  clearTimeout(supplierTimer)
  const q = supplierQuery.value.trim()
  if (!q) { supplierResults.value = []; return }
  supplierTimer = setTimeout(async () => {
    try {
      const rows = await frappeGet('ssplbilling.api.item_api.search_suppliers', { query: q })
      if (supplierQuery.value.trim() !== q) return
      supplierResults.value = rows || []
      supplierHighlight.value = 0
    } catch {
      supplierResults.value = []
    }
  }, 200)
}

function pickSupplier(s) {
  form.supplier = s.name
  supplierQuery.value = s.label || s.name
  supplierResults.value = []
}

async function save() {
  if (busy.value || !editing.value) return
  if (!form.supplier) { showToast('Pick a supplier from the list', 'error'); return }
  if (editKind.value === 'stock') {
    busy.value = true
    try {
      await frappePost(`${API}.save_stock_supplier`, {
        data: JSON.stringify({ name: form.name, supplier: form.supplier, company: company.value, notes: form.notes }),
      }, { silent: true })
      showToast(form.name ? 'Supplier updated' : 'Supplier added to Stock Based Order')
      closeEditor()
      await loadStockSuppliers()
    } catch (e) {
      showToast(e.message || 'Could not save', 'error')
    } finally {
      busy.value = false
    }
    return
  }
  if (form.frequency === 'Weekly' && !form.weekdays.length) { showToast('Pick at least one ordering day', 'error'); return }
  if (form.frequency === 'Monthly' && !form.month_days.length) { showToast('Pick at least one day of the month', 'error'); return }
  if (form.frequency === 'Every N Days' && !(Number(form.interval_days) >= 1)) { showToast('Enter how many days between orders', 'error'); return }
  busy.value = true
  try {
    await frappePost(`${API}.save_reminder`, {
      data: JSON.stringify({
        ...form,
        company: company.value,
        enabled: form.enabled ? 1 : 0,
        weekdays: form.weekdays.join(', '),
        month_days: form.month_days.join(', '),
      }),
    }, { silent: true })
    showToast(form.name ? 'Reminder updated' : 'Reminder added')
    closeEditor()
    await load()
  } catch (e) {
    showToast(e.message || 'Could not save', 'error')
  } finally {
    busy.value = false
  }
}

async function act(method, args, done) {
  if (busy.value) return
  busy.value = true
  try {
    await frappePost(`${API}.${method}`, args, { silent: true })
    showToast(done)
    await load()
  } catch (e) {
    showToast(e.message || 'Something went wrong', 'error')
  } finally {
    busy.value = false
  }
}

async function remove() {
  const stock = editKind.value === 'stock'
  const what = stock ? `Remove ${supplierQuery.value} from Stock Based Order?` : `Delete the order reminder for ${supplierQuery.value}?`
  if (!form.name || !confirm(what)) return
  const name = form.name
  closeEditor()
  if (stock) await act('delete_stock_supplier', { name }, 'Supplier removed')
  else await act('delete_reminder', { name }, 'Reminder deleted')
}

function createPo(r) {
  poReminder.value = r
}

// The Purchase Order page adds these once its series and this supplier are picked
function generatePo(poItems) {
  router.push({ path: '/purchase-order', query: { supplier: poReminder.value.supplier }, state: { poItems } })
}

function markOrdered(r) {
  const note = prompt(`Mark ${r.supplier_name} as ordered without a Purchase Order.\nNote (optional):`, '')
  if (note === null) return
  act('mark_ordered', { name: r.name, note }, `${r.supplier_name}: marked ordered`)
}

function skip(r) {
  const reason = prompt(`Skip this order for ${r.supplier_name}.\nReason (optional):`, '')
  if (reason === null) return
  act('skip_cycle', { name: r.name, reason }, `${r.supplier_name}: skipped to the next ordering day`)
}

function snooze(r) {
  act('snooze', { name: r.name, days: 1 }, `${r.supplier_name}: snoozed to tomorrow`)
}

function onKeydown(e) {
  if (e.key === 'F2') { e.preventDefault(); newReminder() }
  else if (e.key === 'F8') { e.preventDefault(); save() }
  else if (e.key === 'Escape') {
    e.preventDefault()
    if (supplierResults.value.length) supplierResults.value = []
    else if (editing.value) closeEditor()
    else router.push('/')
  }
}

onMounted(() => {
  window.addEventListener('keydown', onKeydown)
  load()
  frappeGet(`${API}.get_users`).then(rows => { users.value = rows || [] }).catch(() => {})
  nextTick(() => searchInput.value?.focus())
})

onUnmounted(() => {
  window.removeEventListener('keydown', onKeydown)
  clearTimeout(supplierTimer)
})
</script>
