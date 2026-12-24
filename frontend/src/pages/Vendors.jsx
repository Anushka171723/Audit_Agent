import { Fragment, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { useAsync } from '../hooks'
import { money, num, ruleName, shortFlag } from '../format'

/** A vendor's spend in its own currency, with any other currency listed beside it (never added together). */
const spendText = (v) => [money(v.total_spend, v.currency), ...(v.other_currencies || []).map((o) => `+ ${money(o.total, o.currency)}`)].join(' ')
import Icon from '../components/Icon'
import { BarList } from '../components/charts'
import { Button, Card, Empty, ErrorBox, PageHeader, RuleChip, SampleTag, Spinner, StatCard, StatusBadge, Td, Th } from '../components/ui'

function VendorDetail({ vkey }) {
  const { data, error, loading } = useAsync(() => api.vendor(vkey), [vkey])
  if (loading) return <Spinner />
  if (error) return <ErrorBox message={error} />
  return (
    <div className="grid gap-4 bg-subtle p-4 md:grid-cols-3">
      <div>
        <h4 className="mb-1 text-xs font-semibold uppercase text-muted">GSTIN history</h4>
        {data.gstin_history.length === 0 ? <p className="text-sm text-muted">No GSTIN on file</p> : (
          <ul className="space-y-1 text-sm">{data.gstin_history.map((g) => (
            <li key={g.gstin}><span className="font-mono text-xs">{g.gstin}</span> <span className="text-muted">· {g.invoice_count} invoice(s), {g.first_seen}{g.last_seen !== g.first_seen && ` → ${g.last_seen}`}</span></li>
          ))}</ul>
        )}
        <p className="mt-2 text-xs text-muted">Median invoice {money(data.median_amount, data.currency)} · largest {money(data.max_amount, data.currency)}{data.other_currencies?.length > 0 && ` · also ${data.other_currencies.map((o) => `${money(o.total, o.currency)} (${o.currency})`).join(', ')}, listed separately`}{data.duplicates_excluded_from_spend > 0 && ` · ${data.duplicates_excluded_from_spend} flagged duplicate(s) not counted as spend`}</p>
      </div>
      <div>
        <h4 className="mb-1 text-xs font-semibold uppercase text-muted">Past issues</h4>
        {Object.keys(data.past_issues).length === 0 ? <p className="text-sm text-muted">None</p> : (
          <ul className="space-y-1 text-sm">{Object.entries(data.past_issues).map(([r, n]) => <li key={r} className="flex items-center gap-2"><RuleChip rule={r} /> <span className="num text-muted">×{n}</span></li>)}</ul>
        )}
      </div>
      <div>
        <h4 className="mb-1 text-xs font-semibold uppercase text-muted">Invoices</h4>
        <ul className="space-y-1 text-sm">{data.invoices.map((i) => (
          <li key={i.id} className="flex items-center gap-2"><Link className="text-accent-text hover:underline" to={`/invoices/${i.id}`}>{i.invoice_no || i.source_filename}</Link><span className="num text-muted">{money(i.total, i.currency)}</span><StatusBadge status={i.audit_status} /></li>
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

      {(() => {
        const list = vendors.data?.items || []
        // rupee spend only: a vendor's dollars or euros are listed beside it, never added into this total
        const spend = list.filter((v) => v.currency === 'INR').reduce((a, v) => a + v.total_spend, 0)
        const foreignParts = list.flatMap((v) => (v.currency !== 'INR' ? [{ currency: v.currency, total: v.total_spend }] : []).concat(v.other_currencies || []))
        const foreignTotals = Object.entries(foreignParts.reduce((a, p) => ({ ...a, [p.currency]: (a[p.currency] || 0) + p.total }), {})).map(([c, t]) => `${money(t, c)} (${c})`).join(', ')
        const flagged = anomalies.data?.items.length ?? 0
        const rows = list.filter((v) => v.currency === 'INR').sort((a, b) => b.total_spend - a.total_spend).slice(0, 8).map((v) => ({
          label: v.vendor, value: v.total_spend, display: money(v.total_spend),
          color: v.anomaly_flags ? 'var(--c-chart-3)' : 'var(--c-chart-1)', flag: v.anomaly_flags > 0,
          hint: `${v.vendor}: ${money(v.total_spend)} across ${v.invoice_count} invoice(s)${v.anomaly_flags ? `, ${v.anomaly_flags} flag(s)` : ''}`,
        }))
        return (
          <div className="mb-8 space-y-8">
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              <StatCard icon="vendors" label="Vendors" value={num(list.length)} hint="with at least one invoice" />
              <StatCard icon="rupee" tone="info" label={foreignTotals ? 'Total spend (INR)' : 'Total spend'} value={money(spend)} hint={foreignTotals ? `not added: ${foreignTotals}` : 'flagged duplicates not counted'} />
              <StatCard icon="warning" tone={flagged ? 'warn' : 'ok'} label="Anomalies" value={num(flagged)} hint={flagged ? 'invoices flagged against vendor history' : 'nothing unusual'} />
            </div>
            {rows.length > 0 && (
              <Card title="Spend per vendor" action={<span className="hidden items-center gap-3 text-xs text-muted sm:flex"><span className="flex items-center gap-1.5"><i className="h-2.5 w-2.5 rounded-sm" style={{ background: 'var(--c-chart-1)' }} />No flags</span><span className="flex items-center gap-1.5"><i className="h-2.5 w-2.5 rounded-sm" style={{ background: 'var(--c-chart-3)' }} />Has anomaly flags</span></span>}>
                <BarList rows={rows} />
              </Card>
            )}
          </div>
        )
      })()}

      <Card title={`Anomaly flags (${anomalies.data?.items.length ?? 0})`} className="mb-6">
        {anomalies.loading ? <Spinner /> : anomalies.error ? <ErrorBox message={anomalies.error} /> : anomalies.data.items.length === 0 ? (
          <Empty icon="vendors" title="No anomalies" action={<Link to="/upload"><Button>Load sample data</Button></Link>}>Unusual amounts or changed GSTINs will appear here.</Empty>
        ) : (
          <ul className="-my-1 divide-y divide-line">
            {anomalies.data.items.map((a) => (
              <li key={a.id}>
                <Link to={`/invoices/${a.id}`} className="row-link -mx-4 flex flex-wrap items-center gap-x-3 gap-y-1 px-4 py-3">
                  <span className="text-sm font-semibold text-accent-text">{a.invoice_no || a.source_filename}</span>
                  <span className="text-sm text-body">{a.vendor}</span>
                  <span className="num text-sm font-medium text-heading">{money(a.total, a.currency)}</span>
                  <StatusBadge status={a.audit_status} />{a.is_sample && <SampleTag />}
                  <div className="flex basis-full flex-col gap-0.5 sm:ml-0">
                    {a.vendor_flags.map((f) => (
                      <p key={f.rule} className="flex items-center gap-1.5 text-sm text-body" title={`Rule: ${f.rule}`}>
                        <Icon name="warning" className="h-4 w-4 shrink-0 text-warn-text" />
                        <span className="font-medium text-heading">{ruleName(f.rule)}</span><span className="text-muted">· {shortFlag(f, t)}</span>
                      </p>
                    ))}
                  </div>
                </Link>
              </li>
            ))}
          </ul>
        )}
        {t && (
          <div className="mt-3 flex flex-wrap gap-1.5 border-t border-line pt-3 text-xs text-muted">
            <span className="rounded-full bg-subtle px-2.5 py-0.5">Total &gt; {t.amount_multiplier}× vendor median</span>
            <span className="rounded-full bg-subtle px-2.5 py-0.5">First invoice &gt; {money(t.first_time_vendor_threshold)}</span>
            <span className="rounded-full bg-subtle px-2.5 py-0.5">GSTIN changed</span>
          </div>
        )}
      </Card>

      <Card title="Vendor profiles" flush>
        {vendors.loading ? <div className="px-4"><Spinner /></div> : vendors.error ? <div className="p-4"><ErrorBox message={vendors.error} /></div> : vendors.data.items.length === 0 ? <Empty icon="vendors" title="No vendors yet">Vendor profiles build up as invoices are audited.</Empty> : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-line">
              <thead className="bg-subtle"><tr><Th>Vendor</Th><Th>Invoices</Th><Th className="hidden sm:table-cell">Total spend</Th><Th className="hidden md:table-cell">Average</Th><Th className="hidden sm:table-cell">GSTINs</Th><Th>Flags</Th><Th className="hidden lg:table-cell">Pass / Warn / Fail</Th></tr></thead>
              <tbody className="divide-y divide-line">
                {vendors.data.items.map((v) => (
                  <Fragment key={v.key}>
                    <tr className="row-link" onClick={() => setOpen(open === v.key ? null : v.key)}>
                      <Td className="font-medium text-heading">
                        <button type="button" aria-expanded={open === v.key} onClick={(e) => { e.stopPropagation(); setOpen(open === v.key ? null : v.key) }} className="inline-flex items-center gap-2 rounded text-left font-medium">
                          <Icon name="chevron" className={`h-3.5 w-3.5 text-muted transition-transform ${open === v.key ? 'rotate-90' : ''}`} />{v.vendor}
                        </button>
                      </Td>
                      <Td className="num">{v.invoice_count}</Td><Td className="num hidden sm:table-cell">{spendText(v)}</Td><Td className="num hidden md:table-cell">{money(v.average_amount, v.currency)}</Td>
                      <Td className={`num hidden sm:table-cell ${v.gstin_count > 1 ? 'font-semibold text-bad-text' : ''}`}>{v.gstin_count}</Td>
                      <Td className={`num ${v.anomaly_flags ? 'font-semibold text-warn-text' : 'text-muted'}`}>{v.anomaly_flags}</Td>
                      <Td className="num hidden text-body lg:table-cell">{v.status_counts.passed || 0} / {v.status_counts.warning || 0} / {v.status_counts.failed || 0}</Td>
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
