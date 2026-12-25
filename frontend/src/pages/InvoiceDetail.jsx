import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api } from '../api'
import { useAsync } from '../hooks'
import { dateTime, indianise, label, money } from '../format'
import Icon from '../components/Icon'
import Markdown from '../components/Markdown'
import ReviewActions from '../components/ReviewActions'
import { Button, Card, ErrorBox, ReviewBadge, RiskScore, RuleChip, SEVERITY, SampleTag, Spinner, StatusBadge, Td, Th } from '../components/ui'

const EVENT_TEXT = {
  audited: 'Audited',
  approved: 'Approved',
  rejected: 'Rejected',
  correction_requested: 'Correction requested',
  fields_corrected: 'Reading error fixed, checks re-run',
  superseded: 'Superseded by the vendor\u2019s reissue',
  reissue_linked: 'Linked as a reissue',
}
const EVENT_DOT = { audited: 'bg-muted', approved: 'bg-ok', rejected: 'bg-bad', correction_requested: 'bg-warn', fields_corrected: 'bg-info', superseded: 'bg-muted', reissue_linked: 'bg-info' }
const GROUNDING = {
  found: ['Found', 'bg-ok-soft text-ok-text', 'Found in the scanned text'],
  not_found: ['Not found', 'bg-warn-soft text-warn-text', 'This value could not be located in the scanned text'],
  missing: ['Missing', 'bg-subtle text-muted', 'Nothing was extracted for this field'],
  manual: ['Edited', 'bg-accent-soft text-accent-text', 'Entered by a reviewer'],
}

const METHOD = { prefilled: 'Provided data', rule_parser: 'Standard reader', llm: 'AI-assisted', rule_parser_fallback: 'Standard reader (AI failed)', manual_correction: 'Manual correction' }

const FIELDS = [
  ['invoice_no', 'Invoice no'], ['date', 'Date'], ['vendor', 'Vendor'], ['customer_name', 'Customer'], ['gstin', 'GSTIN'],
  ['amount', 'Amount (before tax)', true], ['discount', 'Discount', true], ['tax', 'Tax', true], ['total', 'Total', true],
]

const EDGE = { high: 'border-l-bad', medium: 'border-l-warn', low: 'border-l-muted' }

function Timeline({ events, chain }) {
  return (
    <Card
      title="Audit trail"
      action={chain && (
        <span className={`text-xs ${chain.valid ? 'text-ok-text' : 'font-semibold text-bad-text'}`} title="Each event carries a SHA-256 hash chained to the previous one">
          {chain.valid ? '✓ History intact' : `⚠ History altered at event ${chain.broken_at_seq}`}
        </span>
      )}
    >
      <ol className="relative space-y-5 border-l-2 border-line pl-6">
        {events.map((e, n) => (
          <li key={e.id} className="relative rounded-xl border border-line bg-subtle/40 p-4">
            <span className={`absolute -left-[33px] top-5 h-3.5 w-3.5 rounded-full ring-4 ring-card ${EVENT_DOT[e.action] || 'bg-muted'}`} />
            <div className="num mb-1 text-[11px] font-semibold uppercase tracking-wider text-muted">Entry {n + 1}{e.hash ? ` · ${String(e.hash).slice(0, 8)}` : ''}</div>
            <div className="flex flex-wrap items-baseline justify-between gap-x-3">
              <span className="text-sm font-medium text-heading">{EVENT_TEXT[e.action] || label(e.action)}</span>
              <span className="text-xs text-muted">{dateTime(e.timestamp)}</span>
            </div>
            <div className="text-xs text-muted">
              by <b className="font-medium text-body">{e.actor}</b>
              {e.previous_status && <> · {label(e.previous_status)} → {label(e.new_status)}</>}
              {!e.previous_status && e.new_status && <> · {label(e.new_status)}</>}
            </div>
            {e.note && <p className="mt-1 rounded bg-subtle px-2 py-1 text-sm text-body">“{e.note}”</p>}
            {e.details?.override && <p className="mt-1 text-xs font-medium text-warn-text">Approved over audit findings (override)</p>}
            {e.details?.reason && (
              <p className="mt-1 text-xs text-body"><b>Reason:</b> {e.details.reason}{e.details.confirmed_against_original && ' · checked against the original document'}</p>
            )}
            {e.details?.changed_fields && (
              <ul className="mt-1 space-y-0.5 text-xs text-body">
                {Object.entries(e.details.changed_fields).map(([f, v]) => (
                  <li key={f}><b>{label(f)}</b>: <span className="text-bad-text line-through">{String(v.from ?? '∅')}</span> → <span className="text-ok-text">{String(v.to)}</span></li>
                ))}
                <li className="text-muted">Audit {e.details.audit_status_before} → {e.details.audit_status_after}, risk score {e.details.risk_score_before} → {e.details.risk_score_after}</li>
              </ul>
            )}
            {e.action === 'audited' && e.details?.rules_fired?.length > 0 && (
              <div className="mt-1 flex flex-wrap gap-1">{e.details.rules_fired.map((r) => <RuleChip key={r} rule={r} />)}</div>
            )}
          </li>
        ))}
      </ol>
    </Card>
  )
}

function CorrectionForm({ invoice, onDone, onClose }) {
  const [values, setValues] = useState(() => Object.fromEntries(FIELDS.map(([k]) => [k, invoice[k] ?? ''])))
  const [note, setNote] = useState('')
  const [reason, setReason] = useState('')
  const [confirmed, setConfirmed] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const ready = reason === 'extraction_misread' && confirmed && note.trim().length > 0

  const submit = async (e) => {
    e.preventDefault()
    const updates = {}
    FIELDS.forEach(([k, , numeric]) => {
      const before = invoice[k] ?? ''
      const now = values[k]
      if (String(now) !== String(before)) updates[k] = numeric ? Number(now) : now
    })
    setBusy(true); setError('')
    try { onDone(await api.correct(invoice.id, updates, note, reason, confirmed)); onClose() }
    catch (err) { setError(err.message) } finally { setBusy(false) }
  }

  return (
    <form onSubmit={submit} className="space-y-3 border-t border-line pt-4">
      <div>
        <p className="text-sm font-medium text-heading">Fix a reading error</p>
        <p className="text-xs text-muted">Only for values the scan misread. If the document itself is wrong, ask the vendor to reissue it. Checks re-run and the change is logged.</p>
      </div>
      <div className="grid grid-cols-2 gap-3 md:grid-cols-3 lg:grid-cols-5">
        {FIELDS.map(([k, text, numeric]) => (
          <label key={k} className="text-xs font-medium text-body">
            {text}
            <input
              type={numeric ? 'number' : 'text'} step="any" value={values[k]} onChange={(e) => setValues({ ...values, [k]: e.target.value })}
              className="mt-0.5 w-full rounded-md border border-line bg-card px-2 py-1.5 text-sm font-normal text-heading focus:border-accent focus:outline-none focus:ring-1 focus:ring-accent"
            />
          </label>
        ))}
        <label className="col-span-2 text-xs font-medium text-body md:col-span-3 lg:col-span-5">Reason (required)
          <select value={reason} onChange={(e) => setReason(e.target.value)} className="mt-0.5 w-full rounded-md border border-line bg-card px-2 py-1.5 text-sm font-normal text-heading focus:border-accent focus:outline-none focus:ring-1 focus:ring-accent">
            <option value="">Choose a reason…</option>
            <option value="extraction_misread">OCR/extraction misread — matches original document</option>
          </select>
        </label>
        <label className="col-span-2 text-xs font-medium text-body md:col-span-3 lg:col-span-5">Note (required): what was misread, and what does the original show?
          <input value={note} onChange={(e) => setNote(e.target.value)} className="mt-0.5 w-full rounded-md border border-line bg-card px-2 py-1.5 text-sm font-normal text-heading focus:border-accent focus:outline-none focus:ring-1 focus:ring-accent" />
        </label>
      </div>
      <label className="flex items-start gap-2 text-sm text-heading">
        <input type="checkbox" checked={confirmed} onChange={(e) => setConfirmed(e.target.checked)} className="mt-0.5 h-4 w-4 shrink-0 accent-[var(--c-accent)]" />
        <span>I checked this against the original invoice document.</span>
      </label>
      <ErrorBox message={error} />
      <div className="flex gap-2"><Button variant="primary" type="submit" disabled={busy || !ready}>{busy ? 'Re-running checks…' : 'Save & re-run checks'}</Button><Button type="button" onClick={onClose}>Cancel</Button></div>
    </form>
  )
}

function AskBox({ id }) {
  const [q, setQ] = useState('')
  const [answer, setAnswer] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const ask = async (e) => {
    e.preventDefault(); setBusy(true); setError('')
    try { setAnswer((await api.chat(q, id)).answer) } catch (err) { setError(err.message) } finally { setBusy(false) }
  }
  return (
    <Card title="Ask about this invoice">
      <form onSubmit={ask} className="flex gap-2">
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="e.g. Why was this invoice flagged?" className="flex-1 rounded-md border border-line px-3 py-1.5 text-sm" />
        <Button type="submit" disabled={!q.trim() || busy}>{busy ? '…' : 'Ask'}</Button>
      </form>
      <ErrorBox message={error} />
      {answer && <div className="mt-3 rounded-lg bg-subtle p-3"><Markdown text={answer} /></div>}
      <p className="mt-2 text-xs text-muted">Answers explain the result; they never change it.</p>
    </Card>
  )
}

export default function InvoiceDetail() {
  const { id } = useParams()
  const { data, error, loading, reload } = useAsync(() => api.invoice(id), [id])
  const [inv, setInv] = useState(null)
  const [editing, setEditing] = useState(false)
  const current = inv && inv.id === id ? inv : data
  const refresh = (next) => { setInv(next); reload() }

  if (loading && !current) return <Spinner />
  if (error && !current) return <ErrorBox message={error} />
  const i = current
  const open = ['awaiting_review', 'correction_requested'].includes(i.review_status)
  const evidence = i.extraction?.field_evidence || {}

  return (
    <>
      <div className="mb-1 text-sm"><Link to="/inbox" className="text-accent-text hover:underline">← Review queue</Link></div>
      <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0">
          <h1 className="break-all text-2xl font-semibold text-heading">{i.invoice_no || <span className="text-muted">No invoice number</span>}</h1>
          <div className="mt-2 flex flex-wrap items-center gap-2"><StatusBadge status={i.audit_status} /> <ReviewBadge status={i.review_status} /> {i.is_sample && <SampleTag />}</div>
          {i.reissue_of_invoice && <p className="mt-2 text-sm text-body">Reissue of <Link className="font-medium text-accent-text hover:underline" to={`/invoices/${i.reissue_of_invoice.id}`}>{i.reissue_of_invoice.invoice_no || 'the earlier invoice'}</Link>. Audited fresh.</p>}
          {i.superseded_by_invoice && <p className="mt-2 text-sm text-body">Superseded by the vendor’s reissue: <Link className="font-medium text-accent-text hover:underline" to={`/invoices/${i.superseded_by_invoice.id}`}>{i.superseded_by_invoice.invoice_no || 'the new invoice'}</Link>.</p>}
          <p className="mt-2 flex min-w-0 items-center gap-1.5 text-sm text-muted">
            <span className="max-w-[55%] shrink-0 truncate" title={i.vendor || ''}>{i.vendor || 'Unknown vendor'}</span>
            <span aria-hidden="true">·</span>
            <span className="min-w-0 truncate" title={i.source_filename}>{i.source_filename}</span>
            {i.corrections_count > 0 && <span className="shrink-0">· corrected {i.corrections_count}×</span>}
          </p>
        </div>
        <div className="flex items-center justify-between gap-4 sm:block sm:text-right"><div className="num text-2xl font-semibold text-heading">{money(i.total, i.currency)}</div><RiskScore score={i.risk_score} /></div>
      </div>

      <Card className="mb-6">
        {open ? (
          <div className="space-y-4">
            <p className="text-sm font-medium text-heading">{i.review_status === 'correction_requested'
              ? 'Waiting for the vendor. Upload their corrected invoice (same vendor, same invoice number) and it is linked here automatically.'
              : 'Waiting for your decision.'}</p>
            <ReviewActions describe invoice={i} onDone={refresh} onFix={() => setEditing(true)} fixing={editing}
              allow={i.review_status === 'correction_requested' ? ['reject'] : undefined} />
            {editing && <CorrectionForm invoice={i} onDone={refresh} onClose={() => setEditing(false)} />}
          </div>
        ) : (
          <p className="text-sm text-body">{i.review_status === 'auto_passed' ? 'Passed every check. No review needed.' : `${label(i.review_status)}. This decision is final and logged.`}</p>
        )}
      </Card>

      <div className="grid gap-8 lg:grid-cols-5">
        <div className="min-w-0 space-y-8 lg:col-span-3">
          <Card title={`Findings (${i.issue_count})`}>
            {i.issues.filter((x) => x.severity !== 'info').length === 0 ? <p className="text-sm text-ok-text">No rule fired. Every deterministic check passed.</p> : (
              <ul className="space-y-3">
                {i.issues.filter((x) => x.severity !== 'info').map((x, n) => (
                  <li key={n} className={`rounded-xl border border-line border-l-4 bg-subtle/50 p-4 ${EDGE[x.severity] || 'border-l-line'}`}>
                    <div className="flex flex-wrap items-center gap-2">
                      <RuleChip rule={x.rule} />
                      <span className={`text-xs font-semibold uppercase tracking-wide ${SEVERITY[x.severity]}`}>{x.severity}</span>
                    </div>
                    <p className="mt-2 break-words text-base text-heading">{indianise(x.message)}</p>
                  </li>
                ))}
              </ul>
            )}
            {i.issues.filter((x) => x.severity === 'info').map((x, n) => (
              <p key={n} className="mt-3 flex items-start gap-2 rounded-lg bg-subtle px-3 py-2 text-sm text-body"><Icon name="info" className="mt-0.5 h-4 w-4 shrink-0 text-muted" /><span><span className="font-semibold text-heading">Note: </span>{x.message}</span></p>
            ))}
            {i.duplicate_of && (
              <p className="mt-3 rounded bg-warn-soft px-3 py-2 text-sm text-warn-text">
                Possible duplicate of <Link className="font-medium underline" to={`/invoices/${i.duplicate_of.invoice_id}`}>{i.duplicate_of.invoice_no || 'an earlier invoice'}</Link>: {i.duplicate_of.detail}.
              </p>
            )}
            <p className="mt-3 text-xs text-muted" title="Verdicts come from fixed Python rules, never from the language model. Each finding names the rule that fired.">Decided by fixed rules, not by AI.</p>
          </Card>

          <Card title="Extracted fields" action={<span className="text-xs text-muted">Read by: {METHOD[i.extraction?.method] || label(i.extraction?.method)}{i.extraction?.attempts > 1 && ` (${i.extraction.attempts} tries)`}</span>}>
            <dl className="divide-y divide-line">
              {FIELDS.map(([k, text, numeric]) => {
                const g = evidence[k]?.grounding
                return (
                  <div key={k} className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-3 gap-y-0.5 py-3 sm:grid-cols-[10rem_minmax(0,1fr)_auto]">
                    <dt className="col-span-2 text-sm text-muted sm:col-span-1">{text}</dt>
                    <dd className={`min-w-0 break-words text-sm ${numeric ? 'num' : ''} font-medium text-heading`}>{numeric ? money(i[k], i.currency) : i[k] || <span className="font-normal text-muted">empty</span>}</dd>
                    <dd className="text-right">{g && GROUNDING[g] && <span title={GROUNDING[g][2]} className={`whitespace-nowrap rounded-full px-2 py-0.5 text-[11px] font-medium ${GROUNDING[g][1]}`}>{GROUNDING[g][0]}</span>}</dd>
                  </div>
                )
              })}
            </dl>
            <p className="mt-2 text-xs text-muted" title="A grounding check, not a probability: neither Tesseract nor the LLM provides honest per-field confidence.">Badges show whether each value appears in the scanned text.</p>
            {i.extraction?.errors?.length > 0 && <details className="mt-2 text-xs text-muted"><summary className="cursor-pointer">AI read retries ({i.extraction.errors.length})</summary><ul className="mt-1 list-disc pl-5">{i.extraction.errors.map((e) => <li key={e}>{e}</li>)}</ul></details>}
          </Card>

          {i.items?.length > 0 && (
            <Card title="Line items" flush className="overflow-hidden">
              <div className="overflow-x-auto">
                <table className="min-w-full divide-y divide-line">
                  <thead className="bg-subtle"><tr><Th>Item</Th><Th>Qty</Th><Th>Unit price</Th><Th>Amount</Th></tr></thead>
                  <tbody className="divide-y divide-line">
                    {i.items.map((it, n) => <tr key={n}><Td>{it.product || it.description}</Td><Td className="num">{it.quantity}</Td><Td className="num">{money(it.unit_price, i.currency)}</Td><Td className="num">{money(it.amount, i.currency)}</Td></tr>)}
                  </tbody>
                </table>
              </div>
            </Card>
          )}
          <AskBox id={i.id} />
        </div>

        <div className="min-w-0 space-y-8 lg:col-span-2">
          <Timeline events={i.events} chain={i.event_chain} />
        </div>
      </div>
    </>
  )
}
