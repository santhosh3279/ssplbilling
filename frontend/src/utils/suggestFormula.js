/**
 * Formulas for the Stock Status Report's Suggest panel, e.g. "HMS * 1.2" or "max(HWS * 2, MAS)".
 *
 * A small parser instead of eval: numbers, the variables below (any case), + - * / ( ),
 * min(a, b, …) / max(a, b, …), sqrt(a), and if(cond, a, b) = a when cond > 0, else b.
 */

// Schemes a row may use: the selected supplier's (ctx.supplier), or those for any supplier.
// Smallest min qty first.
export function applicableSchemes(row, ctx = {}) {
  return (row.schemes || [])
    .filter(s => !s.supplier || s.supplier === ctx.supplier)
    .sort((a, b) => a.min_qty - b.min_qty)
}

/**
 * The scheme slab for an order of qty: the smallest scheme at or above it (Min Ord is raised to it),
 * else, past the top slab, the largest one the qty already earns. { scheme, raise } or null.
 * E.g. qty 20 with slabs 12 / 24 / 48 → 24 (raise); 30 → 48 (raise); 60 → 48 (already earned).
 */
export function pickScheme(schemes, qty) {
  if (!schemes.length || !(qty > 0)) return null
  const next = schemes.find(s => s.min_qty >= qty)
  return next ? { scheme: next, raise: true } : { scheme: schemes[schemes.length - 1], raise: false }
}

// Variable → row field. `label` / `desc` feed the panel's legend (desc may take the month settings).
export const SUGGEST_VARIABLES = [
  { name: 'STOCK', field: 'actual_stock', label: 'Actual Stock', desc: () => 'Book stock + draft purchases − draft sales' },
  { name: 'WAS', field: 'weekly_avg_sales', label: 'Weekly Avg Sales', desc: () => 'Net qty sold in the last 4 weeks ÷ 4' },
  { name: 'MAS', field: 'monthly_avg_sales', label: 'Monthly Avg Sales', desc: m => `Net qty sold in the last ${m.avgMonths} months ÷ ${m.avgMonths}` },
  {
    name: 'MAS3',
    label: 'Monthly Avg, N Months',
    desc: () => `Net qty sold in the last 3 months ÷ 3. Change the number for other months: MAS1 … MAS${MAX_SALES_MONTHS}`,
    get: row => salesPerMonth(row, 3),
  },
  {
    name: 'WAS3',
    label: 'Weekly Avg, N Months',
    desc: () => `Net qty sold in the last 3 months, per week. Change the number for other months: WAS1 … WAS${MAX_SALES_MONTHS}`,
    get: row => salesPerMonth(row, 3) * 7 / 30,
  },
  { name: 'HWS', field: 'highest_weekly_sales', label: 'Highest Weekly Sale', desc: m => `Most sold in any one week of the last ${m.weekMonths} months` },
  { name: 'HMS', field: 'highest_monthly_sales', label: 'Highest Monthly Sale', desc: m => `Most sold in any one calendar month of the last ${m.avgMonths}` },
  { name: 'LYM', field: 'ly_next_month', label: 'Last Year Next Month', desc: () => 'Qty sold in the coming 30 days, last year' },
  { name: 'LY3M', field: 'ly_next_3m', label: 'Last Year Next 3 Months', desc: () => 'Qty sold in the coming 90 days last year ÷ 3 (per month)' },
  { name: 'L2YM', field: 'l2y_next_month', label: '2 Years Ago Next Month', desc: () => 'Qty sold in the coming 30 days, two years ago' },
  { name: 'L2Y3M', field: 'l2y_next_3m', label: '2 Years Ago Next 3 Months', desc: () => 'Qty sold in the coming 90 days two years ago ÷ 3 (per month)' },
  { name: 'YOY', field: 'yoy_growth', label: 'Year-on-Year Growth', desc: () => 'Last 90 days ÷ same 90 days last year, kept within 0.5–2 (1 if no sale then)' },
  {
    name: 'FCST',
    field: 'forecast_monthly',
    label: 'Seasonal Forecast',
    desc: () => 'Expected monthly sale, next 3 months: (0.6 × LY3M + 0.4 × L2Y3M) × YOY; LY3M × YOY with one year of history; MAS if not sold around this time last year',
  },
  { name: 'AVGORD', field: 'avg_order_qty', label: 'Avg Order', desc: m => `Average qty per purchase invoice, last ${m.avgMonths} months` },
  { name: 'LASTORD', field: 'last_order_qty', label: 'Last Order', desc: () => 'Qty on the latest purchase invoice' },
  { name: 'PACK', field: 'pack_size', label: 'Pack Size', desc: () => 'Units per case (Item master)' },
  { name: 'LT', field: 'lead_time_days', label: 'Lead Time', desc: () => 'Days, from the selected supplier', supplier: true },
  { name: 'CYCLE', field: 'order_cycle_days', label: 'Order Cycle', desc: () => 'Days between orders, from the selected supplier', supplier: true },
  {
    name: 'SCHEME',
    label: 'Scheme Min Qty',
    desc: () => 'Smallest min qty of an active scheme (selected supplier\'s or any supplier\'s); 0 if none',
    get: (row, ctx) => applicableSchemes(row, ctx)[0]?.min_qty || 0,
  },
]

// MAS<n> / WAS<n>: months of 30 days, from the row's sales_30d blocks ([0] = last 30 days).
export const MAX_SALES_MONTHS = 12

/** Average net qty sold per 30 days over the last n blocks of 30 days. */
function salesPerMonth(row, n) {
  const blocks = row.sales_30d || []
  let total = 0
  for (let i = 0; i < n; i++) total += Number(blocks[i]) || 0
  return total / n
}

/** The variable a name stands for: a fixed one, or MAS<n> / WAS<n> for any n of 1 … MAX_SALES_MONTHS. */
function resolveVariable(name) {
  if (VARS[name]) return VARS[name]
  const m = /^(MAS|WAS)(\d+)$/.exec(name)
  if (!m) return null
  const n = Number(m[2])
  if (n < 1 || n > MAX_SALES_MONTHS) throw new Error(`${name}: months must be 1 to ${MAX_SALES_MONTHS}`)
  return m[1] === 'MAS'
    ? { name, get: row => salesPerMonth(row, n) }
    : { name, get: row => salesPerMonth(row, n) * 7 / 30 }
}

/** A variable's value on a row; ctx = { supplier }. */
export function variableValue(v, row, ctx = {}) {
  return v.get ? v.get(row, ctx) : Number(row[v.field]) || 0
}

const VARS = Object.fromEntries(SUGGEST_VARIABLES.map(v => [v.name, v]))
// name → [min args, max args, fn(args as lazy thunks)]
const FUNCTIONS = {
  MIN: [1, Infinity, args => Math.min(...args.map(a => a()))],
  MAX: [1, Infinity, args => Math.max(...args.map(a => a()))],
  IF: [3, 3, ([cond, a, b]) => (cond() > 0 ? a() : b())],
  SQRT: [1, 1, ([a]) => Math.sqrt(Math.max(0, a()))],
}

/*
 * Ready-made formulas from inventory theory, offered as one-click presets in the panel.
 * The data has no demand standard deviation, so the statistical ones estimate σ from the peak: with roughly
 * normal demand, the largest of ~52 weekly sales sits near mean + 2.2σ, so σ ≈ (HWS − avg week) / 2.2.
 * The average week comes from MAS (MAS × 12 / 52): WAS covers only 4 weeks while HWS covers a year.
 * LT and CYCLE are days: weekly figures convert with / 7, monthly ones with / 30.
 * `supplier: true` marks presets that read LT / CYCLE (they need exactly one supplier selected).
 */
export const FORMULA_PRESETS = {
  safety: [
    {
      name: 'Peak cover',
      formula: 'HWS * LT / 7',
      desc: 'Covers the highest weekly sale for the whole lead time',
      supplier: true,
    },
    {
      name: 'Max − Avg',
      formula: '(HWS / 7 - MAS / 30) * LT',
      desc: 'Max−Average method: (peak daily sale − average daily sale) × lead time',
      supplier: true,
    },
    {
      name: 'Statistical 95%',
      formula: '1.65 * (HWS - MAS * 12 / 52) / 2.2 * sqrt(LT / 7)',
      desc: 'Z × σ × √lead time (continuous review). Z 1.65 = 95% service (1.28 = 90%, 2.33 = 99%); σ of weekly sales is estimated from the peak',
      supplier: true,
    },
    {
      name: 'Statistical periodic',
      formula: '1.65 * (HWS - MAS * 12 / 52) / 2.2 * sqrt((LT + CYCLE) / 7)',
      desc: 'Z × σ × √(lead time + order cycle) for ordering on a fixed cycle. Z 1.65 = 95% service; σ estimated from the peak',
      supplier: true,
    },
    {
      name: 'Seasonal cover',
      formula: 'max(FCST, MAS) * LT / 30 * 1.2',
      desc: 'Seasonal forecast for the lead time plus 20%; never below the recent average (covers last year\'s stock-outs)',
      supplier: true,
    },
    {
      name: 'Time supply',
      formula: 'MAS * 14 / 30',
      desc: 'Time-supply method: two weeks of average sales (change 14 to the days to hold)',
    },
  ],
  minOrd: [
    {
      name: 'Cycle demand',
      formula: 'MAS * CYCLE / 30',
      desc: 'Periodic review: average sales over one order cycle',
      supplier: true,
    },
    {
      name: 'One month',
      formula: 'MAS',
      desc: 'One month of average sales',
    },
    {
      name: 'Seasonal cycle',
      formula: 'FCST * CYCLE / 30',
      desc: 'Seasonal forecast over one order cycle (orders shrink off season, grow before it)',
      supplier: true,
    },
    {
      name: 'Seasonal month',
      formula: 'FCST',
      desc: 'One month of the seasonal forecast (last year\'s coming 3 months, adjusted by YOY growth)',
    },
    {
      name: 'Peak month +20%',
      formula: 'HMS * 1.2',
      desc: 'Highest monthly sale plus 20%',
    },
  ],
}

function tokenize(src) {
  const tokens = []
  let i = 0
  while (i < src.length) {
    const rest = src.slice(i)
    const space = /^\s+/.exec(rest)
    if (space) { i += space[0].length; continue }
    const number = /^(\d+(\.\d*)?|\.\d+)/.exec(rest)
    if (number) { tokens.push({ t: 'num', v: parseFloat(number[0]) }); i += number[0].length; continue }
    const ident = /^[A-Za-z_]\w*/.exec(rest)
    if (ident) { tokens.push({ t: 'id', v: ident[0].toUpperCase() }); i += ident[0].length; continue }
    if ('+-*/(),'.includes(src[i])) { tokens.push({ t: src[i] }); i++; continue }
    throw new Error(`Unexpected "${src[i]}"`)
  }
  return tokens
}

/**
 * Compiles a formula. Returns { evaluate(row, ctx) → number, vars: Set of variable names used }.
 * Throws Error with a short message when the formula is not valid.
 */
export function compileFormula(src) {
  const tokens = tokenize(String(src || ''))
  if (!tokens.length) throw new Error('Enter a formula')
  const vars = new Set()
  let pos = 0
  const peek = () => tokens[pos]
  const take = t => {
    if (peek()?.t !== t) throw new Error(peek() ? `Expected "${t}"` : `Missing "${t}"`)
    pos++
  }

  function expr() {
    let node = term()
    while (peek()?.t === '+' || peek()?.t === '-') {
      const op = tokens[pos++].t
      const a = node, b = term()
      node = op === '+' ? (r, c) => a(r, c) + b(r, c) : (r, c) => a(r, c) - b(r, c)
    }
    return node
  }
  function term() {
    let node = unary()
    while (peek()?.t === '*' || peek()?.t === '/') {
      const op = tokens[pos++].t
      const a = node, b = unary()
      node = op === '*' ? (r, c) => a(r, c) * b(r, c) : (r, c) => a(r, c) / b(r, c)
    }
    return node
  }
  function unary() {
    if (peek()?.t === '-') { pos++; const a = unary(); return (r, c) => -a(r, c) }
    if (peek()?.t === '+') { pos++; return unary() }
    return primary()
  }
  function primary() {
    const tok = tokens[pos++]
    if (!tok) throw new Error('Formula ends too early')
    if (tok.t === 'num') return () => tok.v
    if (tok.t === '(') { const a = expr(); take(')'); return a }
    if (tok.t === 'id') {
      if (peek()?.t === '(') {
        const spec = FUNCTIONS[tok.v]
        if (!spec) throw new Error(`Unknown function "${tok.v}"`)
        const [minArgs, maxArgs, fn] = spec
        pos++
        const args = [expr()]
        while (peek()?.t === ',') { pos++; args.push(expr()) }
        take(')')
        if (args.length < minArgs || args.length > maxArgs) {
          throw new Error(minArgs === maxArgs
            ? `${tok.v.toLowerCase()}() takes ${minArgs} values`
            : `${tok.v.toLowerCase()}() needs at least ${minArgs} value`)
        }
        return (r, c) => fn(args.map(a => () => a(r, c)))
      }
      const v = resolveVariable(tok.v)
      if (!v) throw new Error(`Unknown variable "${tok.v}"`)
      vars.add(tok.v)
      return (r, c) => variableValue(v, r, c)
    }
    throw new Error(`Unexpected "${tok.t}"`)
  }

  const root = expr()
  if (pos < tokens.length) throw new Error(`Unexpected "${tokens[pos].v ?? tokens[pos].t}"`)
  return { evaluate: root, vars }
}

/** Rounds up to a multiple of step (step ≤ 0 → whole units). */
export function roundUp(qty, step) {
  const s = step > 0 ? step : 1
  return Math.ceil(qty / s - 1e-9) * s
}

const SALES_FIELDS = ['weekly_avg_sales', 'monthly_avg_sales', 'highest_weekly_sales', 'highest_monthly_sales', 'forecast_monthly']

const fmt = n => Number(Number(n || 0).toFixed(2))

/** Short scheme text: "10+1" (free qty), "50 @5%", "50 @₹20 off". */
export function schemeLabel(s) {
  const value = s.scheme_type === 'Free Qty'
    ? `+${fmt(s.free_qty)}`
    : s.scheme_type === 'Discount %' ? ` @${fmt(s.discount_value)}%` : ` @₹${fmt(s.discount_value)} off`
  return `${fmt(s.min_qty)}${value}`
}

/** True when either formula reads SCHEME (the scheme slab option then does not apply). */
export function usesScheme(opts) {
  return !!(opts.safety?.vars.has('SCHEME') || opts.minOrd?.vars.has('SCHEME'))
}

/**
 * Suggested quantities for one report row.
 * opts: { safety, minOrd (compiled formulas), round (1 | 5 | 10 | 'pack'), useSchemes, skipNoSales, supplier }
 * useSchemes is ignored when a formula uses SCHEME: the formula then decides.
 * Safety Stock and Min Ord come from their formulas (negative → 0), rounded up; Min Ord may then rise to the next
 * scheme slab (selected supplier's schemes, or any-supplier ones; see pickScheme); Max Stock = Safety + Min Ord.
 * Returns { values, scheme, schemeMet } or { skip: 'sales' | 'invalid' }; schemeMet = Min Ord already
 * earned the scheme (past the top slab) rather than being raised to it.
 */
export function suggestRow(row, opts) {
  if (opts.skipNoSales && !SALES_FIELDS.some(f => Number(row[f]) > 0)) return { skip: 'sales' }
  const ctx = { supplier: opts.supplier }
  const ss = opts.safety.evaluate(row, ctx)
  const mo = opts.minOrd.evaluate(row, ctx)
  if (!Number.isFinite(ss) || !Number.isFinite(mo)) return { skip: 'invalid' }
  const step = opts.round === 'pack' ? Number(row.pack_size) || 1 : Number(opts.round) || 1
  const safety = roundUp(Math.max(0, ss), step)
  let minOrd = roundUp(Math.max(0, mo), step)
  let scheme = null
  let schemeMet = false
  if (opts.useSchemes && !usesScheme(opts)) {
    const pick = pickScheme(applicableSchemes(row, ctx), minOrd)
    if (pick) {
      scheme = pick.scheme
      schemeMet = !pick.raise
      if (pick.raise) minOrd = roundUp(scheme.min_qty, step)
    }
  }
  const tidy = n => Number(n.toFixed(3))
  return {
    values: { safety_stock: tidy(safety), min_order_qty: tidy(minOrd), max_stock: tidy(safety + minOrd) },
    scheme,
    schemeMet,
  }
}
