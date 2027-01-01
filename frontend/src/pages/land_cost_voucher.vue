<template>
  <div class="flex h-screen flex-col bg-[var(--color-bg)] text-[var(--color-text)] font-sans">
    
    <!-- HEADER -->
    <header class="flex h-14 shrink-0 items-center justify-between border-b border-[var(--color-border)] bg-[var(--color-surface)] px-6 shadow-sm z-10">
      <div class="flex items-center gap-4">
        <button
          @click="goBack"
          class="flex h-8 w-8 items-center justify-center rounded-lg bg-[var(--color-surface-raised)] text-[var(--color-text-muted)] hover:bg-[var(--color-surface-raised)] hover:text-[var(--color-text)] transition-colors active:scale-95 border border-[var(--color-border)]"
        >
          <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m15 18-6-6 6-6"/></svg>
        </button>
        <h1 class="text-lg font-bold tracking-tight text-[var(--color-text)]">LANDED COST VOUCHER</h1>
        <div class="h-4 w-px bg-[var(--color-surface-raised)] mx-2"></div>
        <span class="rounded-full bg-[var(--color-success)]/10 px-3 py-1 text-[12px] font-bold uppercase tracking-wider text-[var(--color-success)] border border-[var(--color-success)]/20">
          {{ isNew ? 'New Entry' : doc.docstatus === 0 ? 'Draft' : doc.docstatus === 1 ? 'Submitted' : 'Cancelled' }}
        </span>
        <span v-if="isPrelinked" class="text-[18px] font-bold text-[var(--color-text-muted)]">
          <span class="font-mono text-[var(--color-highlight)]">{{ prelinkDocName }}</span>
          <template v-if="prelinkSupplier"> · {{ prelinkSupplier }}</template>
        </span>
      </div>
      
      <!-- Posting Date in Header -->
      <div class="flex items-center rounded-xl border border-[var(--color-border)] bg-[var(--color-surface-raised)] overflow-hidden h-9 px-1">
        <button
          type="button"
          @click="adjustDate(-1)"
          :disabled="isReadOnly"
          class="px-2 text-[var(--color-text-muted)] hover:bg-[var(--color-border)]/50 transition-colors disabled:opacity-40 text-sm outline-none"
        >
          &larr;
        </button>
        <input
          type="date"
          v-model="doc.posting_date"
          :disabled="isReadOnly"
          class="bg-transparent px-1 text-center text-xs font-bold outline-none disabled:text-[var(--color-text-muted)] w-32 border-none text-[var(--color-text)]"
        />
        <button
          type="button"
          @click="adjustDate(1)"
          :disabled="isReadOnly"
          class="px-2 text-[var(--color-text-muted)] hover:bg-[var(--color-border)]/50 transition-colors disabled:opacity-40 text-sm outline-none"
        >
          &rarr;
        </button>
      </div>
    </header>

    <!-- CONTENT BODY -->
    <div class="flex flex-1 overflow-hidden">

      <!-- LEFT SIDEBAR: LISTING -->
      <aside v-if="!isSubwindow || isPrelinked" class="flex w-80 shrink-0 flex-col border-r border-[var(--color-border)] bg-[var(--color-surface)]">
        <div v-if="isPrelinked" class="flex items-center justify-between p-4 text-lg font-bold text-[var(--color-text)]">
          <span>Vouchers of this bill</span>
          <span class="font-mono text-[var(--color-text-muted)]">{{ vouchersList.length }}</span>
        </div>
        <div v-else class="p-4">
          <div class="relative">
            <span class="absolute inset-y-0 left-0 flex items-center pl-3 text-[var(--color-text-muted)]">
              <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg>
            </span>
            <input
              v-model="listSearch"
              type="text"
              placeholder="Search Vouchers..."
              class="w-full rounded-lg border border-[var(--color-border)] bg-[var(--color-surface-raised)] py-2 pl-9 pr-4 text-[14px] text-[var(--color-text)] outline-none focus:border-[var(--color-highlight)] transition-all"
            />
          </div>
        </div>

        <div class="flex-1 overflow-y-auto custom-scrollbar bg-[var(--color-bg)]/20">
          <div v-if="loadingList" class="flex flex-col items-center justify-center py-20 opacity-55">
            <div class="h-6 w-6 animate-spin rounded-full border-2 border-[var(--color-highlight)] border-t-transparent mb-2"></div>
            <span class="text-xs font-bold uppercase tracking-wider text-[var(--color-text-muted)]">Loading Vouchers...</span>
          </div>
          <div v-else-if="filteredVouchers.length === 0" class="flex flex-col items-center justify-center py-20 opacity-35 text-center px-4">
            <span class="text-sm font-bold uppercase tracking-wider text-[var(--color-text-muted)]">{{ isPrelinked ? 'No vouchers for this bill yet' : 'No Landed Cost Vouchers' }}</span>
          </div>
          <div v-else class="px-3 pb-4 space-y-2">
            <button
              v-for="item in filteredVouchers"
              :key="item.name"
              @click="loadDoc(item.name)"
              class="flex w-full flex-col gap-1 rounded-xl p-3 text-left transition-all border outline-none shadow-sm"
              :class="doc.name === item.name
                ? 'bg-[var(--color-highlight)]/10 border-[var(--color-highlight)] ring-1 ring-[var(--color-highlight)]'
                : 'bg-[var(--color-surface)] hover:bg-[var(--color-surface-raised)] border-[var(--color-border)]'"
            >
              <div class="flex items-center justify-between">
                <span class="font-mono text-sm font-bold text-[var(--color-highlight)]">{{ item.name }}</span>
                <span 
                  class="rounded px-2 py-0.5 text-[10px] font-black uppercase tracking-wider border"
                  :class="item.docstatus === 0
                    ? 'bg-amber-500/10 text-amber-500 border-amber-500/20'
                    : item.docstatus === 1
                    ? 'bg-green-500/10 text-green-500 border-green-500/20'
                    : 'bg-red-500/10 text-red-500 border-red-500/20'"
                >
                  {{ item.docstatus === 0 ? 'Draft' : item.docstatus === 1 ? 'Sub' : 'Can' }}
                </span>
              </div>
              <div class="text-[12px] text-[var(--color-text-muted)] font-medium mt-1">
                <div>Date: <span class="text-[var(--color-text)] font-semibold">{{ formatDate(item.posting_date) }}</span></div>
                <div>Landed Cost: <span class="text-[var(--color-text)] font-semibold font-mono">{{ fmtCurrency(item.total_taxes_and_charges) }}</span></div>
              </div>
            </button>
          </div>
        </div>
      </aside>

      <!-- MAIN AREA -->
      <main class="flex-1 overflow-y-auto p-6 space-y-6 custom-scrollbar bg-[var(--color-bg)]">
        
        <!-- STATUS NOTIFICATION / ALERTS -->
        <div v-if="errorMsg" class="rounded-xl bg-[var(--color-danger)]/10 border border-[var(--color-danger)]/20 p-4 text-sm font-bold text-[var(--color-danger)]">
          {{ errorMsg }}
        </div>
        <div v-if="successMsg" class="rounded-xl bg-[var(--color-success)]/10 border border-[var(--color-success)]/20 p-4 text-sm font-bold text-[var(--color-success)]">
          {{ successMsg }}
        </div>

        <!-- Form Fields are managed in header/footer -->

        <!-- VOUCHERS TABLE -->
        <div v-if="!isPrelinked" class="rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] p-6 shadow-sm space-y-4">
          <div class="flex items-center justify-between">
            <h3 class="text-sm font-black uppercase tracking-widest text-[var(--color-text)]">1. Vouchers (Purchase Receipts / Invoices)</h3>
            <div class="flex gap-2">
              <button
                v-if="!isReadOnly"
                @click="fetchItems"
                :disabled="isFetchingItems || doc.purchase_receipts.length === 0"
                class="rounded-lg bg-[var(--color-highlight)]/10 border border-[var(--color-highlight)] px-3 py-1 text-xs font-bold uppercase text-[var(--color-highlight)] transition-all hover:bg-[var(--color-highlight)]/20 active:scale-95 disabled:opacity-40"
              >
                {{ isFetchingItems ? 'Fetching...' : 'Get Items' }}
              </button>
            </div>
          </div>

          <table class="w-full text-left border-collapse border-l border-t border-[var(--color-border)]">
            <thead>
              <tr class="bg-[var(--color-surface-raised)]/70 text-2xl font-bold uppercase tracking-wider text-[var(--color-text-muted)]">
                <th class="border-r border-b border-[var(--color-border)] px-1.5 py-1 w-12 text-center">#</th>
                <th class="border-r border-b border-[var(--color-border)] px-1.5 py-1 w-48">Document Type</th>
                <th class="border-r border-b border-[var(--color-border)] px-1.5 py-1">Document Number</th>
                <th class="border-r border-b border-[var(--color-border)] px-1.5 py-1">Supplier</th>
                <th class="border-r border-b border-[var(--color-border)] px-1.5 py-1 w-36">Posting Date</th>
                <th class="border-r border-b border-[var(--color-border)] px-1.5 py-1 w-36 text-right">Grand Total</th>
                <th v-if="!isReadOnly" class="border-r border-b border-[var(--color-border)] px-1.5 py-1 w-12 text-center"></th>
              </tr>
            </thead>
            <tbody>
              <tr v-if="doc.purchase_receipts.length === 0">
                <td colspan="7" class="py-8 text-center text-sm font-semibold text-[var(--color-text-muted)] border-r border-b border-[var(--color-border)] opacity-60">
                  No vouchers linked. Click "+ Add Row" to search and link a Purchase Receipt or Purchase Invoice.
                </td>
              </tr>
              <tr
                v-for="(row, index) in doc.purchase_receipts"
                :key="index"
                class="hover:bg-[var(--color-surface-raised)]/20 text-[14px]"
              >
                <td class="border-r border-b border-[var(--color-border)] px-1.5 py-0.5 font-mono text-xl text-[var(--color-text-muted)] text-center bg-[var(--color-surface-raised)]/30">{{ index + 1 }}</td>
                
                <!-- Type Selection -->
                <td class="border-r border-b border-[var(--color-border)] p-0">
                  <select
                    v-model="row.receipt_document_type"
                    :disabled="isReadOnly"
                    @change="clearRowDoc(row)"
                    class="w-full h-full min-h-[32px] bg-transparent border-none outline-none px-1.5 py-0.5 text-xl font-bold text-[var(--color-text)] focus:bg-[var(--color-focus)] focus:text-[var(--color-text-on-focus)] disabled:opacity-70 appearance-none"
                  >
                    <option value="Purchase Receipt">Purchase Receipt</option>
                    <option value="Purchase Invoice">Purchase Invoice</option>
                  </select>
                </td>

                <!-- Document Link Selection with Autocomplete -->
                <td class="border-r border-b border-[var(--color-border)] p-0 relative">
                  <div v-if="!isReadOnly" class="relative w-full h-full">
                    <input
                      ref="docInputRefs"
                      v-model="row.receipt_document"
                      @focus="focusDocSearch(row)"
                      @blur="blurDocSearch(row)"
                      @input="handleDocSearch(row)"
                      type="text"
                      placeholder="Type to search..."
                      class="w-full h-full min-h-[32px] bg-transparent border-none outline-none px-1.5 py-0.5 text-xl font-bold text-[var(--color-text)] focus:bg-[var(--color-focus)] focus:text-[var(--color-text-on-focus)]"
                    />
                    <!-- Suggestions Dropdown -->
                    <div 
                      v-if="row.showSearch && row.suggestions.length"
                      class="absolute left-0 mt-1 z-30 w-full bg-[var(--color-surface)] border border-[var(--color-border)] rounded-xl shadow-xl max-h-60 overflow-y-auto"
                    >
                      <button
                        v-for="sug in row.suggestions"
                        :key="sug.name"
                        type="button"
                        @mousedown="selectVoucherDoc(row, sug)"
                        class="w-full text-left p-1 hover:bg-[var(--color-highlight)]/10 text-xl transition-colors border-b border-[var(--color-border)] last:border-none outline-none"
                      >
                        <div class="font-mono font-bold text-[var(--color-highlight)]">{{ sug.name }}</div>
                        <div class="flex justify-between mt-1 text-lg text-[var(--color-text-muted)]">
                          <span>Supplier: {{ sug.supplier }}</span>
                          <span>Total: {{ fmtCurrency(sug.grand_total) }}</span>
                        </div>
                      </button>
                    </div>
                  </div>
                  <span v-else class="px-1.5 py-0.5 block font-mono font-bold text-xl text-[var(--color-highlight)]">{{ row.receipt_document }}</span>
                </td>

                <!-- Supplier -->
                <td class="border-r border-b border-[var(--color-border)] px-1.5 py-0.5 text-xl text-[var(--color-text-muted)] font-medium">{{ row.supplier || '-' }}</td>

                <!-- Posting Date -->
                <td class="border-r border-b border-[var(--color-border)] px-1.5 py-0.5 font-mono text-xl text-[var(--color-text-muted)]">{{ row.posting_date ? formatDate(row.posting_date) : '-' }}</td>

                <!-- Grand Total -->
                <td class="border-r border-b border-[var(--color-border)] px-1.5 py-0.5 text-right font-mono text-xl text-[var(--color-text)]">{{ row.grand_total ? fmtCurrency(row.grand_total) : '-' }}</td>

                <!-- Delete Action -->
                <td v-if="!isReadOnly" class="border-r border-b border-[var(--color-border)] p-0 text-center">
                  <button
                    @click="deleteVoucherRow(index)"
                    class="rounded-lg p-1 text-[var(--color-text-muted)] hover:bg-[var(--color-danger)]/15 hover:text-[var(--color-danger)] transition-all"
                  >
                    &times;
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <!-- TAXES AND CHARGES -->
        <div class="rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] p-6 shadow-sm space-y-4">
          <div class="flex items-center justify-between">
            <h3 class="text-sm font-black uppercase tracking-widest text-[var(--color-text)]">{{ isPrelinked ? 1 : 2 }}. Landed Cost Taxes & Charges</h3>
          </div>

          <table class="w-full text-left border-collapse border-l border-t border-[var(--color-border)]">
            <thead>
              <tr class="bg-[var(--color-surface-raised)]/70 text-2xl font-bold uppercase tracking-wider text-[var(--color-text-muted)]">
                <th class="border-r border-b border-[var(--color-border)] px-1.5 py-1 w-12 text-center">#</th>
                <th class="border-r border-b border-[var(--color-border)] px-1.5 py-1 w-72">Expense Account</th>
                <th class="border-r border-b border-[var(--color-border)] px-1.5 py-1">Description</th>
                <th class="border-r border-b border-[var(--color-border)] px-1.5 py-1 w-48 text-right">Amount</th>
                <th class="border-r border-b border-[var(--color-border)] px-1.5 py-1 w-48">Distribute By</th>
                <th v-if="!isReadOnly" class="border-r border-b border-[var(--color-border)] px-1.5 py-1 w-12 text-center"></th>
              </tr>
            </thead>
            <tbody>
              <tr v-if="doc.taxes.length === 0">
                <td colspan="6" class="py-8 text-center text-sm font-semibold text-[var(--color-text-muted)] border-r border-b border-[var(--color-border)] opacity-60">
                  No taxes or charges added yet. Click "+ Add Row" to add shipping, custom duty, or loading costs.
                </td>
              </tr>
              <tr
                v-for="(row, index) in doc.taxes"
                :key="index"
                class="hover:bg-[var(--color-surface-raised)]/20 text-[14px]"
              >
                <td class="border-r border-b border-[var(--color-border)] px-1.5 py-0.5 font-mono text-xl text-[var(--color-text-muted)] text-center bg-[var(--color-surface-raised)]/30">{{ index + 1 }}</td>
                
                <!-- Expense Account: picked in the ledger search modal -->
                <td class="border-r border-b border-[var(--color-border)] p-0">
                  <input
                    v-if="!isReadOnly"
                    ref="taxInputRefs"
                    :value="row.expense_account"
                    readonly
                    @click="openAccountSearch(index)"
                    @keydown="handleAccountKeydown($event, index)"
                    type="text"
                    placeholder="Search account..."
                    class="w-full h-full min-h-[32px] bg-transparent border-none outline-none px-1.5 py-0.5 text-xl font-bold text-[var(--color-text)] focus:bg-[var(--color-focus)] focus:text-[var(--color-text-on-focus)]"
                  />
                  <span v-else class="px-1.5 py-0.5 block font-bold text-xl text-[var(--color-text)]">{{ row.expense_account }}</span>
                </td>

                <!-- Description -->
                <td class="border-r border-b border-[var(--color-border)] p-0">
                  <input
                    v-if="!isReadOnly"
                    ref="taxDescRefs"
                    v-model="row.description"
                    @keydown.enter.prevent="focusTaxAmount(index)"
                    type="text"
                    placeholder="e.g. Freight Charges"
                    class="w-full h-full min-h-[32px] bg-transparent border-none outline-none px-1.5 py-0.5 text-xl font-medium text-[var(--color-text)] focus:bg-[var(--color-focus)] focus:text-[var(--color-text-on-focus)]"
                  />
                  <span v-else class="px-1.5 py-0.5 block text-xl text-[var(--color-text)]">{{ row.description || '-' }}</span>
                </td>

                <!-- Amount -->
                <td class="border-r border-b border-[var(--color-border)] p-0">
                  <input
                    v-if="!isReadOnly"
                    ref="taxAmountRefs"
                    v-model.number="row.amount"
                    @input="onAmountChanged"
                    type="number"
                    step="0.01"
                    class="w-full h-full min-h-[32px] bg-transparent border-none outline-none px-1.5 py-0.5 text-xl font-mono text-right text-[var(--color-text)] focus:bg-[var(--color-focus)] focus:text-[var(--color-text-on-focus)]"
                  />
                  <span v-else class="px-1.5 py-0.5 block text-right font-mono text-xl text-[var(--color-text)]">{{ fmtCurrency(row.amount) }}</span>
                </td>

                <!-- Distribute By (per charge) -->
                <td class="border-r border-b border-[var(--color-border)] p-0">
                  <select
                    v-if="!isReadOnly"
                    v-model="row.custom_distribute_by"
                    @change="onDistributeByPicked(row)"
                    class="w-full h-full min-h-[32px] bg-transparent border-none outline-none px-1.5 py-0.5 text-xl font-bold text-[var(--color-text)] focus:bg-[var(--color-focus)] focus:text-[var(--color-text-on-focus)]"
                  >
                    <option value="Qty">Qty</option>
                    <option value="Amount">Amount</option>
                    <option value="Distribute Manually">Manually</option>
                  </select>
                  <span v-else class="px-1.5 py-0.5 block text-xl text-[var(--color-text)]">{{ row.custom_distribute_by === MANUAL ? 'Manually' : row.custom_distribute_by }}</span>
                </td>

                <!-- Delete -->
                <td v-if="!isReadOnly" class="border-r border-b border-[var(--color-border)] p-0 text-center">
                  <button
                    @click="deleteTaxRow(index)"
                    class="rounded-lg p-1 text-[var(--color-text-muted)] hover:bg-[var(--color-danger)]/15 hover:text-[var(--color-danger)] transition-all"
                  >
                    &times;
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <!-- ITEMS LIST -->
        <div class="rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] p-6 shadow-sm space-y-4">
          <div class="flex items-center justify-between">
            <h3 class="text-sm font-black uppercase tracking-widest text-[var(--color-text)]">{{ isPrelinked ? 2 : 3 }}. Receipt Items & Allocated Charges</h3>
            <div class="flex items-center gap-3">
              <span
                v-if="hasManual && !isReadOnly"
                class="text-lg font-bold font-mono"
                :class="manualRemaining === 0 ? 'text-[var(--color-success)]' : 'text-[var(--color-danger)]'"
              >
                Manual {{ fmtCurrency(manualAllocated) }} / {{ fmtCurrency(manualTotal) }} · Remaining {{ fmtCurrency(manualRemaining) }}
              </span>
              <span class="rounded bg-[var(--color-surface-raised)] border border-[var(--color-border)] px-3 py-1 text-xs font-bold text-[var(--color-text-muted)]">
                {{ doc.items.length }} Items
              </span>
            </div>
          </div>

          <table class="w-full text-left border-collapse border-l border-t border-[var(--color-border)]">
            <thead>
              <tr class="bg-[var(--color-surface-raised)]/70 text-2xl font-bold uppercase tracking-wider text-[var(--color-text-muted)]">
                <th class="border-r border-b border-[var(--color-border)] px-1.5 py-1 w-12 text-center">#</th>
                <th class="border-r border-b border-[var(--color-border)] px-1.5 py-1 w-48">Item Code</th>
                <th class="border-r border-b border-[var(--color-border)] px-1.5 py-1">Description / Name</th>
                <th class="border-r border-b border-[var(--color-border)] px-1.5 py-1 w-36">Voucher</th>
                <th class="border-r border-b border-[var(--color-border)] px-1.5 py-1 w-28 text-right">Qty</th>
                <th class="border-r border-b border-[var(--color-border)] px-1.5 py-1 w-32 text-right">Rate</th>
                <th class="border-r border-b border-[var(--color-border)] px-1.5 py-1 w-32 text-right">Amount</th>
                <th v-if="hasManual && !isReadOnly" class="border-r border-b border-[var(--color-border)] px-1.5 py-1 w-36 text-right">Manual Charge</th>
                <th class="border-r border-b border-[var(--color-border)] px-1.5 py-1 w-36 text-right text-[var(--color-highlight)]">Applicable Charges</th>
                <th class="border-r border-b border-[var(--color-border)] px-1.5 py-1 w-36 text-right" title="Per stock unit, before this voucher">Old Valuation</th>
                <th class="border-r border-b border-[var(--color-border)] px-1.5 py-1 w-36 text-right" title="Per stock unit, after this voucher">New Valuation</th>
              </tr>
            </thead>
            <tbody>
              <tr v-if="doc.items.length === 0">
                <td :colspan="hasManual && !isReadOnly ? 11 : 10" class="py-8 text-center text-sm font-semibold text-[var(--color-text-muted)] border-r border-b border-[var(--color-border)] opacity-60">
                  {{ isPrelinked ? 'No items loaded.' : 'No items loaded. Link vouchers in Section 1 and click "Get Items" to fetch receipt items.' }}
                </td>
              </tr>
              <tr
                v-for="(row, index) in doc.items"
                :key="index"
                class="hover:bg-[var(--color-surface-raised)]/20 text-[14px]"
              >
                <td class="border-r border-b border-[var(--color-border)] px-1.5 py-0.5 font-mono text-xl text-[var(--color-text-muted)] text-center bg-[var(--color-surface-raised)]/30">{{ index + 1 }}</td>
                <td class="border-r border-b border-[var(--color-border)] px-1.5 py-0.5 font-mono text-xl text-[var(--color-highlight)] font-semibold">{{ row.item_code }}</td>
                <td class="border-r border-b border-[var(--color-border)] px-1.5 py-0.5 text-xl text-[var(--color-text)] font-medium">{{ row.description || row.item_name }}</td>
                <td class="border-r border-b border-[var(--color-border)] px-1.5 py-0.5 font-mono text-xl text-[var(--color-text-muted)]">{{ row.receipt_document }}</td>
                <td class="border-r border-b border-[var(--color-border)] px-1.5 py-0.5 text-right font-mono text-xl text-[var(--color-text)]">{{ fmtQty(row.qty) }}</td>
                <td class="border-r border-b border-[var(--color-border)] px-1.5 py-0.5 text-right font-mono text-xl text-[var(--color-text-muted)]">{{ fmtCurrency(row.rate) }}</td>
                <td class="border-r border-b border-[var(--color-border)] px-1.5 py-0.5 text-right font-mono text-xl text-[var(--color-text-muted)]">{{ fmtCurrency(row.amount) }}</td>
                <td v-if="hasManual && !isReadOnly" class="border-r border-b border-[var(--color-border)] p-0">
                  <input
                    v-model.number="row.manual_charge"
                    @input="distributeCharges"
                    type="number"
                    step="0.01"
                    class="w-full h-full min-h-[32px] bg-transparent border-none outline-none px-1.5 py-0.5 text-xl font-mono font-bold text-right text-[var(--color-highlight)] focus:bg-[var(--color-focus)] focus:text-[var(--color-text-on-focus)]"
                  />
                </td>
                <td class="border-r border-b border-[var(--color-border)] px-1.5 py-0.5 text-right font-mono text-xl font-bold text-[var(--color-highlight)]">{{ fmtCurrency(row.applicable_charges) }}</td>
                <td
                  v-for="(rate, which) in itemValuation(row)"
                  :key="which"
                  class="border-r border-b border-[var(--color-border)] px-1.5 py-0.5 text-right font-mono text-xl"
                  :class="which === 'new' ? 'font-bold text-[var(--color-text)]' : 'text-[var(--color-text-muted)]'"
                >
                  {{ rate === null ? '-' : fmtRate(rate) }}
                  <div v-if="rate !== null && valuationUnit(row)" class="text-sm text-[var(--color-text-muted)]">per {{ valuationUnit(row) }}</div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

      </main>

    </div>

    <!-- FOOTER: TOTALS & ACTION BUTTONS -->
    <footer class="flex h-16 shrink-0 items-center justify-end border-t border-[var(--color-border)] bg-[var(--color-surface)] px-6 shadow-lg z-10">
      <!-- Total & Action Buttons -->
      <div class="flex items-center gap-6">
        <div class="flex items-center gap-3">
          <span class="text-xs font-bold uppercase tracking-widest text-[var(--color-text-muted)]">Total Landed Cost:</span>
          <span class="text-xl font-black font-mono text-[var(--color-highlight)]">{{ fmtCurrency(doc.total_taxes_and_charges) }}</span>
        </div>

        <div class="h-6 w-px bg-[var(--color-border)]"></div>

        <div class="flex items-center gap-3">
          <button
            v-if="doc.docstatus === 0"
            @click="handleSaveAndSubmit"
            :disabled="isSaving || isSubmitting"
            class="rounded-lg bg-[var(--color-success)] px-4 py-1.5 text-xs font-bold uppercase tracking-widest text-[var(--color-text-on-highlight)] transition-all hover:bg-[var(--color-success)]/80 active:scale-95 disabled:opacity-50"
          >
            {{ isSaving ? 'Saving...' : isSubmitting ? 'Submitting...' : 'Save & Submit' }}
          </button>
          <button
            v-if="doc.name && doc.docstatus === 1"
            @click="handleCancel"
            :disabled="isCancelling"
            class="rounded-lg bg-[var(--color-danger)] px-4 py-1.5 text-xs font-bold uppercase tracking-widest text-[var(--color-text-on-highlight)] transition-all hover:bg-[var(--color-danger)]/80 active:scale-95 disabled:opacity-50"
          >
            {{ isCancelling ? 'Cancelling...' : 'Cancel' }}
          </button>
          <button
            v-if="doc.name && doc.docstatus === 0"
            @click="handleDelete"
            :disabled="isDeleting"
            class="rounded-lg bg-[var(--color-danger)]/20 border border-[var(--color-danger)] px-4 py-1.5 text-xs font-bold uppercase tracking-widest text-[var(--color-danger)] transition-all hover:bg-[var(--color-danger)]/10 active:scale-95 disabled:opacity-50"
          >
            {{ isDeleting ? 'Deleting...' : 'Delete' }}
          </button>
          <button
            @click="initNewDoc"
            class="rounded-lg bg-[var(--color-surface-raised)] border border-[var(--color-border)] px-4 py-1.5 text-xs font-bold uppercase tracking-widest text-[var(--color-text)] transition-all hover:bg-[var(--color-surface-raised)]/80 active:scale-95"
          >
            New
          </button>
        </div>
      </div>
    </footer>

    <!-- EXPENSE ACCOUNT SEARCH -->
    <CustomerSearchModal
      :show="showAccountSearch"
      title="Select Expense Account"
      subtitle="Account for this landed cost charge"
      :allowed-types="['Account']"
      initial-type="Account"
      :filter-list="companyAccounts"
      :initial-query="accountQuery"
      :skip-date-filter="true"
      :show-hide-secondary="false"
      @close="closeAccountSearch"
      @select="selectTaxAccount"
    />
  </div>
</template>

<script setup>
import { ref, reactive, computed, nextTick, onMounted, watch } from 'vue'
import { useRouter } from 'vue-router'
import { frappeGet, frappePost } from '../api.js'
import { useSubwindow } from '../services/shortcutManager'

import { formatDMY } from '../utils/date'
import { serverToday, toLocalISO, parseCalendarDate } from '../services/serverTime'
import { getCachedList } from '../services/masterCache.js'
import { fmtQty } from '../utils/qty.js'
import { useLedgerCache } from '../services/ledgerCache.js'
import CustomerSearchModal from '../components/CustomerSearchModal.vue'

const props = defineProps({
  isSubwindow: Boolean,
  prelinkDocType: { type: String, default: 'Purchase Invoice' },
  prelinkDocName: String,
  prelinkCompany: String,
  prelinkSupplier: String,
  prelinkPostingDate: String,
  prelinkGrandTotal: Number
})

const emit = defineEmits(['close'])
const router = useRouter()

if (props.isSubwindow) {
  useSubwindow()
}

const wb_company = computed(() => localStorage.getItem('wb-company') || '')

function getBillingCostCenter() {
  const selected = localStorage.getItem('wb-cost-center')
  if (selected && selected !== 'None') return selected
  try {
    const centers = JSON.parse(localStorage.getItem('wb-cost-centers') || '[]')
    return Array.isArray(centers) ? centers.find(center => center && center !== 'None') || '' : ''
  } catch {
    return ''
  }
}

// --- STATE ---
const doc = reactive({
  name: '',
  company: wb_company.value,
  posting_date: serverToday(),
  distribute_charges_based_on: 'Qty',
  purchase_receipts: [{
    receipt_document_type: 'Purchase Receipt',
    receipt_document: '',
    supplier: '',
    posting_date: '',
    grand_total: 0,
    showSearch: false,
    suggestions: []
  }],
  taxes: [{
    expense_account: '',
    description: '',
    amount: 0,
    base_amount: 0,
    custom_distribute_by: 'Qty'
  }],
  vendor_invoices: [],
  items: [],
  total_vendor_invoices_cost: 0,
  total_taxes_and_charges: 0,
  docstatus: 0
})

const companies = ref([])
const vouchersList = ref([])
const loadingList = ref(false)
const listSearch = ref('')

const docInputRefs = ref([])
const taxInputRefs = ref([])
const taxDescRefs = ref([])
const taxAmountRefs = ref([])

const isSaving = ref(false)
const isSubmitting = ref(false)
const isCancelling = ref(false)
const isDeleting = ref(false)
const isFetchingItems = ref(false)

const errorMsg = ref('')
const successMsg = ref('')

const isNew = computed(() => !doc.name)
const isReadOnly = computed(() => doc.docstatus !== 0 && doc.name)

// Opened from Purchase Submit / Purchase Invoice: fixed to that one bill, so the vouchers section is hidden
const isPrelinked = computed(() => props.isSubwindow && !!props.prelinkDocName)

// --- DISTRIBUTION STATE ---
// Each charge row has its own method. ERPNext has one per voucher, so mixed rows are saved there as
// "Distribute Manually" with the amounts worked out here.
const MANUAL = 'Distribute Manually'
const round2 = v => Math.round(v * 100) / 100 || 0 // "|| 0" turns -0 into 0
const hasManual = computed(() => doc.taxes.some(t => t.custom_distribute_by === MANUAL))
const voucherMethod = computed(() => {
  const methods = new Set(doc.taxes.filter(t => t.expense_account).map(t => t.custom_distribute_by || 'Qty'))
  if (!methods.size) return 'Qty'
  return methods.size === 1 ? [...methods][0] : MANUAL
})
const manualTotal = computed(() => doc.taxes
  .filter(t => t.custom_distribute_by === MANUAL)
  .reduce((sum, t) => sum + Number(t.amount || 0), 0))
const manualAllocated = computed(() => doc.items.reduce((sum, i) => sum + Number(i.manual_charge || 0), 0))
const manualRemaining = computed(() => round2(manualTotal.value - manualAllocated.value))
const allocatedCharges = computed(() => doc.items.reduce((sum, i) => sum + Number(i.applicable_charges || 0), 0))
const unallocatedCharges = computed(() => round2(Number(doc.total_taxes_and_charges || 0) - allocatedCharges.value))

// --- AUTO APPEND ROWS ---
watch(() => doc.purchase_receipts, (newVal) => {
  if (isReadOnly.value || isPrelinked.value) return
  const last = newVal[newVal.length - 1]
  if (last && last.receipt_document) {
    addVoucherRow()
  }
}, { deep: true })

watch(() => doc.taxes, (newVal) => {
  if (isReadOnly.value) return
  const last = newVal[newVal.length - 1]
  if (last && last.expense_account) {
    addTaxRow()
  }
}, { deep: true })

function focusFirstInput() {
  nextTick(() => {
    if (isPrelinked.value) {
      taxInputRefs.value[0]?.focus()
      taxInputRefs.value[0]?.select()
    } else {
      docInputRefs.value[0]?.focus()
      docInputRefs.value[0]?.select()
    }
  })
}

// --- SIDEBAR FILTERING ---
const filteredVouchers = computed(() => {
  if (!listSearch.value) return vouchersList.value
  const query = listSearch.value.toLowerCase()
  return vouchersList.value.filter(v => 
    v.name.toLowerCase().includes(query) || 
    (v.company && v.company.toLowerCase().includes(query))
  )
})

// --- DATE ADJUSTMENT ---
function adjustDate(days) {
  if (isReadOnly.value || !doc.posting_date) return
  const d = parseCalendarDate(doc.posting_date)
  d.setDate(d.getDate() + days)
  doc.posting_date = toLocalISO(d)
}

// --- UTILS ---
function fmtCurrency(val) {
  return Number(val || 0).toLocaleString('en-IN', {
    minimumFractionDigits: 2, maximumFractionDigits: 2
  })
}

function fmtRate(val) {
  return Number(val || 0).toLocaleString('en-IN', {
    minimumFractionDigits: 2, maximumFractionDigits: 3
  })
}

function formatDate(dateStr) {
  return formatDMY(dateStr, '')
}

function goBack() {
  if (props.isSubwindow) {
    emit('close')
  } else {
    router.push('/')
  }
}

// --- INITIALIZATION ---
async function loadCompanies() {
  try {
    const list = await getCachedList({
      doctype: 'Company',
      fields: ['name']
    })
    companies.value = list || []
    if (companies.value.length && !doc.company) {
      doc.company = companies.value[0].name
    }
  } catch (err) {
    console.error('Failed to load companies:', err)
  }
}

async function loadVouchersList() {
  loadingList.value = true
  try {
    const list = await frappeGet('frappe.client.get_list', {
      doctype: 'Landed Cost Voucher',
      // Opened from a bill: only the vouchers that include that bill
      ...(isPrelinked.value && {
        filters: [
          ['Landed Cost Purchase Receipt', 'receipt_document_type', '=', props.prelinkDocType],
          ['Landed Cost Purchase Receipt', 'receipt_document', '=', props.prelinkDocName]
        ]
      }),
      fields: ['name', 'company', 'posting_date', 'total_taxes_and_charges', 'docstatus'],
      limit_page_length: 50,
      order_by: 'creation desc'
    })
    vouchersList.value = list || []
  } catch (err) {
    errorMsg.value = 'Failed to load Landed Cost Vouchers: ' + err.message
  } finally {
    loadingList.value = false
  }
}

async function initNewDoc() {
  doc.name = ''
  // Drop the previously opened voucher's stamps so they are not sent with the new one
  doc.owner = ''
  doc.creation = ''
  doc.modified = ''
  doc.posting_date = serverToday()
  doc.distribute_charges_based_on = 'Qty'
  doc.purchase_receipts = [{
    receipt_document_type: isPrelinked.value ? props.prelinkDocType : 'Purchase Receipt',
    receipt_document: isPrelinked.value ? props.prelinkDocName : '',
    supplier: (isPrelinked.value && props.prelinkSupplier) || '',
    posting_date: (isPrelinked.value && props.prelinkPostingDate) || '',
    grand_total: (isPrelinked.value && props.prelinkGrandTotal) || 0,
    showSearch: false,
    suggestions: []
  }]
  doc.taxes = [{
    expense_account: '',
    description: '',
    amount: 0,
    base_amount: 0,
    custom_distribute_by: 'Qty'
  }]
  doc.vendor_invoices = []
  doc.items = []
  doc.total_vendor_invoices_cost = 0
  doc.total_taxes_and_charges = 0
  doc.docstatus = 0
  doc.company = (isPrelinked.value && props.prelinkCompany) || wb_company.value
  
  errorMsg.value = ''
  successMsg.value = ''
  
  if (isPrelinked.value) await fetchItems()
  focusFirstInput()
}

// --- LOAD A SPECIFIC VOUCHER ---
async function loadDoc(name) {
  errorMsg.value = ''
  successMsg.value = ''
  try {
    const res = await frappeGet('frappe.client.get', {
      doctype: 'Landed Cost Voucher',
      name
    })
    Object.assign(doc, res)
    doc.purchase_receipts = res.purchase_receipts || []
    doc.taxes = res.taxes || []
    doc.items = res.items || []
    restoreDistribution()
  } catch (err) {
    errorMsg.value = `Failed to load ${name}: ` + err.message
  }
}

// --- ROW MANAGEMENT (VOUCHERS) ---
function addVoucherRow() {
  doc.purchase_receipts.push({
    receipt_document_type: 'Purchase Receipt',
    receipt_document: '',
    supplier: '',
    posting_date: '',
    grand_total: 0,
    showSearch: false,
    suggestions: []
  })
}

function deleteVoucherRow(index) {
  doc.purchase_receipts.splice(index, 1)
  if (doc.purchase_receipts.length === 0) {
    addVoucherRow()
  }
  distributeCharges()
}

function clearRowDoc(row) {
  row.receipt_document = ''
  row.supplier = ''
  row.posting_date = ''
  row.grand_total = 0
}

// --- AUTOCOMPLETE: DOCUMENTS ---
function focusDocSearch(row) {
  row.showSearch = true
  handleDocSearch(row)
}

function blurDocSearch(row) {
  // Use a slight timeout so clicks on suggestions complete first
  setTimeout(() => {
    row.showSearch = false
  }, 250)
}

let docSearchTimeout = null
function handleDocSearch(row) {
  if (docSearchTimeout) clearTimeout(docSearchTimeout)
  docSearchTimeout = setTimeout(async () => {
    if (!row.receipt_document) {
      row.suggestions = []
      return
    }
    try {
      const list = await frappeGet('frappe.client.get_list', {
        doctype: row.receipt_document_type,
        filters: {
          name: ['like', `%${row.receipt_document}%`],
          docstatus: 1, // only submitted documents
          company: doc.company
        },
        fields: ['name', 'supplier', 'posting_date', 'grand_total'],
        limit_page_length: 10
      })
      row.suggestions = list || []
    } catch (err) {
      console.warn('Document search failed:', err)
    }
  }, 300)
}

function selectVoucherDoc(row, sug) {
  row.receipt_document = sug.name
  row.supplier = sug.supplier || ''
  row.posting_date = sug.posting_date || ''
  row.grand_total = sug.grand_total || 0
  row.showSearch = false
  row.suggestions = []
}

// --- ROW MANAGEMENT (TAXES) ---
function addTaxRow() {
  doc.taxes.push({
    expense_account: '',
    description: '',
    amount: 0,
    base_amount: 0,
    custom_distribute_by: 'Qty'
  })
}

function deleteTaxRow(index) {
  doc.taxes.splice(index, 1)
  if (doc.taxes.length === 0) {
    addTaxRow()
  }
  onAmountChanged()
}

// --- EXPENSE ACCOUNT SEARCH MODAL ---
const { ledgers } = useLedgerCache()
const showAccountSearch = ref(false)
const accountQuery = ref('')
const accountRowIdx = ref(0)

// The ledger cache can also hold the alternative company's accounts, which ERPNext rejects here.
// The modal treats an empty list as "no filter", so fall back to a name that matches nothing.
const companyAccounts = computed(() => {
  const names = ledgers.value.filter(l => l.type === 'Account' && l.company === doc.company).map(l => l.name)
  return names.length ? names : ['']
})

function openAccountSearch(index, query = '') {
  accountRowIdx.value = index
  accountQuery.value = query
  showAccountSearch.value = true
}

function handleAccountKeydown(e, index) {
  if (e.ctrlKey || e.altKey || e.metaKey) return
  if (e.key === 'Enter') {
    e.preventDefault()
    openAccountSearch(index)
  } else if (e.key === 'Backspace' || e.key === 'Delete') {
    e.preventDefault()
    doc.taxes[index].expense_account = ''
  } else if (e.key.length === 1) {
    e.preventDefault()
    openAccountSearch(index, e.key.trim())
  }
}

function closeAccountSearch() {
  showAccountSearch.value = false
  nextTick(() => taxInputRefs.value[accountRowIdx.value]?.focus())
}

function selectTaxAccount(ledger) {
  showAccountSearch.value = false
  const row = doc.taxes[accountRowIdx.value]
  if (!row) return
  row.expense_account = ledger.name
  nextTick(() => taxDescRefs.value[accountRowIdx.value]?.focus())
}

function focusTaxAmount(index) {
  taxAmountRefs.value[index]?.focus()
  taxAmountRefs.value[index]?.select()
}

function onAmountChanged() {
  doc.total_taxes_and_charges = doc.taxes.reduce((sum, t) => sum + Number(t.amount || 0), 0)
  distributeCharges()
}

// --- GET ITEMS FROM VOUCHERS (SERVER CALL) ---
async function fetchItems() {
  const validReceipts = doc.purchase_receipts.filter(r => r.receipt_document)
  if (!validReceipts.length) return
  isFetchingItems.value = true
  errorMsg.value = ''
  successMsg.value = ''
  try {
    const payloadDoc = {
      doctype: 'Landed Cost Voucher',
      name: doc.name || undefined,
      __islocal: doc.name ? 0 : 1,
      company: doc.company,
      distribute_charges_based_on: voucherMethod.value,
      posting_date: doc.posting_date,
      naming_series: doc.naming_series || 'MAT-LCV-.YYYY.-',
      ...(doc.modified && { modified: doc.modified }),
      ...(doc.creation && { creation: doc.creation }),
      purchase_receipts: validReceipts.map(r => ({
        name: r.name,
        receipt_document_type: r.receipt_document_type,
        receipt_document: r.receipt_document,
        supplier: r.supplier,
        posting_date: r.posting_date,
        grand_total: r.grand_total
      })),
      taxes: doc.taxes
        .filter(t => t.expense_account)
        .map(t => ({
          name: t.name,
          expense_account: t.expense_account,
          description: t.description,
          amount: t.amount,
          base_amount: t.amount,
          custom_distribute_by: t.custom_distribute_by
        })),
      items: []
    }

    const res = await frappePost('run_doc_method', {
      method: 'get_items_from_purchase_receipts',
      docs: JSON.stringify(payloadDoc)
    })

    if (res.docs && res.docs.length > 0) {
      const updated = res.docs[0]
      const billingCostCenter = getBillingCostCenter()
      doc.items = (updated.items || []).map(item => ({
        ...item,
        manual_charge: 0,
        cost_center: billingCostCenter || item.cost_center
      }))
      distributeCharges()
      successMsg.value = 'Receipt items loaded successfully.'
    } else {
      errorMsg.value = 'Failed to fetch items. Verify the linked vouchers are submitted.'
    }
  } catch (err) {
    errorMsg.value = 'Fetch items failed: ' + err.message
  } finally {
    isFetchingItems.value = false
  }
}

// --- REAL-TIME CHARGES DISTRIBUTION ---
// Qty / Amount share of each item, summed over the charge rows that are not manual
function autoShares() {
  const shares = doc.items.map(() => 0)
  if (!shares.length) return shares
  for (const tax of doc.taxes) {
    const amount = Number(tax.amount || 0)
    if (!amount || tax.custom_distribute_by === MANUAL) continue
    const field = tax.custom_distribute_by === 'Amount' ? 'amount' : 'qty'
    const base = doc.items.reduce((sum, item) => sum + Number(item[field] || 0), 0)
    if (!base) continue
    let given = 0
    doc.items.forEach((item, i) => {
      const share = round2((Number(item[field] || 0) * amount) / base)
      shares[i] += share
      given += share
    })
    shares[shares.length - 1] += amount - given // rounding difference goes to the last item, as in ERPNext
  }
  return shares
}

function distributeCharges() {
  if (isReadOnly.value) return
  const shares = autoShares()
  doc.items.forEach((item, i) => {
    item.applicable_charges = round2(shares[i] + Number(item.manual_charge || 0))
  })
}

// Only the combined charge per item is stored, so the typed part is what the Qty / Amount rows do not explain
function restoreDistribution() {
  doc.taxes.forEach(t => {
    // Vouchers made before the column, or outside this page, have only the voucher-level method
    if (!t.custom_distribute_by) t.custom_distribute_by = doc.distribute_charges_based_on || 'Qty'
  })
  const shares = hasManual.value ? autoShares() : []
  doc.items.forEach((item, i) => {
    item.manual_charge = hasManual.value ? round2(Number(item.applicable_charges || 0) - shares[i]) : 0
  })
}

// Typed charges start at zero when a row becomes the only manual one, and go when none is left
function onDistributeByPicked(row) {
  const otherManual = doc.taxes.some(t => t !== row && t.custom_distribute_by === MANUAL)
  if (!otherManual) {
    doc.items.forEach(item => {
      item.manual_charge = 0
    })
  }
  distributeCharges()
}

// --- ITEM VALUATION (OLD / NEW) ---
// Keyed by the bill's item row. valuation_rate there already includes every submitted voucher.
const billRows = ref({})
let billRowsRequest = 0

async function loadBillRows() {
  const request = ++billRowsRequest
  billRows.value = {}
  const bills = {}
  for (const item of doc.items) {
    if (!item.purchase_receipt_item) continue
    ;(bills[item.receipt_document_type] ||= new Set()).add(item.receipt_document)
  }
  const voucher = { name: doc.name, creation: doc.creation, submitted: doc.docstatus === 1 }
  const rows = {}
  try {
    for (const [doctype, names] of Object.entries(bills)) {
      const list = await frappeGet('frappe.client.get_list', {
        doctype: `${doctype} Item`,
        parent: doctype,
        filters: { parent: ['in', [...names]] },
        fields: ['name', 'qty', 'conversion_factor', 'uom', 'stock_uom', 'valuation_rate', 'landed_cost_voucher_amount'],
        limit_page_length: 0
      })
      for (const row of list || []) rows[row.name] = { ...row, earlier: 0 }

      // A submitted voucher's old rate must count only the vouchers made before it
      if (!voucher.submitted) continue
      const charges = await frappeGet('frappe.client.get_list', {
        doctype: 'Landed Cost Item',
        parent: 'Landed Cost Voucher',
        filters: {
          docstatus: 1,
          receipt_document_type: doctype,
          receipt_document: ['in', [...names]],
          parent: ['!=', voucher.name],
          creation: ['<', voucher.creation]
        },
        fields: ['purchase_receipt_item', 'applicable_charges'],
        limit_page_length: 0
      })
      for (const c of charges || []) {
        if (rows[c.purchase_receipt_item]) rows[c.purchase_receipt_item].earlier += Number(c.applicable_charges || 0)
      }
    }
    if (request === billRowsRequest) billRows.value = rows
  } catch (err) {
    console.warn('Failed to load item valuation rates:', err)
  }
}

watch(
  () => [doc.name, doc.docstatus, ...doc.items.map(i => i.purchase_receipt_item)].join('|'),
  loadBillRows
)

function itemValuation(item) {
  const row = billRows.value[item.purchase_receipt_item]
  const stockQty = row ? Number(row.qty || 0) * Number(row.conversion_factor || 1) : 0
  if (!stockQty) return { old: null, new: null }
  let old = Number(row.valuation_rate || 0)
  if (doc.docstatus === 1) old += (row.earlier - Number(row.landed_cost_voucher_amount || 0)) / stockQty
  return { old, new: old + Number(item.applicable_charges || 0) / stockQty }
}

// Valuation is per stock unit; name it only when the bill was entered in another unit
function valuationUnit(item) {
  const row = billRows.value[item.purchase_receipt_item]
  return row && Number(row.conversion_factor || 1) !== 1 ? row.stock_uom : ''
}

// --- DOC WORKFLOWS ---
async function handleSave() {
  if (!doc.company) {
    errorMsg.value = 'Company is required.'
    return
  }
  const validReceipts = doc.purchase_receipts.filter(r => r.receipt_document)
  if (!validReceipts.length) {
    errorMsg.value = 'Please add at least one Purchase Receipt or Invoice.'
    return
  }

  isSaving.value = true
  errorMsg.value = ''
  successMsg.value = ''
  try {
    const payload = {
      doctype: 'Landed Cost Voucher',
      company: doc.company,
      posting_date: doc.posting_date,
      distribute_charges_based_on: voucherMethod.value,
      naming_series: doc.naming_series || 'MAT-LCV-.YYYY.-',
      ...(doc.owner && { owner: doc.owner }),
      ...(doc.modified && { modified: doc.modified }),
      ...(doc.creation && { creation: doc.creation }),
      purchase_receipts: validReceipts.map(r => ({
        name: r.name,
        receipt_document_type: r.receipt_document_type,
        receipt_document: r.receipt_document,
        supplier: r.supplier,
        posting_date: r.posting_date,
        grand_total: r.grand_total
      })),
      taxes: doc.taxes
        .filter(t => t.expense_account)
        .map(t => ({
          name: t.name,
          expense_account: t.expense_account,
          description: t.description,
          amount: t.amount,
          base_amount: t.amount,
          custom_distribute_by: t.custom_distribute_by
        })),
      items: doc.items.map(i => ({
        name: i.name,
        item_code: i.item_code,
        description: i.description,
        receipt_document_type: i.receipt_document_type,
        receipt_document: i.receipt_document,
        qty: i.qty,
        rate: i.rate,
        amount: i.amount,
        applicable_charges: Number(i.applicable_charges || 0),
        purchase_receipt_item: i.purchase_receipt_item,
        stock_entry_item: i.stock_entry_item,
        cost_center: getBillingCostCenter() || i.cost_center
      }))
    }

    let res
    if (isNew.value) {
      res = await frappePost('frappe.client.insert', { doc: payload })
      successMsg.value = `${res.name} saved successfully.`
    } else {
      payload.name = doc.name
      res = await frappePost('frappe.client.save', { doc: payload })
      successMsg.value = `${res.name} updated successfully.`
    }

    Object.assign(doc, res)
    restoreDistribution()
    await loadVouchersList()
    return true
  } catch (err) {
    errorMsg.value = 'Save failed: ' + err.message
    return false
  } finally {
    isSaving.value = false
  }
}

async function handleSaveAndSubmit() {
  successMsg.value = ''
  // Rows without an account are not saved, so their amount would silently go missing
  const noAccount = doc.taxes.findIndex(t => Number(t.amount || 0) && !t.expense_account)
  if (noAccount !== -1) {
    errorMsg.value = `Charge row ${noAccount + 1}: select an Expense Account.`
    return
  }
  // ERPNext rejects a mismatch only on submit, which would leave a saved draft behind
  if (voucherMethod.value === MANUAL && unallocatedCharges.value !== 0) {
    errorMsg.value = `Allocated charges (${fmtCurrency(allocatedCharges.value)}) must equal total landed cost (${fmtCurrency(doc.total_taxes_and_charges)}). Remaining: ${fmtCurrency(unallocatedCharges.value)}`
    return
  }
  const saved = await handleSave()
  if (!saved) return
  await handleSubmit()
}

async function handleSubmit() {
  if (isNew.value || !doc.name) return
  isSubmitting.value = true
  errorMsg.value = ''
  successMsg.value = ''
  try {
    const payload = {
      doctype: 'Landed Cost Voucher',
      name: doc.name,
      docstatus: doc.docstatus,
      company: doc.company,
      posting_date: doc.posting_date,
      distribute_charges_based_on: voucherMethod.value,
      total_taxes_and_charges: doc.total_taxes_and_charges,
      total_vendor_invoices_cost: doc.total_vendor_invoices_cost,
      vendor_invoices: doc.vendor_invoices || [],
      naming_series: doc.naming_series || 'MAT-LCV-.YYYY.-',
      ...(doc.owner && { owner: doc.owner }),
      ...(doc.modified && { modified: doc.modified }),
      ...(doc.creation && { creation: doc.creation }),
      purchase_receipts: doc.purchase_receipts
        .filter(r => r.receipt_document)
        .map(r => ({
          name: r.name,
          receipt_document_type: r.receipt_document_type,
          receipt_document: r.receipt_document,
          supplier: r.supplier,
          posting_date: r.posting_date,
          grand_total: r.grand_total
        })),
      taxes: doc.taxes
        .filter(t => t.expense_account)
        .map(t => ({
          name: t.name,
          expense_account: t.expense_account,
          description: t.description,
          amount: t.amount,
          base_amount: t.amount,
          custom_distribute_by: t.custom_distribute_by
        })),
      items: doc.items.map(i => ({
        name: i.name,
        item_code: i.item_code,
        description: i.description,
        receipt_document_type: i.receipt_document_type,
        receipt_document: i.receipt_document,
        qty: i.qty,
        rate: i.rate,
        amount: i.amount,
        applicable_charges: Number(i.applicable_charges || 0),
        purchase_receipt_item: i.purchase_receipt_item,
        stock_entry_item: i.stock_entry_item,
        cost_center: getBillingCostCenter() || i.cost_center
      }))
    }
    const res = await frappePost('frappe.client.submit', { doc: payload })
    successMsg.value = `${res.name} submitted successfully.`
    Object.assign(doc, res)
    restoreDistribution()
    await loadVouchersList()
  } catch (err) {
    errorMsg.value = 'Submission failed: ' + err.message
  } finally {
    isSubmitting.value = false
  }
}

async function handleCancel() {
  if (!doc.name) return
  isCancelling.value = true
  errorMsg.value = ''
  successMsg.value = ''
  try {
    const res = await frappePost('frappe.client.cancel', {
      doctype: 'Landed Cost Voucher',
      name: doc.name
    })
    successMsg.value = `${doc.name} cancelled successfully.`
    Object.assign(doc, res)
    restoreDistribution()
    await loadVouchersList()
  } catch (err) {
    errorMsg.value = 'Cancellation failed: ' + err.message
  } finally {
    isCancelling.value = false
  }
}

async function handleDelete() {
  if (!doc.name) return
  if (!confirm('Are you sure you want to delete this Landed Cost Voucher?')) return
  isDeleting.value = true
  errorMsg.value = ''
  successMsg.value = ''
  try {
    await frappePost('frappe.client.delete', {
      doctype: 'Landed Cost Voucher',
      name: doc.name
    })
    await initNewDoc()
    successMsg.value = 'Document deleted successfully.'
    await loadVouchersList()
  } catch (err) {
    errorMsg.value = 'Deletion failed: ' + err.message
  } finally {
    isDeleting.value = false
  }
}

// --- MOUNTED ---
onMounted(async () => {
  if (isPrelinked.value) {
    await Promise.all([initNewDoc(), loadVouchersList()])
    return
  }
  doc.company = wb_company.value
  await loadVouchersList()
  focusFirstInput()
})
</script>

<style scoped>
.custom-scrollbar::-webkit-scrollbar {
  width: 5px;
  height: 5px;
}
.custom-scrollbar::-webkit-scrollbar-track {
  background: transparent;
}
.custom-scrollbar::-webkit-scrollbar-thumb {
  background: #475569;
  border-radius: 10px;
}
.custom-scrollbar::-webkit-scrollbar-thumb:hover {
  background: #64748b;
}
</style>
