import { ExternalLink } from 'lucide-react'
import { Badge, type Tone } from './ui'

export interface NewsFlagData { flag: 'caution' | 'good' | 'mixed' | 'quiet'; headlines: number; negative: number; positive: number; top: string[]; checked_at?: string }
export interface NewsItem { title: string; source: string; published: string; url: string | null; score: number; label: 'neg' | 'pos' | 'neutral'; roundup: boolean; tags: string[] }

const tone: Record<NewsFlagData['flag'], Tone> = { caution: 'red', good: 'green', mixed: 'amber', quiet: 'slate' }
const text: Record<NewsFlagData['flag'], string> = { caution: 'Negative news', good: 'Positive news', mixed: 'Mixed news', quiet: 'Quiet' }

/** A small flag next to a stock. Quiet is shown nowhere (no news is the normal case). A flag, never a prediction. */
export function NewsChip({ news }: { news?: NewsFlagData | null }) {
  if (!news || news.flag === 'quiet') return null
  return (
    <div className="mt-3 flex flex-wrap items-center gap-1.5 text-xs">
      <span className="text-slate-500">News:</span>
      <span title={(news.top.length ? news.top.join('\n') + '\n' : '') + 'A flag from headline words, not a prediction. Open the stock to read them.'}><Badge tone={tone[news.flag]}>{text[news.flag]}</Badge></span>
      {news.top[0] && <span className="min-w-0 flex-1 truncate text-slate-500">{news.top[0]}</span>}
    </div>
  )
}

const when = (iso: string) => new Date(iso).toLocaleString('en-IN', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' })
const itemTone: Record<NewsItem['label'], Tone> = { neg: 'red', pos: 'green', neutral: 'slate' }
const itemText: Record<NewsItem['label'], string> = { neg: 'negative', pos: 'positive', neutral: 'neutral' }

export function NewsList({ items }: { items: NewsItem[] }) {
  if (!items.length) return <p className="text-sm text-slate-500">No recent headlines found for this stock.</p>
  return (
    <ul className="divide-y divide-slate-200/60">
      {items.map((n, i) => (
        <li key={i} className="flex items-start gap-3 py-2.5 text-sm">
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone={n.roundup ? 'slate' : itemTone[n.label]}>{n.roundup ? 'roundup' : itemText[n.label]}</Badge>
              <span className="text-xs text-slate-500">{n.source ? `${n.source} · ` : ''}{when(n.published)}</span>
            </div>
            <p className="mt-1 break-words text-slate-700">
              {n.url ? <a href={n.url} target="_blank" rel="noopener noreferrer" className="hover:text-brand hover:underline">{n.title}<ExternalLink size={12} className="ml-1 inline align-baseline text-slate-400" /></a> : n.title}
            </p>
            {n.tags.length > 0 && <p className="mt-0.5 text-xs text-slate-500">words counted: {n.tags.join(', ')}</p>}
          </div>
        </li>
      ))}
    </ul>
  )
}
