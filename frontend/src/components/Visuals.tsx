import { useEffect, useMemo, useRef, useState } from 'react'
import { makeCandles } from '../mock/data'

/** Counts from 0 up to `value` once on mount (and again when value changes). */
export function CountUp({ value, decimals = 0, prefix = '', suffix = '', duration = 900 }: { value: number; decimals?: number; prefix?: string; suffix?: string; duration?: number }) {
  const [v, setV] = useState(0)
  const raf = useRef(0)
  useEffect(() => {
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) { setV(value); return }
    const start = performance.now()
    const tick = (now: number) => {
      const p = Math.min(1, (now - start) / duration)
      setV(value * (1 - Math.pow(1 - p, 3)))
      if (p < 1) raf.current = requestAnimationFrame(tick)
    }
    raf.current = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf.current)
  }, [value, duration])
  return <>{prefix}{v.toLocaleString('en-IN', { minimumFractionDigits: decimals, maximumFractionDigits: decimals })}{suffix}</>
}

export function Sparkline({ data, color = '#1d6fe8', width = 80, height = 28, fill = false, strokeWidth = 1.8, responsive = false }: { data: number[]; color?: string; width?: number; height?: number; fill?: boolean; strokeWidth?: number; responsive?: boolean }) {
  const id = useMemo(() => 'sp' + Math.random().toString(36).slice(2, 8), [])
  const { line, area } = useMemo(() => {
    const min = Math.min(...data), max = Math.max(...data), span = max - min || 1
    const pts = data.map((d, i) => [(i / (data.length - 1)) * width, height - 2 - ((d - min) / span) * (height - 4)])
    const line = pts.map((p, i) => `${i ? 'L' : 'M'}${p[0].toFixed(1)} ${p[1].toFixed(1)}`).join(' ')
    return { line, area: `${line} L${width} ${height} L0 ${height} Z` }
  }, [data, width, height])
  return (
    <svg width={responsive ? '100%' : width} height={height} viewBox={`0 0 ${width} ${height}`} preserveAspectRatio="none" className="overflow-visible">
      {fill && (<><defs><linearGradient id={id} x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor={color} stopOpacity="0.35" /><stop offset="100%" stopColor={color} stopOpacity="0" /></linearGradient></defs><path d={area} fill={`url(#${id})`} /></>)}
      <path d={line} fill="none" stroke={color} strokeWidth={strokeWidth} strokeLinecap="round" strokeLinejoin="round" vectorEffect="non-scaling-stroke" />
    </svg>
  )
}

/** Circular gauge that fills on mount. value is 0-1. */
export function Gauge({ value, label, size = 64 }: { value: number; label?: string; size?: number }) {
  const [on, setOn] = useState(false)
  useEffect(() => { const t = setTimeout(() => setOn(true), 60); return () => clearTimeout(t) }, [])
  const r = size / 2 - 6, c = 2 * Math.PI * r
  const color = value >= 0.6 ? '#16a34a' : value >= 0.55 ? '#d97706' : '#64748b'
  return (
    <div className="relative shrink-0" style={{ width: size, height: size }} title={label}>
      <svg width={size} height={size} className="-rotate-90">
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="var(--color-slate-200)" strokeWidth="6" />
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={color} strokeWidth="6" strokeLinecap="round"
          strokeDasharray={c} strokeDashoffset={on ? c * (1 - value) : c} style={{ transition: 'stroke-dashoffset 1s cubic-bezier(.2,.8,.2,1)' }} />
      </svg>
      <div className="num absolute inset-0 flex flex-col items-center justify-center leading-none">
        <span className="text-sm font-bold text-navy">{Math.round(value * 100)}%</span>
      </div>
    </div>
  )
}

/** ●●●●○ model agreement. */
export function VoteDots({ yes, total }: { yes: number; total: number }) {
  return (
    <span className="inline-flex items-center gap-1" title={`${yes} of ${total} models say Up`}>
      {Array.from({ length: total }, (_, i) => (
        <i key={i} className={`h-2.5 w-2.5 rounded-full ${i < yes ? 'bg-up shadow-[0_0_6px_rgb(22_163_74/0.6)]' : 'bg-slate-300'}`} />
      ))}
    </span>
  )
}

/** Tiny candlestick preview of the last ~24 sessions. */
export function MiniCandles({ ticker, width = 120, height = 48 }: { ticker: string; width?: number; height?: number }) {
  const bars = useMemo(() => makeCandles(ticker).slice(-24), [ticker])
  const min = Math.min(...bars.map((b) => b.low)), max = Math.max(...bars.map((b) => b.high)), span = max - min || 1
  const y = (p: number) => height - 2 - ((p - min) / span) * (height - 4)
  const step = width / bars.length
  return (
    <svg width={width} height={height} className="shrink-0">
      {bars.map((b, i) => {
        const up = b.close >= b.open, c = up ? '#16a34a' : '#dc2626', cx = i * step + step / 2
        return (
          <g key={b.time}>
            <line x1={cx} x2={cx} y1={y(b.high)} y2={y(b.low)} stroke={c} strokeWidth="1" />
            <rect x={cx - step * 0.3} y={y(Math.max(b.open, b.close))} width={step * 0.6} height={Math.max(1, Math.abs(y(b.open) - y(b.close)))} fill={c} />
          </g>
        )
      })}
    </svg>
  )
}
