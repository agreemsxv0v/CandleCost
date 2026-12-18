import { Play, RefreshCw } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api } from '../api'
import DataState from '../components/DataState'
import { Badge, Card, PageHeader, Table, type Tone } from '../components/ui'
import { useApi } from '../useApi'

interface Fund { pe: number | null; fwd_pe: number | null; roe: number | null; debt_equity: number | null; rev_growth: number | null; earn_growth: number | null; margin: number | null }
interface Row {
  symbol: string; name: string; sector: string | null; price: number; stage: number; stage_name: string; weeks_in_stage: number; candidate: boolean
  ma30: number; slope_pct: number; ret26: number | null; ret52: number | null; rs26: number | null; from_high_pct: number | null; why: string[]
  fund: Fund | null; flags: string[]; direction: string | null
}
interface Overview {
  as_of: string | null; nifty: { stage_name: string; ret26: number; ret52: number } | null; counts: Record<string, number>; candidates: number; rows: Row[]
  fundamentals_as_of: string | null; fundamentals_running: boolean; rules: { max_position_pct: number; max_sector_pct: number; tranches: number; review_drawdown_pct: number; min_holding_years: number }
}
interface Detail { symbol: string; name: string; row: Row | null; series: { date: string; close: number; ma10: number | null; ma30: number | null }[] | null; enough_history: boolean
  guide: { max_position_pct: number; max_amount: number; tranche_amount: number; tranches: number; review_price_drawdown: number | null; review_drawdown_pct: number; min_holding_years: number } }
interface S { n: number; avg_ret?: number; median_ret?: number; avg_nifty?: number; avg_excess?: number; median_excess?: number; beat_nifty_pct?: number; worst?: number; best?: number; avg_weeks?: number }
interface Result { verdict: { level: string; text: string }; ran_at?: string; caveat: string; rule: string; stocks: number; period: { first: string | null; last: string | null }
  hold_26_weeks: S; hold_while_trend_lasts: S; by_year: Record<string, S>; benchmarks: Record<string, S> }

const stageTone: Record<string, Tone> = { Advancing: 'green', Topping: 'amber', Declining: 'red', Basing: 'blue' }
const dirTone: Record<string, Tone> = { Improving: 'green', Steady: 'slate', Weakening: 'amber' }
const verdictTone: Record<string, Tone> = { edge: 'green', weak: 'amber', none: 'red', unclear: 'slate' }
const pc = (x: number | null | undefined, d = 0) => (x == null ? '–' : `${x > 0 ? '+' : ''}${x.toFixed(d)}%`)
const pts = (x: number | null | undefined) => (x == null ? '–' : `${x > 0 ? '+' : ''}${x.toFixed(1)}`)
const colour = (x: number | null | undefined) => (x == null || x === 0 ? '' : x > 0 ? 'text-up' : 'text-down')
const inr = (x: number | null | undefined) => (x == null ? '–' : `₹${Math.round(x).toLocaleString('en-IN')}`)
const day = (d: string) => new Date(d).toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: '2-digit' })

function Tile({ label, value, sub, cls = '' }: { label: string; value: string; sub?: string; cls?: string }) {
  return (
    <div className="rounded-xl bg-slate-50/70 p-3 ring-1 ring-slate-200/70">
      <div className="truncate text-[10px] font-medium uppercase tracking-wide text-slate-500 sm:text-[11px]">{label}</div>
      <div className={`num text-xl font-bold text-navy sm:text-2xl ${cls}`}>{value}</div>
      {sub && <div className="text-[11px] text-slate-500">{sub}</div>}
    </div>
  )
}

function StockPanel({ symbol }: { symbol: string }) {
  const { data, error, loading, reload } = useApi<Detail>(`/longterm/${symbol}`)
  const r = data?.row; const g = data?.guide
  return (
    <Card title={<span>{symbol} <span className="font-normal text-slate-500">· {data?.name ?? ''}</span></span>} className="mt-6" right={<Link to={`/stock/${symbol}`} className="text-xs text-brand hover:underline">Daily chart and news</Link>}>
      <DataState loading={loading && !data} error={error} onRetry={reload}>
        {data && !data.enough_history && <p className="text-sm text-slate-600">Not enough weekly history yet (about 14 months are needed to judge a stage). Nothing is guessed.</p>}
        {data && r && g && (
          <>
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone={stageTone[r.stage_name]}>{r.stage_name}</Badge><span className="text-sm text-slate-600">for {r.weeks_in_stage} week{r.weeks_in_stage === 1 ? '' : 's'}</span>
              {r.candidate && <Badge tone="green">Long-term candidate</Badge>}
              {r.direction && <Badge tone={dirTone[r.direction]}>Business: {r.direction}</Badge>}
            </div>
            {r.candidate && <ul className="mt-2 list-disc space-y-0.5 pl-5 text-xs text-slate-600">{r.why.map((w) => <li key={w}>{w}</li>)}</ul>}
            {data.series && (
              <div className="mt-4 h-60"><ResponsiveContainer><LineChart data={data.series} margin={{ left: 0, right: 8, top: 8, bottom: 0 }}>
                <CartesianGrid stroke="var(--color-slate-200)" strokeDasharray="3 3" /><XAxis dataKey="date" tick={{ fontSize: 11 }} tickFormatter={(d) => day(d)} minTickGap={40} />
                <YAxis width={48} tick={{ fontSize: 11 }} domain={['auto', 'auto']} /><Tooltip labelFormatter={(l) => `Week ending ${day(String(l))}`} />
                <Line type="monotone" dataKey="close" name="Weekly close" stroke="#1d6fe8" strokeWidth={2} dot={false} />
                <Line type="monotone" dataKey="ma10" name="10-week average" stroke="#f59e0b" strokeWidth={1.5} dot={false} />
                <Line type="monotone" dataKey="ma30" name="30-week average" stroke="#dc2626" strokeWidth={1.5} dot={false} /></LineChart></ResponsiveContainer></div>
            )}
            <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
              <Tile label="26 weeks" value={pc(r.ret26)} cls={colour(r.ret26)} sub={`${pts(r.rs26)} points vs Nifty`} />
              <Tile label="52 weeks" value={pc(r.ret52)} cls={colour(r.ret52)} />
              <Tile label="From 52-week high" value={r.from_high_pct == null ? '–' : `−${r.from_high_pct}%`} />
              <Tile label="30-week average" value={inr(r.ma30)} sub={`${r.slope_pct > 0 ? 'rising' : 'falling'} ${pc(r.slope_pct, 1)} in 4 weeks`} />
            </div>

            <h4 className="mt-5 text-sm font-semibold text-navy">The business (from Yahoo’s free summary numbers)</h4>
            {r.fund ? (
              <>
                <div className="mt-2 grid grid-cols-2 gap-3 sm:grid-cols-4">
                  <Tile label="P/E" value={r.fund.pe == null ? '–' : r.fund.pe.toFixed(1)} sub={r.fund.fwd_pe ? `forward ${r.fund.fwd_pe.toFixed(1)}` : undefined} />
                  <Tile label="Return on equity" value={r.fund.roe == null ? '–' : `${(r.fund.roe * 100).toFixed(0)}%`} />
                  <Tile label="Debt / equity" value={r.fund.debt_equity == null ? '–' : `${r.fund.debt_equity.toFixed(0)}%`} />
                  <Tile label="Earnings growth" value={r.fund.earn_growth == null ? '–' : pc(r.fund.earn_growth * 100)} cls={colour(r.fund.earn_growth)} sub={r.fund.rev_growth == null ? undefined : `sales ${pc(r.fund.rev_growth * 100)}`} />
                </div>
                {r.flags.length > 0 ? <div className="mt-2 flex flex-wrap gap-1.5">{r.flags.map((f) => <Badge key={f} tone="amber">{f}</Badge>)}</div> : <p className="mt-2 text-xs text-slate-500">No red flags in these numbers.</p>}
              </>
            ) : <p className="mt-1 text-sm text-slate-500">Business numbers have not been fetched yet. Use “Refresh business numbers” above.</p>}

            <div className="mt-5 rounded-lg bg-blue-50 p-3 text-sm text-blue-900">
              <b>If you decide to hold this for years:</b> put in at most {inr(g.max_amount)} ({g.max_position_pct}% of capital), in {g.tranches} parts of about {inr(g.tranche_amount)} over 3 to 6 months.
              Review it if a weekly close falls below the 30-week average ({inr(r.ma30)}) or the price is down {g.review_drawdown_pct}% from where you bought (from today’s price: {inr(g.review_price_drawdown)}).
              Only use money you will not need for {g.min_holding_years}+ years.
            </div>
          </>
        )}
      </DataState>
    </Card>
  )
}

function Backtest() {
  const { data, error, reload } = useApi<{ running: boolean; error: string | null; result: Result | null }>('/longterm/backtest')
  const [starting, setStarting] = useState(false); const [msg, setMsg] = useState<string | null>(null)
  useEffect(() => { if (!data?.running) return; const id = setInterval(reload, 3000); return () => clearInterval(id) }, [data?.running, reload])
  async function run() { setStarting(true); setMsg(null); try { await api('/longterm/backtest/run', { method: 'POST' }); reload() } catch (e) { setMsg((e as Error).message) } setStarting(false) }
  const busy = starting || !!data?.running; const res = data?.result
  const rows: [string, S | undefined][] = res ? [['Candidates: hold 26 weeks', res.hold_26_weeks], ['Candidates: hold while the trend lasts', res.hold_while_trend_lasts], ...Object.entries(res.benchmarks)] : []
  return (
    <Card title="Would this rule have worked in the past?" className="mt-6"
      right={<button onClick={run} disabled={busy} className="flex items-center gap-1.5 rounded-md border border-slate-300 px-2.5 py-1.5 text-xs transition hover:border-brand hover:text-brand active:scale-95 disabled:opacity-60">
        {busy ? <RefreshCw size={13} className="animate-spin" /> : <Play size={13} />}{busy ? 'Running…' : res ? 'Run again' : 'Run the back-test'}</button>}>
      {(error || msg || data?.error) && <p role="alert" className="mb-2 text-sm text-red-700">{error ?? msg ?? `Last run failed: ${data?.error}`}</p>}
      {!res && <p className="text-sm text-slate-600">{busy ? 'Running… a few seconds.' : 'Not run yet. It replays the rule over the stored history (about 7 years) and takes a few seconds.'}</p>}
      {res && (
        <div>
          <div className="flex flex-wrap items-center gap-2"><Badge tone={verdictTone[res.verdict.level]}>Verdict</Badge><span className="text-sm font-medium text-navy">{res.verdict.text}</span></div>
          <p className="mt-2 text-xs text-slate-500">{res.rule}. {res.hold_26_weeks.n} trades on {res.stocks} stocks, {res.period.first} to {res.period.last}. Entry at the next week’s open, 0.27% charges included, compared with the Nifty 50 over the same dates.</p>
          <div className="mt-3">
            <Table head={['', 'Trades', 'Average return', 'Nifty over same dates', 'Beat Nifty', 'Typical (median)']}>
              {rows.map(([name, s]) => (
                <tr key={name}><td className="px-3 py-2 font-medium">{name}</td><td className="num px-3 py-2">{s?.n ?? 0}</td><td className="num px-3 py-2">{pc(s?.avg_ret, 1)}</td>
                  <td className="num px-3 py-2">{pc(s?.avg_nifty, 1)}</td><td className="num px-3 py-2">{s?.beat_nifty_pct == null ? '–' : `${s.beat_nifty_pct}%`}</td><td className="num px-3 py-2">{pts(s?.median_excess)} pts</td></tr>))}
            </Table>
          </div>
          <div className="mt-3 flex flex-wrap gap-2 text-xs">{Object.entries(res.by_year).map(([y, s]) => <Badge key={y} tone={(s.avg_excess ?? 0) > 1 ? 'green' : (s.avg_excess ?? 0) < -1 ? 'red' : 'slate'}>{y}: {pts(s.avg_excess)} pts ({s.n})</Badge>)}</div>
          <p className="mt-3 text-xs text-slate-500">{res.caveat} “Typical” is the middle trade: if it is below zero while the average is above, a few big winners are carrying the result. Past results do not promise future ones.</p>
        </div>
      )}
    </Card>
  )
}

export default function LongTermLive() {
  const { data, error, loading, reload } = useApi<Overview>('/longterm')
  const [sel, setSel] = useState<string | null>(null)
  const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<string | null>(null)
  useEffect(() => { if (!data?.fundamentals_running) return; const id = setInterval(reload, 4000); return () => clearInterval(id) }, [data?.fundamentals_running, reload])
  async function refreshFund() { setBusy(true); setMsg(null); try { await api('/longterm/fundamentals/refresh', { method: 'POST' }); reload() } catch (e) { setMsg((e as Error).message) } setBusy(false) }
  const working = busy || !!data?.fundamentals_running
  const shown = sel ?? data?.rows[0]?.symbol ?? null

  return (
    <>
      <PageHeader title="Long-term track" sub="Weekly. Where is each stock in its multi-month cycle, and is the business behind it sound? Never a daily prediction."
        right={<button onClick={refreshFund} disabled={working} className="flex items-center gap-1.5 rounded-md border border-slate-300 px-3 py-2 text-sm transition hover:border-brand hover:text-brand active:scale-95 disabled:opacity-60"><RefreshCw size={14} className={working ? 'animate-spin' : ''} />Refresh business numbers</button>} />
      {msg && <div role="alert" className="mb-4 rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">{msg}</div>}
      <DataState loading={loading && !data} error={error} onRetry={reload}>
        {data && (
          <>
            <div className="mb-6 grid grid-cols-2 gap-3 sm:grid-cols-4">
              <Tile label="Candidates" value={String(data.candidates)} sub={`of ${data.rows.length} stocks`} cls={data.candidates ? 'text-up' : ''} />
              <Tile label="Advancing" value={String(data.counts.Advancing ?? 0)} sub={`${data.counts.Declining ?? 0} declining · ${data.counts.Topping ?? 0} topping`} />
              <Tile label="Nifty 50" value={data.nifty?.stage_name ?? '–'} sub={data.nifty ? `${pc(data.nifty.ret26, 1)} in 26 weeks` : 'index not downloaded'} />
              <Tile label="Weekly data to" value={data.as_of ? day(data.as_of) : '–'} sub={data.fundamentals_as_of ? `business numbers ${day(data.fundamentals_as_of)}` : 'business numbers not fetched'} />
            </div>

            <Card title="Stocks by weekly trend (candidates first)">
              <p className="mb-3 text-xs text-slate-500">A <b>candidate</b> is Advancing (above a rising 30-week average), ahead of the Nifty 50 over 26 weeks, within 25% of its 52-week high and up over 52 weeks. Tap a stock for the chart and the business numbers.</p>
              <Table head={['Stock', 'Trend', 'vs Nifty 26w', '52 weeks', 'From high', 'Business']}>
                {data.rows.map((r) => (
                  <tr key={r.symbol} onClick={() => setSel(r.symbol)} className={`cursor-pointer ${shown === r.symbol ? 'bg-brand/10' : ''}`}>
                    <td className="px-3 py-2 font-semibold text-navy">{r.symbol}{r.candidate && <span className="ml-1.5 text-up" title="Long-term candidate">●</span>}</td>
                    <td className="px-3 py-2"><Badge tone={stageTone[r.stage_name]}>{r.stage_name}</Badge><span className="ml-1.5 text-xs text-slate-400">{r.weeks_in_stage}w</span></td>
                    <td className={`num px-3 py-2 ${colour(r.rs26)}`}>{pts(r.rs26)}</td><td className={`num px-3 py-2 ${colour(r.ret52)}`}>{pc(r.ret52)}</td>
                    <td className="num px-3 py-2">{r.from_high_pct == null ? '–' : `−${r.from_high_pct}%`}</td>
                    <td className="px-3 py-2 text-xs">{r.direction ? <Badge tone={dirTone[r.direction]}>{r.direction}</Badge> : <span className="text-slate-400">–</span>}{r.flags.length > 0 && <span className="ml-1.5 text-amber-600" title={r.flags.join('\n')}>⚑ {r.flags.length}</span>}</td>
                  </tr>
                ))}
              </Table>
              {data.rows.length === 0 && <p className="py-6 text-center text-sm text-slate-500">No stock has enough weekly history yet.</p>}
            </Card>

            {shown && <StockPanel symbol={shown} />}
            <Backtest />

            <Card title="Long-term risk rules" className="mt-6">
              <ul className="space-y-2 text-sm text-slate-600">
                <li>At most {data.rules.max_position_pct}% of capital in one stock and {data.rules.max_sector_pct}% in one sector.</li>
                <li>Buy in {data.rules.tranches} parts over 3 to 6 months, not all at once.</li>
                <li>Only money you will not need for {data.rules.min_holding_years}+ years.</li>
                <li>Review when a weekly close is below the 30-week average, or at a {data.rules.review_drawdown_pct}% fall from your price.</li>
                <li className="rounded-lg bg-amber-50 p-3 text-amber-800">The trend is price only, and the business numbers are rough (from Yahoo’s free summary, sometimes stale or distorted by mergers). Read the company’s own results before buying. This page is a checklist, not a recommendation.</li>
              </ul>
            </Card>
          </>
        )}
      </DataState>
    </>
  )
}
