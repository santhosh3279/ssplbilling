import { ref, computed } from 'vue'
import { frappeGet } from '../api.js'
import { lookupItemInCache } from '../services/itemCache.js'

/**
 * Composable to manage customer sales history for a specific window/session.
 * Unlike itemCache, this does not use a global singleton so it can be cleared independently.
 */
// Global state for sharing across components
const customerSalesHistory = ref([])
const currentCustomerForHistory = ref(null)
const supplierPurchaseHistory = ref([])
const currentSupplierForHistory = ref(null)
const historyLoading = ref(false)
// Only the newest request may fill the supplier lists: a slow answer for an earlier supplier or
// item must not replace the current one
let supplierHistoryReq = 0
let otherSuppliersReq = 0

// Computed sets of item codes for O(1) checks in loops (like quick search)
const customerHistoryItemCodes = computed(() => {
  const set = new Set()
  for (const h of customerSalesHistory.value) {
    if (h.item_code) set.add(h.item_code)
  }
  return set
})

// History rows grouped by item code, in fetch order. Lookups used to filter the whole
// history (up to 15k rows) per item, and item lists call them for every visible row.
const customerHistoryByItem = computed(() => {
  const map = new Map()
  for (const h of customerSalesHistory.value) {
    if (!h.item_code) continue
    let rows = map.get(h.item_code)
    if (!rows) map.set(h.item_code, (rows = []))
    rows.push(h)
  }
  return map
})

const supplierHistoryItemCodes = computed(() => {
  const set = new Set()
  for (const h of supplierPurchaseHistory.value) {
    if (h.item_code) set.add(h.item_code)
  }
  return set
})

const otherSuppliersItemHistory = ref([])
const otherSuppliersHistoryLoading = ref(false)

const itemStock = ref([])
const stockLoading = ref(false)
const stockCache = new Map()

const itemPrices = ref([])
const pricesLoading = ref(false)
const pricesCache = new Map()

export function useCustomerHistory() {

  /**
   * Fetch and cache previous sales history for a customer.
   */
  async function fetchCustomerSalesHistory(customer) {
    if (!customer) {
      clearHistory()
      return
    }

    if (currentCustomerForHistory.value === customer) return

    historyLoading.value = true
    const company = localStorage.getItem('wb-company') || ''
    try {
      const data = await frappeGet('ssplbilling.api.itemsearch_api.get_customer_sales_history', {
        customer: customer,
        company: company
      })
      customerSalesHistory.value = data || []
      currentCustomerForHistory.value = customer
    } catch (e) {
      console.warn('[customerHistory] History fetch failed:', e.message)
      customerSalesHistory.value = []
    } finally {
      historyLoading.value = false
    }
  }

  async function fetchSupplierPurchaseHistory(supplier) {
    if (!supplier) {
      clearHistory()
      return
    }

    const req = ++supplierHistoryReq
    if (currentSupplierForHistory.value === supplier) {
      historyLoading.value = false
      return
    }

    // Never show the previous supplier's history under this one while it loads
    supplierPurchaseHistory.value = []
    currentSupplierForHistory.value = null
    historyLoading.value = true
    try {
      const data = await frappeGet('ssplbilling.api.itemsearch_api.get_supplier_purchase_history', {
        supplier: supplier
      })
      if (req !== supplierHistoryReq) return
      supplierPurchaseHistory.value = data || []
      currentSupplierForHistory.value = supplier
    } catch (e) {
      console.warn('[customerHistory] Supplier history fetch failed:', e.message)
      if (req === supplierHistoryReq) supplierPurchaseHistory.value = []
    } finally {
      if (req === supplierHistoryReq) historyLoading.value = false
    }
  }

  /**
   * Fetch warehouse-wise stock levels for a specific item.
   */
  async function fetchItemStock(itemCode) {
    if (!itemCode) return

    // Try local cache lookup first
    const cachedItem = lookupItemInCache(itemCode)
    if (cachedItem) {
      itemStock.value = cachedItem.warehouse_stock || []
      return
    }

    if (stockCache.has(itemCode)) {
      itemStock.value = stockCache.get(itemCode)
      return
    }

    stockLoading.value = true
    try {
      const data = await frappeGet('ssplbilling.api.stock_api.get_warehouse_stock', {
        item_code: itemCode
      })
      const results = data || []
      stockCache.set(itemCode, results)
      itemStock.value = results
    } catch (e) {
      console.warn('[customerHistory] Stock fetch failed:', e.message)
      itemStock.value = []
    } finally {
      stockLoading.value = false
    }
  }

  /**
   * Fetch available price lists and rates for a specific item.
   */
  async function fetchItemPrices(itemCode) {
    if (!itemCode) return

    // Try local cache lookup first
    const cachedItem = lookupItemInCache(itemCode)
    if (cachedItem) {
      let localLists = []
      try {
        localLists = JSON.parse(localStorage.getItem('wb-pricelist') || '[]')
      } catch {}
      
      if (!localLists.length) {
        localLists = (cachedItem.price_lists || []).map(pl => pl.name)
      }

      const results = localLists.map(plName => {
        const plRecord = (cachedItem.price_lists || []).find(p => p.name === plName)
        let rate = plRecord ? plRecord.rate : 0.0
        
        if (rate === 0.0 && cachedItem.uom_price_lists?.[plName]) {
          const uomMap = cachedItem.uom_price_lists[plName]
          const stdUom = cachedItem.uom || ''
          if (stdUom && uomMap[stdUom] !== undefined) {
            rate = uomMap[stdUom]
          } else {
            const values = Object.values(uomMap)
            if (values.length > 0) {
              rate = values[0]
            }
          }
        }

        const isBuyingName = plName.toLowerCase().includes('buying')
        const buying = plRecord && plRecord.buying !== undefined ? (plRecord.buying ? 1 : 0) : (isBuyingName ? 1 : 0)
        const selling = plRecord && plRecord.selling !== undefined ? (plRecord.selling ? 1 : 0) : (isBuyingName ? 0 : 1)
        
        return {
          price_list: plName,
          price: rate,
          rate: rate,
          buying: buying,
          selling: selling,
          uom_rates: (cachedItem.uom_price_lists || {})[plName] || {}
        }
      })
      
      itemPrices.value = results
      return
    }

    if (pricesCache.has(itemCode)) {
      itemPrices.value = pricesCache.get(itemCode)
      return
    }

    pricesLoading.value = true
    try {
      const res = await frappeGet('ssplbilling.api.pricelist_api.get_item_prices', {
        item_code: itemCode
      })
      const results = res?.prices || []
      pricesCache.set(itemCode, results)
      itemPrices.value = results
    } catch (e) {
      console.warn('[customerHistory] Prices fetch failed:', e.message)
      itemPrices.value = []
    } finally {
      pricesLoading.value = false
    }
  }

  function hasHistory(itemCode) {
    if (!itemCode) return false
    return customerHistoryItemCodes.value.has(itemCode)
  }

  /**
   * Get the history for a specific item from the cache.
   */
  function getItemHistoryFromCache(itemCode) {
    if (!itemCode) return []
    const company = localStorage.getItem('wb-company') || ''
    const rows = customerHistoryByItem.value.get(itemCode) || []
    return rows.filter(h => !company || h.company === company)
  }

  /** Total qty this customer bought of an item (current company). */
  function getItemHistoryQty(itemCode) {
    return getItemHistoryFromCache(itemCode).reduce((s, h) => s + h.qty, 0)
  }

  function hasSupplierHistory(itemCode) {
    if (!itemCode) return false
    return supplierHistoryItemCodes.value.has(itemCode)
  }

  function getSupplierItemHistoryFromCache(itemCode) {
    if (!itemCode) return []
    return supplierPurchaseHistory.value.filter(h => h.item_code === itemCode)
  }

  async function fetchOtherSuppliersItemHistory(itemCode, currentSupplier) {
    const req = ++otherSuppliersReq
    if (!itemCode) {
      otherSuppliersItemHistory.value = []
      otherSuppliersHistoryLoading.value = false
      return
    }
    otherSuppliersHistoryLoading.value = true
    try {
      const data = await frappeGet('ssplbilling.api.itemsearch_api.get_item_purchase_history', {
        item_code: itemCode,
        current_supplier: currentSupplier || ''
      })
      if (req === otherSuppliersReq) otherSuppliersItemHistory.value = data || []
    } catch (e) {
      console.warn('[customerHistory] Other suppliers history fetch failed:', e.message)
      if (req === otherSuppliersReq) otherSuppliersItemHistory.value = []
    } finally {
      if (req === otherSuppliersReq) otherSuppliersHistoryLoading.value = false
    }
  }

  /**
   * Clear item-specific insights (stock and prices).
   * Keeps customerSalesHistory intact.
   */
  function clearItemInsights() {
    otherSuppliersReq++
    otherSuppliersItemHistory.value = []
    otherSuppliersHistoryLoading.value = false
    itemStock.value = []
    stockLoading.value = false
    itemPrices.value = []
    pricesLoading.value = false
    stockCache.clear()
    pricesCache.clear()
  }

  /**
   * Clear all history details.
   */
  function clearHistory() {
    customerSalesHistory.value = []
    currentCustomerForHistory.value = null
    supplierHistoryReq++
    supplierPurchaseHistory.value = []
    currentSupplierForHistory.value = null
    historyLoading.value = false
    clearItemInsights()
  }

  return {
    customerSalesHistory,
    currentCustomerForHistory,
    supplierPurchaseHistory,
    currentSupplierForHistory,
    historyLoading,
    fetchCustomerSalesHistory,
    fetchSupplierPurchaseHistory,
    hasHistory,
    getItemHistoryFromCache,
    getItemHistoryQty,
    hasSupplierHistory,
    getSupplierItemHistoryFromCache,
    clearHistory,
    clearItemInsights,
    // Stock levels
    itemStock,
    stockLoading,
    fetchItemStock,
    // Price lists
    itemPrices,
    pricesLoading,
    fetchItemPrices,
    // Other suppliers history
    otherSuppliersItemHistory,
    otherSuppliersHistoryLoading,
    fetchOtherSuppliersItemHistory
  }
}
