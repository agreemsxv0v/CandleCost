import { CandlestickChart, LineChart } from 'lucide-react'
import { useState } from 'react'

export type ChartType = 'candle' | 'line'

// Remembers the choice between visits.
export function useChartType(): [ChartType, (t: ChartType) => void] {
  const [t, set] = useState<ChartType>(() => (localStorage.getItem('cc-charttype') === 'line' ? 'line' : 'candle'))
  return [t, (v) => { set(v); localStorage.setItem('cc-charttype', v) }]
}

// One button that shows the OTHER chart: on the line chart it reads "Candles", on the candle chart it reads "Line".
export default function ChartTypeToggle({ value, onChange }: { value: ChartType; onChange: (t: ChartType) => void }) {
  const next: ChartType = value === 'candle' ? 'line' : 'candle'
  const Icon = next === 'candle' ? CandlestickChart : LineChart
  const label = next === 'candle' ? 'Candles' : 'Line'
  return (
    <button onClick={() => onChange(next)} title={`Switch to ${label.toLowerCase()} chart`} aria-label={`Switch to ${label.toLowerCase()} chart`}
      className="flex items-center gap-1.5 rounded-lg bg-brand px-3 py-1.5 text-xs font-semibold text-[#fff] shadow transition hover:brightness-110 active:scale-95">
      <Icon size={15} className="text-[#67e8f9]" />{label}
    </button>
  )
}
