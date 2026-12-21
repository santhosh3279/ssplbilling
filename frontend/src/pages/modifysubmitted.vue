<template>
  <div class="flex h-screen flex-col bg-[var(--color-bg)] text-[var(--color-text)] font-sans select-none overflow-hidden">
    <!-- HEADER -->
    <header class="flex h-14 shrink-0 items-center justify-between border-b border-[var(--color-border)] bg-[var(--color-surface)] px-6 shadow-sm">
      <div class="flex items-center gap-4">
        <button
          @click="$router.push('/')"
          class="flex h-9 w-9 items-center justify-center rounded-xl bg-[var(--color-surface-raised)] border border-[var(--color-border)] text-[var(--color-text-muted)] hover:text-[var(--color-text)] hover:border-[var(--color-info)] transition-all shadow-sm active:scale-95"
          title="Back to Dashboard (Esc)"
        >
          <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
            <path d="m15 18-6-6 6-6"/>
          </svg>
        </button>
        <div>
          <h1 class="text-xl font-black uppercase tracking-wider text-[var(--color-text)] flex items-center gap-2">
            <span>Modify Submitted</span>
            <span class="text-xs px-2 py-0.5 rounded-md bg-[var(--color-info)]/15 text-[var(--color-info)] font-bold tracking-widest uppercase">
              Submitted Only
            </span>
          </h1>
        </div>
      </div>

      <div class="flex items-center gap-3">
        <span v-if="activePage === 'bill-date' || activePage === 'bill-number'" class="text-xs font-mono text-[var(--color-text-muted)] bg-[var(--color-surface-raised)] px-2.5 py-1 rounded-lg border border-[var(--color-border)]">
          F8 to Save
        </span>
      </div>
    </header>

    <div class="flex min-h-0 flex-1 flex-col md:flex-row">
      <aside class="w-full shrink-0 border-b border-[var(--color-border)] bg-[var(--color-surface)] p-4 md:w-64 md:border-b-0 md:border-r md:p-5">
        <p class="mb-3 px-3 text-xs font-bold uppercase tracking-widest text-[var(--color-text-muted)]">Pages</p>
        <nav aria-label="Modify Submitted pages" class="flex gap-2 overflow-x-auto md:flex-col">
          <button
            v-for="(page, index) in pages"
            :key="page.id"
            type="button"
            @click="activePage = page.id"
            :disabled="loadingDraft || loadingUpdate || loadingRename || batchConverting"
            :aria-current="activePage === page.id ? 'page' : undefined"
            class="flex w-full min-w-max items-center gap-3 rounded-xl border px-3 py-3 text-left transition-colors md:min-w-0"
            :class="activePage === page.id
              ? 'border-[var(--color-info)]/40 bg-[var(--color-info)]/10 text-[var(--color-info)]'
              : 'border-transparent text-[var(--color-text-muted)] hover:bg-[var(--color-surface-raised)] hover:text-[var(--color-text)]'"
          >
            <span class="text-xs font-bold font-mono">{{ String(index + 1).padStart(2, '0') }}</span>
            <span class="text-sm font-bold">{{ page.label }}</span>
          </button>
        </nav>
      </aside>

      <main class="min-w-0 flex-1 overflow-y-auto custom-scrollbar p-6 lg:p-8">
      <div class="max-w-4xl mx-auto space-y-6">

        <div v-if="fetchError || (updateSuccessMessage && activePage === 'bill-date')" class="rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] p-4 shadow-sm">
          <!-- Error message -->
          <div
            v-if="fetchError"
            class="mt-4 rounded-xl bg-[var(--color-danger)]/15 border border-[var(--color-danger)]/40 p-4 text-[var(--color-danger)] text-sm font-semibold flex items-start gap-3"
          >
            <svg class="shrink-0 mt-0.5" xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <circle cx="12" cy="12" r="10"/>
              <line x1="12" y1="8" x2="12" y2="12"/>
              <line x1="12" y1="16" x2="12.01" y2="16"/>
            </svg>
            <div class="flex-1 leading-relaxed">{{ fetchError }}</div>
          </div>

          <!-- Success message -->
          <div
            v-if="updateSuccessMessage && activePage === 'bill-date'"
            class="mt-4 rounded-xl bg-[var(--color-success)]/15 border border-[var(--color-success)]/40 p-4 text-[var(--color-success)] text-sm font-semibold flex items-start gap-3"
          >
            <svg class="shrink-0 mt-0.5" xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
              <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/>
              <polyline points="22 4 12 14.01 9 11.01"/>
            </svg>
            <div class="flex-1 leading-relaxed">{{ updateSuccessMessage }}</div>
          </div>
        </div>

        <div v-if="renameResult && activePage === 'bill-number'" class="rounded-2xl border border-[var(--color-success)]/40 bg-[var(--color-success)]/10 p-6">
          <h2 class="text-lg font-bold text-[var(--color-success)]">Bill number changed</h2>
          <p class="mt-2 text-sm text-[var(--color-text)]">
            <span class="font-mono">{{ renameResult.old_name }}</span> is now
            <span class="font-mono font-bold text-[var(--color-info)]">{{ renameResult.new_name }}</span>
            ({{ renameResult.naming_series }}).{{ renameResult.docstatus === 0 ? '' : ' Ledger, stock and payment entries were moved to the new number.' }}
          </p>
          <p v-if="renameResult.mirror_invoice" class="mt-1 text-sm text-[var(--color-text)]">Mirror bill {{ renameResult.mirror_invoice }} now points to {{ renameResult.new_name }}.</p>
        </div>

        <div v-if="draftResult && activePage === 'draft-mode'" class="rounded-2xl border border-[var(--color-success)]/40 bg-[var(--color-success)]/10 p-6">
          <h2 class="text-lg font-bold text-[var(--color-success)]">Draft created</h2>
          <p class="mt-2 text-sm text-[var(--color-text)]">
            {{ draftResult.cancelled_invoice }} was cancelled. {{ draftResult.unlinked_payments }} payment or journal voucher(s) were unlinked.
          </p>
          <p v-if="draftResult.cancelled_mirror" class="mt-1 text-sm text-[var(--color-text)]">Mirror bill {{ draftResult.cancelled_mirror }} was also cancelled.</p>
          <p class="mt-2 text-sm font-bold text-[var(--color-text)]">New draft: <span class="font-mono text-[var(--color-info)]">{{ draftResult.draft_invoice }}</span></p>
        </div>

        <div v-if="!invoice && !draftResult && !loadingFetch && isBillPage" class="rounded-2xl border border-dashed border-[var(--color-border)] p-8 text-center text-[var(--color-text-muted)]">
          Select a submitted bill from the bill palette to {{ emptyHint }}.
        </div>
        <div v-if="loadingFetch && isBillPage" class="p-8 text-center text-[var(--color-text-muted)]">Fetching bill…</div>

        <!-- FIX MIRROR LINKS -->
        <div v-if="activePage === 'mirror-links'" class="space-y-6">
          <div class="rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] p-6 shadow-sm">
            <h2 class="text-base font-black uppercase tracking-wider text-[var(--color-text)]">Fix Mirror Links</h2>
            <p class="mt-2 text-sm text-[var(--color-text-muted)]">
              Each mirrored purchase bill should point to its own copy in {{ mirrorData?.mirror_company || 'the mirror company' }}.
              The copy is found by the supplier bill number. Fixing changes only the link: amounts, ledger and stock stay as they are.
            </p>

            <div class="mt-5 flex flex-wrap items-end gap-3">
              <DateRangeShift v-model:from="mirrorFrom" v-model:to="mirrorTo" class="items-end gap-3">
                <label class="flex flex-col gap-1 text-xs font-bold uppercase tracking-widest text-[var(--color-text-muted)]">
                  From
                  <input v-model="mirrorFrom" type="date" class="h-10 rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] px-3 font-mono text-sm font-bold text-[var(--color-text)] outline-none focus:border-[var(--color-info)]" />
                </label>
                <label class="flex flex-col gap-1 text-xs font-bold uppercase tracking-widest text-[var(--color-text-muted)]">
                  To
                  <input v-model="mirrorTo" type="date" class="h-10 rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] px-3 font-mono text-sm font-bold text-[var(--color-text)] outline-none focus:border-[var(--color-info)]" />
                </label>
              </DateRangeShift>
              <button
                type="button"
                @click="scanMirrorLinks"
                :disabled="mirrorLoading || mirrorFixing"
                class="h-10 rounded-xl bg-[var(--color-info)] px-5 text-sm font-bold text-[var(--color-text-on-highlight)] transition-all hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {{ mirrorLoading ? 'Scanning…' : 'Scan' }}
              </button>
            </div>

            <div v-if="mirrorError" class="mt-4 rounded-xl border border-[var(--color-danger)]/40 bg-[var(--color-danger)]/15 p-3 text-sm font-semibold text-[var(--color-danger)]">{{ mirrorError }}</div>
            <div v-if="mirrorFixResult" class="mt-4 rounded-xl border border-[var(--color-success)]/40 bg-[var(--color-success)]/15 p-3 text-sm font-semibold text-[var(--color-success)]">
              Fixed {{ mirrorFixResult.fixed }} bill(s), {{ mirrorFixResult.changes.length }} link(s) changed.
              <span v-if="mirrorFixResult.unlinked.length">Unlinked: {{ mirrorFixResult.unlinked.join(', ') }}.</span>
            </div>

            <div v-if="mirrorData" class="mt-5 flex flex-wrap gap-2">
              <button
                v-for="key in mirrorStatusOrder"
                :key="key"
                type="button"
                @click="mirrorFilter = mirrorFilter === key ? '' : key"
                class="rounded-lg px-2.5 py-1 text-xs font-bold transition-all"
                :class="mirrorFilter === key ? 'bg-[var(--color-info)] text-[var(--color-text-on-highlight)]' : 'bg-[var(--color-surface-raised)] text-[var(--color-text-muted)] hover:text-[var(--color-text)]'"
              >
                {{ mirrorStatusLabels[key] }} · {{ mirrorCounts[key] || 0 }}
              </button>
            </div>
          </div>

          <div v-if="mirrorData" class="rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] p-6 shadow-sm">
            <div class="mb-4 flex flex-wrap items-center justify-between gap-3">
              <h3 class="text-sm font-bold uppercase tracking-wider text-[var(--color-text)]">Bills ({{ mirrorVisibleRows.length }})</h3>
              <button
                type="button"
                @click="showMirrorConfirm = true"
                :disabled="!mirrorSelected.length || mirrorFixing"
                class="rounded-xl bg-[var(--color-success)] px-5 py-2 text-sm font-bold text-[var(--color-text-on-highlight)] transition-all hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-40"
              >
                {{ mirrorFixing ? 'Fixing…' : `Fix ${mirrorSelected.length} selected` }}
              </button>
            </div>
            <p v-if="!mirrorVisibleRows.length" class="py-6 text-center text-sm text-[var(--color-text-muted)]">Nothing to show.</p>
            <div v-else class="overflow-x-auto rounded-xl border border-[var(--color-border)]">
              <table class="w-full text-left text-sm">
                <thead>
                  <tr class="border-b border-[var(--color-border)] bg-[var(--color-surface-raised)] text-[11px] font-bold uppercase tracking-wider text-[var(--color-text-muted)]">
                    <th class="px-3 py-2.5">
                      <input type="checkbox" :checked="mirrorAllChecked" :disabled="!mirrorFixableVisible.length" @change="toggleAllMirror($event.target.checked)" aria-label="Select all fixable bills" />
                    </th>
                    <th class="px-3 py-2.5">Bill</th>
                    <th class="px-3 py-2.5">Date</th>
                    <th class="px-3 py-2.5">Supplier / Bill No</th>
                    <th class="px-3 py-2.5 text-right">Total</th>
                    <th class="px-3 py-2.5">Linked to now</th>
                    <th class="px-3 py-2.5">Correct mirror</th>
                    <th class="px-3 py-2.5 text-right">Mirror total</th>
                    <th class="px-3 py-2.5">Status</th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-[var(--color-border)] font-mono">
                  <tr
                    v-for="row in mirrorVisibleRows"
                    :key="row.bill"
                    class="transition-colors"
                    :class="mirrorChecked[row.bill] ? 'bg-[var(--color-info)]/10' : 'hover:bg-[var(--color-surface-raised)]/50'"
                  >
                    <td class="px-3 py-2">
                      <input v-if="row.fixable" type="checkbox" v-model="mirrorChecked[row.bill]" :aria-label="`Fix ${row.bill}`" />
                    </td>
                    <td class="px-3 py-2 font-bold text-[var(--color-info)]">
                      {{ row.bill }}
                      <span v-if="row.docstatus === 0" class="ml-1 text-[10px] font-sans text-[var(--color-warning)]">Draft</span>
                    </td>
                    <td class="px-3 py-2 text-[var(--color-text-muted)]">{{ row.posting_date }}</td>
                    <td class="px-3 py-2 font-sans">
                      <div class="text-[var(--color-text)]">{{ row.supplier }}</div>
                      <div class="font-mono text-xs text-[var(--color-text-muted)]">{{ row.bill_no || '—' }}</div>
                    </td>
                    <td class="px-3 py-2 text-right text-[var(--color-text)]">{{ fmtCurrency(row.total) }}</td>
                    <td class="px-3 py-2" :class="row.current && row.current !== row.mirror ? 'text-[var(--color-danger)] line-through' : 'text-[var(--color-text-muted)]'">{{ row.current || '—' }}</td>
                    <td class="px-3 py-2 font-bold text-[var(--color-text)]">
                      {{ row.mirror || '—' }}
                      <div v-if="row.mirror" class="font-sans text-[10px] font-normal text-[var(--color-text-muted)]">{{ row.mirror_supplier }}</div>
                      <div v-if="row.mirror && row.mirror_back !== row.bill" class="font-sans text-[10px] font-normal text-[var(--color-warning)]">points to {{ row.mirror_back || 'nothing' }}</div>
                    </td>
                    <td class="px-3 py-2 text-right" :class="row.difference && Math.abs(row.difference) >= 0.5 ? 'font-bold text-[var(--color-warning)]' : 'text-[var(--color-text-muted)]'">
                      {{ row.mirror_total == null ? '—' : fmtCurrency(row.mirror_total) }}
                      <div v-if="row.difference && Math.abs(row.difference) >= 0.5" class="text-[10px]">diff {{ fmtCurrency(row.difference) }}</div>
                    </td>
                    <td class="px-3 py-2 font-sans">
                      <span class="whitespace-nowrap rounded-md px-2 py-0.5 text-xs font-bold" :class="mirrorStatusClass[row.status]">{{ mirrorStatusLabels[row.status] }}</span>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>

          <div v-if="mirrorData?.orphans?.length" class="rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] p-6 shadow-sm">
            <h3 class="text-sm font-bold uppercase tracking-wider text-[var(--color-text)]">Mirror bills no bill claims ({{ mirrorData.orphans.length }})</h3>
            <p class="mt-1 text-xs text-[var(--color-text-muted)]">Copies in {{ mirrorData.mirror_company }} with no matching original in this period. Check them by hand.</p>
            <div class="mt-4 overflow-x-auto rounded-xl border border-[var(--color-border)]">
              <table class="w-full text-left text-sm">
                <thead>
                  <tr class="border-b border-[var(--color-border)] bg-[var(--color-surface-raised)] text-[11px] font-bold uppercase tracking-wider text-[var(--color-text-muted)]">
                    <th class="px-3 py-2.5">Mirror</th>
                    <th class="px-3 py-2.5">Date</th>
                    <th class="px-3 py-2.5">Supplier / Bill No</th>
                    <th class="px-3 py-2.5 text-right">Total</th>
                    <th class="px-3 py-2.5">Points to</th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-[var(--color-border)] font-mono">
                  <tr v-for="row in mirrorData.orphans" :key="row.mirror">
                    <td class="px-3 py-2 font-bold text-[var(--color-info)]">{{ row.mirror }}</td>
                    <td class="px-3 py-2 text-[var(--color-text-muted)]">{{ row.posting_date }}</td>
                    <td class="px-3 py-2 font-sans">
                      <div class="text-[var(--color-text)]">{{ row.supplier }}</div>
                      <div class="font-mono text-xs text-[var(--color-text-muted)]">{{ row.bill_no || '—' }}</div>
                    </td>
                    <td class="px-3 py-2 text-right text-[var(--color-text)]">{{ fmtCurrency(row.total) }}</td>
                    <td class="px-3 py-2 text-[var(--color-text-muted)]">{{ row.current || '—' }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </div>

        <!-- CONVERT TO BATCH ITEM -->
        <div v-if="activePage === 'batch-convert'" class="space-y-6">
          <div class="rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] p-6 shadow-sm">
            <h2 class="text-base font-black uppercase tracking-wider text-[var(--color-text)]">Convert to Batch Item</h2>
            <p class="mt-2 text-sm text-[var(--color-text-muted)]">
              ERPNext will not tick "Has Batch No" on an item that already has transactions. This page moves the stock instead, for each item:
            </p>
            <ol class="mt-2 list-decimal space-y-1 pl-5 text-sm text-[var(--color-text-muted)]">
              <li>A Stock Reconciliation dated today sets every warehouse of the item to 0.</li>
              <li>The item is marked as a batch item.</li>
              <li>An opening batch is created.</li>
              <li>A Material Receipt dated today puts the same quantity back into that batch at the same rate. Negative stock is only set to 0.</li>
            </ol>
            <p class="mt-2 text-xs text-[var(--color-text-muted)]">Items convert one after another. Each item's steps succeed together or none happen; one item failing does not stop the rest.</p>

            <div class="relative mt-5">
              <input
                ref="batchSearchRef"
                v-model="batchQuery"
                @input="onBatchSearch"
                @keydown.enter.prevent="batchResults[0] && addBatchItems([batchResults[0]])"
                type="text"
                autocomplete="off"
                spellcheck="false"
                placeholder="Search item code or name to add…"
                class="h-11 w-full rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] px-4 text-sm font-bold text-[var(--color-text)] outline-none focus:border-[var(--color-info)]"
              />
              <div v-if="batchResults.length" class="absolute z-10 mt-1 max-h-72 w-full overflow-y-auto rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] shadow-xl custom-scrollbar">
                <button
                  type="button"
                  @click="addBatchItems(batchResults)"
                  class="flex w-full items-center px-4 py-2 text-left text-xs font-bold uppercase tracking-wider text-[var(--color-info)] hover:bg-[var(--color-surface-raised)]"
                >
                  Add all {{ batchResults.length }}
                </button>
                <button
                  v-for="row in batchResults"
                  :key="row.item_code"
                  type="button"
                  @click="addBatchItems([row])"
                  class="flex w-full items-center gap-3 px-4 py-2 text-left text-sm hover:bg-[var(--color-surface-raised)]"
                >
                  <span class="font-mono font-bold text-[var(--color-info)]">{{ row.item_code }}</span>
                  <span class="truncate text-[var(--color-text)]">{{ row.item_name }}</span>
                  <span v-if="batchItems.some(i => i.item_code === row.item_code)" class="ml-auto text-xs text-[var(--color-text-muted)]">added</span>
                </button>
              </div>
            </div>

            <div v-if="batchItems.length" class="mt-4 flex flex-wrap items-center gap-4">
              <label class="flex items-center gap-2 text-sm font-semibold text-[var(--color-text)]">
                <input v-model="batchAutoCreate" type="checkbox" :disabled="batchConverting" />
                Create a new batch on every purchase
              </label>
              <input v-if="batchAutoCreate" v-model="batchSeries" :disabled="batchConverting" type="text" spellcheck="false" placeholder="Batch number series (optional), e.g. BAT-.#####" class="h-10 min-w-64 flex-1 rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] px-3 font-mono text-sm text-[var(--color-text)] outline-none focus:border-[var(--color-info)]" />
            </div>

            <div v-if="batchDoneCount || batchFailCount" class="mt-4 rounded-xl border p-3 text-sm font-semibold"
              :class="batchFailCount ? 'border-[var(--color-warning)]/40 bg-[var(--color-warning)]/10 text-[var(--color-warning)]' : 'border-[var(--color-success)]/40 bg-[var(--color-success)]/15 text-[var(--color-success)]'">
              {{ batchDoneCount }} item(s) converted<span v-if="batchFailCount">, {{ batchFailCount }} failed (see below)</span>.
            </div>
          </div>

          <div v-if="batchItems.length" class="rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] p-6 shadow-sm">
            <div class="mb-4 flex flex-wrap items-center justify-between gap-3">
              <h3 class="text-sm font-bold uppercase tracking-wider text-[var(--color-text)]">Items ({{ batchItems.length }})</h3>
              <div class="flex gap-2">
                <button
                  type="button"
                  @click="clearBatchItems"
                  :disabled="batchConverting"
                  class="rounded-xl border border-[var(--color-border)] px-4 py-2 text-sm font-bold text-[var(--color-text-muted)] hover:text-[var(--color-text)] disabled:opacity-40"
                >
                  Clear
                </button>
                <button
                  type="button"
                  @click="showBatchConfirm = true"
                  :disabled="!batchSelected.length || batchConverting || !!batchSelectError"
                  :title="batchSelectError"
                  class="rounded-xl bg-[var(--color-success)] px-5 py-2 text-sm font-bold text-[var(--color-text-on-highlight)] transition-all hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-40"
                >
                  {{ batchConverting ? `Converting ${batchProgress}…` : `Convert ${batchSelected.length} selected` }}
                </button>
              </div>
            </div>
            <p v-if="batchSelectError" class="mb-3 text-sm font-semibold text-[var(--color-danger)]">{{ batchSelectError }}</p>

            <div class="overflow-x-auto rounded-xl border border-[var(--color-border)]">
              <table class="w-full text-left text-sm">
                <thead>
                  <tr class="border-b border-[var(--color-border)] bg-[var(--color-surface-raised)] text-[11px] font-bold uppercase tracking-wider text-[var(--color-text-muted)]">
                    <th class="px-3 py-2.5">
                      <input type="checkbox" :checked="batchAllChecked" :disabled="!batchConvertible.length || batchConverting" @change="toggleAllBatch($event.target.checked)" aria-label="Select all convertible items" />
                    </th>
                    <th class="px-3 py-2.5">Item</th>
                    <th class="px-3 py-2.5 text-right">Stock to move</th>
                    <th class="px-3 py-2.5 text-right">Negative (to 0)</th>
                    <th class="px-3 py-2.5">Opening batch</th>
                    <th class="px-3 py-2.5">Status</th>
                    <th class="px-3 py-2.5"></th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-[var(--color-border)] font-mono">
                  <template v-for="row in batchItems" :key="row.item_code">
                    <tr :class="row.checked ? 'bg-[var(--color-info)]/10' : ''">
                      <td class="px-3 py-2 align-top">
                        <input v-if="isBatchConvertible(row)" type="checkbox" v-model="row.checked" :disabled="batchConverting" :aria-label="`Convert ${row.item_code}`" />
                      </td>
                      <td class="px-3 py-2 align-top">
                        <button type="button" @click="row.expanded = !row.expanded" class="text-left">
                          <div class="font-bold text-[var(--color-info)]">{{ row.item_code }}</div>
                          <div class="font-sans text-xs text-[var(--color-text-muted)]">{{ row.preview?.item_name || '' }}</div>
                        </button>
                      </td>
                      <td class="px-3 py-2 text-right align-top text-[var(--color-text)]">
                        <template v-if="row.preview">
                          {{ fmtQty(row.preview.total_qty) }} {{ row.preview.stock_uom }}
                          <div class="text-xs text-[var(--color-text-muted)]">₹{{ fmtCurrency(row.preview.total_value) }}</div>
                        </template>
                      </td>
                      <td class="px-3 py-2 text-right align-top" :class="row.preview?.negative_qty ? 'font-bold text-[var(--color-warning)]' : 'text-[var(--color-text-muted)]'">
                        {{ row.preview?.negative_qty ? fmtQty(row.preview.negative_qty) : '—' }}
                      </td>
                      <td class="px-3 py-2 align-top">
                        <input
                          v-if="isBatchConvertible(row) && row.preview.total_qty > 0"
                          v-model="row.batchId"
                          :disabled="batchConverting"
                          type="text"
                          spellcheck="false"
                          class="h-8 w-44 rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] px-2 text-xs font-bold text-[var(--color-text)] outline-none focus:border-[var(--color-info)]"
                        />
                        <span v-else-if="row.result?.batch_id" class="text-xs font-bold text-[var(--color-text)]">{{ row.result.batch_id }}</span>
                        <span v-else class="text-xs text-[var(--color-text-muted)]">—</span>
                      </td>
                      <td class="px-3 py-2 align-top font-sans text-xs">
                        <span v-if="row.status === 'loading'" class="text-[var(--color-text-muted)]">Checking…</span>
                        <span v-else-if="row.status === 'converting'" class="font-bold text-[var(--color-info)]">Converting…</span>
                        <span v-else-if="row.status === 'done'" class="rounded-md bg-[var(--color-success)]/15 px-2 py-0.5 font-bold text-[var(--color-success)]">Converted</span>
                        <span v-else-if="row.status === 'error'" class="whitespace-pre-line font-semibold text-[var(--color-danger)]">{{ row.error }}</span>
                        <span v-else-if="row.preview?.blockers.length" class="font-semibold text-[var(--color-danger)]">{{ row.preview.blockers.join(' ') }}</span>
                        <template v-else>
                          <span class="rounded-md bg-[var(--color-surface-raised)] px-2 py-0.5 font-bold text-[var(--color-text-muted)]">Ready</span>
                          <div v-if="row.preview?.drafts.length" class="mt-1 text-[var(--color-warning)]">{{ row.preview.drafts.length }} draft(s) will need a batch</div>
                        </template>
                      </td>
                      <td class="px-3 py-2 text-right align-top">
                        <button type="button" @click="removeBatchItem(row)" :disabled="batchConverting" class="text-[var(--color-text-muted)] hover:text-[var(--color-danger)] disabled:opacity-40" :aria-label="`Remove ${row.item_code}`">✕</button>
                      </td>
                    </tr>
                    <tr v-if="row.expanded && row.preview">
                      <td></td>
                      <td colspan="6" class="px-3 pb-3 font-sans text-xs text-[var(--color-text-muted)]">
                        <div v-for="w in row.preview.warehouses" :key="w.warehouse" class="flex gap-4 font-mono">
                          <span class="w-48 truncate text-[var(--color-text)]">{{ w.warehouse }}</span>
                          <span class="w-40 truncate font-sans">{{ w.company }}</span>
                          <span class="w-20 text-right" :class="w.negative ? 'font-bold text-[var(--color-warning)]' : ''">{{ fmtQty(w.qty) }}{{ w.negative ? ' → 0' : '' }}</span>
                          <span class="w-24 text-right">₹{{ fmtCurrency(w.rate) }}</span>
                          <span class="w-28 text-right">₹{{ fmtCurrency(w.value) }}</span>
                        </div>
                        <div v-if="!row.preview.warehouses.length">No stock in any warehouse. Only the item flag changes.</div>
                        <div v-if="row.preview.drafts.length" class="mt-1 text-[var(--color-warning)]">Drafts: {{ row.preview.drafts.map(d => d.name).join(', ') }}</div>
                        <div v-if="row.result" class="mt-1 text-[var(--color-success)]">
                          {{ [...row.result.reconciliations, ...row.result.receipts].join(', ') }}
                        </div>
                      </td>
                    </tr>
                  </template>
                </tbody>
              </table>
            </div>
          </div>
        </div>

        <!-- INVOICE DETAILS (Rendered once invoice is loaded) -->
        <div v-if="invoice && isBillPage" class="space-y-6">

          <!-- INVOICE SUMMARY HEADER -->
          <div class="rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] p-6 shadow-sm">
            <div class="flex flex-wrap items-center justify-between gap-4 pb-5 border-b border-[var(--color-border)]">
              <div class="flex items-center gap-3">
                <div class="p-3 rounded-xl bg-[var(--color-surface-raised)] border border-[var(--color-border)] text-[var(--color-info)]">
                  <svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                    <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
                    <polyline points="14 2 14 8 20 8"/>
                  </svg>
                </div>
                <div>
                  <div class="flex items-center gap-2">
                    <span class="text-2xl font-black font-mono tracking-tight text-[var(--color-text)]">
                      {{ invoice.name }}
                    </span>
                    <span v-if="invoice.docstatus === 0" class="px-2.5 py-0.5 text-xs font-bold uppercase tracking-wider rounded-md bg-[var(--color-warning)]/20 text-[var(--color-warning)] border border-[var(--color-warning)]/30">
                      Draft
                    </span>
                    <span v-else class="px-2.5 py-0.5 text-xs font-bold uppercase tracking-wider rounded-md bg-[var(--color-success)]/20 text-[var(--color-success)] border border-[var(--color-success)]/30">
                      Submitted
                    </span>
                    <span class="px-2 py-0.5 text-xs font-semibold rounded-md bg-[var(--color-surface-raised)] text-[var(--color-text-muted)] border border-[var(--color-border)]">
                      {{ invoice.doctype }}
                    </span>
                  </div>
                  <p class="text-sm font-semibold text-[var(--color-text-muted)] mt-0.5">
                    {{ invoice.party_name || invoice.party }}
                  </p>
                </div>
              </div>

              <!-- Grand total -->
              <div class="text-right">
                <div class="text-xs uppercase tracking-widest text-[var(--color-text-muted)] font-bold">Grand Total</div>
                <div class="text-3xl font-black font-mono text-[var(--color-success)]">
                  ₹{{ fmtCurrency(invoice.grand_total) }}
                </div>
              </div>
            </div>

            <!-- Meta metrics row -->
            <div class="grid grid-cols-2 sm:grid-cols-4 gap-4 pt-5">
              <div class="p-3 rounded-xl bg-[var(--color-surface-raised)]/60 border border-[var(--color-border)]">
                <div class="text-[11px] font-bold uppercase tracking-wider text-[var(--color-text-muted)]">Items Count</div>
                <div class="text-lg font-bold font-mono text-[var(--color-text)] mt-0.5">{{ invoice.item_count }} Items</div>
              </div>
              <div class="p-3 rounded-xl bg-[var(--color-surface-raised)]/60 border border-[var(--color-border)]">
                <div class="text-[11px] font-bold uppercase tracking-wider text-[var(--color-text-muted)]">Outstanding</div>
                <div class="text-lg font-bold font-mono text-[var(--color-text)] mt-0.5">₹{{ fmtCurrency(invoice.outstanding_amount) }}</div>
              </div>
              <div class="p-3 rounded-xl bg-[var(--color-surface-raised)]/60 border border-[var(--color-border)]">
                <div class="text-[11px] font-bold uppercase tracking-wider text-[var(--color-text-muted)]">Posting Time</div>
                <div class="text-lg font-bold font-mono text-[var(--color-text)] mt-0.5">{{ formatTime(invoice.posting_time) }}</div>
              </div>
              <div class="p-3 rounded-xl bg-[var(--color-surface-raised)]/60 border border-[var(--color-border)]">
                <div class="text-[11px] font-bold uppercase tracking-wider text-[var(--color-text-muted)]">Company</div>
                <div class="text-sm font-bold text-[var(--color-text)] truncate mt-0.5" :title="invoice.company">{{ invoice.company }}</div>
              </div>
            </div>
          </div>

          <!-- DATE MODIFICATION CARD -->
          <div v-if="activePage === 'bill-date'" class="rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] p-6 shadow-sm">
            <h2 class="text-base font-black uppercase tracking-wider text-[var(--color-text)] mb-6 flex items-center gap-2">
              <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="text-[var(--color-info)]">
                <rect x="3" y="4" width="18" height="18" rx="2" ry="2"/>
                <line x1="16" y1="2" x2="16" y2="6"/>
                <line x1="8" y1="2" x2="8" y2="6"/>
                <line x1="3" y1="10" x2="21" y2="10"/>
              </svg>
              <span>Bill Date Configuration</span>
            </h2>

            <div class="grid grid-cols-1 md:grid-cols-2 gap-6">

              <!-- CURRENT BILL DATE DISPLAY -->
              <div class="rounded-xl border border-[var(--color-border)] bg-[var(--color-bg)]/60 p-5 flex flex-col justify-between">
                <div>
                  <span class="text-xs font-bold uppercase tracking-widest text-[var(--color-text-muted)] block mb-1">
                    Current Bill Date
                  </span>
                  <div class="text-2xl font-black font-mono text-[var(--color-text)] mt-1">
                    {{ formatDateLong(invoice.posting_date) }}
                  </div>
                  <div class="text-sm font-mono text-[var(--color-text-muted)] mt-1">
                    ISO: {{ invoice.posting_date }}
                  </div>
                </div>
                <div class="mt-4 pt-3 border-t border-[var(--color-border)] text-xs text-[var(--color-text-muted)] flex items-center gap-1.5">
                  <span class="inline-block w-2 h-2 rounded-full bg-[var(--color-success)]"></span>
                  Active in Database
                </div>
              </div>

              <!-- NEW BILL DATE CONTROLLER -->
              <div class="rounded-xl border-2 p-5 flex flex-col justify-between transition-colors"
                :class="isDateChanged ? 'border-[var(--color-info)] bg-[var(--color-info)]/5' : 'border-[var(--color-border)] bg-[var(--color-bg)]/30'"
              >
                <div>
                  <div class="flex items-center justify-between mb-2">
                    <span class="text-xs font-bold uppercase tracking-widest text-[var(--color-info)]">
                      New Bill Date
                    </span>
                    <span
                      v-if="isDateChanged"
                      class="text-xs font-bold px-2 py-0.5 rounded-full bg-[var(--color-info)] text-[var(--color-text-on-highlight)] font-mono"
                    >
                      {{ dateDiffLabel }}
                    </span>
                    <span v-else class="text-xs text-[var(--color-text-muted)] italic">
                      No change selected
                    </span>
                  </div>

                  <!-- Date adjustment bar with arrows and calendar picker -->
                  <div class="flex items-center gap-2 mt-2">
                    <!-- Left Arrow (Previous Day) -->
                    <button
                      type="button"
                      @click="adjustDate(-1)"
                      class="h-12 w-12 shrink-0 rounded-xl bg-[var(--color-surface-raised)] border border-[var(--color-border)] text-[var(--color-text)] hover:border-[var(--color-info)] hover:bg-[var(--color-surface)] active:scale-95 transition-all flex items-center justify-center cursor-pointer shadow-sm"
                      title="Move 1 Day Back (Left Arrow)"
                    >
                      <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
                        <path d="m15 18-6-6 6-6"/>
                      </svg>
                    </button>

                    <!-- Date input with native calendar picker -->
                    <div class="relative flex-1">
                      <input
                        ref="newDateInputRef"
                        v-model="newBillDate"
                        type="date"
                        class="w-full h-12 rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] px-4 text-lg font-mono font-bold text-[var(--color-text)] outline-none focus:border-[var(--color-info)] focus:ring-2 focus:ring-[var(--color-info)]/20 transition-all cursor-pointer shadow-inner disabled:cursor-not-allowed disabled:opacity-60"
                      />
                    </div>

                    <!-- Right Arrow (Next Day) -->
                    <button
                      type="button"
                      @click="adjustDate(1)"
                      class="h-12 w-12 shrink-0 rounded-xl bg-[var(--color-surface-raised)] border border-[var(--color-border)] text-[var(--color-text)] hover:border-[var(--color-info)] hover:bg-[var(--color-surface)] active:scale-95 transition-all flex items-center justify-center cursor-pointer shadow-sm"
                      title="Move 1 Day Forward (Right Arrow)"
                    >
                      <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
                        <path d="m9 18 6-6-6-6"/>
                      </svg>
                    </button>
                  </div>

                  <!-- Quick date preset buttons -->
                  <div class="flex items-center gap-2 mt-3">
                    <button
                      type="button"
                      @click="setPreset('today')"
                      class="px-2.5 py-1 text-xs font-semibold rounded-lg bg-[var(--color-surface-raised)] hover:bg-[var(--color-surface)] border border-[var(--color-border)] text-[var(--color-text-muted)] hover:text-[var(--color-text)] transition-all cursor-pointer"
                    >
                      Today
                    </button>
                    <button
                      type="button"
                      @click="setPreset('yesterday')"
                      class="px-2.5 py-1 text-xs font-semibold rounded-lg bg-[var(--color-surface-raised)] hover:bg-[var(--color-surface)] border border-[var(--color-border)] text-[var(--color-text-muted)] hover:text-[var(--color-text)] transition-all cursor-pointer"
                    >
                      Yesterday
                    </button>
                    <button
                      v-if="isDateChanged"
                      type="button"
                      @click="resetToOriginal"
                      class="px-2.5 py-1 text-xs font-semibold rounded-lg bg-[var(--color-surface-raised)] hover:bg-[var(--color-surface)] border border-[var(--color-border)] text-[var(--color-warning)] transition-all cursor-pointer ml-auto"
                    >
                      Reset
                    </button>
                  </div>
                </div>

                <div class="mt-4 pt-3 border-t border-[var(--color-border)]">
                  <div class="text-xs font-semibold text-[var(--color-text-muted)] flex items-center justify-between">
                    <span>Target: {{ formatDateLong(newBillDate) }}</span>
                    <span class="font-mono">{{ newBillDate }}</span>
                  </div>
                </div>
              </div>
            </div>

            <!-- ACTION BUTTON: CHANGE DATE -->
            <div class="mt-8 flex flex-col sm:flex-row items-center justify-between gap-4 pt-6 border-t border-[var(--color-border)]">
              <div class="text-xs text-[var(--color-text-muted)] flex items-center gap-2">
                <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                  <circle cx="12" cy="12" r="10"/>
                  <line x1="12" y1="16" x2="12" y2="12"/>
                  <line x1="12" y1="8" x2="12.01" y2="8"/>
                </svg>
                <span>{{ invoice.doctype.includes('Invoice') ? 'Updates the invoice date and its ledger entries.' : 'Updates the document transaction date.' }}</span>
              </div>

              <button
                @click="handleChangeDate"
                :disabled="!isDateChanged || loadingUpdate"
                class="w-full sm:w-auto flex items-center justify-center gap-2.5 rounded-xl bg-[var(--color-success)] hover:brightness-110 active:scale-95 px-8 py-3.5 text-base font-black uppercase tracking-wider text-[var(--color-text-on-highlight)] transition-all shadow-lg shadow-[var(--color-success)]/20 disabled:opacity-40 disabled:cursor-not-allowed disabled:shadow-none cursor-pointer"
              >
                <svg v-if="loadingUpdate" class="animate-spin h-5 w-5" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                  <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
                  <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                </svg>
                <svg v-else xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
                  <polyline points="20 6 9 17 4 12"/>
                </svg>
                <span>{{ loadingUpdate ? 'Updating Database...' : 'Change Date' }}</span>
              </button>
            </div>
          </div>

          <!-- DRAFT MODE ACTION -->
          <div v-if="activePage === 'draft-mode'" class="rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] p-6 shadow-sm">
            <h2 class="text-base font-black uppercase tracking-wider text-[var(--color-text)]">Submit to Draft Mode</h2>
            <p class="mt-3 text-sm text-[var(--color-text-muted)]">Cancel this submitted document, unlink applicable payments, and create a new amended draft.</p>
            <button
              type="button"
              @click="showDraftConfirm = true"
              :disabled="loadingDraft"
              class="mt-6 rounded-xl bg-[var(--color-warning)] px-6 py-3 text-sm font-bold text-[var(--color-text-on-highlight)] transition-all hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {{ loadingDraft ? 'Creating Draft...' : 'Draft Mode' }}
            </button>
          </div>

          <!-- BILL NUMBER ACTION -->
          <div v-if="activePage === 'bill-number'" class="rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] p-6 shadow-sm">
            <h2 class="text-base font-black uppercase tracking-wider text-[var(--color-text)]">Change Bill Number</h2>
            <p class="mt-3 text-sm text-[var(--color-text-muted)]">{{ invoice.docstatus === 0 ? 'Renames the draft bill.' : 'Renames the submitted bill and moves its ledger, stock and payment entries to the new number.' }}</p>

            <div class="mt-6 grid grid-cols-1 gap-6 md:grid-cols-2">
              <div class="rounded-xl border border-[var(--color-border)] bg-[var(--color-bg)]/60 p-5">
                <span class="mb-1 block text-xs font-bold uppercase tracking-widest text-[var(--color-text-muted)]">Current Number</span>
                <div class="mt-1 text-2xl font-black font-mono text-[var(--color-text)]">{{ invoice.name }}</div>
                <div v-if="invoice.mirror_invoice" class="mt-2 text-xs font-mono text-[var(--color-text-muted)]">Mirror: {{ invoice.mirror_invoice }}</div>
              </div>

              <div class="rounded-xl border-2 p-5 transition-colors" :class="isNumberChanged ? 'border-[var(--color-info)] bg-[var(--color-info)]/5' : 'border-[var(--color-border)] bg-[var(--color-bg)]/30'">
                <label for="new-bill-number" class="mb-2 block text-xs font-bold uppercase tracking-widest text-[var(--color-info)]">New Number</label>
                <input
                  id="new-bill-number"
                  ref="newNumberInputRef"
                  v-model="newBillNumber"
                  type="text"
                  autocomplete="off"
                  spellcheck="false"
                  class="h-12 w-full rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] px-4 text-lg font-mono font-bold text-[var(--color-text)] outline-none transition-all focus:border-[var(--color-info)] focus:ring-2 focus:ring-[var(--color-info)]/20"
                />
                <p class="mt-3 mb-1 text-xs font-bold uppercase tracking-widest text-[var(--color-text-muted)]">Next free in series</p>
                <p v-if="loadingSeries" class="text-xs text-[var(--color-text-muted)]">Loading series…</p>
                <div v-else class="flex flex-wrap gap-2">
                  <button
                    v-for="row in seriesOptions"
                    :key="row.series"
                    type="button"
                    @click="newBillNumber = row.next_name"
                    :title="row.series"
                    class="rounded-lg border px-2.5 py-1 text-xs font-mono font-semibold transition-all"
                    :class="newBillNumber === row.next_name
                      ? 'border-[var(--color-info)] bg-[var(--color-info)] text-[var(--color-text-on-highlight)]'
                      : 'border-[var(--color-border)] bg-[var(--color-surface-raised)] text-[var(--color-text-muted)] hover:text-[var(--color-text)]'"
                  >
                    {{ row.next_name }}
                  </button>
                </div>
              </div>
            </div>

            <div class="mt-8 flex justify-end border-t border-[var(--color-border)] pt-6">
              <button
                type="button"
                @click="showRenameConfirm = true"
                :disabled="!isNumberChanged || loadingRename"
                class="w-full rounded-xl bg-[var(--color-success)] px-8 py-3.5 text-base font-black uppercase tracking-wider text-[var(--color-text-on-highlight)] transition-all hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-40 sm:w-auto"
              >
                {{ loadingRename ? 'Renaming...' : 'Change Number' }}
              </button>
            </div>
          </div>

          <!-- ITEMS PREVIEW (Confirmation Table) -->
          <div v-if="activePage === 'bill-date' && invoice.items?.length" class="rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] p-6 shadow-sm">
            <div class="flex items-center justify-between mb-4">
              <h3 class="text-sm font-bold uppercase tracking-wider text-[var(--color-text)]">
                Items Summary ({{ invoice.item_count }} total)
              </h3>
              <span class="text-xs text-[var(--color-text-muted)]">Showing first {{ invoice.items.length }} items</span>
            </div>

            <div class="overflow-x-auto rounded-xl border border-[var(--color-border)]">
              <table class="w-full text-left text-sm">
                <thead>
                  <tr class="border-b border-[var(--color-border)] bg-[var(--color-surface-raised)] text-[11px] font-bold uppercase tracking-wider text-[var(--color-text-muted)]">
                    <th class="py-2.5 px-3">Item Code</th>
                    <th class="py-2.5 px-3">Item Name</th>
                    <th class="py-2.5 px-3 text-right">Qty</th>
                    <th class="py-2.5 px-3 text-right">Rate</th>
                    <th class="py-2.5 px-3 text-right">Amount</th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-[var(--color-border)] font-mono">
                  <tr v-for="item in invoice.items" :key="item.item_code" class="hover:bg-[var(--color-surface-raised)]/50 transition-colors">
                    <td class="py-2 px-3 text-[var(--color-info)] font-bold">{{ item.item_code }}</td>
                    <td class="py-2 px-3 font-sans text-[var(--color-text)]">{{ item.item_name }}</td>
                    <td class="py-2 px-3 text-right text-[var(--color-text)]">{{ fmtQty(item.qty) }} {{ item.uom }}</td>
                    <td class="py-2 px-3 text-right text-[var(--color-text-muted)]">₹{{ fmtCurrency(item.rate) }}</td>
                    <td class="py-2 px-3 text-right font-bold text-[var(--color-text)]">₹{{ fmtCurrency(item.amount) }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>

        </div>

      </div>
      </main>
      <SubmittedBillPalette
        v-if="isBillPage"
        ref="billPaletteRef"
        :busy="loadingFetch || loadingUpdate || loadingDraft || loadingRename"
        :selected-name="invoice?.name || ''"
        :selected-doctype="invoice?.doctype || ''"
        :allow-drafts="activePage === 'bill-number'"
        @select="handlePaletteSelect"
      />
    </div>

    <div v-if="showRenameConfirm" class="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4" role="dialog" aria-modal="true" aria-labelledby="rename-confirm-title">
      <div class="w-full max-w-md rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] p-6 shadow-2xl">
        <h2 id="rename-confirm-title" class="text-lg font-black text-[var(--color-text)]">Change Bill Number?</h2>
        <p class="mt-4 text-sm text-[var(--color-text)]">
          <span class="font-mono font-bold">{{ invoice?.name }}</span> will be renamed to
          <span class="font-mono font-bold text-[var(--color-info)]">{{ newBillNumber.trim() }}</span>.
        </p>
        <p class="mt-2 text-xs text-[var(--color-text-muted)]">The old number becomes free. Printed copies will still show the old number.</p>
        <div class="mt-6 flex justify-end gap-3">
          <button type="button" @click="showRenameConfirm = false" class="rounded-xl border border-[var(--color-border)] px-4 py-2 text-sm font-bold text-[var(--color-text)] hover:bg-[var(--color-surface-raised)]">Cancel</button>
          <button type="button" @click="handleRename" class="rounded-xl bg-[var(--color-success)] px-4 py-2 text-sm font-bold text-[var(--color-text-on-highlight)] hover:brightness-110">Rename</button>
        </div>
      </div>
    </div>

    <div v-if="showMirrorConfirm" class="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4" role="dialog" aria-modal="true" aria-labelledby="mirror-confirm-title">
      <div class="w-full max-w-md rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] p-6 shadow-2xl">
        <h2 id="mirror-confirm-title" class="text-lg font-black text-[var(--color-text)]">Fix {{ mirrorSelected.length }} Mirror Link(s)?</h2>
        <p class="mt-4 text-sm text-[var(--color-text)]">Each selected bill and its correct mirror will point to each other. Any other bill still pointing to them is unlinked.</p>
        <p class="mt-2 text-xs text-[var(--color-text-muted)]">Only the link changes. Every change is noted in the bill's comments.</p>
        <div class="mt-6 flex justify-end gap-3">
          <button type="button" @click="showMirrorConfirm = false" class="rounded-xl border border-[var(--color-border)] px-4 py-2 text-sm font-bold text-[var(--color-text)] hover:bg-[var(--color-surface-raised)]">Cancel</button>
          <button type="button" @click="handleFixMirrorLinks" class="rounded-xl bg-[var(--color-success)] px-4 py-2 text-sm font-bold text-[var(--color-text-on-highlight)] hover:brightness-110">Fix Links</button>
        </div>
      </div>
    </div>

    <div v-if="showBatchConfirm" class="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4" role="dialog" aria-modal="true" aria-labelledby="batch-confirm-title">
      <div class="w-full max-w-md rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] p-6 shadow-2xl">
        <h2 id="batch-confirm-title" class="text-lg font-black text-[var(--color-text)]">Convert {{ batchSelected.length }} item(s) to batch items?</h2>
        <p class="mt-4 text-sm text-[var(--color-text)]">
          {{ fmtQty(batchSelectedQty) }} unit(s) across these items will move into their opening batches.
        </p>
        <p v-if="batchSelectedNegative" class="mt-2 text-sm text-[var(--color-warning)]">
          {{ batchSelected.filter(r => r.preview.negative_qty).length }} item(s) have negative stock, which will be set to 0. This posts a stock adjustment.
        </p>
        <p class="mt-2 text-xs text-[var(--color-warning)]">This cannot be undone from here. Bills dated before today, and returns against them, may fail if edited or cancelled later.</p>
        <div class="mt-6 flex justify-end gap-3">
          <button type="button" @click="showBatchConfirm = false" class="rounded-xl border border-[var(--color-border)] px-4 py-2 text-sm font-bold text-[var(--color-text)] hover:bg-[var(--color-surface-raised)]">Cancel</button>
          <button type="button" @click="handleConvertToBatch" class="rounded-xl bg-[var(--color-success)] px-4 py-2 text-sm font-bold text-[var(--color-text-on-highlight)] hover:brightness-110">Convert</button>
        </div>
      </div>
    </div>

    <div v-if="showDraftConfirm" class="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4" role="dialog" aria-modal="true" aria-labelledby="draft-confirm-title">
      <div class="w-full max-w-md rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] p-6 shadow-2xl">
        <h2 id="draft-confirm-title" class="text-lg font-black text-[var(--color-text)]">Move to Draft Mode?</h2>
        <p class="mt-4 text-sm text-[var(--color-text)]">This action will cancel the bill and unlink the payments. Do you want to proceed?</p>
        <p class="mt-2 text-xs text-[var(--color-text-muted)]">The cancelled bill will be saved with a suffix (-1, -2, etc.). The amended draft will keep the same invoice number.</p>
        <p class="mt-2 text-xs text-[var(--color-warning)]">Any submitted mirror bill and its payment links will also be cancelled and unlinked.</p>
        <p v-if="invoice?.mirror_invoice" class="mt-1 text-xs font-mono text-[var(--color-warning)]">Mirror: {{ invoice.mirror_invoice }}</p>
        <div class="mt-6 flex justify-end gap-3">
          <button type="button" @click="showDraftConfirm = false" class="rounded-xl border border-[var(--color-border)] px-4 py-2 text-sm font-bold text-[var(--color-text)] hover:bg-[var(--color-surface-raised)]">Keep Bill</button>
          <button type="button" @click="handleMoveToDraft" class="rounded-xl bg-[var(--color-danger)] px-4 py-2 text-sm font-bold text-[var(--color-text-on-highlight)] hover:brightness-110">Proceed</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import DateRangeShift from '../components/DateRangeShift.vue'
import { serverCalendarDate } from '../services/serverTime'
import { ref, computed, watch, onMounted, onUnmounted, nextTick } from 'vue'
import { useRouter } from 'vue-router'
import SubmittedBillPalette from '../components/SubmittedBillPalette.vue'
import { fetchSubmittedInvoice, modifySubmittedBillDate, moveSubmittedToDraft, fetchBillNumberSeries, renameSubmittedBill, fetchPurchaseMirrorLinks, fixPurchaseMirrorLinks, searchItems, fetchBatchConversionPreview, convertItemToBatch } from '../api'
import { fmtQty } from '../utils/qty.js'

const router = useRouter()
const pages = [
  { id: 'bill-date', label: 'Modify Bill Date' },
  { id: 'draft-mode', label: 'Submit to Draft Mode' },
  { id: 'bill-number', label: 'Change Bill Number' },
  { id: 'mirror-links', label: 'Fix Mirror Links' },
  { id: 'batch-convert', label: 'Convert to Batch Item' },
]
// Pages that work on a bill picked from the bill palette
const BILL_PAGES = ['bill-date', 'draft-mode', 'bill-number']
const activePage = ref(pages[0].id)

// State
const invoiceNo = ref('')
const billPaletteRef = ref(null)
const newDateInputRef = ref(null)

const loadingFetch = ref(false)
const loadingUpdate = ref(false)
const loadingDraft = ref(false)
const showDraftConfirm = ref(false)
const draftResult = ref(null)
const fetchError = ref('')
const updateSuccessMessage = ref('')

const invoice = ref(null)
const newBillDate = ref('')

const newNumberInputRef = ref(null)
const newBillNumber = ref('')
const seriesOptions = ref([])
const loadingSeries = ref(false)
const loadingRename = ref(false)
const showRenameConfirm = ref(false)
const renameResult = ref(null)

// Fix Mirror Links
const mirrorFrom = ref('')
const mirrorTo = ref('')
const mirrorData = ref(null)
const mirrorLoading = ref(false)
const mirrorFixing = ref(false)
const mirrorError = ref('')
const mirrorFixResult = ref(null)
const mirrorFilter = ref('')
const mirrorChecked = ref({})
const showMirrorConfirm = ref(false)
const mirrorStatusOrder = ['wrong_link', 'back_link', 'unlinked', 'amount_diff', 'no_mirror', 'ok']
const mirrorStatusLabels = {
  wrong_link: 'Wrong mirror',
  back_link: 'Mirror points elsewhere',
  unlinked: 'Not linked',
  amount_diff: 'Amount differs',
  no_mirror: 'No mirror',
  ok: 'OK',
}
const mirrorStatusClass = {
  wrong_link: 'bg-[var(--color-danger)]/15 text-[var(--color-danger)]',
  back_link: 'bg-[var(--color-danger)]/15 text-[var(--color-danger)]',
  unlinked: 'bg-[var(--color-warning)]/15 text-[var(--color-warning)]',
  amount_diff: 'bg-[var(--color-warning)]/15 text-[var(--color-warning)]',
  no_mirror: 'bg-[var(--color-surface-raised)] text-[var(--color-text-muted)]',
  ok: 'bg-[var(--color-success)]/15 text-[var(--color-success)]',
}

// Convert to Batch Item
const batchSearchRef = ref(null)
const batchQuery = ref('')
const batchResults = ref([])
// Rows: { item_code, preview, status: loading|ready|converting|done|error, error, result, batchId, checked, expanded }
const batchItems = ref([])
const batchConverting = ref(false)
const batchProgress = ref('')
const batchAutoCreate = ref(true)
const batchSeries = ref('')
const showBatchConfirm = ref(false)
let batchSearchTimer = null
let batchSearchSeq = 0

// Helpers
function pad(n) {
  return String(n).padStart(2, '0')
}

function toLocalISO(date) {
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
}

function fmtCurrency(val) {
  return Number(val || 0).toLocaleString('en-IN', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })
}

function formatDateLong(dateStr) {
  if (!dateStr) return '—'
  const [y, m, d] = dateStr.split('-').map(Number)
  const dt = new Date(y, m - 1, d)
  if (isNaN(dt)) return dateStr
  return dt.toLocaleDateString('en-IN', {
    weekday: 'short',
    day: '2-digit',
    month: 'short',
    year: 'numeric',
  })
}

function formatTime(timeStr) {
  if (!timeStr) return '—'
  const parts = String(timeStr).split(':')
  if (parts.length >= 2) {
    let hours = parseInt(parts[0], 10)
    const minutes = parts[1]
    const ampm = hours >= 12 ? 'PM' : 'AM'
    hours = hours % 12 || 12
    return `${hours}:${minutes} ${ampm}`
  }
  return timeStr
}

// Computed
const isBatchConvertible = row => row.status === 'ready' && !!row.preview && !row.preview.blockers.length
const batchConvertible = computed(() => batchItems.value.filter(isBatchConvertible))
const batchSelected = computed(() => batchConvertible.value.filter(r => r.checked))
const batchAllChecked = computed(() => batchConvertible.value.length > 0 && batchConvertible.value.every(r => r.checked))
const batchSelectedQty = computed(() => batchSelected.value.reduce((sum, r) => sum + (r.preview.total_qty || 0), 0))
const batchSelectedNegative = computed(() => batchSelected.value.some(r => r.preview.negative_qty))
const batchDoneCount = computed(() => batchItems.value.filter(r => r.status === 'done').length)
const batchFailCount = computed(() => batchItems.value.filter(r => r.status === 'error').length)
// Batch numbers are global, so two selected items cannot share one.
const batchSelectError = computed(() => {
  const seen = new Set()
  for (const r of batchSelected.value) {
    if (!(r.preview.total_qty > 0)) continue
    const id = r.batchId.trim()
    if (!id) return `Enter an opening batch number for ${r.item_code}.`
    if (seen.has(id)) return `Batch number ${id} is used for more than one item.`
    seen.add(id)
  }
  return ''
})
const isBillPage = computed(() => BILL_PAGES.includes(activePage.value))

const mirrorCounts = computed(() => {
  const counts = {}
  for (const row of mirrorData.value?.rows || []) counts[row.status] = (counts[row.status] || 0) + 1
  return counts
})

// Problems only by default; a status chip narrows to that status (OK rows included).
const mirrorVisibleRows = computed(() => {
  const rows = mirrorData.value?.rows || []
  return mirrorFilter.value ? rows.filter(r => r.status === mirrorFilter.value) : rows.filter(r => r.status !== 'ok')
})

const mirrorFixableVisible = computed(() => mirrorVisibleRows.value.filter(r => r.fixable))
const mirrorAllChecked = computed(() => mirrorFixableVisible.value.length > 0 && mirrorFixableVisible.value.every(r => mirrorChecked.value[r.bill]))
const mirrorSelected = computed(() => (mirrorData.value?.rows || []).filter(r => r.fixable && mirrorChecked.value[r.bill]))

const emptyHint = computed(() => ({
  'bill-date': 'change its date',
  'draft-mode': 'move it to draft mode',
  'bill-number': 'change its number',
}[activePage.value]))

const isNumberChanged = computed(() => {
  const next = newBillNumber.value.trim()
  return !!invoice.value && !!next && next !== invoice.value.name
})

const isDateChanged = computed(() => {
  if (!invoice.value || !newBillDate.value) return false
  return invoice.value.posting_date !== newBillDate.value
})

const dateDiffLabel = computed(() => {
  if (!invoice.value?.posting_date || !newBillDate.value) return ''
  const [y1, m1, d1] = invoice.value.posting_date.split('-').map(Number)
  const [y2, m2, d2] = newBillDate.value.split('-').map(Number)
  const t1 = new Date(y1, m1 - 1, d1).getTime()
  const t2 = new Date(y2, m2 - 1, d2).getTime()
  const diffDays = Math.round((t2 - t1) / (1000 * 60 * 60 * 24))
  if (diffDays === 0) return 'Same Day'
  if (diffDays > 0) return `+${diffDays} day${diffDays > 1 ? 's' : ''}`
  return `${diffDays} day${diffDays < -1 ? 's' : ''}`
})

// Actions
async function handlePaletteSelect(bill) {
  if (loadingFetch.value || loadingUpdate.value || loadingDraft.value) return
  invoiceNo.value = bill.name
  await handleFetch(bill.doctype)
}

async function handleFetch(doctype) {
  const query = invoiceNo.value.trim()
  if (!query) return

  fetchError.value = ''
  updateSuccessMessage.value = ''
  draftResult.value = null
  renameResult.value = null
  loadingFetch.value = true

  try {
    const res = await fetchSubmittedInvoice(query, doctype, activePage.value === 'bill-number')
    invoice.value = res
    newBillDate.value = res.posting_date || ''
    newBillNumber.value = res.name || ''
    seriesOptions.value = []
    if (activePage.value === 'bill-number') loadSeriesOptions()
    await nextTick()
    if (activePage.value === 'bill-date') newDateInputRef.value?.focus()
    if (activePage.value === 'bill-number') newNumberInputRef.value?.focus()
  } catch (err) {
    invoice.value = null
    fetchError.value = err.message || 'Failed to fetch submitted invoice.'
  } finally {
    loadingFetch.value = false
  }
}

function adjustDate(days) {
  if (!newBillDate.value) return
  const [y, m, d] = newBillDate.value.split('-').map(Number)
  const dt = new Date(y, m - 1, d)
  dt.setDate(dt.getDate() + days)
  newBillDate.value = toLocalISO(dt)
}

function setPreset(preset) {
  const now = serverCalendarDate()
  if (preset === 'today') {
    newBillDate.value = toLocalISO(now)
  } else if (preset === 'yesterday') {
    now.setDate(now.getDate() - 1)
    newBillDate.value = toLocalISO(now)
  }
}

function resetToOriginal() {
  if (invoice.value?.posting_date) {
    newBillDate.value = invoice.value.posting_date
  }
}

function clearAll() {
  invoiceNo.value = ''
  invoice.value = null
  fetchError.value = ''
  updateSuccessMessage.value = ''
  draftResult.value = null
  showDraftConfirm.value = false
  newBillDate.value = ''
  newBillNumber.value = ''
  renameResult.value = null
  showRenameConfirm.value = false
  nextTick(() => {
    billPaletteRef.value?.focusSearch()
  })
}

async function handleChangeDate() {
  if (!invoice.value || !isDateChanged.value || loadingUpdate.value) return

  loadingUpdate.value = true
  fetchError.value = ''
  updateSuccessMessage.value = ''

  try {
    const res = await modifySubmittedBillDate(
      invoice.value.name,
      newBillDate.value,
      invoice.value.doctype || 'Sales Invoice'
    )

    updateSuccessMessage.value = res.message || `Bill date successfully modified to ${newBillDate.value}.`
    // Update local state to reflect new date
    invoice.value.posting_date = newBillDate.value
    billPaletteRef.value?.refresh()
  } catch (err) {
    fetchError.value = err.message || 'Failed to update bill date.'
  } finally {
    loadingUpdate.value = false
  }
}

async function handleMoveToDraft() {
  if (!showDraftConfirm.value || !invoice.value || loadingDraft.value) return
  showDraftConfirm.value = false
  loadingDraft.value = true
  fetchError.value = ''
  draftResult.value = null

  try {
    draftResult.value = await moveSubmittedToDraft(invoice.value.name, invoice.value.doctype)
    invoice.value = null
    invoiceNo.value = ''
    newBillDate.value = ''
    billPaletteRef.value?.refresh()
  } catch (err) {
    fetchError.value = err.message || 'Failed to create an amended draft.'
  } finally {
    loadingDraft.value = false
  }
}

async function loadSeriesOptions() {
  if (!invoice.value) return
  loadingSeries.value = true
  try {
    seriesOptions.value = (await fetchBillNumberSeries(invoice.value.doctype)) || []
  } catch {
    seriesOptions.value = []
  } finally {
    loadingSeries.value = false
  }
}

async function handleRename() {
  if (!showRenameConfirm.value || !invoice.value || !isNumberChanged.value || loadingRename.value) return
  showRenameConfirm.value = false
  loadingRename.value = true
  fetchError.value = ''
  renameResult.value = null

  try {
    renameResult.value = { ...(await renameSubmittedBill(invoice.value.name, newBillNumber.value.trim(), invoice.value.doctype)), docstatus: invoice.value.docstatus }
    invoice.value.name = renameResult.value.new_name
    billPaletteRef.value?.refresh()
    loadSeriesOptions()
  } catch (err) {
    fetchError.value = err.message || 'Failed to change the bill number.'
  } finally {
    loadingRename.value = false
  }
}

function toggleAllMirror(on) {
  for (const row of mirrorFixableVisible.value) mirrorChecked.value[row.bill] = on
}

async function scanMirrorLinks() {
  if (mirrorLoading.value) return
  mirrorLoading.value = true
  mirrorError.value = ''
  try {
    const res = await fetchPurchaseMirrorLinks(mirrorFrom.value, mirrorTo.value)
    mirrorData.value = res
    mirrorFrom.value = res.from_date
    mirrorTo.value = res.to_date
    // Only exact-amount matches start ticked; rows with an amount gap need a look first.
    mirrorChecked.value = Object.fromEntries(
      res.rows.filter(r => r.fixable && Math.abs(r.difference ?? 0) < 0.5).map(r => [r.bill, true])
    )
  } catch (err) {
    mirrorError.value = err.message || 'Failed to scan mirror links.'
  } finally {
    mirrorLoading.value = false
  }
}

async function handleFixMirrorLinks() {
  if (!showMirrorConfirm.value || mirrorFixing.value || !mirrorSelected.value.length) return
  showMirrorConfirm.value = false
  mirrorFixing.value = true
  mirrorError.value = ''
  mirrorFixResult.value = null
  try {
    mirrorFixResult.value = await fixPurchaseMirrorLinks(mirrorSelected.value.map(r => ({ bill: r.bill, mirror: r.mirror })))
  } catch (err) {
    mirrorError.value = err.message || 'Failed to fix mirror links.'
  } finally {
    mirrorFixing.value = false
  }
  await scanMirrorLinks()
}

function onBatchSearch() {
  clearTimeout(batchSearchTimer)
  const q = batchQuery.value.trim()
  if (!q) {
    batchResults.value = []
    return
  }
  batchSearchTimer = setTimeout(async () => {
    const seq = ++batchSearchSeq
    try {
      const rows = await searchItems(q)
      if (seq === batchSearchSeq) batchResults.value = rows
    } catch {
      if (seq === batchSearchSeq) batchResults.value = []
    }
  }, 250)
}

function addBatchItems(rows) {
  clearTimeout(batchSearchTimer)
  batchSearchSeq++
  batchResults.value = []
  batchQuery.value = ''
  for (const r of rows) {
    if (batchItems.value.some(i => i.item_code === r.item_code)) continue
    batchItems.value.push({ item_code: r.item_code, preview: null, status: 'loading', error: '', result: null, batchId: '', checked: false, expanded: false })
    loadBatchPreview(batchItems.value[batchItems.value.length - 1])
  }
  batchSearchRef.value?.focus()
}

async function loadBatchPreview(row) {
  row.status = 'loading'
  row.error = ''
  try {
    row.preview = await fetchBatchConversionPreview(row.item_code)
    row.batchId = row.preview.default_batch_id
    row.status = 'ready'
    row.checked = !row.preview.blockers.length
  } catch (err) {
    row.status = 'error'
    row.error = err.message || 'Failed to check the item.'
  }
}

function removeBatchItem(row) {
  batchItems.value = batchItems.value.filter(r => r !== row)
}

function clearBatchItems() {
  batchItems.value = []
}

function toggleAllBatch(on) {
  for (const r of batchConvertible.value) r.checked = on
}

async function handleConvertToBatch() {
  if (!showBatchConfirm.value || batchConverting.value || !batchSelected.value.length || batchSelectError.value) return
  showBatchConfirm.value = false
  batchConverting.value = true
  const queue = [...batchSelected.value]
  try {
    for (const [i, row] of queue.entries()) {
      batchProgress.value = `${i + 1}/${queue.length}`
      row.status = 'converting'
      row.checked = false
      try {
        row.result = await convertItemToBatch(row.item_code, row.batchId.trim(), batchAutoCreate.value, batchSeries.value.trim())
        row.status = 'done'
      } catch (err) {
        row.status = 'error'
        row.error = (err.message || 'Failed to convert the item.').replace(/<br\s*\/?>/gi, '\n').replace(/<[^>]+>/g, '')
      }
    }
  } finally {
    batchConverting.value = false
    batchProgress.value = ''
  }
}

watch(activePage, page => {
  // Only the rename page takes drafts; the other pages need a submitted bill
  if (page !== 'bill-number' && invoice.value?.docstatus === 0) clearAll()
  if (page === 'bill-number' && invoice.value && !seriesOptions.value.length) loadSeriesOptions()
  if (page === 'mirror-links' && !mirrorData.value) scanMirrorLinks()
  if (page === 'batch-convert') nextTick(() => batchSearchRef.value?.focus())
})

// Global Keyboard shortcuts
function handleKeyDown(e) {
  if (loadingDraft.value || loadingRename.value || mirrorFixing.value || batchConverting.value) return
  if (e.key === 'Escape') {
    if (showBatchConfirm.value) {
      showBatchConfirm.value = false
    } else if (batchResults.value.length) {
      batchResults.value = []
    } else if (showMirrorConfirm.value) {
      showMirrorConfirm.value = false
    } else if (showRenameConfirm.value) {
      showRenameConfirm.value = false
    } else if (showDraftConfirm.value) {
      showDraftConfirm.value = false
    } else if (invoice.value && isBillPage.value) {
      clearAll()
    } else {
      router.push('/')
    }
  } else if (e.key === 'F8' && activePage.value === 'bill-date') {
    e.preventDefault()
    if (isDateChanged.value && !loadingUpdate.value) {
      handleChangeDate()
    }
  } else if (e.key === 'F8' && activePage.value === 'bill-number') {
    e.preventDefault()
    if (isNumberChanged.value) showRenameConfirm.value = true
  }
}

onMounted(() => {
  window.addEventListener('keydown', handleKeyDown)
  nextTick(() => {
    billPaletteRef.value?.focusSearch()
  })
})

onUnmounted(() => {
  window.removeEventListener('keydown', handleKeyDown)
})
</script>

<style scoped>
.custom-scrollbar::-webkit-scrollbar {
  width: 6px;
  height: 6px;
}
.custom-scrollbar::-webkit-scrollbar-track {
  background: transparent;
}
.custom-scrollbar::-webkit-scrollbar-thumb {
  background: var(--color-border);
  border-radius: 9999px;
}
.custom-scrollbar::-webkit-scrollbar-thumb:hover {
  background: var(--color-text-muted);
}
</style>
