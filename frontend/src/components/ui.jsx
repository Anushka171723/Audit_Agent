import { label } from '../format'
import Icon from './Icon'

const STATUS = {
  passed: 'bg-emerald-50 text-emerald-700 ring-emerald-600/20',
  warning: 'bg-amber-50 text-amber-800 ring-amber-600/25',
  failed: 'bg-red-50 text-red-700 ring-red-600/20',
}
// Review states are neutral on purpose: green/amber/red are reserved for the audit status.
const REVIEW = {
  auto_passed: 'bg-white text-slate-500 ring-slate-300',
  awaiting_review: 'bg-indigo-50 text-indigo-700 ring-indigo-600/20',
  correction_requested: 'bg-white text-slate-700 ring-slate-400',
  approved: 'bg-slate-100 text-slate-700 ring-slate-300',
  rejected: 'bg-slate-100 text-slate-700 ring-slate-300',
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
  <span className={`${chip} ${STATUS[status] || 'bg-slate-100 text-slate-600 ring-slate-500/20'}`}>{label(status)}</span>
)
export const ReviewBadge = ({ status }) => (
  <span className={`${chip} ${REVIEW[status] || 'bg-slate-100 text-slate-600 ring-slate-500/20'}`}>{REVIEW_TEXT[status] || label(status)}</span>
)
export const SampleTag = () => (
  <span className={`${chip} bg-white text-slate-500 ring-slate-300`} title="Synthetic sample data, not a real invoice">Sample</span>
)
export const RuleChip = ({ rule }) => (
  <span className="inline-flex items-center rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[11px] text-slate-700">{rule}</span>
)

export const SEVERITY = { high: 'text-red-700', medium: 'text-amber-700', low: 'text-slate-500' }

export function Card({ title, action, children, className = '', flush = false }) {
  return (
    <section className={`rounded-xl border border-slate-200 bg-white shadow-sm ${className}`}>
      {(title || action) && (
        <header className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
          <h2 className="text-sm font-semibold text-slate-900">{title}</h2>
          {action}
        </header>
      )}
      <div className={flush ? '' : 'p-4'}>{children}</div>
    </section>
  )
}

export function Button({ variant = 'secondary', className = '', ...props }) {
  const styles = {
    primary: 'bg-indigo-600 text-white hover:bg-indigo-700 disabled:bg-indigo-300',
    secondary: 'bg-white text-slate-700 ring-1 ring-inset ring-slate-300 hover:bg-slate-50 disabled:text-slate-400',
    danger: 'bg-white text-red-700 ring-1 ring-inset ring-red-300 hover:bg-red-50 disabled:text-red-300',
    success: 'bg-emerald-600 text-white hover:bg-emerald-700 disabled:bg-emerald-300',
  }
  return (
    <button
      {...props}
      className={`inline-flex items-center justify-center gap-1.5 rounded-md px-3 py-1.5 text-sm font-medium transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600 disabled:cursor-not-allowed ${styles[variant]} ${className}`}
    />
  )
}

export const Spinner = ({ text = 'Loading…' }) => (
  <div className="flex items-center gap-2 py-8 text-sm text-slate-500" role="status">
    <span className="h-4 w-4 animate-spin rounded-full border-2 border-slate-300 border-t-indigo-600" />
    {text}
  </div>
)

export const ErrorBox = ({ message }) =>
  message ? (
    <div role="alert" className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-800">{message}</div>
  ) : null

export function Empty({ icon = 'inbox', title, children, action }) {
  return (
    <div className="flex flex-col items-center px-6 py-12 text-center">
      <span className="mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-slate-100 text-slate-400"><Icon name={icon} className="h-6 w-6" /></span>
      {title && <p className="text-sm font-semibold text-slate-800">{title}</p>}
      {children && <p className="mt-1 max-w-sm text-sm text-slate-500">{children}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  )
}

export function PageHeader({ title, subtitle, children }) {
  return (
    <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-slate-500">{subtitle}</p>}
      </div>
      <div className="flex gap-2">{children}</div>
    </div>
  )
}

export const Th = ({ children, className = '' }) => (
  <th className={`px-3 py-2 text-left text-xs font-semibold uppercase tracking-wide text-slate-500 ${className}`}>{children}</th>
)
export const Td = ({ children, className = '', ...rest }) => <td {...rest} className={`px-3 py-2.5 align-top text-sm ${className}`}>{children}</td>

export function RiskScore({ score }) {
  const color = score >= 90 ? 'bg-emerald-500' : score >= 70 ? 'bg-amber-500' : 'bg-red-500'
  return (
    <div className="flex items-center gap-2" title="Risk score: 100 is clean, lower is riskier">
      <div className="h-1.5 w-14 overflow-hidden rounded-full bg-slate-200">
        <div className={`h-full ${color}`} style={{ width: `${score}%` }} />
      </div>
      <span className="num text-xs text-slate-600">{score}</span>
    </div>
  )
}

export function Modal({ title, onClose, children }) {
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4" role="dialog" aria-modal="true" aria-label={title}>
      <div className="w-full max-w-md rounded-lg bg-white p-5 shadow-xl">
        <div className="mb-3 flex items-center justify-between">
          <h3 className="text-base font-semibold text-slate-900">{title}</h3>
          <button onClick={onClose} className="text-slate-400 hover:text-slate-600" aria-label="Close">✕</button>
        </div>
        {children}
      </div>
    </div>
  )
}
