import { ref, watch, onMounted, onUnmounted } from 'vue'
import { frappePost } from '../api.js'

/**
 * Items whose purchase rate changed after their selling prices were last updated.
 * `codes` is a ref / computed with the item codes on the bill.
 * Returns outdatedPrices: { item_code: { direction: 'up' | 'down', date } }.
 */
export function useOutdatedPrices(codes) {
  const outdatedPrices = ref({})
  let checked = new Set()
  let timer = null
  let requestId = 0

  async function check() {
    const missing = codes.value.filter(code => !checked.has(code))
    if (!missing.length) return
    missing.forEach(code => checked.add(code))
    const request = requestId
    try {
      const found = await frappePost('ssplbilling.api.pricelist_api.get_outdated_selling_prices', {
        item_codes: JSON.stringify(missing),
        company: localStorage.getItem('wb-company') || '',
      })
      if (request !== requestId) return
      const next = { ...outdatedPrices.value }
      for (const code of missing) {
        if (found?.[code]) next[code] = found[code]
        else delete next[code]
      }
      outdatedPrices.value = next
    } catch (e) {
      // Only a hint: billing goes on without it, and the next change on the bill tries again
      if (request === requestId) missing.forEach(code => checked.delete(code))
      console.warn('[outdatedPrices] Check failed:', e.message)
    }
  }

  function schedule(delay) {
    clearTimeout(timer)
    timer = setTimeout(check, delay)
  }

  /** Check every item on the bill again; current highlights stay until the answer arrives. */
  function recheckOutdatedPrices() {
    requestId++
    checked = new Set()
    schedule(1000)
  }

  watch(() => codes.value.join('\n'), (joined) => {
    // A cleared bill forgets its answers, so the next bill sees purchases made meanwhile
    if (!joined) {
      requestId++
      checked = new Set()
      outdatedPrices.value = {}
    }
    schedule(200)
  }, { immediate: true })

  // Fired for every price / stock change: only worth a check while something is highlighted
  const onItemCacheUpdated = () => {
    if (Object.keys(outdatedPrices.value).length) recheckOutdatedPrices()
  }
  onMounted(() => window.addEventListener('wb-item-cache-updated', onItemCacheUpdated))
  onUnmounted(() => {
    requestId++
    clearTimeout(timer)
    window.removeEventListener('wb-item-cache-updated', onItemCacheUpdated)
  })

  return { outdatedPrices, recheckOutdatedPrices }
}
