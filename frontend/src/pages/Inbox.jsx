import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { useAsync } from '../hooks'
import { dateTime, money } from '../format'
import ReviewActions from '../components/ReviewActions'
import { Card, Empty, ErrorBox, PageHeader, ReviewBadge, RiskScore, RuleChip, SampleTag, Spinner, StatusBadge, Td, Th } from '../components/ui'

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
      <PageHeader title="Review queue" subtitle="Every audited invoice lands here. Warning and Failed invoices wait for a reviewer before they are final." />
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <div className="flex gap-1 rounded-md bg-slate-200/60 p-0.5 text-sm">
          {TABS.map(([k, t]) => (
            <button key={k} onClick={() => setTab(k)} className={`rounded px-3 py-1 ${tab === k ? 'bg-white font-medium shadow-sm' : 'text-slate-600 hover:text-slate-900'}`}>
              {t} {tabCount[k] !== undefined && <span className="num text-xs text-slate-400">{tabCount[k]}</span>}
            </button>
          ))}
        </div>
        {tab !== 'review' && (
          <form onSubmit={(e) => { e.preventDefault(); setSearch(q) }} className="flex gap-2">
            <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search invoice no, vendor, customer" className="w-64 rounded-md border border-slate-300 px-3 py-1.5 text-sm" />
          </form>
        )}
      </div>

      <Card className="!p-0">
        {list.loading ? <div className="px-4"><Spinner /></div> : list.error ? <div className="p-4"><ErrorBox message={list.error} /></div> : rows.length === 0 ? (
          <Empty>{tab === 'review' ? 'Nothing is waiting for review. Upload invoices, or load the sample invoices from the first page.' : 'No invoices here yet.'}</Empty>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200">
              <thead className="bg-slate-50"><tr><Th>Invoice</Th><Th>Vendor</Th><Th>Total</Th><Th>Audit</Th><Th>Score</Th><Th>Why</Th><Th>Review</Th><Th>{tab === 'review' ? 'Decision' : 'Audited'}</Th></tr></thead>
              <tbody className="divide-y divide-slate-100">
                {rows.map((i) => (
                  <tr key={i.id} className="hover:bg-slate-50/70">
                    <Td>
                      <Link to={`/invoices/${i.id}`} className="font-medium text-indigo-700 hover:underline">{i.invoice_no || i.source_filename}</Link>
                      <div className="mt-0.5 flex items-center gap-1 whitespace-nowrap text-xs text-slate-500">{i.date || 'no date'} {i.is_sample && <SampleTag />}</div>
                    </Td>
                    <Td>{i.vendor || <span className="text-slate-400">unknown</span>}</Td>
                    <Td className="num whitespace-nowrap">{money(i.total)}</Td>
                    <Td><StatusBadge status={i.audit_status} /></Td>
                    <Td><RiskScore score={i.risk_score} /></Td>
                    <Td><div className="flex max-w-xs flex-wrap gap-1">{i.rules_fired.length ? i.rules_fired.map((r) => <RuleChip key={r} rule={r} />) : <span className="text-slate-400">no issues</span>}</div></Td>
                    <Td><ReviewBadge status={i.review_status} /></Td>
                    <Td>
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
        <p className="mt-3 text-xs text-slate-500">Invoices marked “Correction requested” can be corrected from their detail page, which re-runs every check.</p>
      )}
    </>
  )
}
