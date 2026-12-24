import { LogoMark } from './Icon'
import Icon from './Icon'
import { useTheme } from '../theme'

const TRUST = ['People stay in control', 'Every action is logged', 'Rules decide, AI only extracts']

/** Shared frame for the login and register pages: ink-to-magenta panel on large screens, a plain card on phones. */
export default function AuthShell({ title, subtitle, children, footer }) {
  const [theme, toggle] = useTheme()
  const dark = theme === 'dark'
  return (
    <div className="min-h-screen bg-bg lg:grid lg:grid-cols-[minmax(0,1.05fr)_minmax(0,1fr)]">
      <aside className="hero hidden flex-col justify-between p-12 lg:flex">
        <div className="flex items-center gap-3"><LogoMark className="h-9 w-9" /><span className="text-lg font-semibold">Invoice Audit</span></div>
        <div>
          <h2 className="max-w-md text-4xl font-bold leading-tight tracking-tight">Check every invoice. Keep people in charge.</h2>
          <p className="hero-muted mt-4 max-w-md text-lg">See in seconds what looks wrong and why.</p>
          <ul className="mt-8 space-y-3">
            {TRUST.map((t) => <li key={t} className="flex items-center gap-2.5 text-base font-medium"><Icon name="tick" className="h-4 w-4 text-[#FFB3CF]" />{t}</li>)}
          </ul>
        </div>
        <p className="hero-muted text-sm">Rules check. People decide.</p>
      </aside>
      <main className="relative flex min-h-screen flex-col items-center justify-center px-4 py-12 sm:px-8">
        <button type="button" onClick={toggle} aria-label={dark ? 'Switch to light mode' : 'Switch to dark mode'} title={dark ? 'Switch to light mode' : 'Switch to dark mode'}
          className="absolute right-4 top-4 inline-flex h-10 w-10 items-center justify-center rounded-full text-muted ring-1 ring-inset ring-line transition-colors hover:bg-subtle hover:text-heading">
          <Icon name={dark ? 'sun' : 'moon'} className="h-5 w-5" />
        </button>
        <div className="w-full max-w-md">
          <div className="mb-8 flex items-center gap-3 lg:hidden"><LogoMark className="h-9 w-9" /><span className="text-lg font-semibold text-heading">Invoice Audit</span></div>
          <h1 className="text-3xl font-bold tracking-tight text-heading">{title}</h1>
          <p className="mt-2 text-base text-muted">{subtitle}</p>
          <div className="mt-8 rounded-2xl border border-line bg-card p-6 shadow-card sm:p-8">{children}</div>
          <p className="mt-6 text-center text-sm text-muted">{footer}</p>
        </div>
      </main>
    </div>
  )
}
