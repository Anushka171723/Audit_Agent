import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api, csvUrl } from '../api'
import { useAsync } from '../hooks'
import { dateTime } from '../format'
import Icon from '../components/Icon'
import { Button, Card, Empty, ErrorBox, PageHeader, RuleChip, Spinner, StatusBadge, Td, Th } from '../components/ui'

function Evaluation() {
  const [report, setReport] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const run = async () => {
    setBusy(true); setError('')
    try { setReport(await api.evaluation()) } catch (e) { setError(e.message) } finally { setBusy(false) }
  }
  return (
    <Card title="Detection evaluation" action={<Button onClick={run} disabled={busy}>{busy ? 'Running…' : report ? 'Re-run' : 'Run evaluation'}</Button>}>
      <p className="text-sm text-slate-600">Runs a fixed set of synthetic invoices with known defects through the rules. Measured live, not stored.</p>
      <div className="mt-2"><ErrorBox message={error} /></div>
      {report && (
        <div className="mt-4">
          <div className="flex flex-wrap gap-6">
            <div><div className="num text-2xl font-semibold text-slate-900">{report.defects_detected}/{report.defects_total}</div><div className="text-xs text-slate-500">seeded defects detected</div></div>
            <div><div className="num text-2xl font-semibold text-slate-900">{report.clean_correct}/{report.clean_total}</div><div className="text-xs text-slate-500">clean invoices passed with no issues</div></div>
            {Object.entries(report.groups).map(([g, v]) => <div key={g}><div className="num text-lg text-slate-700">{v.ok}/{v.total}</div><div className="text-xs text-slate-500">{g}</div></div>)}
          </div>
          <div className="mt-4 max-h-96 overflow-auto rounded border border-slate-200">
            <table className="min-w-full divide-y divide-slate-100">
              <thead className="sticky top-0 bg-slate-50"><tr><Th>Case</Th><Th className="hidden sm:table-cell">Seeded defect</Th><Th className="hidden md:table-cell">Expected</Th><Th>Status</Th><Th>Result</Th></tr></thead>
              <tbody className="divide-y divide-slate-100">
                {report.results.map((r) => (
                  <tr key={r.id} className="hover:bg-slate-50">
                    <Td className="break-all font-mono text-xs">{r.id}<div className="font-sans text-[11px] text-slate-400">{r.group}</div></Td>
                    <Td className="hidden sm:table-cell">{r.defect}</Td>
                    <Td className="hidden md:table-cell">{r.expected.length ? r.expected.map((x) => <RuleChip key={x} rule={x} />) : <span className="text-slate-400">none</span>}</Td>
                    <Td><StatusBadge status={r.audit_status} /></Td>
                    <Td className={r.ok ? 'text-emerald-700' : 'font-semibold text-red-700'}>{r.ok ? (r.group === 'clean' ? 'correct' : 'detected') : r.group === 'clean' ? 'false positive' : 'missed'}</Td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="mt-2 text-xs text-slate-400">Synthetic cases: this measures the rules, not real-world accuracy. “Adversarial” cases are known gaps, counted on purpose.</p>
        </div>
      )}
    </Card>
  )
}

export default function Reports() {
  const batches = useAsync(() => api.batches(), [])
  return (
    <>
      <PageHeader title="Reports & evaluation" subtitle="Download exception reports and check how well the rules detect problems." />
      <div className="space-y-5">
        <Card title="Exception report">
          <p className="text-sm text-slate-600">One row per Warning or Failed invoice.</p>
          <div className="mt-3 flex flex-wrap gap-2">
            <a className="inline-flex items-center gap-1.5 rounded-md bg-indigo-600 px-3 py-1.5 text-sm font-medium text-white transition-colors hover:bg-indigo-700" href={csvUrl.exceptions(false)}><Icon name="download" className="h-4 w-4" />All exceptions (CSV)</a>
            <a className="inline-flex items-center gap-1.5 rounded-md bg-white px-3 py-1.5 text-sm font-medium text-slate-700 ring-1 ring-inset ring-slate-300 transition-colors hover:bg-slate-50" href={csvUrl.exceptions(true)}><Icon name="download" className="h-4 w-4" />Awaiting review only</a>
          </div>
        </Card>
        <Card title="Batches" flush>
          {batches.loading ? <div className="px-4"><Spinner /></div> : batches.error ? <div className="p-4"><ErrorBox message={batches.error} /></div> : batches.data.items.length === 0 ? (
            <Empty icon="reports" title="No batches yet" action={<Link to="/"><Button>Start a batch</Button></Link>}>Upload several invoices at once to get a combined report.</Empty>
          ) : (
            <div className="overflow-x-auto"><table className="min-w-full divide-y divide-slate-200">
              <thead className="bg-slate-50"><tr><Th>Batch</Th><Th className="hidden sm:table-cell">Created</Th><Th>Passed</Th><Th>Warn</Th><Th>Failed</Th><Th className="hidden sm:table-cell">Errors</Th><Th>Report</Th></tr></thead>
              <tbody className="divide-y divide-slate-100">
                {batches.data.items.map((b) => (
                  <tr key={b.id} className="transition-colors hover:bg-indigo-50/40">
                    <Td className="font-medium text-slate-900">{b.name}{b.is_sample && <span className="ml-2 rounded-full bg-white px-1.5 text-[11px] font-medium text-slate-500 ring-1 ring-inset ring-slate-300">Sample</span>}</Td>
                    <Td className="hidden text-slate-500 sm:table-cell">{dateTime(b.created_at)}</Td>
                    <Td className="num">{b.counts.passed}</Td><Td className="num">{b.counts.warning}</Td><Td className="num">{b.counts.failed}</Td><Td className="num hidden sm:table-cell">{b.counts.error}</Td>
                    <Td><a className="font-medium text-indigo-600 hover:text-indigo-800" href={csvUrl.batch(b.id)}>CSV</a></Td>
                  </tr>
                ))}
              </tbody>
            </table></div>
          )}
        </Card>
        <Evaluation />
      </div>
    </>
  )
}
