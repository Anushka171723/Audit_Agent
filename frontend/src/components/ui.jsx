import { label } from '../format'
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
}
const REVIEW_TEXT = {
  auto_passed: 'No review needed',
  awaiting_review: 'Needs review',
  correction_requested: 'Correction requested',
  approved: 'Approved',
  rejected: 'Rejected',
}
const chip = 'inline-flex items-center rounded-md px-2 py-0.5 text-xs font-medium ring-1 ring-inset whitespace-nowrap'

export const StatusBadge = ({ status }) => (
  <span className={`${chip} ${STATUS[status] || 'bg-subtle text-body ring-line'}`}>{label(status)}</span>
)
export const ReviewBadge = ({ status }) => (
  <span className={`${chip} ${REVIEW[status] || 'bg-subtle text-body ring-line'}`}>{REVIEW_TEXT[status] || label(status)}</span>
)
export const SampleTag = () => (
  <span className={`${chip} bg-card text-muted ring-line`} title="Synthetic sample data, not a real invoice">Sample</span>
)
export const RuleChip = ({ rule }) => (
  <span className="inline-flex items-center rounded bg-subtle px-1.5 py-0.5 font-mono text-[11px] text-body">{rule}</span>
)

export const SEVERITY = { high: 'text-bad-text', medium: 'text-warn-text', low: 'text-muted' }

export function Card({ title, action, children, className = '', flush = false }) {
  return (
    <section className={`rounded-xl border border-line bg-card shadow-sm ${className}`}>
      {(title || action) && (
        <header className="flex items-center justify-between border-b border-line px-4 py-3">
          <h2 className="text-sm font-semibold text-heading">{title}</h2>
          {action}
        </header>
      )}
      <div className={flush ? '' : 'p-4'}>{children}</div>
    </section>
  )
}

export function Button({ variant = 'secondary', className = '', ...props }) {
  const styles = {
    primary: 'bg-accent text-on-accent hover:bg-accent-hover disabled:opacity-50',
    secondary: 'bg-card text-body ring-1 ring-inset ring-line hover:bg-subtle disabled:text-muted',
    danger: 'bg-card text-bad-text ring-1 ring-inset ring-bad/40 hover:bg-bad-soft disabled:opacity-50',
    success: 'bg-ok-text text-white hover:opacity-90 disabled:opacity-50',
  }
  return (
    <button
      {...props}
      className={`inline-flex items-center justify-center gap-1.5 rounded-md px-3 py-1.5 text-sm font-medium transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent disabled:cursor-not-allowed ${styles[variant]} ${className}`}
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
    <div role="alert" className="rounded-md border border-bad/30 bg-bad-soft px-3 py-2 text-sm text-bad-text">{message}</div>
  ) : null

export function Empty({ icon = 'inbox', title, children, action }) {
  return (
    <div className="flex flex-col items-center px-6 py-12 text-center">
      <span className="mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-subtle text-muted"><Icon name={icon} className="h-6 w-6" /></span>
      {title && <p className="text-sm font-semibold text-heading">{title}</p>}
      {children && <p className="mt-1 max-w-sm text-sm text-muted">{children}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  )
}

export function PageHeader({ title, subtitle, children }) {
  return (
    <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-heading">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-muted">{subtitle}</p>}
      </div>
      <div className="flex gap-2">{children}</div>
    </div>
  )
}

export const Th = ({ children, className = '' }) => (
  <th className={`px-3 py-2 text-left text-xs font-semibold uppercase tracking-wide text-muted ${className}`}>{children}</th>
)
export const Td = ({ children, className = '', ...rest }) => <td {...rest} className={`px-3 py-2.5 align-top text-sm ${className}`}>{children}</td>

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
      <div className="w-full max-w-md rounded-lg bg-card p-5 shadow-xl">
        <div className="mb-3 flex items-center justify-between">
          <h3 className="text-base font-semibold text-heading">{title}</h3>
          <button onClick={onClose} className="text-muted hover:text-body" aria-label="Close">✕</button>
        </div>
        {children}
      </div>
    </div>
  )
}
