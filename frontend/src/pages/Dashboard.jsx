import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { useAsync } from '../hooks'
import { ago, label, money, num } from '../format'
import Icon from '../components/Icon'
import { Donut } from '../components/charts'
import { Button, Card, Empty, ErrorBox, PageHeader, StatCard, Spinner } from '../components/ui'

/** Every invoice, page by page (the API caps a page at 200). Only needed for the amount total. */
async function loadAll() {
  const first = await api.invoices({ limit: 200 })
  let items = first.items
  while (items.length < first.total && items.length < 5000) {
    const more = await api.invoices({ limit: 200, skip: items.length })
    if (!more.items.length) break
    items = items.concat(more.items)
  }
  return { counts: first.counts, items }
}

const EVENT = {
  audited: { text: 'audited', icon: 'document', tone: 'bg-subtle text-muted' },
  approved: { text: 'approved', icon: 'tick', tone: 'bg-ok-soft text-ok-text' },
  rejected: { text: 'rejected', icon: 'x', tone: 'bg-bad-soft text-bad-text' },
  correction_requested: { text: 'sent back for correction', icon: 'edit', tone: 'bg-warn-soft text-warn-text' },
  fields_corrected: { text: 'corrected and re-checked', icon: 'edit', tone: 'bg-info-soft text-info-text' },
}

function Activity({ events }) {
  if (!events.length) return <Empty icon="history" compact title="No activity yet">Audits and decisions will show up here.</Empty>
  return (
    <ul className="divide-y divide-line">
      {events.map((e) => {
        const ev = EVENT[e.action] || { text: label(e.action), icon: 'document', tone: 'bg-subtle text-muted' }
        return (
          <li key={e.id}>
            <Link to={`/invoices/${e.invoice_id}`} className="row-link flex items-center gap-3 px-4 py-3">
              <span className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-full ${ev.tone}`}><Icon name={ev.icon} className="h-4 w-4" /></span>
              <div className="min-w-0 flex-1">
                <div className="truncate text-sm text-heading"><b className="font-semibold">{e.invoice_no || 'Invoice'}</b> {ev.text}</div>
                <div className="truncate text-xs text-muted">{e.vendor || 'Unknown vendor'} · by {e.actor}</div>
              </div>
              <span className="shrink-0 text-xs text-muted" title={e.timestamp}>{ago(e.timestamp)}</span>
            </Link>
          </li>
        )
      })}
    </ul>
  )
}

export default function Dashboard() {
  const all = useAsync(loadAll, [])
  const recent = useAsync(() => api.history({ limit: 6 }), [])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const loadSamples = async () => {
    setBusy(true); setError('')
    try { await api.loadSamples(); all.reload(); recent.reload() } catch (e) { setError(e.message) } finally { setBusy(false) }
  }

  const c = all.data?.counts
  const total = c?.total || 0
  const amount = (all.data?.items || []).reduce((a, i) => a + (Number(i.total) || 0), 0)
  const pct = (n) => (total ? `${Math.round((n / total) * 100)}% of all invoices` : 'No invoices yet')
  const waiting = c?.awaiting_review || 0

  return (
    <>
      <PageHeader title="Dashboard" subtitle="Where your invoices stand right now.">
        <Link to="/upload"><Button variant="primary" className="!px-4 !py-2"><Icon name="upload" className="h-4 w-4" />Upload invoice</Button></Link>
      </PageHeader>

      {all.error ? <ErrorBox message={all.error} /> : !c ? <Spinner /> : (
        <div className="space-y-6">
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-[1.15fr_1fr_1fr_1fr_1.6fr]">
            <StatCard icon="document" label="Total invoices" value={num(total)} hint={waiting ? `${num(waiting)} awaiting review` : 'Nothing waiting'} to="/inbox?tab=all" />
            <StatCard icon="tick" tone="ok" label="Passed" value={num(c.passed)} hint={pct(c.passed)} to="/inbox?tab=passed" />
            <StatCard icon="warning" tone="warn" label="Warning" value={num(c.warning)} hint={pct(c.warning)} to="/inbox?tab=warning" />
            <StatCard icon="cross" tone="bad" label="Failed" value={num(c.failed)} hint={pct(c.failed)} to="/inbox?tab=failed" />
            <StatCard icon="rupee" tone="info" label="Total amount audited" value={money(amount)} hint={`across ${num(total)} invoice${total === 1 ? '' : 's'}`} className="col-span-2 lg:col-span-1" />
          </div>

          {total === 0 ? (
            <Card>
              <Empty icon="upload" title="Audit your first invoice" action={
                <div className="flex flex-wrap justify-center gap-2">
                  <Link to="/upload"><Button variant="primary"><Icon name="upload" className="h-4 w-4" />Upload an invoice</Button></Link>
                  <Button onClick={loadSamples} disabled={busy}><Icon name="sparkles" className="h-4 w-4" />{busy ? 'Loading…' : 'Try sample data'}</Button>
                </div>
              }>Your totals, outcomes and recent activity will appear here.</Empty>
              <div className="px-4 pb-4"><ErrorBox message={error} /></div>
            </Card>
          ) : (
            waiting > 0 && (
              <Link to="/inbox" className="lift flex items-center gap-3 rounded-xl border border-accent/30 bg-accent-soft px-4 py-3">
                <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-accent text-on-accent"><Icon name="inbox" className="h-5 w-5" /></span>
                <div className="min-w-0 flex-1 text-sm"><b className="text-heading">{num(waiting)} invoice{waiting === 1 ? ' is' : 's are'} waiting for a decision.</b> <span className="text-muted">Approve, reject or request a correction.</span></div>
                <span className="hidden items-center gap-1 text-sm font-semibold text-accent sm:flex">Open queue <Icon name="arrow" className="h-4 w-4" /></span>
              </Link>
            )
          )}

          <div className="grid gap-6 lg:grid-cols-5">
            <Card title="Audit outcomes" className="lg:col-span-2">
              <div className="flex h-full flex-col items-center justify-center gap-6 py-2 sm:flex-row lg:flex-col xl:flex-row">
                <Donut
                  ariaLabel={`Passed ${c.passed}, warning ${c.warning}, failed ${c.failed}`}
                  segments={[
                    { label: 'Passed', value: c.passed, color: 'var(--c-chart-4)' },
                    { label: 'Warning', value: c.warning, color: 'var(--c-chart-3)' },
                    { label: 'Failed', value: c.failed, color: 'var(--c-chart-5)' },
                  ]}
                >
                  <span className="num text-3xl font-bold text-heading">{num(total)}</span>
                  <span className="text-xs text-muted">invoices</span>
                </Donut>
                <ul className="w-full space-y-2.5 text-sm">
                  {[['Passed', c.passed, 'var(--c-chart-4)'], ['Warning', c.warning, 'var(--c-chart-3)'], ['Failed', c.failed, 'var(--c-chart-5)']].map(([name, n, color]) => (
                    <li key={name} className="flex items-center gap-2">
                      <span className="h-3 w-3 rounded-sm" style={{ background: color }} />
                      <span className="flex-1 text-body">{name}</span>
                      <span className="num font-semibold text-heading">{num(n)}</span>
                      <span className="num w-10 text-right text-xs text-muted">{total ? `${Math.round((n / total) * 100)}%` : '–'}</span>
                    </li>
                  ))}
                </ul>
              </div>
            </Card>

            <Card title="Recent activity" flush className="lg:col-span-3" action={<Link to="/history" className="text-sm font-medium text-accent hover:text-accent-hover">View all</Link>}>
              {recent.loading ? <div className="px-4"><Spinner /></div> : recent.error ? <div className="p-4"><ErrorBox message={recent.error} /></div> : <Activity events={recent.data.items} />}
            </Card>
          </div>
        </div>
      )}
    </>
  )
}
