// MRP batches are named MRP-<mrp>[-<expiry dd-mm-yy>]-<item code> so they stay unique across items

// Batch ID for a new MRP batch; the expiry part is added only when an expiry date is set
export function mrpBatchId(mrp, expiryDate, itemCode) {
  const rate = Number(mrp) || 0
  if (rate <= 0 || !itemCode) return ''
  const m = String(expiryDate || '').match(/^(\d{4})-(\d{2})-(\d{2})/)
  const expiry = m ? `-${m[3]}-${m[2]}-${m[1].slice(2)}` : ''
  return `MRP-${rate}${expiry}-${itemCode}`
}

// Batch name as shown in pickers: an MRP batch drops its item code, which the picker already shows
export function batchLabel(batchNo, itemCode) {
  const suffix = `-${itemCode}`
  return batchNo && itemCode && batchNo.startsWith('MRP-') && batchNo.endsWith(suffix)
    ? batchNo.slice(0, -suffix.length)
    : batchNo
}
