<template>
  <div class="bg-[var(--color-bg)] overflow-hidden" :class="posMode ? 'h-full' : 'h-screen'">
    <Item_Invoice_Template
      ref="invoiceTemplateRef"
      title="SALES INVOICE"
      title-bar-color="#b2dfb0"
      :show-sidebar="!isSubwindow"
      :entry-idle="entryIdle"
      @start-entry="showSeriesModal = true"
      sidebar-tiles
      :show-back-button="!isSubwindow"
      :doc-number="displayedDocNumber"
      :party-id="customerId"
      :party-name="customerName"
      :party-details="customerDetails"
      :party-address="customerAddress"
      :party-mobile="customerMobile"
      :party-gstin="customerGstin"
      :party-balance="customerBalance"
      :party-last-inv-date="customerLastInvDate"
      :party-modifier="customerModifier"
      v-model:ignore-modifier="ignoreModifier"
      @party-refreshed="handlePartyRefreshed"
      show-reprice-button
      @reprice-prices="applyCustomerPricingToRows"
      :doc-date="invoiceDate"
      :items="items"
      :show-batch-column="showBatchColumn"
      :selected-row-index="selectedRowIdx"
      :subtotal="subtotal"
      :item-discount-total="itemDiscountTotal"
      :round-off="roundOff"
      :total-tax="totalTax"
      :total-amount="totalAmount"
      :price-list="priceList"
      :tax-template="taxTemplate"
      :is-inclusive-tax="isInclusiveTax"
      :is-return="isReturn"
      :warehouse="warehouse"
      doctype="Sales Invoice"
      :cost-center="costCenter"
      :income-account="incomeAccount"
      :sidebar-date="sidebarDate"
      allow-all-dates
      drafts-first
      @update:sidebarDate="sidebarDate = $event"
      :sidebar-items="recentInvoices"
      :selected-sidebar-item-name="isSaved ? invoiceNo : ''"
      :focus-selected-sidebar-item="false"
      :sidebar-search="sidebarSearch"
      :sidebar-series="sidebarSeries"
      :available-series="availableSeries"
      :draft-only="draftOnly"
      :sidebar-loading="sidebarLoading"
      :save-button-text="saveButtonText"
      :is-read-only="isReadOnly"
      :posting-time="postingTime"
      show-mop
      v-model:mop="mop"
      @mop-enter="focusBarcodeInput"
      @sidebar-date-change="handleSidebarDateChange"
      @doc-date-change="handleDocDateChange"
      @update:sidebarSearch="sidebarSearch = $event"
      @update:sidebarSeries="sidebarSeries = $event"
      @toggle-draft-only="draftOnly = !draftOnly"
      @select-sidebar-item="handleSelectSidebarItem"
      @sidebar-right="posMode && emit('focus-payment')"
      v-model:freight-entry="freightEntry"
      :freight-amt="freightAmt"
      v-model:packing-entry="packingEntry"
      :packing-amt="packingAmt"
      v-model:loading-entry="loadingEntry"
      :loading-amt="loadingAmt"
      loading-label="Tax Collected"
      v-model:other-entry="otherEntry"
      :other-amt="otherAmt"
      v-model:discount-pct="discountPct"
      v-model:discount-direct-amt="discountDirectAmt"
      :discount-amt="discountAmt"
      :discount-loss-rows="discountLossRows"
      @back="goBack"
      @save="handleSave"
      @print="handlePrint"
      @discount-pct-keydown="handleDiscountPctKeydown"
      @discount-amt-keydown="handleDiscountAmtKeydown"
      @other-entry-enter="saveBtnRef?.focus()"
      @cancel="handleCancel"
      @party-click="customerInitialQuery = ''; showCustomerModal = true"
      @series-triple-click="handleSeriesTripleClick"
      @doc-number-triple-click="handleSeriesTripleClick"
    >
      <!-- Custom slots for additional logic if needed -->
      <template #doc-number-extra>
        <div
          v-if="mirroredInvoice"
          class="flex items-center gap-1 text-xs font-mono font-bold text-emerald-600 dark:text-emerald-400 bg-emerald-500/10 border border-emerald-500/30 rounded px-1.5 py-0.5"
          title="Mirrored Invoice"
        >
          <span>M:</span>
          <span>{{ mirroredInvoice }}</span>
        </div>
        <div v-if="customInvoiceNo" class="flex items-center gap-1.5 ml-2">
          <span
            class="rounded bg-amber-500/20 text-amber-700 dark:text-amber-300 border border-amber-500/40 px-2 py-0.5 text-xs font-black tracking-widest uppercase cursor-pointer hover:bg-amber-500/30 transition-colors shadow-sm"
            title="Custom Invoice Number (Click to edit)"
            @click.stop="showCustomInvoiceModal = true"
          >
            CUSTOM
          </span>
          <button
            type="button"
            @click.stop="customInvoiceNo = ''"
            class="rounded-full bg-red-500/10 hover:bg-red-500/20 text-red-600 dark:text-red-400 p-0.5 text-xs font-bold leading-none transition-colors"
            title="Remove custom number and revert to auto-sequence"
          >
            <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="6" x2="6" y2="18"></line><line x1="6" y1="6" x2="18" y2="18"></line></svg>
          </button>
        </div>
      </template>

      <template #header-right>
        <div class="flex items-center gap-4">
          <div
            v-if="mirroredInvoice"
            class="flex items-center gap-1.5 rounded-lg border border-emerald-500/30 bg-emerald-500/15 px-3 py-1 font-mono text-xs font-bold text-emerald-600 dark:text-emerald-400 shadow-sm"
          >
            <span class="text-[10px] uppercase tracking-wider text-[var(--color-text-muted)] font-sans">Mirrored:</span>
            <a
              :href="`/app/sales-invoice/${encodeURIComponent(mirroredInvoice)}`"
              target="_blank"
              rel="noopener noreferrer"
              title="Open mirrored invoice in ERPNext"
              class="hover:underline text-[var(--color-text)] font-mono text-sm font-bold"
            >
              {{ mirroredInvoice }}
            </a>
          </div>
          <!-- Same-company billing (wb-company = AE alternative company): Multi Edit drops rows by GST / tax rate -->
          <button
            v-if="showTaxCleanup"
            type="button"
            data-testid="multi-edit-open"
            class="flex items-center gap-2 shrink-0 rounded border border-black/20 bg-black/5 px-3 py-1 text-xs font-bold uppercase tracking-widest text-black/60 transition-all hover:bg-black/10 active:scale-95"
            title="Remove rows by GST status or tax rate"
            @click="showMultiEdit = true"
          >
            <span>🧹</span> Multi Edit
          </button>
          <!-- Mirrors the Sale Return checkbox in the details panel — same isReturn ref -->
          <label
            class="flex items-center gap-2 shrink-0 select-none rounded border px-3 py-1 transition-all"
            :class="[
              isReturn
                ? 'bg-[var(--color-danger)]/15 text-[var(--color-danger)] border-[var(--color-danger)] shadow'
                : 'bg-black/5 text-black/60 border-black/20 hover:bg-black/10',
              isReadOnly ? 'cursor-default opacity-60' : 'cursor-pointer'
            ]"
          >
            <input
              type="checkbox"
              v-model="isReturn"
              :disabled="isReadOnly"
              class="h-5 w-5 rounded accent-[var(--color-danger)] disabled:opacity-50"
            />
            <span class="text-xs font-bold uppercase tracking-widest">Sale Return</span>
          </label>
          <div v-if="ewaybill" class="flex items-center gap-2 bg-[var(--color-info)]/10 text-[var(--color-info)] border border-[var(--color-info)]/30 rounded-xl px-4 py-1.5 font-mono text-2xl shrink-0 font-bold">
            E-Way Bill: {{ ewaybill }} ({{ ewaybillStatus }})
          </div>
          <div v-else-if="ewaybillStatus === 'Cancelled'" class="flex items-center gap-2 bg-[var(--color-danger)]/10 text-[var(--color-danger)]/80 border border-[var(--color-danger)]/30 rounded-xl px-4 py-1.5 font-mono text-2xl shrink-0 font-bold">
            E-Way Bill: Cancelled
          </div>
          <button
            v-if="canAccessTile('cashier')"
            @click="router.push('/cashier')"
            class="flex items-center gap-2 rounded bg-[var(--color-highlight)] px-3 py-1 text-xs font-bold uppercase tracking-widest text-[var(--color-text-on-highlight)] transition-all hover:bg-[var(--color-highlight)]/80 active:scale-95 shadow-lg"
          >
            <span>🏧</span> Cashier Desk
          </button>
          <button
            v-if="customerId"
            @click="showHistoryModal = true"
            class="flex items-center gap-2 rounded bg-[var(--color-highlight)] px-3 py-1 text-xs font-bold uppercase tracking-widest text-[var(--color-text-on-highlight)] transition-all hover:bg-[var(--color-highlight)]/80 active:scale-95 shadow-lg"
          >
            <span>📜</span> History
          </button>
          <!-- Default for the Customer History button in Quick Search; lasts for this invoice only -->
          <button
            v-if="customerId && !isReadOnly"
            type="button"
            data-testid="history-items-only"
            @mousedown.prevent
            @click="historyItemsOnly = !historyItemsOnly"
            role="switch"
            :aria-checked="historyItemsOnly"
            aria-label="Quick Search: only items this customer bought before"
            :title="historyItemsOnly ? 'Quick Search shows only items this customer bought before (click to show all)' : 'Quick Search: show only items this customer bought before'"
            class="flex shrink-0 items-center gap-1.5 text-black/60"
          >
            <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polygon points="22 3 2 3 10 12.46 10 19 14 21 14 12.46 22 3"></polygon></svg>
            <span
              class="relative h-6 w-11 rounded-full border transition-colors"
              :class="historyItemsOnly ? 'border-[var(--color-success)] bg-[var(--color-success)]' : 'border-black/30 bg-black/20'"
            >
              <span
                class="absolute left-0.5 top-0.5 h-[18px] w-[18px] rounded-full bg-white shadow transition-transform"
                :class="historyItemsOnly ? 'translate-x-5' : 'translate-x-0'"
              ></span>
            </span>
          </button>
        </div>
      </template>

      <template #row="{ item, index, formatQty }">
        <tr
          data-testid="item-row"
          :data-item-code="item.item_code"
          :data-free="item._is_free ? '1' : '0'"
          :data-deleted="item.deleted ? '1' : '0'"
          :ref="el => { if (el) rowRefs[index] = el }"
          :tabindex="isReadOnly && !isViewing ? -1 : 0"
          class="border-b border-[var(--color-border)] outline-none cursor-pointer transition-all"
          :class="{
            'bg-[var(--color-focus)] border-l-2 border-l-[var(--color-focus)] font-bold !text-[var(--color-text-on-focus)]': (!isReadOnly || isViewing) && (selectedRowIdx === index || editingRowIdx === index) && !item.deleted && !item._is_free,
            'below-valuation-row': isBelowValuation(item),
            'discount-rule-row': (item._rule_discount != null || item._is_free) && !item.deleted && !isBelowValuation(item),
            'opacity-40 bg-[var(--color-danger)]/10 grayscale-[0.5]': item.deleted,
            'hover:bg-[var(--color-surface-raised)]/50': !isReadOnly && selectedRowIdx !== index && editingRowIdx !== index && !item.deleted
          }"
          @focus="(!isReadOnly || isViewing) && (selectedRowIdx = index)"
          @keydown="isViewing ? handleViewRowKeydown($event, index) : (!isReadOnly && handleRowKeydown($event, index))"
          @focusout="isViewing && handleViewRowFocusOut($event)"
        >
          <td
            class="px-2 py-1 border-r border-[var(--color-border)] text-3xl font-mono text-center relative"
            :class="itemGstStatus[item.item_code] === true
              ? 'bg-emerald-700 text-stone-100'
              : itemGstStatus[item.item_code] === false
                ? 'bg-gray-600 text-stone-100'
                : selectedRowIdx === index && !item.deleted ? 'text-black' : 'text-[var(--color-text-muted)]'"
            :title="itemGstStatus[item.item_code] == null ? 'GST status unavailable' : itemGstStatus[item.item_code] ? 'GST Item' : 'Non-GST Item'"
          >
            <span v-if="item._cp_applied" class="absolute left-0 inset-y-0 w-[3px] bg-[var(--color-info)] rounded-r"></span>
            <span v-if="item.deleted" class="text-[10px] bg-[var(--color-danger)] text-[var(--color-text-on-highlight)] px-1 rounded block uppercase font-bold leading-tight mb-1">Deleted</span>
            {{ index + 1 }}
          </td>

          <!-- item_code -->
          <td class="p-0 border-r border-[var(--color-border)]">
            <input v-if="editingRowIdx === index && editingField === 'code'"
              ref="editCodeInput"
              data-testid="row-code-input"
              v-model="item.item_code"
              class="w-full bg-white/10 px-2 py-1 text-4xl font-mono text-[var(--color-text)] outline-none focus:bg-[var(--color-focus)] focus:text-[var(--color-text-on-focus)]"
              @focus="e => e.target.select()"
              @input="onEditCodeInput(index)"
              @keydown="onEditCodeKeydown($event, index)"
            />
            <span v-else data-testid="row-code" class="block px-2 py-1 text-4xl font-mono" :class="selectedRowIdx === index && !item.deleted ? '!text-[var(--color-text-on-focus)]' : 'text-[var(--color-highlight)]'">{{ item.item_code }}</span>
          </td>

          <td class="px-2 py-1 border-r border-[var(--color-border)] text-4xl font-medium" :class="selectedRowIdx === index && !item.deleted && !item._is_free ? '!text-[var(--color-text-on-focus)]' : 'text-[var(--color-text)]'">
            {{ item.item_name }}
            <span v-if="item._is_free" class="ml-1 rounded bg-[var(--color-success)] text-[var(--color-text-on-highlight)] px-1.5 text-[20px] font-bold uppercase leading-tight">Free</span>
            <span
              v-if="item._is_free && freeRowRule(item)"
              class="ml-1 rounded border border-[var(--color-success)]/60 px-1.5 text-[20px] font-bold uppercase leading-tight text-[var(--color-success)]"
              :title="freeRowRule(item)"
            >{{ freeRowRule(item) }}</span>
          </td>

          <td v-if="showBatchColumn" class="px-2 py-1 border-r border-[var(--color-border)] whitespace-nowrap">
            <button
              v-if="!item.deleted && !item._is_free && (item.batch_no || itemHasBatch(item.item_code))"
              type="button"
              :disabled="isReadOnly"
              @click.stop="openBatchView({ type: 'row', index })"
              class="rounded px-2 text-3xl font-mono font-bold disabled:cursor-default"
              :class="item.batch_no ? 'bg-[var(--color-info)]/20 text-[var(--color-info)]' : 'bg-[var(--color-warning)]/20 text-[var(--color-warning)]'"
              :title="item.batch_no ? (isReadOnly ? 'Batch' : 'Change batch') : 'No batch: oldest stock is picked on submit'"
            >{{ item.batch_no || 'Auto' }}</button>
          </td>

          <!-- qty -->
          <td class="p-0 border-r border-[var(--color-border)]">
            <input v-if="editingRowIdx === index && editingField === 'qty'"
              ref="editQtyInput"
              v-model.number="item.qty"
              type="number"
              step="0.001"
              class="w-full bg-white/10 px-2 py-1 text-6xl font-mono text-[var(--color-text)] outline-none text-right focus:bg-[var(--color-focus)] focus:text-[var(--color-text-on-focus)] [appearance:textfield] [&::-webkit-outer-spin-button]:appearance-none [&::-webkit-inner-spin-button]:appearance-none"
              @keydown="onEditQtyKeydown($event, index)"
            />
            <span v-else data-testid="row-qty" class="block px-2 py-1 text-6xl font-mono text-right tabular-nums" :class="selectedRowIdx === index && !item.deleted ? '!text-[var(--color-text-on-focus)]' : 'text-[var(--color-text)]'">{{ formatQty(item.qty, item.uom) }}</span>
          </td>

          <td class="p-0 border-r border-[var(--color-border)]">
            <UomPicker v-if="editingRowIdx === index && editingField === 'uom'"
              ref="editUomPicker"
              data-testid="row-uom-picker"
              :model-value="item.uom"
              :item-code="item.item_code"
              :uoms="getItemUoms(item.item_code)"
              horizontal-nav
              hide-arrows
              @update:model-value="u => onUomChange(index, u)"
              @confirm="focusEditField('qty', index)"
              @cancel="exitEditMode(index, true)"
              @left="focusEditField('qty', index)"
              @right="focusEditField('rate', index)"
            />
            <span v-else class="block px-2 py-1 text-3xl whitespace-nowrap" :class="selectedRowIdx === index && !item.deleted ? '!text-[var(--color-text-on-focus)]' : 'text-[var(--color-text-muted)]'">{{ uomLabel(item.item_code, item.uom || 'Nos') }}</span>
          </td>

          <!-- rate -->
          <td class="p-0 border-r border-[var(--color-border)]">
            <input v-if="editingRowIdx === index && editingField === 'rate'"
              ref="editRateInput"
              v-model.number="item.rate"
              data-testid="row-rate-input"
              type="number" min="0" step="0.01"
              class="w-full bg-white/10 px-2 py-1 text-5xl font-mono text-[var(--color-text)] outline-none text-right focus:bg-[var(--color-focus)] focus:text-[var(--color-text-on-focus)] [appearance:textfield] [&::-webkit-outer-spin-button]:appearance-none [&::-webkit-inner-spin-button]:appearance-none"
              @keydown="onEditRateKeydown($event, index)"
            />
            <span v-else data-testid="row-rate" class="block px-2 py-1 text-5xl font-mono text-right tabular-nums" :class="selectedRowIdx === index && !item.deleted ? '!text-[var(--color-text-on-focus)]' : 'text-[var(--color-text)]'">{{ format2p(item.rate) }}</span>
          </td>

          <!-- disc % -->
          <td class="p-0 border-r border-[var(--color-border)]">
            <input v-if="editingRowIdx === index && editingField === 'disc'"
              ref="editDiscInput"
              v-model.number="item.discount"
              type="number" min="0" max="100" step="0.5"
              class="w-full bg-white/10 px-2 py-1 text-4xl font-mono text-[var(--color-text)] outline-none text-right focus:bg-[var(--color-focus)] focus:text-[var(--color-text-on-focus)] [appearance:textfield] [&::-webkit-outer-spin-button]:appearance-none [&::-webkit-inner-spin-button]:appearance-none"
              @keydown="onEditDiscKeydown($event, index)"
            />
            <span v-else data-testid="row-disc" class="block px-2 py-1 text-4xl font-mono text-right" :class="selectedRowIdx === index && !item.deleted ? '!text-[var(--color-text-on-focus)]' : 'text-[var(--color-warning)]'">{{ format2p(item.discount) }}</span>
          </td>

          <td data-testid="row-net-rate" class="px-2 py-1 border-r border-[var(--color-border)] text-4xl font-mono text-right tabular-nums" :class="selectedRowIdx === index && !item.deleted ? '!text-[var(--color-text-on-focus)]' : 'text-[var(--color-warning)]/80'">
            {{ format2p((item.rate || 0) * (1 - getDiscPrecision(item.discount) / 100)) }}
          </td>
          <td data-testid="row-tax" class="px-2 py-1 border-r border-[var(--color-border)] text-4xl font-mono text-right tabular-nums" :class="selectedRowIdx === index && !item.deleted ? '!text-[var(--color-text-on-focus)]' : 'text-[var(--color-text-muted)]'">
            {{ format2p(isExempted ? 0 : (item.tax_rate ?? 0)) }}
          </td>
          <td data-testid="row-amount" class="px-2 py-1 border-r border-[var(--color-border)] text-5xl font-mono text-right tabular-nums" :class="selectedRowIdx === index && !item.deleted ? '!text-[var(--color-text-on-focus)]' : 'text-[var(--color-text)]'">{{ format2p(item.amount) }}</td>
          <td class="px-2 py-1 text-center">
            <button
              :disabled="isReadOnly"
              :tabindex="isReadOnly ? -1 : 0"
              class="rounded px-1 py-0.5"
              :class="isReadOnly
                ? 'text-[var(--color-text-muted)]/40 cursor-not-allowed'
                : ['hover:bg-[var(--color-danger)]/20 hover:text-[var(--color-danger)]', item.deleted ? 'text-[var(--color-danger)] hover:text-[var(--color-danger)] font-bold' : (selectedRowIdx === index ? 'text-[var(--color-text)]/60 hover:text-[var(--color-danger)]' : 'text-[var(--color-text-muted)]')]"
              @click.stop="!isReadOnly && (selectedRowIdx = index, deleteItem(index))"
            >
              {{ item.deleted ? 'Undo' : '×' }}
            </button>
          </td>
        </tr>
      </template>

      <template #bottom-left>
        <div class="flex flex-col h-full overflow-hidden">
          <div class="flex-1 overflow-y-auto px-4 pb-4 pt-2 scrollbar-none">
            <template v-if="isSubmitted">
              <div class="mb-1 text-[var(--color-text-muted)] text-xs font-bold uppercase tracking-wider">Linked Payments:</div>
              <div v-if="!linkedPayments.length" class="text-sm text-[var(--color-text-muted)] italic mb-4">
                No linked payments found.
              </div>
              <div v-else class="max-h-[160px] overflow-y-auto mb-4 custom-scrollbar">
                <table class="w-full text-left text-2xl border-collapse">
                  <thead class="sticky top-0 bg-[var(--color-bg)] z-10">
                    <tr class="text-[var(--color-text-muted)] border-b border-[var(--color-border)]/50">
                      <th class="py-1 pr-1 font-bold">Date</th>
                      <th class="py-1 px-1 font-bold">Account</th>
                      <th class="py-1 pl-1 text-right font-bold">Amount</th>
                    </tr>
                  </thead>
                  <tbody class="divide-y divide-[var(--color-border)]/30">
                    <tr v-for="p in linkedPayments" :key="p.name" class="text-[var(--color-text)]">
                      <td class="py-1.5 pr-1 font-mono leading-none whitespace-nowrap">{{ formatDateShort(p.posting_date) }}</td>
                      <td class="py-1.5 px-1 leading-none whitespace-nowrap">
                        {{ p.account ? p.account.split(' - ')[0] : '-' }}
                      </td>
                      <td class="py-1.5 pl-1 text-right font-mono leading-none font-bold text-[var(--color-success)]">{{ format(p.amount) }}</td>
                    </tr>
                  </tbody>
                </table>
              </div>

              <!-- custom_remarks, loaded with the invoice. Hidden entirely when blank so
                   the pane keeps its height for the payments table. -->
              <template v-if="customAddress.remarks">
                <div class="mb-1 text-[var(--color-text-muted)] text-xs font-bold uppercase tracking-wider">Remarks:</div>
                <div class="mb-4 whitespace-pre-wrap break-words rounded border border-[var(--color-border)]/50 bg-[var(--color-surface)] px-2 py-1.5 text-xl leading-snug text-[var(--color-text)]">
                  {{ customAddress.remarks }}
                </div>
              </template>
            </template>
            <template v-else>
              <div v-if="selectedRowIdx === -1 && !pendingItem" class="text-sm text-[var(--color-text-muted)] italic">
                Scan an item or select a row to see history.
              </div>
              <div v-else-if="historyLoading" class="text-sm text-[var(--color-info)] animate-pulse">
                Fetching history...
              </div>
              <div v-else-if="!selectedItemHistory.length" class="text-sm text-[var(--color-text-muted)] italic">
                No previous history found for this customer.
              </div>
              <div v-else class="max-h-[110px] overflow-y-auto mb-4 custom-scrollbar">
                <table class="w-full text-left text-lg border-collapse">
                  <thead class="sticky top-0 bg-[var(--color-bg)] z-10">
                    <tr class="text-[var(--color-text-muted)] border-b border-[var(--color-border)]/50">
                      <th class="py-0.5 pr-1 font-bold">Bill</th>
                      <th class="py-0.5 px-1 font-bold">Date</th>
                      <th class="py-0.5 px-1 text-right font-bold">Qty</th>
                      <th class="py-0.5 px-1 text-right font-bold">Rate</th>
                      <th class="py-0.5 pl-1 text-right font-bold">Disc%</th>
                    </tr>
                  </thead>
                  <tbody class="divide-y divide-[var(--color-border)]/30">
                    <tr v-for="(h, i) in selectedItemHistory.slice(0, 10)" :key="i" class="text-[var(--color-text)]">
                      <td class="py-1 pr-1 font-mono leading-none whitespace-nowrap">{{ h.name }}</td>
                      <td class="py-1 px-1 font-mono leading-none whitespace-nowrap">{{ formatDateShort(h.date) }}</td>
                      <td class="py-1 px-1 text-right font-mono leading-none">{{ fmtQty(h.qty) }}</td>
                      <td class="py-1 px-1 text-right font-mono leading-none font-bold">{{ h.rate.toFixed(precision) }}</td>
                      <td class="py-1 pl-1 text-right font-mono leading-none text-[var(--color-warning)]">{{ h.discount || 0 }}%</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </template>

            <!-- Warehouse Stock -->
            <div v-if="activeItemCode && itemStock.length" class="border-t border-[var(--color-border)] pt-2">
              <div class="mb-1 text-[var(--color-text-muted)] text-xs font-bold uppercase tracking-wider">Available Stock:</div>
              <div v-if="stockLoading" class="text-sm text-[var(--color-info)] animate-pulse">Updating stock...</div>
              <div v-else class="grid grid-cols-2 gap-x-4 gap-y-1">
                <div v-for="s in itemStock" :key="s.warehouse" class="flex justify-between items-center text-lg font-mono leading-none">
                  <span class="text-[var(--color-text-muted)] truncate mr-2">{{ s.warehouse.split(' - ')[0] }}</span>
                  <span :class="s.qty > 0 ? 'text-[var(--color-success)]' : 'text-[var(--color-danger)]'" class="font-bold">{{ fmtQty(s.qty) }}</span>
                </div>
              </div>
            </div>

            <!-- Available Prices -->
            <div v-if="activeItemCode && filteredItemPrices.length" class="border-t border-[var(--color-border)] pt-2 mt-2">
              <div class="mb-1 text-[var(--color-text-muted)] text-xs font-bold uppercase tracking-wider">Available Prices:</div>
              <div v-if="pricesLoading" class="text-sm text-[var(--color-info)] animate-pulse">Updating prices...</div>
              <div v-else class="grid grid-cols-2 gap-x-4 gap-y-1">
                <div v-for="p in filteredItemPrices" :key="p.price_list" class="flex justify-between items-center text-lg font-mono leading-none">
                  <span class="text-[var(--color-text-muted)] truncate mr-2">{{ p.price_list }}</span>
                  <span class="text-[var(--color-highlight)] font-bold tracking-widest">{{ encryptPrice(p.rate) }}</span>
                </div>
              </div>
            </div>
            <div v-else-if="activeItemCode && !historyLoading && !pricesLoading && !filteredItemPrices.length" class="border-t border-[var(--color-border)] pt-2 mt-2 text-sm text-[var(--color-text-muted)] italic">
              No additional price lists available.
            </div>
          </div>
        </div>
      </template>

      <template #bottom-middle>
        <div class="flex flex-col gap-3 p-2 max-h-[300px] overflow-y-auto custom-scrollbar" @keydown="handleModifyPanelKeydown">
          <!-- Export / Import -->
          <div class="flex gap-1">
            <button
              @click="handleExport"
              :disabled="!items.length"
              class="flex-1 rounded border border-[var(--color-border)] bg-[var(--color-surface-raised)] py-1 text-[13px] font-bold uppercase text-[var(--color-text-muted)] hover:bg-[var(--color-midlight)] disabled:opacity-40 disabled:cursor-default transition-colors"
            >Export CSV</button>
            <button
              @click="handleImportClick"
              :disabled="isReadOnly"
              class="flex-1 rounded border border-[var(--color-border)] bg-[var(--color-surface-raised)] py-1 text-[13px] font-bold uppercase text-[var(--color-text-muted)] hover:bg-[var(--color-midlight)] disabled:opacity-40 disabled:cursor-default transition-colors"
            >Import CSV</button>
          </div>

          <!-- Row 1: Price List -->
          <div class="flex flex-col gap-0.5">
            <label class="text-lg font-bold uppercase text-[var(--color-text-muted)]">Price List</label>
            <select
              ref="priceListSelectRef"
              data-testid="price-list-select"
              v-model="priceList"
              :disabled="isReadOnly"
              class="w-full rounded border border-[var(--color-border)] bg-[var(--color-bg)] px-1 py-0.5 text-2xl text-[var(--color-text)] outline-none focus:bg-[var(--color-focus)] focus:text-[var(--color-text-on-focus)] disabled:opacity-50 disabled:cursor-default"
            >
              <option v-for="pl in localPriceLists" :key="pl" :value="pl">{{ pl }}</option>
              <option v-if="!localPriceLists.length" value="Standard Selling">Standard Selling</option>
            </select>
          </div>

          <!-- Row 2: Tax Template -->
          <div class="flex flex-col gap-0.5">
            <label class="text-lg font-bold uppercase text-[var(--color-text-muted)]">Tax Template</label>
            <select
              ref="taxTemplateRef"
              data-testid="tax-template-select"
              v-model="taxTemplate"
              :disabled="isReadOnly"
              class="w-full rounded border border-[var(--color-border)] bg-[var(--color-bg)] px-1 py-0.5 text-2xl text-[var(--color-text)] outline-none focus:bg-[var(--color-focus)] focus:text-[var(--color-text-on-focus)] disabled:opacity-50 disabled:cursor-default"
            >
              <option value="">-- None --</option>
              <option v-for="tax in visibleTaxTemplates" :key="tax" :value="tax">{{ tax }}</option>
            </select>
          </div>

          <!-- 3 Checkboxes -->
          <div class="flex flex-col gap-1.5 py-1 border-y border-[var(--color-border)]/30">
            <label class="flex items-center gap-3 cursor-pointer" :class="isReadOnly ? 'cursor-default' : ''">
              <input ref="inclusiveTaxRef" data-testid="chk-inclusive" type="checkbox" v-model="isInclusiveTax" :disabled="isReadOnly" class="h-6 w-6 rounded border-[var(--color-border)] accent-[var(--color-highlight)] disabled:opacity-50" />
              <span class="text-[var(--color-text-muted)] text-xl font-bold uppercase">Inclusive Tax</span>
            </label>
            <label class="flex items-center gap-3 cursor-pointer" :class="isReadOnly ? 'cursor-default' : ''">
              <input ref="ignoreRuleRef" data-testid="chk-ignore-rule" type="checkbox" v-model="ignoreDiscountRule" :disabled="isReadOnly" class="h-6 w-6 rounded border-[var(--color-border)] accent-[var(--color-warning)] disabled:opacity-50" />
              <span class="text-[var(--color-text-muted)] text-xl font-bold uppercase">Ignore Pricing Rule</span>
            </label>
            <label class="flex items-center gap-3 cursor-pointer" :class="isReadOnly ? 'cursor-default' : ''">
              <input data-testid="chk-return" type="checkbox" v-model="isReturn" :disabled="isReadOnly" class="h-6 w-6 rounded border-[var(--color-border)] accent-[var(--color-danger)] disabled:opacity-50" />
              <span class="text-[var(--color-text-muted)] text-xl font-bold uppercase">Sale Return</span>
            </label>
            <label class="flex items-center gap-3 cursor-pointer" :class="isReadOnly ? 'cursor-default' : ''">
              <input ref="halfTaxDiscountRef" data-testid="chk-half-tax" type="checkbox" v-model="halfTaxDiscount" :disabled="isReadOnly" class="h-6 w-6 rounded border-[var(--color-border)] accent-[var(--color-success)] disabled:opacity-50" />
              <span class="text-[var(--color-text-muted)] text-xl font-bold uppercase">Half Tax Discount</span>
            </label>
          </div>

          <!-- Additional Info -->
          <div class="grid grid-cols-2 gap-2">
            <!-- Warehouse (Readonly) -->
            <div class="flex flex-col gap-0.5">
              <label class="text-lg font-bold uppercase text-[var(--color-text-muted)]">Warehouse</label>
              <input
                :value="warehouse"
                readonly
                class="w-full rounded border border-[var(--color-border)] bg-[var(--color-surface-raised)]/30 px-1 py-0.5 text-2xl text-[var(--color-text-muted)] outline-none cursor-not-allowed"
              />
            </div>

            <!-- Cost Center -->
            <div class="flex flex-col gap-0.5">
              <label class="text-lg font-bold uppercase text-[var(--color-text-muted)]">Cost Center</label>
              <select
                ref="costCenterRef"
                v-model="costCenter"
                disabled
                class="w-full rounded border border-[var(--color-border)] bg-[var(--color-bg)] px-1 py-0.5 text-2xl text-[var(--color-text)] outline-none disabled:opacity-50 disabled:cursor-default"
              >
                <option v-for="cc in localCostCenters" :key="cc" :value="cc">{{ cc }}</option>
                <option v-if="!localCostCenters.length" :value="costCenter">{{ costCenter }}</option>
              </select>
            </div>

            <!-- wb-income-account -->
            <div class="flex flex-col gap-0.5">
              <label class="text-lg font-bold uppercase text-[var(--color-text-muted)]">wb-income-account</label>
              <input
                :value="incomeAccount"
                readonly
                class="w-full rounded border border-[var(--color-border)] bg-[var(--color-surface-raised)]/30 px-1 py-0.5 text-2xl text-[var(--color-text-muted)] outline-none cursor-not-allowed"
              />
            </div>

            <!-- UPI / Card amounts: filled when the bill is settled at the cashier / POS, copied to the alternate-company bill -->
            <div class="flex flex-col gap-0.5">
              <label class="text-lg font-bold uppercase text-[var(--color-text-muted)]">UPI</label>
              <input
                :value="format2p(upiAmount)"
                readonly
                class="w-full rounded border border-[var(--color-border)] bg-[var(--color-surface-raised)]/30 px-1 py-0.5 text-2xl font-mono text-right text-[var(--color-text-muted)] outline-none cursor-not-allowed"
              />
            </div>
            <div class="flex flex-col gap-0.5">
              <label class="text-lg font-bold uppercase text-[var(--color-text-muted)]">Card</label>
              <input
                :value="format2p(cardAmount)"
                readonly
                class="w-full rounded border border-[var(--color-border)] bg-[var(--color-surface-raised)]/30 px-1 py-0.5 text-2xl font-mono text-right text-[var(--color-text-muted)] outline-none cursor-not-allowed"
              />
            </div>
          </div>
        </div>
      </template>

      <template #actions>
        <div class="flex flex-col gap-2 h-full py-2 overflow-y-auto">
          <div class="rounded-xl border border-[var(--color-highlight)]/40 bg-[var(--color-highlight)]/10 p-3.5 shadow-2xl">
            <div class="flex justify-between items-start mb-1">
              <div class="text-lg font-black uppercase tracking-[0.3em] text-[var(--color-highlight)]">Total Amount</div>
              <div class="text-xl font-bold text-[var(--color-text-muted)] tabular-nums">{{ items.length }} items</div>
            </div>
            <div class="flex items-baseline gap-2 font-bold" :class="parseFloat(totalAmount) < 0 ? 'text-[var(--color-danger)]' : 'text-[var(--color-success)]'">
              <span class="text-[9mm] font-black">₹</span>
              <span data-testid="total-amount" class="font-mono text-[15.75mm] font-black leading-none">{{ format2p(totalAmount) }}</span>
            </div>
          </div>
          <div class="flex gap-2">
            <button ref="saveBtnRef" data-testid="btn-save" @click="handleSave" :disabled="submitting || modifying" class="flex-1 rounded py-2.5 text-center text-3xl font-semibold transition-colors uppercase focus:outline-none" :class="submitting || modifying ? 'bg-[var(--color-surface-raised)]/40 text-[var(--color-text-muted)] cursor-not-allowed' : 'text-[var(--color-text-on-highlight)] bg-[var(--color-highlight)] hover:brightness-110 focus:bg-[var(--color-success)]'">{{ saveButtonText }}</button>
            <button @click="handlePrint" :disabled="!isReadOnly" class="flex-1 rounded border py-2.5 text-center text-3xl font-semibold transition-colors" :class="isReadOnly ? 'border-[var(--color-border)] bg-[var(--color-surface-raised)] text-[var(--color-text)] hover:bg-[var(--color-midlight)] cursor-pointer' : 'border-[var(--color-border)]/40 bg-[var(--color-surface)]/30 text-[var(--color-text-muted)] cursor-not-allowed'">Print</button>
          </div>
          <div class="flex gap-2">
            <button data-testid="btn-new" @click="showClearWarning = true" class="flex-1 rounded border border-[var(--color-highlight)]/50 bg-[var(--color-highlight)]/10 py-2.5 text-center text-3xl font-semibold text-[var(--color-highlight)] hover:bg-[var(--color-highlight)]/20 transition-colors">New</button>          </div>
          <button @click="handleBarcodePrint" class="w-full rounded border border-[var(--color-border)] bg-[var(--color-surface-raised)] py-2.5 text-center text-3xl font-semibold text-[var(--color-text)] hover:bg-[var(--color-midlight)] transition-colors">Print Barcode</button>
          <div v-if="isSubmitted && ewayCompanyAllowed && (ewaybill || meetsEwayThreshold)" class="flex gap-2">
            <button v-if="!ewaybill" @click="showEWayBillModal = true" class="flex-1 rounded border border-[var(--color-info)] bg-[var(--color-info)]/20 py-2.5 text-center text-3xl font-semibold text-[var(--color-info)] hover:bg-[var(--color-info)]/30 transition-all uppercase active:scale-95">E-Way Bill</button>
            <button v-else @click="showEWayOptionsModal = true" class="flex-1 rounded border border-[var(--color-info)] bg-[var(--color-info)]/20 py-2.5 text-center text-3xl font-semibold text-[var(--color-info)] hover:bg-[var(--color-info)]/30 transition-all uppercase active:scale-95">E-Way Options</button>
          </div>
        </div>
      </template>

      <template #table-extra-rows>
        <!-- Pending row: qty input after item selected -->
        <template v-if="pendingItem">
          <tr class="border-b border-[var(--color-border)] bg-[var(--color-highlight)]/10">
            <td class="px-2 py-1 border-r border-[var(--color-border)] text-[var(--color-highlight)] text-xl font-mono text-center">+</td>
            <td class="px-2 py-1 border-r border-[var(--color-border)] text-[var(--color-highlight)] text-2xl font-mono">{{ pendingItem.item_code }}</td>
            <td class="px-2 py-1 border-r border-[var(--color-border)] text-[var(--color-text)] text-2xl">{{ pendingItem.item_name }}</td>
            <td v-if="showBatchColumn" class="px-2 py-1 border-r border-[var(--color-border)] whitespace-nowrap">
              <button
                v-if="itemHasBatch(pendingItem.item_code)"
                type="button"
                @click="openBatchView({ type: 'pending' })"
                class="rounded px-2 text-2xl font-mono font-bold"
                :class="pendingItem.batch_no ? 'bg-[var(--color-info)]/20 text-[var(--color-info)]' : 'bg-[var(--color-warning)]/20 text-[var(--color-warning)]'"
                :title="pendingItem.batch_no ? 'Change batch' : 'No batch: oldest stock is picked on submit'"
              >{{ pendingItem.batch_no || 'Auto' }}</button>
            </td>
            <td class="p-0 border-r border-[var(--color-border)]">
              <input
                ref="pendingQtyInput"
                data-testid="pending-qty"
                v-model.number="pendingItem.qty"
                type="number"
                step="0.001"
                class="w-full bg-[var(--color-highlight)]/20 px-2 py-1 text-4xl font-mono text-[var(--color-text)] outline-none text-right focus:bg-[var(--color-focus)] focus:text-[var(--color-text-on-focus)] [appearance:textfield] [&::-webkit-outer-spin-button]:appearance-none [&::-webkit-inner-spin-button]:appearance-none"
                @keydown="handlePendingQtyKeydown"
              />
            </td>
            <td class="p-0 border-r border-[var(--color-border)]">
              <UomPicker
                v-if="getItemUoms(pendingItem.item_code).length > 1"
                ref="pendingUomPicker"
                data-testid="pending-uom-picker"
                :model-value="pendingItem.uom"
                :item-code="pendingItem.item_code"
                :uoms="getItemUoms(pendingItem.item_code)"
                hide-arrows
                @update:model-value="onPendingUomChange"
                @confirm="focusPendingQty"
                @cancel="cancelPendingItem()"
              />
              <span v-else class="block px-2 py-1 text-xl whitespace-nowrap text-[var(--color-text-muted)]">{{ uomLabel(pendingItem.item_code, pendingItem.uom || 'Nos') }}</span>
            </td>
            <td class="px-2 py-1 border-r border-[var(--color-border)] text-[var(--color-text)] text-3xl font-mono text-right">{{ pendingItem.rate }}</td>
            <td colspan="5" class="px-2 text-[var(--color-text-muted)] italic text-lg">Enter qty and press Enter</td>
          </tr>
        </template>

        <!-- Barcode input row -->
        <template v-else-if="!isReadOnly">
          <tr class="border-b border-[var(--color-border)] bg-[var(--color-highlight)]/5">
            <td class="px-2 py-1 border-r border-[var(--color-border)] text-[var(--color-text-muted)] text-xl font-mono text-center">*</td>
            <td class="p-0 border-r border-[var(--color-border)]">
              <input
                ref="newCodeInput"
                data-testid="item-code-input"
                v-model="newItemCode"
                class="w-full bg-transparent px-2 py-1 text-2xl font-mono text-[var(--color-highlight)] outline-none focus:bg-[var(--color-focus)] focus:text-[var(--color-text-on-focus)] placeholder:text-[var(--color-text-muted)]/30"
                placeholder="Scan or Type Item..."
                @input="onNewCodeInput"
                @keydown="handleNewCodeKeydown"
              />
            </td>
            <td :colspan="showBatchColumn ? 10 : 9" class="px-2 text-[var(--color-text-muted)] italic text-lg">Enter Item Code to add to invoice</td>
          </tr>
        </template>
      </template>
    </Item_Invoice_Template>

    <!-- Discount Rules Overlay Badge -->
    <div v-if="activeItemCode && activeItemDiscountRules.length" class="fixed top-3 right-6 z-[120] flex items-start gap-4 bg-[var(--color-focus)]/30 backdrop-blur-md text-[var(--color-text)] border border-[var(--color-focus)]/40 rounded-3xl px-6 py-4 font-mono font-bold max-w-[600px] max-h-[55vh] shadow-2xl">
      <span class="text-5xl leading-none">🏷️</span>
      <div class="flex min-w-0 flex-col text-left leading-tight overflow-y-auto">
        <span class="text-lg uppercase tracking-wider text-[var(--color-text-muted)] font-sans font-black">Active Offer</span>
        <div v-for="(rule, index) in activeItemDiscountRules" :key="rule.name || rule.rule_name || index" class="mt-2 border-t border-[var(--color-focus)]/25 pt-2">
          <span class="block truncate font-sans font-black text-2xl text-[var(--color-text)]">
            {{ rule.rule_name || rule.name }}
          </span>
          <span class="block text-lg text-[var(--color-text-muted)] font-sans mt-1 font-normal">
            <template v-if="rule.discount_type === 'Percentage Discount'">
              {{ rule.custom_logic_rows?.length ? rule.custom_logic_rows.map(tier => `${tier.min_quantity}+ → ${tier.percentage || 0}% off`).join(' · ') : `${rule.percentage_discount || 0}% off (Min Qty: ${rule.min_quantity || 0})` }}
            </template>
            <template v-else-if="rule.discount_type === 'Product Discount'">
              Buy {{ rule.min_quantity }} Get {{ rule.free_quantity }} Free
            </template>
            <template v-else-if="rule.discount_type === 'X to Y product discount'">
              X to Y Offer Active
            </template>
            <template v-else-if="rule.discount_type === 'Custom Logic' && rule.custom_logic_type === 'Product'">
              {{ (rule.custom_logic_rows || []).map(tier => `${tier.min_quantity}+${tier.nos} → ${tier.min_quantity} + ${tier.nos} free`).join(' · ') || 'Tiered offer' }}
            </template>
            <template v-else-if="rule.discount_type === 'Custom Logic' && rule.custom_logic_type === 'Percentage'">
              {{ (rule.custom_logic_rows || []).map(tier => `${tier.min_quantity}+ → ${tier.percentage || 0}% off`).join(' · ') || 'Tiered discount' }}
            </template>
          </span>
          <span
            v-if="offerProgress(rule)"
            class="offer-hint-blink mt-2 block rounded-xl px-3 py-1 font-sans text-2xl font-black"
            :class="offerProgress(rule).maxed
              ? 'bg-[var(--color-success)]/20 text-[var(--color-success)]'
              : 'bg-[var(--color-warning)]/20 text-[var(--color-warning)]'"
          >
            {{ offerProgress(rule).text }}
          </span>
        </div>
      </div>
    </div>

    <QuickItemSearch
      ref="quickSearchRef"
      :results="quickSearchResults"
      :query="quickSearchQuery"
      bought-first
      :customer="customerId"
      :history-default="historyItemsOnly"
      :price-list="priceList"
      search-type="Sales"
      :warehouse="warehouse"
      :anchor-el="quickSearchAnchor"
      :last-item-code="items[items.length - 1]?.item_code"
      @select="onQuickSearchSelect"
      @close="quickSearchResults = []"
      @refresh="onQuickSearchRefresh"
    />

    <ItemSearch
      ref="itemSearchRef"
      :show="showItemSearch"
      search-type="Sales"
      :price-list="priceList"
      :warehouse="warehouse"
      :skip-date-filter="true"
      :initial-query="itemSearchInitialQuery"
      :focus-item-code="items[items.length - 1]?.item_code || ''"
      enable-quick-qty
      @close="closeItemSearch"
      @select="onItemSearchSelect"
      @select-multiple="onItemSearchSelectMultiple"
    />



    <CustomerSearchModal
      v-if="showCustomerModal"
      :show="showCustomerModal"
      skip-date-filter
      initial-type="Customer"
      :allowed-types="['Customer']"
      :initial-query="customerInitialQuery"
      :hide-secondary="false"
      :show-hide-secondary="false"
      @close="showCustomerModal = false; customerInitialQuery = ''"
      @select="handleCustomerSelected"
    />

    <Userseries
      :show="showSeriesModal"
      doctype="Sales Invoice"
      @close="showSeriesModal = false"
      @selected="handleSeriesSelected"
    />

    <Gstbillcreator
      v-if="showGstBillCreator"
      :show="showGstBillCreator"
      :invoice-name="invoiceNo"
      @close="showGstBillCreator = false"
    />

    <BillMirrorCreator
      v-if="showBillMirrorCreator"
      :show="showBillMirrorCreator"
      :invoice-name="invoiceNo"
      @close="showBillMirrorCreator = false"
    />

    <CustomerPrice
      v-if="showPriceDetectModal"
      :data="priceDetectData"
      :customer="customerId"
      :price-list="priceList"
      @saved="onCustomerPriceSaved"
      @updatePricelist="updatePriceList"
      @dismiss="dismissPriceModal"
    />

    <PrintOptionsModal
      v-if="showPrintModal"
      :invoice-name="invoiceNo"
      :series="selectedSeries"
      doctype="Sales Invoice"
      :initial-template="defaultTemplate"
      @close="closePrintModal"
    />

    <MultiEdit
      :show="showMultiEdit"
      :rows="multiEditRows"
      :checked="multiEditChecked"
      :rate-pct="rateEditPct"
      :rate-rows="rateEditRows.length"
      :rate-base="rateEditBase"
      :valuation-rows="rateEditValuationRows.length"
      :loss-at="rateEditLossRows"
      @close="closeMultiEdit"
      @toggle="toggleMultiEdit"
      @rate="applyRateEdit"
    />
    <JumpToRowModal
      v-model:show="showJumpModal"
      :max-rows="items.length"
      @jump="handleJump"
    />

    <CustomInvoiceModal
      v-if="showCustomInvoiceModal"
      :show="showCustomInvoiceModal"
      :series="selectedSeries"
      :current-custom-no="customInvoiceNo"
      :suggested-no="invoiceNo !== 'NEW' ? invoiceNo : ''"
      @close="showCustomInvoiceModal = false"
      @apply="handleCustomInvoiceApplied"
      @reset="handleCustomInvoiceReset"
    />


    <CustomAddress
      v-if="showCustomAddressModal"
      :initial-data="customAddress"
      @saved="data => { customAddress = data }"
      @close="showCustomAddressModal = false"
    />

    <EWayBillModal
      v-if="showEWayBillModal"
      :loading="ewaybillLoading"
      @close="showEWayBillModal = false"
      @submit="handleEWayBillSubmit"
    />

    <EWayBillOptionsModal
      v-if="showEWayOptionsModal"
      doctype="Sales Invoice"
      :docname="invoiceNo"
      :ewaybill="ewaybill"
      :status="ewaybillStatus"
      @close="showEWayOptionsModal = false"
      @cancelled="handleEWayBillCancelled"
    />

    <!-- Batch picker: sales take stock from a batch held in the warehouse -->
    <BatchView
      v-if="showBatchView && batchTargetItem"
      :show="showBatchView"
      :item-code="batchTargetItem.item_code"
      :item-name="batchTargetItem.item_name"
      :warehouse="warehouse !== 'None' ? warehouse : ''"
      :selected="batchTargetItem.batch_no || ''"
      :in-stock-only="!isReturn"
      :price-list="priceList"
      @select="onBatchSelected"
      @close="closeBatchView"
    />

    <Warning
      :show="showRepriceChoice"
      title="Party Changed"
      message="This bill already has items. Keep the rates as they are, or re-apply the price list, pricing rules and party modifier for the new party?"
      cancel-label="Retain Prices (Esc)"
      confirm-label="Reprice"
      @close="retainCurrentRates"
      @confirm="applyCustomerPricingToRows"
    />

    <Warning
      :show="!!itemChange"
      title="Change Item"
      :message="itemChangeMessage"
      confirm-label="Yes, Change"
      @close="cancelItemChange"
      @confirm="confirmItemChange"
    />

    <Warning
      :show="showClearWarning"
      title="Clear Bill"
      message="All items will be removed and a new bill number will be assigned."
      @close="showClearWarning = false"
      @confirm="showClearWarning = false; clearBill()"
    />

    <Warning
      :show="showExitWarning"
      title="Exit Page"
      message="Are you sure you want to exit? Unsaved changes will be lost."
      @close="showExitWarning = false"
      @confirm="goBack()"
    />

    <ShortcutPage
      :show="showShortcutPage"
      extra-title="Sales Invoice"
      :extra="[
        { key: 'F2', desc: 'Clear bill / refresh bill number' },
        { key: 'F3', desc: 'Search bills in the Modify Bill panel' },
        { key: 'F5 / P', desc: 'Print invoice' },

        { key: 'F6', desc: 'Open Custom Address' },
        { key: 'F8 / Ctrl+S', desc: 'Save invoice' },
        { key: 'M', desc: 'Modify bill (when bill is open)' },
        { key: 'Page Up', desc: 'Series (empty) / Change customer (with items)' },
        { key: 'Delete', desc: 'Delete selected row' },
        { key: 'Ctrl+G', desc: 'Soft-delete all Non-GST items' },
        { key: 'Ctrl+O', desc: 'Mirror bill to alternate company (conversion series)' },
        { key: 'Ctrl+Shift+K', desc: 'Retry the automatic mirror bill for this invoice' },
      ]"
      @close="showShortcutPage = false"
    />

    <!-- Hidden file input for CSV import -->
    <input ref="csvImportRef" type="file" accept=".csv" class="hidden" @change="onCsvFileSelected" />

    <!-- Barcode Print Subwindow -->
    <BarcodePrintPage
      v-if="showBarcodeModal"
      isSubWindow
      :billNo="invoiceNo"
      :items="activeItems"
      @close="showBarcodeModal = false"
    />

    <!-- Purchase-history modal (customer) -->
    <PartyHistoryModal
      v-model:show="showHistoryModal"
      :party-name="customerName"
      :party-id="currentCustomerForHistory || ''"
      party-noun="customer"
      :history="customerSalesHistory"
      :current-items="activeItems"
      :selectable="!isReadOnly"
      @select="onHistoryItemSelect"
    />
  </div>
</template>

<script setup>
import { scrollInvoiceRowIntoView } from '../utils/invoiceScroll.js'
import { ref, computed, onMounted, onUnmounted, watch, nextTick, toRaw } from 'vue'
import { onBillPanelUpdate } from '../composables/useBillPanelSync.js'
import { loadCachedPanel, saveCachedPanel, applyPanelEvent } from '../services/billPanelCache.js'
import { useRouter, useRoute } from 'vue-router'
import { frappeGet, frappePost, fetchBatchPriceLookup } from '../api'
import Item_Invoice_Template from '../components/Item_Invoice_Template.vue'
import { filterTaxTemplates, matchingTaxTemplate } from '../utils/gstTaxTemplates'
import PartyHistoryModal from '../components/PartyHistoryModal.vue'
import BarcodePrintPage from './BarcodePrintPage.vue'
import Userseries from '../components/Userseries.vue'
import Gstbillcreator from '../components/Gstbillcreator.vue'
import BillMirrorCreator from '../components/BillMirrorCreator.vue'
import CustomerSearchModal from '../components/CustomerSearchModal.vue'
import QuickItemSearch from '../components/QuickItemSearch.vue'
import ItemSearch from '../components/ItemSearch.vue'
import { clearQuickQtyMap } from '../services/quickQty.js'

import PrintOptionsModal from '../components/PrintOptionsModal.vue'
import CustomerPrice from '../components/CustomerPrice.vue'
import JumpToRowModal from '../components/JumpToRowModal.vue'
import MultiEdit from '../components/MultiEdit.vue'
import CustomInvoiceModal from '../components/CustomInvoiceModal.vue'
import CustomAddress from '../components/CustomAddress.vue'
import Warning from '../components/Warning.vue'
import BatchView from '../components/BatchView.vue'
import EWayBillModal from '../components/EWayBillModal.vue'
import EWayBillOptionsModal from '../components/EWayBillOptionsModal.vue'
import UomPicker from '../components/UomPicker.vue'
import { useItemCache, lookupItemInCache, lookupBillableItem, searchBillableItems, uomLabel, itemHasBatch } from '../services/itemCache.js'
import { loadCustomerBalance } from '../services/ledgerCache.js'
import { useCustomerHistory } from '../composables/useCustomerHistory.js'
import { encryptPrice, getFloatPrecision } from '../encryption.js'

const precision = getFloatPrecision()
function getDiscPrecision(val) {
  return parseFloat(Number(val || 0).toFixed(precision))
}
import { useDiscountRules, ruleMatchesPriceList } from '../composables/useDiscountRules.js'
import { useAllowedSeries } from '../composables/useAllowedSeries.js'
import { useShortcuts, isSubwindowActive } from '../services/shortcutManager'
import { session } from '../session'
import { salesInvoiceShortcuts } from '../shortcuts/salesInvoiceShortcuts'
import ShortcutPage from '../components/ShortcutPage.vue'
import { canAccessTile, canModifyDate } from '../composables/usePermission'
import { useLayout } from '../composables/useLayout.js'

import { formatDMY } from '../utils/date'
import { sortBillPanel } from '../utils/billPanelSort.js'
import { serverToday, serverNow, toLocalISO, parseCalendarDate } from '../services/serverTime'
import { fmtQty } from '../utils/qty.js'
const props = defineProps({
  isSubwindow: Boolean,
  invoiceName: String,
  // POS screen: payment is taken beside the bill, so save skips the print popup
  // and the bill in view is reported through active-bill
  posMode: Boolean
})

const emit = defineEmits(['close', 'active-bill', 'focus-payment', 'modifying', 'print-closed'])

const router = useRouter()
const route = useRoute()

const inheritedUser = computed(() => {
  const inherited = localStorage.getItem('wb-inherited-user')
  return inherited && inherited !== session.user.value ? inherited : null
})

// --- Data Fetching & State Management ---
const { items: cachedItems, lastSync, refreshItemCache, discountRules } = useItemCache()
const { allowedSeries: availableSeries, fetchAllowedSeries } = useAllowedSeries()
const { 
  fetchCustomerSalesHistory, hasHistory, clearHistory, clearItemInsights, getItemHistoryFromCache, historyLoading, 
  customerSalesHistory, currentCustomerForHistory,
  fetchItemStock, itemStock, stockLoading,
  fetchItemPrices, itemPrices, pricesLoading
} = useCustomerHistory()

// --- Primary Collections ---
const items = ref([])
const recentInvoices = ref([])

function getNextInvoiceNoFromPanel(series, fallbackNo) {
  if (!series) return fallbackNo || 'NEW'
  const prefix = series.replace(/\.+#*$/, '').replace(/\.+$/, '')
  if (!prefix) return fallbackNo || 'NEW'

  const matchingInvoices = recentInvoices.value.filter(
    inv => inv.name && inv.name.startsWith(prefix)
  )
  if (!matchingInvoices.length) {
    return fallbackNo || 'NEW'
  }

  let maxNum = 0
  let suffixLength = 0
  for (const inv of matchingInvoices) {
    const suffix = inv.name.substring(prefix.length)
    const num = parseInt(suffix, 10)
    if (!isNaN(num) && num > maxNum) {
      maxNum = num
      suffixLength = suffix.length
    }
  }

  if (maxNum > 0) {
    const nextNumStr = String(maxNum + 1)
    const padLen = Math.max(suffixLength, nextNumStr.length)
    return prefix + nextNumStr.padStart(padLen, '0')
  }

  return fallbackNo || 'NEW'
}

// --- Billing Settings & Defaults ---
const localPriceLists = ref([])
try { localPriceLists.value = JSON.parse(localStorage.getItem('wb-pricelist') || '[]') } catch { localPriceLists.value = [] }
const localTaxTemplates = ref([])
try { localTaxTemplates.value = JSON.parse(localStorage.getItem('wb-sales-tax-template') || '[]') } catch { localTaxTemplates.value = [] }
const localWarehouses = ref([])
try { localWarehouses.value = JSON.parse(localStorage.getItem('wb-warehouses') || '[]') } catch { localWarehouses.value = [] }
const localCostCenters = ref([])
try { localCostCenters.value = JSON.parse(localStorage.getItem('wb-cost-centers') || '[]') } catch { localCostCenters.value = [] }
const localAccounts = ref([])
try { localAccounts.value = JSON.parse(localStorage.getItem('wb-visible-accounts') || '[]') } catch { localAccounts.value = [] }

const priceList = ref(localPriceLists.value[0] || 'Standard Selling')
const taxTemplate = ref(localTaxTemplates.value[0] || '')
const warehouse = ref(localStorage.getItem('wb-warehouse') || localWarehouses.value[0] || 'None')
const costCenter = ref(localStorage.getItem('wb-cost-center') || localCostCenters.value[0] || 'None')
const incomeAccount = ref(localStorage.getItem('wb-income-account') || localAccounts.value[0] || 'None')
// UPI / card split of the bill's payment (read-only; also on its alternate-company copy)
const upiAmount = ref(0)
const cardAmount = ref(0)
const isInclusiveTax = ref(localStorage.getItem('wb-tax-type-incl') === '1')
const isReturn = ref(false)
const halfTaxDiscountRef = ref(null)
const halfTaxDiscount = ref(false)

// --- Additional Charges ---
const freightEntry = ref('')
const packingEntry = ref('')
const loadingEntry = ref('')
const otherEntry = ref('')
const discountPct = ref('')
const discountDirectAmt = ref('')

const freightAmt = computed(() => parseFloat(freightEntry.value) || 0)
const packingAmt = computed(() => parseFloat(packingEntry.value) || 0)
const loadingAmt = computed(() => parseFloat(loadingEntry.value) || 0)
const otherAmt = computed(() => parseFloat(otherEntry.value) || 0)

// --- Composable Logic (Discount Rules) ---
const { makeRowKey, ignoreDiscountRule } = useDiscountRules({ items, priceList, lookupItemInCache })

// --- Page & UI State ---
const showSeriesModal = ref(false)
const showCustomerModal = ref(false)
const showShortcutPage = ref(false)
const showCustomAddressModal = ref(false)
const showHistoryModal = ref(false)
const customAddress = ref({ customer_name: '', mobile_number: '', remarks: '', address_line_1: '', address_line_2: '' })
const showClearWarning = ref(false)
const showRepriceChoice = ref(false)
const showExitWarning = ref(false)
const itemChange = ref(null) // { row, item, fromCode, fromName } while asking to replace a row's item
const customerInitialQuery = ref('')
const invoiceTemplateRef = ref(null)
const saveBtnRef = ref(null)
const priceListSelectRef = ref(null)
const taxTemplateRef = ref(null)
const inclusiveTaxRef = ref(null)
const ignoreRuleRef = ref(null)
const costCenterRef = ref(null)
const showPrintModal = ref(false)
const showBarcodeModal = ref(false)
const pendingClearAfterPrint = ref(false)

const lastEnterTime = ref(0)
const showPriceDetectModal = ref(false)
const showJumpModal = ref(false)
const showGstBillCreator = ref(false)
const showBillMirrorCreator = ref(false)
const priceDetectData = ref(null)
const postModalFocusTarget = ref(null) // { type: 'row'|'barcode', index?: number }

const invoiceNo = ref('NEW')
const mirroredInvoice = ref('')
const loadedItemGstStatus = ref({})
// Index the ~12k cached items by code without going through Vue proxies. lastSync bumps on every
// cache patch (stock/price/item updates), which in-place splices would not otherwise signal here.
const cachedItemIndex = computed(() => {
  void lastSync.value
  return new Map(toRaw(cachedItems.value).map(i => [i.item_code, i]))
})
// GST status only for the codes on this invoice (template and deleteNonGstItems read row codes).
const itemGstStatus = computed(() => {
  const status = { ...loadedItemGstStatus.value }
  const index = cachedItemIndex.value
  for (const row of items.value) {
    const cached = index.get(row.item_code)
    if (cached && cached.custom_is_gst_item != null) {
      status[row.item_code] = Number(cached.custom_is_gst_item) === 1
    }
  }
  return status
})
const customInvoiceNo = ref('')
const showCustomInvoiceModal = ref(false)
const displayedDocNumber = computed(() => {
  if (customInvoiceNo.value) {
    return customInvoiceNo.value
  }
  if (invoiceNo.value === 'NEW') {
    return selectedSeries.value || 'NEW'
  }
  return invoiceNo.value
})
const postingTime = ref('')
const selectedSeries = ref('')
const defaultTemplate = ref('')
const invoiceDate = ref(serverToday())
// '' = every date: the bill panel opens on drafts, then submitted bills grouped under date headers
const sidebarDate = ref('')
const sidebarSearch = ref('')
const sidebarSeries = ref([])
watch(availableSeries, (newVal) => {
  if (newVal && newVal.length > 0) {
    sidebarSeries.value = [...newVal]
  }
}, { immediate: true })
// POS: the bill list starts showing drafts only
const draftOnly = ref(props.posMode)
const { isSidebarCollapsed } = useLayout()

// The screen opens greyed out with only the bill panel usable. Enter / Page Up (or a click on
// the grey area) starts the series > customer workflow; picking a series or opening a bill ends it.
const entryIdle = ref(false)
let sidebarWasCollapsed = false

function startEntryIdle() {
  entryIdle.value = true
  sidebarWasCollapsed = isSidebarCollapsed.value
  isSidebarCollapsed.value = false
}

function endEntryIdle() {
  if (!entryIdle.value) return
  entryIdle.value = false
  if (sidebarWasCollapsed) isSidebarCollapsed.value = true
}

// Not in the shortcut map: registering ENTER there would swallow it on the whole page. A focused
// bill row, button or search box keeps its own Enter.
function handleIdleEnter(e) {
  if (e.key !== 'Enter' || e.repeat || e.defaultPrevented || !entryIdle.value || isSubwindowActive()) return
  if (document.activeElement && document.activeElement !== document.body) return
  e.preventDefault()
  showSeriesModal.value = true
}

// Bill shortcuts do nothing while the entry area is greyed out
const unlessIdle = (fn) => () => { if (!entryIdle.value) fn() }
const sidebarLoading = ref(false)
const isLoadingBill = ref(false)

const isReadOnly = ref(false)
const isSaved = ref(false)
// POS: a saved bill opened for edit (M) is not payable until it is saved again, so the payment panel steps aside
watch(() => isSaved.value && !isReadOnly.value, (v) => { if (props.posMode) emit('modifying', v) })
const isSubmitted = ref(false)
const linkedPayments = ref([])
const ewaybill = ref('')
const ewaybillStatus = ref('')
const showEWayBillModal = ref(false)
const showEWayOptionsModal = ref(false)
const ewaybillLoading = ref(false)

// GST Settings "Invoice Value Threshold for e-Waybill Generation" — the generate
// button only appears when the invoice total reaches it (0 = always show)
const ewayThreshold = ref(parseFloat(localStorage.getItem('wb-eway-threshold') || localStorage.getItem('wb-eway-threshould')) || 0)
if (!localStorage.getItem('wb-eway-threshold') && !localStorage.getItem('wb-eway-threshould')) {
  frappeGet('ssplbilling.api.ewaybill_api.get_eway_threshold')
    .then(v => {
      const val = parseFloat(v) || 0
      ewayThreshold.value = val
      localStorage.setItem('wb-eway-threshold', String(val))
      localStorage.setItem('wb-eway-threshould', String(val))
    })
    .catch(e => console.warn('[SalesInvoice] get_eway_threshold failed:', e))
}
const meetsEwayThreshold = computed(() => parseFloat(totalAmount.value) >= ewayThreshold.value)

let tabId = sessionStorage.getItem('wb_tab_id')
if (!tabId) {
  tabId = Math.random().toString(36).substring(2, 15)
  sessionStorage.setItem('wb_tab_id', tabId)
}

const hasLock = ref(false)
const modifying = ref(false)

async function releaseLock() {
  if (!hasLock.value || !invoiceNo.value || invoiceNo.value === 'NEW') return
  try {
    await frappePost('ssplbilling.api.salesinvoice_api.release_bill_edit', {
      bill_no: invoiceNo.value,
      tab_id: tabId
    })
  } catch (err) {
    console.error('Failed to release lock:', err)
  } finally {
    hasLock.value = false
  }
}

const saveButtonText = computed(() => {
  if (!isSaved.value) return 'Save'
  if (isSubmitted.value) return 'View'
  return isReadOnly.value ? 'Modify Bill' : 'Update Bill'
})

function handleDocDateChange(days) {
  if (!canModifyDate()) {
    alert('Date change is not allowed')
    return
  }
  const d = parseCalendarDate(invoiceDate.value)
  d.setDate(d.getDate() + days)
  invoiceDate.value = toLocalISO(d)
}

// The All dates view leaves out submitted bills dated after today; a search or a picked date still shows them
function sortSidebarInvoices(list) {
  return sortBillPanel(list, { hideFuture: !sidebarDate.value && !sidebarSearch.value })
}

function sidebarCacheParams() {
  return {
    date: sidebarDate.value,
    series: sidebarSeries.value,
    draftOnly: draftOnly.value,
    company: localStorage.getItem('wb-company') || ''
  }
}

async function fetchRecentInvoices(force = false) {
  // Default view (no search): serve from the bill-panel cache when fresh —
  // socket upserts keep it current, so no server call is needed.
  if (!force && !sidebarSearch.value) {
    const cached = loadCachedPanel('Sales Invoice', sidebarCacheParams())
    if (cached) {
      // Stale caches (e.g. written while this client was offline) may still hold
      // invoices cancelled elsewhere — never show docstatus 2 in the modify panel
      recentInvoices.value = sortSidebarInvoices(cached.filter(inv => inv.docstatus !== 2))
      return
    }
  }

  sidebarLoading.value = true
  try {
    const invoices = await frappeGet('ssplbilling.api.sales.get_sales_invoices', {
      query: sidebarSearch.value,
      limit: 100,
      posting_date: sidebarDate.value || 'all',
      naming_series: sidebarSeries.value.join(','),
      draft_only: draftOnly.value,
      company: localStorage.getItem('wb-company') || ''
    })
    recentInvoices.value = sortSidebarInvoices((invoices || []).filter(inv => inv.docstatus !== 2))
    if (!sidebarSearch.value) {
      saveCachedPanel('Sales Invoice', sidebarCacheParams(), recentInvoices.value)
    }
  } catch (e) {
    recentInvoices.value = []
  }
  sidebarLoading.value = false
}

// Patch the sidebar list in place from a bill_panel_update socket payload.
// Returns true when handled, so onBillPanelUpdate skips the refetch.
function applySidebarPanelEvent(data) {
  if (sidebarSearch.value) return false // search results — let the refetch handle it
  const currentCompany = localStorage.getItem('wb-company') || ''
  if (currentCompany && data?.row?.company && data.row.company !== currentCompany) {
    // Another company's bill (e.g. a mirror bill) never belongs in this list.
    recentInvoices.value = recentInvoices.value.filter(inv => inv.name !== data.row.name)
    return true
  }
  recentInvoices.value = sortSidebarInvoices(applyPanelEvent(recentInvoices.value, data, {
    date: sidebarDate.value,
    draftOnly: draftOnly.value
  }))
  return true
}

// The open bill was submitted somewhere else (Cashier desk, POS, another tab):
// flip this screen to submitted. Not gated on the sidebar series — the open bill
// matters even when the panel shows a different series.
async function onOpenBillSubmittedElsewhere(e) {
  const d = e?.detail
  if (!d || d.doctype !== 'Sales Invoice' || d.docstatus !== 1) return
  const name = d.name
  if (!name || name !== invoiceNo.value || !isSaved.value || isSubmitted.value) return

  if (!isReadOnly.value || modifying.value) {
    // Mid-edit: those edits can no longer be saved, so drop the lock and reload the bill as submitted
    await releaseLock()
    modifying.value = false
    if (invoiceNo.value !== name) return
    alert(`Bill ${name} was submitted elsewhere. Unsaved changes are discarded.`)
    await loadInvoice(name)
    return
  }

  isSubmitted.value = true
  try {
    const data = await frappeGet('ssplbilling.api.cashier_api.get_sales_invoice', { invoice_name: name })
    // the screen may have moved to another bill (or a new one) while this was in flight
    if (invoiceNo.value !== name) return
    linkedPayments.value = data.payments || []
  } catch (err) {
    console.warn('[SalesInvoice] refresh after remote submit failed:', err)
  }
}

function handleSidebarDateChange(days) {
  // From "All dates" the arrows step off today
  const d = parseCalendarDate(sidebarDate.value || serverToday())
  d.setDate(d.getDate() + days)
  sidebarDate.value = toLocalISO(d)
}

watch([sidebarDate, sidebarSeries, draftOnly], () => {
  fetchRecentInvoices()
})

let searchTimeout = null
watch(sidebarSearch, () => {
  if (searchTimeout) clearTimeout(searchTimeout)
  searchTimeout = setTimeout(fetchRecentInvoices, 300)
})

async function handleSelectSidebarItem(item) {
  await releaseLock()
  return loadInvoice(item.name)
}

async function loadInvoice(invoiceName) {
  try {
    isLoadingBill.value = true
    const data = await frappeGet('ssplbilling.api.cashier_api.get_sales_invoice', { invoice_name: invoiceName, include_customer_details: 1 })

    // Header
    customInvoiceNo.value = ''
    if (data.name !== invoiceNo.value) historyItemsOnly.value = false // reloading the same bill keeps it
    invoiceNo.value = data.name
    mirroredInvoice.value = data.mirrored_invoice || ''
    loadedItemGstStatus.value = Object.fromEntries(
      (data.items || [])
        .filter(item => item.custom_is_gst_item != null)
        .map(item => [item.item_code, Number(item.custom_is_gst_item) === 1])
    )
    postingTime.value = data.posting_time || ''
    selectedSeries.value = data.naming_series || selectedSeries.value
    invoiceDate.value = data.posting_date || invoiceDate.value

    // Customer
    customerId.value = data.customer || ''
    customerName.value = data.customer_name || 'Select Customer...'
    customerAddressName.value = data.customer_address || ''
    customerState.value = data.state || ''
    customerAddress.value = [data.address_line1, data.city, data.state].filter(Boolean).join(', ')
    customerGstin.value = data.customer_gstin || ''
    mop.value = data.mop || 'Cash'

    loadCustomerBalance(customerId, customerBalance) // not awaited: must not delay the bill
    if (data.customer) {
      try {
        const custDetails = data.customer_billing_details
          || await frappeGet('ssplbilling.api.customersearch_api.get_customer_billing_details', { customer: data.customer })
        customerMobile.value = custDetails.mobile_no || ''
        customerDetails.value = custDetails.mobile_no || ''
        customerModifier.value = custDetails.pricelist_multiplication_factor ?? null
        customerDiscount.value = custDetails.customer_discount_percentage || 0
        if (custDetails.last_invoice_date) {
          const d = parseCalendarDate(custDetails.last_invoice_date)
          customerLastInvDate.value = formatDMY(d, '')
        } else {
          customerLastInvDate.value = 'None'
        }
      } catch (err) {
        console.error('Failed to load customer details:', err)
      }
    }

    // Settings
    priceList.value = data.price_list || ''
    taxTemplate.value = data.tax_template || ''
    nextTick(() => {
      isInclusiveTax.value = data.is_inclusive === 1
    })
    isReturn.value = data.is_return === 1
    halfTaxDiscount.value = false
    ignoreModifier.value = data.customer_rate_multiplier === 0
    costCenter.value = data.cost_center || ''
    warehouse.value = data.warehouse || ''
    incomeAccount.value = data.income_account || ''
    upiAmount.value = data.upi_amount || 0
    cardAmount.value = data.card_amount || 0

    // Charges
    freightEntry.value = data.freight_amount || ''
    packingEntry.value = data.packing_amount || ''
    loadingEntry.value = data.loading_amount || ''
    otherEntry.value = data.other_charges_amount || ''

    // Discounts
    discountPct.value = data.discount_percentage || ''
    discountDirectAmt.value = data.additional_discount_amount || ''
    autoModifierDiscount = modifierDiscountPct() === (parseFloat(discountPct.value) || 0) ? modifierDiscountPct() : 0

    // Custom address
    customAddress.value = {
      customer_name: data.custom_customer_name || '',
      mobile_number: data.custom_mobile_number || '',
      remarks: data.custom_remarks || '',
      address_line_1: data.custom_address_line1 || '',
      address_line_2: data.custom_address_line2 || '',
    }


    ewaybill.value = data.ewaybill || ''
    ewaybillStatus.value = data.e_waybill_status || ''

    // Items — prefer the stored gross rate; reverse-calc only for older API responses.
    items.value = (data.items || []).map(i => {
      const discount = i.discount || 0
      const effectiveRate = i.rate || 0
      const preDiscountRate = i.gross_rate ?? (discount > 0 && discount < 100
        ? parseFloat((effectiveRate / (1 - getDiscPrecision(discount) / 100)).toFixed(precision))
        : effectiveRate)
      // A row whose stored rate does not match its price list rate (times the
      // modifier that was in force) was typed in by hand. Without this flag every
      // reprice path rebuilds rate from _base_rate — i.e. the price list rate —
      // and silently discards what was actually billed. Tolerance is loose on
      // purpose: the reverse-calc above amplifies the stored rounding error, and
      // a false positive only keeps the backend value, which is the safe way to
      // be wrong.
      const basePl = i.price_list_rate || 0
      // effectiveModifier(), not combinedFactor(): customerPricing is never loaded
      // by loadBill, so it still holds the previously opened customer's per-item
      // factors and would mis-flag rows that merely share an item code.
      const expectedRate = roundMarkedUp(basePl * effectiveModifier())
      const overridden = basePl > 0 && Math.abs(preDiscountRate - expectedRate) > 0.01
      return {
        item_code: i.item_code,
        item_name: i.item_name,
        qty: i.qty,
        rate: preDiscountRate,
        _base_rate: i.price_list_rate || preDiscountRate,
        price_list_rate: i.price_list_rate || preDiscountRate,
        _rate_overridden: overridden,
        discount,
        uom: i.uom || 'Nos',
        tax_rate: i.tax_rate || 0,
        batch_no: i.batch_no || '',
        deleted: false,
        _is_free: i.is_free_item === 1 || (effectiveRate === 0 && discount === 0),
        amount: parseFloat(((i.qty || 0) * effectiveRate).toFixed(precision)),
        _rowKey: makeRowKey(),
      }
    })

    // Re-link saved free rows to the paid row that generated them, and remember
    // how much qty was moved out of the parent. Product Discount rules subtract
    // the free qty from the parent row before saving, so without this the rule
    // engine would treat the reduced qty as the total and grant free units again
    // (50 → 46+4 on entry, then 42+4 on re-open).
    let _freeParent = null
    for (const row of items.value) {
      if (row._is_free) {
        if (!_freeParent) continue
        row._free_parent_key = _freeParent._rowKey
        if ((row.item_code || '').toLowerCase() === (_freeParent.item_code || '').toLowerCase()) {
          _freeParent._loaded_free_qty = (_freeParent._loaded_free_qty || 0) + (row.qty || 0)
          _freeParent._loaded_paid_qty = _freeParent.qty
        }
      } else {
        _freeParent = row
      }
    }

    loadBatchPricesForRows(items.value)

    selectedRowIdx.value = -1
    editingRowIdx.value = -1
    pendingItem.value = null
    newItemCode.value = ''
    isReadOnly.value = true
    isSaved.value = true
    endEntryIdle()
    isSubmitted.value = data.docstatus === 1
    linkedPayments.value = data.payments || []
    fetchCustomerSalesHistory(data.customer)
    // POS: a draft picked from the list is ready to collect, so the cashier side takes focus;
    // a reload for Modify keeps focus in the bill
    if (props.posMode) emit('active-bill', data.name, data.docstatus === 0 && !modifying.value ? 'draft' : 'loaded')
    return true
  } catch (e) {
    console.error('Failed to load invoice:', e)
    alert('Failed to load invoice: ' + invoiceName)
    return false
  } finally {
    nextTick(() => {
      isLoadingBill.value = false
    })
  }
}

const customerName = ref('Select Customer...')
const customerId = ref('')          // actual Customer doc name (for backend calls)
const customerDetails = ref('')
const customerAddress = ref('')
const customerAddressName = ref('')
const customerMobile = ref('')
const customerGstin = ref('')

const visibleTaxTemplates = computed(() => isReadOnly.value
  ? localTaxTemplates.value
  : filterTaxTemplates(localTaxTemplates.value, localStorage.getItem('wb-gst'), customerGstin.value))
watch([customerGstin, taxTemplate, isReadOnly], () => {
  if (isReadOnly.value || isLoadingBill.value) return
  const matching = matchingTaxTemplate(taxTemplate.value, localTaxTemplates.value, localStorage.getItem('wb-gst'), customerGstin.value)
  if (matching !== taxTemplate.value) taxTemplate.value = matching
}, { flush: 'sync' })
const customerBalance = ref(null)
const customerLastInvDate = ref('')
const customerState = ref('')
const customerModifier = ref(null)
// Customer's Discount % (Customer.customer_discount_percentage), given as the bill discount.
const customerDiscount = ref(0)
const ignoreModifier = ref(false)
const customerPricing = ref({}) // { item_code: multiplication_factor }
const mop = ref('Cash')
const submitting = ref(false)

const newItemCode = ref('')
const newCodeInput = ref(null)
const quickSearchResults = ref([])
// Quick Search opens listing only items the customer bought before. Per invoice: off for every new bill
const historyItemsOnly = ref(false)
const quickSearchQuery = computed(() => {
  if (editQuickSearchRowIdx.value !== null) {
    return (items.value[editQuickSearchRowIdx.value]?.item_code || '').trim()
  }
  return newItemCode.value
})

const quickSearchRef = ref(null)
const quickSearchAnchor = ref(null)
const showItemSearch = ref(false)
const itemSearchRef = ref(null)
const itemSearchInitialQuery = ref('')
const editQuickSearchRowIdx = ref(null) // null = barcode entry, number = row edit mode
const itemSearchTargetRowIdx = ref(null) // null = barcode entry, number = row edit mode
const pendingItem = ref(null)
const pendingQtyInput = ref(null)
const pendingUomPicker = ref(null)
const selectedRowIdx = ref(-1)
const isViewing = ref(false)
let viewReturnFocus = null
const rowRefs = ref([])
const editingRowIdx = ref(-1)
const originalRowCode = ref('')
const editingField = ref(null) // 'code' | 'qty' | 'uom' | 'rate' | 'disc'
const editCodeInput = ref(null)
const editQtyInput = ref(null)
const editUomPicker = ref(null)
const editRateInput = ref(null)
const editDiscInput = ref(null)

// --- Computeds ---
const activeItemCode = computed(() => {
  if (pendingItem.value) return pendingItem.value.item_code
  if (selectedRowIdx.value !== -1) return items.value[selectedRowIdx.value]?.item_code
  return null
})

// Extracted from activeItemDiscountRules so a free row can ask the same question about
// its own item code, not just whichever row is focused.
function discountRulesForItem(itemCode) {
  if (!itemCode || !discountRules.value || !discountRules.value.length) return []
  const code = itemCode.toLowerCase()

  return discountRules.value.filter(rule => {
    if (!rule.enabled) return false

    // Check validity dates
    const today = serverToday()
    if (rule.start_date && today < rule.start_date) return false
    if (rule.end_date   && today > rule.end_date)   return false

    // Check price list restriction if any
    if (!ruleMatchesPriceList(rule, priceList.value)) return false

    // Check matches scope
    if (rule.discount_type === 'X to Y product discount') {
      const codes = (rule.x_to_y_table || []).map(i => (i.item_code || '').toLowerCase())
      if (codes.includes(code)) return true
    }
    if (rule.applies_to === 'Item Code') {
      const codes = (rule.items || []).map(i => (i.item_code || '').toLowerCase())
      if (codes.includes(code)) return true
    }
    if (rule.applies_to === 'Product Group') {
      const cached = lookupItemInCache(itemCode)
      if (cached?.item_group && rule.product_group) {
        if (cached.item_group.toLowerCase() === rule.product_group.toLowerCase()) return true
      }
    }
    return false
  })
}

const activeItemDiscountRules = computed(() => discountRulesForItem(activeItemCode.value))

// Qty of the line being entered or the focused row, in the units the offer engine
// (useDiscountRules) counts. A row a Product offer already split keeps its full qty in _total_qty.
const activeOfferQty = computed(() => {
  const row = pendingItem.value || (selectedRowIdx.value !== -1 ? items.value[selectedRowIdx.value] : null)
  if (!row || row._is_free || row.deleted) return null
  const qty = Number(row._total_qty ?? row.qty) || 0
  return { qty, uom: row.uom || '', item_code: row.item_code }
})

const fmtOfferQty = n => String(Math.round(n * 1000) / 1000)

// Where the entered qty stands against an offer: { text, maxed } or null. Below a level it says
// "Add X more … to get …" for the next one (next tier, or the next free pack on repeating offers);
// past the last tier of a non-repeating offer it says the max offer is reached. Thresholds mirror
// _buildResult in useDiscountRules: Product offers count the free units inside the entered qty.
function offerProgress(rule) {
  const active = activeOfferQty.value
  if (!active || ignoreDiscountRule.value || active.qty <= 0) return null
  const cached = lookupItemInCache(active.item_code)
  let qty = active.qty
  let uom = active.uom || cached?.uom || ''
  if (rule.apply_in_all_uom && cached && active.uom && active.uom !== cached.uom) {
    const factor = parseFloat((cached.uoms || []).find(u => u.uom === active.uom)?.conversion_factor) || 1
    qty *= factor
    uom = cached.uom
  }
  const add = (need, reward) => ({ text: `Add ${fmtOfferQty(need)} more ${uom} to get ${reward}`.replace(/\s+/g, ' '), maxed: false })
  const maxed = reward => ({ text: `Max offer reached: ${reward}`, maxed: true })

  // Tiered levels: [{ size, reward }] — the next level above qty, else the top one is reached
  const byLevels = levels => {
    const sorted = levels.filter(l => l.size > 0).sort((a, b) => a.size - b.size)
    if (!sorted.length) return null
    const next = sorted.find(l => l.size > qty)
    return next ? add(next.size - qty, next.reward) : maxed(sorted[sorted.length - 1].reward)
  }
  // Repeating packs: every `pack` units earns `free` more, so there is always a next pack
  const byPacks = (pack, free, label) => {
    if (!(pack > 0)) return null
    const earned = Math.floor(qty / pack) * free
    const reward = `${earned > 0 ? `${fmtOfferQty(free)} more` : fmtOfferQty(free)} ${label}free`
    return add(pack - (qty % pack), reward)
  }

  const tiers = rule.custom_logic_rows || []
  if (rule.discount_type === 'Percentage Discount') {
    if (tiers.length) return byLevels(tiers.map(t => ({ size: t.min_quantity || 0, reward: `${t.percentage || 0}% off` })))
    const min = rule.min_quantity || 0
    const reward = `${rule.percentage_discount || 0}% off`
    return min > 0 && qty < min ? add(min - qty, reward) : maxed(reward)
  }
  if (rule.discount_type === 'Product Discount') {
    const min = rule.min_quantity || 0
    const free = rule.free_quantity || 0
    if (!(min > 0 && free > 0)) return null
    if (rule.recursive) return byPacks(min + free, free, '')
    return byLevels([{ size: min + free, reward: `${fmtOfferQty(free)} free` }])
  }
  if (rule.discount_type === 'X to Y product discount') {
    const code = (active.item_code || '').toLowerCase()
    const match = (rule.x_to_y_table || []).find(r => (r.item_code || '').toLowerCase() === code)
    if (!match) return null
    return byPacks(match.min_quantity || 1, match.free_item_quantity || 1, `${match.free_item_name || match.free_item_code} `)
  }
  if (rule.discount_type === 'Custom Logic' && tiers.length) {
    const isProduct = rule.custom_logic_type === 'Product'
    return byLevels(tiers.map(t => ({
      size: (t.min_quantity || 0) + (isProduct ? (t.nos || 0) : 0),
      reward: isProduct ? `${fmtOfferQty(t.nos || 0)} free` : `${t.percentage || 0}% off`,
    })))
  }
  return null
}

// A free row carries no rule reference (ERPNext only stores rate 0), so the rule is
// re-derived from the item code. Product-type rules are what produce free rows, so those
// win when an item is covered by several.
function freeRowRule(item) {
  const rules = discountRulesForItem(item?.item_code)
  if (!rules.length) return ''
  const productRule = rules.find(r =>
    r.discount_type === 'Product Discount' || r.discount_type === 'X to Y product discount'
  )
  const rule = productRule || rules[0]
  // Rule names are already written as "10+1"/"120+24", so appending the quantities would
  // just repeat them.
  return rule.rule_name || rule.name || ''
}

const filteredItemPrices = computed(() => {
  return (itemPrices.value || []).filter(p => {
    if (p.buying) return false
    const name = (p.price_list || '').toLowerCase()
    if (name.includes('buying')) return false
    return true
  })
})

const isExempted = computed(() => (taxTemplate.value || '').toLowerCase().includes('exempt'))

const activeItems = computed(() => items.value.filter(i => !i.deleted))

// Tax computed on undiscounted items (factor = 1) — used to derive base total for discount %
const taxOnGross = computed(() => {
  if (isExempted.value) return 0
  return activeItems.value.reduce((sum, item) => {
    const rate = item.tax_rate || 0
    if (isInclusiveTax.value) {
      return sum + (item.amount - item.amount / (1 + rate / 100))
    } else {
      return sum + (item.amount * (rate / 100))
    }
  }, 0)
})

const discountAmt = computed(() => {
  const p = parseFloat(discountPct.value) || 0
  const a = parseFloat(discountDirectAmt.value) || 0
  const grossSubtotal = activeItems.value.reduce((sum, item) => sum + item.amount, 0)
  if (p > 0) {
    const additionalChargesTotal = freightAmt.value + packingAmt.value + loadingAmt.value + otherAmt.value
    const undiscountedTotal = grossSubtotal + (isInclusiveTax.value ? 0 : taxOnGross.value) + additionalChargesTotal
    return undiscountedTotal * (p / 100)
  }
  return a
})

const itemDiscountTotal = computed(() => {
  return activeItems.value.reduce((sum, item) => {
    const rate = item.rate || 0
    const qty = item.qty || 0
    const disc = item.discount || 0
    // Total discount for this row = (Rate * Qty) * (Disc / 100)
    return sum + ((rate * qty) * (getDiscPrecision(disc) / 100))
  }, 0).toFixed(precision)
})

const discountFactor = computed(() => {
  const grossSubtotal = activeItems.value.reduce((sum, item) => sum + item.amount, 0)
  const discountBase = grossSubtotal + (isInclusiveTax.value ? 0 : taxOnGross.value)
  if (discountBase <= 0) return 1
  return (discountBase - discountAmt.value) / discountBase
})

const selectedItemHistory = computed(() => {
  if (pendingItem.value) return getItemHistoryFromCache(pendingItem.value.item_code)
  if (selectedRowIdx.value === -1) return []
  const item = items.value[selectedRowIdx.value]
  if (!item) return []
  return getItemHistoryFromCache(item.item_code)
})

const totalTax = computed(() => {
  if (isExempted.value) return (0).toFixed(precision)
  const factor = discountFactor.value
  return activeItems.value.reduce((sum, item) => {
    const rate = item.tax_rate || 0
    const discountedAmt = item.amount * factor
    let tax = 0
    if (isInclusiveTax.value) {
      tax = discountedAmt - (discountedAmt / (1 + rate / 100))
    } else {
      tax = discountedAmt * (rate / 100)
    }
    return sum + tax
  }, 0).toFixed(precision)
})

const subtotal = computed(() => {
  const factor = discountFactor.value
  return activeItems.value.reduce((sum, item) => {
    const rate = item.tax_rate || 0
    const discountedAmt = item.amount * factor
    let net = discountedAmt
    if (isInclusiveTax.value && !isExempted.value) {
      net = discountedAmt / (1 + rate / 100)
    }
    return sum + net
  }, 0).toFixed(precision)
})

const unroundedTotal = computed(() => {
  return (
    parseFloat(subtotal.value) + 
    parseFloat(totalTax.value) + 
    freightAmt.value + 
    packingAmt.value + 
    loadingAmt.value + 
    otherAmt.value
  )
})

const totalAmount = computed(() => {
  return Math.round(unroundedTotal.value).toFixed(precision)
})

const roundOff = computed(() => {
  return (parseFloat(totalAmount.value) - unroundedTotal.value).toFixed(precision)
})

// --- Watchers ---

// Re-calculate row amounts when qty, rate, or discount changes
watch(items, (newItems) => {
  newItems.forEach((_, idx) => recalcAmount(idx))
}, { deep: true })

// Fetch live stock and prices when an item is selected or scanned
watch([pendingItem, selectedRowIdx], ([pending, rowIdx]) => {
  let code = null
  if (pending) code = pending.item_code
  else if (rowIdx !== -1) code = items.value[rowIdx]?.item_code

  if (code) {
    fetchItemStock(code)
    fetchItemPrices(code)
  }
})

// Handle Inclusive Tax toggle and Regional logic when template changes
watch(taxTemplate, (val) => {
  if (!val) return
  isInclusiveTax.value = val.toLowerCase().includes('inclusive')
})

// --- Methods ---

function goBack() { 
  if (props.isSubwindow) {
    emit('close')
  } else {
    router.push('/')
  }
}

function formatDateShort(dateStr) {
  return formatDMY(dateStr, '-')
}

function format(val) {
  if (val === null || val === undefined || val === '') return (0).toFixed(precision)
  const num = Number(val)
  return isNaN(num) ? (0).toFixed(precision) : num.toFixed(precision)
}

function format2p(val) {
  if (val === null || val === undefined || val === '') return '0.00'
  const num = Number(val)
  return isNaN(num) ? '0.00' : num.toFixed(2)
}

// Cost of one unit in the row's UOM (valuation rate × conversion factor), or null when unknown.
function rowCostPerUom(item) {
  const cached = lookupItemInCache(item.item_code)
  const valuationRate = Number(cached?.valuation_rate)
  if (!Number.isFinite(valuationRate) || valuationRate <= 0) return null
  const conversionFactor = Number(cached.uoms?.find(u => u.uom === item.uom)?.conversion_factor) || 1
  return Number((valuationRate * conversionFactor).toFixed(precision))
}

// True when the row sells below cost at `rate` after its row discount and `billFraction`
// (share of the bill discount, 0..1).
function sellsBelowCost(item, rate = Number(item.rate), billFraction = 0) {
  if (item.deleted || item._is_free || !Number.isFinite(rate)) return false
  const cost = rowCostPerUom(item)
  if (cost == null) return false
  const net = rate * (1 - getDiscPrecision(item.discount) / 100) * (1 - billFraction)
  return Number(net.toFixed(precision)) < cost
}

function isBelowValuation(item) {
  return sellsBelowCost(item)
}

// Bill discount (% or amount) as a share of the undiscounted bill, so each row bears it pro rata.
const billDiscountFraction = computed(() => {
  const amt = Number(discountAmt.value) || 0
  if (amt <= 0) return 0
  const grossSubtotal = activeItems.value.reduce((sum, item) => sum + item.amount, 0)
  const charges = freightAmt.value + packingAmt.value + loadingAmt.value + otherAmt.value
  const undiscounted = grossSubtotal + (isInclusiveTax.value ? 0 : taxOnGross.value) + charges
  return undiscounted > 0 ? Math.min(amt / undiscounted, 1) : 0
})

// Rows that go below cost once the bill discount is applied (shown under Discount).
const discountLossRows = computed(() => {
  const f = billDiscountFraction.value
  if (f <= 0) return 0
  return items.value.filter(item => sellsBelowCost(item, Number(item.rate), f)).length
})

// Rows below cost if Rate Edit applied `pct` on `base` now, bill discount included.
function rateEditLossRows(pct, base = 'rate') {
  pct = parseFloat(pct) || 0
  const f = billDiscountFraction.value
  return items.value.filter(item => {
    const from = Number(item._rate_edit_from ?? item.rate)
    const cost = base === 'valuation' ? rateEditValuationCost(item) : null
    const rate = cost != null ? cost * (1 + pct / 100) : base === 'valuation' ? from : from * (1 - pct / 100)
    return sellsBelowCost(item, rate, f)
  }).length
}

async function clearBill() {
  await releaseLock()
  clearQuickQtyMap()
  items.value = []
  pendingItem.value = null
  newItemCode.value = ''
  quickSearchResults.value = []
  selectedRowIdx.value = -1
  editingRowIdx.value = -1
  editingField.value = null
  discountPct.value = ''
  discountDirectAmt.value = ''
  autoModifierDiscount = 0
  freightEntry.value = ''
  upiAmount.value = 0
  cardAmount.value = 0
  loadingEntry.value = ''
  packingEntry.value = ''
  otherEntry.value = ''
  customAddress.value = { customer_name: '', mobile_number: '', remarks: '', address_line_1: '', address_line_2: '' }
  clearHistory()
  historyItemsOnly.value = false
  linkedPayments.value = []
  invoiceNo.value = 'NEW'
  mirroredInvoice.value = ''
  loadedItemGstStatus.value = {}
  customInvoiceNo.value = ''
  postingTime.value = ''
  isReturn.value = false
  halfTaxDiscount.value = false
  isReadOnly.value = false
  isSaved.value = false
  isSubmitted.value = false
  mop.value = 'Cash'
  ewaybill.value = ''
  ewaybillStatus.value = ''

  if (selectedSeries.value) {
    try {
      const cached = JSON.parse(localStorage.getItem('wb-settings-v2') || 'null')
      const seriesEntry = cached?.data?.billing_series?.find(bs => bs.series === selectedSeries.value)
      const userDefaults = cached?.data?.user_defaults || {}
      
      invoiceNo.value = getNextInvoiceNoFromPanel(selectedSeries.value, 'NEW')
      defaultTemplate.value = seriesEntry?.print_format || ''
      // Series flagged as Return in SSPL Billing Settings start with Sale Return ticked
      isReturn.value = !!seriesEntry?.is_return
      if (userDefaults.warehouse) warehouse.value = userDefaults.warehouse
      if (userDefaults.cost_center) costCenter.value = userDefaults.cost_center
      if (userDefaults.income_account) incomeAccount.value = userDefaults.income_account
    } catch (e) {
      console.warn('[SalesInvoice] Failed to resolve series defaults locally:', e)
      invoiceNo.value = 'NEW'
    }
  }

  if (props.posMode) emit('active-bill', null)
  nextTick(() => { newCodeInput.value?.focus() })
}

function handleF2() {
  const hasItems = items.value.some(i => !i.deleted)
  if (hasItems) {
    showClearWarning.value = true
  } else {
    clearBill()
  }
}

function handleF3() {
  // The search box, not the list: F3 is reached with a bill number in mind, and landing on the
  // list means arrowing through it instead of typing the number.
  nextTick(() => { invoiceTemplateRef.value?.focusSidebar() })
}

function handleModifyPanelKeydown(e) {
  if (e.key !== 'ArrowUp' && e.key !== 'ArrowDown') return
  e.preventDefault()
  const refs = [
    priceListSelectRef.value,
    taxTemplateRef.value,
    inclusiveTaxRef.value,
    ignoreRuleRef.value,
    costCenterRef.value,
  ].filter(Boolean)
  const idx = refs.indexOf(document.activeElement)
  if (e.key === 'ArrowDown') {
    refs[(idx + 1) % refs.length]?.focus()
  } else {
    refs[(idx - 1 + refs.length) % refs.length]?.focus()
  }
}

function handlePageUp() {
  const hasItems = items.value.some(i => !i.deleted)
  if (hasItems) {
    customerInitialQuery.value = customerId.value || customerName.value
    showCustomerModal.value = true
  } else {
    showSeriesModal.value = true
  }
}

async function refreshCustomerDetails(customer) {
  try {
    const cust = await frappeGet('ssplbilling.api.salesinvoice_api.get_customer_details', { customer })
    // Ignore a late reply once the bill has moved on to another customer (or was cleared).
    if (!cust || customerId.value !== customer) return
    customerName.value = cust.customer_name || cust.name || customerName.value
    customerDetails.value = cust.mobile || cust.email || ''
    customerMobile.value = cust.mobile || ''
    customerGstin.value = cust.gstin || ''
    customerModifier.value = cust.pricelist_multiplication_factor ?? null
    customerDiscount.value = cust.customer_discount_percentage || 0

    // Keep the address chosen on the bill when the customer has multiple addresses.
    if (!customerAddressName.value || customerAddressName.value === cust.address_name) {
      customerAddressName.value = cust.address_name || ''
      customerState.value = cust.state || ''
      const addrParts = [cust.address_line1, cust.city, cust.state].filter(Boolean)
      customerAddress.value = addrParts.join(', ')
    }
  } catch (err) {
    console.error('Failed to fetch latest customer details from server:', err)
  }
}

async function handleSave() {
  // Submitted bills cannot change; browse their items read-only instead
  if (isSubmitted.value) {
    startViewMode()
    return
  }
  if (submitting.value || modifying.value) return
  if (isReadOnly.value && isSaved.value) {
    await handleModify()
    return
  }
  revertTypedCode()

  const active = items.value.filter(i => !i.deleted)
  if (!active.length) { alert('No items to save'); return }
  
  if (!customerId.value) { alert('Please select a customer first.'); return; }
  if (!selectedSeries.value) { alert('Please select a series first.'); return; }
  // Sales out are batch-picked oldest-first on submit; a return coming back in needs a named
  // batch unless the item creates batches itself
  if (isReturn.value) {
    const needsBatchIdx = items.value.findIndex(i => !i.deleted && !i._is_free && !i.batch_no && batchRequired(i.item_code))
    if (needsBatchIdx >= 0) {
      alert(`Select a batch for ${items.value[needsBatchIdx].item_code} on this return.`)
      openBatchView({ type: 'row', index: needsBatchIdx })
      return
    }
  }

  submitting.value = true

  // The server resolves the latest address/state itself, so the save no longer waits on
  // this; it only keeps the on-screen customer details current.
  refreshCustomerDetails(customerId.value)

  const additionalCharges = []
  const freight = parseFloat(freightEntry.value) || 0
  const loading = parseFloat(loadingEntry.value) || 0
  const packing = parseFloat(packingEntry.value) || 0
  const other = parseFloat(otherEntry.value) || 0
  if (freight !== 0) {
    const acct = localStorage.getItem('wb_freight')
    if (acct) additionalCharges.push({ charge_type: 'Actual', account_head: acct, tax_amount: freight, description: 'Freight' })
  }
  if (loading !== 0) {
    const acct = localStorage.getItem('wb-tax-paid-on-purchase')
    if (acct) additionalCharges.push({ charge_type: 'Actual', account_head: acct, tax_amount: loading, description: 'Tax Collected' })
  }
  if (packing !== 0) {
    const acct = localStorage.getItem('wb-packing')
    if (acct) additionalCharges.push({ charge_type: 'Actual', account_head: acct, tax_amount: packing, description: 'Packing' })
  }
  if (other !== 0) {
    const acct = localStorage.getItem('wb-other-charges')
    if (acct) additionalCharges.push({ charge_type: 'Actual', account_head: acct, tax_amount: other, description: 'Other Charges' })
  }


  const payload = {
    company: localStorage.getItem('wb-company') || '',
    series: selectedSeries.value,
    custom_invoice_no: customInvoiceNo.value ? customInvoiceNo.value.trim().toUpperCase() : '',
    customer: customerId.value,
    customer_address: customerAddressName.value,
    mop: mop.value,
    posting_date: invoiceDate.value,
    update_stock: 1,
    price_list: priceList.value,
    discount_pct: discountPct.value,
    discount_amt: discountDirectAmt.value,
    tax_template: taxTemplate.value,
    cost_center: costCenter.value,
    warehouse: warehouse.value,
    income_account: incomeAccount.value,
    is_inclusive_tax: isInclusiveTax.value ? 1 : 0,
    is_return: isReturn.value ? 1 : 0,
    customer_rate_multiplier: ignoreModifier.value ? 0 : 1,
    additional_charges: additionalCharges,
    place_of_supply: customerState.value || '',
    custom_customer_name: customAddress.value.customer_name || '',
    custom_address_line1: customAddress.value.address_line_1 || '',
    custom_address_line2: customAddress.value.address_line_2 || '',
    custom_mobile_number: customAddress.value.mobile_number || '',
    custom_remarks: customAddress.value.remarks || '',
    items: active.map(i => ({
      item_code: i.item_code,
      qty: i.qty,
      uom: i.uom || 'Nos',
      rate: parseFloat(((i.rate || 0) * (1 - getDiscPrecision(i.discount) / 100)).toFixed(precision)),
      gross_rate: i.rate || 0,
      price_list_rate: i._base_rate || i.price_list_rate || i.rate,
      discount: getDiscPrecision(i.discount),
      is_free_item: i._is_free ? 1 : 0,
      batch_no: i.batch_no || '',
    }))
  }

  const isUpdate = isSaved.value

  try {
    let res
    if (isUpdate) {
      res = await frappePost('ssplbilling.api.sales.update_sales_invoice', {
        invoice_name: invoiceNo.value,
        payload: JSON.stringify(payload)
      })
    } else {
      res = await frappePost('ssplbilling.api.sales.post_sales_invoice', { payload: JSON.stringify(payload) })
    }

    if (res.status === 'success') {
      if (isUpdate) {
        await releaseLock()
        if (props.isSubwindow) {
          emit('close')
          return
        }
        isReadOnly.value = true
        isSaved.value = true
        fetchRecentInvoices()
        pendingClearAfterPrint.value = false
        if (props.posMode) emit('active-bill', invoiceNo.value, 'saved')
        else showPrintModal.value = true
      } else {
        invoiceNo.value = res.name
        customInvoiceNo.value = ''
        fetchRecentInvoices()
        if (props.posMode) {
          // stays on screen while paid; printAndClear() prints and clears it after
          isReadOnly.value = true
          isSaved.value = true
          emit('active-bill', res.name, 'saved')
        } else {
          pendingClearAfterPrint.value = true
          showPrintModal.value = true
        }
      }
    }
  } catch (error) {
    console.error('Error saving invoice:', error)
    const errMessage = error?.message || error?._server_messages || (isUpdate ? 'Failed to update invoice.' : 'Failed to save invoice.')
    alert(typeof errMessage === 'string' ? errMessage : (isUpdate ? 'Failed to update invoice.' : 'Failed to save invoice.'))
  } finally {
    submitting.value = false
  }
}

function handleDiscountPctKeydown(e) {
  if (e.key === 'Enter') { e.preventDefault(); invoiceTemplateRef.value?.focusDiscountAmt() }
  else if (e.key === 'End') { e.preventDefault(); saveBtnRef.value?.focus() }
}

function handleDiscountAmtKeydown(e) {
  if (e.key === 'End') { e.preventDefault(); saveBtnRef.value?.focus() }
}

async function openInvoiceForModify(name) {
  // drop the query so a refresh doesn't re-open and re-lock the bill
  router.replace({ query: {} })
  if (await handleSelectSidebarItem({ name })) await handleModify()
}

async function handleModify() {
  if (isSubmitted.value) {
    alert('Bill is submitted. Modify is denied.')
    return
  }
  if (!isReadOnly.value || !isSaved.value || modifying.value) return

  modifying.value = true
  try {
    const res = await frappePost('ssplbilling.api.salesinvoice_api.record_bill_edit', {
      bill_no: invoiceNo.value,
      tab_id: tabId
    })
    if (res && res.status === 'conflict') {
      if (res.reason === 'same_user_other_tab') {
        alert('this bill is already editing by you in another browser tab')
      } else {
        alert(`the bill is in editing by the user: ${res.user}`)
      }
      return
    }
    hasLock.value = true

    const loaded = await loadInvoice(invoiceNo.value)
    if (!loaded || isSubmitted.value) {
      await releaseLock()
      if (loaded) alert('Bill is submitted. Modify is denied.')
      return
    }

    // Let loadInvoice clear isLoadingBill, or the GST tax template check skips this bill
    await nextTick()
    isReadOnly.value = false
    if (items.value.length > 0) {
      focusRow(0)
    } else {
      focusBarcodeInput()
    }
  } catch (err) {
    console.error(err)
    alert(err.message || 'Failed to check bill editing status.')
    if (hasLock.value) await releaseLock()
  } finally {
    modifying.value = false
  }
}

function handlePrint() {
  if (!isReadOnly.value) return
  if (!isSaved.value) {
    alert('Please save the invoice before printing.')
    return
  }
  showPrintModal.value = true
}

function handleBarcodePrint() {
  if (!isSaved.value) {
    alert('Please save the invoice before printing barcodes.')
    return
  }
  showBarcodeModal.value = true
}

async function handleEWayBillSubmit(fields) {
  if (ewaybillLoading.value) return
  ewaybillLoading.value = true
  try {
    const res = await frappePost('ssplbilling.api.salesinvoice_api.generate_eway_bill_for_sales_invoice', {
      invoice_name: invoiceNo.value,
      ...fields
    })
    if (res.ewaybill) {
      ewaybill.value = res.ewaybill
      ewaybillStatus.value = res.e_waybill_status
      alert('E-Way Bill generated successfully: ' + res.ewaybill)
      showEWayBillModal.value = false
    }
  } catch (err) {
    console.error(err)
    alert(err.message || 'Failed to generate E-Way Bill')
  } finally {
    ewaybillLoading.value = false
  }
}

function handleEWayBillCancelled() {
  ewaybill.value = ''
  ewaybillStatus.value = 'Cancelled'
  showEWayOptionsModal.value = false
}

// whatever had focus when the print popup opened (a bill row, the payment panel's cash box...) gets it back on close
let focusBeforePrint = null
watch(showPrintModal, (open) => {
  if (open) focusBeforePrint = document.activeElement
})

async function closePrintModal() {
  showPrintModal.value = false
  if (!pendingClearAfterPrint.value) {
    const el = focusBeforePrint
    focusBeforePrint = null
    if (el && el !== document.body) nextTick(() => { if (el.isConnected) el.focus() })
    return
  }
  focusBeforePrint = null
  pendingClearAfterPrint.value = false
  // POS: the paid bill was read-only (and maybe a credit / return draft), so reset it fully
  if (props.posMode) {
    await clearBill()
    emit('print-closed')
    return
  }

  // Clear bill for next entry (keep customer)
  items.value = []
  pendingItem.value = null
  newItemCode.value = ''
  quickSearchResults.value = []
  selectedRowIdx.value = -1
  editingRowIdx.value = -1
  editingField.value = null
  discountPct.value = ''
  discountDirectAmt.value = ''
  autoModifierDiscount = 0
  freightEntry.value = ''
  upiAmount.value = 0
  cardAmount.value = 0
  loadingEntry.value = ''
  packingEntry.value = ''
  otherEntry.value = ''
  customAddress.value = { customer_name: '', mobile_number: '', remarks: '', address_line_1: '', address_line_2: '' }
  clearHistory()
  historyItemsOnly.value = false
  linkedPayments.value = []

  isSaved.value = false
  customInvoiceNo.value = ''
  invoiceNo.value = getNextInvoiceNoFromPanel(selectedSeries.value, 'NEW')

  if (props.posMode) emit('active-bill', null)
  nextTick(() => { newCodeInput.value?.focus() })
}

// POS screen: once the bill is paid, print it; closing the print popup clears for the next one
function printAndClear() {
  fetchRecentInvoices()
  pendingClearAfterPrint.value = true
  showPrintModal.value = true
}

// POS: a UPI queue row on the payment panel opens its bill, as a pick from the bill list would
function openBill(name) {
  return handleSelectSidebarItem({ name })
}

function focusBillList() {
  if (isSidebarCollapsed.value) isSidebarCollapsed.value = false
  nextTick(() => invoiceTemplateRef.value?.focusSelectedSidebarItem())
}

defineExpose({ printAndClear, focusBarcodeInput, openBill, focusBillList, handlePrint, handleModify })

function handleCancel() {
  const hasParty = customerId.value;
  const hasItems = activeItems.value.length > 0;

  if (props.isSubwindow) {
    if (!isReadOnly.value && (hasParty || hasItems)) {
      showExitWarning.value = true;
    } else {
      goBack();
    }
  } else {
    if (!isReadOnly.value && (hasParty || hasItems)) {
      showExitWarning.value = true;
    } else {
      if (activeItems.value.length === 0 || isReadOnly.value) {
        goBack();
      } else {
        focusBarcodeInput();
      }
    }
  }
}


// --- Export / Import CSV ---
const csvImportRef = ref(null)

function handleExport() {
  if (!items.value.length) return
  const header = ['item_code', 'item_name', 'qty', 'uom', 'rate', 'discount', 'tax_rate', 'amount']
  const rowsData = items.value
    .filter(i => !i.deleted)
    .map(i => [
      i.item_code,
      `"${(i.item_name || '').replace(/"/g, '""')}"`,
      i.qty,
      i.uom || 'Nos',
      i.rate,
      i.discount || 0,
      i.tax_rate != null ? i.tax_rate : 0,
      i.amount,
    ].join(','))
  const csv = [header.join(','), ...rowsData].join('\n')
  const blob = new Blob([csv], { type: 'text/csv' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `${invoiceNo.value || 'sales-invoice'}-items.csv`
  a.click()
  URL.revokeObjectURL(url)
}

function handleImportClick() {
  if (isReadOnly.value) return
  csvImportRef.value.value = ''
  csvImportRef.value.click()
}

function onCsvFileSelected(e) {
  const file = e.target.files[0]
  if (!file) return
  const reader = new FileReader()
  reader.onload = (ev) => {
    const lines = ev.target.result.split('\n').map(l => l.trim()).filter(Boolean)
    if (lines.length < 2) { alert('CSV has no data rows.'); return }
    const header = lines[0].split(',').map(h => h.trim().toLowerCase())
    const idx = (col) => header.indexOf(col)
    const parsed = []
    for (let i = 1; i < lines.length; i++) {
      // handle quoted fields
      const cols = lines[i].match(/(".*?"|[^,]+)(?=,|$)/g) || []
      const get = (col) => (cols[idx(col)] || '').replace(/^"|"$/g, '').replace(/""/g, '"').trim()
      const item_code = get('item_code')
      if (!item_code) continue
      const qty = parseFloat(get('qty')) || 1
      const rate = parseFloat(get('rate')) || 0
      const discount = parseFloat(get('discount')) || 0
      const tax_rate = parseFloat(get('tax_rate')) || 0
      const effectiveRate = discount > 0 ? parseFloat((rate * (1 - getDiscPrecision(discount) / 100)).toFixed(precision)) : rate
      parsed.push({
        item_code,
        item_name: get('item_name') || item_code,
        qty,
        uom: get('uom') || 'Nos',
        rate,
        _base_rate: rate,
        price_list_rate: rate,
        discount,
        tax_rate,
        deleted: false,
        _is_free: effectiveRate === 0,
        amount: parseFloat((qty * effectiveRate).toFixed(precision)),
        _rowKey: makeRowKey()
      })
    }
    if (!parsed.length) { alert('No valid rows found in CSV.'); return }
    if (items.value.length && !confirm(`Replace ${items.value.filter(i => !i.deleted).length} existing item(s) with ${parsed.length} imported row(s)?`)) return
    items.value = parsed
  }
  reader.readAsText(file)
}

function handleJump(targetNo) {
  if (items.value.length === 0) return
  let idx = Math.max(0, Math.min(targetNo - 1, items.value.length - 1))
  focusRow(idx)
}

function detectPriceChange(item, focusTarget) {
  const cached = lookupItemInCache(item.item_code)
  if (!cached) return false

  // standard_rate = UOM-specific rate for the currently selected price list — used by CustomerPrice to compute factor
  const standardRate = getItemRateForPriceList(cached, item.uom)
  const currentRate = parseFloat(item.rate || 0)
  const currentDiscount = parseFloat(item.discount || 0)

  // effective rate the user intends (discount applied to standard if only discount changed)
  const effectiveRate = currentDiscount > 0.001
    ? parseFloat((standardRate * (1 - getDiscPrecision(currentDiscount) / 100)).toFixed(precision))
    : currentRate

  const priceListStandard = modifiedRate(standardRate, item.item_code)
  const rateChanged = Math.abs(priceListStandard - currentRate) > 0.001
  const discountChanged = Math.abs(currentDiscount) > 0.001

  if (rateChanged || discountChanged) {
    priceDetectData.value = {
      ...item,
      standard_rate: standardRate,   // base price list rate → CustomerPrice computes factor from this
      current_rate: effectiveRate     // what the user actually wants
    }
    postModalFocusTarget.value = focusTarget
    showPriceDetectModal.value = true
    return true
  }
  return false
}

function onCustomerPriceSaved(freshPricing) {
  if (freshPricing && Object.keys(freshPricing).length) {
    customerPricing.value = freshPricing
  }
  dismissPriceModal()
}

async function updatePriceList() {
  if (!priceDetectData.value) return
  try {
    await frappeGet('ssplbilling.api.pricelist_api.update_item_price', {
      item_code: priceDetectData.value.item_code,
      price_list: priceList.value,
      rate: priceDetectData.value.rate,
      uom: priceDetectData.value.uom || ''
    })
    dismissPriceModal()
  } catch (e) {
    console.error('Failed to update price list:', e)
    dismissPriceModal()
  }
}

function dismissPriceModal() {
  showPriceDetectModal.value = false
  const target = postModalFocusTarget.value
  if (target) {
    if (target.type === 'row') focusRow(target.index)
    else focusBarcodeInput()
  }
  priceDetectData.value = null
  postModalFocusTarget.value = null
}

function handleItemEntry() {
  if (isReadOnly.value) return
  if (!newItemCode.value) return
  if (quickSearchResults.value.length > 0 && quickSearchRef.value) return

  const code = newItemCode.value.trim()
  const match = lookupBillableItem(code)

  if (!match) {
    openItemSearch(code)
    return
  }

  setPendingItem({
    item_code: match.item_code, item_name: match.item_name, qty: 0,
    rate: getItemRateForPriceList(match, match.uom), uom: match.uom || 'Nos',
    discount: 0, tax_rate: match.tax_rate || 0, deleted: false
  })
}

function onNewCodeInput() {
  const code = newItemCode.value.trim()
  if (newItemCode.value === '  ') {
    quickSearchResults.value = [{ item_code: 'DUMMY' }]
    quickSearchAnchor.value = newCodeInput.value
  } else if (code.length >= 2) {
    const rawResults = searchBillableItems(code)
    quickSearchResults.value = rawResults.map(item => ({
      ...item,
      has_history: hasHistory(item.item_code)
    }))
    quickSearchAnchor.value = newCodeInput.value
  } else {
    quickSearchResults.value = []
  }
}

function handleNewCodeKeydown(e) {
  if (e.key === 'Enter') {
    const now = serverNow().getTime()
    const isDouble = (now - lastEnterTime.value < 400)
    lastEnterTime.value = now

    if (isDouble) {
      e.preventDefault()
      cancelPendingItem(true)
      newItemCode.value = ''
      quickSearchResults.value = []
      lastEnterTime.value = 0
      return
    }
  }

  if (e.key === 'ArrowRight') { e.preventDefault(); openItemSearch(newItemCode.value.trim()); return }

  if (quickSearchResults.value.length > 0 && quickSearchRef.value) {
    if (e.key === 'ArrowUp' || e.key === 'ArrowDown') {
      e.preventDefault(); quickSearchRef.value.handleQuickSearchKeydown(e); return
    } else if (e.key === 'Enter') {
      e.preventDefault()
      quickSearchRef.value.handleQuickSearchKeydown(e)
      return
    } else if (e.key === 'Escape') {
      e.preventDefault(); quickSearchResults.value = []; return
    }
  }

  if (e.key === 'Enter') {
    if (!newItemCode.value) return
    handleItemEntry()
  }

  else if (e.key === 'Escape') {
    e.preventDefault()
    e.stopPropagation()
    handleCancel()
  }

  else if (e.key === 'ArrowUp' && items.value.length > 0) { e.preventDefault(); focusRow(items.value.length - 1) }
  else if (e.key === 'End') { e.preventDefault(); invoiceTemplateRef.value?.focusDiscountPct() }
}

function handlePendingQtyKeydown(e) {
  if (e.key === 'Enter') {
    if (pendingItem.value.qty) {
      e.preventDefault()
      confirmPendingItem()
    }
  } else if (e.key === 'Escape') {
    cancelPendingItem()
  } else if (e.key === 'ArrowRight') {
    e.preventDefault(); openItemSearch(pendingItem.value.item_code); return
  } else if (e.key === 'Backspace' && (!pendingItem.value.qty || pendingItem.value.qty === 0)) {
    e.preventDefault()
    cancelPendingItem()
  }
}

function handleRowKeydown(e, idx) {
  const item = items.value[idx]
  if (e.target.tagName === 'INPUT' || e.target.tagName === 'SELECT') return
  // Keys the open UOM picker does not use must not act on the row (or delete it by shortcut)
  if (editingRowIdx.value === idx && editingField.value === 'uom') {
    if (['Delete', 'Home', 'End'].includes(e.key)) { e.preventDefault(); e.stopPropagation() }
    return
  }
  if (e.key === 'ArrowRight') { e.preventDefault(); openItemSearch(item.item_code, idx) }
  else if (e.key === 'Enter' && !item.deleted && !item._is_free) { e.preventDefault(); focusEditField('code', idx) }
  else if (e.key === 'ArrowDown') { e.preventDefault(); if (idx < items.value.length - 1) focusRow(idx + 1, 'down'); else focusBarcodeInput() }
  else if (e.key === 'ArrowUp') { e.preventDefault(); if (idx > 0) focusRow(idx - 1, 'up') }
  else if (e.key === 'End') {
    e.preventDefault()
    if (idx === items.value.length - 1) focusBarcodeInput()
    else focusRow(items.value.length - 1, 'down')
  }
  else if (e.key === 'Home') { e.preventDefault(); focusRow(0, 'up') }
  else if (e.key === 'Escape') {
    e.preventDefault()
    e.stopPropagation()
    if (activeItems.value.length === 0 || props.isSubwindow) {
      goBack()
    } else {
      focusBarcodeInput()
    }
  }
  // stopPropagation: shortcutManager also binds DELETE and would toggle the row right back
  else if (e.key === 'Delete') { e.preventDefault(); e.stopPropagation(); deleteItem(idx) }
}

function focusEditField(field, idx) {
  if (isReadOnly.value) return
  if (items.value[idx]?.deleted || items.value[idx]?._is_free) return
  revertTypedCode()
  if (editingRowIdx.value !== idx) {
    originalRowCode.value = items.value[idx].item_code
  }
  editingRowIdx.value = idx; editingField.value = field; selectedRowIdx.value = idx
  const inputMap = { code: editCodeInput, qty: editQtyInput, uom: editUomPicker, rate: editRateInput, disc: editDiscInput }
  nextTick(() => {
    const el = inputMap[field]?.value
    if (!el) return
    el.focus({ preventScroll: true })
    if (el.select) el.select()
    scrollRowToEdge(idx)
  })
}

function exitEditMode(idx, cancel = false) {
  revertTypedCode()
  if (cancel && items.value[idx] && !items.value[idx].item_code) {
    items.value[idx].item_code = originalRowCode.value
  }
  recalcAmount(idx); editingRowIdx.value = -1; editingField.value = null
  quickSearchResults.value = []; editQuickSearchRowIdx.value = null
  nextTick(() => { focusRow(idx) })
}

function getItemUoms(itemCode) {
  const cached = lookupItemInCache(itemCode)
  if (!cached || !cached.uoms) return []
  return cached.uoms.map(u => u.uom)
}

// Item entry order: item, UOM (multi-UOM items only), qty, rate, discount
function focusAfterItem(idx) {
  const multiUom = getItemUoms(items.value[idx]?.item_code).length > 1
  focusEditField(multiUom ? 'uom' : 'qty', idx)
}

function onUomChange(idx, uom) {
  const item = items.value[idx]
  // Re-picking the same UOM must not reprice the row
  if (!item || item.uom === uom) return
  item.uom = uom
  if (isReturn.value) {
    const history = getHistoryRateAndDiscount(item.item_code, item.uom)
    if (history) {
      item.rate = history.rate
      item._base_rate = history.rate
      item.discount = history.discount
      recalcAmount(idx)
      return
    }
  }
  const cached = lookupItemInCache(item.item_code)
  if (cached) {
    const newRate = getItemRateForPriceList(cached, item.uom, item.batch_no)
    item._base_rate = newRate
    item.rate = modifiedRate(newRate, item.item_code)
    // The row now carries the price list rate again, so it is no longer an
    // override and must follow later reprices.
    item._rate_overridden = false
    recalcAmount(idx)
  }
}

function finishRowEdit(idx) {
  const item = items.value[idx]
  if (item && isReturn.value) item.qty = -Math.abs(item.qty || 0)
  recalcAmount(idx); editingRowIdx.value = -1; editingField.value = null

  let nextRowIdx = -1
  for (let j = idx + 1; j < items.value.length; j++) {
    const nextItem = items.value[j]
    if (nextItem && !nextItem._is_free && !nextItem.deleted) {
      nextRowIdx = j
      break
    }
  }

  const nextTarget = nextRowIdx !== -1
    ? { type: 'row', index: nextRowIdx } 
    : { type: 'barcode' }

  if (!detectPriceChange(item, nextTarget)) {
    if (nextTarget.type === 'row') focusRow(nextTarget.index)
    else focusBarcodeInput()
  }
}

function recalcAmount(idx) {
  const item = items.value[idx]
  if (!item) return
  const netRate = parseFloat(((item.rate || 0) * (1 - getDiscPrecision(item.discount) / 100)).toFixed(precision))
  item.amount = parseFloat(((item.qty || 0) * netRate).toFixed(precision))
}

// Only a markup (modifier above 1) moves the row rates. A modifier below 1 leaves
// the rates at the price list and is given as a bill discount instead — see
// modifierDiscountPct().
function effectiveModifier() {
  const mod = (!ignoreModifier.value && customerModifier.value != null) ? parseFloat(customerModifier.value) : 1
  return mod > 1 ? mod : 1
}

// Bill discount % from the customer's Discount % field, or (for a customer saved
// before that field existed) implied by a party modifier below 1 (0.9 → 10).
function modifierDiscountPct() {
  if (ignoreModifier.value) return 0
  const disc = parseFloat(customerDiscount.value)
  if (disc > 0 && disc < 100) return parseFloat(disc.toFixed(2))
  const mod = parseFloat(customerModifier.value)
  if (!(mod > 0 && mod < 1)) return 0
  return parseFloat(((1 - mod) * 100).toFixed(2))
}

// The bill discount % this page last set from the party modifier. Lets a party
// change or Ignore Modifier take back its own discount without touching one the
// operator typed in.
let autoModifierDiscount = 0

function clearModifierDiscount() {
  if (autoModifierDiscount > 0 && (parseFloat(discountPct.value) || 0) === autoModifierDiscount) {
    discountPct.value = ''
  }
  autoModifierDiscount = 0
}

function applyModifierDiscount() {
  // Return rows are priced from the original bill, net of its bill discount.
  if (isReturn.value) return
  const next = modifierDiscountPct()
  if (next > 0) {
    discountPct.value = next
    discountDirectAmt.value = ''
    autoModifierDiscount = next
  } else {
    clearModifierDiscount()
  }
}

// A marked-up rate (party modifier above 1) is rounded to the nearest whole rupee.
function roundMarkedUp(rate) {
  return effectiveModifier() > 1 ? Math.round(rate) : parseFloat(rate.toFixed(precision))
}

function applyModifierToRate(baseRate) {
  return roundMarkedUp((baseRate || 0) * effectiveModifier())
}

// Row rate for a price list rate: party modifier times the per-item customer factor.
function modifiedRate(baseRate, item_code) {
  return roundMarkedUp((baseRate || 0) * combinedFactor(item_code))
}

function combinedFactor(item_code) {
  const globalFactor = effectiveModifier()
  let cpFactor = customerPricing.value[item_code]
  if (cpFactor === 0) cpFactor = 1
  
  const factor = cpFactor != null ? globalFactor * cpFactor : globalFactor
  return factor === 0 ? 1 : factor
}

// Batch-wise prices: item_code -> batch_no -> { price_list: rate in stock UOM }.
// Filled by the batch picker and when a bill loads; a batch without a price in the list uses the normal rate.
const batchPrices = {}

function rememberBatchPrices(itemCode, batchNo, prices) {
  if (!itemCode || !batchNo) return
  ;(batchPrices[itemCode] ||= {})[batchNo] = { ...(prices || {}) }
}

async function loadBatchPricesForRows(rows) {
  const codes = [...new Set(rows.filter(r => r.batch_no).map(r => r.item_code))]
  if (!codes.length) return
  try {
    const map = await fetchBatchPriceLookup(codes)
    for (const [code, batches] of Object.entries(map || {})) {
      for (const [batchNo, prices] of Object.entries(batches)) rememberBatchPrices(code, batchNo, prices)
    }
  } catch (e) {
    console.warn('Batch prices not loaded:', e)
  }
}

// Get price for the currently selected price list from the cache
function getItemRateForPriceList(cachedItem, uom = null, batchNo = '') {
  if (!cachedItem) return 0
  const plName = priceList.value
  const targetUom = uom || cachedItem.uom || 'Nos'

  // 0. The batch's own price (kept in stock UOM) wins
  const batchRate = batchNo ? batchPrices[cachedItem.item_code]?.[batchNo]?.[plName] : null
  if (batchRate != null) {
    const cf = parseFloat((cachedItem.uoms || []).find(u => u.uom === targetUom)?.conversion_factor) || 1
    return parseFloat((batchRate * cf).toFixed(precision))
  }

  // 1. Check per-UOM overrides first
  if (cachedItem.uom_price_lists?.[plName]?.[targetUom] != null) {
    return cachedItem.uom_price_lists[plName][targetUom]
  }

  // 2. Check direct price_lists array (base rates)
  const plEntry = (cachedItem.price_lists || []).find(p => p.name === plName)
  if (plEntry) return plEntry.rate

  // 3. Fallback to the main 'price' field
  // If the lastSync was for this price list, cachedItem.price is correct.
  // Otherwise, it might be from a previous price list.
  return parseFloat(cachedItem.price || 0)
}

function updateTableRates() {
  if (isReturn.value) return
  items.value.forEach((item, idx) => {
    if (item.deleted || item._rate_overridden) return
    const cached = lookupItemInCache(item.item_code)
    if (cached) {
      const newRate = getItemRateForPriceList(cached, item.uom, item.batch_no)
      item._base_rate = newRate
      item.rate = modifiedRate(newRate, item.item_code)
      recalcAmount(idx)
    }
  })
}

// Negate / restore all row qtys when Sale Return is toggled
watch(isReturn, (val) => {
  items.value.forEach((item, idx) => {
    if (item.deleted || item._is_free) return
    item.qty = val ? -Math.abs(item.qty || 0) : Math.abs(item.qty || 0)
    
    if (val) {
      const history = getHistoryRateAndDiscount(item.item_code, item.uom)
      if (history) {
        item.rate = history.rate
        item._base_rate = history.rate
        item.discount = history.discount
      }
    } else {
      // Restore normal pricing if toggled OFF? 
      // User probably wants to keep current prices if they manually edited, 
      // but usually toggling Return OFF means going back to standard billing.
      const cached = lookupItemInCache(item.item_code)
      if (cached) {
        const base = getItemRateForPriceList(cached, item.uom, item.batch_no)
        item._base_rate = base
        item.rate = modifiedRate(base, item.item_code)
        // discount is reapplied by useDiscountRules unless the operator ticked Ignore Rule
      }
    }
    recalcAmount(idx)
  })
  if (pendingItem.value) {
    pendingItem.value.qty = val ? -Math.abs(pendingItem.value.qty || 0) : Math.abs(pendingItem.value.qty || 0)
    if (val) {
      const history = getHistoryRateAndDiscount(pendingItem.value.item_code, pendingItem.value.uom)
      if (history) {
        pendingItem.value.rate = history.rate
        pendingItem.value.discount = history.discount
      }
    }
  }
  if (!isLoadingBill.value) {
    if (val) clearModifierDiscount()
    else applyModifierDiscount()
  }
})

// Reprice all rows when price list is changed in settings panel
watch(priceList, (newList) => {
  if (!newList || isLoadingBill.value) return
  localStorage.setItem('wb-pricelist-selected', newList) // Persist selection
  
  // 1. Update UI INSTANTLY using whatever is already in the local cache
  updateTableRates()
  
  // 2. Refresh cache in background to ensure latest rates from server
  refreshItemCache('Sales', newList, warehouse.value)
    .then(() => {
      // 3. Re-run update once background sync completes to catch any changed values.
      // Re-check the guard: a saved bill may have been opened while this was in
      // flight, and repricing it here would overwrite the stored rates.
      if (isLoadingBill.value || priceList.value !== newList) return
      updateTableRates()
    })
    .catch(e => console.warn('[SalesInvoice] Background price refresh failed:', e))
})

// Chosen from the party-change warning, or from the Refresh Prices button.
// Clears both freeze flags: the operator is explicitly asking for the price
// list, the pricing rules and the party modifier to win.
async function applyCustomerPricingToRows() {
  showRepriceChoice.value = false
  if (!customerId.value) return
  items.value.forEach(i => { i._retain_rate = false; i._rate_overridden = false })
  ignoreModifier.value = false
  try {
    const data = await frappeGet('ssplbilling.api.customer_pricing_api.get_customer_pricing', { customer: customerId.value })
    customerPricing.value = data || {}
  } catch (e) {
    customerPricing.value = {}
  }
  reapplyCustomerPricing()
  applyModifierDiscount()
  focusMopAfterPartyChange()
}

function retainCurrentRates() {
  showRepriceChoice.value = false
  items.value.forEach(i => { if (!i.deleted) i._retain_rate = true })
  focusMopAfterPartyChange()
}

// Hand focus back to where a party change normally leaves it, now that the
// warning has been answered.
function focusMopAfterPartyChange() {
  setTimeout(() => {
    invoiceTemplateRef.value?.focusMop()
  }, 150)
}

function reapplyCustomerPricing() {
  if (isReturn.value) return
  items.value.forEach((item, idx) => {
    if (item.deleted || item._is_free || item._rate_overridden || item._retain_rate) return
    const base = item.price_list_rate || item._base_rate || item.rate
    item._base_rate = base
    item.rate = modifiedRate(base, item.item_code)
    item._cp_applied = customerPricing.value[item.item_code] != null
    recalcAmount(idx)
  })
}

watch(ignoreModifier, () => {
  // loadBill sets ignoreModifier from customer_rate_multiplier in the same
  // synchronous block that assigns items.value, so an unguarded callback
  // reprices the rows it just loaded.
  if (isReturn.value || isLoadingBill.value) return
  applyModifierDiscount()
  items.value.forEach(item => {
    if (item._rate_overridden) return
    const base = item._base_rate ?? item.rate
    item._base_rate = base
    item.rate = modifiedRate(base, item.item_code)
    item.amount = parseFloat(((item.qty || 0) * item.rate * (1 - getDiscPrecision(item.discount) / 100)).toFixed(precision))
  })
})

watch(halfTaxDiscount, (enabled) => {
  if (isLoadingBill.value) return
  items.value = items.value.map(item => {
    if (item.deleted) return item
    if (enabled) {
      const t = item.tax_rate || 0
      const disc = t > 0 ? parseFloat(((t / (2 * (100 + t))) * 100).toFixed(precision)) : 0
      return { ...item, discount: disc }
    } else {
      return { ...item, discount: 0 }
    }
  })
})

function scrollRowToEdge(idx, direction) {
  scrollInvoiceRowIntoView(rowRefs.value[idx], direction)
}

// ── View mode (submitted bills): browse item rows read-only, no column editing ──
function startViewMode() {
  if (!items.value.length) return
  // Esc hands focus back to whatever opened view mode (the View button)
  viewReturnFocus = document.activeElement
  isViewing.value = true
  focusRow(0, 'up')
}

function exitViewMode() {
  isViewing.value = false
  selectedRowIdx.value = -1
}

function handleViewRowKeydown(e, idx) {
  const last = items.value.length - 1
  const moves = { ArrowDown: idx + 1, ArrowUp: idx - 1, PageDown: idx + 10, PageUp: idx - 10, Home: 0, End: last }
  if (e.key in moves) {
    e.preventDefault()
    e.stopPropagation()
    const next = Math.min(Math.max(moves[e.key], 0), last)
    if (next !== idx) focusRow(next, next > idx ? 'down' : 'up')
  } else if (e.key === 'Escape') {
    e.preventDefault()
    e.stopPropagation()
    exitViewMode()
    if (viewReturnFocus?.isConnected) viewReturnFocus.focus()
  } else if (['Enter', 'ArrowLeft', 'ArrowRight', 'Delete', 'Backspace'].includes(e.key)) {
    // Read mode: no column editing, item search or row deletion
    e.preventDefault()
    e.stopPropagation()
  }
}

function handleViewRowFocusOut(e) {
  // Leave view mode once focus moves anywhere other than another item row
  if (!rowRefs.value.includes(e.relatedTarget)) exitViewMode()
}

function focusRow(idx, direction = null) {
  selectedRowIdx.value = idx
  nextTick(() => {
    const el = rowRefs.value[idx]
    if (!el) return
    el.focus({ preventScroll: true })
    scrollRowToEdge(idx, direction)
  })
}
function focusBarcodeInput() { selectedRowIdx.value = -1; nextTick(() => { newCodeInput.value?.focus() }) }

function deleteItem(idx) {
  if (isViewing.value) return
  if (isReadOnly.value) return
  const item = items.value[idx]; if (!item) return
  item.deleted = !item.deleted
  if (item.deleted && editingRowIdx.value === idx) { editingRowIdx.value = -1; editingField.value = null }
  
  if (item.deleted) {
    let nextIdx = -1
    for (let i = idx + 1; i < items.value.length; i++) {
      if (!items.value[i].deleted) {
        nextIdx = i
        break
      }
    }
    if (nextIdx === -1) {
      for (let i = idx - 1; i >= 0; i--) {
        if (!items.value[i].deleted) {
          nextIdx = i
          break
        }
      }
    }
    if (nextIdx !== -1) {
      focusRow(nextIdx)
    } else {
      focusBarcodeInput()
    }
  }
}

// ── Multi Edit (tax cleanup) ────────────────────────────────────────────────
// Offered when this counter bills into the AE alternative company itself (wb-company =
// ae-alternative_company): rows can be dropped by GST status or by tax rate before saving.
const billingCompany = ref(localStorage.getItem('wb-company') || '')
const alternativeCompany = ref(localStorage.getItem('ae-alternative_company') || '')
function readCompanyKeys(e) {
  if (e && e.key && e.key !== 'wb-company' && e.key !== 'ae-alternative_company') return
  billingCompany.value = localStorage.getItem('wb-company') || ''
  alternativeCompany.value = localStorage.getItem('ae-alternative_company') || ''
}
onMounted(() => window.addEventListener('storage', readCompanyKeys))
// Settings sync writes these keys in this same tab (no storage event): re-read as rows change.
watch(() => activeItems.value.length, () => readCompanyKeys())
onUnmounted(() => window.removeEventListener('storage', readCompanyKeys))

const showTaxCleanup = computed(() =>
  !!billingCompany.value
  && billingCompany.value === alternativeCompany.value
  && !isReadOnly.value
)

// E-Way Bill button: when an AE alternative company is set, only that company's counter
// (wb-company = ae-alternative_company) gets it; with no AE company it shows everywhere.
const ewayCompanyAllowed = computed(() => {
  const ae = (alternativeCompany.value || '').trim().toLowerCase()
  if (!ae) return true
  return (billingCompany.value || '').trim().toLowerCase() === ae
})

// Multi Edit keys: 'gst', 'nongst', and 'rate:<n>' for the row's tax rate (0 = Exempt).
function taxCleanupKeysOf(item) {
  const keys = []
  const gst = itemGstStatus.value[item.item_code]
  if (gst === true) keys.push('gst')
  else if (gst === false) keys.push('nongst')
  keys.push(`rate:${parseFloat(item.tax_rate) || 0}`)
  return keys
}

const showMultiEdit = ref(false)
watch(showTaxCleanup, (v) => { if (!v) showMultiEdit.value = false })

// Ticked Multi Edit categories, and the rows Multi Edit itself removed (so unticking brings
// back only those, never a row the operator deleted by hand).
const multiEditChecked = ref([])
const multiEditRemoved = ref(new Set())

// Rows Multi Edit works on: those still on the bill plus those it removed.
function multiEditCandidates() {
  return items.value.filter(item => !item.deleted || multiEditRemoved.value.has(item))
}
const multiEditRows = computed(() => multiEditCandidates().map(item => ({ keys: taxCleanupKeysOf(item) })))

// A row is removed while any ticked category matches it: one that is both Non-GST and 5%
// comes back only when both are unticked.
function toggleMultiEdit(key, on) {
  if (isReadOnly.value || isLoadingBill.value || submitting.value) return
  const checked = new Set(multiEditChecked.value)
  if (on) checked.add(key)
  else checked.delete(key)
  multiEditChecked.value = [...checked]

  const removed = new Set(multiEditRemoved.value)
  for (const item of multiEditCandidates()) {
    const remove = taxCleanupKeysOf(item).some(k => checked.has(k))
    if (remove && !item.deleted) {
      item.deleted = true
      removed.add(item)
      const idx = items.value.indexOf(item)
      if (editingRowIdx.value === idx) {
        editingRowIdx.value = -1
        editingField.value = null
      }
    } else if (!remove && removed.has(item)) {
      item.deleted = false
      removed.delete(item)
    }
  }
  multiEditRemoved.value = removed
}

// When the rows array is replaced keep only rows still on the bill: a new / loaded bill starts
// with nothing ticked, a re-mapped one (half-tax toggle keeps deleted rows as-is) keeps its state.
watch(() => items.value, (rows) => {
  const onBill = new Set(rows)
  const kept = new Set([...multiEditRemoved.value].filter(r => onBill.has(r)))
  multiEditRemoved.value = kept
  if (!kept.size) multiEditChecked.value = []
  if (!rows.some(r => r._rate_edit_from != null)) {
    rateEditPct.value = 0
    rateEditBase.value = 'rate'
  }
})

// Rate Edit: every row's rate × (1 − pct / 100), so a positive % lowers it and a negative %
// raises it. Always worked out from the rate the row had before Rate Edit (_rate_edit_from),
// so applying again never compounds and 0 % puts the rates back. An edited rate counts as an
// override, so a reprice / party change leaves it alone.
// base 'valuation': rate = cost per UOM × (1 + pct / 100) instead (a markup on valuation rate);
// rows with no valuation rate, or whose pre-Rate-Edit rate is not above it, keep that rate.
const rateEditPct = ref(0)
const rateEditBase = ref('rate')
const rateEditRows = computed(() => items.value.filter(i => !i.deleted && !i._is_free))
const rateEditValuationRows = computed(() => rateEditRows.value.filter(i => rateEditValuationCost(i) != null))

// Cost per UOM a valuation Rate Edit works from, or null when the row has no valuation rate or
// its pre-Rate-Edit rate is not above it (those rows are left alone).
function rateEditValuationCost(item) {
  const cost = rowCostPerUom(item)
  if (cost == null) return null
  return Number(item._rate_edit_from ?? item.rate) > cost ? cost : null
}

function applyRateEdit(pct, base = 'rate') {
  if (isReadOnly.value || isLoadingBill.value || submitting.value) return
  pct = parseFloat(pct) || 0
  const byValuation = base === 'valuation'
  if (byValuation ? pct <= -100 : pct >= 100) return
  const reset = !byValuation && pct === 0
  items.value.forEach((item, idx) => {
    if (item._is_free) return
    const cost = byValuation ? rateEditValuationCost(item) : null
    if (reset || (byValuation && cost == null)) {
      if (item._rate_edit_from == null) return
      item.rate = item._rate_edit_from
      item._rate_overridden = item._rate_edit_overridden
      delete item._rate_edit_from
      delete item._rate_edit_overridden
    } else {
      if (item.deleted) return
      if (item._rate_edit_from == null) {
        item._rate_edit_from = item.rate || 0
        item._rate_edit_overridden = !!item._rate_overridden
      }
      const rate = byValuation ? cost * (1 + pct / 100) : item._rate_edit_from * (1 - pct / 100)
      item.rate = parseFloat(rate.toFixed(precision))
      item._rate_overridden = true
    }
    recalcAmount(idx)
  })
  rateEditPct.value = reset ? 0 : pct
  rateEditBase.value = reset ? 'rate' : base
}

function closeMultiEdit() {
  showMultiEdit.value = false
  const nextIdx = items.value.findIndex(item => !item.deleted)
  if (nextIdx >= 0) focusRow(nextIdx)
  else focusBarcodeInput()
}

function deleteNonGstItems() {
  if (isReadOnly.value || isLoadingBill.value || submitting.value) return
  let changed = false
  items.value.forEach((item, idx) => {
    if (item.deleted || itemGstStatus.value[item.item_code] !== false) return
    item.deleted = true
    changed = true
    if (editingRowIdx.value === idx) {
      editingRowIdx.value = -1
      editingField.value = null
    }
  })
  if (!changed) return
  const nextIdx = items.value.findIndex(item => !item.deleted)
  if (nextIdx >= 0) focusRow(nextIdx)
  else focusBarcodeInput()
}

function onQuickSearchRefresh() {
  // After cache refresh, re-run search if there's a query
  if (newItemCode.value) {
    quickSearchResults.value = searchBillableItems(newItemCode.value)
  }
}

function onQuickSearchSelect(item) {
  if (!item) return
  
  // Capture the query used to find this item
  const currentQuery = editQuickSearchRowIdx.value !== null 
    ? (items.value[editQuickSearchRowIdx.value]?.item_code || '').trim()
    : newItemCode.value.trim()
    
  // If the query was a barcode, lookupItemInCache will return the item with that barcode's specific UOM
  const barcodeMatch = lookupItemInCache(currentQuery)
  const finalItem = (barcodeMatch && barcodeMatch.item_code === item.item_code) ? barcodeMatch : item

  quickSearchResults.value = []
  if (editQuickSearchRowIdx.value !== null) {
    const rowIdx = editQuickSearchRowIdx.value
    editQuickSearchRowIdx.value = null
    requestItemChange(rowIdx, finalItem)
    return
  }
  newItemCode.value = ''
  setPendingItem({
    item_code: finalItem.item_code, item_name: finalItem.item_name, qty: 0, rate: getItemRateForPriceList(finalItem, finalItem.uom),
    uom: finalItem.uom || 'Nos', discount: 0, tax_rate: finalItem.tax_rate || 0, deleted: false
  })
}

// Conversion factor of `uom` for an item (how many stock UOMs one `uom` holds).
// Stock UOM is not always present in the UOM Conversion Detail table, so it is
// resolved from the cached item's own uom (which is the stock uom) first.
function getUomConversionFactor(itemCode, uom) {
  if (!uom) return null
  const cached = lookupItemInCache(itemCode)
  if (!cached) return null
  if (cached.uom && uom === cached.uom) return 1
  const match = (cached.uoms || []).find(u => u.uom === uom)
  const cf = parseFloat(match?.conversion_factor)
  return cf > 0 ? cf : null
}

// Share of the original bill's additional (bill-level) discount carried by a history
// row. It never reaches sii.rate, so without this a return refunds the pre-discount
// rate. Computed server-side from net_amount / (net_amount + distributed discount).
function getBillDiscountFactor(row) {
  const factor = parseFloat(row?.bill_discount_factor)
  return factor > 0 && factor <= 1 ? factor : 1
}

// Last sale rate/discount for a return row. Prefers a history row billed in the
// same UOM; otherwise converts the newest row's rate to the requested UOM.
// The returned rate is net of the original bill's additional discount.
// Returns null when the rate cannot be trusted for that UOM, so the caller falls
// back to normal price-list pricing instead of using a wrong-UOM rate.
function getHistoryRateAndDiscount(itemCode, uom) {
  const history = getItemHistoryFromCache(itemCode)
  if (!history || history.length === 0) return null

  // A row's rate is stored net of its own discount, while item.rate here is gross and
  // recalcAmount re-applies the discount — so the pre-discount rate is what to hand back.
  const grossRateOf = (row) => {
    const gross = parseFloat(row.gross_rate)
    return gross > 0 ? gross : row.rate
  }
  const discountOf = (row) => (parseFloat(row.gross_rate) > 0 ? row.discount : 0)

  const priced = (row, rate) => ({
    rate: parseFloat((rate * getBillDiscountFactor(row)).toFixed(precision)),
    discount: discountOf(row)
  })

  // history is sorted newest first, so the first match is the latest one
  const exact = uom ? history.find(h => h.uom === uom) : null
  if (exact) return priced(exact, grossRateOf(exact))

  const last = history[0]
  if (!uom || !last.uom || last.uom === uom) return priced(last, grossRateOf(last))

  const cfTarget = getUomConversionFactor(itemCode, uom)
  const cfHist = parseFloat(last.conversion_factor) > 0
    ? parseFloat(last.conversion_factor)
    : getUomConversionFactor(itemCode, last.uom)
  if (!cfTarget || !cfHist) return null

  return priced(last, (grossRateOf(last) / cfHist) * cfTarget)
}

// ─── Item change on a billed row (new and saved bills) ───────────────────────
const itemChangeMessage = computed(() => {
  const c = itemChange.value
  if (!c) return ''
  return `Change ${c.fromCode} (${c.fromName}) to ${c.item.item_code} (${c.item.item_name})?`
})

function applyItemAndFocus(rowIdx, item) {
  if (applyItemToRow(rowIdx, item)) return
  focusAfterItem(rowIdx)
}

// Every replacement of a row's item goes through here and asks first
function requestItemChange(rowIdx, item) {
  const row = items.value[rowIdx]
  if (!row) return
  const fromCode = originalRowCode.value
  if (!fromCode || fromCode === item.item_code) {
    applyItemAndFocus(rowIdx, item)
    return
  }
  // The code input is bound to the row, so put the billed code back until confirmed
  row.item_code = fromCode
  itemChange.value = { row, item, fromCode, fromName: row.item_name }
}

function confirmItemChange() {
  const { row, item } = itemChange.value
  itemChange.value = null
  // The bill can be saved or cleared by shortcut while the warning is open
  const rowIdx = items.value.indexOf(row)
  if (rowIdx === -1 || row.deleted || isReadOnly.value) return
  const batchPickerOpened = applyItemToRow(rowIdx, item)
  // The accepted item is now the row's item: it must not be asked about or reverted again
  originalRowCode.value = item.item_code
  if (!batchPickerOpened) focusAfterItem(rowIdx)
}

function cancelItemChange() {
  const { row } = itemChange.value
  itemChange.value = null
  const rowIdx = items.value.indexOf(row)
  if (rowIdx === -1) return
  // Select the line itself, not its code input
  if (editingRowIdx.value === rowIdx) exitEditMode(rowIdx)
  else focusRow(rowIdx)
}

// A code typed but never picked must not replace the item silently
function revertTypedCode() {
  if (isReadOnly.value || editingField.value !== 'code') return
  const row = items.value[editingRowIdx.value]
  if (row && originalRowCode.value) row.item_code = originalRowCode.value
}

function applyItemToRow(rowIdx, item) {
  const row = items.value[rowIdx]
  if (!row) return
  const isSameItem = originalRowCode.value === item.item_code
  row.item_code = item.item_code
  row.item_name = item.item_name
  // Update UOM if it's a different item, OR if this specific match came from a barcode scan
  if (!isSameItem || item._from_barcode) {
    row.uom = item.uom || 'Nos'
  }
  row.tax_rate = item.tax_rate || 0

  if (!row._rowKey) row._rowKey = makeRowKey()

  if (!isSameItem) {
    const history = isReturn.value ? getHistoryRateAndDiscount(item.item_code, row.uom) : null
    if (history) {
      row.rate = history.rate
      row._base_rate = history.rate
      row.discount = history.discount
      row._rule_discount = null // prevent rule from overwriting if possible
    } else {
      const base = getItemRateForPriceList(item, row.uom)
      row._base_rate = base
      const cpFactor = customerPricing.value[item.item_code]
      row._cp_applied = cpFactor != null
      row.rate = modifiedRate(base, item.item_code)
      // row.discount is handled by useDiscountRules watcher
    }
    // A batch belongs to one item
    row.batch_no = ''
  }
  recalcAmount(rowIdx)
  // True when the batch picker took over; it hands focus back to the row itself
  if (!isSameItem && itemHasBatch(item.item_code)) {
    openBatchView({ type: 'row', index: rowIdx, afterItem: true })
    return true
  }
  return false
}

// ─── Batch selection ─────────────────────────────────────────────────────────
const showBatchView = ref(false)
const batchTarget = ref(null) // { type: 'pending' } | { type: 'row', index, afterItem }

function batchRequired(itemCode) {
  const cached = lookupItemInCache(itemCode)
  return !!Number(cached?.has_batch_no) && !Number(cached?.create_new_batch)
}

// Column only while the bill has a batch item, so ordinary bills keep their width
const showBatchColumn = computed(() =>
  items.value.some(i => !i.deleted && (i.batch_no || itemHasBatch(i.item_code)))
  || !!(pendingItem.value && itemHasBatch(pendingItem.value.item_code)))

const batchTargetItem = computed(() => {
  const t = batchTarget.value
  if (!t) return null
  return t.type === 'pending' ? pendingItem.value : items.value[t.index]
})

function openBatchView(target) {
  batchTarget.value = target
  showBatchView.value = true
}

function closeBatchView() {
  const t = batchTarget.value
  showBatchView.value = false
  batchTarget.value = null
  if (t?.type === 'pending') {
    focusPendingItem()
  } else if (t?.type === 'row') {
    if (t.afterItem) focusAfterItem(t.index)
    else focusEditField('qty', t.index)
  }
}

function onBatchSelected(batchNo, batch) {
  const item = batchTargetItem.value
  const t = batchTarget.value
  if (item) {
    item.batch_no = batchNo
    rememberBatchPrices(item.item_code, batchNo, batch?.prices)
    // Price the row from the batch (or back to the normal rate for a batch without its own price).
    // Returns keep their history rate and hand-typed rates stay.
    const cached = lookupItemInCache(item.item_code)
    if (cached && !isReturn.value && !item._rate_overridden && !item._is_free) {
      const base = getItemRateForPriceList(cached, item.uom, batchNo)
      item._base_rate = base
      item.rate = modifiedRate(base, item.item_code)
      if (t?.type === 'row') recalcAmount(t.index)
    }
  }
  closeBatchView()
}

function openItemSearch(query, targetRowIdx = null) {
  if (isReadOnly.value) return
  quickSearchResults.value = []
  editQuickSearchRowIdx.value = null
  // Search opened straight from a row (not while editing it): take that row's code as the original
  if (targetRowIdx !== null && editingRowIdx.value !== targetRowIdx) {
    revertTypedCode()
    // Close any other row's edit: originalRowCode can only describe one row
    editingRowIdx.value = -1
    editingField.value = null
    originalRowCode.value = items.value[targetRowIdx]?.item_code || ''
  }
  itemSearchTargetRowIdx.value = targetRowIdx
  itemSearchInitialQuery.value = query || ''
  showItemSearch.value = true
  nextTick(() => { itemSearchRef.value?.focus() })
}

function closeItemSearch() {
  showItemSearch.value = false
  const rowIdx = itemSearchTargetRowIdx.value
  itemSearchTargetRowIdx.value = null
  if (rowIdx !== null) {
    nextTick(() => { focusEditField('code', rowIdx) })
  } else {
    nextTick(() => { newCodeInput.value?.focus() })
  }
}

function onItemSearchSelect(item) {
  showItemSearch.value = false
  const rowIdx = itemSearchTargetRowIdx.value
  itemSearchTargetRowIdx.value = null
  
  // Re-check for barcode match to get correct UOM from the initial query
  const barcodeMatch = lookupItemInCache(itemSearchInitialQuery.value.trim())
  const finalItem = (barcodeMatch && barcodeMatch.item_code === item.item_code) ? barcodeMatch : item

  if (rowIdx !== null) {
    requestItemChange(rowIdx, finalItem)
    return
  }
  newItemCode.value = ''
  setPendingItem({
    item_code: finalItem.item_code, item_name: finalItem.item_name, qty: 0, rate: getItemRateForPriceList(finalItem, finalItem.uom),
    uom: finalItem.uom || 'Nos', discount: 0, tax_rate: finalItem.tax_rate || 0, deleted: false
  })
}

// Item clicked in the purchase history: goes to the row whose item code is being edited, else to
// the entry row. A row that is only highlighted keeps its item.
function onHistoryItemSelect(itemCode) {
  if (isReadOnly.value) return
  const item = lookupBillableItem(itemCode)
  if (!item) {
    alert(`${itemCode} is not available for billing.`)
    return
  }
  quickSearchResults.value = []
  editQuickSearchRowIdx.value = null
  const rowIdx = editingRowIdx.value
  if (rowIdx !== -1 && editingField.value === 'code') {
    requestItemChange(rowIdx, item)
    return
  }
  if (rowIdx !== -1) recalcAmount(rowIdx)
  editingRowIdx.value = -1
  editingField.value = null
  selectedRowIdx.value = -1
  newItemCode.value = ''
  setPendingItem({
    item_code: item.item_code, item_name: item.item_name, qty: 0, rate: getItemRateForPriceList(item, item.uom),
    uom: item.uom || 'Nos', discount: 0, tax_rate: item.tax_rate || 0, deleted: false
  })
}

function onItemSearchSelectMultiple(entries) {
  showItemSearch.value = false
  itemSearchTargetRowIdx.value = null

  for (const entry of entries) {
    const history = isReturn.value ? getHistoryRateAndDiscount(entry.item_code, entry.uom || 'Nos') : null
    let baseRate, rate, discount, cpApplied = false
    if (history) {
      baseRate = history.rate
      rate = history.rate
      discount = history.discount
    } else {
      baseRate = getItemRateForPriceList(entry, entry.uom) || 0
      cpApplied = customerPricing.value[entry.item_code] != null
      rate = modifiedRate(baseRate, entry.item_code)
      discount = 0
    }
    const qty = isReturn.value ? -Math.abs(entry.qty) : entry.qty
    const newItem = {
      item_code: entry.item_code, item_name: entry.item_name, qty, uom: entry.uom || 'Nos',
      rate: rate || 0, _base_rate: baseRate ?? rate ?? 0, _cp_applied: cpApplied,
      discount: discount || 0, tax_rate: entry.tax_rate || 0,
      amount: parseFloat((qty * (rate || 0)).toFixed(precision)),
      deleted: false, _rowKey: makeRowKey()
    }
    if (isReturn.value && discount != null) {
      newItem._rule_discount = discount
    }
    items.value.push(newItem)
  }

  newItemCode.value = ''
  quickSearchResults.value = []
  nextTick(() => { newCodeInput.value?.focus(); newCodeInput.value?.scrollIntoView({ block: 'nearest' }) })
}

function onEditCodeInput(rowIdx) {
  const code = (items.value[rowIdx]?.item_code || '').trim()
  if (code.length >= 2) {
    quickSearchResults.value = searchBillableItems(code)
    quickSearchAnchor.value = editCodeInput.value
    editQuickSearchRowIdx.value = rowIdx
  } else {
    quickSearchResults.value = []
    editQuickSearchRowIdx.value = null
  }
}

function onEditCodeKeydown(e, rowIdx) {
  if (quickSearchResults.value.length > 0 && quickSearchRef.value) {
    if (e.key === 'ArrowUp' || e.key === 'ArrowDown') {
      e.preventDefault(); quickSearchRef.value.handleQuickSearchKeydown(e); return
    } else if (e.key === 'Enter') {
      e.preventDefault()
      quickSearchRef.value.handleQuickSearchKeydown(e)
      return
    } else if (e.key === 'Escape') {
      e.preventDefault(); e.stopPropagation(); quickSearchResults.value = []; editQuickSearchRowIdx.value = null; return
    }
  }

  if (handleCellNavigation(e, rowIdx, 'code')) {
    return
  }

  if (e.key === 'ArrowRight') {
    e.preventDefault()
    openItemSearch((items.value[rowIdx]?.item_code || '').trim(), rowIdx)
    return
  }

  if (e.key === 'Enter') {
    e.preventDefault()
    const code = (items.value[rowIdx]?.item_code || '').trim()
    const match = lookupBillableItem(code)
    if (match) {
      requestItemChange(rowIdx, match)
    } else {
      openItemSearch(code, rowIdx)
    }
  } else if (e.key === 'Escape') {
    e.preventDefault()
    e.stopPropagation()
    quickSearchResults.value = []
    editQuickSearchRowIdx.value = null
    exitEditMode(rowIdx, true)
  }
}

function onEditQtyKeydown(e, idx) {
  if (handleCellNavigation(e, idx, 'qty')) {
    return
  }
  
  if (e.key === 'Enter') {
    e.preventDefault()
    const item = items.value[idx]
    if (item && item.qty) {
      focusEditField('rate', idx)
    }
  } else if (e.key === 'Escape') {
    e.preventDefault()
    e.stopPropagation()
    exitEditMode(idx, true)
  } else if (e.key === 'Backspace') {
    const item = items.value[idx]
    if (item && (!item.qty || item.qty === 0)) {
      e.preventDefault()
      focusEditField('code', idx)
    }
  }
}

function onEditRateKeydown(e, idx) {
  if (handleCellNavigation(e, idx, 'rate')) {
    return
  }

  if (e.key === 'Enter') {
    e.preventDefault()
    focusEditField('disc', idx)
  } else if (e.key === 'Escape') {
    e.preventDefault()
    e.stopPropagation()
    exitEditMode(idx, true)
  }
}

function onEditDiscKeydown(e, idx) {
  if (handleCellNavigation(e, idx, 'disc')) {
    return
  }

  if (e.key === 'Enter') {
    e.preventDefault()
    finishRowEdit(idx)
  } else if (e.key === 'Escape') {
    e.preventDefault()
    e.stopPropagation()
    exitEditMode(idx, true)
  }
}

function getNextField(currentField, itemCode) {
  const fields = ['code', 'qty', 'uom', 'rate', 'disc']
  const idx = fields.indexOf(currentField)
  if (idx === -1 || idx === fields.length - 1) return null
  const next = fields[idx + 1]
  if (next === 'uom' && getItemUoms(itemCode).length <= 1) {
    return getNextField('uom', itemCode)
  }
  return next
}

function getPrevField(currentField, itemCode) {
  const fields = ['code', 'qty', 'uom', 'rate', 'disc']
  const idx = fields.indexOf(currentField)
  if (idx === -1 || idx === 0) return null
  const prev = fields[idx - 1]
  if (prev === 'uom' && getItemUoms(itemCode).length <= 1) {
    return getPrevField('uom', itemCode)
  }
  return prev
}

function handleCellNavigation(e, idx, field) {
  const item = items.value[idx]
  if (!item) return false

  let isAtStart = true
  let isAtEnd = true

  if (e.target && e.target.tagName === 'INPUT' && (e.target.type === 'text' || !e.target.type)) {
    try {
      isAtStart = e.target.selectionStart === 0
      isAtEnd = e.target.selectionStart === null || e.target.selectionStart === e.target.value?.length
    } catch (err) {
      isAtStart = true
      isAtEnd = true
    }
  }

  if (e.key === 'ArrowLeft') {
    if (isAtStart) {
      const prev = getPrevField(field, item.item_code)
      if (prev) {
        e.preventDefault()
        focusEditField(prev, idx)
        return true
      } else {
        let prevRowIdx = -1
        for (let j = idx - 1; j >= 0; j--) {
          const pItem = items.value[j]
          if (pItem && !pItem._is_free && !pItem.deleted) {
            prevRowIdx = j
            break
          }
        }
        if (prevRowIdx !== -1) {
          e.preventDefault()
          recalcAmount(idx)
          focusEditField('disc', prevRowIdx)
          return true
        }
      }
    }
  } else if (e.key === 'ArrowRight') {
    if (isAtEnd) {
      const next = getNextField(field, item.item_code)
      if (next) {
        e.preventDefault()
        focusEditField(next, idx)
        return true
      } else {
        let nextRowIdx = -1
        for (let j = idx + 1; j < items.value.length; j++) {
          const nextItem = items.value[j]
          if (nextItem && !nextItem._is_free && !nextItem.deleted) {
            nextRowIdx = j
            break
          }
        }
        if (nextRowIdx !== -1) {
          e.preventDefault()
          recalcAmount(idx)
          focusEditField('code', nextRowIdx)
          return true
        } else {
          e.preventDefault()
          recalcAmount(idx)
          exitEditMode(idx)
          focusBarcodeInput()
          return true
        }
      }
    }
  } else if (e.key === 'ArrowUp') {
    let prevRowIdx = -1
    for (let j = idx - 1; j >= 0; j--) {
      const pItem = items.value[j]
      if (pItem && !pItem._is_free && !pItem.deleted) {
        prevRowIdx = j
        break
      }
    }
    if (field !== 'uom' && prevRowIdx !== -1) {
      e.preventDefault()
      recalcAmount(idx)
      const targetItem = items.value[prevRowIdx]
      let targetField = field
      if (targetField === 'uom' && getItemUoms(targetItem.item_code).length <= 1) {
        targetField = 'rate'
      }
      focusEditField(targetField, prevRowIdx)
      return true
    }
  } else if (e.key === 'ArrowDown') {
    let nextRowIdx = -1
    for (let j = idx + 1; j < items.value.length; j++) {
      const nextItem = items.value[j]
      if (nextItem && !nextItem._is_free && !nextItem.deleted) {
        nextRowIdx = j
        break
      }
    }
    if (field !== 'uom' && nextRowIdx !== -1) {
      e.preventDefault()
      recalcAmount(idx)
      const targetItem = items.value[nextRowIdx]
      let targetField = field
      if (targetField === 'uom' && getItemUoms(targetItem.item_code).length <= 1) {
        targetField = 'rate'
      }
      focusEditField(targetField, nextRowIdx)
      return true
    }
  }
  return false
}


function onPendingUomChange(uom) {
  const p = pendingItem.value
  if (!p || p.uom === uom) return
  p.uom = uom
  if (isReturn.value) {
    const history = getHistoryRateAndDiscount(p.item_code, p.uom)
    if (history) {
      p.rate = history.rate
      p._base_rate = history.rate
      p.discount = history.discount
      return
    }
  }
  const cached = lookupItemInCache(p.item_code)
  if (cached) {
    const newRate = getItemRateForPriceList(cached, p.uom, p.batch_no)
    p._base_rate = newRate
    p.rate = modifiedRate(newRate, p.item_code)
  }
}

function setPendingItem(item) {
  const history = isReturn.value ? getHistoryRateAndDiscount(item.item_code, item.uom || 'Nos') : null
  if (history) {
    item.rate = history.rate
    item._base_rate = history.rate
    item.discount = history.discount
  } else {
    const base = item.rate || 0
    item._base_rate = base
    const cpFactor = customerPricing.value[item.item_code]
    item._cp_applied = cpFactor != null
    item.rate = modifiedRate(base, item.item_code)
    item.discount = 0
  }
  item.batch_no = item.batch_no || ''
  pendingItem.value = item
  // The batch picker hands focus to the UOM / qty when it closes
  if (itemHasBatch(item.item_code)) {
    openBatchView({ type: 'pending' })
    return
  }
  focusPendingItem()
}

function focusPendingQty() {
  nextTick(() => {
    pendingQtyInput.value?.focus()
    pendingQtyInput.value?.select()
  })
}

// Multi-UOM items pick the UOM first (the list opens on focus), then the qty
function focusPendingItem() {
  // Batch changed after the qty was typed: the UOM is already settled
  if (pendingItem.value?.qty) return focusPendingQty()
  nextTick(() => {
    if (pendingUomPicker.value) pendingUomPicker.value.focus()
    else focusPendingQty()
  })
}

function confirmPendingItem() {
  if (isReadOnly.value) return
  if (!pendingItem.value || !pendingItem.value.qty) return
  const p = pendingItem.value
  const qty = isReturn.value ? -Math.abs(p.qty) : p.qty
  const newItem = {
    item_code: p.item_code, item_name: p.item_name, qty, uom: p.uom || 'Nos',
    rate: p.rate || 0, _base_rate: p._base_rate ?? p.rate ?? 0, _cp_applied: !!p._cp_applied,
    discount: p.discount || 0, tax_rate: p.tax_rate || 0,
    amount: parseFloat((qty * (p.rate || 0)).toFixed(precision)),
    batch_no: p.batch_no || '',
    deleted: false, _rowKey: makeRowKey()
  }
  if (isReturn.value && p.discount != null) {
    newItem._rule_discount = p.discount // Fake it so rule engine might think it's its own, or at least we have it set
  }
  items.value.push(newItem)
  pendingItem.value = null; newItemCode.value = ''; quickSearchResults.value = []
  nextTick(() => { newCodeInput.value?.focus(); newCodeInput.value?.scrollIntoView({ block: 'nearest' }) })
}

function cancelPendingItem(skipFocus = false) { 
  pendingItem.value = null
  if (!skipFocus) nextTick(() => { newCodeInput.value?.focus() }) 
}

function handlePartyRefreshed(party) {
  if (party && party.name === customerId.value) {
    // Refreshing party details must not silently move rates. A server-side
    // modifier change is picked up by the Refresh Prices button instead.
    handleCustomerSelected(party, { silentPricing: true })
  }
}

function handleCustomerSelected(cust, opts = {}) {
  const { silentPricing = false } = opts
  // Only a *switch* between parties is ambiguous. Picking the first party on a
  // bill that was started without one is the normal flow and must not prompt.
  const partyChanged = !!customerId.value && cust.name !== customerId.value
  const hasRows = items.value.some(i => !i.deleted)
  // Switching party on a bill that already has rows must not reprice behind the
  // operator's back — ask first. ignoreModifier is left untouched here too: its
  // watcher reprices, and resetting a flag whose effect we are suppressing
  // would leave the header showing something the rows do not follow.
  const askBeforeReprice = !silentPricing && partyChanged && hasRows

  customerName.value = cust.label || cust.name
  customerId.value = cust.name
  customerDetails.value = cust.mobile_no || cust.email || ''
  customerMobile.value = cust.mobile_no || ''
  customerGstin.value = cust.gstin || ''
  customerBalance.value = cust.balance ?? 0
  customerAddressName.value = cust.address_name || ''
  customerState.value = cust.state || ''
  customerModifier.value = cust.pricelist_multiplication_factor ?? null
  customerDiscount.value = cust.customer_discount_percentage || 0

  const repriceNow = !silentPricing && !askBeforeReprice
  if (askBeforeReprice) {
    items.value.forEach(i => { if (!i.deleted) i._retain_rate = true })
  } else if (repriceNow) {
    items.value.forEach(i => { i._retain_rate = false })
    ignoreModifier.value = false
    applyModifierDiscount()
  }
  customerPricing.value = {}
  if (repriceNow) reapplyCustomerPricing()
  frappeGet('ssplbilling.api.customer_pricing_api.get_customer_pricing', { customer: cust.name || cust.label })
    .then(data => {
      customerPricing.value = data || {}
      if (repriceNow) reapplyCustomerPricing()
    })
    .catch(() => { customerPricing.value = {} })
  if (askBeforeReprice) showRepriceChoice.value = true
  const addrParts = [cust.address_line1, cust.city, cust.state].filter(Boolean)
  customerAddress.value = addrParts.join(', ')
  showCustomerModal.value = false
  
  // Ensure MOP is focused after selection, especially for new bills.
  // We use a small timeout to ensure the modal's return-focus logic doesn't override this.
  // Skipped while the reprice warning is up: it focuses Retain Prices, and this
  // would pull focus off it 150ms later, leaving the default choice unreachable
  // by keyboard.
  if (!askBeforeReprice) {
    setTimeout(() => {
      invoiceTemplateRef.value?.focusMop()
    }, 150)
  }

  if (cust.last_invoice_date) {
    const d = parseCalendarDate(cust.last_invoice_date)
    customerLastInvDate.value = formatDMY(d, '')
  } else {
    customerLastInvDate.value = 'None'
  }
  fetchCustomerSalesHistory(cust.name)
}

async function handleSeriesSelected(series) {
  endEntryIdle()
  try {
    selectedSeries.value = series
    customInvoiceNo.value = ''
    const cached = JSON.parse(localStorage.getItem('wb-settings-v2') || 'null')
    const seriesEntry = cached?.data?.billing_series?.find(bs => bs.series === series)
    const userDefaults = cached?.data?.user_defaults || {}
    
    invoiceNo.value = getNextInvoiceNoFromPanel(series, 'NEW')
    priceList.value = seriesEntry?.price_list || 'Standard Selling'
    taxTemplate.value = seriesEntry?.tax_template || ''
    defaultTemplate.value = seriesEntry?.print_format || ''
    // Series flagged as Return in SSPL Billing Settings start with Sale Return ticked
    isReturn.value = !!seriesEntry?.is_return

    if (userDefaults.warehouse) warehouse.value = userDefaults.warehouse
    if (userDefaults.cost_center) costCenter.value = userDefaults.cost_center
    if (userDefaults.income_account) incomeAccount.value = userDefaults.income_account

    // Update inclusive tax from billing series settings
    if (seriesEntry) {
      nextTick(() => {
        isInclusiveTax.value = !!seriesEntry.tax_type_incl
        localStorage.setItem('wb-tax-type-incl', seriesEntry.tax_type_incl ? '1' : '0')
      })
    }

    showSeriesModal.value = false
    customerInitialQuery.value = ''
    showCustomerModal.value = true
  } catch (e) {
    console.error('[SalesInvoice] Failed to resolve series defaults locally:', e)
  }
}

useShortcuts(salesInvoiceShortcuts({
  openShortcuts:    () => { showShortcutPage.value = !showShortcutPage.value },
  clearBill:        unlessIdle(handleF2),
  focusModifyPanel: () => handleF3(),
  openSeries:       () => { showSeriesModal.value = true },
  modify:           unlessIdle(handleModify),
  print:            unlessIdle(handlePrint),
  openParcelAddress:unlessIdle(() => { showCustomAddressModal.value = true }),
  save:             unlessIdle(handleSave),
  cancel:           () => handleCancel(),
  pageUp:           () => handlePageUp(),
  deleteRow:        () => {
    if (selectedRowIdx.value >= 0 && (!document.activeElement || document.activeElement.tagName !== 'INPUT')) {
      deleteItem(selectedRowIdx.value)
    }
  },
  deleteNonGstItems: unlessIdle(deleteNonGstItems),
  openBillMirror:     unlessIdle(handleOpenBillMirror),
  retryMirrorBill:    unlessIdle(handleRetryMirrorBill),
  focusPayment:       () => { if (props.posMode) emit('focus-payment') },
}), props.isSubwindow ? 'subwindow' : 'local')

function handleSeriesTripleClick() {
  if (isReadOnly.value || isSaved.value) {
    alert(`Cannot change invoice number of an already saved invoice (${invoiceNo.value}). Start a new invoice to use a custom number.`)
    return
  }
  if (!selectedSeries.value) {
    alert('Please select a series first.')
    showSeriesModal.value = true
    return
  }
  showCustomInvoiceModal.value = true
}

function handleCustomInvoiceApplied(customNum) {
  customInvoiceNo.value = (customNum || '').trim().toUpperCase()
  showCustomInvoiceModal.value = false
}

function handleCustomInvoiceReset() {
  customInvoiceNo.value = ''
  showCustomInvoiceModal.value = false
}

function handleOpenGstBillCreator() {
  if (!invoiceNo.value || invoiceNo.value === 'NEW' || !isSaved.value) {
    alert('Please save the sales invoice first.')
    return
  }
  if (!isReadOnly.value) {
    return
  }
  showGstBillCreator.value = true
}

function handleOpenBillMirror() {
  const wbCompany = localStorage.getItem('wb-company') || ''
  const aeCompany = localStorage.getItem('ae-alternative_company') || ''
  if (wbCompany && aeCompany && wbCompany === aeCompany) {
    return
  }

  if (!invoiceNo.value || invoiceNo.value === 'NEW' || !isSaved.value) {
    alert('Please save the sales invoice first.')
    return
  }
  if (!isReadOnly.value) {
    return
  }
  showBillMirrorCreator.value = true
}

const retryingMirror = ref(false)

// Ctrl+Shift+K — re-run the mirror bill that submit_invoice_with_payment creates
// automatically. That path swallows its failure into the Error Log, so an invoice can
// end up submitted with no mirror; this reports the real reason instead.
async function handleRetryMirrorBill() {
  if (!invoiceNo.value || invoiceNo.value === 'NEW' || !isSaved.value) {
    alert('Please save the sales invoice first.')
    return
  }
  if (!isReadOnly.value) return
  if (retryingMirror.value) return

  retryingMirror.value = true
  try {
    // silent: the failure message is ERPNext HTML, shown below with tags stripped
    const res = await frappePost('ssplbilling.api.automatic_entries_api.retry_mirror_bill', {
      sales_invoice_name: invoiceNo.value,
    }, { silent: true })
    const r = res?.message || res
    if (r?.status === 'exists' || r?.status === 'created') {
      mirroredInvoice.value = r.invoice_name || ''
    }
    if (r?.status === 'exists') {
      alert(`Mirror bill already created by the system: ${r.invoice_name}`)
    } else if (r?.status === 'not_configured') {
      alert('This invoice series is not configured for mirroring in Automatic Entries.')
    } else if (r?.status === 'created') {
      alert(
        `Mirror bill created: ${r.invoice_name}` +
        (r.payments_error ? `\n\nPayments could not be mirrored: ${stripHtml(r.payments_error)}` : '')
      )
    } else {
      alert('Mirror bill: unexpected response from the server.')
    }
  } catch (e) {
    // The server message carries ERPNext's HTML (links, <li>), which alert() would
    // otherwise print as raw tags.
    alert(`Mirror bill failed:\n\n${stripHtml(e?.message || String(e))}`)
  } finally {
    retryingMirror.value = false
  }
}

function stripHtml(msg) {
  const el = document.createElement('div')
  el.innerHTML = String(msg || '').replace(/<br\s*\/?>|<\/li>/gi, '\n')
  return (el.textContent || '').replace(/\n{3,}/g, '\n\n').trim()
}

function handleGlobalEscape(e) {
  if (e.key === 'Escape') {
    const modalOpen = showSeriesModal.value || showCustomerModal.value || 
                      showItemSearch.value || showPriceDetectModal.value || 
                      showPrintModal.value || showJumpModal.value || 
                      showCustomInvoiceModal.value ||
                      showCustomAddressModal.value || 
                      showClearWarning.value || showExitWarning.value ||
                      showRepriceChoice.value || itemChange.value ||
                      showShortcutPage.value || showHistoryModal.value ||
                      showGstBillCreator.value || showBarcodeModal.value ||
                      quickSearchResults.value.length > 0 ||
                      pendingItem.value || editingRowIdx.value !== -1;

    if (!modalOpen) {
      const hasParty = customerId.value;
      const hasItems = activeItems.value.length > 0;
      if (!isReadOnly.value && (hasParty || hasItems)) {
        showExitWarning.value = true;
      } else {
        goBack();
      }
    }
  }
}

function handleBeforeUnload() {
  releaseLock()
}

onMounted(() => {
  window.addEventListener('beforeunload', handleBeforeUnload)
  if (props.isSubwindow) {
    window.addEventListener('keydown', handleGlobalEscape)
  }
  if (props.isSubwindow && props.invoiceName) {
    handleSelectSidebarItem({ name: props.invoiceName })
  } else if (route.query.invoice) {
    // Opened from another page (e.g. Sales Order → Create Sales Invoice): load straight into modify mode
    fetchAllowedSeries('Sales Invoice').then((series) => {
      if (!series?.length) fetchRecentInvoices()
    })
    openInvoiceForModify(String(route.query.invoice))
  } else {
    // Resolve the series first: the sidebarSeries watcher fires the (cache-first)
    // list fetch once, instead of an unfiltered fetch that gets thrown away.
    fetchAllowedSeries('Sales Invoice').then((series) => {
      if (!series?.length) fetchRecentInvoices()
      // POS: a user with a single allowed series skips the pick and goes straight to the party
      if (props.posMode && series?.length === 1) {
        localStorage.setItem('wb-series', series[0])
        handleSeriesSelected(series[0])
      } else if (props.posMode) {
        showSeriesModal.value = true
      }
    })
    if (props.isSubwindow) showSeriesModal.value = true
    else if (!props.posMode) startEntryIdle()
  }
  window.addEventListener('keydown', handleIdleEnter)

  if (!cachedItems.value.length || (serverNow().getTime() - lastSync.value) > 5 * 60 * 1000) {
    refreshItemCache('Sales', priceList.value, warehouse.value)
  }

  _billPanelCleanup = onBillPanelUpdate('Sales Invoice', sidebarSeries, () => fetchRecentInvoices(true), applySidebarPanelEvent)
  window.addEventListener('wb-bill-panel-update', onOpenBillSubmittedElsewhere)
})

let _billPanelCleanup = null

onUnmounted(() => {
  window.removeEventListener('keydown', handleGlobalEscape)
  window.removeEventListener('keydown', handleIdleEnter)
  endEntryIdle()
  window.removeEventListener('beforeunload', handleBeforeUnload)
  releaseLock()
  _billPanelCleanup?.()
  window.removeEventListener('wb-bill-panel-update', onOpenBillSubmittedElsewhere)
})
</script>

<style scoped>
/* Offer hint in the Active Offer badge blinks so the operator notices it while keying qty */
.offer-hint-blink {
  animation: offer-hint-blink 1s steps(2, start) infinite;
}
@keyframes offer-hint-blink {
  to { visibility: hidden; }
}

.below-valuation-row {
  background-color: color-mix(in srgb, var(--color-danger) 50%, transparent) !important;
}
.discount-rule-row {
  background-color: #d1fae5 !important;
}
.discount-rule-row > td,
.discount-rule-row > td > span,
.discount-rule-row input,
.discount-rule-row select {
  color: #14532d !important;
}
.scrollbar-none::-webkit-scrollbar { display: none; }
.scrollbar-none { -ms-overflow-style: none; scrollbar-width: none; }
.custom-scrollbar::-webkit-scrollbar { width: 4px; }
.custom-scrollbar::-webkit-scrollbar-track { background: transparent; }
.custom-scrollbar::-webkit-scrollbar-thumb { background: var(--color-border); border-radius: 10px; }
.custom-scrollbar::-webkit-scrollbar-thumb:hover { background: var(--color-highlight); }
</style>
