import { RefreshCw, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api } from '../api'
import DataState from '../components/DataState'
import { Badge, Card, PageHeader, Table, type Tone } from '../components/ui'
import { config } from '../config'
import { useApi } from '../useApi'

interface Trade {
  id: number; symbol: string; setup: string; type: string; status: string; signal_date: string; entry_date: string | null; entry: number | null; stop: number | null
  target: number | null; shares: number | null; exit_date: string | null; exit: number | null; reason: string | null; days: number | null; r: number | null; pnl: number | null
  last?: number | null; unrealized_r?: number | null; unrealized_pnl?: number | null; to_stop_pct?: number | null; to_target_pct?: number | null
}
interface Summary { n: number; win_rate?: number; avg_r?: number; profit_factor?: number | null; pnl?: number; target_pct?: number; stop_pct?: number; time_pct?: number; avg_days?: number }
interface Data {
  pending: Trade[]; open: Trade[]; closed: Trade[]; summary: Summary; equity: { date: string; r: number; pnl: number }[]
  rules: { stop_atr: number; reward_risk: number; max_hold_days: number; charges_pct: number; capital: number; risk_pct: number }
}

const day = (d: string | null) => (d ? new Date(d).toLocaleDateString('en-IN', { day: '2-digit', month: 'short' }) : '–')
const inr = (x: number | null | undefined) => (x == null ? '–' : `${x < 0 ? '−' : ''}₹${Math.abs(Math.round(x)).toLocaleString('en-IN')}`)
const rr = (x: number | null | undefined) => (x == null ? '–' : `${x > 0 ? '+' : ''}${x.toFixed(2)}R`)
const colour = (x: number | null | undefined) => (x == null || x === 0 ? '' : x > 0 ? 'text-up' : 'text-down')
const reasonTone: Record<string, Tone> = { target: 'green', stop: 'red', time: 'amber', skipped: 'slate' }
const reasonText: Record<string, string> = { target: 'Target', stop: 'Stop', time: '20 days', skipped: 'Too big' }

function Tile({ label, value, sub, cls = '' }: { label: string; value: string; sub?: string; cls?: string }) {
  return (
    <div className="rounded-xl bg-slate-50/70 p-3 ring-1 ring-slate-200/70">
      <div className="truncate text-[10px] font-medium uppercase tracking-wide text-slate-500 sm:text-[11px]">{label}</div>
      <div className={`num text-xl font-bold text-navy sm:text-2xl ${cls}`}>{value}</div>
      {sub && <div className="text-[11px] text-slate-500">{sub}</div>}
    </div>
  )
}

export default function PaperTrading() {
  const { data, error, loading, reload } = useApi<Data>(config.useMock ? null : '/paper')
  const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false)

  async function refresh() {
    setBusy(true); setMsg(null)
    try { await api('/paper/refresh', { method: 'POST' }); reload() } catch (e) { setMsg((e as Error).message) }
    setBusy(false)
  }
  async function remove(t: Trade) {
    if (!confirm(t.status === 'pending' ? `Cancel the waiting ${t.symbol} trade?` : `Delete this ${t.symbol} paper trade from your record?`)) return
    try { await api(`/paper/${t.id}`, { method: 'DELETE' }); reload() } catch (e) { setMsg((e as Error).message) }
  }
  const del = (t: Trade) => <button onClick={() => remove(t)} aria-label={`Delete ${t.symbol}`} className="rounded p-1 text-slate-400 hover:bg-red-50 hover:text-down"><Trash2 size={14} /></button>

  if (config.useMock) return (<><PageHeader title="Paper trading" /><Card><p className="text-sm text-slate-600">Paper trading works with live data only. Turn off sample mode to use it.</p></Card></>)

  const s = data?.summary
  return (
    <>
      <PageHeader title="Paper trading" sub="Practice trades the app follows for you. No real money. Entry at the next day's open, then stop, target or a 20-day limit."
        right={<button onClick={refresh} disabled={busy} className="flex items-center gap-1.5 rounded-md border border-slate-300 px-3 py-2 text-sm transition hover:border-brand hover:text-brand active:scale-95 disabled:opacity-60"><RefreshCw size={14} className={busy ? 'animate-spin' : ''} />Update now</button>} />
      {msg && <div role="alert" className="mb-4 rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">{msg}</div>}
      <DataState loading={loading && !data} error={error} onRetry={reload}>
        {data && s && (
          <>
            {data.pending.length + data.open.length + data.closed.length === 0 && (
              <Card className="mb-6"><p className="text-sm text-slate-600">No paper trades yet. Open <Link to="/" className="font-medium text-brand underline">Today’s opportunities</Link> and press <b>Paper trade</b> on a stock. The app will enter it at tomorrow’s open and follow it to the stop, the target or 20 days. This builds a record on real, future prices, which no back-test can give.</p></Card>
            )}
            <div className="mb-6 grid grid-cols-2 gap-3 sm:grid-cols-5">
              <Tile label="Closed trades" value={String(s.n)} sub={`${data.open.length} open · ${data.pending.length} waiting`} />
              <Tile label="Win rate" value={s.win_rate == null ? '–' : `${Math.round(s.win_rate * 100)}%`} />
              <Tile label="Average per trade" value={rr(s.avg_r)} cls={colour(s.avg_r)} sub="back-test: about +0.03R" />
              <Tile label="Profit factor" value={s.profit_factor == null ? '–' : String(s.profit_factor)} sub="above 1 = wins beat losses" />
              <Tile label="Profit / loss" value={inr(s.pnl)} cls={colour(s.pnl)} sub={`capital ${inr(data.rules.capital)}`} />
            </div>
            {s.n > 0 && s.n < 30 && <p className="-mt-3 mb-6 text-xs text-slate-500">Only {s.n} closed trade{s.n === 1 ? '' : 's'} so far. Fewer than about 30 trades is too few to tell skill from luck.</p>}

            {data.equity.length > 1 && (
              <Card title="Results over time (cumulative R)" className="mb-6">
                <div className="h-56"><ResponsiveContainer><LineChart data={data.equity} margin={{ left: 0, right: 8, top: 8, bottom: 0 }}>
                  <CartesianGrid stroke="var(--color-slate-200)" strokeDasharray="3 3" /><XAxis dataKey="date" tick={{ fontSize: 11 }} tickFormatter={day} /><YAxis width={36} tick={{ fontSize: 11 }} />
                  <ReferenceLine y={0} stroke="var(--color-slate-400)" /><Tooltip formatter={(v) => [`${v}R`, 'Cumulative']} labelFormatter={(l) => day(String(l))} />
                  <Line type="monotone" dataKey="r" stroke="#1d6fe8" strokeWidth={2} dot={false} /></LineChart></ResponsiveContainer></div>
              </Card>
            )}

            <Card title={`Open trades (${data.open.length})`} className="mb-6">
              {data.open.length === 0 ? <p className="text-sm text-slate-500">None open.</p> : (
                <Table head={['Stock', 'Setup', 'Entered', 'Entry', 'Now', 'Stop', 'Target', 'Result', '']}>
                  {data.open.map((t) => (
                    <tr key={t.id}><td className="px-3 py-2 font-semibold"><Link to={`/stock/${t.symbol}`} className="text-navy hover:text-brand">{t.symbol}</Link></td>
                      <td className="px-3 py-2 text-xs">{t.setup}</td><td className="num px-3 py-2">{day(t.entry_date)}</td><td className="num px-3 py-2">{t.entry}</td>
                      <td className="num px-3 py-2">{t.last ?? '–'}</td><td className="num px-3 py-2">{t.stop}<div className="text-[10px] text-slate-500">{t.to_stop_pct != null ? `${t.to_stop_pct}% away` : ''}</div></td>
                      <td className="num px-3 py-2">{t.target}<div className="text-[10px] text-slate-500">{t.to_target_pct != null ? `${t.to_target_pct}% away` : ''}</div></td>
                      <td className={`num px-3 py-2 font-medium ${colour(t.unrealized_r)}`}>{rr(t.unrealized_r)}<div className="text-[10px]">{inr(t.unrealized_pnl)}</div></td><td className="px-3 py-2">{del(t)}</td></tr>))}
                </Table>
              )}
            </Card>

            {data.pending.length > 0 && (
              <Card title={`Waiting for the next open (${data.pending.length})`} className="mb-6">
                <ul className="divide-y divide-slate-200/60 text-sm">
                  {data.pending.map((t) => (
                    <li key={t.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
                      <span><Link to={`/stock/${t.symbol}`} className="font-bold text-navy hover:text-brand">{t.symbol}</Link><span className="ml-2 text-xs text-slate-500">{t.setup} · idea from the {day(t.signal_date)} close</span></span>
                      <span className="flex items-center gap-2 text-xs text-slate-500">Enters at the next day’s open {del(t)}</span>
                    </li>))}
                </ul>
              </Card>
            )}

            <Card title={`Closed trades (${data.closed.length})`}>
              {data.closed.length === 0 ? <p className="text-sm text-slate-500">Nothing closed yet.</p> : (
                <Table head={['Closed', 'Stock', 'Setup', 'Entry', 'Exit', 'Why', 'Days', 'Result', '']}>
                  {data.closed.map((t) => (
                    <tr key={t.id}><td className="num px-3 py-2">{day(t.exit_date)}</td><td className="px-3 py-2 font-semibold"><Link to={`/stock/${t.symbol}`} className="text-navy hover:text-brand">{t.symbol}</Link></td>
                      <td className="px-3 py-2 text-xs">{t.setup}</td><td className="num px-3 py-2">{t.entry}</td><td className="num px-3 py-2">{t.exit ?? '–'}</td>
                      <td className="px-3 py-2"><Badge tone={reasonTone[t.reason ?? ''] ?? 'slate'}>{reasonText[t.reason ?? ''] ?? t.reason}</Badge></td><td className="num px-3 py-2">{t.days ?? '–'}</td>
                      <td className={`num px-3 py-2 font-medium ${colour(t.r)}`}>{rr(t.r)}<div className="text-[10px]">{inr(t.pnl)}</div></td><td className="px-3 py-2">{del(t)}</td></tr>))}
                </Table>
              )}
            </Card>
            <p className="mt-4 text-xs text-slate-500">Rules: stop {data.rules.stop_atr}× ATR below the entry, target {data.rules.reward_risk}R above, exit after {data.rules.max_hold_days} trading days at most, {data.rules.charges_pct}% charges, {data.rules.risk_pct}% of capital risked per trade. A day that touches both stop and target counts as a stop. R is the amount risked on a trade. Practice only, not advice.</p>
          </>
        )}
      </DataState>
    </>
  )
}
