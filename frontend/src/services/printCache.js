import { serverNow } from './serverTime'
// Cached lookups for the two lists every print dialog needs: the Print Templates
// valid for a doctype and the configured Printers. Both change rarely (admin-only
// masters) but each open used to cost a separate sequential HTTP round trip, which
// is what made PrintOptionsModal feel slow — the queries themselves run in <20ms.
//
// Strategy: serve from localStorage instantly when fresh, otherwise fetch both in
// parallel. Callers that already have a cached copy can render immediately and call
// refreshPrintCache() to revalidate in the background.
import { frappeGet } from '../api.js'

const TEMPLATES_KEY = 'wb-print-templates-v1' // { [bucket]: { ts, data } }
const PRINTERS_KEY = 'wb-printers-v1' // { ts, data }
const TTL = 30 * 60 * 1000 // 30 mins — matches Dashboard's GENERIC_CACHE_TTL

// The barcode label page needs a different Print Template query than the document
// dialogs: a fixed doctype, a Barcode-only format filter, and template_name for its
// dropdown labels. Callers pass either a plain doctype string or a spec like this.
export const BARCODE_TEMPLATE_SPEC = {
  bucket: 'Barcode_Printing',
  filters: { document_type: 'Barcode_Printing', format_type: 'Barcode' },
  fields: ['name', 'template_name'],
}

// Normalises a doctype string into the same shape as a spec, so every entry point
// below accepts either form.
// The party history Print Template (itemsearch_api.PARTY_HISTORY_PRINT_TEMPLATE) has no
// document type either, but only renders a PARTY_HISTORY||… name: PartyHistoryModal locks it,
// and the ledger's template list ('' bucket) must not offer it.
const PARTY_HISTORY_TEMPLATE = 'SSPL Party History'

function toSpec(doctypeOrSpec) {
  if (typeof doctypeOrSpec === 'string') {
    const filters = { document_type: doctypeOrSpec }
    if (!doctypeOrSpec) filters.name = ['!=', PARTY_HISTORY_TEMPLATE]
    return {
      bucket: doctypeOrSpec,
      filters,
      fields: ['name', 'format_type'],
    }
  }
  return doctypeOrSpec
}

function readCache(key, bucket) {
  try {
    const raw = JSON.parse(localStorage.getItem(key) || 'null')
    // bucket === null means the whole key is one entry (printers). An empty-string
    // bucket is a legitimate bucket — the ledger print passes doctype="" — so this must be a
    // null check, not a truthiness check, or that call would read and then overwrite
    // the entire bucketed object.
    const entry = bucket === null ? raw : raw?.[bucket]
    if (!entry || !Array.isArray(entry.data)) return null
    return { data: entry.data, fresh: serverNow().getTime() - (entry.ts || 0) < TTL }
  } catch (e) {
    return null
  }
}

function writeCache(key, bucket, data) {
  try {
    const entry = { ts: serverNow().getTime(), data }
    if (bucket === null) {
      localStorage.setItem(key, JSON.stringify(entry))
    } else {
      const raw = JSON.parse(localStorage.getItem(key) || '{}') || {}
      raw[bucket] = entry
      localStorage.setItem(key, JSON.stringify(raw))
    }
  } catch (e) {
    // quota / private mode — cache is an optimisation, never fatal
  }
}

async function fetchTemplates(spec) {
  const rows =
    (await frappeGet('frappe.client.get_list', {
      doctype: 'Print Template',
      filters: spec.filters,
      fields: spec.fields,
      limit: 100,
    })) || []
  writeCache(TEMPLATES_KEY, spec.bucket, rows)
  return rows
}

async function fetchPrinters() {
  const rows =
    (await frappeGet('printer_server_configuration.printer_server_configuration.api.get_printers')) || []
  writeCache(PRINTERS_KEY, null, rows)
  return rows
}

// Synchronous cache read. Returns null unless BOTH lists are cached, so callers can
// skip the loading spinner entirely. `fresh` is false for a stale-but-usable hit.
export function getCachedPrintLists(doctypeOrSpec) {
  const templates = readCache(TEMPLATES_KEY, toSpec(doctypeOrSpec).bucket)
  const printers = readCache(PRINTERS_KEY, null)
  if (!templates || !printers) return null
  return {
    templates: templates.data,
    printers: printers.data,
    fresh: templates.fresh && printers.fresh,
  }
}

// Fetches both lists in parallel (one round trip's worth of latency, not two) and
// refreshes the cache.
export async function refreshPrintCache(doctypeOrSpec) {
  const [templates, printers] = await Promise.all([
    fetchTemplates(toSpec(doctypeOrSpec)),
    fetchPrinters(),
  ])
  return { templates, printers, fresh: true }
}

// Cache-first: returns immediately on a fresh hit, otherwise fetches in parallel.
export async function loadPrintLists(doctypeOrSpec) {
  const cached = getCachedPrintLists(doctypeOrSpec)
  if (cached?.fresh) return cached
  return refreshPrintCache(doctypeOrSpec)
}

// Manual invalidation, wired to the Dashboard's Sync Settings action — an admin who
// adds a Printer or Print Template must not have to wait out the TTL.
export function clearPrintCache() {
  try {
    localStorage.removeItem(TEMPLATES_KEY)
    localStorage.removeItem(PRINTERS_KEY)
  } catch (e) {
    // ignore
  }
}

// Fire-and-forget warm-up for several template buckets at once. Every print dialog
// shares one printer list, so this fetches it a single time no matter how many buckets
// are being warmed — warming one doctype per call would refetch the printers each time.
export function warmPrintCache(doctypesOrSpecs = ['Sales Invoice']) {
  const specs = doctypesOrSpecs.map(toSpec)
  const staleBuckets = specs.filter(spec => !readCache(TEMPLATES_KEY, spec.bucket)?.fresh)
  const printersStale = !readCache(PRINTERS_KEY, null)?.fresh
  if (!staleBuckets.length && !printersStale) return

  Promise.all([
    ...staleBuckets.map(spec => fetchTemplates(spec)),
    printersStale ? fetchPrinters() : Promise.resolve(),
  ]).catch(() => {})
}
