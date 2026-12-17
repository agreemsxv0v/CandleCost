import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import ChartTip from '../components/ChartTip'
import { Badge, Card, PageHeader, Stat } from '../components/ui'
import { emotionStats, journal } from '../mock/data'

export default function Journal() {
  return (
    <>
      <PageHeader title="Journal & weekly review" sub="Sunday review: were rules followed, and how do emotions change results?" />
      <div className="mb-6 grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Stat label="Plan followed" value="75%" sub="3 of 4 trades" />
        <Stat label="Avg R (followed)" value="+0.9R" tone="up" />
        <Stat label="Avg R (broken)" value="-1.0R" tone="down" />
        <Stat label="You vs model" value="-0.4R" sub="model is ahead" />
      </div>
      <div className="grid gap-6 lg:grid-cols-3">
        <Card title="Trade journal" className="lg:col-span-2">
          <div className="space-y-3">{journal.map((j) => (
            <div key={j.date + j.ticker} className="rounded-lg border border-slate-100 p-3">
              <div className="flex flex-wrap items-center gap-2"><span className="text-xs text-slate-400">{j.date}</span><b className="text-navy">{j.ticker}</b>
                <Badge tone={j.result.startsWith('+') ? 'green' : 'red'}>{j.result}</Badge><Badge tone="slate">{j.emotion}</Badge>
                <Badge tone={j.followed ? 'green' : 'amber'}>{j.followed ? 'Followed plan' : 'Broke plan'}</Badge>
                {j.mistakes.map((m) => <Badge key={m} tone="red">{m}</Badge>)}</div>
              <p className="mt-1.5 text-sm text-slate-600">{j.note}</p></div>))}</div>
        </Card>
        <Card title="Average result by emotion (R)">
          <div className="h-64"><ResponsiveContainer><BarChart data={emotionStats}><CartesianGrid stroke="var(--color-slate-200)" /><XAxis dataKey="emotion" tick={{ fontSize: 12 }} /><YAxis tick={{ fontSize: 11 }} /><Tooltip content={<ChartTip fmt={(v) => (v > 0 ? '+' : '') + v + 'R'} />} cursor={{ fill: 'rgb(29 111 232 / 0.08)', stroke: 'rgb(29 111 232 / 0.4)' }} />
            <Bar dataKey="avgR" name="Avg result" radius={[4, 4, 0, 0]}>{emotionStats.map((e) => <Cell key={e.emotion} fill={e.avgR >= 0 ? '#16a34a' : '#dc2626'} />)}</Bar></BarChart></ResponsiveContainer></div>
          <div className="mt-3 rounded-lg bg-amber-50 p-3 text-xs text-amber-800">Cooling-off active until 18 Dec: 2 losses in a row.</div>
        </Card>
      </div>
    </>
  )
}
