/** Quantity as display text: at most 3 decimals, no trailing zeros (1.5, 12, 0.333). Display only; never save the result. */
export function fmtQty(value) {
  const n = Number(value)
  return Number.isFinite(n) ? String(Number(n.toFixed(3))) : '0'
}
