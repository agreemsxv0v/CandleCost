import { Send } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import DataState from '../components/DataState'
import { NewsChip, type NewsFlagData } from '../components/NewsFlag'
import { Badge, Card, PageHeader, type Tone } from '../components/ui'
import { config } from '../config'
import { useApi } from '../useApi'

interface Alert { key: string; level: 'critical' | 'warn' | 'info'; title: string; text: string; when: string }
interface Limit { id: string; label: string; limit: string; used: string; ratio: number; status: 'ok' | 'warn' | 'hit' }
interface Open { news?: NewsFlagData | null; source: string; symbol: string; entry: number; stop: number | null; target: number | null; last: number | null; r: number | null; to_stop_pct: number | null; to_target_pct: number | null; pnl: number | null }
interface Closed { symbol: string; reason: string | null; date: string | null; r: number | null; pnl: number | null }
interface Data {
  today: string; prices_as_of: string | null; telegram: boolean
  longterm?: { as_of: string | null; candidates: number; counts: Record<string, number>; nifty: { stage_name: string; ret26: number } | null }
  gate: { blocked: boolean; reasons: string[] }
  data: { last_run_status: string; last_run_failed: string; stale: boolean }
  market: { mood: string; above50: number; above200: number; nifty?: { value: number; change_pct: number } | null; vix?: { value: number; change_pct: number } | null }
  setups: { news?: NewsFlagData | null; symbol: string; label: string; risk: { entry: number; stop: number; target: number; shares: number; max_loss: number } }[]
  passes: string[]
  limits: { limits: Limit[]; blocked: boolean; reasons: string[]; cooling_off: boolean; open_risk_pct: number }
  open_trades: Open[]
  paper: { pending: string[]; recent: Closed[]; summary: { n: number; pnl?: number } }
  alerts: Alert[]
}

const inr = (x: number | null | undefined) => (x == null ? '–' : `${x < 0 ? '−' : ''}₹${Math.abs(Math.round(x)).toLocaleString('en-IN')}`)
const num = (x: number | null | undefined, d = 2) => (x == null ? '–' : x.toLocaleString('en-IN', { maximumFractionDigits: d }))
const day = (d: string | null | undefined) => (d ? new Date(d).toLocaleDateString('en-IN', { day: '2-digit', month: 'short' }) : '–')
const colour = (x: number | null | undefined) => (x == null || x === 0 ? '' : x > 0 ? 'text-up' : 'text-down')
const levelStyle = { critical: 'border-down bg-red-50 text-red-800', warn: 'border-warn bg-amber-50 text-amber-800', info: 'border-brand bg-blue-50 text-blue-800' }
const levelTone: Record<string, Tone> = { critical: 'red', warn: 'amber', info: 'blue' }
const barColour = { ok: 'bg-up', warn: 'bg-warn', hit: 'bg-down' }

export default function Brief() {
  const { data, error, loading, reload } = useApi<Data>(config.useMock ? null : '/brief')
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null)

  async function test() {
    setMsg(null)
    try { await api('/alerts/test', { method: 'POST' }); setMsg({ ok: true, text: 'Test message sent. Check Telegram.' }) } catch (e) { setMsg({ ok: false, text: (e as Error).message }) }
  }

  if (config.useMock) return (<><PageHeader title="Daily brief" /><Card><p className="text-sm text-slate-600">The daily brief works with live data only. Turn off sample mode to use it.</p></Card></>)

  return (
    <>
      <PageHeader title="Daily brief" sub="Everything worth knowing today, on one screen." />
      <DataState loading={loading && !data} error={error} onRetry={reload}>
        {data && (
          <div className="space-y-6">
            <div className="flex flex-wrap items-center gap-2 text-sm text-slate-600">
              <span>{day(data.today)}</span><span>·</span><span>prices to {day(data.prices_as_of)}</span>
              {data.data.stale ? <Badge tone="red">Prices are old</Badge> : data.data.last_run_status === 'ok' ? <Badge tone="green">Last update OK</Badge> : !data.data.last_run_status ? null : <Badge tone="amber">Last update: {data.data.last_run_status}{data.data.last_run_failed ? ` (${data.data.last_run_failed})` : ''}</Badge>}
            </div>

            {data.gate.blocked && (
              <div role="alert" className="rounded-lg border-l-4 border-down bg-red-50 px-4 py-3 text-sm text-red-800">
                <b>Buy ideas are hidden: the data check failed.</b> {data.gate.reasons.join('. ')}. <Link to="/pipeline" className="underline">See the pipeline</Link>
              </div>
            )}

            {data.limits.blocked && (
              <div role="alert" className="rounded-lg border-l-4 border-down bg-red-50 px-4 py-3 text-sm text-red-800">
                <b>Pause new trades.</b> {data.limits.reasons.join('. ')}.
              </div>
            )}

            <Card title="Alerts" right={data.telegram ? <button onClick={test} className="flex items-center gap-1.5 rounded-md border border-slate-300 px-2.5 py-1 text-xs transition hover:border-brand hover:text-brand active:scale-95"><Send size={12} />Send test alert</button> : <Badge>Telegram not set up</Badge>}>
              {msg && <div role="status" className={`mb-3 rounded-md px-3 py-2 text-sm ${msg.ok ? 'bg-green-50 text-green-700' : 'bg-red-50 text-red-700'}`}>{msg.text}</div>}
              {data.alerts.length === 0 ? <p className="text-sm text-slate-500">Nothing needs your attention.</p> : (
                <ul className="space-y-2">
                  {data.alerts.map((a) => (
                    <li key={a.key} className={`rounded-md border-l-4 px-3 py-2 text-sm ${levelStyle[a.level]}`}>
                      <div className="flex items-center justify-between gap-2"><span className="font-semibold">{a.title}</span><Badge tone={levelTone[a.level]}>{day(a.when)}</Badge></div>
                      <div className="mt-0.5 text-xs opacity-90">{a.text}</div>
                    </li>
                  ))}
                </ul>
              )}
              {!data.telegram && <p className="mt-3 text-xs text-slate-500">To get these on your phone, set up Telegram (see Settings → Rules and limits in use).</p>}
            </Card>

            <div className="grid gap-6 lg:grid-cols-2">
              <Card title="Market">
                <div className="grid grid-cols-3 gap-3 text-sm">
                  <div><div className="text-[11px] uppercase text-slate-500">Mood</div><div className="font-semibold text-navy">{data.market.mood}</div></div>
                  <div><div className="text-[11px] uppercase text-slate-500">Nifty 50</div><div className="num font-semibold text-navy">{num(data.market.nifty?.value)}</div>{data.market.nifty && <div className={`num text-xs ${colour(data.market.nifty.change_pct)}`}>{data.market.nifty.change_pct > 0 ? '+' : ''}{data.market.nifty.change_pct}%</div>}</div>
                  <div><div className="text-[11px] uppercase text-slate-500">India VIX</div><div className="num font-semibold text-navy">{num(data.market.vix?.value)}</div>{data.market.vix && <div className={`num text-xs ${colour(-data.market.vix.change_pct)}`}>{data.market.vix.change_pct > 0 ? '+' : ''}{data.market.vix.change_pct}%</div>}</div>
                </div>
                <p className="mt-3 text-xs text-slate-500">{data.market.above50}% of stocks above their 50-day average, {data.market.above200}% above the 200-day.</p>
              </Card>

              <Card title="Your limits" right={<Badge tone={data.limits.blocked ? 'red' : 'green'}>{data.limits.blocked ? 'Paused' : 'Clear'}</Badge>}>
                <ul className="space-y-3">
                  {data.limits.limits.map((l) => (
                    <li key={l.id}>
                      <div className="mb-1 flex justify-between text-sm"><span className="text-slate-600">{l.label}</span><span className="num font-medium text-navy">{l.used} of {l.limit}</span></div>
                      <div className="h-2 rounded-full bg-slate-100"><div className={`h-2 rounded-full ${barColour[l.status]}`} style={{ width: `${Math.min(100, l.ratio * 100)}%` }} /></div>
                    </li>
                  ))}
                </ul>
                <p className="mt-3 text-xs text-slate-500">Based on your Journal trades. The app warns; it cannot stop you trading.</p>
              </Card>
            </div>

            <Card title={`Buy setups today (${data.setups.length})`}>
              {data.setups.length === 0 ? <p className="text-sm text-slate-500">No stock has a setup today. {data.passes.length} pass the trend rules; waiting is a fine answer.</p> : (
                <ul className="divide-y divide-slate-100">
                  {data.setups.map((s) => (
                    <li key={s.symbol} className="flex flex-wrap items-center justify-between gap-2 py-2 text-sm">
                      <div><Link to={`/stock/${s.symbol}`} className="font-semibold text-navy hover:text-brand">{s.symbol}</Link><span className="ml-2 text-slate-500">{s.label}</span></div>
                      <div className="basis-full"><NewsChip news={s.news} /></div>
                      <div className="num text-xs text-slate-600">stop ₹{num(s.risk.stop)} · target ₹{num(s.risk.target)} · {s.risk.shares} shares · max loss {inr(s.risk.max_loss)}</div>
                    </li>
                  ))}
                </ul>
              )}
              <p className="mt-2 text-xs text-slate-500">Past back-test: no edge over random entries. Treat these as ideas to check, not signals.</p>
            </Card>

            {data.longterm && (
              <Card title="Long-term (weekly)" right={<Link to="/long-term" className="text-xs text-brand hover:underline">Open</Link>}>
                <p className="text-sm text-slate-600"><b className="text-navy">{data.longterm.candidates}</b> long-term candidate{data.longterm.candidates === 1 ? '' : 's'} · {data.longterm.counts.Advancing ?? 0} advancing · {data.longterm.counts.Declining ?? 0} declining{data.longterm.nifty ? ` · Nifty 50 is ${data.longterm.nifty.stage_name.toLowerCase()}` : ''}. Worth a look once a week, not every day.</p>
              </Card>
            )}

            <Card title={`Open trades (${data.open_trades.length})`}>
              {data.open_trades.length === 0 ? <p className="text-sm text-slate-500">No open trades.</p> : (
                <ul className="divide-y divide-slate-100">
                  {data.open_trades.map((t, i) => (
                    <li key={i} className="flex flex-wrap items-center justify-between gap-2 py-2 text-sm">
                      <div><Link to={`/stock/${t.symbol}`} className="font-semibold text-navy hover:text-brand">{t.symbol}</Link> <Badge tone={t.source === 'Paper' ? 'slate' : 'blue'}>{t.source}</Badge></div>
                      <div className="basis-full"><NewsChip news={t.news} /></div>
                      <div className="num text-xs text-slate-600">now ₹{num(t.last)} · <span className={colour(t.r)}>{t.r == null ? '–' : `${t.r > 0 ? '+' : ''}${t.r}R`}</span> · stop {t.to_stop_pct == null ? '–' : `${t.to_stop_pct}% away`} · target {t.to_target_pct == null ? '–' : `${t.to_target_pct}% away`}</div>
                    </li>
                  ))}
                </ul>
              )}
            </Card>

            {(data.paper.pending.length > 0 || data.paper.recent.length > 0) && (
              <Card title="Paper trades" right={<Link to="/paper" className="text-xs text-brand hover:underline">See all</Link>}>
                {data.paper.pending.length > 0 && <p className="mb-2 text-sm text-slate-600">Waiting for tomorrow’s open: {data.paper.pending.join(', ')}</p>}
                <ul className="divide-y divide-slate-100">
                  {data.paper.recent.map((t, i) => (
                    <li key={i} className="flex justify-between py-2 text-sm"><span><b>{t.symbol}</b> <span className="text-slate-500">{t.reason} · {day(t.date)}</span></span><span className={`num ${colour(t.r)}`}>{t.r == null ? '–' : `${t.r > 0 ? '+' : ''}${t.r}R`} · {inr(t.pnl)}</span></li>
                  ))}
                </ul>
              </Card>
            )}
          </div>
        )}
      </DataState>
    </>
  )
}
