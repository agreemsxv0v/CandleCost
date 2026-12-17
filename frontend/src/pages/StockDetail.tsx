import { useMemo, useState } from 'react'
import { useParams } from 'react-router-dom'
import CandleChart from '../components/CandleChart'
import ChartTypeToggle, { useChartType } from '../components/ChartTypeToggle'
import { Badge, Card, PageHeader, Stat, T, Table, inr, ruleTone } from '../components/ui'
import { getStock, makeCandles, modelVotes, newsFor, pastPredictions, riskCard, rulesChecklist } from '../mock/data'

// Daily candles only (intraday data is out of scope), so the shortest range is 1 week.
const RANGES: [string, number][] = [['1D', 2], ['1W', 5], ['1M', 21], ['3M', 63], ['6M', 126], ['1Y', 252], ['2Y', 504], ['ALL', Infinity]]

export const RANGES_EXPORT = RANGES

export function StockDetailMock() {
  const { ticker } = useParams()
  const s = getStock(ticker)
  const candles = useMemo(() => makeCandles(s.ticker), [s.ticker])
  const [clean, setClean] = useState(false)
  const [range, setRange] = useState('1Y')
  const [ctype, setCtype] = useChartType()
  const rules = rulesChecklist(s.ticker)
  const card = riskCard(+(s.price * 1.004).toFixed(2), +(s.price * 0.96).toFixed(2))
  const avg = modelVotes.reduce((a, m) => a + m.prob, 0) / modelVotes.length
  const passed = rules.filter((r) => r.ok).length
  return (
    <>
      <PageHeader title={`${s.ticker} · ${s.name}`} sub={`${s.sector} · NSE`}
        right={<div className="text-right"><div className="num text-2xl font-bold text-navy">{inr(s.price)}</div><div className={`num text-sm ${s.changePct >= 0 ? 'text-up' : 'text-down'}`}>{s.changePct >= 0 ? '+' : ''}{s.changePct}% today</div></div>} />
      <Card title={<span className="hidden sm:inline"><T>{range === 'ALL' ? 'Full history' : range === '1D' ? 'Latest session' : `${range} chart`}</T></span>} right={
        <div className="flex w-full flex-wrap items-center justify-between gap-3 sm:w-auto sm:justify-end">
          <div className="inline-flex rounded-lg bg-slate-200/60 p-0.5" role="group" aria-label="Chart range">
            {RANGES.map(([k]) => (
              <button key={k} onClick={() => setRange(k)} aria-pressed={range === k}
                className={`rounded-md px-2 py-1 text-xs font-semibold transition active:scale-95 sm:px-2.5 ${range === k ? 'bg-brand text-[#fff] shadow' : 'text-slate-600 hover:text-navy'}`}>{k}</button>
            ))}
          </div>

        <ChartTypeToggle value={ctype} onChange={setCtype} />
        <label className="flex cursor-pointer items-center gap-2 text-xs text-slate-600">
          <input type="checkbox" checked={clean} onChange={(e) => setClean(e.target.checked)} /> <T>Clean view (hide noise)</T>
        </label>
        </div>}>
        <CandleChart type={ctype} candles={candles} clean={clean} days={RANGES.find(([k]) => k === range)![1]} height={window.innerWidth < 640 ? 300 : 420} />
      </Card>

      <div className="mt-6 grid gap-6 lg:grid-cols-3">
        <Card title={<>Minervini rules <Badge tone={ruleTone(s.rules)}>{s.rules}</Badge></>} className="lg:col-span-2" right={<span className="text-xs text-slate-500">{passed} of {rules.length} met</span>}>
          <ul className="divide-y divide-slate-100 text-sm">
            {rules.map((r) => (
              <li key={r.rule} className="flex items-center gap-3 py-2">
                <span className={`flex h-5 w-5 items-center justify-center rounded-full text-xs text-[#fff] ${r.ok ? 'bg-up' : 'bg-down'}`}>{r.ok ? '✓' : '✗'}</span>
                <span className="flex-1 text-slate-700">{r.rule}</span>
                <span className="num text-xs text-slate-500">{r.value}</span>
              </li>
            ))}
          </ul>
        </Card>
        <Card title="Chart reading">
          <p className="text-sm leading-relaxed text-slate-600">
            Price is in a Stage 2 uptrend, pulling back toward the 20-day average on falling volume. Yesterday’s candle closed in its upper third after a small lower wick. The weekly chart agrees. The reading is mildly bullish.
          </p>
          <div className="mt-4"><div className="mb-1 text-xs text-slate-500">Bearish to bullish score</div>
            <div className="h-2 rounded-full bg-gradient-to-r from-red-400 via-slate-200 to-green-500"><div className="relative -top-0.5 h-3 w-1 rounded bg-navy" style={{ marginLeft: '68%' }} /></div>
            <div className="mt-1 flex justify-between text-[10px] text-slate-400"><span>Bearish</span><span>Neutral</span><span>Bullish</span></div></div>
        </Card>
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-3">
        <Card title="Prediction (next 5 trading days)">
          {s.rules === 'Pass' ? <>
            <div className="mb-3 flex items-center gap-2"><Badge tone="green">Up</Badge><span className="num text-xl font-bold text-navy">{(avg * 100).toFixed(0)}%</span><span className="text-xs text-slate-500">combined chance</span></div>
            <ul className="space-y-1.5 text-sm">{modelVotes.map((m) => (
              <li key={m.model} className="flex justify-between"><span className="text-slate-600">{m.model}</span><span className="num"><Badge tone={m.vote === 'Up' ? 'green' : 'slate'}>{m.vote}</Badge> {(m.prob * 100).toFixed(0)}%</span></li>))}</ul>
            <div className="mt-3 text-xs text-slate-500">Top reasons: above 200-day average, volume dry-up, India VIX falling.</div>
          </> : <p className="text-sm text-slate-500">No prediction: this stock did not pass the Minervini rules. Rules checklist shown instead.</p>}
        </Card>
        <Card title="Risk card">
          <dl className="space-y-1.5 text-sm">
            {[['Entry (buy above)', inr(card.entry)], ['Stop', inr(card.stop)], ['Target', inr(card.target)], ['Shares', `${card.shares} (${inr(card.positionValue)}, ${card.positionPct}%)`],
              ['Max loss', `${inr(card.maxLoss)} (${card.maxLossPct}%)`], ['Reward to risk', '2 : 1'], ['Gap risk', 'Biggest overnight fall: 6.4%'], ['Worst backtest run', '7 losses, -14%']].map(([k, v]) => (
              <div key={k} className="flex justify-between"><dt className="text-slate-500">{k}</dt><dd className="num font-medium text-navy">{v}</dd></div>))}
          </dl>
        </Card>
        <Card title="News and sentiment">
          <ul className="space-y-3 text-sm">{newsFor(s.ticker).map((n) => (
            <li key={n.headline}><div className="text-slate-700">{n.headline}</div>
              <div className="mt-0.5 flex items-center gap-2 text-xs text-slate-500">{n.source} · {n.age}<Badge tone={n.score > 0.15 ? 'green' : n.score < -0.1 ? 'red' : 'slate'}>{n.score > 0 ? '+' : ''}{n.score.toFixed(2)}</Badge></div></li>))}</ul>
        </Card>
      </div>

      <Card title="Past predictions for this stock" className="mt-6">
        <Table head={['Date', 'Predicted', 'Chance', '5-day move', 'Result']}>
          {pastPredictions(s.ticker).map((p) => (
            <tr key={p.date}><td className="px-3 py-2">{p.date}</td><td className="px-3 py-2">{p.pred}</td><td className="num px-3 py-2">{(p.prob * 100).toFixed(0)}%</td>
              <td className={`num px-3 py-2 ${p.actual >= 0 ? 'text-up' : 'text-down'}`}>{p.actual > 0 ? '+' : ''}{p.actual}%</td>
              <td className="px-3 py-2"><Badge tone={p.right ? 'green' : 'red'}>{p.right ? 'Right' : 'Wrong'}</Badge></td></tr>))}
        </Table>
      </Card>
    </>
  )
}
