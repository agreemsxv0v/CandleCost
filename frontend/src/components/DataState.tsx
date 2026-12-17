import type { ReactNode } from 'react'
import { CCLoader } from './CCLogo'

/** Shows the CC loader while loading, a retry box on error, otherwise the children. */
export default function DataState({ loading, error, onRetry, children }: { loading: boolean; error: string | null; onRetry?: () => void; children: ReactNode }) {
  if (loading) return <div className="flex min-h-[40vh] items-center justify-center"><CCLoader /></div>
  if (error) {
    return (
      <div role="alert" className="glass mx-auto max-w-md rounded-2xl p-6 text-center">
        <div className="text-base font-semibold text-down">Couldn’t load this</div>
        <p className="mt-1 text-sm text-slate-600">{error}</p>
        {onRetry && <button onClick={onRetry} className="mt-4 rounded-md bg-brand px-4 py-2 text-sm font-medium text-[#fff] hover:brightness-110 active:scale-95">Retry</button>}
      </div>
    )
  }
  return <>{children}</>
}
