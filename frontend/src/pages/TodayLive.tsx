import type { IndexRow } from '../components/MarketStrip'
import BacktestCard from '../components/BacktestCard'
import { NewsChip, type NewsFlagData } from '../components/NewsFlag'
import { PatternChips, type Pattern } from '../components/PatternList'
import { ArrowUpRight, Sparkles, Target } from 'lucide-react'
import { useState } from 'react'
import { api } from '../api'
import { Link } from 'react-router-dom'
import DataState from '../components/DataState'
import { Badge, Card, PageHeader, money } from '../components/ui'
import { CountUp, Sparkline } from '../components/Visuals'
import { usePrefs } from '../prefs'
import { useApi } from '../useApi'

interface Rule { id: number; label: string; ok: boolean; detail: string }
interface Risk { entry: number; stop: number; target: number; shares: number; position_pct: number; max_loss: number; max_loss_pct: number; rr: number; charges: number; affordable: boolean }
interface Setup { type: string; label: string; candle: string | null; why: string[] }
interface Pick {
  setup?: Setup | null
  risk: Risk | null
  candles: Pattern[]
  news?: NewsFlagData | null
  symbol: string; name: string; exchange: string; currency: string; price: number; as_of: string; change_pct: number | null; spark: number[]
  vol_ratio: number | null; below_high_pct: number | null; rs: number | null; met: number; total: number; verdict: string; rules: Rule[]
}
interface TodayData {
  gate?: { blocked: boolean; reasons: string[] }
  as_of: string | null; scanned: number; unjudged: number; passes: Pick[]; watch: Pick[]; setups: Pick[]
  funnel: { label: string; value: number }[]; breadth: { above50: number | null; above200: number | null; mood: string | null }
}
type Market = 'IN' | 'US' | 'ALL'
const MARKETS: { id: Market; label: string }[] = [{ id: 'IN', label: 'India' }, { id: 'US', label: 'US' }, { id: 'ALL', label: 'All' }]
const moodTone = (m: string | null) => (m === 'Risk-on' ? 'green' : m === 'Risk-off' ? 'red' : 'amber')

function PickCard({ p, rank }: { p: Pick; rank?: number }) {
  const [paperMsg, setPaperMsg] = useState<{ ok: boolean; text: string } | null>(null)
  const [paperBusy, setPaperBusy] = useState(false)
  async function paperTrade() {
    setPaperBusy(true); setPaperMsg(null)
    try { await api('/paper', { method: 'POST', body: JSON.stringify({ symbol: p.symbol }) }); setPaperMsg({ ok: true, text: 'Added. It enters at the next day\u2019s open.' }) } catch (e) { setPaperMsg({ ok: false, text: (e as Error).message }) }
    setPaperBusy(false)
  }
  const up = (p.change_pct ?? 0) >= 0
  const missed = p.rules.filter((r) => !r.ok)
  return (
    <Card>
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            {rank != null && <span className="text-xs font-semibold text-slate-400">#{rank}</span>}
            <Link to={`/stock/${p.symbol}`} className="group flex items-center gap-1 text-lg font-bold text-navy hover:text-brand">{p.symbol}<ArrowUpRight size={15} className="opacity-0 transition group-hover:opacity-100" /></Link>
            <Badge tone={p.verdict === 'Pass' ? 'green' : 'amber'}>{p.met}/{p.total} rules</Badge>
            {p.rs != null && <Badge tone="blue">RS {p.rs}</Badge>}
          </div>
          <div className="truncate text-xs text-slate-500">{p.name} · {p.exchange}</div>
        </div>
        <div className="shrink-0 text-right">
          <div className="num text-lg font-semibold">{money(p.price, p.currency)}</div>
          <div className={`num text-xs ${up ? 'text-up' : 'text-down'}`}>{p.change_pct == null ? '–' : `${up ? '+' : ''}${p.change_pct}%`}</div>
        </div>
      </div>
      <div className="mt-3 h-14"><Sparkline data={p.spark} color={up ? '#16a34a' : '#dc2626'} width={400} height={56} fill strokeWidth={2} responsive /></div>
      <div className="mt-3 grid grid-cols-3 gap-2 rounded-lg bg-slate-50 p-3 text-center text-sm">
        <div><div className="text-xs text-slate-500">From 52-wk high</div><div className="num font-semibold text-navy">{p.below_high_pct == null ? '–' : `−${p.below_high_pct}%`}</div></div>
        <div><div className="text-xs text-slate-500">Volume vs avg</div><div className="num font-semibold text-navy">{p.vol_ratio == null ? '–' : `${p.vol_ratio}×`}</div></div>
        <div><div className="text-xs text-slate-500">As of</div><div className="num font-semibold text-navy">{p.as_of.slice(5)}</div></div>
      </div>
      <PatternChips items={p.candles ?? []} />
      <NewsChip news={p.news} />
      {p.setup && (
        <div className="mt-3 rounded-lg border border-green-300/60 bg-green-50 p-3">
          <div className="flex items-center gap-2 text-sm font-semibold text-green-800"><Badge tone="green">Buy setup</Badge>{p.setup.label}</div>
          <ul className="mt-2 list-disc space-y-0.5 pl-5 text-xs text-slate-600">{p.setup.why.map((w) => <li key={w}>{w}</li>)}</ul>
        </div>
      )}
      {p.risk && (
        <div className="mt-3">
          <div className="grid grid-cols-2 gap-2 rounded-lg bg-slate-50 p-3 text-center text-sm sm:grid-cols-4">
            {([['Entry ref.', money(p.risk.entry, p.currency)], ['Stop', money(p.risk.stop, p.currency)], ['Target', money(p.risk.target, p.currency)], ['Shares', p.risk.shares]] as const).map(([k, v]) => (
              <div key={k}><div className="text-xs text-slate-500">{k}</div><div className="num font-semibold text-navy">{v}</div></div>
            ))}
          </div>
          <p className="mt-2 text-xs text-slate-500">
            {p.risk.affordable
              ? <>Max loss {money(p.risk.max_loss, p.currency)} ({p.risk.max_loss_pct}% of capital, charges included) · R:R {p.risk.rr}:1 · position {p.risk.position_pct}%</>
              : 'Too expensive for one share within your position limit.'}
          </p>
        </div>
      )}
      {p.risk && p.exchange !== 'US' && (
        <div className="mt-3 flex flex-wrap items-center justify-end gap-2">
          {paperMsg && <span role={paperMsg.ok ? 'status' : 'alert'} className={`mr-auto text-xs ${paperMsg.ok ? 'text-green-700' : 'text-red-700'}`}>{paperMsg.text}{paperMsg.ok && <> <Link to="/paper" className="underline">View</Link></>}</span>}
          <button onClick={paperTrade} disabled={paperBusy || paperMsg?.ok} className="rounded-md border border-slate-300 px-3 py-1.5 text-xs font-medium transition hover:border-brand hover:text-brand active:scale-95 disabled:opacity-60">{paperBusy ? 'Adding…' : p.setup ? 'Paper trade this setup' : 'Paper trade'}</button>
          <Link to={`/planner?ticker=${p.symbol}`} className="flex items-center gap-1.5 rounded-md bg-brand px-3 py-1.5 text-xs font-medium text-[#fff] transition hover:-translate-y-0.5 hover:shadow-lg hover:brightness-110 active:scale-95"><Target size={13} />Plan this trade</Link>
        </div>
      )}
      {missed.length > 0 && <p className="mt-2 text-xs text-amber-700">Missing: {missed.map((r) => r.label).join('; ')} ({missed[0].detail})</p>}
    </Card>
  )
}

export default function TodayLive() {
  const { t } = usePrefs()
  const [market, setMarketState] = useState<Market>(() => (localStorage.getItem('cc-market') as Market) || 'IN')
  const setMarket = (m: Market) => { setMarketState(m); localStorage.setItem('cc-market', m) }
  const { data, error, loading, reload } = useApi<TodayData>(`/scanner/today?market=${market}`)
  const nifty = useApi<IndexRow[]>('/market/indices').data?.find((i) => i.symbol === 'NIFTY50')
  const lim = useApi<{ blocked: boolean; reasons: string[] }>('/limits').data
  const h = new Date().getHours()
  const greet = h < 12 ? 'Good morning' : h < 17 ? 'Good afternoon' : 'Good evening'
  const max = data?.funnel[0]?.value || 1

  return (
    <>
      <PageHeader title="Today’s opportunities" sub={data?.as_of ? `Based on closing prices of ${data.as_of} · only stocks passing all 8 Trend Template rules · sitting out is a valid decision` : 'Based on your watchlist’s closing prices'} />
      <div role="tablist" aria-label="Market filter" className="glass mb-4 inline-flex rounded-lg p-1">
        {MARKETS.map((m) => (
          <button key={m.id} role="tab" aria-selected={market === m.id} onClick={() => setMarket(m.id)}
            className={`rounded-md px-4 py-1.5 text-sm font-medium transition ${market === m.id ? 'bg-brand text-[#fff] shadow' : 'text-slate-500 hover:text-navy'}`}>{m.label}</button>
        ))}
      </div>
      {lim?.blocked && <div role="alert" className="mb-4 rounded-lg border-l-4 border-down bg-red-50 px-4 py-3 text-sm text-red-800"><b>Pause new trades.</b> {lim.reasons.join('. ')}. <Link to="/brief" className="underline">Daily brief</Link></div>}
      <DataState loading={loading} error={error} onRetry={reload}>
        {data && (
          <>
            {data.gate?.blocked && <div role="alert" className="mb-4 rounded-lg border-l-4 border-down bg-red-50 px-4 py-3 text-sm text-red-800"><b>Buy ideas are hidden: the data check failed.</b> {data.gate.reasons.join('. ')}. <Link to="/pipeline" className="underline">See the pipeline</Link></div>}
            <div className="glass relative mb-6 overflow-hidden rounded-2xl p-4 sm:p-6">
              <div className="pointer-events-none absolute -right-24 -top-24 h-72 w-72 rounded-full bg-brand/20 blur-3xl" />
              <div className="relative grid gap-6 lg:grid-cols-5">
                <div className="lg:col-span-3">
                  <div className="flex flex-wrap items-center gap-2 text-sm text-slate-500">
                    <Sparkles size={16} className="text-brand" /> {t(greet)}
                    {data.breadth.mood && <Badge tone={moodTone(data.breadth.mood)}>{data.breadth.mood} · {data.breadth.above50}% above 50-day</Badge>}
                  </div>
                  <div className="mt-3 text-xs font-medium uppercase tracking-wide text-slate-500">Stocks passing all 8 rules</div>
                  <div className="num flex items-baseline gap-3"><span className="text-4xl font-bold text-navy"><CountUp value={data.passes.length} /></span><span className="text-sm text-slate-500">of {data.scanned} scanned</span></div>
                  <p className="mt-2 text-xs text-slate-500">
                    Market mood is breadth across your own watchlist: {data.breadth.above50 ?? '–'}% of stocks are above their 50-day average and {data.breadth.above200 ?? '–'}% above their 200-day.
                    {nifty && market !== 'US' ? ` Nifty 50 closed at ${nifty.value.toLocaleString('en-IN')}, ${nifty.above50 ? 'above' : 'below'} its 50-day and ${nifty.above200 ? 'above' : 'below'} its 200-day average, ${nifty.from_high_pct}% below its 52-week high.` : ''}
                  </p>
                </div>
                <div className="grid grid-cols-3 gap-2 sm:gap-3 lg:col-span-2 lg:grid-cols-1">
                  {([['Pass', data.passes.length], ['Watch (7 of 8)', data.watch.length], ['Scanned', data.scanned]] as const).map(([label, v]) => (
                    <div key={label} className="lift rounded-xl bg-slate-50/70 p-2.5 ring-1 ring-slate-200/70 sm:p-3.5">
                      <div className="truncate text-[10px] font-medium uppercase tracking-wide text-slate-500 sm:text-[11px]">{label}</div>
                      <div className="num text-xl font-bold text-navy sm:text-2xl"><CountUp value={v} /></div>
                    </div>
                  ))}
                </div>
              </div>
            </div>

            {data.scanned > 0 && market !== 'US' && (
              <Card className="mb-4" title="Buy setups today">
                {data.setups.length === 0 ? (
                  <p className="text-sm text-slate-600">No stock has a setup today. A setup needs a stock that passes all 8 rules <b>and</b> either a short dip with a bullish candle, or a breakout on volume. Most days have none, and waiting is a valid decision.</p>
                ) : (
                  <ul className="divide-y divide-slate-200/60 text-sm">
                    {data.setups.map((s) => (
                      <li key={s.symbol} className="flex flex-wrap items-center justify-between gap-2 py-2">
                        <Link to={`/stock/${s.symbol}`} className="font-bold text-navy hover:text-brand">{s.symbol}</Link>
                        <Badge tone="green">{s.setup?.label}</Badge>
                        {s.risk && <span className="num text-xs text-slate-500">stop {s.risk.stop} · target {s.risk.target} · max loss {s.risk.max_loss}</span>}
                      </li>
                    ))}
                  </ul>
                )}
              </Card>
            )}

            {data.scanned === 0 ? (
              <Card><p className="py-6 text-center text-sm text-slate-500">No stocks with enough price history in this market yet. Add some on the Watchlist page.</p></Card>
            ) : (
              <>
                {data.passes.length === 0 ? (
                  <Card><p className="py-6 text-center text-sm text-slate-600">No stock passes all 8 rules today. Sitting out is a valid decision. The near-misses are below.</p></Card>
                ) : (
                  <div className="grid gap-4 xl:grid-cols-2">{data.passes.map((p, i) => <PickCard key={p.symbol + p.exchange} p={p} rank={i + 1} />)}</div>
                )}
                {data.watch.length > 0 && (
                  <>
                    <h2 className="mb-3 mt-8 text-sm font-semibold uppercase tracking-wide text-slate-500">Almost there: 7 of 8 rules</h2>
                    <div className="grid gap-4 xl:grid-cols-2">{data.watch.map((p) => <PickCard key={p.symbol + p.exchange} p={p} />)}</div>
                  </>
                )}
                {market !== 'US' && <BacktestCard />}
                <Card title="Where stocks dropped out today" className="mt-6">
                  <div className="space-y-2">
                    {data.funnel.map((f) => (
                      <div key={f.label} className="flex items-center gap-3 text-sm">
                        <div className="w-44 shrink-0 text-xs text-slate-600 sm:w-72 sm:text-sm">{f.label}</div>
                        <div className="h-6 flex-1 rounded bg-slate-100">
                          <div title={`${f.label}: ${f.value} of ${max}`} className="flex h-6 items-center rounded bg-brand px-2 text-xs font-semibold text-[#fff] transition-all duration-150 hover:brightness-125" style={{ width: `${Math.max(6, (f.value / max) * 100)}%` }}>{f.value}</div>
                        </div>
                      </div>
                    ))}
                  </div>
                  <p className="mt-3 text-xs text-slate-500">Stop = 2× the 14-day average true range below the last close; target = 2× that distance above. Position size risks at most 1% of ₹2,00,000 and never exceeds 20% of capital. The entry is the last close, a reference, not a guaranteed fill. Each bar counts the stocks still standing after that rule, applied in order. Not investment advice.</p>
                </Card>
              </>
            )}
          </>
        )}
      </DataState>
    </>
  )
}
