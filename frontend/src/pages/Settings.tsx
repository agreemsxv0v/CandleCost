import { useEffect } from 'react'
import { useLocation } from 'react-router-dom'
import DataState from '../components/DataState'
import { Badge, Card, PageHeader } from '../components/ui'
import { useApi } from '../useApi'
import { config } from '../config'

const rows: [string, string, string][] = [
  ['Holding period', '5 trading days', 'Prediction horizon'],
  ['52-week low distance', '25%', 'Minervini T6 threshold'],
  ['Risk per trade', '1%', 'Share of capital'],
  ['Max position size', '20%', 'Share of capital'],
  ['Min reward to risk', '2 : 1', 'Target at least 2x risk'],
  ['Daily / weekly loss limit', '2% / 4%', 'Triggers 24 h cooling-off'],
  ['Min daily turnover', '₹5 crore', 'Liquidity filter'],
  ['Alerts', 'Telegram', 'Only when the app cannot self-heal'],
]
interface Item { label: string; value: string; note: string; env?: string | null }

function LiveRules() {
  const { data, error, loading, reload } = useApi<{ active: Item[]; planned: Item[] }>('/rules')
  return (
    <DataState loading={loading} error={error} onRetry={reload}>
      {data && (
        <>
          <Card title="Rules and limits in use" className="mt-6" right={<Badge tone="green">Live values</Badge>}>
            <div className="divide-y divide-slate-100">{data.active.map((r) => (
              <div key={r.label} className="flex items-center justify-between gap-4 py-3 text-sm"><div><div className="font-medium text-slate-700">{r.label}</div><div className="text-xs text-slate-500">{r.note}</div></div>
                <div className="text-right"><div className="num font-semibold text-navy">{r.value}</div>{r.env && <div className="num text-[10px] text-slate-400">{r.env}</div>}</div></div>))}</div>
            <p className="mt-3 text-xs text-slate-500">These are read-only here. To change one, set the name shown in grey in the backend .env file and restart the backend. Editing from this page is planned.</p>
          </Card>
          <Card title="Planned, not active yet" className="mt-6">
            <div className="divide-y divide-slate-100">{data.planned.map((r) => (
              <div key={r.label} className="flex items-center justify-between gap-4 py-3 text-sm"><div><div className="font-medium text-slate-700">{r.label}</div><div className="text-xs text-slate-500">{r.note}</div></div>
                <div className="num text-slate-500">{r.value}</div></div>))}</div>
          </Card>
        </>
      )}
    </DataState>
  )
}

export default function Settings() {
  const { hash } = useLocation()
  useEffect(() => {
    if (hash) setTimeout(() => document.getElementById(hash.slice(1))?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 80)
  }, [hash])
  return (
    <>
      <PageHeader title="Settings" sub={config.useMock ? 'Every threshold in the rules is a setting.' : 'The rules and limits the app is using right now.'} />
      {!config.useMock && <LiveRules />}
      {config.useMock && (
        <Card title="Rules and limits">
          <div className="divide-y divide-slate-100">{rows.map(([k, v, d]) => (
            <div key={k} className="flex items-center justify-between py-3 text-sm"><div><div className="font-medium text-slate-700">{k}</div><div className="text-xs text-slate-500">{d}</div></div>
              <input defaultValue={v} className="num w-40 rounded-md border border-slate-300 px-2 py-1.5 text-right" /></div>))}</div>
        </Card>
      )}
    </>
  )
}
