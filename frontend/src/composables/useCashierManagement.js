// Data and actions behind Cashier Management. Shared by the desktop page (CashierManagement.vue)
// and the phone page (CashierManagementMobile.vue); each page owns only its layout and navigation.
import { ref, computed, onMounted, onUnmounted, watch } from 'vue'
import { frappeGet, frappePost } from '../api.js'
import { session } from '../session.js'
import { generateCashierReport } from '../services/cashierReportExport.js'
import { formatDMY } from '../utils/date'
import { serverToday, toLocalISO } from '../services/serverTime'
import { getFrappeSocket } from '../services/frappeSocket.js'

export function useCashierManagement() {
  const localStorage = window.localStorage
  const showBoxCash = ref(false)
  const modalTitle = ref('Cashier Opening')

  const inheritedUser = computed(() => {
    const inherited = localStorage.getItem('wb-inherited-user')
    return inherited && inherited !== session.user.value ? inherited : null
  })

  const targetUser = computed(() => localStorage.getItem('wb-inherited-user') || session.user.value)
  const companyName = computed(() => localStorage.getItem('wb-company') || '')

  // ── Date navigation ───────────────────────────────────────────────────────────
  const currentDate = ref(serverToday())
  const isToday = computed(() => currentDate.value === serverToday())

  function shiftDate(days) {
    const d = new Date(currentDate.value + 'T00:00:00')
    d.setDate(d.getDate() + days)
    currentDate.value = toLocalISO(d)
  }

  function formatDateDisplay(dateStr) {
    if (!dateStr) return ''
    const d = new Date(dateStr + 'T00:00:00')
    const weekday = isNaN(d.getTime()) ? '' : d.toLocaleDateString('en-IN', { weekday: 'short' }) + ', '
    return `${weekday}${formatDMY(dateStr, '')}`
  }

  // UPI balances
  const upiOpening = ref(0)
  const upiClosing = ref(0)
  const upiLoading = ref(false)
  const upiAccount = ref(localStorage.getItem('wb-upi') || '')
  const upiDebit = ref(0)

  async function refreshUpi() {
    let account = localStorage.getItem('wb-upi') || ''
    if (!account) return
    // Resolve to full GL account with company tag if needed
    if (!account.includes(' - ')) {
      try {
        const res = await frappeGet('frappe.client.get_list', {
          doctype: 'Account',
          filters: JSON.stringify({ account_name: account, is_group: 0 }),
          fields: ['name'],
          limit_page_length: 1,
        })
        if (res?.[0]?.name) {
          account = res[0].name
          localStorage.setItem('wb-upi', account)
        }
      } catch (e) { console.warn('[Cahier] UPI account resolve failed:', e) }
    }
    upiAccount.value = account
    upiLoading.value = true
    try {
      const res = await frappeGet('ssplbilling.api.cahierlog_api.get_upi_day_balances', { account, date: currentDate.value })
      upiOpening.value = res.opening ?? 0
      upiClosing.value = res.closing ?? 0
      upiDebit.value = res.debit ?? 0
    } catch (e) {
      console.warn('[Cahier] UPI balances fetch failed:', e)
    } finally {
      upiLoading.value = false
    }
  }

  // Live ledger balance (top-right)
  const liveLedgerBalance = ref(0)
  const liveLedgerLoading = ref(false)
  const liveLedgerAccount = ref('')

  async function refreshLiveLedger({ silent = false } = {}) {
    let account = localStorage.getItem('wb-cash') || ''
    if (!account) return
    if (!silent) liveLedgerLoading.value = true
    try {
      // Resolve to full GL account with company tag if not already resolved
      if (!account.includes(' - ')) {
        const res = await frappeGet('frappe.client.get_list', {
          doctype: 'Account',
          filters: JSON.stringify({ account_name: account, account_type: 'Cash', is_group: 0 }),
          fields: ['name'],
          limit_page_length: 1,
        })
        if (res?.[0]?.name) {
          account = res[0].name
          localStorage.setItem('wb-cash', account)
        }
      }
      liveLedgerAccount.value = account
      const params = { account }
      if (!isToday.value) {
        const d = new Date(currentDate.value + 'T00:00:00')
        d.setDate(d.getDate() + 1)
        params.date = toLocalISO(d)
      }
      const res = await frappeGet('ssplbilling.api.cahierlog_api.get_cash_ledger_balance', params)
      liveLedgerBalance.value = res.balance ?? 0
    } catch (e) {
      console.warn('[Cahier] Live ledger fetch failed:', e)
    } finally {
      liveLedgerLoading.value = false
    }
  }

  // Contra modal state
  const showContraModal = ref(false)
  const contraEntryType = ref('')
  const contraDiff = ref(0)
  const contraSuccessMsg = ref('')

  // Opening Row State
  const openingTotal = ref(Number(localStorage.getItem('opening_cash') || 0))
  const openingLedger = ref(Number(localStorage.getItem('cash_ledger_balance') || 0))

  // Mid-Day-1 Row State
  const md1Total = ref(Number(localStorage.getItem('md1_cash') || 0))
  const md1Ledger = ref(Number(localStorage.getItem('md1_ledger_balance') || 0))

  // Mid-Day-2 Row State
  const md2Total = ref(Number(localStorage.getItem('md2_cash') || 0))
  const md2Ledger = ref(Number(localStorage.getItem('md2_ledger_balance') || 0))

  // Until a Mid-Day entry is saved, today's row follows the live cash ledger;
  // once saved it shows the balance stored with the entry.
  const md1Saved = ref(false)
  const md2Saved = ref(false)
  const unsavedLedger = computed(() => (isToday.value ? liveLedgerBalance.value : 0))
  const md1LedgerShown = computed(() => (md1Saved.value ? md1Ledger.value : unsavedLedger.value))
  const md2LedgerShown = computed(() => (md2Saved.value ? md2Ledger.value : unsavedLedger.value))

  // Closing Row State
  const closingTotal = ref(Number(localStorage.getItem('closing_cash') || 0))
  const closingLedger = ref(Number(localStorage.getItem('closing_ledger_balance') || 0))

  const dayContras = ref({})

  const openingLocked = ref(0)
  const md1Locked = ref(0)
  const md2Locked = ref(0)
  const closingLocked = ref(0)

  const dayCloseLoading = ref(false)

  async function handleDayClose() {
    dayCloseLoading.value = true
    try {
      await frappePost('ssplbilling.api.cahierlog_api.lock_day_entries', {
        date: currentDate.value,
        user: targetUser.value
      })
      await refreshAll()
    } catch (e) {
      console.warn('[Cahier] lock_day_entries failed:', e)
    } finally {
      dayCloseLoading.value = false
    }
  }

  async function fetchDayContras() {
    const account = localStorage.getItem('wb-cash') || ''
    if (!account) return
    try {
      const res = await frappeGet('ssplbilling.api.cahierlog_api.get_day_contras', {
        account,
        date: currentDate.value
      })
      dayContras.value = res || {}
    } catch (e) {
      console.warn('[Cahier] fetchDayContras failed:', e)
    }
  }


  // Cash Ledger Entries
  const cashLedgerEntries = ref([])
  const cashLedgerOpening = ref(0)
  const cashLedgerEntriesLoading = ref(false)

  async function fetchCashLedgerEntries() {
    let account = localStorage.getItem('wb-cash') || ''
    if (!account) return
    if (!account.includes(' - ')) {
      try {
        const res = await frappeGet('frappe.client.get_list', {
          doctype: 'Account',
          filters: JSON.stringify({ account_name: account, account_type: 'Cash', is_group: 0 }),
          fields: ['name'], limit_page_length: 1,
        })
        if (res?.[0]?.name) { account = res[0].name; localStorage.setItem('wb-cash', account) }
      } catch {}
    }
    cashLedgerEntriesLoading.value = true
    try {
      const res = await frappeGet('ssplbilling.api.cahierlog_api.get_cash_ledger_entries', { account, date: currentDate.value })
      cashLedgerOpening.value = res.opening ?? 0
      cashLedgerEntries.value = res.entries ?? []
    } catch (e) {
      console.warn('[Cahier] fetchCashLedgerEntries failed:', e)
    } finally {
      cashLedgerEntriesLoading.value = false
    }
  }

  const upiLedgerEntries = ref([])
  const upiLedgerOpening = ref(0)
  const upiLedgerLoading = ref(false)

  async function fetchUpiLedgerEntries() {
    let account = localStorage.getItem('wb-upi') || ''
    if (!account) return
    if (!account.includes(' - ')) {
      try {
        const res = await frappeGet('frappe.client.get_list', {
          doctype: 'Account',
          filters: JSON.stringify({ account_name: account, is_group: 0 }),
          fields: ['name'], limit_page_length: 1,
        })
        if (res?.[0]?.name) { account = res[0].name; localStorage.setItem('wb-upi', account) }
      } catch {}
    }
    upiLedgerLoading.value = true
    try {
      const res = await frappeGet('ssplbilling.api.cahierlog_api.get_cash_ledger_entries', { account, date: currentDate.value })
      upiLedgerOpening.value = res.opening ?? 0
      upiLedgerEntries.value = res.entries ?? []
    } catch (e) {
      console.warn('[Cahier] fetchUpiLedgerEntries failed:', e)
    } finally {
      upiLedgerLoading.value = false
    }
  }

  // Today's Bills
  const todayBills = ref([])
  const billsLoading = ref(false)
  const showSeriesFilter = ref(false)
  const selectedSeries = ref([])   // empty = all

  const availableSeries = computed(() => {
    const stored = localStorage.getItem('wb-allowed-series')
    if (stored) { try { return JSON.parse(stored) } catch {} }
    // Derive from bill names as fallback
    const prefixes = new Set()
    for (const bill of todayBills.value) {
      const m = bill.name.match(/^([A-Z]+-[A-Z]+-)/i)
      if (m) prefixes.add(m[1])
    }
    return [...prefixes]
  })

  const filteredBills = computed(() => {
    if (!selectedSeries.value.length) return todayBills.value
    return todayBills.value.filter(bill =>
      selectedSeries.value.some(s => bill.name.startsWith(s))
    )
  })

  const billTotals = computed(() => {
    const t = { cash: 0, upi: 0, card: 0, credit: 0, discount: 0 }
    for (const bill of filteredBills.value) {
      t.cash   += getMopAmount(bill, 'cash')
      t.upi    += getMopAmount(bill, 'upi')
      t.card   += getMopAmount(bill, 'card')
      t.credit += getMopAmount(bill, 'credit')
      t.discount += bill.discount_amount || 0
    }
    return t
  })

  const totalSales = computed(() =>
    filteredBills.value.reduce((s, b) => s + b.grand_total, 0)
  )

  function getMopAmount(bill, type) {
    if (type === 'cash')   return bill.mop_cash || 0
    if (type === 'upi')    return bill.mop_upi || 0
    if (type === 'card')   return bill.mop_card || 0
    if (type === 'credit') return bill.outstanding_amount > 0.01 ? bill.outstanding_amount : 0
    return 0
  }

  async function fetchTodayBills() {
    billsLoading.value = true
    try {
      // Gather allowed series from localStorage
      let seriesList = []
      const allowedRaw = localStorage.getItem('wb-allowed-series')
      if (allowedRaw) {
        try { seriesList = JSON.parse(allowedRaw) } catch { seriesList = [] }
      }
      if (!seriesList.length) {
        const s = localStorage.getItem('wb-series')
        if (s) seriesList = [s.split('.')[0]]  // "SSPL-SI-.YYYY.-" → "SSPL-SI-"
      }
      if (!seriesList.length) return

      const cashAcc = localStorage.getItem('wb-cash') || ''
      const upiAcc = localStorage.getItem('wb-upi') || ''
      const cardAcc = localStorage.getItem('wb-card') || ''
      const discAcc = localStorage.getItem('wb-discount-account') || ''

      const res = await frappeGet('ssplbilling.api.cahierlog_api.get_today_bills', {
        date: currentDate.value,
        series_list: JSON.stringify(seriesList),
        cash_account: cashAcc,
        upi_account: upiAcc,
        card_account: cardAcc,
        discount_account: discAcc,
        company: localStorage.getItem('wb-company') || '',
      })
      todayBills.value = res || []
    } catch (e) {
      console.warn('[Cahier] fetchTodayBills failed:', e)
    } finally {
      billsLoading.value = false
    }
  }

  async function exportToExcel() {
    const types = ['Opening', 'Mid-Day-1', 'Mid-Day-2', 'Closing']
    const docs = {}

    await Promise.all(types.map(async t => {
      try {
        const res = await frappeGet('ssplbilling.api.cahierlog_api.get_cashier_opening', {
          date: currentDate.value,
          user: targetUser.value,
          opening_or_closing: t
        })
        docs[t] = res?.message || res
      } catch (e) { console.warn(`[Cahier] Export ${t} fetch failed:`, e) }
    }))

    // Ensure latest ledger entries are fetched
    await Promise.all([fetchCashLedgerEntries(), fetchUpiLedgerEntries()])

    generateCashierReport({
      date: currentDate.value,
      docs,
      bills: filteredBills.value,
      ledgerEntries: cashLedgerEntries.value,
      ledgerOpening: cashLedgerOpening.value,
      upiLedgerEntries: upiLedgerEntries.value,
      upiLedgerOpening: upiLedgerOpening.value,
      metadata: {
        billerName: inheritedUser.value || session.fullName.value || session.user.value || '',
        warehouse: localStorage.getItem('wb-warehouse') || '',
        cashAccount: localStorage.getItem('wb-cash') || '',
        upiAccount: localStorage.getItem('wb-upi') || '',
        costCenter: localStorage.getItem('wb-cost-center') || ''
      },
      getMopAmount
    })
  }

  async function refreshEverything() {
    await Promise.all([refreshAll(), refreshLiveLedger(), refreshUpi(), fetchTodayBills(), fetchCashLedgerEntries(), fetchUpiLedgerEntries(), fetchDayContras()])
  }

  onMounted(refreshEverything)

  // Keep the live balance current: a cash posting pushes ledger_balances,
  // and the timer covers a dropped socket or an account that is not pushed.
  const LIVE_REFRESH_MS = 30000
  let liveTimer = null
  let liveSocket = null

  function refreshLiveSilently() {
    if (isToday.value && !document.hidden) refreshLiveLedger({ silent: true })
  }

  function onLedgerBalances(data) {
    if (data?.ledgers?.some(l => l.name === liveLedgerAccount.value)) refreshLiveSilently()
  }

  onMounted(() => {
    liveSocket = getFrappeSocket()
    liveSocket?.on('ledger_balances', onLedgerBalances)
    liveTimer = setInterval(refreshLiveSilently, LIVE_REFRESH_MS)
    document.addEventListener('visibilitychange', refreshLiveSilently)
  })

  onUnmounted(() => {
    liveSocket?.off('ledger_balances', onLedgerBalances)
    clearInterval(liveTimer)
    document.removeEventListener('visibilitychange', refreshLiveSilently)
  })

  watch(currentDate, async () => {
    selectedSeries.value = []
    await refreshEverything()
  })

  function openModal(title) {
    modalTitle.value = title
    showBoxCash.value = true
  }

  async function refreshAll() {
    const today = currentDate.value
    const account = localStorage.getItem('wb-cash') || ''
    const user = targetUser.value

    // Fetch Opening
    try {
      const res = await frappeGet('ssplbilling.api.cahierlog_api.get_cahier_totals', {
        date: today, op_type: 'Opening', account, user
      })
      openingTotal.value = res.total || 0
      openingLedger.value = res.cash_ledger_balance || 0
      openingLocked.value = res.is_locked || 0
      localStorage.setItem('opening_cash', String(openingTotal.value))
      localStorage.setItem('wb-opening-box-cash', String(openingTotal.value))
      localStorage.setItem('cash_ledger_balance', String(openingLedger.value))
    } catch (e) { console.warn('[Cahier] Opening fetch failed:', e) }

    // Fetch Mid-Day-1
    try {
      const res = await frappeGet('ssplbilling.api.cahierlog_api.get_cahier_totals', {
        date: today, op_type: 'Mid-Day-1', account, user
      })
      md1Total.value = res.total || 0
      md1Ledger.value = res.cash_ledger_balance || 0
      md1Locked.value = res.is_locked || 0
      md1Saved.value = !!res.saved
      localStorage.setItem('md1_cash', String(md1Total.value))
      localStorage.setItem('md1_ledger_balance', String(md1Ledger.value))
    } catch (e) { console.warn('[Cahier] Mid-Day-1 fetch failed:', e) }

    // Fetch Mid-Day-2
    try {
      const res = await frappeGet('ssplbilling.api.cahierlog_api.get_cahier_totals', {
        date: today, op_type: 'Mid-Day-2', account, user
      })
      md2Total.value = res.total || 0
      md2Ledger.value = res.cash_ledger_balance || 0
      md2Locked.value = res.is_locked || 0
      md2Saved.value = !!res.saved
      localStorage.setItem('md2_cash', String(md2Total.value))
      localStorage.setItem('md2_ledger_balance', String(md2Ledger.value))
    } catch (e) { console.warn('[Cahier] Mid-Day-2 fetch failed:', e) }

    // Fetch Closing
    try {
      const res = await frappeGet('ssplbilling.api.cahierlog_api.get_cahier_totals', {
        date: today, op_type: 'Closing', account, user
      })
      closingTotal.value = res.total || 0
      closingLocked.value = res.is_locked || 0
      if (!isToday.value) {
        const d = new Date(today + 'T00:00:00')
        d.setDate(d.getDate() + 1)
        const balanceRes = await frappeGet('ssplbilling.api.cahierlog_api.get_cash_ledger_balance', {
          account, date: toLocalISO(d)
        })
        closingLedger.value = balanceRes.balance || 0
      } else {
        closingLedger.value = res.cash_ledger_balance || 0
      }
      localStorage.setItem('closing_cash', String(closingTotal.value))
      localStorage.setItem('closing_ledger_balance', String(closingLedger.value))
    } catch (e) { console.warn('[Cahier] Closing fetch failed:', e) }

  }

  // Mid-Day session whose balance update is being confirmed; empty = no window
  const balanceUpdateSession = ref('')

  // Same limits as the entry window: saved, not locked, not adjusted
  const md1CanUpdate = computed(() => md1Saved.value && !md1Locked.value && !dayContras.value['Mid-Day-1'])
  const md2CanUpdate = computed(() => md2Saved.value && !md2Locked.value && !dayContras.value['Mid-Day-2'])

  async function onBalanceUpdated() {
    balanceUpdateSession.value = ''
    await refreshAll()
  }

  async function onBoxCashSaved() {
    await Promise.all([refreshAll(), refreshLiveLedger(), fetchTodayBills(), fetchCashLedgerEntries(), fetchDayContras()])
  }

  function openContra(entryType, diff) {
    contraEntryType.value = entryType
    contraDiff.value = diff
    contraSuccessMsg.value = ''
    showContraModal.value = true
  }

  async function onContraSaved() {
    showContraModal.value = false
    try {
      await frappePost('ssplbilling.api.cahierlog_api.lock_day_entries', {
        date: currentDate.value,
        user: targetUser.value
      })
    } catch (e) {
      console.warn('[Cahier] Auto-locking day entries after contra failed:', e)
    }
    await Promise.all([refreshAll(), refreshLiveLedger(), fetchDayContras()])
    const diff = contraEntryType.value === 'Opening'
      ? openingTotal.value - openingLedger.value
      : closingTotal.value - closingLedger.value
    if (Math.abs(diff) < 0.01) {
      contraSuccessMsg.value = `${contraEntryType.value}: Short or excess is corrected with contra entry.`
      setTimeout(() => { contraSuccessMsg.value = '' }, 6000)
    }
  }

  return {
    showBoxCash, modalTitle, inheritedUser, companyName, currentDate, isToday, shiftDate, formatDateDisplay,
    upiOpening, upiClosing, upiLoading, upiDebit, refreshUpi,
    liveLedgerBalance, liveLedgerLoading, liveLedgerAccount, refreshLiveLedger,
    showContraModal, contraEntryType, contraDiff, contraSuccessMsg,
    openingTotal, openingLedger, md1Total, md1Ledger: md1LedgerShown, md1Saved, md2Total, md2Ledger: md2LedgerShown, md2Saved, closingTotal, closingLedger, closingLocked,
    dayContras, dayCloseLoading, handleDayClose,
    cashLedgerEntries, cashLedgerOpening, cashLedgerEntriesLoading, fetchCashLedgerEntries,
    upiLedgerEntries, upiLedgerOpening, upiLedgerLoading, fetchUpiLedgerEntries,
    todayBills, billsLoading, showSeriesFilter, selectedSeries, availableSeries, filteredBills, billTotals, totalSales,
    getMopAmount, fetchTodayBills, exportToExcel, openModal, onBoxCashSaved, openContra, onContraSaved,
    refreshEverything,
    targetUser, balanceUpdateSession, md1CanUpdate, md2CanUpdate, onBalanceUpdated,
  }
}
