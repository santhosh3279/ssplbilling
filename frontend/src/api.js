/**
 * api.js
 * ─────────────────────────────────────────────────────────────────────────────
 * Centralised ERPNext / Frappe API service layer.
 * All functions are async and throw on failure so callers can
 * handle errors with try / catch.
 * ─────────────────────────────────────────────────────────────────────────────
 *
 * FRAPPE CALL PATTERNS USED
 * ─────────────────────────
 *  GET  /api/method/frappe.client.get_list?doctype=...&fields=...&filters=...
 *  GET  /api/method/frappe.client.get_meta?doctype=...
 *  POST /api/method/frappe.model.get_series_name  { series }
 *  POST /api/method/frappe.client.insert          { doc }
 *
 * CSRF token is automatically injected from window.csrf_token
 * which Frappe populates on every page load.
 */

// ─── Low-level transport ──────────────────────────────────────────────────────

function csrfToken() {
  return window.csrf_token ?? "fetch";
}

function postHeaders() {
  return {
    "Content-Type": "application/json",
    "X-Frappe-CSRF-Token": csrfToken(),
  };
}

/** Parse Frappe's exc field into a human-readable string (last line only) */
function parseExc(exc) {
  if (!exc) return "Unknown server error";
  try {
    const lines = JSON.parse(exc);
    const text = Array.isArray(lines) ? lines.join("\n") : String(lines);
    // Return only the last meaningful line (the exception message)
    return lastLine(text);
  } catch {
    return lastLine(String(exc));
  }
}

/** Last non-empty line of a traceback, with the exception's module path stripped */
function lastLine(text) {
  const line = text.split("\n").map((l) => l.trim()).filter(Boolean).pop();
  if (!line) return "Unknown error";
  // "frappe.exceptions.ValidationError: msg" → "ValidationError: msg"
  return line.replace(/^[\w.]+\.(\w*(?:Error|Exception)\b)/, "$1");
}

/** Show only the exception message in a browser alert (never the traceback) */
function alertPostError(context, message) {
  window.alert(`ERROR — ${context}\n\n${message}`);
}

/**
 * GET a Frappe whitelisted method.
 * @param {string} method  e.g. "frappe.client.get_list"
 * @param {Object} params  key-value pairs; objects/arrays will be JSON-stringified
 */
export async function frappeGet(method, params = {}) {
  const qs = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    qs.set(k, typeof v === "object" ? JSON.stringify(v) : String(v));
  }
  const res = await fetch(`/api/method/${method}?${qs}`, {
    headers: { "X-Frappe-CSRF-Token": csrfToken() },
  });
  if (!res.ok) {
    // `status` lets a caller treat a 429 (rate limited) as a pause instead of a failure
    const err = new Error(`HTTP ${res.status} — ${res.statusText}`);
    err.status = res.status;
    throw err;
  }
  const json = await res.json();
  if (json.exc) throw new Error(parseExc(json.exc));
  return json.message ?? json;
}

/**
 * POST to a Frappe whitelisted method.
 * On any error only the exception message is shown in a browser alert before throwing.
 */
export async function frappePost(method, body = {}, { silent = false } = {}) {
  // `silent` suppresses the built-in alert so the caller can present the failure
  // itself (still throws — the caller must catch).
  const reportError = (msg) => { if (!silent) alertPostError(method, msg); };
  let res;
  try {
    res = await fetch(`/api/method/${method}`, {
      method: "POST",
      headers: postHeaders(),
      body: JSON.stringify(body),
    });
  } catch (networkErr) {
    const msg = `Network error: ${networkErr.message}`;
    reportError(msg);
    throw new Error(msg);
  }

  if (!res.ok) {
    let detail = `HTTP ${res.status} — ${res.statusText}`;
    try {
      const errJson = await res.clone().json();
      if (errJson.exc) {
        detail += "\n\n" + parseExc(errJson.exc);
      } else if (errJson.message) {
        detail += "\n\n" + JSON.stringify(errJson.message, null, 2);
      } else {
        detail += "\n\n" + JSON.stringify(errJson, null, 2);
      }
    } catch {
      try { detail += "\n\n" + (await res.text()); } catch { /* ignore */ }
    }
    reportError(detail);
    const error = new Error(detail);
    error.status = res.status;
    throw error;
  }

  const json = await res.json();
  if (json.exc) {
    const shortMsg = parseExc(json.exc);
    reportError(shortMsg);
    throw new Error(shortMsg);
  }
  return json.message ?? json;
}

// ─── Naming Series ─────────────────────────────────────────────────────────────

/**
 * Fetch the naming_series options defined on Sales Invoice.
 *
 * FRAPPE CALL:
 *   frappe.client.get_meta("Sales Invoice")
 *   → meta.fields.find(f => f.fieldname === "naming_series").options
 *
 * @returns {Promise<string[]>}  e.g. ["SINV-.YYYY.-", "WINV-.YYYY.-"]
 */
export async function fetchNamingSeries() {
  try {
    const meta = await frappeGet("frappe.client.get_meta", {
      doctype: "Sales Invoice",
    });
    const field = (meta?.fields ?? []).find(
      (f) => f.fieldname === "naming_series"
    );
    if (field?.options) {
      return field.options
        .split("\n")
        .map((s) => s.trim())
        .filter(Boolean);
    }
  } catch (e) {
    console.warn("[api] fetchNamingSeries fallback:", e.message);
  }
  return ["SINV-.YYYY.-", "WINV-.YYYY.-"];
}

/**
 * Preview the NEXT invoice number for a given naming series.
 *
 * FRAPPE CALL:
 *   frappe.model.get_series_name({ series })
 *
 * @returns {Promise<string>}
 */
export async function previewNextInvoiceNo(series) {
  try {
    const result = await frappePost("frappe.model.get_series_name", { series });
    return result ?? "Auto";
  } catch {
    return "Auto";
  }
}

// ─── Barcode & Item Lookup ─────────────────────────────────────────────────────

/**
 * Resolve a barcode string to an item_code.
 * Checks Item Barcode child table first, then falls back to direct item_code match.
 *
 * FRAPPE CALLS:
 *   frappe.client.get_list("Item Barcode", { filters: [["barcode","=",barcode]] })
 *   frappe.client.get_list("Item",         { filters: [["item_code","=",barcode]] })
 *
 * @param {string} barcode
 * @returns {Promise<string|null>}  item_code or null if not found
 */
export async function resolveBarcode(barcode) {
  // 1. Item Barcode child table lookup
  const bcRows = await frappeGet("frappe.client.get_list", {
    doctype: "Item Barcode",
    fields: ["parent"],
    filters: [["barcode", "=", barcode]],
    limit_page_length: 1,
  });
  if (bcRows.length) return bcRows[0].parent;

  // 2. Direct item_code match
  const items = await frappeGet("frappe.client.get_list", {
    doctype: "Item",
    fields: ["item_code"],
    filters: [
      ["item_code", "=", barcode],
      ["disabled", "=", 0],
    ],
    limit_page_length: 1,
  });
  return items.length ? items[0].item_code : null;
}

/**
 * Search items by item_code OR item_name (parallel queries, deduplicated).
 *
 * FRAPPE CALLS (parallel):
 *   frappe.client.get_list("Item", { filters: [["item_code","like","%q%"]] })
 *   frappe.client.get_list("Item", { filters: [["item_name","like","%q%"]] })
 *
 * @returns {Promise<Array<{item_code: string, item_name: string}>>}
 */
export async function searchItems(query) {
  if (!query?.trim()) return [];
  const q = query.trim();

  const [byCode, byName] = await Promise.all([
    frappeGet("frappe.client.get_list", {
      doctype: "Item",
      fields: ["item_code", "item_name"],
      filters: [
        ["item_code", "like", `%${q}%`],
        ["disabled", "=", 0],
      ],
      limit_page_length: 25,
    }),
    frappeGet("frappe.client.get_list", {
      doctype: "Item",
      fields: ["item_code", "item_name"],
      filters: [
        ["item_name", "like", `%${q}%`],
        ["disabled", "=", 0],
      ],
      limit_page_length: 25,
    }),
  ]);

  const seen = new Set();
  return [...byCode, ...byName].filter((i) => {
    if (seen.has(i.item_code)) return false;
    seen.add(i.item_code);
    return true;
  });
}

/**
 * Fetch the selling price of an item from Item Price.
 *
 * FRAPPE CALL:
 *   frappe.client.get_list("Item Price", {
 *     filters: [item_code, price_list, selling=1],
 *     fields: ["price_list_rate"]
 *   })
 *
 * @returns {Promise<number>}
 */
export async function fetchItemPrice(
  itemCode,
  priceList = "Standard Selling",
  uom = null
) {
  try {
    const filters = [
      ["item_code", "=", itemCode],
      ["price_list", "=", priceList],
      ["selling", "=", 1],
      ["batch_no", "is", "not set"],
    ];
    if (uom) filters.push(["uom", "=", uom]);
    
    const rows = await frappeGet("frappe.client.get_list", {
      doctype: "Item Price",
      fields: ["price_list_rate"],
      filters: filters,
      limit_page_length: 1,
      order_by: "valid_from desc",
    });
    
    if (rows.length) return Number(rows[0].price_list_rate);
    
    // If not found with specific UOM, try without UOM filter
    if (uom) {
      const rowsAnyUom = await frappeGet("frappe.client.get_list", {
        doctype: "Item Price",
        fields: ["price_list_rate"],
        filters: [
          ["item_code", "=", itemCode],
          ["price_list", "=", priceList],
          ["selling", "=", 1],
          ["uom", "=", ""],
          ["batch_no", "is", "not set"],
        ],
        limit_page_length: 1,
        order_by: "valid_from desc",
      });
      return rowsAnyUom.length ? Number(rowsAnyUom[0].price_list_rate) : 0;
    }
    
    return 0;
  } catch {
    return 0;
  }
}

/**
 * Fetch available stock (sum of actual_qty across all Bin rows).
 *
 * FRAPPE CALL:
 *   frappe.client.get_list("Bin", {
 *     filters: [["item_code","=",itemCode]],
 *     fields: ["actual_qty","warehouse"]
 *   })
 *
 * @returns {Promise<number>}
 */
export async function fetchItemStock(itemCode, warehouse = null) {
  try {
    const filters = [["item_code", "=", itemCode]];
    if (warehouse) filters.push(["warehouse", "=", warehouse]);

    const bins = await frappeGet("frappe.client.get_list", {
      doctype: "Bin",
      fields: ["actual_qty", "warehouse"],
      filters,
      limit_page_length: 100,
    });
    return bins.reduce((s, b) => s + Number(b.actual_qty || 0), 0);
  } catch {
    return 0;
  }
}

/**
 * Fetch available stock summed across a specific list of warehouses.
 * Pass an empty array to sum all warehouses.
 *
 * @param {string} itemCode
 * @param {string[]} warehouses  e.g. ["Stores - SSPL", "Finished Goods - SSPL"]
 * @returns {Promise<number>}
 */
export async function fetchItemStockForWarehouses(itemCode, warehouses = []) {
  try {
    const filters = [["item_code", "=", itemCode]];
    if (warehouses.length) filters.push(["warehouse", "in", warehouses]);
    const bins = await frappeGet("frappe.client.get_list", {
      doctype: "Bin",
      fields: ["actual_qty"],
      filters,
      limit_page_length: 100,
    });
    return bins.reduce((s, b) => s + Number(b.actual_qty || 0), 0);
  } catch {
    return 0;
  }
}

/**
 * Convenience: fetch price + stock in parallel.
 * @returns {Promise<{price: number, stock: number}>}
 */
export async function fetchItemDetails(
  itemCode,
  priceList = "Standard Selling",
  warehouse = null
) {
  const [price, stock] = await Promise.all([
    fetchItemPrice(itemCode, priceList),
    fetchItemStock(itemCode, warehouse),
  ]);
  return { price, stock };
}

// ─── SSPL Billing Settings ────────────────────────────────────────────────────

/**
 * Fetch the SSPL Billing Settings Single DocType.
 * Returns the document including the billing_series child table rows,
 * each with: series, print_format, price_list, tax_rate.
 * @returns {Promise<Object>}
 */
export async function fetchBillingSettings(user = null) {
  if (user) {
    return frappeGet('ssplbilling.api.dashboard_api.get_billing_settings', { user })
  }
  return frappeGet('frappe.client.get', {
    doctype: 'SSPL Billing Settings',
    name: 'SSPL Billing Settings',
  })
}

/**
 * Fetch dashboard/billing settings resolved for the current user.
 * 
 * PYTHON CALL: ssplbilling.api.dashboard_api.get_billing_settings
 */
export async function fetchDashboardSettings(user = null, company = undefined) {
  return frappeGet("ssplbilling.api.dashboard_api.get_billing_settings", {
    user,
    company: company || localStorage.getItem("wb-company") || undefined,
  });
}

/**
 * Fetch the dashboard tiles allowed via SSPL Dashboard Tile Access, resolved for the
 * given (inherited) user — admin only; the server falls back to the logged-in user.
 * Returns { configured: bool, tiles: string[]|null }; tiles is null when no
 * user/group record applies and the caller should fall back to role-based filtering.
 *
 * PYTHON CALL: ssplbilling.api.dashboard_api.get_allowed_tiles
 */
export async function fetchAllowedTiles(user = null) {
  return frappeGet("ssplbilling.api.dashboard_api.get_allowed_tiles", user ? { user } : {});
}

// ─── Cashier / Draft Invoice Helpers ─────────────────────────────────────────

/**
 * Fetch all Draft Sales Invoices, optionally filtered by query.
 *
 * PYTHON CALL: ssplbilling.api.cashier_api.get_sales_invoices
 *
 * @param {string} [query]  Search text (invoice name or customer name)
 * @param {number} [limit]  Max rows to return (default 50)
 * @param {string} [postingDate]
 * @returns {Promise<Array<{name,customer,customer_name,posting_date,grand_total,outstanding_amount,docstatus}>>}
 */
export async function fetchDraftInvoices(query = "", limit = 50, postingDate = "", namingSeries = "") {
  const company = localStorage.getItem("wb-company") || "";
  return frappeGet("ssplbilling.api.cashier_api.get_sales_invoices", {
    query,
    limit,
    ...(postingDate && { posting_date: postingDate }),
    ...(namingSeries && { naming_series: namingSeries }),
    ...(company && { company }),
    draft_only: true
  });
}

/**
 * Fetch full details of a single Sales Invoice (must be Draft).
 *
 * PYTHON CALL: ssplbilling.api.cashier_api.get_sales_invoice
 *
 * @param {string} invoiceName
 * @returns {Promise<Object>}  Invoice doc with items array
 */
export async function getInvoiceDetails(invoiceName) {
  return frappeGet("ssplbilling.api.cashier_api.get_sales_invoice", {
    invoice_name: invoiceName,
  });
}

/**
 * Submit a Draft Sales Invoice and create Payment Entry(ies).
 *
 * PYTHON CALL: ssplbilling.api.cashier_api.submit_invoice_with_payment
 *
 * @param {{invoice_name: string, cash_amount: number, upi_amount: number}} payload
 * @returns {Promise<{invoice_name, payment_entries, grand_total, status}>}
 */
export async function submitInvoiceWithPayment(payload) {
  return frappePost("ssplbilling.api.cashier_api.submit_invoice_with_payment", {
    data: JSON.stringify(payload),
  });
}

/**
 * Fetch GL Entry rows for a ledger (Customer, Supplier, or Account) with running balance.
 *
 * @param {string} ledgerName
 * @param {string} ledgerType  'Customer', 'Supplier', or 'Account'
 * @param {string} fromDate    ISO date
 * @param {string} toDate      ISO date
 */
export async function fetchLedger(ledgerName, ledgerType, fromDate, toDate) {
  return frappeGet("ssplbilling.api.ledger_api.get_ledger", {
    ledger_name: ledgerName,
    ledger_type: ledgerType,
    from_date: fromDate,
    to_date: toDate,
    company: localStorage.getItem('wb-company') || '',
  });
}

// ─── Customer Ledger ──────────────────────────────────────────────────────────

/**
 * Fetch GL Entry rows for a customer with running balance.
 *
 * PYTHON CALL: ssplbilling.api.ledger_api.get_customer_ledger
 *
 * @param {string} customer   Customer name / ID
 * @param {string} fromDate   ISO date "YYYY-MM-DD"
 * @param {string} toDate     ISO date "YYYY-MM-DD"
 * @returns {Promise<{customer, customer_name, from_date, to_date,
 *   opening_balance, closing_balance, total_debit, total_credit, entries}>}
 */
export async function fetchCustomerLedger(customer, fromDate, toDate) {
  return frappeGet("ssplbilling.api.ledger_api.get_customer_ledger", {
    customer,
    from_date: fromDate,
    to_date: toDate,
    company: localStorage.getItem('wb-company') || '',
  });
}

/**
 * Fetch summary detail for a voucher (Sales Invoice, Payment Entry, etc.)
 *
 * PYTHON CALL: ssplbilling.api.ledger_api.get_voucher_detail
 *
 * @param {string} voucherType  e.g. "Sales Invoice"
 * @param {string} voucherNo    e.g. "SINV-2026-001"
 * @returns {Promise<Object>}
 */
export async function fetchVoucherDetail(voucherType, voucherNo) {
  return frappeGet("ssplbilling.api.ledger_api.get_voucher_detail", {
    voucher_type: voucherType,
    voucher_no: voucherNo,
  });
}

// ─── Stock Ledger ─────────────────────────────────────────────────────────────

/**
 * Fetch Stock Ledger Entry rows for an item with summary stats.
 *
 * @param {string} itemCode
 * @param {string} fromDate
 * @param {string} toDate
 * @param {string|null} warehouse
 * @returns {Promise<Object>}
 */
export async function fetchStockLedger(itemCode, fromDate, toDate, warehouse = null, company = null) {
  return frappeGet("ssplbilling.api.ledger_api.get_erpnext_stock_ledger", {
    item_code: itemCode,
    from_date: fromDate,
    to_date: toDate,
    warehouse: warehouse,
    company: company,
  });
}

// ─── Payment Entry (direct) ───────────────────────────────────────────────────

/**
 * Fetch outstanding invoices for a customer using ERPNext's Payment Ledger Entry
 * (same logic as the "Get Outstanding Invoices" button in Payment Entry doctype).
 * Returns objects with: voucher_type, voucher_no, invoice_amount, outstanding_amount, due_date
 */
export async function fetchOutstandingInvoices(customer) {
  return frappeGet("ssplbilling.api.ledger_api.get_outstanding_invoices", { party: customer, party_type: "Customer" })
}

/**
 * Fetch submitted Purchase Invoices with outstanding balance for a supplier.
 */
export async function fetchOutstandingPurchaseInvoices(supplier) {
  return frappeGet("ssplbilling.api.supplier_creator_api.get_outstanding_purchase_invoices", { supplier })
}

/**
 * Create and submit a Payment Entry (Receive / Pay / Internal Transfer).
 */
export async function createPaymentEntry(payload) {
  return frappePost("ssplbilling.api.ledger_api.create_payment_entry", {
    data: JSON.stringify(payload),
  })
}

/**
 * Create and submit a Journal Entry.
 */
export async function createJournalEntry(payload) {
  return frappePost("ssplbilling.api.ledger_api.create_journal_entry", {
    data: JSON.stringify(payload),
  })
}

/**
 * Search suppliers by name.
 */
export async function searchSuppliers(query = "") {
  return frappeGet("ssplbilling.api.supplier_creator_api.search_suppliers", { query })
}

/**
 * Search chart of accounts.
 * @param {string} query  Partial account name
 * @param {string|null} accountType  Optional filter: "Cash", "Bank", "CashBank", etc.
 */
export async function searchAccounts(query = "", accountType = null) {
  return frappeGet("ssplbilling.api.ledger_api.search_accounts", {
    query,
    ...(accountType && { account_type: accountType }),
  })
}

// ─── Reconciliation Helpers ───────────────────────────────────────────

export async function getUnlinkedEntries(partyType, party) {
  return frappeGet("ssplbilling.api.reconcile_api.get_unlinked_entries", {
    party_type: partyType,
    party,
  })
}

export async function getUnlinkedOppositeEntries(partyType, party) {
  return frappeGet("ssplbilling.api.reconcile_api.get_unlinked_opposite_entries", {
    party_type: partyType,
    party,
  })
}

export async function getOutstandingDocs(partyType, party) {
  return frappeGet("ssplbilling.api.reconcile_api.get_outstanding_docs", {
    party_type: partyType,
    party,
  })
}

export async function postReconciliation(partyType, party, allocations) {
  return frappePost("ssplbilling.api.reconcile_api.post_reconciliation", {
    party_type: partyType,
    party,
    allocations: JSON.stringify(allocations),
  })
}

export async function postCrossReconciliation(partyType, party, allocations) {
  return frappePost("ssplbilling.api.reconcile_api.post_cross_reconciliation", {
    party_type: partyType,
    party,
    allocations: JSON.stringify(allocations),
  })
}

export async function searchEmployees(query = "") {
  return frappeGet("ssplbilling.api.incentive_ledger_api.search_employees", { query })
}

// ─── Purchase Invoice Helpers ─────────────────────────────────────────

/**
 * Fetch Purchase Invoices.
 */
export async function fetchPurchaseInvoices(query = "", limit = 50, postingDate = "", draftOnly = false, company = "") {
  return frappeGet("ssplbilling.api.purchase_api.get_purchase_invoices", {
    query,
    limit,
    ...(postingDate && { posting_date: postingDate }),
    ...(draftOnly && { draft_only: true }),
    ...(company && { company }),
  });
}

/**
 * Fetch full details of a single Purchase Invoice.
 */
export async function getPurchaseInvoiceDetails(invoiceName) {
  return frappeGet("ssplbilling.api.purchase_api.get_purchase_invoice", {
    invoice_name: invoiceName,
  });
}

/**
 * Submit a Draft Purchase Invoice.
 */
export async function submitPurchaseInvoice(invoiceName) {
  return frappePost("ssplbilling.api.purchase_api.submit_purchase_invoice", {
    invoice_name: invoiceName,
  });
}

/**
 * Purchase Desk submit: submits the bill, links its supplier to the items and
 * reconciles the given debit notes / payments in one server transaction.
 */
export async function submitPurchaseDesk(invoiceName, allocations = [], customRemarks = null, dueDate = null) {
  return frappePost("ssplbilling.api.purchase_api.submit_purchase_desk", {
    invoice_name: invoiceName,
    allocations: JSON.stringify(allocations),
    ...(customRemarks !== null && { custom_remarks: customRemarks }),
    ...(dueDate && { due_date: dueDate }),
  });
}

/**
 * Save only the remarks of a draft or submitted Purchase Invoice.
 */
export async function updatePurchaseRemarks(invoiceName, customRemarks) {
  return frappePost("ssplbilling.api.purchase_api.update_purchase_remarks", {
    invoice_name: invoiceName,
    custom_remarks: customRemarks,
  });
}

/**
 * Change the due date (yyyy-mm-dd) of a draft Purchase Invoice.
 */
export async function updatePurchaseDueDate(invoiceName, dueDate) {
  return frappePost("ssplbilling.api.purchase_api.update_purchase_due_date", {
    invoice_name: invoiceName,
    due_date: dueDate,
  });
}

/**
 * Link a supplier to multiple items in the Item Master.
 */
export async function linkSupplierToItems(supplier, items) {
  return frappePost("ssplbilling.api.purchase_api.link_supplier_to_items", {
    supplier,
    items: JSON.stringify(items),
  });
}

/**
 * Enable GST Item checkbox in the Item Master for multiple items.
 */
export async function mapItemsAsGstItem(items) {
  return frappePost("ssplbilling.api.purchase_api.map_items_as_gst_item", {
    items: JSON.stringify(items),
  });
}

/**
 * Check whether a purchase invoice naming series has mirroring logic configured.
 */
export async function checkPurchaseMirrorSeries(namingSeries) {
  return frappeGet("ssplbilling.api.purchase_api.is_purchase_mirror_series", {
    naming_series: namingSeries,
  });
}


// ─── Item Creation Helpers ─────────────────────────────────────────

/**
 * Fetch metadata for item creation.
 */
let _itemCreationMetadataCache = null
let _itemCreationMetadataCompany = null
export async function fetchItemCreationMetadata() {
  // Tax templates are scoped to wb-company server-side, so the cache is keyed on
  // it — switching company must not serve the previous company's templates.
  const company = localStorage.getItem("wb-company") || "";
  if (!_itemCreationMetadataCache || _itemCreationMetadataCompany !== company) {
    _itemCreationMetadataCache = await frappeGet("ssplbilling.api.item_api.get_item_creation_metadata", { company });
    _itemCreationMetadataCompany = company;
  }
  return _itemCreationMetadataCache
}

/**
 * Get next barcode from naming series.
 */
export async function getNextBarcode(namingSeries) {
  return frappeGet("ssplbilling.api.item_api.get_next_barcode", { naming_series: namingSeries });
}

/**
 * Create a new item.
 */
export async function createItem(data) {
  return frappePost("ssplbilling.api.item_api.create_item", { data });
}

export async function getItemForEdit(itemCode) {
  return frappeGet("ssplbilling.api.item_api.get_item_for_edit", { item_code: itemCode });
}

export async function updateItem(data) {
  return frappePost("ssplbilling.api.item_api.update_item", { data });
}

export async function setItemDisabled(itemCode, disabled) {
  return frappePost("ssplbilling.api.item_api.set_item_disabled", { item_code: itemCode, disabled: disabled ? 1 : 0 });
}

export async function getItemVariants(template) {
  return frappeGet("ssplbilling.api.item_api.get_item_variants", { template });
}

/** args: { attribute: [values] } — one variant per combination; existing ones are skipped. */
export async function createItemVariants(template, args) {
  return frappePost("ssplbilling.api.item_api.create_item_variants", { template, args: JSON.stringify(args) });
}

/** Normal items (not template, not variant) to link as variants of the template. */
export async function searchLinkableItems(template, txt) {
  return frappeGet("ssplbilling.api.item_api.search_linkable_items", { template, txt });
}

/** Item Variant Settings' "Do not update variants on save" (global): { do_not_update_variants, can_edit } */
export async function getVariantUpdateSetting() {
  return frappeGet("ssplbilling.api.item_api.get_variant_update_setting");
}

export async function setVariantUpdateSetting(doNotUpdate) {
  return frappePost("ssplbilling.api.item_api.set_variant_update_setting", { do_not_update_variants: doNotUpdate ? 1 : 0 });
}

/** attributes: { attribute: value } — an existing normal item becomes a variant, keeping its code and stock. */
export async function linkItemAsVariant(template, itemCode, attributes) {
  return frappePost("ssplbilling.api.item_api.link_item_as_variant", { template, item_code: itemCode, attributes: JSON.stringify(attributes) });
}

/** attributes: { attribute: value } — the variant keeps its item code. */
export async function updateVariantAttributes(variant, attributes, disabled) {
  return frappePost("ssplbilling.api.item_api.update_variant_attributes", { variant, attributes: JSON.stringify(attributes), disabled: disabled ? 1 : 0 });
}

export async function getDisabledItems(params = {}) {
  return frappeGet("ssplbilling.api.itemsearch_api.get_disabled_items_detailed", params);
}

export async function getTemplateItems(params = {}) {
  return frappeGet("ssplbilling.api.itemsearch_api.get_template_items_detailed", params);
}

/**
 * Upload a file using Frappe's standard /api/method/upload_file endpoint.
 * @param {File} file
 * @param {Object} [args]  Optional additional parameters like is_private, folder
 * @returns {Promise<Object>} The uploaded file document
 */
export async function uploadFile(file, args = {}) {
  const formData = new FormData();
  formData.append("file", file, file.name);
  formData.append("is_private", args.is_private ? "1" : "0");
  formData.append("folder", args.folder || "Home");

  if (args.doctype) formData.append("doctype", args.doctype);
  if (args.docname) formData.append("docname", args.docname);
  if (args.fieldname) formData.append("fieldname", args.fieldname);

  const res = await fetch("/api/method/upload_file", {
    method: "POST",
    headers: {
      "X-Frappe-CSRF-Token": csrfToken(),
    },
    body: formData,
  });

  if (!res.ok) throw new Error(`Upload failed: HTTP ${res.status} — ${res.statusText}`);
  const json = await res.json();
  if (json.exc) throw new Error(parseExc(json.exc));
  return json.message ?? json;
}

// ─── Sales Invoice ─────────────────────────────────────────────────────────────

/**
 * Create and submit a Sales Invoice.
 *
 * FRAPPE CALL:
 *   frappe.client.insert({ doctype: "Sales Invoice", ... })
 *
 * @param {{
 *   customer: string,
 *   postingDate: string,
 *   namingSeries: string,
 *   paymentType: "Cash"|"Credit",
 *   grandTotal: number,
 *   items: Array<{itemCode, itemName, qty, rate, discount, amount}>
 * }} payload
 *
 * @returns {Promise<{name: string, ...}>}  Saved doc from Frappe
 */
export async function createSalesInvoice(payload) {
  const isCash = payload.paymentType === "Cash";
  const company = localStorage.getItem("wb-company") || undefined;

  const doc = {
    doctype: "Sales Invoice",
    company,
    naming_series: payload.namingSeries,
    customer: payload.customer,
    customer_address: payload.customer_address,
    posting_date: payload.postingDate,
    due_date: payload.postingDate,
    is_pos: 0,
    update_stock: 1,
    items: payload.items.map((r) => ({
      item_code: r.itemCode,
      item_name: r.itemName,
      qty: Number(r.qty),
      rate: Number(r.rate),
      discount_percentage: Number(r.discount || 0),
      amount: Number(r.amount),
    })),
    ...(isCash && {
      payments: [
        {
          mode_of_payment: "Cash",
          amount: payload.grandTotal,
        },
      ],
    }),
  };

  return frappePost("frappe.client.insert", { doc });
}


// ─── Single Entry (Bulk Payment) ─────────────────────────────────────────────

/**
 * Closing balance for one party row in the bulk payment screen.
 * @param {string} party
 * @param {string} partyType  'Customer' | 'Supplier'
 */
export async function fetchPartyBalance(party, partyType = "Customer") {
  return frappeGet("ssplbilling.api.single_entry_api.get_party_balance", {
    party,
    party_type: partyType,
  });
}

/**
 * Outstanding invoices + unlinked entries for a party — single round-trip.
 * Returns { docs, payment_entries, journal_entries }
 */
export async function fetchPartyDocs(partyType, party) {
  return frappeGet("ssplbilling.api.single_entry_api.get_party_docs", {
    party_type: partyType,
    party,
  });
}

/**
 * Create and submit one Payment Entry row from the bulk entry screen.
 * @param {Object} payload  Same shape as createPaymentEntry
 */
export async function createBulkPaymentEntry(payload) {
  return frappePost("ssplbilling.api.single_entry_api.create_bulk_payment", {
    data: JSON.stringify(payload),
  });
}

// ─── GST & India Compliance ──────────────────────────────────────────────────

/**
 * Validate a GSTIN and fetch business details using India Compliance.
 * @param {string} gstin
 * @returns {Promise<Object>}
 */
export async function validateGstin(gstin) {
  return frappeGet("ssplbilling.api.gst_api.validate_gstin", { gstin });
}

// ─── Reports ──────────────────────────────────────────────────────────────────

/**
 * Fetch Sales Tax Account Register rows for a naming series + date range.
 * @param {string} series   e.g. "SINV-.YYYY.-"
 * @param {string} fromDate  "YYYY-MM-DD"
 * @param {string} toDate    "YYYY-MM-DD"
 * @returns {Promise<Array>}
 */
export async function getSalesTaxRegister(series, fromDate, toDate) {
  return frappeGet("ssplbilling.api.reports_api.get_sales_tax_register", {
    series,
    from_date: fromDate,
    to_date: toDate,
    company: localStorage.getItem("wb-company") || undefined,
  });
}

export async function getPurchaseTaxRegister(series, fromDate, toDate) {
  return frappeGet("ssplbilling.api.reports_api.get_purchase_tax_register", {
    series,
    from_date: fromDate,
    to_date: toDate,
    company: localStorage.getItem("wb-company") || undefined,
  });
}

export async function getPurchaseSeries() {
  return frappeGet("ssplbilling.api.reports_api.get_purchase_series", {});
}

/**
 * Fetch naming series options for Quotation doctype.
 */
export async function getQuotationSeries() {
  return frappeGet("ssplbilling.api.reports_api.get_quotation_series", {});
}

/** Fetch the cash flow statement: amounts per line and account, and cash balances. */
export async function getCashFlowStatement(filters) {
  return frappeGet("ssplbilling.api.cash_flow_statement.get_cash_flow_statement", filters);
}

/**
 * Fetch Quotation Tax Register data.
 */
export async function getQuotationTaxRegister(series, fromDate, toDate) {
  return frappeGet("ssplbilling.api.reports_api.get_quotation_tax_register", {
    series,
    from_date: fromDate,
    to_date: toDate,
    company: localStorage.getItem("wb-company") || undefined,
  });
}

export async function getHsnSummaryReport(series, fromDate, toDate) {
  return frappeGet("ssplbilling.api.reports_api.get_hsn_summary_report", {
    series,
    from_date: fromDate,
    to_date: toDate,
    company: localStorage.getItem("wb-company") || undefined,
  });
}

export async function getPurchaseHsnSummaryReport(series, fromDate, toDate) {
  return frappeGet("ssplbilling.api.reports_api.get_purchase_hsn_summary_report", {
    series,
    from_date: fromDate,
    to_date: toDate,
    company: localStorage.getItem("wb-company") || undefined,
  });
}

/**
 * Fetch HSN Summary Report for Quotations.
 */
export async function getQuotationHsnSummaryReport(series, fromDate, toDate) {
  return frappeGet("ssplbilling.api.reports_api.get_quotation_hsn_summary_report", {
    series,
    from_date: fromDate,
    to_date: toDate,
    company: localStorage.getItem("wb-company") || undefined,
  });
}

/**
 * Fetch Item Sales Summary Report.
 */
export async function getItemSummaryReport(series, fromDate, toDate) {
  return frappeGet("ssplbilling.api.reports_api.get_item_summary_report", {
    series,
    from_date: fromDate,
    to_date: toDate,
    company: localStorage.getItem("wb-company") || undefined,
  });
}

export async function getStoreWiseItemSalesReport(fromDate, toDate, incomeAccount) {
  return frappeGet("ssplbilling.api.reports_api.get_store_wise_item_sales_report", {
    from_date: fromDate,
    to_date: toDate,
    income_account: incomeAccount,
    company: localStorage.getItem("wb-company") || undefined,
  });
}

/**
 * Fetch Fast Moving Items Report.
 */
export async function getFastMovingItemsReport(fromDate, toDate, series, incomeAccount, limit, company) {
  return frappeGet("ssplbilling.api.reports_api.get_fast_moving_items_report", {
    from_date: fromDate,
    to_date: toDate,
    series: series,
    income_account: incomeAccount,
    limit: limit,
    company: company || localStorage.getItem("wb-company") || undefined,
  });
}

/**
 * Fetch list of income accounts.
 */
export async function getIncomeAccounts() {
  return frappeGet("ssplbilling.api.reports_api.get_income_accounts", {
    company: localStorage.getItem("wb-company") || undefined,
  });
}

/**
 * Fetch Store Sale Report (Sales by Store/Cost Center from Direct Income).
 */
export async function getStoreSaleReport(fromDate, toDate, company) {
  return frappeGet("ssplbilling.api.reports_api.get_store_sale_report", {
    from_date: fromDate,
    to_date: toDate,
    company: company || localStorage.getItem("wb-company") || undefined,
  });
}

/**
 * Fetch Cost Center Sale Report (Sales by Cost Center from Direct Income).
 */
export async function getCostCenterSaleReport(fromDate, toDate, company) {
  return frappeGet("ssplbilling.api.reports_api.get_cost_center_sale_report", {
    from_date: fromDate,
    to_date: toDate,
    company: company || localStorage.getItem("wb-company") || undefined,
  });
}

export async function getCompanies() {
  return frappeGet("ssplbilling.api.reports_api.get_companies");
}

export async function getUnpostedBills(user, costCenter) {
  // with_counts → { bills, counts: { series: pending bills } }
  const params = { user, with_counts: 1 };
  if (costCenter) params.cost_center = costCenter;
  return frappeGet("ssplbilling.api.incentive_api.get_unposted_bills", params);
}

export async function getIncentiveBuckets() {
  return frappeGet("ssplbilling.api.incentive_api.get_incentive_buckets");
}

export async function calculateBillIncentive(doctype, name) {
  return frappeGet("ssplbilling.api.incentive_api.calculate_bill_incentive", { doctype, name });
}

/* ── Cheque register (clearing-account flow) ─────────────────────────── */

export async function fetchCheques(status = "Pending", direction = "All", company = "", party = null, bankAccount = "", fromDate = "", toDate = "") {
  const params = { status, direction, company };
  if (fromDate) params.from_date = fromDate;
  if (toDate) params.to_date = toDate;
  if (bankAccount) params.bank_account = bankAccount;
  if (party) {
    params.party = party;
  }
  return frappeGet("ssplbilling.api.cheque_api.get_cheques", params);
}

export async function fetchChequeParties(status = "Pending", company = "", bankAccount = "") {
  const params = { status, company };
  if (bankAccount) params.bank_account = bankAccount;
  return frappeGet("ssplbilling.api.cheque_api.get_cheque_parties", params);
}

export async function createCheque(payload) {
  return frappePost("ssplbilling.api.cheque_api.create_cheque", {
    data: JSON.stringify(payload),
  });
}

export async function clearCheque(name, bankAccount, clearanceDate) {
  return frappePost("ssplbilling.api.cheque_api.clear_cheque", {
    name,
    bank_account: bankAccount,
    clearance_date: clearanceDate,
  });
}

export async function bounceCheque(name) {
  return frappePost("ssplbilling.api.cheque_api.bounce_cheque", { name });
}

export async function cancelCheque(name) {
  return frappePost("ssplbilling.api.cheque_api.cancel_cheque", { name });
}

export async function setSIAutoPay(name, autoPay) {
  return frappePost("ssplbilling.api.cheque_api.set_si_auto_pay", {
    name,
    auto_pay: autoPay ? 1 : 0,
  });
}

export async function fetchChequeBankAccounts() {
  return frappeGet("ssplbilling.api.cheque_api.get_bank_accounts");
}

/* ── Stock Report Endpoints ─────────────────────────── */

export async function fetchStockReportFilters(company) {
  return frappeGet("ssplbilling.api.purchase_api.get_stock_report_filters", { company });
}

export async function fetchStockReportData(filters = {}) {
  return frappeGet("ssplbilling.api.purchase_api.get_stock_report_data", filters);
}

export async function getStockAgingReport(toDate, warehouse, company) {
  return frappeGet("ssplbilling.api.reports_api.get_stock_aging_report", {
    to_date: toDate,
    warehouse,
    company: company || localStorage.getItem("wb-company") || undefined,
  });
}

export async function getOutstandingCustomersReport(asOnDate, partyType = "Customer", company) {
  const params = { as_on_date: asOnDate, party_type: partyType };
  // Left out when unset: frappeGet would send the text "undefined", which matches no company
  const selected = company || localStorage.getItem("wb-company");
  if (selected) params.company = selected;
  return frappeGet("ssplbilling.api.reports_api.get_outstanding_customers_report", params);
}

/** Set the date a party's balance is expected by; an empty dueDate clears it. */
export async function updatePartyDueDate(partyType, party, dueDate) {
  return frappePost(
    "ssplbilling.api.reports_api.update_party_due_date",
    { party_type: partyType, party, due_date: dueDate || "" },
    { silent: true },
  );
}

/** Automatic WhatsApp reminder on the due date: { enabled, time, session, last_run, last_result, can_edit } */
export async function getDueReminderSettings() {
  return frappeGet("ssplbilling.api.due_reminder_api.get_due_reminder_settings");
}

export async function saveDueReminderSettings(enabled, sendTime, sessionId) {
  return frappePost(
    "ssplbilling.api.due_reminder_api.save_due_reminder_settings",
    { enabled: enabled ? 1 : 0, send_time: sendTime, session_id: sessionId },
    { silent: true },
  );
}

/** Include a customer in the automatic due date reminders, or leave it out. */
export async function setCustomerReminder(customer, enabled) {
  return frappePost(
    "ssplbilling.api.due_reminder_api.set_customer_reminder",
    { customer, enabled: enabled ? 1 : 0 },
    { silent: true },
  );
}

export async function getLedgerWiseSalesPurchaseReport(fromDate, toDate) {
  return frappeGet("ssplbilling.api.reports_api.get_ledger_wise_sales_purchase_report", {
    from_date: fromDate,
    to_date: toDate,
    company: localStorage.getItem("wb-company") || undefined,
  });
}

export async function getMaterialTransferReport(fromDate, toDate, company) {
  return frappeGet("ssplbilling.api.reports_api.get_material_transfer_report", {
    from_date: fromDate,
    to_date: toDate,
    company: company || localStorage.getItem("wb-company") || undefined,
  });
}

// ─── Tab Session (license-enforced concurrent tab limit) ────────────────────

export async function registerTab(tabId) {
  return frappePost("ssplbilling.api.tab_session_api.register_tab", { tab_id: tabId }, { silent: true });
}

export async function releaseTab(tabId) {
  return frappePost("ssplbilling.api.tab_session_api.release_tab", { tab_id: tabId });
}

/* ── Employee / HRMS ─────────────────────────── */

// status defaults to "" — frappeGet stringifies every param, so an undefined
// status would reach the server as the literal "undefined" and filter out every row
export async function fetchEmployees(status = "") {
  return frappeGet("ssplbilling.api.employee_api.get_employee_list", { status });
}

export async function fetchHrmsDashboardData() {
  return frappeGet("ssplbilling.api.employee_api.get_hrms_dashboard_data");
}

export async function createEmployee(payload) {
  return frappePost("ssplbilling.api.employee_api.create_employee", {
    data: JSON.stringify(payload),
  });
}

export async function getEmployeeDetails(employee) {
  return frappeGet("ssplbilling.api.employee_api.get_employee_details", { employee });
}

export async function updateEmployee(payload) {
  return frappePost("ssplbilling.api.employee_api.update_employee", {
    data: JSON.stringify(payload),
  });
}

export async function fetchLeaveTypes() {
  return frappeGet("ssplbilling.api.employee_api.get_leave_types");
}

export async function createLeaveApplication(payload) {
  return frappePost("ssplbilling.api.employee_api.create_leave_application", {
    data: JSON.stringify(payload),
  });
}

export async function fetchLeaveApprovers() {
  return frappeGet("ssplbilling.api.employee_api.get_leave_approvers");
}

export async function fetchPendingLeaveApplications() {
  return frappeGet("ssplbilling.api.employee_api.get_pending_leave_applications");
}

export async function approveLeaveApplication(leaveApplication) {
  return frappePost("ssplbilling.api.employee_api.approve_leave_application", {
    leave_application: leaveApplication,
  });
}

export async function rejectLeaveApplication(leaveApplication) {
  return frappePost("ssplbilling.api.employee_api.reject_leave_application", {
    leave_application: leaveApplication,
  });
}

/* ── eSSL attendance machines ────────────────── */

// No params by design: frappeGet stringifies every value, so an optional filter
// would arrive as the literal "undefined". Filtering happens client-side.
export async function fetchEsslMachines() {
  return frappeGet("ssplbilling.api.essl_machine_api.get_essl_machines");
}

export async function saveEsslMachine(payload) {
  return frappePost("ssplbilling.api.essl_machine_api.save_essl_machine", {
    data: JSON.stringify(payload),
  });
}

// Changing the IP renames the record, so the returned name may differ from the one sent.
export async function updateEsslMachine(payload) {
  return frappePost("ssplbilling.api.essl_machine_api.update_essl_machine", {
    data: JSON.stringify(payload),
  });
}

export async function deleteEsslMachine(name) {
  return frappePost("ssplbilling.api.essl_machine_api.delete_essl_machine", { name });
}

// Pulls logs off the devices themselves (ZK protocol, TCP 4370). Nothing is
// stored server-side — the caller caches the result. POST so the params travel
// as JSON instead of being stringified into a query string.
export async function syncEsslAttendance({ machine = null, fromDate = null } = {}) {
  return frappePost("ssplbilling.api.essl_machine_api.sync_essl_attendance", {
    machine,
    from_date: fromDate,
  });
}

/* ── Shift roaster (hrms Shift Assignment) ── */

export async function fetchShiftTypes() {
  return frappeGet("ssplbilling.api.shift_api.get_shift_types");
}

export async function saveShiftType(payload) {
  return frappePost("ssplbilling.api.shift_api.save_shift_type", payload);
}

export async function fetchShiftAssignments({
  employee = "",
  shiftType = "",
  fromDate = "",
  toDate = "",
} = {}) {
  return frappeGet("ssplbilling.api.shift_api.get_shift_assignments", {
    employee,
    shift_type: shiftType,
    from_date: fromDate,
    to_date: toDate,
  });
}

export async function saveShiftAssignment(payload) {
  return frappePost("ssplbilling.api.shift_api.save_shift_assignment", {
    data: JSON.stringify(payload),
  });
}

export async function cancelShiftAssignment(name) {
  return frappePost("ssplbilling.api.shift_api.cancel_shift_assignment", { name });
}

export async function deleteShiftAssignment(name) {
  return frappePost("ssplbilling.api.shift_api.delete_shift_assignment", { name });
}

// {employee: [shift_type, ...]} — extra shifts each employee may work besides the
// assigned one; attendance days are matched to the closest by punch times.
export async function fetchEmployeeExtraShifts(employee = "") {
  return frappeGet("ssplbilling.api.shift_api.get_employee_extra_shifts", { employee });
}

export async function saveEmployeeExtraShifts(employee, shifts) {
  return frappePost("ssplbilling.api.shift_api.set_employee_extra_shifts", {
    employee,
    shifts: JSON.stringify(shifts || []),
  });
}

// Serial number + clock read straight off the device. IP/comm key come from the
// form, so this also works for a machine that has not been saved yet.
export async function fetchEsslMachineInfo({ ipAddress, commKey = null } = {}) {
  return frappePost("ssplbilling.api.essl_machine_api.get_machine_info", {
    ip_address: ipAddress,
    comm_key: commKey,
  });
}

// timestamp must be local wall-clock "YYYY-MM-DD HH:MM:SS" — never toISOString(),
// which is UTC and would leave IST devices 5:30 off.
export async function setEsslMachineTime({ ipAddress, commKey = null, timestamp = null } = {}) {
  return frappePost("ssplbilling.api.essl_machine_api.set_machine_time", {
    ip_address: ipAddress,
    comm_key: commKey,
    timestamp,
  });
}

/* ── eSSL enrollment (device users, fingerprints) ── */

export async function fetchMachineUsers(machine) {
  return frappePost("ssplbilling.api.essl_enroll_api.get_machine_users", { machine });
}

// Machine to machine. Fingerprints travel with the user; face templates cannot.
export async function copyMachineUsers({ source, target, userIds = null }) {
  return frappePost("ssplbilling.api.essl_enroll_api.copy_users", {
    source,
    target,
    user_ids: JSON.stringify(userIds || []),
  });
}

export async function fetchNextEmployeeCode() {
  return frappeGet("ssplbilling.api.essl_enroll_api.next_employee_code");
}

export async function createEmployeeAndEnroll(payload) {
  return frappePost("ssplbilling.api.essl_enroll_api.create_employee_and_enroll", {
    data: JSON.stringify(payload),
  });
}

export async function deleteMachineUser({ machine, userId }) {
  return frappePost("ssplbilling.api.essl_enroll_api.delete_machine_user", {
    machine,
    user_id: userId,
  });
}

// Rewrites the user in place; the uid and code stay put so fingerprints survive.
export async function updateMachineUser({ machine, userId, name, privilege }) {
  return frappePost("ssplbilling.api.essl_enroll_api.update_machine_user", {
    machine,
    user_id: userId,
    name,
    privilege,
  });
}

/* ── eSSL employee mapping + attendance creation ── */

export async function fetchEsslMappings() {
  return frappeGet("ssplbilling.api.essl_attendance_api.get_mappings");
}

export async function saveEsslMapping(payload) {
  return frappePost("ssplbilling.api.essl_attendance_api.save_mapping", {
    data: JSON.stringify(payload),
  });
}

export async function deleteEsslMapping(name) {
  return frappePost("ssplbilling.api.essl_attendance_api.delete_mapping", { name });
}

export async function fetchEsslDeviceUsers(machine = null) {
  return frappePost("ssplbilling.api.essl_attendance_api.get_device_users", { machine });
}

export async function autoMapEsslUsers(machine = null) {
  return frappePost("ssplbilling.api.essl_attendance_api.auto_map_by_name", { machine });
}

// Creates Employee Checkin + Attendance documents. Idempotent — a punch already
// recorded is skipped, so calling it twice changes nothing the second time.
export async function syncEsslAttendanceToErp({ machine = null, fromDate = null } = {}) {
  return frappePost("ssplbilling.api.essl_attendance_api.sync_attendance", {
    machine,
    from_date: fromDate,
  });
}

// ─── Payroll Run (/hrms/payroll) — wraps hrms Payroll Entry, one request per step ───
// Each action returns { run, messages }: hrms reports failures by writing them on the
// Payroll Entry and through msgprint, so the page shows both instead of trusting a 200.
export async function fetchPayrollOverview({ month, company = null }) {
  return frappePost("ssplbilling.api.payroll_api.get_payroll_overview", { month, company });
}

export async function createPayrollRun({ month, company, employees, postingDate = null }) {
  return frappePost("ssplbilling.api.payroll_api.create_payroll_run", {
    month,
    company,
    employees: JSON.stringify(employees),
    posting_date: postingDate,
  }, { silent: true });
}

export async function createPayrollSalarySlips(payrollEntry) {
  return frappePost("ssplbilling.api.payroll_api.create_salary_slips", { payroll_entry: payrollEntry }, { silent: true });
}

export async function submitPayrollSalarySlips(payrollEntry) {
  return frappePost("ssplbilling.api.payroll_api.submit_salary_slips", { payroll_entry: payrollEntry }, { silent: true });
}

export async function cancelPayrollRun(payrollEntry) {
  return frappePost("ssplbilling.api.payroll_api.cancel_payroll_run", { payroll_entry: payrollEntry }, { silent: true });
}

export async function fetchAttendanceRecords({ fromDate = null, toDate = null, employee = null } = {}) {
  return frappePost("ssplbilling.api.essl_attendance_api.get_attendance_records", {
    from_date: fromDate,
    to_date: toDate,
    employee,
  });
}

// Counts per day or per employee, aggregated server-side for the bar chart.
export async function fetchAttendanceSummary({
  fromDate = null,
  toDate = null,
  groupBy = "date",
  employee = null,
} = {}) {
  return frappePost("ssplbilling.api.essl_attendance_api.get_attendance_summary", {
    from_date: fromDate,
    to_date: toDate,
    group_by: groupBy,
    employee,
  });
}

export async function createManualAttendance(payload) {
  return frappePost("ssplbilling.api.essl_attendance_api.create_manual_attendance", {
    data: JSON.stringify(payload),
  });
}

// A submitted Attendance is cancelled and replaced by an amendment server-side,
// so the returned name may differ from the one passed in.
export async function updateAttendance(payload) {
  return frappePost("ssplbilling.api.essl_attendance_api.update_attendance", {
    data: JSON.stringify(payload),
  });
}

export async function deleteAttendance(name) {
  return frappePost("ssplbilling.api.essl_attendance_api.delete_attendance", { name });
}

export async function fetchEsslSyncSettings() {
  return frappeGet("ssplbilling.api.essl_attendance_api.get_sync_settings");
}

// The individual punches behind one employee's day, earliest first. A row with
// auto=1 is the stand-in the sync writes for a punch nobody made.
export async function fetchEmployeeCheckins({ employee, date }) {
  return frappePost("ssplbilling.api.essl_attendance_api.get_employee_checkins", {
    employee,
    date,
  });
}

// [{date, time, auto}] — every punch one employee made across a range, for the chart
// to draw the worked stretches between them.
// {holiday_list, days: [{date, weekly_off, description}]} — the employee's Holiday List
export async function fetchEmployeeHolidays({ employee, fromDate, toDate = null }) {
  return frappeGet("ssplbilling.api.essl_attendance_api.get_employee_holidays", {
    employee,
    from_date: fromDate,
    to_date: toDate,
  });
}

export async function fetchEmployeeCheckinDays({ employee, fromDate, toDate = null }) {
  return frappePost("ssplbilling.api.essl_attendance_api.get_employee_checkin_days", {
    employee,
    from_date: fromDate,
    to_date: toDate,
  });
}

// [{employee, date, count}] — counted server-side so the list can show the number
// of punches per employee without fetching the punches themselves.
export async function fetchCheckinCounts({ fromDate, toDate = null }) {
  return frappePost("ssplbilling.api.essl_attendance_api.get_checkin_counts", {
    from_date: fromDate,
    to_date: toDate,
  });
}

export async function createEmployeeCheckin({ employee, date, time }) {
  return frappePost("ssplbilling.api.essl_attendance_api.create_employee_checkin", {
    employee,
    date,
    time,
  });
}

export async function deleteEmployeeCheckin(name) {
  return frappePost("ssplbilling.api.essl_attendance_api.delete_employee_checkin", {
    name,
  });
}

// ─── Modify Submitted Invoices ───────────────────────────────────────────────

export async function fetchSubmittedInvoice(invoiceNo, doctype, allowDraft = false) {
  return await frappeGet("ssplbilling.api.modify_submitted_api.get_submitted_invoice", {
    invoice_no: invoiceNo,
    ...(doctype ? { doctype } : {}),
    ...(allowDraft ? { allow_draft: 1 } : {}),
  });
}

export async function modifySubmittedBillDate(invoiceNo, newDate, doctype = "Sales Invoice") {
  return await frappePost("ssplbilling.api.modify_submitted_api.modify_submitted_bill_date", {
    invoice_no: invoiceNo,
    new_date: newDate,
    doctype,
  });
}

export async function moveSubmittedToDraft(invoiceNo, doctype) {
  return frappePost("ssplbilling.api.modify_submitted_api.move_submitted_to_draft", {
    invoice_no: invoiceNo,
    doctype,
  });
}

export async function fetchBillNumberSeries(doctype) {
  return frappeGet("ssplbilling.api.modify_submitted_api.get_bill_number_series", { doctype });
}

export async function fetchPurchaseMirrorLinks(fromDate, toDate) {
  return frappeGet("ssplbilling.api.modify_submitted_api.get_purchase_mirror_links", {
    from_date: fromDate,
    to_date: toDate,
  });
}

export async function fixPurchaseMirrorLinks(pairs) {
  return frappePost("ssplbilling.api.modify_submitted_api.fix_purchase_mirror_links", { pairs }, { silent: true });
}

export async function renameSubmittedBill(invoiceNo, newName, doctype) {
  return frappePost("ssplbilling.api.modify_submitted_api.rename_submitted_bill", {
    invoice_no: invoiceNo,
    new_name: newName,
    doctype,
  });
}

/** Fetch one page of the vouchers behind the cash flow statement. */
export async function getCashFlowVouchers(filters) {
  return frappeGet("ssplbilling.api.cash_flow_statement.get_cash_flow_vouchers", filters);
}

/** Fetch profit and loss and balance sheet amounts per statement line and account. */
export async function getFinancialStatements(filters) {
  return frappeGet("ssplbilling.api.financial_statements.get_financial_statements", filters);
}

/** Fetch revenue and expense totals per account for a period. */
export async function getRevenueExpenseReport(filters) {
  return frappeGet("ssplbilling.api.reports_api.get_revenue_expense_report", filters);
}

/** Fetch one page of the vouchers behind a revenue or expense account. */
export async function getRevenueExpenseVouchers(filters) {
  return frappeGet("ssplbilling.api.reports_api.get_revenue_expense_vouchers", filters);
}

// ── AI Chat (ssplbilling.api.ai_chat_api) ─────────────────────────────────────

const AI_CHAT = "ssplbilling.api.ai_chat_api.";

export const aiChat = {
  bootstrap: () => frappeGet(AI_CHAT + "get_bootstrap"),
  chats: (date) => frappeGet(AI_CHAT + "list_chats", date ? { date, limit: 200 } : {}),
  usage: () => frappeGet(AI_CHAT + "get_usage"),
  saved: () => frappeGet(AI_CHAT + "list_saved"),
  // values: { customer, item, … } typed in the chat box for the saved question's params
  askSaved: (saved, values, provider, scope) =>
    frappePost(AI_CHAT + "ask_saved", { saved, values: JSON.stringify(values), provider, ...scope }, { silent: true }),
  messages: (chat) => frappeGet(AI_CHAT + "get_messages", { chat }),
  // scope: { company, cost_center } from the page dropdowns ("" = all)
  // fresh: skip the saved answer for this question and ask the AI again
  send: (message, chat, provider, scope, fresh = false) =>
    frappePost(AI_CHAT + "send_message", { message, chat, provider, ...scope, fresh: fresh ? 1 : 0 }, { silent: true }),
  quick: (action, query, chat, provider, scope) =>
    frappePost(AI_CHAT + "quick_answer", { action, query, chat, provider, ...scope }, { silent: true }),
  output: (message, kind) => frappePost(AI_CHAT + "quick_output", { message, kind }, { silent: true }),
  downloadUrl: (file) => `/api/method/${AI_CHAT}download_export?file=${encodeURIComponent(file)}`,
  cancel: (chat) => frappePost(AI_CHAT + "cancel", { chat }, { silent: true }),
  remove: (chat) => frappePost(AI_CHAT + "delete_chat", { chat }, { silent: true }),
};

export async function fetchBatchConversionPreview(itemCode) {
  return frappeGet("ssplbilling.api.modify_submitted_api.get_batch_conversion_preview", { item_code: itemCode });
}

export async function convertItemToBatch(itemCode, batchId, createNewBatch, batchNumberSeries) {
  return frappePost("ssplbilling.api.modify_submitted_api.convert_item_to_batch", {
    item_code: itemCode,
    batch_id: batchId,
    create_new_batch: createNewBatch ? 1 : 0,
    batch_number_series: batchNumberSeries,
  }, { silent: true });
}

export async function fetchBatchPrices(itemCode) {
  return frappeGet("ssplbilling.api.pricelist_api.get_batch_prices", { item_code: itemCode });
}

export async function fetchBatchPriceLookup(itemCodes) {
  return frappeGet("ssplbilling.api.pricelist_api.get_batch_price_lookup", { item_codes: JSON.stringify(itemCodes) });
}

export async function saveBatchPrices(itemCode, rows) {
  return frappePost("ssplbilling.api.pricelist_api.save_batch_prices", { item_code: itemCode, rows });
}

/* ── Party bills (paid / unpaid / draft bills of one party, or of all) ── */

export async function fetchPartyBills({ partyType, party, status, fromDate, toDate, limit, columnFilters }) {
  const params = { party_type: partyType, limit };
  if (columnFilters && Object.keys(columnFilters).length) params.column_filters = JSON.stringify(columnFilters);
  if (party) params.party = party; // none = all parties, needs both dates
  if (status) params.status = status;
  if (fromDate) params.from_date = fromDate;
  if (toDate) params.to_date = toDate;
  const company = localStorage.getItem("wb-company");
  if (company) params.company = company;
  return frappeGet("ssplbilling.api.party_bills_api.get_party_bills", params);
}

export async function fetchBillDetails(doctype, name) {
  return frappeGet("ssplbilling.api.party_bills_api.get_bill_details", { doctype, name });
}

/** Unlink one Payment / Journal Entry from a bill; the entry itself stays submitted. */
export async function unlinkBillVoucher(doctype, name, voucherType, voucherNo) {
  return frappePost("ssplbilling.api.party_bills_api.unlink_bill_voucher", {
    doctype,
    name,
    voucher_type: voucherType,
    voucher_no: voucherNo,
  });
}

/** Submitted payments and journals of one party (or all, needs both dates) with their links. */
export async function fetchPartyVouchers({ partyType, party, fromDate, toDate, limit }) {
  const params = { party_type: partyType, limit };
  if (party) params.party = party;
  if (fromDate) params.from_date = fromDate;
  if (toDate) params.to_date = toDate;
  const company = localStorage.getItem("wb-company");
  if (company) params.company = company;
  return frappeGet("ssplbilling.api.party_bills_api.get_party_vouchers", params);
}

/** Unlink a Payment / Journal Entry from one document it points at; both stay submitted. */
export async function unlinkVoucherReference(reference) {
  return frappePost("ssplbilling.api.party_bills_api.unlink_voucher_reference", {
    voucher_type: reference.voucher_type,
    voucher_no: reference.voucher_no,
    reference_doctype: reference.reference_doctype,
    reference_name: reference.reference_name,
  });
}
