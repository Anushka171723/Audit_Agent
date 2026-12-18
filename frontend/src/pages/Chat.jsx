import { useState } from 'react'
import { api } from '../api'
import { Button, Card, ErrorBox, PageHeader } from '../components/ui'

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
      <PageHeader title="Ask the data" subtitle="Search and summarise stored invoices in plain language. To ask about one invoice, use the box on its detail page." />
      <Card>
        <form onSubmit={(e) => { e.preventDefault(); ask(q) }} className="flex gap-2">
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Ask about your invoices…" className="flex-1 rounded-md border border-slate-300 px-3 py-2 text-sm" />
          <Button variant="primary" type="submit" disabled={busy || !q.trim()}>{busy ? '…' : 'Ask'}</Button>
        </form>
        <div className="mt-2 flex flex-wrap gap-2">{EXAMPLES.map((e) => <button key={e} onClick={() => ask(e)} className="rounded-full bg-slate-100 px-3 py-1 text-xs text-slate-600 hover:bg-slate-200">{e}</button>)}</div>
        <div className="mt-3"><ErrorBox message={error} /></div>
      </Card>
      <div className="mt-5 space-y-4">
        {log.map((m, n) => (
          <Card key={n}>
            <p className="text-sm font-medium text-slate-900">{m.q}</p>
            <pre className="mt-2 whitespace-pre-wrap font-sans text-sm text-slate-700">{m.a}</pre>
            <p className="mt-2 text-xs text-slate-400">{m.llm ? 'Phrased with the language model.' : 'Answered by rule-based search (no LLM key configured).'}</p>
          </Card>
        ))}
      </div>
    </>
  )
}
