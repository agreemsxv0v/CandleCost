import { Link } from 'react-router-dom'
import { Badge, Card, PageHeader, Table, inr, ruleTone } from '../components/ui'
import { backtests, scanner } from '../mock/data'

export default function Scanner() {
  const sorted = [...scanner].sort((a, b) => b.t1to8 - a.t1to8 || b.rs - a.rs)
  return (
    <>
      <PageHeader title="Rules scanner & strategy lab" sub="Minervini Trend Template results for the latest run. Every threshold is a setting." />
      <Card title="Trend Template today">
        <Table head={['Stock', 'Price', 'Rules met', 'RS', 'Result']}>
          {sorted.map((s) => (
            <tr key={s.ticker}><td className="px-3 py-2"><Link className="font-semibold text-navy hover:text-brand" to={`/stock/${s.ticker}`}>{s.ticker}</Link></td>
              <td className="num px-3 py-2">{inr(s.price)}</td>
              <td className="px-3 py-2"><div className="flex items-center gap-2"><div className="h-2 w-24 rounded bg-slate-100"><div className="h-2 rounded bg-brand" style={{ width: `${(s.t1to8 / 8) * 100}%` }} /></div><span className="num text-xs">{s.t1to8}/8</span></div></td>
              <td className="num px-3 py-2">{s.rs}</td><td className="px-3 py-2"><Badge tone={ruleTone(s.rules)}>{s.rules}</Badge></td></tr>))}
        </Table>
      </Card>
      <Card title="Strategy lab: 5-year backtest on Nifty 500 (after costs and slippage)" className="mt-6">
        <Table head={['Setup', 'Trades', 'Win rate', 'Expectancy (R)', 'Max drawdown']}>
          {backtests.map((b) => (
            <tr key={b.setup}><td className="px-3 py-2 font-medium">{b.setup}</td><td className="num px-3 py-2">{b.trades}</td><td className="num px-3 py-2">{b.win}%</td>
              <td className={`num px-3 py-2 ${b.expectancy > 0.1 ? 'text-up' : 'text-slate-500'}`}>{b.expectancy}</td><td className="num px-3 py-2 text-down">{b.maxDD}%</td></tr>))}
        </Table>
        <p className="mt-3 text-xs text-slate-500">Backtests use today’s index members, so survivorship bias flatters them. Treat as an upper bound.</p>
      </Card>
    </>
  )
}
