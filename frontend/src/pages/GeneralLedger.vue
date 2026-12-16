<template>
  <div
    :class="[
      isSubWindow
        ? 'fixed inset-0 z-[60] flex items-center justify-center bg-black/60 backdrop-blur-sm'
        : 'flex min-h-screen flex-col bg-[var(--color-bg)] font-sans text-[var(--color-text)] text-[13px]'
    ]"
    @keydown.esc="isSubWindow && $emit('close')"
  >
    <div
      :class="[
        isSubWindow
          ? 'flex h-[92vh] w-[96vw] flex-col overflow-hidden rounded-xl border border-[var(--color-border)] bg-[var(--color-bg)] shadow-2xl'
          : 'flex flex-1 flex-col'
      ]"
    >

    <!-- ═══════ HEADER ═══════ -->
    <header class="sticky top-0 z-40 border-b border-[var(--color-border)] bg-[var(--color-surface)] px-6 py-3">
      <div class="flex items-center justify-between gap-4">
        <div class="flex items-center gap-3">
          <button
            v-if="!isSubWindow"
            @click="$router.push('/')"
            class="flex items-center gap-1 rounded px-2 py-1 text-xs text-[var(--color-text-muted)] hover:bg-[var(--color-surface-raised)] hover:text-[var(--color-text)]"
          >
            ← Dashboard
          </button>
          <span v-if="!isSubWindow" class="text-[var(--color-text-muted)]">|</span>
          <h1 class="text-2xl font-bold text-[var(--color-text)]">
            General Ledger
            <span v-if="ledgerData" class="ml-3 text-xl text-[var(--color-text-muted)] font-medium">— {{ ledgerData.label }}</span>
          </h1>
          <span v-if="ledgerData" class="rounded-lg bg-[var(--color-info)]/20 px-3 py-1 text-lg font-bold text-[var(--color-info)] shadow-sm">
            {{ isAnyFilterActive ? `${filteredEntries.length} of ${ledgerData.entries.length} entries` : `${ledgerData.entries.length} entries` }}
          </span>
          <span
            v-if="ledgerData && lastFetchMs !== null"
            :title="`Round-trip for the cached ${ledgerCache?.from} → ${ledgerCache?.to} fetch`"
            class="rounded-lg bg-[var(--color-surface-raised)] px-3 py-1 text-lg font-semibold text-[var(--color-text-muted)] shadow-sm"
          >
            {{ fmtDuration(lastFetchMs) }}
          </span>
          <button
            v-if="isAnyFilterActive"
            @click="clearFilters"
            class="rounded-lg border border-[var(--color-danger)]/50 bg-[var(--color-danger)]/10 px-3 py-1 text-base font-bold text-[var(--color-danger)] hover:bg-[var(--color-danger)]/20 transition-all active:scale-95 shadow-sm"
          >
            Clear Filters
          </button>
        </div>

        <div class="flex items-center gap-2">
          <!-- Print -->
          <button
            v-if="ledgerData"
            @click="openLedgerPrint"
            class="flex items-center gap-2.5 rounded-lg border border-[var(--color-border)] bg-[var(--color-surface-raised)] px-4 py-2 text-base font-bold text-[var(--color-text)] hover:border-[var(--color-info)] hover:text-[var(--color-info)] transition-all active:scale-95 shadow-sm"
            title="Print ledger"
          >
            <svg xmlns="http://www.w3.org/2000/svg" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 9 6 2 18 2 18 9"/><path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2"/><rect x="6" y="14" width="12" height="8"/></svg>
            Print
          </button>

          <!-- Excel -->
          <button
            v-if="ledgerData"
            @click="exportExcel"
            class="flex items-center gap-2.5 rounded-lg border border-[var(--color-border)] bg-[var(--color-surface-raised)] px-4 py-2 text-base font-bold text-[var(--color-text)] hover:border-[var(--color-success)] hover:text-[var(--color-success)] transition-all active:scale-95 shadow-sm"
            title="Export to Excel"
          >
            <svg xmlns="http://www.w3.org/2000/svg" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/><polyline points="10 9 9 9 8 9"/></svg>
            Excel
          </button>

          <!-- Close -->
          <button
            v-if="isSubWindow"
            @click="$emit('close')"
            class="ml-2 flex h-8 w-8 items-center justify-center rounded-lg text-[var(--color-text-muted)] hover:bg-[var(--color-surface-raised)] hover:text-[var(--color-text)]"
            title="Close (Esc)"
          >
            <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="6" x2="6" y2="18"></line><line x1="6" y1="6" x2="18" y2="18"></line></svg>
          </button>
        </div>
      </div>
    </header>

    <!-- ═══════ FILTER BAR ═══════ -->
    <div class="border-b border-[var(--color-border)] bg-[var(--color-surface)] px-6 py-3">
      <div class="flex flex-wrap items-center gap-3">

        <!-- Date Filters -->
        <div class="flex items-center gap-2 bg-[var(--color-surface-raised)]/50 px-1 py-0.5 rounded-xl border border-[var(--color-border)] shadow-sm">
          <!-- Outer arrows move both dates together -->
          <button
            type="button"
            @click="shiftRange(-1)"
            title="Move both dates back one day"
            aria-label="Move both dates back one day"
            class="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-[var(--color-info)]/20 text-[var(--color-info)] transition hover:bg-[var(--color-info)] hover:text-[var(--color-text-on-highlight)] active:scale-95"
          >
            <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="m11 17-5-5 5-5M18 17l-5-5 5-5"/></svg>
          </button>
          <div class="flex items-center gap-2">
            <label class="text-[10px] font-bold uppercase tracking-widest text-[var(--color-text-muted)] ml-2">From</label>
            <button
              type="button"
              @click="shiftDate('from', -1)"
              title="Previous day (From)"
              class="flex h-8 w-8 items-center justify-center rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] text-[var(--color-text-muted)] transition hover:bg-[var(--color-surface-raised)] hover:text-[var(--color-text)] active:scale-95"
            >
              <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="m15 18-6-6 6-6"/></svg>
            </button>
            <input
              v-model="fromDate"
              type="date"
              class="bg-transparent text-3xl font-mono text-[var(--color-text)] outline-none focus:text-[var(--color-info)] w-48"
            />
            <button
              type="button"
              @click="shiftDate('from', 1)"
              title="Next day (From)"
              class="flex h-8 w-8 items-center justify-center rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] text-[var(--color-text-muted)] transition hover:bg-[var(--color-surface-raised)] hover:text-[var(--color-text)] active:scale-95"
            >
              <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="m9 18 6-6-6-6"/></svg>
            </button>
          </div>
          
          <div class="h-8 w-px bg-[var(--color-border)] opacity-30 mx-1"></div>

          <div class="flex items-center gap-2">
            <label class="text-[10px] font-bold uppercase tracking-widest text-[var(--color-text-muted)]">To</label>
            <button
              type="button"
              @click="shiftDate('to', -1)"
              title="Previous day (To)"
              class="flex h-8 w-8 items-center justify-center rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] text-[var(--color-text-muted)] transition hover:bg-[var(--color-surface-raised)] hover:text-[var(--color-text)] active:scale-95"
            >
              <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="m15 18-6-6 6-6"/></svg>
            </button>
            <input
              v-model="toDate"
              type="date"
              class="bg-transparent text-3xl font-mono text-[var(--color-text)] outline-none focus:text-[var(--color-info)] w-48"
            />
            <button
              type="button"
              @click="shiftDate('to', 1)"
              title="Next day (To)"
              class="flex h-8 w-8 items-center justify-center rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] text-[var(--color-text-muted)] transition hover:bg-[var(--color-surface-raised)] hover:text-[var(--color-text)] active:scale-95"
            >
              <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="m9 18 6-6-6-6"/></svg>
            </button>
          </div>
          <button
            type="button"
            @click="shiftRange(1)"
            title="Move both dates forward one day"
            aria-label="Move both dates forward one day"
            class="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-[var(--color-info)]/20 text-[var(--color-info)] transition hover:bg-[var(--color-info)] hover:text-[var(--color-text-on-highlight)] active:scale-95"
          >
            <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="m6 17 5-5-5-5M13 17l5-5-5-5"/></svg>
          </button>
        </div>

        <!-- Quick range buttons -->
        <div class="flex items-center gap-1.5">
          <button
            @click="setQuickRange('T')"
            class="px-3.5 py-1.5 text-xs font-black uppercase tracking-wider rounded-xl border-2 focus:outline-none active:scale-95 transition-all shadow-sm"
            :class="activeQuickRange === 'T'
              ? 'border-[var(--color-info)] bg-[var(--color-info)] text-[var(--color-text-on-highlight)]'
              : 'border-[var(--color-border)] bg-[var(--color-surface-raised)] text-[var(--color-text)] hover:border-[var(--color-info)] focus:border-[var(--color-info)]'"
          >
            T
          </button>
          <button
            @click="setQuickRange('Y')"
            class="px-3.5 py-1.5 text-xs font-black uppercase tracking-wider rounded-xl border-2 focus:outline-none active:scale-95 transition-all shadow-sm"
            :class="activeQuickRange === 'Y'
              ? 'border-[var(--color-info)] bg-[var(--color-info)] text-[var(--color-text-on-highlight)]'
              : 'border-[var(--color-border)] bg-[var(--color-surface-raised)] text-[var(--color-text)] hover:border-[var(--color-info)] focus:border-[var(--color-info)]'"
          >
            Y
          </button>
          <button
            @click="setQuickRange('CM')"
            class="px-3.5 py-1.5 text-xs font-black uppercase tracking-wider rounded-xl border-2 focus:outline-none active:scale-95 transition-all shadow-sm"
            :class="activeQuickRange === 'CM'
              ? 'border-[var(--color-info)] bg-[var(--color-info)] text-[var(--color-text-on-highlight)]'
              : 'border-[var(--color-border)] bg-[var(--color-surface-raised)] text-[var(--color-text)] hover:border-[var(--color-info)] focus:border-[var(--color-info)]'"
          >
            CM
          </button>
          <button
            @click="setQuickRange('LM')"
            class="px-3.5 py-1.5 text-xs font-black uppercase tracking-wider rounded-xl border-2 focus:outline-none active:scale-95 transition-all shadow-sm"
            :class="activeQuickRange === 'LM'
              ? 'border-[var(--color-info)] bg-[var(--color-info)] text-[var(--color-text-on-highlight)]'
              : 'border-[var(--color-border)] bg-[var(--color-surface-raised)] text-[var(--color-text)] hover:border-[var(--color-info)] focus:border-[var(--color-info)]'"
          >
            LM
          </button>
          <button
            @click="setQuickRange('FY')"
            class="px-3.5 py-1.5 text-xs font-black uppercase tracking-wider rounded-xl border-2 focus:outline-none active:scale-95 transition-all shadow-sm"
            :class="activeQuickRange === 'FY'
              ? 'border-[var(--color-info)] bg-[var(--color-info)] text-[var(--color-text-on-highlight)]'
              : 'border-[var(--color-border)] bg-[var(--color-surface-raised)] text-[var(--color-text)] hover:border-[var(--color-info)] focus:border-[var(--color-info)]'"
          >
            FY
          </button>
        </div>

        <!-- Refresh Button -->
        <button
          @click="refreshLedger"
          :disabled="!selectedParty || loading"
          class="rounded-xl px-5 py-2.5 text-sm font-bold transition-all shadow-sm active:scale-95"
          :class="selectedParty && !loading
            ? 'bg-[var(--color-info)] text-[var(--color-text-on-highlight)] hover:opacity-90 cursor-pointer'
            : 'bg-[var(--color-surface-raised)] text-[var(--color-text-muted)] cursor-not-allowed'"
        >
          {{ loading ? 'Loading…' : 'Refresh Ledger' }}
        </button>

        <!-- Summary chips -->
        <template v-if="ledgerData">
          <div class="flex items-center gap-6 flex-wrap ml-4">
            <div class="flex flex-col">
              <span class="text-[10px] font-bold uppercase tracking-widest text-[var(--color-text-muted)] leading-none mb-1">Opening</span>
              <span class="text-3xl font-mono leading-none" :class="ledgerData.opening_balance < 0 ? 'text-[var(--color-danger)]' : 'text-[var(--color-success)]'">
                {{ fmt(Math.abs(ledgerData.opening_balance)) }}
                <span class="text-xs font-normal opacity-70">{{ ledgerData.opening_balance < 0 ? 'Cr' : 'Dr' }}</span>
              </span>
            </div>

            <div class="h-10 w-px bg-[var(--color-border)] opacity-50"></div>

            <div class="flex flex-col">
              <span class="text-[10px] font-bold uppercase tracking-widest text-[var(--color-text-muted)] leading-none mb-1">Total Debit</span>
              <span class="text-3xl font-mono leading-none text-[var(--color-success)]">
                {{ fmt(totalDebit) }}
              </span>
            </div>

            <div class="h-10 w-px bg-[var(--color-border)] opacity-50"></div>

            <div class="flex flex-col">
              <span class="text-[10px] font-bold uppercase tracking-widest text-[var(--color-text-muted)] leading-none mb-1">Total Credit</span>
              <span class="text-3xl font-mono leading-none text-[var(--color-danger)]">
                {{ fmt(totalCredit) }}
              </span>
            </div>

            <div class="h-10 w-px bg-[var(--color-border)] opacity-50"></div>

            <div class="flex flex-col">
              <span class="text-[10px] font-bold uppercase tracking-widest text-[var(--color-text-muted)] leading-none mb-1">Closing Balance</span>
              <span class="text-3xl font-mono leading-none" :class="ledgerData.closing_balance < 0 ? 'text-[var(--color-danger)]' : 'text-[var(--color-success)]'">
                {{ fmt(Math.abs(ledgerData.closing_balance)) }}
                <span class="text-xs font-normal opacity-70">{{ ledgerData.closing_balance < 0 ? 'Cr' : 'Dr' }}</span>
              </span>
            </div>
          </div>
        </template>
      </div>
    </div>

    <!-- ═══════ CONTENT ═══════ -->
    <div class="flex flex-1 overflow-hidden">
      
      <!-- Table Container -->
      <div ref="tableScrollRef" class="flex-1 overflow-auto" @scroll="onTableScroll">

      <!-- Empty state -->
      <div v-if="!ledgerData && !loading && !resolvingParty && !error" class="flex flex-col items-center justify-center gap-3 py-24 text-[var(--color-text-muted)]">
        <div class="text-5xl">📒</div>
        <div class="text-sm font-semibold">Select a party and click Refresh Ledger</div>
        <div class="text-xs">Powered by ERPNext General Ledger report engine</div>
      </div>

      <!-- Loading -->
      <div v-else-if="loading || resolvingParty" class="flex items-center justify-center gap-2 py-24 text-sm text-[var(--color-text-muted)]">
        <div class="h-5 w-5 animate-spin rounded-full border-2 border-[var(--color-info)] border-t-transparent"></div>
        Loading ledger…
      </div>

      <!-- Error -->
      <div v-else-if="error" class="m-6 rounded-lg border border-[var(--color-danger)]/50 bg-[var(--color-danger)]/10 px-4 py-3 text-sm text-[var(--color-danger)]">
        {{ error }}
      </div>

      <!-- Table -->
      <template v-else-if="ledgerData">
        <table class="w-full border-collapse text-[19.5px]">
          <thead ref="tableHeadRef" class="sticky top-0 z-10 bg-[var(--color-surface)] border-b-2 border-[var(--color-border)]">
            <tr>
              <th class="px-3 py-2 text-left text-[15px] font-semibold uppercase tracking-wider text-[var(--color-text-muted)] whitespace-nowrap">Date</th>
              <th class="px-1 py-2 text-left text-[15px] font-semibold uppercase tracking-wider text-[var(--color-text-muted)] whitespace-nowrap w-[4ch] max-w-[4ch]">Type</th>
              <th class="px-1 py-2 text-left text-[15px] font-semibold uppercase tracking-wider text-[var(--color-text-muted)] whitespace-nowrap w-[12ch] max-w-[12ch]">Voucher No</th>
              <th class="px-1 py-2 text-left text-[15px] font-semibold uppercase tracking-wider text-[var(--color-text-muted)] w-[20ch] max-w-[20ch]">Against</th>
              <th class="px-3 py-2 text-left text-[15px] font-semibold uppercase tracking-wider text-[var(--color-text-muted)] whitespace-nowrap">Created</th>
              <th class="px-3 py-2 text-right text-[15px] font-semibold uppercase tracking-wider text-[var(--color-text-muted)] whitespace-nowrap">Debit (Dr)</th>
              <th class="px-3 py-2 text-right text-[15px] font-semibold uppercase tracking-wider text-[var(--color-text-muted)] whitespace-nowrap">Credit (Cr)</th>
              <th class="px-3 py-2 text-right text-[15px] font-semibold uppercase tracking-wider text-[var(--color-text-muted)] whitespace-nowrap">Balance</th>
            </tr>
            <!-- Heading Filter Row -->
            <tr class="bg-[var(--color-surface-raised)] border-b border-[var(--color-border)]">
              <th class="px-2 py-1">
                <div class="flex items-center gap-1">
                  <input
                    v-model="filters.date"
                    type="text"
                    placeholder="Filter..."
                    class="min-w-0 w-full rounded border border-[var(--color-border)] bg-[var(--color-surface)] px-2 py-1 text-xs font-mono text-[var(--color-text)] outline-none focus:border-[var(--color-info)] focus:ring-1 focus:ring-[var(--color-info)]/30 placeholder-[var(--color-text-muted)]"
                  />
                  <DatePickerButton v-model="filters.date" label="Filter by date" />
                </div>
              </th>
              <th class="px-1 py-1 w-[4ch] max-w-[4ch]">
                <input
                  v-model="filters.voucher_type"
                  type="text"
                  placeholder="…"
                  class="w-full min-w-0 rounded border border-[var(--color-border)] bg-[var(--color-surface)] px-1 py-1 text-xs font-medium text-[var(--color-text)] outline-none focus:border-[var(--color-info)] focus:ring-1 focus:ring-[var(--color-info)]/30 placeholder-[var(--color-text-muted)]"
                />
              </th>
              <th class="px-1 py-1 w-[12ch] max-w-[12ch]">
                <input
                  v-model="filters.voucher_no"
                  type="text"
                  placeholder="…"
                  class="w-full min-w-0 rounded border border-[var(--color-border)] bg-[var(--color-surface)] px-1 py-1 text-xs font-mono text-[var(--color-text)] outline-none focus:border-[var(--color-info)] focus:ring-1 focus:ring-[var(--color-info)]/30 placeholder-[var(--color-text-muted)]"
                />
              </th>
              <th class="px-1 py-1 w-[20ch] max-w-[20ch]">
                <input
                  v-model="filters.against"
                  type="text"
                  placeholder="…"
                  class="w-full min-w-0 rounded border border-[var(--color-border)] bg-[var(--color-surface)] px-1 py-1 text-xs font-medium text-[var(--color-text)] outline-none focus:border-[var(--color-info)] focus:ring-1 focus:ring-[var(--color-info)]/30 placeholder-[var(--color-text-muted)]"
                />
              </th>
              <th class="px-2 py-1">
                <input
                  v-model="filters.creation"
                  type="text"
                  placeholder="Filter..."
                  class="w-full rounded border border-[var(--color-border)] bg-[var(--color-surface)] px-2 py-1 text-xs font-mono text-[var(--color-text)] outline-none focus:border-[var(--color-info)] focus:ring-1 focus:ring-[var(--color-info)]/30 placeholder-[var(--color-text-muted)]"
                />
              </th>
              <th class="px-2 py-1">
                <input
                  v-model="filters.debit"
                  type="text"
                  placeholder="Filter..."
                  class="w-full rounded border border-[var(--color-border)] bg-[var(--color-surface)] px-2 py-1 text-xs text-right font-mono text-[var(--color-text)] outline-none focus:border-[var(--color-info)] focus:ring-1 focus:ring-[var(--color-info)]/30 placeholder-[var(--color-text-muted)]"
                />
              </th>
              <th class="px-2 py-1">
                <input
                  v-model="filters.credit"
                  type="text"
                  placeholder="Filter..."
                  class="w-full rounded border border-[var(--color-border)] bg-[var(--color-surface)] px-2 py-1 text-xs text-right font-mono text-[var(--color-text)] outline-none focus:border-[var(--color-info)] focus:ring-1 focus:ring-[var(--color-info)]/30 placeholder-[var(--color-text-muted)]"
                />
              </th>
              <th class="px-2 py-1">
                <input
                  v-model="filters.balance"
                  type="text"
                  placeholder="Filter..."
                  class="w-full rounded border border-[var(--color-border)] bg-[var(--color-surface)] px-2 py-1 text-xs text-right font-mono text-[var(--color-text)] outline-none focus:border-[var(--color-info)] focus:ring-1 focus:ring-[var(--color-info)]/30 placeholder-[var(--color-text-muted)]"
                />
              </th>
            </tr>
          </thead>
          <tbody ref="tableBodyRef">

            <!-- Opening Balance -->
            <tr class="border-b border-[var(--color-border)] bg-[var(--color-surface-raised)]/50">
              <td colspan="5" class="px-3 py-2 text-[var(--color-text-muted)] text-[18px]">
                Opening Balance
                <span class="ml-1 opacity-60">(before {{ fmtDate(ledgerData.from_date) }})</span>
              </td>
              <td class="px-3 py-2 text-right text-[var(--color-success)] font-mono">
                —
              </td>
              <td class="px-3 py-2 text-right text-[var(--color-danger)] font-mono">
                —
              </td>
              <td class="px-3 py-2 text-right font-mono font-semibold"
                :class="ledgerData.opening_balance < 0 ? 'text-[var(--color-danger)]' : 'text-[var(--color-success)]'">
                {{ fmt(Math.abs(ledgerData.opening_balance)) }}
                <span class="ml-0.5 text-[15px] font-normal text-[var(--color-text-muted)]">{{ ledgerData.opening_balance < 0 ? 'Cr' : 'Dr' }}</span>
              </td>
            </tr>

            <!-- No entries -->
            <tr v-if="!filteredEntries.length">
              <td colspan="8" class="px-3 py-12 text-center text-[var(--color-text-muted)]">
                {{ isAnyFilterActive ? 'No transactions matching the filters.' : 'No transactions in the selected date range.' }}
              </td>
            </tr>

            <!-- Virtual window: only the visible slice of filteredEntries is in the DOM.
                 The two spacer rows reserve the scroll height of the rows above/below. -->
            <tr ref="spacerTopRef" :style="{ height: virtualRange.padTop + 'px' }" aria-hidden="true">
              <td colspan="8" class="border-0 p-0"></td>
            </tr>

            <!-- Entry rows -->
            <tr
              v-for="{ entry, idx } in visibleRows"
              :key="idx"
              :data-idx="idx"
              tabindex="0"
              @click="onRowClick(entry, idx, { immediate: true })"
              class="cursor-pointer border-b border-[var(--color-border)] transition-colors outline-none"
              :class="{
                'bg-[var(--color-focus)] text-[var(--color-text-on-focus)] font-bold shadow-inner z-10 relative': focusedIdx === idx,
                'hover:bg-[var(--color-surface-raised)]/60': focusedIdx !== idx,
                'line-through opacity-60': entry.is_cancelled
              }"
            >
              <td class="px-3 py-2 whitespace-nowrap font-mono" :class="focusedIdx === idx ? 'text-[var(--color-text-on-focus)]' : 'text-[var(--color-text-muted)]'">{{ fmtDate(entry.date) }}</td>
              <td class="px-1 py-2 whitespace-nowrap w-[4ch] max-w-[4ch]">
                <span
                  class="rounded px-1 py-0.5 text-[15px] font-semibold uppercase tracking-wide"
                  :class="voucherBadge(entry.voucher_type)"
                >{{ voucherLabel(entry.voucher_type) }}</span>
              </td>
              <td class="px-1 py-2 w-[12ch] max-w-[12ch]">
                <button
                  @click.stop="onVoucherNoClick(entry)"
                  :title="entry.voucher_no"
                  class="block w-full truncate text-left font-mono hover:underline"
                  :class="focusedIdx === idx ? 'text-[var(--color-text-on-focus)]' : 'text-[var(--color-info)]'"
                >{{ entry.voucher_no }}</button>
              </td>
              <td class="px-1 py-2 w-[20ch] max-w-[20ch] truncate" :title="againstDisplay(entry)" :class="focusedIdx === idx ? 'text-[var(--color-text-on-focus)]' : 'text-[var(--color-text-muted)]'">
                <button
                  v-if="hasEmployeeAgainst(entry)"
                  @click.stop="toggleAgainstReveal(entry)"
                  :title="againstDisplay(entry) + (revealedAgainst.has(entry) ? ' — click to show employee ID' : ' — click to show employee name')"
                  class="block w-full truncate text-left hover:underline"
                >{{ againstDisplay(entry) || '—' }}</button>
                <template v-else>{{ againstDisplay(entry) || '—' }}</template>
              </td>
              <td class="px-3 py-2 whitespace-nowrap font-mono" :title="entry.creation" :class="focusedIdx === idx ? 'text-[var(--color-text-on-focus)]' : 'text-[var(--color-text-muted)]'">{{ fmtTime(entry.creation) }}</td>
              <td class="px-3 py-2 text-right font-mono">
                <span v-if="entry.is_cancelled && entry.cancelled_is_debit" :class="focusedIdx === idx ? 'text-[var(--color-text-on-focus)]' : 'text-[var(--color-success)]'">{{ fmt(entry.cancelled_amount) }}</span>
                <span v-else-if="entry.debit" :class="focusedIdx === idx ? 'text-[var(--color-text-on-focus)]' : 'text-[var(--color-success)]'">{{ fmt(entry.debit) }}</span>
                <span v-else :class="focusedIdx === idx ? 'text-[var(--color-text-on-focus)]/60' : 'text-[var(--color-text-muted)]'">—</span>
              </td>
              <td class="px-3 py-2 text-right font-mono">
                <span v-if="entry.is_cancelled && !entry.cancelled_is_debit" :class="focusedIdx === idx ? 'text-[var(--color-text-on-focus)]' : 'text-[var(--color-danger)]'">{{ fmt(entry.cancelled_amount) }}</span>
                <span v-else-if="entry.credit" :class="focusedIdx === idx ? 'text-[var(--color-text-on-focus)]' : 'text-[var(--color-danger)]'">{{ fmt(entry.credit) }}</span>
                <span v-else :class="focusedIdx === idx ? 'text-[var(--color-text-on-focus)]/60' : 'text-[var(--color-text-muted)]'">—</span>
              </td>
              <td v-if="entry.is_cancelled" class="px-3 py-2 text-right font-mono font-semibold" :class="focusedIdx === idx ? 'text-[var(--color-text-on-focus)]/60' : 'text-[var(--color-text-muted)]'">
                —
              </td>
              <td v-else class="px-3 py-2 text-right font-mono font-semibold"
                :class="focusedIdx === idx ? 'text-[var(--color-text-on-focus)]' : (entry.balance < 0 ? 'text-[var(--color-danger)]' : 'text-[var(--color-success)]')">
                {{ fmt(Math.abs(entry.balance)) }}
                <span class="ml-0.5 text-[15px] font-normal" :class="focusedIdx === idx ? 'text-[var(--color-text-on-focus)]/70' : 'text-[var(--color-text-muted)]'">{{ entry.balance < 0 ? 'Cr' : 'Dr' }}</span>
              </td>
            </tr>

            <tr v-if="virtualRange.padBottom" :style="{ height: virtualRange.padBottom + 'px' }" aria-hidden="true">
              <td colspan="8" class="border-0 p-0"></td>
            </tr>

            <!-- Closing row -->
            <tr v-if="filteredEntries.length" class="border-t-2 border-[var(--color-border)] bg-[var(--color-surface-raised)]/50">
              <td colspan="3" class="px-3 py-2 font-semibold text-[var(--color-text)]">Closing Balance</td>
              <td colspan="2" class="px-3 py-2 text-[18px] text-[var(--color-text-muted)]">
                {{ fmtDate(ledgerData.from_date) }} → {{ fmtDate(ledgerData.to_date) }}
              </td>
              <td class="px-3 py-2 text-right font-mono font-semibold text-[var(--color-success)]">{{ fmt(totalDebit) }}</td>
              <td class="px-3 py-2 text-right font-mono font-semibold text-[var(--color-danger)]">{{ fmt(totalCredit) }}</td>
              <td class="px-3 py-2 text-right font-mono font-bold"
                :class="ledgerData.closing_balance < 0 ? 'text-[var(--color-danger)]' : 'text-[var(--color-success)]'">
                {{ fmt(Math.abs(ledgerData.closing_balance)) }}
                <span class="ml-0.5 text-[15px] font-normal text-[var(--color-text-muted)]">{{ ledgerData.closing_balance < 0 ? 'Cr' : 'Dr' }}</span>
              </td>
            </tr>

          </tbody>
        </table>
      </template>
    </div>

    <!-- Detail Panel -->
    <transition name="slide">
      <div
        v-if="selectedEntry"
        class="detail-panel flex w-96 shrink-0 flex-col border-l border-[var(--color-border)] bg-[var(--color-surface)] shadow-xl"
      >
        <!-- Panel header -->
        <div class="flex items-center justify-between border-b border-[var(--color-border)] px-4 py-3 bg-[var(--color-surface-raised)]">
          <div class="flex items-center gap-2">
            <span class="rounded px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider" :class="voucherBadge(selectedEntry.voucher_type)">
              {{ voucherLabel(selectedEntry.voucher_type) }}
            </span>
            <span class="font-mono text-sm font-bold text-[var(--color-text)]">{{ selectedEntry.voucher_no }}</span>
          </div>
          <button @click="closeDetail" class="rounded p-1 text-[var(--color-text-muted)] hover:bg-[var(--color-surface-raised)] transition-colors">✕</button>
        </div>

        <!-- Detail Content -->
        <div v-if="voucherDetail" class="flex-1 overflow-y-auto p-4 custom-scrollbar">
          
          <!-- Summary Card -->
          <div class="mb-4 space-y-2 rounded-lg bg-[var(--color-surface-raised)] p-3 text-[11px]">
            <div class="flex justify-between">
              <span class="text-[var(--color-text-muted)]">Posting Date</span>
              <span class="font-semibold text-[var(--color-text)]">
                {{ fmtDate(voucherDetail.posting_date) }}
                <span v-if="fmtWeekday(voucherDetail.posting_date)" class="ml-1 text-[var(--color-text-muted)]">({{ fmtWeekday(voucherDetail.posting_date) }})</span>
              </span>
            </div>
            <div v-if="ledgerData" class="flex justify-between gap-3">
              <span class="text-[var(--color-text-muted)] shrink-0">Ledger</span>
              <span class="font-semibold text-[var(--color-text)] text-right break-words">{{ ledgerData.label || ledgerData.party }}</span>
            </div>
            <div v-if="selectedEntry && againstDisplay(selectedEntry)" class="flex justify-between gap-3">
              <span class="text-[var(--color-text-muted)] shrink-0">Against</span>
              <span
                class="font-semibold text-[var(--color-text)] text-right break-words"
                :class="hasEmployeeAgainst(selectedEntry) ? 'cursor-pointer hover:underline' : ''"
                @click="toggleAgainstReveal(selectedEntry)"
              >{{ againstDisplay(selectedEntry) }}</span>
            </div>
            <!-- Purchase Invoice: Supplier Invoice No + Date -->
            <div v-if="voucherDetail.voucher_type === 'Purchase Invoice' && voucherDetail.bill_no" class="flex justify-between">
              <span class="text-[var(--color-text-muted)]">Supplier Invoice No</span>
              <span class="font-semibold text-[var(--color-text)] text-right">{{ voucherDetail.bill_no }}</span>
            </div>
            <div v-if="voucherDetail.voucher_type === 'Purchase Invoice' && voucherDetail.bill_date" class="flex justify-between">
              <span class="text-[var(--color-text-muted)]">Supplier Invoice Date</span>
              <span class="font-semibold text-[var(--color-text)] text-right">{{ fmtDate(voucherDetail.bill_date) }}</span>
            </div>
            <!-- Sales Invoice: custom customer name + address -->
            <div v-if="voucherDetail.custom_customer_name" class="flex justify-between">
              <span class="text-[var(--color-text-muted)]">Customer Name</span>
              <span class="font-semibold text-[var(--color-text)] text-right">{{ voucherDetail.custom_customer_name }}</span>
            </div>
            <div v-if="voucherDetail.custom_address" class="flex justify-between gap-3">
              <span class="text-[var(--color-text-muted)] shrink-0">Address</span>
              <span class="font-semibold text-[var(--color-text)] text-right whitespace-pre-wrap break-words">{{ voucherDetail.custom_address }}</span>
            </div>
            <!-- Payment Entry: payment type + mode of payment -->
            <div v-if="voucherDetail.payment_type" class="flex justify-between">
              <span class="text-[var(--color-text-muted)]">Payment Type</span>
              <span class="font-semibold text-right" :class="voucherDetail.payment_type === 'Receive' ? 'text-[var(--color-success)]' : 'text-[var(--color-danger)]'">{{ voucherDetail.payment_type }}</span>
            </div>
            <div v-if="voucherDetail.mode_of_payment" class="flex justify-between">
              <span class="text-[var(--color-text-muted)]">Mode of Payment</span>
              <span class="font-semibold text-[var(--color-text)] text-right">{{ voucherDetail.mode_of_payment }}</span>
            </div>
            <!-- Custom Remarks (Purchase Invoice / Sales Invoice) -->
            <div v-if="voucherDetail.custom_remarks" class="flex justify-between gap-3">
              <span class="text-[var(--color-text-muted)] shrink-0">Remarks</span>
              <span class="font-semibold text-[var(--color-text)] text-right whitespace-pre-wrap break-words">{{ voucherDetail.custom_remarks }}</span>
            </div>
            <div class="flex justify-between border-t border-[var(--color-border)] pt-2 mt-2">
              <span class="text-[var(--color-text-muted)] font-bold uppercase">Total Amount</span>
              <span class="font-bold text-[var(--color-info)]">₹{{ fmt(voucherDetail.total_amount) }}</span>
            </div>
          </div>

          <!-- Items list -->
          <div v-if="voucherDetail.items?.length">
            <div class="mb-2 text-[10px] font-bold uppercase tracking-widest text-[var(--color-text-muted)]">
              {{ ['Payment Entry', 'Journal Entry'].includes(selectedEntry.voucher_type) ? 'Entries / References' : 'Items' }}
            </div>
            <div class="space-y-2">
              <div v-for="(it, i) in voucherDetail.items" :key="i" class="rounded border border-[var(--color-border)] bg-[var(--color-surface)] p-2 text-[11px]">
                
                <!-- For Sales/Purchase/Credit Invoices -->
                <template v-if="it.item_code">
                  <div class="flex justify-between font-semibold">
                    <span class="text-[var(--color-info)]">{{ it.item_code }}</span>
                    <span v-if="!(selectedEntry.voucher_type === 'Purchase Invoice' && !canAccessPurchaseInvoice)">₹{{ fmt(it.amount) }}</span>
                  </div>
                  <div class="text-[10px] text-[var(--color-text-muted)] truncate">{{ it.item_name }}</div>
                  <div class="mt-1 flex gap-2 text-[10px] opacity-70">
                    <span>{{ it.qty }} {{ it.uom }}</span>
                    <span v-if="!(selectedEntry.voucher_type === 'Purchase Invoice' && !canAccessPurchaseInvoice)">@ ₹{{ fmt(it.rate) }}</span>
                  </div>
                </template>

                <!-- For Payment Entry References -->
                <template v-else-if="it.reference_name">
                  <div class="flex justify-between font-semibold items-center">
                    <div class="flex items-center gap-1.5">
                      <span class="text-[var(--color-info)]">{{ it.reference_name }}</span>
                      <button 
                        v-if="['Sales Invoice', 'Purchase Invoice'].includes(it.reference_doctype) && !(it.reference_doctype === 'Purchase Invoice' && !canAccessPurchaseInvoice)"
                        @click="openInvoiceDetail(it.reference_doctype, it.reference_name)"
                        class="ref-open-btn px-1 rounded bg-[var(--color-surface-raised)] border border-[var(--color-border)] hover:border-[var(--color-info)] hover:text-[var(--color-info)] cursor-pointer transition"
                        title="Open Invoice"
                      >
                        open
                      </button>
                    </div>
                    <span class="text-[var(--color-success)]">₹{{ fmt(it.allocated_amount) }}</span>
                  </div>
                  <div class="text-[10px] text-[var(--color-text-muted)]">{{ it.reference_doctype }}</div>
                </template>

                <!-- For Journal Entry Accounts -->
                <template v-else-if="it.account">
                  <div class="flex justify-between font-semibold items-center">
                    <span class="truncate pr-2">{{ it.account }}</span>
                    <span :class="it.debit ? 'text-[var(--color-danger)]' : 'text-[var(--color-success)]'">
                      ₹{{ fmt(it.debit || it.credit) }} {{ it.debit ? 'Dr' : 'Cr' }}
                    </span>
                  </div>
                  <div class="flex items-center justify-between text-[10px] text-[var(--color-text-muted)] mt-0.5 w-full">
                    <span v-if="it.party">Party: {{ it.party }}</span>
                    <div v-if="it.reference_name" class="flex items-center gap-1">
                      <span class="font-mono">{{ it.reference_name }}</span>
                      <button 
                        v-if="['Sales Invoice', 'Purchase Invoice'].includes(it.reference_type) && !(it.reference_type === 'Purchase Invoice' && !canAccessPurchaseInvoice)"
                        @click="openInvoiceDetail(it.reference_type, it.reference_name)"
                        class="ref-open-btn px-1 rounded bg-[var(--color-surface-raised)] border border-[var(--color-border)] hover:border-[var(--color-info)] hover:text-[var(--color-info)] cursor-pointer transition"
                        title="Open Invoice"
                      >
                        open
                      </button>
                    </div>
                  </div>
                </template>

              </div>
            </div>
          </div>

          <div v-if="selectedEntry.remarks || (voucherDetail && (voucherDetail.custom_remarks || voucherDetail.user_remark))" class="mt-6 border-t border-[var(--color-border)] pt-4">
            <div class="mb-1 text-[10px] font-bold uppercase tracking-widest text-[var(--color-text-muted)]">Remarks</div>
            <p v-if="voucherDetail && voucherDetail.custom_remarks" class="text-[11px] leading-relaxed text-[var(--color-text)] whitespace-pre-wrap font-semibold bg-[var(--color-surface-raised)] p-2 rounded mb-2">{{ voucherDetail.custom_remarks }}</p>
            <p v-if="voucherDetail && voucherDetail.user_remark" class="text-[11px] leading-relaxed text-[var(--color-text)] whitespace-pre-wrap font-semibold bg-[var(--color-surface-raised)] p-2 rounded mb-2">{{ voucherDetail.user_remark }}</p>
            <p v-if="selectedEntry.remarks" class="text-[11px] leading-relaxed text-[var(--color-text-muted)] whitespace-pre-wrap italic">{{ selectedEntry.remarks }}</p>
          </div>

        </div>

        <!-- Detail still in flight (fetched per voucher on demand) -->
        <div v-else-if="detailLoading" class="flex flex-1 items-center justify-center gap-2 p-4 text-xs text-[var(--color-text-muted)]">
          <span class="h-3 w-3 animate-spin rounded-full border-2 border-[var(--color-border)] border-t-[var(--color-info)]"></span>
          Loading voucher…
        </div>

        <!-- Panel Footer -->
        <div class="border-t border-[var(--color-border)] p-4 bg-[var(--color-surface-raised)]/30">
          <button
            v-if="['Sales Invoice', 'Quotation', 'Purchase Invoice'].includes(selectedEntry.voucher_type) && !(selectedEntry.voucher_type === 'Purchase Invoice' && !canAccessPurchaseInvoice)"
            @click="openBillDetail"
            class="mb-2 flex w-full items-center justify-center gap-2 rounded-lg bg-[var(--color-success)] py-2.5 text-xs font-bold text-[var(--color-text-on-highlight)] shadow-lg transition-all hover:bg-[var(--color-success)]/90 active:scale-95"
          >
            <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/><polyline points="15 3 21 3 21 9"/><line x1="10" y1="14" x2="21" y2="3"/></svg>
            Open Bill
          </button>

          <button
            v-if="['Sales Invoice', 'Purchase Invoice'].includes(selectedEntry.voucher_type)"
            @click="openVoucherPrint"
            class="mb-2 flex w-full items-center justify-center gap-2 rounded-lg bg-[var(--color-info)] py-2.5 text-xs font-bold text-[var(--color-text-on-highlight)] shadow-lg transition-all hover:bg-[var(--color-info)]/90 active:scale-95"
          >
            <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 9 6 2 18 2 18 9"/><path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2"/><rect x="6" y="14" width="12" height="8"/></svg>
            Print {{ voucherLabel(selectedEntry.voucher_type) }}
          </button>

          <button
            v-if="!(selectedEntry.voucher_type === 'Purchase Invoice' && !canAccessPurchaseInvoice)"
            @click="openInErpNext(selectedEntry.voucher_type, selectedEntry.voucher_no)"
            class="w-full rounded-lg bg-[var(--color-surface)] border border-[var(--color-border)] py-2 text-xs font-semibold text-[var(--color-text)] hover:border-[var(--color-info)] hover:text-[var(--color-info)] transition-all"
          >
            Open in ERPNext ↗
          </button>
        </div>
      </div>
    </transition>

  </div>

  <!-- Print Modal -->
    <PrintOptionsModal
      v-if="printModalVisible"
      :invoice-name="printModalInvoiceName"
      :doctype="printModalDoctype"
      @close="printModalVisible = false"
    />

    <!-- Customer Search Modal -->
    <CustomerSearchModal
      ref="ledgerCustSearchModalRef"
      :show="showCustomerSearchModal"
      :skip-date-filter="true"
      @close="showCustomerSearchModal = false"
      @select="pickCustomer"
    />

    <DateFilter
      v-if="showDateModal"
      :show="showDateModal"
      :customer-name="ledgerData?.label || selectedParty?.label"
      @close="showDateModal = false"
      @confirm="handleDateConfirm"
    />

    <Warning
      :show="showCancelWarning"
      title="Cancel Transaction"
      :message="cancelTarget ? `Cancel ${cancelTarget.voucher_type} ${cancelTarget.voucher_no}? This cannot be undone.` : ''"
      @close="showCancelWarning = false; cancelTarget = null"
      @confirm="doCancelTransaction"
    />

    <!-- ═══════ BILL DETAIL OVERLAY ═══════ -->
    <div v-if="showBillDetail" class="fixed inset-0 z-[70] flex items-center justify-center bg-black/60 backdrop-blur-sm">
      <div class="flex h-[95vh] w-[95vw] flex-col overflow-hidden rounded-xl border border-[var(--color-border)] bg-[var(--color-bg)] shadow-2xl">
        <header class="flex h-12 shrink-0 items-center justify-between border-b border-[var(--color-border)] bg-[var(--color-surface)] px-6 shadow-sm">
          <div class="flex items-center gap-4">
            <button
              @click="showBillDetail = false"
              class="flex h-8 w-8 items-center justify-center rounded-lg bg-[var(--color-surface-raised)] text-[var(--color-text-muted)] hover:bg-[var(--color-surface-raised)] hover:text-[var(--color-text)] transition-colors"
            >
              <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m15 18-6-6 6-6"/></svg>
            </button>
            <h2 class="text-sm font-semibold text-[var(--color-text)] uppercase tracking-widest">
              {{ billType }}: {{ billName }}
            </h2>
          </div>
          <button @click="showBillDetail = false" class="text-[var(--color-text-muted)] hover:text-[var(--color-text)] transition-colors">✕</button>
        </header>
        <div class="flex-1 overflow-hidden">
          <SalesInvoice v-if="billType === 'Sales Invoice'" :is-subwindow="true" :invoice-name="billName" @close="showBillDetail = false" />
          <Quotation v-else-if="billType === 'Quotation'" :is-subwindow="true" :quotation-name="billName" @close="showBillDetail = false" />
          <PurchaseInvoice v-else-if="billType === 'Purchase Invoice'" :is-subwindow="true" :invoice-name="billName" @close="showBillDetail = false" />
        </div>
      </div>
    </div>
    </div>
  </div>
</template>

<script setup>
import { serverToday, serverCalendarDate, toLocalISO } from '../services/serverTime'
import DatePickerButton from '../components/DatePickerButton.vue'
import { ref, onMounted, nextTick, computed, watch, onUnmounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { frappeGet, frappePost } from '../api.js'
import * as XLSX from 'xlsx'
import PrintOptionsModal from '../components/PrintOptionsModal.vue'
import CustomerSearchModal from '../components/CustomerSearchModal.vue'
import DateFilter from '../components/DateFilter.vue'
import Warning from '../components/Warning.vue'
import { canViewPurchasePrice, accountBalanceChecker } from '../composables/usePermission.js'
import SalesInvoice from './SalesInvoice.vue'
import Quotation from './Quotation.vue'
import PurchaseInvoice from './PurchaseInvoice.vue'
import { useSubwindowWatcher } from '../services/shortcutManager'

import { formatDMY } from '../utils/date'
const props = defineProps({
  isSubWindow: { type: Boolean, default: false },
  ledgerName: { type: String, default: '' },
  ledgerType: { type: String, default: 'Customer' },
  ledgerLabel: { type: String, default: '' },
  initialFromDate: { type: String, default: '' },
  initialToDate: { type: String, default: '' }
})

const emit = defineEmits(['close'])

useSubwindowWatcher(ref(props.isSubWindow), {
  'ESCAPE': () => {
    if (showBillDetail.value) {
      showBillDetail.value = false
    } else if (selectedEntry.value) {
      closeDetail()
    } else {
      emit('close')
    }
  }
})

const router = useRouter()
const route = useRoute()

// Purchase invoice amounts / rates / bill detail carry buying prices
const canAccessPurchaseInvoice = computed(() => canViewPurchasePrice())

// ── Filter state ──
const partyType = ref('Customer')

// On an Employee ledger the GL `against` field holds the counter-account names,
// which is noise there — show the employee's name instead. All other ledger
// types keep the counter-account string unchanged.
function againstText(entry) {
  const type = ledgerData.value?.party_type || partyType.value
  if (type === 'Employee') {
    return entry.party_name || ledgerData.value?.label || entry.party || entry.against || ''
  }
  return entry.against || ''
}

// Employee identities in `against` are redacted server-side: non-admins receive the
// literal "Employee", admins receive the raw employee ID plus an `against_employees`
// [{id, name}] list. Clicking such a cell swaps the IDs for names (admins only —
// a non-admin payload carries neither the ID nor the name).
const revealedAgainst = ref(new Set())

function hasEmployeeAgainst(entry) {
  return !!entry?.against_employees?.length
}

function againstDisplay(entry) {
  const base = againstText(entry)
  if (!hasEmployeeAgainst(entry) || !revealedAgainst.value.has(entry)) return base
  return entry.against_employees.reduce((txt, e) => txt.split(e.id).join(e.name), base)
}

function toggleAgainstReveal(entry) {
  if (!hasEmployeeAgainst(entry)) return
  const set = revealedAgainst.value
  if (set.has(entry)) set.delete(entry)
  else set.add(entry)
}
const selectedParty = ref(null)   // { name, label, type }
const resolvingParty = ref(false) // party label being fetched on open
const fromDate = ref((() => { const d = serverCalendarDate(); d.setDate(d.getDate() - 90); return toLocalISO(d) })())
const toDate = ref(serverToday())

onMounted(async () => {
  window.addEventListener('keydown', onGlobalKeydown)
  window.addEventListener('resize', measureVirtual)
  if (props.initialFromDate) fromDate.value = props.initialFromDate
  if (props.initialToDate) toDate.value = props.initialToDate

  const party = props.ledgerName || route.query.party || route.query.customer || route.query.ledger
  const party_type = route.query.party_type || props.ledgerType || (route.query.customer ? 'Customer' : 'Account')
  const label = props.ledgerLabel || route.query.label

  if (party && party_type) {
    partyType.value = party_type
    
    let displayLabel = label || party
    if (!label && party) {
      // Keep the loading screen up while the label is fetched, before loadLedger runs
      resolvingParty.value = true
      // Try to fetch label if not provided
      try {
        const nameField = party_type === 'Customer' ? 'customer_name'
          : party_type === 'Supplier' ? 'supplier_name'
          : party_type === 'Account' ? 'account_name'
          : 'employee_name'
        
        if (['Customer', 'Supplier', 'Employee', 'Account'].includes(party_type)) {
          const doc = await frappeGet('frappe.client.get', { doctype: party_type, name: party })
          displayLabel = doc[nameField] || party
        }
      } catch (e) {
        console.warn('Failed to fetch party label:', e)
      } finally {
        resolvingParty.value = false
      }
    }

    selectedParty.value = { name: party, label: displayLabel, type: party_type }
    loadLedger()
  }
})

onUnmounted(() => {
  window.removeEventListener('keydown', onGlobalKeydown)
  window.removeEventListener('resize', measureVirtual)
  if (scrollFrame) cancelAnimationFrame(scrollFrame)
})

// ── Data state ──
const ledgerData = ref(null)
const loading = ref(false)
const error = ref('')

// ── Headings Filter state ──
const filters = ref({
  date: '',
  voucher_type: '',
  voucher_no: '',
  against: '',
  creation: '',
  debit: '',
  credit: '',
  balance: ''
})

const isAnyFilterActive = computed(() => {
  return Object.values(filters.value).some(val => val.trim() !== '')
})

function clearFilters() {
  for (const key in filters.value) {
    filters.value[key] = ''
  }
}

const filteredEntries = computed(() => {
  if (!ledgerData.value || !ledgerData.value.entries) return []
  return ledgerData.value.entries.filter(entry => {
    // Date filter: check raw and formatted date
    if (filters.value.date) {
      // Separators are normalised away so "13-08", "13/08" and "1308" all match
      const norm = v => String(v || '').toLowerCase().replace(/[-/]/g, '')
      const query = norm(filters.value.date)
      const rawDate = norm(entry.date)
      const formattedDate = norm(fmtDate(entry.date))
      if (!rawDate.includes(query) && !formattedDate.includes(query)) return false
    }

    // Voucher Type filter: match full type and abbreviation/label
    if (filters.value.voucher_type) {
      const query = filters.value.voucher_type.toLowerCase()
      const type = entry.voucher_type.toLowerCase()
      const label = voucherLabel(entry.voucher_type).toLowerCase()
      if (!type.includes(query) && !label.includes(query)) return false
    }

    // Voucher No filter
    if (filters.value.voucher_no) {
      const query = filters.value.voucher_no.toLowerCase()
      const no = entry.voucher_no.toLowerCase()
      if (!no.includes(query)) return false
    }

    // Against filter
    if (filters.value.against) {
      const query = filters.value.against.toLowerCase()
      // Match what the cell shows, plus the employee names an admin can reveal,
      // so searching by name keeps working while the cell displays employee IDs.
      const haystack = [againstText(entry), ...(entry.against_employees || []).map((e) => e.name)]
        .join(' ')
        .toLowerCase()
      if (!haystack.includes(query)) return false
    }

    // Creation filter
    if (filters.value.creation) {
      const query = filters.value.creation.toLowerCase()
      const creation = (entry.creation || '').toLowerCase()
      const timeStr = fmtTime(entry.creation).toLowerCase()
      if (!creation.includes(query) && !timeStr.includes(query)) return false
    }

    // Debit filter
    if (filters.value.debit) {
      const query = filters.value.debit.toLowerCase()
      if (entry.is_cancelled && entry.cancelled_is_debit) {
        const val = String(entry.cancelled_amount).toLowerCase()
        const formatted = fmt(entry.cancelled_amount).toLowerCase()
        if (!val.includes(query) && !formatted.includes(query)) return false
      } else if (entry.debit) {
        const val = String(entry.debit).toLowerCase()
        const formatted = fmt(entry.debit).toLowerCase()
        if (!val.includes(query) && !formatted.includes(query)) return false
      } else {
        return false
      }
    }

    // Credit filter
    if (filters.value.credit) {
      const query = filters.value.credit.toLowerCase()
      if (entry.is_cancelled && !entry.cancelled_is_debit) {
        const val = String(entry.cancelled_amount).toLowerCase()
        const formatted = fmt(entry.cancelled_amount).toLowerCase()
        if (!val.includes(query) && !formatted.includes(query)) return false
      } else if (entry.credit) {
        const val = String(entry.credit).toLowerCase()
        const formatted = fmt(entry.credit).toLowerCase()
        if (!val.includes(query) && !formatted.includes(query)) return false
      } else {
        return false
      }
    }

    // Balance filter
    if (filters.value.balance) {
      const query = filters.value.balance.toLowerCase()
      if (entry.is_cancelled) {
        return false
      } else {
        const val = String(entry.balance).toLowerCase()
        const absVal = String(Math.abs(entry.balance)).toLowerCase()
        const formatted = fmt(Math.abs(entry.balance)).toLowerCase()
        const suffix = (entry.balance < 0 ? 'cr' : 'dr').toLowerCase()
        if (!val.includes(query) && !absVal.includes(query) && !formatted.includes(query) && !suffix.includes(query)) return false
      }
    }

    return true
  })
})

// The table subtree mounts after ledgerData is set, so the viewport/row height
// can only be measured once it has rendered.
watch(ledgerData, () => {
  nextTick(measureVirtual)
})

watch(filteredEntries, (newVal) => {
  if (newVal.length === 0) {
    closeDetail()
    return
  }
  const currentIdx = newVal.findIndex(e => e === selectedEntry.value)
  if (currentIdx !== -1) {
    focusedIdx.value = currentIdx
  } else {
    const lastIdx = newVal.length - 1
    onRowClick(newVal[lastIdx], lastIdx)
    scrollRowIntoView(lastIdx)
  }
})

const totalDebit = computed(() => {
  if (!ledgerData.value || !ledgerData.value.entries) return 0
  return ledgerData.value.entries.reduce((sum, entry) => sum + (Number(entry.debit) || 0), 0)
})

const totalCredit = computed(() => {
  if (!ledgerData.value || !ledgerData.value.entries) return 0
  return ledgerData.value.entries.reduce((sum, entry) => sum + (Number(entry.credit) || 0), 0)
})

// ── Detail panel state ──
const selectedEntry = ref(null)
const voucherDetail = ref(null)
const detailLoading = ref(false)
const focusedIdx = ref(-1)

// ── GL cache: one server call covers a wide date range; date-filter changes are
// applied locally against it. Only refetched when the requested range falls outside
// what's cached, or on an explicit Refresh. ──
const ledgerCache = ref(null) // { partyKey, from, to, opening_balance, entries, label, party, party_type }
const lastFetchMs = ref(null)

function partyKey() {
  return `${partyType.value}:${selectedParty.value?.name}`
}

function cacheCovers(from, to) {
  const c = ledgerCache.value
  return !!c && c.partyKey === partyKey() && from >= c.from && to <= c.to
}

async function fetchAndCache(from, to) {
  const startedAt = performance.now()
  const data = await frappeGet('ssplbilling.api.ledger_api.get_general_ledger', {
    party_type: partyType.value,
    party: selectedParty.value.name,
    from_date: from,
    to_date: to,
    company: localStorage.getItem('wb-company') || '',
    // Employee ledgers and names follow the logged-in user's own admin flag,
    // checked server-side; inherited settings do not change it.
  })
  // Round-trip of the fetch that built this cache (network + server), shown in the
  // header next to the entry count. Window/filter changes are served from the cache
  // and do not refetch, so this keeps reporting the cost of the fetch behind it.
  lastFetchMs.value = performance.now() - startedAt
  ledgerCache.value = {
    partyKey: partyKey(),
    from,
    to,
    opening_balance: data.opening_balance,
    entries: data.entries,
    label: data.label,
    party: data.party,
    party_type: data.party_type,
  }
}

// Derive the entries/opening/closing for a sub-range from the cached wide-range fetch.
// Per-entry `balance` is already an absolute running balance (from ERPNext's GL report
// engine), so it needs no recomputation — only the window's opening balance does.
function computeWindow(cache, from, to) {
  let opening = cache.opening_balance
  const windowEntries = []
  for (const e of cache.entries) {
    if (e.date < from) {
      opening += e.debit - e.credit
    } else if (e.date <= to) {
      windowEntries.push(e)
    }
  }
  // Cancelled rows carry balance=null (zero impact) — find the last REAL entry
  // for the closing balance, not just the last row chronologically.
  let closing = opening
  for (let i = windowEntries.length - 1; i >= 0; i--) {
    if (windowEntries[i].balance != null) {
      closing = windowEntries[i].balance
      break
    }
  }
  return {
    party_type: cache.party_type,
    party: cache.party,
    label: cache.label,
    from_date: from,
    to_date: to,
    opening_balance: opening,
    closing_balance: closing,
    entries: windowEntries,
  }
}

function fyStartISO() {
  const [y, m] = getLocalDateParts()
  const fromYear = m < 4 ? y - 1 : y
  return `${fromYear}-04-01`
}

const showDateModal = ref(false)

function handleDateConfirm(dates) {
  fromDate.value = dates.from
  toDate.value = dates.to
  applyDateRange()
}

function getLocalDateParts() {
  const now = serverCalendarDate()
  const options = { year: 'numeric', month: '2-digit', day: '2-digit' }
  const formatter = new Intl.DateTimeFormat('en-CA', options)
  return formatter.format(now).split('-').map(Number)
}

function todayISO() {
  const [y, m, d] = getLocalDateParts()
  return `${y}-${m.toString().padStart(2, '0')}-${d.toString().padStart(2, '0')}`
}

function yesterdayISO() {
  const date = serverCalendarDate()
  date.setDate(date.getDate() - 1)
  const options = { year: 'numeric', month: '2-digit', day: '2-digit' }
  const formatter = new Intl.DateTimeFormat('en-CA', options)
  return formatter.format(date)
}

const activeQuickRange = computed(() => {
  const [y, m, d] = getLocalDateParts()
  const todayISO = `${y}-${m.toString().padStart(2, '0')}-${d.toString().padStart(2, '0')}`

  const isToday = fromDate.value === todayISO && toDate.value === todayISO
  if (isToday) return 'T'

  const yISO = yesterdayISO()
  const isYesterday = fromDate.value === yISO && toDate.value === yISO
  if (isYesterday) return 'Y'

  const currentMonthStart = `${y}-${m.toString().padStart(2, '0')}-01`
  const isCM = fromDate.value === currentMonthStart && toDate.value === todayISO
  if (isCM) return 'CM'

  let lmYear = y
  let lmMonth = m - 1
  if (lmMonth === 0) {
    lmMonth = 12
    lmYear--
  }
  const lastDayOfLm = new Date(lmYear, lmMonth, 0).getDate()
  const lmStart = `${lmYear}-${lmMonth.toString().padStart(2, '0')}-01`
  const lmEnd = `${lmYear}-${lmMonth.toString().padStart(2, '0')}-${lastDayOfLm.toString().padStart(2, '0')}`
  const isLM = fromDate.value === lmStart && toDate.value === lmEnd
  if (isLM) return 'LM'

  const fromYear = m < 4 ? y - 1 : y
  const fyStart = `${fromYear}-04-01`
  const isFY = fromDate.value === fyStart && toDate.value === todayISO
  if (isFY) return 'FY'

  return null
})

function addDaysISO(iso, days) {
  const d = new Date(iso + 'T00:00:00')
  d.setDate(d.getDate() + days)
  return toLocalISO(d)
}

// Outer arrow buttons: slide the whole range by a day, keeping its length.
function shiftRange(days) {
  if (!fromDate.value || !toDate.value) return
  fromDate.value = addDaysISO(fromDate.value, days)
  toDate.value = addDaysISO(toDate.value, days)
  nextTick(() => {
    applyDateRange()
  })
}

// Arrow buttons: step one date by a day; the other date follows so the range never inverts.
function shiftDate(which, days) {
  const target = which === 'from' ? fromDate : toDate
  if (!target.value) return
  target.value = addDaysISO(target.value, days)
  if (fromDate.value > toDate.value) {
    if (which === 'from') toDate.value = fromDate.value
    else fromDate.value = toDate.value
  }
  nextTick(() => {
    applyDateRange()
  })
}

function setQuickRange(range) {
  const [y, m, d] = getLocalDateParts()
  const todayISO = `${y}-${m.toString().padStart(2, '0')}-${d.toString().padStart(2, '0')}`

  let fromISO = todayISO
  let toISO = todayISO

  if (range === 'T') {
    fromISO = todayISO
    toISO = todayISO
  } else if (range === 'Y') {
    const yISO = yesterdayISO()
    fromISO = yISO
    toISO = yISO
  } else if (range === 'CM') {
    fromISO = `${y}-${m.toString().padStart(2, '0')}-01`
    toISO = todayISO
  } else if (range === 'LM') {
    let lmYear = y
    let lmMonth = m - 1
    if (lmMonth === 0) {
      lmMonth = 12
      lmYear--
    }
    const lastDayOfLm = new Date(lmYear, lmMonth, 0).getDate()
    fromISO = `${lmYear}-${lmMonth.toString().padStart(2, '0')}-01`
    toISO = `${lmYear}-${lmMonth.toString().padStart(2, '0')}-${lastDayOfLm.toString().padStart(2, '0')}`
  } else if (range === 'FY') {
    const fromYear = m < 4 ? y - 1 : y
    fromISO = `${fromYear}-04-01`
    toISO = todayISO
  }

  fromDate.value = fromISO
  toDate.value = toISO

  nextTick(() => {
    applyDateRange()
  })
}

// ── UI ──
const printModalVisible = ref(false)
const printModalInvoiceName = ref('')
const printModalDoctype = ref('')
const tableBodyRef = ref(null)
const tableScrollRef = ref(null)
const spacerTopRef = ref(null)

// ── Row virtualization ──
// A 7k-entry ledger rendered ~63k cells, each with a `focusedIdx === idx` class
// binding re-evaluated on every keystroke. Only the visible slice is rendered now;
// two spacer rows hold the scroll height of everything above and below it.
// Rows are single-line and uniform height, so a measured row height is exact.
const ROW_H_FALLBACK = 41
const OVERSCAN = 12
const rowHeight = ref(ROW_H_FALLBACK)
const scrollTop = ref(0)
const viewportH = ref(0)
const entriesTop = ref(0)   // scroll offset of the first entry row within the scroller
let scrollFrame = null

const virtualRange = computed(() => {
  const total = filteredEntries.value.length
  const h = rowHeight.value || ROW_H_FALLBACK
  if (!total) return { start: 0, end: 0, padTop: 0, padBottom: 0 }
  const above = Math.max(0, scrollTop.value - entriesTop.value)
  const start = Math.max(0, Math.min(total - 1, Math.floor(above / h) - OVERSCAN))
  const count = Math.ceil((viewportH.value || 0) / h) + OVERSCAN * 2
  const end = Math.min(total, start + Math.max(count, OVERSCAN * 2))
  return { start, end, padTop: start * h, padBottom: (total - end) * h }
})

const visibleRows = computed(() => {
  const { start, end } = virtualRange.value
  const out = []
  for (let i = start; i < end; i++) out.push({ entry: filteredEntries.value[i], idx: i })
  return out
})

function onTableScroll() {
  if (scrollFrame) return
  scrollFrame = requestAnimationFrame(() => {
    scrollFrame = null
    const sc = tableScrollRef.value
    if (sc) scrollTop.value = sc.scrollTop
  })
}

// Row height and the entry block's offset are both measured from live DOM — the
// offset must not be derived from the header height, which is sticky and whose
// two rows wrap differently at narrow widths.
function measureVirtual() {
  const sc = tableScrollRef.value
  if (!sc) return
  viewportH.value = sc.clientHeight
  scrollTop.value = sc.scrollTop
  const spacer = spacerTopRef.value
  if (spacer) {
    entriesTop.value = spacer.getBoundingClientRect().top - sc.getBoundingClientRect().top + sc.scrollTop
  }
  const row = tableBodyRef.value?.querySelector('tr[data-idx]')
  if (row) {
    const h = row.getBoundingClientRect().height
    if (h > 0) rowHeight.value = h
  }
}

// Scroll the window so `idx` is rendered, for jumps that land outside it
// (End/Home, and the filter watcher re-selecting the last row).
function ensureRowRendered(idx) {
  const { start, end } = virtualRange.value
  if (idx >= start + 2 && idx < end - 2) return false
  const sc = tableScrollRef.value
  if (!sc) return false
  const h = rowHeight.value || ROW_H_FALLBACK
  const target = Math.max(0, entriesTop.value + idx * h - (viewportH.value || 0) / 2)
  sc.scrollTop = target
  scrollTop.value = sc.scrollTop
  return true
}
const tableHeadRef = ref(null)

// ── Bill Detail Subwindow ──
const showBillDetail = ref(false)
const billName = ref('')
const billType = ref('')

function openBillDetail() {
  if (!selectedEntry.value) return
  if (selectedEntry.value.voucher_type === 'Purchase Invoice' && !canAccessPurchaseInvoice.value) {
    return
  }
  billName.value = selectedEntry.value.voucher_no
  billType.value = selectedEntry.value.voucher_type
  showBillDetail.value = true
}

function openInvoiceDetail(voucherType, voucherNo) {
  if (['Sales Invoice', 'Purchase Invoice'].includes(voucherType)) {
    if (voucherType === 'Purchase Invoice' && !canAccessPurchaseInvoice.value) {
      return
    }
    billName.value = voucherNo
    billType.value = voucherType
    showBillDetail.value = true
  } else {
    openInErpNext(voucherType, voucherNo)
  }
}

// ── Print Logic ──
function openLedgerPrint() {
  if (!ledgerData.value) return
  // The ledger templates get no doc — document_name is their only input, so the party,
  // the on-screen date range, the party type and the company ride along as `||`-separated
  // parts. The templates hand it to get_ledger_for_print, the same engine as this screen.
  printModalInvoiceName.value = [
    ledgerData.value.party,
    fromDate.value || '',
    toDate.value || '',
    ledgerData.value.party_type || partyType.value || 'Customer',
    localStorage.getItem('wb-company') || '',
  ].join('||')
  // The ledger print formats (Customer Ledger / Customer Ledger Thermal) are stored with
  // an empty document_type, so 'General Ledger' matched no templates at all and the dialog
  // opened with an empty dropdown.
  printModalDoctype.value = ''
  printModalVisible.value = true
}

function openVoucherPrint() {
  if (!selectedEntry.value) return
  printModalInvoiceName.value = selectedEntry.value.voucher_no
  printModalDoctype.value = selectedEntry.value.voucher_type
  printModalVisible.value = true
}

// ── Customer Search Modal ──
const showCustomerSearchModal = ref(false)
const ledgerCustSearchModalRef = ref(null)

function openCustomerSearch() {
  showCustomerSearchModal.value = true
  nextTick(() => ledgerCustSearchModalRef.value?.focus())
}

function pickCustomer(item) {
  showCustomerSearchModal.value = false
  selectedParty.value = item
  partyType.value = item.type
  clearFilters()
  loadLedger()
}

function clearSelection() {
  selectedParty.value = null
  ledgerData.value = null
  lastFetchMs.value = null
  error.value = ''
  clearFilters()
  closeDetail()
}

// ── Open/refresh ledger: (re)builds the wide-range cache, then applies the current filter ──
async function loadLedger({ forceRefresh = false } = {}) {
  if (!selectedParty.value || loading.value) return
  // Account ledgers hidden by "Show Balance for Account Ledgers" (Dashboard Tile Access)
  if (!accountBalanceChecker()({ ...selectedParty.value, type: selectedParty.value.type || partyType.value })) {
    error.value = `You are not allowed to view the ledger of ${selectedParty.value.label || selectedParty.value.name}.`
    selectedParty.value = null
    ledgerData.value = null
    return
  }
  loading.value = true
  error.value = ''
  revealedAgainst.value.clear()
  closeDetail()
  try {
    // Cache the whole financial year (or wider, if the current filter already extends
    // past it) up front, so quick-range and date-filter changes stay local afterwards.
    const today = todayISO()
    const wideFrom = fromDate.value < fyStartISO() ? fromDate.value : fyStartISO()
    const wideTo = toDate.value > today ? toDate.value : today
    if (forceRefresh || !cacheCovers(wideFrom, wideTo)) {
      await fetchAndCache(wideFrom, wideTo)
    }
    applyCachedWindow()
  } catch (e) {
    console.error('Failed to load GL ledger:', e)
    error.value = e?.message || 'Failed to refresh ledger. Check console for details.'
    // Server refuses employee ledgers to non-admins: drop the selection like before
    if (partyType.value === 'Employee') {
      selectedParty.value = null
      ledgerData.value = null
    }
  } finally {
    loading.value = false
  }
}

function refreshLedger() {
  loadLedger({ forceRefresh: true })
}

// ── Apply the selected from/to dates: filters the cache locally, only hitting the
// server if the requested range isn't already covered. ──
async function applyDateRange() {
  if (!selectedParty.value || loading.value) return
  if (!cacheCovers(fromDate.value, toDate.value)) {
    loading.value = true
    error.value = ''
    closeDetail()
    try {
      const c = ledgerCache.value
      const sameParty = c && c.partyKey === partyKey()
      const unionFrom = sameParty && c.from < fromDate.value ? c.from : fromDate.value
      const unionTo = sameParty && c.to > toDate.value ? c.to : toDate.value
      await fetchAndCache(unionFrom, unionTo)
    } catch (e) {
      console.error('Failed to load GL ledger:', e)
      error.value = e?.message || 'Failed to refresh ledger. Check console for details.'
      loading.value = false
      return
    }
    loading.value = false
  }
  applyCachedWindow()
}

function applyCachedWindow() {
  closeDetail()
  const data = computeWindow(ledgerCache.value, fromDate.value, toDate.value)
  ledgerData.value = data
  nextTick(() => {
    if (filteredEntries.value.length > 0) {
      const lastIdx = filteredEntries.value.length - 1
      onRowClick(filteredEntries.value[lastIdx], lastIdx)
      scrollRowIntoView(lastIdx)
    }
  })
}

// ── Row selection & Preview ──
// Voucher detail is fetched per voucher on demand and memoised on the entry object
// (entry refs are stable across computeWindow, so the cache survives date/filter
// changes). Keyboard navigation debounces the fetch so holding ↓ does not fire one
// request per keypress; a click fetches immediately.
const detailSeq = ref(0)
let detailTimer = null

function onRowClick(entry, idx, { immediate = false } = {}) {
  focusedIdx.value = idx
  if (selectedEntry.value === entry) return
  selectedEntry.value = entry
  voucherDetail.value = entry._detail || entry.detail || null
  loadVoucherDetail(entry, immediate)
}

function loadVoucherDetail(entry, immediate) {
  if (detailTimer) { clearTimeout(detailTimer); detailTimer = null }
  if (!entry || entry._detail || entry.detail) return
  if (!entry.voucher_type || !entry.voucher_no) return

  const seq = ++detailSeq.value
  const run = async () => {
    detailLoading.value = true
    try {
      const detail = await frappeGet('ssplbilling.api.ledger_api.get_ledger_voucher_detail', {
        voucher_type: entry.voucher_type,
        voucher_no: entry.voucher_no,
      })
      entry._detail = detail || null
      // Focus may have moved on while this was in flight — drop the stale response.
      if (seq === detailSeq.value && selectedEntry.value === entry) {
        voucherDetail.value = entry._detail
      }
    } catch (e) {
      console.error('Failed to load voucher detail:', e)
    } finally {
      if (seq === detailSeq.value) detailLoading.value = false
    }
  }

  if (immediate) run()
  else detailTimer = setTimeout(run, 150)
}

function closeDetail() {
  if (detailTimer) { clearTimeout(detailTimer); detailTimer = null }
  detailSeq.value++
  detailLoading.value = false
  selectedEntry.value = null
  voucherDetail.value = null
  focusedIdx.value = -1
}

function onGlobalKeydown(e) {
  if (showCustomerSearchModal.value || printModalVisible.value || showBillDetail.value || showDateModal.value) return
  if (document.activeElement && ['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement.tagName)) return
  if (!filteredEntries.value || !filteredEntries.value.length) return

  const len = filteredEntries.value.length

  if (e.key === 'ArrowDown') {
    e.preventDefault()
    const nextIdx = Math.min(focusedIdx.value + 1, len - 1)
    onRowClick(filteredEntries.value[nextIdx], nextIdx)
    scrollRowIntoView(nextIdx)
  } else if (e.key === 'ArrowUp') {
    e.preventDefault()
    const prevIdx = Math.max(focusedIdx.value - 1, 0)
    onRowClick(filteredEntries.value[prevIdx], prevIdx)
    scrollRowIntoView(prevIdx)
  } else if (e.key === 'Home') {
    e.preventDefault()
    onRowClick(filteredEntries.value[0], 0)
    scrollRowIntoView(0)
  } else if (e.key === 'End') {
    e.preventDefault()
    const lastIdx = len - 1
    onRowClick(filteredEntries.value[lastIdx], lastIdx)
    scrollRowIntoView(lastIdx)
  } else if (e.key === 'F4') {
    e.preventDefault()
    showDateModal.value = true
  } else if (e.key === 'Enter') {
    if (focusedIdx.value !== -1 && selectedEntry.value) {
      e.preventDefault()
      if (['Sales Invoice', 'Quotation'].includes(selectedEntry.value.voucher_type)) {
        openBillDetail()
      } else {
        openInErpNext(selectedEntry.value.voucher_type, selectedEntry.value.voucher_no)
      }
    }
  } else if (e.key === 'Escape' && selectedEntry.value) {
    e.preventDefault()
    closeDetail()
  }
}

let scrollRequest = 0

async function scrollRowIntoView(idx) {
  const request = ++scrollRequest
  let row
  // Mount the table before measuring, then render the measured spacer heights
  // before jumping. Otherwise the browser clamps the jump to the old height.
  for (let attempt = 0; attempt < 3; attempt++) {
    await nextTick()
    if (request !== scrollRequest) return
    measureVirtual()
    await nextTick()
    if (request !== scrollRequest) return
    ensureRowRendered(idx)
    await nextTick()
    if (request !== scrollRequest) return
    row = tableBodyRef.value?.querySelector(`tr[data-idx="${idx}"]`)
    if (row) break
  }
  if (!row) return

  const scroller = tableScrollRef.value
  if (!scroller) {
    row.scrollIntoView({ block: 'nearest' })
    return
  }

  // The thead is `sticky top-0`, so it overlays the top of the scroll area.
  // scrollIntoView({ block: 'nearest' }) knows nothing about that and parks the
  // row underneath it when moving up — clamp against the header's bottom edge
  // (both header rows: labels + filters) instead.
  const headH = tableHeadRef.value?.offsetHeight || 0
  const sRect = scroller.getBoundingClientRect()
  const rRect = row.getBoundingClientRect()
  const topLimit = sRect.top + headH

  if (rRect.top < topLimit) {
    scroller.scrollTop -= topLimit - rRect.top
  } else if (rRect.bottom > sRect.bottom) {
    scroller.scrollTop += rRect.bottom - sRect.bottom
  }
  scrollTop.value = scroller.scrollTop
}

// ── Formatting ──
function fmtDuration(ms) {
  if (ms == null) return ''
  return ms < 1000 ? `${Math.round(ms)} ms` : `${(ms / 1000).toFixed(2)} s`
}

function fmt(n) {
  return (Number(n) || 0).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}

function fmtWeekday(value) {
  if (!value) return ''
  const datePart = String(value).split(/[ T]/)[0]
  const date = new Date(`${datePart}T00:00:00Z`)
  if (isNaN(date.getTime())) return ''
  return date.toLocaleDateString('en-US', { weekday: 'long', timeZone: 'UTC' })
}

function fmtDate(d) {
  return formatDMY(d, '—')
}

function fmtTime(dt) {
  if (!dt) return '—'
  const time = (dt.split(' ')[1] || '').split('.')[0]
  const [h, m] = time.split(':')
  if (h === undefined || m === undefined) return '—'
  const hh = Number(h)
  return `${hh % 12 || 12}:${m} ${hh >= 12 ? 'PM' : 'AM'}`
}

function voucherLabel(type) {
  const map = {
    'Sales Invoice': 'SI', 'Purchase Invoice': 'PI', 'Payment Entry': 'PE',
    'Journal Entry': 'JE', 'Stock Entry': 'SE', 'Delivery Note': 'DN',
    'Purchase Receipt': 'PR', 'Sales Order': 'SO', 'Purchase Order': 'PO',
  }
  return map[type] || (type || '?').slice(0, 3).toUpperCase()
}

function voucherBadge(type) {
  const map = {
    'Sales Invoice':    'bg-[var(--color-info)]/20 text-[var(--color-info)]',
    'Payment Entry':    'bg-[var(--color-success)]/20 text-[var(--color-success)]',
    'Journal Entry':    'bg-[var(--color-warning)]/20 text-[var(--color-warning)]',
    'Purchase Invoice': 'bg-[var(--color-supplier)]/20 text-[var(--color-supplier)]',
    'Sales Order':      'bg-[var(--color-info)]/10 text-[var(--color-info)]',
  }
  return map[type] || 'bg-[var(--color-surface-raised)] text-[var(--color-text-muted)]'
}

// ── Excel export ──
function exportExcel() {
  if (!ledgerData.value) return
  const d = ledgerData.value

  const rows = []

  // Title rows
  rows.push([`General Ledger — ${d.label}`])
  rows.push([`${d.party_type}  |  ${fmtDate(d.from_date)} to ${fmtDate(d.to_date)}`])
  rows.push([])

  // Header
  rows.push(['Date', 'Voucher Type', 'Voucher No', 'Against', 'Created', 'Debit (Dr)', 'Credit (Cr)', 'Balance'])

  // Opening row
  rows.push([
    `Opening (before ${fmtDate(d.from_date)})`, '', '', '', '',
    '',
    '',
    Math.abs(d.opening_balance),
  ])

  // Entry rows
  for (const e of filteredEntries.value) {
    rows.push([
      fmtDate(e.date),
      e.voucher_type,
      e.voucher_no,
      againstText(e),
      e.creation || '',
      e.debit || '',
      e.credit || '',
      Math.abs(e.balance),
    ])
  }

  // Closing row
  rows.push([])
  rows.push([
    'Closing Balance', '', '', '', '',
    totalDebit.value,
    totalCredit.value,
    Math.abs(d.closing_balance),
  ])

  const ws = XLSX.utils.aoa_to_sheet(rows)

  // Column widths
  ws['!cols'] = [
    { wch: 12 }, { wch: 18 }, { wch: 22 }, { wch: 28 }, { wch: 30 },
    { wch: 14 }, { wch: 14 }, { wch: 16 },
  ]

  const wb = XLSX.utils.book_new()
  XLSX.utils.book_append_sheet(wb, ws, 'General Ledger')

  const filename = `GL_${d.party}_${d.from_date}_${d.to_date}.xlsx`
  XLSX.writeFile(wb, filename)
}

function openInErpNext(voucherType, voucherNo) {
  if (voucherType === 'Purchase Invoice' && !canAccessPurchaseInvoice.value) {
    return
  }
  const dtMap = {
    'Sales Invoice': 'sales-invoice',
    'Purchase Invoice': 'purchase-invoice',
    'Payment Entry': 'payment-entry',
    'Journal Entry': 'journal-entry',
    'Stock Entry': 'stock-entry',
    'Delivery Note': 'delivery-note',
  }
  const dt = dtMap[voucherType] || voucherType.toLowerCase().replace(/\s+/g, '-')
  window.open(`/app/${dt}/${encodeURIComponent(voucherNo)}`, '_blank')
}

// ── Cancel transaction (Voucher No click) ──
// Only these doctypes are wired up server-side (ssplbilling.api.cancellation_api).
// Other voucher types (Stock Entry, Delivery Note, Sales Order, Purchase Order)
// keep the old "open in ERPNext" click behavior — viewing them here is still
// available via the "Open in ERPNext" button in the detail panel regardless.
const CANCELLABLE_VOUCHER_TYPES = ['Sales Invoice', 'Purchase Invoice', 'Journal Entry', 'Payment Entry']
const showCancelWarning = ref(false)
const cancelTarget = ref(null) // { voucher_type, voucher_no }
const cancelling = ref(false)

function onVoucherNoClick(entry) {
  if (entry.is_cancelled) {
    openInErpNext(entry.voucher_type, entry.voucher_no)
    return
  }
  if (CANCELLABLE_VOUCHER_TYPES.includes(entry.voucher_type)) {
    cancelTarget.value = { voucher_type: entry.voucher_type, voucher_no: entry.voucher_no }
    showCancelWarning.value = true
  } else {
    openInErpNext(entry.voucher_type, entry.voucher_no)
  }
}

async function doCancelTransaction() {
  if (!cancelTarget.value || cancelling.value) return
  cancelling.value = true
  try {
    await frappePost('ssplbilling.api.cancellation_api.cancel_document', {
      doctype: cancelTarget.value.voucher_type,
      name: cancelTarget.value.voucher_no,
    })
    showCancelWarning.value = false
    cancelTarget.value = null
    await loadLedger({ forceRefresh: true })
  } catch (e) {
    showCancelWarning.value = false
    alert(e.message || 'Failed to cancel the transaction.')
  } finally {
    cancelling.value = false
  }
}
</script>

<style scoped>
* { font-weight: 400; }

.detail-panel {
  font-size: 19.5px !important;
}
.detail-panel .text-sm {
  font-size: 21px !important;
}
.detail-panel .text-xs {
  font-size: 18px !important;
}
.detail-panel .text-\[11px\] {
  font-size: 16.5px !important;
}
.detail-panel .text-\[10px\] {
  font-size: 15px !important;
}
.detail-panel svg {
  width: 21px !important;
  height: 21px !important;
}

/* Padding overrides (decreased to 0.25x) */
.detail-panel .p-4 {
  padding: 4px !important;
}
.detail-panel .p-3 {
  padding: 3px !important;
}
.detail-panel .p-2 {
  padding: 2px !important;
}
.detail-panel .p-1 {
  padding: 1px !important;
}
.detail-panel .px-4 {
  padding-left: 4px !important;
  padding-right: 4px !important;
}
.detail-panel .py-3 {
  padding-top: 3px !important;
  padding-bottom: 3px !important;
}
.detail-panel .px-2 {
  padding-left: 2px !important;
  padding-right: 2px !important;
}
.detail-panel .py-0\.5 {
  padding-top: 0.5px !important;
  padding-bottom: 0.5px !important;
}
.detail-panel .pt-4 {
  padding-top: 4px !important;
}
.detail-panel .pt-2 {
  padding-top: 2px !important;
}
.detail-panel .py-2 {
  padding-top: 2px !important;
  padding-bottom: 2px !important;
}
.detail-panel .py-2\.5 {
  padding-top: 2.5px !important;
  padding-bottom: 2.5px !important;
}

/* Margin and spacing overrides (decreased to 0.25x) */
.detail-panel .space-y-2 > :not([hidden]) ~ :not([hidden]) {
  margin-top: 2px !important;
}
.detail-panel .mb-4 {
  margin-bottom: 4px !important;
}
.detail-panel .mb-2 {
  margin-bottom: 2px !important;
}
.detail-panel .mb-1 {
  margin-bottom: 1px !important;
}
.detail-panel .mt-6 {
  margin-top: 6px !important;
}
.detail-panel .mt-2 {
  margin-top: 2px !important;
}
.detail-panel .mt-1 {
  margin-top: 1px !important;
}
.detail-panel .ref-open-btn {
  font-size: 11px !important;
  font-weight: bold !important;
  height: 16px !important;
  padding: 0 4px !important;
  display: inline-flex !important;
  align-items: center !important;
  justify-content: center !important;
  line-height: 1 !important;
}
</style>
