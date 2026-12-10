<template>
  <div>
    <!-- CUSTOMER SEARCH MODAL -->
    <CustomerSearchModal
      ref="custSearchModalRef"
      :show="showCustomerSearchModal"
      :initial-type="searchType"
      :allowed-types="['Account', 'Customer', 'Supplier', 'Employee']"
      @close="showCustomerSearchModal = false"
      @select="pickCust"
    />

    <!-- ITEM SEARCH MODAL -->
    <ItemSearch
      ref="itemSearchModalRef"
      :show="showItemSearchModal"
      search-type="Sales"
      :price-list="defaultPriceList"
      :warehouse="defaultWarehouse"
      :initial-query="itemSearchInitialQuery"
      @close="showItemSearchModal = false"
      @select="pickItem"
    />

    <!-- CUSTOMER LEDGER SUB-WINDOW -->
    <component
      :is="GeneralLedger"
      v-if="showLedgerWindow"
      :is-sub-window="true"
      :ledger-name="ledgerCustomerName"
      :ledger-type="ledgerType"
      :ledger-label="ledgerLabel"
      :initial-from-date="ledgerFromDate"
      :initial-to-date="ledgerToDate"
      @close="closeLedgerAndReturnToSearch"
    />

    <!-- STOCK LEDGER SUB-WINDOW -->
    <component
      :is="StockLedger"
      v-if="showStockLedgerWindow"
      :is-sub-window="true"
      :item-code="stockLedgerItemCode"
      :initial-from-date="stockLedgerFromDate"
      :initial-to-date="stockLedgerToDate"
      @close="closeStockLedgerAndReturnToSearch"
    />

    <!-- OUTSTANDING BILLS MODAL -->
    <OutstandingBillsModal
      v-if="showOutstandingBillsModal"
      :party="outstandingParty"
      :party-type="outstandingPartyType"
      :entered-amount="0"
      @close="showOutstandingBillsModal = false"
    />

    <!-- GST VALIDATOR MODAL -->
    <div v-if="showGstValidator" class="fixed inset-0 z-[100] flex items-center justify-center bg-black/60 backdrop-blur-sm">
      <GstValidator @close="showGstValidator = false" />
    </div>
  </div>
</template>

<script setup>
import { ref, shallowRef, h, onMounted, onUnmounted, nextTick, computed, defineAsyncComponent } from 'vue'
import CustomerSearchModal from './CustomerSearchModal.vue'
import ItemSearch from './ItemSearch.vue'
// Sub-windows load on first open so their page graphs stay out of the boot bundle.
// Until the chunk arrives, a loading overlay shows so the window never seems to vanish.
const OVERLAY_CLASS = 'fixed inset-0 z-[60] flex items-center justify-center bg-black/60 backdrop-blur-sm'
const BOX_CLASS = 'flex items-center gap-3 rounded-xl border border-[var(--color-border)] bg-[var(--color-bg)] px-8 py-6 text-xl font-semibold text-[var(--color-text)] shadow-2xl'
const BUTTON_CLASS = 'rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] px-4 py-2 text-lg font-semibold text-[var(--color-text)] hover:bg-[var(--color-surface-raised)]'

const SubWindowLoading = (label) => () => h('div', { class: OVERLAY_CLASS }, [
  h('div', { class: BOX_CLASS }, [
    h('span', { class: 'inline-block h-7 w-7 animate-spin rounded-full border-2 border-[var(--color-highlight)] border-t-transparent' }),
    `Opening ${label}…`,
  ]),
])

// Shown when the chunk cannot be loaded (network failure or timeout) instead of an endless spinner.
// The async wrapper passes the sub-window's own props/listeners through, so emitting close reaches @close.
const SubWindowError = (label, retry) => ({
  inheritAttrs: false,
  emits: ['close'],
  setup(_, { emit }) {
    // Focus sits inside the overlay so overlayKeyGuard passes Esc here; Enter presses Close.
    const closeButton = ref(null)
    onMounted(() => closeButton.value?.focus())
    const onKeydown = (e) => {
      if (e.key !== 'Escape') return
      e.preventDefault()
      e.stopPropagation()
      emit('close')
    }
    return () => h('div', { class: OVERLAY_CLASS, tabindex: -1, onKeydown }, [
      h('div', { class: `${BOX_CLASS} flex-col` }, [
        h('div', { class: 'text-[var(--color-danger)]' }, `Could not open ${label}`),
        h('div', { class: 'text-base font-normal text-[var(--color-text-muted)]' }, 'Check the network connection and try again. Esc closes.'),
        h('div', { class: 'mt-2 flex gap-3' }, [
          h('button', { class: BUTTON_CLASS, onClick: retry }, 'Retry'),
          h('button', { ref: closeButton, class: BUTTON_CLASS, onClick: () => emit('close') }, 'Close'),
        ]),
      ]),
    ])
  },
})

// Billing tabs outlive deploys, and each build deletes the old chunks, so a tab opened before a
// deploy gets a 404 for the sub-window chunk. Reload once to pick up the new build; the timestamp
// stops a reload loop when the failure is something a reload cannot fix.
const CHUNK_RELOAD_AT_KEY = 'wb-subwindow-chunk-reload-at'
const CHUNK_RELOAD_COOLDOWN_MS = 60000
function reloadForStaleChunk(err) {
  if (!/dynamically imported module|Importing a module script failed/i.test(String(err?.message || ''))) return false
  const last = Number(sessionStorage.getItem(CHUNK_RELOAD_AT_KEY) || 0)
  if (Date.now() - last < CHUNK_RELOAD_COOLDOWN_MS) return false
  sessionStorage.setItem(CHUNK_RELOAD_AT_KEY, String(Date.now()))
  window.location.reload()
  return true
}

// Vue caches a failed load for the component's lifetime, so Retry builds a fresh async component.
function lazySubWindow(loader, label) {
  const component = shallowRef(null)
  const build = () => {
    component.value = defineAsyncComponent({
      loader,
      loadingComponent: SubWindowLoading(label),
      errorComponent: SubWindowError(label, build),
      delay: 0,
      timeout: 20000,
      onError(err, retry, fail, attempts) {
        if (attempts <= 2) setTimeout(retry, 500 * attempts)  // network blip
        else if (!reloadForStaleChunk(err)) fail()           // a reload leaves the spinner up meanwhile
      },
    })
  }
  build()
  return component
}

const GeneralLedger = lazySubWindow(() => import('../pages/GeneralLedger.vue'), 'General Ledger')
const StockLedger = lazySubWindow(() => import('../pages/StockLedger.vue'), 'Stock Ledger')
import OutstandingBillsModal from './OutstandingBillsModal.vue'
import GstValidator from './GstValidator.vue'
import { frappeGet } from '../api.js'
import { accountBalanceChecker } from '../composables/usePermission.js'

const showCustomerSearchModal = ref(false)
const showItemSearchModal = ref(false)
const showLedgerWindow = ref(false)
const showStockLedgerWindow = ref(false)
const showOutstandingBillsModal = ref(false)
const showGstValidator = ref(false)

const custSearchModalRef = ref(null)
const itemSearchModalRef = ref(null)

const searchPurpose = ref('ledger')
const searchType = ref('All')

const ledgerCustomerName = ref('')
const ledgerType = ref('Customer')
const ledgerLabel = ref('')
const ledgerFromDate = ref('')
const ledgerToDate = ref('')

const stockLedgerItemCode = ref('')
const stockLedgerFromDate = ref('')
const stockLedgerToDate = ref('')
// False when the ledger was opened from a page (e.g. Stock Status Report): closing returns to that page.
const stockLedgerReturnToSearch = ref(true)
const itemSearchInitialQuery = ref('')

const outstandingParty = ref('')
const outstandingPartyType = ref('Customer')

// Get defaults from localStorage (synced by Dashboard)
const defaultWarehouse = computed(() => localStorage.getItem('wb-warehouse') || '')
const defaultPriceList = computed(() => {
  const settings = JSON.parse(localStorage.getItem('wb-settings-v2') || '{}')?.data || {}
  const firstSeries = (settings.billing_series || [])[0]
  return firstSeries?.price_list || 'Standard Selling'
})

async function openCustomerSearch(type = 'All', purpose = 'ledger') {
  searchType.value = type
  searchPurpose.value = purpose
  showCustomerSearchModal.value = true
  
  nextTick(() => {
    custSearchModalRef.value?.closeSubForm()
    custSearchModalRef.value?.focus()
  })
}

async function openItemSearch(itemCode = '') {
  itemSearchInitialQuery.value = itemCode
  showItemSearchModal.value = true
  nextTick(() => {
    itemSearchModalRef.value?.closeSubForm()
    itemSearchModalRef.value?.focus()
  })
}

async function pickCust(item, dates) {
  showCustomerSearchModal.value = false
  if (searchPurpose.value === 'outstanding') {
    try {
      const res = await frappeGet('ssplbilling.api.outstanding_api.get_party_outstanding', {
        party_type: item.type || 'Customer',
        party: item.name,
      })
      
      const hasInvoices = (res.invoices || []).length > 0
      const hasPayments = (res.payment_entries || []).length > 0
      const hasJournals = (res.journal_entries || []).length > 0
      
      if (hasInvoices || hasPayments || hasJournals) {
        outstandingParty.value = item.name
        outstandingPartyType.value = item.type || 'Customer'
        showOutstandingBillsModal.value = true
      }
    } catch (e) {
      console.error('GlobalModals: Failed to fetch outstanding items:', e)
    }
    return
  }
  // Account ledgers hidden by "Show Balance for Account Ledgers" (Dashboard Tile Access)
  if (!accountBalanceChecker()(item)) return
  ledgerCustomerName.value = item.name
  ledgerType.value = item.type || 'Customer'
  ledgerLabel.value = item.label || ''
  if (dates) {
    ledgerFromDate.value = dates.from
    ledgerToDate.value = dates.to
  } else {
    ledgerFromDate.value = ''
    ledgerToDate.value = ''
  }
  showLedgerWindow.value = true
}

function closeLedgerAndReturnToSearch() {
  showLedgerWindow.value = false
  openCustomerSearch(searchType.value, searchPurpose.value)
}

function pickItem(item, dates) {
  showItemSearchModal.value = false
  stockLedgerItemCode.value = item.item_code
  if (dates) {
    stockLedgerFromDate.value = dates.from
    stockLedgerToDate.value = dates.to
  } else {
    stockLedgerFromDate.value = ''
    stockLedgerToDate.value = ''
  }
  stockLedgerReturnToSearch.value = true
  showStockLedgerWindow.value = true
}

function closeStockLedgerAndReturnToSearch() {
  showStockLedgerWindow.value = false
  if (stockLedgerReturnToSearch.value) openItemSearch(stockLedgerItemCode.value)
}

function handleGlobalLedgerSearch(e) {
  const purpose = e?.detail?.purpose || 'ledger'
  openCustomerSearch('All', purpose)
}

function handleGlobalItemSearch() {
  openItemSearch()
}

function handleOpenGeneralLedger(e) {
  const { party, party_type, label, from, to } = e.detail || {}
  if (!party) return

  ledgerCustomerName.value = party
  ledgerLabel.value = label || ''
  ledgerType.value = party_type || 'Customer'
  ledgerFromDate.value = from || ''
  ledgerToDate.value = to || ''
  showLedgerWindow.value = true
}

function handleOpenStockLedger(e) {
  const { item_code, from, to, return_to_search = true } = e.detail || {}
  if (!item_code) return
  stockLedgerReturnToSearch.value = return_to_search

  stockLedgerItemCode.value = item_code
  stockLedgerFromDate.value = from || ''
  stockLedgerToDate.value = to || ''
  showStockLedgerWindow.value = true
}

function handleGlobalGeneralLedgerToggle() {
  ledgerCustomerName.value = ''
  ledgerType.value = 'Customer'
  ledgerLabel.value = ''
  ledgerFromDate.value = ''
  ledgerToDate.value = ''
  showLedgerWindow.value = !showLedgerWindow.value
}

function handleOpenGstValidator() {
  showGstValidator.value = true
}

onMounted(() => {
  window.addEventListener('wb-global-ledger-search', handleGlobalLedgerSearch)
  window.addEventListener('wb-global-item-search', handleGlobalItemSearch)
  window.addEventListener('wb-open-general-ledger', handleOpenGeneralLedger)
  window.addEventListener('wb-open-stock-ledger', handleOpenStockLedger)
  window.addEventListener('wb-global-general-ledger-toggle', handleGlobalGeneralLedgerToggle)
  window.addEventListener('wb-open-gst-validator', handleOpenGstValidator)
})

onUnmounted(() => {
  window.removeEventListener('wb-global-ledger-search', handleGlobalLedgerSearch)
  window.removeEventListener('wb-global-item-search', handleGlobalItemSearch)
  window.removeEventListener('wb-open-general-ledger', handleOpenGeneralLedger)
  window.removeEventListener('wb-open-stock-ledger', handleOpenStockLedger)
  window.removeEventListener('wb-global-general-ledger-toggle', handleGlobalGeneralLedgerToggle)
  window.removeEventListener('wb-open-gst-validator', handleOpenGstValidator)
})
</script>
