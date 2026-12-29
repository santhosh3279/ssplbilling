<template>
  <div class="flex h-screen flex-col bg-[var(--color-bg)] text-[var(--color-text)]">
    <!-- Header -->
    <header class="flex items-center justify-between border-b border-[var(--color-border)] bg-amber-500/30 px-6 py-2.5 shadow-sm">
      <div class="flex items-center gap-3">
        <button
          @click="router.push('/')"
          class="flex h-9 w-9 items-center justify-center rounded-lg hover:bg-[var(--color-midlight)] transition-colors"
        >
          <svg class="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M10 19l-7-7m0 0l7-7m-7 7h18" />
          </svg>
        </button>
        <h1 class="text-2xl font-normal uppercase tracking-tight">Paytm Unknown Payments</h1>
      </div>
      <div class="text-sm text-[var(--color-text-muted)]">Esc back · F2 from ledger · F3 to ledger · F4 link bills · Ctrl+Enter create receipt / post sweep</div>
    </header>

    <div class="flex flex-1 overflow-hidden">
      <!-- LEFT: payments Paytm reported for orders the system did not create -->
      <aside class="flex w-[456px] shrink-0 flex-col border-r border-[var(--color-border)] bg-[var(--color-surface)]">
        <div class="flex gap-1 border-b border-[var(--color-border)] p-2">
          <button
            v-for="v in views"
            :key="v.id"
            @click="setView(v.id)"
            class="flex-1 rounded-md px-2 py-1 text-[0.95rem] font-bold uppercase"
            :class="view === v.id
              ? 'bg-[var(--color-highlight)] text-[var(--color-text-on-highlight)]'
              : 'bg-[var(--color-surface-raised)] text-[var(--color-text-muted)] hover:bg-[var(--color-midlight)]'"
          >{{ v.label }}</button>
        </div>

        <div class="flex items-center gap-1 border-b border-[var(--color-border)] p-2">
          <button
            @click="shiftDay(-1)"
            title="Previous day"
            class="rounded-md bg-[var(--color-surface-raised)] px-3 py-1.5 text-[1.05rem] font-bold hover:bg-[var(--color-midlight)]"
          >◀</button>
          <input
            type="date"
            :value="day"
            @change="setDay($event.target.value)"
            class="min-w-0 flex-1 rounded-lg border border-[var(--color-border)] bg-[var(--color-surface-raised)] px-3 py-1.5 text-center text-[1.05rem] outline-none focus:bg-[var(--color-focus)] focus:text-[var(--color-text-on-focus)]"
          />
          <button
            @click="shiftDay(1)"
            title="Next day"
            class="rounded-md bg-[var(--color-surface-raised)] px-3 py-1.5 text-[1.05rem] font-bold hover:bg-[var(--color-midlight)]"
          >▶</button>
          <button
            @click="setDay(today())"
            :disabled="day === today()"
            class="rounded-md bg-[var(--color-surface-raised)] px-2 py-1.5 text-[0.9rem] font-bold uppercase hover:bg-[var(--color-midlight)] disabled:opacity-50"
          >Today</button>
        </div>

        <template v-if="view === 'log'">
          <div class="flex flex-col gap-2 border-b border-[var(--color-border)] p-3">
            <div class="flex items-center gap-1">
              <input
                v-model="logSearch"
                placeholder="Search order / ref / txn id / result / amount"
                class="min-w-0 flex-1 rounded-lg border border-[var(--color-border)] bg-[var(--color-surface-raised)] px-3 py-1.5 text-[1.05rem] outline-none focus:bg-[var(--color-focus)] focus:text-[var(--color-text-on-focus)]"
              />
              <button
                @click="loadLogs"
                :disabled="logsLoading"
                class="shrink-0 rounded-lg bg-[var(--color-surface-raised)] px-3 py-1.5 text-[1.05rem] font-bold hover:bg-[var(--color-midlight)] disabled:opacity-50"
              >{{ logsLoading ? 'Loading…' : '↻ Refresh' }}</button>
            </div>
            <select
              v-model="posFilter"
              class="w-full rounded-lg border border-[var(--color-border)] bg-[var(--color-surface-raised)] px-3 py-1.5 text-[1.05rem] outline-none focus:bg-[var(--color-focus)] focus:text-[var(--color-text-on-focus)]"
            >
              <option value="">All POS IDs ({{ logs.length }}) · ₹{{ fmt(logPosTotals.all) }}</option>
              <option v-for="p in posOptions(logs, posFilter)" :key="p.id" :value="p.id">{{ posLabel(p.id) }} ({{ p.count }}) · ₹{{ fmt(logPosTotals[p.id]) }}</option>
            </select>
            <div class="flex flex-wrap gap-1">
              <button
                v-for="f in linkFilters"
                :key="f.id"
                @click="linkFilter = f.id"
                class="rounded-md px-2 py-0.5 text-[0.9rem] font-bold uppercase"
                :class="linkFilter === f.id
                  ? 'bg-[var(--color-highlight)] text-[var(--color-text-on-highlight)]'
                  : 'bg-[var(--color-surface-raised)] text-[var(--color-text-muted)] hover:bg-[var(--color-midlight)]'"
              >{{ f.label }} <span class="opacity-70">{{ linkCount(f.id) }}</span></button>
            </div>
            <button
              @click="openSweep"
              class="w-full rounded-lg px-3 py-1.5 text-[1.05rem] font-bold uppercase"
              :class="sweepOpen
                ? 'bg-[var(--color-highlight)] text-[var(--color-text-on-highlight)]'
                : 'bg-[var(--color-success)] text-white'"
            >Sweep UPI Journal Entry</button>
          </div>

          <div class="flex-1 overflow-y-auto custom-scrollbar">
            <div v-if="!filteredLogs.length" class="p-6 text-center text-[1.05rem] text-[var(--color-text-muted)]">
              {{ logsLoading ? 'Loading…' : 'No Paytm payments on this day' }}
            </div>
            <div
              v-for="l in filteredLogs"
              :key="l.name"
              @click="selectLog(l)"
              class="flex cursor-pointer flex-col gap-1 border-b border-[var(--color-border)] px-3 py-2 transition-colors"
              :class="selectedLog?.name === l.name
                ? 'bg-[var(--color-focus)] text-[var(--color-text-on-focus)]'
                : isCancelled(l)
                  ? 'bg-[var(--color-danger)]/10 hover:bg-[var(--color-danger)]/20'
                  : 'hover:bg-[var(--color-midlight)]'"
            >
              <div class="flex items-center justify-between gap-2">
                <span class="flex min-w-0 items-center gap-1.5">
                  <span v-if="l.pay_method" class="shrink-0 rounded border border-current px-1 text-[12px] font-bold uppercase opacity-75">{{ l.pay_method }}</span>
                  <span class="truncate font-mono text-[1.05rem]">{{ l.rrn || l.paytm_txn_id || l.order_id || '—' }}</span>
                </span>
                <span class="shrink-0 font-mono text-[1.2rem] font-bold">₹{{ fmt(l.amount) }}</span>
              </div>
              <div class="flex items-center justify-between gap-2 text-[0.9rem]">
                <span class="truncate opacity-75">{{ fmtDate(l.received_at) }} · {{ l.pos_id ? `${posName(l.pos_id)} · ` : '' }}{{ l.ref_name || l.order_id || l.name }}</span>
                <span class="flex shrink-0 gap-1">
                  <span
                    v-if="l.txn_status === 'Cancelled'"
                    class="rounded bg-[var(--color-danger)] px-1.5 py-0.5 font-bold uppercase text-white"
                  >Cancelled</span>
                  <span
                    v-if="l.linked != null"
                    class="rounded px-1.5 py-0.5 font-bold uppercase text-white"
                    :class="l.linked ? 'bg-[var(--color-success)]' : 'bg-[var(--color-warning)]'"
                  >{{ l.linked ? '✓ Booked' : 'To book' }}</span>
                  <span class="rounded px-1.5 py-0.5 font-bold uppercase text-white" :class="logBadge(l).cls">{{ logBadge(l).text }}</span>
                </span>
              </div>
              <div v-if="l.party || l.payer_note" class="truncate text-[0.95rem] font-bold">{{ l.party_name || l.payer_note }}</div>
              <div v-if="l.linked_to" class="truncate text-[0.9rem] opacity-75">{{ l.linked_doctype }} {{ l.linked_to }}</div>
            </div>
          </div>
        </template>

        <template v-else>
        <div class="flex flex-col gap-2 border-b border-[var(--color-border)] p-3">
          <div class="flex items-center gap-1">
            <input
              v-model="search"
              placeholder="Search ref / txn id / amount"
              class="min-w-0 flex-1 rounded-lg border border-[var(--color-border)] bg-[var(--color-surface-raised)] px-3 py-1.5 text-[1.05rem] outline-none focus:bg-[var(--color-focus)] focus:text-[var(--color-text-on-focus)]"
            />
            <button
              @click="loadRows"
              :disabled="loading"
              class="shrink-0 rounded-lg bg-[var(--color-surface-raised)] px-3 py-1.5 text-[1.05rem] font-bold hover:bg-[var(--color-midlight)] disabled:opacity-50"
            >{{ loading ? 'Loading…' : '↻ Refresh' }}</button>
          </div>
          <select
            v-model="rowPosFilter"
            class="w-full rounded-lg border border-[var(--color-border)] bg-[var(--color-surface-raised)] px-3 py-1.5 text-[1.05rem] outline-none focus:bg-[var(--color-focus)] focus:text-[var(--color-text-on-focus)]"
          >
            <option value="">All POS IDs ({{ rows.length }})</option>
            <option v-for="p in posOptions(rows, rowPosFilter)" :key="p.id" :value="p.id">{{ posLabel(p.id) }} ({{ p.count }})</option>
          </select>
          <div class="flex flex-wrap gap-1">
            <button
              v-for="s in statusFilters"
              :key="s"
              @click="statusFilter = s"
              class="rounded-md px-2 py-0.5 text-[0.9rem] font-bold uppercase"
              :class="statusFilter === s
                ? 'bg-[var(--color-highlight)] text-[var(--color-text-on-highlight)]'
                : 'bg-[var(--color-surface-raised)] text-[var(--color-text-muted)] hover:bg-[var(--color-midlight)]'"
            >{{ s }} <span class="opacity-70">{{ statusCount(s) }}</span></button>
          </div>
        </div>

        <div class="flex-1 overflow-y-auto custom-scrollbar">
          <div v-if="!filteredRows.length" class="p-6 text-center text-[1.05rem] text-[var(--color-text-muted)]">
            {{ loading ? 'Loading…' : 'No unknown payments on this day' }}
          </div>
          <div
            v-for="r in filteredRows"
            :key="r.name"
            @click="selectRow(r)"
            class="flex cursor-pointer flex-col gap-1 border-b border-[var(--color-border)] px-3 py-2 transition-colors"
            :class="selected?.name === r.name
              ? 'bg-[var(--color-focus)] text-[var(--color-text-on-focus)]'
              : 'hover:bg-[var(--color-midlight)]'"
          >
            <div class="flex items-center justify-between gap-2">
              <span class="flex min-w-0 items-center gap-1.5">
                <span class="shrink-0 rounded border border-current px-1 text-[12px] font-bold uppercase opacity-75">{{ r.pay_method || 'Paytm' }}</span>
                <span class="truncate font-mono text-[1.05rem]">{{ r.rrn || r.paytm_txn_id }}</span>
              </span>
              <span class="shrink-0 font-mono text-[1.2rem] font-bold">₹{{ fmt(r.amount) }}</span>
            </div>
            <div class="flex items-center justify-between gap-2 text-[0.9rem]">
              <span class="truncate opacity-75">{{ fmtDate(r.received_at) }} · {{ r.pos_id ? `${posName(r.pos_id)} · ` : '' }}{{ r.name }}</span>
              <span
                class="shrink-0 rounded px-1.5 py-0.5 font-bold uppercase"
                :class="r.verified ? 'bg-[var(--color-success)] text-white' : 'bg-[var(--color-danger)] text-white'"
              >{{ r.verified ? 'Verified' : 'Unverified' }}</span>
            </div>
            <div v-if="r.payer_note" class="truncate text-[0.95rem] font-bold">{{ r.payer_note }}</div>
            <div v-if="r.status === 'Receipted'" class="text-[0.9rem] opacity-75">Receipt {{ r.payment_entry }} · {{ r.party_name || r.party }}</div>
            <div v-else class="flex justify-end gap-2 pt-0.5">
              <button
                @click.stop="removeRow(r)"
                :disabled="busy"
                class="rounded-md bg-[var(--color-danger)] px-3 py-1 text-[0.9rem] font-bold uppercase text-white disabled:opacity-50"
              >Delete</button>
              <button
                @click.stop="openReceipt(r)"
                class="rounded-md bg-[var(--color-success)] px-3 py-1 text-[0.9rem] font-bold uppercase text-white"
              >Create Receipt</button>
            </div>
          </div>
        </div>
        </template>
      </aside>

      <!-- RIGHT: receipt for the selected payment -->
      <main class="min-w-0 flex-1 text-[24px] overflow-y-auto p-6 custom-scrollbar">
        <template v-if="view === 'log' && sweepOpen">
          <div class="mx-auto flex max-w-6xl flex-col gap-6">
            <section class="flex flex-col gap-4 rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface-raised)] p-5">
              <div class="flex items-start justify-between gap-4">
                <div>
                  <h2 class="text-[21px] font-bold uppercase tracking-wide">Daily UPI Sweep · {{ day }}</h2>
                  <div class="text-[18px] text-[var(--color-text-muted)]">
                    Dr {{ sweep?.clearing_account || 'clearing account not set' }} · Cr each counter UPI ledger by its balance on this day (card left out)
                  </div>
                </div>
                <button
                  @click="sweepOpen = false"
                  class="shrink-0 rounded-lg border border-[var(--color-border)] px-3 py-1 font-bold hover:bg-[var(--color-midlight)]"
                >Close</button>
              </div>

              <div v-if="sweepLoading && !sweep" class="text-center text-[var(--color-text-muted)]">Loading…</div>
              <template v-else-if="sweep">
                <div v-if="!sweep.clearing_account || !sweep.lines.length" class="rounded-lg bg-[var(--color-warning)]/15 px-3 py-2 text-[18px] font-bold text-[var(--color-warning)]">
                  Set the Paytm Clearing Account, each device's UPI Ledger and the No POS ID Account in
                  <a href="/app/sspl-paytm-settings" target="_blank" class="underline">SSPL Paytm Settings</a>.
                </div>

                <table v-if="sweep.lines.length" class="w-full text-[18px]">
                  <thead>
                    <tr class="border-b border-[var(--color-border)] text-left text-[16.5px] uppercase text-[var(--color-text-muted)]">
                      <th class="w-8 py-1"></th>
                      <th class="py-1">Ledger (credit)</th>
                      <th class="py-1 text-right">Paytm UPI</th>
                      <th class="py-1 text-right">Ledger balance</th>
                      <th class="py-1 text-right">Diff</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr
                      v-for="l in sweep.lines"
                      :key="l.account"
                      class="border-b border-[var(--color-border)]"
                      :class="!l.balance ? 'opacity-50' : ''"
                    >
                      <td class="py-1.5"><input type="checkbox" v-model="sweepPick[l.account]" :disabled="!l.balance" class="h-6 w-6" /></td>
                      <td class="py-1.5">
                        <div class="font-bold">{{ l.account }}</div>
                        <div class="text-[16.5px] opacity-70">{{ l.label }}</div>
                      </td>
                      <td class="py-1.5 text-right font-mono">₹{{ fmt(l.paytm) }}</td>
                      <td class="py-1.5 text-right font-mono font-bold">₹{{ fmt(l.balance) }}</td>
                      <td
                        class="py-1.5 text-right font-mono"
                        :class="Math.abs(l.balance - l.paytm) >= 0.01 ? 'font-bold text-[var(--color-danger)]' : 'text-[var(--color-success)]'"
                      >{{ Math.abs(l.balance - l.paytm) >= 0.01 ? fmt(l.balance - l.paytm) : '✓' }}</td>
                    </tr>
                  </tbody>
                  <tfoot>
                    <tr class="text-[19.5px]">
                      <td></td>
                      <td class="py-2 font-bold uppercase">Dr {{ sweep.clearing_account }}</td>
                      <td></td>
                      <td class="py-2 text-right font-mono text-[24px] font-black">₹{{ fmt(sweepTotal) }}</td>
                      <td></td>
                    </tr>
                  </tfoot>
                </table>

                <div v-if="Object.keys(sweep.unmapped).length" class="rounded-lg bg-[var(--color-warning)]/15 px-3 py-2 text-[18px] text-[var(--color-warning)]">
                  <span class="font-bold">Paytm UPI with no ledger to sweep:</span>
                  <span v-for="(amt, id) in sweep.unmapped" :key="id"> {{ posLabel(id) }} ₹{{ fmt(amt) }} ·</span>
                  set it in SSPL Paytm Settings.
                </div>

                <div v-if="sweep.sweeps.length" class="text-[18px]">
                  <span class="font-bold text-[var(--color-success)]">Already swept: </span>
                  <span v-for="j in sweep.sweeps" :key="j.name">
                    <a :href="`/app/journal-entry/${j.name}`" target="_blank" class="font-bold text-[var(--color-info)] underline">{{ j.name }}</a>
                    ₹{{ fmt(j.total_debit) }}{{ j.docstatus === 0 ? ' (draft)' : '' }} ·
                  </span>
                </div>

                <div class="flex items-center justify-between gap-4">
                  <span class="text-[18px] text-[var(--color-text-muted)]">
                    Posted on {{ day }} · {{ sweep.company || '—' }} · Cost center {{ defaultCostCenter || 'company default' }}
                  </span>
                  <div class="flex shrink-0 gap-2">
                    <button
                      @click="loadSweep"
                      :disabled="sweepLoading"
                      class="rounded-lg border border-[var(--color-border)] px-4 py-2 font-bold hover:bg-[var(--color-midlight)] disabled:opacity-50"
                    >↻</button>
                    <button
                      @click="postSweep"
                      :disabled="sweepPosting || !sweepTotal || !sweep.clearing_account"
                      class="rounded-xl bg-[var(--color-success)] px-6 py-2.5 text-[21px] font-black uppercase text-white shadow-sm disabled:opacity-50"
                    >{{ sweepPosting ? 'Posting…' : `Post Journal Entry ₹${fmt(sweepTotal)}` }}</button>
                  </div>
                </div>
              </template>
            </section>

            <div v-if="sweepDone" class="rounded-lg bg-[var(--color-success)]/15 px-3 py-2 text-[18px] font-bold text-[var(--color-success)]">
              ✓ Posted
              <a :href="`/app/journal-entry/${sweepDone.journal_entry}`" target="_blank" class="underline">{{ sweepDone.journal_entry }}</a>
              · ₹{{ fmt(sweepDone.total) }}
            </div>
            <div v-if="error" class="rounded-lg bg-[var(--color-danger)]/15 px-3 py-2 text-[18px] font-bold text-[var(--color-danger)]">{{ error }}</div>
          </div>
        </template>

        <template v-else-if="view === 'log'">
          <div v-if="!selectedLog" class="flex h-full items-center justify-center text-center text-[var(--color-text-muted)]">
            <div>
              <div class="text-[21px] font-bold uppercase">Select a payment</div>
              <div class="text-[18px]">Every payment Paytm notified us of, whether it matched a system order or not.</div>
            </div>
          </div>

          <div v-else class="mx-auto flex max-w-5xl flex-col gap-6">
            <section class="flex flex-col gap-4 rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface-raised)] p-5">
              <div class="flex items-start justify-between gap-4">
                <div class="min-w-0">
                  <div class="text-[16.5px] font-bold uppercase text-[var(--color-text-muted)]">Paytm Payment · {{ selectedLog.name }}</div>
                  <div class="truncate font-mono text-[24px] font-bold">{{ selectedLog.rrn || selectedLog.paytm_txn_id || selectedLog.order_id || '—' }}</div>
                  <div class="text-[18px] text-[var(--color-text-muted)]">Received {{ fmtDate(selectedLog.received_at) }}</div>
                </div>
                <div class="flex flex-col items-end gap-1">
                  <span class="font-mono text-[30px] font-black">₹{{ fmt(selectedLog.amount) }}</span>
                  <span class="flex gap-1">
                    <span
                      v-if="selectedLog.txn_status === 'Cancelled'"
                      class="rounded bg-[var(--color-danger)] px-2 py-0.5 text-[18px] font-bold uppercase text-white"
                    >Cancelled</span>
                    <span class="rounded px-2 py-0.5 text-[18px] font-bold uppercase text-white" :class="logBadge(selectedLog).cls">{{ logBadge(selectedLog).text }}</span>
                  </span>
                </div>
              </div>

              <dl class="grid grid-cols-2 gap-x-6 gap-y-1 text-[18px]">
              <dt class="text-[var(--color-text-muted)]">Customer</dt>
              <dd>
                <span v-if="selectedLog.party" class="font-bold">{{ selectedLog.party_name }}</span>
                <span v-else class="opacity-75">Not known: Paytm does not send the payer</span>
                <span v-if="selectedLog.party && selectedLog.party_type !== 'Customer'" class="opacity-60"> ({{ selectedLog.party_type }})</span>
              </dd>
              <template v-if="selectedLog.party_mobile">
                <dt class="text-[var(--color-text-muted)]">Customer mobile</dt><dd class="font-mono">{{ selectedLog.party_mobile }}</dd>
              </template>
              <dt class="text-[var(--color-text-muted)]">Payer note (UPI)</dt><dd class="break-words">{{ selectedLog.payer_note || '—' }}</dd>
                <dt class="text-[var(--color-text-muted)]">What happened</dt><dd>{{ resultText(selectedLog.result) }}</dd>
                <dt class="text-[var(--color-text-muted)]">Paytm status</dt><dd>{{ selectedLog.paytm_status || '—' }}</dd>
                <dt class="text-[var(--color-text-muted)]">Order id</dt><dd class="font-mono break-all">{{ selectedLog.order_id || '—' }}</dd>
                <dt class="text-[var(--color-text-muted)]">Bank ref (RRN)</dt><dd class="font-mono">{{ selectedLog.rrn || '—' }}</dd>
                <dt class="text-[var(--color-text-muted)]">Paytm txn id</dt><dd class="font-mono break-all">{{ selectedLog.paytm_txn_id || '—' }}</dd>
                <dt class="text-[var(--color-text-muted)]">POS ID</dt>
                <dd><span v-if="posNames[selectedLog.pos_id]">{{ posNames[selectedLog.pos_id] }} · </span><span class="font-mono">{{ selectedLog.pos_id || '—' }}</span></dd>
                <template v-if="selectedLog.tid">
                  <dt class="text-[var(--color-text-muted)]">Machine TID</dt><dd class="font-mono">{{ selectedLog.tid }}</dd>
                </template>
                <template v-if="selectedLog.txn_status">
                  <dt class="text-[var(--color-text-muted)]">Order status</dt>
                  <dd :class="selectedLog.txn_status === 'Cancelled' ? 'font-bold text-[var(--color-danger)]' : ''">{{ selectedLog.txn_status }}</dd>
                </template>
                <dt class="text-[var(--color-text-muted)]">Linked record</dt>
                <dd>
                  <a
                    v-if="selectedLog.ref_name"
                    :href="`/app/${slug(selectedLog.ref_doctype)}/${selectedLog.ref_name}`"
                    target="_blank"
                    class="font-bold text-[var(--color-info)] underline"
                  >{{ selectedLog.ref_name }}</a>
                  <span v-else>—</span>
                  <span v-if="selectedLog.ref_doctype" class="opacity-60"> ({{ selectedLog.ref_doctype }})</span>
                </dd>
                <dt class="text-[var(--color-text-muted)]">Booked in</dt>
                <dd :class="selectedLog.linked === 0 ? 'font-bold text-[var(--color-warning)]' : ''">
                  <a
                    v-if="selectedLog.linked_to"
                    :href="`/app/${slug(selectedLog.linked_doctype)}/${selectedLog.linked_to}`"
                    target="_blank"
                    class="font-bold text-[var(--color-info)] underline"
                  >{{ selectedLog.linked_to }}</a>
                  <span v-if="selectedLog.linked_doctype" class="opacity-60"> ({{ selectedLog.linked_doctype }})</span>
                  <span v-if="selectedLog.linked === 1"> ✓ booked</span>
                  <span v-else-if="selectedLog.linked === 0">{{ selectedLog.linked_to ? ' not submitted yet' : 'Not booked yet' }}</span>
                  <span v-else>No payment to book</span>
                </dd>
              </dl>

            <div v-if="selectedLog.paytm_fields?.length" class="flex flex-col gap-2 border-t border-[var(--color-border)] pt-3">
              <h3 class="text-[16.5px] font-bold uppercase text-[var(--color-text-muted)]">All details sent by Paytm</h3>
              <dl class="grid grid-cols-2 gap-x-6 gap-y-1 text-[18px]">
                <template v-for="f in selectedLog.paytm_fields" :key="f.label">
                  <dt class="text-[var(--color-text-muted)]">{{ f.label }}</dt><dd class="break-all">{{ f.value }}</dd>
                </template>
              </dl>
            </div>

              <div class="flex flex-wrap justify-end gap-2">
                <button
                  v-if="selectedLog.ref_doctype === 'SSPL Paytm Unknown Payment' && selectedLog.ref_name"
                  @click="openUnknown(selectedLog.ref_name, selectedLog.received_at)"
                  class="rounded-lg bg-[var(--color-success)] px-4 py-2 font-bold text-white"
                >Open unknown payment</button>
                <button
                  @click="toggleLogPayload"
                  class="rounded-lg border border-[var(--color-border)] px-4 py-2 font-bold hover:bg-[var(--color-midlight)]"
                >{{ showLogPayload ? 'Hide' : 'Show' }} Paytm payload</button>
              </div>
              <pre
                v-if="showLogPayload"
                class="max-h-96 overflow-auto rounded-lg bg-[var(--color-surface)] p-3 font-mono text-[16.5px] custom-scrollbar"
              >{{ logPayloadText }}</pre>
            </section>

            <div v-if="error" class="rounded-lg bg-[var(--color-danger)]/15 px-3 py-2 text-[18px] font-bold text-[var(--color-danger)]">{{ error }}</div>
          </div>
        </template>

        <template v-else>
        <div v-if="!selected" class="flex h-full items-center justify-center text-center text-[var(--color-text-muted)]">
          <div>
            <div class="text-[21px] font-bold uppercase">Select a payment</div>
            <div class="text-[18px]">Paytm payments that were not started from this system (static QR, soundbox, dashboard links) land here.</div>
          </div>
        </div>

        <div v-else class="mx-auto flex max-w-5xl flex-col gap-6">
          <!-- Payment -->
          <section class="flex flex-col gap-4 rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface-raised)] p-5">
            <div class="flex items-start justify-between gap-4">
              <div class="min-w-0">
                <div class="text-[16.5px] font-bold uppercase text-[var(--color-text-muted)]">Paytm {{ selected.pay_method || 'payment' }} · {{ selected.name }}</div>
                <div class="truncate font-mono text-[24px] font-bold">{{ selected.rrn || selected.paytm_txn_id }}</div>
                <div class="text-[18px] text-[var(--color-text-muted)]">Received {{ fmtDate(selected.received_at) }}</div>
              </div>
              <div class="flex flex-col items-end gap-1">
                <span class="font-mono text-[30px] font-black">₹{{ fmt(selected.amount) }}</span>
                <span
                  class="rounded px-2 py-0.5 text-[18px] font-bold uppercase"
                  :class="selected.status === 'Receipted' ? 'bg-[var(--color-success)] text-white' : 'bg-[var(--color-warning)] text-white'"
                >{{ selected.status }}</span>
              </div>
            </div>

            <dl class="grid grid-cols-2 gap-x-6 gap-y-1 text-[18px]">
              <dt class="text-[var(--color-text-muted)]">Customer</dt>
              <dd>
                <span v-if="selected.party" class="font-bold">{{ selected.party_name }}</span>
                <span v-else class="opacity-75">Not known: Paytm does not send the payer</span>
                <span v-if="selected.party && selected.party_type !== 'Customer'" class="opacity-60"> ({{ selected.party_type }})</span>
              </dd>
              <dt class="text-[var(--color-text-muted)]">Payer note (UPI)</dt><dd class="break-words">{{ selected.payer_note || '—' }}</dd>
              <dt class="text-[var(--color-text-muted)]">Bank ref (RRN)</dt><dd class="font-mono">{{ selected.rrn || '—' }}</dd>
              <dt class="text-[var(--color-text-muted)]">Paytm txn id</dt><dd class="font-mono break-all">{{ selected.paytm_txn_id || '—' }}</dd>
              <dt class="text-[var(--color-text-muted)]">Paytm order id</dt><dd class="font-mono break-all">{{ selected.paytm_order_id || '—' }}</dd>
              <dt class="text-[var(--color-text-muted)]">Paytm txn date</dt><dd>{{ selected.txn_date || '—' }}</dd>
              <dt class="text-[var(--color-text-muted)]">POS ID</dt>
              <dd><span v-if="posNames[selected.pos_id]">{{ posNames[selected.pos_id] }} · </span><span class="font-mono">{{ selected.pos_id || '—' }}</span></dd>
              <template v-if="selected.tid">
                <dt class="text-[var(--color-text-muted)]">Machine TID</dt><dd class="font-mono">{{ selected.tid }}</dd>
              </template>
              <dt class="text-[var(--color-text-muted)]">Verification</dt>
              <dd :class="selected.verified ? 'text-[var(--color-success)]' : 'font-bold text-[var(--color-danger)]'">{{ selected.verification || (selected.verified ? 'Verified' : 'Not verified') }}</dd>
            </dl>

            <div v-if="selected.paytm_fields?.length" class="flex flex-col gap-2 border-t border-[var(--color-border)] pt-3">
              <h3 class="text-[16.5px] font-bold uppercase text-[var(--color-text-muted)]">All details sent by Paytm</h3>
              <dl class="grid grid-cols-2 gap-x-6 gap-y-1 text-[18px]">
                <template v-for="f in selected.paytm_fields" :key="f.label">
                  <dt class="text-[var(--color-text-muted)]">{{ f.label }}</dt><dd class="break-all">{{ f.value }}</dd>
                </template>
              </dl>
            </div>

            <div class="flex flex-wrap justify-end gap-2">
              <button
                v-if="selected.status === 'Open' && !selected.verified && selected.paytm_order_id && !selected.tid"
                @click="recheck(selected)"
                :disabled="busy"
                class="rounded-lg border border-[var(--color-border)] px-4 py-2 font-bold hover:bg-[var(--color-midlight)] disabled:opacity-50"
              >Check with Paytm</button>
              <button
                @click="togglePayload"
                class="rounded-lg border border-[var(--color-border)] px-4 py-2 font-bold hover:bg-[var(--color-midlight)]"
              >{{ showPayload ? 'Hide' : 'Show' }} Paytm payload</button>
            </div>
            <pre
              v-if="showPayload"
              class="max-h-72 overflow-auto rounded-lg bg-[var(--color-surface)] p-3 font-mono text-[16.5px] custom-scrollbar"
            >{{ payloadText }}</pre>
          </section>

          <!-- Done -->
          <section
            v-if="selected.status === 'Receipted'"
            class="flex flex-col gap-2 rounded-2xl border border-[var(--color-success)] bg-[var(--color-surface-raised)] p-5"
          >
            <h2 class="text-[21px] font-bold uppercase tracking-wide">Receipt</h2>
            <dl class="grid grid-cols-2 gap-x-6 gap-y-1 text-[18px]">
              <dt class="text-[var(--color-text-muted)]">Payment Entry</dt>
              <dd><a :href="`/app/payment-entry/${selected.payment_entry}`" target="_blank" class="font-bold text-[var(--color-info)] underline">{{ selected.payment_entry }}</a></dd>
              <dt class="text-[var(--color-text-muted)]">From ledger</dt><dd>{{ selected.party }} <span class="opacity-60">({{ selected.party_type }})</span></dd>
              <dt class="text-[var(--color-text-muted)]">To ledger</dt><dd>{{ selected.paid_to }}</dd>
              <dt class="text-[var(--color-text-muted)]">Reference no</dt><dd class="font-mono">{{ selected.reference_no }}</dd>
            </dl>
          </section>

          <!-- Create receipt -->
          <section
            v-else-if="receiptOpen"
            class="flex flex-col gap-4 rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface-raised)] p-5"
          >
            <h2 class="text-[21px] font-bold uppercase tracking-wide">Create Receipt</h2>

            <div class="grid grid-cols-2 gap-4">
              <label class="flex flex-col gap-1 rounded-xl p-1.5 -m-1.5 focus-within:bg-[var(--color-focus)] focus-within:text-[var(--color-text-on-focus)]">
                <span class="text-[16.5px] font-bold uppercase opacity-75">From Ledger <span class="normal-case opacity-75">(who paid · credit)</span></span>
                <input
                  ref="fromInput"
                  :value="form.party_label"
                  readonly
                  placeholder="Enter to search party / account"
                  @keydown.enter.prevent="openSearch('from')"
                  @click="openSearch('from')"
                  class="w-full cursor-pointer rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2 text-[24px] text-[var(--color-text)] outline-none"
                />
                <span v-if="form.party_type" class="text-[16.5px] opacity-75">{{ form.party_type }}</span>
              </label>
              <label class="flex flex-col gap-1 rounded-xl p-1.5 -m-1.5 focus-within:bg-[var(--color-focus)] focus-within:text-[var(--color-text-on-focus)]">
                <span class="text-[16.5px] font-bold uppercase opacity-75">To Ledger <span class="normal-case opacity-75">(received in · debit)</span></span>
                <input
                  ref="toInput"
                  :value="form.paid_to"
                  readonly
                  placeholder="Enter to search account"
                  @keydown.enter.prevent="openSearch('to')"
                  @click="openSearch('to')"
                  class="w-full cursor-pointer rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2 text-[24px] text-[var(--color-text)] outline-none"
                />
              </label>
            </div>

            <div class="grid grid-cols-2 gap-4">
              <label class="flex flex-col gap-1 rounded-xl p-1.5 -m-1.5 focus-within:bg-[var(--color-focus)] focus-within:text-[var(--color-text-on-focus)]">
                <span class="text-[16.5px] font-bold uppercase opacity-75">Amount (₹)</span>
                <input
                  :value="fmt(selected.amount)"
                  readonly
                  class="w-full rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2 text-right font-mono text-[27px] font-bold text-[var(--color-text)] outline-none"
                />
              </label>
              <label class="flex flex-col gap-1 rounded-xl p-1.5 -m-1.5 focus-within:bg-[var(--color-focus)] focus-within:text-[var(--color-text-on-focus)]">
                <span class="text-[16.5px] font-bold uppercase opacity-75">Reference No</span>
                <input
                  ref="refInput"
                  v-model="form.reference_no"
                  @keydown.enter.prevent="remarksInput?.focus()"
                  class="w-full rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2 font-mono text-[21px] text-[var(--color-text)] outline-none"
                />
              </label>
            </div>

            <label class="flex flex-col gap-1 rounded-xl p-1.5 -m-1.5 focus-within:bg-[var(--color-focus)] focus-within:text-[var(--color-text-on-focus)]">
              <span class="text-[16.5px] font-bold uppercase opacity-75">Remarks <span class="normal-case opacity-75">(optional, goes on the Payment Entry)</span></span>
              <input
                ref="remarksInput"
                v-model="form.remarks"
                maxlength="140"
                @keydown.enter.prevent="createReceipt"
                class="w-full rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2 text-[24px] text-[var(--color-text)] outline-none"
              />
            </label>

            <!-- Outstanding bills / unlinked entries this receipt settles -->
            <div v-if="canLink" class="flex flex-col gap-2 border-t border-[var(--color-border)] pt-3">
              <div class="flex items-center justify-between gap-4">
                <span class="text-[16.5px] font-bold uppercase opacity-75">Linked bills</span>
                <button
                  @click="openBills()"
                  class="shrink-0 rounded-lg bg-[var(--color-highlight)] px-4 py-1.5 text-[18px] font-bold text-[var(--color-text-on-highlight)]"
                >Outstanding bills (F4)</button>
              </div>
              <table v-if="allocations.length" class="w-full text-[18px]">
                <thead>
                  <tr class="border-b border-[var(--color-border)] text-left text-[16.5px] uppercase text-[var(--color-text-muted)]">
                    <th class="py-1">Voucher</th>
                    <th class="py-1 text-right">Outstanding</th>
                    <th class="py-1 text-right">Linked</th>
                    <th class="w-10 py-1"></th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="(a, idx) in allocations" :key="a._row || a.reference_name" class="border-b border-[var(--color-border)]">
                    <td class="break-all py-1.5"><span class="font-mono font-bold">{{ a.reference_name }}</span> <span class="opacity-60">({{ a.reference_doctype }})</span></td>
                    <td class="py-1.5 text-right font-mono">₹{{ fmt(Math.abs(a.outstanding_amount)) }}</td>
                    <td class="py-1.5 text-right font-mono font-bold">₹{{ fmt(a.allocated_amount) }}</td>
                    <td class="py-1.5 text-right">
                      <button @click="allocations.splice(idx, 1)" title="Remove link" class="px-2 font-bold text-[var(--color-danger)]">✕</button>
                    </td>
                  </tr>
                </tbody>
              </table>
              <div class="text-[18px] text-[var(--color-text-muted)]">
                Linked ₹{{ fmt(totalAllocated) }} · On account (not linked) ₹{{ fmt(Number(selected.amount) - totalAllocated) }}
              </div>
            </div>

            <div class="text-[18px] text-[var(--color-text-muted)]">
              Posted on {{ (selected.txn_date || selected.received_at || '').slice(0, 10) }} (Paytm txn date)
              · {{ defaultCompany || 'default company' }}
              · Cost center {{ defaultCostCenter || '—' }}
            </div>

            <div class="flex items-center justify-between gap-4">
              <span v-if="!selected.verified" class="text-[18px] font-bold text-[var(--color-danger)]">Not verified by Paytm: check the Paytm dashboard before receipting.</span>
              <span v-else></span>
              <button
                @click="createReceipt"
                :disabled="creating"
                class="shrink-0 rounded-xl bg-[var(--color-success)] px-6 py-2.5 text-[21px] font-black uppercase text-white shadow-sm transition-opacity disabled:opacity-50"
              >{{ creating ? 'Creating…' : 'Create Receipt' }}</button>
            </div>
          </section>

          <div v-else-if="selected.status === 'Open'" class="flex justify-end">
            <button
              @click="openReceipt(selected)"
              class="rounded-xl bg-[var(--color-success)] px-6 py-2.5 text-[21px] font-black uppercase text-white"
            >Create Receipt</button>
          </div>

          <div v-if="error" class="rounded-lg bg-[var(--color-danger)]/15 px-3 py-2 text-[18px] font-bold text-[var(--color-danger)]">{{ error }}</div>
        </div>
        </template>
      </main>
    </div>

    <CustomerSearchModal
      :show="showSearch"
      :title="searchTarget === 'from' ? 'From Ledger' : 'To Ledger'"
      :subtitle="searchTarget === 'from' ? 'Who paid (credit)' : 'Account the money came into (debit)'"
      :allowedTypes="searchTarget === 'from' ? ['Customer', 'Supplier', 'Employee', 'Account'] : ['Account']"
      :initialType="searchTarget === 'from' ? 'All' : 'Account'"
      :skipDateFilter="true"
      :hideSecondary="true"
      @close="showSearch = false"
      @select="onSelect"
    />

    <OutstandingBillsModal
      :show="showBills"
      :partyType="form.party_type"
      :party="form.party"
      :enteredAmount="Number(selected?.amount) || 0"
      activeTab="Receipt"
      :modalAmounts="modalAmounts"
      @close="closeBills"
      @update-allocations="onAllocations"
    />
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted, onUnmounted, nextTick } from 'vue'
import { useRouter } from 'vue-router'
import { frappeGet, frappePost } from '../api.js'
import CustomerSearchModal from '../components/CustomerSearchModal.vue'
import OutstandingBillsModal from '../components/OutstandingBillsModal.vue'
import { getFrappeSocket } from '../services/frappeSocket.js'

const router = useRouter()
const API = 'ssplbilling.api.paytm_unknown_api'
const POLL_MS = 30000

const rows = ref([])
const loading = ref(false)
const search = ref('')
const statusFilters = ['Open', 'Receipted', 'All']
const statusFilter = ref('Open')
const selected = ref(null)
const busy = ref(false)
const error = ref('')
const upiAccount = ref('')
// Default To ledger: the machine's counter UPI ledger, else the No POS ID dump account (SSPL Paytm Settings)
const posAccounts = ref({})
const noPosAccount = ref('')
const defaultCompany = localStorage.getItem('wb-company') || ''
const defaultCostCenter = localStorage.getItem('wb-cost-center') || ''

const receiptOpen = ref(false)
const creating = ref(false)
const form = reactive({ party_type: '', party: '', party_label: '', paid_to: '', reference_no: '', remarks: '' })

// OutstandingBillsModal picks for the receipt; they belong to the chosen From party
const allocations = ref([])
const showBills = ref(false)
const canLink = computed(() => !!form.party && form.party_type !== 'Account')
const totalAllocated = computed(() => allocations.value.reduce((t, a) => t + a.allocated_amount, 0))
const modalAmounts = computed(() =>
  Object.fromEntries(allocations.value.map((a) => [a._row || a.reference_name, a.allocated_amount])),
)

const showPayload = ref(false)
const payloadText = ref('')

const showSearch = ref(false)
const searchTarget = ref('from')

// Paytm Payments view: every notification payment_webhook() received
const views = [{ id: 'unknown', label: 'Unknown Payments' }, { id: 'log', label: 'Paytm Payments' }]
const view = ref('unknown')
const logs = ref([])
const logsLoading = ref(false)
const logSearch = ref('')
// Local YYYY-MM-DD (toISOString would shift to UTC)
const ymd = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
const today = () => ymd(new Date())
const day = ref(today())
// linked: 1 booked (submitted invoice / receipt), 0 paid but not booked yet, null no payment to book
const linkFilters = [
  { id: 'all', label: 'All' },
  { id: 'todo', label: 'To book' },
  { id: 'booked', label: 'Booked' },
  { id: 'none', label: 'No payment' },
]
const linkFilter = ref('all')
const linkMatch = (l, f) =>
  f === 'all' || (f === 'booked' ? l.linked === 1 : f === 'todo' ? l.linked === 0 : l.linked == null)
// pos_id: the system order's posId, else the machine's (SSPL Paytm Device) by TID
const NO_POS = '__none__'
// Both filters start on the POS ID assigned to this user (user defaults, synced to wb-posid)
const myPos = localStorage.getItem('wb-posid') || ''
const posFilter = ref(myPos)
const rowPosFilter = ref(myPos)
const posIs = (x, f) => !f || (x.pos_id || NO_POS) === f
const posMatch = (l) => posIs(l, posFilter.value)
// POS ID -> shop's machine name (SSPL Paytm Settings device name), shown in place of the bare number
const posNames = ref({})
const posName = (id) => posNames.value[id] || id
const posLabel = (id) => (id === NO_POS ? 'No POS ID' : posNames.value[id] ? `${posNames.value[id]} (${id})` : id)
const notePosNames = (list) => {
  for (const x of list) if (x.pos_id && x.pos_name) posNames.value[x.pos_id] = x.pos_name
}
// The chosen POS ID stays listed (count 0) on days it has no hits, so the select never goes blank
const posOptions = (list, chosen) => {
  const counts = {}
  for (const id of [myPos, chosen]) if (id) counts[id] = 0
  for (const x of list) {
    const id = x.pos_id || NO_POS
    counts[id] = (counts[id] || 0) + 1
  }
  return Object.keys(counts)
    .sort((a, b) => (a === NO_POS) - (b === NO_POS) || a.localeCompare(b))
    .map((id) => ({ id, count: counts[id] }))
}
const selectedLog = ref(null)
const showLogPayload = ref(false)
const logPayloadText = ref('')
const RESULT_TEXT = {
  matched: 'Matched a system order (EDC / QR / link); its status was re-read from Paytm',
  recorded: 'Not a system order: kept as an unknown payment',
  duplicate: 'Same payment already kept as an unknown payment',
  known: 'Payment of a system order, matched by txn id / RRN',
  'not paid': 'Paytm reports the payment as not successful: ignored',
  rejected: 'MID or checksum mismatch: ignored (see Error Log)',
  unreadable: 'No amount or reference in the payload: ignored (see Error Log)',
  error: 'Failed while recording (see Error Log)',
}

// Daily UPI sweep Journal Entry (Dr Paytm clearing, Cr each counter UPI ledger by its balance)
const sweepOpen = ref(false)
const sweep = ref(null)
const sweepLoading = ref(false)
const sweepPosting = ref(false)
const sweepPick = reactive({})
const sweepDone = ref(null)
const sweepTotal = computed(() =>
  Math.round((sweep.value?.lines || []).reduce((t, l) => t + (sweepPick[l.account] ? Number(l.balance || 0) : 0), 0) * 100) / 100,
)

const fromInput = ref(null)
const toInput = ref(null)
const refInput = ref(null)
const remarksInput = ref(null)

const fmt = (v) => Number(v || 0).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
const fmtDate = (v) => (v || '').slice(0, 16)

const filteredRows = computed(() => {
  const q = search.value.trim().toLowerCase()
  return rows.value.filter((r) => {
    if (statusFilter.value !== 'All' && r.status !== statusFilter.value) return false
    if (!posIs(r, rowPosFilter.value)) return false
    if (!q) return true
    return [r.name, r.rrn, r.paytm_txn_id, r.paytm_order_id, r.payment_entry, r.party, r.party_name, r.payer_note, String(r.amount)]
      .some((v) => (v || '').toLowerCase().includes(q))
  })
})

const filteredLogs = computed(() => {
  const q = logSearch.value.trim().toLowerCase()
  return logs.value.filter((l) => {
    if (!linkMatch(l, linkFilter.value) || !posMatch(l)) return false
    if (!q) return true
    return [l.name, l.result, l.order_id, l.rrn, l.paytm_txn_id, l.ref_name, l.linked_to, l.tid, l.pos_id, l.party, l.party_name, l.party_mobile, l.payer_note, String(l.amount)]
      .some((v) => (v || '').toLowerCase().includes(q))
  })
})

// Money received per POS ID: only real successful payments (linked != null, so failed / cancelled /
// rejected hits drop out), each linked record counted once (duplicate hits share its ref_name)
const logPosTotals = computed(() => {
  const totals = { all: 0 }
  const seen = new Set()
  for (const l of logs.value) {
    if (l.linked == null) continue
    const key = l.ref_name ? `${l.ref_doctype}:${l.ref_name}` : l.name
    if (seen.has(key)) continue
    seen.add(key)
    const id = l.pos_id || NO_POS
    const amt = Number(l.amount || 0)
    totals[id] = (totals[id] || 0) + amt
    totals.all += amt
  }
  return totals
})

const linkCount = (f) => logs.value.filter((l) => posMatch(l) && linkMatch(l, f)).length

function resultClass(result) {
  if (result === 'matched' || result === 'recorded') return 'bg-[var(--color-success)]'
  if (result === 'duplicate' || result === 'known') return 'bg-[var(--color-info)]'
  if (result === 'not paid') return 'bg-[var(--color-warning)]'
  return 'bg-[var(--color-danger)]'
}
// A hit on an order the cashier cancelled reads as Failed, whatever the webhook result was
const isCancelled = (l) => l.txn_status === 'Cancelled'
const logBadge = (l) =>
  isCancelled(l) ? { text: 'Failed', cls: 'bg-[var(--color-danger)]' } : { text: l.result, cls: resultClass(l.result) }
const resultText = (result) => RESULT_TEXT[result] || result || '—'
const slug = (doctype) => (doctype || '').toLowerCase().replace(/ /g, '-')

async function loadLogs() {
  logsLoading.value = true
  try {
    logs.value = (await frappeGet(`${API}.get_webhook_logs`, { limit: 500, date: day.value })) || []
    notePosNames(logs.value)
    if (selectedLog.value) selectedLog.value = logs.value.find((l) => l.name === selectedLog.value.name) || null
  } catch (e) {
    error.value = e.message
  } finally {
    logsLoading.value = false
  }
}

// One day for both views
function setDay(d) {
  if (!d || d === day.value) return
  day.value = d
  refresh()
  if (view.value === 'log' && sweepOpen.value) openSweep()
}

function shiftDay(days) {
  const [y, m, d] = day.value.split('-').map(Number)
  setDay(ymd(new Date(y, m - 1, d + days)))
}

function setView(v) {
  if (view.value === v) return
  view.value = v
  error.value = ''
  if (v === 'log') loadLogs()
  else loadRows()
}

async function loadSweep() {
  sweepLoading.value = true
  error.value = ''
  try {
    sweep.value = await frappeGet(`${API}.get_sweep_preview`, { date: day.value })
    for (const k of Object.keys(sweepPick)) delete sweepPick[k]
    for (const l of sweep.value.lines) sweepPick[l.account] = !!l.balance
  } catch (e) {
    error.value = e.message
  } finally {
    sweepLoading.value = false
  }
}

function openSweep() {
  sweepOpen.value = true
  sweepDone.value = null
  loadSweep()
}

async function postSweep() {
  if (!sweepOpen.value || !sweep.value || sweepPosting.value || !sweepTotal.value) return
  const accounts = sweep.value.lines.filter((l) => sweepPick[l.account] && l.balance).map((l) => l.account)
  if (!confirm(`Post Journal Entry on ${day.value}?\n\nDr ${sweep.value.clearing_account} ₹${fmt(sweepTotal.value)}\n${accounts.join('\n')}`)) return
  sweepPosting.value = true
  error.value = ''
  try {
    sweepDone.value = await frappePost(`${API}.create_sweep_je`, {
      date: day.value,
      accounts,
      expected_total: sweepTotal.value,
      cost_center: localStorage.getItem('wb-cost-center') || null,
    }, { silent: true })
  } catch (e) {
    error.value = e.message
  } finally {
    sweepPosting.value = false
    loadSweep()
  }
}

function selectLog(l) {
  sweepOpen.value = false
  if (selectedLog.value?.name === l.name) return
  error.value = ''
  showLogPayload.value = false
  logPayloadText.value = ''
  selectedLog.value = l
}

async function toggleLogPayload() {
  showLogPayload.value = !showLogPayload.value
  if (!showLogPayload.value || logPayloadText.value) return
  try {
    const doc = await frappeGet(`${API}.get_webhook_log`, { name: selectedLog.value.name })
    try {
      logPayloadText.value = JSON.stringify(JSON.parse(doc.payload), null, 2)
    } catch {
      logPayloadText.value = doc.payload || '(empty)'
    }
  } catch (e) {
    error.value = e.message
  }
}

async function openUnknown(name, receivedAt) {
  view.value = 'unknown'
  error.value = ''
  statusFilter.value = 'All'
  rowPosFilter.value = ''
  // the unknown payment is kept on the same day the webhook hit came in
  if (receivedAt) day.value = receivedAt.slice(0, 10)
  await loadRows()
  const r = rows.value.find((x) => x.name === name)
  if (r) selectRow(r)
  else error.value = `${name} is no longer listed (deleted?)`
}

function statusCount(s) {
  return rows.value.filter((r) => posIs(r, rowPosFilter.value) && (s === 'All' || r.status === s)).length
}

async function loadRows() {
  loading.value = true
  try {
    const res = await frappeGet(`${API}.get_unknown_payments`, { limit: 500, date: day.value })
    rows.value = res.rows || []
    upiAccount.value = res.upi_account || ''
    posAccounts.value = res.pos_accounts || {}
    noPosAccount.value = res.no_pos_account || ''
    Object.assign(posNames.value, res.pos_names || {})
    if (selected.value) selected.value = rows.value.find((r) => r.name === selected.value.name) || null
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

function resetForm(r) {
  Object.assign(form, {
    party_type: '',
    party: '',
    party_label: '',
    paid_to: (r.pos_id ? posAccounts.value[r.pos_id] : noPosAccount.value) || upiAccount.value,
    reference_no: r.rrn || r.paytm_txn_id || '',
    remarks: '',
  })
  allocations.value = []
}

function selectRow(r) {
  if (selected.value?.name === r.name) return
  error.value = ''
  showPayload.value = false
  payloadText.value = ''
  receiptOpen.value = false
  selected.value = r
}

function openReceipt(r) {
  selectRow(r)
  resetForm(r)
  receiptOpen.value = true
  nextTick(() => fromInput.value?.focus())
}

async function togglePayload() {
  showPayload.value = !showPayload.value
  if (!showPayload.value || payloadText.value) return
  try {
    const doc = await frappeGet(`${API}.get_unknown_payment`, { name: selected.value.name })
    try {
      payloadText.value = JSON.stringify(JSON.parse(doc.payload), null, 2)
    } catch {
      payloadText.value = doc.payload || '(empty)'
    }
  } catch (e) {
    error.value = e.message
  }
}

function openSearch(target) {
  searchTarget.value = target
  showSearch.value = true
}

function onSelect(item) {
  showSearch.value = false
  if (searchTarget.value === 'from') {
    form.party = item.name
    form.party_type = item.type && item.type !== 'Account' ? item.type : 'Account'
    form.party_label = item.label || item.customer_name || item.supplier_name || item.employee_name || item.account_name || item.name
    allocations.value = []
    focusAfterFrom()
    openBills(true)
  } else {
    form.paid_to = item.name
    nextTick(() => refInput.value?.focus())
  }
}

const focusAfterFrom = () => nextTick(() => (form.paid_to ? refInput : toInput).value?.focus())

// F4 / the button always opens the bills; picking the From party opens them only when it has
// something a receipt can settle (debit items)
async function openBills(auto = false) {
  if (!receiptOpen.value || creating.value) return
  if (!canLink.value) {
    if (!auto) error.value = 'Select a customer, supplier or employee as the From ledger to link bills'
    return
  }
  if (auto) {
    const { party_type, party } = form
    const row = selected.value?.name
    try {
      const res = await frappeGet('ssplbilling.api.outstanding_api.get_party_outstanding', { party_type, party })
      const any = ['invoices', 'payment_entries', 'journal_entries']
        .some((k) => (res?.[k] || []).some((x) => x.direction === 'Dr'))
      if (!any) return
    } catch { return } // linking is optional
    // the operator moved on while the bills were loading
    if (form.party !== party || form.party_type !== party_type || selected.value?.name !== row) return
    if (!receiptOpen.value || creating.value || showSearch.value) return
  }
  error.value = ''
  showBills.value = true
}

function onAllocations(list) {
  allocations.value = list.map((a) => ({ ...a, allocated_amount: Math.abs(Number(a.allocated_amount) || 0) }))
}

function closeBills() {
  showBills.value = false
  focusAfterFrom()
}

async function createReceipt() {
  const r = selected.value
  if (!r || !receiptOpen.value || creating.value) return
  error.value = ''
  if (!form.party) { error.value = 'Select the From ledger'; return fromInput.value?.focus() }
  if (!form.paid_to) { error.value = 'Select the To ledger'; return toInput.value?.focus() }
  if (!form.reference_no.trim()) { error.value = 'Enter the reference number'; return refInput.value?.focus() }
  if (totalAllocated.value > Number(r.amount) + 0.005) {
    error.value = `Linked ₹${fmt(totalAllocated.value)} is more than the payment ₹${fmt(r.amount)}`
    return
  }
  let allowUnverified = 0
  if (!r.verified) {
    if (!confirm(`₹${fmt(r.amount)} is NOT verified by Paytm.\n\nCreate the receipt only if you have seen this payment in the Paytm dashboard. Continue?`)) return
    allowUnverified = 1
  }
  creating.value = true
  try {
    const { skipped_links: skipped, ...res } = await frappePost(`${API}.create_receipt`, {
      name: r.name,
      party_type: form.party_type,
      party: form.party,
      paid_to: form.paid_to,
      reference_no: form.reference_no.trim(),
      remarks: form.remarks,
      allow_unverified: allowUnverified,
      allocations: JSON.stringify(canLink.value ? allocations.value : []),
      // Same defaults the Payment / Receipt page books with
      company: localStorage.getItem('wb-company') || null,
      cost_center: localStorage.getItem('wb-cost-center') || null,
    }, { silent: true })
    Object.assign(r, res, { party_name: form.party_label })
    receiptOpen.value = false
    if (skipped?.length) {
      error.value = `Receipt ${res.payment_entry} saved, but not linked to ${skipped.map((s) => `${s.name} (${s.reason})`).join(', ')}. Link them on the Unreconciled page.`
    }
  } catch (e) {
    error.value = e.message
    loadRows()
  } finally {
    creating.value = false
  }
}

async function removeRow(r) {
  if (!confirm(`Delete the Paytm payment ₹${fmt(r.amount)} (${r.rrn || r.paytm_txn_id})?\n\nNo receipt will be made for it.`)) return
  busy.value = true
  error.value = ''
  try {
    await frappePost(`${API}.delete_unknown_payment`, { name: r.name }, { silent: true })
    rows.value = rows.value.filter((x) => x.name !== r.name)
    if (selected.value?.name === r.name) {
      selected.value = null
      receiptOpen.value = false
    }
  } catch (e) {
    error.value = e.message
  } finally {
    busy.value = false
  }
}

async function recheck(r) {
  busy.value = true
  error.value = ''
  try {
    const doc = await frappePost(`${API}.recheck_unknown_payment`, { name: r.name }, { silent: true })
    for (const k of Object.keys(r)) if (k in doc) r[k] = doc[k]
    if (receiptOpen.value && !form.reference_no) form.reference_no = r.rrn || r.paytm_txn_id || ''
  } catch (e) {
    error.value = e.message
  } finally {
    busy.value = false
  }
}

let pollTimer = null
function onSocket() {
  loadRows()
}
function onLogSocket() {
  if (view.value === 'log') loadLogs()
}
function refresh() {
  if (view.value === 'log') loadLogs()
  else loadRows()
}

function onKeydown(e) {
  if (showSearch.value || showBills.value) return
  if (e.key === 'Escape') { e.preventDefault(); router.push('/') }
  else if (e.key === 'F2' && receiptOpen.value) { e.preventDefault(); openSearch('from') }
  else if (e.key === 'F3' && receiptOpen.value) { e.preventDefault(); openSearch('to') }
  else if (e.key === 'F4' && receiptOpen.value) { e.preventDefault(); openBills() }
  else if (e.key === 'Enter' && e.ctrlKey) { e.preventDefault(); view.value === 'log' ? postSweep() : createReceipt() }
}

onMounted(async () => {
  window.addEventListener('keydown', onKeydown)
  getFrappeSocket()?.on('paytm_unknown_payment', onSocket)
  getFrappeSocket()?.on('paytm_webhook_log', onLogSocket)
  await loadRows()
  pollTimer = setInterval(() => { if (!document.hidden) refresh() }, POLL_MS)
})

onUnmounted(() => {
  window.removeEventListener('keydown', onKeydown)
  getFrappeSocket()?.off('paytm_unknown_payment', onSocket)
  getFrappeSocket()?.off('paytm_webhook_log', onLogSocket)
  clearInterval(pollTimer)
})
</script>
