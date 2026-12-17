import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import ChartTip from '../components/ChartTip'
import { Badge, Card, Meter, PageHeader, T, Table, inr } from '../components/ui'
import { CAPITAL, checklist, equityCurve, limits, openPositions, opportunities, riskCard } from '../mock/data'

export default function Planner() {
  const [params, setParams] = useSearchParams()
  const fromUrl = params.get('ticker')
  const [ticker, setTicker] = useState(opportunities.some((x) => x.ticker === fromUrl) ? fromUrl! : opportunities[0].ticker)
  const o = opportunities.find((x) => x.ticker === ticker)!
  const [entry, setEntry] = useState(o.card.entry)
  const [stop, setStop] = useState(o.card.stop)
  const [checks, setChecks] = useState<boolean[]>(checklist.map(() => false))
  const [ack, setAck] = useState(false)
  const pick = (t: string) => { const n = opportunities.find((x) => x.ticker === t)!; setTicker(t); setParams({ ticker: t }, { replace: true }); setEntry(n.card.entry); setStop(n.card.stop); }
  const c = stop < entry ? riskCard(entry, stop) : o.card
  const ready = checks.every(Boolean) && ack
  return (
    <>
      <PageHeader title="Trade planner & risk dashboard" sub={`Paper trading · capital ${inr(CAPITAL)} · risk is decided before reward`} />
      <div className="grid gap-6 lg:grid-cols-3">
        <Card title="Plan a trade" className="lg:col-span-2">
          <div className="grid gap-4 sm:grid-cols-3">
            <label className="text-sm">Stock<select value={ticker} onChange={(e) => pick(e.target.value)} className="mt-1 w-full rounded-md border border-slate-300 px-2 py-1.5">{opportunities.map((x) => <option key={x.ticker}>{x.ticker}</option>)}</select></label>
            <label className="text-sm">Entry<input type="number" value={entry} onChange={(e) => setEntry(+e.target.value)} className="num mt-1 w-full rounded-md border border-slate-300 px-2 py-1.5" /></label>
            <label className="text-sm">Stop<input type="number" value={stop} onChange={(e) => setStop(+e.target.value)} className="num mt-1 w-full rounded-md border border-slate-300 px-2 py-1.5" /></label>
          </div>
          <div className="mt-4 grid grid-cols-2 gap-3 rounded-lg bg-slate-50 p-4 text-sm sm:grid-cols-4">
            {[['Shares', c.shares], ['Position', `${inr(c.positionValue)} (${c.positionPct}%)`], ['Max loss', `${inr(c.maxLoss)} (${c.maxLossPct}%)`], ['Target (2:1)', inr(c.target)]].map(([k, v]) => (
              <div key={String(k)}><div className="text-xs text-slate-500">{k}</div><div className="num font-semibold text-navy">{v}</div></div>))}
          </div>
          <div className="mt-5 text-sm font-semibold text-navy"><T>Pre-trade checklist</T></div>
          <ul className="mt-2 space-y-1.5 text-sm">
            {checklist.map((t, i) => (
              <li key={t}><label className="flex cursor-pointer items-center gap-2"><input type="checkbox" checked={checks[i]} onChange={() => setChecks(checks.map((v, j) => (j === i ? !v : v)))} />{t}</label></li>))}
          </ul>
          <label className="mt-4 flex cursor-pointer items-center gap-2 rounded-md bg-red-50 p-3 text-sm text-red-800"><input type="checkbox" checked={ack} onChange={() => setAck(!ack)} /><T>I understand I can lose this money.</T></label>
          <button disabled={!ready} className="mt-4 rounded-md bg-brand px-4 py-2 text-sm font-medium text-[#fff] disabled:cursor-not-allowed disabled:bg-slate-300"><T>Save paper plan</T></button>
        </Card>
        <Card title="Limits">
          <div className="space-y-4">{limits.map((l) => <Meter key={l.label} label={l.label} used={l.used} max={l.max} unit={l.label.includes('positions') || l.label.includes('trades') ? '' : '%'} />)}</div>
        </Card>
      </div>
      <div className="mt-6 grid gap-6 lg:grid-cols-3">
        <Card title="Paper equity curve (60 days)" className="lg:col-span-2">
          <div className="h-64"><ResponsiveContainer><AreaChart data={equityCurve}><defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#1d6fe8" stopOpacity={0.3} /><stop offset="100%" stopColor="#1d6fe8" stopOpacity={0} /></linearGradient></defs>
            <CartesianGrid stroke="var(--color-slate-200)" /><XAxis dataKey="date" tick={{ fontSize: 11 }} interval={9} /><YAxis domain={['auto', 'auto']} tick={{ fontSize: 11 }} width={60} /><Tooltip content={<ChartTip fmt={(v) => '₹' + v.toLocaleString('en-IN')} />} cursor={{ fill: 'rgb(29 111 232 / 0.08)', stroke: 'rgb(29 111 232 / 0.4)' }} /><Area dataKey="value" name="Equity" stroke="#1d6fe8" fill="url(#g)" strokeWidth={2} activeDot={{ r: 6, stroke: '#fff', strokeWidth: 2 }} /></AreaChart></ResponsiveContainer></div>
        </Card>
        <Card title="Open positions">
          <Table head={['Stock', 'Risk', 'P/L']}>{openPositions.map((p) => (
            <tr key={p.ticker}><td className="px-3 py-2"><b>{p.ticker}</b><div className="text-xs text-slate-500">{p.sector}</div></td><td className="num px-3 py-2">{p.riskPct}%</td><td className="px-3 py-2"><Badge tone={p.pl >= 0 ? 'green' : 'red'}>{p.pl > 0 ? '+' : ''}{p.pl}%</Badge></td></tr>))}</Table>
        </Card>
      </div>
    </>
  )
}
