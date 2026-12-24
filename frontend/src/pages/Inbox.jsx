import { useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { api } from '../api'
import { useAsync } from '../hooks'
import { dateTime, money } from '../format'
import ReviewActions from '../components/ReviewActions'
import EmptyActions from '../components/EmptyActions'
import Icon from '../components/Icon'
import { Button, Card, Empty, ErrorBox, PageHeader, ReviewBadge, RiskScore, RuleChip, SampleTag, Spinner, StatusBadge, Td, Th } from '../components/ui'

const TABS = [
  ['review', 'Needs review'],
  ['passed', 'Passed'],
  ['warning', 'Warning'],
  ['failed', 'Failed'],
  ['all', 'All'],
]

export default function Inbox() {
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const start = params.get('tab')
  const [tab, setTab] = useState(TABS.some(([k]) => k === start) ? start : 'review')
  const [q, setQ] = useState('')
  const [search, setSearch] = useState('')

  const list = useAsync(() => {
    if (tab === 'review') return api.queue({ limit: 200 }).then((r) => ({ ...r, counts: undefined }))
    return api.invoices({ status: ['passed', 'warning', 'failed'].includes(tab) ? tab : undefined, q: search, limit: 200 })
  }, [tab, search])
  const counts = useAsync(() => api.invoices({ limit: 1 }).then((r) => r.counts), [list.data])

  const rows = list.data?.items || []
  const c = counts.data
  const tabCount = { review: c?.awaiting_review, passed: c?.passed, warning: c?.warning, failed: c?.failed, all: c?.total }

  return (
    <>
      <PageHeader title="Review queue" subtitle="Warning and Failed invoices wait here for a decision." />
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <div className="flex max-w-full gap-0.5 rounded-lg bg-subtle p-0.5 text-xs sm:gap-1 sm:text-sm">
          {TABS.map(([k, t]) => (
            <button key={k} onClick={() => setTab(k)} className={`whitespace-nowrap rounded-md px-2 py-1.5 font-medium sm:px-3 transition-colors ${tab === k ? 'bg-card text-heading shadow-sm' : 'text-muted hover:text-heading'}`}>
              {k === 'review' ? <><span className="sm:hidden">Review</span><span className="hidden sm:inline">Needs review</span></> : t} {tabCount[k] !== undefined && <span className="num text-xs text-muted">{tabCount[k]}</span>}
            </button>
          ))}
        </div>
        {tab !== 'review' && (
          <form onSubmit={(e) => { e.preventDefault(); setSearch(q) }} className="flex gap-2">
            <div className="relative"><Icon name="search" className="pointer-events-none absolute left-2.5 top-2 h-4 w-4 text-muted" /><input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search invoices" aria-label="Search invoices" className="w-56 rounded-md border border-line py-1.5 pl-8 pr-3 text-sm focus:border-accent focus:outline-none focus:ring-1 focus:ring-accent" /></div>
          </form>
        )}
      </div>

      <Card flush>
        {list.loading ? <div className="px-4"><Spinner /></div> : list.error ? <div className="p-4"><ErrorBox message={list.error} /></div> : rows.length === 0 ? (
          c?.total === 0 ? (
          <Empty icon="inbox" title="No invoices yet" action={<EmptyActions onLoaded={list.reload} />}>Upload an invoice, or load the sample data to see how the review queue works.</Empty>
        ) : tab === 'review' ? (
          <Empty icon="check" title="You're all caught up" action={<Link to="/upload"><Button variant="primary">Upload an invoice</Button></Link>}>Nothing is waiting for a decision.</Empty>
        ) : (
          <Empty icon="inbox" title={search ? 'No matches' : 'Nothing here yet'}>{search ? 'Try a different search.' : 'Audited invoices will show up in this list.'}</Empty>
        )
        ) : (
          <div className="overflow-x-auto lg:overflow-visible">
            <table className="w-full divide-y divide-line">
              <thead className="bg-subtle"><tr>
                <Th>Invoice</Th><Th>Total</Th><Th>Audit</Th>
                <Th className="hidden md:table-cell">Why</Th>
                {tab !== 'review' && <Th className="hidden lg:table-cell">Review</Th>}
                <Th className="hidden lg:table-cell">{tab === 'review' ? 'Decision' : 'Audited'}</Th>
              </tr></thead>
              <tbody className="divide-y divide-line">
                {rows.map((i) => (
                  <tr key={i.id} className="row-link" onClick={(e) => !e.target.closest('a,button') && navigate(`/invoices/${i.id}`)}>
                    <Td className="!px-3">
                      <div className="flex items-center gap-1.5"><Link to={`/invoices/${i.id}`} className="font-semibold text-accent-text hover:underline">{i.invoice_no || i.source_filename}</Link>{i.is_sample && <SampleTag />}</div>
                      <div className="mt-0.5 max-w-[20rem] text-xs text-muted">{i.vendor || 'Unknown vendor'} · <span className="whitespace-nowrap">{i.date || 'no date'}</span></div>
                    </Td>
                    <Td className="num whitespace-nowrap !px-3 font-medium text-heading">{money(i.total, i.currency)}</Td>
                    <Td className="!px-3"><div className="flex flex-col items-start gap-1.5"><StatusBadge status={i.audit_status} /><RiskScore score={i.risk_score} /></div></Td>
                    <Td className="hidden !px-3 md:table-cell"><div className="flex max-w-md flex-wrap gap-1">{i.rules_fired.length ? i.rules_fired.map((r) => <RuleChip key={r} rule={r} />) : <span className="text-muted">No issues</span>}</div></Td>
                    {tab !== 'review' && <Td className="hidden !px-3 lg:table-cell"><ReviewBadge status={i.review_status} /></Td>}
                    <Td className="hidden whitespace-nowrap !px-3 lg:table-cell">
                      {tab === 'review'
                        ? <ReviewActions compact invoice={i} onDone={list.reload} allow={i.review_status === 'correction_requested' ? ['reject'] : undefined} />
                        : <span className="text-xs text-muted">{dateTime(i.created_at)}</span>}
                    </Td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
      {tab === 'review' && rows.some((i) => i.review_status === 'correction_requested') && (
        <p className="mt-3 text-xs text-muted">Corrections are made on the invoice page.</p>
      )}
    </>
  )
}
