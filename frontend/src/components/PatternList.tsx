import { Badge } from './ui'

export interface Pattern { name: string; bias: 'bullish' | 'bearish' | 'neutral'; date: string; strength: number; note: string; volume_ratio: number | null }

const tone = { bullish: 'green', bearish: 'red', neutral: 'amber' } as const
const day = (d: string) => new Date(d).toLocaleDateString('en-IN', { day: '2-digit', month: 'short' })

export function PatternChips({ items }: { items: Pattern[] }) {
  if (!items.length) return null
  return (
    <div className="mt-3 flex flex-wrap items-center gap-1.5 text-xs">
      <span className="text-slate-500">Candles:</span>
      {items.filter((p, i, a) => a.findIndex((q) => q.name === p.name) === i).slice(0, 3).map((p) => (
        <span key={p.name + p.date} title={`${p.note} (${day(p.date)}, strength ${p.strength}/100)`}><Badge tone={tone[p.bias]}>{p.name}</Badge></span>
      ))}
    </div>
  )
}

export function PatternList({ items }: { items: Pattern[] }) {
  if (!items.length) return <p className="text-sm text-slate-500">No clear candle pattern in this window. Small or context-free candles are ignored on purpose.</p>
  return (
    <ul className="divide-y divide-slate-200/60">
      {items.map((p) => (
        <li key={p.name + p.date} className="flex items-start gap-3 py-2.5 text-sm">
          <span className="num w-14 shrink-0 pt-0.5 text-xs text-slate-500">{day(p.date)}</span>
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2"><Badge tone={tone[p.bias]}>{p.name}</Badge>
              <span className="text-xs text-slate-500">strength {p.strength}/100{p.volume_ratio != null ? ` · volume ${p.volume_ratio}×` : ''}</span></div>
            <p className="mt-1 text-slate-600">{p.note}</p>
          </div>
        </li>
      ))}
    </ul>
  )
}
