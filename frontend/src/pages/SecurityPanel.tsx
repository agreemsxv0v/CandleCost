import { Check, Copy, Download, KeyRound, LogOut, ShieldCheck, ShieldOff } from 'lucide-react'
import { QRCodeSVG } from 'qrcode.react'
import { useState, type FormEvent, type ReactNode } from 'react'
import { api } from '../api'
import { useAuth } from '../auth'
import DataState from '../components/DataState'
import { Badge, Card } from '../components/ui'
import { useApi } from '../useApi'

interface Me { username: string; two_factor: boolean; recovery_codes_left: number; password_changed_at: string | null }
interface Event { at: string; ip: string; ok: boolean; event: string; detail: string }
interface Session { access_token: string }

const field = 'mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-sm outline-none focus:border-brand focus:ring-2 focus:ring-brand/30'
const btn = 'rounded-md bg-brand px-4 py-2 text-sm font-medium text-[#fff] transition hover:brightness-110 active:scale-95 disabled:cursor-not-allowed disabled:opacity-50'
const ghost = 'rounded-md border border-slate-300 px-3 py-2 text-sm transition hover:border-brand hover:text-brand active:scale-95 disabled:opacity-50'
const when = (iso: string) => new Date(iso).toLocaleString('en-IN', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' })

function Msg({ m }: { m: { ok: boolean; text: string } | null }) {
  return m ? <div role={m.ok ? 'status' : 'alert'} className={`mt-3 rounded-md px-3 py-2 text-sm ${m.ok ? 'bg-green-50 text-green-700' : 'bg-red-50 text-red-700'}`}>{m.text}</div> : null
}

function Codes({ codes, onDone }: { codes: string[]; onDone: () => void }) {
  const [copied, setCopied] = useState(false)
  const text = `CandleCast recovery codes\nEach works once. Keep them somewhere safe and offline.\n\n${codes.join('\n')}\n`
  function download() {
    const a = document.createElement('a')
    a.href = URL.createObjectURL(new Blob([text], { type: 'text/plain' })); a.download = 'candlecast-recovery-codes.txt'; a.click()
    URL.revokeObjectURL(a.href)
  }
  return (
    <div className="mt-4 rounded-lg border border-amber-300 bg-amber-50 p-4 text-amber-900">
      <div className="text-sm font-semibold">Save these recovery codes now. They are shown only once.</div>
      <p className="mt-1 text-xs">Each code works one time. If you forget your password, one of these resets it. Store them offline, for example printed or in a password manager.</p>
      <ul className="num mt-3 grid grid-cols-2 gap-x-6 gap-y-1 text-sm font-semibold">{codes.map((c) => <li key={c}>{c}</li>)}</ul>
      <div className="mt-3 flex flex-wrap gap-2">
        <button onClick={() => { navigator.clipboard?.writeText(text); setCopied(true) }} className={ghost + ' flex items-center gap-1.5 !border-amber-400'}>{copied ? <Check size={14} /> : <Copy size={14} />}{copied ? 'Copied' : 'Copy'}</button>
        <button onClick={download} className={ghost + ' flex items-center gap-1.5 !border-amber-400'}><Download size={14} />Download</button>
        <button onClick={onDone} className={btn}>I have saved them</button>
      </div>
    </div>
  )
}

function Section({ icon, title, right, children }: { icon: ReactNode; title: string; right?: ReactNode; children: ReactNode }) {
  return (
    <section className="border-t border-slate-200/60 py-5 first:border-t-0 first:pt-0 last:pb-0">
      <div className="mb-3 flex items-center justify-between gap-3"><h3 className="flex items-center gap-2 text-sm font-semibold text-navy">{icon}{title}</h3>{right}</div>
      {children}
    </section>
  )
}

export default function SecurityPanel() {
  const { setToken, logout } = useAuth()
  const me = useApi<Me>('/auth/me')
  const history = useApi<Event[]>('/auth/history')
  const [msg, setMsg] = useState<Record<string, { ok: boolean; text: string } | null>>({})
  const say = (k: string, ok: boolean, text: string) => setMsg((m) => ({ ...m, [k]: { ok, text } }))
  const refresh = () => { me.reload(); history.reload() }

  const [busy, setBusy] = useState('')

  // two-factor
  const [tfPass, setTfPass] = useState(''); const [setup, setSetup] = useState<{ secret: string; uri: string } | null>(null); const [tfCode, setTfCode] = useState('')
  const [codes, setCodes] = useState<string[] | null>(null); const [disabling, setDisabling] = useState(false); const [offCode, setOffCode] = useState('')
  async function startSetup(e: FormEvent) {
    e.preventDefault(); setBusy('tf')
    try { setSetup(await api('/auth/2fa/setup', { method: 'POST', body: JSON.stringify({ password: tfPass }) })); setTfPass(''); say('tf', true, '') } catch (x) { say('tf', false, (x as Error).message) }
    setBusy('')
  }
  async function enable(e: FormEvent) {
    e.preventDefault(); setBusy('tf')
    try {
      const r = await api<Session & { recovery_codes: string[] }>('/auth/2fa/enable', { method: 'POST', body: JSON.stringify({ code: tfCode }) })
      setToken(r.access_token); setCodes(r.recovery_codes); setSetup(null); setTfCode(''); say('tf', true, 'Two-factor sign-in is on.'); refresh()
    } catch (x) { say('tf', false, (x as Error).message) }
    setBusy('')
  }
  async function disable(e: FormEvent) {
    e.preventDefault(); setBusy('tf')
    try {
      const r = await api<Session>('/auth/2fa/disable', { method: 'POST', body: JSON.stringify({ password: tfPass, code: offCode }) })
      setToken(r.access_token); setDisabling(false); setTfPass(''); setOffCode(''); say('tf', true, 'Two-factor sign-in is off.'); refresh()
    } catch (x) { say('tf', false, (x as Error).message) }
    setBusy('')
  }

  // recovery codes
  const [rcPass, setRcPass] = useState(''); const [rcAsk, setRcAsk] = useState(false)
  async function newCodes(e: FormEvent) {
    e.preventDefault(); setBusy('rc')
    try { const r = await api<{ recovery_codes: string[] }>('/auth/recovery-codes', { method: 'POST', body: JSON.stringify({ password: rcPass }) }); setCodes(r.recovery_codes); setRcAsk(false); setRcPass(''); say('rc', true, ''); refresh() }
    catch (x) { say('rc', false, (x as Error).message) }
    setBusy('')
  }

  async function signOutEverywhere() {
    if (!confirm('Sign out of every device, including this one?')) return
    try { await api('/auth/logout-all', { method: 'POST' }); logout() } catch (x) { say('lo', false, (x as Error).message) }
  }

  return (
    <Card title="Security">
      <DataState loading={me.loading} error={me.error} onRetry={me.reload}>
        {me.data && (
          <div>
            <Section icon={me.data.two_factor ? <ShieldCheck size={16} className="text-up" /> : <ShieldOff size={16} />} title="Two-factor sign-in (authenticator app)"
              right={<Badge tone={me.data.two_factor ? 'green' : 'amber'}>{me.data.two_factor ? 'On' : 'Off'}</Badge>}>
              {!me.data.two_factor && !setup && (
                <form onSubmit={startSetup} className="flex flex-wrap items-end gap-3">
                  <p className="w-full text-sm text-slate-600">Adds a 6-digit code from an app such as Google Authenticator, Microsoft Authenticator or Aegis. Even if someone learns your password, they cannot sign in.</p>
                  <label className="text-sm">Your password<input type="password" value={tfPass} onChange={(e) => setTfPass(e.target.value)} autoComplete="current-password" className={field} /></label>
                  <button disabled={busy === 'tf' || !tfPass} className={btn}>Set up</button>
                </form>
              )}
              {setup && (
                <form onSubmit={enable} className="flex flex-wrap items-start gap-5">
                  <div className="rounded-lg bg-[#fff] p-3"><QRCodeSVG value={setup.uri} size={160} /></div>
                  <div className="min-w-0 flex-1 text-sm">
                    <p className="text-slate-600">1. Scan this with your authenticator app, or type the key by hand:</p>
                    <div className="num my-2 break-all rounded bg-slate-100 px-2 py-1 text-xs">{setup.secret}</div>
                    <label className="block">2. Enter the 6-digit code it shows<input value={tfCode} onChange={(e) => setTfCode(e.target.value)} inputMode="numeric" autoComplete="one-time-code" placeholder="123456" className={field + ' num max-w-48 tracking-widest'} /></label>
                    <div className="mt-3 flex gap-2"><button disabled={busy === 'tf' || tfCode.length < 6} className={btn}>Turn on</button><button type="button" onClick={() => setSetup(null)} className={ghost}>Cancel</button></div>
                  </div>
                </form>
              )}
              {me.data.two_factor && !disabling && <button onClick={() => { setDisabling(true); say('tf', true, '') }} className={ghost}>Turn off…</button>}
              {disabling && (
                <form onSubmit={disable} className="flex flex-wrap items-end gap-3">
                  <label className="text-sm">Password<input type="password" value={tfPass} onChange={(e) => setTfPass(e.target.value)} className={field} /></label>
                  <label className="text-sm">Current 6-digit code<input value={offCode} onChange={(e) => setOffCode(e.target.value)} inputMode="numeric" className={field + ' num'} /></label>
                  <button disabled={busy === 'tf' || !tfPass || !offCode} className={btn}>Turn off</button>
                  <button type="button" onClick={() => setDisabling(false)} className={ghost}>Cancel</button>
                </form>
              )}
              <Msg m={msg.tf?.text ? msg.tf : null} />
            </Section>

            <Section icon={<KeyRound size={16} />} title="Recovery codes (for a forgotten password)" right={<Badge tone={me.data.recovery_codes_left > 0 ? 'green' : 'red'}>{me.data.recovery_codes_left} left</Badge>}>
              {codes ? <Codes codes={codes} onDone={() => setCodes(null)} /> : (
                <>
                  <p className="text-sm text-slate-600">{me.data.recovery_codes_left > 0 ? 'Use one on the sign-in page under “Forgot password?”. Each works once.' : 'You have none. Without them there is no way to reset a forgotten password from the sign-in page. Make a set now.'}</p>
                  {!rcAsk ? <button onClick={() => setRcAsk(true)} className={ghost + ' mt-3'}>{me.data.recovery_codes_left > 0 ? 'Make a new set (old ones stop working)' : 'Make recovery codes'}</button> : (
                    <form onSubmit={newCodes} className="mt-3 flex flex-wrap items-end gap-3">
                      <label className="text-sm">Your password<input type="password" value={rcPass} onChange={(e) => setRcPass(e.target.value)} className={field} /></label>
                      <button disabled={busy === 'rc' || !rcPass} className={btn}>Generate</button><button type="button" onClick={() => setRcAsk(false)} className={ghost}>Cancel</button>
                    </form>
                  )}
                </>
              )}
              <Msg m={msg.rc?.text ? msg.rc : null} />
            </Section>

            <Section icon={<LogOut size={16} />} title="Devices">
              <p className="text-sm text-slate-600">Signs you out everywhere, for example if a phone is lost.</p>
              <button onClick={signOutEverywhere} className={ghost + ' mt-3'}>Sign out of all devices</button>
              <Msg m={msg.lo ?? null} />
            </Section>

            <Section icon={<ShieldCheck size={16} />} title="Recent sign-in activity">
              {history.data && history.data.length === 0 ? <p className="text-sm text-slate-500">Nothing yet.</p> : (
                <div className="max-h-64 overflow-auto"><table className="w-full text-left text-xs">
                  <thead><tr className="text-slate-500"><th className="py-1 pr-3 font-medium">When</th><th className="pr-3 font-medium">What</th><th className="pr-3 font-medium">Result</th><th className="font-medium">From</th></tr></thead>
                  <tbody>{history.data?.map((e, i) => (
                    <tr key={i} className="border-t border-slate-100"><td className="py-1.5 pr-3 whitespace-nowrap">{when(e.at)}</td><td className="pr-3">{e.event}{e.detail ? ` · ${e.detail}` : ''}</td>
                      <td className="pr-3"><Badge tone={e.ok ? 'green' : 'red'}>{e.ok ? 'ok' : 'failed'}</Badge></td><td className="num text-slate-500">{e.ip}</td></tr>
                  ))}</tbody>
                </table></div>
              )}
              <p className="mt-2 text-xs text-slate-500">If you see a sign-in you do not recognise, change your password and sign out of all devices.</p>
            </Section>
          </div>
        )}
      </DataState>
    </Card>
  )
}
