<template>
  <div ref="rootEl" :class="isSubWindow ? 'fixed inset-0 z-[210] flex items-center justify-center bg-black/80 backdrop-blur-md p-4' : 'min-h-screen bg-[var(--color-bg)] flex flex-col'">
    <div :class="isSubWindow ? 'flex h-[90vh] w-[90vw] flex-col overflow-hidden rounded-2xl bg-[var(--color-bg)] border border-[var(--color-border)] shadow-2xl' : 'flex flex-1 flex-col'">
      <!-- Header -->
      <header class="flex items-center justify-between border-b border-[var(--color-border)] bg-[var(--color-surface)] px-6 py-4">
        <div class="flex items-center gap-4">
          <button
            v-if="isSubWindow"
            class="rounded px-2 py-1 text-sm text-[var(--color-text-muted)] hover:bg-[var(--color-surface-raised)] outline-none focus:bg-[var(--color-focus)] focus:text-[var(--color-text-on-focus)]"
            @click="emit('close')"
          >
            &larr; Back to Entry
          </button>
          <button
            v-else
            class="rounded px-2 py-1 text-sm text-[var(--color-text-muted)] hover:bg-[var(--color-surface-raised)] outline-none focus:bg-[var(--color-focus)] focus:text-[var(--color-text-on-focus)]"
            @click="router.push('/')"
          >
            &larr; Dashboard
          </button>
          <h1 class="text-3xl text-[var(--color-text)]">{{ itemName || 'Update Item Prices' }}</h1>
          <div v-if="currentItemCode" class="rounded-full bg-[var(--color-info)]/20 px-3 py-1 text-3xl font-bold text-[var(--color-info)]">
            {{ currentItemCode }}
          </div>
          <div v-if="cachedItem && cachedItem.stock !== undefined" class="rounded-full px-3 py-1 text-3xl font-bold" :class="cachedItem.stock <= 0 ? 'bg-[var(--color-danger)]/20 text-[var(--color-danger)]' : 'bg-[var(--color-success)]/20 text-[var(--color-success)]'">
            Stock: {{ fmtQty(cachedItem.stock) }} {{ cachedItem.uom || '' }}
          </div>
          <div v-if="hsnSac" class="rounded-full bg-[var(--color-surface-raised)] border border-[var(--color-border)] px-3 py-1 text-3xl font-bold text-[var(--color-text-muted)]">
            HSN: {{ hsnSac }}
          </div>
          <label
            v-if="isBatchItem"
            class="flex items-center gap-2 rounded-full px-3 py-1 text-3xl font-bold"
            :class="selectedBatch ? 'bg-[var(--color-highlight)]/20 text-[var(--color-highlight)]' : 'bg-[var(--color-surface-raised)] border border-[var(--color-border)] text-[var(--color-text-muted)]'"
            title="Pick a batch to show and edit its prices; blank cells fall back to the normal price"
          >
            <span>Batch:</span>
            <select
              :value="selectedBatch"
              data-testid="plu-batch-select"
              class="max-w-[420px] cursor-pointer rounded bg-transparent outline-none focus:bg-[var(--color-focus)] focus:text-[var(--color-text-on-focus)]"
              @change="onBatchSelect($event)"
            >
              <option v-if="!batchData.batches.length" value="" disabled class="bg-[var(--color-surface)] text-[var(--color-text)]">No batches</option>
              <option v-for="b in batchData.batches" :key="b.batch_no" :value="b.batch_no" class="bg-[var(--color-surface)] text-[var(--color-text)]">
                {{ batchLabel(b.batch_no, currentItemCode) }}{{ b.expiry_date ? ` · exp ${formatDateShort(b.expiry_date)}` : '' }} · {{ fmtQty(b.qty) }}
              </option>
              <option v-if="props.allowBatchCreate" :value="NEW_BATCH" data-testid="plu-batch-create" class="bg-[var(--color-surface)] text-[var(--color-info)]">+ New Batch…</option>
            </select>
          </label>
          <button
            v-if="isBatchItem && props.allowBatchCreate && !props.hideBuying"
            type="button"
            data-testid="plu-batch-new"
            class="rounded-full border border-[var(--color-info)] bg-[var(--color-info)]/10 px-3 py-1 text-2xl font-bold text-[var(--color-info)] hover:bg-[var(--color-info)]/20 outline-none focus:bg-[var(--color-focus)] focus:text-[var(--color-text-on-focus)]"
            title="Create a new batch (asks the MRP)"
            @click="openBatchCreator"
          >
            + New Batch
          </button>
          <button
            v-if="currentItemCode && batchInfoLoaded && !isBatchItem && props.allowBatchCreate && !props.hideBuying"
            type="button"
            data-testid="plu-batch-convert"
            :disabled="converting"
            class="rounded-full border border-[var(--color-info)] bg-[var(--color-info)]/10 px-3 py-1 text-2xl font-bold text-[var(--color-info)] hover:bg-[var(--color-info)]/20 disabled:opacity-50 outline-none focus:bg-[var(--color-focus)] focus:text-[var(--color-text-on-focus)]"
            title="Make this a batch item, then create its first new batch"
            @click="askConvertToBatch"
          >
            {{ converting ? 'Converting…' : 'Create Batch' }}
          </button>
          <div v-if="taxRate !== undefined && taxRate !== null" class="rounded-full bg-[var(--color-warning)]/20 px-3 py-1 text-3xl font-bold text-[var(--color-warning)]">
            Tax: {{ taxRate }}%
          </div>
          <div
            v-for="(rule, index) in itemDiscountRules"
            :key="rule.name || rule.rule_name || index"
            class="flex items-baseline gap-2 rounded-full bg-[var(--color-focus)]/20 px-3 py-1 text-3xl font-bold text-[var(--color-text)]"
            :title="ruleTooltip(rule)"
          >
            <span>🏷️ {{ rule.rule_name || rule.name }}</span>
            <span
              v-if="crispRule(rule) && crispRule(rule) !== (rule.rule_name || rule.name)"
              class="font-mono text-2xl text-[var(--color-text-muted)]"
            >
              {{ crispRule(rule) }}
            </span>
          </div>
        </div>
        <div class="flex items-center gap-3">
          <span class="text-xs text-[var(--color-text-muted)]">
            <kbd class="rounded border border-[var(--color-border)] bg-[var(--color-surface-raised)] px-1 py-0.5 font-mono text-[var(--color-text)]">F8</kbd> Save All
            <kbd class="ml-2 rounded border border-[var(--color-border)] bg-[var(--color-surface-raised)] px-1 py-0.5 font-mono text-[var(--color-text)]">Esc</kbd> Close
          </span>
        </div>
      </header>

      <!-- Main Content -->
      <main class="flex-1 overflow-y-auto p-6">
        <div class="rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] shadow-sm overflow-x-auto">
          <div v-if="loading" class="flex items-center justify-center py-20">
            <div class="h-8 w-8 animate-spin rounded-full border-4 border-[var(--color-info)] border-t-transparent"></div>
          </div>

          <div v-else-if="!currentItemCode && !isSubWindow" class="p-10 text-center">
            <div class="mb-4 text-[var(--color-text-muted)]">Please provide an item code to update prices.</div>
            <input
              v-model="manualItemCode"
              class="rounded border border-[var(--color-border)] bg-[var(--color-surface)] px-4 py-2 text-[var(--color-text)] outline-none focus:border-[var(--color-info)]"
              placeholder="Enter Item Code..."
              @keydown.enter="loadPrices(manualItemCode)"
            />
          </div>

          <table v-else class="w-full text-left border-collapse min-w-full">
            <thead class="bg-[var(--color-surface)] border-b border-[var(--color-border)]">
              <!-- Row 1: Indicators -->
              <tr>
                <th class="px-2 py-1.5 sticky left-0 top-0 bg-[var(--color-surface)] z-30 border-r border-b border-[var(--color-border)] w-40 text-xl font-bold uppercase text-[var(--color-text-muted)]">Type</th>
                <th
                  v-for="p in prices"
                  :key="`ind-${p.price_list}`"
                  class="px-2 py-1.5 text-right sticky top-0 bg-[var(--color-surface)] z-10"
                  :class="p.price_list === selectedPriceList 
                    ? 'bg-[var(--color-info)]/10 border-x-2 border-t-2 border-[var(--color-info)]' 
                    : 'border-b border-[var(--color-border)]'"
                >
                  <div class="flex justify-end gap-1">
                    <span v-if="p.buying" class="rounded-lg bg-[var(--color-success)]/20 px-4 py-1.5 text-[20px] font-black text-[var(--color-success)] uppercase tracking-wide shadow-sm">Buy</span>
                    <span v-if="p.selling" class="rounded-lg bg-[var(--color-info)]/20 px-4 py-1.5 text-[20px] font-black text-[var(--color-info)] uppercase tracking-wide shadow-sm">Sell</span>
                  </div>
                </th>
              </tr>
              <!-- Row 2: Price List Name -->
              <tr>
                <th class="px-2 py-1.5 text-xl font-bold uppercase tracking-wider text-[var(--color-text-muted)] sticky left-0 top-[48px] bg-[var(--color-surface)] z-30 border-r border-b border-[var(--color-border)] w-40">Price List</th>
                <th
                  v-for="p in prices"
                  :key="`name-${p.price_list}`"
                  class="px-2 py-1.5 text-right text-lg font-bold uppercase tracking-wider min-w-[160px] sticky top-[48px] bg-[var(--color-surface)] z-10"
                  :class="p.price_list === selectedPriceList 
                    ? 'bg-[var(--color-info)]/10 border-x-2 border-[var(--color-info)]' 
                    : 'border-b border-[var(--color-border)]'"
                >
                  <div class="font-bold text-[var(--color-text)] truncate" :title="p.price_list">{{ p.price_list }}</div>
                </th>
              </tr>
              <!-- Row 3: Calc Row (Input for Base Rate) -->
              <tr>
                <th class="px-2 py-1.5 text-xl font-bold uppercase tracking-wider text-[var(--color-text-muted)] sticky left-0 top-[84px] bg-[var(--color-surface)] z-30 border-r border-b border-[var(--color-border)] w-40">
                  <div class="flex flex-col gap-1.5 items-start w-full">
                    <div class="flex items-center gap-1.5">
                      <span>Calc</span>
                      <span v-if="overrideSources.includes('competitive')" class="text-[18px] bg-[var(--color-highlight)]/20 text-[var(--color-highlight)] px-1.5 py-0.5 rounded font-black uppercase tracking-wider leading-none" :title="`Using ${selectedCompetitiveItem} pricelist percentages`">Competitive</span>
                      <span v-if="overrideSources.includes('supplier')" class="text-[18px] bg-[var(--color-warning)]/20 text-[var(--color-warning)] px-1.5 py-0.5 rounded font-black uppercase tracking-wider leading-none" title="Using supplier pricelist percentages">Supplier</span>
                      <span v-else-if="hasFetchedPercentages" class="text-[18px] bg-[var(--color-success)]/20 text-[var(--color-success)] px-1.5 py-0.5 rounded font-black uppercase tracking-wider leading-none">Fetched</span>
                    </div>
                  </div>
                </th>
                <th
                  v-for="(p, idx) in prices"
                  :key="`calc-row-${p.price_list}`"
                  class="px-2 py-1.5 text-right sticky top-[84px] bg-[var(--color-surface)] z-10"
                  :class="p.price_list === selectedPriceList 
                    ? 'bg-[var(--color-info)]/10 border-x-2 border-b-2 border-[var(--color-info)]' 
                    : 'border-b border-[var(--color-border)]'"
                >
                  <div v-if="idx !== 0" class="flex items-center justify-end gap-1">
                    <input
                      :ref="el => inputRefs[`calc-${idx}`] = el"
                      type="number"
                      v-model.number="p.markup"
                      step="0.01"
                      placeholder="%"
                      :disabled="isLocked(idx)"
                      class="disabled:opacity-40 w-32 rounded border border-[var(--color-info)]/30 bg-[var(--color-info)]/5 px-1 py-1 text-right font-mono font-bold text-[var(--color-info)] text-[18px] outline-none focus:ring-1 transition-colors"
                      @keydown.enter.prevent="onCalcEnter(idx)"
                      @keydown.down.prevent="focusInput(`rate-${idx}-0`)"
                    />
                    <button
                      @click="applyCalc(p, idx)"
                      :disabled="isLocked(idx)"
                      class="rounded bg-[var(--color-info)] p-1 text-white hover:bg-[var(--color-info)]/80 shadow-sm transition-transform active:scale-95 outline-none focus:bg-[var(--color-focus)] focus:text-[var(--color-text-on-focus)]"
                      title="Apply to all UOMs"
                    >
                      <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14"/><path d="m12 5 7 7-7 7"/></svg>
                    </button>
                  </div>
                  <div v-else class="flex justify-end">
                    <button
                      type="button"
                      @click="savePercentageToItemMaster"
                      :disabled="savingPercentage || !currentItemCode"
                      class="w-full rounded bg-[var(--color-info)] px-2 py-1 text-[15px] font-bold uppercase tracking-wider text-white transition-all hover:bg-[var(--color-info)]/80 active:scale-95 disabled:opacity-50 disabled:cursor-not-allowed shadow-md text-center whitespace-nowrap"
                      title="Save all markup percentages to the Item Master child table"
                    >
                      {{ savingPercentage ? 'Saving...' : (hasFetchedPercentages ? 'Update % to Item Master' : 'Save % to Item Master') }}
                    </button>
                  </div>
                </th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-700">
              <template v-for="(u, uidx) in uoms" :key="u.uom">
                <!-- Proposed Rate (Interactive) -->
                <tr
                  class="hover:bg-[var(--color-surface)]/40 transition-colors"
                  :class="{ 'bg-[var(--color-info)]/30': activeRow === uidx }"
                  @click="activeRow = uidx"
                >
                  <td class="px-2 py-2 sticky left-0 bg-[var(--color-surface)] z-10 border-r border-[var(--color-border)]">
                    <div class="flex items-center justify-between gap-2">
                      <div class="font-bold text-2xl" :class="u.uom === stockUom ? 'text-[var(--color-info)]' : 'text-[var(--color-warning)]'">
                        {{ u.uom }}
                      </div>
                      <span class="shrink-0 text-[16px] font-black px-2 rounded bg-[var(--color-info)] text-white uppercase">Price</span>
                    </div>
                    <div v-if="u.conversion_factor !== 1" class="text-[10px] text-[var(--color-text-muted)] italic leading-none mt-1">
                      Factor: {{ u.conversion_factor }}
                    </div>
                  </td>
                  <td
                    v-for="(p, idx) in prices"
                    :key="`prop-${p.price_list}-${u.uom}`"
                    class="px-2 py-2 text-right"
                    :class="p.price_list === selectedPriceList 
                      ? 'bg-[var(--color-info)]/5 border-x-2 border-[var(--color-info)]' 
                      : 'border-b border-[var(--color-border)]/10'"
                  >
                    <div v-if="isHidden(idx)" class="text-right font-mono text-[20px] font-bold text-[var(--color-text-muted)] select-none">—</div>
                    <div v-else class="flex items-center justify-end gap-2">
                      <span class="text-[14px] font-mono italic opacity-100 pointer-events-none select-none text-[var(--color-text-muted)]">
                        {{ (p.original_uom_rates[u.uom] || 0).toFixed(RATE_PRECISION) }}
                      </span>
                      <input
                        :ref="el => inputRefs[`rate-${idx}-${uidx}`] = el"
                        type="number"
                        v-model.number="p.uom_rates[u.uom]"
                        step="0.001"
                        :disabled="isCellLocked(idx, uidx)"
                        :title="isHidden(idx) ? '' : isLocked(idx) ? 'Buying price is locked for a submitted bill' : isDerived(idx, u.uom) ? `Derived from ${leadUom} × factor` : ''"
                        class="disabled:opacity-50 disabled:cursor-not-allowed w-44 rounded border bg-[var(--color-surface)] px-1 py-1 text-right font-mono font-bold text-[var(--color-text)] text-[20px] outline-none focus:ring-1 transition-colors"
                        :class="u.uom === stockUom ? 'border-[var(--color-border)] focus:border-[var(--color-info)] focus:ring-[var(--color-info)]/20' : 'border-[var(--color-warning)]/40 focus:border-[var(--color-warning)] focus:ring-amber-500/20'"
                        @keydown.enter.prevent="onRateEnter(idx, uidx)"
                        @keydown.up.prevent="moveVertical(uidx, -1, idx)"
                        @keydown.down.prevent="moveVertical(uidx, 1, idx)"
                      />
                    </div>
                  </td>
                </tr>
                <!-- Row C: Calculated Rate (Based on Header Calc) -->
                <tr class="bg-[var(--color-info)]/5 text-[var(--color-info)]/80">
                  <td class="px-2 py-1 sticky left-0 bg-[var(--color-surface)] z-10 border-r border-[var(--color-border)]">
                    <div class="flex items-center justify-between gap-2">
                      <span class="text-2xl font-black uppercase truncate">{{ u.uom }}</span>
                      <span class="shrink-0 text-[16px] font-black px-2 rounded bg-[var(--color-info)]/20 uppercase">Calculated</span>
                    </div>
                  </td>
                  <td
                    v-for="(p, idx) in prices"
                    :key="`calc-uom-${p.price_list}-${u.uom}`"
                    class="px-2 py-1 text-right font-mono text-[20px] font-bold"
                    :class="[
                      p.price_list === selectedPriceList ? 'bg-[var(--color-info)]/5 border-x-2 border-[var(--color-info)]' : '',
                      idx !== 0 ? 'cursor-pointer hover:underline decoration-dotted' : ''
                    ]"
                    @click="idx !== 0 && !isCellLocked(idx, uidx) && (p.uom_rates[u.uom] = Number(((calculatedRatesByUom[u.uom] || [])[idx] || 0).toFixed(RATE_PRECISION)))"
                    :title="idx !== 0 ? 'Click to apply to proposed' : ''"
                  >
                    <template v-if="isHidden(idx)">—</template>
                    <template v-else-if="idx === 0 && buyingNetByUom[u.uom] !== undefined">
                      {{ buyingNetByUom[u.uom].toFixed(RATE_PRECISION) }} + {{ props.taxRate }}% = {{ ((calculatedRatesByUom[u.uom] || [])[0] || 0).toFixed(RATE_PRECISION) }}
                    </template>
                    <template v-else>{{ ((calculatedRatesByUom[u.uom] || [])[idx] || 0).toFixed(RATE_PRECISION) }}</template>
                  </td>
                </tr>
              </template>
            </tbody>
          </table>
        </div>

        <!-- Purchase History Sections -->
        <div v-if="currentItemCode && !props.hideBuying" class="mt-6 grid grid-cols-1 md:grid-cols-2 gap-6 text-[var(--color-text)]">
          <!-- Same Supplier History (only if props.supplier is present) -->
          <div v-if="props.supplier" class="rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-4 shadow-sm">
            <h3 class="mb-3 text-lg font-bold uppercase tracking-wider text-[var(--color-text-muted)] flex items-center justify-between">
              <span>Purchase History (Same Supplier)</span>
              <span v-if="historyLoading" class="text-xs text-[var(--color-info)] animate-pulse">Loading...</span>
            </h3>
            <div v-if="!historyLoading && !sameSupplierHistory.length" class="text-sm text-[var(--color-text-muted)] italic py-4 text-center bg-[var(--color-bg)]/20 rounded-lg">
              No previous history found for this supplier.
            </div>
            <div v-else class="max-h-60 overflow-y-auto custom-scrollbar">
              <table class="w-full text-left text-lg border-collapse">
                <thead>
                  <tr class="text-[var(--color-text-muted)] border-b border-[var(--color-border)]/50 text-sm uppercase font-bold">
                    <th class="py-2 pr-2">Bill No</th>
                    <th class="py-2 px-2">Date</th>
                    <th class="py-2 px-2 text-right">Qty</th>
                    <th class="py-2 px-2 text-right">Rate</th>
                    <th class="py-2 pl-2 text-right">Disc%</th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-[var(--color-border)]/30 font-mono text-lg">
                  <tr v-for="(h, i) in sameSupplierHistory.slice(0, 10)" :key="i" class="hover:bg-[var(--color-surface-raised)]/20">
                    <td class="py-2 pr-2 leading-none truncate max-w-[120px]" :title="h.name">{{ h.name }}</td>
                    <td class="py-2 px-2 leading-none whitespace-nowrap">{{ formatDateShort(h.date) }}</td>
                    <td class="py-2 px-2 text-right leading-none">{{ fmtQty(h.qty) }}</td>
                    <td class="py-2 px-2 text-right leading-none font-bold text-[var(--color-success)]">{{ h.rate.toFixed(RATE_PRECISION) }}</td>
                    <td class="py-2 pl-2 text-right leading-none text-[var(--color-warning)]">{{ h.discount || 0 }}%</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>

          <!-- Different Suppliers / General Purchase History -->
          <div class="rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-4 shadow-sm" :class="{ 'col-span-2': !props.supplier }">
            <h3 class="mb-3 text-lg font-bold uppercase tracking-wider text-[var(--color-text-muted)] flex items-center justify-between">
              <span>{{ props.supplier ? 'Purchase History (Different Suppliers)' : 'Purchase History' }}</span>
              <span v-if="otherSuppliersHistoryLoading" class="text-xs text-[var(--color-info)] animate-pulse">Loading...</span>
            </h3>
            <div v-if="!otherSuppliersHistoryLoading && !otherSuppliersItemHistory.length" class="text-sm text-[var(--color-text-muted)] italic py-4 text-center bg-[var(--color-bg)]/20 rounded-lg">
              No previous history found.
            </div>
            <div v-else class="max-h-60 overflow-y-auto custom-scrollbar">
              <table class="w-full text-left text-lg border-collapse">
                <thead>
                  <tr class="text-[var(--color-text-muted)] border-b border-[var(--color-border)]/50 text-sm uppercase font-bold">
                    <th class="py-2 pr-2">Supplier</th>
                    <th class="py-2 px-2">Bill No</th>
                    <th class="py-2 px-2">Date</th>
                    <th class="py-2 px-2 text-right">Qty</th>
                    <th class="py-2 pl-2 text-right">Rate</th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-[var(--color-border)]/30 font-mono text-lg">
                  <tr v-for="(h, i) in otherSuppliersItemHistory.slice(0, 10)" :key="i" class="hover:bg-[var(--color-surface-raised)]/20">
                    <td class="py-2 pr-2 leading-none truncate max-w-[200px] font-sans font-semibold text-[var(--color-text)]" :title="h.supplier_name || h.supplier">{{ h.supplier_name || h.supplier }}</td>
                    <td class="py-2 px-2 leading-none truncate max-w-[120px]" :title="h.name">{{ h.name }}</td>
                    <td class="py-2 px-2 leading-none whitespace-nowrap">{{ formatDateShort(h.date) }}</td>
                    <td class="py-2 px-2 text-right leading-none">{{ fmtQty(h.qty) }}</td>
                    <td class="py-2 pl-2 text-right leading-none font-bold text-[var(--color-success)]">{{ h.rate.toFixed(RATE_PRECISION) }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </main>

      <!-- Footer -->
      <footer class="border-t border-[var(--color-border)] bg-[var(--color-surface)] px-6 py-4">
        <div class="flex items-center justify-between">
          <div class="flex items-center gap-6">
            <label
              v-if="currentItemCode"
              class="flex items-center gap-2 rounded-full px-3 py-1 text-2xl font-bold"
              :class="selectedCompetitiveItem ? 'bg-[var(--color-highlight)]/20 text-[var(--color-highlight)]' : 'bg-[var(--color-surface-raised)] border border-[var(--color-border)] text-[var(--color-text-muted)]'"
              :title="overrideSources.includes('competitive') ? 'Competitive item percentages applied · saved to the Item on Save' : 'Competitive item (applied when Override is on) · saved to the Item on Save'"
            >
              <span>⚖️</span>
              <select
                v-model="selectedCompetitiveItem"
                data-testid="plu-competitive-item"
                @change="onCompetitiveItemChange"
                class="max-w-[320px] cursor-pointer rounded bg-transparent outline-none focus:bg-[var(--color-focus)] focus:text-[var(--color-text-on-focus)]"
              >
                <option value="" class="bg-[var(--color-surface)] text-[var(--color-text)]">No Competitive Item</option>
                <option v-for="c in competitiveItemOptions" :key="c" :value="c" class="bg-[var(--color-surface)] text-[var(--color-text)]">{{ c }}</option>
              </select>
              <span v-if="competitiveItemChanged" class="text-xl text-[var(--color-warning)]" title="Unsaved — saved with Save All (F8)">●</span>
            </label>
            <button
              v-if="currentItemCode"
              type="button"
              data-testid="plu-competitive-refresh"
              :disabled="competitiveLoading"
              class="flex items-center justify-center rounded-lg border border-[var(--color-border)] bg-[var(--color-surface-raised)] px-3 py-1.5 text-xl text-[var(--color-text-muted)] transition-all hover:text-[var(--color-text)] disabled:opacity-50 outline-none focus:bg-[var(--color-focus)] focus:text-[var(--color-text-on-focus)]"
              title="Refresh Competitive Items from the server"
              @click="refreshCompetitiveList"
            >
              <span :class="{ 'animate-spin': competitiveLoading }" class="inline-block">🔄</span>
            </button>
            <div class="text-sm text-[var(--color-text-muted)]">
              Total Price Lists: <span class="font-bold text-[var(--color-text)]">{{ prices.length }}</span>
              <span v-if="props.initialQty" class="ml-4">
                Qty: <span class="font-bold text-[var(--color-text)]">{{ fmtQty(props.initialQty) }} {{ props.initialUom }}</span>
              </span>
            </div>
            <div
              v-if="selectedBatchInfo"
              data-testid="plu-batch-details"
              class="flex items-center gap-4 rounded-lg bg-[var(--color-highlight)]/15 px-3 py-1 text-sm text-[var(--color-text-muted)]"
            >
              <span>
                Expiry:
                <span class="font-bold" :class="selectedBatchInfo.expired ? 'text-[var(--color-danger)]' : 'text-[var(--color-text)]'">
                  {{ selectedBatchInfo.expiry_date ? formatDateShort(selectedBatchInfo.expiry_date) : '—' }}{{ selectedBatchInfo.expired ? ' (expired)' : '' }}
                </span>
              </span>
              <span>Created: <span class="font-bold text-[var(--color-text)]">{{ selectedBatchInfo.created ? formatDateShort(selectedBatchInfo.created) : '—' }}</span></span>
              <span>Stock: <span class="font-bold text-[var(--color-text)]">{{ fmtQty(selectedBatchInfo.qty) }} {{ stockUom }}</span></span>
            </div>
          </div>
          <div class="flex gap-3">
            <button
              class="rounded-lg border border-[var(--color-border)] bg-[var(--color-surface-raised)] px-6 py-2 text-sm font-semibold text-[var(--color-text)] hover:bg-[var(--color-surface-raised)] outline-none focus:bg-[var(--color-focus)] focus:text-[var(--color-text-on-focus)] focus:border-[var(--color-focus)]"
              @click="isSubWindow ? emit('close') : router.push('/')"
            >
              Cancel
            </button>
            <button
              class="rounded-lg bg-[var(--color-info)] px-8 py-2 text-sm font-bold text-[var(--color-text-on-highlight)] shadow-lg transition-all hover:bg-[var(--color-info)] active:scale-95 outline-none focus:bg-[var(--color-focus)] focus:text-[var(--color-text-on-focus)] focus:ring-2 focus:ring-[var(--color-focus)]"
              @click="saveAll"
              :disabled="saving"
            >
              {{ saving ? 'Saving...' : 'Save All Changes (F8)' }}
            </button>
          </div>
        </div>
      </footer>
    <!-- Ephemeral Toast Message -->
    <div
      v-if="toast"
      class="fixed bottom-6 right-6 z-[250] flex items-center gap-3 rounded-lg px-4 py-3 shadow-lg transition-all duration-300 font-medium text-sm text-white"
      :class="toast.type === 'error' ? 'bg-[var(--color-error)] border border-red-500/30' : 'bg-[var(--color-success)] border border-green-500/30'"
    >
      <span class="text-base font-bold">{{ toast.type === 'success' ? '✓' : '✕' }}</span>
      <span>{{ toast.message }}</span>
      <button @click="toast = null" class="ml-2 hover:opacity-85 text-xs font-black">✕</button>
    </div>
    <BatchCreator
      v-if="showBatchCreator && currentItemCode"
      :show="showBatchCreator"
      :item-code="currentItemCode"
      :item-name="itemName"
      :supplier="props.supplier"
      :create-new-batch="batchItemInfo.create_new_batch"
      :has-expiry-date="batchItemInfo.has_expiry_date"
      :shelf-life-in-days="Number(batchItemInfo.shelf_life_in_days) || 0"
      :price-lists="mrpPriceLists"
      :mrp-mode="true"
      :mrp-price-list="mrpPriceLists[0] || 'MRP'"
      :initial-prices="creatorBlankMrp ? {} : newBatchPrices"
      :existing-ids="batchData.batches.map(b => b.batch_no)"
      layer-class="z-[230]"
      @created="onBatchCreated"
      @close="closeBatchCreator"
    />
    <Warning
      :show="!!convertPrompt"
      title="Make this a batch item?"
      :message="convertPrompt?.message || ''"
      cancelLabel="No (Esc)"
      confirmLabel="Convert"
      @confirm="convertToBatch"
      @close="convertPrompt = null"
    />
    <Warning
      :show="showPercentagePrompt"
      :title="hasFetchedPercentages ? 'Update % to Item Master?' : 'Save % to Item Master?'"
      :message="hasFetchedPercentages
        ? 'Markup percentages changed. Update them in the Item Master before saving prices?'
        : 'Markup percentages are not saved in the Item Master yet. Save them before saving prices?'"
      cancelLabel="No (Esc)"
      confirmLabel="Yes"
      extraLabel="Update %"
      @extra="editPercentages"
      @confirm="onPercentagePromptAnswer(true)"
      @close="onPercentagePromptAnswer(false)"
    />
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted, nextTick, watch, computed } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { frappeGet, frappePost, fetchBatchPrices, saveBatchPrices, fetchBatchConversionPreview, convertItemToBatch } from '../api.js'
import { useSubwindow } from '../services/shortcutManager'
import { useItemCache, patchItemInCache, updateItemPriceInCache } from '../services/itemCache.js'
import { useCompetitiveCache } from '../services/competitiveCache.js'
import { useCustomerHistory } from '../composables/useCustomerHistory.js'
import { getRulePriceLists } from '../composables/useDiscountRules.js'
import { serverToday } from '../services/serverTime'
import { canAccessTile } from '../composables/usePermission'
import Warning from '../components/Warning.vue'
import BatchCreator from '../components/BatchCreator.vue'
import { batchLabel, mrpBatchId } from '../utils/batch'

import { formatDMY } from '../utils/date'
import { fmtQty } from '../utils/qty.js'
const props = defineProps({
  isSubWindow: { type: Boolean, default: false },
  itemCode: { type: String, default: '' },
  selectedPriceList: { type: String, default: '' },
  initialFactor: { type: Number, default: 1 },
  initialRate: { type: Number, default: 0 },
  initialUom: { type: String, default: '' },
  initialQty: { type: Number, default: 0 },
  initialDiscount: { type: Number, default: 0 },
  taxRate: { type: Number, default: 0 },
  isInclusive: { type: Boolean, default: false },
  supplier: { type: String, default: '' },
  // Opened from a submitted bill: buying price lists are read-only
  lockBuying: { type: Boolean, default: false },
  // Viewer may not see purchase prices: buying lists and purchase history are masked and read-only
  hideBuying: { type: Boolean, default: false },
  // Use the item's competitive item percentages, then the supplier's, instead of the item's own
  overridePercentages: { type: Boolean, default: false },
  // New batches can be made here only when the caller allows it (Purchase Invoice)
  allowBatchCreate: { type: Boolean, default: false },
  // Batch to open on (batch items only); its prices replace the normal ones in the grid
  batchNo: { type: String, default: '' }
})

// batch-change: the batch picked or created here, so the caller can put it on its row
const emitRaw = defineEmits(['close', 'saved', 'batch-change'])
// Background guards come off before the caller gets close / saved, so it can put focus back on its own field
const emit = (event, ...args) => {
  if (event === 'close' || event === 'saved') removeBackgroundGuards()
  emitRaw(event, ...args)
}

// Price list rates are entered, calculated and shown to 3 decimals
const RATE_PRECISION = 3

if (props.isSubWindow) useSubwindow()

const router = useRouter()
const route = useRoute()

const prices = ref([])
const itemName = ref('')
const uoms = ref([])
const stockUom = ref('')
const factor = ref(props.initialFactor)
const loading = ref(false)
const saving = ref(false)
const savingPercentage = ref(false)
const hasFetchedPercentages = ref(false)
// Override sources ('competitive', 'supplier') whose percentages replaced the item's for this load
const overrideSources = ref([])
const overrideApplied = computed(() => overrideSources.value.length > 0)
// Competitive Item assigned to the loaded item, shown as a header badge
const competitiveItemName = ref('')
const showPercentagePrompt = ref(false)
const manualItemCode = ref('')
const activeRow = ref(0)
const inputRefs = ref({})
const hsnSac = ref('')
const taxRate = ref(0)

const toast = ref(null)

// Batch items: the picked batch's prices (per stock UOM) are shown and saved in the main grid.
// normalPrices is the grid as loaded without a batch; picking a batch rebuilds the grid from it.
const batchData = ref({ batches: [] })
const isBatchItem = ref(false)
// "+ New Batch…" in the dropdown opens the batch creator straight away, asking only the MRP
const showBatchCreator = ref(false)
const batchItemInfo = ref({}) // create_new_batch, has_expiry_date, shelf_life_in_days
const isMrp = name => (name || '').trim().toLowerCase() === 'mrp'
const mrpPriceLists = computed(() => prices.value.filter(p => p.selling && isMrp(p.price_list)).map(p => p.price_list))
const NEW_BATCH = '__new_batch__'
const selectedBatch = ref('')
// Footer details of the batch being shown
const selectedBatchInfo = computed(() => {
  const b = batchData.value.batches.find(x => x.batch_no === selectedBatch.value)
  if (!b) return null
  return { ...b, expired: !!b.expiry_date && b.expiry_date < serverToday() }
})
const normalPrices = ref([])

const cloneRows = rows => rows.map(p => ({ ...p, uom_rates: { ...p.uom_rates }, original_uom_rates: { ...p.original_uom_rates } }))
const round = v => Number((Number(v) || 0).toFixed(RATE_PRECISION))

// Grid for a batch: a batch price wins, else the normal stock UOM rate; other UOMs follow by factor
function batchRows(batch) {
  const enteredUom = uoms.value.find(u => u.uom === props.initialUom)
  return cloneRows(normalPrices.value).map((p, idx) => {
    const batchRate = Number(batch.prices?.[p.price_list]) || 0
    const orig = batchRate || Number(p.original_rate) || 0
    let cur = orig
    // Keep the rate the bill passed in for its price list
    if (!isLocked(idx) && p.price_list === props.selectedPriceList && props.initialRate && enteredUom?.conversion_factor) {
      cur = props.initialRate / enteredUom.conversion_factor
    }
    for (const u of uoms.value) {
      p.uom_rates[u.uom] = round(cur * u.conversion_factor)
      p.original_uom_rates[u.uom] = round(orig * u.conversion_factor)
    }
    p.rate = round(cur)
    p.original_rate = round(orig)
    p.has_batch_price = !!batchRate
    return p
  })
}

function onBatchChange(batchNo) {
  const batch = batchData.value.batches.find(b => b.batch_no === batchNo)
  // Markups typed so far carry over to the rebuilt grid
  const markups = Object.fromEntries(prices.value.map(p => [p.price_list, p.markup]))
  selectedBatch.value = batch ? batchNo : ''
  if (batch) emit('batch-change', batchNo)
  const rows = batch ? batchRows(batch) : cloneRows(normalPrices.value)
  for (const p of rows) if (p.price_list in markups) p.markup = markups[p.price_list]
  prices.value = rows
  focusFirstEditable()
}

// Fetch the item's batches with their prices, then show `pick` (default: the caller's batch).
// A batch item always shows a batch: without a valid pick, the newest one.
async function loadBatches(code, pick = props.batchNo) {
  try {
    const res = await fetchBatchPrices(code)
    if (currentItemCode.value !== code) return
    isBatchItem.value = !!res?.is_batch
    batchInfoLoaded.value = true
    batchData.value = { batches: res?.batches || [] }
    const batches = batchData.value.batches
    const show = batches.some(b => b.batch_no === pick) ? pick : batches[0]?.batch_no
    if (show) onBatchChange(show)
  } catch (e) {
    console.error('Failed to load batches:', e)
  }
}

function onBatchSelect(e) {
  if (e.target.value !== NEW_BATCH) return onBatchChange(e.target.value)
  e.target.value = selectedBatch.value // the select keeps showing the current batch
  openBatchCreator()
}

// The creator needs the item's batch settings (auto-numbering, expiry, shelf life)
// blankMrp: right after converting, the on-screen MRP is the opening batch's, so ask a fresh one
const creatorBlankMrp = ref(false)
async function openBatchCreator(blankMrp = false) {
  if (!props.allowBatchCreate) return
  creatorBlankMrp.value = blankMrp === true
  const code = currentItemCode.value
  try {
    const info = await frappeGet('ssplbilling.api.batch_api.get_item_batches', { item_code: code })
    if (currentItemCode.value !== code) return
    batchItemInfo.value = info || {}
    showBatchCreator.value = true
  } catch (e) {
    showToast('Could not open the batch creator: ' + (e.message || e), 'error')
  }
}

// A new batch starts with the MRP on screen (stock UOM)
const newBatchPrices = computed(() =>
  Object.fromEntries(prices.value.filter(p => isMrp(p.price_list) && Number(p.rate) > 0).map(p => [p.price_list, round(p.rate)]))
)

// ── Non-batch item: "Create Batch" converts it, then opens the creator for its first new batch ──
// Its current stock moves into an opening batch named after (and priced at) today's MRP, so that
// stock keeps its MRP when the new batch gets a different one.
const batchInfoLoaded = ref(false)
const converting = ref(false)
const convertPrompt = ref(null) // { message, openingId, mrpList, mrp }

async function askConvertToBatch() {
  const code = currentItemCode.value
  if (!code || converting.value || !props.allowBatchCreate) return
  let preview
  try {
    preview = await fetchBatchConversionPreview(code)
  } catch (e) {
    showToast('Could not check the item: ' + (e.message || e), 'error')
    return
  }
  if (preview?.blockers?.length) {
    showToast(`${code} cannot be made a batch item: ${preview.blockers.join('; ')}`, 'error')
    return
  }
  const mrpRow = prices.value.find(p => isMrp(p.price_list))
  const mrp = round(mrpRow?.original_rate)
  const openingId = mrpBatchId(mrp, '', code) || preview.default_batch_id
  const lines = [`${code} becomes a batch item (new batch on every purchase).`]
  if (preview.total_qty > 0) {
    lines.push(`Current stock ${fmtQty(preview.total_qty)} ${preview.stock_uom} moves into batch ${batchLabel(openingId, code)}${mrp ? ` at MRP ${mrp}` : ''}.`)
    lines.push('Posts a Stock Reconciliation and a Material Receipt dated today.')
  }
  if (preview.negative_qty) lines.push(`Negative stock (${fmtQty(preview.negative_qty)}) is set to 0.`)
  if (preview.drafts?.length) lines.push(`${preview.drafts.length} draft(s) with this item will need a batch.`)
  convertPrompt.value = { message: lines.join(' '), openingId, mrpList: mrpRow?.price_list, mrp }
}

async function convertToBatch() {
  const c = convertPrompt.value
  const code = currentItemCode.value
  convertPrompt.value = null
  if (!c || !code || converting.value) return
  converting.value = true
  try {
    const result = await convertItemToBatch(code, c.openingId, true, '')
    // The opening batch keeps today's MRP even if the item's normal MRP changes later
    if (result?.batch_id && c.mrpList && c.mrp > 0) {
      try {
        await saveBatchPrices(code, [{ batch_no: result.batch_id, price_list: c.mrpList, rate: c.mrp }])
      } catch {
        showToast(`MRP not saved on batch ${result.batch_id}; set it here`, 'error')
      }
    }
    const cached = lookupItemInCache(code)
    if (cached && cached.item_code === code) patchItemInCache(code, { ...cached, has_batch_no: 1, create_new_batch: 1 })
    await loadBatches(code, '')
    showToast(`${code} is now a batch item`, 'success')
    await openBatchCreator(true)
  } catch (e) {
    showToast('Could not convert to a batch item: ' + (e.message || e), 'error')
  } finally {
    converting.value = false
  }
}

async function onBatchCreated(batch) {
  showBatchCreator.value = false
  await loadBatches(currentItemCode.value, batch?.batch_no)
}

function closeBatchCreator() {
  showBatchCreator.value = false
  focusFirstEditable()
}

// First editable rate on the stock UOM row, the one batch prices are typed in
function focusFirstEditable() {
  const stockIdx = Math.max(uoms.value.findIndex(u => u.uom === stockUom.value), 0)
  const col = editableFrom(0, stockIdx)
  if (col !== -1) focusInput(`rate-${col}-${stockIdx}`)
}

const { lookupItemInCache, discountRules } = useItemCache()
const { competitiveItems, loading: competitiveLoading, lookupCompetitiveItem, refreshCompetitiveCache } = useCompetitiveCache()

// Competitive Item picked in the header; saved to the Item's custom_competitive_item on Save All
const selectedCompetitiveItem = ref('')
const competitiveItemChanged = computed(() => selectedCompetitiveItem.value !== competitiveItemName.value)
// Picking a Competitive Item puts its price list percentages into the Calc row; price lists it
// does not cover (or clearing the picker) fall back to the markup the window loaded without it
async function onCompetitiveItemChange() {
  const name = selectedCompetitiveItem.value
  const percentages = await competitivePercentages(name)
  if (selectedCompetitiveItem.value !== name) return // picked again while loading
  const sources = new Set()
  for (const p of prices.value) {
    const comp = percentages.find(cp => cp.pricelist === p.price_list)
    if (comp) {
      p.markup = parseFloat(comp.percentage) || 0
      sources.add('competitive')
    } else {
      p.markup = p._base_markup ?? p.markup
      if (p._base_source) sources.add(p._base_source)
    }
  }
  overrideSources.value = ['competitive', 'supplier'].filter(s => sources.has(s))
  if (name && !sources.has('competitive')) showToast(`${name} has no percentages for these price lists`, 'error')
}

// Refetch every Competitive Item, store it in the local (IndexedDB) snapshot and refresh the dropdown
async function refreshCompetitiveList() {
  if (competitiveLoading.value) return
  const list = await refreshCompetitiveCache()
  showToast(`Competitive Items refreshed (${(list || []).length})`, 'success')
}
// Keep the item's current competitive item selectable even before the cache lists it
const competitiveItemOptions = computed(() => {
  const names = (competitiveItems.value || []).map(c => c.name)
  const current = competitiveItemName.value
  if (current && !names.includes(current)) names.unshift(current)
  return names
})

// Competitive Item name for an item: from the item cache, else from the server
async function resolveCompetitiveItemName(code, cached) {
  if (cached && 'custom_competitive_item' in cached) return cached.custom_competitive_item || ''
  try {
    const res = await frappeGet('frappe.client.get_value', {
      doctype: 'Item', filters: code, fieldname: 'custom_competitive_item',
    })
    return res?.custom_competitive_item || ''
  } catch {
    return ''
  }
}

// Competitive Item percentages from the IndexedDB cache, refreshing it once when the record is missing
async function competitivePercentages(name) {
  if (!name) return []
  let rec = lookupCompetitiveItem(name)
  if (!rec) {
    await refreshCompetitiveCache()
    rec = lookupCompetitiveItem(name)
  }
  return rec?.pricelist_percentages || []
}
const loadedItemCode = ref('')
const loadedPercentages = ref([])
const currentItemCode = computed(() => props.itemCode || loadedItemCode.value)

const cachedItem = computed(() => {
  if (!currentItemCode.value) return null
  return lookupItemInCache(currentItemCode.value)
})

// Enabled, in-date Discount Rules that cover this item, across every price list
const itemDiscountRules = computed(() => {
  const itemCode = currentItemCode.value
  if (!itemCode || !discountRules.value?.length) return []
  const code = itemCode.toLowerCase()
  const today = serverToday()
  return discountRules.value.filter(rule => {
    if (!rule.enabled) return false
    if (rule.start_date && today < rule.start_date) return false
    if (rule.end_date && today > rule.end_date) return false
    if (rule.discount_type === 'X to Y product discount') {
      return (rule.x_to_y_table || []).some(i => (i.item_code || '').toLowerCase() === code)
    }
    if (rule.applies_to === 'Item Code') {
      return (rule.items || []).some(i => (i.item_code || '').toLowerCase() === code)
    }
    if (rule.applies_to === 'Product Group') {
      const group = cachedItem.value?.item_group
      return !!(group && rule.product_group && group.toLowerCase() === rule.product_group.toLowerCase())
    }
    return false
  })
})

function describeRule(rule) {
  const tiers = rule.custom_logic_rows || []
  if (rule.discount_type === 'Percentage Discount') {
    return tiers.length
      ? tiers.map(t => `${t.min_quantity}+ → ${t.percentage || 0}% off`).join(' · ')
      : `${rule.percentage_discount || 0}% off (Min Qty: ${rule.min_quantity || 0})`
  }
  if (rule.discount_type === 'Product Discount') {
    return `Buy ${rule.min_quantity} Get ${rule.free_quantity} Free`
  }
  if (rule.discount_type === 'X to Y product discount') {
    const code = (currentItemCode.value || '').toLowerCase()
    const row = (rule.x_to_y_table || []).find(r => (r.item_code || '').toLowerCase() === code)
    return row
      ? `Buy ${row.min_quantity || 1} → ${row.free_item_quantity || 1} × ${row.free_item_name || row.free_item_code} @ ${row.free_item_price || 0}`
      : 'X to Y Offer'
  }
  if (rule.discount_type === 'Custom Logic' && rule.custom_logic_type === 'Product') {
    return tiers.map(t => `${t.min_quantity} + ${t.nos} free`).join(' · ') || 'Tiered offer'
  }
  if (rule.discount_type === 'Custom Logic' && rule.custom_logic_type === 'Percentage') {
    return tiers.map(t => `${t.min_quantity}+ → ${t.percentage || 0}% off`).join(' · ') || 'Tiered discount'
  }
  return ''
}

// Short offer summary for the header badge, e.g. "10+1", "50+:5% · 100+:8%"
function crispRule(rule) {
  const tiers = rule.custom_logic_rows || []
  const pctTiers = () => tiers.map(t => `${t.min_quantity}+:${t.percentage || 0}%`).join(' · ')
  if (rule.discount_type === 'Percentage Discount') {
    return tiers.length ? pctTiers() : `${rule.min_quantity || 0}+:${rule.percentage_discount || 0}%`
  }
  if (rule.discount_type === 'Product Discount') return `${rule.min_quantity}+${rule.free_quantity}`
  if (rule.discount_type === 'X to Y product discount') {
    const code = (currentItemCode.value || '').toLowerCase()
    const row = (rule.x_to_y_table || []).find(r => (r.item_code || '').toLowerCase() === code)
    return row ? `${row.min_quantity || 1} → ${row.free_item_quantity || 1}× ${row.free_item_name || row.free_item_code}` : ''
  }
  if (rule.discount_type === 'Custom Logic' && rule.custom_logic_type === 'Product') {
    return tiers.map(t => `${t.min_quantity}+${t.nos}`).join(' · ')
  }
  if (rule.discount_type === 'Custom Logic' && rule.custom_logic_type === 'Percentage') return pctTiers()
  return ''
}

// Hover text: offer, price lists and validity of a rule
function ruleTooltip(rule) {
  const lists = getRulePriceLists(rule)
  const lines = [rule.discount_type, describeRule(rule), `Price Lists: ${lists.length ? lists.join(', ') : 'All'}`]
  if (rule.start_date || rule.end_date) {
    lines.push(`Valid: ${rule.start_date ? formatDateShort(rule.start_date) : '…'} → ${rule.end_date ? formatDateShort(rule.end_date) : '…'}`)
  }
  return lines.filter(Boolean).join('\n')
}

const {
  fetchSupplierPurchaseHistory,
  getSupplierItemHistoryFromCache,
  fetchOtherSuppliersItemHistory,
  otherSuppliersItemHistory,
  historyLoading,
  otherSuppliersHistoryLoading
} = useCustomerHistory()

const sameSupplierHistory = computed(() => {
  if (!currentItemCode.value) return []
  return getSupplierItemHistoryFromCache(currentItemCode.value)
})

function formatDateShort(dateStr) {
  return formatDMY(dateStr, '-')
}

function showToast(message, type = 'success') {
  toast.value = { message, type }
  setTimeout(() => {
    if (toast.value && toast.value.message === message) {
      toast.value = null
    }
  }, 3000)
}

function isLocked(idx) {
  return (props.lockBuying || props.hideBuying) && !!prices.value[idx]?.buying
}

function isHidden(idx) {
  return props.hideBuying && !!prices.value[idx]?.buying
}

// UOM whose buying price is typed in; other UOMs on buying lists follow it by factor
const buyingUom = computed(() =>
  uoms.value.some(u => u.uom === props.initialUom) ? props.initialUom : stockUom.value
)

// UOM typed in for a list: batch prices are per stock UOM, buying lists follow the bill's UOM
const leadUom = computed(() => (selectedBatch.value ? stockUom.value : buyingUom.value))

function isDerived(idx, uom) {
  return (!!selectedBatch.value || !!prices.value[idx]?.buying) && uom !== leadUom.value
}

function isCellLocked(idx, uidx) {
  return isLocked(idx) || isDerived(idx, uoms.value[uidx]?.uom)
}

// Nearest editable price list column at or after idx for UOM row uidx, or -1 if none
function editableFrom(idx, uidx = 0) {
  for (let i = idx; i < prices.value.length; i++) if (!isCellLocked(i, uidx)) return i
  return -1
}

// Recompute non-entered UOM rates from the entered UOM rate × conversion factor
function deriveFromLeadUom(p) {
  const entered = uoms.value.find(u => u.uom === leadUom.value)
  if (!entered || !entered.conversion_factor) return
  const perStock = (Number(p.uom_rates[entered.uom]) || 0) / entered.conversion_factor
  for (const u of uoms.value) {
    if (u.uom === entered.uom) continue
    const derived = Number((perStock * u.conversion_factor).toFixed(RATE_PRECISION))
    if (p.uom_rates[u.uom] !== derived) p.uom_rates[u.uom] = derived
  }
}

const calculatedRatesByUom = computed(() => {
  const result = {}
  if (!uoms.value.length || !prices.value.length) return result

  // 1. Determine the purchase rate for the stock UOM first to use as a base
  let stockPurchaseRate = 0
  const initialUomData = uoms.value.find(u => u.uom === props.initialUom)
  if (initialUomData && props.initialRate) {
    stockPurchaseRate = props.initialRate / initialUomData.conversion_factor
  }

  for (const u of uoms.value) {
    const rates = []
    // Base rate for this UOM is the first price list's rate for this UOM
    let firstRate = prices.value[0]?.uom_rates[u.uom] || 0
    
    // If we have an entered purchase rate, derive this UOM's landing cost
    if (stockPurchaseRate > 0) {
      const uomPurchaseRate = stockPurchaseRate * u.conversion_factor
      const netRate = uomPurchaseRate * (1 - props.initialDiscount / 100)
      if (!props.isInclusive) {
        firstRate = netRate * (1 + props.taxRate / 100)
      } else {
        firstRate = netRate
      }
    }
    
    rates.push(firstRate)
    
    for (let i = 1; i < prices.value.length; i++) {
      const prev = rates[i - 1]
      const markup = prices.value[i]?.markup || 0
      rates.push(prev * (1 + markup / 100))
    }
    result[u.uom] = rates
  }
  return result
})

// Net (pre-tax) landing rate per UOM, only when tax is added on top of it
const buyingNetByUom = computed(() => {
  const result = {}
  const initialUomData = uoms.value.find(u => u.uom === props.initialUom)
  if (props.isInclusive || !props.taxRate || !initialUomData || !props.initialRate) return result
  const stockPurchaseRate = props.initialRate / initialUomData.conversion_factor
  for (const u of uoms.value) {
    result[u.uom] = stockPurchaseRate * u.conversion_factor * (1 - props.initialDiscount / 100)
  }
  return result
})

watch(() => props.initialFactor, (val) => {
  factor.value = val
})

watch(() => props.itemCode, (newVal) => {
  if (newVal) {
    loadPrices(newVal)
    manualItemCode.value = newVal
  }
})

watch(() => prices.value, (newPrices) => {
  if (!newPrices || !stockUom.value) return

  // 0. Buying lists (every list for a batch): only the lead UOM is typed, the rest follow by factor
  newPrices.forEach((p, idx) => {
    if ((p.buying || selectedBatch.value) && !isLocked(idx)) deriveFromLeadUom(p)
  })

  // 1. Sync base rate with stock UOM proposed rate
  newPrices.forEach(p => {
    const stockRate = p.uom_rates[stockUom.value]
    if (stockRate !== undefined && p.rate !== stockRate) {
      p.rate = stockRate
    }
  })

  // 2. Persist markups to local storage (supplier override values are not the item's own)
  if (overrideApplied.value) return
  try {
    const savedMarkups = JSON.parse(localStorage.getItem('sspl_pricelist_markups') || '{}')
    let hasChanged = false
    newPrices.forEach(p => {
      if (p.price_list) {
        const fetched = loadedPercentages.value.find(fp => fp.pricelist === p.price_list)
        if (!fetched) {
          if (savedMarkups[p.price_list] !== p.markup) {
            savedMarkups[p.price_list] = p.markup
            hasChanged = true
          }
        }
      }
    })
    if (hasChanged) {
      localStorage.setItem('sspl_pricelist_markups', JSON.stringify(savedMarkups))
    }
  } catch (err) {
    console.error('Failed to save markups to localStorage:', err)
  }
}, { deep: true })

async function loadPrices(code) {
  if (!code) return
  loading.value = true
  try {
    if (props.supplier) {
      fetchSupplierPurchaseHistory(props.supplier)
    }
    fetchOtherSuppliersItemHistory(code, props.supplier)

    const cached = lookupItemInCache(code)
    let data
    if (cached) {
      console.log('[PriceListUpdate] loading prices from cache for:', code)
      const localPriceLists = JSON.parse(localStorage.getItem('wb-pricelist') || '[]')
      if (!localPriceLists.length) {
        localPriceLists.push('Standard Selling', 'Standard Buying')
      }
      const uomsList = [
        { uom: cached.uom, conversion_factor: 1.0 },
        ...(cached.uoms || []).filter(u => u.uom !== cached.uom)
      ]
      const pricesList = localPriceLists.map(plName => {
        const basePriceEntry = (cached.price_lists || []).find(pl => pl.name === plName)
        const baseRate = basePriceEntry ? parseFloat(basePriceEntry.rate || 0) : 0.0
        
        const uomRatesMap = {}
        for (const u of uomsList) {
          const cachedUomPl = cached.uom_price_lists?.[plName]
          // Stock UOM falls back to the base rate when the per-UOM cache has no
          // entry — otherwise the row shows 0 and gets flagged as a changed price
          const fallbackRate = u.uom === cached.uom ? baseRate : 0.0
          const uomRate = cachedUomPl?.[u.uom] !== undefined ? parseFloat(cachedUomPl[u.uom] || 0) : fallbackRate
          uomRatesMap[u.uom] = uomRate
        }
        
        return {
          price_list: plName,
          buying: plName.toLowerCase().includes('buying'),
          selling: plName.toLowerCase().includes('selling'),
          rate: baseRate,
          uom_rates: uomRatesMap,
          exists: baseRate > 0 || Object.values(uomRatesMap).some(r => r > 0),
          item_price_name: null
        }
      })
      data = {
        prices: pricesList,
        uoms: uomsList,
        stock_uom: cached.uom,
        item_name: cached.item_name,
        pricelist_percentages: cached.pricelist_percentages || [],
        hsn_sac: cached.hsn_sac || '',
        tax_rate: cached.tax_rate || 0
      }
    } else {
      console.log('[PriceListUpdate] loading prices from server for:', code)
      data = await frappeGet('ssplbilling.api.pricelist_api.get_item_prices', { item_code: code })
    }

    loadedItemCode.value = code
    itemName.value = data.item_name || ''
    stockUom.value = data.stock_uom || ''
    hsnSac.value = data.hsn_sac || ''
    taxRate.value = data.tax_rate || 0

    // Ensure stock UOM is always first and there are no duplicate UOM rows
    const rawUoms = data.uoms || []
    const normalizedUoms = []
    if (stockUom.value) {
      const stockUomEntry = rawUoms.find(u => u.uom === stockUom.value)
      normalizedUoms.push({
        uom: stockUom.value,
        conversion_factor: stockUomEntry ? stockUomEntry.conversion_factor : 1.0
      })
    }
    for (const u of rawUoms) {
      if (u.uom !== stockUom.value && !normalizedUoms.some(nu => nu.uom === u.uom)) {
        normalizedUoms.push(u)
      }
    }
    // The UOM entered on the bill always leads, ahead of the stock UOM
    const enteredIdx = normalizedUoms.findIndex(u => u.uom === props.initialUom)
    if (enteredIdx > 0) normalizedUoms.unshift(...normalizedUoms.splice(enteredIdx, 1))
    uoms.value = normalizedUoms

    hasFetchedPercentages.value = !!(data.pricelist_percentages && data.pricelist_percentages.length > 0)
    loadedPercentages.value = data.pricelist_percentages || []


    const savedMarkups = JSON.parse(localStorage.getItem('sspl_pricelist_markups') || '{}')

    competitiveItemName.value = await resolveCompetitiveItemName(code, cached)
    selectedCompetitiveItem.value = competitiveItemName.value

    let competitive = []
    let supplierPercentages = []
    if (props.overridePercentages) {
      competitive = await competitivePercentages(competitiveItemName.value)
      if (props.supplier) {
        try {
          supplierPercentages = await frappeGet('ssplbilling.api.supplier_creator_api.get_supplier_pricelist_percentages', { supplier: props.supplier }) || []
        } catch (e) {
          showToast('Failed to load supplier percentages: ' + e.message, 'error')
        }
      }
    }
    const sources = new Set()

    prices.value = (data.prices || []).map((p, idx, arr) => {
      let markup = 0

      // 0. Override: competitive item first, then supplier, both win over the item's own
      const comp = competitive.find(cp => cp.pricelist === p.price_list)
      const sup = supplierPercentages.find(sp => sp.pricelist === p.price_list)
      // 1. Prioritize fetched markup from child table in item master
      const fetched = (data.pricelist_percentages || []).find(fp => fp.pricelist === p.price_list)
      if (sup) {
        markup = parseFloat(sup.percentage) || 0
        sources.add('supplier')
      }
      else if (fetched) {
        markup = parseFloat(fetched.percentage) || 0
      }
      // 2. Fallback to saved markup from local storage if it exists
      else if (savedMarkups[p.price_list] !== undefined) {
        markup = savedMarkups[p.price_list]
      }
      // 3. Fallback to calculating markup from existing rates
      else if (idx > 0) {
        const prevRate = arr[idx - 1].rate || 1
        markup = Number(((p.rate / prevRate - 1) * 100).toFixed(2))
      }
      
      // Align base rate with the stock UOM rate before snapshotting originals —
      // the deep watcher syncs them anyway, and a mismatch at load time would
      // mark every price list as changed even when the user typed nothing
      const stockRate = (p.uom_rates || {})[stockUom.value]
      const rate = stockRate !== undefined ? stockRate : p.rate
      // Markup without the competitive item, restored when the picker is cleared or changed
      const baseMarkup = markup
      const baseSource = sup ? 'supplier' : ''
      if (comp) {
        markup = parseFloat(comp.percentage) || 0
        sources.add('competitive')
      }
      const res = {
        ...p,
        rate,
        markup,
        _base_markup: baseMarkup,
        _base_source: baseSource,
        original_rate: rate,
        original_uom_rates: { ...(p.uom_rates || {}) },
      }

      // Apply initial rate from props if provided for this price list and UOM
      if (!(props.lockBuying && res.buying) && props.selectedPriceList && p.price_list === props.selectedPriceList && props.initialRate && props.initialUom) {
        const initialRate = Number(props.initialRate.toFixed(RATE_PRECISION))
        res.uom_rates[props.initialUom] = initialRate
        if (props.initialUom === stockUom.value) {
          res.rate = initialRate
        }
      }
      return res
    })
    // Set before the watcher's next flush so override markups are never persisted as the item's
    overrideSources.value = ['competitive', 'supplier'].filter(s => sources.has(s))
    normalPrices.value = cloneRows(prices.value)
    batchData.value = { batches: [] }
    isBatchItem.value = false
    batchInfoLoaded.value = false
    selectedBatch.value = ''
    loadBatches(code)

    // Set active row to selected price list if exists
    activeRow.value = 0 // In transposed, activeRow is UOM index
    let startPlIdx = 0
    if (props.selectedPriceList) {
      const idx = prices.value.findIndex(p => p.price_list === props.selectedPriceList)
      if (idx !== -1) startPlIdx = idx
    }

    nextTick(() => {
      // Buying rates arrive already filled from the purchase item table, so start
      // on the price list right after the buying one; otherwise start at the top
      let focusPlIdx = 0
      if (prices.value[startPlIdx]?.buying && startPlIdx + 1 < prices.value.length) {
        focusPlIdx = startPlIdx + 1
      }
      const editable = editableFrom(focusPlIdx)
      if (editable !== -1) focusPlIdx = editable
      focusInput(`rate-${focusPlIdx}-0`)
    })
  } catch (e) {
    showToast('Failed to load prices: ' + e.message, 'error')
  } finally {
    loading.value = false
  }
}

function applyCalc(p, idx) {
  p.rate = (calculatedRatesByUom.value[stockUom.value] || [])[idx] || 0
  for (const u of uoms.value) {
    p.uom_rates[u.uom] = Number(((calculatedRatesByUom.value[u.uom] || [])[idx] || 0).toFixed(RATE_PRECISION))
  }
}

// True when any markup differs from what was last saved to the Item Master
function percentagesChanged() {
  return prices.value.some(p => {
    const saved = loadedPercentages.value.find(fp => fp.pricelist === p.price_list)
    if (!saved) return true
    const savedVal = parseFloat(saved.percentage) || 0
    return Number((Number(p.markup) || 0).toFixed(4)) !== Number(savedVal.toFixed(4))
  })
}

function saveAll() {
  if (!currentItemCode.value || saving.value || showPercentagePrompt.value) return
  // Never saved: always ask. Already saved: ask only if a markup changed.
  // Override: markups are the supplier's, so never offer to write them to the Item Master.
  if (!overrideApplied.value && (!hasFetchedPercentages.value || percentagesChanged())) {
    showPercentagePrompt.value = true
    return
  }
  savePrices()
}

async function onPercentagePromptAnswer(confirmed) {
  showPercentagePrompt.value = false
  if (confirmed) {
    const ok = await savePercentageToItemMaster()
    if (!ok) return
  }
  savePrices()
}

// Close the prompt without saving and jump to the first editable % input
function editPercentages() {
  showPercentagePrompt.value = false
  focusInput(inputRefs.value['calc-1'] ? 'calc-1' : 'calc-0')
}

async function savePrices() {
  const code = currentItemCode.value
  if (!code) return

  if (selectedBatch.value) return saveBatch(code)

  // Only update prices that have changed (base rate or any uom rate)
  const changedPrices = prices.value.filter((p, idx) => {
    if (isLocked(idx)) return false
    if (p.rate !== p.original_rate) return true
    for (const u of uoms.value) {
      if ((p.uom_rates[u.uom] ?? 0) !== (p.original_uom_rates[u.uom] ?? 0)) return true
    }
    return false
  })
  const factorChanged = factor.value !== props.initialFactor
  const competitiveChanged = competitiveItemChanged.value

  if (!changedPrices.length && !factorChanged && !competitiveChanged) {
    if (props.isSubWindow) emit('close')
    return
  }

  saving.value = true
  try {
    if (competitiveChanged) {
      await saveCompetitiveItem(code)
    }
    if (changedPrices.length) {
      await frappePost('ssplbilling.api.pricelist_api.update_multiple_prices', {
        item_code: code,
        prices: JSON.stringify(changedPrices)
      })
      // This window reads rates from the item cache, so patch it now rather than wait on the socket
      for (const p of changedPrices) {
        updateItemPriceInCache(code, p.price_list, p.rate, '')
        for (const [uom, rate] of Object.entries(p.uom_rates || {})) {
          updateItemPriceInCache(code, p.price_list, rate, uom)
        }
      }
      window.dispatchEvent(new CustomEvent('wb-item-cache-updated'))
    }

    // Emit back all relevant data
    emit('saved', {
      changedPrices,
      factor: factor.value,
      factorChanged,
      competitiveItem: competitiveChanged ? competitiveItemName.value : undefined
    })

    if (props.isSubWindow) emit('close')
    else {
      showToast('Prices updated successfully', 'success')
      markSaved()
    }
  } catch (e) {
    showToast('Update failed: ' + e.message, 'error')
  } finally {
    saving.value = false
  }
}

// After an in-page save the grid's current rates become the new originals
function markSaved() {
  for (const p of prices.value) {
    p.original_rate = p.rate
    p.original_uom_rates = { ...p.uom_rates }
  }
  if (!selectedBatch.value) normalPrices.value = cloneRows(prices.value)
}

// Batch mode: each changed list's stock UOM rate becomes that batch's price (0 removes it)
async function saveBatch(code) {
  const batchNo = selectedBatch.value
  const rows = prices.value
    .filter((p, idx) => !isLocked(idx) && round(p.rate) !== round(p.original_rate))
    .map(p => ({ batch_no: batchNo, price_list: p.price_list, rate: round(p.rate) }))
  const competitiveChanged = competitiveItemChanged.value
  if (!rows.length && !competitiveChanged) {
    if (props.isSubWindow) emit('close')
    return
  }
  if (rows.some(r => r.rate < 0)) {
    showToast('Prices cannot be negative.', 'error')
    return
  }
  saving.value = true
  try {
    if (competitiveChanged) await saveCompetitiveItem(code)
    if (rows.length) {
      await saveBatchPrices(code, rows)
      const batch = batchData.value.batches.find(b => b.batch_no === batchNo)
      if (batch) {
        batch.prices = { ...(batch.prices || {}) }
        for (const r of rows) {
          if (r.rate) batch.prices[r.price_list] = r.rate
          else delete batch.prices[r.price_list]
        }
      }
    }
    // Normal prices did not change, so changedPrices stays empty for the caller
    emit('saved', {
      changedPrices: [],
      batchNo,
      batchPrices: rows,
      factor: factor.value,
      factorChanged: false,
      competitiveItem: competitiveChanged ? competitiveItemName.value : undefined
    })
    if (props.isSubWindow) emit('close')
    else {
      showToast(`Batch ${batchNo} prices updated`, 'success')
      onBatchChange(batchNo)
    }
  } catch (e) {
    showToast('Update failed: ' + e.message, 'error')
  } finally {
    saving.value = false
  }
}

// Write the header's Competitive Item to the Item and mirror it into the local item cache,
// so the next open (and the override percentages) see it without waiting for the item sync
async function saveCompetitiveItem(code) {
  const saved = await frappePost('ssplbilling.api.pricelist_api.set_item_competitive_item', {
    item_code: code,
    competitive_item: selectedCompetitiveItem.value || ''
  })
  competitiveItemName.value = saved || ''
  selectedCompetitiveItem.value = competitiveItemName.value
  const cached = lookupItemInCache(code)
  if (cached && cached.item_code === code) {
    patchItemInCache(code, { ...cached, custom_competitive_item: competitiveItemName.value })
  }
}

async function savePercentageToItemMaster() {
  const code = currentItemCode.value
  if (!code) {
    showToast('Item code is required.', 'error')
    return false
  }

  const percentages = prices.value.map(p => ({
    pricelist: p.price_list,
    percentage: p.markup !== undefined && p.markup !== null ? String(p.markup) : '0'
  }))

  savingPercentage.value = true
  try {
    await frappePost('ssplbilling.api.pricelist_api.save_item_pricelist_percentages', {
      item_code: code,
      percentages: JSON.stringify(percentages)
    })
    // Track what is now saved so later saves only prompt on further changes
    loadedPercentages.value = percentages
    hasFetchedPercentages.value = true
    showToast('Percentages saved to Item Master successfully.', 'success')
    return true
  } catch (e) {
    console.error('Failed to save percentages:', e)
    showToast('Failed to save percentages: ' + (e.message || e), 'error')
    return false
  } finally {
    savingPercentage.value = false
  }
}

function onCalcEnter(idx) {
  const nextIdx = editableFrom(idx + 1)
  if (nextIdx !== -1) {
    focusInput(`calc-${nextIdx}`)
  } else {
    focusInput(`rate-${Math.max(editableFrom(0), 0)}-0`)
  }
}

function onRateEnter(idx, uidx) {
  activeRow.value = uidx
  // Move right across Price List columns first
  const nextIdx = editableFrom(idx + 1, uidx)
  if (nextIdx !== -1) {
    focusInput(`rate-${nextIdx}-${uidx}`)
    return
  }
  // Last PL column: go to next UOM row
  goToNextRow(uidx)
}

function goToNextRow(uidx) {
  for (let next = uidx + 1; next < uoms.value.length; next++) {
    const col = editableFrom(0, next)
    if (col === -1) continue
    activeRow.value = next
    focusInput(`rate-${col}-${next}`)
    return
  }
  saveAll()
}

function moveVertical(uidx, dir, idx) {
  for (let next = uidx + dir; next >= 0 && next < uoms.value.length; next += dir) {
    if (isCellLocked(idx, next)) continue
    activeRow.value = next
    focusInput(`rate-${idx}-${next}`)
    return
  }
}

function focusInput(key) {
  nextTick(() => {
    const el = inputRefs.value[key]
    if (el) {
      el.focus()
      el.select()
    }
  })
}

const handleGlobalKeydown = (e) => {
  // Warning dialogs and batch creator own the keyboard while open
  if (showPercentagePrompt.value || showBatchCreator.value || convertPrompt.value) {
    e.stopPropagation()
    return
  }
  if (e.key === 'F8') {
    e.preventDefault()
    e.stopPropagation()
    saveAll()
  } else if (e.key === 'Escape') {
    e.preventDefault()
    e.stopPropagation()
    if (props.isSubWindow) emit('close')
    else router.push('/')
  } else if (e.key === 'PageUp') {
    e.preventDefault()
    e.stopPropagation()
    // Focus the first editable Calc input (idx 1 since idx 0 is usually buying/base)
    // If only one PL exists or we want the very first possible calc input:
    if (inputRefs.value['calc-1']) {
      focusInput('calc-1')
    } else {
      focusInput('calc-0')
    }
  } else {
    // Disable all other global shortcuts by stopping propagation
    // This prevents parent containers/window listeners from catching common keys (F1, F2, etc.)
    e.stopPropagation()
  }
}

// ── Subwindow: the page underneath ignores clicks, keys and focus while this is open ──
const rootEl = ref(null)
const OVERLAY_Z = 210 // z-index of this overlay (root div)
let lastFocused = null

// Inside a layer opened on top of this one (error window, command line, calculator)
function isAboveLayer(el) {
  for (let n = el; n && n !== document.body; n = n.parentElement) {
    if (n.contains(rootEl.value)) return false
    const s = getComputedStyle(n)
    if (s.position === 'fixed' && Number(s.zIndex) > OVERLAY_Z) return true
  }
  return false
}

function isBackground(target) {
  const root = rootEl.value
  if (!root || !(target instanceof Node) || root.contains(target)) return false
  return !(target instanceof Element && isAboveLayer(target))
}

function restoreFocus() {
  const root = rootEl.value
  if (!root) return
  const el = lastFocused && root.contains(lastFocused)
    ? lastFocused
    : root.querySelector('input:not([disabled]):not([readonly]), button:not([disabled])')
  el?.focus()
}

function guardFocus(e) {
  if (rootEl.value?.contains(e.target)) { lastFocused = e.target; return }
  if (!isBackground(e.target)) return
  e.stopImmediatePropagation()
  restoreFocus()
}

// Mouse events and keyup / keypress: dropped outright
function guardPointer(e) {
  if (!isBackground(e.target)) return
  e.preventDefault()
  e.stopImmediatePropagation()
}

// Keys aimed at the page underneath (focus left there, or on body) are swallowed;
// this window's own keys (Esc, F8, PageUp) still work
function guardKey(e) {
  if (!isBackground(e.target)) return
  restoreFocus()
  handleGlobalKeydown(e)
  e.preventDefault()
  e.stopImmediatePropagation()
}

const GUARDS = [
  ['keydown', guardKey], ['keyup', guardPointer], ['keypress', guardPointer], ['focusin', guardFocus],
  ['pointerdown', guardPointer], ['mousedown', guardPointer], ['mouseup', guardPointer],
  ['click', guardPointer], ['dblclick', guardPointer], ['auxclick', guardPointer], ['contextmenu', guardPointer]
]

function addBackgroundGuards() {
  GUARDS.forEach(([type, fn]) => window.addEventListener(type, fn, true))
  if (isBackground(document.activeElement)) document.activeElement.blur?.()
}

function removeBackgroundGuards() {
  GUARDS.forEach(([type, fn]) => window.removeEventListener(type, fn, true))
}

onMounted(() => {
  if (!canAccessTile('pricelist-update')) {
    if (props.isSubWindow) {
      emit('close')
    } else {
      router.push('/')
    }
    return
  }

  if (!competitiveItems.value.length) refreshCompetitiveCache()
  const code = props.itemCode || route.query.item_code
  if (code) {
    loadPrices(code)
    manualItemCode.value = code
  }
  window.addEventListener('keydown', handleGlobalKeydown)
  if (props.isSubWindow) addBackgroundGuards()
})

onUnmounted(() => {
  window.removeEventListener('keydown', handleGlobalKeydown)
  removeBackgroundGuards()
})
</script>
