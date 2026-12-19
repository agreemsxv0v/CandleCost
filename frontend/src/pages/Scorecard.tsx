import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import ChartTip from '../components/ChartTip'
import { Badge, Card, PageHeader, Table } from '../components/ui'
import { baselines, calibration, hitRateTrend, modelHistory, models } from '../mock/data'
import { config } from '../config'

/** Live mode: no prediction model exists in this version, so show nothing made up. The sample page below is only for the offline demo. */
export default function Scorecard() {
  if (config.useMock) return <ScorecardDemo />
  return (
    <>
      <PageHeader title="Scorecard & models" sub="Prediction results appear here once a prediction model is running." />
      <Card title="No models yet">
        <p className="text-sm text-slate-600">No prediction model is running in this version, so there are no hit rates to show. The trade ideas on Today come from fixed rules (Pullback and Breakout), checked by the back-test on the Pipeline and Paper trading pages.</p>
      </Card>
    </>
  )
}

function ScorecardDemo() {
  return (
    <>
      <PageHeader title="Scorecard & models" sub="Every prediction is logged before the outcome and never edited. Hit rate is on unseen data after 5 trading days." />
      <div className="grid gap-6 lg:grid-cols-3">
        <Card title="Models" className="lg:col-span-2">
          <Table head={['Model', 'Version', 'Status', 'Hit rate', 'Scored', 'Weight']}>
            {models.map((m) => (
              <tr key={m.name}><td className="px-3 py-2 font-medium">{m.name}</td><td className="px-3 py-2">{m.version}</td>
                <td className="px-3 py-2"><Badge tone={m.status === 'live' ? 'green' : 'amber'}>{m.status}</Badge></td>
                <td className="num px-3 py-2">{m.hit}%</td><td className="num px-3 py-2">{m.n}</td><td className="num px-3 py-2">{(m.weight * 100).toFixed(0)}%</td></tr>))}
          </Table>
          <div className="mt-4 text-xs font-semibold uppercase text-slate-500">Baselines to beat</div>
          <div className="mt-2 flex flex-wrap gap-2">{baselines.map((b) => <Badge key={b.name}>{b.name}: {b.hit}%</Badge>)}</div>
        </Card>
        <Card title="Model history">
          <ul className="space-y-3 text-sm">{modelHistory.map((h) => <li key={h.date}><span className="text-xs font-semibold text-slate-400">{h.date}</span><div className="text-slate-600">{h.event}</div></li>)}</ul>
        </Card>
      </div>
      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <Card title="Weekly hit rate vs baseline (%)"><div className="h-64"><ResponsiveContainer><LineChart data={hitRateTrend}><CartesianGrid stroke="var(--color-slate-200)" /><XAxis dataKey="week" tick={{ fontSize: 11 }} /><YAxis domain={[46, 60]} tick={{ fontSize: 11 }} /><Tooltip content={<ChartTip fmt={(v) => v + '%'} />} cursor={{ fill: 'rgb(29 111 232 / 0.08)', stroke: 'rgb(29 111 232 / 0.4)' }} /><Legend />
          <Line dataKey="ensemble" stroke="#1d6fe8" strokeWidth={2} dot={false} activeDot={{ r: 5, stroke: '#fff', strokeWidth: 2 }} name="Ensemble" /><Line dataKey="baseline" stroke="#94a3b8" strokeWidth={2} dot={false} activeDot={{ r: 5, stroke: '#fff', strokeWidth: 2 }} name="Best baseline" /></LineChart></ResponsiveContainer></div></Card>
        <Card title="Calibration: says vs actually right (%)"><div className="h-64"><ResponsiveContainer><BarChart data={calibration}><CartesianGrid stroke="var(--color-slate-200)" /><XAxis dataKey="bucket" tick={{ fontSize: 11 }} /><YAxis domain={[40, 75]} tick={{ fontSize: 11 }} /><Tooltip content={<ChartTip fmt={(v) => v + '%'} />} cursor={{ fill: 'rgb(29 111 232 / 0.08)', stroke: 'rgb(29 111 232 / 0.4)' }} /><Legend />
          <Bar dataKey="predicted" fill="#cbd5e1" name="Predicted" radius={[4, 4, 0, 0]} /><Bar dataKey="actual" fill="#1d6fe8" name="Actual" radius={[4, 4, 0, 0]} /></BarChart></ResponsiveContainer></div></Card>
      </div>
    </>
  )
}
