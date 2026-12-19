import { Play, RefreshCw } from 'lucide-react'
import { useEffect, useState } from 'react'
import { api } from '../api'
import DataState from '../components/DataState'
import { Badge, Card, PageHeader, Table, type Tone } from '../components/ui'
import { useApi } from '../useApi'

type State = 'pass' | 'degraded' | 'fail' | 'skip'
interface Run { id: number; trigger: string; started_at: string; duration_s: number | null; status: string; updated: number; failed: string[]; source: string }
interface Stage { key: string; name: string; status: 'ok' | 'degraded' | 'failed' | 'skipped'; detail: string; attempts: number; seconds: number }
interface Gate { blocked: boolean; reasons: string[]; freshness: { newest: string | null; behind: number | null; stale: boolean } }
interface Data {
  daily: { stages: Stage[]; finished_at: string | null; gate: Gate }
  stages: string[]; as_of: string | null; upstox_configured: boolean; running: boolean
  grid: { symbol: string; exchange: string; row: State[]; notes: string[] }[]
  sources: { name: string; candles: number; latest: string }[]
  jobs: { name: string; when: string; enabled: boolean; next: string | null }[]
  runs: Run[]
}
const cell: Record<State, string> = { pass: 'bg-green-500', degraded: 'bg-amber-400', fail: 'bg-red-500', skip: 'bg-slate-200' }
const stageTone: Record<Stage['status'], Tone> = { ok: 'green', degraded: 'amber', failed: 'red', skipped: 'slate' }
const runTone = (s: string): Tone => (s === 'ok' ? 'green' : s === 'running' ? 'blue' : s === 'partial' ? 'amber' : 'red')
const when = (iso: string) => new Date(iso).toLocaleString('en-IN', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' })
const dur = (s: number | null) => (s == null ? '–' : s < 60 ? `${s} s` : `${Math.round(s / 60)} min`)

export default function PipelineLive() {
  const { data, error, loading, reload } = useApi<Data>('/pipeline')
  const [msg, setMsg] = useState<string | null>(null)
  const [starting, setStarting] = useState(false)

  // While a run is in progress, check again every few seconds.
  useEffect(() => {
    if (!data?.running) return
    const id = setInterval(reload, 4000)
    return () => clearInterval(id)
  }, [data?.running, reload])

  async function runNow() {
    setStarting(true); setMsg(null)
    try { await api('/pipeline/run', { method: 'POST' }); reload() } catch (e) { setMsg((e as Error).message) }
    setStarting(false)
  }
  const busy = starting || !!data?.running

  return (
    <>
      <PageHeader title="Pipeline health" sub="What the app checks on every stock, where its prices come from, and whether the nightly update ran."
        right={<button onClick={runNow} disabled={busy} className="flex items-center gap-2 rounded-md bg-brand px-3 py-1.5 text-sm font-medium text-[#fff] transition hover:brightness-110 active:scale-95 disabled:cursor-not-allowed disabled:opacity-60">
          {busy ? <RefreshCw size={15} className="animate-spin" /> : <Play size={15} />}{busy ? 'Updating prices…' : 'Update all prices now'}</button>} />
      {msg && <div role="alert" className="mb-4 rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">{msg}</div>}
      <DataState loading={loading} error={error} onRetry={reload}>
        {data && (
          <>
            <Card title="Daily pipeline: 9 stages" className="mb-6" right={<Badge tone={data.daily.gate.blocked ? 'red' : 'green'}>{data.daily.gate.blocked ? 'Buy ideas hidden' : 'Buy ideas allowed'}</Badge>}>
              {data.daily.gate.blocked && <div role="alert" className="mb-3 rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">{data.daily.gate.reasons.join('. ')}.</div>}
              {data.daily.stages.length === 0 ? <p className="text-sm text-slate-500">The pipeline has not run yet. Press “Update all prices now”.</p> : (
                <ol className="divide-y divide-slate-100">
                  {data.daily.stages.map((s, i) => (
                    <li key={s.key} className="flex flex-wrap items-start gap-x-3 gap-y-1 py-2 text-sm">
                      <span className="num w-5 text-slate-400">{i + 1}</span>
                      <span className="w-28 font-medium text-navy">{s.name}</span>
                      <Badge tone={stageTone[s.status]}>{s.status}</Badge>
                      <span className="min-w-0 flex-1 basis-64 text-slate-600">{s.detail}</span>
                      <span className="num text-xs text-slate-400">{s.attempts > 1 ? `${s.attempts} tries · ` : ''}{s.seconds}s</span>
                    </li>
                  ))}
                </ol>
              )}
              <p className="mt-2 text-xs text-slate-500">{data.daily.finished_at ? `Last run finished ${when(data.daily.finished_at)}. ` : ''}A failing step is retried up to 3 times. Prices more than 1 trading day old, or a failed data, validation or rules stage, hide the buy ideas until fixed.</p>
            </Card>

            <Card title="Stocks × stages (latest data)" right={<div className="flex gap-3 text-xs text-slate-500">{(['pass', 'degraded', 'fail', 'skip'] as const).map((k) => <span key={k} className="flex items-center gap-1"><i className={`h-3 w-3 rounded ${cell[k]}`} />{k}</span>)}</div>}>
              {data.grid.length === 0 ? <p className="py-6 text-center text-sm text-slate-500">No stocks yet. Add some on the Watchlist page.</p> : (
                <div className="max-h-[28rem] overflow-auto">
                  <table className="text-xs">
                    <thead className="sticky top-0 bg-[var(--color-slate-50)]"><tr><th className="pr-4 text-left font-medium text-slate-500">Stock</th>{data.stages.map((s, i) => <th key={s} className="px-1 pb-1 font-medium text-slate-500">{i + 1} {s}</th>)}</tr></thead>
                    <tbody>{data.grid.map((g) => (
                      <tr key={g.symbol + g.exchange}><td className="pr-4 font-medium text-navy">{g.symbol}</td>
                        {g.row.map((st, i) => <td key={i} className="px-1 py-0.5"><div title={`${g.symbol} · ${data.stages[i]}: ${g.notes[i]}`} className={`h-5 w-20 cursor-pointer rounded transition-all duration-150 hover:scale-105 hover:shadow-lg hover:brightness-110 ${cell[st]}`} /></td>)}</tr>
                    ))}</tbody>
                  </table>
                </div>
              )}
              <p className="mt-3 text-xs text-slate-500">
                The grid shows the four stages that run per stock: Data (is the newest price as recent as the rest), Validation (re-checks stored prices, for example for unexplained 40%+ jumps), Rules (Trend Template) and Risk (position sizing).
                A red Rules cell means the stock failed the template, which is normal, not a fault. Hover a cell for the reason. The other stages of the daily nine-stage run (setups, news, models, limits and the final check) are summarised in the card above.
              </p>
            </Card>

            <div className="mt-6 grid gap-6 lg:grid-cols-2">
              <Card title="Data sources">
                <div className="space-y-3 text-sm">
                  {data.sources.map((s) => (
                    <div key={s.name} className="flex items-center justify-between">
                      <div><div className="font-medium text-slate-700">{s.name}</div><div className="text-xs text-slate-500">{s.candles.toLocaleString('en-IN')} daily candles · latest {s.latest}</div></div>
                      <Badge tone="green">in use</Badge>
                    </div>
                  ))}
                  <div className="flex items-center justify-between">
                    <div><div className="font-medium text-slate-700">Upstox</div><div className="text-xs text-slate-500">{data.upstox_configured ? 'Token set: used first for NSE stocks, yfinance as backup' : 'No token in backend .env yet'}</div></div>
                    <Badge tone={data.upstox_configured ? 'green' : 'slate'}>{data.upstox_configured ? 'configured' : 'not set up'}</Badge>
                  </div>
                </div>
              </Card>
              <Card title="Scheduled jobs (IST)">
                <Table head={['Job', 'When', 'Next run']}>
                  {data.jobs.map((j) => (
                    <tr key={j.name}><td className="px-3 py-2">{j.name}</td><td className="px-3 py-2 text-slate-500">{j.enabled ? j.when : 'switched off'}</td>
                      <td className="px-3 py-2 text-slate-500">{j.next ? when(j.next) : '–'}</td></tr>
                  ))}
                </Table>
                <p className="mt-3 text-xs text-slate-500">Runs only while the backend is running on your computer.</p>
              </Card>
            </div>

            <Card title="Recent price updates" className="mt-6">
              {data.runs.length === 0 ? <p className="py-4 text-center text-sm text-slate-500">No update has run yet. The first nightly run is at the time above, or press “Update all prices now”.</p> : (
                <Table head={['Started', 'Trigger', 'Duration', 'Result', 'Updated', 'Failed']}>
                  {data.runs.map((r) => (
                    <tr key={r.id}><td className="px-3 py-2">{when(r.started_at)}</td><td className="px-3 py-2 capitalize">{r.trigger}</td><td className="px-3 py-2">{dur(r.duration_s)}</td>
                      <td className="px-3 py-2"><Badge tone={runTone(r.status)}>{r.status}</Badge></td><td className="num px-3 py-2">{r.updated}</td>
                      <td className="px-3 py-2 text-xs text-slate-500">{r.failed.length ? r.failed.join(', ') : '–'}</td></tr>
                  ))}
                </Table>
              )}
            </Card>
          </>
        )}
      </DataState>
    </>
  )
}
