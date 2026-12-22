/**
 * usePermission.js
 * ─────────────────────────────────────────────────────────────────────
 * Role-based access control using localStorage flags set by GeneralSettings.
 *
 * OVERRIDE: when SSPL Dashboard Tile Access is configured for the user
 * (wb-allowed-tiles-v3 cache written by Dashboard.vue), routes are allowed
 * only for the visible tiles and the role matrix below is bypassed.
 *
 * Flags (set via USER SERIES row in SSPL Billing Settings):
 *   wb-role-admin    = '1' | '0'
 *   wb-role-cashier  = '1' | '0'
 *   wb-role-biller   = '1' | '0'
 *   wb-role-accounts = '1' | '0'  (JournalContraEntry, Reports; all accounts visible)
 *
 * If no flags are set (settings never loaded), defaults to 'admin' so
 * the system admin is never locked out.
 *
 * Permission matrix:
 *   admin    → all routes
 *   accounts → JournalContraEntry, Reports; sees all GL accounts
 *   cashier  → biller routes + CashierDesk, PurchaseSubmit, CustomerLedger, JournalContraEntry
 *   biller   → SalesInvoice, PurchaseInvoice, Quotation, SalesOrderEntry, ParcelAddress, BarcodePrintPage, LoadingReceipt
 */

import { session } from '../session'

// Route names accessible by biller
export const BILLER_ROUTES = new Set([
  'SalesInvoice',
  'MobileBill',
  'PurchaseInvoice',
  'Quotation',
  'SalesOrderEntry',
  'ParcelAddress',
  'BarcodePrintPage',
  'ItemBarcode',
  'LoadingReceipt',
  'CustomerEnquiry',
  'StockReconciliation',
  'DailyReport',
  'StockLedger',
  'StockCheck',
  'StoreTransfer',
  'Repack',
  'OfferDisplay',
  'PurchaseOrder',
  'OrderReminder',
  'LandCostVoucher',
  'Hrms',
  'Employee',
  'Employees',
  'EsslMachines',
  'EsslMapping',
  'EsslAttendance',
  'DeviceUsers',
  'AttendanceChart',
  'ShiftRoaster',
  'Shift',
  'PayrollRun',
  'BatchReports',
  'Competitive',
  'DocumentPrint',
])

// Route names additionally accessible by cashier (beyond biller)
export const CASHIER_EXTRA_ROUTES = new Set([
  'CashierDesk',
  'CashierMobile',
  'PosBilling',
  'PurchaseSubmit',
  'CustomerLedger',
  'PartyBills',
  'JournalContraEntry',
  'CashierManagement',
  'DailyReport',
  'SingleEntry',
  'NamingSettings',
  'Payment',
  'PaytmLink',
  'PaytmUnknown',
  'Expense',
  'IncentiveRedeem',
  'IncentiveEntry',
  'Unreconciled',
  'ChequeRegister',
  'ModifySubmitted',
])

export const CASHIER_ROUTES = new Set([...BILLER_ROUTES, ...CASHIER_EXTRA_ROUTES])

// Routes accessible by accounts role
export const ACCOUNTS_ROUTES = new Set([
  'Payment',
  'PaytmLink',
  'PaytmUnknown',
  'BankStatement',
  'JournalContraEntry',
  'Reports',
  'DailyReport',
  'SingleEntry',
  'IncentiveRedeem',
  'IncentiveEntry',
  'Unreconciled',
  'PurchaseOrder',
  'OrderReminder',
  'AeCompany',
  'ChequeRegister',
  'StoreSalesReport',
  'CostCenterSalesReport',
  'StockStatusReport',
  'StockAgingReport',
  'OutstandingCustomersReport',
  'LedgerSalesPurchaseReport',
  'ItemSalesSummary',
  'StoreWiseItemSales',
  'FastMovingItems',
  'MaterialTransferReport',
  'CashflowReport',
  'RevenueExpenseReport',
  'AccountTree',
  'GeneralLedger',
  'PartyBills',
  'AiChat',
  'Hrms',
  'Employee',
  'Employees',
  'EsslMachines',
  'EsslMapping',
  'EsslAttendance',
  'DeviceUsers',
  'AttendanceChart',
  'ShiftRoaster',
  'Shift',
  'PayrollRun',
  'BatchReports',
])

// Route names accessible by admin (excluding sale, purchase, accounts, ledger, stock, and sspl special sections)
export const ADMIN_ROUTES = new Set([
  'Reports',
  'DailyReport',
  'SSPLBillingSettings',
  'UserCreation',
  'StoreSalesReport',
  'CostCenterSalesReport',
  'StockStatusReport',
  'StockAgingReport',
  'OutstandingCustomersReport',
  'LedgerSalesPurchaseReport',
  'ItemSalesSummary',
  'StoreWiseItemSales',
  'FastMovingItems',
  'MaterialTransferReport',
  'CashflowReport',
  'RevenueExpenseReport',
  'IncentiveLedger',
  'IncentiveEntry',
  'CustomerEnquiry',
  'DiscountRule',
  'ChequeRegister',
  'BatchReports',
  'ModifySubmitted',
  'DocumentPrint',
])

/**
 * Returns the effective role for the current user.
 * Priority: admin > cashier > biller > admin (fallback if nothing set).
 */
/**
 * Returns true if the current user has the Accounts flag enabled.
 */
export function canAccessAccounts() {
  return localStorage.getItem('wb-role-accounts') === '1'
}

/**
 * Returns true if the current user may see buying / purchase prices.
 * Controlled by the "View Purchase Price" checkbox on the user's USER SERIES row
 * in SSPL Billing Settings. Administrator always sees them.
 */
export function canViewPurchasePrice() {
  if (session.user.value === 'Administrator') return true
  return localStorage.getItem('wb-view-purchase-price') === '1'
}

/**
 * Returns true if the user is allowed to modify document/posting dates.
 * Controlled by the "Allow Date Modification" checkbox in SSPL Dashboard Tile Access.
 * If not enabled or not configured, date modification is blocked and only the current date is allowed.
 */
export function canModifyDate() {
  const flag = localStorage.getItem('wb-allow-date-modification')
  if (flag !== null) {
    return flag === '1'
  }
  try {
    const cached = JSON.parse(localStorage.getItem('wb-allowed-tiles-v3') || 'null')
    if (cached && typeof cached.allow_date_modification === 'boolean') {
      return cached.allow_date_modification
    }
  } catch {}
  return false
}

/**
 * Returns a checker telling whether an Account ledger's balance may be shown and its
 * ledger opened. Controlled by "Show Balance for Account Ledgers" in SSPL Dashboard
 * Tile Access; when off, only the user's own accounts from their SSPL Billing Settings
 * User Series row (cash / upi / card / bank / income account) and the accounts listed in
 * the Tile Access record's Balance Visible Accounts table stay visible.
 * Non-Account ledgers are always allowed. Reads localStorage once per call.
 * The real Administrator always sees every balance, even while inheriting a
 * restricted user's settings.
 */
export function accountBalanceChecker() {
  if (['Administrator', 'admin'].includes(session.user.value)) return () => true
  if (localStorage.getItem('wb-show-account-balance') !== '0') return () => true
  const readList = (key) => {
    try {
      const list = JSON.parse(localStorage.getItem(key) || '[]')
      return Array.isArray(list) ? list : []
    } catch { return [] }
  }
  const ownSet = new Set([...readList('wb-balance-accounts'), ...readList('wb-tile-balance-accounts')])
  return (ledger) => !ledger || ledger.type !== 'Account' || ownSet.has(ledger.name)
}

export function getUserRole() {
  const isAdmin    = localStorage.getItem('wb-role-admin')
  const isCashier  = localStorage.getItem('wb-role-cashier')
  const isBiller   = localStorage.getItem('wb-role-biller')
  const isAccounts = localStorage.getItem('wb-role-accounts')

  // If no flags have ever been written, treat as admin (unconfigured system)
  if (isAdmin === null && isCashier === null && isBiller === null && isAccounts === null) return 'admin'

  if (isAdmin    === '1') return 'admin'
  if (isAccounts === '1') return 'accounts'
  if (isCashier  === '1') return 'cashier'
  if (isBiller   === '1') return 'biller'

  // All flags explicitly '0' — fallback to admin to avoid full lockout
  return 'admin'
}

/**
 * Returns the tile ids configured via SSPL Dashboard Tile Access, read from the
 * cache written by Dashboard.vue (wb-allowed-tiles-v3), or null when tile access
 * is not doctype-configured for this user.
 */
function getConfiguredTileIds() {
  try {
    const cached = JSON.parse(localStorage.getItem('wb-allowed-tiles-v3') || 'null')
    return Array.isArray(cached?.tiles) ? cached.tiles : null
  } catch {
    return null
  }
}

/**
 * Returns true if the current user may navigate to the given route name.
 * Dashboard, MobileDashboard and Login are always accessible.
 *
 * When tiles are configured via SSPL Dashboard Tile Access, only the routes of
 * the visible tiles are allowed and the role-based sets below are bypassed.
 * Without a tile configuration, the role-based logic applies as before.
 */
export function getLicenseInfo() {
  try {
    return JSON.parse(localStorage.getItem('ae_license_info') || 'null')
  } catch {
    return null
  }
}

// A developer_mode site gets a synthetic license with no dates on it, so the
// AMC and expiry countdowns have nothing real to report. dev_bypass is the
// authoritative flag; the string checks keep older cached blobs working.
export function isDevLicense(info) {
  if (!info) return false
  return (
    info.dev_bypass === true ||
    info.message === 'Bypassed on Dev Server' ||
    info.customer_name === 'Dev Server (Bypassed)'
  )
}

// HRMS sub-pages are now restricted under the 'hrms' license feature.
export const PUBLIC_HRMS_ROUTES = []

// Tiles that are never gated by the license `features` list (free with every license).
// WhatsApp Link only pairs the OpenWA gateway (System Manager, server-checked); it bills nothing itself.
// WhatsApp Chat is kept out of the licence for now; the server still requires the tile or System Manager.
// Competitive Items only maintains pricelist percentages, so it ships free with every licence.
// Document Print only forwards an uploaded file to a printer, so it is free as well.
const LICENSE_FREE_TILES = new Set(['stock-check', 'whatsapp-link', 'whatsapp-chat', 'competitive', 'document-print'])

// The server expands the signed license (tier token + add-ons, see LICENSE_TIERS /
// LICENSE_FEATURE_CHILDREN in ssplbilling/api/license_api.py) into the exact tile ids
// granted, so riding tiles (Mobile Bill, Cashier Mobile, Paytm, ...) are listed there.
function isLicensedFeature(features, tileId) {
  return features.includes(tileId) || features.includes('*')
}

function getTileIdForRoute(routeName) {
  const hrmsRoutes = [
    'Hrms',
    'Employees',
    'EsslMachines',
    'EsslMapping',
    'EsslAttendance',
    'DeviceUsers',
    'AttendanceChart',
    'ShiftRoaster',
    'Shift',
    'PayrollRun',
  ]
  if (hrmsRoutes.includes(routeName)) return 'hrms'
  if (routeName === 'Employee') return 'employee'

  for (const [tid, rname] of Object.entries(TILE_ROUTE_MAP)) {
    if (rname === routeName) {
      return tid
    }
  }
  return null
}

export function canAccessRoute(routeName) {
  if (!routeName || ['Dashboard', 'MobileDashboard', 'Login'].includes(routeName)) return true
  if (routeName === 'CatalougePage') return canAccessRoute('CatalogueViewer')
  // Phone layout of AI Chat: no tile of its own, rides on the 'ai-chat' tile / licence / role
  if (routeName === 'AiChatMobile') return canAccessRoute('AiChat')
  // Phone layout of Cashier Management: rides on the 'Cashier-Management' tile / licence / role
  if (routeName === 'CashierManagementMobile') return canAccessRoute('CashierManagement')
  if (PUBLIC_HRMS_ROUTES.includes(routeName)) return true

  if (routeName === 'PriceListUpdate') {
    return canAccessTile('purchase-invoice')
  }

  const license = getLicenseInfo()
  if (license) {
    if (!license.valid || license.days_remaining < 0) {
      return false
    }
    if (Array.isArray(license.features)) {
      const tileId = getTileIdForRoute(routeName)
      if (tileId && !LICENSE_FREE_TILES.has(tileId) && !isLicensedFeature(license.features, tileId)) {
        return false
      }
    }
  }

  const role = getUserRole()
  if (role === 'admin') return true

  // The real Administrator keeps SSPL Settings even while inheriting another
  // user's settings, so they can always switch back or fix the configuration.
  if (routeName === 'SSPLBillingSettings' && ['Administrator', 'admin'].includes(session.user.value)) return true

  // Tile access configured → the tile list is the sole authority; the role
  // matrix (and its always-allowed extras) is fully suppressed.
  const tileIds = getConfiguredTileIds()
  if (tileIds) {
    const allowed = new Set(tileIds.map((id) => TILE_ROUTE_MAP[id]).filter(Boolean))
    // Tiles that reach pages indirectly (via search modals) rather than TILE_ROUTE_MAP
    if (tileIds.includes('outstanding-bills')) allowed.add('CustomerLedger')
    // Employees is a sub-page of the HRMS portal and has no tile of its own,
    // so the 'hrms' tile grants it (the 'employee' tile does too, when configured)
    if (tileIds.includes('hrms') || tileIds.includes('employee')) allowed.add('Employees')
    // Same for the eSSL machines list and other HRMS sub-pages — HRMS sub-pages, no tile of their own
    if (tileIds.includes('hrms')) {
      allowed.add('EsslMachines')
      allowed.add('EsslMapping')
      allowed.add('EsslAttendance')
      allowed.add('DeviceUsers')
      allowed.add('AttendanceChart')
      allowed.add('ShiftRoaster')
      allowed.add('Shift')
      allowed.add('PayrollRun')
    }
    if (allowed.has('Reports')) {
      allowed.add('StoreSalesReport')
      allowed.add('CostCenterSalesReport')
      allowed.add('StockStatusReport')
      allowed.add('StockAgingReport')
      allowed.add('OutstandingCustomersReport')
      allowed.add('ItemSalesSummary')
      allowed.add('StoreWiseItemSales')
      allowed.add('FastMovingItems')
      allowed.add('MaterialTransferReport')
      allowed.add('CashflowReport')
      allowed.add('RevenueExpenseReport')
      allowed.add('BatchReports')
    }
    return allowed.has(routeName)
  }

  if (['DailyReport', 'Catelogue', 'CatalogueViewer'].includes(routeName)) return true

  if (role === 'accounts') return ACCOUNTS_ROUTES.has(routeName)
  if (role === 'cashier') return CASHIER_ROUTES.has(routeName)
  if (role === 'biller') return BILLER_ROUTES.has(routeName)
  return false
}

/**
 * Returns true if the current user can access a dashboard tile / sidebar link
 * identified by its route id (path segment, e.g. 'sales', 'cashier').
 */
const TILE_ROUTE_MAP = {
  'stock-check':       'StockCheck',
  'sales':             'SalesInvoice',
  'mobile-bill':       'MobileBill',
  'purchase-invoice':  'PurchaseInvoice',
  'quotation':         'Quotation',
  'hrms':              'Hrms',
  'employee':          'Employee',
  'essl-machines':     'EsslMachines',
  'sales-order':       'SalesOrderEntry',
  'cashier':           'CashierDesk',
  'cashier-mobile':    'CashierMobile',
  'pos':               'PosBilling',
  'purchase-submit':   'PurchaseSubmit',
  'ledger':            'CustomerLedger',
  'general-ledger':    'GeneralLedger',
  'party-bills':       'PartyBills',
  'purchase-order':    'PurchaseOrder',
  'journal-contra':    'JournalContraEntry',
  'stock-reconciliation': 'StockReconciliation',
  'payment':           'Payment',
  'paytm-link':        'PaytmLink',
  'paytm-unknown':     'PaytmUnknown',
  'bank-statement':    'BankStatement',
  'whatsapp-link':     'WhatsAppLink',
  'whatsapp-chat':     'WhatsAppChat',
  'competitive':       'Competitive',
  'document-print':    'DocumentPrint',
  'expense':           'Expense',
  'pricelist-update':  'PriceListUpdate',
  'barcode-print':     'BarcodePrintPage',
  'item-barcode':      'ItemBarcode',
  'incentive-ledger':  'IncentiveLedger',
  'incentive-redeem':  'IncentiveRedeem',
  'incentive-entry':   'IncentiveEntry',
  'reports':           'Reports',
  'store-sale-report': 'StoreSalesReport',
  'cost-center-sale-report': 'CostCenterSalesReport',
  'stock-status-report': 'StockStatusReport',
  'stock-aging-report': 'StockAgingReport',
  'outstanding-customers-report': 'OutstandingCustomersReport',
  'Cashier-Management':'CashierManagement',
  'cancellation':      'Cancellation',
  'modifysubmitted':   'ModifySubmitted',
  'modify-submitted':  'ModifySubmitted',
  'pricing-rules':     'DiscountRule',
  'discount-rules':    'DiscountRule',
  'loading-receipt':   'LoadingReceipt',
  'customer-enquiry':  'CustomerEnquiry',
  'parcel-address':    'ParcelAddress',
  'daily-report':      'DailyReport',
  'stock-ledger':      'StockLedger',
  'payment-reconciliation': 'Payment',
  'store-transfer':    'StoreTransfer',
  'repack':            'Repack',
  'single-entry':      'SingleEntry',
  'naming-settings':   'NamingSettings',
  'invoice-template':  'Dashboard',
  'stock-template':    'Dashboard',
  'ssplbillingsettings': 'SSPLBillingSettings',
  'offer-display':     'OfferDisplay',
  'catelogue':         'Catelogue',
  'catalogueviewer':   'CatalogueViewer',
  'unreconciled':      'Unreconciled',
  'cheques':           'ChequeRegister',
  'ledger-sales-purchase-report': 'LedgerSalesPurchaseReport',
  'item-sales-summary': 'ItemSalesSummary',
  'store-wise-item-sales': 'StoreWiseItemSales',
  'fast-moving-items': 'FastMovingItems',
  'material-transfer-report': 'MaterialTransferReport',
  'land-cost-voucher': 'LandCostVoucher',
  'account-tree':      'AccountTree',
  'batch-reports':     'BatchReports',
  'create-user':       'UserCreation',
  'ai-chat':           'AiChat',
  'order-reminder':    'OrderReminder',
  'ae-company':        'AeCompany',
}

export function canAccessTile(tileId) {
  if (tileId === 'pricelist-update') {
    return canAccessTile('purchase-invoice')
  }

  const license = LICENSE_FREE_TILES.has(tileId) ? null : getLicenseInfo()
  if (license) {
    if (!license.valid || license.days_remaining < 0) {
      return false
    }
    if (Array.isArray(license.features) && !isLicensedFeature(license.features, tileId)) {
      return false
    }
  }

  // Tile access configured → membership in the configured list decides,
  // regardless of role flags.
  const tileIds = getConfiguredTileIds()
  if (tileIds) return tileIds.includes(tileId)

  const routeName = TILE_ROUTE_MAP[tileId]
  if (!routeName) return getUserRole() === 'admin'
  return canAccessRoute(routeName)
}
