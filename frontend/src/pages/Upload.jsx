import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api, csvUrl } from '../api'
import { useAsync } from '../hooks'
import { money } from '../format'
import { checkFile, friendlyError } from '../errors'
import { useToast } from '../components/toastContext'
import Icon from '../components/Icon'
import { Button, Card, ErrorBox, PageHeader, RiskScore, RuleChip, SampleTag, StatusBadge, Td, Th } from '../components/ui'

function BatchResult({ batch }) {
  const c = batch.counts || {}
  return (
    <Card
      title={batch.name}
      action={<a className="inline-flex items-center gap-1.5 text-sm font-medium text-accent-text hover:text-accent-hover" href={csvUrl.batch(batch.id)}><Icon name="download" className="h-4 w-4" />Exception report (CSV)</a>}
    >
      <div className="mb-4 flex flex-wrap gap-4 text-sm">
        <StatusBadge status="passed" /><b className="num -ml-2 mr-2">{c.passed || 0}</b>
        <StatusBadge status="warning" /><b className="num -ml-2 mr-2">{c.warning || 0}</b>
        <StatusBadge status="failed" /><b className="num -ml-2 mr-2">{c.failed || 0}</b>
        {c.rejected > 0 && <span><b className="num text-body">{c.rejected}</b> rejected: not an invoice</span>}
        {c.error > 0 && <span><b className="num text-body">{c.error}</b> could not be processed</span>}
      </div>
      <div className="overflow-x-auto">
        <table className="min-w-full divide-y divide-line">
          <thead><tr><Th>Invoice</Th><Th className="hidden sm:table-cell">Vendor</Th><Th>Total</Th><Th>Status</Th><Th className="hidden md:table-cell">Score</Th><Th className="hidden lg:table-cell">Rules that fired</Th></tr></thead>
          <tbody className="divide-y divide-line">
            {[...(batch.invoices || [])].reverse().map((i) => (
              <tr key={i.id} className="transition-colors hover:bg-accent-soft">
                <Td><Link className="font-medium text-accent-text hover:underline" to={`/invoices/${i.id}`}>{i.invoice_no || i.source_filename}</Link> {i.is_sample && <SampleTag />}</Td>
                <Td className="hidden sm:table-cell">{i.vendor || '-'}</Td>
                <Td className="num">{money(i.total, i.currency)}</Td>
                <Td><StatusBadge status={i.audit_status} /></Td>
                <Td className="hidden md:table-cell"><RiskScore score={i.risk_score} /></Td>
                <Td className="hidden lg:table-cell"><div className="flex flex-wrap gap-1">{i.rules_fired.length ? i.rules_fired.map((r) => <RuleChip key={r} rule={r} />) : <span className="text-muted">none</span>}</div></Td>
              </tr>
            ))}
            {(batch.items || []).filter((i) => i.error).map((i) => (
              <tr key={i.filename} className="bg-bad-soft"><Td>{i.filename}</Td><Td colSpan={5} className="text-bad-text">{i.error}</Td></tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  )
}

/** Shown while the server works. The audit is one request, so this is an honest "working" state, not a fake step list. */
function AuditProgress({ files, batch }) {
  const [secs, setSecs] = useState(0)
  useEffect(() => {
    const t = setInterval(() => setSecs((s) => s + 1), 1000)
    return () => clearInterval(t)
  }, [])
  const many = batch && files.length > 1
  return (
    <div role="status" aria-live="polite" className="flex flex-col items-center rounded-xl border-2 border-dashed border-accent/40 bg-accent-soft px-6 py-12 text-center">
      <span className="mb-3 h-10 w-10 animate-spin rounded-full border-[3px] border-line border-t-accent" />
      <p className="text-base font-semibold text-heading">{many ? `Auditing ${files.length} invoices…` : 'Auditing your invoice…'}</p>
      <p className="mt-1 max-w-sm text-sm text-muted">Reading the document, extracting the fields and running the checks. {many ? 'Batches take a little longer.' : 'This usually takes a few seconds.'}</p>
      <div className="mt-4 h-1.5 w-full max-w-xs overflow-hidden rounded-full bg-line"><div className="indeterminate h-full w-1/3 rounded-full bg-accent" /></div>
      <ul className="mt-4 max-w-sm space-y-0.5 text-xs text-muted">
        {files.slice(0, 3).map((f) => <li key={f.name + f.size} className="truncate">{f.name}</li>)}
        {files.length > 3 && <li>and {files.length - 3} more</li>}
      </ul>
      <p className="num mt-2 text-xs text-muted">{secs}s elapsed{secs >= 20 ? ' · still working, the first request can be slower' : ''}</p>
    </div>
  )
}

const SAMPLE_CHIPS = ['Clean', 'Amount spike', 'GSTIN changed', 'Total mismatch', 'Future date', 'Duplicate', 'First-time vendor']

export default function Upload() {
  const navigate = useNavigate()
  const toast = useToast()
  const input = useRef(null)
  const [mode, setMode] = useState('single')
  const [files, setFiles] = useState([])
  const [alreadyLoaded, setAlreadyLoaded] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [batch, setBatch] = useState(null)
  const [drag, setDrag] = useState(false)
  const samples = useAsync(() => api.samples(), [])

  // Reject unsupported or oversized files right away, in plain language, instead of after an upload.
  const pick = (list) => {
    const chosen = mode === 'single' ? [list[0]].filter(Boolean) : [...list]
    const problems = chosen.map((f) => checkFile(f)).filter(Boolean)
    const good = chosen.filter((f) => !checkFile(f))
    if (problems.length) {
      setError(problems[0])
      toast.error(problems.length > 1 ? `${problems.length} files can't be uploaded` : "That file can't be uploaded", problems.length > 1 ? `${problems[0]} (and ${problems.length - 1} more)` : problems[0])
    } else setError('')
    setFiles(good)
  }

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
    } catch (e) {
      const m = friendlyError(e, 'audit that invoice')
      setError(m)
      toast.error("The audit didn't finish", m)
    } finally { setBusy(false) }
  }

  const loadSamples = async () => {
    setBusy(true); setError('')
    try {
      const res = await api.loadSamples()
      setAlreadyLoaded(Boolean(res.already_loaded))
      if (res.already_loaded) toast.info('Sample data is already loaded', 'Nothing was added. Open the review queue to see it.')
      setBatch(res.batch)
      samples.reload()
    } catch (e) {
      const m = friendlyError(e, 'load the sample data')
      setError(m)
      toast.error("Couldn't load the sample data", m)
    } finally { setBusy(false) }
  }

  return (
    <>
      <PageHeader title="Upload & audit" subtitle="Drop an invoice. It is read, checked and routed for you." />

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <div className="mb-4 inline-flex rounded-lg bg-subtle p-0.5 text-sm" role="tablist">
            {[['single', 'Single invoice'], ['batch', 'Batch']].map(([k, t]) => (
              <button key={k} role="tab" aria-selected={mode === k} onClick={() => { setMode(k); setFiles([]) }} className={`rounded-md px-4 py-1.5 font-medium transition-colors ${mode === k ? 'bg-card text-heading shadow-sm' : 'text-muted hover:text-heading'}`}>{t}</button>
            ))}
          </div>
          {busy && files.length > 0 ? <AuditProgress files={files} batch={mode === 'batch'} /> : (
          <>
          <div
            onDragOver={(e) => { e.preventDefault(); setDrag(true) }}
            onDragLeave={() => setDrag(false)}
            onDrop={(e) => { e.preventDefault(); setDrag(false); pick(e.dataTransfer.files) }}
            onClick={() => input.current?.click()}
            role="button" tabIndex={0} onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && input.current?.click()}
            className={`flex cursor-pointer flex-col items-center rounded-xl border-2 border-dashed px-6 py-12 text-center transition-colors focus-visible:outline-2 focus-visible:outline-accent ${drag ? 'border-accent bg-accent-soft' : 'border-line hover:border-accent hover:bg-accent-soft'}`}
          >
            <span className="mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-accent-soft text-accent-text"><Icon name="upload" className="h-6 w-6" /></span>
            <p className="text-base font-semibold text-heading">Drop {mode === 'single' ? 'an invoice' : 'invoices'} here</p>
            <p className="mt-1 text-sm text-muted">or <span className="font-medium text-accent-text">browse files</span></p>
            <p className="mt-3 text-xs text-muted">PDF, JPG, PNG, TIFF · up to 10 MB{mode === 'batch' ? ' · up to 50 files' : ''}</p>
            <input ref={input} type="file" hidden multiple={mode === 'batch'} accept=".pdf,.jpg,.jpeg,.png,.tif,.tiff,.bmp,.webp" onChange={(e) => pick(e.target.files)} />
          </div>

          {files.length > 0 && (
            <ul className="mt-3 divide-y divide-line rounded-lg border border-line text-sm">
              {files.map((f) => (
                <li key={f.name + f.size} className="flex items-center gap-2 px-3 py-2"><Icon name="document" className="h-4 w-4 text-muted" /><span className="min-w-0 flex-1 truncate">{f.name}</span><span className="num text-xs text-muted">{Math.ceil(f.size / 1024)} KB</span></li>
              ))}
            </ul>
          )}
          <div className="mt-4 flex items-center gap-3">
            <Button variant="primary" className="!px-5 !py-2" disabled={!files.length || busy} onClick={run}>
              {busy ? 'Auditing…' : mode === 'single' ? 'Audit invoice' : `Audit ${files.length || ''} invoices`.replace('  ', ' ')}
            </Button>
          </div>
          </>
          )}
          <div className="mt-3"><ErrorBox message={error} /></div>
        </Card>

        <Card title="Try sample data" className="h-fit">
          <p className="text-sm text-body">10 fictional invoices. No upload or key needed.</p>
          <div className="mt-3 flex flex-wrap gap-1.5">
            {SAMPLE_CHIPS.map((c) => <span key={c} className="rounded-full bg-subtle px-2.5 py-0.5 text-xs font-medium text-body">{c}</span>)}
          </div>
          <Button className="mt-4 w-full" onClick={loadSamples} disabled={busy || samples.loading}>
            <Icon name="sparkles" className="h-4 w-4" />{samples.data?.loaded ? 'Show sample results' : 'Load samples'}
          </Button>
          {samples.data?.loaded && <p className="mt-2 text-center text-xs text-muted">Loaded · <Link to="/inbox" className="font-medium text-accent-text hover:text-accent-hover">open the review queue</Link></p>}
        </Card>
      </div>

      {alreadyLoaded && (
        <div role="status" className="mt-6 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-accent/30 bg-accent-soft px-5 py-4 text-sm">
          <span className="text-heading"><b>Sample data is already loaded.</b> <span className="text-muted">Nothing was added a second time.</span></span>
          <Link to="/inbox" className="inline-flex items-center gap-1 font-semibold text-accent-text hover:text-accent-hover">Open the review queue <Icon name="arrow" className="h-4 w-4" /></Link>
        </div>
      )}
      {batch && <div className="mt-6"><BatchResult batch={batch} /></div>}
    </>
  )
}
