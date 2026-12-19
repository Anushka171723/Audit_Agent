import { useState } from 'react'
import { api } from '../api'
import Markdown from '../components/Markdown'
import { Button, Card, Empty, ErrorBox, PageHeader } from '../components/ui'

const EXAMPLES = ['Show all failed invoices', 'How many invoices per vendor?', 'Show invoices with warnings', 'What is the total amount across all invoices?']

export default function Chat() {
  const [q, setQ] = useState('')
  const [log, setLog] = useState([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const ask = async (question) => {
    if (!question.trim()) return
    setBusy(true); setError('')
    try {
      const r = await api.chat(question)
      setLog((l) => [{ q: question, a: r.answer, llm: r.llm_used }, ...l])
      setQ('')
    } catch (e) { setError(e.message) } finally { setBusy(false) }
  }

  return (
    <>
      <PageHeader title="Ask the data" subtitle="Ask about your invoices in plain language." />
      <Card>
        <form onSubmit={(e) => { e.preventDefault(); ask(q) }} className="flex gap-2">
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Ask about your invoices…" className="flex-1 rounded-md border border-line px-3 py-2 text-sm focus:border-accent focus:outline-none focus:ring-1 focus:ring-accent" />
          <Button variant="primary" type="submit" disabled={busy || !q.trim()}>{busy ? '…' : 'Ask'}</Button>
        </form>
        <div className="mt-2 flex flex-wrap gap-2">{EXAMPLES.map((e) => <button key={e} onClick={() => ask(e)} className="rounded-full bg-subtle px-3 py-1 text-xs font-medium text-body transition-colors hover:bg-accent-soft hover:text-accent-text">{e}</button>)}</div>
        <div className="mt-3"><ErrorBox message={error} /></div>
      </Card>
      {log.length === 0 && <div className="mt-8"><Empty compact icon="chat" title="Ask your first question">Pick a suggestion above or type your own.</Empty></div>}
      <div className="mt-6 space-y-4">
        {log.map((m, n) => (
          <Card key={n}>
            <p className="text-sm font-medium text-heading">{m.q}</p>
            <div className="mt-2"><Markdown text={m.a} /></div>
            <p className="mt-2 text-xs text-muted">{m.llm ? 'AI-assisted answer' : 'Answered from your data'}</p>
          </Card>
        ))}
      </div>
    </>
  )
}
