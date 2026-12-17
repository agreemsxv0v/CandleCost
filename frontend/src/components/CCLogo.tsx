import { useId, type CSSProperties } from 'react'

const C1 = 'M48 18 A20 20 0 1 0 48 42'
const C2 = 'M100 18 A20 20 0 1 0 100 42'

/**
 * CandleCast "CC" mark (keyframes live in index.css).
 *  animate=true  : C's draw themselves, then a green and a red candle grow inside them.
 *  loop=true     : afterwards the mark breathes with a neon glow (candles glow green and red).
 *  animate=false : the finished, static mark (used in the sidebar); candles wiggle on hover.
 */
export default function CCLogo({ animate = true, loop = true, className = '' }: { animate?: boolean; loop?: boolean; className?: string }) {
  const id = useId().replace(/:/g, '')
  const ring = (d: string, delay: number) => (
    <path d={d} pathLength={1} fill="none" stroke={`url(#${id})`} strokeWidth="7" strokeLinecap="round"
      style={{ strokeDasharray: 1, strokeDashoffset: animate ? 1 : 0, animation: animate ? `cc-draw .9s ease ${delay}s forwards` : undefined }} />
  )
  const candle = (x: number, color: string, glow: string, delay: number) => (
    <g style={animate && loop ? { animation: `${glow} 2.4s ease-in-out ${delay + 1}s infinite` } : undefined}>
      <g className="cc-candle" style={{ transformBox: 'fill-box', transformOrigin: 'center', transform: animate ? 'scaleY(0)' : undefined, animation: animate ? `cc-grow .5s cubic-bezier(.2,1.4,.4,1) ${delay}s forwards` : undefined }}>
        <line x1={x} x2={x} y1="12" y2="48" stroke={color} strokeWidth="3" strokeLinecap="round" />
        <rect x={x - 6} y="23" width="12" height="16" rx="2" fill={color} />
      </g>
    </g>
  )
  return (
    <svg viewBox="0 0 132 60" className={`overflow-visible ${className}`} role="img" aria-label="CandleCast">
      <defs><linearGradient id={id} x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#60a5fa" /><stop offset="1" stopColor="#1d6fe8" /></linearGradient></defs>
      <g style={animate && loop ? { transformBox: 'fill-box', transformOrigin: 'center', animation: 'cc-breathe 2.4s ease-in-out 2.2s infinite' } : undefined}>
        <g style={animate && loop ? { animation: 'cc-glow 2.4s ease-in-out 2.2s infinite' } : undefined}>{ring(C1, 0)}{ring(C2, 0.35)}</g>
        {candle(32, '#22c55e', 'cc-glowg', 1.2)}
        {candle(84, '#ef4444', 'cc-glowr', 1.5)}
      </g>
    </svg>
  )
}

/** Looping loader: the C's trace themselves while the candles pulse. Use while data or a page is loading. */
export function CCLoader({ label = 'Loading…', className = 'h-12 w-28' }: { label?: string; className?: string }) {
  const ring = (d: string, delay: number): CSSProperties => ({ strokeDasharray: 1, animation: `cc-trace 1.8s ease-in-out ${delay}s infinite` })
  const pulse = (delay: number): CSSProperties => ({ transformBox: 'fill-box', transformOrigin: 'center', animation: `cc-bob .9s ease-in-out ${delay}s infinite alternate` })
  return (
    <div role="status" aria-label={label} className="flex flex-col items-center gap-2">
      <svg viewBox="0 0 132 60" className={`overflow-visible ${className}`}>
        <path d={C1} pathLength={1} fill="none" stroke="#1d6fe8" strokeWidth="7" strokeLinecap="round" style={ring(C1, 0)} />
        <path d={C2} pathLength={1} fill="none" stroke="#1d6fe8" strokeWidth="7" strokeLinecap="round" style={ring(C2, 0.25)} />
        <g style={pulse(0)}><line x1="32" x2="32" y1="12" y2="48" stroke="#22c55e" strokeWidth="3" strokeLinecap="round" /><rect x="26" y="23" width="12" height="16" rx="2" fill="#22c55e" /></g>
        <g style={pulse(0.3)}><line x1="84" x2="84" y1="12" y2="48" stroke="#ef4444" strokeWidth="3" strokeLinecap="round" /><rect x="78" y="23" width="12" height="16" rx="2" fill="#ef4444" /></g>
      </svg>
      <span className="text-xs text-slate-500">{label}</span>
    </div>
  )
}
