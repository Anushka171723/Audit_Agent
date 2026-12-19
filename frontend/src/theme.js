import { useCallback, useEffect, useState } from 'react'

const KEY = 'theme'

/** Light is the default. The saved choice lives in localStorage; index.html applies it before first paint. */
export const savedTheme = () => (localStorage.getItem(KEY) === 'dark' ? 'dark' : 'light')

export function useTheme() {
  const [theme, setTheme] = useState(savedTheme)
  useEffect(() => {
    document.documentElement.classList.toggle('dark', theme === 'dark')
    localStorage.setItem(KEY, theme)
  }, [theme])
  const toggle = useCallback(() => setTheme((t) => (t === 'dark' ? 'light' : 'dark')), [])
  return [theme, toggle]
}
