import { KeyRound, X } from 'lucide-react'
import { useEffect, useState, type FormEvent } from 'react'
import { createPortal } from 'react-dom'
import { api } from '../api'
import { useAuth } from '../auth'
import SecurityPanel from '../pages/SecurityPanel'

const field = 'mt-1 w-full rounded-md border border-slate-300 bg-transparent px-3 py-2 text-sm outline-none focus:border-brand focus:ring-2 focus:ring-brand/30'

export default function PasswordDialog({ onClose }: { onClose: () => void }) {
  const { setToken } = useAuth()
  const [cur, setCur] = useState(''); const [np, setNp] = useState(''); const [np2, setNp2] = useState('')
  const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null)

  useEffect(() => {
    const key = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose() }
    document.addEventListener('keydown', key)
    return () => document.removeEventListener('keydown', key)
  }, [onClose])

  async function submit(e: FormEvent) {
    e.preventDefault()
    if (np !== np2) return setMsg({ ok: false, text: 'The two new passwords do not match.' })
    setBusy(true); setMsg(null)
    try {
      const r = await api<{ access_token: string }>('/auth/password', { method: 'POST', body: JSON.stringify({ current_password: cur, new_password: np }) })
      setToken(r.access_token); setCur(''); setNp(''); setNp2('')
      setMsg({ ok: true, text: 'Password changed. Every other device has been signed out.' })
    } catch (x) { setMsg({ ok: false, text: (x as Error).message }) }
    setBusy(false)
  }

  return createPortal(
    <div className="fixed inset-0 z-[100] flex items-center justify-center bg-black/50 p-4" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose() }}>
      <div role="dialog" aria-modal="true" aria-label="Password and security" className="glass max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-xl p-5 shadow-2xl">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="flex items-center gap-2 text-base font-semibold text-navy"><KeyRound size={18} />Password &amp; security</h2>
          <button onClick={onClose} aria-label="Close" className="rounded p-1 text-slate-500 hover:bg-slate-100"><X size={18} /></button>
        </div>
        <form onSubmit={submit} className="space-y-3">
          <label className="block text-sm">Current password<input autoFocus type="password" value={cur} onChange={(e) => setCur(e.target.value)} autoComplete="current-password" className={field} /></label>
          <label className="block text-sm">New password<input type="password" value={np} onChange={(e) => setNp(e.target.value)} autoComplete="new-password" className={field} /></label>
          <label className="block text-sm">Repeat new password<input type="password" value={np2} onChange={(e) => setNp2(e.target.value)} autoComplete="new-password" className={field} /></label>
          <p className="text-xs text-slate-500">At least 12 characters. A few random words work well.</p>
          {msg && <div role={msg.ok ? 'status' : 'alert'} className={`rounded-md px-3 py-2 text-sm ${msg.ok ? 'bg-green-50 text-green-700' : 'bg-red-50 text-red-700'}`}>{msg.text}</div>}
          <div className="flex justify-end gap-2 pt-1">
            <button type="button" onClick={onClose} className="rounded-md border border-slate-300 px-3 py-2 text-sm hover:border-brand hover:text-brand">{msg?.ok ? 'Close' : 'Cancel'}</button>
            <button disabled={busy || !cur || !np || !np2} className="rounded-md bg-brand px-4 py-2 text-sm font-medium text-[#fff] hover:brightness-110 disabled:opacity-50">{busy ? 'Saving…' : 'Change password'}</button>
          </div>
        </form>
        <div className="mt-5"><SecurityPanel /></div>
      </div>
    </div>, document.body)
}
