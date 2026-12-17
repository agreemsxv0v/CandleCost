import { useMemo } from 'react'
import { Area, Bar, CartesianGrid, ComposedChart, Line, ResponsiveContainer, Scatter, Tooltip, XAxis, YAxis } from 'recharts'
import { usePrefs } from '../prefs'
import { patternMarkers, sma, type Candle } from '../mock/data'

const UP = '#16a34a'
const DOWN = '#dc2626'

// Recharts has no candlestick series, so each candle is a range bar [low, high]
// whose custom shape draws the wick plus the open-close body.
function CandleShape(props: any) {
  const { x, y, width, height, payload } = props
  const { open, close, high, low } = payload as Candle
  if (!height || high === low) return null
  const per = height / (high - low)
  const color = close >= open ? UP : DOWN
  const cx = x + width / 2
  const top = y + (high - Math.max(open, close)) * per
  const bodyH = Math.max(1, Math.abs(close - open) * per)
  const bw = Math.max(1, width * 0.7)
  return (
    <g>
      <line x1={cx} x2={cx} y1={y} y2={y + height} stroke={color} strokeWidth={1} />
      <rect x={cx - bw / 2} y={top} width={bw} height={bodyH} fill={color} />
    </g>
  )
}

function MarkerShape(props: any) {
  const { cx, cy, payload } = props
  if (cx == null || cy == null) return null
  return (
    <g>
      <path d={`M${cx} ${cy - 5} l5 9 h-10 z`} fill="#1d6fe8" />
      <text x={cx} y={cy + 20} textAnchor="middle" fontSize={9} fill="#1d6fe8">{payload.marker}</text>
    </g>
  )
}

const MA20 = '#f59e0b', MA50 = '#1d6fe8'

function Tip({ active, payload, dark, clean }: any) {
  if (!active || !payload?.length) return null
  const d = payload[0].payload
  const up = d.close >= d.open
  const ma200 = dark ? '#e2e8f0' : '#0f2a47'
  const avgs = [
    ...(clean ? [] : [{ label: '20-day average', v: d.ma20, c: MA20 }]),
    { label: '50-day average', v: d.ma50, c: MA50 },
    { label: '200-day average', v: d.ma200, c: ma200 },
  ].filter((m) => m.v != null)
  return (
    <div className="glass min-w-48 rounded-lg px-3 py-2 text-xs shadow-xl">
      <div className="mb-1 flex items-center justify-between font-semibold text-navy">
        <span>{new Date(d.time).toLocaleDateString('en-IN', { weekday: 'short', day: '2-digit', month: 'short', year: 'numeric' })}</span>
        <span className={up ? 'text-up' : 'text-down'}>{up ? '▲' : '▼'}</span>
      </div>
      <div className="num grid grid-cols-2 gap-x-4 text-slate-600">
        <span>Open</span><span className="text-right">{d.open}</span><span>High</span><span className="text-right">{d.high}</span>
        <span>Low</span><span className="text-right">{d.low}</span>
        <span>Close</span><span className={`text-right font-semibold ${up ? 'text-up' : 'text-down'}`}>{d.close}</span>
        <span>Volume</span><span className="text-right">{(d.volume / 1e6).toFixed(2)}M</span>
      </div>
      {avgs.length > 0 && (
        <div className="mt-1.5 space-y-0.5 border-t border-slate-200/60 pt-1.5">
          {avgs.map((m) => (
            <div key={m.label} className="flex items-center gap-2">
              <i className="inline-block w-3 rounded" style={{ background: m.c, height: 3 }} />
              <span className="text-slate-500">{m.label}</span>
              <span className="num ml-auto font-semibold text-navy">{m.v.toFixed(2)}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

export default function CandleChart({ candles, clean, height = 420, days, markers = true, type = 'candle' }: { candles: Candle[]; clean: boolean; height?: number; days?: number; markers?: boolean; type?: 'candle' | 'line' }) {
  const dark = usePrefs().theme === 'dark'
  const data = useMemo(() => {
    const m20 = new Map(sma(candles, 20).map((p) => [p.time, p.value]))
    const m50 = new Map(sma(candles, 50).map((p) => [p.time, p.value]))
    const m200 = new Map(sma(candles, 200).map((p) => [p.time, p.value]))
    const marks = new Map((markers ? patternMarkers(candles) : []).map((p) => [p.time, p.kind]))
    const shown = days ? candles.slice(-days) : candles
    return shown.map((c) => ({
      ...c,
      range: [c.low, c.high] as [number, number],
      ma20: m20.get(c.time), ma50: m50.get(c.time), ma200: m200.get(c.time),
      marker: marks.get(c.time),
      markerY: marks.has(c.time) ? c.low * 0.992 : undefined,
    }))
  }, [candles, days, markers])
  const maxVol = Math.max(...data.map((c) => c.volume))
  const line = type === 'line'
  const lo = Math.min(...data.map((d) => (line ? d.close : d.low))), hi = Math.max(...data.map((d) => (line ? d.close : d.high))), pad = (hi - lo) * 0.08 || 1
  const narrow = typeof window !== "undefined" && window.innerWidth < 640 // phones: tighter price axis so the chart gets the room
  const long = data.length > 130
  const fmtDate = (v: string) => new Date(v).toLocaleDateString('en-IN', long ? { month: 'short', year: '2-digit' } : { day: '2-digit', month: 'short' })
  const trendUp = data.length < 2 || data[data.length - 1].close >= data[0].close
  const lineColor = trendUp ? UP : DOWN
  const axis = dark ? '#94a3b8' : '#64748b'

  return (
    <div className="w-full">
      <div className="mb-1 flex flex-wrap items-center gap-x-4 gap-y-1 text-[11px] text-slate-500">
        {!clean && <span className="flex items-center gap-1.5"><i className="inline-block w-4 rounded" style={{ height: 2, background: MA20 }} />20-day average</span>}
        <span className="flex items-center gap-1.5"><i className="inline-block w-4 rounded" style={{ height: 3, background: MA50 }} />50-day average</span>
        <span className="flex items-center gap-1.5"><i className="inline-block w-4 rounded" style={{ height: 3, background: dark ? '#e2e8f0' : '#0f2a47' }} />200-day average</span>
      </div>
      <div style={{ height }}>
      <ResponsiveContainer>
        <ComposedChart data={data} margin={{ top: 8, right: narrow ? 0 : 8, left: 0, bottom: 0 }}>
          <CartesianGrid stroke="var(--color-slate-200)" strokeOpacity={0.6} vertical={false} />
          <XAxis dataKey="time" tick={{ fontSize: 11, fill: axis }} minTickGap={48} tickFormatter={fmtDate} stroke="var(--color-slate-300)" />
          <YAxis yAxisId="p" orientation="right" domain={[Math.floor(lo - pad), Math.ceil(hi + pad)]} allowDataOverflow tick={{ fontSize: 11, fill: axis }} width={narrow ? 40 : 56}
            tickFormatter={(v: number) => Math.round(v).toLocaleString('en-IN')} stroke="var(--color-slate-300)" />
          <YAxis yAxisId="v" hide domain={[0, maxVol * 5]} />
          <Tooltip content={<Tip dark={dark} clean={clean} />} cursor={{ fill: '#1d6fe8', fillOpacity: 0.12 }} />
          {!clean && (
            <Bar yAxisId="v" dataKey="volume" maxBarSize={22} isAnimationActive={false}
              fill={dark ? '#334155' : '#cbd5e1'} />
          )}
          {line ? (
            <>
              <defs>
                <linearGradient id="ccArea" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor={lineColor} stopOpacity={0.28} /><stop offset="100%" stopColor={lineColor} stopOpacity={0} />
                </linearGradient>
              </defs>
              <Area yAxisId="p" type="monotone" dataKey="close" stroke={lineColor} strokeWidth={2} fill="url(#ccArea)" dot={false} activeDot={{ r: 5 }} isAnimationActive={false} />
            </>
          ) : (
            <Bar yAxisId="p" dataKey="range" maxBarSize={22} shape={<CandleShape />} isAnimationActive={false} />
          )}
          {!clean && <Line yAxisId="p" dataKey="ma20" stroke={MA20} strokeWidth={1} dot={false} activeDot={{ r: 4 }} isAnimationActive={false} connectNulls />}
          <Line yAxisId="p" dataKey="ma50" stroke={MA50} strokeWidth={2} dot={false} activeDot={{ r: 4 }} isAnimationActive={false} connectNulls />
          <Line yAxisId="p" dataKey="ma200" stroke={dark ? '#e2e8f0' : '#0f2a47'} strokeWidth={2} dot={false} activeDot={{ r: 4 }} isAnimationActive={false} connectNulls />
          {!clean && <Scatter yAxisId="p" dataKey="markerY" shape={<MarkerShape />} isAnimationActive={false} legendType="none" />}
        </ComposedChart>
      </ResponsiveContainer>
      </div>
    </div>
  )
}
