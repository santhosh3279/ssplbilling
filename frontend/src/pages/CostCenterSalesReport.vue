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
            <h1 class="text-lg font-bold text-[var(--color-text)] uppercase tracking-wider">Cost Center Sale Report</h1>
            <p class="text-xs text-[var(--color-text-muted)]">Consolidated sales by Cost Center & Price List</p>
          </div>
        </div>
        <div class="flex items-center gap-4">
          <!-- Company Selector -->
          <div class="flex items-center gap-2 bg-[var(--color-bg)]/50 rounded-xl border border-[var(--color-border)] p-1">
            <span class="text-[var(--color-text-muted)] text-base font-semibold px-2 uppercase tracking-wider">Company</span>
            <span class="text-base text-[var(--color-text)] px-2 font-semibold outline-none">
              {{ selectedCompany }}
            </span>
          </div>

          <!-- Date Presets -->
          <div class="flex items-center gap-2">
            <button
              class="rounded-lg bg-[var(--color-surface-raised)] border border-[var(--color-border)] px-3 py-1.5 text-xs font-semibold text-[var(--color-text)] hover:bg-[var(--color-border)] transition-all active:scale-95 uppercase tracking-wider"
              @click="setDateRange('today')"
            >
              Today
            </button>
            <button
              class="rounded-lg bg-[var(--color-surface-raised)] border border-[var(--color-border)] px-3 py-1.5 text-xs font-semibold text-[var(--color-text)] hover:bg-[var(--color-border)] transition-all active:scale-95 uppercase tracking-wider"
              @click="setDateRange('yesterday')"
            >
              Yesterday
            </button>
            <button
              class="rounded-lg bg-[var(--color-surface-raised)] border border-[var(--color-border)] px-3 py-1.5 text-xs font-semibold text-[var(--color-text)] hover:bg-[var(--color-border)] transition-all active:scale-95 uppercase tracking-wider"
              @click="setDateRange('current-month')"
            >
              Current Month
            </button>
            <button
              class="rounded-lg bg-[var(--color-surface-raised)] border border-[var(--color-border)] px-3 py-1.5 text-xs font-semibold text-[var(--color-text)] hover:bg-[var(--color-border)] transition-all active:scale-95 uppercase tracking-wider"
              @click="setDateRange('last-month')"
            >
              Last Month
            </button>
            <button
              class="rounded-lg bg-[var(--color-surface-raised)] border border-[var(--color-border)] px-3 py-1.5 text-xs font-semibold text-[var(--color-text)] hover:bg-[var(--color-border)] transition-all active:scale-95 uppercase tracking-wider"
              @click="setDateRange('fy')"
            >
              FY
            </button>
          </div>

          <!-- Date Filter -->
          <DateRangeShift v-model:from="fromDate" v-model:to="toDate" class="flex items-center gap-1 bg-[var(--color-bg)]/50 rounded-xl border border-[var(--color-border)] p-1" @shift="fetchData">
            <button
              @click="adjustDate('from', -1)"
              class="p-1.5 rounded-lg hover:bg-[var(--color-surface-raised)] text-[var(--color-text-muted)] hover:text-[var(--color-text)] transition-colors"
            >
              <svg class="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
                <path stroke-linecap="round" stroke-linejoin="round" d="M15 19l-7-7 7-7" />
              </svg>
            </button>
            <input
              v-model="fromDate"
              type="date"
              class="bg-transparent border-none text-lg text-[var(--color-text)] focus:ring-0 px-1 py-1"
              @change="fetchData"
            />
            <button
              @click="adjustDate('from', 1)"
              class="p-1.5 rounded-lg hover:bg-[var(--color-surface-raised)] text-[var(--color-text-muted)] hover:text-[var(--color-text)] transition-colors"
            >
              <svg class="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
                <path stroke-linecap="round" stroke-linejoin="round" d="M9 5l7 7-7 7" />
              </svg>
            </button>

            <span class="text-[var(--color-text-muted)] text-lg px-1">to</span>

            <button
              @click="adjustDate('to', -1)"
              class="p-1.5 rounded-lg hover:bg-[var(--color-surface-raised)] text-[var(--color-text-muted)] hover:text-[var(--color-text)] transition-colors"
            >
              <svg class="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
                <path stroke-linecap="round" stroke-linejoin="round" d="M15 19l-7-7 7-7" />
              </svg>
            </button>
            <input
              v-model="toDate"
              type="date"
              class="bg-transparent border-none text-lg text-[var(--color-text)] focus:ring-0 px-1 py-1"
              @change="fetchData"
            />
            <button
              @click="adjustDate('to', 1)"
              class="p-1.5 rounded-lg hover:bg-[var(--color-surface-raised)] text-[var(--color-text-muted)] hover:text-[var(--color-text)] transition-colors"
            >
              <svg class="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
                <path stroke-linecap="round" stroke-linejoin="round" d="M9 5l7 7-7 7" />
              </svg>
            </button>
          </DateRangeShift>

          <button
            class="flex items-center gap-2 rounded-lg bg-[var(--color-info)] px-4 py-2 text-sm font-semibold text-[var(--color-text-on-highlight)] hover:bg-[var(--color-info)] active:scale-95 transition-all shadow-lg shadow-violet-900/20"
            @click="exportToExcel"
          >
            <span>⬇</span> Export Excel
          </button>
        </div>
      </div>
    </header>

    <main class="flex-1 overflow-auto p-6">
      <div v-if="loading" class="flex h-64 items-center justify-center">
        <div class="flex flex-col items-center gap-3">
          <div class="h-10 w-10 animate-spin rounded-full border-4 border-[var(--color-border)] border-t-violet-500"></div>
          <p class="text-sm text-[var(--color-text-muted)] font-medium">Fetching cost center data...</p>
        </div>
      </div>

      <div v-else-if="error" class="mx-auto max-w-md rounded-2xl bg-[var(--color-danger)]/20 border border-[var(--color-danger)]/30 p-8 text-center">
        <div class="text-4xl mb-4">⚠️</div>
        <h3 class="text-lg font-bold text-[var(--color-danger)] mb-2">Failed to load report</h3>
        <p class="text-sm text-[var(--color-danger)]/80 mb-6">{{ error }}</p>
        <button
          @click="fetchData"
          class="rounded-xl bg-[var(--color-danger)]/20 px-6 py-2 text-sm font-semibold text-[var(--color-danger)] hover:bg-[var(--color-danger)]/30 transition-colors"
        >
          Try Again
        </button>
      </div>

      <div v-else-if="reportData.length === 0" class="flex h-96 items-center justify-center text-center">
        <div class="max-w-xs">
          <div class="mb-6 inline-flex h-20 w-20 items-center justify-center rounded-3xl bg-[var(--color-surface)] text-4xl border border-[var(--color-border)] shadow-inner">
            📭
          </div>
          <h3 class="text-lg font-bold text-[var(--color-text)] mb-1">No sales found</h3>
          <p class="text-sm text-[var(--color-text-muted)] leading-relaxed">We couldn't find any direct income entries for the selected date range.</p>
        </div>
      </div>

      <div v-else class="w-full">
        <!-- Summary Cards -->
        <div class="grid grid-cols-1 md:grid-cols-3 gap-6 mb-8 max-w-5xl mx-auto">
          <div class="bg-[var(--color-surface)] border border-[var(--color-border)] p-6 rounded-2xl shadow-sm">
            <p class="text-xs font-semibold text-[var(--color-text-muted)] uppercase tracking-widest mb-1">Total Sales</p>
            <p class="text-3xl font-black text-[var(--color-success)]">{{ formatCurrency(grandTotal) }}</p>
          </div>
          <div class="bg-[var(--color-surface)] border border-[var(--color-border)] p-6 rounded-2xl shadow-sm">
            <p class="text-xs font-semibold text-[var(--color-text-muted)] uppercase tracking-widest mb-1">Active Cost Centers</p>
            <p class="text-3xl font-black text-[var(--color-text)]">{{ reportData.length }}</p>
          </div>
          <div class="bg-[var(--color-surface)] border border-[var(--color-border)] p-6 rounded-2xl shadow-sm">
            <p class="text-xs font-semibold text-[var(--color-text-muted)] uppercase tracking-widest mb-1">Average / Cost Center</p>
            <p class="text-3xl font-black text-[var(--color-info)]">{{ formatCurrency(grandTotal / reportData.length) }}</p>
          </div>
        </div>

        <!-- Data Table -->
        <div class="overflow-x-auto rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] shadow-xl">
          <table class="w-full text-left whitespace-nowrap border-separate border-spacing-0">
            <thead>
              <tr class="bg-[var(--color-surface-raised)]/50 border-b border-[var(--color-border)]">
                <th class="w-12 px-2 py-2 text-lg font-bold text-[var(--color-text-muted)] uppercase tracking-wider sticky left-0 bg-[var(--color-surface)] z-20 border-b border-[var(--color-border)] text-center">S.No</th>
                <th class="px-6 py-2 text-lg font-bold text-[var(--color-text-muted)] uppercase tracking-wider sticky left-12 bg-[var(--color-surface)] z-20 border-b border-[var(--color-border)]">Cost Center</th>
                <!-- Dynamic Price List Columns -->
                <th v-for="pl in priceLists" :key="pl" class="px-6 py-2 text-right text-lg font-bold text-[var(--color-text-muted)] uppercase tracking-wider border-b border-[var(--color-border)]">
                  {{ pl }}
                </th>
                <th class="px-6 py-2 text-right text-lg font-bold text-[var(--color-text-muted)] uppercase tracking-wider border-b border-[var(--color-border)]">Total Amount</th>
                <th class="px-6 py-2 text-right text-lg font-bold text-[var(--color-text-muted)] uppercase tracking-wider border-b border-[var(--color-border)]">Contribution %</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-700/50">
              <tr
                v-for="(row, idx) in reportData"
                :key="row.cost_center"
                class="hover:bg-[var(--color-surface-raised)]/30 transition-colors group"
              >
                <td class="w-12 px-2 py-2 sticky left-0 bg-[var(--color-surface)] group-hover:bg-[var(--color-surface-raised)]/30 z-10 font-mono text-lg text-[var(--color-text-muted)] border-b border-[var(--color-border)]/50 text-center">
                  {{ idx + 1 }}
                </td>
                <td class="px-6 py-2 sticky left-12 bg-[var(--color-surface)] group-hover:bg-[var(--color-surface-raised)]/30 z-10 border-b border-[var(--color-border)]/50">
                  <div class="text-lg font-semibold text-[var(--color-text)] group-hover:text-[var(--color-text)]">{{ row.cost_center_name }}</div>
                  <div class="text-[15px] text-[var(--color-text-muted)] font-mono mt-0.5">{{ row.cost_center }}</div>
                </td>
                <!-- Dynamic Price List Values -->
                <td v-for="pl in priceLists" :key="pl" class="px-6 py-2 text-right font-mono text-xl border-b border-[var(--color-border)]/50">
                  <span v-if="row.price_list_data[pl]" class="text-[var(--color-text)]">
                    {{ formatCurrency(row.price_list_data[pl]) }}
                  </span>
                  <span v-else class="text-[var(--color-text-muted)] opacity-30">—</span>
                </td>
                <td class="px-6 py-2 text-right text-lg font-bold text-[var(--color-text)] border-b border-[var(--color-border)]/50">
                  {{ formatCurrency(row.total_amount) }}
                </td>
                <td class="px-6 py-2 text-right border-b border-[var(--color-border)]/50">
                  <div class="flex items-center justify-end gap-3">
                    <div class="w-24 h-1.5 bg-[var(--color-surface-raised)] rounded-full overflow-hidden">
                      <div
                        class="h-full bg-[var(--color-info)] rounded-full"
                        :style="{ width: `${(row.total_amount / grandTotal * 100).toFixed(1)}%` }"
                      ></div>
                    </div>
                    <span class="text-lg font-semibold text-[var(--color-text-muted)]">
                      {{ (row.total_amount / grandTotal * 100).toFixed(1) }}%
                    </span>
                  </div>
                </td>
              </tr>
            </tbody>
            <tfoot>
              <tr class="bg-[var(--color-bg)]/50 border-t border-[var(--color-border)] font-black uppercase tracking-wider">
                <td class="w-12 px-2 py-1.5 text-lg sticky left-0 bg-[var(--color-bg)] z-10 border-t border-[var(--color-border)]"></td>
                <td class="px-6 py-1.5 text-lg sticky left-12 bg-[var(--color-bg)] z-10 border-t border-[var(--color-border)]">GRAND TOTAL</td>
                <!-- Price List Totals -->
                <td v-for="pl in priceLists" :key="pl" class="px-6 py-1.5 text-right font-mono text-xl text-[var(--color-text)] border-t border-[var(--color-border)]">
                   {{ formatCurrency(getPriceListTotal(pl)) }}
                </td>
                <td class="px-6 py-1.5 text-right text-3xl text-[var(--color-success)] border-t border-[var(--color-border)]">
                  {{ formatCurrency(grandTotal) }}
                </td>
                <td class="px-6 py-1.5 text-right text-lg text-[var(--color-text-muted)] font-bold border-t border-[var(--color-border)]">100.0%</td>
              </tr>
            </tfoot>
          </table>
        </div>

        <!-- Direct Expenses Table -->
        <div v-if="directExpensesData.length > 0" class="mt-12 w-full">
          <h2 class="text-2xl font-bold text-[var(--color-text)] uppercase tracking-wider mb-4">Direct Expenses</h2>
          <div class="overflow-x-auto rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] shadow-xl">
            <table class="w-full text-left whitespace-nowrap border-separate border-spacing-0">
              <thead>
                <tr class="bg-[var(--color-surface-raised)]/50 border-b border-[var(--color-border)]">
                  <th class="w-12 px-2 py-2 text-lg font-bold text-[var(--color-text-muted)] uppercase tracking-wider sticky left-0 bg-[var(--color-surface)] z-20 border-b border-[var(--color-border)] text-center">S.No</th>
                  <th class="px-6 py-2 text-lg font-bold text-[var(--color-text-muted)] uppercase tracking-wider sticky left-12 bg-[var(--color-surface)] z-20 border-b border-[var(--color-border)]">Cost Center</th>
                  <th class="px-6 py-2 text-right text-lg font-bold text-[var(--color-text-muted)] uppercase tracking-wider border-b border-[var(--color-border)]">Amount</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-slate-700/50">
                <tr
                  v-for="(row, idx) in directExpensesData"
                  :key="row.cost_center"
                  class="hover:bg-[var(--color-surface-raised)]/30 transition-colors group"
                >
                  <td class="w-12 px-2 py-2 sticky left-0 bg-[var(--color-surface)] group-hover:bg-[var(--color-surface-raised)]/30 z-10 font-mono text-lg text-[var(--color-text-muted)] border-b border-[var(--color-border)]/50 text-center">
                    {{ idx + 1 }}
                  </td>
                  <td class="px-6 py-2 sticky left-12 bg-[var(--color-surface)] group-hover:bg-[var(--color-surface-raised)]/30 z-10 border-b border-[var(--color-border)]/50">
                    <div class="text-lg font-semibold text-[var(--color-text)] group-hover:text-[var(--color-text)]">{{ row.cost_center_name }}</div>
                    <div class="text-[15px] text-[var(--color-text-muted)] font-mono mt-0.5">{{ row.cost_center }}</div>
                  </td>
                  <td class="px-6 py-2 text-right font-mono text-xl border-b border-[var(--color-border)]/50 text-[var(--color-text)]">
                    {{ formatCurrency(row.direct_expense) }}
                  </td>
                </tr>
              </tbody>
              <tfoot>
                <tr class="bg-[var(--color-bg)]/50 border-t border-[var(--color-border)] font-black uppercase tracking-wider">
                  <td class="w-12 px-2 py-1.5 text-lg sticky left-0 bg-[var(--color-bg)] z-10 border-t border-[var(--color-border)]"></td>
                  <td class="px-6 py-1.5 text-lg sticky left-12 bg-[var(--color-bg)] z-10 border-t border-[var(--color-border)]">GRAND TOTAL</td>
                  <td class="px-6 py-1.5 text-right font-mono text-2xl text-[var(--color-danger)] border-t border-[var(--color-border)]">
                    {{ formatCurrency(grandDirectExpenseTotal) }}
                  </td>
                </tr>
              </tfoot>
            </table>
          </div>
        </div>

        <!-- Indirect Expenses Table -->
        <div v-if="indirectExpensesData.length > 0" class="mt-12 w-full">
          <h2 class="text-2xl font-bold text-[var(--color-text)] uppercase tracking-wider mb-4">Indirect Expenses</h2>
          <div class="overflow-x-auto rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] shadow-xl">
            <table class="w-full text-left whitespace-nowrap border-separate border-spacing-0">
              <thead>
                <tr class="bg-[var(--color-surface-raised)]/50 border-b border-[var(--color-border)]">
                  <th class="w-12 px-2 py-2 text-lg font-bold text-[var(--color-text-muted)] uppercase tracking-wider sticky left-0 bg-[var(--color-surface)] z-20 border-b border-[var(--color-border)] text-center">S.No</th>
                  <th class="px-6 py-2 text-lg font-bold text-[var(--color-text-muted)] uppercase tracking-wider sticky left-12 bg-[var(--color-surface)] z-20 border-b border-[var(--color-border)]">Cost Center</th>
                  <th class="px-6 py-2 text-right text-lg font-bold text-[var(--color-text-muted)] uppercase tracking-wider border-b border-[var(--color-border)]">Amount</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-slate-700/50">
                <tr
                  v-for="(row, idx) in indirectExpensesData"
                  :key="row.cost_center"
                  class="hover:bg-[var(--color-surface-raised)]/30 transition-colors group"
                >
                  <td class="w-12 px-2 py-2 sticky left-0 bg-[var(--color-surface)] group-hover:bg-[var(--color-surface-raised)]/30 z-10 font-mono text-lg text-[var(--color-text-muted)] border-b border-[var(--color-border)]/50 text-center">
                    {{ idx + 1 }}
                  </td>
                  <td class="px-6 py-2 sticky left-12 bg-[var(--color-surface)] group-hover:bg-[var(--color-surface-raised)]/30 z-10 border-b border-[var(--color-border)]/50">
                    <div class="text-lg font-semibold text-[var(--color-text)] group-hover:text-[var(--color-text)]">{{ row.cost_center_name }}</div>
                    <div class="text-[15px] text-[var(--color-text-muted)] font-mono mt-0.5">{{ row.cost_center }}</div>
                  </td>
                  <td class="px-6 py-2 text-right font-mono text-xl border-b border-[var(--color-border)]/50 text-[var(--color-text)]">
                    {{ formatCurrency(row.indirect_expense) }}
                  </td>
                </tr>
              </tbody>
              <tfoot>
                <tr class="bg-[var(--color-bg)]/50 border-t border-[var(--color-border)] font-black uppercase tracking-wider">
                  <td class="w-12 px-2 py-1.5 text-lg sticky left-0 bg-[var(--color-bg)] z-10 border-t border-[var(--color-border)]"></td>
                  <td class="px-6 py-1.5 text-lg sticky left-12 bg-[var(--color-bg)] z-10 border-t border-[var(--color-border)]">GRAND TOTAL</td>
                  <td class="px-6 py-1.5 text-right font-mono text-2xl text-[var(--color-danger)] border-t border-[var(--color-border)]">
                    {{ formatCurrency(grandIndirectExpenseTotal) }}
                  </td>
                </tr>
              </tfoot>
            </table>
          </div>
        </div>

        <!-- Profit Table -->
        <div v-if="profitData.length > 0" class="mt-12 w-full">
          <h2 class="text-2xl font-bold text-[var(--color-text)] uppercase tracking-wider mb-4">Cost Center Profit</h2>
          <div class="overflow-x-auto rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] shadow-xl">
            <table class="w-full text-left whitespace-nowrap border-separate border-spacing-0">
              <thead>
                <tr class="bg-[var(--color-surface-raised)]/50 border-b border-[var(--color-border)]">
                  <th class="w-12 px-2 py-2 text-lg font-bold text-[var(--color-text-muted)] uppercase tracking-wider sticky left-0 bg-[var(--color-surface)] z-20 border-b border-[var(--color-border)] text-center">S.No</th>
                  <th class="px-6 py-2 text-lg font-bold text-[var(--color-text-muted)] uppercase tracking-wider sticky left-12 bg-[var(--color-surface)] z-20 border-b border-[var(--color-border)]">Cost Center</th>
                  <!-- Dynamic Price List Columns -->
                  <template v-for="pl in profitPriceLists" :key="pl">
                    <th class="px-6 py-2 text-right text-lg font-bold text-[var(--color-text-muted)] uppercase tracking-wider border-b border-[var(--color-border)]">
                      {{ pl }}
                    </th>
                    <th class="px-6 py-2 text-right text-lg font-bold text-[var(--color-text-muted)] uppercase tracking-wider border-b border-[var(--color-border)]">
                      Valuation Rate
                    </th>
                    <th class="px-6 py-2 text-right text-lg font-bold text-[var(--color-text-muted)] uppercase tracking-wider border-b border-[var(--color-border)]">
                      Profit
                    </th>
                  </template>
                  <th class="px-6 py-2 text-right text-lg font-bold text-[var(--color-text-muted)] uppercase tracking-wider border-b border-[var(--color-border)]">Total Profit</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-slate-700/50">
                <tr
                  v-for="(row, idx) in profitData"
                  :key="row.cost_center"
                  class="hover:bg-[var(--color-surface-raised)]/30 transition-colors group"
                >
                  <td class="w-12 px-2 py-2 sticky left-0 bg-[var(--color-surface)] group-hover:bg-[var(--color-surface-raised)]/30 z-10 font-mono text-lg text-[var(--color-text-muted)] border-b border-[var(--color-border)]/50 text-center">
                    {{ idx + 1 }}
                  </td>
                  <td class="px-6 py-2 sticky left-12 bg-[var(--color-surface)] group-hover:bg-[var(--color-surface-raised)]/30 z-10 border-b border-[var(--color-border)]/50">
                    <div class="text-lg font-semibold text-[var(--color-text)] group-hover:text-[var(--color-text)]">{{ row.cost_center_name }}</div>
                    <div class="text-[15px] text-[var(--color-text-muted)] font-mono mt-0.5">{{ row.cost_center }}</div>
                  </td>
                  <!-- Price List values -->
                  <template v-for="pl in profitPriceLists" :key="pl">
                    <!-- Sales -->
                    <td class="px-6 py-2 text-right font-mono text-xl border-b border-[var(--color-border)]/50">
                      <span v-if="row.sales_by_pl[pl]" class="text-[var(--color-text)]">
                        {{ formatCurrency(row.sales_by_pl[pl]) }}
                      </span>
                      <span v-else class="text-[var(--color-text-muted)] opacity-30">—</span>
                    </td>
                    <!-- Valuation Rate -->
                    <td class="px-6 py-2 text-right font-mono text-xl border-b border-[var(--color-border)]/50">
                      <span v-if="row.valuation_by_pl && row.valuation_by_pl[pl]" class="text-[var(--color-text)]">
                        {{ formatCurrency(row.valuation_by_pl[pl]) }}
                      </span>
                      <span v-else class="text-[var(--color-text-muted)] opacity-30">—</span>
                    </td>
                    <!-- Profit -->
                    <td class="px-6 py-2 text-right font-mono text-xl border-b border-[var(--color-border)]/50" :class="((row.sales_by_pl[pl] || 0) - (row.valuation_by_pl && row.valuation_by_pl[pl] || 0)) < 0 ? 'text-[var(--color-danger)]' : 'text-[var(--color-success)]'">
                      <span v-if="row.sales_by_pl[pl] || (row.valuation_by_pl && row.valuation_by_pl[pl])" class="font-bold">
                        {{ formatCurrency((row.sales_by_pl[pl] || 0) - (row.valuation_by_pl && row.valuation_by_pl[pl] || 0)) }}
                      </span>
                      <span v-else class="text-[var(--color-text-muted)] opacity-30">—</span>
                    </td>
                  </template>
                  <td class="px-6 py-2 text-right text-lg font-bold border-b border-[var(--color-border)]/50" :class="row.profit < 0 ? 'text-[var(--color-danger)]' : 'text-[var(--color-success)]'">
                    {{ formatCurrency(row.profit) }}
                  </td>
                </tr>
              </tbody>
              <tfoot>
                <tr class="bg-[var(--color-bg)]/50 border-t border-[var(--color-border)] font-black uppercase tracking-wider">
                  <td class="w-12 px-2 py-1.5 text-lg sticky left-0 bg-[var(--color-bg)] z-10 border-t border-[var(--color-border)]"></td>
                  <td class="px-6 py-1.5 text-lg sticky left-12 bg-[var(--color-bg)] z-10 border-t border-[var(--color-border)]">GRAND TOTAL</td>
                  <template v-for="pl in profitPriceLists" :key="pl">
                    <!-- Sales Total -->
                    <td class="px-6 py-1.5 text-right font-mono text-xl text-[var(--color-text)] border-t border-[var(--color-border)]">
                      {{ formatCurrency(getProfitPriceListTotal(pl)) }}
                    </td>
                    <!-- Valuation Total -->
                    <td class="px-6 py-1.5 text-right font-mono text-xl text-[var(--color-text)] border-t border-[var(--color-border)]">
                      {{ formatCurrency(getProfitValuationPriceListTotal(pl)) }}
                    </td>
                    <!-- Profit Total -->
                    <td class="px-6 py-1.5 text-right font-mono text-xl border-t border-[var(--color-border)]" :class="(getProfitPriceListTotal(pl) - getProfitValuationPriceListTotal(pl)) < 0 ? 'text-[var(--color-danger)]' : 'text-[var(--color-success)]'">
                      {{ formatCurrency(getProfitPriceListTotal(pl) - getProfitValuationPriceListTotal(pl)) }}
                    </td>
                  </template>
                  <td class="px-6 py-1.5 text-right text-3xl border-t border-[var(--color-border)]" :class="grandProfitTotal < 0 ? 'text-[var(--color-danger)]' : 'text-[var(--color-success)]'">
                    {{ formatCurrency(grandProfitTotal) }}
                  </td>
                </tr>
              </tfoot>
            </table>
          </div>
        </div>
      </div>
    </main>
  </div>
</template>

<script setup>
import DateRangeShift from '../components/DateRangeShift.vue'
import { serverToday, serverCalendarDate, toLocalISO, parseCalendarDate } from '../services/serverTime'
import { ref, computed, onMounted, watch } from 'vue'
import { useRouter } from 'vue-router'
import { getCostCenterSaleReport, getCompanies } from '../api.js'
import { utils, writeFile } from 'xlsx'

import { formatDMY } from '../utils/date'
const router = useRouter()

const loading = ref(false)
const error = ref('')
const reportData = ref([])
const priceLists = ref([])
const billsData = ref([])
const expensesData = ref([])
const companyList = ref([])
const selectedCompany = ref(localStorage.getItem('wb-company') || '')
const directExpenseEntries = ref([])
const indirectExpenseEntries = ref([])
const directExpenseHeads = ref([])
const indirectExpenseHeads = ref([])
const profitData = ref([])
const profitPriceLists = ref([])
const itemProfitData = ref([])

const grandDirectExpenseTotal = computed(() => {
  return expensesData.value.reduce((sum, r) => sum + (r.direct_expense || 0), 0)
})

const grandIndirectExpenseTotal = computed(() => {
  return expensesData.value.reduce((sum, r) => sum + (r.indirect_expense || 0), 0)
})

const grandExpenseTotal = computed(() => {
  return expensesData.value.reduce((sum, r) => sum + (r.total_expense || 0), 0)
})

// Default dates: Today
const today = serverToday()
const fromDate = ref(today)
const toDate = ref(today)

const grandTotal = computed(() => {
  return reportData.value.reduce((sum, r) => sum + (r.total_amount || 0), 0)
})

const grandProfitSalesTotal = computed(() => {
  return profitData.value.reduce((sum, r) => sum + (r.total_sales || 0), 0)
})

const grandProfitValuationTotal = computed(() => {
  return profitData.value.reduce((sum, r) => sum + (r.valuation_amount || 0), 0)
})

const grandProfitTotal = computed(() => {
  return profitData.value.reduce((sum, r) => sum + (r.profit || 0), 0)
})

const directExpensesData = computed(() => {
  return expensesData.value
    .filter(r => (r.direct_expense || 0) > 0)
    .map(r => ({ ...r }))
    .sort((a, b) => b.direct_expense - a.direct_expense)
})

const indirectExpensesData = computed(() => {
  return expensesData.value
    .filter(r => (r.indirect_expense || 0) > 0)
    .map(r => ({ ...r }))
    .sort((a, b) => b.indirect_expense - a.indirect_expense)
})

async function fetchData() {
  loading.value = true
  error.value = ''
  try {
    const res = await getCostCenterSaleReport(fromDate.value, toDate.value, selectedCompany.value)
    reportData.value = res.report_data || []
    priceLists.value = res.price_lists || []
    billsData.value = res.bills_data || []
    expensesData.value = res.expenses_data || []
    directExpenseEntries.value = res.direct_expense_entries || []
    indirectExpenseEntries.value = res.indirect_expense_entries || []
    directExpenseHeads.value = res.direct_expense_heads || []
    indirectExpenseHeads.value = res.indirect_expense_heads || []
    profitData.value = res.profit_data || []
    profitPriceLists.value = res.profit_price_lists || []
    itemProfitData.value = res.item_profit_data || []
  } catch (e) {
    error.value = e.message || 'Failed to fetch cost center sale report'
  } finally {
    loading.value = false
  }
}

function adjustDate(type, days) {
  const ref_ = type === 'from' ? fromDate : toDate
  const d = parseCalendarDate(ref_.value)
  d.setDate(d.getDate() + days)
  ref_.value = toLocalISO(d)
  fetchData()
}

function formatDateIso(date) {
  const y = date.getFullYear()
  const m = String(date.getMonth() + 1).padStart(2, '0')
  const d = String(date.getDate()).padStart(2, '0')
  return `${y}-${m}-${d}`
}

function setDateRange(preset) {
  const now = serverCalendarDate()
  const year = now.getFullYear()
  const month = now.getMonth()

  let from = ''
  let to = ''

  if (preset === 'today') {
    from = formatDateIso(now)
    to = formatDateIso(now)
  } else if (preset === 'yesterday') {
    const yesterday = serverCalendarDate()
    yesterday.setDate(now.getDate() - 1)
    from = formatDateIso(yesterday)
    to = formatDateIso(yesterday)
  } else if (preset === 'current-month') {
    const firstDay = new Date(year, month, 1)
    const lastDay = new Date(year, month + 1, 0)
    from = formatDateIso(firstDay)
    to = formatDateIso(lastDay)
  } else if (preset === 'last-month') {
    const firstDay = new Date(year, month - 1, 1)
    const lastDay = new Date(year, month, 0)
    from = formatDateIso(firstDay)
    to = formatDateIso(lastDay)
  } else if (preset === 'fy') {
    let startYear = year
    if (month < 3) {
      startYear = year - 1
    }
    const endYear = startYear + 1
    from = `${startYear}-04-01`
    to = `${endYear}-03-31`
  }

  if (from && to) {
    fromDate.value = from
    toDate.value = to
    fetchData()
  }
}

function formatCurrency(val) {
  return new Intl.NumberFormat('en-IN', {
    maximumFractionDigits: 0
  }).format(val || 0)
}

function getPriceListTotal(pl) {
  return reportData.value.reduce((sum, row) => sum + (row.price_list_data[pl] || 0), 0)
}

function getProfitPriceListTotal(pl) {
  return profitData.value.reduce((sum, r) => sum + (r.sales_by_pl[pl] || 0), 0)
}

function getProfitValuationPriceListTotal(pl) {
  return profitData.value.reduce((sum, r) => sum + (r.valuation_by_pl?.[pl] || 0), 0)
}

function exportToExcel() {
  if (!reportData.value.length) return

  // Headers: S.No, Cost Center Name, Cost Center, Price Lists..., Total, Contribution
  const headers = ['S.No', 'Cost Center Name', 'Cost Center', ...priceLists.value, 'Total Amount', 'Contribution %']
  
  const data = reportData.value.map((r, idx) => {
    const row = [
      idx + 1,
      r.cost_center_name,
      r.cost_center
    ]
    // Add amounts for each price list
    priceLists.value.forEach(pl => {
      row.push(Math.round(r.price_list_data[pl] || 0))
    })
    // Add Total and %
    row.push(Math.round(r.total_amount || 0))
    row.push(((r.total_amount / grandTotal.value) * 100).toFixed(2) + '%')
    return row
  })

  // Add Grand Total row
  const totalRow = ['', 'GRAND TOTAL', '']
  priceLists.value.forEach(pl => {
    totalRow.push(Math.round(getPriceListTotal(pl) || 0))
  })
  totalRow.push(Math.round(grandTotal.value || 0))
  totalRow.push('100%')
  data.push(totalRow)

  const wb = utils.book_new()
  const ws = utils.aoa_to_sheet([headers, ...data])

  // Column widths: S.No(8), Cost Center Name(30), Cost Center(40), PLs(15 each), Total(15), %(15)
  const colWidths = [
    { wch: 8 }, { wch: 30 }, { wch: 40 }
  ]
  priceLists.value.forEach(() => colWidths.push({ wch: 15 }))
  colWidths.push({ wch: 15 }, { wch: 15 })
  ws['!cols'] = colWidths

  utils.book_append_sheet(wb, ws, 'Cost Center Sale Report')

  // Add Direct Expenses Sheet
  if (directExpensesData.value.length) {
    const dirHeads = directExpenseHeads.value
    const expHeaders = ['S.No', 'Cost Center Name', 'Cost Center', ...dirHeads, 'Total Direct']

    const expRows = directExpensesData.value.map((r, idx) => {
      const row = [
        idx + 1,
        r.cost_center_name,
        r.cost_center
      ]

      dirHeads.forEach(h => {
        row.push(Math.round(r.account_amounts[h] || 0))
      })
      row.push(Math.round(r.direct_expense || 0))
      return row
    })

    const expTotalRow = ['', 'GRAND TOTAL', '']
    dirHeads.forEach(h => {
      const total = directExpensesData.value.reduce((sum, r) => sum + (r.account_amounts[h] || 0), 0)
      expTotalRow.push(Math.round(total))
    })
    expTotalRow.push(Math.round(grandDirectExpenseTotal.value || 0))
    expRows.push(expTotalRow)

    const wsExp = utils.aoa_to_sheet([expHeaders, ...expRows])
    const expColWidths = [{ wch: 8 }, { wch: 30 }, { wch: 40 }]
    expHeaders.slice(3).forEach(() => expColWidths.push({ wch: 18 }))
    wsExp['!cols'] = expColWidths

    utils.book_append_sheet(wb, wsExp, 'Direct Expenses')
  }

  // Add Direct Expense Particulars Sheet (entry-level details)
  if (directExpenseEntries.value.length) {
    const detHeaders = ['S.No', 'Cost Center', 'Date', 'Voucher Type', 'Voucher No', 'Expense Head', 'Particulars', 'Amount']

    const detRows = directExpenseEntries.value.map((e, idx) => [
      idx + 1,
      (e.cost_center || '').split(' - ')[0],
      formatDMY(e.posting_date, ''),
      e.voucher_type,
      e.voucher_no,
      e.account,
      e.remarks && e.remarks !== 'No Remarks' ? e.remarks : (e.against || ''),
      Math.round(e.amount || 0)
    ])

    const detTotal = directExpenseEntries.value.reduce((sum, e) => sum + (e.amount || 0), 0)
    detRows.push(['', 'GRAND TOTAL', '', '', '', '', '', Math.round(detTotal)])

    const wsDet = utils.aoa_to_sheet([detHeaders, ...detRows])
    wsDet['!cols'] = [
      { wch: 8 }, { wch: 25 }, { wch: 12 }, { wch: 16 }, { wch: 22 },
      { wch: 35 }, { wch: 50 }, { wch: 15 }
    ]

    utils.book_append_sheet(wb, wsDet, 'Direct Expense Particulars')
  }

  // Add Indirect Expense Particulars Sheet (entry-level details)
  if (indirectExpenseEntries.value.length) {
    const detHeaders = ['S.No', 'Cost Center', 'Date', 'Voucher Type', 'Voucher No', 'Expense Head', 'Particulars', 'Amount']

    const detRows = indirectExpenseEntries.value.map((e, idx) => [
      idx + 1,
      (e.cost_center || '').split(' - ')[0],
      formatDMY(e.posting_date, ''),
      e.voucher_type,
      e.voucher_no,
      e.account,
      e.remarks && e.remarks !== 'No Remarks' ? e.remarks : (e.against || ''),
      Math.round(e.amount || 0)
    ])

    const detTotal = indirectExpenseEntries.value.reduce((sum, e) => sum + (e.amount || 0), 0)
    detRows.push(['', 'GRAND TOTAL', '', '', '', '', '', Math.round(detTotal)])

    const wsDet = utils.aoa_to_sheet([detHeaders, ...detRows])
    wsDet['!cols'] = [
      { wch: 8 }, { wch: 25 }, { wch: 12 }, { wch: 16 }, { wch: 22 },
      { wch: 35 }, { wch: 50 }, { wch: 15 }
    ]

    utils.book_append_sheet(wb, wsDet, 'Indirect Expense Particulars')
  }

  // Add Indirect Expenses Sheet
  if (indirectExpensesData.value.length) {
    const indHeads = indirectExpenseHeads.value
    const expHeaders = ['S.No', 'Cost Center Name', 'Cost Center', ...indHeads, 'Total Indirect']

    const expRows = indirectExpensesData.value.map((r, idx) => {
      const row = [
        idx + 1,
        r.cost_center_name,
        r.cost_center
      ]

      indHeads.forEach(h => {
        row.push(Math.round(r.account_amounts[h] || 0))
      })
      row.push(Math.round(r.indirect_expense || 0))
      return row
    })

    const expTotalRow = ['', 'GRAND TOTAL', '']
    indHeads.forEach(h => {
      const total = indirectExpensesData.value.reduce((sum, r) => sum + (r.account_amounts[h] || 0), 0)
      expTotalRow.push(Math.round(total))
    })
    expTotalRow.push(Math.round(grandIndirectExpenseTotal.value || 0))
    expRows.push(expTotalRow)

    const wsExp = utils.aoa_to_sheet([expHeaders, ...expRows])
    const expColWidths = [{ wch: 8 }, { wch: 30 }, { wch: 40 }]
    expHeaders.slice(3).forEach(() => expColWidths.push({ wch: 18 }))
    wsExp['!cols'] = expColWidths

    utils.book_append_sheet(wb, wsExp, 'Indirect Expenses')
  }

  // Add Profit Sheet
  if (profitData.value.length) {
    const plList = profitPriceLists.value
    const headers = ['S.No', 'Cost Center Name', 'Cost Center']
    plList.forEach(pl => {
      headers.push(pl)
      headers.push(`${pl} Valuation Rate`)
      headers.push(`${pl} Profit`)
    })
    headers.push('Total Profit')

    const rows = profitData.value.map((r, idx) => {
      const row = [
        idx + 1,
        r.cost_center_name,
        r.cost_center
      ]
      plList.forEach(pl => {
        const sales = Math.round(r.sales_by_pl[pl] || 0)
        const valuation = Math.round(r.valuation_by_pl?.[pl] || 0)
        const profit = sales - valuation
        row.push(sales)
        row.push(valuation)
        row.push(profit)
      })
      row.push(Math.round(r.profit || 0))
      return row
    })

    const totalRow = ['', 'GRAND TOTAL', '']
    plList.forEach(pl => {
      const salesTotal = Math.round(getProfitPriceListTotal(pl) || 0)
      const valuationTotal = Math.round(getProfitValuationPriceListTotal(pl) || 0)
      const profitTotal = salesTotal - valuationTotal
      totalRow.push(salesTotal)
      totalRow.push(valuationTotal)
      totalRow.push(profitTotal)
    })
    totalRow.push(Math.round(grandProfitTotal.value || 0))
    rows.push(totalRow)

    const wsProfit = utils.aoa_to_sheet([headers, ...rows])
    const colWidths = [{ wch: 8 }, { wch: 30 }, { wch: 40 }]
    headers.slice(3).forEach(() => colWidths.push({ wch: 18 }))
    wsProfit['!cols'] = colWidths

    utils.book_append_sheet(wb, wsProfit, 'Cost Center Profit')
  }

  // Add Item Profit Sheet
  if (itemProfitData.value.length) {
    const itemHeaders = [
      'Cost Center', 'Price List', 'Item Code', 'Item Name', 'Qty', 
      'Selling Rate', 'Valuation Rate', 'Profit'
    ]

    const itemRows = itemProfitData.value.map(r => {
      const ccName = r.cost_center.split(" - ")[0]
      const qty = r.qty || 0
      const sales = r.sales_amount || 0
      const valuation = r.valuation_amount || 0
      const sellingRate = qty ? Math.round(sales / qty) : 0
      const valuationRate = qty ? Math.round(valuation / qty) : 0
      const profit = sales - valuation

      return [
        ccName,
        r.selling_price_list || 'Other/Direct',
        r.item_code,
        r.item_name,
        qty,
        sellingRate,
        valuationRate,
        Math.round(profit)
      ]
    })

    // Calculate totals
    const grandQty = itemProfitData.value.reduce((sum, r) => sum + (r.qty || 0), 0)
    const grandSales = itemProfitData.value.reduce((sum, r) => sum + (r.sales_amount || 0), 0)
    const grandValuation = itemProfitData.value.reduce((sum, r) => sum + (r.valuation_amount || 0), 0)
    const grandProfit = grandSales - grandValuation
    
    // Average rates for grand total
    const avgSellingRate = grandQty ? Math.round(grandSales / grandQty) : 0
    const avgValuationRate = grandQty ? Math.round(grandValuation / grandQty) : 0

    itemRows.push([
      'GRAND TOTAL',
      '',
      '',
      '',
      grandQty,
      avgSellingRate,
      avgValuationRate,
      Math.round(grandProfit)
    ])

    const wsItemProfit = utils.aoa_to_sheet([itemHeaders, ...itemRows])
    wsItemProfit['!cols'] = [
      { wch: 25 }, { wch: 18 }, { wch: 15 }, { wch: 30 }, { wch: 10 },
      { wch: 15 }, { wch: 15 }, { wch: 15 }
    ]

    utils.book_append_sheet(wb, wsItemProfit, 'Item Profit')
  }

  // Group bills by cost center
  const billsByCostCenter = {}
  billsData.value.forEach(b => {
    const cc = b.cost_center || 'No Cost Center'
    if (!billsByCostCenter[cc]) {
      billsByCostCenter[cc] = []
    }
    billsByCostCenter[cc].push(b)
  })

  // Add sheet for each cost center
  reportData.value.forEach(r => {
    const ccBills = billsByCostCenter[r.cost_center] || []
    
    const sheetHeaders = ['S.No', 'Bill No', 'Date', 'Customer ID', 'Customer Name', 'Price List', 'Bill Amount']
    
    const sheetRows = ccBills.map((b, idx) => [
      idx + 1,
      b.bill_no,
      formatDMY(b.posting_date, ''),
      b.customer,
      b.customer_name,
      b.selling_price_list || 'Other/Direct',
      Math.round(b.bill_amount || 0)
    ])
    
    const totalBillAmt = ccBills.reduce((sum, b) => sum + (b.bill_amount || 0), 0)
    sheetRows.push(['', 'TOTAL', '', '', '', '', Math.round(totalBillAmt || 0)])
    
    const rawName = r.cost_center_name || r.cost_center
    let cleanName = rawName.replace(/[:\\/?*\[\]]/g, '').substring(0, 31).trim()
    if (!cleanName) cleanName = 'Sheet'
    
    let finalSheetName = cleanName
    let counter = 1
    while (wb.SheetNames.includes(finalSheetName)) {
      finalSheetName = `${cleanName.substring(0, 27)}_${counter++}`
    }
    
    const wsAcc = utils.aoa_to_sheet([sheetHeaders, ...sheetRows])
    
    wsAcc['!cols'] = [
      { wch: 8 }, { wch: 20 }, { wch: 15 }, { wch: 20 }, { wch: 35 }, { wch: 20 }, { wch: 15 }
    ]
    
    utils.book_append_sheet(wb, wsAcc, finalSheetName)

    // Add Day-Wise Sales Sheet for this store
    const salesByDate = {}
    ccBills.forEach(b => {
      const date = b.posting_date || 'N/A'
      if (!salesByDate[date]) {
        salesByDate[date] = {}
        priceLists.value.forEach(pl => {
          salesByDate[date][pl] = 0
        })
        salesByDate[date].total = 0
      }
      const pl = b.selling_price_list || 'Other/Direct'
      const amt = Math.round(b.bill_amount || 0)
      salesByDate[date][pl] = (salesByDate[date][pl] || 0) + amt
      salesByDate[date].total += amt
    })

    const sortedDates = Object.keys(salesByDate).sort()
    if (sortedDates.length > 0) {
      const dailyHeaders = ['Date', ...priceLists.value, 'Day Total']
      const dailyRows = sortedDates.map(date => {
        const row = [formatDMY(date, date)]
        priceLists.value.forEach(pl => {
          row.push(salesByDate[date][pl] || 0)
        })
        row.push(salesByDate[date].total)
        return row
      })

      const grandTotals = ['GRAND TOTAL']
      priceLists.value.forEach(pl => {
        const plTotal = sortedDates.reduce((sum, date) => sum + (salesByDate[date][pl] || 0), 0)
        grandTotals.push(plTotal)
      })
      const totalSales = sortedDates.reduce((sum, date) => sum + (salesByDate[date].total || 0), 0)
      grandTotals.push(totalSales)
      dailyRows.push(grandTotals)

      const wsDaily = utils.aoa_to_sheet([dailyHeaders, ...dailyRows])
      const dailyColWidths = [{ wch: 15 }]
      priceLists.value.forEach(() => dailyColWidths.push({ wch: 18 }))
      dailyColWidths.push({ wch: 18 })
      wsDaily['!cols'] = dailyColWidths

      let dailyCleanName = `Daily - ${rawName}`.replace(/[:\\/?*\[\]]/g, '').substring(0, 31).trim()
      if (!dailyCleanName) dailyCleanName = 'Daily Sheet'

      let finalDailySheetName = dailyCleanName
      let dailyCounter = 1
      while (wb.SheetNames.includes(finalDailySheetName)) {
        finalDailySheetName = `${dailyCleanName.substring(0, 27)}_${dailyCounter++}`
      }

      utils.book_append_sheet(wb, wsDaily, finalDailySheetName)
    }
  })

  writeFile(wb, `CostCenterSaleReport_${fromDate.value}_to_${toDate.value}.xlsx`)
}

onMounted(async () => {
  try {
    const list = await getCompanies()
    companyList.value = list.map(c => c.name)
    if (!selectedCompany.value && companyList.value.length > 0) {
      selectedCompany.value = companyList.value[0]
      localStorage.setItem('wb-company', selectedCompany.value)
    }
  } catch (e) {
    console.error('Failed to load companies:', e)
  }
  fetchData()
})

watch(selectedCompany, (newVal) => {
  if (newVal) {
    localStorage.setItem('wb-company', newVal)
    fetchData()
  }
})
</script>

<style scoped>
/* Optional: improve scrolling for wide tables */
.overflow-x-auto {
  scrollbar-width: thin;
  scrollbar-color: var(--color-border) transparent;
}
.overflow-x-auto::-webkit-scrollbar {
  height: 6px;
}
.overflow-x-auto::-webkit-scrollbar-track {
  background: transparent;
}
.overflow-x-auto::-webkit-scrollbar-thumb {
  background-color: var(--color-border);
  border-radius: 20px;
}
</style>
