import { createContext, useContext } from 'react'

/** user: undefined while the session is being checked, null when logged out, otherwise { id, name, email }. */
export const AuthContext = createContext({ user: null, login: async () => {}, register: async () => {}, logout: async () => {} })
export const useAuth = () => useContext(AuthContext)
