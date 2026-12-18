import { useEffect, useState } from 'react'
import { NavLink, Outlet } from 'react-router-dom'
import { api, getReviewer, setReviewer } from '../api'

const NAV = [
  ['/', 'Upload & audit'],
  ['/inbox', 'Review queue'],
  ['/vendors', 'Vendor intelligence'],
  ['/history', 'Audit history'],
  ['/reports', 'Reports & evaluation'],
  ['/chat', 'Ask the data'],
]

export default function Layout() {
  const [health, setHealth] = useState(null)
  const [queue, setQueue] = useState(null)
  const [reviewer, setName] = useState(getReviewer())

  useEffect(() => {
    api.health().then(setHealth).catch(() => setHealth({ offline: true }))
    const load = () => api.queue({ limit: 1 }).then((q) => setQueue(q.total)).catch(() => {})
    load()
    const t = setInterval(load, 15000)
    return () => clearInterval(t)
  }, [])

  return (
    <div className="flex min-h-screen">
      <aside className="hidden w-60 shrink-0 flex-col bg-slate-900 text-slate-300 md:flex">
        <div className="px-5 py-5">
          <div className="text-base font-semibold text-white">Invoice Audit Agent</div>
          <div className="text-xs text-slate-400">Deterministic checks, human review</div>
        </div>
        <nav className="flex-1 space-y-0.5 px-3">
          {NAV.map(([to, text]) => (
            <NavLink
              key={to} to={to} end={to === '/'}
              className={({ isActive }) => `flex items-center justify-between rounded-md px-3 py-2 text-sm ${isActive ? 'bg-slate-800 text-white' : 'hover:bg-slate-800/60'}`}
            >
              {text}
              {to === '/inbox' && queue > 0 && <span className="num rounded-full bg-indigo-500 px-2 text-xs font-medium text-white">{queue}</span>}
            </NavLink>
          ))}
        </nav>
        <div className="border-t border-slate-800 p-4">
          <label htmlFor="reviewer" className="text-xs text-slate-400">Your name (recorded in the audit trail)</label>
          <input
            id="reviewer" value={reviewer} placeholder="e.g. Priya"
            onChange={(e) => { setName(e.target.value); setReviewer(e.target.value) }}
            className="mt-1 w-full rounded-md border border-slate-700 bg-slate-800 px-2 py-1.5 text-sm text-white placeholder-slate-500 focus:border-indigo-400 focus:outline-none"
          />
          <p className="mt-1 text-[11px] leading-tight text-slate-500">Self-declared label. This app has no login.</p>
        </div>
      </aside>

      <div className="min-w-0 flex-1">
        {health?.offline && (
          <div className="bg-red-600 px-4 py-2 text-center text-sm text-white">Cannot reach the backend. Start it with <code>uvicorn audit_agent.main:app_factory --factory</code> in <code>backend/</code>.</div>
        )}
        {health?.demo_mode && (
          <div className="bg-violet-50 px-4 py-2 text-center text-xs text-violet-800">
            Demo mode: no MongoDB configured, so data lives in memory and resets when the backend restarts.
            {!health.llm_enabled && ' No Groq key set: extraction uses the rule-based parser.'}
          </div>
        )}
        <nav className="flex gap-1 overflow-x-auto border-b border-slate-200 bg-white px-2 py-2 md:hidden">
          {NAV.map(([to, text]) => (
            <NavLink key={to} to={to} end={to === '/'} className={({ isActive }) => `whitespace-nowrap rounded px-2 py-1 text-xs ${isActive ? 'bg-slate-900 text-white' : 'text-slate-600'}`}>{text}</NavLink>
          ))}
        </nav>
        <main className="mx-auto max-w-6xl px-4 py-6 md:px-8"><Outlet /></main>
      </div>
    </div>
  )
}
