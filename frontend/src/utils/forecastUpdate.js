/**
 * One-click re-run of the Stock Status Report's Suggest for one supplier: its saved Safety Stock / Min Ord
 * formulas (and lead time / order cycle) are evaluated on fresh sales data (computeSupplierForecast, a preview),
 * then written to the Item master by saveForecastValues (Safety Stock, Min Order Qty, Max Stock = their sum).
 * Used by the Auto PO window's Update Forecast / Save Forecast.
 */
import { fetchStockReportData, frappeGet, frappePost } from '../api.js'
import { compileFormula, suggestRow } from './suggestFormula.js'

// Same browser options and defaults the Suggest panel saves (round / schemes / skip items without sales)
const SETTINGS_KEY = 'wb-stock-suggest-settings'
const ROUND_VALUES = [1, 5, 10, 'pack']
const DEFAULT_OPTIONS = { round: 1, useSchemes: true, skipNoSales: true }

function suggestOptions() {
  const o = { ...DEFAULT_OPTIONS }
  try {
    const saved = JSON.parse(localStorage.getItem(SETTINGS_KEY) || '{}')
    for (const k of Object.keys(DEFAULT_OPTIONS)) if (saved && typeof saved === 'object' && k in saved) o[k] = saved[k]
  } catch {
    // keep the defaults
  }
  if (!ROUND_VALUES.includes(o.round)) o.round = DEFAULT_OPTIONS.round
  return o
}

/**
 * Recomputes the supplier's items without saving. onlyCodes (optional) limits it to those item codes.
 * Returns { values: Map(item_code → { safety_stock, min_order_qty, max_stock }), noSales, invalid, params }.
 * Throws Error with a message for the user when the supplier's formulas cannot be used.
 */
export async function computeSupplierForecast(supplier, onlyCodes = null) {
  const params = await frappeGet('ssplbilling.api.purchase_api.get_supplier_ordering_params', { supplier })
  // No default formulas here: the result is meant to overwrite the Item master
  if (!params.safety_formula || !params.min_order_formula) {
    throw new Error('No Suggest formulas saved for this supplier. Set them in Stock Status Report → Suggest first.')
  }
  let safety, minOrd
  try {
    safety = compileFormula(params.safety_formula)
    minOrd = compileFormula(params.min_order_formula)
  } catch (e) {
    throw new Error(`Supplier's Suggest formula is not valid: ${e.message}`)
  }
  const vars = new Set([...safety.vars, ...minOrd.vars])
  if (vars.has('LT') && !params.lead_time_days) throw new Error('The formula uses LT: set the supplier\'s Lead Time in Suggest first.')
  if (vars.has('CYCLE') && !params.order_cycle_days) throw new Error('The formula uses CYCLE: set the supplier\'s Order Cycle in Suggest first.')

  // Same scope as the Stock Status Report opens with: all warehouses, Avg 6M · High Week 12M
  const data = await fetchStockReportData({
    company: localStorage.getItem('wb-company') || '',
    supplier,
    avg_months: 6,
    week_months: 12,
  })
  const only = onlyCodes ? new Set(onlyCodes) : null
  const opts = { ...suggestOptions(), safety, minOrd, supplier }

  const values = new Map()
  let noSales = 0
  let invalid = 0
  for (const row of data || []) {
    if (only && !only.has(row.item_code)) continue
    row.lead_time_days = params.lead_time_days
    row.order_cycle_days = params.order_cycle_days
    const res = suggestRow(row, opts)
    if (res.skip === 'sales') { noSales++; continue }
    if (res.skip === 'invalid') { invalid++; continue }
    values.set(row.item_code, res.values)
  }

  return { values, noSales, invalid, params }
}

/** Saves computeSupplierForecast's values (Map item_code → { safety_stock, min_order_qty, max_stock }) */
export async function saveForecastValues(values) {
  if (!values?.size) return
  // Pack size and schemes are not sent, so the Item keeps them
  await frappePost('ssplbilling.api.purchase_api.update_items_order_quantities', {
    items: JSON.stringify([...values].map(([item_code, v]) => ({
      item_code,
      safety_stock: v.safety_stock,
      custom_max_stock: v.max_stock,
      min_order_qty: v.min_order_qty,
    }))),
  })
}
