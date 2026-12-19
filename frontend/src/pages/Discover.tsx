import { Check, ExternalLink, Plus, RefreshCw, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { api } from '../api'
import DataState from '../components/DataState'
import { Badge, Card, PageHeader, type Tone } from '../components/ui'
import { config } from '../config'
import { useApi } from '../useApi'

interface Headline { title: string; source: string; url: string | null; published: string }
interface Chart {
  verdict: 'agrees' | 'mixed' | 'weak' | 'unknown'; met: number | null; points: { label: string; ok: boolean }[]; note: string | null
  price?: number; change_pct?: number | null; month_pct?: number | null; as_of?: string
}
interface Item { symbol: string; name: string; positive: number; sources: number; headlines: Headline[]; chart: Chart }
type Market = 'IN' | 'US'
interface Data { generated_at: string | null; items: Item[]; headlines: number; universe: number; failed_queries: string[]; problem: string | null; running: boolean; error: string | null; enabled: boolean }

const chartTone: Record<Chart['verdict'], Tone> = { agrees: 'green', mixed: 'amber', weak: 'red', unknown: 'slate' }
const chartText: Record<Chart['verdict'], string> = { agrees: 'Chart agrees', mixed: 'Chart mixed', weak: 'Chart weak', unknown: 'No chart check' }
const pct = (x: number | null | undefined) => (x == null ? '–' : `${x > 0 ? '+' : ''}${x.toFixed(1)}%`)
const colour = (x: number | null | undefined) => (x == null || x === 0 ? '' : x > 0 ? 'text-up' : 'text-down')
const ago = (iso: string) => {
  const h = Math.round((Date.now() - new Date(iso).getTime()) / 3600000)
  return h < 1 ? 'just now' : h < 24 ? `${h}h ago` : `${Math.round(h / 24)}d ago`
}

export default function Discover() {
  const [market, setMarketState] = useState<Market>(() => (localStorage.getItem('cc-discover') as Market) === 'US' ? 'US' : 'IN')
  const setMarket = (m: Market) => { setMarketState(m); localStorage.setItem('cc-discover', m); setMsg(null) }
  const { data, error, loading, reload } = useApi<Data>(config.useMock ? null : `/discover?market=${market}`)
  const cur = market === 'US' ? '$' : '₹'
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null)
  const [adding, setAdding] = useState<string | null>(null)
  const [starting, setStarting] = useState(false)
  const running = !!data?.running || starting

  // while a scan runs, look again every few seconds
  useEffect(() => {
    if (!data?.running) return
    const t = setInterval(reload, 4000)
    return () => clearInterval(t)
  }, [data?.running, reload])
  useEffect(() => { if (starting && data?.running) setStarting(false) }, [starting, data?.running])

  async function scan() {
    setMsg(null); setStarting(true)
    try { await api(`/discover/scan?market=${market}`, { method: 'POST' }); setTimeout(reload, 1500) } catch (e) { setMsg({ ok: false, text: (e as Error).message }); setStarting(false) }
    setTimeout(() => setStarting(false), 20000)
  }
  async function add(i: Item) {
    if (!confirm(market === 'US'
      ? `Add ${i.symbol} (${i.name}) to your watchlist? It will load 2 years of prices. US stocks get charts and prices only; the rules, setups and planner are built for Indian stocks.`
      : `Add ${i.symbol} (${i.name}) to your watchlist? It will load 2 years of prices and then go through the daily pipeline like your other stocks.`)) return
    setAdding(i.symbol); setMsg(null)
    try {
      const r = await api<{ symbol: string; next: string }>('/discover/add', { method: 'POST', body: JSON.stringify({ symbol: i.symbol, market }) })
      setMsg({ ok: true, text: `${r.symbol}: ${r.next}` }); reload()
    } catch (e) { setMsg({ ok: false, text: (e as Error).message }) }
    setAdding(null)
  }

  if (config.useMock) return (<><PageHeader title="Discover" /><Card><p className="text-sm text-slate-600">Discover works with live data only. Turn off sample mode to use it.</p></Card></>)

  return (
    <>
      <PageHeader title="Discover" sub={`${market === 'US' ? 'US' : 'Indian'} stocks in the news that are not on your watchlist yet.`}
        right={<button onClick={scan} disabled={running || data?.enabled === false} className="flex items-center gap-1.5 rounded-md border border-slate-300 px-3 py-2 text-sm transition hover:border-brand hover:text-brand active:scale-95 disabled:opacity-60"><RefreshCw size={14} className={running ? 'animate-spin' : ''} />{running ? 'Scanning…' : 'Scan now'}</button>} />

      <div role="tablist" className="mb-4 inline-flex rounded-lg bg-slate-100/70 p-1 ring-1 ring-slate-200/70">
        {([['IN', 'India'], ['US', 'US']] as [Market, string][]).map(([m, label]) => (
          <button key={m} role="tab" aria-selected={market === m} onClick={() => setMarket(m)}
            className={`rounded-md px-4 py-1.5 text-sm font-medium transition ${market === m ? 'bg-brand text-[#fff] shadow' : 'text-slate-500 hover:text-navy'}`}>{label}</button>
        ))}
      </div>

      <Card className="mb-6 p-4">
        <p className="text-sm text-slate-600">
          This page reads market-wide headlines from the last 3 days and lists companies with <b>good news from at least two outlets and no bad news</b>. Each one gets a quick chart check, so you can see whether the price agrees with the story.
          It is a list of stocks <b>worth a look</b>, not a buy signal: headlines are noisy and good news is often already in the price. Tap <b>Add</b> to send a stock through the full research pipeline, then judge it there.
          {market === 'US' && <> <b>US stocks:</b> the list is the S&amp;P 500 (about 500 large companies). Once added, a US stock gets charts and prices only, because the rules scanner, setups, planner and paper trading are built for Indian stocks.</>}
        </p>
      </Card>

      {msg && <div role="status" className={`mb-4 rounded-md px-3 py-2 text-sm ${msg.ok ? 'bg-green-50 text-green-700' : 'bg-red-50 text-red-700'}`}>{msg.text}</div>}

      <DataState loading={loading} error={error} onRetry={reload}>
        {data && (
          <>
            <p className="mb-3 text-xs text-slate-500">
              {data.generated_at ? `Last scan ${ago(data.generated_at)}: read ${data.headlines} headlines, checked against ${data.universe.toLocaleString('en-IN')} ${market === 'US' ? 'US' : 'NSE'} companies.` : 'No scan yet. Press Scan now.'}
              {data.error && ` The last scan failed: ${data.error}`}
            </p>
            {data.enabled === false && <Card className="mb-4 p-4"><p className="text-sm text-slate-600">The discovery scan is switched off (DISCOVER_ENABLED=false in the server settings).</p></Card>}
            {data.problem && <Card className="mb-4 p-4"><p className="text-sm text-amber-700">{data.problem}</p></Card>}
            {data.generated_at && !data.problem && data.items.length === 0 && (
              <Card className="p-4"><p className="text-sm text-slate-600">Nothing qualified right now: no company outside your watchlist had good news from two outlets without bad news. That is normal on quiet days.</p></Card>
            )}
            <div className="grid gap-4 lg:grid-cols-2">
              {data.items.map((i) => (
                <Card key={i.symbol} className="p-4">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div className="min-w-0">
                      <div className="font-bold text-navy">{i.symbol}</div>
                      <div className="truncate text-xs text-slate-500">{i.name}</div>
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge tone="green">{i.positive} good headlines · {i.sources} outlets</Badge>
                      <Badge tone={chartTone[i.chart.verdict]}>{chartText[i.chart.verdict]}{i.chart.met != null ? ` ${i.chart.met}/5` : ''}</Badge>
                    </div>
                  </div>

                  {i.chart.price != null && (
                    <div className="num mt-3 flex flex-wrap gap-x-5 gap-y-1 text-sm">
                      <span>{cur}{i.chart.price.toLocaleString(market === 'US' ? 'en-US' : 'en-IN')}</span>
                      <span className={colour(i.chart.change_pct)}>{pct(i.chart.change_pct)} today</span>
                      <span className={colour(i.chart.month_pct)}>{pct(i.chart.month_pct)} in a month</span>
                    </div>
                  )}
                  {i.chart.note && <p className="mt-2 rounded-md bg-amber-50 px-2 py-1 text-xs text-amber-700">{i.chart.note}</p>}
                  {i.chart.points.length > 0 && (
                    <ul className="mt-3 grid gap-1 text-xs text-slate-600">
                      {i.chart.points.map((p) => (
                        <li key={p.label} className="flex items-start gap-1.5">{p.ok ? <Check size={13} className="mt-0.5 shrink-0 text-up" /> : <X size={13} className="mt-0.5 shrink-0 text-down" />}<span>{p.label}</span></li>
                      ))}
                    </ul>
                  )}

                  <ul className="mt-3 space-y-1.5 border-t border-slate-200/60 pt-3 text-sm">
                    {i.headlines.map((h) => (
                      <li key={h.title}>
                        {h.url ? <a href={h.url} target="_blank" rel="noopener noreferrer" className="text-slate-700 hover:text-brand">{h.title}<ExternalLink size={11} className="ml-1 inline align-baseline" /></a> : <span className="text-slate-700">{h.title}</span>}
                        <span className="ml-2 text-[11px] text-slate-500">{h.source} · {ago(h.published)}</span>
                      </li>
                    ))}
                  </ul>

                  <button onClick={() => add(i)} disabled={adding !== null} className="mt-4 flex items-center gap-1.5 rounded-md border border-slate-300 px-3 py-1.5 text-sm font-medium transition hover:border-brand hover:text-brand active:scale-95 disabled:opacity-60">
                    {adding === i.symbol ? <RefreshCw size={14} className="animate-spin" /> : <Plus size={14} />}{adding === i.symbol ? 'Adding and loading prices…' : 'Add to watchlist'}
                  </button>
                </Card>
              ))}
            </div>
          </>
        )}
      </DataState>
    </>
  )
}
