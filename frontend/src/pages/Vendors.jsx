import { Fragment, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { useAsync } from '../hooks'
import { money } from '../format'
import { Button, Card, Empty, ErrorBox, PageHeader, RuleChip, SampleTag, Spinner, StatusBadge, Td, Th } from '../components/ui'

function VendorDetail({ vkey }) {
  const { data, error, loading } = useAsync(() => api.vendor(vkey), [vkey])
  if (loading) return <Spinner />
  if (error) return <ErrorBox message={error} />
  return (
    <div className="grid gap-4 bg-slate-50 p-4 md:grid-cols-3">
      <div>
        <h4 className="mb-1 text-xs font-semibold uppercase text-slate-500">GSTIN history</h4>
        {data.gstin_history.length === 0 ? <p className="text-sm text-slate-500">No GSTIN on file</p> : (
          <ul className="space-y-1 text-sm">{data.gstin_history.map((g) => (
            <li key={g.gstin}><span className="font-mono text-xs">{g.gstin}</span> <span className="text-slate-500">· {g.invoice_count} invoice(s), {g.first_seen}{g.last_seen !== g.first_seen && ` → ${g.last_seen}`}</span></li>
          ))}</ul>
        )}
        <p className="mt-2 text-xs text-slate-500">Median invoice {money(data.median_amount)} · largest {money(data.max_amount)}{data.duplicates_excluded_from_spend > 0 && ` · ${data.duplicates_excluded_from_spend} flagged duplicate(s) not counted as spend`}</p>
      </div>
      <div>
        <h4 className="mb-1 text-xs font-semibold uppercase text-slate-500">Past issues</h4>
        {Object.keys(data.past_issues).length === 0 ? <p className="text-sm text-slate-500">None</p> : (
          <ul className="space-y-1 text-sm">{Object.entries(data.past_issues).map(([r, n]) => <li key={r} className="flex items-center gap-2"><RuleChip rule={r} /> <span className="num text-slate-500">×{n}</span></li>)}</ul>
        )}
      </div>
      <div>
        <h4 className="mb-1 text-xs font-semibold uppercase text-slate-500">Invoices</h4>
        <ul className="space-y-1 text-sm">{data.invoices.map((i) => (
          <li key={i.id} className="flex items-center gap-2"><Link className="text-indigo-700 hover:underline" to={`/invoices/${i.id}`}>{i.invoice_no || i.source_filename}</Link><span className="num text-slate-500">{money(i.total)}</span><StatusBadge status={i.audit_status} /></li>
        ))}</ul>
      </div>
    </div>
  )
}

export default function Vendors() {
  const vendors = useAsync(() => api.vendors(), [])
  const anomalies = useAsync(() => api.anomalies(), [])
  const [open, setOpen] = useState(null)
  const t = anomalies.data?.thresholds

  return (
    <>
      <PageHeader title="Vendor intelligence" subtitle="Each invoice is compared with that vendor's own history." />

      <Card title={`Anomaly flags (${anomalies.data?.items.length ?? 0})`} className="mb-5">
        {anomalies.loading ? <Spinner /> : anomalies.error ? <ErrorBox message={anomalies.error} /> : anomalies.data.items.length === 0 ? (
          <Empty icon="vendors" title="No anomalies" action={<Link to="/"><Button>Load sample data</Button></Link>}>Unusual amounts or changed GSTINs will appear here.</Empty>
        ) : (
          <ul className="divide-y divide-slate-100">
            {anomalies.data.items.map((a) => (
              <li key={a.id} className="py-3">
                <div className="flex flex-wrap items-center gap-2">
                  <Link className="text-sm font-medium text-indigo-700 hover:underline" to={`/invoices/${a.id}`}>{a.invoice_no || a.source_filename}</Link>
                  <span className="text-sm text-slate-600">{a.vendor}</span><span className="num text-sm text-slate-500">{money(a.total)}</span>
                  <StatusBadge status={a.audit_status} />{a.is_sample && <SampleTag />}
                </div>
                {a.vendor_flags.map((f) => <p key={f.rule} className="mt-1 text-sm text-slate-700"><RuleChip rule={f.rule} /> <span className="ml-1">{f.message}</span></p>)}
              </li>
            ))}
          </ul>
        )}
        {t && (
          <div className="mt-3 flex flex-wrap gap-1.5 border-t border-slate-100 pt-3 text-xs text-slate-500">
            <span className="rounded-full bg-slate-100 px-2.5 py-0.5">Total &gt; {t.amount_multiplier}× vendor median</span>
            <span className="rounded-full bg-slate-100 px-2.5 py-0.5">First invoice &gt; {money(t.first_time_vendor_threshold)}</span>
            <span className="rounded-full bg-slate-100 px-2.5 py-0.5">GSTIN changed</span>
          </div>
        )}
      </Card>

      <Card title="Vendor profiles" flush>
        {vendors.loading ? <div className="px-4"><Spinner /></div> : vendors.error ? <div className="p-4"><ErrorBox message={vendors.error} /></div> : vendors.data.items.length === 0 ? <Empty icon="vendors" title="No vendors yet">Vendor profiles build up as invoices are audited.</Empty> : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200">
              <thead className="bg-slate-50"><tr><Th>Vendor</Th><Th>Invoices</Th><Th className="hidden sm:table-cell">Total spend</Th><Th className="hidden md:table-cell">Average</Th><Th className="hidden sm:table-cell">GSTINs</Th><Th>Flags</Th><Th className="hidden lg:table-cell">Pass / Warn / Fail</Th></tr></thead>
              <tbody className="divide-y divide-slate-100">
                {vendors.data.items.map((v) => (
                  <Fragment key={v.key}>
                    <tr className="cursor-pointer transition-colors hover:bg-indigo-50/40" onClick={() => setOpen(open === v.key ? null : v.key)}>
                      <Td className="font-medium text-slate-900">{open === v.key ? '▾' : '▸'} {v.vendor}</Td>
                      <Td className="num">{v.invoice_count}</Td><Td className="num hidden sm:table-cell">{money(v.total_spend)}</Td><Td className="num hidden md:table-cell">{money(v.average_amount)}</Td>
                      <Td className={`num hidden sm:table-cell ${v.gstin_count > 1 ? 'font-semibold text-red-700' : ''}`}>{v.gstin_count}</Td>
                      <Td className={`num ${v.anomaly_flags ? 'font-semibold text-amber-700' : 'text-slate-400'}`}>{v.anomaly_flags}</Td>
                      <Td className="num hidden text-slate-600 lg:table-cell">{v.status_counts.passed || 0} / {v.status_counts.warning || 0} / {v.status_counts.failed || 0}</Td>
                    </tr>
                    {open === v.key && <tr><td colSpan={7}><VendorDetail vkey={v.key} /></td></tr>}
                  </Fragment>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </>
  )
}
