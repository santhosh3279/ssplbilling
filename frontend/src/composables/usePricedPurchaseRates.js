import { ref, watch, onMounted, onUnmounted } from 'vue'
import { frappePost } from '../api.js'

/**
 * The purchase rate (net, per stock UOM) each item's selling prices were last set against, so a
 * bill can point out rates that moved since. Items priced since the bill was entered are left out.
 * `codes` and `invoice` are refs / computeds: the item codes on the bill and its name. `hasChanges`
 * tells whether any row is highlighted. Returns pricedRates: { item_code: rate }.
 */
export function usePricedPurchaseRates(codes, invoice, hasChanges) {
  const pricedRates = ref({})
  let checked = new Set()
  let timer = null
  let requestId = 0

  async function check() {
    const missing = codes.value.filter(code => !checked.has(code))
    if (!missing.length) return
    missing.forEach(code => checked.add(code))
    const request = requestId
    try {
      const found = await frappePost('ssplbilling.api.pricelist_api.get_priced_purchase_rates', {
        item_codes: JSON.stringify(missing),
        company: localStorage.getItem('wb-company') || '',
        invoice: invoice.value || '',
      })
      if (request !== requestId) return
      const next = { ...pricedRates.value }
      for (const code of missing) {
        if (found?.[code]) next[code] = found[code]
        else delete next[code]
      }
      pricedRates.value = next
    } catch (e) {
      // Only a hint: billing goes on without it, and the next change on the bill tries again
      if (request === requestId) missing.forEach(code => checked.delete(code))
      console.warn('[pricedPurchaseRates] Check failed:', e.message)
    }
  }

  function schedule(delay) {
    clearTimeout(timer)
    timer = setTimeout(check, delay)
  }

  function forget() {
    requestId++
    checked = new Set()
  }

  watch([() => codes.value.join('\n'), invoice], ([, name], [, oldName] = []) => {
    // Another bill has its own entry date
    if (name !== oldName) {
      forget()
      pricedRates.value = {}
    }
    schedule(200)
  }, { immediate: true })

  // Fired for every price / stock change: only worth a check while something is highlighted.
  // The highlights stay until the answer arrives.
  const onItemCacheUpdated = () => {
    if (!hasChanges()) return
    forget()
    schedule(500)
  }
  onMounted(() => window.addEventListener('wb-item-cache-updated', onItemCacheUpdated))
  onUnmounted(() => {
    forget()
    clearTimeout(timer)
    window.removeEventListener('wb-item-cache-updated', onItemCacheUpdated)
  })

  return { pricedRates }
}
