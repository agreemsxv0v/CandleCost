import { NewsList, type NewsFlagData, type NewsItem } from '../components/NewsFlag'
import { PatternList, type Pattern } from '../components/PatternList'
import { RefreshCw } from 'lucide-react'
import { useState } from 'react'
import { useParams } from 'react-router-dom'
import { api } from '../api'
import CandleChart from '../components/CandleChart'
import ChartTypeToggle, { useChartType } from '../components/ChartTypeToggle'
import DataState from '../components/DataState'
import { Badge, Card, PageHeader, T, money } from '../components/ui'
import type { Candle } from '../mock/data'
import { useApi } from '../useApi'

const RANGES: [string, number][] = [['1D', 2], ['1W', 5], ['1M', 21], ['3M', 63], ['6M', 126], ['1Y', 252], ['2Y', 504], ['ALL', Infinity]]

interface Summary { symbol: string; exchange: string; name: string; sector: string; currency: string; price: number | null; change_pct: number | null; as_of: string | null }
type Row = Candle & { sma20: number | null; sma50: number | null; sma150: number | null; sma200: number | null; rsi14: number | null; atr14: number | null; macd: number | null; macd_signal: number | null; vol_avg20: number | null }

export default function StockDetailLive() {
  const { ticker = '' } = useParams()
  const info = useApi<Summary>(`/stocks/${ticker}`)
  const pats = useApi<{ patterns: Pattern[] }>(`/stocks/${ticker}/patterns?days=60`)
  const nws = useApi<{ enabled: boolean; checked_at: string | null; error: string | null; summary: NewsFlagData | null; items: NewsItem[] }>(`/news/${ticker}`)
  const px = useApi<{ candles: Row[]; currency: string }>(`/stocks/${ticker}/candles?range=all`)
  const [range, setRange] = useState('1Y')
  const [ctype, setCtype] = useChartType()
  const [clean, setClean] = useState(false)
  const [refreshing, setRefreshing] = useState(false)
  const [note, setNote] = useState<string | null>(null)

  async function refresh() {
    setRefreshing(true); setNote(null)
    try {
      const r = await api<{ inserted: number; updated: number; issues: string[] }>(`/stocks/${ticker}/refresh`, { method: 'POST' })
      setNote(`Updated: ${r.inserted} new, ${r.updated} changed day(s).${r.issues.length ? ' Notes: ' + r.issues.join('; ') : ''}`)
      info.reload(); px.reload()
    } catch (e) { setNote((e as Error).message) }
    setRefreshing(false)
  }

  const s = info.data
  const rows = px.data?.candles ?? []
  const last = rows[rows.length - 1]
  const cur = s?.currency ?? 'INR'
  const fmt = (n: number | null | undefined, d = 2) => (n == null ? '–' : n.toFixed(d))
  const stats: [string, string, string][] = last ? [
    ['RSI (14)', fmt(last.rsi14, 1), last.rsi14 == null ? '' : last.rsi14 > 70 ? 'Overbought' : last.rsi14 < 30 ? 'Oversold' : 'Neutral'],
    ['ATR (14)', money(last.atr14, cur), 'Typical daily range'],
    ['20-day average', money(last.sma20, cur), last.sma20 == null ? '' : last.close > last.sma20 ? 'Price above' : 'Price below'],
    ['50-day average', money(last.sma50, cur), last.sma50 == null ? '' : last.close > last.sma50 ? 'Price above' : 'Price below'],
    ['150-day average', money(last.sma150, cur), last.sma150 == null ? '' : last.close > last.sma150 ? 'Price above' : 'Price below'],
    ['200-day average', money(last.sma200, cur), last.sma200 == null ? '' : last.close > last.sma200 ? 'Price above' : 'Price below'],
    ['MACD', fmt(last.macd), last.macd != null && last.macd_signal != null ? (last.macd > last.macd_signal ? 'Above signal' : 'Below signal') : ''],
    ['Volume vs 20-day', last.vol_avg20 ? `${(last.volume / last.vol_avg20).toFixed(2)}x` : '–', 'Today ÷ average'],
  ] : []

  return (
    <DataState loading={info.loading || px.loading} error={info.error || px.error} onRetry={() => { info.reload(); px.reload() }}>
      {s && (
        <>
          <PageHeader title={`${s.symbol} · ${s.name}`} sub={`${s.sector || '—'} · ${s.exchange}`}
            right={<div className="text-right"><div className="num text-2xl font-bold text-navy">{money(s.price, cur)}</div>
              <div className={`num text-sm ${(s.change_pct ?? 0) >= 0 ? 'text-up' : 'text-down'}`}>{s.change_pct == null ? '' : `${s.change_pct >= 0 ? '+' : ''}${s.change_pct}% today`}</div>
              <div className="text-[11px] text-slate-400">As of {s.as_of}</div></div>} />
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
            <CandleChart type={ctype} candles={rows} clean={clean} markers={false} days={RANGES.find(([k]) => k === range)![1]} height={window.innerWidth < 640 ? 300 : 420} />
            <div className="mt-2 flex flex-wrap items-center gap-4 text-xs text-slate-500">
              
              <button onClick={refresh} disabled={refreshing} className="ml-auto flex items-center gap-1.5 rounded-md border border-slate-300 px-2.5 py-1 text-xs hover:bg-slate-100 disabled:opacity-60">
                <RefreshCw size={12} className={refreshing ? 'animate-spin' : ''} />{refreshing ? 'Updating…' : 'Update prices'}
              </button>
            </div>
            {note && <div role="status" className="mt-2 rounded-md bg-slate-100 px-3 py-2 text-xs text-slate-600">{note}</div>}
          </Card>

          <Card title="Indicators (latest close)" className="mt-6" right={<Badge tone="green">Live data</Badge>}>
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              {stats.map(([k, v, sub]) => (
                <div key={k} className="rounded-lg bg-slate-50/70 p-3 ring-1 ring-slate-200/70">
                  <div className="text-[11px] font-medium uppercase tracking-wide text-slate-500">{k}</div>
                  <div className="num text-lg font-bold text-navy">{v}</div>
                  <div className="text-[11px] text-slate-500">{sub}</div>
                </div>
              ))}
            </div>
          </Card>
          <Card title="Candle patterns (last 60 days)" className="mt-6"><DataState loading={pats.loading} error={pats.error} onRetry={pats.reload}><PatternList items={pats.data?.patterns ?? []} /></DataState></Card>
          <Card title="News (last 3 days)" className="mt-6" right={nws.data?.summary ? <Badge tone={{ caution: 'red', good: 'green', mixed: 'amber', quiet: 'slate' }[nws.data.summary.flag] as 'red' | 'green' | 'amber' | 'slate'}>{{ caution: 'Negative news', good: 'Positive news', mixed: 'Mixed news', quiet: 'Quiet' }[nws.data.summary.flag]}</Badge> : undefined}>
            <DataState loading={nws.loading && !nws.data} error={nws.error} onRetry={nws.reload}>
              {nws.data && !nws.data.enabled && <p className="text-sm text-slate-500">The news check is switched off (NEWS_ENABLED=false in backend/.env).</p>}
              {nws.data?.error && <p role="alert" className="mb-2 rounded-md bg-amber-50 px-3 py-2 text-sm text-amber-800">{nws.data.error}</p>}
              {nws.data?.enabled !== false && <NewsList items={nws.data?.items ?? []} />}
              <p className="mt-3 text-xs text-slate-500">A flag to read the story, not a prediction. Scored by a simple word list, so it can miss context or be wrong. It never changes the rules, setups or risk card. Source: Google News headlines.</p>
            </DataState>
          </Card>
        </>
      )}
    </DataState>
  )
}
