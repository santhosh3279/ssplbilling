<template>
  <Transition name="cmdline-fade">
  <div
    v-if="show"
    ref="rootRef"
    class="fixed bottom-0 left-0 right-0 z-[1000] bg-[var(--color-highlight)] border-t border-[var(--color-border)] shadow-2xl p-1 animate-in slide-in-from-bottom duration-200"
  >
    <div class="max-w-4xl mx-auto">
      <!-- History and Suggestions -->
      <div v-if="(displayedHistory.length && !query.trim()) || suggestions.length" 
           ref="scrollContainer"
           class="mb-2 max-h-[76px] overflow-y-auto bg-[var(--color-bg)] rounded border border-[var(--color-border)] flex flex-col-reverse"
      >
        <template v-if="!query.trim()">
          <div v-for="(item, i) in displayedHistory" :key="'h-'+i" 
               class="text-3xl text-[var(--color-text-muted)] font-mono px-2 border-b border-[var(--color-border)] last:border-0 cursor-pointer hover:bg-[var(--color-surface-raised)]"
               :class="{ 'bg-[var(--color-surface-raised)] !text-[var(--color-text)]': i === historyIndex }"
               @click="selectHistory(i)"
           >
            <template v-if="item.result !== undefined">
              <span class="text-[var(--color-info)]">calc:</span> {{ item.input }} = <span class="text-[var(--color-text)] font-bold">{{ item.result }}</span>
            </template>
            <template v-else>
              {{ item.input }}
            </template>
          </div>
        </template>
        <div v-for="(route, i) in suggestions" :key="'r-'+i" 
             class="text-3xl px-2 cursor-pointer hover:bg-[var(--color-surface-raised)] rounded flex justify-between items-center"
             :class="{ 'bg-[var(--color-surface-raised)]': i === activeSuggestionIndex }"
             @click="navigateTo(route)"
        >
          <span>{{ route.meta?.title || route.name }}</span>
          <span class="text-[var(--color-text-muted)] text-lg font-mono">{{ route.path }}</span>
        </div>
      </div>

      <!-- Input Line -->
      <div class="cmdline-input flex items-center gap-2">
        <div class="text-black font-mono font-bold text-3xl">></div>
        <input
          ref="inputRef"
          v-model="query"
          type="text"
          class="flex-1 bg-transparent border-none outline-none text-black font-mono text-3xl placeholder:text-black/50"
          placeholder="Calculate or search page..."
          @keydown="handleKeydown"
          @input="updateSuggestions"
        />
        <div class="flex items-center gap-2 text-black/70 text-[10px] uppercase font-bold tracking-tighter">
          <span class="px-1 py-0.5 rounded border border-[var(--color-border)] bg-[var(--color-bg)] text-[var(--color-text)]">ENTER</span>
          <span class="px-1 py-0.5 rounded border border-[var(--color-border)] bg-[var(--color-bg)] text-[var(--color-text)]">ESC</span>
        </div>
      </div>
    </div>
  </div>
  </Transition>
</template>

<script setup>
import { ref, onMounted, onUnmounted, watch, nextTick, computed } from 'vue'
import { useRouter } from 'vue-router'
import { useSubwindowWatcher } from '../services/shortcutManager'

const props = defineProps({
  show: Boolean
})
const emit = defineEmits(['close'])

const router = useRouter()
const rootRef = ref(null)
const inputRef = ref(null)
const scrollContainer = ref(null)
const query = ref('')
const history = ref(JSON.parse(localStorage.getItem('command_line_history') || '[]'))
const displayedHistory = computed(() => history.value.slice().reverse())
const suggestions = ref([])
const activeSuggestionIndex = ref(0)
const historyIndex = ref(-1)
const lastActiveElement = ref(null)

// Watch history to save to localStorage
watch(history, (newHistory) => {
  localStorage.setItem('command_line_history', JSON.stringify(newHistory))
}, { deep: true })

// Sync history across tabs
function handleStorageChange(e) {
  if (e.key === 'command_line_history') {
    history.value = JSON.parse(e.newValue || '[]')
  }
}

onMounted(() => {
  window.addEventListener('storage', handleStorageChange)
})

onUnmounted(() => {
  window.removeEventListener('storage', handleStorageChange)
})

// Block global shortcuts when command line is open
useSubwindowWatcher(computed(() => props.show), {
  'ESCAPE': () => close()
})

function scrollToBottom() {
  nextTick(() => {
    if (scrollContainer.value) {
      scrollContainer.value.scrollTop = scrollContainer.value.scrollHeight
    }
  })
}

async function close({ restoreFocus = true } = {}) {
  // The fading DOM is frozen once hidden, so render the plain history list first
  query.value = ''
  suggestions.value = []
  historyIndex.value = -1
  await nextTick()
  emit('close')
  if (restoreFocus && lastActiveElement.value && typeof lastActiveElement.value.focus === 'function') {
    nextTick(() => lastActiveElement.value.focus())
  }
}

// Close on any click outside the bar; focus goes to whatever was clicked
function handleOutsidePointer(e) {
  if (rootRef.value && !rootRef.value.contains(e.target)) {
    close({ restoreFocus: false })
  }
}

watch(() => props.show, (val) => {
  if (val) {
    lastActiveElement.value = document.activeElement
    query.value = ''
    suggestions.value = []
    historyIndex.value = -1
    scrollToBottom()
    nextTick(() => {
      inputRef.value?.focus()
    })
    window.addEventListener('keydown', blockShortcuts, true)
    window.addEventListener('pointerdown', handleOutsidePointer, true)
  } else {
    // The bar stays in the DOM while it fades, so drop focus or it would keep taking keys
    inputRef.value?.blur()
    window.removeEventListener('keydown', blockShortcuts, true)
    window.removeEventListener('pointerdown', handleOutsidePointer, true)
  }
})

// F1 closes the bar; Delete does too, but only when it has no text to delete
function isCloseKey(e) {
  if (e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return false
  if (e.key === 'F1') return true
  if (e.key !== 'Delete') return false
  const input = inputRef.value
  if (e.target !== input) return true
  return input.selectionStart === input.value.length
}

function blockShortcuts(e) {
  if (isCloseKey(e)) {
    // stopPropagation keeps the global F1 toggle from firing as well
    e.preventDefault()
    e.stopPropagation()
    // Ignore auto-repeat so a held key does not close the bar
    if (!e.repeat) close()
    return
  }

  // Allow the command line's own input to work
  if (e.target === inputRef.value) {
    // We still want to stop propagation so other global listeners don't catch these
    // But we don't preventDefault here as that would stop typing
    if (e.key === 'Escape') {
      e.preventDefault()
      e.stopPropagation()
      close()
    }
    // Let Enter, Arrows, etc. bubble up to our local handleKeydown
    return
  }

  // Block everything else
  const isDevTools = e.key === 'F12'
  const isReload = (e.ctrlKey || e.metaKey) && (e.key === 'r' || e.key === 'R')
  
  if (!isDevTools && !isReload) {
    e.preventDefault()
    e.stopPropagation()
  }

  if (e.key === 'Escape') {
    close()
  }
}

// Scroll to bottom when history grows
watch(() => history.value.length, () => {
  scrollToBottom()
})

onUnmounted(() => {
  window.removeEventListener('keydown', blockShortcuts, true)
  window.removeEventListener('pointerdown', handleOutsidePointer, true)
})

function handleKeydown(e) {
  if (e.key === 'Enter') {
    if (historyIndex.value !== -1) {
      query.value = history.value[historyIndex.value].input
      historyIndex.value = -1
      updateSuggestions()
      return
    }
    execute()
    return
  }
  if (e.key === 'ArrowDown') {
    e.preventDefault()
    if (suggestions.value.length > 0) {
      // Move down visually = decrement index (toward 0/bottom)
      activeSuggestionIndex.value = (activeSuggestionIndex.value - 1 + suggestions.value.length) % suggestions.value.length
      syncScroll()
    } else if (historyIndex.value !== -1) {
      // Move down visually = decrement index (toward 0/bottom)
      if (historyIndex.value > 0) {
        historyIndex.value--
        syncScroll()
      } else {
        historyIndex.value = -1
      }
    }
  } else if (e.key === 'ArrowUp') {
    e.preventDefault()
    if (suggestions.value.length > 0) {
      // Move up visually = increment index (toward top)
      activeSuggestionIndex.value = (activeSuggestionIndex.value + 1) % suggestions.value.length
      syncScroll()
    } else if (displayedHistory.value.length > 0) {
      // Move up visually = increment index (starting at 0/bottom)
      if (historyIndex.value === -1) {
        historyIndex.value = 0
      } else if (historyIndex.value < displayedHistory.value.length - 1) {
        historyIndex.value++
      }
      syncScroll()
    }
  }
}

function syncScroll() {
  nextTick(() => {
    if (scrollContainer.value) {
      let el
      if (suggestions.value.length > 0) {
        // When searching (query is not empty), history is hidden and not in DOM
        const hasHistoryInDOM = !query.value.trim() && history.value.length > 0
        const suggestionElIndex = (hasHistoryInDOM ? history.value.length : 0) + activeSuggestionIndex.value
        el = scrollContainer.value.children[suggestionElIndex]
      } else if (historyIndex.value !== -1) {
        el = scrollContainer.value.children[historyIndex.value]
      }
      
      if (el) {
        el.scrollIntoView({ block: 'nearest' })
      }
    }
  })
}

function selectHistory(index) {
  query.value = history.value[index].input
  historyIndex.value = -1
  updateSuggestions()
  inputRef.value?.focus()
}

function updateSuggestions() {
  // Replace double space with %
  if (query.value.includes('  ')) {
    query.value = query.value.replace('  ', '%')
  }

  // Reset history index if user types something manually
  const isFromHistory = historyIndex.value !== -1 && displayedHistory.value[historyIndex.value]?.input === query.value
  if (!isFromHistory) {
    historyIndex.value = -1
  }

  if (!query.value.trim()) {
    suggestions.value = []
    return
  }

  // If it looks like a math expression, don't show route suggestions as prominently or filter them
  const isMath = /^[\d\s+\-*\/%().]+$/.test(query.value)
  if (isMath) {
    suggestions.value = []
    return
  }

  const q = query.value.toLowerCase()
  suggestions.value = router.getRoutes().filter(r => {
    // Only suggest routes with titles and not the current one
    if (!r.meta?.title) return false
    return r.meta.title.toLowerCase().includes(q) || r.name?.toLowerCase().includes(q) || r.path.toLowerCase().includes(q)
  }).slice(0, 5)
  
  activeSuggestionIndex.value = 0
}

function execute() {
  const q = query.value.trim()
  if (!q) return

  // Try math evaluation
  try {
    // Simple math check to avoid security issues with eval (though this is local)
    if (/^[\d\s+\-*\/%().]+$/.test(q)) {
      // Handle billing-style percentages (e.g., 100 + 5% -> 100 * (1 + 5/100))
      // 1. Handle addition: x + y% -> x * (1 + y/100)
      let mathExpr = q.replace(/(\d+(?:\.\d+)?)\s*\+\s*(\d+(?:\.\d+)?)%/g, '($1 * (1 + $2/100))')
      // 2. Handle subtraction: x - y% -> x * (1 - y/100)
      mathExpr = mathExpr.replace(/(\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)%/g, '($1 * (1 - $2/100))')
      // 3. Handle standard percentage (e.g., 50% -> 50/100) for cases like 1000 * 5%
      mathExpr = mathExpr.replace(/(\d+(?:\.\d+)?)%/g, '($1/100)')
      
      // eslint-disable-next-line no-eval
      const result = eval(mathExpr)
      history.value.push({ input: q, result: Number(result.toFixed(8)) })
      if (history.value.length > 20) history.value.shift()
      query.value = ''
      historyIndex.value = -1
      return
    }
  } catch (err) {
    // Not a math expression or invalid math
  }

  // If suggestions exist, navigate to the active one
  if (suggestions.value.length > 0) {
    navigateTo(suggestions.value[activeSuggestionIndex.value])
    return
  }

  // Fallback: try to find a route that matches exactly
  const exactMatch = router.getRoutes().find(r => 
    r.meta?.title?.toLowerCase() === q.toLowerCase() || 
    r.name?.toLowerCase() === q.toLowerCase()
  )
  if (exactMatch) {
    navigateTo(exactMatch)
    return
  }

  // Fallback: record as plain text in history
  history.value.push({ input: q })
  if (history.value.length > 20) history.value.shift()
  query.value = ''
  historyIndex.value = -1
}

function navigateTo(route) {
  router.push(route.path)
  close()
}
</script>

<style scoped>
@keyframes slide-in-from-bottom {
  from { transform: translateY(100%); }
  to { transform: translateY(0); }
}
.animate-in {
  animation-fill-mode: both;
}

/* Fade out over 3s on close, showing only the history; clicks pass through to the page meanwhile */
.cmdline-fade-leave-active {
  animation: none;
  background: transparent;
  border-color: transparent;
  box-shadow: none;
  transition: opacity 3s linear;
  pointer-events: none;
}
/* visibility, not display, so the history does not jump down */
.cmdline-fade-leave-active .cmdline-input {
  visibility: hidden;
}
.cmdline-fade-leave-to {
  opacity: 0;
}

/* Custom Scrollbar for History */
.overflow-y-auto::-webkit-scrollbar {
  width: 6px;
}
.overflow-y-auto::-webkit-scrollbar-track {
  background: var(--color-bg);
}
.overflow-y-auto::-webkit-scrollbar-thumb {
  background: var(--color-border);
  border-radius: 10px;
}
.overflow-y-auto::-webkit-scrollbar-thumb:hover {
  background: var(--color-text-muted);
}
</style>
