import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api } from '../api'
import { useAsync } from '../hooks'
import { dateTime, label } from '../format'
import EmptyActions from '../components/EmptyActions'
import { Card, Empty, ErrorBox, PageHeader, Spinner, Td, Th } from '../components/ui'

const ACTIONS = ['audited', 'approved', 'rejected', 'correction_requested', 'fields_corrected', 'superseded', 'reissue_linked']
const PAGE = 50

const ACTION_PILL = {
  approved: 'bg-ok-soft text-ok-text ring-ok/30',
  rejected: 'bg-bad-soft text-bad-text ring-bad/30',
  correction_requested: 'bg-warn-soft text-warn-text ring-warn/30',
  fields_corrected: 'bg-info-soft text-info-text ring-info/30',
}

export default function History() {
  const navigate = useNavigate()
  const [action, setAction] = useState('')
  const [page, setPage] = useState(0)
  const { data, error, loading, reload } = useAsync(() => api.history({ action, skip: page * PAGE, limit: PAGE }), [action, page])

  return (
    <>
      <PageHeader title="Audit history" subtitle="Every audit, decision and correction, in order.">
        <select value={action} onChange={(e) => { setAction(e.target.value); setPage(0) }} className="rounded-md border border-line bg-card px-2 py-1.5 text-sm" aria-label="Filter by action">
          <option value="">All actions</option>
          {ACTIONS.map((a) => <option key={a} value={a}>{label(a)}</option>)}
        </select>
      </PageHeader>
      <Card flush>
        {loading ? <div className="px-4"><Spinner /></div> : error ? <div className="p-4"><ErrorBox message={error} /></div> : data.items.length === 0 ? <Empty icon="history" title="No activity yet" action={action ? null : <EmptyActions onLoaded={reload} />}>Every audit, decision and correction will be logged here.</Empty> : (
          <>
          <ul className="divide-y divide-line md:hidden">
            {data.items.map((e) => (
              <li key={e.id}>
                <Link to={`/invoices/${e.invoice_id}`} className="row-link block px-4 py-4">
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <div className="break-all font-semibold text-accent-text">{e.invoice_no || e.invoice_id.slice(0, 8)}</div>
                      <div className="mt-0.5 text-sm text-muted">{e.vendor || 'Unknown vendor'}</div>
                    </div>
                    <span className={`shrink-0 rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${ACTION_PILL[e.action] || 'bg-subtle text-body ring-line'}`}>{label(e.action)}</span>
                  </div>
                  <div className="mt-2 text-xs text-muted">{dateTime(e.timestamp)} · by {e.actor}</div>
                </Link>
              </li>
            ))}
          </ul>
          <div className="hidden overflow-x-auto md:block">
            <table className="min-w-full divide-y divide-line">
              <thead className="bg-subtle"><tr><Th>When</Th><Th>Invoice</Th><Th>Action</Th><Th>By</Th><Th className="hidden md:table-cell">Status change</Th><Th className="hidden lg:table-cell">Note</Th></tr></thead>
              <tbody className="divide-y divide-line">
                {data.items.map((e) => (
                  <tr key={e.id} className="row-link" onClick={(ev) => !ev.target.closest('a,button') && navigate(`/invoices/${e.invoice_id}`)}>
                    <Td className="whitespace-nowrap text-muted">{dateTime(e.timestamp)}</Td>
                    <Td><Link className="font-medium text-accent-text hover:underline" to={`/invoices/${e.invoice_id}`}>{e.invoice_no || e.invoice_id.slice(0, 8)}</Link><div className="text-xs text-muted">{e.vendor}</div></Td>
                    <Td>{label(e.action)}</Td><Td>{e.actor}</Td>
                    <Td className="hidden whitespace-nowrap text-body md:table-cell">{e.previous_status ? `${label(e.previous_status)} → ` : ''}{label(e.new_status)}</Td>
                    <Td className="hidden max-w-sm text-body lg:table-cell">{e.note}</Td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          </>
        )}
      </Card>
      {data && data.total > PAGE && (
        <div className="mt-3 flex items-center justify-between text-sm text-body">
          <button disabled={page === 0} onClick={() => setPage(page - 1)} className="disabled:opacity-40">← Newer</button>
          <span>{page * PAGE + 1}–{Math.min((page + 1) * PAGE, data.total)} of {data.total}</span>
          <button disabled={(page + 1) * PAGE >= data.total} onClick={() => setPage(page + 1)} className="disabled:opacity-40">Older →</button>
        </div>
      )}
    </>
  )
}
