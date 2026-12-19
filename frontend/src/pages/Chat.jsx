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
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Ask about your invoices…" className="flex-1 rounded-md border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500" />
          <Button variant="primary" type="submit" disabled={busy || !q.trim()}>{busy ? '…' : 'Ask'}</Button>
        </form>
        <div className="mt-2 flex flex-wrap gap-2">{EXAMPLES.map((e) => <button key={e} onClick={() => ask(e)} className="rounded-full bg-slate-100 px-3 py-1 text-xs font-medium text-slate-600 transition-colors hover:bg-indigo-50 hover:text-indigo-700">{e}</button>)}</div>
        <div className="mt-3"><ErrorBox message={error} /></div>
      </Card>
      {log.length === 0 && <Card className="mt-5"><Empty icon="chat" title="Ask your first question">Try one of the suggestions above.</Empty></Card>}
      <div className="mt-5 space-y-4">
        {log.map((m, n) => (
          <Card key={n}>
            <p className="text-sm font-medium text-slate-900">{m.q}</p>
            <div className="mt-2"><Markdown text={m.a} /></div>
            <p className="mt-2 text-xs text-slate-400">{m.llm ? 'AI-assisted answer' : 'Answered from your data'}</p>
          </Card>
        ))}
      </div>
    </>
  )
}
