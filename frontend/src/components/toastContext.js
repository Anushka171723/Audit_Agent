import { createContext, useContext } from 'react'

export const ToastContext = createContext({ error() {}, success() {}, info() {} })
export const useToast = () => useContext(ToastContext)
