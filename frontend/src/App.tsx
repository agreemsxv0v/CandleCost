import { Suspense, lazy, useEffect } from 'react'
import { Route, Routes } from 'react-router-dom'
import { CCLoader } from './components/CCLogo'
import Splash from './components/Splash'
import Layout from './components/Layout'
const Today = lazy(() => import('./pages/TodayEntry'))
const Watchlist = lazy(() => import('./pages/WatchlistEntry'))
const StockDetail = lazy(() => import('./pages/StockDetailEntry'))
const Scanner = lazy(() => import('./pages/ScannerEntry'))
const Planner = lazy(() => import('./pages/PlannerEntry'))
const Journal = lazy(() => import('./pages/JournalEntry'))
const Scorecard = lazy(() => import('./pages/Scorecard'))
const Pipeline = lazy(() => import('./pages/PipelineEntry'))
const LongTerm = lazy(() => import('./pages/LongTermEntry'))
const Settings = lazy(() => import('./pages/Settings'))
const PaperTrading = lazy(() => import('./pages/PaperTrading'))
const Brief = lazy(() => import('./pages/Brief'))
const Discover = lazy(() => import('./pages/Discover'))
import Login from './pages/Login'
import { useAuth } from './auth'

const loaders = [
  () => import('./pages/TodayEntry'), () => import('./pages/WatchlistEntry'), () => import('./pages/StockDetailEntry'), () => import('./pages/ScannerEntry'),
  () => import('./pages/PlannerEntry'), () => import('./pages/JournalEntry'), () => import('./pages/Scorecard'), () => import('./pages/PipelineEntry'),
  () => import('./pages/LongTermEntry'), () => import('./pages/Settings'),
]

export default function App() {
  const { authed } = useAuth()
  // Preload every page in the background so navigating never flashes a loader.
  useEffect(() => { if (authed) loaders.forEach((load) => load()) }, [authed])
  if (!authed) return <><Splash /><Login /></>
  return (
    <><Splash />
    <Suspense fallback={<div className="flex min-h-[60vh] items-center justify-center"><CCLoader /></div>}>
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Today />} />
        <Route path="watchlist" element={<Watchlist />} />
        <Route path="stock/:ticker" element={<StockDetail />} />
        <Route path="scanner" element={<Scanner />} />
        <Route path="planner" element={<Planner />} />
        <Route path="journal" element={<Journal />} />
        <Route path="scorecard" element={<Scorecard />} />
        <Route path="long-term" element={<LongTerm />} />
        <Route path="pipeline" element={<Pipeline />} />
        <Route path="settings" element={<Settings />} />
        <Route path="brief" element={<Brief />} />
        <Route path="paper" element={<PaperTrading />} />
        <Route path="discover" element={<Discover />} />
      </Route>
    </Routes>
    </Suspense></>
  )
}
