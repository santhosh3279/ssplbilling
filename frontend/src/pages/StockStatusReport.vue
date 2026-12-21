<template>
  <div class="flex min-h-screen flex-col bg-[var(--color-bg)]">
    <!-- Top Bar -->
    <header class="sticky top-0 z-40 border-b border-[var(--color-border)] bg-[var(--color-surface)] px-6 py-3">
      <div class="flex items-center justify-between">
        <div class="flex items-center gap-3">
          <button
            class="rounded-lg px-3 py-1.5 text-sm text-[var(--color-text-muted)] hover:bg-[var(--color-surface-raised)] hover:text-[var(--color-text)] transition-colors"
            @click="router.push('/reports')"
          >
            &larr; Back
          </button>
          <div>
            <h1 class="text-lg font-bold text-[var(--color-text)] uppercase tracking-wider">Stock Status Report</h1>
            <p class="text-xs text-[var(--color-text-muted)]">Real-time stock status with advanced filters</p>
          </div>
        </div>
        <div class="flex items-center gap-3">
          <span v-if="saveMsg" class="text-sm" :class="saveError ? 'text-[var(--color-danger)]' : 'text-[var(--color-success)]'">{{ saveMsg }}</span>
          <button
            v-if="dirtyCount"
            @click="discardEdits"
            :disabled="savingEdits"
            class="rounded-lg px-3 py-2 text-sm text-[var(--color-text-muted)] hover:bg-[var(--color-surface-raised)] hover:text-[var(--color-text)] transition-colors disabled:opacity-50"
          >
            Discard
          </button>
          <button
            v-if="stockFilters.suppliers.length === 1"
            @click="openSuggest"
            :disabled="loadingStockData || savingEdits || !filteredStockRows.length"
            title="Set the selected supplier's formulas for Safety Stock and Min Ord (Max Stock = their sum; saved on the Supplier) and fill the filtered items. Review, then Save."
            data-testid="stock-suggest-button"
            class="rounded-lg border border-[var(--color-border)] bg-[var(--color-bg)] px-3 py-2 text-sm font-semibold text-[var(--color-text)] hover:bg-[var(--color-surface-raised)] transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
          >
            Suggest
          </button>
          <button
            @click="openCopyEditor"
            :disabled="loadingStockData || savingEdits || !filteredStockRows[focusedRowIdx]"
            title="Copy the focused item's Pack Size and Schemes to other items. Review, then Save."
            data-testid="stock-copy-button"
            class="rounded-lg border border-[var(--color-border)] bg-[var(--color-bg)] px-3 py-2 text-sm font-semibold text-[var(--color-text)] hover:bg-[var(--color-surface-raised)] transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
          >
            Copy Pack / Schemes
          </button>
          <button
            @click="saveEdits"
            :disabled="savingEdits || !dirtyCount"
            title="Save Safety Stock / Max Stock / Min Ord / Pack / Schemes to Item master (Ctrl+S)"
            class="flex items-center gap-2 rounded-lg bg-[var(--color-info)] px-4 py-2 text-sm font-semibold text-white hover:bg-[var(--color-info)]/80 active:scale-95 transition-all disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {{ savingEdits ? 'Saving…' : `Save${dirtyCount ? ` (${dirtyCount})` : ''}` }}
          </button>
          <div ref="columnsBox" class="relative" data-columns-combo @keydown.esc="columnsOpen = false">
            <button
              type="button"
              class="rounded-lg border border-[var(--color-border)] px-3 py-2 text-sm font-semibold text-[var(--color-text)] hover:bg-[var(--color-surface-raised)] transition-colors"
              :class="hiddenCols.length ? 'bg-[var(--color-info)]/20' : 'bg-[var(--color-bg)]'"
              :aria-expanded="columnsOpen"
              data-testid="stock-columns-button"
              @click="columnsOpen = !columnsOpen"
            >
              Columns{{ hiddenCols.length ? ` (${COLUMNS.length - hiddenCols.length}/${COLUMNS.length})` : '' }} ▾
            </button>
            <div
              v-if="columnsOpen"
              class="absolute right-0 z-50 mt-1 w-72 rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] p-2 shadow-lg"
            >
              <label
                v-for="c in COLUMNS"
                :key="c.key"
                class="flex items-center gap-2 rounded px-2 py-1 select-none text-lg text-[var(--color-text)]"
                :class="c.locked ? 'opacity-60' : 'cursor-pointer hover:bg-[var(--color-surface-raised)]'"
              >
                <input
                  type="checkbox"
                  class="h-4 w-4 shrink-0"
                  :checked="isCol(c.key)"
                  :disabled="c.locked"
                  @change="toggleCol(c.key)"
                />
                <span>{{ c.label }}</span>
              </label>
              <button
                type="button"
                class="mt-1 w-full rounded px-2 py-1 text-left text-base text-[var(--color-text-muted)] underline hover:text-[var(--color-info)] disabled:opacity-50 disabled:no-underline"
                :disabled="!hiddenCols.length"
                @click="hiddenCols = []"
              >
                Show all columns
              </button>
            </div>
          </div>
          <button
            @click="exportStockReportToExcel"
            :disabled="loadingStockData || !stockReportRows.length"
            class="flex items-center gap-2 rounded-lg bg-[var(--color-success)] px-4 py-2 text-sm font-semibold text-white hover:bg-[var(--color-success)]/80 active:scale-95 transition-all disabled:opacity-50 disabled:cursor-not-allowed shadow-lg shadow-emerald-950/20"
          >
            <span>⬇</span> Export Excel
          </button>
        </div>
      </div>
    </header>

    <main class="flex-1 overflow-hidden flex flex-col p-6">
      <!-- Filters Row -->
      <div class="grid grid-cols-1 md:grid-cols-4 gap-4 bg-[var(--color-surface)] p-4 rounded-xl border border-[var(--color-border)] mb-4">
        <!-- Search -->
        <div>
          <label class="mb-1 block text-base font-semibold uppercase tracking-wider text-[var(--color-text-muted)]">Search Item</label>
          <input
            v-model="stockFilters.search"
            type="text"
            placeholder="Code or Name..."
            class="w-full rounded-lg border border-[var(--color-border)] bg-[var(--color-bg)] px-1.5 py-1 text-xl text-[var(--color-text)] focus:border-[var(--color-info)] focus:outline-none"
          />
        </div>

        <!-- Warehouse -->
        <div>
          <label class="mb-1 block text-base font-semibold uppercase tracking-wider text-[var(--color-text-muted)]">Warehouse</label>
          <select
            v-model="stockFilters.warehouse"
            class="w-full rounded-lg border border-[var(--color-border)] bg-[var(--color-bg)] px-1.5 py-1 text-xl text-[var(--color-text)] focus:border-[var(--color-info)] focus:outline-none"
          >
            <option value="">— All Warehouses —</option>
            <option v-for="wh in filterOptions.warehouses" :key="wh" :value="wh">{{ wh }}</option>
          </select>
        </div>

        <!-- Supplier -->
        <div>
          <label class="mb-1 block text-base font-semibold uppercase tracking-wider text-[var(--color-text-muted)]">
            Supplier
            <span
              v-if="filterOptions.suppliers?.length"
              class="ml-1 normal-case tabular-nums"
              title="Suppliers with at least one item, out of all enabled suppliers"
              data-testid="stock-supplier-count"
            >{{ filterOptions.suppliers.length.toLocaleString('en-IN') }} of {{ (filterOptions.total_suppliers ?? filterOptions.suppliers.length).toLocaleString('en-IN') }}</span>
            <span v-if="stockFilters.suppliers.length" class="ml-1 normal-case">· {{ stockFilters.suppliers.length }} selected</span>
          </label>
          <div class="relative" data-supplier-combo>
            <input
              v-model="supplierQuery"
              type="text"
              :placeholder="selectedSupplierNames || '— All Suppliers —'"
              :title="selectedSupplierNames || undefined"
              class="w-full text-ellipsis placeholder:text-[var(--color-text-muted)] rounded-lg border border-[var(--color-border)] bg-[var(--color-bg)] px-1.5 py-1 pr-7 text-xl text-[var(--color-text)] focus:border-[var(--color-info)] focus:outline-none"
              @focus="openSupplierList"
              @input="supplierOpen = true; supplierActiveIdx = 0"
              @keydown="onSupplierKeydown"
              @blur="closeSupplierList"
            />
            <button
              v-if="stockFilters.suppliers.length || supplierQuery"
              type="button"
              class="absolute right-1.5 top-1/2 -translate-y-1/2 text-lg text-[var(--color-text-muted)] hover:text-[var(--color-text)]"
              title="Clear all suppliers"
              @mousedown.prevent="clearSuppliers"
            >×</button>
            <ul
              v-if="supplierOpen && supplierMatches.length"
              class="supplier-list absolute z-30 mt-1 max-h-72 w-full overflow-y-auto rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] shadow-lg"
            >
              <li
                v-for="(sup, i) in supplierMatches"
                :key="sup.id"
                class="flex cursor-pointer items-center gap-2 px-2 py-1 text-lg text-[var(--color-text)]"
                :class="[
                  i === supplierActiveIdx
                    ? 'supplier-active bg-[var(--color-focus)] text-[var(--color-text-on-focus)]'
                    : selectedSupplierSet.has(sup.id) ? 'bg-[var(--color-surface-raised)]' : 'hover:bg-[var(--color-surface-raised)]',
                  selectedSupplierSet.has(sup.id) ? 'font-semibold' : ''
                ]"
                @mousedown.prevent="$event.detail < 2 && toggleSupplier(sup)"
                @mouseenter="supplierActiveIdx = i"
              >
                <input
                  type="checkbox"
                  tabindex="-1"
                  class="pointer-events-none h-4 w-4 shrink-0"
                  :checked="selectedSupplierSet.has(sup.id)"
                />
                <span class="truncate">
                  {{ sup.name }}
                  <span v-if="sup.name !== sup.id" class="ml-1 text-sm opacity-70">{{ sup.id }}</span>
                </span>
              </li>
            </ul>
          </div>
        </div>

        <!-- Options dropdown and Reset -->
        <div class="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 pt-5">
          <div ref="monthsBox" class="relative" data-months-combo @keydown.esc="monthsOpen = false">
            <button
              type="button"
              class="w-72 max-w-full truncate rounded-lg border border-[var(--color-border)] px-2 py-1 text-xl tabular-nums text-[var(--color-text)] focus:border-[var(--color-info)] focus:outline-none"
              :class="activeOptions ? 'bg-[var(--color-info)]/20' : 'bg-[var(--color-bg)]'"
              :title="activeOptions || undefined"
              :aria-expanded="monthsOpen"
              @click="monthsOpen = !monthsOpen"
            >
              Avg {{ avgMonths }}M · High Week {{ weekMonths }}M ▾
            </button>
            <div
              v-if="monthsOpen"
              class="absolute right-0 z-30 mt-1 w-72 space-y-2 rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] p-3 shadow-lg"
            >
              <label class="flex items-center justify-between gap-4 select-none text-xl text-[var(--color-text)]" title="Monthly avg = sales of last N months ÷ N">
                <span>Avg Months</span>
                <select
                  v-model="stockFilters.avgMonths"
                  class="w-20 rounded-lg border border-[var(--color-border)] bg-[var(--color-bg)] px-1.5 py-1 text-xl text-[var(--color-text)] focus:border-[var(--color-info)] focus:outline-none"
                >
                  <option v-for="n in 36" :key="n" :value="n">{{ n }}</option>
                </select>
              </label>
              <label class="flex items-center justify-between gap-4 select-none text-xl text-[var(--color-text)]" title="Highest Weekly Sale looks at the last N months">
                <span>High Week Months</span>
                <select
                  v-model="stockFilters.weekMonths"
                  class="w-20 rounded-lg border border-[var(--color-border)] bg-[var(--color-bg)] px-1.5 py-1 text-xl text-[var(--color-text)] focus:border-[var(--color-info)] focus:outline-none"
                >
                  <option v-for="n in 36" :key="n" :value="n">{{ n }}</option>
                </select>
              </label>
              <label class="flex items-center justify-between gap-4 cursor-pointer select-none text-xl text-[var(--color-text)]">
                <span>Negative Stock Only</span>
                <input
                  v-model="stockFilters.negativeOnly"
                  type="checkbox"
                  class="rounded border-[var(--color-border)] text-[var(--color-info)] focus:ring-[var(--color-info)] w-5 h-5"
                />
              </label>
              <label class="flex items-center justify-between gap-4 cursor-pointer select-none text-xl text-[var(--color-text)]">
                <span>Show Disabled Items</span>
                <input
                  v-model="stockFilters.showDisabled"
                  type="checkbox"
                  class="rounded border-[var(--color-border)] text-[var(--color-info)] focus:ring-[var(--color-info)] w-5 h-5"
                />
              </label>
            </div>
          </div>

          <button
            @click="resetStockFilters"
            class="text-base text-[var(--color-text-muted)] hover:text-[var(--color-info)] transition-colors underline"
          >
            Clear Filters
          </button>
        </div>
      </div>

      <!-- Item count: rows matching the filters, out of all rows loaded -->
      <div v-if="!loadingStockData" class="mb-2 text-lg text-[var(--color-text-muted)]" data-testid="stock-item-count">
        Showing <span class="font-bold tabular-nums text-[var(--color-text)]">{{ filteredStockRows.length.toLocaleString('en-IN') }}</span>
        <template v-if="filteredStockRows.length !== stockReportRows.length"> of {{ stockReportRows.length.toLocaleString('en-IN') }}</template>
        items
      </div>

      <!-- Report Data Table -->
      <div
        @scroll="handleScroll"
        class="flex-1 overflow-auto rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] shadow-lg"
      >
        <div v-if="loadingStockData" class="flex h-64 items-center justify-center">
          <div class="flex flex-col items-center gap-3">
            <div class="h-10 w-10 animate-spin rounded-full border-4 border-[var(--color-border)] border-t-violet-500"></div>
            <p class="text-sm text-[var(--color-text-muted)] font-medium">Fetching stock status...</p>
          </div>
        </div>
        
        <div v-else-if="!filteredStockRows.length" class="flex h-64 flex-col items-center justify-center text-[var(--color-text-muted)]">
          <span class="text-4xl mb-2">📭</span>
          <p class="text-sm">No items found matching the selected filters.</p>
        </div>

        <table v-else class="stock-grid w-full border-collapse text-left text-xl whitespace-nowrap">
          <thead class="sticky top-0 bg-[var(--color-lowlight)] border-b border-[var(--color-border)] z-10 text-[var(--color-text)]">
            <tr>
              <th v-if="isCol('row_index')" class="px-2 py-1.5 font-semibold text-right" title="Row number in the filtered list">#</th>
              <th class="px-2 py-1.5 font-semibold">Item Code</th>
              <th v-if="isCol('item_name')" class="px-2 py-1.5 font-semibold">Item Name</th>
              <th v-if="isCol('actual_stock')" class="px-2 py-1.5 font-semibold text-right" title="Book stock + draft purchases − draft sales">Actual Stock</th>
              <th v-if="isCol('avg_order_qty')" class="order-col order-col-first px-2 py-1.5 font-semibold text-right" :title="`Average qty per purchase invoice in the last ${avgMonths} months (submitted, returns excluded)`">Avg Ord ({{ avgMonths }}M)</th>
              <th v-if="isCol('last_order_qty')" class="order-col order-col-last px-2 py-1.5 font-semibold text-right" title="Qty on the latest purchase invoice (submitted, returns excluded); hover a cell for date / supplier">Last Ord</th>
              <th v-if="isCol('weekly_avg_sales')" class="sales-col-1 px-2 py-1.5 font-semibold text-right" title="Weekly Avg Sales: net qty sold in last 4 weeks ÷ 4">WAS</th>
              <th v-if="isCol('monthly_avg_sales')" class="sales-col-2 px-2 py-1.5 font-semibold text-right" :title="`Monthly Avg Sales: net qty sold in last ${avgMonths} months ÷ ${avgMonths}`">MAS({{ avgMonths }}M)</th>
              <th v-if="isCol('highest_weekly_sales')" class="sales-col-3 px-2 py-1.5 font-semibold text-right" :title="`Highest Weekly Sale: most net qty sold in any one 7-day week of the last ${weekMonths} months`">HWS({{ weekMonths }}M)</th>
              <th v-if="isCol('highest_monthly_sales')" class="sales-col-4 px-2 py-1.5 font-semibold text-right" :title="`Highest Monthly Sale: most net qty sold in any one calendar month of the last ${avgMonths} (incl. current month)`">HMS({{ avgMonths }}M)</th>
              <th v-if="isCol('safety_stock')" class="px-2 py-1.5 font-semibold text-right">Safety Stock</th>
              <th v-if="isCol('max_stock')" class="px-2 py-1.5 font-semibold text-right">Max Stock</th>
              <th v-if="isCol('min_order_qty')" class="px-2 py-1.5 font-semibold text-right" title="Minimum order qty (Item master)">Min Ord</th>
              <th v-if="isCol('pack_size')" class="px-2 py-1.5 font-semibold text-right" title="Units per case (Item master)">Pack</th>
              <th v-if="isCol('schemes')" class="px-2 py-1.5 font-semibold" title="Active schemes valid today (Item master): min qty + free, or min qty @ discount">Schemes</th>
              <th v-if="isCol('stock_uom')" class="px-2 py-1.5 font-semibold">UOM</th>
              <th v-if="isCol('suppliers')" class="px-2 py-1.5 font-semibold">Linked Suppliers</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-[var(--color-border)] text-[1.40625rem] text-[var(--color-text)] font-mono">
            <tr
              v-for="(row, idx) in displayedStockRows"
              :key="row.item_code"
              class="transition-colors"
              :class="[
                focusedRowIdx === idx ? 'stock-row-focused bg-[var(--color-focus)] text-[var(--color-text-on-focus)] font-bold shadow-sm' : 'hover:bg-[var(--color-surface-raised)]/30',
                row.disabled && focusedRowIdx !== idx ? 'stock-row-disabled' : ''
              ]"
              :title="row.disabled ? 'Disabled item' : 'Enter / double-click: Stock Ledger'"
              @click="focusedRowIdx = idx"
              @dblclick="$event.target.closest('input') || openLedgerDates(idx)"
            >
              <td v-if="isCol('row_index')" class="px-2 py-1 text-right tabular-nums" :class="focusedRowIdx === idx ? '' : 'text-[var(--color-text-muted)]'">{{ idx + 1 }}</td>
              <td class="px-2 py-1 font-bold">{{ row.item_code }}</td>
              <td v-if="isCol('item_name')" class="px-2 py-1 font-sans">{{ row.item_name }}</td>
              <!-- Stock that includes drafts shows green; the book + draft breakdown is in the hover tooltip. Negative stays red. -->
              <td
                v-if="isCol('actual_stock')"
                class="px-2 py-1 text-right font-semibold tabular-nums"
                :class="focusedRowIdx === idx ? '' : row.actual_stock < 0 ? 'text-[var(--color-danger)]' : hasDrafts(row) ? 'text-[var(--color-success)]' : ''"
                :title="hasDrafts(row) ? `Book ${fmt(row.book_stock)} + draft purchase ${fmt(row.draft_purchase)} − draft sales ${fmt(row.draft_sales)}` : undefined"
              >{{ fmt(row.actual_stock) }}</td>
              <td v-if="isCol('avg_order_qty')" class="order-col order-col-first px-2 py-1 text-right tabular-nums">{{ fmt(row.avg_order_qty) }}</td>
              <td
                v-if="isCol('last_order_qty')"
                class="order-col order-col-last px-2 py-1 text-right tabular-nums"
                :title="row.last_order_date ? `${row.last_order_date} · ${row.last_order_supplier} · ${row.last_order_invoice}` : 'No purchase invoice'"
              >{{ fmt(row.last_order_qty) }}</td>
              <td v-if="isCol('weekly_avg_sales')" class="sales-col-1 px-2 py-1 text-right tabular-nums">{{ fmt(row.weekly_avg_sales) }}</td>
              <td v-if="isCol('monthly_avg_sales')" class="sales-col-2 px-2 py-1 text-right tabular-nums">{{ fmt(row.monthly_avg_sales) }}</td>
              <td v-if="isCol('highest_weekly_sales')" class="sales-col-3 px-2 py-1 text-right tabular-nums">{{ fmt(row.highest_weekly_sales) }}</td>
              <td v-if="isCol('highest_monthly_sales')" class="sales-col-4 px-2 py-1 text-right tabular-nums">{{ fmt(row.highest_monthly_sales) }}</td>
              <td v-for="f in visibleEditFields" :key="f" class="px-1 py-0.5 text-right">
                <input
                  v-model.number="row[f]"
                  type="number"
                  min="0"
                  step="any"
                  :data-edit-field="f"
                  :data-row-idx="idx"
                  :title="row._suggestBasis || undefined"
                  class="w-[6rem] rounded border px-1.5 py-0.5 text-right text-[1.40625rem] tabular-nums focus:border-[var(--color-info)] focus:outline-none"
                  :class="isFieldDirty(row, f)
                    ? 'border-[var(--color-warning)] bg-[var(--color-warning)]/20 text-[var(--color-text)]'
                    : 'border-transparent bg-transparent text-inherit hover:border-[var(--color-border)]'"
                  @focus="focusedRowIdx = idx; $event.target.select()"
                  @input="markEdited(row)"
                />
              </td>
              <td
                v-if="isCol('schemes')"
                class="px-2 py-1 font-sans max-w-xs truncate cursor-pointer hover:underline"
                :class="isSchemesDirty(row) ? 'bg-[var(--color-warning)]/20' : ''"
                :title="(row.schemes?.length ? row.schemes.map(schemeDetail).join('\n') + '\n' : '') + 'Click to edit schemes'"
                data-testid="stock-schemes-cell"
                @click.stop="focusedRowIdx = idx; openSchemeEditor(row)"
              >
                <template v-if="row.schemes?.length">{{ row.schemes.map(schemeLabel).join(' · ') }}</template>
                <span v-else class="opacity-40">+ add</span>
              </td>
              <td v-if="isCol('stock_uom')" class="px-2 py-1 font-sans uppercase tracking-wider" :class="focusedRowIdx === idx ? '' : 'text-[var(--color-text-muted)]'">{{ row.stock_uom }}</td>
              <td v-if="isCol('suppliers')" class="px-2 py-1 font-sans max-w-xs truncate" :title="row.suppliers">{{ row.suppliers || '—' }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </main>

    <SuggestPanel
      v-if="suggestOpen"
      :item-count="filteredStockRows.length"
      :rows="filteredStockRows"
      :preview-row="suggestPreviewRow"
      :avg-months="avgMonths"
      :week-months="weekMonths"
      :supplier="suggestSupplier"
      :supplier-name="suggestSupplierName"
      :supplier-params="suggestSupplierParams"
      :visible-fields="visibleSuggestFields"
      @close="suggestOpen = false"
      @apply="applySuggest"
      @supplier-params="setSuggestSupplierParams"
    />

    <!-- Schemes of one item: edited here, written by Save with the other edits -->
    <div
      v-if="schemeEdit"
      class="fixed inset-0 z-[60] flex items-center justify-center bg-black/40"
      @mousedown.self="closeSchemeEditor"
    >
      <div
        class="flex max-h-[90vh] w-[min(90rem,96vw)] flex-col overflow-hidden rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] shadow-2xl"
        data-testid="stock-scheme-editor"
        @keydown.esc.stop.prevent="closeSchemeEditor"
      >
        <div class="flex items-start justify-between border-b border-[var(--color-border)] px-5 py-3">
          <div>
            <h2 class="text-xl font-bold text-[var(--color-text)]">Schemes — {{ schemeEdit.row.item_code }}</h2>
            <p class="text-base text-[var(--color-text-muted)]">{{ schemeEdit.row.item_name }} · saved to the Item master with Save</p>
          </div>
          <button type="button" class="text-2xl leading-none text-[var(--color-text-muted)] hover:text-[var(--color-text)]" @click="closeSchemeEditor">✕</button>
        </div>
        <div class="flex-1 overflow-y-auto px-5 py-4">
          <p v-if="schemeEdit.loading" class="text-lg text-[var(--color-text-muted)]">Loading schemes…</p>
          <p v-else-if="schemeEdit.error" class="text-lg text-[var(--color-danger)]">{{ schemeEdit.error }}</p>
          <template v-else>
            <div class="mb-2 flex justify-end">
              <button type="button" data-testid="stock-scheme-add" class="text-lg font-bold text-[var(--color-info)]" @click="schemesTableRef?.addRow()">+ Add Scheme</button>
            </div>
            <SchemesTable ref="schemesTableRef" v-model="schemeEdit.draft" :suppliers="schemeEdit.suppliers" />
            <p class="mt-2 text-base text-[var(--color-text-muted)]">Rows without a Min Qty are dropped. Only active schemes valid today show in the report and count for Suggest.</p>
          </template>
        </div>
        <div class="flex justify-end gap-3 border-t border-[var(--color-border)] px-5 py-3">
          <button type="button" class="rounded-lg px-4 py-2 text-lg text-[var(--color-text-muted)] hover:bg-[var(--color-surface-raised)]" @click="closeSchemeEditor">Cancel</button>
          <button
            type="button"
            data-testid="stock-scheme-done"
            class="rounded-lg bg-[var(--color-info)] px-5 py-2 text-lg font-semibold text-white hover:bg-[var(--color-info)]/80 disabled:opacity-50"
            :disabled="schemeEdit.loading || !!schemeEdit.error || !!schemeDraftError"
            :title="schemeDraftError || undefined"
            @click="finishSchemeEdit"
          >Done</button>
        </div>
      </div>
    </div>

    <!-- Copy the focused item's pack size / schemes to other items: unsaved edits, written by Save -->
    <div
      v-if="copyEdit"
      class="fixed inset-0 z-[60] flex items-center justify-center bg-black/40"
      @mousedown.self="closeCopyEditor"
    >
      <div
        class="flex max-h-[90vh] w-[min(56rem,96vw)] flex-col overflow-hidden rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] shadow-2xl"
        data-testid="stock-copy-editor"
      >
        <div class="flex items-start justify-between border-b border-[var(--color-border)] px-5 py-3">
          <div class="min-w-0">
            <h2 class="text-xl font-bold text-[var(--color-text)]">Copy from {{ copyEdit.source.item_code }}</h2>
            <p class="truncate text-base text-[var(--color-text-muted)]">{{ copyEdit.source.item_name }}</p>
          </div>
          <button type="button" class="text-2xl leading-none text-[var(--color-text-muted)] hover:text-[var(--color-text)]" @click="closeCopyEditor">✕</button>
        </div>
        <div class="space-y-3 border-b border-[var(--color-border)] px-5 py-3">
          <label class="flex cursor-pointer items-center gap-3 select-none text-lg text-[var(--color-text)]">
            <input v-model="copyEdit.pack" type="checkbox" class="h-5 w-5" data-testid="stock-copy-pack" />
            <span>Pack Size <span class="font-mono font-bold">{{ fmt(copyEdit.source.pack_size) }}</span></span>
          </label>
          <label class="flex cursor-pointer items-start gap-3 select-none text-lg text-[var(--color-text)]">
            <input v-model="copyEdit.schemes" type="checkbox" class="mt-1 h-5 w-5" data-testid="stock-copy-schemes" />
            <span>
              Schemes — replaces each target's schemes
              <span class="block text-base text-[var(--color-text-muted)]">
                {{ copySourceSchemesText }}
              </span>
            </span>
          </label>
          <input
            v-model="copyEdit.query"
            type="text"
            placeholder="Filter target items by code or name…"
            data-testid="stock-copy-search"
            class="w-full rounded-lg border border-[var(--color-border)] bg-[var(--color-bg)] px-2 py-1 text-lg text-[var(--color-text)] focus:border-[var(--color-info)] focus:outline-none"
          />
          <div class="flex items-center gap-4 text-base">
            <button type="button" class="text-[var(--color-info)] underline disabled:opacity-50" :disabled="!copyMatches.length" @click="selectCopyMatches(true)">
              Select all shown ({{ copyMatches.length.toLocaleString('en-IN') }})
            </button>
            <button type="button" class="text-[var(--color-text-muted)] underline disabled:opacity-50" :disabled="!copyEdit.selected.length" @click="selectCopyMatches(false)">
              Unselect shown
            </button>
            <span class="ml-auto text-[var(--color-text-muted)]">{{ copyEdit.selected.length.toLocaleString('en-IN') }} selected</span>
          </div>
        </div>
        <div class="flex-1 overflow-y-auto px-3 py-2">
          <p v-if="!copyMatches.length" class="px-2 py-4 text-lg text-[var(--color-text-muted)]">No other items in the current list match.</p>
          <label
            v-for="r in copyMatches.slice(0, COPY_LIST_LIMIT)"
            :key="r.item_code"
            class="flex cursor-pointer items-center gap-3 rounded px-2 py-1 text-lg text-[var(--color-text)] hover:bg-[var(--color-surface-raised)]"
            :class="copySelectedSet.has(r.item_code) ? 'bg-[var(--color-surface-raised)] font-semibold' : ''"
          >
            <input type="checkbox" class="h-4 w-4 shrink-0" :checked="copySelectedSet.has(r.item_code)" @change="toggleCopyTarget(r.item_code)" />
            <span class="font-mono">{{ r.item_code }}</span>
            <span class="truncate font-sans">{{ r.item_name }}</span>
            <span class="ml-auto shrink-0 text-base text-[var(--color-text-muted)]">
              Pack {{ fmt(r.pack_size) }}<template v-if="r.schemes?.length"> · {{ r.schemes.map(schemeLabel).join(' · ') }}</template>
            </span>
          </label>
          <p v-if="copyMatches.length > COPY_LIST_LIMIT" class="px-2 py-2 text-base text-[var(--color-text-muted)]">
            Showing first {{ COPY_LIST_LIMIT }} of {{ copyMatches.length.toLocaleString('en-IN') }}: filter to narrow, or use Select all shown.
          </p>
        </div>
        <div class="flex items-center justify-end gap-3 border-t border-[var(--color-border)] px-5 py-3">
          <span v-if="copyEdit.error" class="mr-auto text-base text-[var(--color-danger)]">{{ copyEdit.error }}</span>
          <button type="button" class="rounded-lg px-4 py-2 text-lg text-[var(--color-text-muted)] hover:bg-[var(--color-surface-raised)]" @click="closeCopyEditor">Cancel</button>
          <button
            type="button"
            data-testid="stock-copy-apply"
            class="rounded-lg bg-[var(--color-info)] px-5 py-2 text-lg font-semibold text-white hover:bg-[var(--color-info)]/80 disabled:opacity-50"
            :disabled="copyEdit.busy || !copyEdit.selected.length || !(copyEdit.pack || copyEdit.schemes)"
            @click="applyCopy"
          >{{ copyEdit.busy ? 'Copying…' : `Copy to ${copyEdit.selected.length} item${copyEdit.selected.length === 1 ? '' : 's'}` }}</button>
        </div>
      </div>
    </div>

    <!-- Enter on a row: pick a date range, then open that item's Stock Ledger -->
    <div v-if="ledgerItem" class="fixed inset-0 z-[60]">
      <DateFilter
        :show="true"
        :customer-name="`${ledgerItem.item_code} — ${ledgerItem.item_name}`"
        @close="ledgerItem = null"
        @confirm="openItemLedger"
      />
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, onUnmounted, nextTick } from 'vue'
import { useRouter } from 'vue-router'
import { fetchStockReportFilters, fetchStockReportData, frappeGet, frappePost } from '../api.js'
import ExcelJS from 'exceljs'
import DateFilter from '../components/DateFilter.vue'
import SuggestPanel from '../components/SuggestPanel.vue'
import SchemesTable from '../components/SchemesTable.vue'
import { schemeLabel, suggestRow } from '../utils/suggestFormula.js'
import { isSubwindowActive } from '../services/shortcutManager'

const router = useRouter()

const loadingStockData = ref(false)
const stockReportRows = ref([])
const focusedRowIdx = ref(-1)
const maxDisplayed = ref(100)
const filterOptions = ref({ warehouses: [], suppliers: [] })

// Inline-editable Item master fields. `originals` holds each edited item's values as loaded, so a row
// is dirty only while some field differs from what the Item master has.
const EDIT_FIELDS = ['safety_stock', 'max_stock', 'min_order_qty', 'pack_size']
// The fields Suggest fills (pack size is edited by hand only).
const SUGGEST_FIELDS = ['safety_stock', 'max_stock', 'min_order_qty']
const originals = ref({})
const savingEdits = ref(false)
const saveMsg = ref('')
const saveError = ref(false)

function num(v) {
  const n = Number(v)
  return Number.isFinite(n) ? n : 0
}

function isFieldDirty(row, f) {
  const orig = originals.value[row.item_code]
  return !!orig && num(row[f]) !== num(orig[f])
}

function markEdited(row) {
  if (!originals.value[row.item_code]) {
    // First edit: the input already changed row[f], so rebuild the original from the loaded copy.
    const loaded = loadedValues.get(row.item_code) || {}
    originals.value[row.item_code] = { ...loaded }
  }
  saveMsg.value = ''
}

const dirtyRows = computed(() =>
  stockReportRows.value.filter(r =>
    (originals.value[r.item_code] && EDIT_FIELDS.some(f => isFieldDirty(r, f))) || isSchemesDirty(r))
)

// ─── Scheme editing ─────────────────────────────────────────────────────────
// An item's full scheme list (inactive / expired too) is fetched when its editor first opens and kept on
// row._allSchemes; schemeOriginals holds it as loaded (JSON), so the row is dirty while they differ.
// row.schemes stays the active-today subset the column and Suggest use.
const schemeOriginals = ref({})
const schemeEdit = ref(null)
const schemesTableRef = ref(null)

function normalizeSchemes(list) {
  return (list || [])
    .filter(s => num(s.min_qty) > 0)
    .map(s => {
      const free = s.scheme_type === 'Free Qty'
      return {
        active: s.active ? 1 : 0,
        supplier: s.supplier || '',
        scheme_type: s.scheme_type || 'Free Qty',
        min_qty: num(s.min_qty),
        free_qty: free ? num(s.free_qty) : 0,
        discount_value: free ? 0 : num(s.discount_value),
        valid_from: s.valid_from || '',
        valid_to: s.valid_to || '',
        remarks: s.remarks || ''
      }
    })
}

function todayStr() {
  const d = new Date()
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

// Same rule as the server: active, and today inside Valid From / Valid To; smallest min qty first.
function activeSchemes(list) {
  const today = todayStr()
  return normalizeSchemes(list)
    .filter(s => s.active && (!s.valid_from || s.valid_from <= today) && (!s.valid_to || s.valid_to >= today))
    .sort((a, b) => a.min_qty - b.min_qty)
}

function isSchemesDirty(row) {
  const orig = schemeOriginals.value[row.item_code]
  return orig !== undefined && JSON.stringify(normalizeSchemes(row._allSchemes)) !== orig
}

async function openSchemeEditor(row) {
  const suppliers = [
    ...String(row.suppliers || '').split(',').map(x => x.trim()),
    ...stockFilters.value.suppliers
  ].filter(Boolean)
  const token = Symbol('scheme-edit')
  const edit = { token, row, suppliers, draft: [], loading: true, error: '' }
  schemeEdit.value = edit
  try {
    if (schemeOriginals.value[row.item_code] === undefined) {
      const list = await frappeGet('ssplbilling.api.item_api.get_item_schemes', { item_code: row.item_code })
      row._allSchemes = normalizeSchemes(list)
      schemeOriginals.value[row.item_code] = JSON.stringify(row._allSchemes)
    }
    if (schemeEdit.value?.token !== token) return // closed or another item opened meanwhile
    schemeEdit.value = { ...edit, draft: row._allSchemes.map(s => ({ ...s })), loading: false }
  } catch (err) {
    console.error('Failed to load item schemes:', err)
    if (schemeEdit.value?.token === token) {
      schemeEdit.value = { ...edit, loading: false, error: err?.message || 'Could not load schemes' }
    }
  }
}

const schemeDraftError = computed(() => {
  const bad = (schemeEdit.value?.draft || []).find(s => s.valid_from && s.valid_to && s.valid_to < s.valid_from)
  return bad ? `Scheme ${bad.min_qty || ''}: Valid To is before Valid From` : ''
})

function finishSchemeEdit() {
  const edit = schemeEdit.value
  if (!edit || edit.loading || edit.error || schemeDraftError.value) return
  edit.row._allSchemes = normalizeSchemes(edit.draft)
  edit.row.schemes = activeSchemes(edit.row._allSchemes)
  saveMsg.value = ''
  schemeEdit.value = null
}

function closeSchemeEditor() {
  schemeEdit.value = null
}

// Loads the full scheme list (inactive / expired too) of rows not loaded yet, in one call, so they can
// be compared against their originals (dirty) and restored by Discard.
async function loadAllSchemes(rows) {
  const missing = rows.filter(r => schemeOriginals.value[r.item_code] === undefined)
  if (!missing.length) return
  const byItem = await frappePost('ssplbilling.api.item_api.get_items_schemes', {
    item_codes: JSON.stringify(missing.map(r => r.item_code))
  })
  for (const r of missing) {
    if (schemeOriginals.value[r.item_code] !== undefined) continue // loaded meanwhile
    r._allSchemes = normalizeSchemes(byItem?.[r.item_code])
    schemeOriginals.value[r.item_code] = JSON.stringify(r._allSchemes)
  }
}

// ─── Copy pack size / schemes from the focused item to others ───────────────
// Targets get unsaved edits (same as typing them), so they are reviewed and written by Save.
const COPY_LIST_LIMIT = 300
const copyEdit = ref(null)

const copySelectedSet = computed(() => new Set(copyEdit.value?.selected || []))

const copyMatches = computed(() => {
  const edit = copyEdit.value
  if (!edit) return []
  const words = edit.query.trim().toLowerCase().split(/\s+/).filter(Boolean)
  return filteredStockRows.value.filter(r => {
    if (r.item_code === edit.source.item_code) return false
    const text = `${r.item_code} ${r.item_name || ''}`.toLowerCase()
    return words.every(w => text.includes(w))
  })
})

const copySourceSchemesText = computed(() => {
  const edit = copyEdit.value
  if (!edit) return ''
  if (edit.loadingSource) return 'Loading schemes…'
  const list = edit.source._allSchemes || []
  if (!list.length) return 'None: the targets\' schemes will be cleared'
  const inactive = list.length - activeSchemes(list).length
  return list.map(schemeLabel).join(' · ') + (inactive ? ` (${inactive} inactive / not valid today, copied too)` : '')
})

async function openCopyEditor() {
  const source = filteredStockRows.value[focusedRowIdx.value]
  if (!source) return
  const token = Symbol('copy-edit')
  copyEdit.value = { token, source, pack: true, schemes: true, query: '', selected: [], busy: false, error: '', loadingSource: true }
  try {
    await loadAllSchemes([source])
  } catch (err) {
    console.error('Failed to load source schemes:', err)
    if (copyEdit.value?.token === token) copyEdit.value.error = err?.message || 'Could not load schemes'
  } finally {
    if (copyEdit.value?.token === token) copyEdit.value.loadingSource = false
  }
}

function closeCopyEditor() {
  if (copyEdit.value?.busy) return
  copyEdit.value = null
}

function toggleCopyTarget(code) {
  const edit = copyEdit.value
  edit.selected = edit.selected.includes(code) ? edit.selected.filter(c => c !== code) : [...edit.selected, code]
}

// Selects (or unselects) every item the filter matches, not only the rows drawn in the list.
function selectCopyMatches(on) {
  const edit = copyEdit.value
  const codes = new Set(copyMatches.value.map(r => r.item_code))
  edit.selected = on
    ? [...new Set([...edit.selected, ...codes])]
    : edit.selected.filter(c => !codes.has(c))
}

async function applyCopy() {
  const edit = copyEdit.value
  if (!edit || edit.busy || edit.loadingSource || !(edit.pack || edit.schemes)) return
  const wanted = copySelectedSet.value
  const targets = stockReportRows.value.filter(r => wanted.has(r.item_code) && r.item_code !== edit.source.item_code)
  if (!targets.length) return
  edit.busy = true
  edit.error = ''
  try {
    if (edit.schemes) await loadAllSchemes([edit.source, ...targets])
  } catch (err) {
    console.error('Failed to load target schemes:', err)
    edit.busy = false
    edit.error = err?.message || 'Could not load the targets\' schemes'
    return
  }
  const pack = num(edit.source.pack_size)
  const schemes = normalizeSchemes(edit.source._allSchemes)
  for (const r of targets) {
    if (edit.pack) {
      markEdited(r)
      r.pack_size = pack
    }
    if (edit.schemes) {
      r._allSchemes = schemes.map(s => ({ ...s }))
      r.schemes = activeSchemes(r._allSchemes)
    }
  }
  const what = [edit.pack && 'pack size', edit.schemes && 'schemes'].filter(Boolean).join(' and ')
  saveError.value = false
  saveMsg.value = `Copied ${what} of ${edit.source.item_code} to ${targets.length} item${targets.length === 1 ? '' : 's'}: review, then Save`
  copyEdit.value = null
}
const dirtyCount = computed(() => dirtyRows.value.length)

// Snapshot of the editable fields as last loaded / saved, keyed by item_code.
let loadedValues = new Map()
function snapshotLoaded(rows) {
  loadedValues = new Map(rows.map(r => [r.item_code, Object.fromEntries(EDIT_FIELDS.map(f => [f, num(r[f])]))]))
}

function discardEdits() {
  for (const r of stockReportRows.value) {
    const orig = originals.value[r.item_code]
    if (orig) for (const f of EDIT_FIELDS) r[f] = orig[f]
    delete r._suggestBasis
    const schemesOrig = schemeOriginals.value[r.item_code]
    if (schemesOrig !== undefined) {
      r._allSchemes = JSON.parse(schemesOrig)
      r.schemes = activeSchemes(r._allSchemes)
    }
  }
  originals.value = {}
  saveMsg.value = ''
}

async function saveEdits() {
  const rows = dirtyRows.value
  if (!rows.length || savingEdits.value) return
  savingEdits.value = true
  saveMsg.value = ''
  saveError.value = false
  try {
    await frappePost('ssplbilling.api.purchase_api.update_items_order_quantities', {
      items: JSON.stringify(rows.map(r => ({
        item_code: r.item_code,
        safety_stock: num(r.safety_stock),
        custom_max_stock: num(r.max_stock),
        min_order_qty: num(r.min_order_qty),
        custom_pack_size: num(r.pack_size),
        // The whole list replaces the item's schemes, so only send it when it was edited.
        ...(isSchemesDirty(r) ? { schemes: normalizeSchemes(r._allSchemes) } : {})
      })))
    })
    for (const r of rows) {
      for (const f of EDIT_FIELDS) r[f] = num(r[f])
      loadedValues.set(r.item_code, Object.fromEntries(EDIT_FIELDS.map(f => [f, r[f]])))
      if (schemeOriginals.value[r.item_code] !== undefined) {
        schemeOriginals.value[r.item_code] = JSON.stringify(normalizeSchemes(r._allSchemes))
      }
    }
    originals.value = {}
    saveMsg.value = `Saved ${rows.length} item${rows.length === 1 ? '' : 's'}`
  } catch (err) {
    console.error('Failed to save item quantities:', err)
    saveError.value = true
    saveMsg.value = err?.message || 'Save failed'
  } finally {
    savingEdits.value = false
  }
}

function schemeDetail(s) {
  return `${schemeLabel(s)} · ${s.supplier || 'any supplier'}`
}

// Suggest panel: formulas for Safety Stock and Min Ord (Max Stock = their sum), applied to every
// filtered row as unsaved edits. The one selected supplier's lead time / order cycle (LT / CYCLE) are
// read fresh when the panel opens: the supplier may have been edited since the report loaded.
const suggestOpen = ref(false)
const suggestSupplier = ref('')
const suggestSupplierParams = ref(null)

const suggestSupplierName = computed(() =>
  filterOptions.value.suppliers?.find(s => s.id === suggestSupplier.value)?.name || suggestSupplier.value)

const suggestPreviewRow = computed(() =>
  filteredStockRows.value[focusedRowIdx.value] || filteredStockRows.value[0] || null)

async function openSuggest() {
  // Suggest is offered only with exactly one supplier selected: its formulas and LT / CYCLE are used.
  const sups = stockFilters.value.suppliers
  if (sups.length !== 1) return
  const supplier = sups[0]
  suggestSupplier.value = supplier
  suggestSupplierParams.value = null
  suggestOpen.value = true
  try {
    const p = await frappeGet('ssplbilling.api.purchase_api.get_supplier_ordering_params', { supplier })
    if (suggestSupplier.value !== supplier) return
    setSuggestSupplierParams(p)
  } catch (err) {
    // Closed rather than opened on defaults: Apply would then save the defaults over the supplier's formulas.
    console.error('Failed to read supplier lead time / order cycle / formulas:', err)
    if (suggestSupplier.value !== supplier) return
    suggestOpen.value = false
    saveError.value = true
    saveMsg.value = 'Could not read the supplier\'s Suggest settings. Try again.'
  }
}

// Lead time / order cycle read or saved for the selected supplier: copied onto every row (LT / CYCLE).
function setSuggestSupplierParams(p) {
  for (const r of stockReportRows.value) {
    r.lead_time_days = p.lead_time_days
    r.order_cycle_days = p.order_cycle_days
  }
  suggestSupplierParams.value = p
}

function applySuggest(opts) {
  suggestOpen.value = false
  const fields = visibleSuggestFields.value
  let done = 0
  let noSales = 0
  let invalid = 0
  for (const row of filteredStockRows.value) {
    const res = suggestRow(row, opts)
    if (res.skip === 'sales') { noSales++; continue }
    if (res.skip === 'invalid') { invalid++; continue }
    markEdited(row)
    for (const f of fields) row[f] = res.values[f]
    const v = res.values
    row._suggestBasis = `Safety = ${opts.text.safety} → ${v.safety_stock}`
      + ` · Min Ord = ${opts.text.minOrd} → ${v.min_order_qty}${res.scheme ? ` (scheme ${schemeLabel(res.scheme)}${res.schemeMet ? ' already earned' : ''})` : ''}`
      + ` · Max = ${v.max_stock}`
      + ` · round ${opts.round === 'pack' ? 'pack size' : opts.round}`
    done++
  }
  const skipped = [noSales && `${noSales} without sales`, invalid && `${invalid} with no result`]
    .filter(Boolean).join(', ')
  saveError.value = !done
  saveMsg.value = `Suggested ${done} item${done === 1 ? '' : 's'}${skipped ? ` · skipped ${skipped}` : ''}`
}

const stockFilters = ref({
  search: '',
  warehouse: '',
  suppliers: [],
  negativeOnly: false,
  showDisabled: true,
  avgMonths: 6,
  weekMonths: 12
})

// Searchable multi-supplier filter: typing filters the list by name or id; clicking / Enter toggles a
// supplier in stockFilters.suppliers (ids). The list stays open so several can be picked in a row.
const supplierQuery = ref('')
const supplierOpen = ref(false)
const supplierActiveIdx = ref(0)

const selectedSupplierSet = computed(() => new Set(stockFilters.value.suppliers))

// Shown greyed in the search box while nothing is typed.
const selectedSupplierNames = computed(() => {
  const selected = selectedSupplierSet.value
  return (filterOptions.value.suppliers || []).filter(s => selected.has(s.id)).map(s => s.name || s.id).join(', ')
})

// Every typed word must appear somewhere in the name or id ("sev hy" finds "Sevana Hygiene").
// Selected suppliers come first, so they can be seen and unticked at the top of the list.
const supplierMatches = computed(() => {
  const words = supplierQuery.value.trim().toLowerCase().split(/\s+/).filter(Boolean)
  const list = (filterOptions.value.suppliers || []).filter(s => {
    const text = `${s.name || ''} ${s.id}`.toLowerCase()
    return words.every(w => text.includes(w))
  })
  const selected = selectedSupplierSet.value
  return [...list.filter(s => selected.has(s.id)), ...list.filter(s => !selected.has(s.id))]
})

function openSupplierList() {
  supplierOpen.value = true
  supplierActiveIdx.value = 0
}

function closeSupplierList() {
  supplierOpen.value = false
  supplierQuery.value = ''
}

function toggleSupplier(sup) {
  const list = stockFilters.value.suppliers
  stockFilters.value.suppliers = list.includes(sup.id) ? list.filter(id => id !== sup.id) : [...list, sup.id]
  // The row moves to / from the top group: keep the highlight on it.
  supplierActiveIdx.value = Math.max(0, supplierMatches.value.findIndex(s => s.id === sup.id))
}

function clearSuppliers() {
  stockFilters.value.suppliers = []
  supplierQuery.value = ''
}

function scrollActiveSupplier() {
  nextTick(() => {
    const el = document.querySelector('.supplier-list .supplier-active')
    if (el) el.scrollIntoView({ block: 'nearest' })
  })
}

function onSupplierKeydown(e) {
  const len = supplierMatches.value.length
  if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
    e.preventDefault()
    if (!supplierOpen.value) return openSupplierList()
    if (!len) return
    const step = e.key === 'ArrowDown' ? 1 : -1
    supplierActiveIdx.value = (supplierActiveIdx.value + step + len) % len
    scrollActiveSupplier()
  } else if (e.key === 'Enter') {
    e.preventDefault()
    if (supplierOpen.value && len) {
      toggleSupplier(supplierMatches.value[supplierActiveIdx.value])
      scrollActiveSupplier()
    }
  } else if (e.key === 'Delete') {
    // Delete clears the typed text only; picked suppliers stay selected.
    e.preventDefault()
    supplierQuery.value = ''
    supplierActiveIdx.value = 0
  } else if (e.key === 'Escape') {
    supplierOpen.value = false
    supplierQuery.value = ''
  }
}

// Column chooser: hidden column keys are remembered per browser. Item Code always stays visible.
const COLUMNS = [
  { key: 'row_index', label: '# (Row No.)' },
  { key: 'item_code', label: 'Item Code', locked: true },
  { key: 'item_name', label: 'Item Name' },
  { key: 'actual_stock', label: 'Actual Stock' },
  { key: 'avg_order_qty', label: 'Avg Order' },
  { key: 'last_order_qty', label: 'Last Order' },
  { key: 'weekly_avg_sales', label: 'Weekly Avg Sales' },
  { key: 'monthly_avg_sales', label: 'Monthly Avg Sales' },
  { key: 'highest_weekly_sales', label: 'Highest Weekly Sale' },
  { key: 'highest_monthly_sales', label: 'Highest Monthly Sale' },
  { key: 'safety_stock', label: 'Safety Stock' },
  { key: 'max_stock', label: 'Max Stock' },
  { key: 'min_order_qty', label: 'Min Ord' },
  { key: 'pack_size', label: 'Pack Size', defaultHidden: true },
  { key: 'schemes', label: 'Schemes', defaultHidden: true },
  { key: 'stock_uom', label: 'UOM' },
  { key: 'suppliers', label: 'Linked Suppliers' }
]
const HIDDEN_COLS_KEY = 'wb-stock-report-hidden-cols'
// Columns this browser has already been offered: a defaultHidden column starts hidden once, then the
// user's choice is kept.
const SEEN_COLS_KEY = 'wb-stock-report-seen-cols'

function loadHiddenCols() {
  let hidden = []
  let seen = []
  try {
    const saved = JSON.parse(localStorage.getItem(HIDDEN_COLS_KEY) || '[]')
    const valid = new Set(COLUMNS.filter(c => !c.locked).map(c => c.key))
    hidden = Array.isArray(saved) ? saved.filter(k => valid.has(k)) : []
    seen = JSON.parse(localStorage.getItem(SEEN_COLS_KEY) || '[]')
    if (!Array.isArray(seen)) seen = []
  } catch {
    /* fall through with what was read */
  }
  for (const c of COLUMNS) {
    if (c.defaultHidden && !seen.includes(c.key) && !hidden.includes(c.key)) hidden.push(c.key)
  }
  try {
    localStorage.setItem(SEEN_COLS_KEY, JSON.stringify(COLUMNS.map(c => c.key)))
  } catch {
    /* ignore */
  }
  return hidden
}

const hiddenCols = ref(loadHiddenCols())
const hiddenColSet = computed(() => new Set(hiddenCols.value))
const columnsOpen = ref(false)
const columnsBox = ref(null)

watch(hiddenCols, v => localStorage.setItem(HIDDEN_COLS_KEY, JSON.stringify(v)))

function isCol(key) {
  return !hiddenColSet.value.has(key)
}

function toggleCol(key) {
  hiddenCols.value = isCol(key) ? [...hiddenCols.value, key] : hiddenCols.value.filter(k => k !== key)
}

// Editable fields still on screen: inline editing and Left/Right navigation skip hidden ones.
const visibleEditFields = computed(() => EDIT_FIELDS.filter(isCol))
const visibleSuggestFields = computed(() => visibleEditFields.value.filter(f => SUGGEST_FIELDS.includes(f)))

function closeColumnsOnOutsideClick(e) {
  if (columnsOpen.value && !columnsBox.value?.contains(e.target)) columnsOpen.value = false
}

// Dropdown holding the month settings and the negative / disabled options; a click outside closes it.
const monthsOpen = ref(false)
const monthsBox = ref(null)
function closeMonthsOnOutsideClick(e) {
  if (monthsOpen.value && !monthsBox.value?.contains(e.target)) monthsOpen.value = false
}

// Row filters in use inside the dropdown: fills the fixed-width button and shows as its tooltip.
const activeOptions = computed(() =>
  [stockFilters.value.negativeOnly && 'Negative stock only', !stockFilters.value.showDisabled && 'Disabled items hidden']
    .filter(Boolean)
    .join(' · ')
)

// Monthly avg divisor: sales of last N months (N*30 days) ÷ N. Invalid input falls back to 6.
const avgMonths = computed(() => {
  const n = Math.floor(Number(stockFilters.value.avgMonths))
  return n >= 1 ? Math.min(n, 36) : 6
})

// Months searched for the highest weekly sale. Invalid input falls back to 12.
const weekMonths = computed(() => {
  const n = Math.floor(Number(stockFilters.value.weekMonths))
  return n >= 1 ? Math.min(n, 36) : 12
})

async function loadStockReportFilters() {
  try {
    const company = localStorage.getItem('wb-company') || ''
    const res = await fetchStockReportFilters(company)
    filterOptions.value = res || { warehouses: [], suppliers: [] }
  } catch (err) {
    console.error('Failed to load stock report filters:', err)
  }
}

async function loadStockReportData() {
  if (dirtyCount.value && !confirm(`Discard ${dirtyCount.value} unsaved change(s)?`)) return
  originals.value = {}
  schemeOriginals.value = {}
  saveMsg.value = ''
  loadingStockData.value = true
  try {
    const company = localStorage.getItem('wb-company') || ''
    const data = await fetchStockReportData({
      company: company,
      warehouse: stockFilters.value.warehouse,
      supplier: stockFilters.value.suppliers.length ? stockFilters.value.suppliers : '',
      negative_only: stockFilters.value.negativeOnly,
      avg_months: avgMonths.value,
      week_months: weekMonths.value
    })
    stockReportRows.value = data || []
    snapshotLoaded(stockReportRows.value)
    maxDisplayed.value = 100
    focusedRowIdx.value = stockReportRows.value.length ? 0 : -1
  } catch (err) {
    console.error('Failed to load stock report data:', err)
  } finally {
    loadingStockData.value = false
  }
}

watch(
  () => [stockFilters.value.warehouse, stockFilters.value.suppliers.join('\u0001'), stockFilters.value.negativeOnly, avgMonths.value, weekMonths.value],
  () => {
    loadStockReportData()
  }
)

watch(
  () => [stockFilters.value.search, stockFilters.value.showDisabled],
  () => {
    maxDisplayed.value = 100
    focusedRowIdx.value = 0
  }
)

watch(focusedRowIdx, (newIdx) => {
  if (newIdx >= maxDisplayed.value) {
    maxDisplayed.value = newIdx + 50
  }
})

function handleScroll(e) {
  const el = e.target
  if (el.scrollHeight - el.scrollTop - el.clientHeight < 200) {
    if (maxDisplayed.value < filteredStockRows.value.length) {
      maxDisplayed.value += 100
    }
  }
}

const filteredStockRows = computed(() => {
  const query = stockFilters.value.search.trim().toLowerCase()
  let rows = stockReportRows.value

  if (!stockFilters.value.showDisabled) rows = rows.filter(r => !r.disabled)

  if (query) {
    rows = rows.filter(r => 
      r.item_code.toLowerCase().includes(query) || 
      r.item_name.toLowerCase().includes(query)
    )
  }

  // Keep focused row index within bounds
  if (rows.length > 0) {
    if (focusedRowIdx.value < 0 || focusedRowIdx.value >= rows.length) {
      focusedRowIdx.value = 0
    }
  } else {
    focusedRowIdx.value = -1
  }

  return rows
})

const displayedStockRows = computed(() => {
  return filteredStockRows.value.slice(0, maxDisplayed.value)
})

function resetStockFilters() {
  stockFilters.value = {
    search: '',
    warehouse: '',
    suppliers: [],
    negativeOnly: false,
    showDisabled: true,
    avgMonths: 6,
    weekMonths: 12
  }
}

// Row's stock includes unsubmitted purchase / sales drafts.
function hasDrafts(row) {
  return !!(row.draft_purchase || row.draft_sales)
}

function fmt(n) {
  return Number(Number(n || 0).toFixed(3))
}

async function exportStockReportToExcel() {
  const rows = filteredStockRows.value
  if (!rows || rows.length === 0) {
    alert('No data to export.')
    return
  }

  const workbook = new ExcelJS.Workbook()
  const worksheet = workbook.addWorksheet('Stock Status')

  // Only the columns chosen in the column chooser, in table order.
  const exportCols = [
    { key: 'row_index', header: '#', width: 6, value: (r, i) => i + 1 },
    { key: 'item_code', header: 'Item Code', width: 20, value: r => r.item_code },
    { key: 'item_name', header: 'Item Name', width: 35, value: r => r.item_name },
    { key: 'actual_stock', header: 'Actual Stock', width: 15, value: r => fmt(r.actual_stock) },
    { key: 'avg_order_qty', header: `Avg Order (${avgMonths.value}M)`, width: 16, value: r => fmt(r.avg_order_qty) },
    { key: 'last_order_qty', header: 'Last Order', width: 12, value: r => fmt(r.last_order_qty) },
    { key: 'last_order_date', col: 'last_order_qty', header: 'Last Order Date', width: 14, value: r => r.last_order_date || '' },
    { key: 'weekly_avg_sales', header: 'Weekly Avg Sales', width: 18, value: r => fmt(r.weekly_avg_sales) },
    { key: 'monthly_avg_sales', header: `Monthly Avg Sales (${avgMonths.value}M)`, width: 18, value: r => fmt(r.monthly_avg_sales) },
    { key: 'highest_weekly_sales', header: `Highest Weekly Sale (${weekMonths.value}M)`, width: 20, value: r => fmt(r.highest_weekly_sales) },
    { key: 'highest_monthly_sales', header: `Highest Monthly Sale (${avgMonths.value}M)`, width: 22, value: r => fmt(r.highest_monthly_sales) },
    { key: 'safety_stock', header: 'Safety Stock', width: 15, value: r => fmt(r.safety_stock) },
    { key: 'max_stock', header: 'Max Stock', width: 15, value: r => fmt(r.max_stock) },
    { key: 'min_order_qty', header: 'Min Ord', width: 12, value: r => fmt(r.min_order_qty) },
    { key: 'pack_size', header: 'Pack Size', width: 10, value: r => fmt(r.pack_size) },
    { key: 'schemes', header: 'Schemes', width: 30, value: r => (r.schemes || []).map(schemeDetail).join('; ') },
    { key: 'stock_uom', header: 'UOM', width: 10, value: r => r.stock_uom },
    { key: 'suppliers', header: 'Suppliers', width: 35, value: r => r.suppliers || '' }
  ].filter(c => isCol(c.col || c.key))

  worksheet.columns = exportCols.map(c => ({ key: c.key, width: c.width }))

  // Add Table Header
  const headerRow = worksheet.addRow(exportCols.map(c => c.header))
  headerRow.eachCell(cell => {
    cell.font = { name: 'Arial', bold: true }
    cell.alignment = { horizontal: 'center' }
    cell.border = {
      bottom: { style: 'thin' },
      top: { style: 'thin' }
    }
  })

  // Add Rows
  rows.forEach((r, i) => {
    worksheet.addRow(exportCols.map(c => c.value(r, i)))
  })

  // Generate blob and download
  const buffer = await workbook.xlsx.writeBuffer()
  const blob = new Blob([buffer], { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' })
  const link = document.createElement('a')
  link.href = URL.createObjectURL(blob)
  
  const fromStr = stockFilters.value.warehouse ? '_' + stockFilters.value.warehouse.replace(/[^A-Za-z0-9]/g, '') : ''
  const sups = stockFilters.value.suppliers
  const supStr = sups.length === 1 ? '_' + sups[0].replace(/[^A-Za-z0-9]/g, '') : sups.length > 1 ? `_${sups.length}suppliers` : ''
  const negStr = stockFilters.value.negativeOnly ? '_negative_only' : ''
  link.download = `StockStatusReport${fromStr}${supStr}${negStr}.xlsx`
  link.click()
}

function scrollToFocusedRow() {
  nextTick(() => {
    const el = document.querySelector('.stock-row-focused')
    if (el) {
      el.scrollIntoView({ block: 'nearest', behavior: 'smooth' })
    }
  })
}

// Item whose Stock Ledger date range is being picked (null = picker closed).
const ledgerItem = ref(null)

function openLedgerDates(idx) {
  const row = filteredStockRows.value[idx]
  if (!row) return
  focusedRowIdx.value = idx
  ledgerItem.value = row
}

function openItemLedger(dates) {
  const row = ledgerItem.value
  ledgerItem.value = null
  if (!row) return
  // GlobalModals (App.vue) opens the Stock Ledger window; closing it returns here, not to Item Search.
  window.dispatchEvent(new CustomEvent('wb-open-stock-ledger', {
    detail: { item_code: row.item_code, from: dates.from, to: dates.to, return_to_search: false }
  }))
}

function handleKeyDown(e) {
  // Date picker or Stock Ledger window open: keys belong to it.
  if (schemeEdit.value) {
    if (e.key === 'Escape') closeSchemeEditor()
    return
  }
  if (copyEdit.value) {
    if (e.key === 'Escape') closeCopyEditor()
    return
  }
  if (ledgerItem.value || suggestOpen.value || isSubwindowActive()) return
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') {
    e.preventDefault()
    saveEdits()
    return
  }
  // Arrow keys inside the supplier box move through its list, not the report rows.
  if (e.target instanceof Element && e.target.closest('[data-supplier-combo]')) return
  // Likewise the months dropdown: arrows change its selects.
  if (e.target instanceof Element && e.target.closest('[data-months-combo]')) return
  if (e.target instanceof Element && e.target.closest('[data-columns-combo]')) return
  // In an editable cell: Up/Down/Enter jump to the same field in the previous/next row.
  const field = e.target instanceof Element && e.target.getAttribute('data-edit-field')
  if (field && (e.key === 'ArrowDown' || e.key === 'ArrowUp' || e.key === 'Enter')) {
    e.preventDefault()
    const len = filteredStockRows.value.length
    if (!len) return
    const step = e.key === 'ArrowUp' ? -1 : 1
    focusedRowIdx.value = (Number(e.target.getAttribute('data-row-idx')) + step + len) % len
    nextTick(() => {
      const el = document.querySelector(`[data-edit-field="${field}"][data-row-idx="${focusedRowIdx.value}"]`)
      if (el) { el.focus(); el.scrollIntoView({ block: 'nearest' }) }
    })
    return
  }
  // Left/Right: move between editable columns of the row. From outside a cell, Right enters the first one.
  if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') {
    const inOtherInput = !field && e.target instanceof Element && e.target.matches('input, select, textarea')
    if (inOtherInput || focusedRowIdx.value < 0) return
    const fields = visibleEditFields.value
    if (!fields.length) return
    let col
    if (field) col = fields.indexOf(field) + (e.key === 'ArrowRight' ? 1 : -1)
    else if (e.key === 'ArrowRight') col = 0
    else return
    e.preventDefault()
    if (col < 0) {
      e.target.blur() // Left from the first cell leaves edit mode; Up/Down then move rows again.
      return
    }
    if (col >= fields.length) return
    const rowIdx = field ? e.target.getAttribute('data-row-idx') : focusedRowIdx.value
    const el = document.querySelector(`[data-edit-field="${fields[col]}"][data-row-idx="${rowIdx}"]`)
    if (el) el.focus()
    return
  }
  // Enter on the focused row (not in a filter box or button): date range, then Stock Ledger.
  if (e.key === 'Enter') {
    if (e.target instanceof Element && e.target.matches('input, select, textarea, button')) return
    if (focusedRowIdx.value < 0) return
    e.preventDefault()
    openLedgerDates(focusedRowIdx.value)
    return
  }
  if (e.key === 'ArrowDown') {
    e.preventDefault()
    const len = filteredStockRows.value.length
    if (len > 0) {
      focusedRowIdx.value = (focusedRowIdx.value + 1) % len
      scrollToFocusedRow()
    }
  } else if (e.key === 'ArrowUp') {
    e.preventDefault()
    const len = filteredStockRows.value.length
    if (len > 0) {
      focusedRowIdx.value = (focusedRowIdx.value - 1 + len) % len
      scrollToFocusedRow()
    }
  }
}

onMounted(() => {
  loadStockReportFilters()
  loadStockReportData()
  window.addEventListener('keydown', handleKeyDown)
  document.addEventListener('mousedown', closeMonthsOnOutsideClick)
  document.addEventListener('mousedown', closeColumnsOnOutsideClick)
})

onUnmounted(() => {
  window.removeEventListener('keydown', handleKeyDown)
  document.removeEventListener('mousedown', closeMonthsOnOutsideClick)
  document.removeEventListener('mousedown', closeColumnsOnOutsideClick)
})
</script>

<style scoped>
/* Disabled items: neutral grey in both themes (theme surface / muted colours are tinted, not grey). */
.stock-row-disabled,
.stock-row-disabled:hover {
  background-color: rgb(128 128 128 / 0.35);
}
.stock-row-disabled > td {
  color: color-mix(in srgb, var(--color-text) 50%, #808080);
  opacity: 0.65;
}

/* Vertical lines between columns (last column has none: the table border closes it). */
.stock-grid th,
.stock-grid td {
  border-right: 1px solid var(--color-border);
}
.stock-grid th:last-child,
.stock-grid td:last-child {
  border-right: none;
}

/* Purchase order columns: one shared pink tint (unlike any sales tint) inside a thick frame,
   so the pair reads as its own group at a glance. */
.stock-grid .order-col {
  background-color: color-mix(in srgb, #ec4899 16%, transparent);
}
.stock-grid .order-col-first {
  border-left: 3px solid #ec4899;
}
.stock-grid .order-col-last {
  border-right: 3px solid #ec4899;
}

/* Sales data columns: a different translucent tint each, so row focus / disabled colours still show through. */
.stock-grid .sales-col-1 {
  background-color: color-mix(in srgb, var(--color-info) 14%, transparent);
}
.stock-grid .sales-col-2 {
  background-color: color-mix(in srgb, var(--color-success) 14%, transparent);
}
.stock-grid .sales-col-3 {
  background-color: color-mix(in srgb, var(--color-warning) 14%, transparent);
}
.stock-grid .sales-col-4 {
  background-color: color-mix(in srgb, #8b5cf6 14%, transparent);
}
/* Thick frame around the four sales columns (each keeps its own tint), like the order pair. */
.stock-grid .sales-col-1 {
  border-left: 3px solid var(--color-info);
}
.stock-grid .sales-col-4 {
  border-right: 3px solid var(--color-info);
}

/* Optional: improve scrolling for wide tables */
.overflow-auto {
  scrollbar-width: thin;
  scrollbar-color: var(--color-border) transparent;
}
.overflow-auto::-webkit-scrollbar {
  height: 6px;
  width: 6px;
}
.overflow-auto::-webkit-scrollbar-track {
  background: transparent;
}
.overflow-auto::-webkit-scrollbar-thumb {
  background-color: var(--color-border);
  border-radius: 20px;
}
</style>
