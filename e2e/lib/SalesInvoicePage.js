// Everything the bot can do on the Sales Invoice screen (/frontend/sales), as an operator would.
const { expect } = require('@playwright/test')

/** "-29.580", "+0.000", "1,234.50" -> number */
const num = text => parseFloat(String(text).replace(/[^0-9.-]/g, '')) || 0

class SalesInvoicePage {
  constructor(page) {
    this.page = page
    /** Native confirm()/prompt() texts, in order; accepted automatically. (alert() is the app's own
     *  error window: see alertText / dismissAlert.) */
    this.dialogs = []
    /** Names of the invoices this page saved; the fixture deletes them after the test. */
    this.saved = []
    page.on('dialog', dialog => {
      this.dialogs.push(dialog.message())
      dialog.accept().catch(() => {})
    })
  }

  id(testId) {
    return this.page.getByTestId(testId)
  }

  // ------------------------------------------------------------------ opening

  /** Open a blank bill and pick the billing series (e.g. "EOW.#####"). */
  async open(series) {
    // The page pulls the item list into the browser on load; item entry needs it
    const itemsSynced = this.page
      .waitForResponse(r => r.url().includes('get_items_sync'), { timeout: 20_000 })
      .catch(() => null)
    await this.page.goto('/frontend/sales')
    // The screen opens greyed out; Enter brings up the series selector
    await expect(this.id('entry-idle')).toBeVisible()
    await this.page.keyboard.press('Enter')
    await this.page.locator(`[data-testid="series-option"][data-series="${series}"]`).click()
    await expect(this.id('entry-idle')).toBeHidden()
    await expect(this.id('party-search-input')).toBeVisible()
    await itemsSynced
  }

  /** Open a saved draft straight into modify mode. */
  async openSaved(name) {
    const itemsSynced = this.page
      .waitForResponse(r => r.url().includes('get_items_sync'), { timeout: 20_000 })
      .catch(() => null)
    await this.page.goto(`/frontend/sales?invoice=${encodeURIComponent(name)}`)
    await expect(this.id('doc-number')).toContainText(name, { timeout: 20_000 })
    await expect(this.id('btn-save')).toContainText(/update/i, { timeout: 20_000 })
    await itemsSynced
  }

  // ------------------------------------------------------------------ party

  /** Search the open party picker and choose the customer by exact name. */
  async pickCustomer(name) {
    const search = this.id('party-search-input')
    await expect(search).toBeVisible()
    await search.fill(name)
    await this.page.locator(`[data-testid="party-result"][data-name="${name}"]`).first().click()
    await expect(search).toBeHidden()
    await expect(this.id('party-name')).toHaveText(name)
  }

  /** Click the party on the bill header to switch to another customer. */
  async changeCustomer(name) {
    await this.id('party-name').click()
    await this.pickCustomer(name)
  }

  /** Answer the "Party Changed" prompt shown when the bill already has rows. */
  async answerReprice(choice) {
    await this.id(choice === 'reprice' ? 'warning-confirm' : 'warning-cancel').click()
    await expect(this.id('warning-confirm')).toBeHidden()
  }

  async setApplyModifier(apply) {
    await this.id('modifier-toggle').setChecked(apply)
  }

  // ------------------------------------------------------------------ items

  row(itemCode, nth = 0) {
    return this.page.locator(`[data-testid="item-row"][data-item-code="${itemCode}"]`).nth(nth)
  }

  rows() {
    return this.page.getByTestId('item-row')
  }

  /** Type an item code, Enter, type the qty, Enter — the operator's keystrokes. */
  async addItem(itemCode, qty) {
    const before = await this.rows().count()
    const code = this.id('item-code-input')
    await code.click()
    await code.fill(itemCode)
    await code.press('Enter')
    const pendingQty = this.id('pending-qty')
    await expect(pendingQty, `${itemCode} was not found by the item entry`).toBeVisible()
    await pendingQty.fill(String(qty))
    await pendingQty.press('Enter')
    await expect(this.rows()).toHaveCount(before + 1)
  }

  /** One row's numbers as shown on screen. */
  async rowValues(itemCode, nth = 0) {
    const row = this.row(itemCode, nth)
    const read = async testId => num(await row.getByTestId(testId).innerText())
    return {
      qty: await read('row-qty'),
      rate: await read('row-rate'),
      discount: await read('row-disc'),
      netRate: await read('row-net-rate'),
      taxRate: await read('row-tax'),
      amount: await read('row-amount'),
      free: (await row.getAttribute('data-free')) === '1',
    }
  }

  /** Open the row's code cell and type another item code, without pressing Enter. */
  async typeRowCode(itemCode, newCode, nth = 0) {
    const row = this.row(itemCode, nth)
    await row.focus()
    await row.press('Enter')
    const input = this.id('row-code-input')
    await expect(input, `${itemCode} code cell did not open`).toBeFocused()
    await input.fill(newCode)
    return input
  }

  /** Replace the row's item by typing another code and pressing Enter. */
  async changeRowItem(itemCode, newCode, nth = 0) {
    const input = await this.typeRowCode(itemCode, newCode, nth)
    await input.press('Enter')
  }

  /** Open the row's edit mode, Enter through to the rate cell, type `rate`, Enter out of the row,
   *  then dismiss the "Update Item Price?" prompt (rate stays on this bill only). */
  async setRowRate(itemCode, rate, nth = 0) {
    const row = this.row(itemCode, nth)
    const input = row.getByTestId('row-rate-input')
    await row.focus()
    await row.press('Enter')
    for (let i = 0; i < 4 && !(await input.isVisible()); i++) {
      await this.page.keyboard.press('Enter')
    }
    await expect(input, `${itemCode} rate cell did not open`).toBeVisible()
    await input.fill(String(rate))
    await input.press('Enter') // to discount
    await this.page.keyboard.press('Enter') // finish the row
    await expect(input).toHaveCount(0)
    const dismiss = this.id('customer-price-dismiss')
    await dismiss.waitFor({ state: 'visible', timeout: 3000 }).catch(() => {})
    if (await dismiss.isVisible()) {
      await dismiss.click()
      await expect(dismiss).toHaveCount(0)
    }
  }

  // ------------------------------------------------------------------ footer

  async setDiscountPct(value) {
    await this.id('discount-pct').fill(String(value))
  }

  async setDiscountAmount(value) {
    await this.id('discount-amt').fill(String(value))
  }

  /** The bill discount % box: number, or null when empty. */
  async discountPct() {
    const value = await this.id('discount-pct').inputValue()
    return value === '' ? null : parseFloat(value)
  }

  /** The totals panel as shown on screen. */
  async totals() {
    const read = async testId => num(await this.id(testId).innerText())
    return {
      itemDiscount: Math.abs(await read('item-discount-total')),
      discount: Math.abs(await read('discount-total')),
      subtotal: await read('subtotal'),
      tax: await read('total-tax'),
      roundOff: await read('round-off'),
      total: await read('total-amount'),
    }
  }

  // ------------------------------------------------------------------ tax cleanup toolbox

  /** Bill into the AE alternative company (wb-company = ae-alternative_company), which shows the
   *  Multi Edit button; `false` clears both keys again. The page re-reads them when rows change. */
  async setSameCompanyBilling(on, company) {
    await this.page.evaluate(([on, company]) => {
      if (on) {
        localStorage.setItem('wb-company', company)
        localStorage.setItem('ae-alternative_company', company)
      } else {
        localStorage.removeItem('wb-company')
        localStorage.removeItem('ae-alternative_company')
      }
    }, [on, company])
  }

  /** The Multi Edit button by Sale Return (only there when billing into the alternative company). */
  taxCleanup() {
    return this.id('multi-edit-open')
  }

  async openMultiEdit() {
    await this.taxCleanup().click()
    await expect(this.id('multi-edit')).toBeVisible()
  }

  async closeMultiEdit() {
    await this.page.keyboard.press('Escape')
    await expect(this.id('multi-edit')).toHaveCount(0)
  }

  /** Multi Edit's options as { key: rowCount }, e.g. { gst: 1, nongst: 2, 'rate:5': 3 }. */
  async taxCleanupOptions() {
    await this.openMultiEdit()
    const out = {}
    for (const option of await this.id('multi-edit').locator('label[data-testid^="tax-cleanup-"]').all()) {
      const testId = await option.getAttribute('data-testid')
      out[testId.slice('tax-cleanup-'.length)] = num(await option.getByTestId('tax-cleanup-count').innerText())
    }
    await this.closeMultiEdit()
    return out
  }

  /** Open Multi Edit, set the given options ('gst', 'nongst', 'rate:<n>') ticked (removes their
   *  rows) or unticked (brings back the rows Multi Edit removed), then close it. */
  async setTaxRemoved(removed, ...keys) {
    await this.openMultiEdit()
    for (const key of keys) {
      await this.id(`tax-cleanup-${key}`).locator('input').setChecked(removed)
    }
    await this.closeMultiEdit()
  }

  async removeByTax(...keys) {
    await this.setTaxRemoved(true, ...keys)
  }

  async restoreByTax(...keys) {
    await this.setTaxRemoved(false, ...keys)
  }

  /** Multi Edit's ticked options. */
  async taxRemovedKeys() {
    await this.openMultiEdit()
    const out = []
    for (const option of await this.id('multi-edit').locator('label[data-testid^="tax-cleanup-"]').all()) {
      if (await option.locator('input').isChecked()) {
        out.push((await option.getAttribute('data-testid')).slice('tax-cleanup-'.length))
      }
    }
    await this.closeMultiEdit()
    return out
  }

  /** Multi Edit → Rate Edit: apply `pct` (positive lowers every rate, negative raises it,
   *  0 puts the rates back), then close. Returns the "Applied now" text.
   *  base 'valuation': rate = valuation rate + `pct`% instead. */
  async setRateEdit(pct, base = 'rate') {
    await this.openMultiEdit()
    await this.id('multi-edit-tab-rate').click()
    await this.id(`rate-edit-base-${base}`).click()
    await this.id('rate-edit-pct').fill(String(pct))
    await this.id('rate-edit-apply').click()
    const applied = await this.id('rate-edit-applied').innerText()
    await this.closeMultiEdit()
    return applied.trim()
  }

  /** Rows below cost after the bill discount, from the warning under Discount (0 when hidden). */
  async discountLossRows() {
    const badge = this.id('discount-loss-rows')
    if (!(await badge.isVisible())) return 0
    return parseInt((await badge.innerText()).replace(/\D+/g, ' ').trim(), 10) || 0
  }

  /** Type a Rate Edit % without applying; returns how many rows it would put below cost. */
  async rateEditLossPreview(pct, base = 'rate') {
    await this.openMultiEdit()
    await this.id('multi-edit-tab-rate').click()
    await this.id(`rate-edit-base-${base}`).click()
    await this.id('rate-edit-pct').fill(String(pct))
    const preview = this.id('rate-edit-loss-preview')
    const n = (await preview.isVisible())
      ? parseInt((await preview.innerText()).replace(/\D+/g, ' ').trim(), 10) || 0
      : 0
    await this.closeMultiEdit()
    return n
  }

  /** Is this row soft-deleted (still listed, marked Deleted)? */
  async isRowDeleted(itemCode, nth = 0) {
    return (await this.row(itemCode, nth).getAttribute('data-deleted')) === '1'
  }

  // ------------------------------------------------------------------ saving

  /** Press Save and return the name ERPNext gave the invoice. Closes the print prompt. */
  async save() {
    const response = this.page.waitForResponse(
      r => /ssplbilling\.api\.sales\.(post|update)_sales_invoice/.test(r.url()) && r.request().method() === 'POST'
    )
    await this.id('btn-save').click()
    const res = await response
    const body = await res.json().catch(() => ({}))
    expect(res.ok(), `Save failed: ${JSON.stringify(body).slice(0, 400)}`).toBeTruthy()
    const name = body.message?.name
    expect(name, `Save returned no document name: ${JSON.stringify(body).slice(0, 400)}`).toBeTruthy()
    if (!this.saved.includes(name)) this.saved.push(name)
    // The print prompt opens after every save; the bot never prints
    await this.page.keyboard.press('Escape')
    return name
  }

  /** Click Save expecting the page to refuse; returns the error window's text and dismisses it. */
  async saveExpectingRefusal() {
    let posted = false
    const watch = r => { if (/sales\.(post|update)_sales_invoice/.test(r.url())) posted = true }
    this.page.on('request', watch)
    await this.id('btn-save').click()
    const text = await this.alertText()
    await this.dismissAlert()
    this.page.off('request', watch)
    expect(posted, 'the refused save must not reach the server').toBe(false)
    return text
  }

  // ------------------------------------------------------------------ app error window

  /** Text of the app's error window (the SPA replaces alert() with it). Waits for it to show. */
  async alertText() {
    const message = this.id('app-alert-message')
    await expect(message, 'expected the error window').toBeVisible()
    return (await message.innerText()).trim()
  }

  async dismissAlert() {
    await this.id('app-alert-dismiss').click()
    await expect(this.id('app-alert-message')).toBeHidden()
  }
}

module.exports = { SalesInvoicePage, num }
