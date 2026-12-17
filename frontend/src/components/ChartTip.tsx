// Shared glass tooltip for Recharts charts.
export default function ChartTip({ active, payload, label, fmt, title }: {
  active?: boolean; payload?: any[]; label?: string
  fmt?: (v: number, name: string) => string; title?: (label: string) => string
}) {
  if (!active || !payload?.length) return null
  return (
    <div className="glass rounded-lg px-3 py-2 text-xs shadow-xl">
      {label != null && <div className="mb-1 font-semibold text-navy">{title ? title(String(label)) : label}</div>}
      <div className="space-y-0.5">
        {payload.filter((p) => p.value != null).map((p) => (
          <div key={String(p.dataKey)} className="flex items-center gap-2">
            <i className="h-2 w-2 rounded-full" style={{ background: p.color || p.fill || p.stroke }} />
            <span className="text-slate-500">{p.name}</span>
            <span className="num ml-auto pl-3 font-semibold text-navy">{fmt ? fmt(Number(p.value), String(p.name)) : p.value}</span>
          </div>
        ))}
      </div>
    </div>
  )
}
