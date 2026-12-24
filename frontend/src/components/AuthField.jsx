import { useState } from 'react'

const input = 'mt-1.5 block w-full rounded-xl border border-line bg-card px-4 py-3 text-base text-heading placeholder:text-muted focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/40'

export function Field({ id, label, hint, ...props }) {
  return (
    <div>
      <label htmlFor={id} className="block text-sm font-semibold text-heading">{label}</label>
      <input id={id} {...props} className={input} />
      {hint && <p className="mt-1.5 text-xs text-muted">{hint}</p>}
    </div>
  )
}

export function PasswordField({ id, label, hint, autoComplete, value, onChange }) {
  const [shown, setShown] = useState(false)
  return (
    <div>
      <label htmlFor={id} className="block text-sm font-semibold text-heading">{label}</label>
      <div className="relative">
        <input id={id} type={shown ? 'text' : 'password'} autoComplete={autoComplete} value={value} onChange={onChange} required className={`${input} pr-20`} />
        <button type="button" onClick={() => setShown(!shown)} aria-pressed={shown} className="absolute right-2 top-1/2 -translate-y-1/2 rounded-lg px-3 py-1.5 text-sm font-semibold text-accent-text hover:bg-accent-soft">
          {shown ? 'Hide' : 'Show'}
        </button>
      </div>
      {hint && <p className="mt-1.5 text-xs text-muted">{hint}</p>}
    </div>
  )
}
