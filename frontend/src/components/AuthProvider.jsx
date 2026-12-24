import { useCallback, useEffect, useMemo, useState } from 'react'
import { Navigate, Outlet, useLocation } from 'react-router-dom'
import { api } from '../api'
import { AuthContext, useAuth } from './authContext'
import { Spinner } from './ui'

export default function AuthProvider({ children }) {
  const [user, setUser] = useState(undefined)

  useEffect(() => {
    api.me().then(setUser).catch(() => setUser(null))
    const expired = () => setUser(null)
    window.addEventListener('auth:expired', expired)
    return () => window.removeEventListener('auth:expired', expired)
  }, [])

  const login = useCallback(async (email, password) => setUser(await api.login(email, password)), [])
  const register = useCallback(async (name, email, password) => setUser(await api.register(name, email, password)), [])
  const logout = useCallback(async () => {
    try { await api.logout() } finally { setUser(null) }
  }, [])
  const value = useMemo(() => ({ user, login, register, logout }), [user, login, register, logout])
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

/** Wrapper route: only logged-in people get through; everyone else lands on the login page. */
export function RequireAuth() {
  const { user } = useAuth()
  const location = useLocation()
  if (user === undefined) return <div className="flex min-h-screen items-center justify-center"><Spinner text="Checking your session…" /></div>
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />
  return <Outlet />
}

/** Login and register pages: someone who is already logged in goes straight to the dashboard. */
export function GuestOnly() {
  const { user } = useAuth()
  if (user === undefined) return <div className="flex min-h-screen items-center justify-center"><Spinner text="Checking your session…" /></div>
  if (user) return <Navigate to="/" replace />
  return <Outlet />
}
