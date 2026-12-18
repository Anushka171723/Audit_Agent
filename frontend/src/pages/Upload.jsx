import { useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api, csvUrl } from '../api'
import { useAsync } from '../hooks'
import { money } from '../format'
import { Button, Card, ErrorBox, PageHeader, RiskScore, RuleChip, SampleTag, Spinner, StatusBadge, Td, Th } from '../components/ui'

function BatchResult({ batch }) {
  const c = batch.counts || {}
  return (
    <Card
      title={batch.name}
      action={<a className="text-sm font-medium text-indigo-600 hover:underline" href={csvUrl.batch(batch.id)}>Download exception report (CSV)</a>}
    >
      <div className="mb-4 flex flex-wrap gap-4 text-sm">
        <span><b className="num text-emerald-700">{c.passed || 0}</b> passed</span>
        <span><b className="num text-amber-700">{c.warning || 0}</b> warning</span>
        <span><b className="num text-red-700">{c.failed || 0}</b> failed</span>
        {c.error > 0 && <span><b className="num text-slate-700">{c.error}</b> could not be processed</span>}
      </div>
      <div className="overflow-x-auto">
        <table className="min-w-full divide-y divide-slate-100">
          <thead><tr><Th>Invoice</Th><Th>Vendor</Th><Th>Total</Th><Th>Status</Th><Th>Score</Th><Th>Rules that fired</Th></tr></thead>
          <tbody className="divide-y divide-slate-100">
            {[...(batch.invoices || [])].reverse().map((i) => (
              <tr key={i.id} className="hover:bg-slate-50">
                <Td><Link className="font-medium text-indigo-700 hover:underline" to={`/invoices/${i.id}`}>{i.invoice_no || i.source_filename}</Link> {i.is_sample && <SampleTag />}</Td>
                <Td>{i.vendor || '-'}</Td>
                <Td className="num">{money(i.total)}</Td>
                <Td><StatusBadge status={i.audit_status} /></Td>
                <Td><RiskScore score={i.risk_score} /></Td>
                <Td><div className="flex flex-wrap gap-1">{i.rules_fired.length ? i.rules_fired.map((r) => <RuleChip key={r} rule={r} />) : <span className="text-slate-400">none</span>}</div></Td>
              </tr>
            ))}
            {(batch.items || []).filter((i) => i.error).map((i) => (
              <tr key={i.filename} className="bg-red-50/50"><Td>{i.filename}</Td><Td colSpan={5} className="text-red-700">{i.error}</Td></tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  )
}

export default function Upload() {
  const navigate = useNavigate()
  const input = useRef(null)
  const [mode, setMode] = useState('single')
  const [files, setFiles] = useState([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [batch, setBatch] = useState(null)
  const samples = useAsync(() => api.samples(), [])

  const pick = (list) => setFiles(mode === 'single' ? [list[0]].filter(Boolean) : [...list])

  const run = async () => {
    setBusy(true); setError(''); setBatch(null)
    try {
      if (mode === 'single') {
        const inv = await api.audit(files[0])
        navigate(`/invoices/${inv.id}`)
      } else {
        setBatch(await api.batch(files))
        setFiles([])
      }
    } catch (e) { setError(e.message) } finally { setBusy(false) }
  }

  const loadSamples = async () => {
    setBusy(true); setError('')
    try {
      const res = await api.loadSamples()
      setBatch(res.batch)
      samples.reload()
    } catch (e) { setError(e.message) } finally { setBusy(false) }
  }

  return (
    <>
      <PageHeader title="Upload & audit" subtitle="Each invoice is read, extracted, checked by deterministic rules, scored and routed to Passed, Warning or Failed." />

      <Card className="mb-5 border-violet-200 bg-violet-50/40" title="Try it without uploading anything">
        <p className="text-sm text-slate-700">
          Load {samples.data?.items?.length ?? 10} <b>fictional sample invoices</b> that exercise every rule: a clean invoice, a vendor amount spike, a changed GSTIN, a total mismatch,
          a future date with a bad GSTIN checksum, a duplicate and a first-time high-value vendor. They run through the real rules, duplicate detection, vendor history and review workflow.
          Only OCR/LLM extraction is skipped, so no API key is needed. Everything is tagged <SampleTag />.
        </p>
        <div className="mt-3 flex items-center gap-3">
          <Button variant="primary" onClick={loadSamples} disabled={busy || samples.loading}>
            {samples.data?.loaded ? 'Show sample results' : 'Load sample invoices'}
          </Button>
          {samples.data?.loaded && <span className="text-xs text-slate-500">Already loaded ({samples.data.loaded_count} invoices). Open the <Link to="/inbox" className="text-indigo-700 underline">review queue</Link>.</span>}
        </div>
      </Card>

      <Card title="Audit your own invoices">
        <div className="mb-4 inline-flex rounded-md bg-slate-100 p-0.5 text-sm">
          {[['single', 'Single invoice'], ['batch', 'Batch']].map(([k, t]) => (
            <button key={k} onClick={() => { setMode(k); setFiles([]) }} className={`rounded px-3 py-1 ${mode === k ? 'bg-white font-medium shadow-sm' : 'text-slate-600'}`}>{t}</button>
          ))}
        </div>
        <div
          onDragOver={(e) => e.preventDefault()}
          onDrop={(e) => { e.preventDefault(); pick(e.dataTransfer.files) }}
          onClick={() => input.current?.click()}
          className="cursor-pointer rounded-lg border-2 border-dashed border-slate-300 px-6 py-10 text-center hover:border-indigo-400 hover:bg-indigo-50/30"
        >
          <p className="text-sm font-medium text-slate-700">Drop {mode === 'single' ? 'an invoice' : 'invoices'} here or click to choose</p>
          <p className="mt-1 text-xs text-slate-500">PDF, JPG, PNG, TIFF, BMP, WebP, up to 10 MB each{mode === 'batch' ? ', up to 50 files' : ''}</p>
          <input ref={input} type="file" hidden multiple={mode === 'batch'} accept=".pdf,.jpg,.jpeg,.png,.tif,.tiff,.bmp,.webp" onChange={(e) => pick(e.target.files)} />
        </div>
        {files.length > 0 && (
          <ul className="mt-3 text-sm text-slate-600">
            {files.map((f) => <li key={f.name + f.size}>{f.name} <span className="text-slate-400">({Math.ceil(f.size / 1024)} KB)</span></li>)}
          </ul>
        )}
        <div className="mt-4 flex items-center gap-3">
          <Button variant="primary" disabled={!files.length || busy} onClick={run}>{busy ? 'Auditing…' : mode === 'single' ? 'Audit invoice' : `Audit ${files.length || ''} invoices`}</Button>
          <span className="text-xs text-slate-500">Needs Tesseract installed on the backend machine for OCR.</span>
        </div>
        <div className="mt-3"><ErrorBox message={error} /></div>
      </Card>

      {busy && <Spinner text="Running the audit workflow…" />}
      {batch && <div className="mt-5"><BatchResult batch={batch} /></div>}
    </>
  )
}
