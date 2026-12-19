import { useEffect, useRef, useState } from 'react'
import { NavLink, Outlet } from 'react-router-dom'
import { api, getReviewer, setReviewer } from '../api'
import Icon, { LogoMark } from './Icon'

const NAV = [
  ['/', 'Upload & audit', 'upload'],
  ['/inbox', 'Review queue', 'inbox'],
  ['/vendors', 'Vendor intelligence', 'vendors'],
  ['/history', 'Audit history', 'history'],
  ['/reports', 'Reports & evaluation', 'reports'],
  ['/chat', 'Ask the data', 'chat'],
]

/** Small status pill. Details open on hover or click, in plain language. */
function StatusPill({ health, className = '' }) {
  const [open, setOpen] = useState(false)
  const ref = useRef(null)
  useEffect(() => {
    const close = (e) => ref.current && !ref.current.contains(e.target) && setOpen(false)
    document.addEventListener('mousedown', close)
    return () => document.removeEventListener('mousedown', close)
  }, [])
  if (!health) return null

  const offline = health.offline
  const text = offline ? 'Offline' : health.demo_mode ? 'Demo mode' : 'Live'
  const dot = offline ? 'bg-red-500' : 'bg-indigo-400'
  const lines = offline
    ? ['The app cannot reach its server.', 'Start the backend, then refresh this page.']
    : [
        health.demo_mode ? 'Your data is kept in memory and clears when the app restarts. Nothing is saved to a database.' : 'Your invoices are saved to your database.',
        health.llm_enabled ? 'Invoice reading: AI-assisted.' : 'Invoice reading: standard (AI assist is off).',
      ]

  return (
    <div ref={ref} className={`relative ${className}`} onMouseEnter={() => setOpen(true)} onMouseLeave={() => setOpen(false)}>
      <button onClick={() => setOpen(!open)} aria-expanded={open} className="inline-flex items-center gap-2 rounded-full bg-white/5 px-3 py-1 text-xs font-medium text-slate-300 ring-1 ring-inset ring-white/10 hover:bg-white/10">
        <span className={`h-2 w-2 rounded-full ${dot}`} />{text}
      </button>
      {open && (
        <div role="tooltip" className="absolute bottom-full left-0 z-40 mb-2 w-64 rounded-lg bg-white p-3 text-xs leading-relaxed text-slate-600 shadow-lg ring-1 ring-slate-200 md:bottom-full">
          <p className="mb-1 font-semibold text-slate-900">{text}</p>
          {lines.map((l) => <p key={l} className="mt-1">{l}</p>)}
        </div>
      )}
    </div>
  )
}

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

  const linkClass = ({ isActive }) =>
    `group relative flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
      isActive ? 'bg-indigo-500/15 text-white' : 'text-slate-400 hover:bg-white/5 hover:text-slate-100'
    }`

  return (
    <div className="flex min-h-screen flex-col md:flex-row">
      {/* desktop sidebar */}
      <aside className="hidden w-64 shrink-0 flex-col border-r border-white/5 bg-slate-950 md:flex">
        <div className="flex items-center gap-3 px-5 py-5">
          <LogoMark />
          <div className="leading-tight">
            <div className="text-sm font-semibold text-white">Invoice Audit</div>
            <div className="text-xs text-slate-500">Rules check. People decide.</div>
          </div>
        </div>
        <nav className="flex-1 space-y-1 px-3 pt-2" aria-label="Main">
          {NAV.map(([to, text, icon]) => (
            <NavLink key={to} to={to} end={to === '/'} className={linkClass}>
              {({ isActive }) => (
                <>
                  {isActive && <span className="absolute left-0 top-1.5 h-6 w-1 rounded-r bg-indigo-400" />}
                  <Icon name={icon} className={`h-5 w-5 ${isActive ? 'text-indigo-300' : 'text-slate-500 group-hover:text-slate-300'}`} />
                  <span className="flex-1">{text}</span>
                  {to === '/inbox' && queue > 0 && <span className="num rounded-full bg-indigo-500 px-2 py-0.5 text-[11px] font-semibold text-white">{queue}</span>}
                </>
              )}
            </NavLink>
          ))}
        </nav>
        <div className="space-y-3 border-t border-white/5 p-4">
          <StatusPill health={health} />
          <div>
            <label htmlFor="reviewer" className="text-xs text-slate-500">Reviewing as</label>
            <input
              id="reviewer" value={reviewer} placeholder="Your name" title="Recorded in the audit trail. This app has no login."
              onChange={(e) => { setName(e.target.value); setReviewer(e.target.value) }}
              className="mt-1 w-full rounded-md border border-white/10 bg-white/5 px-2.5 py-1.5 text-sm text-white placeholder-slate-600 focus:border-indigo-400 focus:outline-none"
            />
          </div>
        </div>
      </aside>

      {/* mobile header */}
      <header className="bg-slate-950 md:hidden">
        <div className="flex items-center justify-between px-4 py-3">
          <div className="flex items-center gap-2"><LogoMark className="h-7 w-7" /><span className="text-sm font-semibold text-white">Invoice Audit</span></div>
          <StatusPill health={health} className="[&>div]:left-auto [&>div]:right-0 [&>div]:top-full [&>div]:bottom-auto [&>div]:mt-2 [&>div]:mb-0" />
        </div>
        <nav className="flex gap-1 overflow-x-auto px-2 pb-2" aria-label="Main">
          {NAV.map(([to, text, icon]) => (
            <NavLink key={to} to={to} end={to === '/'} className={({ isActive }) => `flex shrink-0 items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium ${isActive ? 'bg-indigo-500/20 text-white' : 'text-slate-400'}`}>
              <Icon name={icon} className="h-4 w-4" />{text.split(' ')[0] === 'Upload' ? 'Upload' : text.replace(' intelligence', '').replace(' & evaluation', '')}
              {to === '/inbox' && queue > 0 && <span className="num rounded-full bg-indigo-500 px-1.5 text-[10px] text-white">{queue}</span>}
            </NavLink>
          ))}
        </nav>
      </header>

      <div className="min-w-0 flex-1">
        {health?.offline && (
          <div role="alert" className="bg-red-600 px-4 py-2 text-center text-sm text-white">Can't reach the server. Start the backend, then refresh.</div>
        )}
        <main className="mx-auto max-w-6xl px-4 py-6 md:px-8 md:py-8"><Outlet /></main>
      </div>
    </div>
  )
}
