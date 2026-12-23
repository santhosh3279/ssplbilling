import { ref, watch, onMounted, onUnmounted } from 'vue'
import { frappePost } from '../api.js'

/**
 * Items whose selling prices were not updated since the purchase bill was entered, with the net rate
 * per stock UOM of the purchase before it (null when there was none).
 * `codes` and `invoice` are refs / computeds: the item codes on the bill and its name. `hasChanges`
 * tells whether any row is highlighted. Returns unpricedItems: { item_code: last rate }.
 */
export function useUnpricedItems(codes, invoice, hasChanges) {
  const unpricedItems = ref({})
  let checked = new Set()
  let timer = null
  let requestId = 0

  async function check() {
    const missing = codes.value.filter(code => !checked.has(code))
    if (!missing.length) return
    missing.forEach(code => checked.add(code))
    const request = requestId
    try {
      const found = await frappePost('ssplbilling.api.pricelist_api.get_unpriced_items', {
        item_codes: JSON.stringify(missing),
        company: localStorage.getItem('wb-company') || '',
        invoice: invoice.value || '',
      })
      if (request !== requestId) return
      const next = { ...unpricedItems.value }
      for (const code of missing) {
        if (found && code in found) next[code] = found[code]
        else delete next[code]
      }
      unpricedItems.value = next
    } catch (e) {
      // Only a hint: billing goes on without it, and the next change on the bill tries again
      if (request === requestId) missing.forEach(code => checked.delete(code))
      console.warn('[unpricedItems] Check failed:', e.message)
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
      unpricedItems.value = {}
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

  return { unpricedItems }
}
