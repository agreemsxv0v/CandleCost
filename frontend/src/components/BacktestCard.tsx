import { Play } from 'lucide-react'
import { useEffect, useState } from 'react'
import { api } from '../api'
import { useApi } from '../useApi'
import { Badge, Card, Table } from './ui'

interface S { n: number; win_rate?: number; avg_r?: number; median_r?: number; profit_factor?: number | null; target_pct?: number; stop_pct?: number; time_pct?: number; avg_days?: number }
interface Result {
  verdict: string; ran_at?: string; caveat: string
  rules: { stop_atr: number; reward_risk: number; max_hold_days: number; charges_pct: number; entry: string }
  span: { from: string | null; to: string | null; stocks: number }
  setups: S; by_type: Record<string, S>; by_year: Record<string, S>; first_half: S; second_half: S; benchmarks: Record<string, S>
}
interface Data { running: boolean; error: string | null; result: Result | null }

const pct = (x?: number) => (x == null ? '–' : `${(x * 100).toFixed(0)}%`)
const r2 = (x?: number) => (x == null ? '–' : `${x > 0 ? '+' : ''}${x.toFixed(2)}R`)
const tone = (v: string) => (v.startsWith('The setups beat') ? 'green' : v.startsWith('Slightly') ? 'amber' : 'red')

export default function BacktestCard() {
  const { data, error, reload } = useApi<Data>('/backtest/setups')
  const [starting, setStarting] = useState(false); const [msg, setMsg] = useState<string | null>(null)

  useEffect(() => {
    if (!data?.running) return
    const id = setInterval(reload, 4000)
    return () => clearInterval(id)
  }, [data?.running, reload])

  async function run() {
    setStarting(true); setMsg(null)
    try { await api('/backtest/setups/run', { method: 'POST' }); reload() } catch (e) { setMsg((e as Error).message) }
    setStarting(false)
  }
  const busy = starting || !!data?.running
  const res = data?.result
  const rows: [string, S | undefined][] = res ? [['All buy setups', res.setups], ['  Pullback', res.by_type.Pullback], ['  Breakout', res.by_type.Breakout], ...Object.entries(res.benchmarks)] : []

  return (
    <Card title="How have these setups done in the past?" className="mt-6"
      right={<button onClick={run} disabled={busy} className="flex items-center gap-1.5 rounded-md border border-slate-300 px-2.5 py-1.5 text-xs transition hover:border-brand hover:text-brand active:scale-95 disabled:opacity-60"><Play size={12} />{busy ? 'Running…' : res ? 'Run again' : 'Run the back-test'}</button>}>
      {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
      {msg && <p role="alert" className="text-sm text-red-700">{msg}</p>}
      {data?.error && <p role="alert" className="text-sm text-red-700">Last run failed: {data.error}</p>}
      {!res && !busy && <p className="text-sm text-slate-600">Not run yet. It replays the setup rules over the stored history of your stocks and takes about a minute and a half.</p>}
      {!res && busy && <p className="text-sm text-slate-600">Running… this takes about a minute and a half.</p>}
      {res && (
        <div>
          <div className="flex flex-wrap items-center gap-2"><Badge tone={tone(res.verdict)}>Verdict</Badge><span className="text-sm font-medium text-navy">{res.verdict}</span></div>
          <p className="mt-2 text-xs text-slate-500">
            {res.setups.n} trades on {res.span.stocks} stocks, {res.span.from} to {res.span.to}. Entry at {res.rules.entry}, stop {res.rules.stop_atr}× ATR below, target {res.rules.reward_risk}R above,
            exit after {res.rules.max_hold_days} days at most, {res.rules.charges_pct}% charges included. Results are in R: 1R is the amount you risk on a trade, so +2R is a trade that made twice its risk.
          </p>
          <div className="mt-3">
            <Table head={['', 'Trades', 'Win rate', 'Average', 'Profit factor']}>
              {rows.map(([name, s]) => (
                <tr key={name}><td className="whitespace-pre px-3 py-2 font-medium">{name}</td><td className="num px-3 py-2">{s?.n ?? 0}</td>
                  <td className="num px-3 py-2">{pct(s?.win_rate)}</td><td className="num px-3 py-2">{r2(s?.avg_r)}</td><td className="num px-3 py-2">{s?.profit_factor ?? '–'}</td></tr>))}
            </Table>
          </div>
          <div className="mt-3 flex flex-wrap gap-2 text-xs">
            {Object.entries(res.by_year).map(([y, s]) => <Badge key={y} tone={(s.avg_r ?? 0) > 0.05 ? 'green' : (s.avg_r ?? 0) < -0.05 ? 'red' : 'slate'}>{y}: {r2(s.avg_r)} ({s.n})</Badge>)}
          </div>
          <p className="mt-3 text-xs text-slate-500">{res.caveat} Most trades lose small and a few win big, so the average is what counts. Past results do not promise future ones. Last run {res.ran_at ? new Date(res.ran_at).toLocaleString('en-IN', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' }) : ''}.</p>
        </div>
      )}
    </Card>
  )
}
