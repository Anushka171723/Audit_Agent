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

// accounts: a logged-out visitor lands on the login page; register through the UI (throwaway account, random password)
import { randomUUID } from 'node:crypto'
const account = { name: 'E2E Reviewer', email: `e2e-${Date.now()}@example.test`, password: randomUUID() }
await page.goto('http://localhost:5173/')
await page.waitForURL(/\/login$/)
log('logged-out visitor redirected to login')
await page.getByRole('link', { name: 'Create an account' }).click()
await page.getByLabel('Name').fill(account.name)
await page.getByLabel('Email').fill(account.email)
await page.getByLabel('Password').fill(account.password)
await page.getByRole('button', { name: 'Create account' }).click()
await page.waitForURL((u) => u.pathname === '/')
await page.getByRole('heading', { level: 1, name: /Check every invoice/ }).waitFor()
log('registered and logged in as', account.name)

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
await page.locator('header.sticky').getByRole('link', { name: 'Upload', exact: true }).click()
await page.getByText('Try sample data').waitFor()
await page.getByRole('button', { name: /Show sample results/ }).click()
await page.getByText('Sample invoices (synthetic)').waitFor({ timeout: 20000 })
log('sample batch rendered; rows:', await page.locator('tbody tr').count())
await shot('02-sample-results', { fullPage: true })

// review queue
await page.locator('header.sticky').getByRole('link', { name: /^Queue/ }).click()
await page.getByText('Needs review').first().waitFor()
await page.locator('tbody tr').first().waitFor()
log('queue rows:', await page.locator('tbody tr').count())
await shot('03-review-queue', { fullPage: true })

// approve from the queue (modal + note)
const rowsBefore = await page.locator('tbody tr').count()
await page.getByRole('button', { name: 'Approve anyway' }).first().click()
await page.getByLabel(/Reason/).fill('Verified against PO')
await page.getByRole('dialog').getByRole('button', { name: 'Approve anyway' }).click()
await page.waitForFunction((n) => document.querySelectorAll('tbody tr').length === n - 1, rowsBefore, { timeout: 10000 })
log('approved from queue; rows now', await page.locator('tbody tr').count())

// a decision without a reason is blocked: the button stays disabled until the reason is typed
await page.getByRole('button', { name: 'Reject' }).first().click()
log('reject w/o reason blocked (button disabled):', await page.getByRole('dialog').getByRole('button', { name: 'Reject' }).isDisabled())
await page.getByRole('button', { name: 'Cancel' }).click()

// ask the vendor to reissue: the invoice leaves the review queue
const rowsNow = await page.locator('tbody tr').count()
await page.getByRole('button', { name: 'Ask vendor' }).last().click()
await page.getByLabel(/What must the vendor fix/).fill('Total omits GST, please reissue')
await page.getByRole('dialog').getByRole('button', { name: 'Ask vendor to reissue' }).click()
await page.waitForFunction((n) => document.querySelectorAll('tbody tr').length === n - 1, rowsNow, { timeout: 10000 })
log('asked vendor to reissue; queue rows now', await page.locator('tbody tr').count())

// invoice detail with total mismatch -> correct it
await page.getByRole('link', { name: 'SMP-2001' }).click()
await page.getByRole('heading', { name: /Findings/ }).waitFor()
log('detail findings:', await page.getByText('Total doesn\u2019t add up').count() > 0)
await shot('04-invoice-detail', { fullPage: true })
await page.getByRole('button', { name: 'Fix a reading error' }).click()
await page.getByLabel('Total', { exact: true }).fill('47200')
await page.getByLabel(/Reason/).last().selectOption('extraction_misread')
await page.getByLabel(/Note/).last().fill('Total omitted GST')
await page.getByLabel(/I checked this against the original/).check()
await page.getByRole('button', { name: /Save & re-run/ }).click()
await page.getByText('Reading error fixed, checks re-run').waitFor({ timeout: 10000 })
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

// the audit trail carries the logged-in name, then logging out closes the app again
await page.goto('http://localhost:5173/history')
await page.locator('tbody tr').first().waitFor()
const historyText = await page.locator('tbody').innerText()
if (!historyText.includes(account.name)) { console.error('HISTORY DOES NOT SHOW THE SESSION NAME'); process.exitCode = 1 }
log('history shows the session name:', historyText.includes(account.name))
await page.getByRole('button', { name: 'Log out' }).first().click()
await page.waitForURL(/\/login$/)
await page.goto('http://localhost:5173/inbox')
await page.waitForURL(/\/login$/)
log('after logout the app redirects to login')

log('JS errors:', JSON.stringify(errors))
// Expected: one 422 (the empty-note rejection above) and a few 401s, which are the deliberate logged-out
// probes (the session check on first load, and the redirects after logging out). More than that is a bug.
const unauthorised = errors.filter((e) => e.includes('401'))
if (unauthorised.length > 5) { console.error('TOO MANY 401s (a request went out without a session):', unauthorised.length); process.exitCode = 1 }
const unexpected = errors.filter((e) => !e.includes('422') && !e.includes('401'))
if (unexpected.length) { console.error('UNEXPECTED JS ERRORS', unexpected); process.exitCode = 1 }
await browser.close()
