/**
 * src/services/overlayKeyGuard.js
 * ─────────────────────────────────────────────────────────────────────────────
 * App-wide guard: while an overlay window is open, the page underneath it gets
 * no keyboard input.
 *
 * An "overlay" is any visible `fixed inset-0` backdrop that has a z-index, a
 * background or backdrop blur, and covers most of the viewport. That is the
 * markup every modal / sub-window in this app uses, so no component has to
 * opt in.
 *
 * Rules, checked on every key event in the capture phase (before any other
 * listener in the app):
 *   - The key's target is inside the topmost overlay, or in a layer painted
 *     above it (a dropdown or popover teleported over the modal) → allowed.
 *   - The target is <body> (nothing focused) → allowed, so overlays that
 *     listen on window still get their keys.
 *   - Otherwise the target sits beneath the overlay → the key is swallowed and
 *     focus moves into the overlay. Escape is re-sent from the overlay so it
 *     still closes it.
 *   - An overlay marked `data-captures-keys` handles every key itself in a
 *     window capture listener and leaves focus on the page → allowed.
 *
 * Focus that lands beneath an open overlay (Tab out of its last field, or a
 * page refocusing its own input) is pulled back into the overlay.
 *
 * Must be imported before anything else registers key listeners (main.js).
 */

const KEY_EVENTS = ['keydown', 'keypress', 'keyup']
const ALWAYS_ALLOWED = new Set(['F1', 'F12'])
const FOCUSABLE =
  'input:not([type="hidden"]):not([disabled]):not([readonly]), textarea:not([disabled]):not([readonly]), ' +
  'select:not([disabled]), button:not([disabled]), [tabindex]:not([tabindex="-1"]), [contenteditable="true"]'

function zIndexOf(el) {
  const z = parseInt(getComputedStyle(el).zIndex, 10)
  return Number.isNaN(z) ? 0 : z
}

function isLeaving(el) {
  // A <Transition> overlay that is fading out is about to be removed — the page
  // underneath is already live again.
  return !!el.closest('[class*="-leave-active"], [class*="-leave-to"]')
}

function isOverlay(el) {
  if (!el.isConnected || isLeaving(el)) return false
  const style = getComputedStyle(el)
  if (style.position !== 'fixed' || style.display === 'none' || style.visibility === 'hidden') return false
  if (style.pointerEvents === 'none') return false
  if (style.zIndex === 'auto' || parseInt(style.zIndex, 10) <= 0) return false
  const bg = style.backgroundColor
  const transparent = bg === 'transparent' || /rgba\([^)]*,\s*0\)$/.test(bg)
  const blurred = style.backdropFilter && style.backdropFilter !== 'none'
  if (transparent && !blurred) return false
  const rect = el.getBoundingClientRect()
  return rect.width >= window.innerWidth * 0.5 && rect.height >= window.innerHeight * 0.5
}

/** Topmost open overlay: highest z-index, later in the DOM on a tie. */
export function getTopOverlay() {
  let top = null
  let topZ = -Infinity
  for (const el of document.querySelectorAll('.fixed.inset-0')) {
    if (!isOverlay(el)) continue
    const z = zIndexOf(el)
    if (z >= topZ) {
      top = el
      topZ = z
    }
  }
  return top
}

export function isOverlayOpen() {
  return getTopOverlay() !== null
}

/** z-index of the outermost fixed layer `el` lives in (0 for normal page flow). */
function layerZ(el) {
  let z = 0
  for (let node = el; node && node !== document.body; node = node.parentElement) {
    const style = getComputedStyle(node)
    if (style.position === 'fixed' && style.zIndex !== 'auto') z = parseInt(style.zIndex, 10) || 0
  }
  return z
}

function isBeneath(target, overlay) {
  if (!(target instanceof Element) || target === document.body || target === document.documentElement) return false
  if (overlay.contains(target)) return false
  const tz = layerZ(target)
  const oz = zIndexOf(overlay)
  if (tz !== oz) return tz < oz
  // Same layer: whichever comes later in the DOM paints on top.
  return !!(overlay.compareDocumentPosition(target) & Node.DOCUMENT_POSITION_PRECEDING)
}

function focusInto(overlay) {
  const visible = [...overlay.querySelectorAll(FOCUSABLE)].filter((el) => el.getClientRects().length > 0)
  // Prefer an autofocus field, then a typing field, over the header's close button.
  const first =
    visible.find((el) => el.hasAttribute('autofocus')) ||
    visible.find((el) => /^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName)) ||
    visible[0]
  if (first) first.focus()
  else document.activeElement?.blur?.()
}

function onKey(e) {
  if (e.__overlayGuardResent || ALWAYS_ALLOWED.has(e.key)) return
  const overlay = getTopOverlay()
  if (!overlay || overlay.hasAttribute('data-captures-keys') || !isBeneath(e.target, overlay)) return

  e.preventDefault()
  e.stopImmediatePropagation()
  if (e.type !== 'keydown') return

  focusInto(overlay)
  if (e.key === 'Escape') {
    const resent = new KeyboardEvent('keydown', {
      key: e.key,
      code: e.code,
      bubbles: true,
      cancelable: true,
      ctrlKey: e.ctrlKey,
      shiftKey: e.shiftKey,
      altKey: e.altKey,
      metaKey: e.metaKey,
    })
    resent.__overlayGuardResent = true
    ;(overlay.contains(document.activeElement) ? document.activeElement : overlay).dispatchEvent(resent)
  }
}

function onFocusIn(e) {
  const overlay = getTopOverlay()
  if (overlay && isBeneath(e.target, overlay)) focusInto(overlay)
}

if (typeof window !== 'undefined' && !window.__overlayKeyGuard) {
  window.__overlayKeyGuard = true
  KEY_EVENTS.forEach((type) => window.addEventListener(type, onKey, true))
  document.addEventListener('focusin', onFocusIn, true)
}
