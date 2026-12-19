import { useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api'
import { useAuth } from '../auth'
import CCLogo from '../components/CCLogo'
import Wordmark from '../components/Wordmark'
import { config } from '../config'
import { languages, type Lang } from '../i18n'
import { usePrefs } from '../prefs'

type Mode = 'signin' | 'code' | 'recover'

export default function Login() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const { t, lang, setLang, theme, toggleTheme } = usePrefs()
  const [mode, setMode] = useState<Mode>('signin')
  const [user, setUser] = useState('')
  const [pass, setPass] = useState('')
  const [code, setCode] = useState('')
  const [recCode, setRecCode] = useState('')
  const [newPass, setNewPass] = useState('')
  const [show, setShow] = useState(false)
  const [err, setErr] = useState<string | null>(null)
  const [info, setInfo] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function submit(e: FormEvent) {
    e.preventDefault()
    setBusy(true); setErr(null); setInfo(null)
    if (mode === 'recover') {
      try {
        await api('/auth/recover', { method: 'POST', body: JSON.stringify({ username: user.trim(), recovery_code: recCode.trim(), new_password: newPass }) })
        setMode('signin'); setPass(''); setNewPass(''); setRecCode(''); setInfo('Password changed. Sign in with your new password.')
      } catch (x) { setErr((x as Error).message) }
      setBusy(false)
      return
    }
    const r = await login(user, pass, mode === 'code' ? code : undefined)
    setBusy(false)
    if (r.twoFactor) { setMode('code'); setCode(''); return }
    if (r.error) { setErr(r.error); if (mode === 'code') setCode(''); return }
    navigate('/', { replace: true })
  }
  const field = 'mt-1 w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm outline-none focus:border-brand focus:ring-2 focus:ring-brand/30'
  const subtitle = mode === 'recover' ? 'Reset your password with a recovery code' : mode === 'code' ? 'Enter the 6-digit code from your authenticator app' : 'Sign in to your research dashboard'

  return (
    <div className="flex min-h-screen flex-col items-center justify-center p-4">
      <div className="absolute right-4 top-4 flex items-center gap-2">
        <select value={lang} onChange={(e) => setLang(e.target.value as Lang)} aria-label="Language" className="glass h-8 rounded-md px-2 text-xs">
          {languages.map((l) => <option key={l.code} value={l.code}>{l.label}</option>)}
        </select>
        <button onClick={toggleTheme} aria-label="Toggle theme" className="glass flex h-8 w-8 items-center justify-center rounded-md text-slate-500 hover:text-brand">
          {theme === 'dark' ? '☀' : '☾'}
        </button>
      </div>

      <form onSubmit={submit} className="glass w-full max-w-sm rounded-2xl p-8">
        <div className="mb-6 flex flex-col items-center text-center">
          <CCLogo className="h-14 w-32" />
          <h1 className="mt-4"><Wordmark className="text-3xl" /></h1>
          <p className="text-sm text-slate-500">{t(subtitle)}</p>
        </div>

        {mode !== 'code' && (
          <label className="block text-sm font-medium text-slate-700">{t('Username')}
            <input value={user} onChange={(e) => setUser(e.target.value)} autoFocus autoComplete="username" className={field} />
          </label>
        )}
        {mode === 'signin' && (
          <label className="mt-4 block text-sm font-medium text-slate-700">{t('Password')}
            <div className="relative">
              <input type={show ? 'text' : 'password'} value={pass} onChange={(e) => setPass(e.target.value)} autoComplete="current-password" className={field + ' pr-16'} />
              <button type="button" onClick={() => setShow(!show)} className="absolute right-3 top-1/2 mt-0.5 -translate-y-1/2 text-xs text-slate-500 hover:text-brand">{show ? t('Hide') : t('Show')}</button>
            </div>
          </label>
        )}
        {mode === 'code' && (
          <label className="block text-sm font-medium text-slate-700">Code
            <input value={code} onChange={(e) => setCode(e.target.value)} autoFocus inputMode="numeric" autoComplete="one-time-code" placeholder="123456" className={field + ' num tracking-widest'} />
            <span className="mt-1 block text-xs font-normal text-slate-500">Lost your phone? Type one of your recovery codes here instead.</span>
          </label>
        )}
        {mode === 'recover' && (
          <>
            <label className="mt-4 block text-sm font-medium text-slate-700">Recovery code
              <input value={recCode} onChange={(e) => setRecCode(e.target.value)} placeholder="ABCD-EFGH-JKLM" autoComplete="off" className={field + ' num uppercase'} />
            </label>
            <label className="mt-4 block text-sm font-medium text-slate-700">New password
              <input type={show ? 'text' : 'password'} value={newPass} onChange={(e) => setNewPass(e.target.value)} autoComplete="new-password" className={field} />
              <span className="mt-1 block text-xs font-normal text-slate-500">At least 12 characters. A few random words work well.</span>
            </label>
          </>
        )}

        {info && <div role="status" className="mt-4 rounded-lg bg-green-50 px-3 py-2 text-sm text-green-700">{info}</div>}
        {err && <div role="alert" className="mt-4 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{t(err)}</div>}

        <button disabled={busy} className="mt-6 w-full rounded-lg bg-brand py-2.5 text-sm font-semibold text-[#fff] shadow-md transition hover:opacity-90 disabled:opacity-60">
          {busy ? t('Signing in…') : mode === 'recover' ? 'Reset password' : mode === 'code' ? 'Verify' : t('Sign in')}
        </button>

        <div className="mt-4 text-center text-xs">
          {mode === 'signin' && !config.useMock && <button type="button" onClick={() => { setMode('recover'); setErr(null); setInfo(null) }} className="text-slate-500 hover:text-brand">Forgot password?</button>}
          {mode !== 'signin' && <button type="button" onClick={() => { setMode('signin'); setErr(null); setInfo(null); setCode('') }} className="text-slate-500 hover:text-brand">Back to sign in</button>}
        </div>
      </form>
      <p className="mt-6 max-w-sm text-center text-xs text-slate-500">{t('Personal research tool. Predictions are experimental and often wrong. Not investment advice.')}</p>
    </div>
  )
}
