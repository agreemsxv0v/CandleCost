import { useEffect, useRef, useState } from 'react'
import { Compass, KeyRound, FlaskConical, Newspaper, BarChart3, Hourglass, HeartPulse, NotebookPen, Scale, ScanSearch, Search, Settings, Star, Target, type LucideIcon } from 'lucide-react'
import { NavLink, Outlet, useLocation } from 'react-router-dom'
import PasswordDialog from './PasswordDialog'
import CCLogo from './CCLogo'
import Wordmark from './Wordmark'
import CommandPalette from './CommandPalette'
import MarketStrip from './MarketStrip'
import MobileNav from './MobileNav'
import { languages, type Lang } from '../i18n'
import { config } from '../config'
import { useAuth } from '../auth'
import { usePrefs } from '../prefs'
import { useApi } from '../useApi'

const nav: [string, string, LucideIcon][] = [
  ['/', 'Today’s opportunities', Target],
  ['/brief', 'Daily brief', Newspaper],
  ['/watchlist', 'Watchlist', Star],
  ['/discover', 'Discover', Compass],
  ['/scanner', 'Rules scanner', ScanSearch],
  ['/planner', 'Trade planner & risk', Scale],
  ['/journal', 'Journal & review', NotebookPen],
  ['/paper', 'Paper trading', FlaskConical],
  ['/scorecard', 'Scorecard & models', BarChart3],
  ['/long-term', 'Long-term', Hourglass],
  ['/pipeline', 'Pipeline health', HeartPulse],
  ['/settings', 'Settings', Settings],
]

interface PipelineStatus { status: string; started_at: string | null; next: string | null; as_of: string | null }

// Sidebar status for live mode: the real result of the last price update.
function LiveStatus() {
  const { data } = useApi<PipelineStatus>('/pipeline/status')
  const fmt = (iso: string) => new Date(iso).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })
  const ok = data?.status === 'ok'
  const label = !data ? 'Checking…' : !data.started_at ? 'No update run yet' : ok ? 'Last update OK' : `Last update: ${data.status}`
  const when = data?.started_at ? fmt(data.started_at) : data?.next ? `Next: ${fmt(data.next)}` : ''
  return (
    <div>
      <div className="flex items-center gap-2"><span className={`h-2 w-2 rounded-full ${!data?.started_at ? 'bg-slate-400' : ok ? 'bg-green-400' : 'bg-amber-400'}`} />{label}</div>
      <div className="mt-1 text-slate-500">{when}{data?.as_of ? ` · prices to ${data.as_of.slice(5)}` : ''}</div>
    </div>
  )
}

export default function Layout() {
  const { user, logout } = useAuth()
  const { pathname } = useLocation()
  useEffect(() => { window.scrollTo({ top: 0 }) }, [pathname])
  const [menu, setMenu] = useState(false)
  const [pwOpen, setPwOpen] = useState(false)
  const [palette, setPalette] = useState(false)
  useEffect(() => {
    const h = (e: KeyboardEvent) => { if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); setPalette((p) => !p) } }
    window.addEventListener('keydown', h)
    return () => window.removeEventListener('keydown', h)
  }, [])
  const menuRef = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!menu) return
    const click = (e: MouseEvent) => { if (!menuRef.current?.contains(e.target as Node)) setMenu(false) }
    const key = (e: KeyboardEvent) => { if (e.key === 'Escape') setMenu(false) }
    document.addEventListener('mousedown', click)
    document.addEventListener('keydown', key)
    return () => { document.removeEventListener('mousedown', click); document.removeEventListener('keydown', key) }
  }, [menu])
  const { t, theme, toggleTheme, lang, setLang } = usePrefs()
  const [collapsed, setCollapsed] = useState(() => localStorage.getItem('cc-collapsed') === '1')
  useEffect(() => { localStorage.setItem('cc-collapsed', collapsed ? '1' : '0') }, [collapsed])
  useEffect(() => {
    const h = (e: KeyboardEvent) => { if (e.key === '[' && !(e.target instanceof HTMLInputElement || e.target instanceof HTMLSelectElement)) setCollapsed((c) => !c) }
    window.addEventListener('keydown', h)
    return () => window.removeEventListener('keydown', h)
  }, [])

  return (
    <div className="flex min-h-dvh">
      <aside className={`relative sticky top-0 hidden h-screen shrink-0 glass flex-col text-slate-600 transition-[width] duration-200 md:flex ${collapsed ? 'w-16' : 'w-60'}`}>
        <button onClick={() => setCollapsed(!collapsed)} aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'} title={collapsed ? 'Expand sidebar  [' : 'Collapse sidebar  ['}
          className="absolute -right-3 top-28 z-20 flex h-6 w-6 items-center justify-center rounded-full border border-slate-300 bg-white text-slate-500 shadow-md transition hover:scale-110 hover:border-brand hover:text-brand">
          <svg viewBox="0 0 24 24" className={`h-3.5 w-3.5 transition-transform duration-200 ${collapsed ? 'rotate-180' : ''}`} fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round"><path d="M15 18l-6-6 6-6" /></svg>
        </button>
        <div className={`flex items-center gap-1.5 py-4 ${collapsed ? 'justify-center px-2' : 'px-4'}`}>
          <span className="cc-hover shrink-0 transition-transform hover:scale-110"><CCLogo animate={false} className={collapsed ? 'h-5 w-11' : 'h-6 w-14'} /></span>
          {!collapsed && (
            <div className="min-w-0">
              <div className="leading-tight"><Wordmark className="text-xl" /></div>
              <div className="truncate text-xs text-slate-500">{t('Personal research tool')}</div>
            </div>
          )}
        </div>
        <nav className="flex-1 space-y-0.5 px-2">
          {nav.map(([to, label, Icon]) => (
            <NavLink key={to} to={to} end={to === '/'} viewTransition title={collapsed ? t(label) : undefined}
              className={({ isActive }) => `group relative flex items-center gap-3 rounded-md px-3 py-2 text-sm transition-all duration-150 ${collapsed ? 'justify-center' : 'hover:translate-x-0.5'} ${isActive ? 'text-[#fff]' : 'hover:bg-slate-100 hover:text-navy'}`}>
              {({ isActive }) => (<>
                {isActive && <span className="absolute inset-0 -z-0 rounded-md bg-brand shadow-lg shadow-brand/30" style={{ viewTransitionName: 'nav-pill' }} />}
                <Icon size={18} className="relative shrink-0 transition-transform duration-150 group-hover:scale-110" />
                {!collapsed && <span className="relative truncate">{t(label)}</span>}
              </>)}
            </NavLink>
          ))}
        </nav>
        {!collapsed && (
          <div className="m-3 rounded-lg bg-slate-100 p-3 text-xs">
            {config.useMock ? (
              <>
                <div className="flex items-center gap-2"><span className="h-2 w-2 rounded-full bg-green-400" />{t('Pipeline healthy')}</div>
                <div className="mt-1 text-slate-500">{t('Last run 7:24 PM IST')}</div>
              </>
            ) : <LiveStatus />}
          </div>
        )}
      </aside>

      <MobileNav items={nav} />
      <CommandPalette open={palette} onClose={() => setPalette(false)} pages={nav.map(([to, label]) => ({ to, label }))} />
      <div className="flex min-w-0 flex-1 flex-col">
        <div className="fixed inset-x-0 top-0 z-40 h-[env(safe-area-inset-top)] bg-slate-50 md:hidden" />
        <header className="sticky top-[env(safe-area-inset-top)] z-30">
        <div className="flex flex-wrap items-center justify-between gap-2 glass relative z-10 px-4 py-1.5 text-xs text-slate-500">
          <span className="flex items-center gap-0.5"><span className="md:hidden"><CCLogo animate={false} className="h-5 w-11" /></span><span className="hidden sm:inline">{config.useMock ? t('Thu 17 Dec 2026 · NSE closed · Nifty 50 above 50-day average') : `${new Date().toLocaleDateString('en-IN', { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric' })} · end-of-day prices`}</span><span className="sm:hidden"><Wordmark className="text-base" /></span></span>
          <div className="flex items-center gap-2">
            <span className="hidden rounded bg-amber-100 px-2 py-0.5 font-semibold text-amber-700 lg:inline">{config.useMock ? t('UI preview: all numbers are random sample data') : t('Live: real prices and your own records')}</span>
            <button onClick={() => setPalette(true)} aria-label={t('Search')}
              className="flex h-7 items-center gap-2 rounded-md border border-slate-300 px-2 text-slate-500 hover:bg-slate-100 hover:text-brand">
              <Search size={14} /><span className="hidden text-xs sm:inline">{t('Search')}</span>
              <kbd className="hidden rounded border border-slate-300 px-1 text-[10px] sm:inline">Ctrl K</kbd>
            </button>
            <button onClick={() => setLang(languages[(languages.findIndex((l) => l.code === lang) + 1) % languages.length].code as Lang)} aria-label="Language" title="Language"
              className="h-7 rounded-md border border-slate-300 px-2 text-xs font-medium text-slate-600 hover:bg-slate-100 hover:text-brand">
              {languages.find((l) => l.code === lang)?.label}
            </button>
            <button onClick={toggleTheme} aria-label={theme === 'dark' ? t('Light') : t('Dark')} title={theme === 'dark' ? t('Light') : t('Dark')}
              className="flex h-7 w-7 items-center justify-center rounded-md border border-slate-300 text-slate-500 hover:bg-slate-100 hover:text-brand">
              {theme === 'dark' ? (
                <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"><circle cx="12" cy="12" r="4" /><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" /></svg>
              ) : (
                <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z" /></svg>
              )}
            </button>
            <div ref={menuRef} className="relative">
              <button onClick={() => setMenu(!menu)} aria-haspopup="menu" aria-expanded={menu}
                className="flex h-7 items-center gap-1.5 rounded-md border border-slate-300 pl-1 pr-2 text-slate-600 hover:bg-slate-100">
                <span className="flex h-5 w-5 items-center justify-center rounded-full bg-brand text-[10px] font-bold uppercase text-[#fff]">{user.charAt(0)}</span>
                <span className="hidden text-xs font-medium sm:inline">{user}</span>
                <svg viewBox="0 0 24 24" className={`h-3 w-3 transition-transform ${menu ? 'rotate-180' : ''}`} fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round"><path d="M6 9l6 6 6-6" /></svg>
              </button>
              {menu && (
                <div role="menu" className="glass absolute right-0 top-9 z-50 w-48 rounded-lg p-1.5 shadow-xl">
                  <div className="px-2.5 py-2">
                    <div className="text-[10px] uppercase tracking-wide text-slate-500">{t('Signed in as')}</div>
                    <div className="truncate text-sm font-semibold text-navy">{user}</div>
                  </div>
                  <div className="my-1 border-t border-slate-200" />
                  {!config.useMock && (
                    <button role="menuitem" onClick={() => { setMenu(false); setPwOpen(true) }} className="flex w-full items-center gap-2 rounded-md px-2.5 py-2 text-left text-sm text-navy hover:bg-slate-100">
                      <KeyRound className="h-4 w-4 shrink-0" />{t('Password & security')}
                    </button>
                  )}
                  <div className="my-1 border-t border-slate-200" />
                  <button role="menuitem" onClick={logout} className="flex w-full items-center gap-2 rounded-md px-2.5 py-2 text-left text-sm text-down hover:bg-red-50">
                    <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9" /></svg>
                    {t('Logout')}
                  </button>
                </div>
              )}
            </div>
          </div>
        </div>
        <MarketStrip />
        </header>
        <main className="mx-auto w-full max-w-7xl flex-1 p-3 sm:p-4"><div key={pathname} className="stagger" style={{ viewTransitionName: 'page' }}><Outlet /></div></main>
        {pwOpen && <PasswordDialog onClose={() => setPwOpen(false)} />}
        <footer className="glass mb-[calc(3.5rem+env(safe-area-inset-bottom))] px-6 py-3 text-center text-xs text-slate-500 md:mb-0">
          {t('Personal research tool. Predictions are experimental and often wrong. Not investment advice.')}
        </footer>
      </div>
    </div>
  )
}
