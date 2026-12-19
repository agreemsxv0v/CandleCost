import { Download, Plus, RefreshCw, Trash2 } from 'lucide-react'
import { useEffect, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { api, ApiError } from '../api'
import { NIFTY50 } from '../nifty50'
import { US25 } from '../us25'
import DataState from '../components/DataState'
import { Badge, Card, PageHeader, money } from '../components/ui'
import { useApi } from '../useApi'

interface Row { symbol: string; exchange: string; name: string; sector: string; currency: string; price: number | null; change_pct: number | null; as_of: string | null }

type Market = 'IN' | 'US' | 'ALL'
const MARKETS: { id: Market; label: string }[] = [{ id: 'IN', label: 'India' }, { id: 'US', label: 'US' }, { id: 'ALL', label: 'All' }]
const EXCHANGES: Record<Market, { id: string; label: string }[]> = {
  IN: [{ id: 'NSE', label: 'NSE (India)' }, { id: 'BSE', label: 'BSE (India)' }],
  US: [{ id: 'US', label: 'US' }],
  ALL: [{ id: 'NSE', label: 'NSE (India)' }, { id: 'BSE', label: 'BSE (India)' }, { id: 'US', label: 'US' }],
}

export default function WatchlistLive() {
  const { data, error, loading, reload } = useApi<Row[]>('/stocks')
  const [symbol, setSymbol] = useState('')
  const [market, setMarketState] = useState<Market>(() => (localStorage.getItem('cc-market') as Market) || 'IN')
  const [exchange, setExchange] = useState(EXCHANGES[market][0].id)
  const setMarket = (m: Market) => { setMarketState(m); localStorage.setItem('cc-market', m) }
  useEffect(() => { if (!EXCHANGES[market].some((x) => x.id === exchange)) setExchange(EXCHANGES[market][0].id) }, [market, exchange])
  const shown = data?.filter((s) => market === 'ALL' || (market === 'US' ? s.exchange === 'US' : s.exchange !== 'US'))
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null)

  async function add(e: FormEvent) {
    e.preventDefault()
    if (!symbol.trim()) return
    setBusy(true); setMsg(null)
    try {
      const r = await api<Row>('/stocks', { method: 'POST', body: JSON.stringify({ symbol: symbol.trim(), exchange }) })
      setMsg({ ok: true, text: `Added ${r.symbol}.` }); setSymbol(''); reload()
    } catch (err) { setMsg({ ok: false, text: (err as Error).message }) }
    setBusy(false)
  }
  const [bulk, setBulk] = useState<{ done: number; total: number } | null>(null)
  async function loadBulk(list: string[], exch: 'NSE' | 'US', label: string) {
    const have = new Set((data ?? []).filter((r) => r.exchange === exch).map((r) => r.symbol))
    const todo = list.filter((t) => !have.has(t))
    if (!todo.length) { setMsg({ ok: true, text: `All ${label} stocks are already in your watchlist.` }); return }
    if (!confirm(`Add ${todo.length} ${label} stocks? This fetches 2 years of prices for each and takes a few minutes.`)) return
    setMsg(null)
    const failed: string[] = []
    for (let i = 0; i < todo.length; i++) {
      setBulk({ done: i, total: todo.length })
      try { await api('/stocks', { method: 'POST', body: JSON.stringify({ symbol: todo[i], exchange: exch }) }) }
      catch (err) { if (!(err instanceof ApiError && err.status === 409)) failed.push(todo[i]) }
      await new Promise((r) => setTimeout(r, 400)) // be gentle with the free data source
    }
    setBulk(null); reload()
    setMsg({ ok: failed.length === 0, text: failed.length ? `Added ${todo.length - failed.length}. Could not load: ${failed.join(', ')}.` : `Added ${todo.length} ${label} stocks.` })
  }
  async function remove(s: string) {
    if (!confirm(`Remove ${s} from your watchlist?`)) return
    try { await api(`/stocks/${s}`, { method: 'DELETE' }); reload() } catch (err) { setMsg({ ok: false, text: (err as Error).message }) }
  }

  return (
    <>
      <PageHeader title="Watchlist" sub="Live daily prices. Add NSE, BSE or US tickers." right={<Badge tone="green">Live data</Badge>} />
      <div role="tablist" aria-label="Market filter" className="glass mb-4 inline-flex rounded-lg p-1">
        {MARKETS.map((m) => (
          <button key={m.id} role="tab" aria-selected={market === m.id} onClick={() => setMarket(m.id)}
            className={`rounded-md px-4 py-1.5 text-sm font-medium transition ${market === m.id ? 'bg-brand text-[#fff] shadow' : 'text-slate-500 hover:text-navy'}`}>{m.label}</button>
        ))}
      </div>
      <Card className="mb-6">
        <form onSubmit={add} className="flex flex-wrap items-end gap-3">
          <label className="min-w-40 flex-1 text-sm">Ticker
            <input value={symbol} onChange={(e) => setSymbol(e.target.value)} placeholder={market === "US" ? "e.g. AAPL, MSFT" : "e.g. RELIANCE, TCS"} maxLength={20}
              className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 uppercase outline-none placeholder:normal-case focus:border-brand focus:ring-2 focus:ring-brand/30" />
          </label>
          <label className="text-sm">Exchange
            <select value={exchange} onChange={(e) => setExchange(e.target.value)} className="mt-1 block rounded-md border border-slate-300 px-3 py-2">
              {EXCHANGES[market].map((x) => <option key={x.id} value={x.id}>{x.label}</option>)}
            </select>
          </label>
          <button disabled={busy || !symbol.trim()} className="flex items-center gap-2 rounded-md bg-brand px-4 py-2 text-sm font-medium text-[#fff] transition hover:brightness-110 active:scale-95 disabled:cursor-not-allowed disabled:opacity-50">
            {busy ? <RefreshCw size={15} className="animate-spin" /> : <Plus size={15} />}{busy ? 'Fetching prices…' : 'Add'}
          </button>
        </form>
        {market !== 'IN' && (
          <div className="mt-3 flex flex-wrap items-center gap-3 border-t border-slate-200/60 pt-3 text-sm">
            <button type="button" onClick={() => loadBulk(US25, 'US', 'top 25 US')} disabled={!!bulk || busy} className="flex items-center gap-2 rounded-md border border-slate-300 px-3 py-1.5 font-medium transition hover:border-brand hover:text-brand active:scale-95 disabled:cursor-not-allowed disabled:opacity-50">
              {bulk ? <RefreshCw size={15} className="animate-spin" /> : <Download size={15} />}{bulk ? `Adding ${bulk.done + 1} of ${bulk.total}…` : 'Add top 25 US'}
            </button>
            <span className="text-xs text-slate-500">One click adds 25 of the largest US companies. US stocks get charts and prices only; rules, setups and the planner cover Indian stocks.</span>
          </div>
        )}
        {market !== 'US' && (
          <div className="mt-3 flex flex-wrap items-center gap-3 border-t border-slate-200/60 pt-3 text-sm">
            <button type="button" onClick={() => loadBulk(NIFTY50, 'NSE', 'Nifty 50')} disabled={!!bulk || busy} className="flex items-center gap-2 rounded-md border border-slate-300 px-3 py-1.5 font-medium transition hover:border-brand hover:text-brand active:scale-95 disabled:cursor-not-allowed disabled:opacity-50">
              {bulk ? <RefreshCw size={15} className="animate-spin" /> : <Download size={15} />}{bulk ? `Adding ${bulk.done + 1} of ${bulk.total}…` : 'Add Nifty 50'}
            </button>
            <span className="text-xs text-slate-500">One click adds the 50 largest NSE stocks. Needed for meaningful relative-strength ranking later.</span>
          </div>
        )}
        {msg && <div role="status" className={`mt-3 rounded-md px-3 py-2 text-sm ${msg.ok ? 'bg-green-50 text-green-700' : 'bg-red-50 text-red-700'}`}>{msg.text}</div>}
      </Card>

      <DataState loading={loading} error={error} onRetry={reload}>
        {shown && shown.length === 0 ? (
          <Card><p className="py-6 text-center text-sm text-slate-500">{data && data.length > 0 ? `No ${market === "US" ? "US" : "Indian"} stocks yet. Add one above, or switch the filter.` : "Your watchlist is empty. Add a ticker above to start tracking it."}</p></Card>
        ) : (
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
            {shown?.map((s) => (
              <div key={s.symbol + s.exchange} className="glass lift group relative min-w-0 rounded-xl p-4">
                <Link to={`/stock/${s.symbol}`} className="block">
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <div className="flex items-center gap-2 font-bold text-navy">{s.symbol}<Badge>{s.exchange}</Badge></div>
                      <div className="truncate text-xs text-slate-500">{s.name}{s.sector ? ` · ${s.sector}` : ''}</div>
                    </div>
                    <div className="shrink-0 text-right">
                      <div className="num font-semibold">{money(s.price, s.currency)}</div>
                      <div className={`num text-xs ${(s.change_pct ?? 0) >= 0 ? 'text-up' : 'text-down'}`}>{s.change_pct == null ? '–' : `${s.change_pct >= 0 ? '+' : ''}${s.change_pct}%`}</div>
                    </div>
                  </div>
                  <div className="mt-2 text-[11px] text-slate-400">As of {s.as_of ?? '–'}</div>
                </Link>
                <button onClick={() => remove(s.symbol)} aria-label={`Remove ${s.symbol}`} title="Remove"
                  className="absolute bottom-3 right-3 rounded-md p-1.5 text-slate-400 opacity-60 transition hover:bg-red-50 hover:text-down hover:opacity-100 group-hover:opacity-100"><Trash2 size={15} /></button>
              </div>
            ))}
          </div>
        )}
      </DataState>
    </>
  )
}
