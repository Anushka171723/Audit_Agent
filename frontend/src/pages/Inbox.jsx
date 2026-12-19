import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { useAsync } from '../hooks'
import { dateTime, money } from '../format'
import ReviewActions from '../components/ReviewActions'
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
  const [tab, setTab] = useState('review')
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
        <div className="flex max-w-full gap-1 overflow-x-auto rounded-lg bg-slate-200/60 p-0.5 text-sm">
          {TABS.map(([k, t]) => (
            <button key={k} onClick={() => setTab(k)} className={`whitespace-nowrap rounded-md px-3 py-1.5 font-medium transition-colors ${tab === k ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-500 hover:text-slate-900'}`}>
              {t} {tabCount[k] !== undefined && <span className="num text-xs text-slate-400">{tabCount[k]}</span>}
            </button>
          ))}
        </div>
        {tab !== 'review' && (
          <form onSubmit={(e) => { e.preventDefault(); setSearch(q) }} className="flex gap-2">
            <div className="relative"><Icon name="search" className="pointer-events-none absolute left-2.5 top-2 h-4 w-4 text-slate-400" /><input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search invoices" aria-label="Search invoices" className="w-56 rounded-md border border-slate-300 py-1.5 pl-8 pr-3 text-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500" /></div>
          </form>
        )}
      </div>

      <Card flush>
        {list.loading ? <div className="px-4"><Spinner /></div> : list.error ? <div className="p-4"><ErrorBox message={list.error} /></div> : rows.length === 0 ? (
          tab === 'review' ? (
          <Empty icon="check" title="You're all caught up" action={<Link to="/"><Button variant="primary">Upload an invoice</Button></Link>}>Nothing is waiting for a decision.</Empty>
        ) : (
          <Empty icon="inbox" title={search ? 'No matches' : 'Nothing here yet'}>{search ? 'Try a different search.' : 'Audited invoices will show up in this list.'}</Empty>
        )
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200">
              <thead className="bg-slate-50"><tr><Th>Invoice</Th><Th className="hidden sm:table-cell">Vendor</Th><Th>Total</Th><Th>Audit</Th><Th className="hidden md:table-cell">Score</Th><Th className="hidden lg:table-cell">Why</Th>{tab !== 'review' && <Th className="hidden md:table-cell">Review</Th>}<Th className="hidden sm:table-cell">{tab === 'review' ? 'Decision' : 'Audited'}</Th></tr></thead>
              <tbody className="divide-y divide-slate-100">
                {rows.map((i) => (
                  <tr key={i.id} className="transition-colors hover:bg-indigo-50/40">
                    <Td>
                      <Link to={`/invoices/${i.id}`} className="font-medium text-indigo-700 hover:underline">{i.invoice_no || i.source_filename}</Link>
                      <div className="mt-0.5 flex items-center gap-1 whitespace-nowrap text-xs text-slate-500">{i.date || 'no date'} {i.is_sample && <SampleTag />}</div>
                    </Td>
                    <Td className="hidden min-w-[9rem] sm:table-cell">{i.vendor || <span className="text-slate-400">unknown</span>}</Td>
                    <Td className="num whitespace-nowrap">{money(i.total)}</Td>
                    <Td><StatusBadge status={i.audit_status} /></Td>
                    <Td className="hidden md:table-cell"><RiskScore score={i.risk_score} /></Td>
                    <Td className="hidden lg:table-cell"><div className="flex max-w-xs flex-wrap gap-1">{i.rules_fired.length ? i.rules_fired.map((r) => <RuleChip key={r} rule={r} />) : <span className="text-slate-400">no issues</span>}</div></Td>
                    {tab !== 'review' && <Td className="hidden md:table-cell"><ReviewBadge status={i.review_status} /></Td>}
                    <Td className="hidden whitespace-nowrap sm:table-cell">
                      {tab === 'review'
                        ? <ReviewActions compact invoice={i} onDone={list.reload} allow={i.review_status === 'correction_requested' ? ['reject'] : undefined} />
                        : <span className="text-xs text-slate-500">{dateTime(i.created_at)}</span>}
                    </Td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
      {tab === 'review' && rows.some((i) => i.review_status === 'correction_requested') && (
        <p className="mt-3 text-xs text-slate-500">Corrections are made on the invoice page.</p>
      )}
    </>
  )
}
