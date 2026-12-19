import { useState } from 'react'
import { api } from '../api'
import { Button, ErrorBox, Modal } from './ui'

const COPY = {
  approve: { title: 'Approve invoice', cta: 'Approve', variant: 'success', hint: 'Optional note. Required if the audit status is Failed.' },
  reject: { title: 'Reject invoice', cta: 'Reject', variant: 'danger', hint: 'A note is required: why is this invoice being rejected?' },
  request_correction: { title: 'Request correction', cta: 'Request correction', variant: 'primary', hint: 'A note is required: what needs to be fixed?' },
}

/** Approve / Reject / Request-correction buttons with a note dialog. Calls onDone(updatedInvoice). */
export default function ReviewActions({ invoice, onDone, compact = false, allow = ['approve', 'reject', 'request_correction'] }) {
  const [action, setAction] = useState(null)
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const submit = async () => {
    setBusy(true)
    setError('')
    try {
      const updated = await api.review(invoice.id, action, note)
      setAction(null)
      setNote('')
      onDone?.(updated)
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }
  const size = compact ? '!px-2 !py-1 text-xs whitespace-nowrap' : ''

  return (
    <>
      <div className={`flex gap-2 ${compact ? 'flex-nowrap' : 'flex-wrap'}`}>
        {allow.includes('approve') && <Button variant="success" className={size} onClick={() => setAction('approve')}>Approve</Button>}
        {allow.includes('reject') && <Button variant="danger" className={size} onClick={() => setAction('reject')}>Reject</Button>}
        {allow.includes('request_correction') && <Button className={size} onClick={() => setAction('request_correction')}>Request correction</Button>}
      </div>
      {action && (
        <Modal title={`${COPY[action].title}: ${invoice.invoice_no || invoice.source_filename}`} onClose={() => setAction(null)}>
          <label className="block text-sm font-medium text-slate-700" htmlFor="review-note">Note</label>
          <textarea
            id="review-note" autoFocus rows={4} value={note} onChange={(e) => setNote(e.target.value)}
            className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
          />
          <p className="mt-1 text-xs text-slate-500">{COPY[action].hint}</p>
          <div className="mt-3"><ErrorBox message={error} /></div>
          <div className="mt-4 flex justify-end gap-2">
            <Button onClick={() => setAction(null)}>Cancel</Button>
            <Button variant={COPY[action].variant} disabled={busy} onClick={submit}>{busy ? 'Saving…' : COPY[action].cta}</Button>
          </div>
        </Modal>
      )}
    </>
  )
}
