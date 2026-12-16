// Replacing a row's item asks first, on new bills and in Modify Bill, with No as the default.
const { test, expect, env, CUSTOMERS, ITEMS } = require('../../lib/fixtures')

async function openSavedBill(invoice) {
  await invoice.open(env.E2E_SERIES_EXEMPT)
  await invoice.pickCustomer(CUSTOMERS.plain)
  await invoice.addItem(ITEMS.A.code, 2)
  await invoice.addItem(ITEMS.C.code, 5)
  const name = await invoice.save()
  await invoice.openSaved(name)
  return name
}

const savedItems = async (backend, name) =>
  (await backend.getSalesInvoice(name)).items.map(i => [i.item_code, i.qty, i.rate])

test.describe('Sales Invoice: item change', () => {
  test('No is the default and keeps the item', async ({ invoice, backend, page }) => {
    const name = await openSavedBill(invoice)
    await invoice.changeRowItem(ITEMS.A.code, ITEMS.B.code)

    await expect(invoice.id('warning-cancel')).toBeFocused()
    await page.keyboard.press('Enter')
    await expect(invoice.id('warning-cancel')).toBeHidden()
    await expect(invoice.row(ITEMS.B.code)).toHaveCount(0)

    await invoice.save()
    expect(await savedItems(backend, name)).toEqual([
      [ITEMS.A.code, 2, ITEMS.A.wholesale],
      [ITEMS.C.code, 5, ITEMS.C.wholesale],
    ])
  })

  test('Yes changes the item and reprices the row', async ({ invoice, backend }) => {
    const name = await openSavedBill(invoice)
    await invoice.changeRowItem(ITEMS.A.code, ITEMS.B.code)
    await invoice.id('warning-confirm').click()
    await expect(invoice.row(ITEMS.B.code)).toHaveCount(1)

    await invoice.save()
    expect(await savedItems(backend, name)).toEqual([
      [ITEMS.B.code, 2, ITEMS.B.wholesale],
      [ITEMS.C.code, 5, ITEMS.C.wholesale],
    ])
  })

  test('a code typed but not entered is not saved', async ({ invoice, backend }) => {
    const name = await openSavedBill(invoice)
    await invoice.typeRowCode(ITEMS.A.code, ITEMS.B.code)
    await invoice.save()
    expect((await savedItems(backend, name))[0][0]).toBe(ITEMS.A.code)
  })

  test('a new bill asks too: No selects the line, Yes changes the item', async ({ invoice }) => {
    await invoice.open(env.E2E_SERIES_EXEMPT)
    await invoice.pickCustomer(CUSTOMERS.plain)
    await invoice.addItem(ITEMS.A.code, 2)
    await invoice.changeRowItem(ITEMS.A.code, ITEMS.B.code)
    await invoice.id('warning-cancel').click()
    await expect(invoice.id('warning-cancel')).toBeHidden()
    await expect(invoice.row(ITEMS.A.code)).toBeFocused()

    await invoice.changeRowItem(ITEMS.A.code, ITEMS.B.code)
    await invoice.id('warning-confirm').click()
    await expect(invoice.row(ITEMS.B.code)).toHaveCount(1)
    // The row is still being edited (cursor in qty), so read only its rate cell
    await expect(invoice.row(ITEMS.B.code).getByTestId('row-rate')).toContainText(String(ITEMS.B.wholesale))
  })
})
