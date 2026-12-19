import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api } from '../api'
import { useAsync } from '../hooks'
import { dateTime, label, money } from '../format'
import Markdown from '../components/Markdown'
import ReviewActions from '../components/ReviewActions'
import { Button, Card, ErrorBox, ReviewBadge, RiskScore, RuleChip, SEVERITY, SampleTag, Spinner, StatusBadge, Td, Th } from '../components/ui'

const EVENT_TEXT = {
  audited: 'Audited',
  approved: 'Approved',
  rejected: 'Rejected',
  correction_requested: 'Correction requested',
  fields_corrected: 'Fields corrected, checks re-run',
}
const EVENT_DOT = { audited: 'bg-slate-400', approved: 'bg-emerald-500', rejected: 'bg-red-500', correction_requested: 'bg-amber-500', fields_corrected: 'bg-indigo-500' }
const GROUNDING = {
  found: ['Found', 'bg-emerald-50 text-emerald-700', 'Found in the scanned text'],
  not_found: ['Not found', 'bg-amber-50 text-amber-800', 'This value could not be located in the scanned text'],
  missing: ['Missing', 'bg-slate-100 text-slate-500', 'Nothing was extracted for this field'],
  manual: ['Edited', 'bg-indigo-50 text-indigo-700', 'Entered by a reviewer'],
}

const METHOD = { prefilled: 'Provided data', rule_parser: 'Standard reader', llm: 'AI-assisted', rule_parser_fallback: 'Standard reader (AI failed)', manual_correction: 'Manual correction' }

const FIELDS = [
  ['invoice_no', 'Invoice no'], ['date', 'Date'], ['vendor', 'Vendor'], ['customer_name', 'Customer'], ['gstin', 'GSTIN'],
  ['amount', 'Amount (before tax)', true], ['discount', 'Discount', true], ['tax', 'Tax', true], ['total', 'Total', true],
]

function Timeline({ events, chain }) {
  return (
    <Card
      title="Audit trail"
      action={chain && (
        <span className={`text-xs ${chain.valid ? 'text-emerald-700' : 'font-semibold text-red-700'}`} title="Each event carries a SHA-256 hash chained to the previous one">
          {chain.valid ? '✓ History intact' : `⚠ History altered at event ${chain.broken_at_seq}`}
        </span>
      )}
    >
      <ol className="relative space-y-5 border-l border-slate-200 pl-5">
        {events.map((e) => (
          <li key={e.id} className="relative">
            <span className={`absolute -left-[25px] top-1.5 h-2.5 w-2.5 rounded-full ring-4 ring-white ${EVENT_DOT[e.action] || 'bg-slate-400'}`} />
            <div className="flex flex-wrap items-baseline justify-between gap-x-3">
              <span className="text-sm font-medium text-slate-900">{EVENT_TEXT[e.action] || label(e.action)}</span>
              <span className="text-xs text-slate-500">{dateTime(e.timestamp)}</span>
            </div>
            <div className="text-xs text-slate-500">
              by <b className="font-medium text-slate-700">{e.actor}</b>
              {e.previous_status && <> · {label(e.previous_status)} → {label(e.new_status)}</>}
              {!e.previous_status && e.new_status && <> · {label(e.new_status)}</>}
            </div>
            {e.note && <p className="mt-1 rounded bg-slate-50 px-2 py-1 text-sm text-slate-700">“{e.note}”</p>}
            {e.details?.changed_fields && (
              <ul className="mt-1 space-y-0.5 text-xs text-slate-600">
                {Object.entries(e.details.changed_fields).map(([f, v]) => (
                  <li key={f}><b>{label(f)}</b>: <span className="text-red-700 line-through">{String(v.from ?? '∅')}</span> → <span className="text-emerald-700">{String(v.to)}</span></li>
                ))}
                <li className="text-slate-500">Audit {e.details.audit_status_before} → {e.details.audit_status_after}, risk score {e.details.risk_score_before} → {e.details.risk_score_after}</li>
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
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const submit = async (e) => {
    e.preventDefault()
    const updates = {}
    FIELDS.forEach(([k, , numeric]) => {
      const before = invoice[k] ?? ''
      const now = values[k]
      if (String(now) !== String(before)) updates[k] = numeric ? Number(now) : now
    })
    setBusy(true); setError('')
    try { onDone(await api.correct(invoice.id, updates, note)); onClose() }
    catch (err) { setError(err.message) } finally { setBusy(false) }
  }

  return (
    <form onSubmit={submit} className="space-y-3 border-t border-slate-100 pt-4">
      <p className="text-sm font-medium text-slate-800">Correct fields <span className="font-normal text-slate-500">· checks re-run and the change is logged</span></p>
      <div className="grid grid-cols-2 gap-3 md:grid-cols-3 lg:grid-cols-5">
        {FIELDS.map(([k, text, numeric]) => (
          <label key={k} className="text-xs font-medium text-slate-600">
            {text}
            <input
              type={numeric ? 'number' : 'text'} step="any" value={values[k]} onChange={(e) => setValues({ ...values, [k]: e.target.value })}
              className="mt-0.5 w-full rounded-md border border-slate-300 bg-white px-2 py-1.5 text-sm font-normal text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
            />
          </label>
        ))}
        <label className="col-span-2 text-xs font-medium text-slate-600 md:col-span-3 lg:col-span-5">Note (why?)
          <input value={note} onChange={(e) => setNote(e.target.value)} className="mt-0.5 w-full rounded-md border border-slate-300 bg-white px-2 py-1.5 text-sm font-normal focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500" />
        </label>
      </div>
      <ErrorBox message={error} />
      <div className="flex gap-2"><Button variant="primary" type="submit" disabled={busy}>{busy ? 'Re-running checks…' : 'Save & re-run checks'}</Button><Button type="button" onClick={onClose}>Cancel</Button></div>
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
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="e.g. Why was this invoice flagged?" className="flex-1 rounded-md border border-slate-300 px-3 py-1.5 text-sm" />
        <Button type="submit" disabled={!q.trim() || busy}>{busy ? '…' : 'Ask'}</Button>
      </form>
      <ErrorBox message={error} />
      {answer && <div className="mt-3 rounded-lg bg-slate-50 p-3"><Markdown text={answer} /></div>}
      <p className="mt-2 text-xs text-slate-400">Answers explain the result; they never change it.</p>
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
      <div className="mb-1 text-sm"><Link to="/inbox" className="text-indigo-700 hover:underline">← Review queue</Link></div>
      <div className="mb-5 flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="flex flex-wrap items-center gap-2 text-xl font-semibold text-slate-900">
            {i.invoice_no || <span className="text-slate-400">No invoice number</span>}
            <StatusBadge status={i.audit_status} /> <ReviewBadge status={i.review_status} /> {i.is_sample && <SampleTag />}
          </h1>
          <p className="mt-1 text-sm text-slate-500">{i.vendor || 'Unknown vendor'} · {i.source_filename}{i.corrections_count > 0 && ` · corrected ${i.corrections_count}×`}</p>
        </div>
        <div className="text-right"><div className="num text-2xl font-semibold text-slate-900">{money(i.total)}</div><RiskScore score={i.risk_score} /></div>
      </div>

      <Card className="mb-5">
        {open ? (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <p className="text-sm font-medium text-slate-800">{i.review_status === 'correction_requested' ? 'Correction requested. Fix the fields, or reject.' : 'Waiting for your decision.'}</p>
              <div className="flex flex-wrap items-center gap-2">
                <ReviewActions invoice={i} onDone={refresh} allow={i.review_status === 'correction_requested' ? ['reject'] : undefined} />
                {!editing && <Button onClick={() => setEditing(true)}>Correct fields</Button>}
              </div>
            </div>
            {editing && <CorrectionForm invoice={i} onDone={refresh} onClose={() => setEditing(false)} />}
          </div>
        ) : (
          <p className="text-sm text-slate-600">{i.review_status === 'auto_passed' ? 'Passed every check. No review needed.' : `${label(i.review_status)}. This decision is final and logged.`}</p>
        )}
      </Card>

      <div className="grid gap-5 lg:grid-cols-5">
        <div className="space-y-5 lg:col-span-3">
          <Card title={`Findings (${i.issue_count})`}>
            {i.issues.length === 0 ? <p className="text-sm text-emerald-700">No rule fired. Every deterministic check passed.</p> : (
              <ul className="divide-y divide-slate-100">
                {i.issues.map((x, n) => (
                  <li key={n} className="flex items-start gap-3 py-3">
                    <span className={`mt-0.5 w-14 shrink-0 text-xs font-semibold uppercase ${SEVERITY[x.severity]}`}>{x.severity}</span>
                    <div className="min-w-0"><RuleChip rule={x.rule} /><p className="mt-1 break-words text-sm text-slate-700">{x.message}</p></div>
                  </li>
                ))}
              </ul>
            )}
            {i.duplicate_of && (
              <p className="mt-3 rounded bg-amber-50 px-3 py-2 text-sm text-amber-900">
                Possible duplicate of <Link className="font-medium underline" to={`/invoices/${i.duplicate_of.invoice_id}`}>{i.duplicate_of.invoice_no || 'an earlier invoice'}</Link>: {i.duplicate_of.detail}.
              </p>
            )}
            <p className="mt-3 text-xs text-slate-400" title="Verdicts come from fixed Python rules, never from the language model. Each finding names the rule that fired.">Decided by fixed rules, not by AI.</p>
          </Card>

          <Card title="Extracted fields" action={<span className="text-xs text-slate-500">Read by: {METHOD[i.extraction?.method] || label(i.extraction?.method)}{i.extraction?.attempts > 1 && ` (${i.extraction.attempts} tries)`}</span>}>
            <table className="min-w-full">
              <tbody className="divide-y divide-slate-100">
                {FIELDS.map(([k, text, numeric]) => {
                  const g = evidence[k]?.grounding
                  return (
                    <tr key={k} className="hover:bg-slate-50">
                      <Td className="w-28 text-slate-500 sm:w-40">{text}</Td>
                      <Td className={`${numeric ? 'num' : ''} font-medium text-slate-900`}>{numeric ? money(i[k]) : i[k] || <span className="font-normal text-slate-400">empty</span>}</Td>
                      <Td className="text-right">{g && GROUNDING[g] && <span title={GROUNDING[g][2]} className={`whitespace-nowrap rounded px-1.5 py-0.5 text-[11px] font-medium ${GROUNDING[g][1]}`}>{GROUNDING[g][0]}</span>}</Td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
            <p className="mt-2 text-xs text-slate-400" title="A grounding check, not a probability: neither Tesseract nor the LLM provides honest per-field confidence.">Badges show whether each value appears in the scanned text.</p>
            {i.extraction?.errors?.length > 0 && <details className="mt-2 text-xs text-slate-500"><summary className="cursor-pointer">AI read retries ({i.extraction.errors.length})</summary><ul className="mt-1 list-disc pl-5">{i.extraction.errors.map((e) => <li key={e}>{e}</li>)}</ul></details>}
          </Card>

          {i.items?.length > 0 && (
            <Card title="Line items" flush className="overflow-hidden">
              <div className="overflow-x-auto">
                <table className="min-w-full divide-y divide-slate-100">
                  <thead className="bg-slate-50"><tr><Th>Item</Th><Th>Qty</Th><Th>Unit price</Th><Th>Amount</Th></tr></thead>
                  <tbody className="divide-y divide-slate-100">
                    {i.items.map((it, n) => <tr key={n}><Td>{it.product || it.description}</Td><Td className="num">{it.quantity}</Td><Td className="num">{money(it.unit_price)}</Td><Td className="num">{money(it.amount)}</Td></tr>)}
                  </tbody>
                </table>
              </div>
            </Card>
          )}
          <AskBox id={i.id} />
        </div>

        <div className="space-y-5 lg:col-span-2">
          <Timeline events={i.events} chain={i.event_chain} />
        </div>
      </div>
    </>
  )
}
