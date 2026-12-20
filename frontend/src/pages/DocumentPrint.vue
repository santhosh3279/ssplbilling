<template>
  <div class="flex flex-col bg-[var(--color-bg)] overflow-hidden" :class="embedded ? 'h-full' : 'h-screen'">
    <header class="shrink-0 flex items-center justify-between border-b border-[var(--color-border)] bg-[var(--color-surface)] px-6 py-3">
      <div class="flex items-center gap-4">
        <button
          class="rounded-lg px-3 py-1.5 text-sm font-semibold text-[var(--color-text-muted)] hover:bg-[var(--color-surface-raised)] hover:text-[var(--color-text)] transition-colors"
          @click="goBack"
        >
          {{ embedded ? '✕ Close' : '← Dashboard' }}
        </button>
        <div>
          <h1 class="text-lg font-bold text-[var(--color-text)] uppercase tracking-wider">Document Print</h1>
          <p class="text-[10px] text-[var(--color-text-muted)] uppercase tracking-widest font-medium">Upload a PDF or image and print it — nothing is saved</p>
        </div>
      </div>
      <span class="hidden sm:inline text-xs text-[var(--color-text-muted)]">
        <kbd class="rounded border border-[var(--color-border)] bg-[var(--color-surface-raised)] px-1 py-0.5 font-mono text-[var(--color-text)]">F2</kbd> Choose file
        <kbd class="ml-2 rounded border border-[var(--color-border)] bg-[var(--color-surface-raised)] px-1 py-0.5 font-mono text-[var(--color-text)]">F4</kbd> Crop
        <kbd class="ml-2 rounded border border-[var(--color-border)] bg-[var(--color-surface-raised)] px-1 py-0.5 font-mono text-[var(--color-text)]">F8</kbd> Print
        <kbd class="ml-2 rounded border border-[var(--color-border)] bg-[var(--color-surface-raised)] px-1 py-0.5 font-mono text-[var(--color-text)]">Esc</kbd> {{ cropMode ? 'Cancel crop' : (embedded ? 'Close' : 'Back') }}
      </span>
    </header>

    <main class="flex-1 overflow-hidden grid grid-cols-1 md:grid-cols-[360px_1fr] text-[var(--color-text)]">
      <!-- Controls -->
      <aside class="flex flex-col gap-4 overflow-y-auto border-b md:border-b-0 md:border-r border-[var(--color-border)] bg-[var(--color-surface)] p-4">
        <div
          class="flex cursor-pointer flex-col items-center justify-center gap-2 rounded-xl border-2 border-dashed px-4 py-8 text-center transition-colors"
          :class="dragging
            ? 'border-[var(--color-info)] bg-[var(--color-info)]/15'
            : 'border-[var(--color-border)] hover:bg-[var(--color-surface-raised)]'"
          @click="fileInput?.click()"
          @dragover.prevent="dragging = true"
          @dragleave.prevent="dragging = false"
          @drop.prevent="onDrop"
        >
          <span class="text-3xl">🖨️</span>
          <span class="text-sm font-semibold">{{ file ? file.name : 'Click or drop a file here' }}</span>
          <span class="text-xs text-[var(--color-text-muted)]">
            {{ file ? formatSize(file.size) : 'PDF, JPG, PNG, WEBP — up to 25 MB' }}
          </span>
          <input
            ref="fileInput"
            type="file"
            class="hidden"
            :accept="ACCEPT"
            @change="onPick"
          />
        </div>
        <button
          v-if="file"
          class="self-start text-xs font-semibold text-[var(--color-danger)] hover:underline"
          @click="clearFile"
        >
          Remove file
        </button>

        <div>
          <label class="mb-1 flex items-center justify-between text-[10px] uppercase tracking-wider font-bold text-[var(--color-text-muted)]">
            Printer
            <button class="normal-case tracking-normal font-semibold text-[var(--color-info)] hover:underline" @click="loadPrinters">Reload</button>
          </label>
          <select v-model="selectedPrinter" :class="inputCls" :disabled="loadingPrinters">
            <option v-if="loadingPrinters" value="">Loading printers…</option>
            <option v-else-if="!printers.length" disabled value="">No PDF printers found</option>
            <option v-for="p in printers" :key="p.name" :value="p.name">
              {{ p.printer_name || p.name }} — {{ p.status || 'Unknown' }}
            </option>
          </select>
        </div>

        <div>
          <label class="mb-1 block text-[10px] uppercase tracking-wider font-bold text-[var(--color-text-muted)]">Copies</label>
          <input v-model.number="copies" type="number" min="1" :max="MAX_COPIES" :class="inputCls" />
        </div>

        <div>
          <label class="mb-1 flex items-center justify-between text-[10px] uppercase tracking-wider font-bold text-[var(--color-text-muted)]">
            Pages
            <span class="normal-case tracking-normal font-semibold">
              <template v-if="countingPages">Counting…</template>
              <template v-else-if="totalPages">{{ totalPages }} page{{ totalPages === 1 ? '' : 's' }} in file</template>
            </span>
          </label>
          <div class="grid grid-cols-3 gap-1 rounded-lg bg-[var(--color-surface-raised)] p-1">
            <button
              v-for="m in PAGE_MODES"
              :key="m.id"
              class="rounded-md px-2 py-1.5 text-xs font-semibold transition-colors"
              :class="pageMode === m.id
                ? 'bg-[var(--color-info)] text-[var(--color-text-on-highlight)]'
                : 'text-[var(--color-text-muted)] hover:text-[var(--color-text)]'"
              @click="setPageMode(m.id)"
            >
              {{ m.label }}
            </button>
          </div>
          <div v-if="pageMode === 'single'" class="mt-2">
            <input v-model.number="pageFrom" type="number" min="1" :max="totalPages || undefined" placeholder="Page number" :class="inputCls" />
          </div>
          <div v-else-if="pageMode === 'range'" class="mt-2 flex items-center gap-2">
            <input v-model.number="pageFrom" type="number" min="1" :max="totalPages || undefined" placeholder="From" :class="inputCls" />
            <span class="text-xs text-[var(--color-text-muted)]">to</span>
            <input v-model.number="pageTo" type="number" min="1" :max="totalPages || undefined" placeholder="To" :class="inputCls" />
          </div>
          <p v-if="pageError" class="mt-1 text-xs text-[var(--color-danger)]">{{ pageError }}</p>
        </div>

        <div>
          <label class="mb-1 flex items-center justify-between text-[10px] uppercase tracking-wider font-bold text-[var(--color-text-muted)]">
            Sides
            <span v-if="singlePage" class="normal-case tracking-normal font-semibold">Only one page</span>
            <span v-else-if="sidesMode === 'both'" class="normal-case tracking-normal font-semibold">
              {{ checkingSides ? 'Checking printer…' : (printerDuplex ? 'Printer flips the paper' : 'Manual flip') }}
            </span>
          </label>
          <div class="grid grid-cols-2 gap-1 rounded-lg bg-[var(--color-surface-raised)] p-1">
            <button
              v-for="m in SIDES_MODES"
              :key="m.id"
              class="rounded-md px-2 py-1.5 text-xs font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-40"
              :class="sidesMode === m.id
                ? 'bg-[var(--color-info)] text-[var(--color-text-on-highlight)]'
                : 'text-[var(--color-text-muted)] hover:text-[var(--color-text)]'"
              :disabled="singlePage && m.id === 'both'"
              @click="sidesMode = m.id"
            >
              {{ m.label }}
            </button>
          </div>
          <template v-if="sidesMode === 'both'">
            <select v-if="printerDuplex" v-model="flipEdge" :class="inputCls" class="mt-2">
              <option value="two-sided-long-edge">Flip on long edge (book)</option>
              <option value="two-sided-short-edge">Flip on short edge (notepad)</option>
            </select>
            <div v-else class="mt-2 space-y-2 text-xs text-[var(--color-text-muted)]">
              <p>This printer prints one side only. Front pages print first; then turn the printed stack over, put it back in the tray and print the backs.</p>
              <label class="flex items-center gap-2 font-semibold text-[var(--color-text)]">
                <input v-model="reverseBack" type="checkbox" />
                Print backs in reverse order
              </label>
            </div>
          </template>
        </div>

        <div
          v-if="manualDuplex && backPending"
          class="rounded-lg bg-[var(--color-info)]/15 px-3 py-2 text-sm text-[var(--color-text)]"
        >
          <p class="font-bold">Step 2 of 2 — back sides</p>
          <p class="mt-1 text-xs">When the front pages finish, take the printed stack, turn it over and put it back in the tray. Then press <b>Print back sides</b>.</p>
          <button class="mt-1 text-xs font-semibold text-[var(--color-danger)] hover:underline" @click="backPending = false">
            Cancel two-sided printing
          </button>
        </div>

        <button
          class="rounded-lg px-4 py-3 text-sm font-bold uppercase tracking-wider transition-all active:scale-95"
          :class="canPrint
            ? 'bg-[var(--color-success)] text-[var(--color-text-on-highlight)] hover:bg-[var(--color-success)]/80'
            : 'bg-[var(--color-surface-raised)] text-[var(--color-text-muted)] cursor-not-allowed'"
          :disabled="!canPrint"
          @click="sendPrint"
        >
          {{ printLabel }}
        </button>

        <p v-if="error" class="rounded-lg bg-[var(--color-danger)]/15 px-3 py-2 text-sm text-[var(--color-danger)] whitespace-pre-wrap">{{ error }}</p>
        <p v-if="success" class="rounded-lg bg-[var(--color-success)]/15 px-3 py-2 text-sm text-[var(--color-success)]">{{ success }}</p>
      </aside>

      <!-- Preview: rendered from a local object URL, the file never leaves the browser until Print -->
      <section class="flex min-h-0 flex-col gap-2 overflow-hidden p-4">
        <div v-if="file" class="flex shrink-0 flex-wrap items-center gap-2 text-xs">
          <template v-if="!cropMode">
            <button
              class="rounded-lg bg-[var(--color-surface-raised)] px-3 py-1.5 font-semibold hover:bg-[var(--color-info)] hover:text-[var(--color-text-on-highlight)] transition-colors"
              @click="startCrop"
            >
              ✂ {{ crop ? 'Edit crop' : 'Crop' }}
            </button>
            <template v-if="crop">
              <span class="rounded-md bg-[var(--color-info)]/15 px-2 py-1 font-semibold text-[var(--color-info)]">
                Cropped to {{ cropPercent }} — applied to every printed page
              </span>
              <label class="flex items-center gap-1 font-semibold">
                <input v-model="fitCrop" type="checkbox" />
                Enlarge to fill paper
              </label>
              <button class="font-semibold text-[var(--color-danger)] hover:underline" @click="resetCrop">Remove crop</button>
            </template>
          </template>
          <template v-else>
            <span class="font-semibold text-[var(--color-text-muted)]">Drag on the page to mark the area to print.</span>
            <button
              class="rounded-lg bg-[var(--color-success)] px-3 py-1.5 font-semibold text-[var(--color-text-on-highlight)] hover:bg-[var(--color-success)]/80"
              @click="applyCrop"
            >
              Apply (Enter)
            </button>
            <button class="rounded-lg bg-[var(--color-surface-raised)] px-3 py-1.5 font-semibold" @click="cropDraft = { ...FULL_PAGE }">Full page</button>
            <button class="rounded-lg bg-[var(--color-surface-raised)] px-3 py-1.5 font-semibold" @click="cancelCrop">Cancel (Esc)</button>
          </template>
          <span v-if="showStage && isPdf && totalPages > 1" class="ml-auto flex items-center gap-1 font-semibold">
            <button class="rounded px-2 py-1 hover:bg-[var(--color-surface-raised)] disabled:opacity-40" :disabled="stagePage <= 1" @click="loadStagePage(stagePage - 1)">‹</button>
            Page {{ stagePage }} / {{ totalPages }}
            <button class="rounded px-2 py-1 hover:bg-[var(--color-surface-raised)] disabled:opacity-40" :disabled="stagePage >= totalPages" @click="loadStagePage(stagePage + 1)">›</button>
          </span>
        </div>

        <div v-if="!previewUrl" class="flex flex-1 items-center justify-center text-sm italic text-[var(--color-text-muted)]">
          Preview appears here once a file is chosen.
        </div>

        <!-- Crop stage: page image with the crop box drawn over it -->
        <div
          v-else-if="showStage"
          ref="stageWrap"
          class="flex min-h-0 flex-1 items-center justify-center overflow-hidden rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-2"
        >
          <span v-if="stageLoading" class="text-sm italic text-[var(--color-text-muted)]">Rendering page…</span>
          <div
            v-else-if="stageImage && stageSize.w"
            ref="stageBox"
            class="relative select-none overflow-hidden bg-white touch-none"
            :class="cropMode ? 'cursor-crosshair' : ''"
            :style="{ width: stageSize.w + 'px', height: stageSize.h + 'px' }"
            @pointerdown="startDrag($event, 'new')"
          >
            <img :src="stageImage" alt="Page to crop" class="pointer-events-none block h-full w-full" draggable="false" />
            <div
              v-if="shownCrop"
              class="absolute border-2 border-[var(--color-info)]"
              :class="cropMode ? 'cursor-move' : ''"
              :style="cropBoxStyle"
              @pointerdown.stop="startDrag($event, 'move')"
            >
              <template v-if="cropMode">
                <span
                  v-for="h in HANDLES"
                  :key="h.id"
                  class="absolute h-3 w-3 rounded-sm border border-white bg-[var(--color-info)]"
                  :style="h.style"
                  @pointerdown.stop="startDrag($event, h.id)"
                />
              </template>
            </div>
          </div>
        </div>

        <iframe
          v-else-if="isPdf"
          :src="previewUrl"
          class="flex-1 w-full rounded-xl border border-[var(--color-border)] bg-white"
          title="Document preview"
        />
        <div v-else class="flex flex-1 items-center justify-center overflow-auto rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-4">
          <img :src="previewUrl" alt="Document preview" class="max-h-full max-w-full object-contain" />
        </div>
      </section>
    </main>
  </div>
</template>

<script setup>
import { ref, computed, watch, nextTick, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { frappeGet } from '../api.js'
import { session } from '../session.js'

const router = useRouter()

const ACCEPT = 'application/pdf,.pdf,image/jpeg,image/png,image/webp,image/bmp,image/gif,image/tiff'
const MAX_BYTES = 25 * 1024 * 1024
const MAX_COPIES = 50
const inputCls = 'w-full rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2 text-[var(--color-text)] outline-none focus:border-[var(--color-info)]'

const fileInput = ref(null)
const file = ref(null)
const previewUrl = ref('')
const dragging = ref(false)
const printers = ref([])
const selectedPrinter = ref('')
const loadingPrinters = ref(false)
const copies = ref(1)
const printing = ref(false)
const error = ref('')
const success = ref('')
// Embedded: opened as a window over another page (WhatsApp Chat) with its file already loaded
const props = defineProps({
  embedded: { type: Boolean, default: false },
  initialFile: { type: Object, default: null },
})
const emit = defineEmits(['close'])

function goBack() {
  if (props.embedded) emit('close')
  else router.push('/')
}

const PAGE_MODES = [
  { id: 'all', label: 'All' },
  { id: 'single', label: 'One page' },
  { id: 'range', label: 'Range' },
]
const pageMode = ref('all')
const pageFrom = ref(1)
const pageTo = ref(1)
const totalPages = ref(0)
const countingPages = ref(false)

const isPdf = computed(() => !!file.value && (file.value.type === 'application/pdf' || /\.pdf$/i.test(file.value.name)))

// [from, to] to send, or null for all pages
const pageSelection = computed(() => {
  if (pageMode.value === 'single') return [Number(pageFrom.value), Number(pageFrom.value)]
  if (pageMode.value === 'range') return [Number(pageFrom.value), Number(pageTo.value)]
  return null
})
const pageError = computed(() => {
  const sel = pageSelection.value
  if (!sel) return ''
  const [from, to] = sel
  if (!Number.isInteger(from) || !Number.isInteger(to) || from < 1 || to < 1) return 'Enter page numbers of 1 or more'
  if (from > to) return 'From page must not be after To page'
  if (totalPages.value && to > totalPages.value) return `File has only ${totalPages.value} page${totalPages.value === 1 ? '' : 's'}`
  return ''
})
// Pages that will be printed (0 while the count is unknown)
const selectedCount = computed(() => {
  const sel = pageSelection.value
  return sel ? sel[1] - sel[0] + 1 : totalPages.value
})

// ── Two-sided printing ────────────────────────────────────────────────────
// Printers with a duplexer get the IPP `sides` attribute; one-sided printers use a manual
// two-pass flow: odd pages first, then the user flips the stack and the even pages print.
const SIDES_MODES = [
  { id: 'one', label: 'One side' },
  { id: 'both', label: 'Both sides' },
]
const sidesMode = ref('one')
const flipEdge = ref('two-sided-long-edge')
const printerDuplex = ref(false)
const checkingSides = ref(false)
const reverseBack = ref(localStorage.getItem('wb-document-reverse-back') === '1')
const backPending = ref(false)
// One page has no back side: Both sides is disabled and switched off
const singlePage = computed(() => selectedCount.value === 1)
const manualDuplex = computed(() => sidesMode.value === 'both' && !printerDuplex.value && !singlePage.value)

watch(singlePage, single => {
  if (single) sidesMode.value = 'one'
})

watch(reverseBack, v => {
  try { localStorage.setItem('wb-document-reverse-back', v ? '1' : '0') } catch { /* ignore */ }
})

let sidesToken = 0
async function checkPrinterSides() {
  const token = ++sidesToken
  printerDuplex.value = false
  if (!selectedPrinter.value) return
  checkingSides.value = true
  try {
    const r = await frappeGet('ssplbilling.api.document_print_api.get_printer_sides', { printer: selectedPrinter.value })
    if (token === sidesToken) printerDuplex.value = !!r?.duplex
  } catch {
    /* treat as one-sided */
  } finally {
    if (token === sidesToken) checkingSides.value = false
  }
}
watch(selectedPrinter, checkPrinterSides)

const canPrint = computed(() => !!file.value && !!selectedPrinter.value && !printing.value && !pageError.value && !cropMode.value)
const printLabel = computed(() => {
  if (printing.value) return 'Sending to printer…'
  if (manualDuplex.value) return backPending.value ? 'Print back sides (2/2)' : 'Print front sides (1/2)'
  return 'Print'
})

function setPageMode(mode) {
  pageMode.value = mode
  if (mode === 'range' && (!pageTo.value || pageTo.value < pageFrom.value)) {
    pageTo.value = totalPages.value || pageFrom.value || 1
  }
}

// ── Crop ──────────────────────────────────────────────────────────────────
// The crop is kept as fractions of the page as shown (top-left origin) and applied on the
// server to every printed page, so PDFs stay vector. PDF pages are rendered to PNG to draw on.
const FULL_PAGE = { left: 0, top: 0, right: 1, bottom: 1 }
const MIN_SIZE = 0.02
const crop = ref(null)
const cropMode = ref(false)
const cropDraft = ref(null)
const fitCrop = ref(true)
const stagePage = ref(1)
const stageImage = ref('')
const stageNatural = ref({ w: 0, h: 0 })
const stageLoading = ref(false)
const stageWrap = ref(null)
const stageBox = ref(null)
const stageArea = ref({ w: 0, h: 0 })
const pageImageCache = new Map()

const showStage = computed(() => cropMode.value || !!crop.value)
const shownCrop = computed(() => (cropMode.value ? cropDraft.value : crop.value))
const stageSize = computed(() => {
  const { w: nw, h: nh } = stageNatural.value
  const { w: aw, h: ah } = stageArea.value
  if (!nw || !nh || !aw || !ah) return { w: 0, h: 0 }
  const scale = Math.min(aw / nw, ah / nh)
  return { w: Math.floor(nw * scale), h: Math.floor(nh * scale) }
})
const cropBoxStyle = computed(() => {
  const c = shownCrop.value
  if (!c) return {}
  return {
    left: `${c.left * 100}%`,
    top: `${c.top * 100}%`,
    width: `${(c.right - c.left) * 100}%`,
    height: `${(c.bottom - c.top) * 100}%`,
    boxShadow: '0 0 0 9999px rgba(0, 0, 0, 0.55)',
  }
})
const cropPercent = computed(() => {
  const c = crop.value
  if (!c) return ''
  return `${Math.round((c.right - c.left) * 100)}% × ${Math.round((c.bottom - c.top) * 100)}% of the page`
})

const HANDLE_POS = {
  nw: { left: '-6px', top: '-6px', cursor: 'nwse-resize' },
  n: { left: 'calc(50% - 6px)', top: '-6px', cursor: 'ns-resize' },
  ne: { right: '-6px', top: '-6px', cursor: 'nesw-resize' },
  e: { right: '-6px', top: 'calc(50% - 6px)', cursor: 'ew-resize' },
  se: { right: '-6px', bottom: '-6px', cursor: 'nwse-resize' },
  s: { left: 'calc(50% - 6px)', bottom: '-6px', cursor: 'ns-resize' },
  sw: { left: '-6px', bottom: '-6px', cursor: 'nesw-resize' },
  w: { left: '-6px', top: 'calc(50% - 6px)', cursor: 'ew-resize' },
}
const HANDLES = Object.entries(HANDLE_POS).map(([id, style]) => ({ id, style }))

let resizeObserver = null
function observeStage() {
  resizeObserver?.disconnect()
  if (!stageWrap.value) return
  resizeObserver = new ResizeObserver(([entry]) => {
    const { width, height } = entry.contentRect
    stageArea.value = { w: width, h: height }
  })
  resizeObserver.observe(stageWrap.value)
}
watch(showStage, async v => {
  await nextTick()
  if (v) observeStage()
  else resizeObserver?.disconnect()
})

function imageSize(src) {
  return new Promise((resolve, reject) => {
    const img = new Image()
    img.onload = () => resolve({ w: img.naturalWidth, h: img.naturalHeight })
    img.onerror = reject
    img.src = src
  })
}

async function loadStagePage(page) {
  const current = file.value
  if (!current) return
  stagePage.value = page
  stageLoading.value = true
  try {
    let src = previewUrl.value
    if (isPdf.value) {
      src = pageImageCache.get(page)
      if (!src) {
        const r = await postFile('ssplbilling.api.document_print_api.render_page', { page: String(page) })
        if (file.value !== current) return
        src = r.image
        pageImageCache.set(page, src)
      }
    }
    const size = await imageSize(src)
    if (file.value !== current || stagePage.value !== page) return
    stageImage.value = src
    stageNatural.value = size
  } catch (e) {
    if (file.value === current) {
      error.value = e.message || 'Could not show the page'
      cancelCrop()
    }
  } finally {
    if (file.value === current) stageLoading.value = false
  }
}

function startCrop() {
  if (!file.value) return
  cropDraft.value = { ...(crop.value || FULL_PAGE) }
  cropMode.value = true
  if (!stageImage.value) loadStagePage(pageSelection.value?.[0] || 1)
}

function applyCrop() {
  const c = cropDraft.value
  const full = !c || (c.left <= 0.001 && c.top <= 0.001 && c.right >= 0.999 && c.bottom >= 0.999)
  crop.value = full ? null : { ...c }
  cropMode.value = false
  backPending.value = false
}

function cancelCrop() {
  cropMode.value = false
  cropDraft.value = null
}

function resetCrop() {
  crop.value = null
  backPending.value = false
}

function resetCropState() {
  crop.value = null
  cropMode.value = false
  cropDraft.value = null
  stageImage.value = ''
  stageNatural.value = { w: 0, h: 0 }
  stageLoading.value = false
  pageImageCache.clear()
}

// Drag: 'new' draws a fresh box, 'move' slides it, a handle id (n, se, ...) resizes that side
let drag = null
const clamp = (v, lo, hi) => Math.min(Math.max(v, lo), hi)

function pointerFraction(e) {
  const rect = stageBox.value.getBoundingClientRect()
  return { x: clamp((e.clientX - rect.left) / rect.width, 0, 1), y: clamp((e.clientY - rect.top) / rect.height, 0, 1) }
}

function startDrag(e, mode) {
  if (!cropMode.value || !stageBox.value || e.button > 0) return
  e.preventDefault()
  const start = pointerFraction(e)
  drag = { mode, start, rect: { ...(cropDraft.value || FULL_PAGE) }, before: cropDraft.value }
  if (mode === 'new') cropDraft.value = { left: start.x, top: start.y, right: start.x, bottom: start.y }
  window.addEventListener('pointermove', onDrag)
  window.addEventListener('pointerup', endDrag)
}

function onDrag(e) {
  if (!drag) return
  const p = pointerFraction(e)
  const { mode, start, rect } = drag
  if (mode === 'new') {
    cropDraft.value = {
      left: Math.min(start.x, p.x),
      top: Math.min(start.y, p.y),
      right: Math.max(start.x, p.x),
      bottom: Math.max(start.y, p.y),
    }
    return
  }
  const dx = p.x - start.x
  const dy = p.y - start.y
  if (mode === 'move') {
    const w = rect.right - rect.left
    const h = rect.bottom - rect.top
    const left = clamp(rect.left + dx, 0, 1 - w)
    const top = clamp(rect.top + dy, 0, 1 - h)
    cropDraft.value = { left, top, right: left + w, bottom: top + h }
    return
  }
  const next = { ...rect }
  if (mode.includes('w')) next.left = clamp(rect.left + dx, 0, rect.right - MIN_SIZE)
  if (mode.includes('e')) next.right = clamp(rect.right + dx, rect.left + MIN_SIZE, 1)
  if (mode.includes('n')) next.top = clamp(rect.top + dy, 0, rect.bottom - MIN_SIZE)
  if (mode.includes('s')) next.bottom = clamp(rect.bottom + dy, rect.top + MIN_SIZE, 1)
  cropDraft.value = next
}

function endDrag() {
  window.removeEventListener('pointermove', onDrag)
  window.removeEventListener('pointerup', endDrag)
  if (drag?.mode === 'new') {
    const c = cropDraft.value
    // A click without a real drag keeps the previous box
    if (!c || c.right - c.left < MIN_SIZE || c.bottom - c.top < MIN_SIZE) cropDraft.value = drag.before
  }
  drag = null
}

// Settings that change what is printed cancel a half-done manual duplex
watch(
  () => [file.value, JSON.stringify(pageSelection.value), copies.value, selectedPrinter.value, sidesMode.value],
  () => { backPending.value = false },
)

// Frappe errors carry the message in _server_messages (may contain HTML like <br>)
async function postFile(method, fields) {
  const body = new FormData()
  body.append('file', file.value, file.value.name)
  for (const [k, v] of Object.entries(fields)) body.append(k, v)
  const res = await fetch(`/api/method/${method}`, {
    method: 'POST',
    headers: { 'X-Frappe-CSRF-Token': window.csrf_token ?? 'fetch' },
    body,
  })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) {
    let msg = `HTTP ${res.status} — ${res.statusText}`
    try {
      const server = JSON.parse(data._server_messages || '[]')
      if (server.length) msg = JSON.parse(server[0]).message || msg
    } catch { /* keep HTTP message */ }
    throw new Error(msg.replace(/<br\s*\/?>/gi, '\n').replace(/<[^>]+>/g, ''))
  }
  return data.message || {}
}

async function countPages() {
  const current = file.value
  totalPages.value = 0
  if (!current) return
  countingPages.value = true
  try {
    const r = await postFile('ssplbilling.api.document_print_api.count_pages', {})
    if (file.value === current) totalPages.value = Number(r.total_pages) || 0
  } catch (e) {
    if (file.value === current) error.value = e.message || 'Could not read the PDF'
  } finally {
    if (file.value === current) countingPages.value = false
  }
}

function formatSize(bytes) {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`
}

function setFile(f) {
  error.value = ''
  success.value = ''
  if (!f) return
  const okType = f.type === 'application/pdf' || f.type.startsWith('image/') || /\.(pdf|jpe?g|png|webp|bmp|gif|tiff?)$/i.test(f.name)
  if (!okType) {
    error.value = 'Only PDF and image files can be printed'
    return
  }
  if (f.size > MAX_BYTES) {
    error.value = 'File is larger than 25 MB'
    return
  }
  if (previewUrl.value) URL.revokeObjectURL(previewUrl.value)
  file.value = f
  previewUrl.value = URL.createObjectURL(f)
  pageMode.value = 'all'
  pageFrom.value = 1
  pageTo.value = 1
  resetCropState()
  countPages()
}

function onPick(e) {
  setFile(e.target.files?.[0])
  e.target.value = ''
}

function onDrop(e) {
  dragging.value = false
  setFile(e.dataTransfer?.files?.[0])
}

function clearFile() {
  if (previewUrl.value) URL.revokeObjectURL(previewUrl.value)
  file.value = null
  previewUrl.value = ''
  success.value = ''
  error.value = ''
  totalPages.value = 0
  countingPages.value = false
  pageMode.value = 'all'
  resetCropState()
}

// Printers the user is allowed in SSPL Printer Setting (wb-printer-records); empty list = all
function allowedPrinterNames() {
  try {
    const user = session.user.value || ''
    const rows = JSON.parse(localStorage.getItem('wb-printer-records') || '[]')
    return new Set(rows.filter(r => !r.user || r.user === user).map(r => r.printer).filter(Boolean))
  } catch {
    return new Set()
  }
}

async function loadPrinters() {
  loadingPrinters.value = true
  error.value = ''
  try {
    const list = (await frappeGet('printer_server_configuration.printer_server_configuration.api.get_printers')) || []
    // Uploads are always sent as PDF, so only PDF-capable printers are offered.
    // Narrow to the user's printers only when some of them are PDF printers: a user set up
    // with thermal/barcode printers only (or matched just by blank-user rows) still sees all PDF ones.
    const isPdfPrinter = p => /pdf|a4|laser/i.test(p.printer_name || p.name)
    const pdfPrinters = list.filter(isPdfPrinter)
    const allowed = allowedPrinterNames()
    const mine = pdfPrinters.filter(p => allowed.has(p.name))
    printers.value = mine.length ? mine : pdfPrinters

    const remembered = localStorage.getItem('wb-document-printer')
    if (remembered && printers.value.some(p => p.name === remembered)) {
      selectedPrinter.value = remembered
    } else if (!printers.value.some(p => p.name === selectedPrinter.value)) {
      selectedPrinter.value = (printers.value.find(p => p.is_default) || printers.value[0])?.name || ''
    }
  } catch (e) {
    printers.value = []
    error.value = e.message || 'Could not load printers'
  } finally {
    loadingPrinters.value = false
  }
}

async function sendPrint() {
  if (!canPrint.value) return
  printing.value = true
  error.value = ''
  success.value = ''
  const pass = manualDuplex.value ? (backPending.value ? 'back' : 'front') : null
  try {
    const fields = {
      printer: selectedPrinter.value,
      copies: String(Math.max(1, Math.min(Number(copies.value) || 1, MAX_COPIES))),
    }
    const sel = pageSelection.value
    if (sel) {
      fields.page_from = String(sel[0])
      fields.page_to = String(sel[1])
    }
    if (crop.value) {
      fields.crop = JSON.stringify(crop.value)
      fields.fit = fitCrop.value ? '1' : '0'
    }
    if (sidesMode.value === 'both' && printerDuplex.value && !singlePage.value) fields.sides = flipEdge.value
    if (pass) {
      fields.duplex_pass = pass
      fields.reverse_back = reverseBack.value ? '1' : '0'
    }
    const r = await postFile('ssplbilling.api.document_print_api.print_uploaded_file', fields)
    try { localStorage.setItem('wb-document-printer', selectedPrinter.value) } catch { /* ignore */ }
    const n = r.copies || 1
    const pages = sel
      ? (sel[0] === sel[1] ? ` (page ${sel[0]})` : ` (pages ${sel[0]}–${sel[1]})`)
      : (r.total_pages ? ` (all ${r.total_pages} page${r.total_pages === 1 ? '' : 's'})` : '')
    const job = r.cups_job_id ? ` — Job ${r.cups_job_id}` : ''
    const printer = r.printer || selectedPrinter.value
    if (pass === 'front') {
      backPending.value = true
      success.value = `Front sides sent to ${printer}${job}. Flip the stack, put it back in the tray and print the back sides.`
    } else if (pass === 'back') {
      backPending.value = false
      success.value = `Back sides sent to ${printer}${job} — two-sided print done.`
    } else {
      const sides = fields.sides ? ', both sides' : ''
      success.value = `Sent ${n} cop${n === 1 ? 'y' : 'ies'}${pages}${sides} to ${printer}${job}`
    }
  } catch (e) {
    error.value = e.message || 'Print failed'
  } finally {
    printing.value = false
  }
}

function onKey(e) {
  if (cropMode.value) {
    if (e.key === 'Escape') {
      e.preventDefault()
      cancelCrop()
      return
    }
    if (e.key === 'Enter') {
      e.preventDefault()
      applyCrop()
      return
    }
  }
  if (e.key === 'Escape') {
    e.preventDefault()
    goBack()
  } else if (e.key === 'F2') {
    e.preventDefault()
    fileInput.value?.click()
  } else if (e.key === 'F4') {
    e.preventDefault()
    if (!cropMode.value) startCrop()
  } else if (e.key === 'F8') {
    e.preventDefault()
    sendPrint()
  }
}

onMounted(() => {
  if (props.initialFile) setFile(props.initialFile)
  loadPrinters()
  window.addEventListener('keydown', onKey)
})

onUnmounted(() => {
  window.removeEventListener('keydown', onKey)
  window.removeEventListener('pointermove', onDrag)
  window.removeEventListener('pointerup', endDrag)
  resizeObserver?.disconnect()
  if (previewUrl.value) URL.revokeObjectURL(previewUrl.value)
})
</script>
