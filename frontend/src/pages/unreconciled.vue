<template>
  <div class="flex h-screen flex-col bg-[var(--color-bg)] text-[var(--color-text)]">
    <!-- Header -->
    <header class="relative flex items-center justify-between border-b border-[var(--color-border)] bg-[var(--color-surface)] px-6 py-3 shadow-sm shrink-0">
      <div class="flex items-center gap-3">
        <button
          v-if="!party"
          @click="router.push('/')"
          class="flex h-9 w-9 items-center justify-center rounded-lg hover:bg-[var(--color-midlight)] transition-colors"
        >
          <svg class="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M10 19l-7-7m0 0l7-7m-7 7h18" />
          </svg>
        </button>
        <h1 class="text-2xl font-normal uppercase tracking-tight">Unreconciled Entries</h1>
        <button
          v-if="party"
          @click="backToList"
          class="ml-2 rounded-lg border border-[var(--color-border)] bg-[var(--color-surface-raised)] px-3 py-1.5 text-[11px] font-black uppercase tracking-widest text-[var(--color-text-muted)] hover:border-[var(--color-highlight)] hover:text-[var(--color-highlight)] transition-all active:scale-95"
        >
          ← All Ledgers
        </button>
      </div>

      <!-- Ledger Selection (Centered) -->
      <div class="absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 flex flex-col items-center opacity-100">
        <span class="text-[9px] font-black uppercase tracking-[0.18em] text-[var(--color-text)] opacity-100">Ledger Name (Customer/Supplier)</span>
        <button 
          ref="ledgerBtnRef"
          @click="openSearch"
          class="mt-1 cursor-pointer rounded-xl border border-[var(--color-border)] bg-[var(--color-surface-raised)] px-6 py-2 text-xl font-black text-[var(--color-text)] hover:text-[var(--color-highlight)] hover:border-[var(--color-highlight)] focus:ring-4 focus:ring-[var(--color-highlight)]/10 outline-none transition-all min-w-[300px] text-center opacity-100"
        >
          {{ selectedLedgerName || 'Select Ledger...' }}
        </button>
      </div>

      <!-- Right Header Actions -->
      <div class="flex items-center gap-4">
        <!-- Auto Reconcile Button (landing view: every ledger at once) -->
        <button
          v-if="!party"
          @click="openAutoPreview"
          :disabled="autoLoading"
          class="h-11 cursor-pointer rounded-xl bg-[var(--color-highlight)] px-6 text-xs font-black uppercase tracking-widest text-[var(--color-text-on-highlight)] hover:brightness-105 active:scale-95 disabled:opacity-40 transition-all shadow-md flex items-center justify-center gap-2"
        >
          <span v-if="autoLoading">Scanning ledgers…</span>
          <template v-else>
            <span>⚡ Auto Reconcile</span>
          </template>
        </button>

        <!-- Daily auto reconcile schedule (landing view) -->
        <button
          v-if="!party"
          @click="openScheduleModal"
          title="Run Auto Reconcile automatically every day"
          class="h-11 cursor-pointer rounded-xl border border-[var(--color-border)] bg-[var(--color-surface-raised)] px-4 text-xs font-black uppercase tracking-widest text-[var(--color-text)] hover:border-[var(--color-highlight)] hover:text-[var(--color-highlight)] active:scale-95 transition-all flex items-center justify-center gap-2"
        >
          ⏰ Daily
          <span
            class="rounded px-1.5 py-0.5 text-[10px]"
            :class="schedule.enabled ? 'bg-[var(--color-success)]/15 text-[var(--color-success)]' : 'bg-[var(--color-text-muted)]/15 text-[var(--color-text-muted)]'"
          >{{ schedule.enabled ? schedule.time : 'Off' }}</span>
        </button>

        <!-- Auto Allocate (ledger view): fills the queue for review -->
        <button
          v-if="party"
          @click="autoAllocateLedger"
          :disabled="ledgerAutoLoading || isLoading || isSubmitting"
          title="Match this ledger automatically: returns, bill numbers in remarks, exact amounts (same day first), bill combinations, then oldest-first"
          class="h-11 cursor-pointer rounded-xl bg-[var(--color-highlight)] px-5 text-xs font-black uppercase tracking-widest text-[var(--color-text-on-highlight)] hover:brightness-105 active:scale-95 disabled:opacity-40 transition-all shadow-md flex items-center justify-center gap-2"
        >
          {{ ledgerAutoLoading ? 'Matching…' : '⚡ Auto Allocate' }}
        </button>

        <!-- Apply Reconcile Button -->
        <button
          v-if="party"
          @click="submitReconciliation"
          :disabled="queuedAllocations.length === 0 || isSubmitting"
          class="h-11 cursor-pointer rounded-xl bg-[var(--color-success)] px-6 text-xs font-black uppercase tracking-widest text-white hover:brightness-105 active:scale-95 disabled:opacity-30 transition-all shadow-md flex items-center justify-center gap-2"
        >
          <span v-if="isSubmitting">Reconciling...</span>
          <template v-else>
            <span>Apply Reconcile</span>
            <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14"/><path d="m12 5 7 7-7 7"/></svg>
          </template>
        </button>
      </div>
    </header>

    <!-- Main Content Area -->
    <main class="flex-1 overflow-hidden p-6">
      <!-- Landing: ledgers having unlinked payments -->
      <div v-if="!party" class="h-full flex flex-col gap-4 overflow-hidden">
        <div class="flex items-center justify-between shrink-0 gap-4">
          <div class="flex items-center gap-3">
            <h2 class="text-lg font-black uppercase tracking-tight text-[var(--color-text)]">
              Ledgers Ready for Reconciliation
            </h2>
            <span class="px-2.5 py-0.5 rounded-full bg-[var(--color-warning)]/10 text-[var(--color-warning)] text-[10px] font-black uppercase tracking-wider">{{ filteredParties.length }}</span>
          </div>
          <div class="flex items-center gap-3">
            <input
              v-model="partyFilter"
              type="text"
              placeholder="Filter ledgers…"
              class="w-72 rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] px-4 py-2 text-sm text-[var(--color-text)] outline-none focus:border-[var(--color-highlight)] transition-colors"
            />
            <button
              @click="loadParties"
              :disabled="partiesLoading"
              class="flex h-10 w-10 items-center justify-center rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] text-[var(--color-text)] hover:border-[var(--color-highlight)] focus:outline-none transition-colors active:scale-95 disabled:opacity-50 cursor-pointer"
              title="Refresh Ledgers"
            >
              <svg
                class="h-5 w-5"
                :class="{ 'animate-spin': partiesLoading }"
                fill="none"
                viewBox="0 0 24 24"
                stroke="currentColor"
              >
                <path
                  stroke-linecap="round"
                  stroke-linejoin="round"
                  stroke-width="2"
                  d="M4 4v5h.582m15.356 2A8.001 8.001 0 1121.21 7.89H18v3"
                />
              </svg>
            </button>
          </div>
        </div>

        <div v-if="partiesLoading" class="flex-1 flex flex-col items-center justify-center gap-4">
          <div class="h-10 w-10 animate-spin rounded-full border-4 border-[var(--color-highlight)] border-t-transparent"></div>
          <p class="text-xs font-bold uppercase tracking-widest text-[var(--color-text-muted)]">Finding ledgers...</p>
        </div>

        <div v-else-if="!filteredParties.length" class="flex-1 flex items-center justify-center">
          <div class="max-w-md w-full text-center space-y-4 bg-[var(--color-surface)] p-8 rounded-3xl border border-[var(--color-border)] shadow-xl">
            <div class="text-6xl">✅</div>
            <h2 class="text-xl font-black uppercase tracking-tight text-[var(--color-text)]">
              No Actionable Ledgers
            </h2>
            <p class="text-xs text-[var(--color-text-muted)] leading-relaxed">
              Every payment is allocated. Select a ledger manually.
            </p>
            <button
              @click="openSearch"
              class="w-full py-3 bg-[var(--color-highlight)] text-[var(--color-text-on-highlight)] font-bold uppercase tracking-widest rounded-2xl shadow-lg hover:brightness-105 active:scale-98 transition-all"
            >
              Select Ledger
            </button>
          </div>
        </div>

        <div v-else class="flex-1 overflow-y-auto custom-scrollbar pr-1">
          <div class="grid grid-cols-3 gap-4 content-start">
            <div
              v-for="p in filteredParties"
              :key="p.party_type + '::' + p.party"
              @click="selectLedgerFromList(p)"
              class="p-4 rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] cursor-pointer transition-all hover:border-[var(--color-highlight)] hover:shadow-md active:scale-[0.99] flex flex-col gap-2"
            >
              <div class="flex items-center justify-between gap-2">
                <span
                  class="px-2 py-0.5 rounded text-[13.5px] font-black uppercase tracking-widest shrink-0"
                  :class="p.party_type === 'Customer' ? 'bg-[var(--color-info)]/10 text-[var(--color-info)]' : 'bg-[var(--color-supplier)]/10 text-[var(--color-supplier)]'"
                >{{ p.party_type }}</span>
                <span class="text-[15px] font-bold text-[var(--color-text-muted)] uppercase tracking-wider shrink-0">
                  <template v-if="p.party_type === 'Customer'">
                    <template v-if="p.unlinked_count > 0 && p.outstanding_count > 0">
                      {{ p.unlinked_count }} Cr · {{ p.outstanding_count }} Dr
                    </template>
                    <template v-else-if="p.unlinked_count > 0">
                      {{ p.unlinked_count }} Cr
                    </template>
                    <template v-else>
                      {{ p.outstanding_count }} Dr
                    </template>
                  </template>
                  <template v-else>
                    <template v-if="p.unlinked_count > 0 && p.outstanding_count > 0">
                      {{ p.unlinked_count }} Dr · {{ p.outstanding_count }} Cr
                    </template>
                    <template v-else-if="p.unlinked_count > 0">
                      {{ p.unlinked_count }} Dr
                    </template>
                    <template v-else>
                      {{ p.outstanding_count }} Cr
                    </template>
                  </template>
                </span>
              </div>
              <span class="text-[21px] font-black text-[var(--color-text)] truncate" :title="p.label">{{ p.label }}</span>
              <span
                class="text-[30px] font-mono font-black"
                :class="p.unlinked_amount > 0 ? 'text-[var(--color-warning)]' : 'text-[var(--color-danger)]'"
              >
                ₹{{ fmt(p.amount) }}
              </span>
            </div>
          </div>
        </div>
      </div>

      <!-- Loading State -->
      <div v-else-if="isLoading" class="h-full flex flex-col items-center justify-center gap-4">
        <div class="h-10 w-10 animate-spin rounded-full border-4 border-[var(--color-highlight)] border-t-transparent"></div>
        <p class="text-xs font-bold uppercase tracking-widest text-[var(--color-text-muted)]">Fetching entries...</p>
      </div>

      <!-- Main Layout Grid -->
      <div v-else class="h-full flex flex-col gap-6 overflow-hidden">
        <!-- Dashboard Summary Bar -->
        <div class="grid grid-cols-3 gap-6 shrink-0">
          <div class="bg-[var(--color-surface)] border border-[var(--color-border)] rounded-2xl p-4 flex flex-col justify-between shadow-sm">
            <span class="text-[15px] font-black uppercase tracking-widest text-[var(--color-text-muted)]">
              {{ partyType === 'Customer' ? 'Unlinked Credits' : 'Unlinked Debits' }}
            </span>
            <div class="flex items-baseline justify-between mt-1">
              <span class="text-[45px] font-mono font-black text-[var(--color-warning)]">₹{{ fmt(totalUnlinkedAmount) }}</span>
              <span class="text-[18px] font-bold text-[var(--color-text-muted)] uppercase tracking-wider">Count: {{ payments.length }}</span>
            </div>
          </div>
          <div class="bg-[var(--color-surface)] border border-[var(--color-border)] rounded-2xl p-4 flex flex-col justify-between shadow-sm">
            <span class="text-[15px] font-black uppercase tracking-widest text-[var(--color-text-muted)]">
              {{ partyType === 'Customer' ? 'Unlinked Debits' : 'Unlinked Credits' }}
            </span>
            <div class="flex items-baseline justify-between mt-1">
              <span class="text-[45px] font-mono font-black text-[var(--color-danger)]">₹{{ fmt(totalOutstandingAmount) }}</span>
              <span class="text-[18px] font-bold text-[var(--color-text-muted)] uppercase tracking-wider">Count: {{ invoices.length }}</span>
            </div>
          </div>
          <div class="bg-[var(--color-surface)] border border-[var(--color-border)] rounded-2xl p-4 flex flex-col justify-between shadow-sm">
            <span class="text-[15px] font-black uppercase tracking-widest text-[var(--color-text-muted)]">Allocations Ready</span>
            <span class="text-[45px] font-mono font-black text-[var(--color-success)] mt-1">₹{{ fmt(totalAllocatedAmount) }}</span>
          </div>
        </div>

        <div class="flex-1 min-h-0 flex gap-6 overflow-hidden">
          <!-- Left Column: Unlinked Payments -->
          <div class="flex-1 flex flex-col rounded-3xl border border-[var(--color-border)] bg-[var(--color-surface)] overflow-hidden">
            <div class="px-6 py-4 border-b border-[var(--color-border)] bg-[var(--color-surface-raised)]/50 flex justify-between items-center">
              <h3 class="text-sm font-black uppercase tracking-widest text-[var(--color-text)]">
                {{ partyType === 'Customer' ? 'Unlinked Credits' : 'Unlinked Debits' }}
              </h3>
              <span class="px-2.5 py-0.5 rounded-full bg-[var(--color-warning)]/10 text-[var(--color-warning)] text-[10px] font-black uppercase tracking-wider">{{ payments.length }}</span>
            </div>
            <div class="flex-1 overflow-y-auto p-4 space-y-3 custom-scrollbar">
              <div v-if="payments.length === 0" class="text-center py-12 text-xs italic text-[var(--color-text-muted)]">
                No unlinked {{ partyType === 'Customer' ? 'credits' : 'debits' }} found for this ledger.
              </div>
              <div
                v-for="pay in payments"
                :key="pay.key"
                @click="selectPayment(pay)"
                class="p-4 rounded-2xl border cursor-pointer transition-all flex flex-col gap-2"
                :class="selectedPaymentKey === pay.key
                  ? 'border-[var(--color-focus)] bg-[var(--color-focus)]/5 font-bold shadow-md'
                  : 'border-[var(--color-border)] bg-[var(--color-bg)]/30 hover:border-[var(--color-focus)]/30'"
              >
                <div class="flex items-center justify-between">
                  <div class="flex items-center gap-2">
                    <span
                      class="px-2 py-0.5 rounded text-[13.5px] font-black uppercase tracking-widest"
                      :class="pay.type === 'Payment Entry' ? 'bg-[var(--color-info)]/10 text-[var(--color-info)]'
                        : pay.type === 'Journal Entry' ? 'bg-amber-500/10 text-amber-500'
                        : 'bg-purple-500/10 text-purple-500'"
                    >
                      {{ pay.type === 'Payment Entry' ? 'PE' : pay.type === 'Journal Entry' ? 'JE' : (pay.type === 'Sales Invoice' ? 'CN' : 'DN') }}
                    </span>
                    <span class="text-[21px] font-black text-[var(--color-text)]">{{ pay.name }}</span>
                  </div>
                  <span class="text-[27px] font-mono font-black text-[var(--color-warning)]">₹{{ fmt(pay.unallocated_amount) }}</span>
                </div>
                <div class="flex justify-between items-center text-[15px] text-[var(--color-text-muted)] uppercase tracking-wider font-semibold">
                  <span>{{ formatDate(pay.posting_date) }} <span v-if="pay.mode_of_payment">· {{ pay.mode_of_payment }}</span></span>
                  <span v-if="pay.remarks" class="normal-case italic truncate max-w-[200px]">{{ pay.remarks }}</span>
                </div>
              </div>
            </div>
          </div>

          <!-- Middle Connection Form & Actions -->
          <div class="w-80 shrink-0 flex flex-col gap-6 justify-center">
            <!-- Linking Form -->
            <div class="bg-[var(--color-surface)] border border-[var(--color-border)] rounded-3xl p-6 shadow-md space-y-4">
              <h4 class="text-[18px] font-black uppercase tracking-widest text-[var(--color-text-muted)] text-center">New Allocation</h4>
              
              <div class="space-y-3">
                <div class="rounded-xl bg-[var(--color-bg)]/50 p-3 border border-[var(--color-border)]/50">
                  <span class="text-[13.5px] font-black uppercase tracking-widest text-[var(--color-text-muted)] block">
                    Selected {{ partyType === 'Customer' ? 'Credit' : 'Debit' }}
                  </span>
                  <span class="text-[21px] font-black text-[var(--color-text)] truncate block mt-0.5">{{ selectedPaymentObj?.name || 'None' }}</span>
                </div>

                <div class="rounded-xl bg-[var(--color-bg)]/50 p-3 border border-[var(--color-border)]/50">
                  <span class="text-[13.5px] font-black uppercase tracking-widest text-[var(--color-text-muted)] block">
                    Selected {{ partyType === 'Customer' ? 'Debit' : 'Credit' }}
                  </span>
                  <span class="text-[21px] font-black text-[var(--color-text)] truncate block mt-0.5">{{ selectedInvoiceObj?.name || 'None' }}</span>
                </div>

                <div class="space-y-1">
                  <label class="text-[13.5px] font-black uppercase tracking-widest text-[var(--color-text-muted)]">Amount to Allocate</label>
                  <input
                    type="number"
                    v-model.number="allocAmount"
                    class="w-full rounded-xl border border-[var(--color-border)] bg-[var(--color-bg)] py-2.5 px-4 text-right font-mono text-[30px] font-black text-[var(--color-info)] focus:border-[var(--color-focus)] outline-none"
                    placeholder="0.00"
                    :disabled="!selectedPaymentObj || !selectedInvoiceObj"
                  />
                </div>
              </div>

              <button
                @click="addAllocation"
                :disabled="!selectedPaymentObj || !selectedInvoiceObj || !allocAmount || allocAmount <= 0"
                class="w-full py-3 bg-[var(--color-highlight)] text-[var(--color-text-on-highlight)] text-[18px] font-black uppercase tracking-widest rounded-xl hover:brightness-105 active:scale-98 disabled:opacity-30 transition-all shadow-md"
              >
                Queue Allocation
              </button>
            </div>

          </div>

          <!-- Right Column: Outstanding Invoices -->
          <div class="flex-1 flex flex-col rounded-3xl border border-[var(--color-border)] bg-[var(--color-surface)] overflow-hidden">
            <div class="px-6 py-4 border-b border-[var(--color-border)] bg-[var(--color-surface-raised)]/50 flex justify-between items-center">
              <h3 class="text-sm font-black uppercase tracking-widest text-[var(--color-text)]">
                {{ partyType === 'Customer' ? 'Unlinked Debits' : 'Unlinked Credits' }}
              </h3>
              <span class="px-2.5 py-0.5 rounded-full bg-[var(--color-danger)]/10 text-[var(--color-danger)] text-[10px] font-black uppercase tracking-wider">{{ invoices.length }}</span>
            </div>
            <div class="flex-1 overflow-y-auto p-4 space-y-3 custom-scrollbar">
              <div v-if="invoices.length === 0" class="text-center py-12 text-xs italic text-[var(--color-text-muted)]">
                No unlinked {{ partyType === 'Customer' ? 'debits' : 'credits' }} found for this ledger.
              </div>
              <div
                v-for="inv in invoices"
                :key="inv.name"
                @click="selectInvoice(inv)"
                class="p-4 rounded-2xl border cursor-pointer transition-all flex flex-col gap-2"
                :class="selectedInvoiceName === inv.name
                  ? 'border-[var(--color-focus)] bg-[var(--color-focus)]/5 font-bold shadow-md'
                  : 'border-[var(--color-border)] bg-[var(--color-bg)]/30 hover:border-[var(--color-focus)]/30'"
              >
                <div class="flex items-center justify-between">
                  <div class="flex items-center gap-2">
                    <span
                      class="px-2 py-0.5 rounded text-[13.5px] font-black uppercase tracking-widest"
                      :class="inv.doctype === 'Journal Entry' ? 'bg-amber-500/10 text-amber-500'
                        : inv.doctype === 'Payment Entry' ? 'bg-[var(--color-info)]/10 text-[var(--color-info)]'
                        : 'bg-emerald-500/10 text-emerald-500'"
                    >
                      {{ inv.doctype === 'Journal Entry' ? 'JE' : inv.doctype === 'Payment Entry' ? 'PE' : 'INV' }}
                    </span>
                    <span class="text-[21px] font-black text-[var(--color-text)]">{{ inv.name }}</span>
                  </div>
                  <span class="text-[27px] font-mono font-black text-[var(--color-danger)]">₹{{ fmt(inv.outstanding_amount) }}</span>
                </div>
                <div class="flex justify-between items-center text-[15px] text-[var(--color-text-muted)] uppercase tracking-wider font-semibold">
                  <span>{{ formatDate(inv.posting_date) }}</span>
                  <span>Total: ₹{{ fmt(inv.grand_total) }}</span>
                </div>
              </div>
            </div>
          </div>
        </div>

        <!-- Proposed Allocations Queue -->
        <div v-if="queuedAllocations.length > 0" class="bg-[var(--color-surface)] border border-[var(--color-border)] rounded-3xl p-4 shrink-0 flex flex-col gap-3 shadow-md max-h-48 overflow-hidden">
          <div class="flex items-center justify-between px-2 border-b border-[var(--color-border)] pb-2">
            <h4 class="text-[18px] font-black uppercase tracking-widest text-[var(--color-text)]">Proposed Allocations ({{ queuedAllocations.length }})</h4>
            <button @click="clearQueue" class="text-[15px] font-bold uppercase tracking-widest text-[var(--color-danger)] hover:underline">Clear All</button>
          </div>
          <div class="overflow-y-auto space-y-2 flex-1 custom-scrollbar">
            <div
              v-for="(alloc, idx) in queuedAllocations"
              :key="idx"
              class="flex items-center justify-between bg-[var(--color-bg)]/50 px-4 py-2 rounded-xl border border-[var(--color-border)]/50 text-[18px]"
            >
              <div class="flex items-center gap-3">
                <span class="font-black text-[var(--color-warning)]">{{ alloc.payment_name }}</span>
                <span class="text-[var(--color-text-muted)]">&rarr;</span>
                <span class="font-black text-[var(--color-danger)]">{{ alloc.invoice_name }}</span>
                <span v-if="alloc.match_type" class="rounded px-1.5 py-0.5 text-[11px] font-black uppercase tracking-wider" :class="matchClass(alloc.match_type)">{{ matchLabel(alloc.match_type) }}</span>
              </div>
              <div class="flex items-center gap-4">
                <span class="font-mono font-black text-[var(--color-success)]">₹{{ fmt(alloc.amount) }}</span>
                <button @click="removeAllocation(idx)" class="text-[var(--color-danger)] hover:scale-115 active:scale-90 transition-all">&times;</button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </main>

    <!-- Auto Reconcile Preview -->
    <div
      v-if="showAutoModal"
      class="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm p-6"
    >
      <div class="w-full max-w-5xl max-h-[85vh] flex flex-col rounded-3xl border border-[var(--color-border)] bg-[var(--color-surface)] shadow-2xl overflow-hidden">
        <!-- Modal header -->
        <div class="px-6 py-4 border-b border-[var(--color-border)] flex items-center justify-between shrink-0">
          <div>
            <h3 class="text-lg font-black uppercase tracking-widest text-[var(--color-text)]">Auto Reconcile Preview</h3>
            <p class="text-[11px] font-semibold uppercase tracking-wider text-[var(--color-text-muted)] mt-0.5">
              Returns → bill no. in remarks → exact amounts → bill combinations · oldest-first only for zero-balance ledgers
            </p>
          </div>
          <button
            @click="closeAutoModal"
            class="rounded-lg border border-[var(--color-border)] bg-[var(--color-surface-raised)] px-3 py-1.5 text-[11px] font-black uppercase tracking-widest text-[var(--color-text-muted)] hover:text-[var(--color-text)] transition-colors"
          >
            ✕ Close
          </button>
        </div>

        <!-- Summary -->
        <div class="grid grid-cols-3 gap-4 px-6 py-4 shrink-0 border-b border-[var(--color-border)]">
          <div class="rounded-2xl border border-[var(--color-border)] bg-[var(--color-bg)]/40 p-3">
            <span class="text-[11px] font-black uppercase tracking-widest text-[var(--color-text-muted)]">Matches</span>
            <div class="text-[32px] font-mono font-black text-[var(--color-info)]">{{ autoPreview.length }}</div>
          </div>
          <div class="rounded-2xl border border-[var(--color-border)] bg-[var(--color-bg)]/40 p-3">
            <span class="text-[11px] font-black uppercase tracking-widest text-[var(--color-text-muted)]">Ledgers</span>
            <div class="text-[32px] font-mono font-black text-[var(--color-warning)]">{{ autoPartyCount }}</div>
          </div>
          <div class="rounded-2xl border border-[var(--color-border)] bg-[var(--color-bg)]/40 p-3">
            <span class="text-[11px] font-black uppercase tracking-widest text-[var(--color-text-muted)]">Total Amount</span>
            <div class="text-[32px] font-mono font-black text-[var(--color-success)]">₹{{ fmt(autoTotal) }}</div>
          </div>
        </div>

        <!-- Proposal list -->
        <div class="flex-1 overflow-y-auto custom-scrollbar px-6 py-4">
          <div v-if="autoLoading" class="py-16 flex flex-col items-center gap-4">
            <div class="h-10 w-10 animate-spin rounded-full border-4 border-[var(--color-highlight)] border-t-transparent"></div>
            <p class="text-xs font-bold uppercase tracking-widest text-[var(--color-text-muted)]">Matching entries…</p>
          </div>

          <div v-else-if="!autoPreview.length && !autoWarnings.length" class="py-16 text-center space-y-2">
            <div class="text-5xl">🤷</div>
            <p class="text-sm font-black uppercase tracking-widest text-[var(--color-text)]">No automatic matches</p>
            <p class="text-xs text-[var(--color-text-muted)]">No ledger has both an unlinked payment and an outstanding bill that can be paired.</p>
          </div>

          <div v-else class="space-y-5">
            <div v-for="group in autoGroups" :key="group.key" class="space-y-2">
              <div class="flex items-center justify-between px-1">
                <div class="flex items-center gap-2">
                  <span
                    class="px-2 py-0.5 rounded text-[11px] font-black uppercase tracking-widest"
                    :class="group.party_type === 'Customer' ? 'bg-[var(--color-info)]/10 text-[var(--color-info)]' : 'bg-[var(--color-supplier)]/10 text-[var(--color-supplier)]'"
                  >{{ group.party_type }}</span>
                  <span class="text-[16px] font-black text-[var(--color-text)]">{{ group.label }}</span>
                </div>
                <span class="font-mono font-black text-[var(--color-success)]">₹{{ fmt(group.total) }}</span>
              </div>
              <div
                v-for="row in group.rows"
                :key="row.payment_name + '::' + row.invoice_name + '::' + (row.reference_row || '')"
                class="flex items-center justify-between gap-4 rounded-xl border border-[var(--color-border)]/60 bg-[var(--color-bg)]/40 px-4 py-2"
              >
                <div class="flex items-center gap-3 min-w-0">
                  <span class="font-black text-[var(--color-warning)] truncate">{{ row.payment_name }}</span>
                  <span class="text-[10px] font-bold uppercase tracking-wider text-[var(--color-text-muted)]">{{ shortType(row.payment_type) }}</span>
                  <span class="text-[var(--color-text-muted)]">&rarr;</span>
                  <span class="font-black text-[var(--color-danger)] truncate">{{ row.invoice_name }}</span>
                  <span class="text-[10px] font-bold uppercase tracking-wider text-[var(--color-text-muted)]">{{ shortType(row.invoice_type) }}</span>
                  <span class="rounded px-1.5 py-0.5 text-[10px] font-black uppercase tracking-wider" :class="matchClass(row.match_type)">{{ matchLabel(row.match_type) }}</span>
                </div>
                <span class="font-mono font-black text-[var(--color-success)] shrink-0">₹{{ fmt(row.amount) }}</span>
              </div>
            </div>

            <div v-if="autoWarnings.length" class="rounded-xl border border-[var(--color-danger)]/40 bg-[var(--color-danger)]/5 px-4 py-3">
              <p class="text-[11px] font-black uppercase tracking-widest text-[var(--color-danger)] mb-1">Payments used more than once — check manually</p>
              <p v-for="w in autoWarnings" :key="w.party + '::' + w.name" class="text-xs text-[var(--color-text-muted)]">{{ w.party }} — {{ w.name }} linked ₹{{ fmt(w.excess) }} beyond its amount</p>
            </div>

            <div v-if="autoSkipped.length" class="rounded-xl border border-[var(--color-warning)]/40 bg-[var(--color-warning)]/5 px-4 py-3">
              <p class="text-[11px] font-black uppercase tracking-widest text-[var(--color-warning)] mb-1">Skipped ledgers</p>
              <p v-for="s in autoSkipped" :key="s.party" class="text-xs text-[var(--color-text-muted)]">{{ s.party }} — {{ s.reason }}</p>
            </div>
          </div>
        </div>

        <!-- Modal actions -->
        <div class="px-6 py-4 border-t border-[var(--color-border)] flex items-center justify-between shrink-0">
          <label class="flex items-center gap-2 text-[11px] font-semibold uppercase tracking-wider text-[var(--color-text-muted)] cursor-pointer">
            <input v-model="autoReconcileEverything" type="checkbox" class="h-4 w-4 accent-[var(--color-highlight)]" />
            Reconcile everything in this preview
          </label>
          <div class="flex items-center gap-3">
            <button
              @click="closeAutoModal"
              class="rounded-xl border border-[var(--color-border)] bg-[var(--color-surface-raised)] px-5 py-2.5 text-[11px] font-black uppercase tracking-widest text-[var(--color-text-muted)] hover:text-[var(--color-text)] transition-colors"
            >
              Cancel
            </button>
            <button
              @click="proceedAutoReconcile"
              :disabled="!autoPreview.length || !autoReconcileEverything || autoRunning || autoLoading"
              class="rounded-xl bg-[var(--color-success)] px-8 py-2.5 text-[11px] font-black uppercase tracking-widest text-white hover:brightness-105 active:scale-95 disabled:opacity-30 transition-all shadow-md"
            >
              {{ autoRunning ? 'Reconciling…' : 'Proceed' }}
            </button>
          </div>
        </div>
      </div>
    </div>

    <!-- Daily Auto Reconcile Settings -->
    <div
      v-if="showScheduleModal"
      class="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm p-6"
      @keydown.escape="showScheduleModal = false"
    >
      <div class="w-full max-w-md flex flex-col gap-5 rounded-3xl border border-[var(--color-border)] bg-[var(--color-surface)] p-6 shadow-2xl">
        <div>
          <h3 class="text-lg font-black uppercase tracking-widest text-[var(--color-text)]">Daily Auto Reconcile</h3>
          <p class="text-[11px] font-semibold uppercase tracking-wider text-[var(--color-text-muted)] mt-0.5">
            Posts what Auto Reconcile would list, once a day, without review
          </p>
        </div>

        <label class="flex items-center gap-3 text-sm font-bold uppercase tracking-wider text-[var(--color-text)] cursor-pointer">
          <input v-model="scheduleForm.enabled" type="checkbox" :disabled="!schedule.can_edit" class="h-5 w-5 accent-[var(--color-highlight)]" />
          Enable
        </label>

        <div class="space-y-1">
          <label class="text-[11px] font-black uppercase tracking-widest text-[var(--color-text-muted)]">Run after</label>
          <input
            v-model="scheduleForm.time"
            type="time"
            :disabled="!schedule.can_edit"
            class="w-full rounded-xl border border-[var(--color-border)] bg-[var(--color-bg)] py-2.5 px-4 font-mono text-2xl font-black text-[var(--color-text)] focus:border-[var(--color-focus)] outline-none"
          />
          <p class="text-[11px] text-[var(--color-text-muted)]">Checked every 10 minutes; runs once per day after this time.</p>
        </div>

        <div class="rounded-xl border border-[var(--color-border)]/60 bg-[var(--color-bg)]/40 px-4 py-3 space-y-1">
          <p class="text-[11px] font-black uppercase tracking-widest text-[var(--color-text-muted)]">
            Last run: {{ schedule.last_run ? formatDate(schedule.last_run) : 'Never' }}
          </p>
          <p v-if="schedule.last_result" class="text-xs text-[var(--color-text)]">{{ schedule.last_result }}</p>
        </div>

        <p v-if="!schedule.can_edit" class="text-xs text-[var(--color-warning)]">Only System Manager / Accounts Manager can change this.</p>

        <div class="flex items-center justify-end gap-3">
          <button
            @click="showScheduleModal = false"
            class="rounded-xl border border-[var(--color-border)] bg-[var(--color-surface-raised)] px-5 py-2.5 text-[11px] font-black uppercase tracking-widest text-[var(--color-text-muted)] hover:text-[var(--color-text)] transition-colors"
          >
            Close
          </button>
          <button
            v-if="schedule.can_edit"
            @click="saveSchedule"
            :disabled="scheduleSaving || !scheduleForm.time"
            class="rounded-xl bg-[var(--color-success)] px-8 py-2.5 text-[11px] font-black uppercase tracking-widest text-white hover:brightness-105 active:scale-95 disabled:opacity-30 transition-all shadow-md"
          >
            {{ scheduleSaving ? 'Saving…' : 'Save' }}
          </button>
        </div>
      </div>
    </div>

    <!-- Customer Search Modal -->
    <CustomerSearchModal
      ref="searchModalRef"
      :show="showSearchModal"
      :allowedTypes="['Customer', 'Supplier']"
      initialType="All"
      @close="showSearchModal = false"
      @select="handleSearchSelect"
    />
  </div>
</template>

<script setup>
import { ref, computed, nextTick, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { frappeGet, frappePost } from '../api'
import CustomerSearchModal from '../components/CustomerSearchModal.vue'

import { formatDMY } from '../utils/date'
const router = useRouter()

const showSearchModal = ref(false)
const searchModalRef = ref(null)

const partyType = ref('')
const party = ref('')
const selectedLedgerName = ref('')

const isLoading = ref(false)
const isSubmitting = ref(false)

const payments = ref([])
const invoices = ref([])
const queuedAllocations = ref([])

const selectedPaymentKey = ref('')
const selectedInvoiceName = ref('')
const allocAmount = ref(0)

const ledgerBtnRef = ref(null)

// ── Landing list: ledgers having unlinked payments ──
const unlinkedParties = ref([])
const partiesLoading = ref(false)
const partyFilter = ref('')

const filteredParties = computed(() => {
  const q = partyFilter.value.trim().toLowerCase()
  const base = unlinkedParties.value.filter(
    p => p.unlinked_count > 0 && p.outstanding_count > 0
  )
  if (!q) return base
  return base.filter(p =>
    (p.label || '').toLowerCase().includes(q) || (p.party || '').toLowerCase().includes(q)
  )
})

async function loadParties() {
  partiesLoading.value = true
  try {
    unlinkedParties.value = await frappeGet('ssplbilling.api.reconcile_api.get_parties_with_unlinked_entries')
  } catch (e) {
    console.error('[Unreconciled] Failed to load parties:', e)
    unlinkedParties.value = []
  } finally {
    partiesLoading.value = false
  }
}

async function selectLedgerFromList(p) {
  partyType.value = p.party_type
  party.value = p.party
  selectedLedgerName.value = p.label || p.party
  selectedPaymentKey.value = ''
  selectedInvoiceName.value = ''
  allocAmount.value = 0
  queuedAllocations.value = []
  await fetchData()
}

function backToList() {
  party.value = ''
  partyType.value = ''
  selectedLedgerName.value = ''
  selectedPaymentKey.value = ''
  selectedInvoiceName.value = ''
  allocAmount.value = 0
  queuedAllocations.value = []
  loadParties()
}

onMounted(() => {
  loadParties()
  loadSchedule()
})

// ── Daily auto reconcile schedule (runs server-side, see reconcile_api.run_scheduled_auto_reconcile) ──
const schedule = ref({ enabled: false, time: '22:00', last_run: '', last_result: '', can_edit: false })
const scheduleForm = ref({ enabled: false, time: '22:00' })
const showScheduleModal = ref(false)
const scheduleSaving = ref(false)

async function loadSchedule() {
  try {
    schedule.value = await frappeGet('ssplbilling.api.reconcile_api.get_auto_reconcile_settings')
  } catch (e) {
    console.error('[Unreconciled] Failed to load auto reconcile schedule:', e)
  }
}

async function openScheduleModal() {
  await loadSchedule()
  scheduleForm.value = { enabled: schedule.value.enabled, time: schedule.value.time }
  showScheduleModal.value = true
}

async function saveSchedule() {
  if (scheduleSaving.value) return
  scheduleSaving.value = true
  try {
    const res = await frappePost('ssplbilling.api.reconcile_api.save_auto_reconcile_settings', {
      enabled: scheduleForm.value.enabled ? 1 : 0,
      time: scheduleForm.value.time,
    })
    schedule.value = { ...schedule.value, ...res }
    showScheduleModal.value = false
  } catch (e) {
    alert('Failed to save schedule: ' + e.message)
  } finally {
    scheduleSaving.value = false
  }
}

const selectedPaymentObj = computed(() => {
  return payments.value.find(p => p.key === selectedPaymentKey.value)
})

const selectedInvoiceObj = computed(() => {
  return invoices.value.find(i => i.name === selectedInvoiceName.value)
})

const totalUnlinkedAmount = computed(() => {
  return payments.value.reduce((acc, p) => acc + (Number(p.unallocated_amount) || 0), 0)
})

const totalOutstandingAmount = computed(() => {
  return invoices.value.reduce((acc, i) => acc + (Number(i.outstanding_amount) || 0), 0)
})

const totalAllocatedAmount = computed(() => {
  return queuedAllocations.value.reduce((acc, a) => acc + (Number(a.amount) || 0), 0)
})

function openSearch() {
  showSearchModal.value = true
  nextTick(() => searchModalRef.value?.focus())
}

async function handleSearchSelect(item) {
  showSearchModal.value = false
  partyType.value = item.type || 'Customer'
  party.value = item.name
  selectedLedgerName.value = item.label || item.name
  
  // Clear any existing selections or queue
  selectedPaymentKey.value = ''
  selectedInvoiceName.value = ''
  allocAmount.value = 0
  queuedAllocations.value = []
  
  await fetchData()
}

async function fetchData() {
  if (!party.value) return
  isLoading.value = true
  try {
    const [unlinkedRes, outstandingRes] = await Promise.all([
      frappeGet('ssplbilling.api.reconcile_api.get_unlinked_entries', {
        party_type: partyType.value,
        party: party.value
      }),
      frappeGet('ssplbilling.api.reconcile_api.get_outstanding_docs', {
        party_type: partyType.value,
        party: party.value
      })
    ])
    
    // Normalize payments (merge PE and JE rows)
    const pes = (unlinkedRes.payment_entries || []).map(p => ({
      ...p,
      type: 'Payment Entry',
      key: `pe_${p.name}`
    }))
    
    const jes = (unlinkedRes.journal_entries || []).map(j => ({
      ...j,
      type: 'Journal Entry',
      key: `je_${j.name}_${j.reference_row || ''}`
    }))

    // Return invoices (credit/debit notes) carry a negative outstanding — they are
    // credits waiting to be linked, so show them on the payments side as positive
    // amounts instead of negative rows on the invoice side.
    const docs = outstandingRes.docs || []
    const returns = docs
      .filter(d => Number(d.outstanding_amount) < 0)
      .map(d => ({
        ...d,
        type: d.doctype, // 'Sales Invoice' | 'Purchase Invoice'
        key: `ret_${d.name}`,
        unallocated_amount: Math.abs(Number(d.outstanding_amount)),
        mode_of_payment: '',
        remarks: d.doctype === 'Sales Invoice' ? 'Credit Note (Return)' : 'Debit Note (Return)',
      }))

    // Only rows that move in the payment direction (Cr for Customer, Dr for
    // Supplier) are payments. Opposite-direction PE/JE rows are bill-like —
    // reconciling them as payments unbalances the JE — so they belong on the
    // outstanding side, linkable against real payments.
    const payDir = partyType.value === 'Customer' ? 'Cr' : 'Dr'
    const paySide = []
    const oppSide = []
    for (const row of [...pes, ...jes]) {
      if ((row.direction || payDir) === payDir) {
        paySide.push(row)
      } else {
        oppSide.push({
          name: row.name,
          doctype: row.type, // 'Payment Entry' | 'Journal Entry'
          posting_date: row.posting_date,
          grand_total: Number(row.total_amount || row.unallocated_amount),
          outstanding_amount: Number(row.unallocated_amount),
          reference_row: row.reference_row || null,
        })
      }
    }

    payments.value = [...paySide, ...returns]
    invoices.value = [...docs.filter(d => Number(d.outstanding_amount) > 0), ...oppSide]
  } catch (e) {
    alert('Failed to fetch entries: ' + e.message)
  } finally {
    isLoading.value = false
  }
}

function selectPayment(pay) {
  selectedPaymentKey.value = pay.key
  updateDefaultAllocAmount()
  autoQueueIfPaired()
}

function selectInvoice(inv) {
  selectedInvoiceName.value = inv.name
  updateDefaultAllocAmount()
  autoQueueIfPaired()
}

// Clicking one entry on each side allocates immediately (min of the two amounts)
function autoQueueIfPaired() {
  if (selectedPaymentObj.value && selectedInvoiceObj.value && allocAmount.value > 0) {
    addAllocation()
  }
}

function updateDefaultAllocAmount() {
  if (selectedPaymentObj.value && selectedInvoiceObj.value) {
    allocAmount.value = Math.min(
      selectedPaymentObj.value.unallocated_amount,
      selectedInvoiceObj.value.outstanding_amount
    )
  } else {
    allocAmount.value = 0
  }
}

function addAllocation() {
  if (!selectedPaymentObj.value || !selectedInvoiceObj.value || !allocAmount.value) return
  
  const amt = Number(allocAmount.value)
  if (amt <= 0 || amt > selectedPaymentObj.value.unallocated_amount) {
    alert('Allocation amount cannot exceed the payment\'s unallocated amount.')
    return
  }
  if (amt > selectedInvoiceObj.value.outstanding_amount + 0.01) {
    alert('Allocation amount cannot exceed the outstanding amount of the document.')
    return
  }
  
  // Add to proposed queue
  queuedAllocations.value.push({
    payment_type: selectedPaymentObj.value.type,
    payment_name: selectedPaymentObj.value.name,
    reference_row: selectedPaymentObj.value.reference_row || null,
    invoice_type: selectedInvoiceObj.value.doctype,
    invoice_name: selectedInvoiceObj.value.name,
    amount: amt,
    unreconciled_amount: selectedPaymentObj.value.unallocated_amount
  })
  
  // Deduct locally to allow multiple allocations in same session
  selectedPaymentObj.value.unallocated_amount -= amt
  selectedInvoiceObj.value.outstanding_amount -= amt
  
  // Clean up selection
  selectedPaymentKey.value = ''
  selectedInvoiceName.value = ''
  allocAmount.value = 0
}

function removeAllocation(idx) {
  const alloc = queuedAllocations.value[idx]
  
  // Revert local values
  const pay = payments.value.find(
    p => p.name === alloc.payment_name && (p.reference_row || null) === (alloc.reference_row || null)
  )
  if (pay) pay.unallocated_amount += alloc.amount
  
  const inv = invoices.value.find(i => i.name === alloc.invoice_name)
  if (inv) inv.outstanding_amount += alloc.amount
  
  queuedAllocations.value.splice(idx, 1)
}

function clearQueue() {
  // Revert all
  while(queuedAllocations.value.length > 0) {
    removeAllocation(0)
  }
}

async function submitReconciliation() {
  // A second click or Enter while the first post is in flight would post it twice
  if (queuedAllocations.value.length === 0 || isSubmitting.value) return
  
  isSubmitting.value = true
  try {
    const res = await frappePost('ssplbilling.api.reconcile_api.post_reconciliation', {
      party_type: partyType.value,
      party: party.value,
      allocations: JSON.stringify(queuedAllocations.value)
    })
    
    if (res.status === 'ok') {
      alert('Reconciliation successfully applied!')
      queuedAllocations.value = []
      await fetchData()
      loadParties() // keep the landing list totals current
      if (payments.value.length === 0) {
        backToList()
      }
    }
  } catch (e) {
    alert('Reconciliation failed: ' + e.message)
  } finally {
    isSubmitting.value = false
  }
}

// ── Auto allocate (one ledger): server plans, the queue holds it for review ──
const ledgerAutoLoading = ref(false)

const MATCH_LABELS = {
  return: 'Return',
  exact: 'Exact',
  reference: 'Ref',
  combo: 'Combo',
  oldest_first: 'Oldest-first',
}
function matchLabel(kind) {
  return MATCH_LABELS[kind] || kind
}
// Guesses (oldest-first, and combos, whose sums can be coincidence) get the warning colour
function matchClass(kind) {
  return kind === 'oldest_first' || kind === 'combo'
    ? 'bg-[var(--color-warning)]/15 text-[var(--color-warning)]'
    : 'bg-[var(--color-success)]/15 text-[var(--color-success)]'
}

async function autoAllocateLedger() {
  if (!party.value || ledgerAutoLoading.value) return
  ledgerAutoLoading.value = true
  try {
    await fetchData() // plan against fresh balances, not ones already edited locally
    queuedAllocations.value = []
    selectedPaymentKey.value = ''
    selectedInvoiceName.value = ''
    allocAmount.value = 0
    const res = await frappeGet('ssplbilling.api.reconcile_api.preview_auto_reconcile', {
      party_type: partyType.value,
      party: party.value,
    })
    let missed = 0
    for (const row of res.proposals || []) {
      const pay = payments.value.find(p =>
        p.type === row.payment_type && p.name === row.payment_name &&
        (p.reference_row || null) === (row.reference_row || null)
      )
      const inv = invoices.value.find(i => i.doctype === row.invoice_type && i.name === row.invoice_name)
      const amt = Number(row.amount)
      if (!pay || !inv || amt > pay.unallocated_amount + 0.01 || amt > inv.outstanding_amount + 0.01) {
        missed++
        continue
      }
      queuedAllocations.value.push({
        payment_type: pay.type,
        payment_name: pay.name,
        reference_row: pay.reference_row || null,
        invoice_type: inv.doctype,
        invoice_name: inv.name,
        amount: amt,
        unreconciled_amount: pay.unallocated_amount,
        match_type: row.match_type,
      })
      pay.unallocated_amount -= amt
      inv.outstanding_amount -= amt
    }
    const notes = []
    if (!queuedAllocations.value.length) {
      notes.push('Nothing to allocate automatically for this ledger.')
    } else if (missed) {
      notes.push(`${missed} suggested allocation(s) no longer fit the current balances and were left out.`)
    }
    const warnings = res.warnings || []
    if (warnings.length) {
      notes.push('Payments used more than once — check manually:\n' +
        warnings.map(w => `• ${w.name}: linked ₹${fmt(w.excess)} beyond its amount`).join('\n'))
    }
    if (notes.length) alert(notes.join('\n\n'))
  } catch (e) {
    alert('Auto allocate failed: ' + e.message)
  } finally {
    ledgerAutoLoading.value = false
  }
}

// ── Auto reconcile: every ledger, staged matching ──
const showAutoModal = ref(false)
const autoLoading = ref(false)
const autoRunning = ref(false)
const autoPreview = ref([])
const autoSkipped = ref([])
const autoWarnings = ref([])
const autoTotal = ref(0)
const autoPartyCount = ref(0)
const autoReconcileEverything = ref(false)

// Proposals grouped per ledger, so the dialog reads the way the landing list does
const autoGroups = computed(() => {
  const groups = new Map()
  for (const row of autoPreview.value) {
    const key = row.party_type + '::' + row.party
    if (!groups.has(key)) {
      groups.set(key, { key, party_type: row.party_type, label: row.label, rows: [], total: 0 })
    }
    const group = groups.get(key)
    group.rows.push(row)
    group.total += Number(row.amount) || 0
  }
  return [...groups.values()]
})

function shortType(type) {
  if (type === 'Payment Entry') return 'PE'
  if (type === 'Journal Entry') return 'JE'
  if (type === 'Sales Invoice' || type === 'Purchase Invoice') return 'INV'
  return type
}

async function openAutoPreview() {
  showAutoModal.value = true
  autoLoading.value = true
  autoReconcileEverything.value = false
  autoPreview.value = []
  autoSkipped.value = []
  autoWarnings.value = []
  autoTotal.value = 0
  autoPartyCount.value = 0
  try {
    const res = await frappeGet('ssplbilling.api.reconcile_api.preview_auto_reconcile')
    autoPreview.value = res.proposals || []
    autoSkipped.value = res.skipped || []
    autoWarnings.value = res.warnings || []
    autoTotal.value = res.total_amount || 0
    autoPartyCount.value = res.party_count || 0
  } catch (e) {
    showAutoModal.value = false
    alert('Failed to build the auto reconcile preview: ' + e.message)
  } finally {
    autoLoading.value = false
  }
}

function closeAutoModal() {
  if (autoRunning.value) return
  showAutoModal.value = false
}

// Posts exactly what the preview listed — no re-matching between preview and run
async function proceedAutoReconcile() {
  if (!autoPreview.value.length || !autoReconcileEverything.value || autoRunning.value) return
  autoRunning.value = true
  try {
    const res = await frappePost('ssplbilling.api.reconcile_api.run_auto_reconcile', {
      allocations: JSON.stringify(autoPreview.value)
    })
    const failures = res.failures || []
    let message = `Reconciled ${res.reconciled} allocation(s) across ${res.parties} ledger(s).`
    if (failures.length) {
      message += `\n\nFailed for ${failures.length} ledger(s):\n` +
        failures.map(f => `• ${f.party}: ${f.error}`).join('\n')
    }
    alert(message)
    showAutoModal.value = false
    await loadParties()
  } catch (e) {
    alert('Auto reconcile failed: ' + e.message)
  } finally {
    autoRunning.value = false
  }
}

function fmt(val) {
  return Math.round(Number(val || 0)).toLocaleString('en-IN')
}

function formatDate(dateStr) {
  return formatDMY(dateStr, '')
}
</script>
