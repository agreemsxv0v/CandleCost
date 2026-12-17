import { Plus, Trash2 } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api } from '../api'
import ChartTip from '../components/ChartTip'
import DataState from '../components/DataState'
import { Badge, Card, PageHeader, Stat } from '../components/ui'
import { useApi } from '../useApi'

interface Trade {
  id: number; symbol: string; entry_date: string; entry_price: number; stop: number; target: number | null; shares: number
  exit_date: string | null; exit_price: number | null; status: 'open' | 'closed'; r: number | null; pnl: number | null
  emotion: string; followed_plan: boolean; mistakes: string[]; note: string
}
interface Data {
  trades: Trade[]
  stats: { total: number; open: number; closed: number; plan_followed_pct: number | null; avg_r_followed: number | null; avg_r_broken: number | null; avg_r: number | null; win_rate: number | null; by_emotion: { emotion: string; avg_r: number; trades: number }[]; cooling_off: boolean }
}
const EMOTIONS = ['Calm', 'Confident', 'Anxious', 'FOMO', 'Greedy']
const MISTAKES = ['Chasing', 'Early entry', 'Moved stop', 'Oversized', 'Ignored rules', 'Exited early', 'Revenge trade']
const today = () => new Date().toISOString().slice(0, 10)
const fmtR = (v: number | null) => (v == null ? '–' : `${v > 0 ? '+' : ''}${v}R`)
const inr = (v: number) => '₹' + v.toLocaleString('en-IN', { maximumFractionDigits: 2 })
const field = 'mt-1 w-full rounded-md border border-slate-300 px-2 py-1.5'

function ClosePanel({ t, done }: { t: Trade; done: () => void }) {
  const [date, setDate] = useState(today())
  const [price, setPrice] = useState('')
  const [err, setErr] = useState('')
  async function submit(e: FormEvent) {
    e.preventDefault()
    try { await api(`/journal/${t.id}`, { method: 'PATCH', body: JSON.stringify({ exit_date: date, exit_price: parseFloat(price) }) }); done() } catch (x) { setErr((x as Error).message) }
  }
  return (
    <form onSubmit={submit} className="mt-2 flex flex-wrap items-end gap-2 text-xs">
      <label>Exit date<input type="date" value={date} onChange={(e) => setDate(e.target.value)} className={field} /></label>
      <label>Exit price<input type="number" step="any" inputMode="decimal" value={price} onChange={(e) => setPrice(e.target.value)} className={`num ${field}`} /></label>
      <button disabled={!(parseFloat(price) > 0)} className="rounded-md bg-brand px-3 py-1.5 font-medium text-[#fff] disabled:opacity-50">Close trade</button>
      {err && <span className="text-down">{err}</span>}
    </form>
  )
}

export default function JournalLive() {
  const { data, error, loading, reload } = useApi<Data>('/journal')
  const [show, setShow] = useState(false)
  const [closing, setClosing] = useState<number | null>(null)
  const [f, setF] = useState({ symbol: '', entry_date: today(), entry_price: '', stop: '', target: '', shares: '', emotion: 'Calm', followed_plan: true, note: '' })
  const [mist, setMist] = useState<string[]>([])
  const [msg, setMsg] = useState<string | null>(null)
  const set = (k: keyof typeof f, v: string | boolean) => setF({ ...f, [k]: v })

  async function add(e: FormEvent) {
    e.preventDefault(); setMsg(null)
    try {
      await api('/journal', { method: 'POST', body: JSON.stringify({ ...f, entry_price: +f.entry_price, stop: +f.stop, shares: +f.shares, target: f.target ? +f.target : null, mistakes: mist }) })
      setF({ ...f, symbol: '', entry_price: '', stop: '', target: '', shares: '', note: '' }); setMist([]); setShow(false); reload()
    } catch (x) { setMsg((x as Error).message) }
  }
  async function remove(t: Trade) {
    if (!confirm(`Delete the ${t.symbol} trade from ${t.entry_date}?`)) return
    try { await api(`/journal/${t.id}`, { method: 'DELETE' }); reload() } catch (x) { setMsg((x as Error).message) }
  }
  const s = data?.stats
  const valid = f.symbol.trim() && +f.entry_price > 0 && +f.stop > 0 && +f.shares > 0

  return (
    <>
      <PageHeader title="Journal & weekly review" sub="Log every trade, then see whether following your plan really paid off." right={<Badge tone="green">Live data</Badge>} />
      <DataState loading={loading} error={error} onRetry={reload}>
        {data && s && (
          <>
            {s.cooling_off && <div role="alert" className="mb-4 rounded-lg bg-amber-50 p-3 text-sm text-amber-800">Your last two closed trades were losses. Take a break before the next one and review what happened.</div>}
            <div className="mb-6 grid grid-cols-2 gap-4 lg:grid-cols-4">
              <Stat label="Plan followed" value={s.plan_followed_pct == null ? '–' : `${s.plan_followed_pct}%`} sub={`${s.closed} closed · ${s.open} open`} />
              <Stat label="Avg R (followed)" value={fmtR(s.avg_r_followed)} tone={(s.avg_r_followed ?? 0) > 0 ? 'up' : undefined} />
              <Stat label="Avg R (broken)" value={fmtR(s.avg_r_broken)} tone={(s.avg_r_broken ?? 0) < 0 ? 'down' : undefined} />
              <Stat label="Win rate" value={s.win_rate == null ? '–' : `${s.win_rate}%`} sub={s.closed ? `avg ${fmtR(s.avg_r)}` : 'close a trade to see it'} />
            </div>

            <div className="grid gap-6 lg:grid-cols-3">
              <Card title="Trade journal" className="lg:col-span-2" right={
                <button onClick={() => setShow(!show)} className="flex items-center gap-1.5 rounded-md bg-brand px-3 py-1.5 text-xs font-medium text-[#fff] hover:brightness-110 active:scale-95"><Plus size={14} />{show ? 'Cancel' : 'Log a trade'}</button>}>
                {show && (
                  <form onSubmit={add} className="mb-4 space-y-3 rounded-lg bg-slate-50 p-4 text-sm">
                    <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                      <label>Stock<input value={f.symbol} onChange={(e) => set('symbol', e.target.value)} maxLength={20} placeholder="TCS" className={`${field} uppercase`} /></label>
                      <label>Entry date<input type="date" value={f.entry_date} onChange={(e) => set('entry_date', e.target.value)} className={field} /></label>
                      <label>Entry price<input type="number" step="any" inputMode="decimal" value={f.entry_price} onChange={(e) => set('entry_price', e.target.value)} className={`num ${field}`} /></label>
                      <label>Stop<input type="number" step="any" inputMode="decimal" value={f.stop} onChange={(e) => set('stop', e.target.value)} className={`num ${field}`} /></label>
                      <label>Shares<input type="number" inputMode="numeric" value={f.shares} onChange={(e) => set('shares', e.target.value)} className={`num ${field}`} /></label>
                      <label>Target <span className="text-xs text-slate-400">(optional)</span><input type="number" step="any" inputMode="decimal" value={f.target} onChange={(e) => set('target', e.target.value)} className={`num ${field}`} /></label>
                      <label>How did you feel?<select value={f.emotion} onChange={(e) => set('emotion', e.target.value)} className={field}>{EMOTIONS.map((e) => <option key={e}>{e}</option>)}</select></label>
                      <label className="flex items-end gap-2 pb-2"><input type="checkbox" checked={f.followed_plan} onChange={(e) => set('followed_plan', e.target.checked)} />Followed my plan</label>
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {MISTAKES.map((m) => (
                        <button type="button" key={m} aria-pressed={mist.includes(m)} onClick={() => setMist(mist.includes(m) ? mist.filter((x) => x !== m) : [...mist, m])}
                          className={`rounded-full px-2.5 py-1 text-xs ring-1 ring-inset transition ${mist.includes(m) ? 'bg-red-50 text-red-700 ring-red-300' : 'text-slate-500 ring-slate-300 hover:bg-slate-100'}`}>{m}</button>
                      ))}
                    </div>
                    <label className="block">Note<textarea value={f.note} onChange={(e) => set('note', e.target.value)} maxLength={1000} rows={2} placeholder="Why did you take it? What did you learn?" className={field} /></label>
                    <button disabled={!valid} className="rounded-md bg-brand px-4 py-2 text-sm font-medium text-[#fff] disabled:cursor-not-allowed disabled:opacity-50">Save trade</button>
                  </form>
                )}
                {msg && <div role="alert" className="mb-3 rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">{msg}</div>}
                {data.trades.length === 0 ? (
                  <p className="py-6 text-center text-sm text-slate-500">No trades yet. Log your first one, including trades you only paper-traded.</p>
                ) : (
                  <div className="space-y-3">
                    {data.trades.map((t) => (
                      <div key={t.id} className="group rounded-lg border border-slate-100 p-3">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="text-xs text-slate-400">{t.entry_date}</span>
                          <Link to={`/stock/${t.symbol}`} className="font-bold text-navy hover:text-brand">{t.symbol}</Link>
                          {t.status === 'open' ? <Badge tone="blue">Open</Badge> : <Badge tone={(t.r ?? 0) >= 0 ? 'green' : 'red'}>{fmtR(t.r)}</Badge>}
                          <Badge tone="slate">{t.emotion}</Badge>
                          <Badge tone={t.followed_plan ? 'green' : 'amber'}>{t.followed_plan ? 'Followed plan' : 'Broke plan'}</Badge>
                          {t.mistakes.map((m) => <Badge key={m} tone="red">{m}</Badge>)}
                          <button onClick={() => remove(t)} aria-label="Delete trade" className="ml-auto rounded p-1 text-slate-400 hover:bg-red-50 hover:text-down"><Trash2 size={14} /></button>
                        </div>
                        <div className="num mt-1.5 text-xs text-slate-500">
                          {t.shares} × {inr(t.entry_price)} · stop {inr(t.stop)}{t.target ? ` · target ${inr(t.target)}` : ''}
                          {t.status === 'closed' && <> · exit {inr(t.exit_price!)} on {t.exit_date} · <span className={(t.pnl ?? 0) >= 0 ? 'text-up' : 'text-down'}>{(t.pnl ?? 0) >= 0 ? '+' : '−'}{inr(Math.abs(t.pnl ?? 0))}</span> before charges</>}
                        </div>
                        {t.note && <p className="mt-1.5 text-sm text-slate-600">{t.note}</p>}
                        {t.status === 'open' && (closing === t.id
                          ? <ClosePanel t={t} done={() => { setClosing(null); reload() }} />
                          : <button onClick={() => setClosing(t.id)} className="mt-2 text-xs font-medium text-brand hover:underline">Close this trade</button>)}
                      </div>
                    ))}
                  </div>
                )}
              </Card>

              <Card title="Average result by emotion (R)">
                {s.by_emotion.length === 0 ? <p className="py-6 text-center text-sm text-slate-500">Close a few trades to see how your mood affects results.</p> : (
                  <div className="h-64"><ResponsiveContainer><BarChart data={s.by_emotion}><CartesianGrid stroke="var(--color-slate-200)" /><XAxis dataKey="emotion" tick={{ fontSize: 12 }} /><YAxis tick={{ fontSize: 11 }} />
                    <Tooltip content={<ChartTip fmt={(v) => (v > 0 ? '+' : '') + v + 'R'} />} cursor={{ fill: 'rgb(29 111 232 / 0.08)' }} />
                    <Bar dataKey="avg_r" name="Avg result" radius={[4, 4, 0, 0]}>{s.by_emotion.map((e) => <Cell key={e.emotion} fill={e.avg_r >= 0 ? '#16a34a' : '#dc2626'} />)}</Bar></BarChart></ResponsiveContainer></div>
                )}
                <p className="mt-3 text-xs text-slate-500">R is profit divided by what you risked: +1R means you made what you risked. Results are before charges. Few trades means noisy averages.</p>
              </Card>
            </div>
          </>
        )}
      </DataState>
    </>
  )
}
