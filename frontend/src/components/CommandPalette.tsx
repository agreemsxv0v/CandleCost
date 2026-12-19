import { CornerDownLeft, FileText, Search, TrendingUp } from 'lucide-react'
import { useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { usePrefs } from '../prefs'
import { config } from '../config'
import { useApi } from '../useApi'
import { stocks as mockStocks } from '../mock/data'

export interface PaletteItem { to: string; label: string }

export default function CommandPalette({ open, onClose, pages }: { open: boolean; onClose: () => void; pages: PaletteItem[] }) {
  const { t } = usePrefs()
  const nav = useNavigate()
  const [q, setQ] = useState('')
  const [idx, setIdx] = useState(0)
  const input = useRef<HTMLInputElement>(null)
  // live mode searches your real watchlist; the sample list is only for the offline demo
  const live = useApi<{ symbol: string; exchange: string; name: string; sector: string }[]>(config.useMock ? null : '/stocks')
  const stocks = useMemo(() => config.useMock ? mockStocks.map((s) => ({ ticker: s.ticker, name: s.name, sector: s.sector })) : (live.data ?? []).map((s) => ({ ticker: s.symbol, name: s.name, sector: s.sector })), [live.data])

  const items = useMemo(() => {
    const all = [
      ...pages.map((p) => ({ kind: 'page' as const, to: p.to, title: t(p.label), sub: 'Page' })),
      ...stocks.map((s) => ({ kind: 'stock' as const, to: `/stock/${s.ticker}`, title: s.ticker, sub: `${s.name} · ${s.sector}` })),
    ]
    const n = q.trim().toLowerCase()
    return (n ? all.filter((i) => (i.title + ' ' + i.sub).toLowerCase().includes(n)) : all).slice(0, 9)
  }, [q, pages, t, stocks])

  useEffect(() => { if (open) { setQ(''); setIdx(0); setTimeout(() => input.current?.focus(), 30) } }, [open])
  useEffect(() => setIdx(0), [q])
  if (!open) return null

  const go = (to: string) => { nav(to); onClose() }
  const onKey = (e: React.KeyboardEvent) => {
    if (e.key === 'Escape') onClose()
    else if (e.key === 'ArrowDown') { e.preventDefault(); setIdx((i) => Math.min(items.length - 1, i + 1)) }
    else if (e.key === 'ArrowUp') { e.preventDefault(); setIdx((i) => Math.max(0, i - 1)) }
    else if (e.key === 'Enter' && items[idx]) go(items[idx].to)
  }

  return (
    <div className="fixed inset-0 z-[100] flex items-start justify-center bg-black/40 p-4 pt-[14vh] backdrop-blur-sm" onMouseDown={onClose}>
      <div className="glass page-enter w-full max-w-lg overflow-hidden rounded-2xl shadow-2xl" onMouseDown={(e) => e.stopPropagation()} onKeyDown={onKey}>
        <div className="flex items-center gap-3 border-b border-slate-200 px-4 py-3">
          <Search size={18} className="text-slate-400" />
          <input ref={input} value={q} onChange={(e) => setQ(e.target.value)} placeholder={t('Search pages and stocks…')}
            className="w-full !bg-transparent text-sm outline-none placeholder:text-slate-400" />
          <kbd className="hidden rounded border border-slate-300 px-1.5 py-0.5 text-[10px] text-slate-500 md:inline">Esc</kbd>
        </div>
        <ul className="max-h-80 overflow-y-auto p-1.5">
          {items.length === 0 && <li className="px-3 py-6 text-center text-sm text-slate-500">{t('No results')}</li>}
          {items.map((it, i) => (
            <li key={it.to}>
              <button onClick={() => go(it.to)} onMouseEnter={() => setIdx(i)}
                className={`flex w-full items-center gap-3 rounded-lg px-3 py-2 text-left text-sm transition-colors ${i === idx ? 'bg-brand text-[#fff]' : 'text-slate-700'}`}>
                {it.kind === 'stock' ? <TrendingUp size={16} /> : <FileText size={16} />}
                <span className="font-medium">{it.title}</span>
                <span className={`truncate text-xs ${i === idx ? 'text-[#dbeafe]' : 'text-slate-500'}`}>{it.sub}</span>
                {i === idx && <CornerDownLeft size={14} className="ml-auto shrink-0" />}
              </button>
            </li>
          ))}
        </ul>
        <div className="hidden gap-4 border-t border-slate-200 px-4 py-2 text-[11px] text-slate-500 md:flex"><span>↑↓ {t('navigate')}</span><span>↵ {t('open')}</span></div>
      </div>
    </div>
  )
}
