import { Link } from 'react-router-dom'
import { api } from '../api'
import { useAsync } from '../hooks'
import { ago, label, money, num, otherCurrencies, totalsByCurrency } from '../format'
import Icon from '../components/Icon'
import { Donut } from '../components/charts'
import EmptyActions from '../components/EmptyActions'
import { Card, Empty, ErrorBox, StatCard, Spinner } from '../components/ui'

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

const STEPS = [
  { icon: 'upload', title: 'Upload', text: 'Drop a PDF or a photo of an invoice.' },
  { icon: 'document', title: 'Extract', text: 'AI reads the fields and line items.' },
  { icon: 'check', title: 'Rules check', text: 'Fixed rules test every number.' },
  { icon: 'user', title: 'Human review', text: 'A person approves or rejects.' },
  { icon: 'history', title: 'Audit trail', text: 'Every action is logged for good.' },
]
const TRUST = ['People stay in control', 'Every action is logged', 'Rules decide, AI only extracts']

function Hero() {
  return (
    <section className="hero relative overflow-hidden rounded-3xl px-6 py-10 shadow-lift md:px-12 md:py-14">
      <p className="text-sm font-semibold uppercase tracking-widest text-[#FFB3CF]">Invoice audit</p>
      <h1 className="mt-3 max-w-2xl text-3xl font-bold leading-tight tracking-tight md:text-5xl">Check every invoice. Keep people in charge.</h1>
      <p className="hero-muted mt-4 max-w-xl text-base md:text-lg">Upload an invoice and see in seconds what looks wrong and why.</p>
      <ul className="mt-6 flex flex-wrap gap-2.5">
        {TRUST.map((t) => (
          <li key={t} className="hero-chip inline-flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-sm font-medium"><Icon name="tick" className="h-3.5 w-3.5 text-[#FFB3CF]" />{t}</li>
        ))}
      </ul>
      <Link to="/upload" className="mt-8 inline-flex items-center gap-2 rounded-xl bg-white px-6 py-3 text-base font-semibold text-[#16131A] shadow-md transition hover:-translate-y-px hover:shadow-lg focus-visible:outline-white">
        <Icon name="upload" className="h-5 w-5" />Upload invoice
      </Link>
    </section>
  )
}

function HowItWorks() {
  return (
    <section aria-labelledby="how-title">
      <h2 id="how-title" className="mb-4 text-xl font-semibold text-heading">How it works</h2>
      <ol className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        {STEPS.map((st, n) => (
          <li key={st.title} className="step-card relative flex items-center gap-4 rounded-2xl border border-line bg-card p-4 shadow-card lg:block lg:p-5">
            <div className="flex items-center justify-between">
              <span className="num flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-accent text-sm font-bold text-on-accent">{n + 1}</span>
              <span className="hidden h-10 w-10 items-center justify-center rounded-xl bg-accent-soft text-accent-text lg:flex"><Icon name={st.icon} className="h-5 w-5" /></span>
            </div>
            <div className="min-w-0 flex-1">
              <h3 className="text-base font-semibold text-heading lg:mt-4">{st.title}</h3>
              <p className="mt-0.5 text-sm text-muted lg:mt-1">{st.text}</p>
            </div>
          </li>
        ))}
      </ol>
    </section>
  )
}

export default function Dashboard() {
  const all = useAsync(loadAll, [])
  const recent = useAsync(() => api.history({ limit: 6 }), [])
  const reloadAll = () => { all.reload(); recent.reload() }

  const c = all.data?.counts
  const total = c?.total || 0
  const counted = (all.data?.items || []).filter((i) => i.review_status !== 'superseded')   // a replaced invoice is not counted twice
  const byCurrency = totalsByCurrency(counted)
  const amount = byCurrency.INR || 0   // rupees only: other currencies are never added in
  const others = otherCurrencies(byCurrency)
  const inrCount = counted.filter((i) => (i.currency || 'INR') === 'INR').length
  const pct = (n) => (total ? `${Math.round((n / total) * 100)}% of all invoices` : 'No invoices yet')
  const waiting = c?.awaiting_review || 0

  return (
    <>

      {all.error ? <ErrorBox message={all.error} /> : !c ? <Spinner /> : (
        <div className="space-y-10">
          <Hero />
          <HowItWorks />
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-[1.15fr_1fr_1fr_1fr_1.6fr]">
            <StatCard icon="document" label="Total invoices" value={num(total)} hint={waiting ? `${num(waiting)} awaiting review` : 'Nothing waiting'} to="/inbox?tab=all" />
            <StatCard icon="tick" tone="ok" label="Passed" value={num(c.passed)} hint={pct(c.passed)} to="/inbox?tab=passed" />
            <StatCard icon="warning" tone="warn" label="Warning" value={num(c.warning)} hint={pct(c.warning)} to="/inbox?tab=warning" />
            <StatCard icon="cross" tone="bad" label="Failed" value={num(c.failed)} hint={pct(c.failed)} to="/inbox?tab=failed" />
            <StatCard icon="rupee" tone="info" label={others ? 'Total audited (INR)' : 'Total amount audited'} value={money(amount)} hint={others ? `${num(inrCount)} rupee invoice${inrCount === 1 ? '' : 's'} · not added: ${others}` : `across ${num(total)} invoice${total === 1 ? '' : 's'}`} className="col-span-2 lg:col-span-1" />
          </div>

          {total === 0 ? (
            <Card>
              <Empty icon="upload" title="Audit your first invoice" action={<EmptyActions onLoaded={reloadAll} />}>Your totals, outcomes and recent activity will appear here.</Empty>
            </Card>
          ) : (
            waiting > 0 && (
              <Link to="/inbox" className="lift flex items-center gap-3 rounded-2xl border border-accent/30 bg-accent-soft px-5 py-4">
                <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-accent text-on-accent"><Icon name="inbox" className="h-5 w-5" /></span>
                <div className="min-w-0 flex-1 text-sm"><b className="text-heading">{num(waiting)} invoice{waiting === 1 ? ' is' : 's are'} waiting for a decision.</b> <span className="text-muted">Approve, reject or request a correction.</span></div>
                <span className="hidden items-center gap-1 text-sm font-semibold text-accent-text sm:flex">Open queue <Icon name="arrow" className="h-4 w-4" /></span>
              </Link>
            )
          )}

          <div className="grid gap-8 lg:grid-cols-5">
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
                  <span className="num text-4xl font-bold text-heading">{num(total)}</span>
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

            <Card title="Recent activity" flush className="lg:col-span-3" action={<Link to="/history" className="text-sm font-medium text-accent-text hover:text-accent-hover">View all</Link>}>
              {recent.loading ? <div className="px-4"><Spinner /></div> : recent.error ? <div className="p-4"><ErrorBox message={recent.error} /></div> : <Activity events={recent.data.items} />}
            </Card>
          </div>
        </div>
      )}
    </>
  )
}
