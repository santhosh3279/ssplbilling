<template>
  <div class="h-screen bg-[var(--color-bg)] overflow-hidden">
    <Item_Invoice_Template
      sidebar-tiles
      ref="invoiceTemplateRef"
      title="Quotation"
      :show-sidebar="!isSubwindow"
      :show-back-button="!isSubwindow"
      :doc-number="invoiceNo"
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
      :selected-row-index="selectedRowIdx"
      :subtotal="subtotal"
      :item-discount-total="itemDiscountTotal"
      :total-tax="totalTax"
      :total-amount="totalAmount"
      :round-off="roundOff"
      :price-list="priceList"
      :tax-template="taxTemplate"
      :is-inclusive-tax="isInclusiveTax"
      :is-return="false"
      :warehouse="warehouse"
      :cost-center="costCenter"
      doctype="Quotation"
      :sidebar-date="sidebarDate"
      :sidebar-items="recentQuotations"
      :sidebar-search="sidebarSearch"
      :sidebar-series="sidebarSeries"
      :available-series="availableSeries"
      :draft-only="draftOnly"
      :sidebar-loading="sidebarLoading"
      :save-button-text="saveButtonText"
      :is-read-only="isReadOnly"
      :show-submit-button="true"
      :is-draft="!isSubmitted"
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
      v-model:other-entry="otherEntry"
      :other-amt="otherAmt"
      v-model:discount-pct="discountPct"
      v-model:discount-direct-amt="discountDirectAmt"
      :discount-amt="discountAmt"
      @back="goBack"
      @save="handleSave"
      @submit="handleSubmit"
      @print="handlePrint"
      @discount-pct-keydown="handleDiscountPctKeydown"
      @discount-amt-keydown="handleDiscountAmtKeydown"
      @cancel="handleCancel"
      @incentive="() => {}"
      @party-click="customerInitialQuery = ''; showCustomerModal = true"
    >
      <template #header-right>
        <div class="flex items-center gap-4">
          <div v-if="ewaybill" class="flex items-center gap-2 bg-[var(--color-info)]/10 text-[var(--color-info)] border border-[var(--color-info)]/30 rounded-xl px-4 py-1.5 font-mono text-2xl shrink-0 font-bold">
            E-Way Bill: {{ ewaybill }} ({{ ewaybillStatus }})
          </div>
          <div v-else-if="ewaybillStatus === 'Cancelled'" class="flex items-center gap-2 bg-[var(--color-danger)]/10 text-[var(--color-danger)]/80 border border-[var(--color-danger)]/30 rounded-xl px-4 py-1.5 font-mono text-2xl shrink-0 font-bold">
            E-Way Bill: Cancelled
          </div>
          <span class="text-[var(--color-info)] font-bold uppercase tracking-widest">Quotation Mode</span>
        </div>
      </template>

      <template #row="{ item, index, formatQty }">
        <tr
          :ref="el => { if (el) rowRefs[index] = el }"
          :tabindex="isReadOnly && !isViewing ? -1 : 0"
          class="border-b border-[var(--color-border)] outline-none cursor-pointer transition-all"
          :class="{
            'bg-[var(--color-focus)] border-l-2 border-l-[var(--color-focus)] font-bold !text-[var(--color-text-on-focus)]': (!isReadOnly || isViewing) && (selectedRowIdx === index || editingRowIdx === index) && !item.deleted && !item._is_free,
            'bg-[var(--color-success)]/20': item._is_free && !item.deleted,
            'opacity-40 bg-[var(--color-danger)]/10 grayscale-[0.5]': item.deleted,
            'hover:bg-[var(--color-surface-raised)]/50': !isReadOnly && selectedRowIdx !== index && editingRowIdx !== index && !item.deleted
          }"
          @focus="(!isReadOnly || isViewing) && (selectedRowIdx = index)"
          @keydown="isViewing ? handleViewRowKeydown($event, index) : (!isReadOnly && handleRowKeydown($event, index))"
          @focusout="isViewing && handleViewRowFocusOut($event)"
        >
          <td class="px-2 py-1 border-r border-[var(--color-border)] text-3xl font-mono text-center relative" :class="selectedRowIdx === index && !item.deleted ? 'text-black' : 'text-[var(--color-text-muted)]'">
            <span v-if="item._cp_applied" class="absolute left-0 inset-y-0 w-[3px] bg-[var(--color-info)] rounded-r"></span>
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
          </td>

          <!-- qty -->
          <td class="p-0 border-r border-[var(--color-border)]">
            <input v-if="editingRowIdx === index && editingField === 'qty'"
              ref="editQtyInput"
              v-model.number="item.qty"
              type="number" min="0"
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
          <td class="p-0 border-r border-[var(--color-border)]">
            <input v-if="editingRowIdx === index && editingField === 'rate'"
              ref="editRateInput"
              v-model.number="item.rate"
              type="number" min="0" step="0.01"
              class="w-full bg-white/10 px-2 py-1 text-5xl font-mono text-[var(--color-text)] outline-none text-right focus:bg-[var(--color-focus)] focus:text-[var(--color-text-on-focus)] [appearance:textfield] [&::-webkit-outer-spin-button]:appearance-none [&::-webkit-inner-spin-button]:appearance-none"
              @keydown="onEditRateKeydown($event, index)"
            />
            <span v-else class="block px-2 py-1 text-5xl font-mono text-right tabular-nums" :class="selectedRowIdx === index && !item.deleted ? '!text-[var(--color-text-on-focus)]' : 'text-[var(--color-text)]'">{{ format2p(item.rate) }}</span>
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

          <td class="px-2 py-1 border-r border-[var(--color-border)] text-4xl font-mono text-right tabular-nums" :class="selectedRowIdx === index && !item.deleted ? '!text-[var(--color-text-on-focus)]' : 'text-[var(--color-warning)]/80'">
            {{ format2p((item.rate || 0) * (1 - getDiscPrecision(item.discount) / 100)) }}
          </td>
          <td class="px-2 py-1 border-r border-[var(--color-border)] text-4xl font-mono text-right tabular-nums" :class="selectedRowIdx === index && !item.deleted ? '!text-[var(--color-text-on-focus)]' : 'text-[var(--color-text-muted)]'">
            {{ format2p(isExempted ? 0 : (item.tax_rate ?? 0)) }}
          </td>
          <td class="px-2 py-1 border-r border-[var(--color-border)] text-5xl font-mono text-right tabular-nums" :class="selectedRowIdx === index && !item.deleted ? '!text-[var(--color-text-on-focus)]' : 'text-[var(--color-text)]'">{{ format2p(item.amount) }}</td>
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
                    <td class="py-1 px-1 text-right font-mono leading-none">{{ h.qty }}</td>
                    <td class="py-1 px-1 text-right font-mono leading-none font-bold">{{ h.rate.toFixed(precision) }}</td>
                    <td class="py-1 pl-1 text-right font-mono leading-none text-[var(--color-warning)]">{{ h.discount || 0 }}%</td>
                  </tr>
                </tbody>
              </table>
            </div>

            <!-- Warehouse Stock -->
            <div v-if="activeItemCode && itemStock.length" class="border-t border-[var(--color-border)] pt-2">
              <div class="mb-1 text-[var(--color-text-muted)] text-xs font-bold uppercase tracking-wider">Available Stock:</div>
              <div v-if="stockLoading" class="text-sm text-[var(--color-info)] animate-pulse">Updating stock...</div>
              <div v-else class="grid grid-cols-2 gap-x-4 gap-y-1">
                <div v-for="s in itemStock" :key="s.warehouse" class="flex justify-between items-center text-lg font-mono leading-none">
                  <span class="text-[var(--color-text-muted)] truncate mr-2">{{ s.warehouse.split(' - ')[0] }}</span>
                  <span :class="s.qty > 0 ? 'text-[var(--color-success)]' : 'text-[var(--color-danger)]'" class="font-bold">{{ s.qty }}</span>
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
              <option v-for="pl in localPriceLists" :key="pl" :value="pl">{{ pl }}</option>
              <option v-if="!localPriceLists.length" value="Standard Selling">Standard Selling</option>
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
              <option value="">-- None --</option>
              <option v-for="tax in visibleTaxTemplates" :key="tax" :value="tax">{{ tax }}</option>
            </select>
          </div>

          <!-- Checkboxes -->
          <div class="flex flex-col gap-1.5 py-1 border-y border-[var(--color-border)]/30">
            <label class="flex items-center gap-3 cursor-pointer" :class="isReadOnly ? 'cursor-default' : ''">
              <input ref="inclusiveTaxRef" type="checkbox" v-model="isInclusiveTax" :disabled="isReadOnly" class="h-6 w-6 rounded border-[var(--color-border)] accent-[var(--color-highlight)] disabled:opacity-50" />
              <span class="text-[var(--color-text-muted)] text-xl font-bold uppercase">Inclusive Tax</span>
            </label>
            <label class="flex items-center gap-3 cursor-pointer" :class="isReadOnly ? 'cursor-default' : ''">
              <input ref="ignoreRuleRef" type="checkbox" v-model="ignoreDiscountRule" :disabled="isReadOnly" class="h-6 w-6 rounded border-[var(--color-border)] accent-[var(--color-warning)] disabled:opacity-50" />
              <span class="text-[var(--color-text-muted)] text-xl font-bold uppercase">Ignore Pricing Rule</span>
            </label>
            <label class="flex items-center gap-3 cursor-pointer" :class="isReadOnly ? 'cursor-default' : ''">
              <input ref="halfTaxDiscountRef" type="checkbox" v-model="halfTaxDiscount" :disabled="isReadOnly" class="h-6 w-6 rounded border-[var(--color-border)] accent-[var(--color-success)] disabled:opacity-50" />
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
            <button @click="showClearWarning = true" class="flex-1 rounded border border-[var(--color-highlight)]/50 bg-[var(--color-highlight)]/10 py-2.5 text-center text-3xl font-semibold text-[var(--color-highlight)] hover:bg-[var(--color-highlight)]/20 transition-colors">New</button>
            <button v-if="isReadOnly && !isSubmitted" @click="handleSubmit" class="flex-1 rounded border border-[var(--color-success)] bg-[var(--color-success)]/20 py-2.5 text-center text-3xl font-semibold text-[var(--color-success)] hover:bg-[var(--color-success)]/30 transition-all uppercase active:scale-95">Submit</button>
            <button v-else-if="isSubmitted && !ewaybill && meetsEwayThreshold" @click="showEWayBillModal = true" class="flex-1 rounded border border-[var(--color-info)] bg-[var(--color-info)]/20 py-2.5 text-center text-3xl font-semibold text-[var(--color-info)] hover:bg-[var(--color-info)]/30 transition-all uppercase active:scale-95">E-Way Bill</button>
            <button v-else-if="isSubmitted && ewaybill" @click="showEWayOptionsModal = true" class="flex-1 rounded border border-[var(--color-info)] bg-[var(--color-info)]/20 py-2.5 text-center text-3xl font-semibold text-[var(--color-info)] hover:bg-[var(--color-info)]/30 transition-all uppercase active:scale-95">E-Way Options</button>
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
            <td class="p-0 border-r border-[var(--color-border)]">
              <input
                ref="pendingQtyInput"
                v-model.number="pendingItem.qty"
                type="number"
                step="0.001"
                min="0"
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
                @keydown.enter.prevent="confirmPendingItem"
                @keydown.escape="cancelPendingItem"
              >
                <option v-for="u in getItemUoms(pendingItem.item_code)" :key="u" :value="u" class="bg-[var(--color-bg)]">{{ uomLabel(pendingItem.item_code, u) }}</option>
              </select>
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
                v-model="newItemCode"
                class="w-full bg-transparent px-2 py-1 text-2xl font-mono text-[var(--color-highlight)] outline-none focus:bg-[var(--color-focus)] focus:text-[var(--color-text-on-focus)] placeholder:text-[var(--color-text-muted)]/30"
                placeholder="Scan or Type Item..."
                @input="onNewCodeInput"
                @keydown="handleNewCodeKeydown"
              />
            </td>
            <td colspan="9" class="px-2 text-[var(--color-text-muted)] italic text-lg">Enter Item Code to add to quotation</td>
          </tr>
        </template>
      </template>
    </Item_Invoice_Template>

    <QuickItemSearch
      ref="quickSearchRef"
      :results="quickSearchResults"
      :query="quickSearchQuery"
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
      :allowed-types="['Customer', 'Supplier', 'Employee']"
      :initial-query="customerInitialQuery"
      :hide-secondary="false"
      :show-hide-secondary="false"
      @close="showCustomerModal = false; customerInitialQuery = ''"
      @select="handleCustomerSelected"
    />

    <Userseries
      :show="showSeriesModal"
      doctype="Quotation"
      @close="showSeriesModal = false"
      @selected="handleSeriesSelected"
    />

    <Gstbillcreator
      v-if="showGstBillCreator"
      :show="showGstBillCreator"
      :invoice-name="invoiceNo"
      doctype="Sales Invoice"
      @close="showGstBillCreator = false"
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
      doctype="Quotation"
      :initial-template="defaultTemplate"
      @close="closePrintModal"
    />

    <JumpToRowModal
      v-model:show="showJumpModal"
      :max-rows="items.length"
      @jump="handleJump"
    />

    <Warning
      :show="showRepriceChoice"
      title="Party Changed"
      message="This document already has items. Keep the rates as they are, or re-apply the price list, pricing rules and party modifier for the new party?"
      cancel-label="Retain Prices (Esc)"
      confirm-label="Reprice"
      @close="retainCurrentRates"
      @confirm="applyCustomerPricingToRows"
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
      doctype="Quotation"
      :docname="invoiceNo"
      :ewaybill="ewaybill"
      :status="ewaybillStatus"
      @close="showEWayOptionsModal = false"
      @cancelled="handleEWayBillCancelled"
    />

    <ShortcutPage
      :show="showShortcutPage"
      extra-title="Quotation"
      :extra="[
        { key: 'F2', desc: 'Clear quotation / refresh number' },
        { key: 'F3', desc: 'Focus modify panel' },
        { key: 'F5 / P', desc: 'Print quotation' },

        { key: 'F6', desc: 'Open Custom Address' },
        { key: 'F8 / Ctrl+S', desc: 'Save quotation' },
        { key: 'M', desc: 'Modify quotation (when quotation is open)' },
        { key: 'Page Up', desc: 'Series (empty) / Change customer (with items)' },
        { key: 'Delete', desc: 'Delete selected row' },
      ]"
      @close="showShortcutPage = false"
    />

    <!-- Hidden file input for CSV import -->
    <input ref="csvImportRef" type="file" accept=".csv" class="hidden" @change="onCsvFileSelected" />
  </div>
</template>

<script setup>
import { scrollInvoiceRowIntoView } from '../utils/invoiceScroll.js'
import { ref, computed, onMounted, onUnmounted, watch, nextTick } from 'vue'
import { onBillPanelUpdate } from '../composables/useBillPanelSync.js'
import { useRouter } from 'vue-router'
import { frappeGet, frappePost } from '../api'
import Item_Invoice_Template from '../components/Item_Invoice_Template.vue'
import { filterTaxTemplates, matchingTaxTemplate } from '../utils/gstTaxTemplates'
import Userseries from '../components/Userseries.vue'
import Gstbillcreator from '../components/Gstbillcreator.vue'
import CustomerSearchModal from '../components/CustomerSearchModal.vue'
import QuickItemSearch from '../components/QuickItemSearch.vue'
import ItemSearch from '../components/ItemSearch.vue'
import { clearQuickQtyMap } from '../services/quickQty.js'
import PrintOptionsModal from '../components/PrintOptionsModal.vue'
import CustomerPrice from '../components/CustomerPrice.vue'
import JumpToRowModal from '../components/JumpToRowModal.vue'
import Warning from '../components/Warning.vue'
import CustomAddress from '../components/CustomAddress.vue'
import EWayBillModal from '../components/EWayBillModal.vue'
import EWayBillOptionsModal from '../components/EWayBillOptionsModal.vue'
import { useItemCache, lookupItemInCache, lookupBillableItem, searchBillableItems, uomLabel } from '../services/itemCache.js'
import { useCustomerHistory } from '../composables/useCustomerHistory.js'
import { encryptPrice, getFloatPrecision } from '../encryption.js'

const precision = getFloatPrecision()
function getDiscPrecision(val) {
  return parseFloat(Number(val || 0).toFixed(precision))
}
import { useDiscountRules } from '../composables/useDiscountRules.js'
import { useAllowedSeries } from '../composables/useAllowedSeries.js'
import { useShortcuts } from '../services/shortcutManager'
import { quotationShortcuts } from '../shortcuts/quotationShortcuts'
import ShortcutPage from '../components/ShortcutPage.vue'
import { canModifyDate } from '../composables/usePermission'

import { formatDMY } from '../utils/date'
import { serverToday, serverNow, toLocalISO, parseCalendarDate } from '../services/serverTime'
import { getSeriesDefaults } from '../services/masterCache.js'
const props = defineProps({
  isSubwindow: Boolean,
  quotationName: String
})

const router = useRouter()

// --- Data Fetching & State Management ---
const { items: cachedItems, lastSync, refreshItemCache } = useItemCache()
const { allowedSeries: availableSeries, fetchAllowedSeries } = useAllowedSeries()
const {
  fetchCustomerSalesHistory, hasHistory, clearHistory, clearItemInsights, getItemHistoryFromCache, historyLoading,
  fetchItemStock, itemStock, stockLoading,
  fetchItemPrices, itemPrices, pricesLoading
} = useCustomerHistory()

// --- Primary Collections ---
const items = ref([])
const recentQuotations = ref([])

// --- Billing Settings & Defaults ---
const localPriceLists = ref([])
try { localPriceLists.value = JSON.parse(localStorage.getItem('wb-pricelist') || '[]') } catch { localPriceLists.value = [] }
const localTaxTemplates = ref([])
try { localTaxTemplates.value = JSON.parse(localStorage.getItem('wb-sales-tax-template') || '[]') } catch { localTaxTemplates.value = [] }
const localWarehouses = ref([])
try { localWarehouses.value = JSON.parse(localStorage.getItem('wb-warehouses') || '[]') } catch { localWarehouses.value = [] }
const localCostCenters = ref([])
try { localCostCenters.value = JSON.parse(localStorage.getItem('wb-cost-centers') || '[]') } catch { localCostCenters.value = [] }

const priceList = ref(localPriceLists.value[0] || 'Standard Selling')
const taxTemplate = ref(localTaxTemplates.value[0] || '')
const warehouse = ref(localStorage.getItem('wb-warehouse') || localWarehouses.value[0] || 'None')
const costCenter = ref(localStorage.getItem('wb-cost-center') || localCostCenters.value[0] || 'None')
const isInclusiveTax = ref(localStorage.getItem('wb-tax-type-incl') === '1')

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
const showClearWarning = ref(false)
const showRepriceChoice = ref(false)
const showExitWarning = ref(false)
const showCustomAddressModal = ref(false)
const customAddress = ref({ customer_name: '', mobile_number: '', remarks: '', address_line_1: '', address_line_2: '' })
const customerInitialQuery = ref('')
const invoiceTemplateRef = ref(null)
const priceListSelectRef = ref(null)
const taxTemplateRef = ref(null)
const inclusiveTaxRef = ref(null)
const ignoreRuleRef = ref(null)
const halfTaxDiscountRef = ref(null)
const halfTaxDiscount = ref(false)
const costCenterRef = ref(null)
const showPrintModal = ref(false)
const pendingClearAfterPrint = ref(false)

const lastEnterTime = ref(0)
const showPriceDetectModal = ref(false)
const showJumpModal = ref(false)
const showGstBillCreator = ref(false)
const priceDetectData = ref(null)
const postModalFocusTarget = ref(null)

const invoiceNo = ref('NEW')
const selectedSeries = ref('')
const defaultTemplate = ref('')
const invoiceDate = ref(serverToday())
const sidebarDate = ref(serverToday())
const sidebarSearch = ref('')
const sidebarSeries = ref([])
const draftOnly = ref(false)
const sidebarLoading = ref(false)
const isLoadingBill = ref(false)

const isReadOnly = ref(false)
const isSaved = ref(false)
const isSubmitted = ref(false)
const ewaybill = ref('')
const ewaybillStatus = ref('')
const showEWayBillModal = ref(false)
const showEWayOptionsModal = ref(false)
const ewaybillLoading = ref(false)

// GST Settings "Invoice Value Threshold for e-Waybill Generation" — the generate
// button only appears when the quotation total reaches it (0 = always show)
const ewayThreshold = ref(parseFloat(localStorage.getItem('wb-eway-threshold') || localStorage.getItem('wb-eway-threshould')) || 0)
if (!localStorage.getItem('wb-eway-threshold') && !localStorage.getItem('wb-eway-threshould')) {
  frappeGet('ssplbilling.api.ewaybill_api.get_eway_threshold')
    .then(v => {
      const val = parseFloat(v) || 0
      ewayThreshold.value = val
      localStorage.setItem('wb-eway-threshold', String(val))
      localStorage.setItem('wb-eway-threshould', String(val))
    })
    .catch(e => console.warn('[Quotation] get_eway_threshold failed:', e))
}
const meetsEwayThreshold = computed(() => parseFloat(totalAmount.value) >= ewayThreshold.value)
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

async function fetchRecentQuotations() {
  sidebarLoading.value = true
  try {
    recentQuotations.value = await frappeGet('ssplbilling.api.quotation_api.get_quotations', {
      query: sidebarSearch.value,
      limit: 100,
      transaction_date: sidebarDate.value,
      naming_series: sidebarSeries.value.join(','),
      show_submitted: !draftOnly.value,
    })
  } catch (e) {
    recentQuotations.value = []
  }
  sidebarLoading.value = false
}

function handleSidebarDateChange(days) {
  const d = parseCalendarDate(sidebarDate.value)
  d.setDate(d.getDate() + days)
  sidebarDate.value = toLocalISO(d)
}

watch([sidebarDate, sidebarSeries, draftOnly], () => {
  fetchRecentQuotations()
})

let searchTimeout = null
watch(sidebarSearch, () => {
  if (searchTimeout) clearTimeout(searchTimeout)
  searchTimeout = setTimeout(fetchRecentQuotations, 300)
})

async function loadQuotationData(data, forceHalfTaxFalse = false) {
  // Header
  invoiceNo.value = data.name
  selectedSeries.value = data.naming_series || selectedSeries.value
  invoiceDate.value = data.transaction_date || invoiceDate.value

  // Customer
  customerId.value = data.customer || ''
  customerName.value = data.customer_name || 'Select Customer...'
  customerAddressName.value = data.customer_address || ''
  customerState.value = data.state || ''

  if (data.customer) {
    try {
      const custDetails = data.customer_billing_details
        || await frappeGet('ssplbilling.api.customersearch_api.get_customer_billing_details', { customer: data.customer })
      customerMobile.value = custDetails.mobile_no || ''
      customerDetails.value = custDetails.mobile_no || ''
      customerBalance.value = custDetails.gst_balance ?? 0
      customerModifier.value = custDetails.pricelist_multiplication_factor ?? null
      customerDiscount.value = custDetails.customer_discount_percentage || 0
      if (custDetails.last_invoice_date) {
        const d = parseCalendarDate(custDetails.last_invoice_date)
        customerLastInvDate.value = d.toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: '2-digit' })
      } else {
        customerLastInvDate.value = 'None'
      }
    } catch (err) {
      console.error('Failed to load customer details:', err)
    }
  }

  // Settings
  if (data.price_list) priceList.value = data.price_list
  if (data.tax_template) taxTemplate.value = data.tax_template
  nextTick(() => {
    isInclusiveTax.value = data.is_inclusive === 1
  })
  halfTaxDiscount.value = forceHalfTaxFalse ? false : (data.custom_half_tax_discount === 1)
  if (data.cost_center) costCenter.value = data.cost_center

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

  // Items — reverse-calc pre-discount rate from stored effective rate + discount%
  items.value = (data.items || []).map(i => {
    const discount = i.discount || 0
    const effectiveRate = i.rate || 0
    const preDiscountRate = discount > 0
      ? parseFloat((effectiveRate / (1 - getDiscPrecision(discount) / 100)).toFixed(precision))
      : effectiveRate
    
    const isManual = i.price_list_rate && Math.abs(i.price_list_rate - preDiscountRate) > 0.001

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
      deleted: false,
      _is_free: effectiveRate === 0,
      amount: parseFloat(((i.qty || 0) * effectiveRate).toFixed(precision)),
      _is_manual_rate: isManual
    }
  })
}

async function handleSelectSidebarItem(item) {
  await releaseLock()
  try {
    isLoadingBill.value = true
    const data = await frappeGet('ssplbilling.api.quotation_api.get_quotation', { quotation_name: item.name, include_customer_details: 1 })
    await loadQuotationData(data, false)

    selectedRowIdx.value = -1
    editingRowIdx.value = -1
    pendingItem.value = null
    newItemCode.value = ''
    isReadOnly.value = true
    isSaved.value = true
    isSubmitted.value = data.docstatus === 1
  } catch (e) {
    console.error('Failed to load quotation:', e)
    alert('Failed to load quotation: ' + item.name)
  } finally {
    nextTick(() => {
      isLoadingBill.value = false
    })
  }
}

const customerName = ref('Select Customer...')
const customerId = ref('')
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
const customerPricing = ref({})
const submitting = ref(false)

const newItemCode = ref('')
const newCodeInput = ref(null)
const quickSearchResults = ref([])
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
const selectedRowIdx = ref(-1)
const isViewing = ref(false)
let viewReturnFocus = null
const rowRefs = ref([])
const editingRowIdx = ref(-1)
const originalRowCode = ref('')
const editingField = ref(null) // 'code' | 'qty' | 'uom' | 'rate' | 'disc'
const editCodeInput = ref(null)
const editQtyInput = ref(null)
const editUomSelect = ref(null)
const editRateInput = ref(null)
const editDiscInput = ref(null)

// --- Computeds ---
const activeItemCode = computed(() => {
  if (pendingItem.value) return pendingItem.value.item_code
  if (selectedRowIdx.value !== -1) return items.value[selectedRowIdx.value]?.item_code
  return null
})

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
watch(items, (newItems) => {
  newItems.forEach((_, idx) => recalcAmount(idx))
}, { deep: true })

watch([pendingItem, selectedRowIdx], ([pending, rowIdx]) => {
  let code = null
  if (pending) code = pending.item_code
  else if (rowIdx !== -1) code = items.value[rowIdx]?.item_code
  if (code) {
    fetchItemStock(code)
    fetchItemPrices(code)
  }
})

watch(taxTemplate, (val) => {
  if (!val) return
  isInclusiveTax.value = val.toLowerCase().includes('inclusive')
})

// --- Methods ---
function goBack() { router.push('/') }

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
  loadingEntry.value = ''
  packingEntry.value = ''
  otherEntry.value = ''
  customAddress.value = { customer_name: '', mobile_number: '', remarks: '', address_line_1: '', address_line_2: '' }
  halfTaxDiscount.value = false
  clearHistory()
  invoiceNo.value = 'NEW'
  isReadOnly.value = false
  isSaved.value = false
  isSubmitted.value = false
  ewaybill.value = ''
  ewaybillStatus.value = ''

  if (selectedSeries.value) {
    try {
      const res = await getSeriesDefaults(selectedSeries.value, 'Quotation')
      invoiceNo.value = res.quotation_no || 'NEW'
      defaultTemplate.value = res.print_format || ''
    } catch {
      invoiceNo.value = 'NEW'
    }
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
  if (!customerId.value) { alert('Please select a customer first.'); return }
  if (!selectedSeries.value) { alert('Please select a series first.'); return }

  submitting.value = true

  // Fetch the latest customer details from the server before saving
  try {
    const cust = await frappeGet('ssplbilling.api.salesinvoice_api.get_customer_details', { customer: customerId.value })
    if (cust) {
      customerName.value = cust.customer_name || cust.name || customerName.value
      customerId.value = cust.name || customerId.value
      customerDetails.value = cust.mobile || cust.email || ''
      customerMobile.value = cust.mobile || ''
      customerGstin.value = cust.gstin || ''
      customerModifier.value = cust.pricelist_multiplication_factor ?? null
      customerDiscount.value = cust.customer_discount_percentage || 0

      if (!customerAddressName.value || customerAddressName.value === cust.address_name) {
        customerAddressName.value = cust.address_name || ''
        customerState.value = cust.state || ''
        const addrParts = [cust.address_line1, cust.city, cust.state].filter(Boolean)
        customerAddress.value = addrParts.join(', ')
      }
    }
  } catch (err) {
    console.error('Failed to fetch latest customer details from server:', err)
  }
  const taxes = []
  const freight = parseFloat(freightEntry.value) || 0
  const loading = parseFloat(loadingEntry.value) || 0
  const packing = parseFloat(packingEntry.value) || 0
  const other = parseFloat(otherEntry.value) || 0
  if (freight !== 0) {
    const acct = localStorage.getItem('wb_freight')
    if (acct) taxes.push({ account_head: acct, tax_amount: freight, description: 'Freight' })
  }
  if (loading !== 0) {
    const acct = localStorage.getItem('wb-loading')
    if (acct) taxes.push({ account_head: acct, tax_amount: loading, description: 'Loading' })
  }
  if (packing !== 0) {
    const acct = localStorage.getItem('wb-packing')
    if (acct) taxes.push({ account_head: acct, tax_amount: packing, description: 'Packing' })
  }
  if (other !== 0) {
    const acct = localStorage.getItem('wb-other-charges')
    if (acct) taxes.push({ account_head: acct, tax_amount: other, description: 'Other Charges' })
  }


  const payload = {
    company: localStorage.getItem('wb-company') || null,
    naming_series: selectedSeries.value,
    customer: customerId.value,
    customer_address: customerAddressName.value,
    date: invoiceDate.value,
    price_list: priceList.value,
    discount_percentage: parseFloat(discountPct.value) || 0,
    additional_discount_amount: parseFloat(discountDirectAmt.value) || 0,
    tax_template: taxTemplate.value,
    is_inclusive: isInclusiveTax.value ? 1 : 0,
    custom_half_tax_discount: halfTaxDiscount.value ? 1 : 0,
    custom_customer_name: customAddress.value.customer_name || '',
    custom_address_line1: customAddress.value.address_line_1 || '',
    custom_address_line2: customAddress.value.address_line_2 || '',
    custom_mobile_number: customAddress.value.mobile_number || '',
    custom_remarks: customAddress.value.remarks || '',
    taxes,
    items: active.map(i => ({
      item_code: i.item_code,
      qty: i.qty,
      uom: i.uom || 'Nos',
      rate: parseFloat(((i.rate || 0) * (1 - getDiscPrecision(i.discount) / 100)).toFixed(precision)),
      price_list_rate: i._base_rate || i.price_list_rate || i.rate,
      discount_percentage: i.discount || 0,
    }))
  }

  const isUpdate = isSaved.value

  try {
    let res
    if (isUpdate) {
      res = await frappePost('ssplbilling.api.quotation_api.update_quotation', {
        data: JSON.stringify({ quotation_name: invoiceNo.value, ...payload })
      })
    } else {
      res = await frappePost('ssplbilling.api.quotation_api.create_quotation', {
        data: JSON.stringify(payload)
      })
    }

    if (res.quotation_name) {
      if (isUpdate) {
        await releaseLock()
        isReadOnly.value = true
        isSaved.value = true
        fetchRecentQuotations()
        pendingClearAfterPrint.value = false
        showPrintModal.value = true
      } else {
        invoiceNo.value = res.quotation_name
        fetchRecentQuotations()
        pendingClearAfterPrint.value = true
        showPrintModal.value = true
      }
    }
  } catch (error) {
    console.error('Error saving quotation:', error)
    alert(isUpdate ? 'Failed to update quotation.' : 'Failed to save quotation.')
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

  try {
    isLoadingBill.value = true
    const data = await frappeGet('ssplbilling.api.quotation_api.get_quotation', { quotation_name: invoiceNo.value, include_customer_details: 1 })
    await loadQuotationData(data, true)
  } catch (e) {
    console.error('Failed to load quotation details for modification:', e)
    alert('Failed to load latest data from server: ' + e.message)
    await releaseLock()
    isLoadingBill.value = false
    return
  } finally {
    nextTick(() => {
      isLoadingBill.value = false
    })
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
    alert('Please save the quotation before printing.')
    return
  }
  showPrintModal.value = true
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
  autoModifierDiscount = 0
  freightEntry.value = ''
  loadingEntry.value = ''
  packingEntry.value = ''
  otherEntry.value = ''
  customAddress.value = { customer_name: '', mobile_number: '', remarks: '', address_line_1: '', address_line_2: '' }
  clearHistory()

  isSaved.value = false
  try {
    const nextNo = await frappeGet('ssplbilling.api.quotation_api.get_next_quotation_no', { naming_series: selectedSeries.value })
    invoiceNo.value = nextNo || 'NEW'
  } catch {
    invoiceNo.value = 'NEW'
  }

  nextTick(() => { newCodeInput.value?.focus() })
}

async function handleSubmit() {
  if (!isSaved.value || isSubmitted.value) return
  if (!confirm(`Are you sure you want to SUBMIT Quotation ${invoiceNo.value}?`)) return

  try {
    const res = await frappePost('ssplbilling.api.quotation_api.submit_quotation', {
      quotation_name: invoiceNo.value
    })
    if (res.quotation_name) {
      isSubmitted.value = true
      isReadOnly.value = true
      fetchRecentQuotations()
    }
  } catch (e) {
    alert('Failed to submit quotation: ' + e.message)
  }
}

async function handleEWayBillSubmit(transportData) {
  if (ewaybillLoading.value) return
  ewaybillLoading.value = true
  try {
    const res = await frappePost('ssplbilling.api.quotation_api.generate_eway_bill_for_quotation', {
      quotation_name: invoiceNo.value,
      ...transportData
    })
    
    if (res.ewaybill) {
      ewaybill.value = res.ewaybill
      ewaybillStatus.value = res.e_waybill_status
      alert('E-Way Bill generated successfully: ' + res.ewaybill)
      showEWayBillModal.value = false
      fetchRecentQuotations()
    } else {
      alert('Failed to generate E-Way Bill: No number returned.')
    }
  } catch (e) {
    alert(e.message || 'Error generating E-Way Bill.')
  } finally {
    ewaybillLoading.value = false
  }
}

function handleEWayBillCancelled() {
  ewaybill.value = ''
  ewaybillStatus.value = 'Cancelled'
  showEWayOptionsModal.value = false
  fetchRecentQuotations()
}

function handleCancel() {
  const hasParty = customerId.value;
  const hasItems = items.value.length > 0;

  if (!isReadOnly.value && (hasParty || hasItems)) {
    showExitWarning.value = true;
  } else {
    if (items.value.length === 0 || isReadOnly.value) {
      router.push('/');
    } else {
      selectedRowIdx.value = -1
      editingRowIdx.value = -1
      editingField.value = null
      focusBarcodeInput()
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
  a.download = `${invoiceNo.value || 'quotation'}-items.csv`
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
        _rowKey: makeRowKey(),
        _is_manual_rate: true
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
  // Open the code cell straight away; a line that cannot be edited is only selected
  if (isReadOnly.value || items.value[idx].deleted || items.value[idx]._is_free) focusRow(idx)
  else focusEditField('code', idx)
}

function detectPriceChange(item, focusTarget) {
  const cached = lookupItemInCache(item.item_code)
  if (!cached) return false

  const standardRate = getItemRateForPriceList(cached, item.uom)
  const currentRate = parseFloat(item.rate || 0)
  const currentDiscount = parseFloat(item.discount || 0)

  const effectiveRate = currentDiscount > 0.001
    ? parseFloat((standardRate * (1 - getDiscPrecision(currentDiscount) / 100)).toFixed(precision))
    : currentRate

  const priceListStandard = modifiedRate(standardRate, item.item_code)
  const rateChanged = Math.abs(priceListStandard - currentRate) > 0.001
  const discountChanged = Math.abs(currentDiscount) > 0.001

  // Set the manual rate flag based on whether the rate is different from standard pricing factor rate
  item._is_manual_rate = rateChanged

  if (rateChanged || discountChanged) {
    priceDetectData.value = {
      ...item,
      standard_rate: standardRate,
      current_rate: effectiveRate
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
  if (priceDetectData.value) {
    const item = items.value.find(i => i.item_code === priceDetectData.value.item_code && !i.deleted)
    if (item) {
      item._is_manual_rate = false
    }
  }
  dismissPriceModal()
  reapplyCustomerPricing()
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
    if (priceDetectData.value) {
      const item = items.value.find(i => i.item_code === priceDetectData.value.item_code && !i.deleted)
      if (item) {
        item._is_manual_rate = false
        item._base_rate = priceDetectData.value.rate
        item.price_list_rate = priceDetectData.value.rate
      }
    }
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
  else if (e.key === 'ArrowUp' && items.value.length > 0) { e.preventDefault(); focusRow(items.value.length - 1) }
  else if (e.key === 'End') { e.preventDefault(); invoiceTemplateRef.value?.focusDiscountPct() }
}

function handlePendingQtyKeydown(e) {
  if (e.key === 'Enter') {
    const now = serverNow().getTime()
    const isDouble = (now - lastEnterTime.value < 400)
    lastEnterTime.value = now

    if (isDouble && (!pendingItem.value.qty || pendingItem.value.qty === 0)) {
      e.preventDefault()
      cancelPendingItem(true)
      lastEnterTime.value = 0
      return
    }

    if (pendingItem.value.qty > 0) {
      e.preventDefault()
      if (getItemUoms(pendingItem.value.item_code).length > 1) {
        pendingUomSelect.value?.focus()
        if (pendingUomSelect.value?.showPicker) pendingUomSelect.value.showPicker()
      } else {
        confirmPendingItem()
      }
    }
  } else if (e.key === 'Escape') {
    cancelPendingItem()
  } else if (e.key === 'Backspace' && (!pendingItem.value.qty || pendingItem.value.qty === 0)) {
    e.preventDefault()
    cancelPendingItem()
  }
}

function handleRowKeydown(e, idx) {
  const item = items.value[idx]
  if (e.target.tagName === 'INPUT' || e.target.tagName === 'SELECT') return
  if (e.key === 'Enter' && !item.deleted && !item._is_free) { e.preventDefault(); focusEditField('code', idx) }
  else if (e.key === 'ArrowDown') { e.preventDefault(); if (idx < items.value.length - 1) focusRow(idx + 1, 'down'); else focusBarcodeInput() }
  else if (e.key === 'ArrowUp') { e.preventDefault(); if (idx > 0) focusRow(idx - 1, 'up') }
  else if (e.key === 'End') {
    e.preventDefault()
    if (idx === items.value.length - 1) focusBarcodeInput()
    else focusRow(items.value.length - 1, 'down')
  }
  else if (e.key === 'Home') { e.preventDefault(); focusRow(0, 'up') }
  else if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); if (!items.value.length) router.push('/'); else focusBarcodeInput() }
  else if (e.key === 'Delete' || e.key === 'Backspace') { e.preventDefault(); e.stopPropagation(); deleteItem(idx) }
}

function focusEditField(field, idx) {
  if (items.value[idx]?.deleted || items.value[idx]?._is_free) return
  if (editingRowIdx.value !== idx) {
    originalRowCode.value = items.value[idx].item_code
  }
  editingRowIdx.value = idx; editingField.value = field; selectedRowIdx.value = idx
  const inputMap = { code: editCodeInput, qty: editQtyInput, uom: editUomSelect, rate: editRateInput, disc: editDiscInput }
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
    item.rate = modifiedRate(newRate, item.item_code)
    item._is_manual_rate = false
    recalcAmount(idx)
  }
}

function onPendingUomChange() {
  const p = pendingItem.value
  if (!p) return
  const cached = lookupItemInCache(p.item_code)
  if (cached) {
    const newRate = getItemRateForPriceList(cached, p.uom)
    p._base_rate = newRate
    p.rate = modifiedRate(newRate, p.item_code)
  }
}

function finishRowEdit(idx) {
  const item = items.value[idx]
  recalcAmount(idx); editingRowIdx.value = -1; editingField.value = null

  const nextTarget = idx < items.value.length - 1
    ? { type: 'row', index: idx + 1 }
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
      item.rate = modifiedRate(newRate, item.item_code)
      item._is_manual_rate = false
      recalcAmount(idx)
    }
  })
}

watch(priceList, (newList) => {
  if (!newList || isLoadingBill.value) return
  localStorage.setItem('wb-pricelist-selected', newList)
  updateTableRates()
  refreshItemCache('Sales', newList, warehouse.value)
    .then(() => { updateTableRates() })
    .catch(e => console.warn('[Quotation] Background price refresh failed:', e))
})

// Chosen from the party-change warning, or from the Refresh Prices button.
// The operator is explicitly asking for the price list, the pricing rules and
// the party modifier to win.
async function applyCustomerPricingToRows() {
  showRepriceChoice.value = false
  if (!customerId.value) return
  items.value.forEach(i => {
    i._retain_rate = false
    i._is_manual_rate = false
  })
  ignoreModifier.value = false
  try {
    const data = await frappeGet('ssplbilling.api.customer_pricing_api.get_customer_pricing', { customer: customerId.value })
    customerPricing.value = data || {}
  } catch (e) {
    customerPricing.value = {}
  }
  reapplyCustomerPricing()
  applyModifierDiscount()
  nextTick(() => { newCodeInput.value?.focus() })
}

function retainCurrentRates() {
  showRepriceChoice.value = false
  items.value.forEach(i => { if (!i.deleted) i._retain_rate = true })
  nextTick(() => { newCodeInput.value?.focus() })
}

function reapplyCustomerPricing() {
  items.value.forEach((item, idx) => {
    if (item.deleted || item._is_free || item._retain_rate) return
    if (item._is_manual_rate) {
      recalcAmount(idx)
      return
    }
    const base = item.price_list_rate || item._base_rate || item.rate
    item._base_rate = base
    item.rate = modifiedRate(base, item.item_code)
    item._cp_applied = customerPricing.value[item.item_code] != null
    recalcAmount(idx)
  })
}

watch(ignoreModifier, () => {
  if (!isLoadingBill.value) applyModifierDiscount()
  items.value.forEach(item => {
    if (item.deleted || item._is_manual_rate) return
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
    applyItemToRow(rowIdx, finalItem)
    if (getItemUoms(finalItem.item_code).length > 1) {
      focusEditField('uom', rowIdx)
    } else {
      focusEditField('qty', rowIdx)
    }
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

  if (!row._rowKey) row._rowKey = makeRowKey()

  if (!isSameItem) {
    row._is_manual_rate = false
    const base = getItemRateForPriceList(item, row.uom)
    row._base_rate = base
    const cpFactor = customerPricing.value[item.item_code]
    row._cp_applied = cpFactor != null
    row.rate = modifiedRate(base, item.item_code)
    // row.discount is handled by useDiscountRules watcher
  }
  recalcAmount(rowIdx)
}

function openItemSearch(query, targetRowIdx = null) {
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
  showItemSearch.value = false
  const rowIdx = itemSearchTargetRowIdx.value
  itemSearchTargetRowIdx.value = null
  
  // Re-check for barcode match to get correct UOM from the initial query
  const barcodeMatch = lookupItemInCache(itemSearchInitialQuery.value.trim())
  const finalItem = (barcodeMatch && barcodeMatch.item_code === item.item_code) ? barcodeMatch : item

  if (rowIdx !== null) {
    applyItemToRow(rowIdx, finalItem)
    focusEditField('qty', rowIdx)
    return
  }
  newItemCode.value = ''
  setPendingItem({
    item_code: finalItem.item_code, item_name: finalItem.item_name, qty: 0, rate: getItemRateForPriceList(finalItem, finalItem.uom),
    uom: finalItem.uom || 'Nos', discount: 0, tax_rate: finalItem.tax_rate || 0, deleted: false
  })
}

function onItemSearchSelectMultiple(entries) {
  showItemSearch.value = false
  itemSearchTargetRowIdx.value = null

  for (const entry of entries) {
    const baseRate = getItemRateForPriceList(entry, entry.uom) || 0
    const cpApplied = customerPricing.value[entry.item_code] != null
    const rate = modifiedRate(baseRate, entry.item_code)
    const qty = entry.qty
    items.value.push({
      item_code: entry.item_code, item_name: entry.item_name, qty, uom: entry.uom || 'Nos',
      rate, _base_rate: baseRate, _cp_applied: cpApplied,
      discount: 0, tax_rate: entry.tax_rate || 0,
      amount: parseFloat((qty * rate).toFixed(precision)),
      deleted: false, _rowKey: makeRowKey()
    })
  }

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
      has_history: hasHistory(item.item_code)
    }))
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

  if (e.key === 'Enter') {
    e.preventDefault()
    const code = (items.value[rowIdx]?.item_code || '').trim()
    const match = lookupBillableItem(code)
    if (match) {
      applyItemToRow(rowIdx, match)
      if (getItemUoms(match.item_code).length > 1) {
        focusEditField('uom', rowIdx)
      } else {
        focusEditField('qty', rowIdx)
      }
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
    if (item && item.qty > 0) {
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

function onEditUomKeydown(e, idx) {
  if (handleCellNavigation(e, idx, 'uom')) {
    return
  }

  if (e.key === 'Enter') {
    e.preventDefault()
    focusEditField('qty', idx)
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
      } else if (idx > 0) {
        e.preventDefault()
        recalcAmount(idx)
        focusEditField('disc', idx - 1)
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

function setPendingItem(item) {
  const base = item.rate || 0
  item._base_rate = base
  const cpFactor = customerPricing.value[item.item_code]
  item._cp_applied = cpFactor != null
  item.rate = modifiedRate(base, item.item_code)
  pendingItem.value = item
  nextTick(() => {
    pendingQtyInput.value?.focus()
    pendingQtyInput.value?.select()
  })
}

function confirmPendingItem() {
  if (!pendingItem.value || pendingItem.value.qty <= 0) return
  const p = pendingItem.value
  const qty = p.qty
  const newItem = {
    item_code: p.item_code, item_name: p.item_name, qty, uom: p.uom || 'Nos',
    rate: p.rate || 0, _base_rate: p._base_rate ?? p.rate ?? 0, _cp_applied: !!p._cp_applied,
    discount: p.discount || 0, tax_rate: p.tax_rate || 0,
    amount: parseFloat((qty * (p.rate || 0)).toFixed(precision)),
    deleted: false, _rowKey: makeRowKey()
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
  // doc that was started without one is the normal flow and must not prompt.
  const partyChanged = !!customerId.value && cust.name !== customerId.value
  const hasRows = items.value.some(i => !i.deleted)
  // Switching party on a doc that already has rows must not reprice behind the
  // operator's back — ask first. ignoreModifier is left untouched here too: its
  // watcher reprices, and resetting a flag whose effect we are suppressing
  // would leave the header showing something the rows do not follow.
  const askBeforeReprice = !silentPricing && partyChanged && hasRows
  const repriceNow = !silentPricing && !askBeforeReprice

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

  if (askBeforeReprice) {
    items.value.forEach(i => { if (!i.deleted) i._retain_rate = true })
  } else if (repriceNow) {
    items.value.forEach(i => {
      i._retain_rate = false
      i._is_manual_rate = false
    })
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
  if (cust.last_invoice_date) {
    const d = parseCalendarDate(cust.last_invoice_date)
    customerLastInvDate.value = d.toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: '2-digit' })
  } else {
    customerLastInvDate.value = 'None'
  }
  fetchCustomerSalesHistory(cust.name)
  showCustomerModal.value = false
  // Skipped while the reprice warning is up: it focuses Retain Prices, and this
  // would pull focus off it, leaving the default choice unreachable by keyboard.
  if (!askBeforeReprice) nextTick(() => { newCodeInput.value?.focus() })
}

async function handleSeriesSelected(series) {
  try {
    selectedSeries.value = series
    const res = await getSeriesDefaults(series, 'Quotation')
    invoiceNo.value = res.quotation_no || 'NEW'
    priceList.value = res.price_list
    taxTemplate.value = res.tax_template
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
          localStorage.setItem('wb-tax-type-incl', entry.tax_type_incl ? '1' : '0')
        }
      }
    } catch (e) {
      console.warn('[Quotation] Failed to sync inclusive tax from series settings:', e)
    }

    showSeriesModal.value = false
    customerInitialQuery.value = ''
    showCustomerModal.value = true
  } catch (e) {
    console.error('[Quotation] Failed to fetch series defaults:', e)
  }
}

useShortcuts(quotationShortcuts({
  openShortcuts:      () => { showShortcutPage.value = !showShortcutPage.value },
  clearBill:          () => handleF2(),
  focusModifyPanel:   () => handleF3(),
  openSeries:         () => { showSeriesModal.value = true },
  modify:             () => handleModify(),
  print:              () => handlePrint(),
  openCustomAddress:  () => { showCustomAddressModal.value = true },
  save:               () => handleSave(),
  cancel:             () => handleCancel(),
  pageUp:             () => handlePageUp(),
  deleteRow:        () => {
    if (selectedRowIdx.value >= 0 && (!document.activeElement || document.activeElement.tagName !== 'INPUT')) {
      deleteItem(selectedRowIdx.value)
    }
  },
  openGstBillCreator: () => handleOpenGstBillCreator(),
}))

function handleOpenGstBillCreator() {
  if (!invoiceNo.value || invoiceNo.value === 'NEW' || !isSaved.value) {
    alert('Please save the quotation first.')
    return
  }
  if (!isReadOnly.value) {
    return
  }
  showGstBillCreator.value = true
}

function handleBeforeUnload() {
  releaseLock()
}

onMounted(() => {
  window.addEventListener('beforeunload', handleBeforeUnload)
  if (props.isSubwindow && props.quotationName) {
    handleSelectSidebarItem({ name: props.quotationName })
  } else {
    fetchRecentQuotations()
    fetchAllowedSeries('Quotation')
    showSeriesModal.value = true
  }
  
  if (!cachedItems.value.length || (serverNow().getTime() - lastSync.value) > 5 * 60 * 1000) {
    refreshItemCache('Sales', priceList.value, warehouse.value)
  }

  _billPanelCleanup = onBillPanelUpdate('Quotation', sidebarSeries, fetchRecentQuotations)
})

let _billPanelCleanup = null

onUnmounted(() => {
  window.removeEventListener('beforeunload', handleBeforeUnload)
  releaseLock()
  _billPanelCleanup?.()
})
</script>

<style scoped>
.scrollbar-none::-webkit-scrollbar { display: none; }
.scrollbar-none { -ms-overflow-style: none; scrollbar-width: none; }
.custom-scrollbar::-webkit-scrollbar { width: 4px; }
.custom-scrollbar::-webkit-scrollbar-track { background: transparent; }
.custom-scrollbar::-webkit-scrollbar-thumb { background: var(--color-border); border-radius: 10px; }
.custom-scrollbar::-webkit-scrollbar-thumb:hover { background: var(--color-highlight); }
</style>
