import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
import { api, TOKEN_KEY, getToken } from './api'
import { config } from './config'

export interface LoginResult { error?: string; twoFactor?: boolean }
interface Auth {
  authed: boolean; user: string
  login: (u: string, p: string, code?: string) => Promise<LoginResult>
  logout: () => void
  /** Replace the stored token (after a password change or turning two-factor on or off). */
  setToken: (token: string) => void
}
const Ctx = createContext<Auth>(null as never)
export const useAuth = () => useContext(Ctx)

const KEY = 'cc-user'

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState(() => (config.useMock || getToken() ? localStorage.getItem(KEY) ?? '' : ''))

  function logout() { localStorage.removeItem(KEY); localStorage.removeItem(TOKEN_KEY); setUser('') }
  // Any 401 from the API (expired or invalid token) signs you out.
  useEffect(() => {
    window.addEventListener('cc-unauthorized', logout)
    return () => window.removeEventListener('cc-unauthorized', logout)
  }, [])

  async function login(u: string, p: string, code?: string): Promise<LoginResult> {
    if (!u.trim() || !p) return { error: 'Enter your username and password.' }
    if (config.useMock) { // sample mode: any username + a password of 4+ characters
      await new Promise((r) => setTimeout(r, 400))
      if (p.length < 4) return { error: 'Incorrect username or password.' }
      localStorage.setItem(KEY, u.trim()); setUser(u.trim())
      return {}
    }
    try {
      const r = await api<{ access_token?: string; username?: string; two_factor_required?: boolean }>('/auth/login', { method: 'POST', body: JSON.stringify({ username: u.trim(), password: p, code: code || undefined }) })
      if (r.two_factor_required) return { twoFactor: true }
      localStorage.setItem(TOKEN_KEY, r.access_token!); localStorage.setItem(KEY, r.username!); setUser(r.username!)
      return {}
    } catch (e) {
      return { error: (e as Error).message }
    }
  }
  const setToken = (t: string) => localStorage.setItem(TOKEN_KEY, t)

  return <Ctx.Provider value={{ authed: !!user, user, login, logout, setToken }}>{children}</Ctx.Provider>
}
