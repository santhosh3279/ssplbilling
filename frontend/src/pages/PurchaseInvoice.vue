<template>
  <div class="h-screen bg-[var(--color-bg)] overflow-hidden">
    <Item_Invoice_Template
      sidebar-tiles
      :show-sidebar="!isSubwindow"
      :entry-idle="entryIdle"
      @start-entry="showSeriesModal = true"
      :show-back-button="!isSubwindow"
      ref="invoiceTemplateRef"
      title="Purchase Invoice"
      :doc-number="invoiceNo"
      :party-id="supplierId"
      :party-name="supplierName"
      :party-details="supplierDetails"
      :party-address="supplierAddress"
      :party-mobile="supplierMobile"
      :party-gstin="supplierGstin"
      :party-balance="null"
      :party-last-inv-date="supplierLastInvDate"
      @party-refreshed="handlePartyRefreshed"
      :doc-date="invoiceDate"
      :items="items"
      :show-batch-column="showBatchColumn"
      :selected-row-index="selectedRowIdx"
      :subtotal="subtotal"
      :item-discount-total="itemDiscountTotal"
      :total-tax="totalTax"
      :total-amount="totalAmount"
      :round-off="roundOff"
      :price-list="priceList"
      :tax-template="taxTemplate"
      :is-inclusive-tax="isInclusiveTax"
      :is-return="isReturn"
      :warehouse="warehouse"
      :cost-center="costCenter"
      doctype="Purchase Invoice"
      :income-account="''"
      :sidebar-date="sidebarDate"
      allow-all-dates
      drafts-first
      @update:sidebarDate="sidebarDate = $event"
      :sidebar-items="recentInvoices"
      :sidebar-search="sidebarSearch"
      :sidebar-series="sidebarSeries"
      :available-series="availableSeries"
      :draft-only="draftOnly"
      :sidebar-loading="sidebarLoading"
      :save-button-text="saveButtonText"
      :is-read-only="isReadOnly"
      :posting-time="postingTime"
      @sidebar-date-change="handleSidebarDateChange"
      @doc-date-change="handleDocDateChange"
      @update:sidebarSearch="sidebarSearch = $event"
      @update:sidebarSeries="sidebarSeries = $event"
      @toggle-draft-only="draftOnly = !draftOnly"
      @select-sidebar-item="handleSelectSidebarItem"
      v-model:freight-entry="freightEntry"
      :freight-amt="freightAmt"
      v-model:packing-entry="packingEntry"
      :packing-amt="packingAmt"
      v-model:loading-entry="loadingEntry"
      :loading-amt="loadingAmt"
      loading-label="Tax Paid"
      v-model:other-entry="otherEntry"
      :other-amt="otherAmt"
      v-model:discount-pct="discountPct"
      v-model:discount-direct-amt="discountDirectAmt"
      :discount-amt="discountAmt"
      @back="goBack"
      @save="handleSave"
      @print="handlePrint"
      @discount-pct-keydown="handleDiscountPctKeydown"
      @discount-amt-keydown="handleDiscountAmtKeydown"
      @other-entry-enter="saveBtnRef?.focus()"
      @cancel="handleCancel"
      @party-click="supplierInitialQuery = ''; showSupplierModal = true"
    >
      <template #header-right>
        <div class="flex items-center gap-4">
          <!-- Mirrored Invoice Number in Top Title Bar -->
          <div
            v-if="customMirrored"
            class="flex items-center gap-1.5 rounded-lg border border-emerald-500/30 bg-emerald-500/15 px-3 py-1 font-mono text-xs font-bold text-emerald-600 dark:text-emerald-400 shadow-sm"
          >
            <span class="text-[10px] uppercase tracking-wider text-[var(--color-text-muted)] font-sans">Mirrored:</span>
            <a
              :href="`/app/purchase-invoice/${customMirrored}`"
              target="_blank"
              title="Open mirrored invoice in ERPNext"
              class="hover:underline text-[var(--color-text)] font-mono text-sm font-bold"
            >
              {{ customMirrored }}
            </a>
          </div>

          <button
            @click="router.push('/purchase-submit')"
            class="flex items-center gap-2 rounded bg-[var(--color-info)] px-3 py-1 text-xs font-bold uppercase tracking-widest text-[var(--color-text-on-highlight)] transition-all hover:bg-[var(--color-info)]/80 active:scale-95 shadow-lg"
          >
            <span>📥</span> Purchase Desk
          </button>
          <button
            v-if="supplierId"
            @click="showHistoryModal = true"
            class="flex items-center gap-2 rounded bg-[var(--color-highlight)] px-3 py-1 text-xs font-bold uppercase tracking-widest text-[var(--color-text-on-highlight)] transition-all hover:bg-[var(--color-highlight)]/80 active:scale-95 shadow-lg"
          >
            <span>📜</span> History
          </button>
          <!-- Default for the Supplier Items button in Quick Search; back on for every new bill -->
          <button
            v-if="supplierId && !isReadOnly"
            type="button"
            data-testid="supplier-items-only"
            @mousedown.prevent
            @click="supplierItemsOnly = !supplierItemsOnly"
            role="switch"
            :aria-checked="supplierItemsOnly"
            aria-label="Quick Search: only items linked to this supplier"
            :title="supplierItemsOnly ? 'Quick Search shows only items linked to this supplier (click to show all)' : 'Quick Search: show only items linked to this supplier'"
            class="flex shrink-0 items-center gap-1.5 text-black/60"
          >
            <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polygon points="22 3 2 3 10 12.46 10 19 14 21 14 12.46 22 3"></polygon></svg>
            <span
              class="relative h-6 w-11 shrink-0 rounded-full border transition-colors"
              :class="supplierItemsOnly ? 'border-[var(--color-success)] bg-[var(--color-success)]' : 'border-black/30 bg-black/20'"
            >
              <span
                class="absolute left-0.5 top-0.5 h-[18px] w-[18px] rounded-full bg-white shadow transition-transform"
                :class="supplierItemsOnly ? 'translate-x-5' : 'translate-x-0'"
              ></span>
            </span>
          </button>
          <div
            v-if="supplierId"
            class="group relative"
            @mouseenter="loadSupplierPercentages"
          >
            <button
              @click="overridePercentages = !overridePercentages"
              class="flex items-center gap-2 rounded px-3 py-1 text-xs font-bold uppercase tracking-widest transition-all active:scale-95 shadow-lg"
              :class="overridePercentages
                ? 'bg-[var(--color-warning)] text-[var(--color-text-on-highlight)]'
                : 'bg-[var(--color-surface-raised)] text-[var(--color-text-muted)] border border-[var(--color-border)]'"
            >
              Override {{ overridePercentages ? 'On' : 'Off' }}
            </button>
            <div
              class="pointer-events-none absolute right-0 top-full z-50 mt-1 hidden min-w-[14rem] rounded border border-[var(--color-border)] bg-[var(--color-surface-raised)] p-2 text-xs text-[var(--color-text)] shadow-xl group-hover:block"
            >
              <div class="mb-1 font-bold uppercase tracking-widest text-[var(--color-text-muted)]">Company Percentages</div>
              <div v-if="supplierPercentagesLoading" class="text-[var(--color-text-muted)]">Loading...</div>
              <div v-else-if="!supplierPercentages.length" class="text-[var(--color-text-muted)]">No percentages set for this supplier</div>
              <div
                v-else
                v-for="row in supplierPercentages"
                :key="row.pricelist"
                class="flex justify-between gap-4 font-mono"
              >
                <span>{{ row.pricelist }}</span>
                <span class="font-bold">{{ row.percentage }}%</span>
              </div>
              <div class="mt-1 border-t border-[var(--color-border)] pt-1 text-[10px] text-[var(--color-text-muted)]">
                Competitive Item percentages win over these when set
              </div>
            </div>
          </div>
        </div>
      </template>

      <template #header-bar>
        <!-- Line 1: Doc Number, Party Name, Mobile, GST, Balance -->
        <div class="flex items-center gap-6 overflow-hidden">
          <div v-if="invoiceNo" class="flex items-center gap-2 border-r border-[var(--color-border)] pr-6 shrink-0">
            <div class="text-4xl text-[var(--color-text)] tabular-nums font-mono font-bold">{{ invoiceNo }}</div>
            <div
              v-if="customMirrored"
              class="flex items-center gap-1 text-xs font-mono font-bold text-emerald-600 dark:text-emerald-400 bg-emerald-500/10 border border-emerald-500/30 rounded px-1.5 py-0.5"
              title="Mirrored Invoice"
            >
              <span>M:</span>
              <span>{{ customMirrored }}</span>
            </div>
          </div>

          <div 
            class="flex-1 flex flex-col justify-center overflow-hidden transition-colors group"
            :class="isReadOnly ? 'cursor-default' : 'cursor-pointer hover:bg-[var(--color-surface-raised)]/80'"
            @click="!isReadOnly && (supplierInitialQuery = '', showSupplierModal = true)"
          >
            <!-- Refresh Button row above supplier details -->
            <div v-if="(supplierId || items.length) && !isReadOnly" class="flex items-center mb-1">
              <button
                v-if="supplierId"
                @click.stop="refreshSupplierInfo"
                :disabled="isRefreshingSupplier"
                class="flex items-center gap-1 text-[11px] font-bold uppercase text-[var(--color-info)] hover:text-[var(--color-info)]/80 disabled:opacity-50 transition-all cursor-pointer bg-transparent border-none p-0"
                title="Refresh supplier details from server"
              >
                <svg
                  xmlns="http://www.w3.org/2000/svg"
                  width="12"
                  height="12"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="3"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                  :class="{ 'animate-spin': isRefreshingSupplier }"
                >
                  <path d="M21.5 2v6h-6M21.34 15.57a10 10 0 1 1-.57-8.38l5.67-5.67"/>
                </svg>
                <span>Refresh Supplier Info</span>
              </button>
              <button
                @click.stop="refreshPrices"
                :disabled="isRefreshingPrices"
                class="ml-4 flex items-center gap-1 text-[11px] font-bold uppercase text-[var(--color-warning)] hover:text-[var(--color-warning)]/80 disabled:opacity-50 transition-all cursor-pointer bg-transparent border-none p-0"
                title="Re-apply price list rates to every row"
              >
                <svg
                  xmlns="http://www.w3.org/2000/svg"
                  width="12"
                  height="12"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="3"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                  :class="{ 'animate-spin': isRefreshingPrices }"
                >
                  <path d="M12 1v22M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6"/>
                </svg>
                <span>Refresh Prices</span>
              </button>
            </div>

            <!-- Inner row for supplier details -->
            <div class="flex items-baseline gap-6 overflow-hidden w-full">
              <div class="flex items-baseline gap-3 shrink-0">
                <label 
                  class="text-xl font-bold uppercase text-[var(--color-text-muted)] whitespace-nowrap transition-colors"
                  :class="!isReadOnly ? 'group-hover:text-[var(--color-highlight)]' : ''"
                >Supplier</label>
                <div class="text-5xl font-bold text-[var(--color-text)] truncate max-w-[600px]">{{ supplierName || 'Not Selected' }}</div>
              </div>

              <div v-if="supplierMobile" class="flex items-center gap-1 text-[var(--color-highlight)] font-mono text-3xl whitespace-nowrap shrink-0">
                <span class="text-xl uppercase text-[var(--color-text-muted)]">Mob:</span>
                {{ supplierMobile }}
              </div>

              <div v-if="supplierGstin" class="flex items-center gap-1 text-[var(--color-text)]/70 font-mono text-3xl whitespace-nowrap shrink-0">
                <span class="text-xl uppercase text-[var(--color-text-muted)]">GST:</span>
                {{ supplierGstin }}
              </div>
            </div>
          </div>

          <!-- Time & Discount % (Right Aligned on Supplier Name row) -->
          <div class="flex items-center gap-6 ml-auto whitespace-nowrap shrink-0">
            <div v-if="postingTime" @click.stop class="flex items-center gap-2 border-[var(--color-border)]">
              <span class="text-xl font-bold uppercase text-[var(--color-text-muted)]">Time</span>
              <span class="text-3xl font-bold font-mono text-[var(--color-text)]">{{ formatTime(postingTime) }}</span>
            </div>
            <div v-if="!isSaved" class="flex items-center gap-2" :class="postingTime ? 'border-l border-[var(--color-border)] pl-6' : ''">
              <label class="text-xl font-bold uppercase text-[var(--color-text-muted)]">Discount %</label>
              <input
                ref="globalDiscountInputRef"
                v-model.number="globalDiscountPct"
                type="number"
                min="0"
                max="100"
                step="0.01"
                placeholder="0.00"
                :disabled="isReadOnly"
                class="border-b border-[var(--color-border)] px-1 py-0 text-4xl font-bold outline-none bg-transparent text-[var(--color-text)] placeholder:text-[var(--color-text-muted)] w-24 text-right [appearance:textfield] [&::-webkit-outer-spin-button]:appearance-none [&::-webkit-inner-spin-button]:appearance-none"
                @keydown.enter.prevent="supplierInvoiceNoRef?.focus()"
              />
            </div>
          </div>
        </div>

        <!-- Line 2: Secondary Details + Supp Inv info (Right Aligned) -->
        <div class="flex items-center gap-8 border-t border-[var(--color-border)]/30 pt-2">
          <div v-if="supplierLastInvDate" class="flex items-center gap-2 whitespace-nowrap shrink overflow-hidden">
            <span class="text-xl font-bold uppercase text-[var(--color-text-muted)] shrink-0">Last Inv</span>
            <span class="text-3xl font-mono text-[var(--color-highlight)] truncate">{{ supplierLastInvDate }}</span>
          </div>

          <!-- Remark Field -->
          <div class="flex items-center gap-2">
            <label class="text-xl font-bold uppercase text-[var(--color-text-muted)] whitespace-nowrap">Remark</label>
            <input
              v-model="customRemarks"
              :disabled="isReadOnly && !isSubmitted"
              placeholder="Remark (F6)"
              class="border-b border-[var(--color-border)] px-1 py-0 text-4xl font-bold outline-none focus:bg-[var(--color-focus)] focus:text-[var(--color-text-on-focus)] bg-transparent text-[var(--color-text)] placeholder:text-[var(--color-text-muted)] w-80"
              @keydown.enter.prevent="supplierInvoiceNoRef?.focus()"
              @keydown.esc="isSubmitted && revertSubmittedSupplierBill()"
            />
          </div>

          <!-- Supplier Invoice Info & Bill Date (Right Aligned Container) -->
          <div class="flex items-center gap-8 ml-auto whitespace-nowrap">
            <!-- Supplier Invoice Info -->
            <div class="flex items-center gap-6 border-l border-[var(--color-border)] pl-6">
              <div class="flex items-center gap-2">
                <label class="text-xl font-bold uppercase text-[var(--color-text-muted)]">Supp. Inv No</label>
                <input
                  ref="supplierInvoiceNoRef"
                  v-model="supplierInvoiceNo"
                  :disabled="isReadOnly && !isSubmitted"
                  placeholder="Bill No"
                  class="border-b border-[var(--color-border)] px-1 py-0 text-4xl font-bold outline-none focus:bg-[var(--color-focus)] focus:text-[var(--color-text-on-focus)] bg-transparent text-[var(--color-text)] placeholder:text-[var(--color-text-muted)] w-48"
                  @keydown.enter.prevent="onSupplierInvoiceNoEnter"
                  @keydown.esc="isSubmitted && revertSubmittedSupplierBill()"
                />
              </div>

              <div class="flex items-center gap-2">
                <label class="text-xl font-bold uppercase text-[var(--color-text-muted)]">INV Date</label>
                <div class="flex items-center gap-1 border-b border-[var(--color-border)]" :class="suppDateFocused ? 'bg-[var(--color-focus)]' : ''">
                  <button
                    @click="handleSupplierInvoiceDateChange(-1)"
                    :disabled="isReadOnly && !isSubmitted"
                    class="disabled:opacity-30 px-1 text-3xl" :class="suppDateFocused ? 'text-[var(--color-text-on-focus)]' : 'text-[var(--color-text-muted)] hover:text-[var(--color-text-on-highlight)]'"
                  >&larr;</button>
                  <div class="relative min-w-[140px] flex items-center justify-center">
                    <span v-show="!suppDateFocused" class="text-4xl font-bold tabular-nums" :class="suppDateFocused ? 'text-[var(--color-text-on-focus)]' : 'text-[var(--color-text)]'">{{ formatDateShort(supplierInvoiceDate) }}</span>
                    <input
                      ref="supplierInvoiceDateInputRef"
                      type="text"
                      v-model="suppDateEntry"
                      :disabled="isReadOnly && !isSubmitted"
                      maxlength="10"
                      placeholder="DD/MM/YYYY"
                      class="text-4xl font-bold tabular-nums text-center outline-none bg-transparent"
                      :class="suppDateFocused ? 'w-full text-[var(--color-text-on-focus)]' : 'absolute inset-0 opacity-0 cursor-pointer w-full h-full'"
                      @focus="onSuppDateFocus"
                      @blur="onSuppDateBlur"
                      @input="onSuppDateInput"
                      @keydown.backspace="handleSuppDateBackspace"
                      @keydown.enter.prevent="parseSuppDate"
                      @keydown.esc="isSubmitted && revertSubmittedSupplierBill()"
                    />
                  </div>
                  <DatePickerButton v-model="supplierInvoiceDate" :disabled="isReadOnly && !isSubmitted" label="Choose supplier invoice date" @update:model-value="suppDateEntry = isoToDisplayDate($event)" />
                  <button
                    @click="handleSupplierInvoiceDateChange(1)"
                    :disabled="isReadOnly && !isSubmitted"
                    class="disabled:opacity-30 px-1 text-3xl" :class="suppDateFocused ? 'text-[var(--color-text-on-focus)]' : 'text-[var(--color-text-muted)] hover:text-[var(--color-text-on-highlight)]'"
                  >&rarr;</button>
                </div>
              </div>

              <button
                v-if="isSubmitted"
                @click="saveSubmittedSupplierBill"
                :disabled="!supplierBillChanged || savingSupplierBill"
                class="rounded border border-[var(--color-success)] bg-[var(--color-success)]/20 px-4 py-1 text-2xl font-semibold uppercase text-[var(--color-success)] hover:bg-[var(--color-success)]/30 disabled:opacity-30 disabled:cursor-not-allowed transition-all active:scale-95"
              >{{ savingSupplierBill ? 'Saving…' : 'Save' }}</button>
            </div>

            <!-- Bill Date (Original) -->
            <div v-if="invoiceDate" class="flex items-center gap-3 border-l border-[var(--color-border)] pl-6">
              <label class="text-xl font-bold uppercase text-[var(--color-text-muted)]">Bill Date</label>
              <div class="flex items-center gap-1">
                <button v-if="canModifyDate()" @click="handleDocDateChange(-1)" class="rounded p-0.5 text-4xl text-[var(--color-text-muted)] hover:bg-[var(--color-surface-raised)] hover:text-[var(--color-text)] leading-none flex items-center">&larr;</button>
                <div class="text-4xl font-bold text-[var(--color-text)] tabular-nums">{{ formatDateShort(invoiceDate) }}</div>
                <DatePickerButton v-if="canModifyDate()" v-model="invoiceDate" label="Choose document date" :disabled="isReadOnly" />
                <button v-if="canModifyDate()" @click="handleDocDateChange(1)" class="rounded p-0.5 text-4xl text-[var(--color-text-muted)] hover:bg-[var(--color-surface-raised)] hover:text-[var(--color-text)] leading-none flex items-center">&rarr;</button>
              </div>
            </div>
          </div>
        </div>
      </template>

      <template #amount-header>
        <button
          type="button"
          class="whitespace-nowrap uppercase"
          :class="amountToggled ? 'rounded bg-[var(--color-highlight)] px-1 text-[var(--color-text-on-highlight)]' : ''"
          :title="amountToggleTitle"
          @click="amountToggled = !amountToggled"
        >{{ amountLabel }}</button>
      </template>

      <template #row="{ item, index, formatQty }">
        <tr
          :ref="el => { if (el) rowRefs[index] = el }"
          :tabindex="isReadOnly && !isViewing ? -1 : 0"
          class="border-b border-[var(--color-border)] outline-none cursor-pointer transition-all"
          :class="{
            'bg-[var(--color-focus)] border-l-2 border-l-[var(--color-focus)] font-bold !text-[var(--color-text-on-focus)]': (!isReadOnly || isViewing) && (selectedRowIdx === index || editingRowIdx === index) && !item.deleted && !item._is_free,
            'bg-[var(--color-success)]/20': item._is_free && !item.deleted,
            'bg-[var(--color-danger)]/30': agreedCheck(item) && selectedRowIdx !== index && editingRowIdx !== index,
            'opacity-40 bg-[var(--color-danger)]/10 grayscale-[0.5]': item.deleted,
            'hover:bg-[var(--color-surface-raised)]/50': !isReadOnly && selectedRowIdx !== index && editingRowIdx !== index && !item.deleted
          }"
          @focus="(!isReadOnly || isViewing) && (selectedRowIdx = index)"
          @keydown="isViewing ? handleViewRowKeydown($event, index) : (!isReadOnly && handleRowKeydown($event, index))"
          @focusout="isViewing && handleViewRowFocusOut($event)"
        >
          <td class="px-2 py-1 border-r border-[var(--color-border)] text-3xl font-mono text-center relative" :class="selectedRowIdx === index && !item.deleted ? 'text-black' : 'text-[var(--color-text-muted)]'">
            <span v-if="item.deleted" class="text-[10px] bg-[var(--color-danger)] text-[var(--color-text-on-highlight)] px-1 rounded block uppercase font-bold leading-tight mb-1">Deleted</span>
            {{ index + 1 }}
          </td>

          <!-- item_code -->
          <td class="p-0 border-r border-[var(--color-border)]">
            <input v-if="editingRowIdx === index && editingField === 'code'"
              ref="editCodeInput"
              v-model="item.item_code"
              class="w-full bg-white/10 px-2 py-1 text-4xl font-mono text-[var(--color-text)] outline-none focus:bg-[var(--color-focus)] focus:text-[var(--color-text-on-focus)]"
              @focus="e => e.target.select()"
              @input="onEditCodeInput(index)"
              @keydown="onEditCodeKeydown($event, index)"
            />
            <span v-else class="block px-2 py-1 text-4xl font-mono" :class="selectedRowIdx === index && !item.deleted ? '!text-[var(--color-text-on-focus)]' : 'text-[var(--color-highlight)]'">{{ item.item_code }}</span>
          </td>

          <td class="px-2 py-1 border-r border-[var(--color-border)] text-4xl font-medium" :class="selectedRowIdx === index && !item.deleted && !item._is_free ? '!text-[var(--color-text-on-focus)]' : 'text-[var(--color-text)]'">
            {{ item.item_name }}
            <span v-if="item._is_free" class="ml-1 rounded bg-[var(--color-success)] text-[var(--color-text-on-highlight)] px-1 text-[10px] font-bold uppercase leading-tight">Free</span>
            <span v-if="priceChange(item)" data-testid="row-price-outdated" class="price-outdated-badge" :title="priceChange(item).note">Price not updated {{ priceChange(item).arrow }}</span>
          </td>

          <td v-if="showBatchColumn" class="px-2 py-1 border-r border-[var(--color-border)] whitespace-nowrap">
            <button
              v-if="!item.deleted && (item.batch_no || itemHasBatch(item.item_code))"
              type="button"
              :disabled="isReadOnly"
              @click.stop="openBatchView({ type: 'row', index })"
              class="rounded px-2 text-3xl font-mono font-bold disabled:cursor-default"
              :class="item.batch_no
                ? 'bg-[var(--color-info)]/20 text-[var(--color-info)]'
                : 'bg-[var(--color-danger)]/20 text-[var(--color-danger)]'"
              :title="isReadOnly ? 'Batch' : 'Change batch'"
            >{{ batchLabel(item.batch_no, item.item_code) || 'No batch' }}</button>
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
            <span v-else class="block px-2 py-1 text-6xl font-mono text-right tabular-nums" :class="selectedRowIdx === index && !item.deleted ? '!text-[var(--color-text-on-focus)]' : 'text-[var(--color-text)]'">{{ formatQty(item.qty, item.uom) }}</span>
          </td>

          <td class="p-0 border-r border-[var(--color-border)]">
            <select v-if="editingRowIdx === index && editingField === 'uom'"
              ref="editUomSelect"
              v-model="item.uom"
              class="w-full bg-white/10 px-2 py-1 text-3xl font-mono text-[var(--color-text)] outline-none focus:bg-[var(--color-focus)] focus:text-[var(--color-text-on-focus)]"
              @change="onUomChange(index)"
              @keydown="onEditUomKeydown($event, index)"
            >
              <option v-for="u in getItemUoms(item.item_code)" :key="u" :value="u" class="bg-[var(--color-bg)] text-3xl">{{ uomLabel(item.item_code, u) }}</option>
              <option v-if="!getItemUoms(item.item_code).length" :value="item.uom" class="bg-[var(--color-bg)] text-3xl">{{ item.uom }}</option>
            </select>
            <span v-else class="block px-2 py-1 text-3xl whitespace-nowrap" :class="selectedRowIdx === index && !item.deleted ? '!text-[var(--color-text-on-focus)]' : 'text-[var(--color-text-muted)]'">{{ uomLabel(item.item_code, item.uom || 'Nos') }}</span>
          </td>

          <!-- rate -->
          <td class="p-0 border-r border-[var(--color-border)]" :class="{ 'price-outdated-cell': priceChange(item) }">
            <RateInput v-if="editingRowIdx === index && editingField === 'rate'"
              ref="editRateInput"
              v-model="item.rate"
              :precision="precision"
              class="w-full bg-white/10 px-2 py-1 text-5xl font-mono text-[var(--color-text)] outline-none text-right focus:bg-[var(--color-focus)] focus:text-[var(--color-text-on-focus)] [appearance:textfield] [&::-webkit-outer-spin-button]:appearance-none [&::-webkit-inner-spin-button]:appearance-none"
              @keydown="onEditRateKeydown($event, index)"
            />
            <span v-else class="block px-2 py-1 text-5xl font-mono text-right tabular-nums" :class="selectedRowIdx === index && !item.deleted ? '!text-[var(--color-text-on-focus)]' : 'text-[var(--color-text)]'">{{ format2p(item.rate) }}</span>
            <span
              v-if="agreedCheck(item)"
              class="block mx-1 mb-1 rounded bg-[var(--color-danger)] px-1 text-right text-lg font-mono font-bold leading-tight text-white whitespace-nowrap"
              :title="`Agreed net rate ${format2p(agreedCheck(item).agreed)} — billed ${format2p(agreedCheck(item).excess)} more per ${item.uom}. Claim a credit note.`"
            >AGR {{ format2p(agreedCheck(item).agreed) }} +{{ format2p(agreedCheck(item).total) }}</span>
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
            <span v-else class="block px-2 py-1 text-4xl font-mono text-right" :class="selectedRowIdx === index && !item.deleted ? '!text-[var(--color-text-on-focus)]' : 'text-[var(--color-warning)]'">{{ format2p(item.discount) }}</span>
          </td>

          <!-- net rate after discount: typing one sets disc % -->
          <td class="p-0 border-r border-[var(--color-border)]" :class="!isReadOnly && 'cursor-text'" @click="onNetCellClick(index)">
            <RateInput v-if="editingRowIdx === index && editingField === 'net'"
              ref="editNetInput"
              :model-value="netDraft ?? netRateOf(item)"
              :precision="precision"
              enter-shows-result
              class="w-[calc(9ch+1rem)] min-w-full bg-white/10 px-2 py-1 text-4xl font-mono text-[var(--color-text)] outline-none text-right focus:bg-[var(--color-focus)] focus:text-[var(--color-text-on-focus)]"
              @update:model-value="onNetInput(item, $event, index)"
              @blur="netDraft = null"
              @keydown="onEditDiscKeydown($event, index, 'net')"
            />
            <span v-else class="block px-2 py-1 text-4xl font-mono text-right tabular-nums" :class="selectedRowIdx === index && !item.deleted ? '!text-[var(--color-text-on-focus)]' : 'text-[var(--color-warning)]/80'">{{ format2p(netRateOf(item)) }}</span>
          </td>
          <td class="px-2 py-1 border-r border-[var(--color-border)] text-4xl font-mono text-right tabular-nums" :class="selectedRowIdx === index && !item.deleted ? '!text-[var(--color-text-on-focus)]' : 'text-[var(--color-text-muted)]'">
            {{ format2p(isExempted ? 0 : (item.tax_rate ?? 0)) }}
          </td>
          <td class="px-2 py-1 border-r border-[var(--color-border)] text-5xl font-mono text-right tabular-nums cursor-pointer" :class="selectedRowIdx === index && !item.deleted ? '!text-[var(--color-text-on-focus)]' : 'text-[var(--color-text)]'" :title="amountToggleTitle" @click="amountToggled = !amountToggled">{{ format2p(displayAmount(item.amount, item.tax_rate)) }}</td>
          <td class="px-2 py-1 text-center">
            <button
              class="rounded px-1 py-0.5 hover:bg-[var(--color-danger)]/20 hover:text-[var(--color-danger)]"
              :class="item.deleted ? 'text-[var(--color-danger)] hover:text-[var(--color-danger)] font-bold' : (selectedRowIdx === index ? 'text-[var(--color-text)]/60 hover:text-[var(--color-danger)]' : 'text-[var(--color-text-muted)]')"
              @click.stop="selectedRowIdx = index; deleteItem(index)"
            >
              {{ item.deleted ? 'Undo' : '×' }}
            </button>
          </td>
        </tr>
      </template>

      <template #bottom-left>
        <div class="flex flex-col h-full overflow-hidden">
          <div class="flex-1 overflow-y-auto px-4 pb-4 pt-2 scrollbar-none">
            <div v-if="!activeRow" class="text-sm text-[var(--color-text-muted)] italic">
              Scan an item or select a row to see history.
            </div>
            <div v-else class="space-y-4">
              <!-- Agreed rate with this supplier (Alt+A sets it) + this bill's overcharge -->
              <div
                class="rounded px-2 py-1 text-lg font-mono"
                :class="activeOvercharge ? 'bg-[var(--color-danger)]/20' : 'bg-[var(--color-surface-raised)]/50'"
              >
                <div class="flex justify-between gap-2">
                  <span class="text-[var(--color-text-muted)] text-xs font-bold uppercase tracking-wider self-center">Agreed Rate (Alt+A):</span>
                  <span v-if="activeAgreedRate" class="font-bold text-[var(--color-text)]" :title="activeAgreedRate.remarks || ''">
                    {{ format2p(activeAgreedRate.rate) }} / {{ lookupItemInCache(activeItemCode)?.uom || '' }}
                  </span>
                  <span v-else class="text-sm italic text-[var(--color-text-muted)] self-center">not set</span>
                </div>
                <div v-if="activeOvercharge" class="flex justify-between gap-2 font-bold text-[var(--color-danger)]">
                  <span>Overbilled: +{{ format2p(activeOvercharge.excess) }} / {{ activeRow?.uom || '' }}</span>
                  <span>₹{{ format2p(activeOvercharge.total) }}</span>
                </div>
              </div>

              <!-- Current Supplier History -->
              <div>
                <div class="mb-1 text-[var(--color-text-muted)] text-xs font-bold uppercase tracking-wider">Purchase History (This Supplier):</div>
                <div v-if="historyLoading" class="text-sm text-[var(--color-info)] animate-pulse">
                  Fetching history...
                </div>
                <div v-else-if="!selectedItemHistory.length" class="text-sm text-[var(--color-text-muted)] italic">
                  No previous history found for this supplier.
                </div>
                <div v-else class="max-h-[110px] overflow-y-auto custom-scrollbar">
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
              </div>

              <!-- Different Suppliers History -->
              <div class="border-t border-[var(--color-border)] pt-2">
                <div class="mb-1 text-[var(--color-text-muted)] text-xs font-bold uppercase tracking-wider">Purchase History (Different Suppliers):</div>
                <div v-if="otherSuppliersHistoryLoading" class="text-sm text-[var(--color-info)] animate-pulse">
                  Fetching history...
                </div>
                <div v-else-if="!otherSuppliersItemHistory.length" class="text-sm text-[var(--color-text-muted)] italic">
                  No previous history found from other suppliers.
                </div>
                <div v-else class="max-h-[110px] overflow-y-auto custom-scrollbar">
                  <table class="w-full text-left text-lg border-collapse">
                    <thead class="sticky top-0 bg-[var(--color-bg)] z-10">
                      <tr class="text-[var(--color-text-muted)] border-b border-[var(--color-border)]/50">
                        <th class="py-0.5 pr-1 font-bold">Supplier</th>
                        <th class="py-0.5 px-1 font-bold">Bill</th>
                        <th class="py-0.5 px-1 font-bold">Date</th>
                        <th class="py-0.5 px-1 text-right font-bold">Qty</th>
                        <th class="py-0.5 px-1 text-right font-bold">Rate</th>
                      </tr>
                    </thead>
                    <tbody class="divide-y divide-[var(--color-border)]/30">
                      <tr v-for="(h, i) in otherSuppliersItemHistory.slice(0, 10)" :key="i" class="text-[var(--color-text)]">
                        <td class="py-1 pr-1 font-semibold truncate max-w-[120px]" :title="h.supplier_name || h.supplier">{{ h.supplier_name || h.supplier }}</td>
                        <td class="py-1 px-1 font-mono leading-none whitespace-nowrap">{{ h.name }}</td>
                        <td class="py-1 px-1 font-mono leading-none whitespace-nowrap">{{ formatDateShort(h.date) }}</td>
                        <td class="py-1 px-1 text-right font-mono leading-none">{{ fmtQty(h.qty) }}</td>
                        <td class="py-1 px-1 text-right font-mono leading-none font-bold">{{ h.rate.toFixed(precision) }}</td>
                      </tr>
                    </tbody>
                  </table>
                </div>
              </div>
            </div>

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
              v-model="priceList"
              :disabled="isReadOnly"
              class="w-full rounded border border-[var(--color-border)] bg-[var(--color-bg)] px-1 py-0.5 text-2xl text-[var(--color-text)] outline-none focus:bg-[var(--color-focus)] focus:text-[var(--color-text-on-focus)] disabled:opacity-50 disabled:cursor-default"
            >
              <option v-for="pl in priceListOptions" :key="pl" :value="pl">{{ pl }}</option>
            </select>
          </div>

          <!-- Row 2: Tax Template -->
          <div class="flex flex-col gap-0.5">
            <label class="text-lg font-bold uppercase text-[var(--color-text-muted)]">Tax Template</label>
            <select
              ref="taxTemplateRef"
              v-model="taxTemplate"
              :disabled="isReadOnly"
              class="w-full rounded border border-[var(--color-border)] bg-[var(--color-bg)] px-1 py-0.5 text-2xl text-[var(--color-text)] outline-none focus:bg-[var(--color-focus)] focus:text-[var(--color-text-on-focus)] disabled:opacity-50 disabled:cursor-default"
            >
              <option v-if="!supplierId || !taxTemplate || isReadOnly" value="">-- None --</option>
              <option v-for="tax in taxTemplateOptions" :key="tax" :value="tax">{{ tax }}</option>
            </select>
          </div>

          <!-- Checkboxes -->
          <div class="flex flex-col gap-1.5 py-1 border-y border-[var(--color-border)]/30">
            <label class="flex items-center gap-3 cursor-pointer" :class="isReadOnly ? 'cursor-default' : ''">
              <input ref="inclusiveTaxRef" type="checkbox" v-model="isInclusiveTax" :disabled="isReadOnly" class="h-6 w-6 rounded border-[var(--color-border)] accent-[var(--color-highlight)] disabled:opacity-50" />
              <span class="text-[var(--color-text-muted)] text-xl font-bold uppercase">Inclusive Tax</span>
            </label>
            <label class="flex items-center gap-3 cursor-pointer" :class="isReadOnly ? 'cursor-default' : ''">
              <input type="checkbox" v-model="isReturn" :disabled="isReadOnly" class="h-6 w-6 rounded border-[var(--color-border)] accent-[var(--color-danger)] disabled:opacity-50" />
              <span class="text-[var(--color-text-muted)] text-xl font-bold uppercase">Purchase Return</span>
            </label>
          </div>

          <!-- Mirrored Invoice Number -->
          <div class="flex flex-col gap-0.5">
            <label class="text-[10px] font-bold uppercase text-[var(--color-text-muted)]">Mirrored Invoice No</label>
            <input
              v-model="customMirrored"
              :disabled="isReadOnly"
              placeholder="Mirrored Invoice No"
              class="w-full rounded border border-[var(--color-border)] bg-[var(--color-bg)] px-1 py-0.5 text-base font-mono text-[var(--color-text)] outline-none focus:border-[var(--color-primary)] transition-colors disabled:opacity-75"
            />
          </div>

          <!-- Additional Info -->
          <div class="grid grid-cols-2 gap-2">
            <!-- Warehouse -->
            <div class="flex flex-col gap-0.5">
              <label class="text-[10px] font-bold uppercase text-[var(--color-text-muted)]">Warehouse</label>
              <select
                v-model="warehouse"
                :disabled="isReadOnly"
                class="w-full rounded border border-[var(--color-border)] bg-[var(--color-bg)] px-1 py-0.5 text-base text-[var(--color-text)] outline-none focus:border-[var(--color-primary)] transition-colors disabled:opacity-50 disabled:cursor-default"
              >
                <option v-for="w in localWarehouses" :key="w" :value="w">{{ w }}</option>
                <option v-if="!localWarehouses.length" :value="warehouse">{{ warehouse }}</option>
              </select>
            </div>

            <!-- Cost Center -->
            <div class="flex flex-col gap-0.5">
              <label class="text-[10px] font-bold uppercase text-[var(--color-text-muted)]">Cost Center</label>
              <select
                ref="costCenterRef"
                v-model="costCenter"
                disabled
                class="w-full rounded border border-[var(--color-border)] bg-[var(--color-bg)] px-1 py-0.5 text-base text-[var(--color-text)] outline-none disabled:opacity-50 disabled:cursor-default"
              >
                <option v-for="cc in localCostCenters" :key="cc" :value="cc">{{ cc }}</option>
                <option v-if="!localCostCenters.length" :value="costCenter">{{ costCenter }}</option>
              </select>
            </div>
          </div>
        </div>
      </template>

      <template #actions>
        <div class="flex flex-col gap-2 h-full py-2">
          <div class="rounded-xl border border-[var(--color-highlight)]/40 bg-[var(--color-highlight)]/10 p-3.5 shadow-2xl">
            <div class="flex justify-between items-start mb-1">
              <div class="text-lg font-black uppercase tracking-[0.3em] text-[var(--color-highlight)]">Total Amount</div>
              <div class="text-xl font-bold text-[var(--color-text-muted)] tabular-nums">{{ items.length }} items</div>
            </div>
            <div class="flex items-baseline gap-2 font-bold" :class="parseFloat(totalAmount) < 0 ? 'text-[var(--color-danger)]' : 'text-[var(--color-success)]'">
              <span class="text-[9mm] font-black">₹</span>
              <span class="font-mono text-[15.75mm] font-black leading-none">{{ format2p(totalAmount) }}</span>
            </div>
          </div>
          <div class="flex gap-2">
            <button ref="saveBtnRef" @click="handleSave" :disabled="submitting" class="flex-1 rounded py-2.5 text-center text-3xl font-semibold transition-colors uppercase focus:outline-none" :class="submitting ? 'bg-[var(--color-surface-raised)]/40 text-[var(--color-text-muted)] cursor-not-allowed' : 'text-[var(--color-text-on-highlight)] bg-[var(--color-highlight)] hover:brightness-110 focus:bg-[var(--color-success)]'">{{ saveButtonText }}</button>
            <button @click="handlePrint" :disabled="!isReadOnly" class="flex-1 rounded border py-2.5 text-center text-3xl font-semibold transition-colors" :class="isReadOnly ? 'border-[var(--color-border)] bg-[var(--color-surface-raised)] text-[var(--color-text)] hover:bg-[var(--color-midlight)] cursor-pointer' : 'border-[var(--color-border)]/40 bg-[var(--color-surface)]/30 text-[var(--color-text-muted)] cursor-not-allowed'">Print</button>
          </div>
          <div class="flex gap-2">
            <button @click="showClearWarning = true" class="flex-1 rounded border border-[var(--color-highlight)]/50 bg-[var(--color-highlight)]/10 py-2.5 text-center text-3xl font-semibold text-[var(--color-highlight)] hover:bg-[var(--color-highlight)]/20 transition-colors">New</button>          </div>
          <button @click="handleBarcodePrint" @keydown.alt.p.prevent="handleBarcodePrint" class="w-full rounded border border-[var(--color-border)] bg-[var(--color-surface-raised)] py-2.5 text-center text-3xl font-semibold text-[var(--color-text)] hover:bg-[var(--color-midlight)] transition-colors">Print Barcode</button>
          <button
            v-if="canCreateLcv"
            @click="showLcvModal = true"
            class="w-full rounded border border-[var(--color-border)] bg-[var(--color-surface-raised)] py-2.5 text-center text-3xl font-semibold text-[var(--color-text)] hover:bg-[var(--color-midlight)] transition-colors"
          >Create Landed Cost Voucher</button>
          <button 
            @click="linkSupplierToAllItems" 
            :disabled="!supplierId || !items.some(i => !i.deleted) || linkingSupplier" 
            class="w-full rounded border border-[var(--color-border)] bg-[var(--color-surface-raised)] py-2.5 text-center text-3xl font-semibold text-[var(--color-text)] hover:bg-[var(--color-midlight)] transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {{ linkingSupplier ? 'Mapping Supplier...' : 'Map Supplier to Item Master' }}
          </button>
          <button 
            @click="mapAllItemsAsGstItem" 
            :disabled="!items.some(i => !i.deleted && i.item_code) || mappingGstItem" 
            class="w-full rounded border border-[var(--color-border)] bg-[var(--color-surface-raised)] py-2.5 text-center text-3xl font-semibold text-[var(--color-text)] hover:bg-[var(--color-midlight)] transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {{ mappingGstItem ? 'Mapping GST Item...' : 'Map Item as GST Item' }}
          </button>
        </div>
      </template>

      <template #table-extra-rows>
        <!-- Pending row: qty input after item selected -->
        <template v-if="pendingItem">
          <tr class="border-b border-[var(--color-border)] bg-[var(--color-highlight)]/10">
            <td class="px-2 py-1 border-r border-[var(--color-border)] text-[var(--color-highlight)] text-xl font-mono text-center">+</td>
            <td class="px-2 py-1 border-r border-[var(--color-border)] text-[var(--color-highlight)] text-2xl font-mono">{{ pendingItem.item_code }}</td>
            <td class="px-2 py-1 border-r border-[var(--color-border)] text-[var(--color-text)] text-2xl">
              {{ pendingItem.item_name }}
              <span v-if="priceChange(pendingItem)" class="price-outdated-badge" :title="priceChange(pendingItem).note">Price not updated {{ priceChange(pendingItem).arrow }}</span>
            </td>
            <td v-if="showBatchColumn" class="px-2 py-1 border-r border-[var(--color-border)] whitespace-nowrap">
              <button
                v-if="pendingItem.batch_no || itemHasBatch(pendingItem.item_code)"
                type="button"
                @click="openBatchView({ type: 'pending' })"
                class="rounded px-2 text-2xl font-mono font-bold"
                :class="pendingItem.batch_no
                  ? 'bg-[var(--color-info)]/20 text-[var(--color-info)]'
                  : 'bg-[var(--color-danger)]/20 text-[var(--color-danger)]'"
                title="Change batch"
              >{{ batchLabel(pendingItem.batch_no, pendingItem.item_code) || 'No batch' }}</button>
            </td>
            <td class="p-0 border-r border-[var(--color-border)]">
              <input
                ref="pendingQtyInput"
                v-model.number="pendingItem.qty"
                type="number"
                step="0.001"
                class="w-full bg-[var(--color-highlight)]/20 px-2 py-1 text-4xl font-mono text-[var(--color-text)] outline-none text-right focus:bg-[var(--color-focus)] focus:text-[var(--color-text-on-focus)] [appearance:textfield] [&::-webkit-outer-spin-button]:appearance-none [&::-webkit-inner-spin-button]:appearance-none"
                @keydown="handlePendingQtyKeydown"
              />
            </td>
            <td class="p-0 border-r border-[var(--color-border)]">
              <select
                v-if="getItemUoms(pendingItem.item_code).length > 1"
                ref="pendingUomSelect"
                v-model="pendingItem.uom"
                class="w-full bg-[var(--color-highlight)]/20 px-2 py-1 text-xl font-mono text-[var(--color-text)] outline-none focus:bg-[var(--color-focus)] focus:text-[var(--color-text-on-focus)]"
                @change="onPendingUomChange"
                @keydown.enter.prevent="focusPendingRate()"
                @keydown.escape="cancelPendingItem"
              >
                <option v-for="u in getItemUoms(pendingItem.item_code)" :key="u" :value="u" class="bg-[var(--color-bg)]">{{ uomLabel(pendingItem.item_code, u) }}</option>
              </select>
              <span v-else class="block px-2 py-1 text-xl whitespace-nowrap text-[var(--color-text-muted)]">{{ uomLabel(pendingItem.item_code, pendingItem.uom || 'Nos') }}</span>
            </td>
            <td class="p-0 border-r border-[var(--color-border)]">
              <RateInput
                ref="pendingRateInput"
                v-model="pendingItem.rate"
                :precision="precision"
                class="w-full bg-[var(--color-highlight)]/20 px-2 py-1 text-4xl font-mono text-[var(--color-text)] outline-none text-right focus:bg-[var(--color-focus)] focus:text-[var(--color-text-on-focus)] [appearance:textfield] [&::-webkit-outer-spin-button]:appearance-none [&::-webkit-inner-spin-button]:appearance-none"
                @keydown="handlePendingRateKeydown"
              />
              <span
                v-if="agreedCheck(pendingItem)"
                class="block mx-1 mb-1 rounded bg-[var(--color-danger)] px-1 text-right text-lg font-mono font-bold leading-tight text-white whitespace-nowrap"
              >AGR {{ format2p(agreedCheck(pendingItem).agreed) }} +{{ format2p(agreedCheck(pendingItem).total) }}</span>
            </td>
            <!-- disc % -->
            <td class="p-0 border-r border-[var(--color-border)]">
              <input
                ref="pendingDiscInput"
                v-model.number="pendingItem.discount"
                type="number" min="0" max="100" step="0.5"
                class="w-full bg-[var(--color-highlight)]/20 px-2 py-1 text-4xl font-mono text-[var(--color-text)] outline-none text-right focus:bg-[var(--color-focus)] focus:text-[var(--color-text-on-focus)] [appearance:textfield] [&::-webkit-outer-spin-button]:appearance-none [&::-webkit-inner-spin-button]:appearance-none"
                @keydown="handlePendingDiscKeydown"
              />
            </td>
            <!-- net rate after discount: typing one sets disc % -->
            <td class="p-0 border-r border-[var(--color-border)]">
              <RateInput
                :model-value="netDraft ?? netRateOf(pendingItem)"
                :precision="precision"
                enter-shows-result
                class="w-[calc(9ch+1rem)] min-w-full bg-[var(--color-highlight)]/20 px-2 py-1 text-4xl font-mono text-[var(--color-text)] outline-none text-right focus:bg-[var(--color-focus)] focus:text-[var(--color-text-on-focus)]"
                @update:model-value="onNetInput(pendingItem, $event)"
                @focus="e => e.target.select()"
                @blur="netDraft = null"
                @keydown.enter.prevent="openPriceListUpdate()"
                @keydown.escape.prevent="cancelPendingItem()"
              />
            </td>
            <td class="px-2 py-1 border-r border-[var(--color-border)] text-4xl font-mono text-right tabular-nums text-[var(--color-text-muted)]">
              {{ format2p(isExempted ? 0 : (pendingItem.tax_rate ?? 0)) }}
            </td>
            <td class="px-2 py-1 border-r border-[var(--color-border)] text-5xl font-mono text-right tabular-nums text-[var(--color-text)] cursor-pointer" :title="amountToggleTitle" @click="amountToggled = !amountToggled">
              {{ format2p(displayAmount((pendingItem.qty || 0) * (pendingItem.rate || 0) * (1 - getDiscPrecision(pendingItem.discount) / 100), pendingItem.tax_rate)) }}
            </td>
            <td class="px-2 text-[var(--color-text-muted)] italic text-lg text-center">
              <button class="text-2xl opacity-50 hover:opacity-100" @click="cancelPendingItem()">×</button>
            </td>
          </tr>
        </template>

        <!-- Barcode input row -->
        <template v-else-if="!isReadOnly">
          <tr class="border-b border-[var(--color-border)] bg-[var(--color-highlight)]/5">
            <td class="px-2 py-1 border-r border-[var(--color-border)] text-[var(--color-text-muted)] text-xl font-mono text-center">*</td>
            <td class="p-0 border-r border-[var(--color-border)]">
              <input
                ref="newCodeInput"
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

    <QuickItemSearch
      ref="quickSearchRef"
      :results="quickSearchResults"
      :query="quickSearchQuery"
      :price-list="priceList"
      search-type="Purchase"
      :warehouse="warehouse"
      :anchor-el="quickSearchAnchor"
      :last-item-code="items[items.length - 1]?.item_code"
      :supplier="supplierId"
      :supplier-default="supplierItemsOnly"
      @select="onQuickSearchSelect"
      @close="quickSearchResults = []"
      @refresh="onQuickSearchRefresh"
    />

    <ItemSearch
      ref="itemSearchRef"
      :show="showItemSearch"
      search-type="Purchase"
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
      v-if="showSupplierModal"
      :show="showSupplierModal"
      skip-date-filter
      initial-type="Supplier"
      :allowed-types="['Supplier']"
      :initial-query="supplierInitialQuery"
      :hide-secondary="false"
      :show-hide-secondary="false"
      @close="showSupplierModal = false; supplierInitialQuery = ''"
      @select="handleSupplierSelected"
    />

    <Userseries
      :show="showSeriesModal"
      doctype="Purchase Invoice"
      @close="showSeriesModal = false"
      @selected="handleSeriesSelected"
    />

    <PrintOptionsModal
      v-if="showPrintModal"
      :invoice-name="invoiceNo"
      :series="selectedSeries"
      doctype="Purchase Invoice"
      :initial-template="defaultTemplate"
      @close="closePrintModal"
    />

    <JumpToRowModal
      v-model:show="showJumpModal"
      :max-rows="items.length"
      @jump="handleJump"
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
      @confirm="router.push('/')"
    />

    <ShortcutPage
      :show="showShortcutPage"
      extra-title="Purchase Invoice"
      :extra="[
        { key: 'F2', desc: 'Clear bill / refresh bill number' },
        { key: 'F3', desc: 'Focus modify panel' },
        { key: 'F5 / P', desc: 'Print invoice' },

        { key: 'ALT + P', desc: 'Print barcodes' },
        { key: 'F8 / Ctrl+S', desc: 'Save invoice' },
        { key: 'M', desc: 'Modify invoice (when invoice is open)' },
        { key: 'Page Up', desc: 'Series (empty) / Change supplier (with items)' },
        { key: 'Delete', desc: 'Delete selected row' },
        { key: 'Ctrl + Shift + O', desc: 'Mirror bill now (submitted bill in a purchase mirroring series)' },
        { key: 'Alt + A', desc: 'Set agreed rate of the selected item for this supplier (rows billed above it turn red)' },
      ]"
      @close="showShortcutPage = false"
    />

    <!-- Item schemes of the active row / pending item: floating, top-right, read-only -->
    <div
      v-if="(pendingItem || selectedRowIdx !== -1) && itemSchemes.length"
      class="fixed top-20 right-4 z-40 w-[460px] max-h-[45vh] flex flex-col rounded-xl border-2 border-[var(--color-info)] bg-[var(--color-surface)] shadow-2xl overflow-hidden pointer-events-none"
    >
      <div class="flex items-center justify-between gap-2 px-3 py-1.5 bg-[var(--color-info)]/15 border-b border-[var(--color-border)]">
        <span class="text-lg font-bold uppercase tracking-wider text-[var(--color-info)]">Schemes</span>
        <span class="text-lg font-mono text-[var(--color-text-muted)] truncate">{{ activeItemCode }}</span>
      </div>
      <div class="overflow-y-auto custom-scrollbar">
        <table class="w-full text-left text-lg border-collapse">
          <thead class="sticky top-0 bg-[var(--color-surface-raised)]">
            <tr class="text-[var(--color-text-muted)] border-b border-[var(--color-border)]">
              <th class="py-1 px-2 font-bold">Supplier</th>
              <th class="py-1 px-2 text-right font-bold">Scheme</th>
              <th class="py-1 px-2 font-bold">Valid To</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-[var(--color-border)]/40">
            <tr
              v-for="(sc, i) in itemSchemes"
              :key="i"
              :class="sc._mine ? 'text-[var(--color-text)]' : 'text-[var(--color-text-muted)] opacity-70'"
              :title="sc.remarks || ''"
            >
              <td class="py-1 px-2 truncate max-w-[150px]" :class="sc._mine ? 'font-semibold' : ''">{{ sc.supplier || 'Any' }}</td>
              <td class="py-1 px-2 text-right font-mono font-bold whitespace-nowrap" :class="sc._mine ? 'text-[var(--color-success)]' : ''">{{ schemeLabel(sc) }}</td>
              <td class="py-1 px-2 font-mono whitespace-nowrap">{{ sc.valid_to ? formatDateShort(sc.valid_to) : '—' }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- Hidden file input for CSV import -->
    <input ref="csvImportRef" type="file" accept=".csv" class="hidden" @change="onCsvFileSelected" />

    <PriceListUpdate
      v-if="showPriceListUpdate && priceListUpdateItemCode"
      :is-sub-window="true"
      :item-code="priceListUpdateItemCode"
      :selected-price-list="priceList"
      :initial-rate="priceListUpdateRate"
      :initial-uom="priceListUpdateUom"
      :initial-qty="priceListUpdateQty"
      :initial-discount="priceListUpdateDiscount"
      :tax-rate="priceListUpdateTaxRate"
      :is-inclusive="isInclusiveTax"
      :supplier="supplierId"
      :lock-buying="viewPriceUpdate"
      :override-percentages="overridePercentages"
      :batch-no="priceListUpdateItem?.batch_no || ''"
      :allow-batch-create="!isReturn && !viewPriceUpdate"
      @batch-change="onPriceListUpdateBatch"
      @close="onPriceListUpdateClose"
      @saved="onPriceListUpdateSaved"
    />

    <!-- Batch picker for batch-tracked items (pending item or a row) -->
    <BatchView
      v-if="showBatchView && batchTargetItem"
      :show="showBatchView"
      :item-code="batchTargetItem.item_code"
      :item-name="batchTargetItem.item_name"
      :warehouse="warehouse !== 'None' ? warehouse : ''"
      :supplier="supplierId"
      :selected="batchTargetItem.batch_no || ''"
      :in-stock-only="isReturn"
      @select="onBatchSelected"
      @close="closeBatchView"
    />

    <!-- Barcode Print Subwindow -->
    <BarcodePrintPage
      v-if="showBarcodeModal"
      isSubWindow
      :billNo="invoiceNo"
      :items="activeItems"
      @close="showBarcodeModal = false"
    />

    <!-- Landed Cost Voucher Subwindow -->
    <div v-if="showLcvModal" class="fixed inset-0 z-[100] bg-[var(--color-bg)]">
      <LandCostVoucher
        is-subwindow
        prelink-doc-type="Purchase Invoice"
        :prelink-doc-name="submittedBill?.name"
        :prelink-company="submittedBill?.company"
        :prelink-supplier="submittedBill?.supplier"
        :prelink-posting-date="submittedBill?.posting_date"
        :prelink-grand-total="submittedBill?.grand_total"
        @close="showLcvModal = false"
      />
    </div>

    <!-- Purchase-history modal (supplier) -->
    <PartyHistoryModal
      v-model:show="showHistoryModal"
      :party-name="supplierName"
      :party-id="currentSupplierForHistory || ''"
      party-noun="supplier"
      :history="supplierPurchaseHistory"
      :current-items="activeItems"
    />

    <!-- Remark Modal (F6) -->
    <div
      v-if="showCustomAddressModal"
      class="fixed inset-0 z-[100] flex items-center justify-center bg-black/60 backdrop-blur-sm"
    >
      <div class="flex flex-col bg-[var(--color-bg)] rounded-2xl border border-[var(--color-border)] shadow-2xl overflow-hidden w-[600px]">
        <!-- Header -->
        <header class="flex items-center justify-between border-b border-[var(--color-border)] bg-[var(--color-surface)] px-6 py-4">
          <span class="text-2xl font-bold uppercase tracking-tight text-[var(--color-text)]">Remark</span>
          <button
            class="text-2xl text-[var(--color-text-muted)] hover:text-[var(--color-text)] transition"
            @click="showCustomAddressModal = false"
          >✕</button>
        </header>

        <!-- Fields -->
        <div class="flex flex-col gap-5 p-6">
          <div class="flex flex-col gap-2">
            <label class="text-lg font-bold uppercase text-[var(--color-text-muted)]">Remark <span class="text-[var(--color-danger)]">*</span></label>
            <textarea
              ref="remarkInputRef"
              v-model="remarkFormText"
              placeholder="Remark"
              rows="3"
              class="rounded-xl border-2 border-[var(--color-border)] bg-[var(--color-bg)] px-4 py-3 text-3xl text-[var(--color-text)] outline-none focus:border-[var(--color-highlight)] transition-colors resize-none"
              @keydown.enter.exact.prevent="saveRemark"
              @keydown.esc.prevent="showCustomAddressModal = false"
            ></textarea>
          </div>
        </div>

        <!-- Footer -->
        <div class="flex justify-end gap-4 border-t border-[var(--color-border)] bg-[var(--color-surface)] px-6 py-4">
          <button
            @click="showCustomAddressModal = false"
            class="rounded-xl border-2 border-[var(--color-border)] bg-[var(--color-bg)] px-8 py-3 text-2xl font-bold text-[var(--color-text)] hover:bg-[var(--color-surface-raised)] transition"
          >Cancel</button>
          <button
            @click="saveRemark"
            class="rounded-xl px-10 py-3 text-2xl font-bold text-[var(--color-text-on-highlight)] transition-all active:scale-95 bg-[var(--color-highlight)]"
          >Save</button>
        </div>
      </div>
    </div>

  </div>
</template>

<script setup>
import DatePickerButton from '../components/DatePickerButton.vue'
import { scrollInvoiceRowIntoView } from '../utils/invoiceScroll.js'
import { ref, computed, onMounted, onUnmounted, watch, nextTick } from 'vue'
import { onBillPanelUpdate } from '../composables/useBillPanelSync.js'
import { useRouter } from 'vue-router'
import { frappeGet, frappePost, linkSupplierToItems, mapItemsAsGstItem } from '../api'
import Item_Invoice_Template from '../components/Item_Invoice_Template.vue'
import { filterPurchaseTaxTemplates, isExemptTemplate, matchingPurchaseTaxTemplate, matchingTaxTemplate } from '../utils/gstTaxTemplates'
import PartyHistoryModal from '../components/PartyHistoryModal.vue'
import Userseries from '../components/Userseries.vue'
import CustomerSearchModal from '../components/CustomerSearchModal.vue'
import QuickItemSearch from '../components/QuickItemSearch.vue'
import ItemSearch from '../components/ItemSearch.vue'
import { clearQuickQtyMap } from '../services/quickQty.js'
import PrintOptionsModal from '../components/PrintOptionsModal.vue'
import JumpToRowModal from '../components/JumpToRowModal.vue'
import Warning from '../components/Warning.vue'
import BatchView from '../components/BatchView.vue'

import { useItemCache, lookupItemInCache, lookupBillableItem, searchBillableItems, uomLabel, itemHasBatch } from '../services/itemCache.js'
import { patchLedgerInCache } from '../services/ledgerCache.js'
import { useCustomerHistory } from '../composables/useCustomerHistory.js'
import { encryptPrice, getFloatPrecision } from '../encryption.js'
import { canModifyDate } from '../composables/usePermission.js'

const precision = getFloatPrecision()
function getDiscPrecision(val) {
  return parseFloat(Number(val || 0).toFixed(precision))
}
import { useShortcuts } from '../services/shortcutManager'
import { useUnpricedItems } from '../composables/useUnpricedItems.js'
import { useAllowedSeries } from '../composables/useAllowedSeries.js'
import { useEntryIdle } from '../composables/useEntryIdle.js'
import { salesInvoiceShortcuts } from '../shortcuts/salesInvoiceShortcuts'
import ShortcutPage from '../components/ShortcutPage.vue'
import PriceListUpdate from './PriceListUpdate.vue'
import BarcodePrintPage from './BarcodePrintPage.vue'
import LandCostVoucher from './land_cost_voucher.vue'

import { formatDMY } from '../utils/date'
import { sortBillPanel } from '../utils/billPanelSort.js'
import RateInput from '../components/RateInput.vue'
import { batchLabel } from '../utils/batch'
import { serverToday, serverNow, serverCalendarDate, toLocalISO, parseCalendarDate } from '../services/serverTime'
import { getSeriesDefaults } from '../services/masterCache.js'
import { dashboardApi } from '../services/dashboard.js'
import { fmtQty } from '../utils/qty.js'
const router = useRouter()

const props = defineProps({
  isSubwindow: Boolean,
  invoiceName: String
})

const emit = defineEmits(['close'])

// --- Data Fetching & State Management ---
const { items: cachedItems, lastSync, refreshItemCache } = useItemCache()
const { allowedSeries: availableSeries, fetchAllowedSeries } = useAllowedSeries()
const {
  fetchSupplierPurchaseHistory, clearHistory, hasSupplierHistory, getSupplierItemHistoryFromCache, historyLoading,
  supplierPurchaseHistory, currentSupplierForHistory,
  fetchItemStock, itemStock, stockLoading,
  fetchItemPrices, itemPrices, pricesLoading,
  otherSuppliersItemHistory, otherSuppliersHistoryLoading, fetchOtherSuppliersItemHistory
} = useCustomerHistory()

// --- Primary Collections ---
const items = ref([])
const recentInvoices = ref([])

// --- Billing Settings & Defaults ---
const localPriceLists = ref([])
try { localPriceLists.value = JSON.parse(localStorage.getItem('wb-purchase-pricelist') || '[]') } catch { localPriceLists.value = [] }
if (!localPriceLists.value.length) {
  try { localPriceLists.value = JSON.parse(localStorage.getItem('wb-pricelist') || '[]') } catch { localPriceLists.value = [] }
}
const localTaxTemplates = ref([])
try { localTaxTemplates.value = JSON.parse(localStorage.getItem('wb-purchase-tax-template') || '[]') } catch { localTaxTemplates.value = [] }
const localWarehouses = ref([])
try { localWarehouses.value = JSON.parse(localStorage.getItem('wb-warehouses') || '[]') } catch { localWarehouses.value = [] }
const localCostCenters = ref([])
try { localCostCenters.value = JSON.parse(localStorage.getItem('wb-cost-centers') || '[]') } catch { localCostCenters.value = [] }

const priceList = ref(localPriceLists.value[0] || 'Standard Buying')
const taxTemplate = ref(localTaxTemplates.value[0] || '')
const warehouse = ref(localStorage.getItem('wb-warehouse') || localWarehouses.value[0] || 'None')
const costCenter = ref(localStorage.getItem('wb-cost-center') || localCostCenters.value[0] || 'None')
const isInclusiveTax = ref(localStorage.getItem('wb-tax-type-incl') === '1')
const isReturn = ref(false)

const supplierInvoiceNo = ref('')
const supplierInvoiceDate = ref(serverToday())
// Supplier bill no/date and remark stored on the server; a submitted bill edits these via its Save button
const savedSupplierInvoiceNo = ref('')
const savedSupplierInvoiceDate = ref('')
const savedCustomRemarks = ref('')
const savingSupplierBill = ref(false)
const supplierBillChanged = computed(() =>
  supplierInvoiceNo.value.trim() !== savedSupplierInvoiceNo.value
  || supplierInvoiceDate.value !== savedSupplierInvoiceDate.value
  || customRemarks.value.trim() !== savedCustomRemarks.value
)

function handleSupplierInvoiceDateChange(days) {
  const d = parseCalendarDate(supplierInvoiceDate.value)
  d.setDate(d.getDate() + days)
  supplierInvoiceDate.value = toLocalISO(d)
}

// --- Additional Charges ---
const freightEntry = ref('')
const packingEntry = ref('')
const loadingEntry = ref('')
const otherEntry = ref('')
const discountPct = ref('')
const discountDirectAmt = ref('')
const globalDiscountPct = ref('')

watch(globalDiscountPct, (newVal) => {
  const pct = newVal === '' || newVal === null || newVal === undefined ? 0 : parseFloat(newVal)
  if (!isNaN(pct)) {
    items.value.forEach((item, idx) => {
      if (!item.deleted && !item._is_free) {
        item.discount = pct
        recalcAmount(idx)
      }
    })
  }
})

const freightAmt = computed(() => parseFloat(freightEntry.value) || 0)
const packingAmt = computed(() => parseFloat(packingEntry.value) || 0)
const loadingAmt = computed(() => parseFloat(loadingEntry.value) || 0)
const otherAmt = computed(() => parseFloat(otherEntry.value) || 0)

// --- Page & UI State ---
const showSeriesModal = ref(false)
const { entryIdle, startEntryIdle, endEntryIdle, unlessIdle } = useEntryIdle(() => { showSeriesModal.value = true })
const showSupplierModal = ref(false)
const showShortcutPage = ref(false)
const showClearWarning = ref(false)
const showExitWarning = ref(false)
const supplierInitialQuery = ref('')
const showHistoryModal = ref(false)
const invoiceTemplateRef = ref(null)
const customRemarks = ref('')
const customMirrored = ref('')
const isRefreshingSupplier = ref(false)
const isRefreshingPrices = ref(false)
const showCustomAddressModal = ref(false)
const remarkFormText = ref('')
const remarkInputRef = ref(null)

function handleRemarkKeydown(e) {
  if (!showCustomAddressModal.value) return
  if (e.key === 'End') {
    e.preventDefault()
    saveRemark()
  } else if (e.key === 'Escape') {
    e.preventDefault()
    showCustomAddressModal.value = false
  }
}

watch(showCustomAddressModal, (newVal) => {
  if (newVal) {
    remarkFormText.value = customRemarks.value || ''
    window.addEventListener('keydown', handleRemarkKeydown)
    nextTick(() => {
      remarkInputRef.value?.focus()
      remarkInputRef.value?.select()
    })
  } else {
    window.removeEventListener('keydown', handleRemarkKeydown)
  }
})

function saveRemark() {
  if (!remarkFormText.value.trim()) {
    remarkInputRef.value?.focus()
    return
  }
  customRemarks.value = remarkFormText.value
  showCustomAddressModal.value = false
}
const priceListSelectRef = ref(null)
const taxTemplateRef = ref(null)
const inclusiveTaxRef = ref(null)
const costCenterRef = ref(null)
const supplierInvoiceNoRef = ref(null)
// The alert window takes focus; put the cursor back on Supp. Inv No once it is dismissed
function alertSupplierInvoiceNo(msg, select = false) {
  alert(msg)
  window.addEventListener('wb-alert-closed', () => {
    supplierInvoiceNoRef.value?.focus()
    if (select) supplierInvoiceNoRef.value?.select()
  }, { once: true })
}
const globalDiscountInputRef = ref(null)
const supplierInvoiceDateInputRef = ref(null)
const suppDateFocused = ref(false)
const suppDateEntry = ref('')

function isoToDisplayDate(iso) {
  if (!iso) return ''
  const [y, m, d] = iso.split('-')
  return `${d}/${m}/${y}`
}

function onSuppDateFocus(e) {
  suppDateFocused.value = true
  suppDateEntry.value = isoToDisplayDate(supplierInvoiceDate.value)
  nextTick(() => { e.target.select() })
}

function onSuppDateBlur() {
  autoCompleteSuppDate()
  suppDateFocused.value = false
}

function onSuppDateInput(e) {
  let val = e.target.value.replace(/\D/g, '')

  if (val.length === 4) {
    const day = parseInt(val.slice(0, 2))
    const month = parseInt(val.slice(2, 4))
    if (!isNaN(day) && !isNaN(month) && month >= 1 && month <= 12) {
      const now = serverCalendarDate()
      const opts = { year: 'numeric', month: '2-digit' }
      const [y, m] = new Intl.DateTimeFormat('en-CA', opts).format(now).split('-').map(Number)
      let year = y
      if (month > m) year--
      const dayStr = day.toString().padStart(2, '0')
      const monthStr = month.toString().padStart(2, '0')
      supplierInvoiceDate.value = `${year}-${monthStr}-${dayStr}`
      suppDateEntry.value = `${dayStr}/${monthStr}/${year}`
      return
    }
  }

  if (val.length > 2 && val.length <= 4) {
    val = val.slice(0, 2) + '/' + val.slice(2)
  } else if (val.length > 4) {
    val = val.slice(0, 2) + '/' + val.slice(2, 4) + '/' + val.slice(4, 8)
  }

  suppDateEntry.value = val

  if (val.length === 10) {
    const [d, m, y] = val.split('/')
    if (d && m && y && y.length === 4) {
      supplierInvoiceDate.value = `${y}-${m}-${d}`
    }
  }
}

function handleSuppDateBackspace(e) {
  if (suppDateEntry.value && suppDateEntry.value.length > 0) {
    e.preventDefault()
    suppDateEntry.value = ''
    supplierInvoiceDate.value = ''
  }
}

function autoCompleteSuppDate() {
  const val = suppDateEntry.value.replace(/\D/g, '')
  if (val.length >= 1 && val.length <= 2) {
    const day = parseInt(val)
    if (!isNaN(day) && day >= 1 && day <= 31) {
      const now = serverCalendarDate()
      const opts = { year: 'numeric', month: '2-digit' }
      const [y, m] = new Intl.DateTimeFormat('en-CA', opts).format(now).split('-').map(Number)
      const dayStr = day.toString().padStart(2, '0')
      const monthStr = m.toString().padStart(2, '0')
      supplierInvoiceDate.value = `${y}-${monthStr}-${dayStr}`
      suppDateEntry.value = `${dayStr}/${monthStr}/${y}`
    }
  }
}

function parseSuppDate() {
  autoCompleteSuppDate()
  if (isSubmitted.value) {
    saveSubmittedSupplierBill()
    return
  }
  if (supplierInvoiceNo.value.trim()) {
    focusBarcodeInput()
  } else {
    alertSupplierInvoiceNo('Supplier Invoice No is mandatory.')
  }
}
const saveBtnRef = ref(null)
const showPrintModal = ref(false)
const showBarcodeModal = ref(false)
const pendingClearAfterPrint = ref(false)
const showJumpModal = ref(false)
const showPriceListUpdate = ref(false)
const editRowPriceUpdateIdx = ref(null) // null = pending-item context, number = row-edit context
const viewPriceUpdate = ref(false) // opened from view mode: selling prices only, bill untouched
// The pending item or the row whose prices Price List Update is showing
const priceListUpdateItem = computed(() =>
  editRowPriceUpdateIdx.value !== null ? items.value[editRowPriceUpdateIdx.value] : pendingItem.value)
const priceListUpdateItemCode = computed(() => priceListUpdateItem.value?.item_code || '')

const priceListUpdateRate = computed(() => {
  if (editRowPriceUpdateIdx.value !== null) return items.value[editRowPriceUpdateIdx.value]?.rate || 0
  return pendingItem.value?.rate || 0
})

const priceListUpdateUom = computed(() => {
  if (editRowPriceUpdateIdx.value !== null) return items.value[editRowPriceUpdateIdx.value]?.uom || ''
  return pendingItem.value?.uom || ''
})

const priceListUpdateQty = computed(() => {
  if (editRowPriceUpdateIdx.value !== null) return items.value[editRowPriceUpdateIdx.value]?.qty || 0
  return pendingItem.value?.qty || 0
})

const priceListUpdateDiscount = computed(() => {
  if (editRowPriceUpdateIdx.value !== null) return items.value[editRowPriceUpdateIdx.value]?.discount || 0
  return pendingItem.value?.discount || 0
})

const priceListUpdateTaxRate = computed(() => {
  if (isExempted.value) return 0
  if (editRowPriceUpdateIdx.value !== null) return items.value[editRowPriceUpdateIdx.value]?.tax_rate || 0
  return pendingItem.value?.tax_rate || 0
})

const lastEnterTime = ref(0)

const invoiceNo = ref('NEW')
const postingTime = ref('')
const selectedSeries = ref('')
const defaultTemplate = ref('')
const invoiceDate = ref(serverToday())
// '' = every date: the bill panel opens on drafts, then submitted bills grouped under date headers
const sidebarDate = ref('')
const sidebarSearch = ref('')
const sidebarSeries = ref([])
const draftOnly = ref(false)
const sidebarLoading = ref(false)
const isLoadingBill = ref(false)

const isReadOnly = ref(false)
const isSaved = ref(false)
const isSubmitted = ref(false)
// Server copy of the open submitted bill, linked to the Landed Cost Voucher made from it
const submittedBill = ref(null)
const showLcvModal = ref(false)
// No tile check, same as Purchase Submit: the server's Landed Cost Voucher permission decides
const canCreateLcv = computed(() => isSubmitted.value && !!submittedBill.value && !isReturn.value)
let tabId = sessionStorage.getItem('wb_tab_id')
if (!tabId) {
  tabId = Math.random().toString(36).substring(2, 15)
  sessionStorage.setItem('wb_tab_id', tabId)
}

const hasLock = ref(false)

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
  if (!canModifyDate()) return
  const d = parseCalendarDate(invoiceDate.value)
  d.setDate(d.getDate() + days)
  invoiceDate.value = toLocalISO(d)
}

async function fetchRecentInvoices() {
  sidebarLoading.value = true
  try {
    const invoices = await frappeGet('ssplbilling.api.purchase_api.get_purchase_invoices', {
      query: sidebarSearch.value,
      limit: 100,
      posting_date: sidebarDate.value || 'all',
      naming_series: sidebarSeries.value.join(','),
      draft_only: draftOnly.value,
      company: localStorage.getItem('wb-company') || ''
    })
    // All dates leaves out submitted bills dated after today; a search or a picked date still shows them
    recentInvoices.value = sortBillPanel(invoices || [], { hideFuture: !sidebarDate.value && !sidebarSearch.value })
  } catch (e) {
    recentInvoices.value = []
  }
  sidebarLoading.value = false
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
  try {
    isLoadingBill.value = true
    const data = await frappeGet('ssplbilling.api.purchase_api.get_purchase_invoice', { invoice_name: item.name })

    if (data.name !== invoiceNo.value) supplierItemsOnly.value = true // reloading the same bill keeps it
    invoiceNo.value = data.name
    postingTime.value = data.posting_time || ''
    selectedSeries.value = data.naming_series || selectedSeries.value
    invoiceDate.value = data.posting_date || invoiceDate.value
    supplierInvoiceNo.value = data.bill_no || ''
    supplierInvoiceDate.value = data.bill_date || data.posting_date || serverToday()
    savedSupplierInvoiceNo.value = supplierInvoiceNo.value
    savedSupplierInvoiceDate.value = supplierInvoiceDate.value

    supplierId.value = data.supplier || ''
    fetchSupplierPurchaseHistory(supplierId.value)
    supplierName.value = data.supplier_name || data.customer_name || 'Select Supplier...'
    supplierAddressName.value = data.supplier_address || ''
    supplierState.value = data.state || ''
    supplierAddress.value = [data.address_line1, data.city, data.state].filter(Boolean).join(', ')
    supplierGstin.value = data.supplier_gstin || ''
    supplierMobile.value = data.supplier_mobile || ''
    supplierDetails.value = data.supplier_mobile || data.supplier_email || ''

    customRemarks.value = data.custom_remarks || ''
    savedCustomRemarks.value = customRemarks.value
    customMirrored.value = data.custom_mirrored || ''

    if (data.price_list) priceList.value = data.price_list
    if (data.tax_template) taxTemplate.value = data.tax_template
    warehouse.value = data.set_warehouse || localStorage.getItem('wb-warehouse') || localWarehouses.value[0] || 'None'
    nextTick(() => {
      isInclusiveTax.value = data.is_inclusive === 1
    })
    isReturn.value = data.is_return === 1
    if (data.cost_center) costCenter.value = data.cost_center

    freightEntry.value = data.freight_amount || ''
    packingEntry.value = data.packing_amount || ''
    loadingEntry.value = data.loading_amount || ''
    otherEntry.value = data.other_charges_amount || ''

    discountPct.value = data.discount_percentage || ''
    discountDirectAmt.value = data.additional_discount_amount || ''


    items.value = (data.items || []).map(i => {
      const discount = i.discount || 0
      const effectiveRate = i.rate || 0
      const preDiscountRate = discount > 0
        ? (i.price_list_rate ?? (discount < 100
          ? parseFloat((effectiveRate / (1 - getDiscPrecision(discount) / 100)).toFixed(precision))
          : 0))
        : effectiveRate
      return {
        item_code: i.item_code,
        item_name: i.item_name,
        qty: i.qty,
        rate: preDiscountRate,
        _base_rate: i.price_list_rate || preDiscountRate,
        price_list_rate: i.price_list_rate || preDiscountRate,
        discount,
        uom: i.uom || 'Nos',
        tax_rate: i.tax_rate || 0,
        batch_no: i.batch_no || '',
        deleted: false,
        _is_free: effectiveRate === 0,
        amount: parseFloat(((i.qty || 0) * effectiveRate).toFixed(precision)),
      }
    })

    selectedRowIdx.value = -1
    editingRowIdx.value = -1
    pendingItem.value = null
    newItemCode.value = ''
    isReadOnly.value = true
    isSaved.value = true
    endEntryIdle()
    isSubmitted.value = data.docstatus === 1
    submittedBill.value = isSubmitted.value ? data : null
  } catch (e) {
    console.error('Failed to load invoice:', e)
    alert('Failed to load invoice: ' + item.name)
  } finally {
    nextTick(() => {
      isLoadingBill.value = false
    })
  }
}

const supplierName = ref('Select Supplier...')
const supplierId = ref('')
// Price List Update uses the item's Competitive Item percentages, then the supplier's, instead of the item's own
const overridePercentages = ref(true)
// Supplier's own pricelist percentages, shown on hover over the Override button
const supplierPercentages = ref([])
const supplierPercentagesLoading = ref(false)
let supplierPercentagesFor = ''
async function loadSupplierPercentages() {
  const supplier = supplierId.value
  if (!supplier || supplier === supplierPercentagesFor) return
  supplierPercentagesFor = supplier
  supplierPercentagesLoading.value = true
  try {
    const rows = await frappeGet('ssplbilling.api.supplier_creator_api.get_supplier_pricelist_percentages', { supplier }) || []
    if (supplierId.value === supplier) supplierPercentages.value = rows
  } catch {
    supplierPercentagesFor = ''
    supplierPercentages.value = []
  } finally {
    supplierPercentagesLoading.value = false
  }
}
const supplierDetails = ref('')
const supplierAddress = ref('')
const supplierAddressName = ref('')
const supplierMobile = ref('')
const supplierGstin = ref('')

// Tax template from the selected series' settings; may be missing from the synced list
const seriesTaxTemplate = ref('')
// Exempted always. With a supplier GSTIN also in-state (same state as the company) or out-state.
const visibleTaxTemplates = computed(() => isReadOnly.value || !supplierId.value
  ? localTaxTemplates.value
  : filterPurchaseTaxTemplates(localTaxTemplates.value, localStorage.getItem('wb-gst'), supplierGstin.value))
// The series' price list / tax template (SSPL Billing Settings) always shows, even when the
// synced lists lack it (selling list, other company's template, lists not synced yet)
const priceListOptions = computed(() => {
  const list = [...localPriceLists.value]
  if (priceList.value && !list.includes(priceList.value)) list.unshift(priceList.value)
  return list.length ? list : ['Standard Buying']
})
const taxTemplateOptions = computed(() => {
  const list = [...visibleTaxTemplates.value]
  if (taxTemplate.value && !list.includes(taxTemplate.value)) list.unshift(taxTemplate.value)
  return list
})

// Lists come from the dashboard's settings sync; fill them here when that has not run yet
async function syncPurchaseMasters() {
  if (localStorage.getItem('wb-purchase-pricelist') && localTaxTemplates.value.length) return
  try {
    const meta = await dashboardApi.getSyncMetadata(localStorage.getItem('wb-company') || '')
    if (meta?.purchase_price_lists?.length) {
      localStorage.setItem('wb-purchase-pricelist', JSON.stringify(meta.purchase_price_lists))
      localPriceLists.value = meta.purchase_price_lists
    }
    if (meta?.purchase_tax_templates) {
      localStorage.setItem('wb-purchase-tax-template', JSON.stringify(meta.purchase_tax_templates))
      localTaxTemplates.value = meta.purchase_tax_templates
    }
  } catch (e) {
    console.warn('[PurchaseInvoice] Failed to sync price lists / tax templates:', e)
  }
}

// Set when the supplier or series (not the user) changes the template, so the inclusive-tax tick is kept
let autoTaxTemplate = null
function applyTaxTemplate(matching) {
  if (matching === taxTemplate.value) return
  autoTaxTemplate = matching
  taxTemplate.value = matching
}
function supplierTaxTemplate(template) {
  return matchingPurchaseTaxTemplate(
    template, localTaxTemplates.value, localStorage.getItem('wb-gst'), supplierGstin.value, seriesTaxTemplate.value)
}
watch([supplierGstin, taxTemplate, supplierId, isReadOnly, isSaved], ([gstin, template, supplier], [oldGstin, oldTemplate, oldSupplier]) => {
  if (isReadOnly.value || isLoadingBill.value || !supplier) return
  // Exempted chosen by the user stays until the supplier (or series) changes
  if (isExemptTemplate(template) && gstin === oldGstin && supplier === oldSupplier) return
  // Opening a saved bill for edit keeps its template (only in/out-state is corrected)
  const keepSaved = isSaved.value && gstin === oldGstin && template === oldTemplate && supplier === oldSupplier
  applyTaxTemplate(keepSaved
    ? matchingTaxTemplate(template, localTaxTemplates.value, localStorage.getItem('wb-gst'), gstin)
    : supplierTaxTemplate(template))
}, { flush: 'sync' })
const supplierLastInvDate = ref('')
const supplierState = ref('')
const submitting = ref(false)

const newItemCode = ref('')
const newCodeInput = ref(null)
const quickSearchResults = ref([])
// Quick Search opens listing only items linked to the supplier. Per bill: on for every new bill
const supplierItemsOnly = ref(true)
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
const editQuickSearchRowIdx = ref(null)
const itemSearchTargetRowIdx = ref(null)
const pendingItem = ref(null)
const pendingQtyInput = ref(null)
const pendingUomSelect = ref(null)
const pendingRateInput = ref(null)
const pendingDiscInput = ref(null)
const selectedRowIdx = ref(-1)
const isViewing = ref(false)
let viewReturnFocus = null
const rowRefs = ref([])
const editingRowIdx = ref(-1)
const originalRowCode = ref('')
const editingField = ref(null) // 'code' | 'qty' | 'uom' | 'rate' | 'disc' | 'net'
const editCodeInput = ref(null)
const editQtyInput = ref(null)
const editUomSelect = ref(null)
const editRateInput = ref(null)
const editDiscInput = ref(null)
const editNetInput = ref(null)
const netDraft = ref(null) // net rate being typed; null = show the one derived from disc %

// --- Computeds ---
// The row added or edited last. The side panel keeps showing it while the cursor waits in the code box.
const lastEnteredRow = ref(null)
// The item the side panel is about: being entered, selected, else last entered (if still on this bill)
const activeRow = computed(() => {
  if (pendingItem.value) return pendingItem.value
  if (selectedRowIdx.value !== -1) return items.value[selectedRowIdx.value] || null
  const last = lastEnteredRow.value
  return last && !last.deleted && items.value.includes(last) ? last : null
})
const activeItemCode = computed(() => activeRow.value?.item_code || null)

// --- Item schemes (floating window) ---
// Active Item Scheme rows valid on the bill date; this supplier's / any-supplier rows first.
const schemeCache = new Map()
const rawItemSchemes = ref([])
let schemeReq = 0
async function fetchItemSchemes(code) {
  const req = ++schemeReq
  if (!code) { rawItemSchemes.value = []; return }
  if (schemeCache.has(code)) { rawItemSchemes.value = schemeCache.get(code); return }
  rawItemSchemes.value = []
  try {
    const list = await frappeGet('ssplbilling.api.item_api.get_item_schemes', { item_code: code })
    schemeCache.set(code, list || [])
    if (req === schemeReq) rawItemSchemes.value = list || []
  } catch {
    if (req === schemeReq) rawItemSchemes.value = []
  }
}
const itemSchemes = computed(() => {
  const day = invoiceDate.value || serverToday()
  return rawItemSchemes.value
    .filter(sc => sc.active && (!sc.valid_from || sc.valid_from <= day) && (!sc.valid_to || sc.valid_to >= day))
    .map(sc => ({ ...sc, _mine: !sc.supplier || sc.supplier === supplierId.value }))
    .sort((a, b) => (b._mine - a._mine) || (a.min_qty - b.min_qty))
})
// "10+1 Nos" for Free Qty; "10 Nos 5% off" / "10 Nos ₹20 off" for discounts (stock UOM).
function schemeLabel(sc) {
  const uom = lookupItemInCache(activeItemCode.value)?.uom || ''
  if (sc.scheme_type === 'Free Qty') return `${sc.min_qty}+${sc.free_qty} ${uom}`.trim()
  const off = sc.scheme_type === 'Discount %' ? `${sc.discount_value}%` : `₹${sc.discount_value}`
  return `${sc.min_qty} ${uom} ${off} off`.replace(/\s+/g, ' ')
}

// --- Supplier agreed rates (Item > Supplier Agreed Rates table, Item Agreed Rate rows) ---
// Net rate after discount, per stock UOM, agreed with this supplier. A row billed above it turns
// red, so a supplier who overbills and settles with a credit note later is caught every time.
const agreedRates = ref({})
let agreedReq = 0
async function loadAgreedRates(supplier) {
  const req = ++agreedReq
  if (!supplier) { agreedRates.value = {}; return }
  try {
    const map = await frappeGet('ssplbilling.api.purchase_api.get_agreed_rates', { supplier })
    if (req === agreedReq) agreedRates.value = map || {}
  } catch {
    if (req === agreedReq) agreedRates.value = {}
  }
}
watch(supplierId, s => loadAgreedRates(s), { immediate: true })

function uomFactor(itemCode, uom) {
  const cached = lookupItemInCache(itemCode)
  if (!uom || !cached || uom === cached.uom) return 1
  const cf = parseFloat((cached.uoms || []).find(u => u.uom === uom)?.conversion_factor)
  return cf > 0 ? cf : 1
}
// { agreed (in the row's UOM), excess (per row UOM), total } when the row's net rate is above the
// agreed rate; null when there is no agreed rate or the row is fine (free, deleted, return bill).
function agreedCheck(item) {
  if (!item || item.deleted || item._is_free || isReturn.value) return null
  const agreed = agreedRates.value[item.item_code]?.rate
  if (!agreed) return null
  const cf = uomFactor(item.item_code, item.uom)
  const agreedInUom = agreed * cf
  const net = (item.rate || 0) * (1 - getDiscPrecision(item.discount) / 100)
  const excess = net - agreedInUom
  if (excess <= 0.005) return null
  return { agreed: agreedInUom, excess, total: excess * Math.abs(item.qty || 0) }
}
// Overbilling of the side panel's item, for the side panel only.
const activeOvercharge = computed(() => agreedCheck(activeRow.value))
const activeAgreedRate = computed(() =>
  activeItemCode.value ? agreedRates.value[activeItemCode.value] || null : null)

// Alt+A — set / change / remove the agreed rate of the selected row's (or pending) item for
// this supplier. Prefilled with the agreed rate, else the row's net rate per stock UOM.
async function handleSetAgreedRate() {
  if (!supplierId.value) { alert('Please select a supplier first.'); return }
  const item = pendingItem.value || (selectedRowIdx.value !== -1 ? items.value[selectedRowIdx.value] : null)
  if (!item?.item_code) { alert('Select an item row first.'); return }
  const stockUom = lookupItemInCache(item.item_code)?.uom || item.uom || ''
  const current = agreedRates.value[item.item_code]?.rate
  const rowNet = ((item.rate || 0) * (1 - getDiscPrecision(item.discount) / 100)) / uomFactor(item.item_code, item.uom)
  const input = prompt(
    `Agreed net rate (after discount, before tax) per ${stockUom} for ${item.item_code}\n` +
    `from ${supplierName.value}. Enter 0 to remove.`,
    (current ?? rowNet).toFixed(precision),
  )
  if (input === null) return
  const rate = parseFloat(input)
  if (isNaN(rate) || rate < 0) { alert('Enter a valid rate.'); return }
  try {
    const saved = await frappePost('ssplbilling.api.purchase_api.set_agreed_rate', {
      supplier: supplierId.value, item_code: item.item_code, rate,
    })
    const next = { ...agreedRates.value }
    if (rate > 0 && saved?.rate) next[item.item_code] = saved
    else delete next[item.item_code]
    agreedRates.value = next
  } catch (e) {
    alert('Failed to save agreed rate: ' + (e?.message || e))
  }
}

const filteredItemPrices = computed(() => {
  return (itemPrices.value || []).filter(p => {
    if (p.buying) return false
    const name = (p.price_list || '').toLowerCase()
    if (name.includes('buying')) return false
    return true
  })
})

const isExempted = computed(() => isExemptTemplate(taxTemplate.value))

// Amount column toggle (display only; item.amount is never changed).
// Off: amount as entered. On: tax added, or tax removed when rates are tax-inclusive.
const amountToggled = ref(false)
const amountLabel = computed(() => {
  if (!amountToggled.value) return 'Amount'
  return isInclusiveTax.value ? 'Net Amt' : 'Amt+Tax'
})
const amountToggleTitle = computed(() => {
  if (amountToggled.value) return 'Click to show amount as entered'
  return isInclusiveTax.value ? 'Click to show amount without tax' : 'Click to show amount including tax'
})

function displayAmount(amount, taxRate) {
  const base = amount || 0
  if (!amountToggled.value || isExempted.value) return base
  const taxFactor = 1 + (taxRate || 0) / 100
  return isInclusiveTax.value ? base / taxFactor : base * taxFactor
}

const activeItems = computed(() => items.value.filter(i => !i.deleted))

// Rows whose rate differs from the item's last purchase, or that have none to compare with, while
// the selling prices (MRP aside) were not updated for this bill.
// Half-typed codes are not items yet, so only cached ones are looked up.
const { unpricedItems } = useUnpricedItems(
  computed(() => {
    if (isReturn.value) return []
    const codes = activeItems.value.map(i => i.item_code)
    if (pendingItem.value) codes.push(pendingItem.value.item_code)
    return [...new Set(codes)].filter(code => lookupItemInCache(code)).sort()
  }),
  invoiceNo,
  () => activeItems.value.some(priceChange) || !!priceChange(pendingItem.value),
)
function priceChange(item) {
  if (!item || item.deleted || item._is_free || isReturn.value) return null
  const last = unpricedItems.value[item.item_code]
  if (last === undefined || !item.rate) return null
  if (last === null) return { arrow: '', note: 'No earlier purchase to compare with. Check the selling prices and update the price list.' }
  const factor = uomFactor(item.item_code, item.uom)
  const difference = netRateOf(item) / factor - last
  // Unit conversions leave tiny differences
  if (Math.abs(difference) <= Math.max(0.01, last * 0.001)) return null
  return {
    arrow: difference > 0 ? '▲' : '▼',
    note: `Last net purchase rate was ${format2p(last * factor)} per ${item.uom || 'Nos'}, now ${format2p(netRateOf(item))}. Update the price list.`,
  }
}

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
    return sum + ((rate * qty) * (getDiscPrecision(disc) / 100))
  }, 0).toFixed(precision)
})

const discountFactor = computed(() => {
  const grossSubtotal = activeItems.value.reduce((sum, item) => sum + item.amount, 0)
  const discountBase = grossSubtotal + (isInclusiveTax.value ? 0 : taxOnGross.value)
  if (discountBase <= 0) return 1
  return (discountBase - discountAmt.value) / discountBase
})

const selectedItemHistory = computed(() => getSupplierItemHistoryFromCache(activeItemCode.value))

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

watch(items, (newItems) => {
  newItems.forEach((_, idx) => recalcAmount(idx))
}, { deep: true })

watch(activeItemCode, code => fetchItemSchemes(code), { immediate: true })

watch([activeItemCode, supplierId], ([code, suppId]) => {
  if (code) {
    fetchItemStock(code)
    fetchItemPrices(code)
    fetchOtherSuppliersItemHistory(code, suppId)
  } else {
    fetchOtherSuppliersItemHistory(null)
  }
})

watch(taxTemplate, (val) => {
  const isAuto = val === autoTaxTemplate
  autoTaxTemplate = null
  if (!val || isAuto) return
  isInclusiveTax.value = val.toLowerCase().includes('inclusive')
})

watch(isReturn, (val) => {
  items.value.forEach((item, idx) => {
    if (item.deleted || item._is_free) return
    item.qty = val ? -Math.abs(item.qty || 0) : Math.abs(item.qty || 0)
    recalcAmount(idx)
  })
  if (pendingItem.value) {
    pendingItem.value.qty = val ? -Math.abs(pendingItem.value.qty || 0) : Math.abs(pendingItem.value.qty || 0)
  }
})

watch(priceList, (newList) => {
  if (!newList || isLoadingBill.value) return
  updateTableRates()
  refreshItemCache('Purchase', newList, warehouse.value)
    .then(() => {
      // Re-check the guard: a saved bill may have been opened while this was in
      // flight, and repricing it here would overwrite the stored rates.
      if (isLoadingBill.value || priceList.value !== newList) return
      updateTableRates()
    })
    .catch(e => console.warn('[PurchaseInvoice] Background price refresh failed:', e))
})

watch(warehouse, (newVal) => {
  if (!newVal || isLoadingBill.value) return
  refreshItemCache('Purchase', priceList.value, newVal)
    .then(() => {
      if (isLoadingBill.value || warehouse.value !== newVal) return
      updateTableRates()
    })
    .catch(e => console.warn('[PurchaseInvoice] Background price refresh failed:', e))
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

function formatTime(timeStr) {
  if (!timeStr) return ''
  const parts = timeStr.split('.')
  let mainTime = parts[0].trim()
  if (/^\d:\d{2}:\d{2}$/.test(mainTime)) {
    mainTime = '0' + mainTime
  }
  return mainTime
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
  globalDiscountPct.value = ''
  freightEntry.value = ''
  loadingEntry.value = ''
  packingEntry.value = ''
  otherEntry.value = ''
  supplierInvoiceNo.value = ''
  supplierInvoiceDate.value = serverToday()
  clearHistory()
  supplierItemsOnly.value = true
  // The supplier stays on the page for the next bill
  if (supplierId.value) fetchSupplierPurchaseHistory(supplierId.value)
  customRemarks.value = ''
  customMirrored.value = ''
  invoiceNo.value = 'NEW'
  postingTime.value = ''
  isReturn.value = false
  isReadOnly.value = false
  isSaved.value = false
  isSubmitted.value = false
  submittedBill.value = null
  warehouse.value = localStorage.getItem('wb-warehouse') || localWarehouses.value[0] || 'None'
  if (selectedSeries.value) {
    try {
      const res = await getSeriesDefaults(selectedSeries.value, 'Purchase Invoice')
      defaultTemplate.value = res.print_format || ''
    } catch {}
    await refreshInvoiceNo()
  }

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
  nextTick(() => { invoiceTemplateRef.value?.focusSidebarList() })
}

function handleModifyPanelKeydown(e) {
  if (e.key !== 'ArrowUp' && e.key !== 'ArrowDown') return
  e.preventDefault()
  const refs = [
    supplierInvoiceNoRef.value,
    supplierInvoiceDateInputRef.value,
    priceListSelectRef.value,
    taxTemplateRef.value,
    inclusiveTaxRef.value,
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
    supplierInitialQuery.value = supplierId.value || supplierName.value
    showSupplierModal.value = true
  } else {
    showSeriesModal.value = true
  }
}

// Warns when another bill from this supplier already carries the supplier invoice no;
// the server enforces the same rule on save
async function isDuplicateSupplierInvoiceNo() {
  const billNo = supplierInvoiceNo.value.trim()
  if (!billNo || !supplierId.value || isReturn.value) return false
  try {
    const res = await frappeGet('ssplbilling.api.purchase_api.check_supplier_bill_no', {
      supplier: supplierId.value,
      bill_no: billNo,
      company: localStorage.getItem('wb-company') || '',
      posting_date: invoiceDate.value || '',
      invoice_name: isSaved.value ? invoiceNo.value : '',
    })
    if (res?.duplicate) {
      alertSupplierInvoiceNo(`Supplier Invoice No ${billNo} is already used in Purchase Invoice ${res.duplicate}.`, true)
      return true
    }
  } catch (e) {
    console.error('Supplier invoice no check failed:', e)
  }
  return false
}

async function onSupplierInvoiceNoEnter() {
  if (!supplierInvoiceNo.value.trim()) { alertSupplierInvoiceNo('Supplier Invoice No is mandatory.'); return }
  if (await isDuplicateSupplierInvoiceNo()) return
  supplierInvoiceDateInputRef.value?.focus()
}

// A submitted bill only allows its supplier bill no, date and remark to change
async function saveSubmittedSupplierBill() {
  const billNo = supplierInvoiceNo.value.trim()
  if (!billNo) { alertSupplierInvoiceNo('Supplier Invoice No is mandatory.'); return }
  if (!supplierInvoiceDate.value) { alert('Supplier Invoice Date is mandatory.'); return }
  if (!supplierBillChanged.value || savingSupplierBill.value) return
  if (billNo !== savedSupplierInvoiceNo.value && await isDuplicateSupplierInvoiceNo()) return
  savingSupplierBill.value = true
  try {
    const res = await frappePost('ssplbilling.api.purchase_api.update_supplier_bill_no', {
      invoice_name: invoiceNo.value,
      bill_no: billNo,
      bill_date: supplierInvoiceDate.value,
      custom_remarks: customRemarks.value.trim(),
    }, { silent: true })
    savedSupplierInvoiceNo.value = res?.bill_no || billNo
    savedSupplierInvoiceDate.value = res?.bill_date || supplierInvoiceDate.value
    supplierInvoiceNo.value = savedSupplierInvoiceNo.value
    supplierInvoiceDate.value = savedSupplierInvoiceDate.value
    savedCustomRemarks.value = res?.custom_remarks ?? customRemarks.value.trim()
    customRemarks.value = savedCustomRemarks.value
    document.activeElement?.blur()
  } catch (e) {
    alert('Failed to update supplier bill details: ' + (e?.message || e))
  } finally {
    savingSupplierBill.value = false
  }
}

function revertSubmittedSupplierBill() {
  supplierInvoiceNo.value = savedSupplierInvoiceNo.value
  supplierInvoiceDate.value = savedSupplierInvoiceDate.value
  customRemarks.value = savedCustomRemarks.value
  suppDateEntry.value = isoToDisplayDate(savedSupplierInvoiceDate.value)
}

async function handleSave() {
  // Submitted bills cannot change; browse their items read-only instead
  if (isSubmitted.value) {
    startViewMode()
    return
  }
  if (submitting.value) return
  if (isReadOnly.value && isSaved.value) {
    await handleModify()
    return
  }

  const active = items.value.filter(i => !i.deleted)
  if (!active.length) { alert('No items to save'); return }
  if (!supplierId.value) { alert('Please select a supplier first.'); return }
  if (!supplierInvoiceNo.value.trim()) { alertSupplierInvoiceNo('Supplier Invoice No is mandatory.'); return }
  if (!selectedSeries.value) { alert('Please select a series first.'); return }
  // ERPNext refuses to submit a batch item with no batch unless the item numbers batches itself
  const needsBatchIdx = items.value.findIndex(i => !i.deleted && !i.batch_no && batchRequired(i.item_code))
  if (needsBatchIdx >= 0) {
    alert(`Select a batch for ${items.value[needsBatchIdx].item_code} — it does not create batches automatically.`)
    openBatchView({ type: 'row', index: needsBatchIdx })
    return
  }

  submitting.value = true

  // Fetch the latest supplier details from the server before saving
  try {
    const supplier = await frappeGet('ssplbilling.api.supplier_creator_api.get_supplier_details', { supplier: supplierId.value })
    if (supplier) {
      supplierName.value = supplier.supplier_name || supplier.name || supplierName.value
      supplierId.value = supplier.name || supplierId.value
      supplierDetails.value = supplier.mobile || supplier.email || ''
      supplierMobile.value = supplier.mobile || ''
      supplierGstin.value = supplier.gstin || ''
      if (!supplierAddressName.value || supplierAddressName.value === supplier.address_name) {
        supplierAddressName.value = supplier.address_name || ''
        supplierState.value = supplier.state || ''
        const addrParts = [supplier.address_line1, supplier.city, supplier.state].filter(Boolean)
        supplierAddress.value = addrParts.join(', ')
      }
    }
  } catch (err) {
    console.error('Failed to fetch latest supplier details from server:', err)
  }
  // Charges are always sent; without an account configured in this browser the server reuses
  // the bill's existing account for that charge, or refuses instead of dropping it.
  const additionalCharges = []
  const freight = parseFloat(freightEntry.value) || 0
  const loading = parseFloat(loadingEntry.value) || 0
  const packing = parseFloat(packingEntry.value) || 0
  const other = parseFloat(otherEntry.value) || 0
  if (freight !== 0) {
    additionalCharges.push({ charge_type: 'Actual', account_head: localStorage.getItem('wb_freight') || null, tax_amount: freight, description: 'Freight' })
  }
  if (loading !== 0) {
    additionalCharges.push({ charge_type: 'Actual', account_head: localStorage.getItem('wb-tax-paid-on-purchase') || null, tax_amount: loading, description: 'Tax Paid' })
  }
  if (packing !== 0) {
    additionalCharges.push({ charge_type: 'Actual', account_head: localStorage.getItem('wb-packing') || null, tax_amount: packing, description: 'Packing' })
  }
  if (other !== 0) {
    additionalCharges.push({ charge_type: 'Actual', account_head: localStorage.getItem('wb-other-charges') || null, tax_amount: other, description: 'Other Charges' })
  }


  const payload = {
    company: localStorage.getItem('wb-company') || '',
    naming_series: selectedSeries.value,
    supplier: supplierId.value,
    supplier_address: supplierAddressName.value,
    bill_no: supplierInvoiceNo.value,
    bill_date: supplierInvoiceDate.value,
    update_stock: 1,
    date: invoiceDate.value,
    price_list: priceList.value,
    custom_remarks: customRemarks.value || '',
    custom_mirrored: customMirrored.value || '',
    discount_percentage: discountPct.value,
    discount_amount: discountDirectAmt.value,
    tax_template: taxTemplate.value,
    cost_center: costCenter.value,
    set_warehouse: warehouse.value,
    is_inclusive: isInclusiveTax.value ? 1 : 0,
    is_return: isReturn.value ? 1 : 0,
    taxes: additionalCharges,
    items: active.map(i => ({
      item_code: i.item_code,
      qty: i.qty,
      uom: i.uom || 'Nos',
      rate: parseFloat(((i.rate || 0) * (1 - getDiscPrecision(i.discount) / 100)).toFixed(precision)),
      // The purchase API derives discounted rates from price_list_rate, so it
      // must reflect the price entered on this invoice rather than the cached list price.
      price_list_rate: i.rate || 0,
      discount_percentage: i.discount || 0,
      batch_no: i.batch_no || '',
    }))
  }

  const isUpdate = isSaved.value

  try {
    let res
    if (isUpdate) {
      payload.invoice_name = invoiceNo.value
      res = await frappePost('ssplbilling.api.purchase_api.update_purchase_invoice', {
        data: JSON.stringify(payload)
      })
      if (res.invoice_name || res.grand_total !== undefined) {
        await releaseLock()
        if (props.isSubwindow) {
          emit('close')
          return
        }
        isReadOnly.value = true
        isSaved.value = true
        fetchRecentInvoices()
        pendingClearAfterPrint.value = false
        showPrintModal.value = true
      }
    } else {
      res = await frappePost('ssplbilling.api.purchase_api.create_purchase_invoice', {
        data: JSON.stringify(payload)
      })
      if (res.invoice_name) {
        invoiceNo.value = res.invoice_name
        isSaved.value = true
        isReadOnly.value = true
        fetchRecentInvoices()
        pendingClearAfterPrint.value = true
        showPrintModal.value = true
      }
    }
  } catch (error) {
    console.error('Error saving invoice:', error)
    alert(isUpdate ? 'Failed to update invoice.' : 'Failed to save invoice.')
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

async function handleModify() {
  if (isSubmitted.value) {
    alert('Bill is submitted. Modify is denied.')
    return
  }
  if (!isReadOnly.value || !isSaved.value) return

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
  } catch (err) {
    console.error(err)
    alert(err.message || 'Failed to check bill editing status.')
    return
  }

  isReadOnly.value = false
  if (items.value.length > 0) {
    focusRow(0)
  } else {
    focusBarcodeInput()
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

async function closePrintModal() {
  showPrintModal.value = false
  if (!pendingClearAfterPrint.value) return
  pendingClearAfterPrint.value = false

  items.value = []
  pendingItem.value = null
  newItemCode.value = ''
  quickSearchResults.value = []
  selectedRowIdx.value = -1
  editingRowIdx.value = -1
  editingField.value = null
  discountPct.value = ''
  discountDirectAmt.value = ''
  globalDiscountPct.value = ''
  freightEntry.value = ''
  loadingEntry.value = ''
  packingEntry.value = ''
  otherEntry.value = ''
  supplierInvoiceNo.value = ''
  supplierInvoiceDate.value = serverToday()
  clearHistory()
  supplierItemsOnly.value = true
  // The supplier stays on the page for the next bill
  if (supplierId.value) fetchSupplierPurchaseHistory(supplierId.value)

  isSaved.value = false
  isReadOnly.value = false
  isSubmitted.value = false
  submittedBill.value = null
  await refreshInvoiceNo()

  nextTick(() => { newCodeInput.value?.focus() })
}

// Read-only preview of the next number — never taken from the (10-min) series-defaults
// cache, which would go stale after a save. The real number is assigned on save.
async function refreshInvoiceNo() {
  if (!selectedSeries.value) { invoiceNo.value = 'NEW'; return }
  try {
    const series = await frappeGet('ssplbilling.api.purchase_api.get_next_bill_no', { naming_series: selectedSeries.value })
    invoiceNo.value = series || 'NEW'
  } catch {
    invoiceNo.value = 'NEW'
  }
}

function handleCancel() {
  const hasParty = supplierId.value;
  const hasItems = items.value.length > 0;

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
      if (items.value.length === 0 || isReadOnly.value) {
        goBack();
      } else {
        selectedRowIdx.value = -1
        editingRowIdx.value = -1
        editingField.value = null
        focusBarcodeInput()
      }
    }
  }
}


// --- Export / Import CSV ---
const csvImportRef = ref(null)

function handleExport() {
  if (!items.value.length) return
  const header = ['item_code', 'item_name', 'qty', 'uom', 'rate', 'discount', 'tax_rate', 'amount']
  const rows = items.value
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
  const csv = [header.join(','), ...rows].join('\n')
  const blob = new Blob([csv], { type: 'text/csv' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `${invoiceNo.value || 'purchase-invoice'}-items.csv`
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

function getItemRateForPriceList(cachedItem, uom = null) {
  if (!cachedItem) return 0
  const plName = priceList.value

  const targetUom = uom || cachedItem.uom || 'Nos'
  if (cachedItem.uom_price_lists?.[plName]?.[targetUom] != null) {
    return cachedItem.uom_price_lists[plName][targetUom]
  }

  const plEntry = (cachedItem.price_lists || []).find(p => p.name === plName)
  if (plEntry) return plEntry.rate

  return parseFloat(cachedItem.price || 0)
}

function updateTableRates() {
  items.value.forEach((item, idx) => {
    if (item.deleted) return
    const cached = lookupItemInCache(item.item_code)
    if (cached) {
      const newRate = getItemRateForPriceList(cached, item.uom)
      item._base_rate = newRate
      item.rate = newRate
      recalcAmount(idx)
    }
  })
}

function recalcAmount(idx) {
  const item = items.value[idx]
  if (!item) return
  const netRate = parseFloat(((item.rate || 0) * (1 - getDiscPrecision(item.discount) / 100)).toFixed(precision))
  item.amount = parseFloat(((item.qty || 0) * netRate).toFixed(precision))
}

function netRateOf(item) {
  return parseFloat(((item.rate || 0) * (1 - getDiscPrecision(item.discount) / 100)).toFixed(precision))
}

// Net rate typed in the Net Rate column: work back to disc %. Blank, zero, or a net at or above
// the rate means no discount, so clearing the field never gives the item away free.
function onNetInput(item, net, idx = null) {
  netDraft.value = net
  const rate = item.rate || 0
  item.discount = net > 0 && net < rate ? getDiscPrecision((1 - net / rate) * 100) : 0
  if (idx !== null) recalcAmount(idx)
}

function onNetCellClick(idx) {
  if (isReadOnly.value || (editingRowIdx.value === idx && editingField.value === 'net')) return
  focusEditField('net', idx)
}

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
  } else if (e.key === 'Enter') {
    e.preventDefault()
    e.stopPropagation()
    if (!items.value[idx]?.item_code) return
    // Submitted bill: update selling prices only; buying price list stays locked
    viewPriceUpdate.value = true
    openRowPriceListUpdate(idx)
  } else if (['ArrowLeft', 'ArrowRight', 'Delete', 'Backspace'].includes(e.key)) {
    // Read mode: no column editing, item search or row deletion
    e.preventDefault()
    e.stopPropagation()
  }
}

function handleViewRowFocusOut(e) {
  // Leave view mode once focus moves anywhere other than another item row
  // (the price list update window opened from view mode doesn't count)
  if (showPriceListUpdate.value) return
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

function onQuickSearchRefresh() {
  // After cache refresh, re-run search if there's a query
  if (newItemCode.value) {
    quickSearchResults.value = searchBillableItems(newItemCode.value)
  }
}

function onQuickSearchSelect(item) {
  if (!item) return
  if (!supplierInvoiceNo.value.trim()) {
    alertSupplierInvoiceNo('Supplier Invoice No is mandatory.')
    quickSearchResults.value = []
    return
  }
  if (!isExempted.value && supplierId.value && !supplierGstin.value.trim()) {
    alert("Add party Gstin or change the tax template to exempted")
    quickSearchResults.value = []
    return
  }
  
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
    if (!applyItemToRow(rowIdx, finalItem)) focusEditField('qty', rowIdx)
    return
  }
  newItemCode.value = ''
  setPendingItem({
    item_code: finalItem.item_code, item_name: finalItem.item_name, qty: 0, rate: getItemRateForPriceList(finalItem, finalItem.uom),
    uom: finalItem.uom || 'Nos', discount: 0, tax_rate: finalItem.tax_rate || 0, deleted: false
  })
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

  if (!isSameItem) {
    const base = getItemRateForPriceList(item, row.uom)
    row._base_rate = base
    row.rate = base
    row.discount = 0
    // A batch belongs to one item
    row.batch_no = ''
  }
  recalcAmount(rowIdx)
  // True when the batch picker took over; it hands focus back to the row's qty itself
  if (!isSameItem && itemHasBatch(item.item_code)) {
    openBatchView({ type: 'row', index: rowIdx })
    return true
  }
  return false
}

// ─── Batch selection ─────────────────────────────────────────────────────────
const showBatchView = ref(false)
const batchTarget = ref(null) // { type: 'pending' } | { type: 'row', index }

// Column only while the bill has a batch item, so ordinary bills keep their width
const showBatchColumn = computed(() =>
  items.value.some(i => !i.deleted && (i.batch_no || itemHasBatch(i.item_code)))
  || !!(pendingItem.value && (pendingItem.value.batch_no || itemHasBatch(pendingItem.value.item_code))))

// Without auto-create, ERPNext needs the batch named on the row
function batchRequired(itemCode) {
  const cached = lookupItemInCache(itemCode)
  return !!Number(cached?.has_batch_no) && !Number(cached?.create_new_batch)
}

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
    nextTick(() => { pendingQtyInput.value?.focus(); pendingQtyInput.value?.select() })
  } else if (t?.type === 'row') {
    focusEditField('qty', t.index)
  }
}

function onBatchSelected(batchNo) {
  if (batchTargetItem.value) batchTargetItem.value.batch_no = batchNo
  closeBatchView()
}

function openItemSearch(query, targetRowIdx = null) {
  if (targetRowIdx === null && !isExempted.value && supplierId.value && !supplierGstin.value.trim()) {
    alert("Add party Gstin or change the tax template to exempted")
    return
  }
  quickSearchResults.value = []
  editQuickSearchRowIdx.value = null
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
  if (!supplierInvoiceNo.value.trim()) {
    alertSupplierInvoiceNo('Supplier Invoice No is mandatory.')
    return
  }
  if (itemSearchTargetRowIdx.value === null && !isExempted.value && supplierId.value && !supplierGstin.value.trim()) {
    alert("Add party Gstin or change the tax template to exempted")
    return
  }
  showItemSearch.value = false
  const rowIdx = itemSearchTargetRowIdx.value
  itemSearchTargetRowIdx.value = null

  // Re-check for barcode match to get correct UOM from the initial query
  const barcodeMatch = lookupItemInCache(itemSearchInitialQuery.value.trim())
  const finalItem = (barcodeMatch && barcodeMatch.item_code === item.item_code) ? barcodeMatch : item

  if (rowIdx !== null) {
    if (!applyItemToRow(rowIdx, finalItem)) focusEditField('qty', rowIdx)
    return
  }
  newItemCode.value = ''
  setPendingItem({
    item_code: finalItem.item_code, item_name: finalItem.item_name, qty: 0, rate: getItemRateForPriceList(finalItem, finalItem.uom),
    uom: finalItem.uom || 'Nos', discount: 0, tax_rate: finalItem.tax_rate || 0, deleted: false
  })
}

function onItemSearchSelectMultiple(entries) {
  if (!supplierInvoiceNo.value.trim()) {
    alertSupplierInvoiceNo('Supplier Invoice No is mandatory.')
    return
  }
  if (!isExempted.value && supplierId.value && !supplierGstin.value.trim()) {
    alert("Add party Gstin or change the tax template to exempted")
    return
  }
  showItemSearch.value = false
  itemSearchTargetRowIdx.value = null

  const globalPct = parseFloat(globalDiscountPct.value)
  const itemDiscount = isNaN(globalPct) ? 0 : globalPct

  for (const entry of entries) {
    const baseRate = getItemRateForPriceList(entry, entry.uom) || 0
    const qty = isReturn.value ? -Math.abs(entry.qty) : entry.qty
    const netRate = parseFloat((baseRate * (1 - getDiscPrecision(itemDiscount) / 100)).toFixed(precision))
    items.value.push({
      item_code: entry.item_code, item_name: entry.item_name, qty, uom: entry.uom || 'Nos',
      rate: baseRate, _base_rate: baseRate,
      discount: itemDiscount, tax_rate: entry.tax_rate || 0,
      amount: parseFloat((qty * netRate).toFixed(precision)),
      deleted: false,
    })
  }
  if (entries.length) lastEnteredRow.value = items.value[items.value.length - 1]

  newItemCode.value = ''
  quickSearchResults.value = []
  nextTick(() => { newCodeInput.value?.focus(); newCodeInput.value?.scrollIntoView({ block: 'nearest' }) })
}

function onEditCodeInput(rowIdx) {
  const code = (items.value[rowIdx]?.item_code || '').trim()
  if (code.length >= 2) {
    const rawResults = searchBillableItems(code)
    quickSearchResults.value = rawResults.map(item => ({
      ...item,
      has_history: hasSupplierHistory(item.item_code)
    }))
    quickSearchAnchor.value = editCodeInput.value
    editQuickSearchRowIdx.value = rowIdx
  } else {
    quickSearchResults.value = []
    editQuickSearchRowIdx.value = null
  }
}

function onEditCodeKeydown(e, rowIdx) {
  if (e.key === 'ArrowRight') {
    e.preventDefault()
    openItemSearch((items.value[rowIdx]?.item_code || '').trim(), rowIdx)
    return
  }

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

  if (e.key === 'Enter') {
    e.preventDefault()
    const code = (items.value[rowIdx]?.item_code || '').trim()
    const match = lookupBillableItem(code)
    if (match) {
      if (!applyItemToRow(rowIdx, match)) focusEditField('qty', rowIdx)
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
      if (getItemUoms(item.item_code).length > 1) {
        focusEditField('uom', idx)
      } else {
        focusEditField('rate', idx)
      }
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

function onEditUomKeydown(e, idx) {
  if (handleCellNavigation(e, idx, 'uom')) {
    return
  }

  if (e.key === 'Enter') {
    e.preventDefault()
    focusEditField('rate', idx)
  } else if (e.key === 'Escape') {
    e.preventDefault()
    e.stopPropagation()
    exitEditMode(idx, true)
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

function onEditDiscKeydown(e, idx, field = 'disc') {
  if (handleCellNavigation(e, idx, field)) {
    return
  }

  if (e.key === 'Enter') {
    e.preventDefault()
    openRowPriceListUpdate(idx)
  } else if (e.key === 'Escape') {
    e.preventDefault()
    e.stopPropagation()
    exitEditMode(idx, true)
  }
}

function getNextField(currentField, itemCode) {
  const fields = ['code', 'qty', 'uom', 'rate', 'disc', 'net']
  const idx = fields.indexOf(currentField)
  if (idx === -1 || idx === fields.length - 1) return null
  const next = fields[idx + 1]
  if (next === 'uom' && getItemUoms(itemCode).length <= 1) {
    return getNextField('uom', itemCode)
  }
  return next
}

function getPrevField(currentField, itemCode) {
  const fields = ['code', 'qty', 'uom', 'rate', 'disc', 'net']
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
      // Rate and net are fully selected on focus: the arrow moves to the next cell, not the caret
      if ((field === 'rate' || field === 'net') && isAtStart && e.target.selectionEnd === e.target.value?.length) isAtEnd = true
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
      } else if (idx > 0) {
        e.preventDefault()
        recalcAmount(idx)
        focusEditField('net', idx - 1)
        return true
      }
    }
  } else if (e.key === 'ArrowRight') {
    if (isAtEnd) {
      const next = getNextField(field, item.item_code)
      if (next) {
        e.preventDefault()
        focusEditField(next, idx)
        return true
      } else if (idx < items.value.length - 1) {
        e.preventDefault()
        recalcAmount(idx)
        focusEditField('code', idx + 1)
        return true
      }
    }
  } else if (e.key === 'ArrowUp') {
    if (field !== 'uom' && idx > 0) {
      e.preventDefault()
      recalcAmount(idx)
      const targetItem = items.value[idx - 1]
      let targetField = field
      if (targetField === 'uom' && getItemUoms(targetItem.item_code).length <= 1) {
        targetField = 'rate'
      }
      focusEditField(targetField, idx - 1)
      return true
    }
  } else if (e.key === 'ArrowDown') {
    if (field !== 'uom' && idx < items.value.length - 1) {
      e.preventDefault()
      recalcAmount(idx)
      const targetItem = items.value[idx + 1]
      let targetField = field
      if (targetField === 'uom' && getItemUoms(targetItem.item_code).length <= 1) {
        targetField = 'rate'
      }
      focusEditField(targetField, idx + 1)
      return true
    }
  }
  return false
}

function onPendingUomChange() {
  const p = pendingItem.value
  if (!p) return
  const cached = lookupItemInCache(p.item_code)
  if (cached) {
    const newRate = getItemRateForPriceList(cached, p.uom)
    p._base_rate = newRate
    p.rate = newRate
  }
}

function setPendingItem(item) {
  netDraft.value = null
  item._base_rate = item.rate || 0
  const globalPct = parseFloat(globalDiscountPct.value)
  if (!isNaN(globalPct)) {
    item.discount = globalPct
  }
  item.batch_no = item.batch_no || ''
  pendingItem.value = item
  // The batch picker returns focus to qty when it closes
  if (itemHasBatch(item.item_code)) {
    openBatchView({ type: 'pending' })
    return
  }
  nextTick(() => {
    pendingQtyInput.value?.focus()
    pendingQtyInput.value?.select()
  })
}

function openPriceListUpdate() {
  if (!pendingItem.value || !pendingItem.value.qty) return
  editRowPriceUpdateIdx.value = null
  showPriceListUpdate.value = true
}

function openRowPriceListUpdate(idx) {
  editRowPriceUpdateIdx.value = idx
  showPriceListUpdate.value = true
}

// Back to the same row in view mode; the submitted bill's items are never touched
function closeViewPriceUpdate() {
  showPriceListUpdate.value = false
  viewPriceUpdate.value = false
  const idx = editRowPriceUpdateIdx.value
  editRowPriceUpdateIdx.value = null
  if (isViewing.value && idx !== null) focusRow(idx)
}

// A batch picked or created in Price List Update goes on the item being priced (never on a submitted bill)
function onPriceListUpdateBatch(batchNo) {
  const item = priceListUpdateItem.value
  if (!batchNo || viewPriceUpdate.value || isReadOnly.value || !item) return
  item.batch_no = batchNo
}

function onPriceListUpdateSaved(data) {
  if (viewPriceUpdate.value) return closeViewPriceUpdate()
  showPriceListUpdate.value = false
  if (editRowPriceUpdateIdx.value !== null) {
    const idx = editRowPriceUpdateIdx.value
    editRowPriceUpdateIdx.value = null
    const item = items.value[idx]
    if (item && data.changedPrices?.length) {
      const pl = data.changedPrices.find(p => p.price_list === priceList.value)
      if (pl) {
        const uomRate = pl.uom_rates?.[item.uom]
        const newRate = uomRate != null ? uomRate : (pl.rate ?? item.rate)
        item.rate = newRate
        item._base_rate = newRate
        recalcAmount(idx)
      }
    }
    finishRowEdit(idx)
  } else {
    if (pendingItem.value && data.changedPrices?.length) {
      const pl = data.changedPrices.find(p => p.price_list === priceList.value)
      if (pl) {
        const uomRate = pl.uom_rates?.[pendingItem.value.uom]
        const newRate = uomRate != null ? uomRate : (pl.rate ?? pendingItem.value.rate)
        pendingItem.value.rate = newRate
        pendingItem.value._base_rate = newRate
      }
    }
    confirmPendingItem()
  }
}

function onPriceListUpdateClose() {
  if (viewPriceUpdate.value) return closeViewPriceUpdate()
  showPriceListUpdate.value = false
  if (editRowPriceUpdateIdx.value !== null) {
    const idx = editRowPriceUpdateIdx.value
    editRowPriceUpdateIdx.value = null
    finishRowEdit(idx)
  } else {
    confirmPendingItem()
  }
}

function focusPendingDisc() {
  nextTick(() => {
    pendingDiscInput.value?.focus()
    pendingDiscInput.value?.select()
  })
}

function focusPendingRate() {
  nextTick(() => {
    pendingRateInput.value?.focus()
    pendingRateInput.value?.select()
  })
}

function confirmPendingItem() {
  if (!pendingItem.value || !pendingItem.value.qty) return
  if (!isExempted.value && supplierId.value && !supplierGstin.value.trim()) {
    alert("Add party Gstin or change the tax template to exempted")
    return
  }
  const p = pendingItem.value
  const qty = isReturn.value ? -Math.abs(p.qty) : p.qty
  const itemDiscount = p.discount || 0
  const netRate = parseFloat(((p.rate || 0) * (1 - getDiscPrecision(itemDiscount) / 100)).toFixed(precision))
  const newItem = {
    item_code: p.item_code, item_name: p.item_name, qty, uom: p.uom || 'Nos',
    rate: p.rate || 0, _base_rate: p._base_rate ?? p.rate ?? 0,
    discount: itemDiscount, tax_rate: p.tax_rate || 0,
    amount: parseFloat((qty * netRate).toFixed(precision)),
    batch_no: p.batch_no || '',
    deleted: false,
  }
  items.value.push(newItem)
  lastEnteredRow.value = items.value[items.value.length - 1]
  pendingItem.value = null; newItemCode.value = ''; quickSearchResults.value = []
  nextTick(() => { newCodeInput.value?.focus(); newCodeInput.value?.scrollIntoView({ block: 'nearest' }) })
}

function cancelPendingItem(skipFocus = false) {
  pendingItem.value = null
  if (!skipFocus) nextTick(() => { newCodeInput.value?.focus() })
}

function handlePartyRefreshed(party) {
  if (party && party.name === supplierId.value) {
    handleSupplierSelected(party)
  }
}

async function refreshSupplierInfo() {
  if (!supplierId.value) return
  isRefreshingSupplier.value = true
  try {
    const updatedParty = await frappeGet('ssplbilling.api.customersearch_api.get_single_ledger', {
      party_name: supplierId.value,
      party_type: 'Supplier'
    })
    if (updatedParty) {
      patchLedgerInCache(supplierId.value, updatedParty)
      handleSupplierSelected(updatedParty)
    }
  } catch (e) {
    console.error('[PurchaseInvoice] Failed to refresh supplier info:', e)
  } finally {
    isRefreshingSupplier.value = false
  }
}

async function refreshPrices() {
  isRefreshingPrices.value = true
  try {
    await refreshItemCache('Purchase', priceList.value, warehouse.value, true)
    updateTableRates()
  } catch (e) {
    console.warn('[PurchaseInvoice] Refresh prices failed:', e)
  } finally {
    isRefreshingPrices.value = false
  }
}

function handleSupplierSelected(party) {
  supplierName.value = party.label || party.name
  // GSTIN before the id: the tax template follows the supplier as soon as the id changes
  supplierGstin.value = party.gstin || ''
  supplierId.value = party.name
  supplierDetails.value = party.mobile_no || party.email || ''
  supplierMobile.value = party.mobile_no || ''
  supplierAddressName.value = party.address_name || ''
  supplierState.value = party.state || ''
  const addrParts = [party.address_line1, party.city, party.state].filter(Boolean)
  supplierAddress.value = addrParts.join(', ')
  if (party.last_invoice_date) {
    const d = parseCalendarDate(party.last_invoice_date)
    supplierLastInvDate.value = d.toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: '2-digit' })
  } else {
    supplierLastInvDate.value = 'None'
  }
  fetchSupplierPurchaseHistory(party.name)
  showSupplierModal.value = false
  nextTick(() => {
    if (globalDiscountInputRef.value) {
      globalDiscountInputRef.value.focus()
      globalDiscountInputRef.value.select()
    } else {
      supplierInvoiceNoRef.value?.focus()
    }
  })
}

async function handleSeriesSelected(series) {
  endEntryIdle()
  try {
    selectedSeries.value = series
    const res = await getSeriesDefaults(series, 'Purchase Invoice')
    refreshInvoiceNo()
    priceList.value = res.price_list
    seriesTaxTemplate.value = res.tax_template || ''
    taxTemplate.value = res.tax_template
    // An exempted series default still follows a supplier that is already selected
    if (supplierId.value && !isReadOnly.value) applyTaxTemplate(supplierTaxTemplate(taxTemplate.value))
    defaultTemplate.value = res.print_format || ''
    if (res.warehouse) warehouse.value = res.warehouse
    if (res.cost_center) costCenter.value = res.cost_center

    // Update inclusive tax from billing series settings
    try {
      const cached = JSON.parse(localStorage.getItem('wb-settings-v2') || 'null')
      if (cached?.data?.billing_series) {
        const entry = cached.data.billing_series.find(bs => bs.series === series)
        if (entry) {
          isInclusiveTax.value = !!entry.tax_type_incl
          // Keep the series' tick: the template watcher would reset it from the template name
          autoTaxTemplate = taxTemplate.value
          localStorage.setItem('wb-tax-type-incl', entry.tax_type_incl ? '1' : '0')
        }
      }
    } catch (e) {
      console.warn('[PurchaseInvoice] Failed to sync inclusive tax from series settings:', e)
    }

    showSeriesModal.value = false
    supplierInitialQuery.value = ''
    showSupplierModal.value = true
  } catch (e) {
    console.error('[PurchaseInvoice] Failed to fetch series defaults:', e)
    showSeriesModal.value = false
  }
}

function handleItemEntry() {
  if (!supplierInvoiceNo.value.trim()) {
    alertSupplierInvoiceNo('Supplier Invoice No is mandatory.')
    return
  }
  if (!isExempted.value && supplierId.value && !supplierGstin.value.trim()) {
    alert("Add party Gstin or change the tax template to exempted")
    return
  }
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
      has_history: hasSupplierHistory(item.item_code)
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
  } else if (e.key === 'ArrowUp' && items.value.length > 0) { e.preventDefault(); focusRow(items.value.length - 1) }
  else if (e.key === 'End') { e.preventDefault(); invoiceTemplateRef.value?.focusDiscountPct() }
}

function handlePendingQtyKeydown(e) {
  if (e.key === 'Enter') {
    if (pendingItem.value.qty) {
      e.preventDefault()
      if (getItemUoms(pendingItem.value.item_code).length > 1) {
        pendingUomSelect.value?.focus()
        if (pendingUomSelect.value?.showPicker) pendingUomSelect.value.showPicker()
      } else {
        focusPendingRate()
      }
    }
  } else if (e.key === 'Escape') {
    cancelPendingItem()
  } else if (e.key === 'Backspace' && (!pendingItem.value.qty || pendingItem.value.qty === 0)) {
    e.preventDefault()
    cancelPendingItem()
  }
}

function handlePendingRateKeydown(e) {
  if (e.key === 'Enter') {
    e.preventDefault()
    focusPendingDisc()
  } else if (e.key === 'Escape') {
    e.preventDefault()
    cancelPendingItem()
  } else if (e.key === 'Backspace' && Number(e.target.value || 0) === 0) {
    e.preventDefault()
    if (getItemUoms(pendingItem.value.item_code).length > 1) {
      pendingUomSelect.value?.focus()
    } else {
      pendingQtyInput.value?.focus()
      pendingQtyInput.value?.select()
    }
  }
}

function handlePendingDiscKeydown(e) {
  if (e.key === 'Enter') {
    e.preventDefault()
    openPriceListUpdate()
  } else if (e.key === 'Escape') {
    e.preventDefault()
    cancelPendingItem()
  } else if (e.key === 'Backspace' && (!pendingItem.value.discount || pendingItem.value.discount === 0)) {
    e.preventDefault()
    pendingQtyInput.value?.focus()
    pendingQtyInput.value?.select()
  }
}

function handleRowKeydown(e, idx) {
  const item = items.value[idx]
  if (e.target.tagName === 'INPUT' || e.target.tagName === 'SELECT') return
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
  else if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); if (!items.value.length) goBack(); else focusBarcodeInput() }
  // stopPropagation: shortcutManager also binds DELETE and would toggle the row right back
  else if (e.key === 'Delete' || e.key === 'Backspace') { e.preventDefault(); e.stopPropagation(); deleteItem(idx) }
}

function focusEditField(field, idx) {
  if (items.value[idx]?.deleted || items.value[idx]?._is_free) return
  if (editingRowIdx.value !== idx) {
    originalRowCode.value = items.value[idx].item_code
  }
  netDraft.value = null
  editingRowIdx.value = idx; editingField.value = field; selectedRowIdx.value = idx
  const inputMap = { code: editCodeInput, qty: editQtyInput, uom: editUomSelect, rate: editRateInput, disc: editDiscInput, net: editNetInput }
  nextTick(() => {
    const el = inputMap[field]?.value
    if (!el) return
    el.focus({ preventScroll: true })
    if (el.select) el.select()
    if (field === 'uom' && el.showPicker) el.showPicker()
    scrollRowToEdge(idx)
  })
}

function exitEditMode(idx, cancel = false) {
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

function onUomChange(idx) {
  const item = items.value[idx]
  if (!item) return
  const cached = lookupItemInCache(item.item_code)
  if (cached) {
    const newRate = getItemRateForPriceList(cached, item.uom)
    item._base_rate = newRate
    item.rate = parseFloat((newRate || 0).toFixed(precision))
    recalcAmount(idx)
  }
}

function finishRowEdit(idx) {
  const item = items.value[idx]
  if (item && isReturn.value) item.qty = -Math.abs(item.qty || 0)
  recalcAmount(idx); editingRowIdx.value = -1; editingField.value = null
  lastEnteredRow.value = item || null

  const nextTarget = idx < items.value.length - 1
    ? { type: 'row', index: idx + 1 }
    : { type: 'barcode' }

  if (nextTarget.type === 'row') focusRow(nextTarget.index)
  else focusBarcodeInput()
}

useShortcuts({ ...salesInvoiceShortcuts({
  openShortcuts:    () => { showShortcutPage.value = !showShortcutPage.value },
  clearBill:        unlessIdle(handleF2),
  focusModifyPanel: () => handleF3(),
  openSeries:       () => { showSeriesModal.value = true },
  modify:           unlessIdle(handleModify),
  print:            unlessIdle(handlePrint),
  'ALT+P':          () => handleBarcodePrint(),
  openParcelAddress:unlessIdle(() => { showCustomAddressModal.value = true }),
  save:             unlessIdle(handleSave),
  cancel:           () => handleCancel(),
  pageUp:           () => handlePageUp(),
  deleteRow:        () => {
    if (selectedRowIdx.value >= 0 && (!document.activeElement || document.activeElement.tagName !== 'INPUT')) {
      deleteItem(selectedRowIdx.value)
    }
  },
}), 'CTRL+SHIFT+O': unlessIdle(handleRetryPurchaseMirror), 'ALT+A': unlessIdle(handleSetAgreedRate) }, props.isSubwindow ? 'subwindow' : 'local')

const retryingMirror = ref(false)

// Ctrl+Shift+O — mirror the open submitted bill into the alternate company now, when its
// series is set in Purchase Invoice Series of Automatic Entries. Submit only queues the
// mirror in the background and logs a failure; this runs it now and shows the real reason.
async function handleRetryPurchaseMirror() {
  if (!invoiceNo.value || invoiceNo.value === 'NEW' || !isSaved.value) {
    alert('Please save the purchase invoice first.')
    return
  }
  if (!isSubmitted.value) {
    alert('Only a submitted purchase invoice can be mirrored.')
    return
  }
  if (retryingMirror.value) return

  retryingMirror.value = true
  try {
    // silent: the failure message is ERPNext HTML, shown below with tags stripped
    const res = await frappePost('ssplbilling.api.purchase_mirror_api.retry_purchase_mirror_bill', {
      invoice_name: invoiceNo.value,
    }, { silent: true })
    const r = res?.message || res
    if (r?.status === 'exists' || r?.status === 'created') {
      customMirrored.value = r.invoice_name || ''
    }
    if (r?.status === 'exists') {
      alert(`Mirror bill already created: ${r.invoice_name}`)
    } else if (r?.status === 'not_configured') {
      alert('This invoice series is not added in purchase mirroring (Automatic Entries).')
    } else if (r?.status === 'created') {
      alert(`Mirror bill created: ${r.invoice_name}`)
    } else {
      alert('Mirror bill: unexpected response from the server.')
    }
  } catch (e) {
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

function handleBeforeUnload() {
  releaseLock()
}

function handleGlobalEscape(e) {
  if (e.key === 'Escape') {
    if (showHistoryModal.value) {
      showHistoryModal.value = false
      return
    }
    if (showCustomAddressModal.value) {
      showCustomAddressModal.value = false
      return
    }
    const modalOpen = showSeriesModal.value || showSupplierModal.value || 
                      showItemSearch.value || showPrintModal.value || 
                      showJumpModal.value || 
                      showCustomAddressModal.value ||
                      showClearWarning.value || showExitWarning.value || 
                      showShortcutPage.value || showPriceListUpdate.value || 
                      showBarcodeModal.value || showLcvModal.value || showHistoryModal.value ||
                      quickSearchResults.value.length > 0 ||
                      pendingItem.value || editingRowIdx.value !== -1;

    if (!modalOpen) {
      const hasParty = supplierId.value;
      const hasItems = items.value.length > 0;
      if (!isReadOnly.value && (hasParty || hasItems)) {
        showExitWarning.value = true;
      } else {
        goBack();
      }
    }
  }
}
const linkingSupplier = ref(false)

async function linkSupplierToAllItems() {
  if (!supplierId.value) {
    alert('Please select a supplier first.')
    return
  }
  const itemCodes = items.value.filter(i => !i.deleted && i.item_code).map(i => i.item_code)
  if (!itemCodes.length) {
    alert('No items found in the invoice.')
    return
  }
  if (!confirm(`Are you sure you want to add supplier "${supplierName.value}" to all ${itemCodes.length} items in the Item Master?`)) {
    return
  }
  linkingSupplier.value = true
  try {
    const res = await linkSupplierToItems(supplierId.value, itemCodes)
    if (res.status === 'success') {
      alert(`Successfully linked supplier to ${res.linked_count} item(s) in the Item Master!`)
    } else {
      alert('Failed: ' + res.message)
    }
  } catch (e) {
    console.error(e)
    alert('Error linking supplier to items: ' + e.message)
  } finally {
    linkingSupplier.value = false
  }
}

const mappingGstItem = ref(false)

async function mapAllItemsAsGstItem() {
  const itemCodes = items.value.filter(i => !i.deleted && i.item_code).map(i => i.item_code)
  if (!itemCodes.length) {
    alert('No items found in the invoice.')
    return
  }
  const uniqueItemCodes = [...new Set(itemCodes)]
  if (!confirm(`Are you sure you want to mark all ${uniqueItemCodes.length} item(s) as GST Item in the Item Master?`)) {
    return
  }
  mappingGstItem.value = true
  try {
    const res = await mapItemsAsGstItem(uniqueItemCodes)
    if (res.status === 'success') {
      if (res.updated_count > 0) {
        alert(`Successfully marked ${res.updated_count} item(s) as GST Item in the Item Master!`)
      } else {
        alert(`All ${res.total || uniqueItemCodes.length} item(s) are already marked as GST Item.`)
      }
    } else {
      alert('Failed: ' + (res.message || 'Unknown error'))
    }
  } catch (e) {
    console.error(e)
    alert('Error marking items as GST Item: ' + (e.message || e))
  } finally {
    mappingGstItem.value = false
  }
}

onMounted(() => {
  window.addEventListener('beforeunload', handleBeforeUnload)
  if (props.isSubwindow) {
    window.addEventListener('keydown', handleGlobalEscape)
  }
  if (props.isSubwindow && props.invoiceName) {
    handleSelectSidebarItem({ name: props.invoiceName })
  } else {
    fetchRecentInvoices()
    fetchAllowedSeries('Purchase Invoice')
    syncPurchaseMasters()
    if (props.isSubwindow) showSeriesModal.value = true
    else startEntryIdle()
  }
  if (!cachedItems.value.length || (serverNow().getTime() - lastSync.value) > 5 * 60 * 1000) {
    refreshItemCache('Purchase', priceList.value, warehouse.value)
  }

  _billPanelCleanup = onBillPanelUpdate('Purchase Invoice', sidebarSeries, fetchRecentInvoices)
})

let _billPanelCleanup = null

onUnmounted(() => {
  window.removeEventListener('keydown', handleGlobalEscape)
  window.removeEventListener('keydown', handleRemarkKeydown)
  window.removeEventListener('beforeunload', handleBeforeUnload)
  releaseLock()
  _billPanelCleanup?.()
})
</script>

<style scoped>
/* The rate cell and badge keep their fill on selected, free and overbilled rows */
.price-outdated-cell,
.price-outdated-badge {
  background-color: var(--color-warning) !important;
}
.price-outdated-cell > span:first-child,
.price-outdated-badge {
  color: #1c1917 !important;
}
.price-outdated-badge {
  display: inline-block;
  margin-left: 0.25rem;
  padding: 0 0.375rem;
  border-radius: 0.25rem;
  font-size: 20px;
  font-weight: 700;
  line-height: 1.25;
  white-space: nowrap;
}
.scrollbar-none::-webkit-scrollbar { display: none; }
.scrollbar-none { -ms-overflow-style: none; scrollbar-width: none; }
.custom-scrollbar::-webkit-scrollbar { width: 4px; }
.custom-scrollbar::-webkit-scrollbar-track { background: transparent; }
.custom-scrollbar::-webkit-scrollbar-thumb { background: var(--color-border); border-radius: 10px; }
.custom-scrollbar::-webkit-scrollbar-thumb:hover { background: var(--color-highlight); }
</style>
