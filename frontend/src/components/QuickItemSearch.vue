<template>
  <div v-if="props.results.length > 0" class="fixed z-[150] w-[875px]" :style="positionStyle">
  <div class="rounded-2xl border-[5px] border-[var(--color-highlight)] bg-[var(--color-bg)] shadow-[0_35px_80px_-15px_rgba(0,0,0,0.7)] overflow-hidden">
    <div class="bg-[var(--color-surface)] px-4 py-3 border-b border-[var(--color-border)] flex justify-between items-center">
      <span class="text-[1.125rem] font-bold uppercase tracking-wider text-[var(--color-text-muted)]">Quick Search</span>
      <div class="flex items-center gap-3">
        <!-- Purchase only: narrow the list to items linked to the bill's supplier (Item Supplier) -->
        <button
          v-if="showSupplierFilter"
          type="button"
          @mousedown.prevent
          @click.stop="supplierOnly = !supplierOnly"
          :disabled="!props.supplier"
          role="switch"
          :aria-checked="supplierFilterActive"
          class="flex items-center gap-1.5 text-base font-bold text-[var(--color-text-muted)] transition-colors hover:text-[var(--color-text)] disabled:cursor-not-allowed disabled:opacity-40"
          :title="props.supplier ? (supplierFilterActive ? 'Showing only items linked to ' + props.supplier + ' (click to show all)' : 'Show only items linked to ' + props.supplier) : 'Select a supplier first'"
        >
          <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polygon points="22 3 2 3 10 12.46 10 19 14 21 14 12.46 22 3"></polygon></svg>
          Supplier Items
          <span
            class="relative h-6 w-11 shrink-0 rounded-full border transition-colors"
            :class="supplierFilterActive ? 'border-[var(--color-success)] bg-[var(--color-success)]' : 'border-[var(--color-text-muted)] bg-[var(--color-text-muted)]/40'"
          >
            <span
              class="absolute left-0.5 top-0.5 h-[18px] w-[18px] rounded-full bg-white shadow transition-transform"
              :class="supplierFilterActive ? 'translate-x-5' : 'translate-x-0'"
            ></span>
          </span>
        </button>
        <!-- Sales only: narrow the list to items the bill's customer bought before -->
        <button
          v-if="showHistoryFilter"
          type="button"
          data-testid="quick-search-history-filter"
          @mousedown.prevent
          @click.stop="historyOnly = !historyOnly"
          :disabled="!props.customer"
          role="switch"
          :aria-checked="historyFilterActive"
          class="flex items-center gap-1.5 text-base font-bold text-[var(--color-text-muted)] transition-colors hover:text-[var(--color-text)] disabled:cursor-not-allowed disabled:opacity-40"
          :title="props.customer ? (historyFilterActive ? 'Showing only items this customer bought before (click to show all)' : 'Show only items this customer bought before') : 'Select a customer first'"
        >
          <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polygon points="22 3 2 3 10 12.46 10 19 14 21 14 12.46 22 3"></polygon></svg>
          Customer History
          <span
            class="relative h-6 w-11 shrink-0 rounded-full border transition-colors"
            :class="historyFilterActive ? 'border-[var(--color-success)] bg-[var(--color-success)]' : 'border-[var(--color-text-muted)] bg-[var(--color-text-muted)]/40'"
          >
            <span
              class="absolute left-0.5 top-0.5 h-[18px] w-[18px] rounded-full bg-white shadow transition-transform"
              :class="historyFilterActive ? 'translate-x-5' : 'translate-x-0'"
            ></span>
          </span>
        </button>
        <button 
          @click.stop="handleRefresh" 
          class="p-1 rounded hover:bg-[var(--color-surface-raised)] transition-colors text-[var(--color-text-muted)] hover:text-[var(--color-primary)]"
          :class="{ 'animate-spin text-[var(--color-primary)]': syncLoading }"
          title="Refresh Items Cache"
        >
          <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8"></path><path d="M21 3v5h-5"></path><path d="M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16"></path><path d="M8 16H3v5"></path></svg>
        </button>
        <span class="text-[1.125rem] text-[var(--color-text-muted)]">{{ filteredItems.length }} items</span>
      </div>
    </div>
    
    <div 
      ref="scrollContainer" 
      class="max-h-[640px] overflow-y-auto scrollbar-none relative"
      @scroll="handleScroll"
    >
      <div v-if="supplierFilterActive && filteredItems.length === 0" class="px-4 py-6 text-center text-2xl text-[var(--color-text-muted)]">
        No items linked to {{ props.supplier }}{{ props.query.trim() ? ' match this search' : '' }}
      </div>
      <div v-if="historyFilterActive && filteredItems.length === 0" class="px-4 py-6 text-center text-2xl text-[var(--color-text-muted)]">
        {{ historyLoading ? 'Loading customer history...' : `No previously bought items${props.query.trim() ? ' match this search' : ''}` }}
      </div>
      <!-- Spacer to enable browser scrollbar -->
      <div :style="{ height: `${spacerHeight}px`, position: 'relative' }">
        <!-- Render only visible items -->
        <div :style="transformStyle">
          <div 
            v-for="itemMeta in visibleItems" 
            :key="itemMeta.item.item_code"
            class="quick-search-item px-4 cursor-pointer border-b border-[var(--color-border)] last:border-0 transition-all h-[80px] box-border flex flex-col justify-center overflow-hidden"
            :class="selectedIndex === itemMeta.globalIndex ? 'bg-[var(--color-focus)] border-l-4 border-l-[var(--color-focus)] font-bold' : 'hover:bg-[var(--color-surface-raised)]/40'"
            :aria-disabled="isAlreadyAdded(itemMeta.item)"
            @click="selectItem(itemMeta.item)"
          >
            <div class="flex justify-between items-center gap-4">
              <div class="min-w-0 flex-1 flex items-center gap-3">
                <div v-if="itemMeta.item.has_history" class="h-3 w-3 shrink-0 rounded-full animate-pulse bg-[var(--color-highlight)]" title="Previously sold to this customer"></div>
                <div class="min-w-0 flex-1">
                  <div class="flex min-w-0 items-center gap-2">
                    <div class="min-w-0 truncate text-3xl font-normal" :class="selectedIndex === itemMeta.globalIndex ? '!text-[var(--color-text-on-focus)]' : 'text-[var(--color-text)]'">{{ itemMeta.item.item_name }}</div>
                    <span
                      v-if="Number(itemMeta.item.has_batch_no)"
                      class="shrink-0 whitespace-nowrap rounded-full px-2 py-0.5 text-base font-bold"
                      :class="selectedIndex === itemMeta.globalIndex
                        ? 'bg-[var(--color-text-on-focus)]/20 text-[var(--color-text-on-focus)]'
                        : 'bg-[var(--color-info)]/15 text-[var(--color-info)]'"
                      title="Batch-tracked item: pick a batch for this line"
                    >Batch</span>
                    <span v-if="isAlreadyAdded(itemMeta.item)" class="shrink-0 whitespace-nowrap rounded-full bg-green-100 px-2 py-0.5 text-base font-bold text-green-800">Already added</span>
                    <span
                      v-if="itemOffers(itemMeta.item).length"
                      class="min-w-0 max-w-[45%] shrink truncate whitespace-nowrap rounded-full px-2 py-0.5 text-base font-bold"
                      :class="selectedIndex === itemMeta.globalIndex
                        ? 'bg-[var(--color-text-on-focus)]/20 text-[var(--color-text-on-focus)]'
                        : 'bg-[var(--color-success)]/15 text-[var(--color-success)]'"
                      :title="itemOffers(itemMeta.item).map(o => `${o.name}: ${o.label}`).join('\n')"
                    >🏷️ {{ itemOffers(itemMeta.item).map(o => o.label).join(' | ') }}</span>
                  </div>
                  <div class="text-2xl font-mono flex flex-wrap items-center gap-x-2 gap-y-0.5" :class="selectedIndex === itemMeta.globalIndex ? '!text-[var(--color-text-on-focus)]' : 'text-[var(--color-warning)]/80'">
                    <span>{{ itemMeta.item.item_code }}</span>
                    <span v-if="itemMeta.item.hsn_sac" class="text-2xl opacity-70">· HSN: {{ itemMeta.item.hsn_sac }}</span>
                    <span v-if="itemMeta.item.suppliers && itemMeta.item.suppliers.length" class="text-2xl opacity-70 truncate max-w-[320px]" :title="itemMeta.item.suppliers.map(s => typeof s === 'string' ? s : s.supplier).join(', ')">· Supp: {{ itemMeta.item.suppliers.map(s => typeof s === 'string' ? s : s.supplier).join(', ') }}</span>
                  </div>
                </div>
              </div>
              <div class="flex flex-col items-end shrink-0">
                <div class="text-[1.75rem] font-mono font-bold" :class="selectedIndex === itemMeta.globalIndex ? '!text-[var(--color-text-on-focus)]' : 'text-[var(--color-warning)]'">{{ formatPrice(getItemPrice(itemMeta.item)) }}</div>
                <div 
                  class="text-2xl font-bold"
                  :class="selectedIndex === itemMeta.globalIndex ? '!text-[var(--color-text-on-focus)]' : (itemMeta.item.stock > 20 ? 'text-[var(--color-success)]' : itemMeta.item.stock > 0 ? 'text-[var(--color-warning)]' : 'text-[var(--color-danger)]')"
                >
                  {{ formatQty(itemMeta.item.stock) }} {{ itemMeta.item.uom }}
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>

  <!-- Description window: floats beside the list while the selected item has a
       description; pointer-events-none so it never blocks keyboard or clicks -->
  <div
    v-if="selectedDescription"
    class="pointer-events-none absolute left-full top-0 ml-4 w-[min(28rem,calc(50vw-460px))] min-w-[16rem] max-h-[640px] overflow-hidden rounded-2xl border-[3px] border-[var(--color-info)] bg-[var(--color-surface)] shadow-[0_35px_80px_-15px_rgba(0,0,0,0.7)]"
  >
    <div class="truncate border-b border-[var(--color-border)] bg-[var(--color-info)]/15 px-4 py-2 text-base font-bold uppercase tracking-wider text-[var(--color-info)]">
      Description · {{ selectedItem?.item_name }}
    </div>
    <div class="whitespace-pre-line break-words px-4 py-3 text-2xl leading-snug text-[var(--color-text)]">{{ selectedDescription }}</div>
  </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, onUnmounted, nextTick } from 'vue'
import { useItemCache } from '../services/itemCache'
import { useCustomerHistory } from '../composables/useCustomerHistory'
import { isRuleLive, ruleCoversItem, ruleMatchesPriceList, offerLabel } from '../composables/useDiscountRules.js'
import { rankBoughtItemsFirst } from '../utils/quickSearchRank.js'
import { fmtQty as formatQty } from '../utils/qty.js'

const props = defineProps({
  results: { type: Array, default: () => [] },
  query: { type: String, default: '' },
  excludedItemCodes: { type: Array, default: () => [] },
  showExcludedItems: { type: Boolean, default: false },
  priceList: { type: String, default: '' },
  searchType: { type: String, default: 'Sales' },
  warehouse: { type: String, default: '' },
  anchorEl: { type: Object, default: null }, // Optional: to position relative to
  lastItemCode: { type: String, default: '' }, // The item code of the last entered item
  boughtFirst: { type: Boolean, default: false }, // Matches the customer bought before come first
  supplier: { type: String, default: null }, // Passed only by Purchase Invoice: shows the "Supplier Items" filter ('' = none picked yet)
  supplierDefault: { type: Boolean, default: true }, // Whether "Supplier Items" is on when a search opens
  customer: { type: String, default: null }, // Passed only by Sales Invoice: shows the "Customer History" filter ('' = none picked yet)
  historyDefault: { type: Boolean, default: false } // Whether "Customer History" is on when a search opens
})

const emit = defineEmits(['select', 'close', 'refresh'])

const { items: allItems, refreshItemCache, syncLoading, discountRules } = useItemCache()
const { hasHistory, customerSalesHistory, currentCustomerForHistory, historyLoading, fetchCustomerSalesHistory } = useCustomerHistory()

async function handleRefresh() {
  if (syncLoading.value) return
  await refreshItemCache(props.searchType, props.priceList, props.warehouse)
  emit('refresh')
}

const selectedIndex = ref(0)
const scrollContainer = ref(null)

// Keep sortedAllItems pointing directly to allItems since they are cached sorted
const sortedAllItems = computed(() => allItems.value)

// Populate items with history
const allItemsWithHistory = computed(() => {
  return sortedAllItems.value.map(item => ({
    ...item,
    has_history: hasHistory(item.item_code)
  }))
})

// Precompute lowercased match fields once per item so filtering and best-match
// lookup don't each re-derive them on every keystroke.
const excludedCodes = computed(() => new Set(props.excludedItemCodes.map(code => code.trim().toLowerCase())))

function isAlreadyAdded(item) {
  return excludedCodes.value.has((item.item_code || '').trim().toLowerCase())
}

// Offers only matter when selling. Live rules for the current price list are filtered once;
// rows then only check coverage, and the virtual list renders ~20 rows at a time.
const liveOfferRules = computed(() => {
  if (props.searchType !== 'Sales') return []
  return (discountRules.value || []).filter(r => isRuleLive(r) && ruleMatchesPriceList(r, props.priceList))
})

function itemOffers(item) {
  if (!liveOfferRules.value.length) return []
  return liveOfferRules.value
    .filter(r => ruleCoversItem(r, item))
    .map(r => ({ name: r.rule_name || r.name, label: offerLabel(r, item.item_code) }))
}

function selectItem(item) {
  if (!isAlreadyAdded(item)) emit('select', item)
}

// "Supplier Items" filter: shown only where the page passes `supplier`, applies once one is picked
// Every search opens with the page's default; the header button here changes only the open search
const supplierOnly = ref(props.supplierDefault)
watch([() => props.supplierDefault, () => props.results.length > 0], () => { supplierOnly.value = props.supplierDefault })
const showSupplierFilter = computed(() => props.searchType === 'Purchase' && props.supplier !== null)
const supplierFilterActive = computed(() => showSupplierFilter.value && supplierOnly.value && !!props.supplier)

function isLinkedToSupplier(item) {
  return (item.suppliers || []).some(s => (typeof s === 'string' ? s : s.supplier) === props.supplier)
}

// "Customer History" filter: every search opens with the page's default; the header button here
// changes only the search that is open
const historyOnly = ref(props.historyDefault)
watch([() => props.historyDefault, () => props.results.length > 0], () => { historyOnly.value = props.historyDefault })
const showHistoryFilter = computed(() => props.searchType === 'Sales' && props.customer !== null)
const historyFilterActive = computed(() => showHistoryFilter.value && historyOnly.value && !!props.customer)
// The next bill can keep its customer after the history was cleared; no-op when already loaded
watch(historyFilterActive, on => { if (on) fetchCustomerSalesHistory(props.customer) })
// While a new customer's history loads, the shared history still holds the previous customer's items
const historyReady = computed(() => currentCustomerForHistory.value === props.customer)

const normalizedItems = computed(() => {
  const supplierFilter = supplierFilterActive.value
  const historyFilter = historyFilterActive.value
  if (historyFilter && !historyReady.value) return []
  return allItemsWithHistory.value
    // Template items (has_variants) are never billable, so they are always hidden.
    .filter(item => !item.has_variants && (props.showExcludedItems || !isAlreadyAdded(item)))
    .filter(item => !supplierFilter || isLinkedToSupplier(item))
    .filter(item => !historyFilter || item.has_history)
    .map(item => ({
    item,
    code: (item.item_code || '').toLowerCase(),
    name: (item.item_name || '').toLowerCase(),
    barcodes: (item.barcodes || '').toLowerCase().split(',')
  }))
})

// Narrow the list down to matches as the user types. A pure-whitespace query
// (e.g. the double-space "go to last item" shortcut) has no real terms, so it
// falls through to the full list instead of filtering to nothing.
const filteredNormalized = computed(() => {
  const terms = props.query.trim().toLowerCase().split(/\s+/).filter(Boolean)
  if (terms.length === 0) return normalizedItems.value

  const matches = normalizedItems.value.filter(n =>
    terms.every(term =>
      n.code.includes(term) ||
      n.name.includes(term) ||
      n.barcodes.some(b => b.includes(term))
    )
  )
  return props.boughtFirst ? rankBoughtItemsFirst(matches, props.query) : matches
})

const filteredItems = computed(() => filteredNormalized.value.map(n => n.item))

const selectedItem = computed(() => filteredItems.value[selectedIndex.value])
// Only real descriptions are cached (the sync drops ones that just repeat item_name)
const selectedDescription = computed(() => (selectedItem.value?.description || '').trim())

// --- Virtual Scroll variables and calculations ---
const scrollTop = ref(0)
const containerHeight = ref(640) // fallback
const itemHeight = 80 // height in pixels matching h-[80px]
const buffer = 10

function handleScroll(e) {
  scrollTop.value = e.target.scrollTop
}

const updateContainerHeight = () => {
  if (scrollContainer.value) {
    containerHeight.value = scrollContainer.value.clientHeight || 640
  }
}

const startIndex = computed(() => {
  return Math.max(0, Math.floor(scrollTop.value / itemHeight) - buffer)
})

const endIndex = computed(() => {
  return Math.min(filteredItems.value.length, Math.ceil((scrollTop.value + containerHeight.value) / itemHeight) + buffer)
})

const visibleItems = computed(() => {
  return filteredItems.value.slice(startIndex.value, endIndex.value).map((item, localIdx) => {
    return {
      item,
      globalIndex: startIndex.value + localIdx
    }
  })
})

const spacerHeight = computed(() => {
  return filteredItems.value.length * itemHeight
})

const transformStyle = computed(() => {
  return {
    transform: `translateY(${startIndex.value * itemHeight}px)`,
    position: 'absolute',
    left: 0,
    right: 0,
    top: 0
  }
})

// Search logic inside total items
const findBestMatchIndex = (query) => {
  if (query === '  ') {
    if (props.lastItemCode) {
      const idx = filteredItems.value.findIndex(i => i.item_code === props.lastItemCode)
      if (idx !== -1) return idx
    }
    return 0
  }

  if (!query) return -1
  const cleanQuery = query.trim().toLowerCase()
  const terms = cleanQuery.split(/\s+/).filter(Boolean)
  if (terms.length === 0) return -1

  const list = filteredNormalized.value

  // 1. Exact match on item_code or barcode (highest priority)
  let bestIdx = list.findIndex(n => n.code === cleanQuery || n.barcodes.includes(cleanQuery))
  if (bestIdx !== -1) return bestIdx

  // Items bought before are ranked to the top: take the first
  if (props.boughtFirst && list[0]?.item.has_history) return 0

  // 2. Starts with query on item_code or item_name
  bestIdx = list.findIndex(n => n.code.startsWith(cleanQuery) || n.name.startsWith(cleanQuery))
  if (bestIdx !== -1) return bestIdx

  // 3. Contains all terms
  bestIdx = list.findIndex(n =>
    terms.every(term =>
      n.code.includes(term) ||
      n.name.includes(term) ||
      n.barcodes.some(b => b.includes(term))
    )
  )
  return bestIdx
}

function scrollToIndex(idx) {
  nextTick(() => {
    const container = scrollContainer.value
    if (!container) return
    const targetScrollTop = idx * itemHeight - (container.clientHeight / 2 - itemHeight / 2)
    container.scrollTop = Math.max(0, targetScrollTop)
  })
}

// Watch props.query to filter, then find and scroll to the best match
watch(() => props.query, (newQuery) => {
  const matchedIdx = findBestMatchIndex(newQuery)
  if (matchedIdx !== -1) {
    selectedIndex.value = matchedIdx
    scrollToIndex(matchedIdx)
  } else if (selectedIndex.value >= filteredItems.value.length) {
    // Filtering just shrank the list past the previously selected row
    selectedIndex.value = 0
    scrollToIndex(0)
  }
})

// Sync initially and whenever results open/change
watch(() => props.results, async (newVal) => {
  if (newVal && newVal.length > 0) {
    selectedIndex.value = 0
    await nextTick()
    updateContainerHeight()
    const matchedIdx = findBestMatchIndex(props.query)
    if (matchedIdx !== -1) {
      selectedIndex.value = matchedIdx
      scrollToIndex(matchedIdx)
    }
  }
}, { deep: true, immediate: true })

// History can arrive after typing has begun and reorder the list: pick again, so the
// highlight never lands on a different item by position alone
watch(customerSalesHistory, () => {
  if (!props.boughtFirst || !props.results.length) return
  selectedIndex.value = Math.max(0, findBestMatchIndex(props.query))
  scrollToIndex(selectedIndex.value)
})

// Toggling a filter reshapes the list: re-pick the best match for the query
watch([supplierFilterActive, historyFilterActive], () => {
  const matchedIdx = findBestMatchIndex(props.query)
  selectedIndex.value = matchedIdx !== -1 ? matchedIdx : 0
  scrollToIndex(selectedIndex.value)
})

watch(() => props.excludedItemCodes, () => {
  selectedIndex.value = 0
  scrollToIndex(0)
})

// Keep selected item in view on keyboard navigation
watch(selectedIndex, (newIdx) => {
  const container = scrollContainer.value
  if (!container) return
  const itemTop = newIdx * itemHeight
  const itemBottom = itemTop + itemHeight
  const containerTop = container.scrollTop
  const containerBottom = containerTop + containerHeight.value

  if (itemTop < containerTop) {
    container.scrollTop = itemTop
  } else if (itemBottom > containerBottom) {
    container.scrollTop = itemBottom - containerHeight.value
  }
})

const positionStyle = computed(() => {
  return {
    top: '80px',
    left: '50%',
    transform: 'translateX(-50%)',
    maxHeight: 'calc(100vh - 100px)'
  }
})

function getItemPrice(item) {
  if (props.searchType === 'Stock') {
    return item.valuation_rate || item.price || 0
  }
  if (!props.priceList) return item.price

  // 1. Try UOM-specific price list first
  const plUomRates = item.uom_price_lists?.[props.priceList]
  if (plUomRates && plUomRates[item.uom] != null) {
    return plUomRates[item.uom]
  }

  // 2. Try generic price list for the item
  if (item.price_lists && item.price_lists.length) {
    const pl = item.price_lists.find(p => p.name === props.priceList)
    if (pl) return pl.rate
  }

  return item.price
}

// Whole quantities as-is, fractional ones to 2 decimals
function formatPrice(p) {
  return typeof p === 'number' ? p.toFixed(2) : '0.00'
}

function handleQuickSearchKeydown(e) {
  if (filteredItems.value.length === 0) return

  if (e.key === 'ArrowDown') {
    e.preventDefault()
    selectedIndex.value = (selectedIndex.value + 1) % filteredItems.value.length
  } else if (e.key === 'ArrowUp') {
    e.preventDefault()
    selectedIndex.value = (selectedIndex.value - 1 + filteredItems.value.length) % filteredItems.value.length
  } else if (e.key === 'Enter') {
    if (filteredItems.value[selectedIndex.value]) {
      e.preventDefault()
      e.stopPropagation()
      selectItem(filteredItems.value[selectedIndex.value])
    }
  } else if (e.key === 'Escape') {
    e.preventDefault()
    emit('close')
  }
}

// Exposed for the parent to call
defineExpose({
  handleQuickSearchKeydown,
  getSelectedIndex: () => selectedIndex.value,
  getSelectedValue: () => {
    const item = filteredItems.value[selectedIndex.value]
    return item && !isAlreadyAdded(item) ? item : undefined
  }
})
</script>

<style scoped>
.scrollbar-none::-webkit-scrollbar {
  display: none;
}
.scrollbar-none {
  -ms-overflow-style: none;
  scrollbar-width: none;
}
</style>
