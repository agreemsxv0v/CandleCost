import { Link } from 'react-router-dom'
import { Badge, Card, PageHeader, Table, inr, ruleTone } from '../components/ui'
import { stocks } from '../mock/data'

export function WatchlistMock() {
  return (
    <>
      <PageHeader title="Watchlist" sub="Up to about 50 stocks. Click a stock for its full report card." />
      <div className="grid gap-3 md:hidden">
        {stocks.filter((s) => s.inWatchlist).map((s) => (
          <Link key={s.ticker} to={`/stock/${s.ticker}`} className="glass lift block rounded-xl p-4 active:scale-[.99]">
            <div className="flex items-start justify-between">
              <div><div className="font-bold text-navy">{s.ticker}</div><div className="text-xs text-slate-500">{s.name} · {s.sector}</div></div>
              <div className="text-right"><div className="num font-semibold">{inr(s.price)}</div><div className={`num text-xs ${s.changePct >= 0 ? 'text-up' : 'text-down'}`}>{s.changePct >= 0 ? '+' : ''}{s.changePct}%</div></div>
            </div>
            <div className="mt-3 flex flex-wrap items-center gap-2 text-xs">
              <Badge tone={ruleTone(s.rules)}>{s.rules}</Badge>
              <Badge tone="slate">RS {s.rs}</Badge>
              {s.rules === 'Pass' ? <><Badge tone={s.prediction === 'Up' ? 'green' : s.prediction === 'Down' ? 'red' : 'slate'}>{s.prediction}</Badge><span className="num text-slate-500">{(s.prob * 100).toFixed(0)}%</span></> : <span className="text-slate-400">no prediction (rules gate)</span>}
            </div>
          </Link>
        ))}
      </div>
      <Card className="hidden md:block">
        <Table head={['Stock', 'Sector', 'Price', 'Day', 'RS (1-99)', 'Minervini', 'Prediction (5d)', 'Chance']}>
          {stocks.filter((s) => s.inWatchlist).map((s) => (
            <tr key={s.ticker} className="hover:bg-slate-50">
              <td className="px-3 py-2.5"><Link to={`/stock/${s.ticker}`} className="font-semibold text-navy hover:text-brand">{s.ticker}</Link><div className="text-xs text-slate-500">{s.name}</div></td>
              <td className="px-3 py-2.5 text-slate-600">{s.sector}</td>
              <td className="num px-3 py-2.5">{inr(s.price)}</td>
              <td className={`num px-3 py-2.5 ${s.changePct >= 0 ? 'text-up' : 'text-down'}`}>{s.changePct >= 0 ? '+' : ''}{s.changePct}%</td>
              <td className="num px-3 py-2.5">{s.rs}</td>
              <td className="px-3 py-2.5"><Badge tone={ruleTone(s.rules)}>{s.rules}</Badge></td>
              <td className="px-3 py-2.5">{s.rules === 'Pass' ? <Badge tone={s.prediction === 'Up' ? 'green' : s.prediction === 'Down' ? 'red' : 'slate'}>{s.prediction}</Badge> : <span className="text-xs text-slate-400">not run (rules gate)</span>}</td>
              <td className="num px-3 py-2.5">{s.rules === 'Pass' ? `${(s.prob * 100).toFixed(0)}%` : '–'}</td>
            </tr>
          ))}
        </Table>
      </Card>
    </>
  )
}
