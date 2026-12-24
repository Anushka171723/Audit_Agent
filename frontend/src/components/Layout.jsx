import { useEffect, useRef, useState } from 'react'
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom'
import { api } from '../api'
import { useAuth } from './authContext'
import Icon, { LogoMark } from './Icon'
import { useTheme } from '../theme'

const NAV = [
  { to: '/', text: 'Dashboard', short: 'Dashboard', icon: 'dashboard', group: 'Overview' },
  { to: '/upload', text: 'Upload & audit', short: 'Upload', icon: 'upload', group: 'Work' },
  { to: '/inbox', text: 'Review queue', short: 'Queue', icon: 'inbox', group: 'Work' },
  { to: '/vendors', text: 'Vendor intelligence', short: 'Vendors', icon: 'vendors', group: 'Insights' },
  { to: '/history', text: 'Audit history', short: 'History', icon: 'history', group: 'Insights' },
  { to: '/reports', text: 'Reports & evaluation', short: 'Reports', icon: 'reports', group: 'Insights' },
  { to: '/chat', text: 'Ask the data', short: 'Ask', icon: 'chat', group: 'Insights' },
]

const iconBtn = 'inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-sidebar-text ring-1 ring-inset ring-white/10 transition-colors hover:bg-white/10 hover:text-white focus-visible:outline-2 focus-visible:outline-sidebar-accent'

/** Sun/moon button. Light is the default; the choice is remembered. */
function ThemeToggle({ theme, onToggle, className = '' }) {
  const dark = theme === 'dark'
  return (
    <button type="button" onClick={onToggle} aria-label={dark ? 'Switch to light mode' : 'Switch to dark mode'} title={dark ? 'Switch to light mode' : 'Switch to dark mode'} className={`${iconBtn} ${className}`}>
      <Icon name={dark ? 'sun' : 'moon'} className="h-4 w-4" />
    </button>
  )
}

/** Small status pill (just a dot when the sidebar is collapsed). Details open on hover or click, in plain language. */
function StatusPill({ health, className = '', dotOnly = false, side = 'top' }) {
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
  const dot = offline ? 'bg-bad' : 'bg-sidebar-accent'
  const lines = offline
    ? ['The app cannot reach its server.', 'Start the backend, then refresh this page.']
    : [
        health.demo_mode ? 'Your data is kept in memory and clears when the app restarts. Nothing is saved to a database.' : 'Your invoices are saved to your database.',
        health.llm_enabled ? 'Invoice reading: AI-assisted.' : 'Invoice reading: standard (AI assist is off).',
      ]
  const pos = side === 'right' ? 'left-full bottom-0 ml-3' : side === 'below' ? 'right-0 top-full mt-2' : 'bottom-full left-0 mb-2'

  return (
    <div ref={ref} className={`relative ${className}`} onMouseEnter={() => setOpen(true)} onMouseLeave={() => setOpen(false)}>
      <button onClick={() => setOpen(!open)} aria-expanded={open} aria-label={text} className={dotOnly
        ? 'inline-flex h-8 w-8 items-center justify-center rounded-full hover:bg-white/10'
        : 'inline-flex items-center gap-2 rounded-full bg-white/5 px-3 py-1 text-xs font-medium text-sidebar-text ring-1 ring-inset ring-white/10 hover:bg-white/10'}>
        <span className={`h-2 w-2 rounded-full ${dot}`} />{!dotOnly && text}
      </button>
      {open && (
        <div role="tooltip" className={`absolute z-40 w-64 rounded-lg bg-card p-3 text-xs leading-relaxed text-body shadow-lg ring-1 ring-line ${pos}`}>
          <p className="mb-1 font-semibold text-heading">{text}</p>
          {lines.map((l) => <p key={l} className="mt-1">{l}</p>)}
        </div>
      )}
    </div>
  )
}

function Avatar({ name, className = '' }) {
  const initial = (name || '').trim().charAt(0).toUpperCase()
  return (
    <span className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-sidebar-accent text-sm font-bold text-[#16131A] ${className}`} aria-hidden="true">
      {initial || <Icon name="user" className="h-4 w-4" />}
    </span>
  )
}

const BOTTOM = ['/', '/upload', '/inbox', '/vendors']
const MORE = ['/history', '/reports', '/chat']

/** Mobile bottom navigation: four main destinations and a "More" sheet for the rest, so no item is ever cut off. */
function MobileNav({ queue, user, onLogout }) {
  const [more, setMore] = useState(false)
  const { pathname } = useLocation()
  const sheet = useRef(null)
  useEffect(() => {
    if (!more) return undefined
    const onKey = (e) => e.key === 'Escape' && setMore(false)
    const onDown = (e) => { if (!sheet.current?.contains(e.target) && !e.target.closest('[data-more-button]')) setMore(false) }
    document.addEventListener('keydown', onKey); document.addEventListener('pointerdown', onDown)
    return () => { document.removeEventListener('keydown', onKey); document.removeEventListener('pointerdown', onDown) }
  }, [more])
  const item = 'relative flex min-w-0 flex-1 flex-col items-center justify-center gap-0.5 py-2 text-[11px] font-medium transition-colors'
  const moreActive = MORE.some((p) => pathname.startsWith(p))
  return (
    <nav aria-label="Main" className="fixed inset-x-0 bottom-0 z-40 border-t border-white/10 bg-sidebar pb-[env(safe-area-inset-bottom)] md:hidden">
      {more && (
        <div ref={sheet} id="more-sheet" role="menu" className="absolute bottom-full right-2 mb-2 w-60 overflow-hidden rounded-2xl bg-card p-1.5 shadow-lift ring-1 ring-line">
          {NAV.filter((n) => MORE.includes(n.to)).map(({ to, text, icon }) => (
            <NavLink key={to} to={to} role="menuitem" onClick={() => setMore(false)} className={({ isActive }) => `flex items-center gap-3 rounded-xl px-3 py-3 text-sm font-medium ${isActive ? 'bg-accent-soft text-accent-text' : 'text-heading hover:bg-subtle'}`}>
              <Icon name={icon} className="h-5 w-5" />{text}
            </NavLink>
          ))}
          <div className="mt-1 flex items-center gap-3 border-t border-line px-3 pb-2 pt-3">
            <Avatar name={user?.name} />
            <div className="min-w-0 flex-1"><div className="truncate text-sm font-semibold text-heading">{user?.name}</div><div className="truncate text-xs text-muted">{user?.email}</div></div>
          </div>
          <button type="button" role="menuitem" onClick={onLogout} className="flex w-full items-center gap-3 rounded-xl px-3 py-3 text-sm font-medium text-heading hover:bg-subtle">
            <Icon name="logout" className="h-5 w-5" />Log out
          </button>
        </div>
      )}
      <div className="flex">
        {NAV.filter((n) => BOTTOM.includes(n.to)).map(({ to, short, icon }) => (
          <NavLink key={to} to={to} end={to === '/'} onClick={() => setMore(false)} className={({ isActive }) => `${item} ${isActive ? 'text-sidebar-accent' : 'text-sidebar-text'}`}>
            {({ isActive }) => (
              <>
                {isActive && <span className="absolute inset-x-5 top-0 h-0.5 rounded-b bg-sidebar-accent" />}
                <span className="relative"><Icon name={icon} className="h-6 w-6" />
                  {to === '/inbox' && queue > 0 && <span className="num absolute -right-3 -top-1.5 min-w-[1.1rem] rounded-full bg-sidebar-accent px-1 text-center text-[10px] font-bold leading-4 text-[#16131A]" aria-label={`${queue} waiting`}>{queue}</span>}
                </span>
                {short}
              </>
            )}
          </NavLink>
        ))}
        <button type="button" data-more-button aria-expanded={more} aria-haspopup="menu" aria-controls="more-sheet" onClick={() => setMore(!more)} className={`${item} ${moreActive || more ? 'text-sidebar-accent' : 'text-sidebar-text'}`}>
          {moreActive && <span className="absolute inset-x-5 top-0 h-0.5 rounded-b bg-sidebar-accent" />}
          <Icon name="menu" className="h-6 w-6" />More
        </button>
      </div>
    </nav>
  )
}

/** Desktop "More" dropdown: holds the destinations that do not fit in the bar at tablet width. */
function TopMore({ items, pathname }) {
  const [open, setOpen] = useState(false)
  const ref = useRef(null)
  useEffect(() => {
    if (!open) return undefined
    const onKey = (e) => e.key === 'Escape' && setOpen(false)
    const onDown = (e) => ref.current && !ref.current.contains(e.target) && setOpen(false)
    document.addEventListener('keydown', onKey); document.addEventListener('pointerdown', onDown)
    return () => { document.removeEventListener('keydown', onKey); document.removeEventListener('pointerdown', onDown) }
  }, [open])
  const active = items.some((n) => pathname.startsWith(n.to))
  return (
    <div ref={ref} className="relative lg:hidden">
      <button type="button" aria-expanded={open} aria-haspopup="menu" onClick={() => setOpen(!open)} className={`${topLink(active || open)} cursor-pointer`}>
        More<Icon name="chevron" className={`h-3.5 w-3.5 transition-transform ${open ? '-rotate-90' : 'rotate-90'}`} />
      </button>
      {open && (
        <div role="menu" className="absolute right-0 top-full z-50 mt-2 w-56 rounded-xl bg-card p-1.5 shadow-lift ring-1 ring-line">
          {items.map(({ to, text, icon }) => (
            <NavLink key={to} to={to} role="menuitem" onClick={() => setOpen(false)} className={({ isActive }) => `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium ${isActive ? 'bg-accent-soft text-accent-text' : 'text-heading hover:bg-subtle'}`}>
              <Icon name={icon} className="h-4 w-4" />{text}
            </NavLink>
          ))}
        </div>
      )}
    </div>
  )
}

const topLink = (active) => `relative inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-full px-3 py-1.5 text-sm font-medium transition-colors focus-visible:outline-2 focus-visible:outline-sidebar-accent ${active ? 'bg-sidebar-accent/15 text-sidebar-accent' : 'text-sidebar-text hover:bg-white/5 hover:text-white'}`
const TOP_MORE = NAV.filter((n) => MORE.includes(n.to))

export default function Layout() {
  const [health, setHealth] = useState(null)
  const [queue, setQueue] = useState(null)
  const { user, logout } = useAuth()
  const [theme, toggleTheme] = useTheme()
  const { pathname } = useLocation()

  useEffect(() => {
    api.health().then(setHealth).catch(() => setHealth({ offline: true }))
    const load = () => api.queue({ limit: 1 }).then((q) => setQueue(q.total)).catch(() => {})
    load()
    const t = setInterval(load, 15000)
    return () => clearInterval(t)
  }, [])

  const signOut = () => logout().catch(() => {})

  return (
    <div className="flex min-h-screen flex-col">
      <a href="#main" className="sr-only z-[70] rounded-md bg-accent px-4 py-2 text-sm font-semibold text-on-accent focus:not-sr-only focus:fixed focus:left-3 focus:top-3">Skip to content</a>

      {/* desktop and tablet top bar */}
      <header className="sticky top-0 z-40 hidden border-b border-white/10 bg-sidebar md:block">
        <div className="mx-auto flex h-16 max-w-[88rem] items-center gap-3 px-4 lg:px-8">
          <Link to="/" aria-label="Go to dashboard" title="Go to dashboard" className="-ml-1 mr-1 flex shrink-0 cursor-pointer items-center gap-2.5 rounded-xl p-1 transition-colors hover:bg-white/5">
            <LogoMark className="h-8 w-8" /><span className="text-sm font-semibold text-white">Invoice Audit</span>
          </Link>
          <nav aria-label="Main" className="flex min-w-0 flex-1 items-center justify-center gap-0.5">
            {NAV.map(({ to, short, icon }) => (
              <NavLink key={to} to={to} end={to === '/'} className={({ isActive }) => `${topLink(isActive)} ${MORE.includes(to) ? 'max-lg:hidden' : ''}`}>
                <Icon name={icon} className="hidden h-4 w-4 xl:block" />{short}
                {to === '/inbox' && queue > 0 && <span className="num rounded-full bg-sidebar-accent px-1.5 text-[11px] font-bold leading-[1.1rem] text-[#16131A]" aria-label={`${queue} waiting for review`}>{queue}</span>}
              </NavLink>
            ))}
            <TopMore items={TOP_MORE} pathname={pathname} />
          </nav>
          <div className="flex shrink-0 items-center gap-2">
            <StatusPill health={health} side="below" />
            <ThemeToggle theme={theme} onToggle={toggleTheme} />
            <span className="hidden items-center gap-2 pl-1 lg:flex" title={user?.email}>
              <Avatar name={user?.name} className="h-8 w-8" />
              <span className="hidden max-w-[9rem] truncate text-sm font-medium text-white xl:block">{user?.name}</span>
            </span>
            <button type="button" onClick={signOut} aria-label="Log out" title="Log out" className="inline-flex h-8 shrink-0 cursor-pointer items-center gap-1.5 rounded-full px-2.5 text-sm font-medium text-sidebar-text ring-1 ring-inset ring-white/10 transition-colors hover:bg-white/10 hover:text-white focus-visible:outline-2 focus-visible:outline-sidebar-accent">
              <Icon name="logout" className="h-4 w-4" /><span className="hidden xl:inline">Log out</span>
            </button>
          </div>
        </div>
      </header>

      {/* mobile header: logo, Live, theme only */}
      <header className="bg-sidebar md:hidden">
        <div className="flex items-center justify-between px-4 py-3">
          <Link to="/" aria-label="Go to dashboard" title="Go to dashboard" className="-m-1 flex cursor-pointer items-center gap-2 rounded-lg p-1 hover:bg-white/5"><LogoMark className="h-7 w-7" /><span className="text-sm font-semibold text-white">Invoice Audit</span></Link>
          <div className="flex items-center gap-2">
            <ThemeToggle theme={theme} onToggle={toggleTheme} />
            <StatusPill health={health} side="below" />
          </div>
        </div>
      </header>

      <MobileNav queue={queue} user={user} onLogout={signOut} />

      <div className="min-w-0 flex-1">
        {health?.offline && (
          <div role="alert" className="bg-bad-text px-4 py-2 text-center text-sm text-white">Can't reach the server. Start the backend, then refresh.</div>
        )}
        <main id="main" tabIndex={-1} className="mx-auto max-w-[88rem] px-4 pb-28 pt-8 focus:outline-none md:px-8 md:pb-12 md:pt-10"><Outlet /></main>
      </div>
    </div>
  )
}
