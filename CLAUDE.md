# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## About

**ssplbilling** is a custom Frappe/ERPNext v16 app for Sundaram and Sons Private Ltd. It is a Vue 3 SPA layered on top of ERPNext's own doctypes, covering sales, purchase, orders, quotations, cashier/POS, stock, accounts, reports, HRMS attendance and payroll, catalogue/TV display, WhatsApp, Paytm and AI chat. Large codebase: ~90 pages and ~100 API modules, so search before adding a helper or endpoint.

## Repository Layout

Grouped by area, not exhaustive. `frontend/src/router.js` is the authority on routes.

```
ssplbilling/                     ← Frappe app root
├── ssplbilling/                 ← Python package
│   ├── api/                     ← Whitelisted endpoints, one module per area (see "Backend modules")
│   ├── ssplbilling/doctype/     ← Custom doctypes (SSPL Billing Settings, Discount Rule, ...)
│   ├── ssplbilling/page/wholesale_billing/ ← Legacy Frappe desk page
│   ├── patches/v1_0/            ← Migration patches (register in patches.txt)
│   ├── print_templates/, templates/print/ ← Print formats (ledger, catalogue, party history)
│   ├── www/frontend.{html,py}   ← Serves the SPA; reads the Vite manifest to preload chunks
│   ├── hooks.py                 ← doc_events, scheduler jobs, website routes, Custom Field fixtures
│   ├── setup.py                 ← after_install / after_migrate, CUSTOM_FIELDS, DASHBOARD_TILES
│   └── incentive_utils.py
├── e2e/                         ← Tester bot: Playwright tests, own package.json (not in the production build)
│   ├── lib/                     ← SalesInvoicePage.js (page helpers), backend.js, fixtures.js, env.js
│   ├── scripts/seed.py          ← Creates / cleans the bot user and TESTBOT customers + items
│   └── tests/sales-invoice/     ← Scenarios
├── chrome-extension/whatsapp-tab/ ← Browser extension for WhatsApp Web
├── license_features.json        ← License tier / feature map (see `license-tier` skill)
└── frontend/                    ← Vue 3 SPA
    ├── tests/                   ← Standalone Node (.cjs, .mjs) and Python checks
    ├── vite.config.js
    └── src/
        ├── api.js               ← Canonical fetch() transport (frappeGet, frappePost) + domain calls
        ├── api/                 ← customer.js, supplier.js, customerPrice.js
        ├── router.js            ← Routes + login / permission / phone redirects (base: /frontend)
        ├── session.js           ← Auth singleton + tile permission refresh
        ├── encryption.js        ← Price cipher + localStorage defaults
        ├── pages/               ← One .vue per route (see "Pages")
        ├── components/          ← Shared modals, search, editors
        ├── composables/         ← usePermission, useDiscountRules, useItemSync, useLedgerSync, ...
        ├── services/            ← Caches, realtime socket, shortcut manager, server time
        ├── shortcuts/           ← Per-page keyboard shortcut definitions
        ├── styles/              ← Light / dark themes
        └── utils/               ← Pure helpers (date, batch, tax templates, formulas)
```

### Pages (`frontend/src/pages/`)

File names do not always match the route, so check here or in `router.js`.

| Area | Route → file |
|------|--------------|
| Home | `/` Dashboard, `/mobile-dashboard` mobiledashboard, `/login` Login |
| Sales | `/sales` SalesInvoice, `/mobile-bill` mobilebill, `/quotation` Quotation, `/sales-order` SalesOrder, `/customer-enquiry` CustomerEnquiry, `/discount-rules` DiscountRule |
| Cashier | `/cashier` CashierDesk, `/cashier-mobile` Cashiermobile, `/pos` PosBilling, `/Cashier-Management` CashierManagement, `/cashier-management-mobile` CashierManagementMobile (phones are redirected here; both use `composables/useCashierManagement.js`) |
| Purchase | `/purchase-invoice` PurchaseInvoice, `/purchase-submit` PurchaseSubmit, `/purchase-order` PurchaseOrder, `/land-cost-voucher` land_cost_voucher, `/order-reminder` OrderReminder, `/loading-receipt` LoadingReceipt |
| Stock | `/stock-reconciliation` StockReconciliation, `/store-transfer` StoreTransfer, `/repack` Repack, `/stock-check` StockCheck (public), `/pricelist-update` PriceListUpdate, `/item-barcode` ItemBarcode, `/barcode-print` BarcodePrintPage, `/batch-reports` BatchReports |
| Accounts | `/ledger` and `/general-ledger` GeneralLedger, `/payment` paymentv2, `/single-entry` SingleEntry, `/journal-contra` JournalContraEntry, `/expense` expense, `/party-bills` PartyBills, `/unreconciled` unreconciled, `/bank-statement` BankStatement, `/cheques` ChequeRegister, `/account-tree` AccountTree |
| Corrections | `/modifysubmitted` modifysubmitted, `/cancellation` Cancellation |
| Paytm / WhatsApp / AI | `/paytm-link`, `/paytm-unknown`, `/whatsapp-link`, `/whatsapp-chat`, `/ai-chat`, `/ai-chat-mobile` |
| Reports | `/reports` Reports (hub), `/daily-report`, `/cashflow-report`, `/stock-status-report`, `/stock-aging-report` and the other `*Report.vue` / item sales pages |
| HRMS | `/hrms` Hrms (hub) and `/hrms/*`: employees, shifts, eSSL machines / mapping / attendance, payroll |
| Incentives | `/incentive-entry`, `/incentive-ledger`, `/incentive-redeem` |
| Catalogue / TV | `/catalogue-editor` CatalogueEditor; public: `/catalogueviewer`, `/catalougepage/:pageaddress` (route is spelled this way), `/catalogue-cart`, `/catalogue-checkout`, `/tvdisplay`, `/tvlivedisplay/:pageaddress`, `/tvmat/:pageaddress` |
| Settings | `/ssplbillingsettings` SSPLBillingSettings, `/naming-settings` NamingSettings, `/create-user` UserCreation |

Not routed: `WholesaleFastBilling.vue` (retained backup) and `StockLedger.vue`.

## Commands

### Frontend (inside `frontend/`)

```bash
yarn dev        # Dev server on :8080, proxies to Frappe on webserver_port
yarn build      # Production build → ssplbilling/public/frontend/
```

> Vite reads `../../../sites/common_site_config.json` for `webserver_port` and `socketio_port`. The dev server requires `"ignore_csrf": 1` in `site_config.json`. `VITE_HTTPS=1 yarn dev` serves https, which phones need for the camera barcode scanner.

### Frappe / bench (from bench root)

```bash
bench --site <site> migrate                  # Apply DB migrations / fixtures
bench --site <site> build --app ssplbilling  # Build frontend assets
bench start                                  # Start dev server (Frappe + workers)
```

### Python linting / formatting

```bash
pre-commit run --all-files        # ruff, ruff-format, prettier, eslint
```

### Python tests

```bash
bench --site <site> run-tests --app ssplbilling
bench --site <site> run-tests --app ssplbilling --module ssplbilling.ssplbilling.doctype.sspl_billing_settings.test_sspl_billing_settings
```

### End-to-end tests — tester bot (inside `e2e/`)

```bash
npm test                              # all scenarios, headless, ~5 min
npm test -- tests/sales-invoice       # Sales Invoice scenarios only
npm test -- -g "modifier"             # scenarios whose name matches
npm run clean                         # delete drafts a crashed run left behind
npm run seed                          # (re)create the bot user + TESTBOT data, rewrite e2e/.env
```

> Playwright drives the built SPA at `/frontend` on the dev site, so `bench start` must be running and `yarn build` must have been run after the last Vue change. `e2e/` has its own `package.json` (never installed by the production image) and refuses non-local sites. See `e2e/README.md`.

## Architecture

### Billing workflow (two-step)

1. **`SalesInvoice.vue`** (`/sales`): operator picks customer, scans/searches items and saves a **Draft** Sales Invoice through `sales.post_sales_invoice` / `sales.update_sales_invoice`.
2. **`CashierDesk.vue`** (`/cashier`): cashier picks a draft, enters the payment split and submits through `submitInvoiceWithPayment` → `cashier_api.submit_invoice_with_payment`. `PosPaymentPanel.vue` uses the same endpoint.

### Transport

- **`frontend/src/api.js`** is canonical: `frappeGet` / `frappePost` plus domain functions. Import it relatively (`'../api.js'`). Use it for new code; some pages also call `frappeGet` / `frappePost` with the method path directly.
- **`frontend/src/services/dashboard.js`** holds the `dashboardApi` object (settings, users, series).

### Backend modules (`ssplbilling/api/`)

| Area | Modules |
|------|---------|
| Sales | `sales` (Sales Invoice list / save), `salesinvoice_api` (customer details, series, e-way bill, edit lock), `SaleEntry_api` (older save endpoints, still used by `Gstbillcreator.vue`, plus Sales Invoice hooks), `sales_order_api`, `quotation_api`, `enquiry_api`, `discount_rule_api`, `customer_pricing_api` |
| Cashier | `cashier_api`, `cashier_mirroring_api`, `cahierlog_api` (opening cash, spelled this way) |
| Purchase | `purchase_api`, `purchase_order_api`, `purchase_mirror_api`, `order_reminder_api`, `loading_receipt_api` |
| Items / stock | `item_api`, `itemsearch_api`, `pricelist_api`, `batch_api`, `barcode_api`, `stock_utils`, `stock_check_api`, `stock_reconciliation_api`, `storetransfer_api`, `repack_api` |
| Parties | `customersearch_api`, `supplier_creator_api`, `party_bills_api`, `party_link_api`, `party_bank_api`, `parcel_address_api` |
| Accounts | `ledger_api`, `ledgerentry_api`, `ledger_utils`, `payment_api`, `paymentv2_api`, `single_entry_api`, `journalcontra_api`, `expense_api`, `reconcile_api`, `outstanding_api`, `bank_statement_api`, `cheque_api`, `automatic_entries_api` |
| Corrections | `modify_submitted_api`, `cancellation_api`, `mirror_error_log` |
| GST | `gst_api`, `e_invoice_api`, `ewaybill_api` |
| Reports | `reports_api`, `daily_report_api` |
| Integrations | `whatsapp_api`, `whatsapp_scheduler`, `paytm_api`, `paytm_unknown_api`, `mqtt_api`, `email_api` |
| AI chat | `ai_chat_api`, `ai_chat_tools`, `ai_chat_runner*`, `ai_chat_quick`, `ai_chat_cache`, `ai_chat_export` |
| HRMS | `employee_api`, `essl_*_api`, `shift_api`, `shift_resolver`, `payroll_api`, `hours_pay`, `salary_*` |
| Catalogue | `offer_api`, `offer_sync`, `catalogue_order_api`, `competitive_api` |
| Platform | `dashboard_api` (settings, series, tiles), `auth_api`, `license_api`, `tab_session_api`, `print_preview_api`, `document_print_api` |
| Realtime push | `panel_sync`, `ledger_sync`, `offer_sync` (called from `hooks.py` doc_events) |

`inspect_si`, `reproduce_error`, `verify_fix`, `test_fix`, `test_script` and `test_series` are one-off debugging scripts, not endpoints.

### State management

No global store. Each entry page owns its own form state; shared logic lives in `composables/` and `services/` (several are module-level singletons). `useBilling.js` is used only by the unrouted `WholesaleFastBilling.vue`.

### Caching and realtime sync

- **IndexedDB** stores in `services/*Store.js`: items (`itemCacheStore`), ledgers (`ledgerCacheStore`: customers, suppliers, employees, accounts), batches, item attributes, competitive items, attendance. Search reads the in-memory caches `itemCache.js` / `ledgerCache.js`, which these stores persist.
- **Live updates**: `hooks.py` doc_events publish socket events (`ledger_update`, `bill_panel_update`, `item_price_update`, ...). `useItemSync`, `useLedgerSync` and `useBillPanelSync` apply them through `services/frappeSocket.js`.
- **Item sync schema**: `SYNC_SCHEMA` in `services/itemCache.js` must match `ITEM_SYNC_SCHEMA` in `api/itemsearch_api.py`.
- **localStorage**: settings and defaults use `wb-*` keys; `seriesCache.js` and `billPanelCache.js` also live there.

### Encryption / settings

**`encryption.js`** maps price digits to configurable letters (cipher in `localStorage['wb-cipher']`; blank means plain rates). It also exports `getDefaultTaxRate`, `getDefaultWarehouse`, `getDefaultPriceList`, `getDefaultSeries`, `getFloatPrecision`.

### Authentication and permissions

`router.beforeEach` skips routes with `meta.public`, then runs `session.init()` (redirects to `/login`), sends website users to the catalogue viewer, starts the tab session (license tab limit), and checks `canAccessRoute()` in `composables/usePermission.js`. Access comes from **SSPL Dashboard Tile Access** when configured, otherwise from the role flags (`wb-role-*`). Phones are redirected to the mobile dashboard, mobile AI chat and mobile cashier management.

### Keyboard shortcuts

Define them in `src/shortcuts/` and register with `useShortcuts` from `services/shortcutManager.js`. Priority is subwindow, then page, then global; modals call `useSubwindow()` to block the page underneath.

### Dates

Use `services/serverTime.js` (`serverToday`, `serverNow`), not `new Date()`, for business dates. Display with `formatDMY` from `utils/date.js`.

### Build output

`vite build` writes to `ssplbilling/public/frontend/`. SPA served at `/frontend` (`createWebHistory('/frontend')`).

## Git Workflow

> **MANDATORY — do this for every task without exception.**

**Step 1 — before touching any file**, run the pre-task checkpoint commit:

```bash
git add -A && git commit -m "chore: checkpoint before <brief description of upcoming task>"
```

**Step 2 — after the task is fully done**, run the post-task commit:

```bash
git add -A && git commit -m "<type>: <description of what was done>"
```

Both commits are required for every task, no matter how small. The before-commit captures the baseline; the after-commit records the change. Skipping either is not allowed.

Use conventional commit types: `feat`, `fix`, `refactor`, `chore`, `docs`, `style`, `test`.

## Testing After Sales Invoice Changes

> **MANDATORY — after editing `frontend/src/pages/SalesInvoice.vue`, `components/Item_Invoice_Template.vue`, `Userseries.vue`, `CustomerSearchModal.vue`, `Warning.vue`, `ErrorWindow.vue`, `composables/useDiscountRules.js` or the save endpoints in `ssplbilling/api/sales.py`, follow the `sales-invoice-test` skill (`.claude/skills/sales-invoice-test/SKILL.md`).**
> Ask before running the tester bot (~5 min); never run it unasked. Report `passed / total`, or "tester bot not run" — never imply it passed. Never remove or rename a `data-testid` without updating `e2e/lib/`.

## Response Format

> **MANDATORY — include this at the end of every response that changes files.**

After completing a task, always include a line-count table for every affected file:

| File | Before | After | +/- |
|------|--------|-------|-----|
| `path/to/file.vue` | 210 | 245 | +35 |

Use `wc -l` to get accurate counts. Never estimate or skip this table.

## Clear Chat After Each Task

> **MANDATORY — at the end of every completed task, ask the user to clear the chat.**

Make it the last line of the final response, after the commit and the line-count table: "Task done. Clear the chat with `/clear` before the next task?" Ask in plain text (not `AskUserQuestion`); only the user can run `/clear`. Do not ask mid-task or while waiting on an answer from the user.

## Adding a New Page

> **MANDATORY — use the `new-page` skill (`.claude/skills/new-page/SKILL.md`) for every new page or sub-page.**
> A tiled page is not done until its tile is registered (`DASHBOARD_TILES`, `allTiles`, `TILE_ROUTE_MAP`) and its license tier is set in the app AND in `/home/erpdev/license_gen`. Ask bucket + license tier with `AskUserQuestion` before writing code.

## Key Conventions

- **Python style**: ruff, `line-length = 110`, tab indentation, `target-version = "py314"`, double-quote strings.
- **JS/Vue style**: prettier + eslint. Tailwind utility classes via `frappe-ui`'s Tailwind preset.
- **Frappe patterns**: All Python API functions must be `@frappe.whitelist()`. Use `frappe.get_cached_doc` for performance. Avoid raw SQL except when Frappe ORM is insufficient.
- **Backup files**: The repo contains `.bak`, `.bak1`, `.py1`, `.js1` files — do not delete or confuse them with active source files.
- **SSPL Billing Settings** is a Single DocType with a `billing_series` child table (each row: `series`, `print_format`, `price_list`, `tax_template`, `tax_type_incl`, `is_return`). Fetched via `fetchBillingSettings()` in `api.js`.
