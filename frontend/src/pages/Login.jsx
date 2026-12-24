import { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import AuthShell from '../components/AuthShell'
import { Field, PasswordField } from '../components/AuthField'
import { useAuth } from '../components/authContext'
import { Button, ErrorBox } from '../components/ui'
import { friendlyError } from '../errors'

export default function Login() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const submit = async (e) => {
    e.preventDefault()
    setBusy(true); setError('')
    try {
      await login(email, password)
      navigate(location.state?.from || '/', { replace: true })
    } catch (err) {
      setError(friendlyError(err, 'log you in'))
    } finally { setBusy(false) }
  }

  return (
    <AuthShell title="Welcome back" subtitle="Log in to review and audit invoices."
      footer={<>New here? <Link to="/register" className="font-semibold text-accent-text hover:text-accent-hover">Create an account</Link></>}>
      <form onSubmit={submit} className="space-y-5" noValidate={false}>
        <Field id="email" label="Email" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
        <PasswordField id="password" label="Password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />
        <ErrorBox message={error} />
        <Button type="submit" variant="primary" className="w-full !py-3 text-base" disabled={busy}>{busy ? 'Logging in…' : 'Log in'}</Button>
      </form>
    </AuthShell>
  )
}
