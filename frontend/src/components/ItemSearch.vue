<template>
  <div
    v-if="show"
    class="fixed inset-0 z-[999] flex items-center justify-center bg-black/80 outline-none"
    tabindex="-1"
  >
    <div class="flex h-[90vh] w-[90vw] flex-col rounded-xl bg-[var(--color-bg)] border border-[var(--color-border)] shadow-2xl overflow-hidden relative">
      <!-- Header -->
      <div class="border-b border-[var(--color-border)] px-5 py-4 flex items-center gap-8 bg-[var(--color-surface-raised)]">
        <div class="shrink-0">
          <div class="text-2xl text-[var(--color-text)] whitespace-nowrap">
            Detailed Item Search ({{ searchType }}) ({{ sourceItems.length }})
            <span v-if="statusOnly" class="ml-2 rounded bg-[var(--color-danger)]/15 px-2 py-0.5 text-lg font-bold uppercase text-[var(--color-danger)]">{{ statusFilter }}</span>
            <span v-if="taxFilter !== ''" class="ml-2 rounded bg-[var(--color-info)]/15 px-2 py-0.5 text-lg font-bold uppercase text-[var(--color-info)]">Tax {{ taxFilter }}%</span>
          </div>
          <div class="text-sm text-[var(--color-text-muted)]">View stock info and select item</div>
        </div>

        <!-- Selected Supplier Badge -->
        <div
          v-if="selectedSupplier"
          class="shrink-0 flex items-center gap-2 bg-[var(--color-supplier)]/15 border border-[var(--color-supplier)]/30 rounded-lg px-3 py-1.5 text-lg font-semibold text-[var(--color-supplier)] transition-all hover:bg-[var(--color-supplier)]/20"
        >
          <span>Supplier: {{ selectedSupplier.label }}</span>
          <button
            @click="selectedSupplier = null; focus()"
            class="hover:text-[var(--color-text)] font-bold transition-colors ml-1"
            title="Clear supplier filter"
          >
            ✕
          </button>
        </div>

        <!-- Search input integrated into header -->
        <div class="flex-1 relative">
          <input
            ref="searchInput"
            v-model="query"
            class="w-full rounded border border-[var(--color-border)] bg-[var(--color-bg)] p-[8px] text-4xl text-[var(--color-text)] outline-none focus:border-[var(--color-highlight)] focus:ring-2 focus:ring-[var(--color-highlight)]/20"
            :placeholder="quickQtyMode ? 'Qty Mode Active' : 'Type item code or name...'"
            @keydown="onSearchInputKeydown"
          />
          <div v-if="loading && !allItems.length" class="absolute right-4 top-1/2 -translate-y-1/2">
            <span class="inline-block h-6 w-6 animate-spin rounded-full border-2 border-[var(--color-highlight)] border-t-transparent"></span>
          </div>
        </div>

        <div class="flex items-center gap-3">
          <button
            v-if="quickQtyMode"
            @click="clearQuickQtyMap(); focus()"
            :disabled="!quickQtyCount"
            class="flex items-center gap-2 rounded-lg border border-[var(--color-danger)] bg-[var(--color-danger)]/15 px-3 py-1.5 text-sm text-[var(--color-danger)] transition-all hover:bg-[var(--color-danger)]/25 disabled:opacity-40 disabled:hover:bg-[var(--color-danger)]/15"
            :title="`Clear typed quantities on ${quickQtyCount} item(s)`"
          >
            <span>🗑</span>
            Clear Qty ({{ quickQtyCount }})
          </button>
          <!-- Filter bucket: every list filter lives in one dropdown panel -->
          <div ref="filterBucket" class="relative">
            <button
              @click="showFilterBucket = !showFilterBucket"
              class="flex items-center gap-2 rounded-lg border px-3 py-1.5 text-sm transition-all"
              :class="activeFilterCount ? 'border-[var(--color-info)] bg-[var(--color-info)]/15 text-[var(--color-info)]' : 'border-[var(--color-border)] bg-[var(--color-surface)] text-[var(--color-text-muted)] hover:text-[var(--color-text)]'"
              title="Status, tax % and supplier filters"
            >
              <span v-if="statusLoading" class="inline-block h-4 w-4 animate-spin rounded-full border-2 border-current border-t-transparent"></span>
              <span v-else>⚲</span>
              Filters<span v-if="activeFilterCount"> ({{ activeFilterCount }})</span>
              <span class="text-xs">▾</span>
            </button>
            <div
              v-if="showFilterBucket"
              class="absolute right-0 top-full z-30 mt-2 flex w-80 flex-col gap-4 rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-4 shadow-2xl"
            >
              <label class="flex flex-col gap-1">
                <span class="text-xs font-bold uppercase tracking-wider text-[var(--color-text-muted)]">Status (F8)</span>
                <select
                  :value="statusFilter"
                  :disabled="statusLoading"
                  class="w-full cursor-pointer rounded border border-[var(--color-border)] bg-[var(--color-bg)] px-2 py-1.5 text-base text-[var(--color-text)] outline-none focus:border-[var(--color-highlight)] disabled:opacity-50"
                  @change="setStatusFilter($event.target.value)"
                >
                  <option v-for="opt in STATUS_OPTIONS" :key="opt.value" :value="opt.value" class="bg-[var(--color-surface)] text-[var(--color-text)]">{{ opt.label }}</option>
                </select>
              </label>
              <label class="flex flex-col gap-1">
                <span class="text-xs font-bold uppercase tracking-wider text-[var(--color-text-muted)]">Tax %</span>
                <select
                  :value="taxFilter"
                  class="w-full cursor-pointer rounded border border-[var(--color-border)] bg-[var(--color-bg)] px-2 py-1.5 text-base text-[var(--color-text)] outline-none focus:border-[var(--color-highlight)] disabled:opacity-50"
                  @change="setTaxFilter($event.target.value)"
                >
                  <option value="" class="bg-[var(--color-surface)] text-[var(--color-text)]">All</option>
                  <option v-for="rate in taxRateOptions" :key="rate" :value="rate" class="bg-[var(--color-surface)] text-[var(--color-text)]">{{ rate }}%</option>
                </select>
              </label>
              <div class="flex flex-col gap-1">
                <span class="text-xs font-bold uppercase tracking-wider text-[var(--color-text-muted)]">Supplier (F7)</span>
                <div class="flex items-center gap-2">
                  <button
                    @click="openSupplierSearch"
                    class="min-w-0 flex-1 truncate rounded border border-[var(--color-border)] bg-[var(--color-bg)] px-2 py-1.5 text-left text-base text-[var(--color-text)] hover:border-[var(--color-highlight)]"
                    :title="selectedSupplier ? selectedSupplier.label : 'Search Supplier (F7)'"
                  >🔍 {{ selectedSupplier ? selectedSupplier.label : 'Any supplier' }}</button>
                  <button
                    v-if="selectedSupplier"
                    @click="selectedSupplier = null; focus()"
                    class="font-bold text-[var(--color-text-muted)] hover:text-[var(--color-danger)]"
                    title="Clear supplier filter"
                  >✕</button>
                </div>
              </div>
              <button
                @click="clearAllFilters"
                :disabled="!activeFilterCount || statusLoading"
                class="rounded-lg border border-[var(--color-danger)] bg-[var(--color-danger)]/10 px-3 py-1.5 text-sm font-bold text-[var(--color-danger)] hover:bg-[var(--color-danger)]/20 disabled:opacity-40"
              >Clear all filters</button>
            </div>
          </div>
          <button
            @click="preloadItems(true)"
            :disabled="loading"
            class="flex items-center justify-center rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-1.5 text-sm transition-all hover:bg-[var(--color-surface-raised)] text-[var(--color-text-muted)] hover:text-[var(--color-text)] disabled:opacity-50"
            title="Refresh Cache (F5)"
          >
            <span :class="{ 'animate-spin': loading }" class="inline-block">🔄</span>
          </button>
          <button
            @click="isDecrypted = !isDecrypted"
            class="flex items-center gap-2 rounded-lg border px-3 py-1.5 text-sm transition-all"
            :class="isDecrypted ? 'border-[var(--color-warning)] bg-[var(--color-warning)]/20 text-[var(--color-warning)]' : 'border-[var(--color-border)] bg-[var(--color-surface)] text-[var(--color-text-muted)]'"
          >
            <span>{{ isDecrypted ? '🔓' : '🔒' }}</span>
            {{ isDecrypted ? 'Decrypt' : 'Encrypt' }}
          </button>
          <button @click="$emit('close')" class="text-2xl text-[var(--color-text-muted)] hover:text-[var(--color-text)]">✕</button>
        </div>
      </div>

      <!-- Detail Panel -->
      <div v-if="results[selectedIdx]" class="border-b border-[var(--color-border)] bg-[var(--color-highlight)]/10 px-6 py-4">
        <div class="flex flex-col gap-4">
          <!-- One locked row: never wraps, long supplier lists scroll sideways instead -->
          <div class="flex flex-nowrap items-start gap-x-10 overflow-hidden [&>*]:shrink-0">
            <div class="flex flex-col min-w-[150px]">
              <span class="text-base uppercase text-[var(--color-text-muted)] font-medium">Current Stock</span>
              <span class="text-3xl font-bold" :class="results[selectedIdx].stock <= 0 ? 'text-[var(--color-danger)]' : 'text-[var(--color-success)]'">
                {{ formatQty(results[selectedIdx].stock || 0) }} {{ results[selectedIdx].uom || 'Nos' }}
                <span v-if="results[selectedIdx].redis_stock" class="text-xl font-normal text-[var(--color-text-muted)] ml-2">
                  ({{ formatQty(results[selectedIdx].redis_stock) }})
                </span>
                <span v-if="results[selectedIdx].redis_purchase_stock" class="text-xl font-normal text-[var(--color-success)] ml-2">
                  (+{{ formatQty(results[selectedIdx].redis_purchase_stock) }})
                </span>
              </span>
            </div>
            <div v-if="warehouse" class="flex flex-col min-w-[150px] max-w-[250px]">
              <span class="text-base uppercase text-[var(--color-text-muted)] font-medium">Warehouse</span>
              <span class="truncate text-xl text-[var(--color-text)]" :title="warehouse">{{ warehouse }}</span>
            </div>
            <div class="flex flex-col min-w-[150px]">
              <span class="text-base uppercase text-[var(--color-text-muted)] font-medium">{{ priceList || 'Rate' }}</span>
              <span class="text-3xl text-[var(--color-text)] font-mono">
                {{ encPrice(results[selectedIdx].price || 0) }}
              </span>
            </div>
            <div class="flex flex-col flex-[0.4] min-w-0 !shrink">
              <span class="text-base uppercase text-[var(--color-text-muted)] font-medium">Item Name</span>
              <span class="text-2xl text-[var(--color-text)] truncate font-semibold">{{ results[selectedIdx].item_name }}</span>
            </div>
            <div v-if="results[selectedIdx].offers.length" class="flex flex-col min-w-[150px] max-w-[30%]">
              <span class="text-base uppercase text-[var(--color-text-muted)] font-medium">Active Offer</span>
              <span
                v-for="o in results[selectedIdx].offers"
                :key="o.name"
                class="truncate text-2xl font-semibold text-[var(--color-success)]"
                :title="`${o.name}: ${o.label}`"
              >🏷️ {{ o.label }}</span>
            </div>
            <div class="flex flex-col flex-[0.35] min-w-0 !shrink">
              <span class="text-base uppercase text-[var(--color-text-muted)] font-medium">Suppliers</span>
              <!-- Hidden scrollbar keeps the panel height fixed; mouse wheel scrolls it sideways.
                   Keyed on the item so each new item starts from the first supplier. -->
              <span
                :key="results[selectedIdx].item_code"
                class="cursor-ew-resize overflow-x-auto overflow-y-hidden whitespace-nowrap text-2xl text-[var(--color-text-muted)] [scrollbar-width:none] [&::-webkit-scrollbar]:hidden"
                @wheel.prevent="$event.currentTarget.scrollLeft += $event.deltaY || $event.deltaX"
                :title="getSupplierListDisplay(results[selectedIdx])">{{ getSupplierListDisplay(results[selectedIdx]) }}</span>
            </div>
            <div class="flex flex-col flex-[0.25] min-w-[100px]">
              <span class="text-base uppercase text-[var(--color-text-muted)] font-medium">HSN Code</span>
              <span class="text-2xl text-[var(--color-text)] font-semibold">{{ results[selectedIdx].hsn_sac || '--' }}</span>
            </div>
            <div class="flex flex-col flex-[0.2] min-w-[80px]">
              <span class="text-base uppercase text-[var(--color-text-muted)] font-medium">Tax %</span>
              <span class="text-2xl text-[var(--color-text)] font-semibold">{{ results[selectedIdx].tax_rate != null ? results[selectedIdx].tax_rate + '%' : '--' }}</span>
            </div>
          </div>
        </div>
      </div>

      <!-- Results Table (wrapper anchors the description overlay to the results area,
           so it never covers the UOM price grid below) -->
      <div class="relative flex min-h-0 flex-1 flex-col">
      <div ref="scrollContainer" class="flex-1 overflow-y-auto">
        <table class="w-full text-4xl">
          <thead class="sticky top-0 bg-[var(--color-surface-raised)] shadow-sm z-10">
            <tr class="text-2xl uppercase tracking-wider text-[var(--color-text-muted)] border-b border-[var(--color-border)]">
              <th class="p-[5px] text-left w-1/4">Item Code</th>
              <th class="p-[5px] text-left">Item Name</th>
              <th
                v-if="quickQtyMode"
                class="p-[5px] text-right w-24 border-x-2 transition-colors"
                :class="qtyCellActive ? 'border-[var(--color-focus)] bg-[var(--color-focus)]/30 text-[var(--color-text)]' : 'border-[var(--color-border)]'"
              >
                Qty
              </th>
              <th class="p-[5px] text-right">{{ priceList || 'Rate' }}</th>
              <th class="p-[5px] text-right">Stock</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-[var(--color-border)]">
            <tr
              v-for="(item, idx) in results"
              :key="item.item_code"
              class="cursor-pointer transition-colors"
              :class="selectedIdx === idx ? 'bg-[var(--color-highlight)] text-[var(--color-text-on-highlight)]' : 'hover:bg-[var(--color-midlight)]/20'"
              @click="!statusOnly && $emit('select', item)"
            >
              <td class="p-[5px] font-mono text-5xl flex items-center gap-2" :class="selectedIdx === idx ? 'text-[var(--color-text-on-highlight)] font-bold' : 'text-[var(--color-highlight)]'">
                <div v-if="item.has_history" class="flex flex-col items-center">
                  <span class="h-3 w-3 shrink-0 rounded-full animate-pulse bg-[var(--color-highlight)]" :class="selectedIdx === idx ? 'bg-[var(--color-text-on-highlight)]/40' : 'bg-[var(--color-highlight)]'" title="Previously sold to this customer"></span>
                  <span class="text-[10px] mt-1 uppercase font-bold text-[var(--color-text-muted)]" :class="selectedIdx === idx ? 'text-[var(--color-text-on-highlight)]' : ''">{{ formatQty(item.history_qty) }}</span>
                </div>
                <span>{{ item.item_code }}</span>
              </td>
              <td class="p-[5px]">
                <div class="flex min-w-0 items-center gap-3">
                  <div class="min-w-0 font-medium" :class="selectedIdx === idx ? 'text-[var(--color-text-on-highlight)] font-bold' : 'text-[var(--color-text)]'">{{ item.item_name }}</div>
                  <span
                    v-if="item.offers.length"
                    class="max-w-[50%] shrink-0 truncate whitespace-nowrap rounded-full px-2 py-0.5 text-xl font-bold"
                    :class="selectedIdx === idx
                      ? 'bg-[var(--color-text-on-highlight)]/20 text-[var(--color-text-on-highlight)]'
                      : 'bg-[var(--color-success)]/15 text-[var(--color-success)]'"
                    :title="item.offers.map(o => `${o.name}: ${o.label}`).join('\n')"
                  >🏷️ {{ item.offers.map(o => o.label).join(' | ') }}</span>
                </div>
              </td>
              <td
                v-if="quickQtyMode"
                class="p-[5px] text-right font-mono text-3xl tabular-nums border-x-2 transition-colors"
                :class="qtyCellClass(idx)"
              >
                <span>{{ quickQtyMap[item.item_code] || '' }}</span>
                <span v-if="selectedIdx === idx && qtyCellActive" class="inline-block w-[2px] h-[0.8em] bg-current animate-pulse ml-0.5 align-middle"></span>
              </td>
              <td class="p-[5px] text-right font-mono tracking-wider" :class="selectedIdx === idx ? 'text-[var(--color-text-on-highlight)] font-bold' : 'text-[var(--color-warning)]'">
                <span>{{ encPrice(item.price || 0) }}</span>
              </td>
              <td class="p-[5px] text-right whitespace-nowrap">
                <span :class="selectedIdx === idx ? 'text-[var(--color-text-on-highlight)] font-bold' : (item.stock <= 0 ? 'text-[var(--color-danger)]' : 'text-[var(--color-text)]')">
                  {{ formatQty(item.stock || 0) }}
                </span>
                <span v-if="item.redis_stock" class="text-2xl ml-2 font-normal" :class="selectedIdx === idx ? 'text-[var(--color-text-on-highlight)]/80' : 'text-[var(--color-text-muted)]'">
                  ({{ formatQty(item.redis_stock) }})
                </span>
                <span v-if="item.redis_purchase_stock" class="text-2xl ml-2 font-normal text-[var(--color-success)]" :class="selectedIdx === idx ? 'text-[var(--color-text-on-highlight)]/80' : ''">
                  (+{{ formatQty(item.redis_purchase_stock) }})
                </span>
              </td>
            </tr>
            <tr v-if="!results.length && !loading">
              <td :colspan="quickQtyMode ? 5 : 4" class="px-5 py-12 text-center text-[var(--color-text-muted)] text-xl italic">
                {{ statusOnly && !query ? `No ${statusFilter.toLowerCase()} items` : `No items found matching "${query}"` }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- Description overlay: floats over the results while the focused item has a
           description; pointer-events-none so it never blocks keyboard or clicks -->
      <div
        v-if="focusedDescription"
        class="pointer-events-none absolute bottom-4 right-6 z-20 w-[36%] max-h-[85%] overflow-hidden rounded-xl border-2 border-[var(--color-info)] bg-[var(--color-surface)] shadow-2xl"
      >
        <div class="border-b border-[var(--color-border)] bg-[var(--color-info)]/15 px-4 py-2 text-base font-bold uppercase tracking-wider text-[var(--color-info)] truncate">
          Description · {{ results[selectedIdx]?.item_name }}
        </div>
        <div class="whitespace-pre-line break-words px-4 py-3 text-3xl leading-snug text-[var(--color-text)]">{{ focusedDescription }}</div>
      </div>
      </div>

      <!-- UOM Prices Grid -->
      <div v-if="insightData?.uoms?.length > 0" class="border-t border-[var(--color-border)] bg-[var(--color-bg)] px-0 py-0">
        <div class="overflow-x-auto scrollbar-none">
          <table class="w-full border-collapse">
            <thead>
              <tr class="bg-[var(--color-surface-raised)] border-b border-[var(--color-border)]">
                <th class="border border-[var(--color-border)] px-3 py-2 text-left text-sm font-bold text-[var(--color-text)] uppercase w-32 bg-[var(--color-surface-raised)]">UOM</th>
                <th
                  v-for="pl in insightData.priceLists"
                  :key="pl.name"
                  class="border border-[var(--color-border)] px-3 py-2 text-right text-xl uppercase min-w-[120px] transition-colors"
                  :class="pl.name === activePriceList ? 'bg-[var(--color-highlight)]/15 text-[var(--color-highlight)] font-extrabold border-b-2 border-b-[var(--color-highlight)]' : 'font-bold text-[var(--color-text)] bg-[var(--color-surface-raised)]'"
                >
                  {{ pl.name }}
                </th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="uom in insightData.uoms" :key="uom" class="hover:bg-[var(--color-midlight)]/30">
                <td class="border border-[var(--color-border)] px-2 py-1 text-xl text-[var(--color-text-muted)] whitespace-nowrap">{{ uomLabel(results[selectedIdx]?.item_code, uom) }}</td>
                <td v-for="pl in insightData.priceLists" :key="pl.name" class="border border-[var(--color-border)] px-2 py-1 text-right font-mono text-[var(--color-warning)] text-3xl tracking-widest">
                  {{ pl.buying && !canViewBuying ? "" : (pl.rates[uom] != null ? encPrice(pl.rates[uom]) : encPrice(0)) }}
                  <span
                    v-if="pl.buying && canViewBuying && insightData.valuation[uom]"
                    class="text-2xl text-[var(--color-text-muted)]"
                    title="Valuation rate"
                  >({{ encPrice(insightData.valuation[uom]) }})</span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <!-- Footer shortcuts -->
      <div class="border-t border-[var(--color-border)] px-5 py-3 bg-[var(--color-surface-raised)] flex gap-6 text-xs text-[var(--color-text-muted)] uppercase tracking-widest font-bold">
        <span><kbd class="rounded border border-[var(--color-border)] bg-[var(--color-bg)] px-1.5 py-0.5 font-mono text-[10px] text-[var(--color-text)]">Home</kbd> Focus</span>
        <span><kbd class="rounded border border-[var(--color-border)] bg-[var(--color-bg)] px-1.5 py-0.5 font-mono text-[10px] text-[var(--color-text)]">Del</kbd> Clear</span>
        <span><kbd class="rounded border border-[var(--color-border)] bg-[var(--color-bg)] px-1.5 py-0.5 font-mono text-[10px] text-[var(--color-text)]">↑↓</kbd> Navigate</span>
        <span><kbd class="rounded border border-[var(--color-border)] bg-[var(--color-bg)] px-1.5 py-0.5 font-mono text-[10px] text-[var(--color-text)]">Enter</kbd> Select</span>
        <span><kbd class="rounded border border-[var(--color-border)] bg-[var(--color-bg)] px-1.5 py-0.5 font-mono text-[10px] text-[var(--color-text)]">Ctrl+E</kbd> Toggle Enc</span>
        <span><kbd class="rounded border border-[var(--color-border)] bg-[var(--color-bg)] px-1.5 py-0.5 font-mono text-[10px] text-[var(--color-text)]">F2</kbd> New</span>
        <span><kbd class="rounded border border-[var(--color-border)] bg-[var(--color-bg)] px-1.5 py-0.5 font-mono text-[10px] text-[var(--color-text)]">F3</kbd> Edit</span>
        <span><kbd class="rounded border border-[var(--color-border)] bg-[var(--color-bg)] px-1.5 py-0.5 font-mono text-[10px] text-[var(--color-text)]">F4</kbd> Stock Ledger</span>
        <span><kbd class="rounded border border-[var(--color-border)] bg-[var(--color-bg)] px-1.5 py-0.5 font-mono text-[10px] text-[var(--color-text)]">S+F4</kbd> Price</span>
        <span><kbd class="rounded border border-[var(--color-border)] bg-[var(--color-bg)] px-1.5 py-0.5 font-mono text-[10px] text-[var(--color-text)]">F5</kbd> Sync</span>
        <span><kbd class="rounded border border-[var(--color-border)] bg-[var(--color-bg)] px-1.5 py-0.5 font-mono text-[10px] text-[var(--color-text)]">F7</kbd> Supplier</span>
        <span><kbd class="rounded border border-[var(--color-border)] bg-[var(--color-bg)] px-1.5 py-0.5 font-mono text-[10px] text-[var(--color-text)]">F8</kbd> Disabled/Template</span>
        <span v-if="enableQuickQty"><kbd class="rounded border border-[var(--color-border)] bg-[var(--color-bg)] px-1.5 py-0.5 font-mono text-[10px] text-[var(--color-text)]">F6</kbd> {{ quickQtyMode ? 'Exit Qty Mode' : 'Qty Mode' }}</span>
        <span v-if="quickQtyMode"><kbd class="rounded border border-[var(--color-border)] bg-[var(--color-bg)] px-1.5 py-0.5 font-mono text-[10px] text-[var(--color-text)]">Ctrl+Enter</kbd> Add Batch</span>
        <span><kbd class="rounded border border-[var(--color-border)] bg-[var(--color-bg)] px-1.5 py-0.5 font-mono text-[10px] text-[var(--color-text)]">Esc</kbd> Close</span>
      </div>

      <DateFilter
        v-if="showDateModal"
        :show="showDateModal"
        :customer-name="results[selectedIdx]?.item_name"
        @close="showDateModal = false"
        @confirm="handleDateConfirm"
      />

      <ItemCreation
        v-if="showCreationModal"
        :show="showCreationModal"
        @close="showCreationModal = false"
        @created="handleItemCreated"
      />

      <ItemCreation
        v-if="showEditModal"
        :show="showEditModal"
        :edit-item-code="editItemCode"
        @close="showEditModal = false; focus()"
        @created="handleItemUpdated"
        @disabled-changed="handleDisabledChanged"
      />

      <PriceListUpdate
        v-if="showPriceUpdateModal"
        :is-sub-window="true"
        :item-code="results[selectedIdx]?.item_code"
        :selected-price-list="priceList"
        :hide-buying="!canViewBuying"
        @close="showPriceUpdateModal = false; focus()"
        @saved="handlePricesSaved"
      />

      <CustomerSearchModal
        v-if="showSupplierModal"
        :show="showSupplierModal"
        skip-date-filter
        initial-type="Supplier"
        :allowed-types="['Supplier']"
        :hide-secondary="false"
        :show-hide-secondary="false"
        @close="showSupplierModal = false; focus()"
        @select="handleSupplierSelect"
      />
    </div>
  </div>
</template>

<script setup>
import { serverNow } from '../services/serverTime'
import { ref, nextTick, watch, computed, onMounted, onUnmounted, defineAsyncComponent, toRaw } from 'vue'
import { useItemCache, uomLabel } from '../services/itemCache.js'
import { useCustomerHistory } from '../composables/useCustomerHistory.js'
import { frappeGet, getDisabledItems, getTemplateItems } from '../api.js'
import DateFilter from './DateFilter.vue'
import ItemCreation from './ItemCreation.vue'
import { useSubwindowWatcher } from '../services/shortcutManager'
import { canAccessTile, canViewPurchasePrice } from '../composables/usePermission'
import { getCipherMap } from '../encryption.js'
import { isRuleLive, ruleCoversItem, ruleMatchesPriceList, offerLabel, getRulePriceLists } from '../composables/useDiscountRules.js'
import CustomerSearchModal from './CustomerSearchModal.vue'
import {
  loadQuickQtyMap,
  saveQuickQtyMap as persistQuickQtyMap,
  loadQuickQtyOrder,
  saveQuickQtyOrder as persistQuickQtyOrder,
  clearQuickQtyMap as clearStoredQuickQty
} from '../services/quickQty.js'
import { getCachedList } from '../services/masterCache.js'
import { fmtQty as formatQty } from '../utils/qty.js'

// Price update sub-window loads on first open so its page graph stays out of the boot bundle.
const PriceListUpdate = defineAsyncComponent(() => import('../pages/PriceListUpdate.vue'))

const props = defineProps({
  show: Boolean,
  searchType: {
    type: String,
    default: 'Sales' // 'Sales' or 'Purchase'
  },
  priceList: {
    type: String,
    default: ''
  },
  warehouse: String,
  skipDateFilter: {
    type: Boolean,
    default: false
  },
  initialQuery: {
    type: String,
    default: ''
  },
  // Item code to highlight on open when there's no real search text yet
  // (e.g. Right-arrow from an empty barcode field) — jumps to that row
  // instead of defaulting to the top of the list.
  focusItemCode: {
    type: String,
    default: ''
  },
  enableQuickQty: {
    type: Boolean,
    default: false
  }
})

const emit = defineEmits(['close', 'select', 'select-multiple'])

useSubwindowWatcher(computed(() => props.show), {
  ArrowDown: (e) => {
    if (showDateModal.value || showCreationModal.value || showEditModal.value || showPriceUpdateModal.value || showSupplierModal.value) return
    e.preventDefault()
    selectedIdx.value = Math.min(selectedIdx.value + 1, results.value.length - 1)
    if (quickQtyMode.value) qtyCellActive.value = true
  },
  ArrowUp: (e) => {
    if (showDateModal.value || showCreationModal.value || showEditModal.value || showPriceUpdateModal.value || showSupplierModal.value) return
    e.preventDefault()
    selectedIdx.value = Math.max(selectedIdx.value - 1, 0)
    if (quickQtyMode.value) qtyCellActive.value = true
  },
  'CTRL+E': (e) => {
    if (showDateModal.value || showCreationModal.value || showEditModal.value || showPriceUpdateModal.value || showSupplierModal.value) return
    e.preventDefault()
    isDecrypted.value = !isDecrypted.value
  },
  Enter: (e) => {
    if (showDateModal.value || showCreationModal.value || showEditModal.value || showPriceUpdateModal.value || showSupplierModal.value) return
    // Swallow a stray Enter that lands right after the supplier search closes
    // (double-tap / key bounce) — it must never fall through to item selection.
    if (serverNow().getTime() - supplierModalClosedAt.value < 350) return
    if (quickQtyMode.value) {
      // Toggle qty cell focus on the current row: focused → commit + blur,
      // unfocused → focus it again. Never moves the selection.
      e.preventDefault()
      qtyCellActive.value = !qtyCellActive.value
      return
    }
    // Disabled and template items cannot be billed; F3 opens them for editing instead.
    if (statusOnly.value) return
    const item = results.value[selectedIdx.value]
    if (item) {
      e.preventDefault()
      if (props.skipDateFilter) {
        emit('select', item)
      } else {
        showDateModal.value = true
      }
    }
  },
  F6: (e) => {
    if (showDateModal.value || showCreationModal.value || showEditModal.value || showPriceUpdateModal.value || showSupplierModal.value) return
    if (!props.enableQuickQty || statusOnly.value) return
    quickQtyMode.value = !quickQtyMode.value
    qtyCellActive.value = quickQtyMode.value
  },
  'CTRL+ENTER': (e) => {
    if (showDateModal.value || showCreationModal.value || showEditModal.value || showPriceUpdateModal.value || showSupplierModal.value) return
    if (statusOnly.value) return
    submitQuickQtyBatch()
  },
  '/': (e) => {
    if (showDateModal.value || showCreationModal.value || showEditModal.value || showPriceUpdateModal.value || showSupplierModal.value) return
    e.preventDefault()
    quickQtyMode.value = false
    qtyCellActive.value = false
    focus()
  },
  F5: (e) => {
    if (showDateModal.value || showCreationModal.value || showEditModal.value || showPriceUpdateModal.value || showSupplierModal.value) return
    e.preventDefault()
    preloadItems(true)
  },
  F2: (e) => {
    if (showDateModal.value || showCreationModal.value || showEditModal.value || showPriceUpdateModal.value || showSupplierModal.value) return
    e.preventDefault()
    showCreationModal.value = true
  },
  F3: (e) => {
    if (showDateModal.value || showCreationModal.value || showEditModal.value || showPriceUpdateModal.value || showSupplierModal.value) return
    e.preventDefault()
    openEditModal()
  },
  F4: (e) => {
    if (showDateModal.value || showCreationModal.value || showEditModal.value || showPriceUpdateModal.value || showSupplierModal.value) return
    e.preventDefault()
    if (results.value[selectedIdx.value]) {
      isSlMode.value = true
      showDateModal.value = true
    }
  },
  'SHIFT+F4': (e) => {
    if (showDateModal.value || showCreationModal.value || showEditModal.value || showPriceUpdateModal.value || showSupplierModal.value) return
    e.preventDefault()
    if (results.value[selectedIdx.value] && canAccessTile('pricelist-update')) showPriceUpdateModal.value = true
  },
  F7: (e) => {
    if (showDateModal.value || showCreationModal.value || showEditModal.value || showPriceUpdateModal.value || showSupplierModal.value) return
    e.preventDefault()
    openSupplierSearch()
  },
  F8: (e) => {
    if (showDateModal.value || showCreationModal.value || showEditModal.value || showPriceUpdateModal.value || showSupplierModal.value) return
    e.preventDefault()
    cycleStatusFilter()
  },
  Delete: (e) => {
    if (showDateModal.value || showCreationModal.value || showEditModal.value || showPriceUpdateModal.value || showSupplierModal.value) return
    e.preventDefault()
    query.value = ''
    focus()
  },
  Home: (e) => {
    if (showDateModal.value || showCreationModal.value || showEditModal.value || showPriceUpdateModal.value || showSupplierModal.value) return
    e.preventDefault()
    focus()
  },
  Escape: (e) => {
    if (showDateModal.value || showCreationModal.value || showEditModal.value || showPriceUpdateModal.value || showSupplierModal.value) return
    e.preventDefault()
    // First Escape folds the filter bucket, the next one closes the window
    if (showFilterBucket.value) {
      showFilterBucket.value = false
      focus()
      return
    }
    emit('close')
  }
})

const { items: allItems, refreshItemCache, lookupItemInCache, updateItemPriceInCache, lastSync, syncLoading: loading, lastParams, discountRules, refreshDiscountRuleCache } = useItemCache()
const { hasHistory, getItemHistoryQty } = useCustomerHistory()

const query = ref('')
const selectedIdx = ref(0)
const searchInput = ref(null)
const scrollContainer = ref(null)
const showDateModal = ref(false)
const isSlMode = ref(false)
const showCreationModal = ref(false)
const showEditModal = ref(false)
const editItemCode = ref('')
const showPriceUpdateModal = ref(false)
const insightData = ref(null)
const cipherMap = ref([])
const isDecrypted = ref(false)
const showSupplierModal = ref(false)
const selectedSupplier = ref(null)
const supplierModalClosedAt = ref(0)
const quickQtyMode = ref(false)
// Item the no-search browse window centers on: the entered item when it is an exact item code,
// else the parent's focusItemCode (last billed row).
const browseFocusCode = ref('')
// Status view: '' = all (shared cache), 'Disabled' or 'Template' = that set only, fetched on demand
// (disabled items are never in the shared cache). Neither set can be billed from this view, so
// All leaves templates out.
const STATUS_OPTIONS = [
  { value: '', label: 'All' },
  { value: 'Disabled', label: 'Disabled' },
  { value: 'Template', label: 'Template' }
]
const statusFilter = ref('')
const statusOnly = computed(() => !!statusFilter.value)
const statusItems = ref([])
const statusLoading = ref(false)
// Plain (non-proxy) rows: the cache is a deep ref, and reading 12k items through Vue proxies on
// every keystroke was the main search lag. Safe because the cache patches copy-on-write (new item
// objects); lastSync is read so an in-place splice still invalidates this.
const sourceItems = computed(() => {
  if (statusOnly.value) return toRaw(statusItems.value)
  void lastSync.value
  return toRaw(allItems.value).filter(i => !i.has_variants)
})

// Tax % filter: '' = all, else the item's tax_rate (Item Tax Template rate) as a string.
// Options list only the rates the current item set actually carries.
const taxFilter = ref('')
const taxRateKey = (item) => String(Number(item.tax_rate || 0))
const taxRateOptions = computed(() =>
  [...new Set(sourceItems.value.map(taxRateKey))].sort((a, b) => Number(a) - Number(b))
)

function setTaxFilter(rate) {
  taxFilter.value = rate
  selectedIdx.value = 0
  focus()
}

// Lowercased search text per item, built once per cache change instead of per keystroke.
// '\u0001' separates the fields so a term never matches across two of them.
const searchIndex = computed(() =>
  sourceItems.value.map(item => {
    const code = (item.item_code || '').toLowerCase()
    const barcodes = (item.barcodes || '').toLowerCase().split(',')
    return {
      item,
      code,
      barcodes,
      hay: code + '\u0001' + (item.item_name || '').toLowerCase() + '\u0001' + barcodes.join('\u0001')
    }
  })
)
// Whether the selected row's qty cell is accepting digits. Enter commits the
// value and drops this focus; moving rows re-arms it.
const qtyCellActive = ref(false)

const activePriceList = computed(() => {
  return props.priceList || (props.searchType === 'Purchase' ? 'Standard Buying' : 'Standard Selling')
})

const enabledPriceLists = ref([])

const canViewBuying = computed(() => canViewPurchasePrice())

async function fetchEnabledPriceLists() {
  try {
    const list = await getCachedList({
      doctype: 'Price List',
      filters: { enabled: 1 },
      fields: ['name', 'buying', 'selling'],
      limit_page_length: 0
    })
    enabledPriceLists.value = list || []
  } catch (e) {
    console.error('[ItemSearch] Failed to fetch enabled price lists:', e)
  }
}

// Qty column styling: while the cell has focus the whole column takes the
// theme focus colour, and the row actually being typed into gets it solid.
function qtyCellClass(idx) {
  const isRow = selectedIdx.value === idx
  if (!qtyCellActive.value) {
    return [
      'border-[var(--color-border)]',
      isRow ? 'text-[var(--color-text-on-highlight)] font-bold' : 'text-[var(--color-highlight)]'
    ]
  }
  if (isRow) {
    return [
      'border-[var(--color-focus)]',
      'bg-[var(--color-focus)]',
      'text-[var(--color-text-on-focus)]',
      'font-bold'
    ]
  }
  return [
    'border-[var(--color-focus)]',
    'bg-[var(--color-focus)]/15',
    'text-[var(--color-highlight)]'
  ]
}

function saveQuickQtyMap() {
  persistQuickQtyMap(quickQtyMap.value)
  persistQuickQtyOrder(quickQtyOrder.value)
}

function clearQuickQtyMap() {
  quickQtyMap.value = {}
  quickQtyOrder.value = []
  clearStoredQuickQty()
}

const quickQtyMap = ref(loadQuickQtyMap())
// Item codes in the order the operator typed a quantity for them. Object key
// order can't be trusted (numeric item codes sort ahead of the rest), so the
// batch is built from this list.
const quickQtyOrder = ref(loadQuickQtyOrder())

// Records the first time a quantity is typed for an item. The entry is kept
// even after the qty is backspaced away, so retyping it restores the item's
// original place in the batch instead of appending it at the end. Codes left
// blank are skipped when the batch is built, and the list is dropped whenever
// the map is cleared.
function trackQuickQtyOrder(code) {
  if (!quickQtyOrder.value.includes(code)) quickQtyOrder.value.push(code)
}

// Items carrying a usable qty — same filter submitQuickQtyBatch() applies,
// so the button count matches what a batch add would actually push.
const quickQtyCount = computed(
  () => Object.values(quickQtyMap.value).filter(raw => raw && parseFloat(raw) > 0).length
)

function onSearchInputKeydown(e) {
  if (e.key === 'Escape') {
    e.stopPropagation()
    if (showFilterBucket.value) {
      showFilterBucket.value = false
      return
    }
    emit('close')
    return
  }
  if (!quickQtyMode.value || !qtyCellActive.value) return
  const item = results.value[selectedIdx.value]
  if (!item) return
  const code = item.item_code
  if (/^[0-9]$/.test(e.key)) {
    e.preventDefault()
    quickQtyMap.value[code] = (quickQtyMap.value[code] || '') + e.key
    trackQuickQtyOrder(code)
    saveQuickQtyMap()
  } else if (e.key === '.') {
    e.preventDefault()
    const current = quickQtyMap.value[code] || ''
    if (!current.includes('.')) {
      quickQtyMap.value[code] = current + '.'
      trackQuickQtyOrder(code)
      saveQuickQtyMap()
    }
  } else if (e.key === 'Backspace') {
    e.preventDefault()
    quickQtyMap.value[code] = (quickQtyMap.value[code] || '').slice(0, -1)
    trackQuickQtyOrder(code)
    saveQuickQtyMap()
  }
}

function submitQuickQtyBatch() {
  const entries = []
  // Typed order first, then anything the order list missed (older persisted map).
  const codes = [
    ...quickQtyOrder.value.filter(code => code in quickQtyMap.value),
    ...Object.keys(quickQtyMap.value).filter(code => !quickQtyOrder.value.includes(code))
  ]
  for (const itemCode of codes) {
    const raw = quickQtyMap.value[itemCode]
    const qty = parseFloat(raw)
    if (raw && qty > 0) {
      const cachedItem = lookupItemInCache(itemCode)
      if (cachedItem) {
        let displayPrice = cachedItem.price
        if (props.priceList) {
          if (cachedItem.price_lists) {
            const pl = cachedItem.price_lists.find(p => p.name === props.priceList)
            if (pl) displayPrice = pl.rate
          }
          if (cachedItem.uom_price_lists?.[props.priceList]) {
            const uomRate = cachedItem.uom_price_lists[props.priceList][cachedItem.uom]
            if (uomRate != null) displayPrice = uomRate
          }
        }
        
        entries.push({
          ...cachedItem,
          price: displayPrice,
          qty
        })
      }
    }
  }
  if (!entries.length) return
  emit('select-multiple', entries)
  quickQtyMode.value = false
  qtyCellActive.value = false
  clearQuickQtyMap()
}

function openSupplierSearch() {
  showFilterBucket.value = false
  showSupplierModal.value = true
}

const showFilterBucket = ref(false)
const filterBucket = ref(null)
const activeFilterCount = computed(() =>
  (statusOnly.value ? 1 : 0) + (taxFilter.value !== '' ? 1 : 0) + (selectedSupplier.value ? 1 : 0)
)

async function clearAllFilters() {
  taxFilter.value = ''
  selectedSupplier.value = null
  showFilterBucket.value = false
  await setStatusFilter('')
}

// Clicking anywhere outside the bucket folds it away
function onBucketOutsideClick(e) {
  if (showFilterBucket.value && filterBucket.value && !filterBucket.value.contains(e.target)) {
    showFilterBucket.value = false
  }
}

async function loadStatusItems(status) {
  statusLoading.value = true
  try {
    const fetcher = status === 'Template' ? getTemplateItems : getDisabledItems
    const list = await fetcher({
      search_type: props.searchType,
      price_list: props.priceList || null,
      warehouse: props.warehouse || null,
      company: localStorage.getItem('wb-company') || null
    })
    statusItems.value = Array.isArray(list) ? list : []
  } catch (e) {
    console.error(`[ItemSearch] Failed to load ${status} items:`, e)
    statusItems.value = []
  } finally {
    statusLoading.value = false
  }
}

async function setStatusFilter(status) {
  if (statusLoading.value) return
  if (status) {
    quickQtyMode.value = false
    qtyCellActive.value = false
    await loadStatusItems(status)
  } else {
    statusItems.value = []
  }
  statusFilter.value = status
  selectedIdx.value = 0
  focus()
}

// F8: All → Disabled → Template → All
function cycleStatusFilter() {
  const idx = STATUS_OPTIONS.findIndex(o => o.value === statusFilter.value)
  setStatusFilter(STATUS_OPTIONS[(idx + 1) % STATUS_OPTIONS.length].value)
}

// Re-enabling drops the item from the disabled list (disabling drops it from the template list);
// the realtime sync puts it back in the cache.
function handleDisabledChanged({ item_code, disabled }) {
  const leavesView = (statusFilter.value === 'Disabled' && !disabled) || (statusFilter.value === 'Template' && disabled)
  if (leavesView) {
    statusItems.value = statusItems.value.filter(i => i.item_code !== item_code)
    selectedIdx.value = Math.min(selectedIdx.value, Math.max(results.value.length - 1, 0))
  }
}

function handleSupplierSelect(supplier) {
  selectedSupplier.value = supplier
  showSupplierModal.value = false
  supplierModalClosedAt.value = serverNow().getTime()
  focus()
}

// ─── Encryption Logic ────────────────────────────────────────────────────────

function loadCipherMap() {
  // Single source of truth with every other page (SalesInvoice, PurchaseInvoice,
  // SalesOrder, Quotation, PurchaseOrder, OfferPage). null means encryption is
  // off; a bad wb-cipher still falls back to the default, never to plain rates.
  cipherMap.value = getCipherMap() || []
}

// Whole quantities as-is, fractional ones to 2 decimals (summed history qty can carry float noise)
function encPrice(val) {
  const n = Number(val || 0)
  const str = n % 1 === 0 ? String(n) : n.toFixed(2)
  if (isDecrypted.value || !cipherMap.value.length) return str
  return str.replace(/\d/g, d => cipherMap.value[parseInt(d)] ?? d)
}

function getSupplierListDisplay(item) {
  if (!item || !item.suppliers || !item.suppliers.length) return '--'
  return item.suppliers.map(s => (typeof s === 'string' ? s : s.supplier)).join(', ')
}

// ─── Data Preloading ─────────────────────────────────────────────────────────

async function preloadItems(forceRefresh = false) {
  const currentWarehouse = props.warehouse || null
  const currentPriceList = props.priceList || null
  
  // NOTE: price_list is intentionally NOT a refetch trigger. get_all_items_detailed
  // always returns the full price_lists[] array (the param only sets a scalar `price`
  // that we override from the array), so a price-list change needs no new fetch.
  // Stock depends only on the warehouse.
  const paramsChanged = forceRefresh ||
    lastParams.value.searchType !== props.searchType ||
    lastParams.value.warehouse !== currentWarehouse

  if (!paramsChanged && allItems.value.length > 0) return

  try {
    await refreshItemCache(props.searchType, currentPriceList, currentWarehouse, forceRefresh)
  } catch (e) {
    console.error('[ItemSearch] Preload failed:', e)
  }
}

// ─── Insight Fetching ────────────────────────────────────────────────────────

function updateItemInsight(item) {
  if (!item) {
    insightData.value = null
    return
  }
  
  // Extract all UOMs for this item
  const itemUoms = (item.uoms || []).map(u => u.uom)
  if (!itemUoms.includes(item.uom)) itemUoms.unshift(item.uom)
  
  // Prepare a grid: { pl_name: { uom: rate } }
  const uomPricesMap = {}
  
  // Initialize with base rates
  for (const pl of item.price_lists || []) {
    uomPricesMap[pl.name] = { [item.uom]: pl.rate }
  }
  
  // Merge in per-UOM overrides from the cache
  if (item.uom_price_lists) {
    for (const [plName, uomMap] of Object.entries(item.uom_price_lists)) {
      if (!uomPricesMap[plName]) uomPricesMap[plName] = {}
      for (const [uomName, rate] of Object.entries(uomMap)) {
        uomPricesMap[plName][uomName] = rate
      }
    }
  }

  // Collect and sort price list metadata
  const priceListsMeta = []
  const plNamesSeen = new Set()

  const allPls = []
  for (const pl of enabledPriceLists.value) {
    if (!plNamesSeen.has(pl.name)) {
      plNamesSeen.add(pl.name)
      allPls.push({
        name: pl.name,
        buying: !!pl.buying,
        selling: !!pl.selling
      })
    }
  }

  for (const pl of item.price_lists || []) {
    if (!plNamesSeen.has(pl.name)) {
      plNamesSeen.add(pl.name)
      allPls.push({
        name: pl.name,
        buying: !!pl.buying,
        selling: !!pl.selling
      })
    }
  }

  if (item.uom_price_lists) {
    for (const plName of Object.keys(item.uom_price_lists)) {
      if (!plNamesSeen.has(plName)) {
        plNamesSeen.add(plName)
        const lname = plName.toLowerCase()
        allPls.push({
          name: plName,
          buying: lname.includes('buying'),
          selling: lname.includes('selling')
        })
      }
    }
  }

  for (const pl of allPls) {
    const isBuying = pl.buying || pl.name.toLowerCase().includes('buying')

    // Find the rate for this item in this price list (for sorting)
    let rate = 0
    const basePl = (item.price_lists || []).find(p => p.name === pl.name)
    if (basePl) {
      rate = Number(basePl.rate || 0)
    } else if (item.uom_price_lists?.[pl.name]) {
      rate = Number(Object.values(item.uom_price_lists[pl.name])[0] || 0)
    }

    priceListsMeta.push({
      name: pl.name,
      buying: pl.buying,
      selling: pl.selling,
      rate
    })
  }

  priceListsMeta.sort((a, b) => {
    const isMrpA = a.name.toLowerCase() === 'mrp'
    const isMrpB = b.name.toLowerCase() === 'mrp'

    if (isMrpA !== isMrpB) {
      return isMrpA ? 1 : -1
    }

    const isBuyingA = (a.buying || a.name.toLowerCase().includes('buying')) ? 1 : 0
    const isBuyingB = (b.buying || b.name.toLowerCase().includes('buying')) ? 1 : 0

    if (isBuyingA !== isBuyingB) {
      return isBuyingB - isBuyingA
    }

    if (a.rate !== b.rate) {
      return a.rate - b.rate
    }

    return a.name.localeCompare(b.name)
  })

  // Valuation rate is per stock UOM. With no stock valuation the server sends the item's standard
  // selling rate in its place, which must not be shown as a cost.
  const valuation = {}
  const valuationRate = Number(item.valuation_rate || 0)
  if (valuationRate > 0 && valuationRate !== Number(item.rate || 0)) {
    for (const uom of itemUoms) {
      const factor = uom === item.uom ? 1 : Number((item.uoms || []).find(u => u.uom === uom)?.conversion_factor || 1)
      valuation[uom] = valuationRate * factor
    }
  }

  insightData.value = {
    uoms: itemUoms,
    valuation,
    priceLists: priceListsMeta.map(meta => ({
      name: meta.name,
      buying: meta.buying,
      rates: uomPricesMap[meta.name] || {}
    }))
  }
}

// ─── Discount Offers ─────────────────────────────────────────────────────────

// Every live rule is badged, whatever the screen or price list, so the operator always sees an
// item is on offer. Rules not for this screen's price list carry their price list(s) in the label.
// Live rules are filtered once; each of the ≤100 visible rows then only checks coverage.
const liveOfferRules = computed(() => (discountRules.value || []).filter(isRuleLive))

function itemOffers(item) {
  if (!liveOfferRules.value.length) return []
  return liveOfferRules.value
    .filter(r => ruleCoversItem(r, item))
    .map(r => {
      const applies = props.searchType === 'Sales' && !!props.priceList && ruleMatchesPriceList(r, props.priceList)
      const lists = getRulePriceLists(r)
      const label = offerLabel(r, item.item_code)
      return {
        name: r.rule_name || r.name,
        label: applies || !lists.length ? label : `${label} (${lists.join(', ')})`
      }
    })
}

// ─── Local Filtering ─────────────────────────────────────────────────────────

const results = computed(() => {
  // The watcher below keeps this computed live even while the modal is closed; without this
  // guard every stock socket update re-filtered ~12k items (and their sales history) unseen.
  if (!props.show) return []
  const q = query.value.trim().toLowerCase()
  const terms = q.split(/\s+/).filter(Boolean)
  let list = sourceItems.value

  if (taxFilter.value !== '') {
    list = list.filter(i => taxRateKey(i) === taxFilter.value)
  }

  if (selectedSupplier.value) {
    list = list.filter(i => {
      if (!i.suppliers || !i.suppliers.length) return false
      const targetName = (selectedSupplier.value.name || '').toLowerCase()
      const targetLabel = (selectedSupplier.value.label || '').toLowerCase()
      if (!targetName && !targetLabel) return true
      return i.suppliers.some(s => {
        const sName = (typeof s === 'string' ? s : s.supplier || '').toLowerCase()
        return (targetName && sName === targetName) || (targetLabel && sName === targetLabel)
      })
    })
  }

  // With no search text, the browse list below is capped to a 100-item
  // window. Default that window to the start, but if a focus target is
  // given, center the window on its natural (alphabetical) position instead
  // of always showing the front of the list.
  let sliceStart = 0
  if (terms.length === 0 && browseFocusCode.value) {
    const idx = list.findIndex(i => i.item_code === browseFocusCode.value)
    if (idx >= 0) sliceStart = Math.max(0, idx - 50)
  }

  if (terms.length > 0) {
    const allowed = list === sourceItems.value ? null : new Set(list)
    // Exact item_code or barcode matches first, the rest in cache order (same as the old stable sort)
    const exact = []
    const rest = []
    for (const entry of searchIndex.value) {
      if (allowed && !allowed.has(entry.item)) continue
      if (!terms.every(term => entry.hay.includes(term))) continue
      if (entry.code === q || entry.barcodes.includes(q)) exact.push(entry.item)
      else rest.push(entry.item)
    }
    list = exact.concat(rest)
  }

  return list.slice(sliceStart, sliceStart + 100).map(i => {
    // Find the rate for the selected price list from props
    let displayPrice = i.price
    if (props.priceList) {
      // 1. Check direct price_lists cache
      if (i.price_lists) {
        const pl = i.price_lists.find(p => p.name === props.priceList)
        if (pl) displayPrice = pl.rate
      }
      // 2. Check per-UOM overrides
      if (i.uom_price_lists?.[props.priceList]) {
        const uomRate = i.uom_price_lists[props.priceList][i.uom]
        if (uomRate != null) displayPrice = uomRate
      }
    }

    // getItemHistoryQty reads localStorage, so only rows with history pay for it
    const has_history = hasHistory(i.item_code)
    return {
      ...i,
      price: displayPrice,
      has_history,
      history_qty: has_history ? getItemHistoryQty(i.item_code) : 0,
      offers: itemOffers(i)
    }
  })
})

const focusedDescription = computed(() => {
  if (showDateModal.value || showCreationModal.value || showEditModal.value || showPriceUpdateModal.value || showSupplierModal.value) return ''
  return (results.value[selectedIdx.value]?.description || '').trim()
})

// Code of the row last shown as selected. Plain variable (not reactive): the query watcher reads it
// before `results` recomputes for the new query.
let lastFocusCode = ''

// Sync so it runs the moment the query changes, while lastFocusCode still names the row the
// operator was on. Clearing the box drops every filter and keeps that row selected in the full
// list; any other edit starts from the top.
watch(query, (q, oldQ) => {
  if (q.trim() || !oldQ.trim() || !props.show || !lastFocusCode) {
    selectedIdx.value = 0
    return
  }
  const code = lastFocusCode
  taxFilter.value = ''
  selectedSupplier.value = null
  if (statusFilter.value) {
    statusFilter.value = ''
    statusItems.value = []
  }
  browseFocusCode.value = code
  const idx = results.value.findIndex(i => i.item_code === code)
  selectedIdx.value = Math.max(idx, 0)
  if (idx >= 0) centerRow(idx)
}, { flush: 'sync' })

watch([selectedIdx, results, enabledPriceLists], () => {
  const item = results.value[selectedIdx.value]
  if (item) lastFocusCode = item.item_code
  updateItemInsight(item)
}, { immediate: true })

// Scroll so the row sits mid-list with items above and below it visible
async function centerRow(idx) {
  await nextTick()
  const container = scrollContainer.value
  const activeRow = container?.querySelector(`tbody tr:nth-child(${idx + 1})`)
  if (container && activeRow) {
    container.scrollTop = activeRow.offsetTop - (container.clientHeight / 2 - activeRow.offsetHeight / 2)
  }
}

// ─── Navigation & Events ─────────────────────────────────────────────────────

function openEditModal() {
  const item = results.value[selectedIdx.value]
  if (!item) return
  editItemCode.value = item.item_code
  showEditModal.value = true
}

function handleItemUpdated(item) {
  // "New Item" from the edit window creates a fresh item — keep the window open
  if (item?.is_new) return
  showEditModal.value = false
  focus()
}

function handlePricesSaved(payload) {
  showPriceUpdateModal.value = false
  // Patch only the edited item's rates in the shared cache — a full forced
  // resync here refetches thousands of items and looks like a page reload
  const itemCode = results.value[selectedIdx.value]?.item_code
  if (itemCode && payload?.changedPrices?.length) {
    for (const p of payload.changedPrices) {
      updateItemPriceInCache(itemCode, p.price_list, p.rate, null)
      for (const [uom, rate] of Object.entries(p.uom_rates || {})) {
        updateItemPriceInCache(itemCode, p.price_list, rate, uom)
      }
    }
  }
  focus()
}

function handleDateConfirm(dates) {
  const item = results.value[selectedIdx.value]
  if (item) {
    if (isSlMode.value) {
      showDateModal.value = false
      isSlMode.value = false
      window.dispatchEvent(new CustomEvent('wb-open-stock-ledger', {
        detail: {
          item_code: item.item_code,
          from: dates.from,
          to: dates.to
        }
      }))
      emit('close')
    } else {
      showDateModal.value = false
      emit('select', item, dates)
    }
  }
}

function handleItemCreated(item) {
  // No full-cache reload needed; the background WebSocket listener (initItemSync)
  // automatically catches the new Item and patches the cache via get_single_item_detailed.
}


function focus() {
  setTimeout(() => {
    searchInput.value?.focus()
    searchInput.value?.select()
  }, 0)
}

// Typing anywhere in the window (row clicked, button or toolbar focused) goes to the search box.
// Capture phase so it runs before the shortcut manager and before a focused button eats Space.
function onTypeToSearch(e) {
  if (!props.show) return
  if (showDateModal.value || showCreationModal.value || showEditModal.value || showPriceUpdateModal.value || showSupplierModal.value) return
  if (e.ctrlKey || e.altKey || e.metaKey || e.isComposing) return
  const t = e.target
  if (t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA' || t.tagName === 'SELECT' || t.isContentEditable)) return
  // '/' stays the focus shortcut (it would otherwise be typed into the box as well)
  if (e.key === '/') return
  if (e.key.length !== 1 && e.key !== 'Backspace') return
  // Qty mode: digits, '.' and Backspace still fill the selected row's qty cell
  if (quickQtyMode.value && qtyCellActive.value) {
    onSearchInputKeydown(e)
    if (e.defaultPrevented) return
  }
  e.preventDefault()
  e.stopPropagation()
  query.value = e.key === 'Backspace' ? query.value.slice(0, -1) : query.value + e.key
  const input = searchInput.value
  if (input) {
    input.focus()
    nextTick(() => {
      const end = input.value.length
      input.setSelectionRange(end, end)
    })
  }
}

function closeSubForm() {
  showDateModal.value = false
  showCreationModal.value = false
  showEditModal.value = false
  showSupplierModal.value = false
  focus()
}

function handleGlobalItemSearch() {
  if (showDateModal.value || showCreationModal.value || showEditModal.value || showPriceUpdateModal.value || showSupplierModal.value) return
  if (props.show && results.value[selectedIdx.value]) {
    isSlMode.value = true
    showDateModal.value = true
  }
}

defineExpose({ focus, closeSubForm })

watch(selectedIdx, async (idx) => {
  await nextTick()
  const container = scrollContainer.value
  const activeRow = container?.querySelector(`tbody tr:nth-child(${idx + 1})`)
  
  if (container && activeRow) {
    const rowTop = activeRow.offsetTop
    const rowBottom = rowTop + activeRow.offsetHeight
    const containerScrollTop = container.scrollTop
    const containerHeight = container.offsetHeight
    const headerHeight = container.querySelector('thead')?.offsetHeight || 50

    if (rowTop < containerScrollTop + headerHeight) {
      container.scrollTop = rowTop - headerHeight
    } else if (rowBottom > containerScrollTop + containerHeight) {
      container.scrollTop = rowBottom - containerHeight
    }
  }
})

watch(() => props.show, async (newVal) => {
  if (newVal) {
    // Fresh open: no row from the last session to return to
    lastFocusCode = ''
    query.value = ''
    browseFocusCode.value = ''
    selectedSupplier.value = null
    statusFilter.value = ''
    statusItems.value = []
    taxFilter.value = ''
    showFilterBucket.value = false
    isDecrypted.value = false
    loadCipherMap()
    quickQtyMap.value = loadQuickQtyMap()
    quickQtyOrder.value = loadQuickQtyOrder()
    focus()
    if (!enabledPriceLists.value.length) {
      fetchEnabledPriceLists()
    }
    // Rules are normally synced from the Dashboard; fetch them if this browser has none yet
    if (!discountRules.value?.length) refreshDiscountRuleCache()
    // Re-scope/refresh the shared cache to THIS modal's warehouse + price list.
    // The global cache may have been populated warehouse-less (e.g. by Dashboard),
    // which shows all-warehouse aggregate stock. preloadItems() only refetches when
    // the scope actually differs, so same-scope opens stay instant.
    // Jump from the items already in memory: awaiting the sync held the jump until its network
    // delta landed. Only an empty cache has nothing to jump to yet.
    const preload = preloadItems()
    if (!allItems.value.length) await preload
    // Let the query watcher's selectedIdx reset run before the jump below sets it
    await nextTick()
    if (!props.show) return
    const entered = props.initialQuery.trim().toLowerCase()
    const exact = entered && sourceItems.value.find(i => (i.item_code || '').toLowerCase() === entered)
    if (entered && !exact) {
      // No exact item code — treat as a failed barcode scan: pre-fill the search box
      query.value = props.initialQuery
      return
    }
    // Center the browse window on the entered item wherever it sits in the full list
    browseFocusCode.value = exact ? exact.item_code : props.focusItemCode
    if (browseFocusCode.value) {
      const idx = results.value.findIndex(i => i.item_code === browseFocusCode.value)
      if (idx >= 0) {
        selectedIdx.value = idx
        // Center the row so items above and below it are visible, rather
        // than the default minimal scroll-into-view.
        await centerRow(idx)
      }
    }
  } else {
    showDateModal.value = false
    showCreationModal.value = false
    showEditModal.value = false
    showSupplierModal.value = false
    selectedSupplier.value = null
    quickQtyMode.value = false
    qtyCellActive.value = false
  }
})

function handleQuickQtyCleared() {
  quickQtyMap.value = {}
  quickQtyOrder.value = []
}

onMounted(() => {
  window.addEventListener('wb-global-item-search', handleGlobalItemSearch)
  window.addEventListener('wb-quick-qty-cleared', handleQuickQtyCleared)
  window.addEventListener('keydown', onTypeToSearch, true)
  window.addEventListener('mousedown', onBucketOutsideClick)
  if (props.show) {
    loadCipherMap()
  }
})

onUnmounted(() => {
  window.removeEventListener('wb-global-item-search', handleGlobalItemSearch)
  window.removeEventListener('wb-quick-qty-cleared', handleQuickQtyCleared)
  window.removeEventListener('keydown', onTypeToSearch, true)
  window.removeEventListener('mousedown', onBucketOutsideClick)
})
</script>
