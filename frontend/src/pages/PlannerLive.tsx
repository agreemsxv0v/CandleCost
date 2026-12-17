import { AlertTriangle, Check, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { api } from '../api'
import DataState from '../components/DataState'
import { Badge, Card, PageHeader, money } from '../components/ui'
import { useApi } from '../useApi'

interface ScanRow { symbol: string; name: string; verdict: string; price: number; risk: { entry: number; stop: number } | null }
interface Check { label: string; level: 'ok' | 'warn' | 'fail'; detail: string }
interface Plan {
  symbol: string; last_close: number | null; atr: number | null; capital: number; overall: 'ok' | 'warn' | 'fail'; checks: Check[]
  card: { entry: number; stop: number; target: number; shares: number; position_value: number; position_pct: number; max_loss: number; max_loss_pct: number; rr: number; charges: number; affordable: boolean; stop_pct: number }
}
const MANUAL = ['Setup is valid for me (pullback or breakout)', 'News mood is not negative', 'No results (earnings) due within 5 days', 'I have read the stop and I will honour it']

export default function PlannerLive() {
  const stocks = useApi<ScanRow[]>('/scanner?market=IN')
  const [params, setParams] = useSearchParams()
  const [symbol, setSymbol] = useState<string>('')
  const [entry, setEntry] = useState('')
  const [stop, setStop] = useState('')
  const [target, setTarget] = useState('')
  const [plan, setPlan] = useState<Plan | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [checks, setChecks] = useState<boolean[]>(MANUAL.map(() => false))
  const [ack, setAck] = useState(false)

  function choose(row: ScanRow) {
    setSymbol(row.symbol); setParams({ ticker: row.symbol }, { replace: true })
    setEntry(String(row.risk?.entry ?? row.price)); setStop(String(row.risk?.stop ?? '')); setTarget('')
    setChecks(MANUAL.map(() => false)); setAck(false)
  }
  useEffect(() => {
    if (!stocks.data?.length || symbol) return
    const want = params.get('ticker')
    choose(stocks.data.find((s) => s.symbol === want) ?? stocks.data[0])
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [stocks.data])

  useEffect(() => {
    const e = parseFloat(entry), s = parseFloat(stop), t = parseFloat(target)
    if (!symbol || !(e > 0) || !(s > 0)) { setPlan(null); setErr(s >= e ? 'The stop must be below the entry.' : null); return }
    const id = setTimeout(async () => {
      try {
        setPlan(await api<Plan>('/planner/check', { method: 'POST', body: JSON.stringify({ symbol, entry: e, stop: s, target: t > 0 ? t : null }) }))
        setErr(null)
      } catch (x) { setPlan(null); setErr((x as Error).message) }
    }, 350)
    return () => clearTimeout(id)
  }, [symbol, entry, stop, target])

  const cur = 'INR'
  const allManual = checks.every(Boolean) && ack
  const verdict = !plan ? null : plan.overall === 'fail' ? { tone: 'red' as const, text: 'Does not meet your rules' } : plan.overall === 'warn' ? { tone: 'amber' as const, text: 'Meets the hard rules, with warnings' } : { tone: 'green' as const, text: 'Meets all the automatic rules' }
  const input = 'num mt-1 w-full rounded-md border border-slate-300 px-2 py-1.5'

  return (
    <>
      <PageHeader title="Trade planner" sub="Size a trade and test it against your risk rules before you take it. Nothing is saved or placed." right={<Badge tone="green">Live data</Badge>} />
      <DataState loading={stocks.loading} error={stocks.error} onRetry={stocks.reload}>
        {stocks.data && stocks.data.length === 0 ? (
          <Card><p className="py-6 text-center text-sm text-slate-500">Add Indian stocks on the Watchlist page first.</p></Card>
        ) : (
          <div className="grid gap-6 lg:grid-cols-3">
            <Card title="Plan a trade" className="lg:col-span-2">
              <div className="grid gap-4 sm:grid-cols-4">
                <label className="text-sm">Stock
                  <select value={symbol} onChange={(e) => choose(stocks.data!.find((s) => s.symbol === e.target.value)!)} className="mt-1 w-full rounded-md border border-slate-300 px-2 py-1.5">
                    {stocks.data?.map((s) => <option key={s.symbol} value={s.symbol}>{s.symbol}{s.verdict === 'Pass' ? ' ✓' : ''}</option>)}
                  </select>
                </label>
                <label className="text-sm">Entry<input type="number" step="any" inputMode="decimal" value={entry} onChange={(e) => setEntry(e.target.value)} className={input} /></label>
                <label className="text-sm">Stop<input type="number" step="any" inputMode="decimal" value={stop} onChange={(e) => setStop(e.target.value)} className={input} /></label>
                <label className="text-sm">Target <span className="text-xs text-slate-400">(optional)</span><input type="number" step="any" inputMode="decimal" value={target} onChange={(e) => setTarget(e.target.value)} placeholder="2:1 if empty" className={input} /></label>
              </div>
              <p className="mt-2 text-xs text-slate-500">Entry and stop start at the last close and 2× the average daily range below it. Change them to match your own plan. ✓ marks stocks that pass all 8 Trend Template rules.</p>

              {err && <div role="alert" className="mt-4 rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">{err}</div>}
              {plan && (
                <>
                  <div className="mt-4 grid grid-cols-2 gap-3 rounded-lg bg-slate-50 p-4 text-sm sm:grid-cols-4">
                    {([['Shares', plan.card.shares], ['Position', `${money(plan.card.position_value, cur)} (${plan.card.position_pct}%)`], ['Max loss', `${money(plan.card.max_loss, cur)} (${plan.card.max_loss_pct}%)`], [`Target (${plan.card.rr}:1)`, money(plan.card.target, cur)]] as const).map(([k, v]) => (
                      <div key={k}><div className="text-xs text-slate-500">{k}</div><div className="num font-semibold text-navy">{v}</div></div>
                    ))}
                  </div>
                  <p className="mt-2 text-xs text-slate-500">Capital {money(plan.capital, cur)} · stop is {plan.card.stop_pct}% below entry · estimated charges {money(plan.card.charges, cur)} included in max loss.</p>

                  <div className="mt-5 flex items-center gap-2 text-sm font-semibold text-navy">Automatic checks {verdict && <Badge tone={verdict.tone}>{verdict.text}</Badge>}</div>
                  <ul className="mt-2 space-y-2 text-sm">
                    {plan.checks.map((c) => (
                      <li key={c.label} className="flex items-start gap-2">
                        {c.level === 'ok' ? <Check size={16} className="mt-0.5 shrink-0 text-up" /> : c.level === 'warn' ? <AlertTriangle size={16} className="mt-0.5 shrink-0 text-amber-500" /> : <X size={16} className="mt-0.5 shrink-0 text-down" />}
                        <span><span className="font-medium text-navy">{c.label}</span><span className="block text-xs text-slate-500">{c.detail}</span></span>
                      </li>
                    ))}
                  </ul>
                </>
              )}

              <div className="mt-5 text-sm font-semibold text-navy">Your checklist <span className="font-normal text-slate-500">(things the app cannot check for you)</span></div>
              <ul className="mt-2 space-y-1.5 text-sm">
                {MANUAL.map((t, i) => (
                  <li key={t}><label className="flex cursor-pointer items-center gap-2"><input type="checkbox" checked={checks[i]} onChange={() => setChecks(checks.map((v, j) => (j === i ? !v : v)))} />{t}</label></li>
                ))}
              </ul>
              <label className="mt-4 flex cursor-pointer items-center gap-2 rounded-md bg-red-50 p-3 text-sm text-red-800"><input type="checkbox" checked={ack} onChange={() => setAck(!ack)} />I understand I can lose this money.</label>
              <div role="status" className={`mt-4 rounded-md px-3 py-2 text-sm ${plan && plan.overall !== 'fail' && allManual ? 'bg-green-50 text-green-700' : 'bg-slate-100 text-slate-600'}`}>
                {!plan ? 'Enter a valid entry and stop.' : plan.overall === 'fail' ? 'Fix the failed checks before taking this trade.' : !allManual ? 'Tick your checklist to finish.' : 'Plan complete. Place the order yourself with your broker; this app never trades for you.'}
              </div>
            </Card>

            <Card title="Your risk rules">
              <ul className="space-y-2 text-sm text-slate-600">
                <li>Risk per trade: <b className="text-navy">1%</b> of capital</li>
                <li>Largest position: <b className="text-navy">20%</b> of capital</li>
                <li>Minimum reward: <b className="text-navy">2×</b> the risk</li>
                <li>Charges allowance: <b className="text-navy">0.27%</b></li>
              </ul>
              <p className="mt-3 text-xs text-slate-500">Set in the backend settings. Open-position limits and paper-trade saving arrive with the paper-trading phase; they need stored trades.</p>
            </Card>
          </div>
        )}
      </DataState>
    </>
  )
}
