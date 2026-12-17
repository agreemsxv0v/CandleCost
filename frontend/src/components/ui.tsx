import { useState, type ReactNode } from 'react'
import { usePrefs } from '../prefs'

export function T({ children }: { children: string }) {
  return <>{usePrefs().t(children)}</>
}
const tr = (n: ReactNode) => (typeof n === 'string' ? <T>{n}</T> : n)

export const inr = (n: number) => '₹' + n.toLocaleString('en-IN', { maximumFractionDigits: 2 })

export function Card({ title, right, children, className = '' }: { title?: ReactNode; right?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={`glass lift min-w-0 rounded-xl ${className}`}>
      {title && (
        <header className="flex items-center justify-between border-b border-slate-100 px-5 py-3">
          <h3 className="text-sm font-semibold text-navy">{tr(title)}</h3>
          {right}
        </header>
      )}
      <div className="p-4 sm:p-5">{children}</div>
    </section>
  )
}

export function PageHeader({ title, sub, right }: { title: string; sub?: string; right?: ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="text-2xl font-bold text-navy">{tr(title)}</h1>
        {sub && <p className="mt-1 text-sm text-slate-500">{tr(sub)}</p>}
      </div>
      {right}
    </div>
  )
}

const tones = {
  green: 'bg-green-50 text-green-700 ring-green-200',
  red: 'bg-red-50 text-red-700 ring-red-200',
  amber: 'bg-amber-50 text-amber-700 ring-amber-200',
  blue: 'bg-blue-50 text-blue-700 ring-blue-200',
  slate: 'bg-slate-100 text-slate-600 ring-slate-200',
}
export type Tone = keyof typeof tones
export function Badge({ tone = 'slate', children }: { tone?: Tone; children: ReactNode }) {
  return <span className={`inline-flex shrink-0 items-center whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset transition-transform hover:scale-105 ${tones[tone]}`}>{children}</span>
}

export const ruleTone = (r: string): Tone => (r === 'Pass' ? 'green' : r === 'Watch' ? 'amber' : 'red')

export function Stat({ label, value, sub, tone }: { label: string; value: ReactNode; sub?: string; tone?: 'up' | 'down' }) {
  return (
    <div className="glass lift rounded-xl p-4">
      <div className="text-xs font-medium uppercase tracking-wide text-slate-500">{tr(label)}</div>
      <div className={`num mt-1 text-2xl font-bold ${tone === 'up' ? 'text-up' : tone === 'down' ? 'text-down' : 'text-navy'}`}>{value}</div>
      {sub && <div className="mt-0.5 text-xs text-slate-500">{sub}</div>}
    </div>
  )
}

export function Tabs({ tabs, children }: { tabs: string[]; children: (active: string) => ReactNode }) {
  const [active, setActive] = useState(tabs[0])
  return (
    <div>
      <div className="mb-4 inline-flex rounded-lg bg-slate-200/60 p-1">
        {tabs.map((t) => (
          <button key={t} onClick={() => setActive(t)}
            className={`rounded-md px-4 py-1.5 text-sm font-medium transition active:scale-95 ${active === t ? 'bg-white text-navy shadow-sm' : 'text-slate-600 hover:text-navy'}`}>
            <T>{t}</T>
          </button>
        ))}
      </div>
      {children(active)}
    </div>
  )
}

export function Table({ head, children }: { head: string[]; children: ReactNode }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead>
          <tr className="border-b border-slate-200 text-xs uppercase tracking-wide text-slate-500">
            {head.map((h, i) => <th key={h + i} className="px-3 py-2 font-medium">{tr(h)}</th>)}
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100 [&_tr]:transition-colors [&_tr:hover]:bg-brand/5">{children}</tbody>
      </table>
    </div>
  )
}

export function Meter({ label, used, max, unit = '%' }: { label: string; used: number; max: number; unit?: string }) {
  const pct = Math.min(100, (used / max) * 100)
  const color = pct > 80 ? 'bg-down' : pct > 55 ? 'bg-warn' : 'bg-up'
  return (
    <div>
      <div className="mb-1 flex justify-between text-sm">
        <span className="text-slate-600">{tr(label)}</span>
        <span className="num font-medium text-navy">{used}{unit} / {max}{unit}</span>
      </div>
      <div className="h-2 rounded-full bg-slate-100"><div className={`h-2 rounded-full ${color}`} style={{ width: `${pct}%` }} /></div>
    </div>
  )
}

export const Mock = () => <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-amber-700">Sample data</span>

export const money = (n: number | null | undefined, currency = 'INR') =>
  n == null ? '–' : (currency === 'USD' ? '$' : '₹') + n.toLocaleString(currency === 'USD' ? 'en-US' : 'en-IN', { maximumFractionDigits: 2 })
