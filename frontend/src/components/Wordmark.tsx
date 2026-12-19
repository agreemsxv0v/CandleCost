/** The app name. Always English (translate="no"), heavier than body text, with "Cost" in the brand colour so it reads as a logo, not a label. */
export default function Wordmark({ className = 'text-lg', onDark = false }: { className?: string; onDark?: boolean }) {
  return (
    <span translate="no" className={`notranslate select-none whitespace-nowrap font-extrabold leading-none tracking-tight ${className}`} style={{ fontFamily: 'Inter, ui-sans-serif, system-ui, sans-serif' }}>
      <span className={onDark ? 'text-[#fff]' : 'text-navy'}>Candle</span><span className="bg-gradient-to-r from-brand to-violet-500 bg-clip-text text-transparent">Cost</span>
    </span>
  )
}
