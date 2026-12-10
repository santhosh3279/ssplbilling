// IndexedDB persistence for batch lists (batches, their stock and prices) per item + warehouse.
// The batch picker shows the cached list at once, then refreshes it from the server; offline it
// keeps the cached list. Kept free of Vue/session imports so session.js can clear it on logout.

const DB_NAME = 'sspl_batch_cache'
const STORE = 'batches'

let dbPromise = null

function openDb() {
  if (dbPromise) return dbPromise
  dbPromise = new Promise((resolve, reject) => {
    if (typeof indexedDB === 'undefined') return reject(new Error('IndexedDB unavailable'))
    const req = indexedDB.open(DB_NAME, 1)
    req.onupgradeneeded = () => {
      const store = req.result.createObjectStore(STORE, { keyPath: 'key' })
      store.createIndex('item_code', 'item_code')
    }
    req.onsuccess = () => resolve(req.result)
    req.onerror = () => reject(req.error)
  }).catch((e) => {
    dbPromise = null
    throw e
  })
  return dbPromise
}

function done(request) {
  return new Promise((resolve, reject) => {
    request.onsuccess = () => resolve(request.result)
    request.onerror = () => reject(request.error)
  })
}

const keyOf = (itemCode, warehouse) => `${itemCode}\u0000${warehouse || ''}`

/** Record: { key, item_code, warehouse, savedAt, stale, data (get_item_batches response) } */
export async function readBatchList(itemCode, warehouse) {
  const db = await openDb()
  return (await done(db.transaction(STORE).objectStore(STORE).get(keyOf(itemCode, warehouse)))) || null
}

export async function writeBatchList(itemCode, warehouse, data) {
  const db = await openDb()
  await done(db.transaction(STORE, 'readwrite').objectStore(STORE).put({
    key: keyOf(itemCode, warehouse),
    item_code: itemCode,
    warehouse: warehouse || '',
    savedAt: Date.now(),
    stale: false,
    data,
  }))
}

/**
 * Batch stock of these items moved on the server: flag their cached lists (every warehouse) as
 * stale instead of dropping them, so an offline picker still has something to show.
 */
export async function markBatchItemsStale(itemCodes) {
  if (!itemCodes?.length) return
  const db = await openDb()
  const tx = db.transaction(STORE, 'readwrite')
  const index = tx.objectStore(STORE).index('item_code')
  for (const code of new Set(itemCodes)) {
    const cursorReq = index.openCursor(IDBKeyRange.only(code))
    cursorReq.onsuccess = () => {
      const cursor = cursorReq.result
      if (!cursor) return
      if (!cursor.value.stale) cursor.update({ ...cursor.value, stale: true })
      cursor.continue()
    }
  }
  return new Promise((resolve, reject) => {
    tx.oncomplete = () => resolve()
    tx.onerror = () => reject(tx.error)
    tx.onabort = () => reject(tx.error)
  })
}

/** Remove every cached batch list (called on logout — the lists carry batch prices). */
export async function clearBatchCache() {
  const db = await openDb()
  await done(db.transaction(STORE, 'readwrite').objectStore(STORE).clear())
}
