// Typing a row number on a selected line opens "Go to Row"; one Enter jumps and opens the code cell.
const { test, expect, env, CUSTOMERS, ITEMS } = require('../../lib/fixtures')

test.describe('Sales Invoice: go to row', () => {
  test('one Enter opens the code cell of the typed row', async ({ invoice, page }) => {
    await invoice.open(env.E2E_SERIES_EXEMPT)
    await invoice.pickCustomer(CUSTOMERS.plain)
    await invoice.addItem(ITEMS.A.code, 2)
    await invoice.addItem(ITEMS.C.code, 5)

    await invoice.row(ITEMS.A.code).focus()

    // Esc cancels and leaves the line selected; arrow keys do not move the line underneath
    await page.keyboard.press('2')
    await expect(page.getByText('Go to Row')).toBeVisible()
    await page.keyboard.press('ArrowDown')
    await page.keyboard.press('Escape')
    await expect(page.getByText('Go to Row')).toBeHidden()
    await expect(invoice.row(ITEMS.A.code)).toBeFocused()

    // Both digits count: 12 is past the end, so it goes to the last row (1 alone would be the first)
    await page.keyboard.press('1')
    await expect(page.getByText('Go to Row')).toBeVisible()
    await page.keyboard.press('2')
    await page.keyboard.press('Enter')

    await expect(page.getByText('Go to Row')).toBeHidden()
    await expect(invoice.id('row-code-input')).toBeFocused()
    await expect(invoice.id('row-code-input')).toHaveValue(ITEMS.C.code)
  })
})
