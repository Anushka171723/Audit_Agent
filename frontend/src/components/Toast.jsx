import { useCallback, useMemo, useRef, useState } from 'react'
import Icon from './Icon'
import { ToastContext } from './toastContext'

const TONE = {
  error: ['border-bad/40', 'text-bad-text', 'warning'],
  success: ['border-ok/40', 'text-ok-text', 'tick'],
  info: ['border-line', 'text-info-text', 'document'],
}

/** Small, dismissible messages in the top-right corner. Announced to screen readers. */
export function ToastProvider({ children }) {
  const [items, setItems] = useState([])
  const next = useRef(1)

  const dismiss = useCallback((id) => setItems((l) => l.filter((t) => t.id !== id)), [])
  const push = useCallback((tone, title, message) => {
    const id = next.current++
    setItems((l) => [...l.slice(-3), { id, tone, title, message }])
    setTimeout(() => dismiss(id), tone === 'error' ? 12000 : 6000)
  }, [dismiss])
  const toast = useMemo(() => ({
    error: (title, message) => push('error', title, message),
    success: (title, message) => push('success', title, message),
    info: (title, message) => push('info', title, message),
  }), [push])

  return (
    <ToastContext.Provider value={toast}>
      {children}
      <div className="pointer-events-none fixed right-4 top-4 z-[60] flex w-[min(24rem,calc(100vw-2rem))] flex-col gap-2" aria-live="polite">
        {items.map((t) => {
          const [border, text, icon] = TONE[t.tone]
          return (
            <div key={t.id} role={t.tone === 'error' ? 'alert' : 'status'} className={`pointer-events-auto flex items-start gap-3 rounded-lg border bg-card p-3 shadow-lg ${border}`}>
              <Icon name={icon} className={`mt-0.5 h-5 w-5 shrink-0 ${text}`} />
              <div className="min-w-0 flex-1">
                <p className="text-sm font-semibold text-heading">{t.title}</p>
                {t.message && <p className="mt-0.5 text-sm text-body">{t.message}</p>}
              </div>
              <button onClick={() => dismiss(t.id)} aria-label="Dismiss message" className="rounded p-1 text-muted hover:text-heading"><Icon name="x" className="h-4 w-4" /></button>
            </div>
          )
        })}
      </div>
    </ToastContext.Provider>
  )
}
