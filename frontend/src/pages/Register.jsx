import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import AuthShell from '../components/AuthShell'
import { Field, PasswordField } from '../components/AuthField'
import { useAuth } from '../components/authContext'
import { Button, ErrorBox } from '../components/ui'
import { friendlyError } from '../errors'

export default function Register() {
  const { register } = useAuth()
  const navigate = useNavigate()
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const submit = async (e) => {
    e.preventDefault()
    setBusy(true); setError('')
    try {
      await register(name, email, password)
      navigate('/', { replace: true })
    } catch (err) {
      setError(friendlyError(err, 'create your account'))
    } finally { setBusy(false) }
  }

  return (
    <AuthShell title="Create your account" subtitle="Your name is recorded in the audit trail next to every decision you make."
      footer={<>Already have an account? <Link to="/login" className="font-semibold text-accent-text hover:text-accent-hover">Log in</Link></>}>
      <form onSubmit={submit} className="space-y-5">
        <Field id="name" label="Name" type="text" autoComplete="name" required maxLength={80} value={name} onChange={(e) => setName(e.target.value)} />
        <Field id="email" label="Email" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
        <PasswordField id="password" label="Password" autoComplete="new-password" hint="At least 8 characters." value={password} onChange={(e) => setPassword(e.target.value)} />
        <ErrorBox message={error} />
        <Button type="submit" variant="primary" className="w-full !py-3 text-base" disabled={busy}>{busy ? 'Creating account…' : 'Create account'}</Button>
      </form>
    </AuthShell>
  )
}
