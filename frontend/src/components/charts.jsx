import { num } from '../format'
import Icon from './Icon'

/** Donut built from SVG arcs. segments: [{ label, value, color }]. Children render in the centre. */
export function Donut({ segments, size = 168, thickness = 20, children, ariaLabel }) {
  const total = segments.reduce((a, s) => a + s.value, 0)
  const r = (size - thickness) / 2
  const C = 2 * Math.PI * r
  const live = segments.filter((s) => s.value > 0)
  const gap = live.length > 1 ? 3 : 0
  return (
    <div className="relative shrink-0" style={{ width: size, height: size }}>
      <svg viewBox={`0 0 ${size} ${size}`} width={size} height={size} role="img" aria-label={ariaLabel} className="-rotate-90">
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="var(--c-line)" strokeWidth={thickness} opacity={total ? 0.35 : 1} />
        {total > 0 && live.map((s, idx) => {
          const len = (s.value / total) * C
          const offset = live.slice(0, idx).reduce((a, x) => a + (x.value / total) * C, 0)
          const el = (
            <circle
              key={s.label} cx={size / 2} cy={size / 2} r={r} fill="none" stroke={s.color} strokeWidth={thickness}
              strokeDasharray={`${Math.max(len - gap, 0.5)} ${C - Math.max(len - gap, 0.5)}`} strokeDashoffset={-offset}
              className="transition-opacity hover:opacity-80"
            >
              <title>{`${s.label}: ${num(s.value)} (${Math.round((s.value / total) * 100)}%)`}</title>
            </circle>
          )
          return el
        })}
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center text-center">{children}</div>
    </div>
  )
}

/** Horizontal bars. rows: [{ label, value, display, color, hint }] */
export function BarList({ rows, max }) {
  const top = max ?? Math.max(...rows.map((r) => r.value), 1)
  return (
    <ul className="space-y-3">
      {rows.map((r) => (
        <li key={r.label} className="grid grid-cols-[1fr_auto] items-center gap-x-3 gap-y-1.5 text-sm sm:grid-cols-[minmax(0,13rem)_1fr_auto]" title={r.hint}>
          <span className="col-span-2 flex items-center gap-1.5 text-body sm:col-span-1 sm:truncate">{r.flag && <Icon name="warning" className="h-4 w-4 shrink-0 text-warn-text" />}<span className="sm:truncate">{r.label}</span>{r.flag && <span className="sr-only"> (has anomaly flags)</span>}</span>
          <div className="h-3 overflow-hidden rounded-full bg-subtle">
            <div className="h-full rounded-full transition-[width] duration-700" style={{ width: `${Math.max((r.value / top) * 100, r.value > 0 ? 2 : 0)}%`, background: r.color }} />
          </div>
          <span className="num min-w-[5.5rem] text-right font-medium text-heading">{r.display}</span>
        </li>
      ))}
    </ul>
  )
}

export function ProgressBar({ value, total, color = 'var(--c-chart-1)', label }) {
  const pct = total ? Math.round((value / total) * 100) : 0
  return (
    <div role="progressbar" aria-valuemin={0} aria-valuemax={total} aria-valuenow={value} aria-label={label} className="h-2 overflow-hidden rounded-full bg-subtle">
      <div className="h-full rounded-full transition-[width] duration-700" style={{ width: `${pct}%`, background: color }} />
    </div>
  )
}
