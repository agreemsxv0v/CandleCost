import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import ChartTip from '../components/ChartTip'
import { Badge, Card, PageHeader, Table } from '../components/ui'
import { longTerm } from '../mock/data'

export default function LongTerm() {
  return (
    <>
      <PageHeader title="Long-term track" sub="Weekly. Is the business improving, at a sensible price, and what could go wrong? Never a daily prediction." />
      <Card title="Candidates">
        <Table head={['Stock', 'Direction', 'Valuation', 'Red flags', 'Thesis']}>
          {longTerm.map((l) => (
            <tr key={l.ticker}><td className="px-3 py-2 font-semibold text-navy">{l.ticker}</td><td className="px-3 py-2"><Badge tone={l.direction === 'Improving' ? 'green' : 'blue'}>{l.direction}</Badge></td>
              <td className="px-3 py-2"><Badge tone={l.valuation === 'Cheap' ? 'green' : 'slate'}>{l.valuation}</Badge></td>
              <td className="px-3 py-2 text-xs">{l.flag === 'None' ? <span className="text-slate-400">None</span> : <Badge tone="amber">{l.flag}</Badge>}</td><td className="px-3 py-2 text-slate-600">{l.thesis}</td></tr>))}
        </Table>
      </Card>
      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <Card title="5-year scenarios: return a year (%)"><div className="h-72"><ResponsiveContainer><BarChart data={longTerm}><CartesianGrid stroke="var(--color-slate-200)" /><XAxis dataKey="ticker" tick={{ fontSize: 11 }} /><YAxis tick={{ fontSize: 11 }} /><Tooltip content={<ChartTip fmt={(v) => v + '% a year'} />} cursor={{ fill: 'rgb(29 111 232 / 0.08)', stroke: 'rgb(29 111 232 / 0.4)' }} /><Legend />
          <Bar dataKey="bear" fill="#fca5a5" name="Bear" /><Bar dataKey="base" fill="#1d6fe8" name="Base" /><Bar dataKey="bull" fill="#86efac" name="Bull" /></BarChart></ResponsiveContainer></div></Card>
        <Card title="Long-term risk rules"><ul className="space-y-2 text-sm text-slate-600">
          <li>At most 10% per stock, 25 to 30% per sector, 10 to 20 stocks.</li><li>Buy in 3 parts over 3 to 6 months.</li><li>Only money not needed for 5+ years.</li><li>Review trigger at -25% or a broken thesis.</li>
          <li className="rounded-lg bg-blue-50 p-3 text-blue-800">Example: price ₹1,000, bull ₹3,110 / base ₹1,760 / bear ₹700 in 5 years. Weighted about 13% a year, but a 30% loss is possible.</li></ul></Card>
      </div>
    </>
  )
}
