import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api, csvUrl } from '../api'
import { useAsync } from '../hooks'
import { dateTime } from '../format'
import { Button, Card, ErrorBox, PageHeader, RuleChip, Spinner, Td, Th } from '../components/ui'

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
      <p className="text-sm text-slate-600">A fixed set of synthetic invoices with known seeded defects (duplicates, total mismatches, bad GSTINs, future dates, missing fields, vendor anomalies) plus clean invoices. Results are measured when you click, not stored claims.</p>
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
              <thead className="sticky top-0 bg-slate-50"><tr><Th>Case</Th><Th>Seeded defect</Th><Th>Expected</Th><Th>Status</Th><Th>Result</Th></tr></thead>
              <tbody className="divide-y divide-slate-100">
                {report.results.map((r) => (
                  <tr key={r.id}>
                    <Td className="font-mono text-xs">{r.id}<div className="font-sans text-[11px] text-slate-400">{r.group}</div></Td>
                    <Td>{r.defect}</Td>
                    <Td>{r.expected.length ? r.expected.map((x) => <RuleChip key={x} rule={x} />) : <span className="text-slate-400">none</span>}</Td>
                    <Td className="capitalize">{r.audit_status}</Td>
                    <Td className={r.ok ? 'text-emerald-700' : 'font-semibold text-red-700'}>{r.ok ? (r.group === 'clean' ? 'correct' : 'detected') : r.group === 'clean' ? 'false positive' : 'missed'}</Td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="mt-2 text-xs text-slate-500">Cases tagged “adversarial” are defects the current rules are not designed to catch; they are included on purpose. This measures the deterministic rules on synthetic data, not accuracy on real invoices.</p>
        </div>
      )}
    </Card>
  )
}

export default function Reports() {
  const batches = useAsync(() => api.batches(), [])
  return (
    <>
      <PageHeader title="Reports & evaluation" subtitle="Consolidated exception reports as CSV, and the measured detection results." />
      <div className="space-y-5">
        <Card title="Exception report">
          <p className="text-sm text-slate-600">One row per Warning or Failed invoice with the rules that fired, the reasons, and the review state.</p>
          <div className="mt-3 flex flex-wrap gap-2">
            <a className="rounded-md bg-indigo-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-indigo-700" href={csvUrl.exceptions(false)}>Download all exceptions (CSV)</a>
            <a className="rounded-md bg-white px-3 py-1.5 text-sm font-medium text-slate-700 ring-1 ring-inset ring-slate-300 hover:bg-slate-50" href={csvUrl.exceptions(true)}>Only those awaiting review (CSV)</a>
          </div>
        </Card>
        <Card title="Batches" className="!p-0">
          {batches.loading ? <div className="px-4"><Spinner /></div> : batches.error ? <div className="p-4"><ErrorBox message={batches.error} /></div> : batches.data.items.length === 0 ? (
            <p className="p-6 text-center text-sm text-slate-500">No batches yet. Upload several invoices on the <Link to="/" className="text-indigo-700 underline">upload page</Link> using Batch mode.</p>
          ) : (
            <table className="min-w-full divide-y divide-slate-200">
              <thead className="bg-slate-50"><tr><Th>Batch</Th><Th>Created</Th><Th>Passed</Th><Th>Warning</Th><Th>Failed</Th><Th>Errors</Th><Th>Report</Th></tr></thead>
              <tbody className="divide-y divide-slate-100">
                {batches.data.items.map((b) => (
                  <tr key={b.id}>
                    <Td className="font-medium text-slate-900">{b.name}{b.is_sample && <span className="ml-2 rounded bg-violet-50 px-1.5 text-[11px] text-violet-700">SAMPLE</span>}</Td>
                    <Td className="text-slate-500">{dateTime(b.created_at)}</Td>
                    <Td className="num">{b.counts.passed}</Td><Td className="num">{b.counts.warning}</Td><Td className="num">{b.counts.failed}</Td><Td className="num">{b.counts.error}</Td>
                    <Td><a className="text-indigo-700 hover:underline" href={csvUrl.batch(b.id)}>CSV</a></Td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Card>
        <Evaluation />
      </div>
    </>
  )
}
