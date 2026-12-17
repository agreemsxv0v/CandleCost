import { Check, ChevronDown, X } from 'lucide-react'
import { Fragment, useState } from 'react'
import { Link } from 'react-router-dom'
import DataState from '../components/DataState'
import { Badge, Card, PageHeader, Stat, money } from '../components/ui'
import { useApi } from '../useApi'

interface Rule { id: number; label: string; ok: boolean; detail: string }
interface Row {
  symbol: string; name: string; exchange: string; market: 'IN' | 'US'; currency: string; price: number | null; as_of: string | null
  rs: number | null; peers: number; rs_reliable: boolean; verdict: 'Pass' | 'Watch' | 'Fail' | 'No data'; met: number; total: number; rules: Rule[]; note: string | null
}
type Market = 'IN' | 'US' | 'ALL'
const MARKETS: { id: Market; label: string }[] = [{ id: 'IN', label: 'India' }, { id: 'US', label: 'US' }, { id: 'ALL', label: 'All' }]
const tone = (v: Row['verdict']) => (v === 'Pass' ? 'green' : v === 'Watch' ? 'amber' : v === 'Fail' ? 'red' : 'slate')

export default function ScannerLive() {
  const [market, setMarketState] = useState<Market>(() => (localStorage.getItem('cc-market') as Market) || 'IN')
  const setMarket = (m: Market) => { setMarketState(m); localStorage.setItem('cc-market', m) }
  const { data, error, loading, reload } = useApi<Row[]>(`/scanner?market=${market}`)
  const [filter, setFilter] = useState<'All' | 'Pass' | 'Watch' | 'Fail'>('All')
  const [open, setOpen] = useState<string | null>(null)

  const count = (v: string) => data?.filter((r) => r.verdict === v).length ?? 0
  const shown = data?.filter((r) => filter === 'All' || r.verdict === filter)
  const weakRs = data?.some((r) => !r.rs_reliable && r.verdict !== 'No data')

  return (
    <>
      <PageHeader title="Rules scanner" sub="Minervini Trend Template on your watchlist, from stored daily closes." right={<Badge tone="green">Live data</Badge>} />
      <div role="tablist" aria-label="Market filter" className="glass mb-4 inline-flex rounded-lg p-1">
        {MARKETS.map((m) => (
          <button key={m.id} role="tab" aria-selected={market === m.id} onClick={() => setMarket(m.id)}
            className={`rounded-md px-4 py-1.5 text-sm font-medium transition ${market === m.id ? 'bg-brand text-[#fff] shadow' : 'text-slate-500 hover:text-navy'}`}>{m.label}</button>
        ))}
      </div>

      <DataState loading={loading} error={error} onRetry={reload}>
        <div className="mb-6 grid grid-cols-2 gap-3 sm:grid-cols-4">
          <Stat label="Stocks scanned" value={data?.length ?? 0} />
          <Stat label="Pass (all 8 rules)" value={count('Pass')} tone="up" />
          <Stat label="Watch (7 of 8)" value={count('Watch')} />
          <Stat label="Fail" value={count('Fail')} tone="down" />
        </div>

        <Card title="Trend Template" right={
          <div className="inline-flex rounded-lg bg-slate-200/60 p-0.5" role="group" aria-label="Result filter">
            {(['All', 'Pass', 'Watch', 'Fail'] as const).map((k) => (
              <button key={k} onClick={() => setFilter(k)} aria-pressed={filter === k}
                className={`rounded-md px-2.5 py-1 text-xs font-semibold transition active:scale-95 ${filter === k ? 'bg-brand text-[#fff] shadow' : 'text-slate-600 hover:text-navy'}`}>{k}</button>
            ))}
          </div>}>
          {shown && shown.length === 0 ? (
            <p className="py-6 text-center text-sm text-slate-500">{data && data.length === 0 ? 'No stocks in this market yet. Add some on the Watchlist page.' : 'No stocks match this filter.'}</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead><tr className="border-b border-slate-200 text-xs uppercase tracking-wide text-slate-500">
                  <th className="px-3 py-2 font-medium">Stock</th><th className="px-3 py-2 font-medium">Price</th><th className="px-3 py-2 font-medium">Rules met</th>
                  <th className="px-3 py-2 font-medium">RS</th><th className="px-3 py-2 font-medium">Result</th><th className="w-8" />
                </tr></thead>
                <tbody>
                  {shown?.map((s) => {
                    const key = s.symbol + s.exchange, isOpen = open === key
                    return (
                      <Fragment key={key}>
                        <tr onClick={() => s.rules.length && setOpen(isOpen ? null : key)} className={`border-b border-slate-100 ${s.rules.length ? 'cursor-pointer hover:bg-slate-100/50' : ''}`}>
                          <td className="px-3 py-2"><Link onClick={(e) => e.stopPropagation()} className="font-semibold text-navy hover:text-brand" to={`/stock/${s.symbol}`}>{s.symbol}</Link>
                            <div className="max-w-48 truncate text-xs text-slate-500">{s.name}</div></td>
                          <td className="num px-3 py-2">{money(s.price, s.currency)}</td>
                          <td className="px-3 py-2"><div className="flex items-center gap-2"><div className="h-2 w-20 rounded bg-slate-100"><div className="h-2 rounded bg-brand" style={{ width: `${(s.met / s.total) * 100}%` }} /></div><span className="num text-xs">{s.met}/{s.total}</span></div></td>
                          <td className="num px-3 py-2">{s.rs ?? '–'}</td>
                          <td className="px-3 py-2"><Badge tone={tone(s.verdict)}>{s.verdict}</Badge></td>
                          <td className="px-2 text-slate-400">{s.rules.length > 0 && <ChevronDown size={16} className={`transition ${isOpen ? 'rotate-180' : ''}`} />}</td>
                        </tr>
                        {isOpen && (
                          <tr className="border-b border-slate-100 bg-slate-100/40"><td colSpan={6} className="px-4 py-3">
                            <ul className="grid gap-1.5 sm:grid-cols-2">
                              {s.rules.map((r) => (
                                <li key={r.id} className="flex items-start gap-2 text-xs">
                                  {r.ok ? <Check size={14} className="mt-0.5 shrink-0 text-up" /> : <X size={14} className="mt-0.5 shrink-0 text-down" />}
                                  <span><span className="font-medium text-navy">{r.label}</span><span className="num block text-slate-500">{r.detail}</span></span>
                                </li>
                              ))}
                            </ul>
                          </td></tr>
                        )}
                        {s.note && <tr className="border-b border-slate-100"><td colSpan={6} className="px-3 pb-2 text-xs text-slate-500">{s.note}</td></tr>}
                      </Fragment>
                    )
                  })}
                </tbody>
              </table>
            </div>
          )}
          <p className="mt-3 text-xs text-slate-500">
            Tap a row for the 8 rules. RS is a 1–99 rank of 3/6/9/12-month returns against the other stocks in the same market
            {weakRs ? '. With fewer than 10 stocks in a market the rank is not meaningful, so add more.' : '.'} Based on end-of-day closes; not investment advice.
          </p>
        </Card>
      </DataState>
    </>
  )
}
