import { Badge, Card, PageHeader, T, Table, type Tone } from '../components/ui'
import { jobs, pipelineGrid, recentRuns, sources, stages, type StageState } from '../mock/data'

const cell: Record<StageState, string> = { pass: 'bg-green-500', degraded: 'bg-amber-400', fail: 'bg-red-500', skip: 'bg-slate-200' }
const srcTone = (s: string): Tone => (s === 'ok' ? 'green' : s === 'degraded' ? 'amber' : 'red')

export default function Pipeline() {
  return (
    <>
      <PageHeader title="Pipeline health" sub="Nine sub-pipelines per stock. A stock stops at its first failed stage; nothing is recommended unless all nine pass in the same run." />
      <Card title="Stocks × stages (latest run)" right={<div className="flex gap-3 text-xs text-slate-500">{(['pass', 'degraded', 'fail', 'skip'] as const).map((k) => <span key={k} className="flex items-center gap-1"><i className={`h-3 w-3 rounded ${cell[k]}`} />{k}</span>)}</div>}>
        <div className="overflow-x-auto"><table className="text-xs"><thead><tr><th className="pr-4 text-left font-medium text-slate-500">Stock</th>{stages.map((s, i) => <th key={s} className="px-1 pb-1 font-medium text-slate-500">{i + 1} {s}</th>)}</tr></thead>
          <tbody>{pipelineGrid.map((r) => (<tr key={r.ticker}><td className="pr-4 font-medium text-navy">{r.ticker}</td>{r.row.map((st, i) => <td key={i} className="px-1 py-0.5"><div title={`${r.ticker} · ${stages[i]}: ${st}`} className={`h-5 w-14 cursor-pointer rounded transition-all duration-150 hover:scale-110 hover:shadow-lg hover:brightness-110 ${cell[st]}`} /></td>)}</tr>))}</tbody></table></div>
      </Card>
      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <Card title="Data sources"><div className="space-y-3 text-sm">{sources.map((s) => (
          <div key={s.name} className="flex items-center justify-between"><div><div className="font-medium text-slate-700">{s.name}</div><div className="text-xs text-slate-500">{s.note} · {s.fresh}</div></div><Badge tone={srcTone(s.status)}>{s.status}</Badge></div>))}</div></Card>
        <Card title="Scheduled jobs (IST)"><Table head={['Job', 'When']}>{jobs.map(([a, b]) => <tr key={a}><td className="px-3 py-2">{a}</td><td className="px-3 py-2 text-slate-500">{b}</td></tr>)}</Table></Card>
      </div>
      <Card title="Recent runs and incidents" className="mt-6">
        <Table head={['Run', 'Started', 'Duration', 'Result', 'Auto-heals', '']}>{recentRuns.map((r) => (
          <tr key={r.id}><td className="px-3 py-2 font-mono text-xs">{r.id}</td><td className="px-3 py-2">{r.when}</td><td className="px-3 py-2">{r.dur}</td>
            <td className="px-3 py-2"><Badge tone={r.ok ? 'green' : 'red'}>{r.result}</Badge></td><td className="num px-3 py-2">{r.heals}</td>
            <td className="px-3 py-2"><button className="rounded border border-slate-300 px-2 py-1 text-xs hover:bg-slate-50"><T>Rerun</T></button></td></tr>))}</Table>
      </Card>
    </>
  )
}
