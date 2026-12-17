import { ArrowUpRight, ShieldCheck, Sparkles, Target } from 'lucide-react'
import { Link } from 'react-router-dom'
import { Badge, Card, PageHeader, T, Tabs, inr } from '../components/ui'
import { CountUp, Gauge, MiniCandles, Sparkline, VoteDots } from '../components/Visuals'
import { usePrefs } from '../prefs'
import { equityValues, funnel, getStock, longTerm, marketMood, opportunities, thesisAlerts } from '../mock/data'

function Funnel() {
  const max = funnel[0].value
  return (
    <div className="space-y-2">
      {funnel.map((f) => (
        <div key={f.label} className="flex items-center gap-3 text-sm">
          <div className="w-44 text-slate-600">{f.label}</div>
          <div className="h-6 flex-1 rounded bg-slate-100">
            <div title={`${f.label}: ${f.value} of ${max}`} className="flex h-6 cursor-pointer items-center rounded bg-brand px-2 text-xs font-semibold text-[#fff] transition-all duration-150 hover:brightness-125 hover:shadow-lg" style={{ width: `${Math.max(6, (f.value / max) * 100)}%` }}>{f.value}</div>
          </div>
        </div>
      ))}
    </div>
  )
}

function Hero() {
  const { t, lang } = usePrefs()
  const h = new Date().getHours()
  const greet = h < 12 ? 'Good morning' : h < 17 ? 'Good afternoon' : 'Good evening'
  const kpis: [string, React.ReactNode, string][] = [
    ['Opportunities', <CountUp key="o" value={opportunities.length} />, 'max 10 per day'],
    ['Live hit rate', <CountUp key="h" value={54.6} decimals={1} suffix="%" />, '412 predictions scored'],
    ['Open risk', <CountUp key="r" value={1.98} decimals={2} suffix="%" />, 'limit 5%'],
  ]
  return (
    <div className="glass relative mb-6 overflow-hidden rounded-2xl p-4 sm:p-6">
      <div className="pointer-events-none absolute -right-24 -top-24 h-72 w-72 rounded-full bg-brand/20 blur-3xl" />
      <div className="relative grid gap-6 lg:grid-cols-5">
        <div className="lg:col-span-3">
          <div className="flex flex-wrap items-center gap-2 text-sm text-slate-500">
            <Sparkles size={16} className="text-brand" /> {t(greet)}
            <span className="inline-flex items-center gap-1.5 rounded-full bg-green-50 px-2.5 py-0.5 text-xs font-semibold text-green-700 ring-1 ring-inset ring-green-200">
              <ShieldCheck size={12} /> {t(marketMood.label)} · {marketMood.score}/100
            </span>
          </div>
          <div className="mt-3 text-xs font-medium uppercase tracking-wide text-slate-500">{t('Paper equity')}</div>
          <div className="num flex flex-wrap items-baseline gap-3">
            <span className="text-3xl font-bold text-navy sm:text-4xl"><CountUp value={204180} prefix="₹" /></span>
            <span className="text-sm font-semibold text-up">+2.1% · 30d</span>
          </div>
          <div className="mt-3 h-20 w-full"><Sparkline data={equityValues} color="#1d6fe8" width={520} height={80} fill strokeWidth={2.2} responsive /></div>
          <p className="mt-1 text-xs text-slate-500">{marketMood.detail}</p>
        </div>
        <div className="grid grid-cols-3 gap-2 sm:gap-3 lg:col-span-2 lg:grid-cols-1">
          {kpis.map(([label, val, sub]) => (
            <div key={label} className="lift rounded-xl bg-slate-50/70 p-2.5 ring-1 ring-slate-200/70 sm:p-3.5">
              <div className="truncate text-[10px] font-medium uppercase tracking-wide text-slate-500 sm:text-[11px]"><T>{label}</T></div>
              <div className="num text-xl font-bold text-navy sm:text-2xl">{val}</div>
              <div className="hidden text-xs text-slate-500 sm:block">{sub}</div>
            </div>
          ))}
        </div>
      </div>
      <span className="sr-only">{lang}</span>
    </div>
  )
}

export default function Today() {
  return (
    <>
      <PageHeader title="Today’s opportunities" sub="Published 7:24 PM IST · every stock below passed all nine checks in the same run · sitting out is a valid decision" />
      <Hero />
      <Tabs tabs={['Swing (daily)', 'Long-term (weekly)']}>
        {(tab) => tab.startsWith('Swing') ? (
          <div className="grid gap-4 xl:grid-cols-2">
            {opportunities.map((o, i) => {
              const s = getStock(o.ticker); const c = o.card
              return (
                <Card key={o.ticker}>
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-xs font-semibold text-slate-400">#{i + 1}</span>
                        <Link to={`/stock/${o.ticker}`} className="group flex items-center gap-1 text-lg font-bold text-navy hover:text-brand">{o.ticker}<ArrowUpRight size={15} className="opacity-0 transition group-hover:opacity-100" /></Link>
                        <Badge tone="blue">{o.setup}</Badge>
                        <Badge tone={o.confidence === 'High' ? 'green' : 'amber'}>{o.confidence} confidence</Badge>
                      </div>
                      <div className="text-xs text-slate-500">{s.name} · {s.sector}</div>
                    </div>
                    <div className="shrink-0 text-right">
                      <div className="num text-lg font-semibold">{inr(s.price)}</div>
                      <div className={`num text-xs ${s.changePct >= 0 ? 'text-up' : 'text-down'}`}>{s.changePct >= 0 ? '+' : ''}{s.changePct}%</div>
                    </div>
                  </div>

                  <div className="mt-4 flex items-center gap-3 sm:gap-4">
                    <Gauge value={o.prob} label={`Chance ${(o.prob * 100).toFixed(0)}%`} />
                    <div className="min-w-0 flex-1">
                      <p className="text-sm text-slate-600">{o.reading}</p>
                      <div className="mt-2 flex flex-wrap items-center gap-2 text-xs text-slate-500">
                        <VoteDots yes={o.votes[0]} total={o.votes[1]} /><span>{o.votes[0]}/{o.votes[1]} models</span>
                        <span>·</span><span>Past: {o.hitRate}</span>
                      </div>
                    </div>
                    <div className="hidden sm:block"><MiniCandles ticker={o.ticker} /></div>
                  </div>

                  <div className="mt-4 grid grid-cols-2 gap-2 rounded-lg bg-slate-50 p-3 text-center text-sm sm:grid-cols-4">
                    {[['Entry', inr(c.entry)], ['Stop', inr(c.stop)], ['Target', inr(c.target)], ['Shares', c.shares]].map(([k, v]) => (
                      <div key={String(k)}><div className="text-xs text-slate-500">{k}</div><div className="num font-semibold text-navy">{v}</div></div>
                    ))}
                  </div>
                  <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500">
                    <span>Max loss {inr(c.maxLoss)} ({c.maxLossPct}%) · R:R {c.rr}:1 · position {c.positionPct}%</span>
                    <Link to={`/planner?ticker=${o.ticker}`} className="flex shrink-0 items-center gap-1.5 rounded-md bg-brand px-3 py-1.5 font-medium text-[#fff] transition hover:-translate-y-0.5 hover:shadow-lg hover:brightness-110 active:scale-95"><Target size={13} /><T>Plan this trade</T></Link>
                  </div>
                </Card>
              )
            })}
          </div>
        ) : (
          <div className="grid gap-4 lg:grid-cols-3">
            <Card title="Long-term candidates" className="lg:col-span-2">
              <div className="space-y-3">
                {longTerm.map((l) => (
                  <div key={l.ticker} className="rounded-lg border border-slate-100 p-3">
                    <div className="flex items-center gap-2">
                      <Link to={`/stock/${l.ticker}`} className="font-bold text-navy hover:text-brand">{l.ticker}</Link>
                      <Badge tone={l.direction === 'Improving' ? 'green' : 'blue'}>{l.direction}</Badge>
                      <Badge tone={l.valuation === 'Cheap' ? 'green' : 'slate'}>{l.valuation}</Badge>
                      <span className="ml-auto num text-sm text-slate-600">Base case {l.base}% a year</span>
                    </div>
                    <p className="mt-1 text-sm text-slate-500">{l.thesis}</p>
                  </div>
                ))}
              </div>
            </Card>
            <Card title="Thesis alerts">
              <div className="space-y-3 text-sm">
                {thesisAlerts.map((a) => (
                  <div key={a.ticker} className={`rounded-lg p-3 ${a.level === 'warn' ? 'bg-amber-50 text-amber-800' : 'bg-green-50 text-green-800'}`}>
                    <b>{a.ticker}</b>: {a.text}
                  </div>
                ))}
              </div>
            </Card>
          </div>
        )}
      </Tabs>
      <Card title="Where stocks dropped out today" className="mt-6"><Funnel /></Card>
    </>
  )
}
