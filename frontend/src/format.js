// Indian digit grouping (12,34,567) everywhere a number is shown.
const inrWhole = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 })
const inrFull = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', minimumFractionDigits: 2, maximumFractionDigits: 2 })
const plain = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 2 })

const foreignFmt = {}
const foreign = (code) => (foreignFmt[code] ||= new Intl.NumberFormat('en-US', { style: 'currency', currency: code, minimumFractionDigits: 2, maximumFractionDigits: 2 }))

/** An amount in its own currency. Rupees use Indian commas and drop a whole .00 to keep tables calm;
 *  dollars, euros and pounds always show two decimals with their own symbol. No currency means rupees. */
export const money = (v, currency = 'INR') => {
  if (v === null || v === undefined || v === '' || Number.isNaN(Number(v))) return '-'
  const n = Number(v)
  const code = currency || 'INR'
  if (code !== 'INR') { try { return foreign(code).format(n) } catch { return `${code} ${n.toFixed(2)}` } }
  return Number.isInteger(n) ? inrWhole.format(n) : inrFull.format(n)
}

/** Sum invoice totals per currency, so rupees are never added to dollars. */
export const totalsByCurrency = (items) => items.reduce((acc, i) => {
  const code = i.currency || 'INR'
  acc[code] = (acc[code] || 0) + (Number(i.total) || 0)
  return acc
}, {})

/** "$11.80 (USD), €5.00 (EUR)" for every non-rupee entry of totalsByCurrency, or '' when there is none. */
export const otherCurrencies = (byCode) => Object.entries(byCode).filter(([c]) => c !== 'INR')
  .map(([c, t]) => `${money(t, c)} (${c})`).join(', ')
export const num = (v) => (v === null || v === undefined || Number.isNaN(Number(v)) ? '-' : plain.format(Number(v)))

/** Re-group comma-formatted numbers inside backend-written sentences (76,700.00 -> 76,700, 145,022 -> 1,45,022).
 *  Only numbers that already have thousands separators are touched, so GSTINs and invoice numbers are safe. */
export const indianise = (text) =>
  String(text ?? '').replace(/(?<![\w.,])\d{1,3}(?:,\d{3})+(?:\.\d+)?(?![\w,])/g, (m) => plain.format(Number(m.replace(/,/g, ''))))

export const dateTime = (iso) => {
  if (!iso) return '-'
  const d = new Date(iso)
  return d.toLocaleString('en-IN', { day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' })
}

export const ago = (iso) => {
  if (!iso) return ''
  const s = (Date.now() - new Date(iso).getTime()) / 1000
  if (s < 60) return 'just now'
  if (s < 3600) return `${Math.floor(s / 60)} min ago`
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`
  if (s < 86400 * 7) return `${Math.floor(s / 86400)} d ago`
  return new Date(iso).toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' })
}

export const label = (s) => String(s || '').replace(/_/g, ' ').replace(/^\w/, (c) => c.toUpperCase())

/** Plain-language names for rule codes. The code itself is kept for tooltips. */
const RULE_NAMES = {
  MISSING_REQUIRED_FIELD: 'Missing required field',
  GSTIN_MISSING: 'GSTIN missing',
  GSTIN_FORMAT_INVALID: 'Invalid GSTIN format',
  GSTIN_CHECKSUM_INVALID: 'Invalid GSTIN checksum',
  FUTURE_DATE: 'Future-dated invoice',
  DUPLICATE_INVOICE: 'Duplicate invoice',
  LINE_ITEMS_SUBTOTAL_MISMATCH: 'Line items don\u2019t add up',
  AMOUNT_NOT_POSITIVE: 'Amount not positive',
  TOTAL_NOT_POSITIVE: 'Total not positive',
  TOTAL_MISMATCH: 'Total doesn\u2019t add up',
  POOR_OCR: 'Poor scan quality',
  HIGH_VALUE: 'High-value invoice',
  INVALID_DOCUMENT: 'Not a valid invoice',
  VENDOR_AMOUNT_ANOMALY: 'Unusual amount for this vendor',
  VENDOR_FIRST_TIME_HIGH_VALUE: 'New vendor, high value',
  VENDOR_GSTIN_CHANGED: 'Vendor GSTIN changed',
  FOREIGN_CURRENCY: 'Foreign currency',
}
export const ruleName = (code) => RULE_NAMES[code] || label(String(code).toLowerCase())

/** One short line for a vendor flag; the full explanation lives on the invoice page. */
export const shortFlag = (flag, thresholds) => {
  const m = String(flag.message || '')
  if (flag.rule === 'VENDOR_AMOUNT_ANOMALY') {
    const x = m.match(/is ([\d.]+)x/)
    return x ? `${x[1]}\u00d7 this vendor\u2019s usual invoice` : 'Much higher than usual'
  }
  if (flag.rule === 'VENDOR_FIRST_TIME_HIGH_VALUE') return `First invoice from this vendor, above ${money(thresholds?.first_time_vendor_threshold ?? 50000)}`
  if (flag.rule === 'VENDOR_GSTIN_CHANGED') return 'GSTIN differs from the one used before'
  return m.length > 70 ? `${m.slice(0, 67)}\u2026` : m
}
