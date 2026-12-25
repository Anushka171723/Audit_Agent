import { label, ruleName } from '../format'
import { Link } from 'react-router-dom'
import Icon from './Icon'

const STATUS = {
  passed: 'bg-ok-soft text-ok-text ring-ok/30',
  warning: 'bg-warn-soft text-warn-text ring-warn/30',
  failed: 'bg-bad-soft text-bad-text ring-bad/30',
}
// Review states are neutral on purpose: green/amber/red are reserved for the audit status.
const REVIEW = {
  auto_passed: 'bg-card text-muted ring-line',
  awaiting_review: 'bg-info-soft text-info-text ring-info/30',
  correction_requested: 'bg-card text-body ring-line',
  approved: 'bg-subtle text-body ring-line',
  rejected: 'bg-subtle text-body ring-line',
  superseded: 'bg-subtle text-muted ring-line',
}
const REVIEW_TEXT = {
  auto_passed: 'No review needed',
  awaiting_review: 'Needs review',
  correction_requested: 'Correction requested',
  approved: 'Approved',
  rejected: 'Rejected',
  superseded: 'Superseded',
}
const chip = 'inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset whitespace-nowrap'

export const StatusBadge = ({ status }) => (
  <span className={`${chip} ${STATUS[status] || 'bg-subtle text-body ring-line'}`}>{label(status)}</span>
)
export const ReviewBadge = ({ status }) => (
  <span className={`${chip} ${REVIEW[status] || 'bg-subtle text-body ring-line'}`}>{REVIEW_TEXT[status] || label(status)}</span>
)
export const SampleTag = () => (
  <span className={`${chip} bg-card text-muted ring-line`} title="Synthetic sample data, not a real invoice">Sample</span>
)
/** Plain-language rule name. The technical code is only in the tooltip. */
export const RuleChip = ({ rule }) => (
  <span title={`Rule: ${rule}`} className="inline-flex items-center rounded-full bg-subtle px-2.5 py-0.5 text-xs font-medium text-body ring-1 ring-inset ring-line/70">{ruleName(rule)}</span>
)

export const SEVERITY = { high: 'text-bad-text', medium: 'text-warn-text', low: 'text-muted' }

export function Card({ title, action, children, className = '', flush = false }) {
  return (
    <section className={`min-w-0 rounded-2xl border border-line bg-card shadow-card ${className}`}>
      {(title || action) && (
        <header className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1 border-b border-line px-5 py-4 md:px-6">
          <h2 className="text-base font-semibold text-heading">{title}</h2>
          {action}
        </header>
      )}
      <div className={flush ? '' : 'p-5 md:p-6'}>{children}</div>
    </section>
  )
}

export function Button({ variant = 'secondary', className = '', ...props }) {
  const styles = {
    primary: 'bg-accent text-on-accent shadow-sm hover:-translate-y-px hover:bg-accent-hover hover:shadow-md disabled:opacity-50 disabled:hover:translate-y-0',
    secondary: 'bg-card text-body ring-1 ring-inset ring-line hover:bg-subtle hover:text-heading disabled:text-muted',
    danger: 'bg-card text-bad-text ring-1 ring-inset ring-bad/40 hover:bg-bad-soft disabled:opacity-50',
    success: 'bg-ok-text text-on-ok hover:opacity-90 disabled:opacity-50',
  }
  return (
    <button
      {...props}
      className={`inline-flex items-center justify-center gap-1.5 rounded-lg px-4 py-2 text-sm font-semibold transition-all focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent disabled:cursor-not-allowed ${styles[variant]} ${className}`}
    />
  )
}

export const Spinner = ({ text = 'Loading…' }) => (
  <div className="flex items-center gap-2 py-8 text-sm text-muted" role="status">
    <span className="h-4 w-4 animate-spin rounded-full border-2 border-line border-t-accent" />
    {text}
  </div>
)

export const ErrorBox = ({ message }) =>
  message ? (
    <div role="alert" className="rounded-xl border border-bad/30 bg-bad-soft px-4 py-3 text-sm text-bad-text">{message}</div>
  ) : null

export function Empty({ icon = 'inbox', title, children, action, compact = false }) {
  return (
    <div className={`flex flex-col items-center px-6 text-center ${compact ? 'mx-auto max-w-xs py-4' : 'py-16'}`}>
      <span className="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-accent-soft text-accent-text"><Icon name={icon} className="h-7 w-7" /></span>
      {title && <p className="text-lg font-semibold text-heading">{title}</p>}
      {children && <p className="mt-1.5 max-w-sm text-sm text-muted">{children}</p>}
      {action && <div className="mt-5">{action}</div>}
    </div>
  )
}

export function PageHeader({ title, subtitle, children }) {
  return (
    <div className="mb-8 flex flex-wrap items-end justify-between gap-4">
      <div>
        <h1 className="text-3xl font-bold tracking-tight text-heading md:text-4xl">{title}</h1>
        {subtitle && <p className="mt-2 text-base text-muted">{subtitle}</p>}
      </div>
      <div className="flex flex-wrap gap-2">{children}</div>
    </div>
  )
}

export const Th = ({ children, className = '' }) => (
  <th className={`px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider text-muted ${className}`}>{children}</th>
)
export const Td = ({ children, className = '', ...rest }) => <td {...rest} className={`px-4 py-4 align-top text-sm ${className}`}>{children}</td>

export function RiskScore({ score }) {
  const color = score >= 90 ? 'bg-ok' : score >= 70 ? 'bg-warn' : 'bg-bad'
  return (
    <div className="flex items-center gap-2" title="Risk score: 100 is clean, lower is riskier">
      <div className="h-1.5 w-14 overflow-hidden rounded-full bg-line">
        <div className={`h-full ${color}`} style={{ width: `${score}%` }} />
      </div>
      <span className="num text-xs text-body">{score}</span>
    </div>
  )
}

export function Modal({ title, onClose, children }) {
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4" role="dialog" aria-modal="true" aria-label={title}>
      <div className="w-full max-w-md rounded-2xl bg-card p-6 shadow-xl">
        <div className="mb-3 flex items-center justify-between">
          <h3 className="text-base font-semibold text-heading">{title}</h3>
          <button onClick={onClose} className="text-muted hover:text-body" aria-label="Close">✕</button>
        </div>
        {children}
      </div>
    </div>
  )
}

const TONES = {
  accent: 'bg-accent-soft text-accent-text',
  ok: 'bg-ok-soft text-ok-text',
  warn: 'bg-warn-soft text-warn-text',
  bad: 'bg-bad-soft text-bad-text',
  info: 'bg-info-soft text-info-text',
}

/** Big-number tile. Pass `to` to make it a link that lifts on hover. */
export function StatCard({ icon, label: text, value, hint, tone = 'accent', to, className = '' }) {
  const body = (
    <>
      <div className="flex items-center justify-between gap-2">
        <span className="text-sm font-medium text-muted">{text}</span>
        <span className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${TONES[tone]}`}><Icon name={icon} className="h-5 w-5" /></span>
      </div>
      <div className="num mt-4 truncate text-4xl font-bold tracking-tight text-heading">{value}</div>
      {hint && <div className="mt-1.5 text-sm text-muted">{hint}</div>}
    </>
  )
  const base = `block min-w-0 rounded-2xl border border-line bg-card p-5 shadow-card ${className}`
  return to ? <Link to={to} className={`${base} lift focus-visible:outline-2 focus-visible:outline-accent`}>{body}</Link> : <div className={base}>{body}</div>
}
