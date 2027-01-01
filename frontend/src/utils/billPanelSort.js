import { serverToday } from '../services/serverTime.js'

/**
 * Order for the "Modify Bills" side panel (Sales Invoice, Purchase Invoice): drafts first,
 * then submitted bills. In both, same-date bills must stay adjacent so the panel's date
 * headers form one bucket per day: dates descending, and within a day drafts newest
 * created first, submitted by bill number descending.
 *
 * hideFuture leaves out submitted bills dated after today (the All dates view).
 */
export function sortBillPanel(list, { hideFuture = false } = {}) {
  const today = serverToday()
  const shown = list.filter(inv => !(hideFuture && inv.docstatus === 1 && inv.posting_date > today))
  return shown.sort((a, b) => {
    const draftA = a.docstatus === 0
    const draftB = b.docstatus === 0
    if (draftA !== draftB) return draftA ? -1 : 1
    const dateA = a.posting_date || a.transaction_date || ''
    const dateB = b.posting_date || b.transaction_date || ''
    if (dateA !== dateB) return dateB.localeCompare(dateA)
    if (draftA) {
      const byCreation = (b.creation || '').localeCompare(a.creation || '')
      if (byCreation) return byCreation
    }
    return b.name.localeCompare(a.name)
  })
}
