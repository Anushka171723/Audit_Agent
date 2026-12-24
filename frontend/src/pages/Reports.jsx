import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, csvUrl } from '../api'
import { useAsync } from '../hooks'
import { dateTime, label } from '../format'
import Icon from '../components/Icon'
import { ProgressBar } from '../components/charts'
import { Button, Card, Empty, ErrorBox, PageHeader, RuleChip, Spinner, StatusBadge, Td, Th } from '../components/ui'

const CACHE_KEY = 'evaluation:last'
const readCache = () => { try { return JSON.parse(localStorage.getItem(CACHE_KEY)) } catch { return null } }
const GROUP_TEXT = { seeded: 'Seeded defects', text: 'Text invoices', adversarial: 'Adversarial (known gaps)', clean: 'Clean invoices' }

function Metric({ icon, tone, title, ok, total, color, note }) {
  return (
    <div className="rounded-xl border border-line bg-card p-4 shadow-card">
      <div className="flex items-center justify-between">
        <span className="text-sm font-medium text-muted">{title}</span>
        <span className={`flex h-9 w-9 items-center justify-center rounded-lg ${tone}`}><Icon name={icon} className="h-5 w-5" /></span>
      </div>
      <div className="mt-3 flex items-baseline gap-2">
        <span className={`num text-3xl font-bold tracking-tight text-heading ${ok === null ? 'animate-pulse' : ''}`}>{ok === null ? '––/––' : `${ok}/${total}`}</span>
        <span className="num text-sm text-muted">{ok === null ? '' : `${total ? Math.round((ok / total) * 100) : 0}%`}</span>
      </div>
      <div className="mt-3"><ProgressBar value={ok ?? 0} total={total || 1} color={color} label={title} /></div>
      {note && <p className="mt-2 text-xs text-muted">{note}</p>}
    </div>
  )
}

function Evaluation() {
  // Show the last measured result straight away, then re-measure. The run is a few seconds of pure rule checks.
  const [report, setReport] = useState(readCache)
  const [busy, setBusy] = useState(true)
  const [error, setError] = useState('')
  const [showCases, setShowCases] = useState(false)
  const measure = useCallback(() => api.evaluation().then((r) => {
    setReport(r)
    localStorage.setItem(CACHE_KEY, JSON.stringify(r))
    setError('')
  }).catch((e) => setError(e.message)).finally(() => setBusy(false)), [])
  useEffect(() => { measure() }, [measure])
  const run = () => { setBusy(true); measure() }

  return (
    <section aria-label="Detection evaluation">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-lg font-semibold text-heading">Detection evaluation</h2>
          <p className="text-sm text-muted">Synthetic invoices with known defects, run through the rules.{report?.date && ` Last measured ${report.date}.`}</p>
        </div>
        <Button onClick={run} disabled={busy}>{busy ? 'Measuring…' : 'Re-run'}</Button>
      </div>
      <ErrorBox message={error} />
      <div className="grid gap-4 md:grid-cols-2">
        <Metric icon="warning" tone="bg-warn-soft text-warn-text" title="Seeded defects detected" ok={report ? report.defects_detected : null} total={report?.defects_total} color="var(--c-chart-1)" note={report ? undefined : 'Measuring…'} />
        <Metric icon="tick" tone="bg-ok-soft text-ok-text" title="Clean invoices passed" ok={report ? report.clean_correct : null} total={report?.clean_total} color="var(--c-chart-4)" note={report ? undefined : 'Measuring…'} />
      </div>
      {report && (
        <>
          <div className="mt-4 grid grid-cols-2 gap-3 md:grid-cols-4">
            {Object.entries(report.groups).map(([g, v]) => (
              <div key={g} className="rounded-lg border border-line bg-card px-3 py-2.5 shadow-card">
                <div className="flex items-baseline justify-between"><span className="text-xs text-muted">{GROUP_TEXT[g] || label(g)}</span><span className="num text-sm font-semibold text-heading">{v.ok}/{v.total}</span></div>
                <div className="mt-2"><ProgressBar value={v.ok} total={v.total} color={g === 'adversarial' ? 'var(--c-chart-3)' : 'var(--c-chart-1)'} label={g} /></div>
              </div>
            ))}
          </div>
          <p className="mt-3 text-xs text-muted">This measures the rules on cases written for this project, not real-world accuracy. The adversarial cases are known gaps, counted on purpose.</p>
          <button onClick={() => setShowCases(!showCases)} aria-expanded={showCases} className="mt-3 inline-flex items-center gap-1.5 text-sm font-medium text-accent-text hover:text-accent-hover">
            <Icon name="chevron" className={`h-3.5 w-3.5 transition-transform ${showCases ? 'rotate-90' : ''}`} />{showCases ? 'Hide' : 'Show'} all {report.results.length} cases
          </button>
          {showCases && (
            <Card flush className="mt-3">
              <div className="max-h-96 overflow-auto">
                <table className="w-full divide-y divide-line">
                  <thead className="sticky top-0 bg-subtle"><tr><Th>Case</Th><Th className="hidden sm:table-cell">Seeded defect</Th><Th className="hidden md:table-cell">Expected</Th><Th>Status</Th><Th>Result</Th></tr></thead>
                  <tbody className="divide-y divide-line">
                    {report.results.map((r) => (
                      <tr key={r.id} className="hover:bg-subtle">
                        <Td className="break-all font-mono text-xs">{r.id}<div className="font-sans text-[11px] text-muted">{r.group}</div></Td>
                        <Td className="hidden sm:table-cell">{r.defect}</Td>
                        <Td className="hidden md:table-cell"><div className="flex flex-wrap gap-1">{r.expected.length ? r.expected.map((x) => <RuleChip key={x} rule={x} />) : <span className="text-muted">none</span>}</div></Td>
                        <Td><StatusBadge status={r.audit_status} /></Td>
                        <Td className={r.ok ? 'text-ok-text' : 'font-semibold text-bad-text'}>{r.ok ? (r.group === 'clean' ? 'correct' : 'detected') : r.group === 'clean' ? 'false positive' : 'missed'}</Td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          )}
        </>
      )}
    </section>
  )
}

export default function Reports() {
  const batches = useAsync(() => api.batches(), [])
  return (
    <>
      <PageHeader title="Reports & evaluation" subtitle="Download exception reports and see how well the rules catch problems.">
        <a className="inline-flex items-center gap-1.5 rounded-lg bg-accent px-4 py-2 text-sm font-semibold text-on-accent shadow-sm transition-colors hover:bg-accent-hover" href={csvUrl.exceptions(false)}><Icon name="download" className="h-4 w-4" />All exceptions (CSV)</a>
        <a className="inline-flex items-center gap-1.5 rounded-lg bg-card px-4 py-2 text-sm font-semibold text-body ring-1 ring-inset ring-line transition-colors hover:bg-subtle" href={csvUrl.exceptions(true)}><Icon name="download" className="h-4 w-4" />Awaiting review only</a>
      </PageHeader>
      <div className="space-y-8">
        <Evaluation />
        <Card title="Batches" flush>
          {batches.loading ? <div className="px-4"><Spinner /></div> : batches.error ? <div className="p-4"><ErrorBox message={batches.error} /></div> : batches.data.items.length === 0 ? (
            <Empty icon="reports" title="No batches yet" action={<Link to="/upload"><Button>Start a batch</Button></Link>}>Upload several invoices at once to get a combined report.</Empty>
          ) : (
            <>
            <ul className="divide-y divide-line md:hidden">
              {batches.data.items.map((b) => (
                <li key={b.id} className="px-4 py-4">
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0"><div className="break-words font-semibold text-heading">{b.name}</div><div className="mt-0.5 text-xs text-muted">{dateTime(b.created_at)}{b.is_sample && ' · Sample'}</div></div>
                    <a className="shrink-0 text-sm font-semibold text-accent-text" href={csvUrl.batch(b.id)}>CSV</a>
                  </div>
                  <div className="mt-3 flex flex-wrap gap-2 text-xs font-medium">
                    <span className="rounded-full bg-ok-soft px-2.5 py-1 text-ok-text ring-1 ring-inset ring-ok/30"><b className="num">{b.counts.passed}</b> Passed</span>
                    <span className="rounded-full bg-warn-soft px-2.5 py-1 text-warn-text ring-1 ring-inset ring-warn/30"><b className="num">{b.counts.warning}</b> Warning</span>
                    <span className="rounded-full bg-bad-soft px-2.5 py-1 text-bad-text ring-1 ring-inset ring-bad/30"><b className="num">{b.counts.failed}</b> Failed</span>
                    {(b.counts.error > 0 || b.counts.rejected > 0) && <span className="rounded-full bg-subtle px-2.5 py-1 text-body ring-1 ring-inset ring-line"><b className="num">{(b.counts.error || 0) + (b.counts.rejected || 0)}</b> Not processed</span>}
                  </div>
                </li>
              ))}
            </ul>
            <div className="hidden overflow-x-auto md:block"><table className="min-w-full divide-y divide-line">
              <thead className="bg-subtle"><tr><Th>Batch</Th><Th>Created</Th><Th>Passed</Th><Th>Warn</Th><Th>Failed</Th><Th>Errors</Th><Th>Report</Th></tr></thead>
              <tbody className="divide-y divide-line">
                {batches.data.items.map((b) => (
                  <tr key={b.id} className="hover:bg-subtle">
                    <Td className="font-medium text-heading">{b.name}{b.is_sample && <span className="ml-2 rounded-full bg-card px-1.5 text-[11px] font-medium text-muted ring-1 ring-inset ring-line">Sample</span>}</Td>
                    <Td className="text-muted">{dateTime(b.created_at)}</Td>
                    <Td className="num">{b.counts.passed}</Td><Td className="num">{b.counts.warning}</Td><Td className="num">{b.counts.failed}</Td><Td className="num">{b.counts.error}</Td>
                    <Td><a className="font-medium text-accent-text hover:text-accent-hover" href={csvUrl.batch(b.id)}>CSV</a></Td>
                  </tr>
                ))}
              </tbody>
            </table></div>
            </>
          )}
        </Card>
      </div>
    </>
  )
}
