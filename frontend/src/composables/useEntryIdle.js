import { onMounted, onUnmounted, ref } from 'vue'
import { isSubwindowActive } from '../services/shortcutManager'
import { useLayout } from './useLayout.js'

/**
 * Greyed-out start screen of the bill pages (Sales Invoice, Purchase Invoice): the page opens
 * with only the bill panel usable. Enter / Page Up (or a click on the grey area) starts the
 * series > party workflow; picking a series or opening a bill ends it.
 *
 * Pass entryIdle to Item_Invoice_Template as :entry-idle.
 *
 * @param {Function} onStart Called on Enter: open the series selector.
 */
export function useEntryIdle(onStart) {
  const { isSidebarCollapsed } = useLayout()
  const entryIdle = ref(false)
  let sidebarWasCollapsed = false

  function startEntryIdle() {
    entryIdle.value = true
    sidebarWasCollapsed = isSidebarCollapsed.value
    isSidebarCollapsed.value = false
  }

  function endEntryIdle() {
    if (!entryIdle.value) return
    entryIdle.value = false
    if (sidebarWasCollapsed) isSidebarCollapsed.value = true
  }

  // Not in the shortcut map: registering ENTER there would swallow it on the whole page. A focused
  // bill row, button or search box keeps its own Enter.
  function handleIdleEnter(e) {
    if (e.key !== 'Enter' || e.repeat || e.defaultPrevented || !entryIdle.value || isSubwindowActive()) return
    if (document.activeElement && document.activeElement !== document.body) return
    e.preventDefault()
    onStart()
  }

  // Wraps a bill shortcut so it does nothing while the entry area is greyed out
  const unlessIdle = (fn) => () => { if (!entryIdle.value) fn() }

  onMounted(() => window.addEventListener('keydown', handleIdleEnter))
  onUnmounted(() => {
    window.removeEventListener('keydown', handleIdleEnter)
    endEntryIdle()
  })

  return { entryIdle, startEntryIdle, endEntryIdle, unlessIdle }
}
