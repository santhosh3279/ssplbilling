<template>
  <div class="flex h-screen flex-col bg-[var(--color-bg)] font-sans text-[var(--color-text)] overflow-hidden">
    <header 
      class="grid grid-cols-[360px_1fr_700px] h-14 items-center border-b border-[var(--color-border)] bg-[var(--color-surface)] z-20 shrink-0 overflow-hidden transition-all duration-300"
      :style="postingDate !== getTodayIST() ? {
        '--color-surface': '#dc2626',
        '--color-border': 'rgba(255, 255, 255, 0.2)',
        '--color-text': '#ffffff',
        '--color-text-muted': 'rgba(255, 255, 255, 0.7)',
        '--color-info': '#ffffff',
        '--color-surface-raised': 'rgba(255, 255, 255, 0.15)',
        '--color-highlight': '#ffffff',
        '--color-text-on-highlight': '#dc2626'
      } : {}"
    >
      <!-- Col 1: App Title & Navigation -->
      <div class="flex items-center px-6 gap-4 border-r border-[var(--color-border)] h-full">
        <button @click="$router.push('/')" class="shrink-0 flex items-center gap-1.5 rounded-lg bg-[var(--color-surface-raised)]/50 px-2.5 py-1.5 text-xs font-bold text-[var(--color-text)] hover:bg-[var(--color-surface-raised)] hover:text-[var(--color-text)] transition-all active:scale-95">
          <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="m15 18-6-6 6-6"/></svg>
          Back
        </button>
        <button v-if="canAccessTile('sales')" @click="$router.push('/sales')" class="shrink-0 flex items-center gap-1.5 rounded-lg bg-[var(--color-surface-raised)]/50 px-2.5 py-1.5 text-xs font-bold text-[var(--color-text)] hover:bg-[var(--color-surface-raised)] hover:text-[var(--color-text)] transition-all active:scale-95">
          <span>🧾</span> Sales Invoice
        </button>
        <div class="flex items-center gap-2 font-bold text-[var(--color-info)] truncate">
          <div class="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-[var(--color-highlight)] text-[var(--color-text-on-highlight)]">
            <svg xmlns="http://www.w3.org/2000/svg" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><rect width="20" height="14" x="2" y="5" rx="2"/><line x1="2" x2="22" y1="10" y2="10"/></svg>
          </div>
          <span class="text-sm font-black tracking-widest uppercase text-[var(--color-text)] truncate">Cashier Desk</span>
        </div>
      </div>

      <!-- Col 2: Selected Invoice Info (Centered exactly above main section) -->
      <div class="flex items-center justify-between px-6 h-full overflow-hidden">
        <div v-if="selectedInvoice" class="flex-1 flex items-center justify-between gap-4 overflow-hidden animate-fade-in">
          <!-- Left: Bill No & Customer -->
          <div class="flex items-center gap-4 overflow-hidden">
            <h2 class="text-[21.6px] font-medium text-[var(--color-text)] leading-none truncate shrink-0">{{ selectedInvoice.name }}</h2>
            <div v-if="selectedInvoice.docstatus === 1 && (selectedInvoice.outstanding_amount || 0) <= 0.01" class="rounded px-1.5 py-0.5 bg-[var(--color-success)]/30 border border-[var(--color-success)]/30 shrink-0">
              <span class="text-[9px] font-black uppercase tracking-widest text-[var(--color-success)]">Paid</span>
            </div>
            <div v-if="selectedInvoice.mop" class="rounded px-1.5 py-0.5 shrink-0 border"
              :class="selectedInvoice.mop === 'Cash' ? 'bg-[var(--color-success)]/20 border-[var(--color-success)]/30 text-[var(--color-success)]' : 'bg-[var(--color-warning)]/20 border-[var(--color-warning)]/30 text-[var(--color-warning)]'">
              <span class="text-[9px] font-black uppercase tracking-widest">{{ selectedInvoice.mop }}</span>
            </div>
            <div class="h-4 w-[1px] bg-[var(--color-border)] shrink-0"></div>
            <span class="text-[17.5px] font-bold uppercase tracking-wider text-[var(--color-info)] truncate">{{ selectedInvoice.customer }}</span>
          </div>
          
          <!-- Right: Date & Print -->
          <div class="flex items-center gap-4 shrink-0">
            <span class="text-[13.75px] font-bold text-[var(--color-text-muted)] whitespace-nowrap">{{ formatDate(selectedInvoice.posting_date) }}<template v-if="formatTime(selectedInvoice.posting_time)"> · {{ formatTime(selectedInvoice.posting_time) }}</template></span>
            <button @click="showModifyModal = true" class="shrink-0 rounded-lg border border-[var(--color-border)] bg-[var(--color-surface-raised)] px-3 py-1.5 text-[12.5px] font-black uppercase tracking-widest text-[var(--color-text)] hover:bg-[var(--color-border)] active:scale-95 transition-all flex items-center gap-2">
              <svg xmlns="http://www.w3.org/2000/svg" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4Z"/></svg>
              Modify
            </button>
            <button @click="showPrintModal = true" class="shrink-0 rounded-lg border border-[var(--color-border)] bg-[var(--color-surface-raised)] px-3 py-1.5 text-[12.5px] font-black uppercase tracking-widest text-[var(--color-text)] hover:bg-[var(--color-border)] active:scale-95 transition-all flex items-center gap-2">
              <svg xmlns="http://www.w3.org/2000/svg" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M6 9V2h12v7"/><path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2"/><rect width="12" height="8" x="6" y="14"/></svg>
              Print
            </button>
          </div>
        </div>
        <div v-else class="text-[10px] font-bold uppercase tracking-widest text-[var(--color-text-muted)] italic opacity-50">
          No Bill Selected
        </div>
      </div>

      <!-- Col 3: User Profiles (Covers both right asides area) -->
      <div class="flex items-center justify-end px-6 border-l border-[var(--color-border)] h-full gap-4 bg-[var(--color-surface)]/50">
        <div class="flex items-center gap-2">
          <div class="text-right hidden xl:block">
            <div class="text-xs font-bold text-[var(--color-text)]">
              {{ session.fullName.value }}
              <span v-if="inheritedUser" class="font-normal text-[var(--color-text-muted)]"> ({{ inheritedUser }})</span>
            </div>
            <div class="truncate text-[10px] text-[var(--color-text-muted)]">{{ session.user.value }}</div>
          </div>
          <div class="flex h-8 w-8 items-center justify-center rounded-lg bg-gradient-to-br from-[var(--color-surface-raised)] to-[var(--color-border)] text-xs font-black text-[var(--color-text)] border border-[var(--color-border)]">
            {{ userInitials }}
          </div>
        </div>
      </div>
    </header>

    <!-- MAIN CONTENT -->
    <div class="flex flex-1 overflow-hidden">
      <!-- LEFT ASIDE: INVOICE LIST & CONTROLS -->
      <aside class="flex w-[360px] flex-col border-r border-[var(--color-border)] bg-[var(--color-bg)] z-10 shrink-0">
        
        <!-- SIDE PANEL CONTROLS -->
        <div class="p-2 border-b border-[var(--color-border)] space-y-2 bg-[var(--color-surface)]/30">
          <!-- Date & Toggle Section -->
          <div class="flex flex-col gap-2">
            <!-- Sidebar Title Section -->
            <div class="flex items-center justify-between bg-[var(--color-surface)] rounded-xl border border-[var(--color-border)] p-1 px-3 h-10">
              <div class="flex items-center gap-2">
                <span class="text-sm font-black uppercase tracking-wider text-[var(--color-text)]">
                  Draft Bills
                </span>
                <span class="flex h-5 items-center justify-center rounded-full bg-[var(--color-focus)]/10 px-2 text-[10px] font-black text-[var(--color-info)]">
                  {{ invoices.length }}
                </span>
              </div>
              <button
                @click="loadInvoices"
                class="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[var(--color-highlight)]/20 text-[var(--color-info)] border border-[var(--color-focus)]/30 hover:bg-[var(--color-highlight)] hover:text-[var(--color-text-on-highlight)] transition-all active:scale-90"
                title="Sync Bills"
              >
                <svg :class="{'animate-spin': loadingList}" xmlns="http://www.w3.org/2000/svg" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12a9 9 0 1 1-9-9c2.52 0 4.93 1 6.74 2.74L21 8"/><path d="M21 3v5h-5"/></svg>
              </button>
            </div>

            <!-- Series & Toggle -->
            <div class="flex items-center gap-2">
              <div class="flex-1 relative series-dropdown-container">
                <button 
                  @click="showSeriesDropdown = !showSeriesDropdown"
                  class="w-full rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] py-1.5 px-2 text-[11px] font-bold uppercase tracking-wider text-[var(--color-text)] outline-none focus:border-[var(--color-focus)] transition-all text-left flex justify-between items-center h-9"
                >
                  <span class="truncate">{{ sidebarSeries.length === availableSeries.length ? 'All Series' : (sidebarSeries.length > 0 ? sidebarSeries[0] + (sidebarSeries.length > 1 ? '..' : '') : 'None') }}</span>
                  <svg xmlns="http://www.w3.org/2000/svg" width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" :class="{'rotate-180': showSeriesDropdown}" class="transition-transform"><path d="m6 9 6 6 6-6"/></svg>
                </button>
                
                <!-- Dropdown Menu -->
                <div v-if="showSeriesDropdown" class="absolute top-full left-0 mt-1 w-full bg-[var(--color-surface)] border border-[var(--color-border)] rounded-xl shadow-2xl z-50 py-2 max-h-64 overflow-y-auto custom-scrollbar">
                  <div class="px-3 py-1.5 border-b border-[var(--color-border)] mb-1 flex items-center gap-2 hover:bg-[var(--color-surface-raised)] cursor-pointer select-none" @click="toggleAllSeries">
                    <input 
                      type="checkbox" 
                      :checked="sidebarSeries.length === availableSeries.length" 
                      class="rounded border-[var(--color-border)] text-[var(--color-info)] focus:ring-[var(--color-focus)] h-3 w-3 pointer-events-none" 
                    />
                    <span class="text-[11px] font-bold uppercase tracking-wider">All Series</span>
                  </div>
                  <div v-for="s in availableSeries" :key="s" class="px-3 py-1.5 flex items-center gap-2 hover:bg-[var(--color-surface-raised)] cursor-pointer select-none" @click="toggleSeries(s)">
                    <input 
                      type="checkbox" 
                      :checked="isSeriesSelected(s)" 
                      class="rounded border-[var(--color-border)] text-[var(--color-info)] focus:ring-[var(--color-focus)] h-3 w-3 pointer-events-none" 
                    />
                    <span class="text-[11px] font-bold uppercase tracking-wider">{{ s }}</span>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <!-- Search Bar -->
          <div class="relative group">
            <input
              v-model="searchQuery"
              @input="debouncedSearch"
              placeholder="Search bills..."
              class="w-full rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] py-2 pl-10 pr-3 text-[15px] font-bold text-[var(--color-text)] placeholder-[var(--color-text-muted)] outline-none focus:border-[var(--color-focus)] focus:ring-4 focus:ring-[var(--color-focus)]/10 transition-all"
            />
            <svg class="absolute left-3.5 top-2.5 text-[var(--color-text-muted)] group-focus-within:text-[var(--color-info)] transition-colors" xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg>
          </div>

          <!-- UPI queue: screen QR, phone pay link and machine requests, waiting or paid; click opens the bill,
               whose popup is the only place a waiting request is cancelled -->
          <div v-if="qrQueue.length" class="space-y-1">
            <div class="flex items-center justify-between px-1 text-[11px] font-black uppercase tracking-widest text-[var(--color-text-muted)]">
              <span>UPI Queue</span>
              <span>{{ qrQueue.filter(q => q.status === 'Pending').length }} waiting</span>
            </div>
            <div class="max-h-48 overflow-y-auto custom-scrollbar space-y-1">
              <div v-for="q in qrQueue" :key="q.order_id" class="flex items-stretch gap-1">
                <button
                  @click="openQueuedBill(q)"
                  class="flex flex-1 min-w-0 items-center justify-between gap-2 rounded-lg border px-2 py-1 text-left transition-all active:scale-[0.98]"
                  :class="q.status === 'Success'
                    ? 'bg-[var(--color-success)]/30 border-[var(--color-success)]/50 text-[var(--color-text)]'
                    : selectedInvoice?.name === q.sales_invoice
                      ? 'bg-[var(--color-info)]/20 border-[var(--color-info)]/40 text-[var(--color-text)]'
                      : 'bg-[var(--color-surface)] border-[var(--color-border)] text-[var(--color-text-muted)] hover:bg-[var(--color-surface-raised)]'"
                >
                  <div class="min-w-0">
                    <div class="truncate text-[13px] font-black">{{ q.customer_name || q.customer }}</div>
                    <div class="truncate text-[10px] font-bold opacity-70">{{ q.sales_invoice }} · {{ q.customer_mobile || (q.channel === 'EDC' ? 'Machine' : 'Screen QR') }}</div>
                  </div>
                  <div class="shrink-0 text-right">
                    <div class="font-mono text-[15px] font-black">₹{{ fmt(q.amount) }}</div>
                    <div class="text-[9px] font-black uppercase tracking-widest" :class="q.status === 'Success' ? 'text-[var(--color-success)]' : 'text-[var(--color-warning)]'">{{ q.status === 'Success' ? 'Paid' : 'Waiting' }}</div>
                  </div>
                </button>
              </div>
            </div>
          </div>
        </div>

        <div class="flex-1 overflow-y-auto custom-scrollbar">
          <div v-if="loadingList" class="flex flex-col items-center justify-center py-15 gap-4">
            <div class="h-6 w-6 animate-spin rounded-full border-2 border-[var(--color-focus)] border-t-transparent"></div>
            <span class="text-[15px] font-bold text-[var(--color-text-muted)] uppercase tracking-widest">Loading...</span>
          </div>
          <div v-else-if="invoices.length === 0" class="flex flex-col items-center justify-center py-15 text-center px-8">
            <div class="mb-4 rounded-xl bg-[var(--color-surface)] p-5 text-[var(--color-text-muted)]">
              <svg xmlns="http://www.w3.org/2000/svg" width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect width="18" height="18" x="3" y="4" rx="2" ry="2"/><line x1="16" x2="16" y1="2" y2="6"/><line x1="8" x2="8" y1="2" y2="6"/><line x1="3" x2="21" y1="10" y2="10"/></svg>
            </div>
            <div class="text-[17.5px] font-bold text-[var(--color-text-muted)]">No bills found</div>
            <div class="text-[12.5px] text-[var(--color-text-muted)] uppercase tracking-widest mt-1.5">Pending drafts will appear here</div>
          </div>
          <div v-else class="p-2.5 space-y-4">
            <div v-for="bucket in bucketedInvoices" :key="bucket.date" class="space-y-1 select-none">
              <!-- Date Bucket Header -->
              <div class="flex items-center justify-between px-2.5 py-0.5 bg-[var(--color-highlight)] text-[var(--color-text-on-highlight)] rounded-lg shadow-sm">
                <span class="text-[16.5px] font-black uppercase tracking-wider">
                  {{ bucket.label }}
                </span>
                <span class="text-[12px] font-black uppercase tracking-widest opacity-90">
                  {{ bucket.invoices.length }} {{ bucket.invoices.length === 1 ? 'bill' : 'bills' }}
                </span>
              </div>
              
              <!-- Invoices List -->
              <div class="space-y-1">
                <button
                  v-for="inv in bucket.invoices"
                  :key="inv.name"
                  :data-inv-name="inv.name"
                  @click="selectInvoice(inv)"
                  class="group flex w-full flex-col rounded-xl p-1 text-left transition-all active:scale-[0.98]"
                  :class="highlightedInvoiceName === inv.name
                    ? 'bg-[var(--color-focus)] text-[var(--color-text-on-focus)] shadow-lg'
                    : 'bg-[var(--color-surface)] hover:bg-[var(--color-surface-raised)] border border-[var(--color-border)] text-[var(--color-text-muted)]'"
                >
                  <div class="flex items-center justify-between mb-0.5">
                    <span
                      class="rounded px-2 py-0.5 text-[11.25px] font-black uppercase tracking-wider"
                      :class="highlightedInvoiceName === inv.name
                        ? 'bg-[var(--color-focus)]/50 text-[var(--color-text-on-focus)]'
                        : inv.docstatus === 0 
                          ? 'bg-[var(--color-surface-raised)] text-[var(--color-text-muted)]' 
                          : (inv.outstanding_amount <= 0.01 ? 'bg-[var(--color-success)]/40 text-[var(--color-success)]' : 'bg-[var(--color-danger)]/40 text-[var(--color-danger)]')"
                    >
                      {{ inv.docstatus === 0 ? 'DRAFT' : (inv.outstanding_amount <= 0.01 ? 'PAID' : 'UNPAID') }}
                    </span>
                    <span v-if="inv.mop"
                      class="rounded px-2 py-0.5 text-[11.25px] font-black uppercase tracking-wider border ml-1"
                      :class="highlightedInvoiceName === inv.name
                        ? 'border-white/30 text-white'
                        : inv.mop === 'Cash' ? 'bg-[var(--color-success)]/10 border-[var(--color-success)]/20 text-[var(--color-success)]' : 'bg-[var(--color-warning)]/10 border-[var(--color-warning)]/20 text-[var(--color-warning)]'"
                    >
                      {{ inv.mop }}
                    </span>
                    <div class="flex items-center gap-3">
                      <span class="text-[11.25px] font-black uppercase tracking-widest opacity-70">{{ inv.items_count || 0 }} items</span>
                      <span v-if="formatTime(inv.posting_time)" class="text-[13px] font-medium" :class="highlightedInvoiceName === inv.name ? 'text-[var(--color-text-on-focus)]' : 'text-[var(--color-text-muted)]'">
                        {{ formatTime(inv.posting_time) }}
                      </span>
                    </div>
                  </div>
                  <div class="flex items-center justify-between mb-0.5">
                    <div class="text-[17.5px] font-bold leading-tight" :class="highlightedInvoiceName === inv.name ? 'text-[var(--color-text-on-focus)]' : 'text-[var(--color-text)]'">{{ inv.name }}</div>
                    <div class="font-mono text-[27px] font-bold shrink-0" :class="highlightedInvoiceName === inv.name ? 'text-[var(--color-text-on-focus)]' : (((inv.rounded_total || inv.grand_total) < 0) ? 'text-[var(--color-danger)]' : 'text-[var(--color-success)]')">{{ fmt(inv.rounded_total || inv.grand_total) }}</div>
                  </div>
                  <div class="truncate text-[16.5px] mt-0.5" :class="highlightedInvoiceName === inv.name ? 'text-[var(--color-text-on-focus)]' : 'text-[var(--color-text-muted)]'">
                    {{ inv.customer }}
                  </div>
                </button>
              </div>
            </div>
          </div>
        </div>
      </aside>

      <!-- CENTER: INVOICE PREVIEW -->
      <main class="flex flex-1 flex-col bg-[var(--color-bg)] overflow-hidden relative">
        <div v-if="!selectedInvoice" class="flex flex-1 flex-col items-center justify-center text-[var(--color-text-muted)]">
          <div class="mb-6 h-28 w-28 opacity-20">
            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1" stroke-linecap="round" stroke-linejoin="round" class="h-full w-full"><path d="M14.5 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7.5L14.5 2z"/><polyline points="14 2 14 8 20 8"/><line x1="16" x2="8" y1="13" y2="13"/><line x1="16" x2="8" y1="17" y2="17"/><line x1="10" x2="8" y1="9" y2="9"/></svg>
          </div>
          <div class="text-base font-bold text-[var(--color-text-muted)]">Select a bill to process payment</div>
          <div class="mt-3 flex items-center gap-4 text-xs font-bold uppercase tracking-[0.2em] text-[var(--color-text-muted)]">
            <span class="flex items-center gap-1">
              <kbd class="rounded border border-[var(--color-border)] bg-[var(--color-surface)] px-1.5 py-0.5 font-mono text-[10px] text-[var(--color-text-muted)]">↑</kbd>
              <kbd class="rounded border border-[var(--color-border)] bg-[var(--color-surface)] px-1.5 py-0.5 font-mono text-[10px] text-[var(--color-text-muted)]">↓</kbd>
              Navigate
            </span>
            <span class="flex items-center gap-1">
              <kbd class="rounded border border-[var(--color-border)] bg-[var(--color-surface)] px-1.5 py-0.5 font-mono text-[10px] text-[var(--color-text-muted)]">ENTER</kbd>
              Select
            </span>
          </div>
        </div>

        <template v-else>
          <!-- Items Table -->
          <div class="flex-1 overflow-y-auto custom-scrollbar px-6 py-4">
            <div v-if="loadingPreview" class="flex flex-col items-center justify-center h-64 gap-3">
              <div class="h-7 w-7 animate-spin rounded-full border-2 border-[var(--color-focus)] border-t-transparent"></div>
              <span class="text-xs font-bold text-[var(--color-text-muted)] uppercase tracking-[0.2em]">Loading details...</span>
            </div>
            <div v-else class="rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] overflow-hidden">
              <table class="w-full text-left border-collapse">
                <thead>
                  <tr class="bg-[var(--color-surface-raised)]/50 text-[15px] uppercase tracking-widest text-[var(--color-text-muted)] border-b border-[var(--color-border)]">
                    <th class="px-3 py-1.5 font-medium">Item Details</th>
                    <th class="px-3 py-1.5 text-right font-medium">Qty</th>
                    <th class="px-3 py-1.5 text-right font-medium">Rate</th>
                    <th class="px-3 py-1.5 text-right font-medium">Amount</th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-[var(--color-border)]/50">
                  <tr v-for="item in previewItems" :key="item.name" class="hover:bg-[var(--color-surface-raised)]/30 transition-colors">
                    <td class="px-3 py-1.5">
                      <div class="text-[21px] text-[var(--color-text)]">
                        {{ item.item_name }}
                        <!-- Backend is_free_item flag; rate-0 fallback for rows saved before it was stored -->
                        <span
                          v-if="item.is_free_item === 1 || !Number(item.rate)"
                          class="ml-1 rounded bg-[var(--color-success)] px-1.5 text-[20px] font-bold uppercase leading-tight text-[var(--color-text-on-highlight)]"
                        >Free</span>
                      </div>
                    </td>
                    <td class="px-3 py-1.5 text-right font-mono text-[21px] text-[var(--color-text-muted)]">{{ fmtQty(item.qty) }} {{ item.uom }}</td>
                    <td class="px-3 py-1.5 text-right font-mono text-[21px] text-[var(--color-text-muted)]">{{ fmt(item.rate) }}</td>
                    <td class="px-3 py-1.5 text-right font-mono text-[21px] text-[var(--color-text)]">{{ fmt(item.qty * item.rate) }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>

          <!-- Summary Bar -->
          <div class="border-t border-[var(--color-border)] bg-[var(--color-surface)] px-6 py-4">
            <div class="flex items-end justify-between">
              <div class="flex gap-6">
                <div class="space-y-0.5">
                  <div class="text-[10px] font-bold uppercase tracking-widest text-[var(--color-text-muted)]">Total Qty</div>
                  <div class="text-xl font-black tracking-tight text-[var(--color-text)]">{{ fmtQty(previewItems.reduce((acc, i) => acc + i.qty, 0)) }}</div>
                </div>
                <div class="space-y-0.5">
                  <div class="text-[10px] font-bold uppercase tracking-widest text-[var(--color-text-muted)]">Items</div>
                  <div class="text-xl font-black tracking-tight text-[var(--color-text)]">{{ previewItems.length }}</div>
                </div>
              </div>
              <div class="flex items-center gap-3">
                <!-- Compact Reconcile Alert -->
                <button v-if="unallocatedPayments.length > 0 && (selectedInvoice.rounded_total || selectedInvoice.grand_total || 0) > 0" 
                  @click="showReconcileModal = true"
                  class="bg-[var(--color-warning)]/10 border border-[var(--color-warning)]/30 rounded-2xl px-10 py-3 flex items-center gap-5 hover:bg-[var(--color-warning)]/20 transition-all group shadow-md min-w-[240px]"
                  title="Unallocated cash available to adjust"
                >
                  <div class="h-10 w-10 rounded-xl bg-[var(--color-warning)]/20 flex items-center justify-center text-[var(--color-warning)] group-hover:scale-110 transition-transform text-2xl font-black">
                    ₹
                  </div>
                  <div class="text-left">
                    <div class="text-[13.5px] font-black uppercase tracking-widest text-[var(--color-warning)] leading-none">Unallocated</div>
                    <div class="text-[21px] font-black text-[var(--color-warning)]/80 font-mono leading-none mt-1.5">₹{{ fmt(unallocatedAmountTotal) }}</div>
                  </div>
                </button>

                <!-- Allocated Advances Table in Bottom Panel -->
                <div v-if="selectedInvoice?.advances?.length > 0" class="flex flex-col mr-2">
                  <div class="rounded-xl border border-[var(--color-info)]/20 bg-[var(--color-info)]/5 overflow-hidden shadow-sm">
                    <table class="min-w-[280px] border-collapse">
                      <tbody class="divide-y divide-[var(--color-info)]/10">
                        <tr v-for="adv in selectedInvoice.advances.slice(0, 3)" :key="adv.reference_name" class="hover:bg-[var(--color-info)]/10 transition-colors">
                          <td class="px-3 py-1 text-[11px] font-black uppercase tracking-wider text-[var(--color-info)] border-r border-[var(--color-info)]/10 bg-[var(--color-info)]/5">
                            <div class="flex items-center gap-2">
                              <div class="h-1 w-1 rounded-full bg-[var(--color-info)]"></div>
                              <span class="truncate max-w-[150px]">{{ adv.reference_name }}</span>
                            </div>
                          </td>
                          <td class="px-3 py-1 text-right font-mono text-[16px] font-black text-[var(--color-text)]">
                            ₹{{ fmt(adv.allocated_amount) }}
                          </td>
                          <td class="px-2 py-1 text-center">
                            <button 
                              @click="removeAdvance(adv)"
                              class="text-[var(--color-text-muted)] hover:text-[var(--color-danger)] p-0.5 rounded transition-colors inline-flex items-center align-middle"
                              title="Remove credit note allocation"
                            >
                              <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
                            </button>
                          </td>
                        </tr>
                      </tbody>
                    </table>
                  </div>
                </div>

                <!-- Template-wise Tax Breakdown -->
                <div v-if="taxSummary.length > 0" class="flex flex-col mr-2">
                  <div class="rounded-xl border border-[var(--color-border)] bg-[var(--color-surface-raised)]/40 overflow-hidden shadow-sm">
                    <table class="min-w-[300px] border-collapse">
                      <tbody class="divide-y divide-[var(--color-border)]/50">
                        <tr v-for="grp in taxSummary" :key="grp.template" class="hover:bg-[var(--color-surface-raised)]/60 transition-colors">
                          <td class="px-3 py-1 text-[11px] font-black uppercase tracking-wider text-[var(--color-text-muted)] border-r border-[var(--color-border)]/40">
                            {{ taxTemplateLabel(grp.template) }}
                          </td>
                          <td class="px-3 py-1 text-right font-mono text-[13px] text-[var(--color-text-muted)] border-r border-[var(--color-border)]/40" :title="'Taxable value'">
                            {{ fmt(grp.taxable_amount) }}
                          </td>
                          <td class="px-3 py-1 text-right font-mono text-[15px] font-black text-[var(--color-text)]">
                            ₹{{ fmt(grp.tax_amount) }}
                          </td>
                        </tr>
                        <tr class="bg-[var(--color-surface-raised)]/70">
                          <td class="px-3 py-1 text-[11px] font-black uppercase tracking-wider text-[var(--color-text)] border-r border-[var(--color-border)]/40" colspan="2">
                            Total Tax<span v-if="selectedInvoice?.is_inclusive" class="ml-1 normal-case font-bold text-[var(--color-text-muted)]">(incl.)</span>
                          </td>
                          <td class="px-3 py-1 text-right font-mono text-[16px] font-black text-[var(--color-text)]">
                            ₹{{ fmt(totalTax) }}
                          </td>
                        </tr>
                      </tbody>
                    </table>
                  </div>
                </div>

                <div class="flex items-center gap-4 bg-[var(--color-info)]/10 px-4 py-2 rounded-xl border border-[var(--color-info)]/20 shadow-sm">
                  <div class="text-[15px] font-black uppercase tracking-[0.2em] text-[var(--color-info)]">Grand Total</div>
                  <div class="text-[36px] font-black tracking-tighter text-[var(--color-text)] font-mono">₹{{ fmt(selectedInvoice.rounded_total || selectedInvoice.grand_total) }}</div>
                </div>
              </div>
            </div>
          </div>
        </template>
      </main>

      <!-- RIGHT ASIDE: PAYMENT CONTROLS -->
      <aside class="flex w-[380px] flex-col border-l border-[var(--color-border)] bg-[var(--color-surface)] z-10 shrink-0">
        <div class="p-5 border-b border-[var(--color-border)] bg-[var(--color-surface)]/50">
          <h3 class="text-[10px] font-black uppercase tracking-[0.2em] text-[var(--color-text-muted)] mb-4 flex items-center gap-2">
            <div class="h-1.5 w-1.5 rounded-full bg-[var(--color-highlight)]"></div>
            Payment Settlement
          </h3>

          <div v-if="!selectedInvoice" class="flex flex-col items-center justify-center h-64 text-center">
            <p class="text-xs font-bold text-[var(--color-text-muted)] leading-relaxed px-10">Select a bill from the left to enable payment processing</p>
          </div>

          <template v-else>
            <div class="space-y-3">
              <!-- Allocated Advances -->
              <div v-if="selectedInvoice?.advances?.length > 0" class="space-y-2 mb-2 animate-in fade-in slide-in-from-top-1 duration-300">
                <div class="flex items-center gap-2 px-1 mb-1">
                  <div class="h-1 w-1 rounded-full bg-[var(--color-info)]"></div>
                  <span class="text-[9px] font-black uppercase tracking-widest text-[var(--color-info)]">Allocated Advances</span>
                </div>
                <div v-for="adv in selectedInvoice.advances" :key="adv.reference_name" 
                  class="flex items-center justify-between p-2.5 rounded-xl bg-[var(--color-info)]/10 border border-[var(--color-info)]/20 text-[11px] font-bold uppercase tracking-wider text-[var(--color-info)] group hover:bg-[var(--color-info)]/15 transition-colors shadow-sm">
                  <div class="flex items-center gap-2 flex-1 min-w-0">
                    <svg xmlns="http://www.w3.org/2000/svg" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" class="opacity-70 group-hover:scale-110 transition-transform shrink-0"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" x2="12" y1="15" y2="3"/></svg>
                    <span class="truncate max-w-[150px]">{{ adv.reference_name }}</span>
                  </div>
                  <div class="flex items-center gap-2 shrink-0">
                    <span class="font-mono text-[13px] font-black">₹{{ fmt(adv.allocated_amount) }}</span>
                    <button 
                      @click="removeAdvance(adv)"
                      class="text-[var(--color-text-muted)] hover:text-[var(--color-danger)] p-0.5 rounded transition-colors"
                      title="Remove credit note allocation"
                    >
                      <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
                    </button>
                  </div>
                </div>
              </div>

              <!-- Summary Mini-Card -->
              <div class="relative rounded-xl bg-[var(--color-bg)] border border-[var(--color-border)] p-4">
                <!-- Credit Badge -->
                <div v-if="isCredit" class="absolute -top-2 -right-2 z-10 flex h-6 w-6 items-center justify-center rounded-full bg-[var(--color-danger)] text-[var(--color-text-on-highlight)] shadow-lg animate-pulse ring-4 ring-[var(--color-bg)]">
                  <svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"><path d="M12 9v4"/><path d="M12 17h.01"/></svg>
                </div>

                <div class="flex justify-between items-start mb-4">
                  <div>
                    <div class="text-[15px] font-bold uppercase tracking-widest text-[var(--color-text-muted)] mb-1">Bill Amount</div>
                    <div class="text-[36px] font-black tracking-tight text-[var(--color-text)] font-mono">
                      ₹{{ fmt(amountToCollect) }}
                    </div>
                  </div>
                  <div class="text-right">
                    <div class="text-[10px] font-bold uppercase tracking-widest text-[var(--color-text-muted)] mb-1">Status</div>
                    <span class="inline-flex rounded px-2 py-0.5 text-[10px] font-black uppercase tracking-widest border"
                      :class="isCredit ? 'bg-[var(--color-danger)]/40 border-[var(--color-danger)] text-[var(--color-danger)]' : 'bg-[var(--color-success)]/30 border-[var(--color-success)] text-[var(--color-success)]'">
                      {{ isCredit ? 'Credit' : 'Cash' }}
                    </span>
                  </div>
                </div>

                <div class="space-y-2 border-t border-[var(--color-border)] pt-3">
                  <div class="flex justify-between items-center">
                    <span class="text-[18px] font-bold text-[var(--color-text-muted)]">Paid Amount</span>
                    <span class="font-mono font-bold text-[var(--color-text)] text-[18px]">₹{{ fmt(totalPaid) }}</span>
                  </div>
                  <div class="flex justify-between items-center">
                    <span class="text-[18px] font-bold uppercase tracking-widest" :class="balance <= 0.01 ? 'text-[var(--color-danger)]' : 'text-[var(--color-text-muted)]'">
                      {{ balance <= 0.01 ? 'Change Return' : 'Balance Due' }}
                    </span>
                    <span class="text-[30px] font-black font-mono" :class="balance <= 0.01 ? 'text-[var(--color-danger)]' : 'text-[var(--color-info)]'">
                      ₹{{ fmt(Math.abs(balance)) }}
                    </span>
                  </div>
                </div>
              </div>

              <!-- Payment Mode Selector Buttons -->
              <div class="flex gap-2">
                <button
                  @click="toggleCredit(false)"
                  :disabled="isSecondaryParty || selectedInvoice?.is_return"
                  class="flex-1 flex items-center justify-center gap-2 rounded-xl py-1.25 text-[17.5px] font-black uppercase tracking-widest transition-all border"
                  :class="[
                    !isCredit ? 'bg-[var(--color-success)]/30 border-[var(--color-success)] text-[var(--color-success)] shadow-lg' : 'bg-[var(--color-surface)] border-[var(--color-border)] text-[var(--color-text-muted)] hover:bg-[var(--color-surface-raised)]',
                    (isSecondaryParty || selectedInvoice?.is_return) ? 'opacity-30 cursor-not-allowed' : ''
                  ]"
                  :title="isSecondaryParty ? 'Secondary parties can only process Credit Sales' : (selectedInvoice?.is_return ? 'Sales returns can only be processed as Credit' : '')"
                >
                  <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><rect width="20" height="14" x="2" y="5" rx="2"/><line x1="2" x2="22" y1="10" y2="10"/></svg>
                  Cash Bill
                </button>
                <button
                  @click="toggleCredit(true)"
                  class="flex-1 flex items-center justify-center gap-2 rounded-xl py-1.25 text-[17.5px] font-black uppercase tracking-widest transition-all border"
                  :class="isCredit ? 'bg-[var(--color-danger)]/40 border-[var(--color-danger)] text-[var(--color-danger)] shadow-lg' : 'bg-[var(--color-surface)] border-[var(--color-border)] text-[var(--color-text-muted)] hover:bg-[var(--color-surface-raised)]'"
                >
                  <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/></svg>
                  Credit
                </button>
              </div>

              <!-- Posting Date Selector -->
              <div class="flex flex-col gap-1.5 pb-2">
                <label class="text-[10px] font-black uppercase tracking-[0.2em] text-[var(--color-text-muted)] text-center block w-full">Posting Date</label>
                <div 
                  class="flex items-center justify-between gap-1.5 rounded-xl border p-0.5 transition-all duration-300"
                  :class="postingDate !== getTodayIST()
                    ? 'bg-red-600 border-red-700 text-white'
                    : 'bg-[var(--color-bg)] border-[var(--color-border)]'
                  "
                >
                  <button 
                    v-if="canModifyDate()"
                    type="button"
                    @click="adjustPostingDate(-1)" 
                    class="rounded-lg p-[4px] transition-colors shrink-0"
                    :class="postingDate !== getTodayIST()
                      ? 'text-white/70 hover:bg-white/10 hover:text-white'
                      : 'text-[var(--color-text-muted)] hover:bg-[var(--color-surface-raised)] hover:text-[var(--color-text)]'
                    "
                    title="Previous Day"
                  >
                    <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="m15 18-6-6 6-6"/></svg>
                  </button>
                  <div class="flex-1 flex items-center justify-center gap-1.5 min-w-0">
                    <input
                      ref="postingDateInput"
                      type="date"
                      v-model="postingDate"
                      :disabled="!canModifyDate()"
                      @click="openPostingDateCalendar"
                      class="bg-transparent border-none text-2xl font-black focus:ring-0 p-0 text-center transition-all duration-300 w-[165px]"
                      :class="[
                        postingDate !== getTodayIST() ? 'text-white' : 'text-[var(--color-text)]',
                        !canModifyDate() ? 'cursor-default pointer-events-none' : 'cursor-pointer'
                      ]"
                    />
                    <button
                      v-if="canModifyDate()"
                      type="button"
                      @click="openPostingDateCalendar"
                      class="rounded-lg p-[5px] transition-colors shrink-0"
                      :class="postingDate !== getTodayIST()
                        ? 'text-white/80 hover:bg-white/20 hover:text-white'
                        : 'text-[var(--color-text-muted)] hover:bg-[var(--color-surface-raised)] hover:text-[var(--color-text)]'
                      "
                      title="Open Calendar"
                    >
                      <svg xmlns="http://www.w3.org/2000/svg" width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
                        <rect width="18" height="18" x="3" y="4" rx="2" ry="2"/>
                        <line x1="16" x2="16" y1="2" y2="6"/>
                        <line x1="8" x2="8" y1="2" y2="6"/>
                        <line x1="3" x2="21" y1="10" y2="10"/>
                      </svg>
                    </button>
                  </div>
                  <button 
                    v-if="canModifyDate()"
                    type="button"
                    @click="adjustPostingDate(1)" 
                    class="rounded-lg p-[4px] transition-colors shrink-0"
                    :class="postingDate !== getTodayIST()
                      ? 'text-white/70 hover:bg-white/10 hover:text-white'
                      : 'text-[var(--color-text-muted)] hover:bg-[var(--color-surface-raised)] hover:text-[var(--color-text)]'
                    "
                    title="Next Day"
                  >
                    <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="m9 18 6-6-6-6"/></svg>
                  </button>
                </div>
              </div>

              <!-- Input Grid -->
              <div v-if="!isCredit" class="space-y-2">
                <div class="group relative">
                  <div class="absolute left-5 top-1/2 -translate-y-1/2 text-[18px] font-black text-[var(--color-text-muted)] group-focus-within:text-[var(--color-info)] transition-colors uppercase">{{ cashLabel }}</div>
                  <input
                    ref="cashInput"
                    type="number"
                    v-model="payments.cash"
                    @focus="$event.target.select()"
                    step="0.01"
                    class="w-full rounded-2xl border border-[var(--color-border)] bg-[var(--color-bg)] py-3 pl-24 pr-6 text-right font-mono text-[24px] font-black text-[var(--color-text)] focus:border-[var(--color-focus)] focus:ring-4 focus:ring-[var(--color-focus)]/20 transition-all"
                  />
                </div>
                <div class="group relative flex items-center">
                  <div :ref="bindUpiOverlay" class="absolute left-5 top-1/2 -translate-y-1/2 flex items-center gap-2 whitespace-nowrap z-10">
                    <span class="text-[18px] font-black text-[var(--color-text-muted)] group-focus-within:text-[var(--color-success)] transition-colors uppercase">{{ upiLabel }}</span>
                    <button
                      v-if="upiWaiting"
                      @click="openQueuedBill(upiWaiting)"
                      type="button"
                      title="Open the waiting UPI request; cancel it there to change the UPI amount"
                      class="px-2 py-1 rounded-lg bg-[var(--color-warning)] text-white font-black text-[13px] uppercase tracking-wider hover:opacity-90 focus:outline-none focus:ring-2 focus:ring-[var(--color-warning)] active:scale-95 transition-all shadow-sm"
                    >
                      Waiting
                    </button>
                    <button
                      v-if="hasPaytmMachine && !upiLocked && !upiWaiting"
                      @click="openPaytmModal('QR')"
                      type="button"
                      title="Show the UPI QR for this amount on the Paytm machine"
                      class="px-2 py-1 rounded-lg bg-[var(--color-success)] text-white font-black text-[15px] uppercase tracking-wider hover:opacity-90 focus:outline-none focus:ring-2 focus:ring-[var(--color-success)] active:scale-95 transition-all shadow-sm"
                    >
                      UPI
                    </button>
                    <button
                      v-if="paytm.qrEnabled && !upiLocked && !upiWaiting"
                      @click="openPaytmQr"
                      type="button"
                      title="Send the UPI pay QR or Paytm payment link for this amount to the customer's WhatsApp"
                      class="px-2 py-1 rounded-lg bg-[var(--color-info)] text-white hover:opacity-90 focus:outline-none focus:ring-2 focus:ring-[var(--color-info)] active:scale-95 transition-all shadow-sm"
                    >
                      <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72c.13.96.36 1.9.7 2.81a2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45c.91.34 1.85.57 2.81.7A2 2 0 0 1 22 16.92z"/></svg>
                    </button>
                  </div>
                  <input
                    ref="upiInput"
                    type="number"
                    v-model="payments.upi"
                    :readonly="upiLocked || !!upiWaiting"
                    :title="upiLocked ? 'Received through Paytm — locked' : upiWaiting ? 'Waiting for the UPI QR — cancel it to change' : ''"
                    @focus="$event.target.select()"
                    step="0.01"
                    class="read-only:bg-[var(--color-success)]/10 read-only:border-[var(--color-success)]/50 read-only:cursor-not-allowed w-full rounded-2xl border border-[var(--color-border)] bg-[var(--color-bg)] py-3 pr-6 text-right font-mono text-[24px] font-black text-[var(--color-text)] focus:border-[var(--color-success)] focus:ring-4 focus:ring-[var(--color-success)]/20 transition-all"
                    :style="{ paddingLeft: `${upiInputPad}px` }"
                  />
                </div>
                <!-- Saved as the UPI Payment Entry's Reference No; Paytm fills it on a machine payment -->
                <div v-if="Number(payments.upi) > 0" class="relative">
                  <input
                    v-model.trim="upiRefNo"
                    :readonly="upiLocked || !!upiWaiting"
                    type="text"
                    tabindex="-1"
                    placeholder="UPI Ref No (optional)"
                    class="read-only:bg-[var(--color-success)]/10 read-only:border-[var(--color-success)]/50 read-only:cursor-not-allowed w-full rounded-xl border border-[var(--color-border)] bg-[var(--color-bg)] py-1.5 px-4 text-right font-mono text-[14px] font-bold text-[var(--color-text)] placeholder:text-[var(--color-text-muted)] focus:border-[var(--color-success)] outline-none transition-all"
                  />
                  <div v-if="linkedUnknown('upi')" class="absolute left-2 top-1/2 -translate-y-1/2 flex items-center gap-1.5">
                    <span class="text-[12px] font-bold text-[var(--color-text-muted)]">{{ unknownLink.upi }}</span>
                    <button
                      type="button"
                      data-testid="linked-unknown-upi-change"
                      @click="changeUnknown('upi')"
                      class="rounded-lg bg-[var(--color-surface-raised)] px-2 py-0.5 text-[12px] font-black uppercase tracking-wider text-[var(--color-text)] hover:bg-[var(--color-midlight)] focus:outline-none focus:ring-2 focus:ring-[var(--color-focus)]"
                    >Change</button>
                    <button
                      type="button"
                      data-testid="linked-unknown-upi-remove"
                      @click="removeUnknown('upi')"
                      class="rounded-lg bg-[var(--color-danger)]/15 px-2 py-0.5 text-[12px] font-black uppercase tracking-wider text-[var(--color-danger)] hover:bg-[var(--color-danger)]/25 focus:outline-none focus:ring-2 focus:ring-[var(--color-danger)]"
                    >Remove</button>
                  </div>
                </div>
                <div class="group relative flex items-center">
                  <div :ref="bindCardOverlay" class="absolute left-5 top-1/2 -translate-y-1/2 flex items-center gap-2 whitespace-nowrap z-10">
                    <span class="text-[18px] font-black text-[var(--color-text-muted)] group-focus-within:text-[var(--color-info)] transition-colors uppercase">{{ cardLabel }}</span>
                    <button
                      v-if="hasPaytmMachine && !cardLocked"
                      @click="openPaytmModal('CARD')"
                      type="button"
                      title="Take a card payment for this amount on the Paytm machine"
                      class="px-2 py-1 rounded-lg bg-[var(--color-info)] text-white font-black text-[15px] uppercase tracking-wider hover:opacity-90 focus:outline-none focus:ring-2 focus:ring-[var(--color-info)] active:scale-95 transition-all shadow-sm"
                    >
                      Card
                    </button>
                  </div>
                  <input
                    ref="cardInput"
                    type="number"
                    v-model="payments.card"
                    :readonly="cardLocked"
                    :title="cardLocked ? 'Received through Paytm — locked' : ''"
                    @focus="$event.target.select()"
                    step="0.01"
                    class="read-only:bg-[var(--color-success)]/10 read-only:border-[var(--color-success)]/50 read-only:cursor-not-allowed w-full rounded-2xl border border-[var(--color-border)] bg-[var(--color-bg)] py-3 pr-6 text-right font-mono text-[24px] font-black text-[var(--color-text)] focus:border-[var(--color-info)] focus:ring-4 focus:ring-[var(--color-info)]/20 transition-all"
                    :style="{ paddingLeft: `${cardInputPad}px` }"
                  />
                </div>
                <!-- Card ref of the linked Paytm Unknown Payment (otherwise asked on posting) -->
                <div v-if="linkedUnknown('card')" class="relative">
                  <input
                    :value="cardRefNo"
                    readonly
                    type="text"
                    tabindex="-1"
                    class="bg-[var(--color-success)]/10 border-[var(--color-success)]/50 cursor-not-allowed w-full rounded-xl border py-1.5 px-4 text-right font-mono text-[14px] font-bold text-[var(--color-text)] outline-none"
                  />
                  <div v-if="linkedUnknown('card')" class="absolute left-2 top-1/2 -translate-y-1/2 flex items-center gap-1.5">
                    <span class="text-[12px] font-bold text-[var(--color-text-muted)]">{{ unknownLink.card }}</span>
                    <button
                      type="button"
                      data-testid="linked-unknown-card-change"
                      @click="changeUnknown('card')"
                      class="rounded-lg bg-[var(--color-surface-raised)] px-2 py-0.5 text-[12px] font-black uppercase tracking-wider text-[var(--color-text)] hover:bg-[var(--color-midlight)] focus:outline-none focus:ring-2 focus:ring-[var(--color-focus)]"
                    >Change</button>
                    <button
                      type="button"
                      data-testid="linked-unknown-card-remove"
                      @click="removeUnknown('card')"
                      class="rounded-lg bg-[var(--color-danger)]/15 px-2 py-0.5 text-[12px] font-black uppercase tracking-wider text-[var(--color-danger)] hover:bg-[var(--color-danger)]/25 focus:outline-none focus:ring-2 focus:ring-[var(--color-danger)]"
                    >Remove</button>
                  </div>
                </div>
                <div class="group relative">
                  <div class="absolute left-5 top-1/2 -translate-y-1/2 text-[18px] font-black text-[var(--color-text-muted)] group-focus-within:text-[var(--color-danger)] transition-colors uppercase">Credit</div>
                  <input
                    ref="creditInput"
                    type="number"
                    v-model="payments.credit"
                    @focus="$event.target.select()"
                    step="0.01"
                    class="w-full rounded-2xl border border-[var(--color-border)] bg-[var(--color-bg)] py-3 pl-24 pr-6 text-right font-mono text-[24px] font-black text-[var(--color-text)] focus:border-[var(--color-danger)] focus:ring-4 focus:ring-[var(--color-danger)]/20 transition-all"
                  />
                </div>
                <div class="group relative">
                  <div class="absolute left-5 top-1/2 -translate-y-1/2 text-[18px] font-black text-[var(--color-text-muted)] group-focus-within:text-[var(--color-warning)] transition-colors uppercase">{{ discountLabel }}</div>
                  <input
                    ref="discountInput"
                    type="number"
                    v-model="payments.discount"
                    @focus="$event.target.select()"
                    step="0.01"
                    class="w-full rounded-2xl border border-[var(--color-border)] bg-[var(--color-bg)] py-3 pl-24 pr-6 text-right font-mono text-[24px] font-black text-[var(--color-text)] focus:border-[var(--color-warning)] focus:ring-4 focus:ring-amber-500/20 transition-all"
                  />
                </div>
                <div class="group relative">
                  <div class="absolute left-5 top-1/2 -translate-y-1/2 text-[18px] font-black text-[var(--color-text-muted)] group-focus-within:text-[var(--color-focus)] transition-colors uppercase">Remarks</div>
                  <input
                    ref="remarksInput"
                    type="text"
                    v-model="payments.remarks"
                    @focus="$event.target.select()"
                    class="w-full rounded-2xl border border-[var(--color-border)] bg-[var(--color-bg)] py-3 pl-32 pr-6 text-right font-mono text-[20px] font-black text-[var(--color-text)] focus:border-[var(--color-focus)] focus:ring-4 focus:ring-[var(--color-focus)]/20 transition-all"
                  />
                </div>
              </div>

              <!-- Credit Fields -->
              <div v-else class="space-y-3 animate-in fade-in slide-in-from-top-2 duration-300">
                <div class="rounded-xl border border-[var(--color-danger)]/60 bg-[var(--color-danger)]/20 p-4">
                  <label class="text-[15px] font-black uppercase tracking-widest text-[var(--color-danger)] block mb-2 ml-1">Promise Date (Due Date)</label>
                  <div class="relative group">
                    <div class="absolute left-4 top-1/2 -translate-y-1/2 text-[var(--color-danger)] group-focus-within:text-[var(--color-danger)] transition-colors">
                      <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><rect width="18" height="18" x="3" y="4" rx="2" ry="2"/><line x1="16" x2="16" y1="2" y2="6"/><line x1="8" x2="8" y1="2" y2="6"/><line x1="3" x2="21" y1="10" y2="10"/></svg>
                    </div>
                    <input
                      ref="dueDateInput"
                      type="text"
                      v-model="dueDate"
                      @input="handleDueDateInput"
                      @keydown.backspace="handleDueDateKeyDown"
                      placeholder="DDMM or DD/MM/YYYY"
                      class="w-full rounded-2xl border border-[var(--color-danger)]/50 bg-[var(--color-bg)] py-5 pl-12 pr-14 text-center font-mono font-black text-[22.5px] text-[var(--color-text)] placeholder-[var(--color-text-muted)] focus:border-[var(--color-danger)] focus:ring-8 focus:ring-[var(--color-danger)]/10 transition-all outline-none"
                    />
                    <div class="absolute right-3 top-1/2 -translate-y-1/2"><DatePickerButton :model-value="dueDate ? getIsoDueDate() : ''" label="Choose promise date" @update:model-value="dueDate = $event ? $event.split('-').reverse().join('/') : ''" /></div>
                  </div>
                  <div class="mt-3 flex items-center gap-2 text-[10px] font-black uppercase tracking-widest text-[var(--color-danger)]/80 bg-[var(--color-danger)]/30 rounded-lg p-2 border border-[var(--color-danger)]/40">
                    <svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2v20"/><path d="m5 15 7 7 7-7"/></svg>
                    Credit Ledger Posting Enabled
                  </div>
                </div>
                <!-- Same ref as the cash-mode box: v-if/v-else means only one is ever mounted -->
                <div class="group relative">
                  <div class="absolute left-5 top-1/2 -translate-y-1/2 text-[18px] font-black text-[var(--color-text-muted)] group-focus-within:text-[var(--color-focus)] transition-colors uppercase">Remarks</div>
                  <input
                    ref="remarksInput"
                    type="text"
                    v-model="payments.remarks"
                    @focus="$event.target.select()"
                    class="w-full rounded-2xl border border-[var(--color-border)] bg-[var(--color-bg)] py-3 pl-32 pr-6 text-right font-mono text-[20px] font-black text-[var(--color-text)] focus:border-[var(--color-focus)] focus:ring-4 focus:ring-[var(--color-focus)]/20 transition-all"
                  />
                </div>
              </div>

              <!-- Status Messages -->
              <div class="min-h-[20px]">
                <p v-if="errorMsg" class="text-[11px] font-bold text-[var(--color-danger)] flex items-center gap-1.5">
                  <svg xmlns="http://www.w3.org/2000/svg" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="12" x2="12" y1="8" y2="12"/><line x1="12" x2="12.01" y1="16" y2="16"/></svg>
                  {{ errorMsg }}
                </p>
                <p v-if="successMsg" class="text-[11px] font-bold text-[var(--color-success)] flex items-center gap-1.5">
                  <svg xmlns="http://www.w3.org/2000/svg" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"/></svg>
                  {{ successMsg }}
                </p>
              </div>

              <!-- Action Button -->
              <button
                ref="postButton"
                @click="processPayment()"
                :disabled="!canSubmit"
                class="group w-full rounded-xl py-4 font-black uppercase tracking-[0.2em] text-sm transition-all active:scale-95 focus:outline-none disabled:opacity-30 disabled:pointer-events-none"
                :class="isCredit
                  ? 'bg-[var(--color-danger)] border-2 border-[var(--color-danger)] text-[var(--color-text-on-highlight)] hover:brightness-110 active:bg-[var(--color-danger)] shadow-lg shadow-[var(--color-danger)]/40'
                  : 'bg-transparent border-2 border-[var(--color-success)] text-[var(--color-success)] hover:bg-[var(--color-success)]/10 active:bg-[var(--color-success)] active:text-[var(--color-text-on-highlight)] focus:bg-[var(--color-success)] focus:text-[var(--color-text-on-highlight)] shadow-md shadow-[var(--color-success)]/20'"
              >
                <div v-if="isSubmitting" class="flex items-center justify-center gap-3">
                  <div class="h-4 w-4 animate-spin rounded-full border-2 border-white border-t-transparent"></div>
                  <span>Processing...</span>
                </div>
                <div v-else class="flex items-center justify-center gap-2">
                  <span>{{ isCredit ? 'Post Credit Sale' : 'Post Settlement' }}</span>
                  <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" class="group-hover:translate-x-1 transition-transform"><path d="M5 12h14"/><path d="m12 5 7 7-7 7"/></svg>
                </div>
              </button>
            </div>
          </template>
        </div>
      </aside>
    </div>

    <!-- CARD REFERENCE MODAL -->
    <div v-if="showCardRefModal" class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[var(--color-bg)]/80 backdrop-blur-sm">
      <div class="w-full max-w-md bg-[var(--color-surface)] rounded-2xl shadow-2xl overflow-hidden border border-[var(--color-border)] animate-in fade-in zoom-in duration-200">
        <div class="p-5 border-b border-[var(--color-border)] flex justify-between items-center">
          <h3 class="text-sm font-bold uppercase tracking-widest text-[var(--color-text)] flex items-center gap-2">
            <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="text-[var(--color-info)]"><rect width="20" height="14" x="2" y="5" rx="2"/><line x1="2" x2="22" y1="10" y2="10"/></svg>
            Card / {{ cardLabel }} Reference
          </h3>
          <button @click="showCardRefModal = false" class="text-[var(--color-text-muted)] hover:text-[var(--color-text)] transition-colors">
            <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M18 6 6 18"/><path d="m6 6 12 12"/></svg>
          </button>
        </div>
        <div class="p-6 space-y-5">
          <div class="rounded-lg bg-[var(--color-info)]/30 border border-[var(--color-info)]/50 p-3">
            <p class="text-[11px] font-bold text-[var(--color-info)] leading-relaxed uppercase tracking-wider">Enter the authorization or reference number for the card payment.</p>
          </div>
          <input
            ref="cardRefInput"
            v-model="cardRefNo"
            :readonly="cardLocked"
            @keydown.enter="confirmCardRef"
            class="w-full rounded-xl border border-[var(--color-border)] bg-[var(--color-bg)] py-4 px-5 font-mono font-black text-[var(--color-text)] placeholder-[var(--color-text-muted)] focus:border-[var(--color-info)] focus:ring-2 focus:ring-[var(--color-info)]/20 transition-all outline-none"
            placeholder="Enter card reference..."
          />
          <div class="flex gap-3">
            <button
              @click="showCardRefModal = false"
              class="flex-1 rounded-xl py-3 text-xs font-bold uppercase tracking-widest text-[var(--color-text-muted)] bg-[var(--color-surface-raised)] hover:bg-[var(--color-border)] transition-all active:scale-95"
            >Cancel</button>
            <button
              @click="confirmCardRef"
              :disabled="!cardRefNo"
              class="flex-1 rounded-xl py-3 text-xs font-bold uppercase tracking-widest text-[var(--color-text-on-highlight)] bg-[var(--color-info)] hover:bg-[var(--color-info)] transition-all active:scale-95 disabled:opacity-40 disabled:pointer-events-none"
            >Confirm & Post</button>
          </div>
        </div>
      </div>
    </div>

    <!-- PAYTM CARD MACHINE MODAL -->
    <div v-if="paytm.show" class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[var(--color-bg)]/80 backdrop-blur-sm">
      <div class="w-full max-w-md bg-[var(--color-surface)] rounded-2xl shadow-2xl overflow-hidden border border-[var(--color-border)] animate-in fade-in zoom-in duration-200">
        <div class="p-5 border-b border-[var(--color-border)] flex justify-between items-center">
          <h3 class="text-sm font-bold uppercase tracking-widest text-[var(--color-text)]">Paytm Machine · {{ paytm.payMode === 'CARD' ? 'Card' : 'UPI' }}</h3>
          <button @click="dismissPaytmModal" :title="paytm.orderId && paytm.status === 'Pending' && paytm.payMode === 'QR' ? 'Keep waiting in the UPI queue' : 'Close'" class="text-[var(--color-text-muted)] hover:text-[var(--color-text)] transition-colors">
            <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M18 6 6 18"/><path d="m6 6 12 12"/></svg>
          </button>
        </div>
        <div class="p-6 space-y-5">
          <div class="flex items-center justify-between">
            <span class="text-[11px] font-bold uppercase tracking-wider text-[var(--color-text-muted)]">Amount</span>
            <span class="font-mono text-[24px] font-black text-[var(--color-text)]">₹{{ fmt(paytm.amount) }}</span>
          </div>
          <div class="flex items-center justify-between">
            <span class="text-[11px] font-bold uppercase tracking-wider text-[var(--color-text-muted)]">Machine</span>
            <span class="font-bold text-[var(--color-text)]">{{ paytm.deviceName }} ({{ paytm.tid }})</span>
          </div>
          <div v-if="paytm.customerName" class="flex items-center justify-between">
            <span class="text-[11px] font-bold uppercase tracking-wider text-[var(--color-text-muted)]">Customer</span>
            <span class="font-bold text-[var(--color-text)]">{{ paytm.customerName }}<template v-if="paytm.phone && !paytm.askPhone"> · {{ paytm.phone }}</template></span>
          </div>
          <!-- The bill has no real number (e.g. 9999999999): the cashier may add one, or skip it -->
          <input
            v-if="paytm.askPhone && !paytm.orderId"
            ref="paytmPhoneInput"
            v-model.trim="paytm.phone"
            @keydown.enter="sendToPaytm"
            type="tel"
            maxlength="13"
            placeholder="Customer phone (optional)"
            class="w-full rounded-xl border border-[var(--color-border)] bg-[var(--color-bg)] py-3 px-4 font-mono font-bold text-[var(--color-text)] placeholder:text-[var(--color-text-muted)] focus:border-[var(--color-info)] outline-none"
          />
          <div
            v-if="paytm.message"
            class="rounded-lg border p-3 text-[12px] font-bold uppercase tracking-wider"
            :class="paytm.status === 'Failed' ? 'bg-[var(--color-danger)]/20 border-[var(--color-danger)]/50 text-[var(--color-danger)]'
              : paytm.status === 'Success' ? 'bg-[var(--color-success)]/20 border-[var(--color-success)]/50 text-[var(--color-success)]'
              : 'bg-[var(--color-info)]/20 border-[var(--color-info)]/50 text-[var(--color-info)]'"
          >{{ paytm.message }}</div>
          <div class="flex gap-3">
            <button
              @click="closePaytmModal"
              :disabled="paytm.sending"
              :title="paytm.orderId && paytm.status === 'Pending' ? 'Clear the request off the machine and free the bill' : ''"
              class="flex-1 rounded-xl py-3 text-xs font-bold uppercase tracking-widest transition-all active:scale-95 disabled:opacity-40 disabled:pointer-events-none"
              :class="paytm.orderId && paytm.status === 'Pending'
                ? 'text-[var(--color-danger)] bg-[var(--color-danger)]/15 hover:bg-[var(--color-danger)]/25'
                : 'text-[var(--color-text-muted)] bg-[var(--color-surface-raised)] hover:bg-[var(--color-border)]'"
            >{{ paytm.orderId && paytm.status === 'Pending' ? 'Cancel' : 'Close' }}</button>
            <button
              v-if="paytm.orderId && paytm.status === 'Pending' && paytm.payMode === 'QR'"
              @click="queuePaytmMachine"
              title="Keep waiting in the UPI queue and take the next bill"
              class="flex-1 rounded-xl py-3 text-xs font-bold uppercase tracking-widest text-[var(--color-text-on-highlight)] bg-[var(--color-info)] transition-all active:scale-95"
            >Queue</button>
            <button
              v-if="paytm.status === 'Failed' || (paytm.askPhone && !paytm.orderId)"
              @click="sendToPaytm"
              :disabled="paytm.sending"
              class="flex-1 rounded-xl py-3 text-xs font-bold uppercase tracking-widest text-[var(--color-text-on-highlight)] bg-[var(--color-info)] transition-all active:scale-95 disabled:opacity-40 disabled:pointer-events-none"
            >{{ paytm.sending ? 'Sending…' : paytm.status === 'Failed' ? 'Retry' : 'Send to Machine' }}</button>
          </div>
        </div>
      </div>
    </div>

    <!-- PAYTM DYNAMIC QR MODAL -->
    <div v-if="paytmQr.show" class="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[var(--color-bg)]/80 backdrop-blur-sm">
      <div class="w-full max-w-md bg-[var(--color-surface)] rounded-2xl shadow-2xl overflow-hidden border border-[var(--color-border)] animate-in fade-in zoom-in duration-200">
        <div class="p-5 border-b border-[var(--color-border)] flex justify-between items-center">
          <h3 class="text-sm font-bold uppercase tracking-widest text-[var(--color-text)]">{{ paytmQr.link ? 'Paytm Payment Link' : 'Paytm UPI QR' }}</h3>
          <button @click="dismissPaytmQr" :title="paytmQr.orderId && paytmQr.status === 'Pending' ? 'Keep waiting in the UPI queue' : 'Close'" class="text-[var(--color-text-muted)] hover:text-[var(--color-text)] transition-colors">
            <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M18 6 6 18"/><path d="m6 6 12 12"/></svg>
          </button>
        </div>
        <div class="p-6 space-y-5">
          <div class="flex items-center justify-between">
            <span class="text-[11px] font-bold uppercase tracking-wider text-[var(--color-text-muted)]">Amount</span>
            <span class="font-mono text-[24px] font-black text-[var(--color-text)]">₹{{ fmt(paytmQr.amount) }}</span>
          </div>
          <div class="flex items-center justify-between">
            <span class="text-[11px] font-bold uppercase tracking-wider text-[var(--color-text-muted)]">Machine</span>
            <span class="font-mono text-[12px] font-bold text-[var(--color-text)]">TID {{ paytmQr.tid || '—' }} · POS ID {{ paytmQr.posId || '—' }}</span>
          </div>
          <!-- WhatsApp number (saved WhatsApp, else mobile); the QR is created on Send -->
          <div v-if="!paytmQr.orderId && !paytmQr.sending" class="space-y-1">
            <label class="text-[11px] font-bold uppercase tracking-wider text-[var(--color-text-muted)]">WhatsApp number<template v-if="waSessionName"> · from {{ waSessionName }}</template></label>
            <input
              ref="paytmQrPhoneInput"
              v-model.trim="paytmQr.phone"
              @keydown.enter="createPaytmQr(false, false)"
              maxlength="14"
              placeholder="WhatsApp / mobile"
              class="w-full rounded-xl border border-[var(--color-border)] bg-[var(--color-bg)] py-2 px-4 font-mono text-[20px] font-bold text-[var(--color-text)] focus:border-[var(--color-info)] outline-none transition-all"
            />
          </div>
          <div v-else-if="paytmQr.phone" class="flex items-center justify-between">
            <span class="text-[11px] font-bold uppercase tracking-wider text-[var(--color-text-muted)]">WhatsApp<template v-if="waSessionName"> · {{ waSessionName }}</template></span>
            <span class="text-[12px] font-bold" :class="paytmQr.waOk === false ? 'text-[var(--color-danger)]' : paytmQr.waOk ? 'text-[var(--color-success)]' : 'text-[var(--color-text-muted)]'">
              {{ paytmQr.waSending ? `Sending to +91 ${paytmQr.phone}…` : paytmQr.waText || `+91 ${paytmQr.phone}` }}
            </span>
          </div>
          <!-- print template of the bill PDF that Bill + QR / Bill + Link sends; defaults to the bill series' -->
          <div v-if="!paytmQr.orderId && !paytmQr.sending && billFormat.list.length" class="space-y-1">
            <label class="text-[11px] font-bold uppercase tracking-wider text-[var(--color-text-muted)]">Bill format · for Bill + QR / Link</label>
            <select
              v-model="billFormat.selected"
              class="w-full rounded-xl border border-[var(--color-border)] bg-[var(--color-bg)] py-2 px-4 text-[14px] font-bold text-[var(--color-text)] focus:border-[var(--color-info)] outline-none transition-all"
            >
              <option v-for="t in billFormat.list" :key="t" :value="t">{{ t }}</option>
            </select>
          </div>
          <div class="flex items-center justify-center">
            <!-- white backing so the code scans in dark mode too -->
            <img v-if="paytmQr.image && paytmQr.status !== 'Failed'" :src="paytmQrSrc" alt="Paytm UPI QR" class="w-64 h-64 rounded-xl bg-white p-2" :class="paytmQr.status === 'Success' ? 'opacity-30' : ''" />
            <div v-else-if="paytmQr.sending" class="w-64 h-64 flex items-center justify-center text-[12px] font-bold uppercase tracking-wider text-[var(--color-text-muted)]">{{ paytmQr.asLink ? 'Creating link…' : 'Creating QR…' }}</div>
          </div>
          <div
            v-if="paytmQr.message"
            class="rounded-lg border p-3 text-[12px] font-bold uppercase tracking-wider"
            :class="paytmQr.status === 'Failed' ? 'bg-[var(--color-danger)]/20 border-[var(--color-danger)]/50 text-[var(--color-danger)]'
              : paytmQr.status === 'Success' ? 'bg-[var(--color-success)]/20 border-[var(--color-success)]/50 text-[var(--color-success)]'
              : 'bg-[var(--color-info)]/20 border-[var(--color-info)]/50 text-[var(--color-info)]'"
          >{{ paytmQr.message }}</div>
          <!-- Paytm payment link: tapped in WhatsApp to pay, without the ₹2000 cap on a QR picture -->
          <div v-if="!paytmQr.orderId && paytmQr.status !== 'Failed'" class="flex gap-3">
            <button
              @click="createPaytmQr(true, true)"
              :disabled="paytmQr.sending || !paytmQr.phone"
              title="Send the bill PDF, then the Paytm payment link"
              class="flex-1 rounded-xl py-3 text-xs font-bold uppercase tracking-widest text-[var(--color-text-on-highlight)] bg-[var(--color-info)] transition-all active:scale-95 disabled:opacity-40 disabled:pointer-events-none"
            >{{ paytmQr.sending && paytmQr.asLink && paytmQr.withBill ? 'Creating…' : 'Bill + Link' }}</button>
            <button
              @click="createPaytmQr(false, true)"
              :disabled="paytmQr.sending || !paytmQr.phone"
              title="Send only the Paytm payment link: the customer taps it to pay"
              class="flex-1 rounded-xl py-3 text-xs font-bold uppercase tracking-widest text-[var(--color-text-on-highlight)] bg-[var(--color-success)] transition-all active:scale-95 disabled:opacity-40 disabled:pointer-events-none"
            >{{ paytmQr.sending && paytmQr.asLink && !paytmQr.withBill ? 'Creating…' : 'Payment Link' }}</button>
          </div>
          <div class="flex gap-3">
            <button
              @click="paytmQr.orderId && paytmQr.status === 'Pending' ? closePaytmQr() : dismissPaytmQr()"
              :title="paytmQr.orderId && paytmQr.status === 'Pending' ? `Cancel this ${paytmQr.link ? 'link' : 'QR'} and free the bill` : ''"
              class="flex-1 rounded-xl py-3 text-xs font-bold uppercase tracking-widest transition-all active:scale-95"
              :class="paytmQr.orderId && paytmQr.status === 'Pending'
                ? 'text-[var(--color-danger)] bg-[var(--color-danger)]/15 hover:bg-[var(--color-danger)]/25'
                : 'text-[var(--color-text-muted)] bg-[var(--color-surface-raised)] hover:bg-[var(--color-border)]'"
            >{{ paytmQr.orderId && paytmQr.status === 'Pending' ? (paytmQr.link ? 'Cancel Link' : 'Cancel QR') : 'Close' }}</button>
            <template v-if="!paytmQr.orderId && paytmQr.status !== 'Failed'">
              <button
                @click="createPaytmQr(true, false)"
                :disabled="paytmQr.sending || !paytmQr.phone"
                title="Send the bill PDF, then the pay QR picture"
                class="flex-1 rounded-xl py-3 text-xs font-bold uppercase tracking-widest text-[var(--color-text-on-highlight)] bg-[var(--color-info)] transition-all active:scale-95 disabled:opacity-40 disabled:pointer-events-none"
              >{{ paytmQr.sending && !paytmQr.asLink && paytmQr.withBill ? 'Creating…' : 'Bill + QR' }}</button>
              <button
                @click="createPaytmQr(false, false)"
                :disabled="paytmQr.sending"
                :title="paytmQr.phone ? 'Send only the pay QR picture (Enter)' : 'Show the QR without sending'"
                class="flex-1 rounded-xl py-3 text-xs font-bold uppercase tracking-widest text-[var(--color-text-on-highlight)] bg-[var(--color-success)] transition-all active:scale-95 disabled:opacity-40 disabled:pointer-events-none"
              >{{ paytmQr.sending && !paytmQr.asLink && !paytmQr.withBill ? 'Creating…' : paytmQr.phone ? 'Only QR' : 'Show QR' }}</button>
            </template>
            <button
              v-if="paytmQr.orderId && paytmQr.status === 'Pending'"
              @click="queuePaytmQr"
              title="Keep waiting in the UPI queue and take the next bill"
              class="flex-1 rounded-xl py-3 text-xs font-bold uppercase tracking-widest text-[var(--color-text-on-highlight)] bg-[var(--color-info)] transition-all active:scale-95"
            >Queue</button>
            <button
              v-if="paytmQr.orderId && paytmQr.status === 'Pending' && paytmQr.phone && paytmQr.waOk !== undefined"
              @click="sendPaytmQrLink"
              :disabled="paytmQr.waSending"
              class="flex-1 rounded-xl py-3 text-xs font-bold uppercase tracking-widest text-[var(--color-text-on-highlight)] bg-[var(--color-success)] transition-all active:scale-95 disabled:opacity-40 disabled:pointer-events-none"
            >{{ paytmQr.waOk ? 'Send Again' : 'Retry Send' }}</button>
            <button
              v-if="paytmQr.status === 'Failed'"
              @click="createPaytmQr()"
              :disabled="paytmQr.sending"
              class="flex-1 rounded-xl py-3 text-xs font-bold uppercase tracking-widest text-[var(--color-text-on-highlight)] bg-[var(--color-info)] transition-all active:scale-95 disabled:opacity-40 disabled:pointer-events-none"
            >{{ paytmQr.sending ? 'Creating…' : paytmQr.asLink ? 'New Link' : 'New QR' }}</button>
          </div>
        </div>
      </div>
    </div>

    <!-- RECONCILIATION MODAL -->
    <Unallocated
      :show="showReconcileModal"
      :invoice="selectedInvoice"
      :unallocated="unallocatedPayments"
      @close="handleReconcileClose"
      @success="handleAllocationSuccess"
    />

    <!-- PRINT OPTIONS MODAL -->
    <PrintOptionsModal
      v-if="showPrintModal"
      :invoice-name="selectedInvoice?.name"
      :series="selectedInvoice?.naming_series"
      @close="showPrintModal = false"
    />

    <!-- BILL MIRROR CREATOR MODAL -->
    <BillMirrorCreator
      v-if="showBillMirrorCreator"
      :show="showBillMirrorCreator"
      :invoice-name="processedInvoiceName"
      @close="showBillMirrorCreator = false"
    />

    <!-- UPI / Card typed by hand while the Paytm machine or WhatsApp QR could have collected it -->
    <Warning
      :show="showUnsentWarn"
      title="Payment not sent"
      :message="unsentWarn.message"
      cancel-label="No, go back (Esc)"
      confirm-label="Post anyway"
      extra-label="Link Paytm Unknown"
      @close="closeUnsentWarn"
      @confirm="confirmUnsentWarn"
      @extra="openUnknownPicker"
    />

    <!-- Pick a Paytm Unknown Payment (static QR / soundbox / dashboard link) to pay the unsent UPI / Card -->
    <PaytmUnknownPicker
      :show="showUnknownPicker"
      :label="unknownPicker.label"
      :amount="unknownPicker.amount"
      :exclude="unknownPicker.exclude"
      @pick="pickUnknown"
      @close="closeUnknownPicker"
    />

    <!-- GST MIRROR WARNING MODAL -->
    <Warning
      :show="showGstWarning"
      title="GST Mirroring"
      :message="`mirror salesinvoice no: ${processedInvoiceName} to alternate company · Customer: ${processedCustomerName || '-'} · GSTIN: ${processedCustomerGstin || 'Unregistered'}`"
      @close="showGstWarning = false"
      @confirm="handleGstConfirm"
    />


    <!-- MODIFY BILL SUBWINDOW -->
    <div v-if="showModifyModal" class="fixed inset-0 z-[100] bg-[var(--color-bg)]">
      <SalesInvoice 
        is-subwindow 
        :invoice-name="selectedInvoice?.name" 
        @close="handleModifyClose" 
      />
    </div>

    <!-- SUCCESS SETTLEMENT POPUP (BOTTOM RIGHT) -->
    <transition name="slide-up">
      <div v-if="showSuccessModal" @click="showSuccessModal = false" class="fixed bottom-8 right-8 z-[110] cursor-pointer">
        <div class="flex items-center gap-4 rounded-2xl border border-[var(--color-success)]/30 bg-[var(--color-surface)] p-4 pr-6 shadow-2xl shadow-[var(--color-success)]/20 animate-in slide-in-from-right-4 fade-in duration-300">
          <div class="flex h-12 w-12 items-center justify-center rounded-full bg-[var(--color-success)]/20 text-[var(--color-success)] border border-[var(--color-success)]/30">
            <svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"/></svg>
          </div>
          <div class="flex flex-col">
            <h2 class="text-lg font-black text-[var(--color-text)] uppercase tracking-tight leading-none">
              {{ mirrorQueued ? 'Bill Settled · Mirror Queued' : 'Bill Settled' }}
            </h2>
            <p class="text-[10px] font-bold text-[var(--color-text-muted)] uppercase tracking-widest mt-1.5 opacity-70">
              {{ processedInvoiceName }}
            </p>
          </div>
        </div>
      </div>
    </transition>

    <!-- PAYMENT RECEIVED BIG TICK (UPI / CARD) -->
    <transition name="fade">
      <div v-if="paidTick.show" class="fixed inset-0 z-[120] flex items-center justify-center pointer-events-none bg-[var(--color-bg)]/60">
        <div class="paid-tick-pop flex flex-col items-center gap-4">
          <div class="flex h-56 w-56 items-center justify-center rounded-full bg-[var(--color-success)] shadow-2xl shadow-[var(--color-success)]/40">
            <svg viewBox="0 0 52 52" class="h-36 w-36 text-white" fill="none" stroke="currentColor" stroke-width="6" stroke-linecap="round" stroke-linejoin="round">
              <path class="paid-tick-path" d="M14 27 l8 8 l16 -18" />
            </svg>
          </div>
          <div class="font-mono text-[40px] font-black text-[var(--color-success)] leading-none">₹{{ fmt(paidTick.amount) }}</div>
          <div class="text-[18px] font-black uppercase tracking-widest text-[var(--color-text)]">Received by {{ paidTick.mode === 'card' ? 'Card' : 'UPI' }}</div>
          <div v-if="paidTick.label" class="text-[16px] font-bold text-[var(--color-text-muted)]">{{ paidTick.label }}</div>
        </div>
      </div>
    </transition>

    <component
      :is="ConfettiTester"
      v-if="ConfettiTester"
      :paytm-mock="paytmMockOn"
      :whatsapp-mock="whatsappMockOn"
      @mock-upi="settleMock('Success')"
      @mock-fail="settleMock('Failed')"
      @toggle-paytm-mock="togglePaytmMock"
      @toggle-whatsapp-mock="setWhatsAppMock(!whatsappMockOn)"
    />
  </div>
</template>

<script setup>
import DatePickerButton from '../components/DatePickerButton.vue'
import { ref, computed, onMounted, onUnmounted, watch, nextTick, defineAsyncComponent } from 'vue'
import { onBillPanelUpdate } from '../composables/useBillPanelSync.js'
import { applyPanelEvent } from '../services/billPanelCache.js'
import { session, getWhatsAppSessionId, getWhatsAppSessionName } from '../session'
import { getFrappeSocket } from '../services/frappeSocket.js'
import { fetchDraftInvoices, getInvoiceDetails, submitInvoiceWithPayment, fetchDashboardSettings, frappeGet, frappePost } from '../api.js'
import { useShortcuts, useSubwindowWatcher, isSubwindowActive } from '../services/shortcutManager'
import { cashierpageShortcuts } from '../shortcuts/cashierpageShortcuts'
import { useLedgerCache } from '../services/ledgerCache'
import { getSeriesForDoctype } from '../services/seriesCache.js'
import PrintOptionsModal from '../components/PrintOptionsModal.vue'
import Unallocated from '../components/Unallocated.vue'
import SalesInvoice from './SalesInvoice.vue'
import BillMirrorCreator from '../components/BillMirrorCreator.vue'
import { shouldAskUpiMirror, mirrorAlreadyHandled } from '../utils/upiMirror'
import Warning from '../components/Warning.vue'
import PaytmUnknownPicker from '../components/PaytmUnknownPicker.vue'
import { canAccessTile, canModifyDate } from '../composables/usePermission'

import { formatDMY } from '../utils/date'
import { fireConfetti } from '../utils/confetti'
import { paytmMockOn, whatsappMockOn, setPaytmMock, setWhatsAppMock, devCall, settleMockOrder } from '../utils/devMock'
// Dev server only: Vite drops this import from production builds
const ConfettiTester = import.meta.env.DEV ? defineAsyncComponent(() => import('../components/ConfettiTester.vue')) : null
import { serverToday, serverCalendarDate, toLocalISO, parseCalendarDate } from '../services/serverTime'
import { fmtQty } from '../utils/qty.js'
/**
 * HELPER: getTodayIST
 * Defined early to ensure it's available for ref initialization.
 */
function getTodayIST() {
  return serverToday()
}

const inheritedUser = computed(() => {
  const inherited = localStorage.getItem('wb-inherited-user')
  return inherited && inherited !== session.user.value ? inherited : null
})

// ==================== STATE (REFS) ====================
// Define all refs first to avoid ReferenceErrors in functions or watchers
const filterDate = ref(getTodayIST())
const postingDate = ref(getTodayIST())
const searchQuery = ref('')
const sidebarSeries = ref([])
const showSeriesDropdown = ref(false)
const availableSeries = ref([])

// Toggle individual series
function toggleSeries(series) {
  const idx = sidebarSeries.value.indexOf(series)
  if (idx > -1) {
    sidebarSeries.value.splice(idx, 1)
  } else {
    sidebarSeries.value.push(series)
  }
  loadInvoices()
}

function isSeriesSelected(series) {
  return sidebarSeries.value.includes(series)
}

function toggleAllSeries() {
  if (sidebarSeries.value.length === availableSeries.value.length) {
    sidebarSeries.value = []
  } else {
    sidebarSeries.value = [...availableSeries.value]
  }
  loadInvoices()
}

const showCardRefModal = ref(false)

let mqttSettingsPromise = null
function getMqttSettings(force = false) {
  if (force || !mqttSettingsPromise) {
    mqttSettingsPromise = frappeGet('frappe.client.get', {
      doctype: 'MQTT Settings',
      name: 'MQTT Settings'
    }).catch((e) => { mqttSettingsPromise = null; throw e })
  }
  return mqttSettingsPromise
}
const showPrintModal = ref(false)
const showModifyModal = ref(false)
const showReconcileModal = ref(false)
const showSuccessModal = ref(false)
const showBillMirrorCreator = ref(false)
const showGstWarning = ref(false)
const cardRefNo = ref('')
const upiRefNo = ref('')
// Full-screen tick flashed when Paytm confirms a UPI / card payment
const paidTick = ref({ show: false, amount: 0, mode: 'upi', label: '' })
let paidTickTimer = null
function showPaidTick(amount, mode, label = '') {
  if (paidTickTimer) clearTimeout(paidTickTimer)
  paidTick.value = { show: true, amount, mode, label }
  paidTickTimer = setTimeout(() => { paidTick.value.show = false }, 1000)
}

// Paytm EDC card machine: push the UPI (QR) or Card box amount to the machine, wait for the result
// (socket event from the webhook, with polling as fallback), then fill UPI or Card.
const paytm = ref({ enabled: false, qrEnabled: false, devices: [], show: false, payMode: 'QR', tid: '', deviceName: '', customerName: '', phone: '', askPhone: false, amount: 0, orderId: '', status: '', message: '', sending: false })
let paytmPollTimer = null
const paytmPhoneInput = ref(null)
// Paytm dynamic UPI QR: same wait-for-result flow, but the QR is shown on this screen
// phone: WhatsApp number the pay QR is sent to; waOk undefined = not sent yet
// withBill: the link goes as the caption of the bill PDF; tid/posId: the machine the QR is made for
// PDF print templates Bill + QR can send the bill in, and the one picked (see openPaytmQr)
const billFormat = ref({ list: [], selected: '' })
const paytmQr = ref({ show: false, amount: 0, orderId: '', status: '', message: '', image: '', link: false, asLink: false, sending: false, phone: '', withBill: false, tid: '', posId: '', waSending: false, waOk: undefined, waText: '' })
let paytmQrPollTimer = null
const paytmQrPhoneInput = ref(null)
// WhatsApp session the pay link goes from, read when the QR popup opens
const waSessionName = ref('')
const paytmQrSrc = computed(() => {
  const img = paytmQr.value.image || ''
  return img.startsWith('data:') ? img : `data:image/png;base64,${img}`
})
// Left padding of the UPI / Card box = measured width of its label + machine button; the label is
// the account name, so a fixed padding either overlaps the amount or wastes the box
function overlayPadBinder(padRef) {
  let overlayEl = null
  let observer = null
  return (el) => {
    if (el === overlayEl) return
    observer?.disconnect()
    overlayEl = el
    observer = null
    if (!el) return
    observer = new ResizeObserver(() => { padRef.value = el.offsetWidth + 36 }) // left-5 + 16px gap
    observer.observe(el)
  }
}
const upiInputPad = ref(96)
const cardInputPad = ref(96)
const bindUpiOverlay = overlayPadBinder(upiInputPad)
const bindCardOverlay = overlayPadBinder(cardInputPad)
// UPI / Card buttons only for a cashier with a machine assigned in SSPL Paytm Settings
const hasPaytmMachine = computed(() => paytm.value.enabled && paytm.value.devices.length > 0)
const processedInvoiceName = ref('')
const processedCustomerName = ref('')
const processedCustomerGstin = ref('')
const mirrorQueued = ref(false)

// Block page shortcuts while any inline subwindow is open
useSubwindowWatcher(showCardRefModal)
useSubwindowWatcher(computed(() => paytm.value.show))
useSubwindowWatcher(computed(() => paytmQr.value.show))
useSubwindowWatcher(showPrintModal)
useSubwindowWatcher(showModifyModal)
useSubwindowWatcher(showReconcileModal)
useSubwindowWatcher(showBillMirrorCreator)
useSubwindowWatcher(showGstWarning)
const showUnsentWarn = ref(false)
const unsentWarn = ref({ message: '', input: null, mode: '', label: '', amount: 0 })
useSubwindowWatcher(showUnsentWarn)
// Paytm Unknown Payments linked to this bill's UPI / Card amount: booked as received and marked
// receipted by the settlement's Payment Entry
const unknownLink = ref({ invoice: '', upi: '', card: '' })
const showUnknownPicker = ref(false)
const unknownPicker = ref({ mode: '', label: '', amount: 0, input: null, exclude: [] })
useSubwindowWatcher(showUnknownPicker)

const invoices = ref([])
const selectedInvoice = ref(null)
const highlightedInvoiceName = ref('')
const previewItems = ref([])
const unallocatedPayments = ref([])
const allocatedAdvances = ref([])
const unallocatedAmountTotal = ref(0)
const postButton = ref(null)

const isCredit = ref(false)
const dueDate = ref('')
const isSubmitting = ref(false)
const loadingList = ref(false)
const loadingPreview = ref(false)
const errorMsg = ref('')
const successMsg = ref('')

const payments = ref({
  cash: 0,
  upi: 0,
  card: 0,
  credit: 0,
  discount: 0,
  remarks: ''
})

// A UPI / Card amount received through Paytm is locked, with its reference, to what Paytm
// confirmed for this bill; only the other payment fields stay editable
const paytmLock = ref({ invoice: '', upi: null, upiRef: '', card: null, cardRef: '' })
const upiLocked = computed(() => paytmLock.value.upi != null && paytmLock.value.invoice === selectedInvoice.value?.name)
const cardLocked = computed(() => paytmLock.value.card != null && paytmLock.value.invoice === selectedInvoice.value?.name)
function lockPaytmPayment(mode, amount, ref) {
  const lock = paytmLock.value.invoice === selectedInvoice.value?.name
    ? paytmLock.value
    : { invoice: selectedInvoice.value?.name, upi: null, upiRef: '', card: null, cardRef: '' }
  if (mode === 'card') Object.assign(lock, { card: Number(payments.value.card) || amount, cardRef: ref })
  else Object.assign(lock, { upi: amount, upiRef: ref })
  paytmLock.value = { ...lock }
}
const qrQueue = ref([])
// A UPI request waiting in the queue (closed or queued from its popup) holds this bill's UPI box
// at the requested amount until it is paid or cancelled from the popup
const upiWaiting = computed(() => qrQueue.value.find(q => q.sales_invoice === selectedInvoice.value?.name && q.status === 'Pending'))
// Every reset of the payment boxes (credit flip, advance allocation…) puts locked values back
watch([payments, upiRefNo, cardRefNo, upiWaiting], () => {
  const lock = paytmLock.value
  if (upiWaiting.value && !upiLocked.value) {
    if (Number(payments.value.upi) !== upiWaiting.value.amount) payments.value.upi = upiWaiting.value.amount
    if (upiRefNo.value) upiRefNo.value = ''
  }
  if (upiLocked.value) {
    if (Number(payments.value.upi) !== lock.upi) payments.value.upi = lock.upi
    if (upiRefNo.value !== lock.upiRef) upiRefNo.value = lock.upiRef
  }
  if (cardLocked.value) {
    if (Number(payments.value.card) !== lock.card) payments.value.card = lock.card
    if (cardRefNo.value !== lock.cardRef) cardRefNo.value = lock.cardRef
  }
}, { deep: true })

const seriesAccounts = ref({
  cash: '',
  upi: '',
  card: '',
  discount: ''
})

// DOM Refs
const cashInput = ref(null)
const upiInput = ref(null)
const cardInput = ref(null)
const creditInput = ref(null)
const discountInput = ref(null)
const remarksInput = ref(null)
const dueDateInput = ref(null)
const cardRefInput = ref(null)
const postingDateInput = ref(null)

// ==================== COMPUTED ====================
const { partyLinks } = useLedgerCache()

const bucketedInvoices = computed(() => {
  const groups = {}
  
  for (const inv of invoices.value) {
    const d = inv.posting_date || 'Unknown Date'
    if (!groups[d]) {
      groups[d] = []
    }
    groups[d].push(inv)
  }

  const today = getTodayIST()
  const yesterday = serverCalendarDate()
  yesterday.setDate(yesterday.getDate() - 1)
  const yesterdayStr = toLocalISO(yesterday)

  return Object.keys(groups)
    .sort((a, b) => b.localeCompare(a))
    .map(dateKey => {
      let label = ''
      if (dateKey === today) {
        label = 'Today'
      } else if (dateKey === yesterdayStr) {
        label = 'Yesterday'
      } else if (dateKey === 'Unknown Date') {
        label = 'Unknown Date'
      } else {
        label = formatDate(dateKey)
      }
      return {
        date: dateKey,
        label,
        invoices: groups[dateKey]
      }
    })
})

const isSecondaryParty = computed(() => {
  if (!selectedInvoice.value?.customer) return false
  const link = partyLinks.value[selectedInvoice.value.customer]
  return link?.is_secondary || false
})

const userInitials = computed(() => {
  const name = String(session.fullName.value || session.user.value || 'U')
  return name.split(' ').map(w => w[0] || '').join('').toUpperCase().slice(0, 2) || 'U'
})

function glLabel(key, fallback) {
  const acc = localStorage.getItem(key) || ''
  return acc ? acc.split(' - ')[0].trim() : fallback
}
const cashLabel     = computed(() => glLabel('wb-cash',             'Cash'))
const upiLabel      = computed(() => glLabel('wb-upi',              'UPI'))
const cardLabel     = computed(() => glLabel('wb-card',             'Card'))
const discountLabel = computed(() => {
  const acc = seriesAccounts.value.discount || localStorage.getItem('wb-discount-account') || ''
  return acc ? acc.split(' - ')[0].trim() : 'Disc'
})

const todayStr = computed(() => {
  return serverCalendarDate().toLocaleDateString('en-IN', {
    weekday: 'long', 
    year: 'numeric', 
    month: 'long', 
    day: 'numeric' 
  })
})

const amountToCollect = computed(() => {
  if (!selectedInvoice.value) return 0
  const gt = Number(selectedInvoice.value.rounded_total || selectedInvoice.value.grand_total || 0)
  const os = selectedInvoice.value.outstanding_amount !== undefined && selectedInvoice.value.outstanding_amount !== null
    ? Number(selectedInvoice.value.outstanding_amount)
    : gt
    
  if (selectedInvoice.value.docstatus === 1) return os
  return os < gt ? os : gt
})

const totalPaid = computed(() => {
  const sum = (Number(payments.value.cash) || 0) +
              (Number(payments.value.upi) || 0) +
              (Number(payments.value.card) || 0) +
              (Number(payments.value.credit) || 0) +
              (Number(payments.value.discount) || 0)
  return parseFloat(sum.toFixed(2))
})

const balance = computed(() => {
  const diff = amountToCollect.value - totalPaid.value
  return parseFloat(diff.toFixed(2))
})

const changeAmount = computed(() => {
  const actualMoney = (Number(payments.value.cash) || 0) +
                      (Number(payments.value.upi) || 0) +
                      (Number(payments.value.card) || 0)
  const netToPay = amountToCollect.value - (Number(payments.value.discount) || 0) - (Number(payments.value.credit) || 0)
  const change = actualMoney - netToPay
  return change > 0.005 ? parseFloat(change.toFixed(2)) : 0
})

const canSubmit = computed(() => {
  if (!selectedInvoice.value || isSubmitting.value) return false
  if (selectedInvoice.value.docstatus === 1 && (selectedInvoice.value.outstanding_amount || 0) <= 0.01) return false
  if (selectedInvoice.value.is_return && !isCredit.value) return false
  // the queued UPI is not paid yet
  if (upiWaiting.value) return false
  if (isCredit.value) return true
  // Force cashier to account for the full bill (using Cash/UPI/Card/Disc OR the Credit box)
  return balance.value <= 0.01
})

const taxSummary = computed(() => selectedInvoice.value?.tax_summary || [])

const totalTax = computed(() => {
  const rows = taxSummary.value
  if (rows.length) return rows.reduce((acc, r) => acc + Number(r.tax_amount || 0), 0)
  return Number(selectedInvoice.value?.total_tax || 0)
})

// Item Tax Templates are named "GST 18% - SSPL"; drop the company abbr for the footer.
function taxTemplateLabel(template) {
  if (!template) return 'No Tax Template'
  const idx = template.lastIndexOf(' - ')
  return idx > 0 ? template.slice(0, idx) : template
}

const previewSubtotal = computed(() => {
  return previewItems.value.reduce((acc, item) => acc + (item.qty * item.rate), 0)
})

const hasPaymentValues = computed(() =>
  (Number(payments.value.cash)     || 0) > 0 ||
  (Number(payments.value.credit)   || 0) > 0 ||
  (Number(payments.value.discount) || 0) > 0 ||
  (Number(payments.value.upi)      || 0) > 0 ||
  (Number(payments.value.card)     || 0) > 0
)

const previewDiscount = computed(() => {
  if (!selectedInvoice.value?.discount_percentage) return 0
  return previewSubtotal.value * (selectedInvoice.value.discount_percentage / 100)
})

// ==================== FUNCTIONS ====================

function setInvoiceList(rows) {
  invoices.value = [...rows].sort((a, b) => {
    const dateA = a.posting_date || ''
    const dateB = b.posting_date || ''
    if (dateA !== dateB) {
      return dateB.localeCompare(dateA)
    }
    return b.name.localeCompare(a.name)
  })
  // Keep the current highlight when it survived the refresh; otherwise fall back
  // to the top of the list (or clear it when nothing is left).
  const stillListed = highlightedInvoiceName.value
    && invoices.value.some(i => i.name === highlightedInvoiceName.value)
  if (!stillListed) {
    highlightedInvoiceName.value = invoices.value.length > 0 ? invoices.value[0].name : ''
  }
  scrollHighlightedIntoView()
}

// Patch the draft list in place from a bill_panel_update socket payload, so a bill
// saved by any biller doesn't make every cashier tab refetch up to 500 drafts.
// Returns true when handled; onBillPanelUpdate then skips the refetch.
function applyCashierPanelEvent(data) {
  if (searchQuery.value) return false // search results — let the refetch handle it
  // No series picked means "all allowed series", which only the server can resolve.
  if (!sidebarSeries.value.length) return false
  const currentCompany = localStorage.getItem('wb-company') || ''
  if (currentCompany && data?.row?.company && data.row.company !== currentCompany) {
    // Another company's bill (e.g. a mirror bill) never belongs in this list.
    invoices.value = invoices.value.filter(i => i.name !== data.row.name)
    return true
  }
  setInvoiceList(applyPanelEvent(invoices.value, data, { draftOnly: true }))
  return true
}

async function loadInvoices() {
  loadingList.value = true
  try {
    const res = await fetchDraftInvoices(searchQuery.value, 500, '', sidebarSeries.value.join(','))
    setInvoiceList(res)
  } catch (e) {
    errorMsg.value = "Failed to load invoices: " + e.message
  } finally {
    loadingList.value = false
  }
}

async function fetchSeriesList() {
  try {
    // 1. Try to get intersection from localStorage (seriesCache refetches when empty)
    const storedAllowed = localStorage.getItem('wb-allowed-series')
    const dtSeries = await getSeriesForDoctype('Sales Invoice')

    let finalSeries = []

    if (storedAllowed && dtSeries.length) {
      try {
        const allowedPrefixes = JSON.parse(storedAllowed)
        if (Array.isArray(allowedPrefixes)) {
          finalSeries = dtSeries
            .map(s => typeof s === 'string' ? s : s.prefix)
            .filter(s => 
              allowedPrefixes.some(prefix => s && s.startsWith(prefix))
            )
        }
      } catch (e) {
        console.warn('[CashierDesk] Local series parsing failed:', e)
      }
    }

    // 2. If intersection empty or not possible, fallback to backend
    if (!finalSeries.length) {
      const res = await frappeGet('ssplbilling.api.dashboard_api.get_allowed_series', { doctype: 'Sales Invoice' })
      finalSeries = res.allowed_series || []
    }

    availableSeries.value = finalSeries
    if (sidebarSeries.value.length === 0 && availableSeries.value.length > 0) {
      sidebarSeries.value = [...availableSeries.value]
    }
  } catch (e) {
    console.warn('[CashierDesk] Could not fetch series list:', e)
  }
}

function fmt(val) {
  return Number(val || 0).toLocaleString('en-IN', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2
  })
}

function updatePayment(field, value) {
  payments.value[field] = value === '' ? 0 : Number(value)
}

function formatDate(dateStr) {
  return formatDMY(dateStr, '')
}

// "14:23:45.123456" → "2:23 PM"
function formatTime(timeStr) {
  if (!timeStr) return ''
  const [h, m] = String(timeStr).split(':')
  const hh = parseInt(h, 10)
  if (isNaN(hh) || m == null) return ''
  const ampm = hh >= 12 ? 'PM' : 'AM'
  return `${hh % 12 || 12}:${m} ${ampm}`
}

function adjustDate(days) {
  const d = parseCalendarDate(filterDate.value)
  d.setDate(d.getDate() + days)
  filterDate.value = toLocalISO(d)
}

function adjustPostingDate(days) {
  if (!canModifyDate()) return
  const d = parseCalendarDate(postingDate.value)
  d.setDate(d.getDate() + days)
  postingDate.value = toLocalISO(d)
}

function openPostingDateCalendar() {
  if (!canModifyDate()) return
  if (!postingDateInput.value) return
  try {
    if (typeof postingDateInput.value.showPicker === 'function') {
      postingDateInput.value.showPicker()
    } else {
      postingDateInput.value.focus()
      postingDateInput.value.click()
    }
  } catch {
    postingDateInput.value.focus()
  }
}


let searchTimeout = null
function debouncedSearch() {
  if (searchTimeout) clearTimeout(searchTimeout)
  searchTimeout = setTimeout(loadInvoices, 300)
}

// Another tab submitted or cancelled the bill open here: refetch it so canSubmit turns off and
// the Settled badge shows, instead of this tab collecting the same bill a second time.
async function onSelectedBillSettledElsewhere(e) {
  const d = e?.detail
  if (!d || d.doctype !== 'Sales Invoice' || !d.docstatus) return
  const cur = selectedInvoice.value
  if (!cur || cur.name !== d.name || cur.docstatus !== 0) return
  if (isSubmitting.value) return // our own settle; its result handles the panel
  try {
    const details = await getInvoiceDetails(d.name)
    if (selectedInvoice.value?.name !== d.name) return
    selectedInvoice.value = details
    errorMsg.value = `Bill ${d.name} was ${d.docstatus === 2 ? 'cancelled' : 'settled'} in another tab.`
  } catch (err) {
    errorMsg.value = 'Failed to refresh bill: ' + err.message
  }
}

async function selectInvoice(inv) {
  highlightedInvoiceName.value = inv.name
  if (selectedInvoice.value?.name === inv.name) return
  
  loadingPreview.value = true
  selectedInvoice.value = inv
  previewItems.value = []
  unallocatedPayments.value = []
  errorMsg.value = ''
  successMsg.value = ''
  isCredit.value = false
  cardRefNo.value = ''
  upiRefNo.value = ''
  
  payments.value = { cash: 0, upi: 0, card: 0, discount: 0, credit: 0, remarks: '' }
  
  try {
    // The list row already carries the customer, so the unallocated-cash lookup
    // runs alongside the details fetch instead of after it
    const [details, unallocated] = await Promise.all([
      getInvoiceDetails(inv.name),
      frappeGet('ssplbilling.api.cashier_api.get_customer_unallocated_cash', {
        customer: inv.customer,
        invoice_name: inv.name,
        company: localStorage.getItem('wb-company') || undefined
      }),
    ])
    selectedInvoice.value = details
    previewItems.value = details.items || []
    // Carry the entry-time remark in: submit writes the box back to custom_remarks,
    // so starting blank would silently wipe whatever Sales Entry saved
    payments.value = { cash: 0, upi: 0, card: 0, discount: 0, credit: 0, remarks: details.custom_remarks || '' }
    await loadSeriesSettings(details.naming_series)
    
    let remaining = details.outstanding_amount || details.rounded_total || details.grand_total
    const filteredUnallocated = (unallocated || []).filter(pe => pe.mode_of_payment === 'Credit Note')
    unallocatedPayments.value = filteredUnallocated.map(pe => {
      const alloc = Math.min(Number(pe.unallocated_amount), remaining)
      remaining -= alloc
      return { ...pe, amount_to_allocate: parseFloat(alloc.toFixed(2)) }
    })
    
    unallocatedAmountTotal.value = filteredUnallocated.reduce((acc, p) => acc + Number(p.unallocated_amount || 0), 0)

    if (details.is_return) {
      toggleCredit(true)
    } else if (isSecondaryParty.value) {
      toggleCredit(true)
    } else if (details.mop) {
      toggleCredit(details.mop === 'Credit')
    }
    // An alternate-company bill made from a paid bill carries that bill's UPI / card split: start from it
    if (!isCredit.value && details.docstatus === 0 && (details.upi_amount || details.card_amount)) {
      payments.value.upi = details.upi_amount || 0
      payments.value.card = details.card_amount || 0
    }
    const queued = qrQueue.value.find(q => q.sales_invoice === inv.name && q.status === 'Success')
    if (queued) applyQueuedPayment(queued)
  } catch (e) {
    errorMsg.value = "Failed to load details: " + e.message
  } finally {
    loadingPreview.value = false
  }
}

function focusNextAllocation(index) {
  if (index + 1 < unallocatedPayments.value.length) {
    allocationInputs.value[index + 1]?.focus()
    allocationInputs.value[index + 1]?.select()
  } else {
    allocateButton.value?.focus()
  }
}

// Billing settings depend on the user, not the bill: fetch once per page visit
// and reuse for every invoice selected.
let billingSettingsPromise = null
function getBillingSettingsCached() {
  if (!billingSettingsPromise) {
    const targetUser = localStorage.getItem('wb-inherited-user') || null
    billingSettingsPromise = fetchDashboardSettings(targetUser).catch(e => {
      billingSettingsPromise = null
      throw e
    })
  }
  return billingSettingsPromise
}

async function loadSeriesSettings(series) {
  try {
    const lsCash = localStorage.getItem('wb-cash')
    const lsUpi  = localStorage.getItem('wb-upi')
    const lsCard = localStorage.getItem('wb-card')
    const settings = await getBillingSettingsCached()
    // Server resolves discount_account against wb-company; never hardcode a
    // company-tagged account here or discounts post to the wrong company's GL.
    const discountAccount = settings.discount_account || ''

    if (lsCash || lsUpi || lsCard) {
      const seriesConfig = (settings.billing_series || []).find(s => s.series === series)
      seriesAccounts.value = {
        cash:     lsCash || seriesConfig?.cash_account || 'Cash',
        upi:      lsUpi  || seriesConfig?.upi          || 'UPI',
        card:     lsCard || seriesConfig?.card         || 'Card',
        discount: discountAccount,
      }
    } else {
      const userDefaults  = settings.user_defaults || {}
      const seriesConfig  = (settings.billing_series || []).find(s => s.series === series)
      seriesAccounts.value = {
        cash:     userDefaults.cash         || seriesConfig?.cash_account || 'Cash',
        upi:      userDefaults.upi          || seriesConfig?.upi          || 'UPI',
        card:     userDefaults.card          || seriesConfig?.card         || 'Card',
        discount: discountAccount,
      }
    }
  } catch (e) {
    console.warn("Could not load accounts", e)
  }
}

function initAccountsFromLocalStorage() {
  const lsCash = localStorage.getItem('wb-cash')
  const lsUpi  = localStorage.getItem('wb-upi')
  const lsCard = localStorage.getItem('wb-card')
  if (lsCash) seriesAccounts.value.cash = lsCash
  if (lsUpi)  seriesAccounts.value.upi  = lsUpi
  if (lsCard) seriesAccounts.value.card = lsCard
}

function toggleCredit(val) {
  const targetVal = (val !== undefined && typeof val === 'boolean') ? val : !isCredit.value
  
  if (targetVal && (upiLocked.value || cardLocked.value)) {
    errorMsg.value = "A Paytm payment is already received on this bill; it can't be switched to Credit."
    return
  }
  if (targetVal && upiWaiting.value) {
    errorMsg.value = "A UPI QR is waiting on this bill; cancel it before switching to Credit."
    return
  }
  if (!targetVal && isSecondaryParty.value) {
    errorMsg.value = "Secondary parties can only process Credit Sales."
    return
  }

  if (!targetVal && selectedInvoice.value?.is_return) {
    errorMsg.value = "Sales returns can only be processed as Credit."
    return
  }

  isCredit.value = targetVal
  // Amounts are mode-specific and get cleared; the remark is not, so it survives the flip
  const keptRemarks = payments.value.remarks || ''
  payments.value = { cash: 0, upi: 0, card: 0, discount: 0, credit: 0, remarks: keptRemarks }
  if (isCredit.value) {
    nextTick(() => dueDateInput.value?.focus())
  } else {
    nextTick(() => cashInput.value?.focus())
  }
}

async function sendUpiMqtt() {
  errorMsg.value = ''
  successMsg.value = ''
  
  const upiVal = Number(payments.value.upi) || 0
  if (upiVal <= 0) {
    errorMsg.value = 'Please enter a UPI amount greater than 0.'
    return
  }

  try {
    // 1. MQTT Settings (cached for the page; refetched once when the account isn't in it,
    //    so a topic added in MQTT Settings is still picked up without a reload)
    const activeUpiAccount = seriesAccounts.value.upi || localStorage.getItem('wb-upi') || 'UPI'
    let settings = await getMqttSettings()
    let row = settings?.topics?.find(r => r.upi_account === activeUpiAccount)
    if (!row) {
      settings = await getMqttSettings(true)
      row = settings?.topics?.find(r => r.upi_account === activeUpiAccount)
    }

    if (!settings || !settings.topics || !settings.topics.length) {
      errorMsg.value = 'MQTT Settings or Topics child table is empty.'
      return
    }

    // 2. Row with upi_account matching the selected UPI account
    if (!row) {
      errorMsg.value = `No MQTT configuration found for UPI account "${activeUpiAccount}".`
      return
    }

    if (!row.topic || !row.vpa) {
      errorMsg.value = `Topic or VPA is missing in the MQTT Settings for "${activeUpiAccount}".`
      return
    }

    // 3. Format the amount to 2 decimal places
    const formattedAmount = upiVal.toFixed(2)

    // 4. Replace "amount" (literal) with the formatted amount in the vpa string
    const formattedMessage = row.vpa.replace(/amount/g, formattedAmount)

    // 5. Call backend to publish the message
    const res = await frappePost('ssplbilling.api.mqtt_api.publish_mqtt_message', {
      topic: row.topic,
      message: formattedMessage
    })

    if (res && res.status === 'success') {
      successMsg.value = 'MQTT Payment Request sent successfully!'
      setTimeout(() => successMsg.value = '', 4000)
    } else {
      errorMsg.value = 'Failed to publish MQTT payment request.'
    }
  } catch (e) {
    console.error('[CashierDesk] Send MQTT error:', e)
    errorMsg.value = e.message || 'Failed to send MQTT payment request.'
  }
}

// Machines follow the inherited user's settings (server honours it for admin only)
function paytmMachineUser() {
  let inherited = ''
  try { inherited = localStorage.getItem('wb-inherited-user') || '' } catch (e) { /* storage blocked */ }
  return inherited || session.user.value
}

// Paytm / WhatsApp calls go through these so the dev mocks can answer them without reaching either
function mockInvoiceInfo(name) {
  const inv = invoices.value.find(i => i.name === name) || (selectedInvoice.value?.name === name ? selectedInvoice.value : {})
  return { customer: inv.customer, customer_name: inv.customer_name }
}
function paytmPost(method, args, opts) {
  return devCall(method, args, () => frappePost(method, args, opts), mockInvoiceInfo)
}
function paytmGet(method, args, opts) {
  return devCall(method, args, () => frappeGet(method, args, opts), mockInvoiceInfo)
}

async function loadPaytmDevices() {
  try {
    const res = await paytmGet('ssplbilling.api.paytm_api.get_devices', { user: paytmMachineUser() })
    paytm.value.enabled = !!res?.enabled
    paytm.value.qrEnabled = !!res?.qr_enabled
    paytm.value.devices = res?.devices || []
  } catch (e) {
    paytm.value.enabled = false
    paytm.value.qrEnabled = false
  }
}

async function openPaytmModal(payMode) {
  errorMsg.value = ''
  // QR takes the UPI box amount, CARD the Card box amount
  const box = payMode === 'CARD' ? 'card' : 'upi'
  const amount = Number(payments.value[box]) || 0
  if (!selectedInvoice.value) {
    errorMsg.value = 'Select a bill before sending to the card machine.'
    return
  }
  if (!paytm.value.devices.length) {
    errorMsg.value = 'No card machine assigned to you. Set your user on a device in SSPL Paytm Settings.'
    return
  }
  if (amount <= 0) {
    errorMsg.value = `Enter the amount in the ${box === 'card' ? 'Card' : 'UPI'} box before sending to the card machine.`
    return
  }
  // The machine is fixed by SSPL Paytm Settings (the user's assigned row); no picking here
  const device = paytm.value.devices[0]
  Object.assign(paytm.value, { show: true, payMode, tid: device.tid, deviceName: device.device_name, amount, orderId: '', status: '', message: '', sending: false, customerName: '', phone: '', askPhone: false })
  // Customer name + phone ride along in extendInfo; a placeholder number makes us ask first
  let contact = null
  try {
    contact = await frappeGet('ssplbilling.api.paytm_api.get_invoice_contact', { invoice_name: selectedInvoice.value.name })
  } catch (e) { /* send without contact details */ }
  Object.assign(paytm.value, { customerName: contact?.customer_name || '', phone: contact?.phone || '', askPhone: !!contact && !contact.phone })
  if (paytm.value.askPhone) {
    nextTick(() => paytmPhoneInput.value?.focus())
    return
  }
  sendToPaytm()
}

async function sendToPaytm() {
  const p = paytm.value
  Object.assign(p, { sending: true, orderId: '', status: '', message: 'Sending to the machine…' })
  try {
    if (await replaceQueuedRequest()) {
      p.show = false
      return
    }
    const res = await paytmPost('ssplbilling.api.paytm_api.send_to_device', {
      invoice_name: selectedInvoice.value.name,
      amount: p.amount,
      tid: p.tid,
      pay_mode: p.payMode,
      user: paytmMachineUser(),
      phone: p.phone,
    }, { silent: true })
    p.orderId = res.order_id
    p.status = 'Pending'
    p.message = `Waiting for payment on ${res.device_name}…`
    startPaytmPolling()
  } catch (e) {
    p.status = 'Failed'
    p.message = e.message || 'Could not send to the card machine.'
  } finally {
    p.sending = false
  }
}

function startPaytmPolling() {
  stopPaytmPolling()
  paytmPollTimer = setInterval(async () => {
    const orderId = paytm.value.orderId
    if (!orderId) return stopPaytmPolling()
    try {
      applyPaytmResult(await paytmPost('ssplbilling.api.paytm_api.get_status', { order_id: orderId }, { silent: true }))
    } catch (e) { /* keep polling; the socket event may still arrive */ }
  }, 3000)
}

function stopPaytmPolling() {
  if (paytmPollTimer) clearInterval(paytmPollTimer)
  paytmPollTimer = null
}

function applyPaytmResult(r) {
  const p = paytm.value
  if (!r || r.order_id !== p.orderId || p.status !== 'Pending' || r.status === 'Pending') return
  stopPaytmPolling()
  p.status = r.status
  if (r.status !== 'Success') {
    p.message = r.message || `Payment ${r.status.toLowerCase()}.`
    return
  }
  // The customer may pay the other way on the machine: move the amount out of the box it was
  // sent from into the box matching how it was actually paid
  const sentFrom = p.payMode === 'CARD' ? 'card' : 'upi'
  const paidBy = r.mode === 'card' ? 'card' : 'upi'
  if (sentFrom !== paidBy) {
    payments.value[sentFrom] = Math.max(0, (Number(payments.value[sentFrom]) || 0) - r.amount)
    payments.value[paidBy] = (Number(payments.value[paidBy]) || 0) + r.amount
  } else {
    payments.value[paidBy] = r.amount
  }
  if (paidBy === 'card') {
    cardRefNo.value = r.reference_no
    lockPaytmPayment('card', r.amount, r.reference_no)
  } else {
    upiRefNo.value = r.reference_no
    lockPaytmPayment('upi', r.amount, r.reference_no)
  }
  p.message = `₹${fmt(r.amount)} received by ${r.mode === 'card' ? 'card' : 'UPI'} (Ref ${r.reference_no})`
  fireConfetti({ count: 800, spread: 1.6 })
  showPaidTick(r.amount, paidBy)
  closePaytmModal()
  nextTick(() => postButton.value?.focus())
  autoPostIfCleared(selectedInvoice.value?.name)
}

// UPI or card paid on the Paytm machine and nothing left to collect: post the bill without waiting for F9
// (same as POS Billing). A balance still due, change to hand back or a typed mode not yet sent leaves
// it to the cashier as before
function autoPostIfCleared(name) {
  nextTick(() => {
    if (!name || selectedInvoice.value?.name !== name || isCredit.value || isSubmitting.value) return
    if (Math.abs(balance.value) > 0.01) return
    processPayment()
  })
}

function onPaytmSocket(r) {
  applyPaytmResult(r)
  applyPaytmQrResult(r)
  applyQrQueueResult(r)
}

// UPI queue: a waiting Paytm request (screen QR, phone pay link, machine UPI) can be moved out of its
// modal so the cashier takes the next bill. The queue keeps checking; a paid one shows the tick and fills
// UPI (locked) when its bill is opened, then the cashier posts it. qrQueue is declared with the
// Paytm lock above, which reads it.
let qrQueueTimer = null
let qrQueueLoading = false

function startQrQueue() {
  if (!paytm.value.qrEnabled) return
  loadQrQueue()
  if (qrQueueTimer) return
  qrQueueTimer = setInterval(() => {
    if (qrQueue.value.some(q => q.status === 'Pending')) loadQrQueue()
  }, 5000)
}

async function loadQrQueue() {
  if (qrQueueLoading) return
  qrQueueLoading = true
  try {
    const rows = await paytmPost('ssplbilling.api.paytm_api.get_qr_queue', {}, { silent: true })
    // requests still open in a modal are handled there
    const active = [paytmQr.value.orderId, paytm.value.orderId].filter(Boolean)
    const prev = qrQueue.value
    qrQueue.value = (rows || []).filter(r => !active.includes(r.order_id))
    for (const r of qrQueue.value) {
      if (r.status === 'Success' && prev.find(p => p.order_id === r.order_id)?.status === 'Pending') onQrQueuePaid(r)
    }
  } catch (e) { /* next round retries */ } finally {
    qrQueueLoading = false
  }
}

function applyQrQueueResult(r) {
  const q = qrQueue.value.find(x => x.order_id === r?.order_id)
  if (!q || q.status !== 'Pending' || r.status === 'Pending') return
  if (r.status !== 'Success') {
    qrQueue.value = qrQueue.value.filter(x => x !== q)
    return
  }
  Object.assign(q, { status: 'Success', amount: r.amount, reference_no: r.reference_no, mode: r.mode })
  onQrQueuePaid(q)
}

function onQrQueuePaid(q) {
  fireConfetti({ count: 800, spread: 1.6 })
  // the cashier may be on another bill: name the one that got paid
  showPaidTick(q.amount, q.mode === 'card' ? 'card' : 'upi', `${q.customer_name || q.customer || ''} · ${q.sales_invoice}`)
  applyQueuedPayment(q)
  if (q.channel === 'EDC') autoPostIfCleared(q.sales_invoice)
}

// Fill and lock UPI (or Card, when paid by card on the machine) from a paid queue row, only while
// its bill is the one open
function applyQueuedPayment(q) {
  if (q.status !== 'Success' || selectedInvoice.value?.name !== q.sales_invoice) return
  if (q.mode === 'card') {
    if (cardLocked.value && paytmLock.value.cardRef === q.reference_no) return
    payments.value.card = q.amount
    cardRefNo.value = q.reference_no
    lockPaytmPayment('card', q.amount, q.reference_no)
  } else {
    if (upiLocked.value && paytmLock.value.upiRef === q.reference_no) return
    payments.value.upi = q.amount
    upiRefNo.value = q.reference_no
    lockPaytmPayment('upi', q.amount, q.reference_no)
  }
  nextTick(() => postButton.value?.focus())
}

function addToQueue(orderId, channel, amount, phone) {
  const inv = selectedInvoice.value
  qrQueue.value = [...qrQueue.value.filter(x => x.sales_invoice !== inv.name), {
    order_id: orderId,
    channel,
    sales_invoice: inv.name,
    customer: inv.customer,
    customer_name: inv.customer_name,
    customer_mobile: phone || '',
    amount,
    status: 'Pending',
    mode: 'upi',
    reference_no: '',
  }]
}

function queuePaytmQr() {
  const q = paytmQr.value
  if (!q.orderId || q.status !== 'Pending' || !selectedInvoice.value) return
  stopPaytmQrPolling()
  addToQueue(q.orderId, q.link ? 'Link' : 'QR', q.amount, q.phone)
  Object.assign(q, { show: false, orderId: '', status: '', message: '', image: '', link: false, phone: '', withBill: false, tid: '', posId: '', waOk: undefined, waText: '' })
}

// Machine UPI: the request stays on the machine while the cashier takes the next bill
function queuePaytmMachine() {
  const p = paytm.value
  if (!p.orderId || p.status !== 'Pending' || !selectedInvoice.value) return
  stopPaytmPolling()
  addToQueue(p.orderId, 'EDC', p.amount, '')
  Object.assign(p, { show: false, orderId: '', status: '', message: '' })
}

// A new request replaces this bill's queued one; true when that one got paid meanwhile
async function replaceQueuedRequest() {
  const name = selectedInvoice.value?.name
  const queued = qrQueue.value.find(x => x.sales_invoice === name && x.status === 'Pending')
  if (queued) await cancelQueuedQr(queued)
  return qrQueue.value.some(x => x.sales_invoice === name && x.status === 'Success')
}

// Opens the row's bill; a paid row fills UPI / Card, a waiting one reopens its QR or machine popup
async function openQueuedBill(q) {
  const inv = invoices.value.find(i => i.name === q.sales_invoice) || { name: q.sales_invoice, customer: q.customer }
  await selectInvoice(inv)
  if (q.status === 'Success') return applyQueuedPayment(q)
  if (q.status !== 'Pending' || selectedInvoice.value?.name !== q.sales_invoice || paytm.value.show || paytmQr.value.show) return
  if (q.channel === 'EDC') {
    qrQueue.value = qrQueue.value.filter(x => x !== q)
    Object.assign(paytm.value, {
      show: true, payMode: 'QR', amount: q.amount, orderId: q.order_id, status: 'Pending', sending: false,
      deviceName: q.device_name || '', tid: q.tid || '', customerName: q.customer_name || '', phone: '', askPhone: false,
      message: `Waiting for payment on ${q.device_name || 'the machine'}…`,
    })
    return startPaytmPolling()
  }
  try {
    const res = await paytmPost('ssplbilling.api.paytm_api.get_invoice_qr', { order_id: q.order_id }, { silent: true })
    // paid or cancelled while the QR was fetched: leave it to the queue
    if (!qrQueue.value.includes(q) || q.status !== 'Pending') return
    qrQueue.value = qrQueue.value.filter(x => x !== q)
    waSessionName.value = getWhatsAppSessionName()
    Object.assign(paytmQr.value, {
      show: true, amount: q.amount, orderId: q.order_id, status: 'Pending', sending: false, withBill: false,
      message: q.channel === 'Link' ? 'Waiting for the customer to pay through the link…' : 'Waiting for the customer to scan and pay…', image: res.qr_image, link: q.channel === 'Link', asLink: q.channel === 'Link', tid: res.tid || '', posId: res.pos_id || '',
      phone: q.customer_mobile || '', waSending: false,
      waOk: q.customer_mobile ? true : undefined, waText: q.customer_mobile ? `Link sent to ${q.customer_mobile}` : '',
    })
    startPaytmQrPolling()
  } catch (e) {
    errorMsg.value = e.message || 'Could not load the Paytm QR.'
  }
}

async function cancelQueuedQr(q) {
  try {
    const r = await paytmPost('ssplbilling.api.paytm_api.cancel', { order_id: q.order_id }, { silent: true })
    // Paid just before the cashier gave up waiting — keep the payment
    if (r?.status === 'Success') return applyQrQueueResult(r)
  } catch (e) { /* drop it anyway */ }
  qrQueue.value = qrQueue.value.filter(x => x.order_id !== q.order_id)
}

// Closing a waiting machine UPI request keeps it in the UPI queue; a card request cannot be
// queued, so its X still stops it
function dismissPaytmModal() {
  const p = paytm.value
  if (p.orderId && p.status === 'Pending' && p.payMode === 'QR' && selectedInvoice.value) return queuePaytmMachine()
  closePaytmModal()
}

async function closePaytmModal() {
  const p = paytm.value
  stopPaytmPolling()
  if (p.orderId && p.status === 'Pending') {
    try {
      const r = await paytmPost('ssplbilling.api.paytm_api.cancel', { order_id: p.orderId }, { silent: true })
      if (r?.status === 'Success') {
        // Paid just before the cashier gave up waiting — keep the payment
        applyPaytmResult(r)
        return
      }
    } catch (e) { /* closing anyway */ }
  }
  Object.assign(p, { show: false, orderId: '', status: '', message: '' })
}

// Phone button by the UPI box: ask for the WhatsApp number, then Send makes the QR or payment link and sends it
async function openPaytmQr() {
  errorMsg.value = ''
  const amount = Number(payments.value.upi) || 0
  if (!selectedInvoice.value) {
    errorMsg.value = 'Select a bill before creating the Paytm QR.'
    return
  }
  if (amount <= 0) {
    errorMsg.value = 'Enter the amount in the UPI box before creating the Paytm QR.'
    return
  }
  const invoiceName = selectedInvoice.value.name
  // shown before Send; create_qr answers with the POS ID it used (settings / user fallback)
  const device = paytm.value.devices[0]
  waSessionName.value = getWhatsAppSessionName()
  Object.assign(paytmQr.value, { show: true, amount, orderId: '', status: '', message: '', image: '', link: false, asLink: false, sending: false, phone: '', withBill: false, tid: device?.tid || '', posId: device?.pos_id || '', waSending: false, waOk: undefined, waText: '' })
  nextTick(() => paytmQrPhoneInput.value?.focus())
  billFormat.value = { list: [], selected: '' }
  frappeGet('ssplbilling.api.whatsapp_api.get_bill_print_templates', { invoice_name: invoiceName })
    .then((r) => {
      // a later bill's dialog must not take this one's list
      if (selectedInvoice.value?.name === invoiceName) billFormat.value = { list: r?.templates || [], selected: r?.default || '' }
    })
    .catch(() => { /* the server picks the default format */ })
  try {
    const phone = await frappeGet('ssplbilling.api.paytm_api.get_invoice_whatsapp', { invoice_name: invoiceName })
    // keep a number the cashier already typed
    if (phone && paytmQr.value.show && !paytmQr.value.orderId && !paytmQr.value.phone) paytmQr.value.phone = phone
  } catch (e) { /* cashier types it */ }
}

// asLink: a tappable Paytm payment link instead of the QR picture; needs a number to send it to
async function createPaytmQr(withBill = paytmQr.value.withBill, asLink = paytmQr.value.asLink) {
  const q = paytmQr.value
  if (q.sending) return
  q.withBill = withBill
  q.asLink = asLink
  if (q.phone && !/^\d{10}$/.test(q.phone.replace(/\D/g, '').slice(-10))) {
    Object.assign(q, { status: '', message: 'Enter the 10-digit WhatsApp / mobile number' })
    return paytmQrPhoneInput.value?.focus()
  }
  Object.assign(q, { sending: true, orderId: '', status: '', message: '', image: '', link: false, waOk: undefined, waText: '' })
  try {
    if (await replaceQueuedRequest()) {
      q.show = false
      return
    }
    const res = await paytmPost('ssplbilling.api.paytm_api.create_qr', {
      invoice_name: selectedInvoice.value.name,
      amount: q.amount,
      mobile: q.phone,
      user: paytmMachineUser(),
      as_link: asLink ? 1 : 0,
    }, { silent: true })
    // the server answers with a QR when Paytm refuses the link
    const isLink = res.channel === 'Link'
    Object.assign(q, {
      orderId: res.order_id, image: res.qr_image, link: isLink, tid: res.tid || '', posId: res.pos_id || q.posId, status: 'Pending',
      message: isLink ? 'Waiting for the customer to pay through the link…'
        : asLink ? 'Paytm refused the payment link: sending the QR instead. Waiting for payment…'
          : 'Waiting for the customer to scan and pay…',
    })
    if (q.phone) sendPaytmQrLink()
    startPaytmQrPolling()
  } catch (e) {
    q.status = 'Failed'
    q.message = e.message || 'Could not create the Paytm QR.'
  } finally {
    q.sending = false
  }
}

// The QR stands even when WhatsApp fails; Retry Send sends again
async function sendPaytmQrLink() {
  const q = paytmQr.value
  const orderId = q.orderId
  if (!orderId || q.waSending) return
  q.waSending = true
  try {
    const sent = await paytmPost('ssplbilling.api.whatsapp_api.send_receipt_pay_link', {
      order_id: orderId,
      session_id: getWhatsAppSessionId(),
      with_bill: q.withBill ? 1 : 0,
      print_template: q.withBill ? billFormat.value.selected || undefined : undefined,
    }, { silent: true })
    if (paytmQr.value.orderId === orderId) Object.assign(q, { waOk: true, waText: `${q.withBill ? 'Bill + ' : ''}${q.link ? 'Link' : 'QR'} sent to +${sent.phone}` })
  } catch (e) {
    if (paytmQr.value.orderId === orderId) Object.assign(q, { waOk: false, waText: `Not sent: ${e.message || e}` })
  } finally {
    q.waSending = false
  }
}

function startPaytmQrPolling() {
  stopPaytmQrPolling()
  paytmQrPollTimer = setInterval(async () => {
    const orderId = paytmQr.value.orderId
    if (!orderId) return stopPaytmQrPolling()
    try {
      applyPaytmQrResult(await paytmPost('ssplbilling.api.paytm_api.get_status', { order_id: orderId }, { silent: true }))
    } catch (e) { /* keep polling; the socket event may still arrive */ }
  }, 3000)
}

function stopPaytmQrPolling() {
  if (paytmQrPollTimer) clearInterval(paytmQrPollTimer)
  paytmQrPollTimer = null
}

function applyPaytmQrResult(r) {
  const q = paytmQr.value
  if (!r || r.order_id !== q.orderId || q.status !== 'Pending' || r.status === 'Pending') return
  stopPaytmQrPolling()
  q.status = r.status
  if (r.status !== 'Success') {
    q.message = r.message || `Payment ${r.status.toLowerCase()}.`
    return
  }
  payments.value.upi = r.amount
  upiRefNo.value = r.reference_no
  lockPaytmPayment('upi', r.amount, r.reference_no)
  q.message = `₹${fmt(r.amount)} received by UPI (Ref ${r.reference_no})`
  fireConfetti({ count: 800, spread: 1.6 })
  showPaidTick(r.amount, 'upi')
  closePaytmQr()
  nextTick(() => postButton.value?.focus())
}

// Dev-only: walk the Paytm QR modal through Pending → Success without calling Paytm. The
// MOCK- reference it locks in is refused by processPayment, so nothing real can be posted.
function mockPaytmQrSuccess() {
  const amount = Number(payments.value.upi) || selectedInvoice.value?.rounded_total || selectedInvoice.value?.grand_total || 100
  const orderId = `MOCK-${Date.now()}`
  stopPaytmQrPolling()
  Object.assign(paytmQr.value, { show: true, amount, orderId, status: 'Pending', message: 'Waiting for the customer to scan and pay… (mock)', image: '', sending: false })
  setTimeout(() => applyPaytmQrResult({ order_id: orderId, status: 'Success', amount, mode: 'upi', reference_no: orderId }), 2000)
}

// Dev Paytm mock: Paytm calls are answered in the browser (utils/devMock.js); switching it
// drops whatever was waiting so mock and real orders never mix
async function togglePaytmMock() {
  stopPaytmPolling()
  stopPaytmQrPolling()
  Object.assign(paytm.value, { show: false, orderId: '', status: '', message: '' })
  Object.assign(paytmQr.value, { show: false, orderId: '', status: '', message: '', image: '', link: false, phone: '', withBill: false, waOk: undefined, waText: '' })
  qrQueue.value = []
  setPaytmMock(!paytmMockOn.value)
  await loadPaytmDevices()
  startQrQueue()
}

// Mock mode: settle the newest waiting mock order (machine, QR or queued link) as if Paytm answered
function settleMock(status) {
  if (!paytmMockOn.value) return status === 'Success' ? mockPaytmQrSuccess() : undefined
  const r = settleMockOrder(status)
  if (r) onPaytmSocket(r)
  else errorMsg.value = 'No mock Paytm order is waiting.'
}

// Closing a waiting QR keeps it in the UPI queue; only Cancel QR stops it
function dismissPaytmQr() {
  const q = paytmQr.value
  if (q.orderId && q.status === 'Pending' && selectedInvoice.value) return queuePaytmQr()
  closePaytmQr()
}

async function closePaytmQr() {
  const q = paytmQr.value
  stopPaytmQrPolling()
  if (q.orderId && q.status === 'Pending') {
    try {
      const r = await paytmPost('ssplbilling.api.paytm_api.cancel', { order_id: q.orderId }, { silent: true })
      if (r?.status === 'Success') {
        // Paid just before the cashier gave up waiting — keep the payment
        applyPaytmQrResult(r)
        return
      }
    } catch (e) { /* closing anyway */ }
  }
  Object.assign(q, { show: false, orderId: '', status: '', message: '', image: '', phone: '', withBill: false, tid: '', posId: '', waOk: undefined, waText: '' })
}

// UPI / Card amounts that were neither collected through Paytm nor sent to the machine / phone
function unsentModes() {
  if (isCredit.value) return []
  const out = []
  const canSendUpi = hasPaytmMachine.value || paytm.value.qrEnabled
  if (canSendUpi && Number(payments.value.upi) > 0.01 && !upiLocked.value && !upiWaiting.value) {
    out.push({ mode: 'upi', label: upiLabel.value, amount: Number(payments.value.upi), input: upiInput })
  }
  if (hasPaytmMachine.value && Number(payments.value.card) > 0.01 && !cardLocked.value) {
    out.push({ mode: 'card', label: cardLabel.value, amount: Number(payments.value.card), input: cardInput })
  }
  return out
}

function closeUnsentWarn() {
  const input = unsentWarn.value.input
  showUnsentWarn.value = false
  unsentWarn.value = { message: '', input: null, mode: '', label: '', amount: 0 }
  nextTick(() => { input?.value?.focus(); input?.value?.select() })
}

function openUnknownPicker() {
  const { mode, label, amount, input } = unsentWarn.value
  showUnsentWarn.value = false
  unsentWarn.value = { message: '', input: null, mode: '', label: '', amount: 0 }
  showPickerFor(mode, label, amount, input)
}

function showPickerFor(mode, label, amount, input) {
  // a payment already linked to the other mode of this bill is not offered again
  const other = mode === 'upi' ? 'card' : 'upi'
  const exclude = unknownLink.value.invoice === selectedInvoice.value?.name && unknownLink.value[other]
    ? [unknownLink.value[other]] : []
  unknownPicker.value = { mode, label, amount, input, exclude }
  showUnknownPicker.value = true
}

// The Paytm Unknown Payment linked to this bill's UPI / Card box, while its lock still holds
function linkedUnknown(mode) {
  const link = unknownLink.value
  if (!link[mode] || link.invoice !== selectedInvoice.value?.name) return ''
  return (mode === 'card' ? cardLocked.value : upiLocked.value) ? link[mode] : ''
}

function changeUnknown(mode) {
  if (!linkedUnknown(mode) || isSubmitting.value) return
  const isCard = mode === 'card'
  showPickerFor(mode, isCard ? cardLabel.value : upiLabel.value, Number(payments.value[mode]) || 0, isCard ? cardInput : upiInput)
}

// Unlinks it: the box keeps the amount but is editable again, without the Paytm reference
function removeUnknown(mode) {
  if (!linkedUnknown(mode) || isSubmitting.value) return
  const isCard = mode === 'card'
  paytmLock.value = isCard
    ? { ...paytmLock.value, card: null, cardRef: '' }
    : { ...paytmLock.value, upi: null, upiRef: '' }
  if (isCard) cardRefNo.value = ''
  else upiRefNo.value = ''
  unknownLink.value = { ...unknownLink.value, [mode]: '' }
  const input = isCard ? cardInput : upiInput
  nextTick(() => { input.value?.focus(); input.value?.select() })
}

function closeUnknownPicker() {
  const input = unknownPicker.value.input
  showUnknownPicker.value = false
  nextTick(() => { input?.value?.focus(); input?.value?.select() })
}

function pickUnknown(row) {
  if (!row || !selectedInvoice.value) return
  const mode = unknownPicker.value.mode
  const amount = Number(row.amount) || 0
  const ref = row.rrn || row.paytm_txn_id || row.name
  payments.value[mode] = amount
  if (mode === 'card') cardRefNo.value = ref
  else upiRefNo.value = ref
  lockPaytmPayment(mode, amount, ref)
  const inv = selectedInvoice.value.name
  const link = unknownLink.value.invoice === inv ? unknownLink.value : { invoice: inv, upi: '', card: '' }
  unknownLink.value = { ...link, [mode]: row.name }
  showUnknownPicker.value = false
  // not posted yet, so the link can still be changed or removed from the box
  if (canSubmit.value) {
    errorMsg.value = ''
    successMsg.value = `Linked Paytm ₹${fmt(amount)} to ${unknownPicker.value.label}. Post Settlement to book it.`
    nextTick(() => postButton.value?.focus())
  } else {
    errorMsg.value = `Linked Paytm ₹${fmt(amount)} to ${unknownPicker.value.label}; adjust the other amounts to post.`
    nextTick(() => { cashInput.value?.focus(); cashInput.value?.select() })
  }
}

function confirmUnsentWarn() {
  showUnsentWarn.value = false
  unsentWarn.value = { message: '', input: null, mode: '', label: '', amount: 0 }
  processPayment(true)
}

async function processPayment(unsentConfirmed = false) {
  if (!canSubmit.value) return
  if (import.meta.env.DEV && [upiRefNo.value, cardRefNo.value].some(r => String(r || '').startsWith('MOCK-'))) {
    errorMsg.value = 'This bill has a mock Paytm payment; reload the page before posting.'
    return
  }
  if (unsentConfirmed !== true) {
    const unsent = unsentModes()
    if (unsent.length) {
      const list = unsent.map(m => `${m.label} ₹${fmt(m.amount)}`).join(' and ')
      unsentWarn.value = {
        message: `${list} was not sent to the machine or phone. Post it as already received?`,
        input: unsent[0].input,
        mode: unsent[0].mode,
        label: unsent[0].label,
        amount: unsent[0].amount,
      }
      showUnsentWarn.value = true
      return
    }
  }

  isSubmitting.value = true
  errorMsg.value = ''
  successMsg.value = ''

  try {
    if (Number(payments.value.card) > 0.01 && !cardRefNo.value) {
      showCardRefModal.value = true
      nextTick(() => cardRefInput.value?.focus())
      isSubmitting.value = false
      return
    }

    if (!isCredit.value && selectedInvoice.value?.is_return) {
      errorMsg.value = "Sales returns can only be processed as Credit."
      isSubmitting.value = false
      return
    }

    const bill = amountToCollect.value
    const upi  = Number(payments.value.upi)  || 0
    const card = Number(payments.value.card) || 0
    const disc = Number(payments.value.discount) || 0
    const credit = Number(payments.value.credit) || 0
    let cash = Number(payments.value.cash) || 0

    const total = cash + upi + card + disc + credit
    if (total > bill + 0.005) {
      // Adjustment logic if overpaid (always reduces cash first)
      cash = Math.max(0, bill - upi - card - disc - credit)
    }

    let finalDueDate = getIsoDueDate()
    const today = getTodayIST()
    if (finalDueDate < today) {
      finalDueDate = today
    }

    const payload = {
      invoice_name: selectedInvoice.value.name,
      cash_amount: cash,
      upi_amount: upi,
      card_amount: card,
      discount_amount: disc,
      credit_amount: credit,
      is_credit: isCredit.value,
      due_date: finalDueDate,
      posting_date: canModifyDate() ? postingDate.value : getTodayIST(),
      card_ref_no: cardRefNo.value,
      upi_ref_no: upiRefNo.value,
      cash_account: seriesAccounts.value.cash,
      upi_account: seriesAccounts.value.upi,
      card_account: seriesAccounts.value.card,
      discount_account: seriesAccounts.value.discount,
      custom_remarks: payments.value.remarks,
      cost_center: localStorage.getItem('wb-cost-center') || null
    }
    const link = unknownLink.value
    if (link.invoice === selectedInvoice.value.name && !isCredit.value) {
      if (link.upi && upi > 0.01) payload.upi_unknown = link.upi
      if (link.card && card > 0.01) payload.card_unknown = link.card
    }
    
    // Mandatory UPI/Card Mirror Series (Automatic Entries): read before the bill is cleared below
    const askMirror = shouldAskUpiMirror(upi, card, selectedInvoice.value?.naming_series)
    const invoiceName = selectedInvoice.value?.name
    const customerName = selectedInvoice.value?.custom_customer_name || selectedInvoice.value?.customer_name || selectedInvoice.value?.customer || ''
    const customerGstin = selectedInvoice.value?.customer_gstin || ''

    mirrorQueued.value = false
    const res = await submitInvoiceWithPayment(payload)
    mirrorQueued.value = res?.mirror_queued || false
    if (unknownLink.value.invoice === invoiceName) unknownLink.value = { invoice: '', upi: '', card: '' }
    
    processedInvoiceName.value = invoiceName
    processedCustomerName.value = customerName
    processedCustomerGstin.value = customerGstin
    showSuccessModal.value = true
    
    const nameToRemove = invoiceName
    const removedIdx = invoices.value.findIndex(i => i.name === nameToRemove)
    
    // Clear state immediately for next transaction
    invoices.value = invoices.value.filter(i => i.name !== nameToRemove)
    // a queued link still waiting must not stay payable once the bill is posted
    qrQueue.value.filter(q => q.sales_invoice === nameToRemove && q.status === 'Pending')
      .forEach(q => paytmPost('ssplbilling.api.paytm_api.cancel', { order_id: q.order_id }, { silent: true }).catch(() => {}))
    qrQueue.value = qrQueue.value.filter(q => q.sales_invoice !== nameToRemove)
    selectedInvoice.value = null
    // Stay where the settled bill was: the row that slid into its slot, or the new
    // last row when the bottom bill was the one settled.
    if (invoices.value.length > 0) {
      const nextIdx = Math.min(Math.max(removedIdx, 0), invoices.value.length - 1)
      highlightedInvoiceName.value = invoices.value[nextIdx].name
      scrollHighlightedIntoView()
    } else {
      highlightedInvoiceName.value = ''
    }
    previewItems.value = []
    unallocatedPayments.value = []
    postingDate.value = getTodayIST()
    errorMsg.value = ''
    successMsg.value = ''
    
    // Auto-hide success modal after 1.5 seconds
    setTimeout(() => {
      showSuccessModal.value = false
    }, 1500)

    if (askMirror && !mirrorAlreadyHandled(res)) {
      nextTick(() => {
        showGstWarning.value = true
      })
    }
    
  } catch (e) {
    errorMsg.value = e.message
  } finally {
    isSubmitting.value = false
  }
}

function handleGstConfirm() {
  showGstWarning.value = false
  showBillMirrorCreator.value = true
}

async function confirmCardRef() {
  if (!cardRefNo.value) return
  showCardRefModal.value = false
  // the unsent UPI / Card warning (if any) was already answered before the ref was asked
  await processPayment(true)
}

async function handleModifyClose() {
  showModifyModal.value = false
  if (selectedInvoice.value) {
    const currentName = selectedInvoice.value.name
    // Re-fetch the entire list to ensure grand total and other metadata are fresh
    await loadInvoices()
    // Re-select to refresh preview items and payment amounts
    const inv = invoices.value.find(i => i.name === currentName)
    if (inv) {
      // Small delay to ensure template re-renders and refs are ready
      selectedInvoice.value = null
      await nextTick()
      await selectInvoice(inv)
    }
  }
}

function handleReconcileClose() {
  showReconcileModal.value = false
  nextTick(() => {
    cashInput.value?.focus()
    cashInput.value?.select()
  })
}

function handleAllocationSuccess(res) {
  if (res.outstanding !== undefined) selectedInvoice.value.outstanding_amount = res.outstanding
  if (res.posting_date) selectedInvoice.value.posting_date = res.posting_date
  if (res.due_date) selectedInvoice.value.due_date = res.due_date
  
  // Only update advances if they are provided in the response
  if (res.advances) {
    selectedInvoice.value.advances = res.advances
  }

  // Update sidebar list if needed
  const idx = invoices.value.findIndex(i => i.name === selectedInvoice.value.name)
  if (idx !== -1 && res.posting_date) {
    invoices.value[idx].posting_date = res.posting_date
  }

  unallocatedPayments.value = []
  showReconcileModal.value = false

  const remaining = parseFloat((res.outstanding || 0).toFixed(2))
  if (remaining <= 0.01) {
    // Advances fully cover the invoice — just submit
    payments.value = { cash: 0, upi: 0, card: 0, discount: 0, credit: 0, remarks: '' }
    successMsg.value = "Advances cover full amount. Click Post Settlement to finalise."
    nextTick(() => postButton.value?.focus())
  } else {
    // Keep first entry box as zero instead of the balance amount
    payments.value = { cash: 0, upi: 0, card: 0, discount: 0, credit: 0, remarks: '' }
    successMsg.value = `₹${fmt(remaining)} remaining after advance allocation.`
    nextTick(() => { cashInput.value?.focus(); cashInput.value?.select() })
  }
  setTimeout(() => successMsg.value = '', 4000)
}

async function removeAdvance(adv) {
  if (!selectedInvoice.value) return
  
  // Filter out this advance from the current advances list
  const updatedAllocations = (selectedInvoice.value.advances || [])
    .filter(a => a.reference_name !== adv.reference_name)
    .map(a => ({
      reference_name: a.reference_name,
      reference_row: a.reference_row,
      reference_type: a.reference_type,
      allocated_amount: a.allocated_amount
    }))

  isSubmitting.value = true
  try {
    const res = await frappePost('ssplbilling.api.cashier_api.update_invoice_advances', {
      invoice_name: selectedInvoice.value.name,
      allocations: updatedAllocations
    })
    if (res.status === 'success') {
      // Update local advances and outstanding amounts using the response
      if (res.outstanding !== undefined) selectedInvoice.value.outstanding_amount = res.outstanding
      if (res.advances) selectedInvoice.value.advances = res.advances

      // Update sidebar list outstanding amount
      const idx = invoices.value.findIndex(i => i.name === selectedInvoice.value.name)
      if (idx !== -1) {
        invoices.value[idx].outstanding_amount = res.outstanding
      }

      // Also reload unallocated cash list to make this credit note available again in the modal
      const unallocated = await frappeGet('ssplbilling.api.cashier_api.get_customer_unallocated_cash', {
        customer: selectedInvoice.value.customer,
        invoice_name: selectedInvoice.value.name,
        company: localStorage.getItem('wb-company') || undefined
      })
      const filteredUnallocated = (unallocated || []).filter(pe => pe.mode_of_payment === 'Credit Note')
      
      let remaining = res.outstanding || selectedInvoice.value.rounded_total || selectedInvoice.value.grand_total
      unallocatedPayments.value = filteredUnallocated.map(pe => {
        const alloc = Math.min(Number(pe.unallocated_amount), remaining)
        remaining -= alloc
        return { ...pe, amount_to_allocate: parseFloat(alloc.toFixed(2)) }
      })
      unallocatedAmountTotal.value = filteredUnallocated.reduce((acc, p) => acc + Number(p.unallocated_amount || 0), 0)

      successMsg.value = `Removed advance: ${adv.reference_name}`
      setTimeout(() => successMsg.value = '', 4000)
    }
  } catch (e) {
    errorMsg.value = "Failed to remove advance: " + (e.message || e)
  } finally {
    isSubmitting.value = false
  }
}
// Bring the highlighted bill back into view. Re-rendering the list (settling a
// bill, a realtime refresh) resets the scroll container to the top, which leaves
// a highlight further down the list off-screen.
function scrollHighlightedIntoView() {
  const name = highlightedInvoiceName.value
  if (!name) return
  nextTick(() => {
    document.querySelector(`[data-inv-name="${name}"]`)?.scrollIntoView({ block: 'nearest' })
  })
}

// Shortcut Handlers
function navigateBills(dir) {
  if (!invoices.value.length) return
  
  let currentIdx = -1
  if (highlightedInvoiceName.value) {
    currentIdx = invoices.value.findIndex(i => i.name === highlightedInvoiceName.value)
  } else if (selectedInvoice.value) {
    currentIdx = invoices.value.findIndex(i => i.name === selectedInvoice.value.name)
  }

  const nextIdx = currentIdx + dir
  if (nextIdx >= 0 && nextIdx < invoices.value.length) {
    highlightedInvoiceName.value = invoices.value[nextIdx].name
    scrollHighlightedIntoView()
  }
}

function handleArrowUp() {
  const active = document.activeElement
  if (active.tagName === 'INPUT') {
    // Credit mode only mounts Due Date + Remarks, so it walks its own two-step chain
    if (isCredit.value) {
      if (active === remarksInput.value) dueDateInput.value?.focus()
      return
    }
    if (active === upiInput.value) { cashInput.value?.focus(); cashInput.value?.select() }
    else if (active === cardInput.value) { upiInput.value?.focus(); upiInput.value?.select() }
    else if (active === creditInput.value) { cardInput.value?.focus(); cardInput.value?.select() }
    else if (active === discountInput.value) { creditInput.value?.focus(); creditInput.value?.select() }
    else if (active === remarksInput.value) { discountInput.value?.focus(); discountInput.value?.select() }
  } else {
    navigateBills(-1)
  }
}

function handleArrowDown() {
  const active = document.activeElement
  if (active.tagName === 'INPUT') {
    if (isCredit.value) {
      if (active === dueDateInput.value) { remarksInput.value?.focus(); remarksInput.value?.select() }
      return
    }
    if (active === cashInput.value) { upiInput.value?.focus(); upiInput.value?.select() }
    else if (active === upiInput.value) { cardInput.value?.focus(); cardInput.value?.select() }
    else if (active === cardInput.value) { creditInput.value?.focus(); creditInput.value?.select() }
    else if (active === creditInput.value) { discountInput.value?.focus(); discountInput.value?.select() }
    else if (active === discountInput.value) { remarksInput.value?.focus(); remarksInput.value?.select() }
  } else {
    navigateBills(1)
  }
}

function handleArrowLeft() {
  const active = document.activeElement
  if (active.tagName === 'INPUT') {
    active.blur()
    // By blurring, we return to "navigation mode" where ArrowUp/Down work on the sidebar
  }
}

function handleArrowRight() {
  const active = document.activeElement
  if (active.tagName !== 'INPUT' && selectedInvoice.value) {
    if (isCredit.value) {
      dueDateInput.value?.focus()
    } else {
      cashInput.value?.focus()
      cashInput.value?.select()
    }
  }
}

function handleEnter(e) {
  const active = document.activeElement
  
  // 1. If we are in navigation mode (no input focused)
  if (active.tagName !== 'INPUT' && active !== postButton.value) {
    // If there's a highlighted invoice and it's not the selected one, select it
    if (highlightedInvoiceName.value && (!selectedInvoice.value || selectedInvoice.value.name !== highlightedInvoiceName.value)) {
      const inv = invoices.value.find(i => i.name === highlightedInvoiceName.value)
      if (inv) {
        selectInvoice(inv)
        return
      }
    }

    if (!selectedInvoice.value) {
      if (invoices.value.length) selectInvoice(invoices.value[0])
      return
    }

    // If already selected, proceed to next step
    if (unallocatedPayments.value.length > 0 && (selectedInvoice.value.rounded_total || selectedInvoice.value.grand_total || 0) > 0) {
      showReconcileModal.value = true
    } else if (isCredit.value) {
      dueDateInput.value?.focus()
    } else {
      cashInput.value?.focus()
    }
    return
  }

  if (isCredit.value) {
    if (active === dueDateInput.value) {
      remarksInput.value?.focus()
      remarksInput.value?.select()
    } else if (active === remarksInput.value) {
      if (canSubmit.value) postButton.value?.focus()
      else processPayment() // will show error if not valid
    } else if (active === postButton.value) {
      processPayment()
    }
  } else {
    if (active === cashInput.value) {
      upiInput.value?.focus()
      upiInput.value?.select()
    } else if (active === upiInput.value) {
      cardInput.value?.focus()
      cardInput.value?.select()
    } else if (active === cardInput.value) {
      creditInput.value?.focus()
      creditInput.value?.select()
    } else if (active === creditInput.value) {
      discountInput.value?.focus()
      discountInput.value?.select()
    } else if (active === discountInput.value) {
      remarksInput.value?.focus()
      remarksInput.value?.select()
    } else if (active === remarksInput.value) {
      if (balance.value <= 0.01) postButton.value?.focus()
      else errorMsg.value = "Payment balance remaining"
    } else if (active === postButton.value) {
      processPayment()
    }
  }
}

function handleDueDateKeyDown(e) {
  if (e.key === 'Backspace' && dueDate.value) {
    dueDate.value = ''
    e.preventDefault()
  }
}

function handleDueDateInput(e) {
  let raw = e.target.value.replace(/\D/g, '')
  if (raw.length > 8) raw = raw.slice(0, 8)
  
  // Quick entry for ddmm (4 digits)
  if (raw.length === 4) {
    const day = raw.slice(0, 2)
    const month = raw.slice(2, 4)
    const year = serverCalendarDate().getFullYear()
    dueDate.value = `${day}/${month}/${year}`
    return
  }

  let formatted = raw
  if (raw.length >= 5) {
    formatted = raw.slice(0, 2) + '/' + raw.slice(2, 4) + '/' + raw.slice(4)
  } else if (raw.length >= 3) {
    formatted = raw.slice(0, 2) + '/' + raw.slice(2)
  }
  dueDate.value = formatted
}

function getIsoDueDate() {
  if (!dueDate.value || !dueDate.value.includes('/')) {
    if (dueDate.value.match(/^\d{4}-\d{2}-\d{2}$/)) return dueDate.value
    return getTodayIST()
  }
  const parts = dueDate.value.split('/')
  if (parts.length !== 3) return getTodayIST()
  const dd = parts[0]
  const mm = parts[1]
  const yyyy = parts[2]
  return `${yyyy}-${mm.padStart(2, '0')}-${dd.padStart(2, '0')}`
}

function handleKeydown(e) {
  if (isSubwindowActive()) return
  if (e.key === 'F9') {
    e.preventDefault()
    processPayment()
  } else if (e.key === 'End') {
    if (canSubmit.value) {
      e.preventDefault()
      postButton.value?.focus()
    }
  } else if (e.key.toLowerCase() === 'r' && !e.ctrlKey && !e.altKey && !e.metaKey) {
    // shortcutManager drops every single-character key while an input is focused, and
    // this page parks the caret in a payment box the moment a bill is selected — so its
    // registered 'R' never fired. Handled here for exactly the focused-input case; with
    // no input focused the manager still owns it, and acting again would double-toggle.
    const t = e.target
    const inInput = t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA' || t.isContentEditable)
    if (!inInput) return
    // Remarks is the one field where 'r' is real text the operator meant to type
    if (t === remarksInput.value || t.tagName === 'TEXTAREA' || t.isContentEditable) return
    e.preventDefault()
    if (hasPaymentValues.value) {
      // Silently doing nothing here is what makes the key look broken
      errorMsg.value = 'Clear the entered amounts before switching Cash/Credit.'
      return
    }
    toggleCredit()
  }
}

// ==================== WATCHERS ====================
watch(filterDate, (newVal) => {
  if (canModifyDate()) {
    postingDate.value = newVal
  }
})

watch(postingDate, (newVal) => {
  if (!canModifyDate() && newVal !== getTodayIST()) {
    postingDate.value = getTodayIST()
  }
})

// ==================== LIFECYCLE ====================
const handleSeriesClickAway = (e) => {
  if (!e.target.closest('.series-dropdown-container')) {
    showSeriesDropdown.value = false
  }
}

const handleGlobalDateFocus = () => {
  if (canModifyDate()) {
    postingDateInput.value?.focus()
  }
}

onMounted(() => {
  window.addEventListener('wb-global-date-focus', handleGlobalDateFocus)
  window.addEventListener('click', handleSeriesClickAway)
  
  initAccountsFromLocalStorage()
  getBillingSettingsCached().catch(() => {})
  // Resolve the series first, then load once: loading alongside it fetched an
  // unfiltered list that was thrown away as soon as the series arrived.
  fetchSeriesList().then(() => loadInvoices())
  window.addEventListener('keydown', handleKeydown)

  _billPanelCleanup = onBillPanelUpdate('Sales Invoice', sidebarSeries, loadInvoices, applyCashierPanelEvent)
  window.addEventListener('wb-bill-panel-update', onSelectedBillSettledElsewhere)
  loadPaytmDevices().then(startQrQueue)
  getFrappeSocket()?.on('paytm_payment_update', onPaytmSocket)
})

let _billPanelCleanup = null

onUnmounted(() => {
  window.removeEventListener('wb-global-date-focus', handleGlobalDateFocus);
  window.removeEventListener('click', handleSeriesClickAway)
  window.removeEventListener('keydown', handleKeydown)
  if (paidTickTimer) clearTimeout(paidTickTimer)
  _billPanelCleanup?.()
  window.removeEventListener('wb-bill-panel-update', onSelectedBillSettledElsewhere)
  stopPaytmPolling()
  stopPaytmQrPolling()
  if (qrQueueTimer) clearInterval(qrQueueTimer)
  bindUpiOverlay(null)
  bindCardOverlay(null)
  getFrappeSocket()?.off('paytm_payment_update', onPaytmSocket)
})

// Register shortcuts
useShortcuts(cashierpageShortcuts({
  navigateBillsUp: handleArrowUp,
  navigateBillsDown: handleArrowDown,
  navigatePanelLeft: handleArrowLeft,
  navigatePanelRight: handleArrowRight,
  handleEnter: handleEnter,
  toggleCredit: () => { if (!hasPaymentValues.value) toggleCredit() },
  submitPayment: () => processPayment(),
  goBack: () => window.history.back()
}))
</script>

<style scoped>
.custom-scrollbar::-webkit-scrollbar {
  width: 5px;
}
.custom-scrollbar::-webkit-scrollbar-track {
  background: transparent;
}
.custom-scrollbar::-webkit-scrollbar-thumb {
  background: var(--color-border);
  border-radius: 10px;
}
.custom-scrollbar::-webkit-scrollbar-thumb:hover {
  background: var(--color-surface-raised);
}

input::-webkit-outer-spin-button,
input::-webkit-inner-spin-button {
  -webkit-appearance: none;
  margin: 0;
}
input[type=number] {
  -moz-appearance: textfield;
}
input[type="date"]::-webkit-inner-spin-button,
input[type="date"]::-webkit-calendar-picker-indicator {
  display: none;
  -webkit-appearance: none;
}
input[type="date"]::-webkit-datetime-edit {
  display: flex;
  justify-content: center;
  width: 100%;
}

.fade-enter-active, .fade-leave-active {
  transition: opacity 0.3s ease;
}
.fade-enter-from, .fade-leave-to {
  opacity: 0;
}

.slide-up-enter-active, .slide-up-leave-active {
  transition: all 0.4s cubic-bezier(0.16, 1, 0.3, 1);
}
.slide-up-enter-from {
  opacity: 0;
  transform: translateY(20px) scale(0.95);
}
.slide-up-leave-to {
  opacity: 0;
  transform: translateX(40px);
}

.paid-tick-pop {
  animation: paid-tick-pop 0.45s cubic-bezier(0.34, 1.56, 0.64, 1) both;
}
.paid-tick-path {
  stroke-dasharray: 48;
  stroke-dashoffset: 48;
  animation: paid-tick-draw 0.4s ease-out 0.3s forwards;
}
@keyframes paid-tick-pop {
  from { opacity: 0; transform: scale(0.4); }
  to { opacity: 1; transform: scale(1); }
}
@keyframes paid-tick-draw {
  to { stroke-dashoffset: 0; }
}
</style>
