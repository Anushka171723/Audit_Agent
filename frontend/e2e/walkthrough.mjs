// End-to-end walkthrough of the UI in a real browser (sample mode -> queue -> approve -> reject without a
// note -> correct fields -> vendors -> history -> evaluation). Not part of the unit tests.
//
// Needs: backend on :8000 in demo mode with a FRESH in-memory store (restart it first), and the dev server
// on :5173 (npm run dev). Uses an installed browser via playwright-core; verified on Windows with Edge.
//   npm run e2e                       # no screenshots
//   npm run e2e -- ../docs/screenshots
// Set E2E_BROWSER=chrome (default msedge) to pick another installed browser.
import { chromium } from 'playwright-core'
const SHOTS = process.argv[2]
const shot = (name, opts = {}) => (SHOTS ? page.screenshot({ path: `${SHOTS}/${name}.png`, ...opts }) : null)
const browser = await chromium.launch({ channel: process.env.E2E_BROWSER || 'msedge', headless: true })
const page = await browser.newPage({ viewport: { width: 1360, height: 900 } })
const errors = []
page.on('pageerror', (e) => errors.push('pageerror: ' + e.message))
page.on('console', (m) => m.type() === 'error' && errors.push('console: ' + m.text()))
const log = (...a) => console.log(...a)

// dashboard: empty state first, then load the sample data from it
await page.goto('http://localhost:5173/')
await page.getByText('Audit your first invoice').waitFor()
log('dashboard empty state shown')
await shot('00-dashboard-empty')
await page.getByRole('button', { name: /Load sample data/ }).click()
await page.getByRole('heading', { name: 'Recent activity' }).waitFor()
await page.waitForFunction(() => !document.body.innerText.includes('Audit your first invoice'))
log('dashboard after samples:', JSON.stringify(await page.locator('a.lift').allInnerTexts()).replace(/\\n/g, ' '))
await shot('01-dashboard', { fullPage: true })

// upload page: sample mode shows the batch result
await page.getByRole('link', { name: 'Upload & audit' }).first().click()
await page.getByText('Try sample data').waitFor()
await page.getByRole('button', { name: /Show sample results/ }).click()
await page.getByText('Sample invoices (synthetic)').waitFor({ timeout: 20000 })
log('sample batch rendered; rows:', await page.locator('tbody tr').count())
await shot('02-sample-results', { fullPage: true })

// review queue
await page.getByRole('link', { name: /Review queue/ }).first().click()
await page.getByText('Needs review').first().waitFor()
await page.locator('tbody tr').first().waitFor()
log('queue rows:', await page.locator('tbody tr').count())
await shot('03-review-queue', { fullPage: true })

// approve from the queue (modal + note)
const rowsBefore = await page.locator('tbody tr').count()
await page.getByRole('button', { name: 'Approve' }).first().click()
await page.getByLabel('Note').fill('Verified against PO')
await page.getByRole('dialog').getByRole('button', { name: 'Approve' }).click()
await page.waitForFunction((n) => document.querySelectorAll('tbody tr').length === n - 1, rowsBefore, { timeout: 10000 })
log('approved from queue; rows now', await page.locator('tbody tr').count())

// reject without a note must show the API error
await page.getByRole('button', { name: 'Reject' }).first().click()
await page.getByRole('dialog').getByRole('button', { name: 'Reject' }).click()
await page.getByRole('alert').waitFor()
log('reject w/o note error:', await page.getByRole('alert').innerText())
await page.getByRole('button', { name: 'Cancel' }).click()

// invoice detail with total mismatch -> correct it
await page.getByRole('link', { name: 'SMP-2001' }).click()
await page.getByText('Findings').waitFor()
log('detail findings:', await page.getByText('Total doesn\u2019t add up').count() > 0)
await shot('04-invoice-detail', { fullPage: true })
await page.getByRole('button', { name: 'Correct fields' }).click()
await page.getByLabel('Total', { exact: true }).fill('47200')
await page.getByLabel(/Note/).last().fill('Total omitted GST')
await page.getByRole('button', { name: /Save & re-run/ }).click()
await page.getByText('Fields corrected, checks re-run').waitFor({ timeout: 10000 })
log('after correction status:', await page.locator('h1').innerText())
await shot('05-after-correction', { fullPage: true })

// vendors / history / reports
await page.goto('http://localhost:5173/vendors')
await page.getByText('Anomaly flags').waitFor()
await page.getByRole('button', { name: 'Meridian Office Supplies Pvt Ltd' }).click()
await page.getByText('GSTIN history').waitFor()
await shot('06-vendors', { fullPage: true })
await page.goto('http://localhost:5173/history')
await page.locator('tbody tr').first().waitFor()
await shot('07-history', { fullPage: true })
await page.goto('http://localhost:5173/reports')
await page.getByText('Seeded defects detected').waitFor()
await page.waitForFunction(() => !document.body.innerText.includes('Measuring'), null, { timeout: 30000 })
const evalCard = await page.getByText(/^\d+\/\d+$/).first().innerText()
log('eval card:', evalCard)
if (evalCard !== '29/32') { console.error('EVAL MISMATCH', evalCard); process.exitCode = 1 }
await shot('08-reports', { fullPage: true })

log('JS errors:', JSON.stringify(errors))
// one 422 is expected: the empty-note rejection above
const unexpected = errors.filter((e) => !e.includes('422'))
if (unexpected.length) { console.error('UNEXPECTED JS ERRORS', unexpected); process.exitCode = 1 }
await browser.close()
