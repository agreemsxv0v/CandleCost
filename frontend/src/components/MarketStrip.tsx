import type { ReactNode } from 'react'
import { TrendingDown, TrendingUp } from 'lucide-react'
import { config } from '../config'
import { useApi } from '../useApi'
import { indices } from '../mock/data'
import { Sparkline } from './Visuals'

export interface IndexRow { symbol: string; name: string; value: number; change_pct: number; spark: number[]; above50?: boolean | null; above200?: boolean | null; from_high_pct?: number }
interface Row { symbol: string; price: number | null; change_pct: number | null; currency: string }

function Change({ v, invert = false }: { v: number; invert?: boolean }) {
  const up = v >= 0
  return <span className={`flex items-center gap-0.5 font-medium ${up !== invert ? 'text-up' : 'text-down'}`}>{up ? <TrendingUp size={11} /> : <TrendingDown size={11} />}{up ? '+' : ''}{v}%</span>
}

function Item({ i }: { i: (typeof indices)[number] }) {
  const up = i.change >= 0
  return (
    <div className="flex items-center gap-2.5 border-r border-slate-200/70 px-4 py-1.5">
      <div>
        <div className="text-[10px] font-semibold tracking-wide text-slate-500">{i.name}</div>
        <div className="num flex items-center gap-1.5 text-xs"><b className="text-navy">{i.value.toLocaleString('en-IN')}</b><Change v={i.change} /></div>
      </div>
      <Sparkline data={i.spark} color={up ? '#16a34a' : '#dc2626'} width={46} height={20} />
    </div>
  )
}

function Frame({ children }: { children: ReactNode }) {
  return (
    <div className="glass relative z-0 overflow-hidden !border-x-0 !border-t-0 !shadow-none">
      <div className="marquee">{[0, 1].map((k) => <div key={k} className="flex shrink-0" aria-hidden={k === 1}>{children}</div>)}</div>
    </div>
  )
}

// Live mode: real index levels from Upstox first, then your watchlist's biggest movers (from stored closing prices).
function WatchlistStrip() {
  const { data } = useApi<Row[]>('/stocks')
  const idx = useApi<IndexRow[]>('/market/indices').data ?? []
  const movers = (data ?? []).filter((r) => r.change_pct != null && r.price != null).sort((a, b) => Math.abs(b.change_pct!) - Math.abs(a.change_pct!)).slice(0, 12)
  if (!movers.length && !idx.length) return <div className="glass !border-x-0 !border-t-0 !shadow-none px-4 py-2 text-[11px] text-slate-500">Biggest movers from your watchlist appear here once you add stocks.</div>
  return (
    <Frame>
      {idx.map((i) => (
        <div key={i.symbol} className="flex items-center gap-2.5 border-r border-slate-200/70 px-4 py-1.5">
          <div>
            <div className="text-[10px] font-semibold tracking-wide text-slate-500">{i.name.toUpperCase()}</div>
            <div className="num flex items-center gap-1.5 text-xs"><b className="text-navy">{i.value.toLocaleString('en-IN', { maximumFractionDigits: 2 })}</b><Change v={i.change_pct} invert={i.symbol === 'INDIAVIX'} /></div>
          </div>
          <Sparkline data={i.spark} color={(i.change_pct >= 0) !== (i.symbol === 'INDIAVIX') ? '#16a34a' : '#dc2626'} width={46} height={20} />
        </div>
      ))}
      {movers.length > 0 && <div className="flex items-center border-r border-slate-200/70 px-4 py-1.5 text-[10px] font-semibold uppercase tracking-wide text-slate-500">Biggest movers · last close</div>}
      {movers.map((m) => (
        <div key={m.symbol} className="flex items-center gap-2.5 border-r border-slate-200/70 px-4 py-1.5">
          <div>
            <div className="text-[10px] font-semibold tracking-wide text-slate-500">{m.symbol}</div>
            <div className="num flex items-center gap-1.5 text-xs"><b className="text-navy">{m.price!.toLocaleString('en-IN', { maximumFractionDigits: 2 })}</b><Change v={m.change_pct!} /></div>
          </div>
        </div>
      ))}
    </Frame>
  )
}

export default function MarketStrip() {
  if (!config.useMock) return <WatchlistStrip />
  return <Frame>{indices.map((i) => <Item key={i.name} i={i} />)}</Frame>
}
