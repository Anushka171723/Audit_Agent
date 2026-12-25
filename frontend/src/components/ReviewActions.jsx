import { useState } from 'react'
import { api } from '../api'
import Icon from './Icon'
import { Button, ErrorBox, Modal } from './ui'

// What each decision means, in one line. A reason / note is always required, and it goes into the audit trail.
const COPY = {
  approve: {
    title: 'Approve anyway', cta: 'Approve anyway', variant: 'success', field: 'Reason (required)',
    hint: 'You are accepting an invoice that has audit findings. Your reason is saved in the audit trail.',
    button: 'Approve anyway (reason required)', short: 'Approve anyway', line: 'Accept the findings. Your reason is logged.',
  },
  reject: {
    title: 'Reject invoice', cta: 'Reject', variant: 'danger', field: 'Reason (required)',
    hint: 'Why is this invoice being rejected? It is final.',
    button: 'Reject', short: 'Reject', line: 'Do not accept this invoice. It is final.',
  },
  request_correction: {
    title: 'Ask vendor to reissue', cta: 'Ask vendor to reissue', variant: 'primary', field: 'What must the vendor fix? (required)',
    hint: 'The invoice leaves the queue until the vendor sends a new one with the same invoice number.',
    button: 'Ask vendor to reissue', short: 'Ask vendor', line: 'The document is wrong. The vendor sends a new one.',
  },
}

/** Decision buttons with a required-note dialog. Calls onDone(updatedInvoice).
 *  `describe` lists each action with a one-line explanation (detail page); `onFix` adds "Fix a reading error". */
export default function ReviewActions({ invoice, onDone, compact = false, describe = false, onFix, fixing = false,
  allow = ['approve', 'reject', 'request_correction'] }) {
  const [action, setAction] = useState(null)
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const close = () => { setAction(null); setNote(''); setError('') }
  const submit = async () => {
    setBusy(true)
    setError('')
    try {
      const updated = await api.review(invoice.id, action, note)
      close()
      onDone?.(updated)
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }
  const size = compact ? '!gap-1 !px-2 !py-1 text-xs whitespace-nowrap' : ''
  const ic = compact ? 'h-3.5 w-3.5' : 'h-4 w-4'
  const text = (a) => (compact ? COPY[a].short : COPY[a].button)

  const buttons = (
    <>
      {describe && onFix && <Row line="The scan was misread. Change the value to match the original."><Button disabled={fixing} onClick={onFix}><Icon name="edit" className={ic} />Fix a reading error</Button></Row>}
      {allow.includes('request_correction') && (describe
        ? <Row line={COPY.request_correction.line}><Button onClick={() => setAction('request_correction')}><Icon name="edit" className={ic} />{text('request_correction')}</Button></Row>
        : <Button className={size} title={COPY.request_correction.button} onClick={() => setAction('request_correction')}><Icon name="edit" className={ic} />{text('request_correction')}</Button>)}
      {allow.includes('approve') && (describe
        ? <Row line={COPY.approve.line}><Button variant="success" onClick={() => setAction('approve')}><Icon name="tick" className={ic} />{text('approve')}</Button></Row>
        : <Button variant="success" className={size} title={COPY.approve.button} onClick={() => setAction('approve')}><Icon name="tick" className={ic} />{text('approve')}</Button>)}
      {allow.includes('reject') && (describe
        ? <Row line={COPY.reject.line}><Button variant="danger" onClick={() => setAction('reject')}><Icon name="x" className={ic} />{text('reject')}</Button></Row>
        : <Button variant="danger" className={size} onClick={() => setAction('reject')}><Icon name="x" className={ic} />{text('reject')}</Button>)}
    </>
  )

  return (
    <>
      {describe
        ? <div className="space-y-3">{buttons}</div>
        : <div className={`flex gap-1.5 ${compact ? 'flex-nowrap' : 'flex-wrap'}`}>{buttons}</div>}
      {action && (
        <Modal title={`${COPY[action].title}: ${invoice.invoice_no || invoice.source_filename}`} onClose={close}>
          <label className="block text-sm font-medium text-body" htmlFor="review-note">{COPY[action].field}</label>
          <textarea
            id="review-note" autoFocus rows={4} value={note} onChange={(e) => setNote(e.target.value)} required
            className="mt-1 w-full rounded-md border border-line bg-card px-3 py-2 text-sm text-heading focus:border-accent focus:outline-none focus:ring-1 focus:ring-accent"
          />
          <p className="mt-1 text-xs text-muted">{COPY[action].hint}</p>
          <div className="mt-3"><ErrorBox message={error} /></div>
          <div className="mt-4 flex justify-end gap-2">
            <Button onClick={close}>Cancel</Button>
            <Button variant={COPY[action].variant} disabled={busy || !note.trim()} onClick={submit}>{busy ? 'Saving…' : COPY[action].cta}</Button>
          </div>
        </Modal>
      )}
    </>
  )
}

/** One action with its one-line explanation: stacked on a phone, side by side from `sm`. */
function Row({ line, children }) {
  return (
    <div className="flex flex-col items-start gap-1.5 sm:flex-row sm:items-center sm:gap-4">
      <div className="sm:w-72 sm:shrink-0 [&>button]:w-full sm:[&>button]:w-auto">{children}</div>
      <p className="text-sm text-muted">{line}</p>
    </div>
  )
}
