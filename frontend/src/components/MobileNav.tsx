import { Ellipsis, type LucideIcon } from 'lucide-react'
import { useEffect, useState } from 'react'
import { NavLink, useLocation } from 'react-router-dom'
import { usePrefs } from '../prefs'

export type NavItem = [string, string, LucideIcon]

/** Phone navigation: a bottom tab bar with the 4 main pages + a "More" sheet for the rest. */
export default function MobileNav({ items }: { items: NavItem[] }) {
  const { t } = usePrefs()
  const { pathname } = useLocation()
  const [more, setMore] = useState(false)
  useEffect(() => setMore(false), [pathname])
  const mainPaths = ['/', '/watchlist', '/planner', '/scorecard']
  const main = mainPaths.map((p) => items.find(([to]) => to === p)!).filter(Boolean)
  const rest = items.filter(([to]) => !mainPaths.includes(to))
  const moreActive = rest.some(([to]) => pathname.startsWith(to))
  const short = (s: string) => t(s).split(/[ &]/)[0]

  return (
    <div className="md:hidden">
      {more && (
        <div className="fixed inset-0 z-40 bg-black/40 backdrop-blur-sm" onClick={() => setMore(false)}>
          <div className="glass sheet-up absolute inset-x-3 bottom-[calc(4.5rem+env(safe-area-inset-bottom))] rounded-2xl p-2 shadow-2xl" onClick={(e) => e.stopPropagation()}>
            {rest.map(([to, label, Icon]) => (
              <NavLink key={to} to={to} className={({ isActive }) => `flex items-center gap-3 rounded-xl px-4 py-3 text-sm font-medium ${isActive ? 'bg-brand text-[#fff]' : 'text-slate-700 active:bg-slate-100'}`}>
                <Icon size={20} />{t(label)}
              </NavLink>
            ))}
          </div>
        </div>
      )}
      <nav className="glass fixed inset-x-0 bottom-0 z-50 grid grid-cols-5 !rounded-none !border-x-0 !border-b-0 px-1 pb-[env(safe-area-inset-bottom)]">
        {main.map(([to, label, Icon]) => (
          <NavLink key={to} to={to} end={to === '/'} className={({ isActive }) => `flex min-h-14 flex-col items-center justify-center gap-0.5 text-[10px] font-medium transition-colors ${isActive ? 'text-brand' : 'text-slate-500'}`}>
            {({ isActive }) => (<>
              <span className={`flex h-7 w-12 items-center justify-center rounded-full transition-all ${isActive ? 'bg-brand/15' : ''}`}><Icon size={20} /></span>
              <span className="max-w-full truncate">{short(label)}</span>
            </>)}
          </NavLink>
        ))}
        <button onClick={() => setMore(!more)} aria-expanded={more}
          className={`flex min-h-14 flex-col items-center justify-center gap-0.5 text-[10px] font-medium ${more || moreActive ? 'text-brand' : 'text-slate-500'}`}>
          <span className={`flex h-7 w-12 items-center justify-center rounded-full ${more || moreActive ? 'bg-brand/15' : ''}`}><Ellipsis size={20} /></span>
          {t('More')}
        </button>
      </nav>
    </div>
  )
}
