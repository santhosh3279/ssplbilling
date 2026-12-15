/**
 * Evaluates typed arithmetic such as "100+18", "1200/12" or "50*2-5".
 * Only numbers and + - * / are accepted; * and / bind tighter than + and -.
 * A trailing operator is ignored so a half-typed "100*" still reads as 100.
 * Returns a number, or null when the text is not valid arithmetic.
 */
export function evalArithmetic(text) {
  const src = String(text ?? '').replace(/[\s,]/g, '').replace(/[-+*/]$/, '')
  const num = '(?:\\d+\\.?\\d*|\\.\\d+)'
  if (!new RegExp(`^[-+]?${num}(?:[-+*/][-+]?${num})*$`).test(src)) return null

  const [first, ...rest] = src.match(new RegExp(`(?:^|[-+*/])[-+]?${num}`, 'g'))
  let total = 0
  let term = Number(first)
  for (const part of rest) {
    const value = Number(part.slice(1))
    if (part[0] === '*') term *= value
    else if (part[0] === '/') term /= value
    else {
      total += term
      term = part[0] === '-' ? -value : value
    }
  }
  const result = total + term
  return Number.isFinite(result) ? result : null
}

/** True when the text contains an operator (a leading sign does not count). */
export function isArithmetic(text) {
  return /[-+*/]/.test(String(text ?? '').trim().slice(1))
}
