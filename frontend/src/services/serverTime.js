// Prefer server time; use the computer clock until synchronization succeeds.
// Once synchronized, monotonic elapsed time keeps computer-clock changes from
// moving the server clock, even if a later refresh fails.
let anchorEpoch = null
let anchorTick = 0
let timezone = null
let pendingSync = null
let lastSyncError = null
// Wall-clock time of the last good sync: unlike performance.now(), it advances while the
// machine sleeps, so a resumed tab is seen as stale.
let lastSyncWall = 0

// A logged-in tab's heartbeat also carries the server clock (see tabSession), so the
// dedicated request only fires when nothing else has synced recently.
const PERIODIC_STALE_MS = 60000
const FOCUS_STALE_MS = 5 * 60000

/** Serialize a calendar Date's local fields, without converting to UTC. */
export function toLocalISO(date) {
  const d = date instanceof Date ? date : parseCalendarDate(date)
  if (isNaN(d.getTime())) return ''
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

/** Date-only values are calendar fields, not UTC instants. Noon avoids DST gaps. */
export function parseCalendarDate(value) {
  if (typeof value === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(value)) {
    return new Date(`${value}T12:00:00`)
  }
  return new Date(value)
}

/** Move a YYYY-MM-DD date by whole days. */
export function addDaysISO(iso, days) {
  const d = parseCalendarDate(iso)
  d.setDate(d.getDate() + days)
  return toLocalISO(d)
}

/** Synchronize once per request; reject invalid data without replacing a good anchor. */
export function primeServerTime() {
  if (pendingSync) return pendingSync
  lastSyncError = null
  pendingSync = (async () => {
    const controller = new AbortController()
    const timeout = setTimeout(() => controller.abort(), 15000)
    try {
      const started = performance.now()
      const res = await fetch('/api/method/ssplbilling.api.dashboard_api.get_server_time', {
        cache: 'no-store', signal: controller.signal,
      })
      if (!res.ok) throw new Error(`Server time: HTTP ${res.status}`)
      const json = await res.json()
      applyServerTime(json.message || json, started, performance.now())
      return true
    } catch (error) {
      lastSyncError = error?.message || 'Server time synchronization failed'
      throw error
    } finally {
      clearTimeout(timeout)
    }
  })().finally(() => { pendingSync = null })
  return pendingSync
}

/**
 * Anchor the clock from any response carrying { epoch_ms, timezone }.
 * `started`/`received` are performance.now() readings around the request.
 * Throws on invalid data without replacing a good anchor.
 */
export function applyServerTime(data, started, received) {
  const epoch = Number(data?.epoch_ms)
  if (!Number.isFinite(epoch) || epoch <= 0 || !data?.timezone) {
    throw new Error('Server time response is missing a valid epoch or timezone')
  }
  // Validate before replacing an existing good anchor.
  new Intl.DateTimeFormat('en', { timeZone: data.timezone }).format(new Date(epoch))
  anchorEpoch = epoch + (received - started) / 2
  anchorTick = received
  timezone = data.timezone
  lastSyncWall = Date.now()
  lastSyncError = null
}

export function isServerTimePrimed() {
  return anchorEpoch !== null
}

/** Snapshot shared by automatic refreshes and the dashboard's manual sync. */
export function getServerTimeStatus() {
  return {
    synced: isServerTimePrimed(),
    syncing: pendingSync !== null,
    lastSyncedAt: anchorEpoch,
    error: lastSyncError,
  }
}

export function serverNow() {
  if (!isServerTimePrimed()) return new Date(Date.now())
  return new Date(anchorEpoch + performance.now() - anchorTick)
}

export function serverTimezone() {
  return timezone || Intl.DateTimeFormat().resolvedOptions().timeZone
}

export function serverToday() {
  const parts = new Intl.DateTimeFormat('en', {
    timeZone: serverTimezone(), year: 'numeric', month: '2-digit', day: '2-digit',
  }).formatToParts(serverNow())
  const fields = Object.fromEntries(parts.map(p => [p.type, p.value]))
  return `${fields.year}-${fields.month}-${fields.day}`
}

/** Calendar-only carrier for date arithmetic. Do not use as an instant/time. */
export function serverCalendarDate() {
  return parseCalendarDate(serverToday())
}

export function serverNowTime() {
  return new Intl.DateTimeFormat('en-GB', {
    timeZone: serverTimezone(), hour: '2-digit', minute: '2-digit', second: '2-digit',
    hourCycle: 'h23',
  }).format(serverNow())
}

export function isServerToday(isoDate) {
  return String(isoDate || '') === serverToday()
}

/** Refresh long-running tabs and tabs returning from suspension. */
export function startServerTimeSync() {
  const refresh = () => primeServerTime().catch(error => {
    // Keep the last server anchor, or continue the computer fallback until synced.
    console.warn('[serverTime] Could not refresh server clock:', error)
  })
  const refreshIfStale = (maxAge) => {
    if (Date.now() - lastSyncWall >= maxAge) refresh()
  }
  // A till alt-tabs constantly to print: only resync on focus once the anchor is old.
  const onFocus = () => refreshIfStale(FOCUS_STALE_MS)
  const onVisible = () => { if (document.visibilityState === 'visible') onFocus() }
  const timer = setInterval(() => refreshIfStale(PERIODIC_STALE_MS), PERIODIC_STALE_MS)
  window.addEventListener('focus', onFocus)
  document.addEventListener('visibilitychange', onVisible)
  return () => {
    clearInterval(timer)
    window.removeEventListener('focus', onFocus)
    document.removeEventListener('visibilitychange', onVisible)
  }
}
