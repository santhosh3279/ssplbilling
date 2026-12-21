// GSTIN starts with the two-digit state code.
export function gstStateRelation(companyGstin, partyGstin) {
  const companyCode = String(companyGstin || '').trim().slice(0, 2)
  const partyCode = String(partyGstin || '').trim().slice(0, 2)
  if (!/^\d{2}$/.test(companyCode) || !/^\d{2}$/.test(partyCode)) return null
  return companyCode === partyCode ? 'in' : 'out'
}

const inState = /\bin[-\s]?state\b/i
const outState = /\bout[-\s]?state\b/i

function regionOf(template) {
  if (inState.test(template)) return 'in'
  if (outState.test(template)) return 'out'
  return null
}

export function filterTaxTemplates(templates, companyGstin, partyGstin) {
  const region = gstStateRelation(companyGstin, partyGstin)
  if (!region) return templates
  return templates.filter(template => !regionOf(template) || regionOf(template) === region)
}

export function matchingTaxTemplate(selected, templates, companyGstin, partyGstin) {
  const region = gstStateRelation(companyGstin, partyGstin)
  if (!selected || !region || regionOf(selected) !== (region === 'in' ? 'out' : 'in')) return selected
  const sameRateAndCompany = name => name.replace(/\b(?:in|out)[-\s]?state\b/i, 'STATE').toLowerCase()
  const counterpart = templates.find(template =>
    regionOf(template) === region && sameRateAndCompany(template) === sameRateAndCompany(selected)
  )
  return counterpart || ''
}

export function isExemptTemplate(template) {
  return /exempt/i.test(template || '')
}

// Purchase bills are strict: no supplier GSTIN allows only exempted templates, otherwise only the
// templates of the supplier's region. Unreadable GSTINs (or no company GSTIN) are not filtered.
export function filterPurchaseTaxTemplates(templates, companyGstin, supplierGstin) {
  if (!String(supplierGstin || '').trim()) return templates.filter(isExemptTemplate)
  const region = gstStateRelation(companyGstin, supplierGstin)
  return region ? templates.filter(template => regionOf(template) === region) : templates
}

// Template to use for the supplier: the selected one when allowed, else its in/out counterpart,
// the preferred (series) one, or the first allowed. With nothing allowed the selection is kept.
export function matchingPurchaseTaxTemplate(selected, templates, companyGstin, supplierGstin, preferred = '') {
  const isAllowed = name => !!name && filterPurchaseTaxTemplates([name], companyGstin, supplierGstin).length > 0
  if (isAllowed(selected)) return selected
  if (supplierGstin && !gstStateRelation(companyGstin, supplierGstin)) return selected
  const allowed = filterPurchaseTaxTemplates(templates, companyGstin, supplierGstin)
  const counterpart = matchingTaxTemplate(selected, templates, companyGstin, supplierGstin)
  if (isAllowed(counterpart)) return counterpart
  if (isAllowed(preferred)) return preferred
  const companySuffix = String(selected || '').match(/ - [^-]+$/)?.[0]
  const regular = allowed.filter(name => !/\bRCM\b|reverse charge/i.test(name))
  return regular.find(name => companySuffix && name.endsWith(companySuffix)) || regular[0] || allowed[0] || selected
}
