// All numbers here are RANDOM placeholder data (seeded, so they stay stable between reloads).
// They will be replaced by calls to the FastAPI backend later.

export function rng(seed: number) {
  let s = seed >>> 0
  return () => {
    s = (s + 0x6d2b79f5) >>> 0
    let t = s
    t = Math.imul(t ^ (t >>> 15), t | 1)
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61)
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

export const CAPITAL = 200000

export type Candle = { time: string; open: number; high: number; low: number; close: number; volume: number }

export interface Stock {
  ticker: string
  name: string
  sector: string
  price: number
  changePct: number
  rs: number
  rules: 'Pass' | 'Watch' | 'Fail'
  prediction: 'Up' | 'Flat' | 'Down'
  prob: number
  inWatchlist: boolean
}

const base: [string, string, string, number][] = [
  ['RELIANCE', 'Reliance Industries', 'Energy', 1420],
  ['TCS', 'Tata Consultancy Services', 'IT', 3890],
  ['HDFCBANK', 'HDFC Bank', 'Banks', 1810],
  ['INFY', 'Infosys', 'IT', 1655],
  ['ICICIBANK', 'ICICI Bank', 'Banks', 1385],
  ['TATAMOTORS', 'Tata Motors', 'Auto', 812],
  ['LT', 'Larsen & Toubro', 'Capital Goods', 3720],
  ['SUNPHARMA', 'Sun Pharma', 'Pharma', 1790],
  ['BAJFINANCE', 'Bajaj Finance', 'NBFC', 985],
  ['ITC', 'ITC', 'FMCG', 478],
  ['TITAN', 'Titan Company', 'Consumer', 3560],
  ['ASIANPAINT', 'Asian Paints', 'Consumer', 2410],
]

const r = rng(7)
export const stocks: Stock[] = base.map(([ticker, name, sector, price], i) => {
  const rules = (['Pass', 'Pass', 'Watch', 'Fail'] as const)[Math.floor(r() * 4)]
  const prob = 0.42 + r() * 0.26
  return {
    ticker, name, sector, price,
    changePct: +((r() - 0.45) * 4).toFixed(2),
    rs: Math.round(35 + r() * 64),
    rules,
    prediction: prob > 0.55 ? 'Up' : prob < 0.47 ? 'Down' : 'Flat',
    prob: +prob.toFixed(2),
    inWatchlist: i < 10,
  }
})

export const getStock = (t?: string) => stocks.find((s) => s.ticker === t) ?? stocks[0]

// ---------- candles ----------
function businessDays(n: number, end = new Date('2026-12-17')) {
  const out: string[] = []
  const d = new Date(end)
  while (out.length < n) {
    const wd = d.getUTCDay()
    if (wd !== 0 && wd !== 6) out.push(d.toISOString().slice(0, 10))
    d.setUTCDate(d.getUTCDate() - 1)
  }
  return out.reverse()
}

export function makeCandles(ticker: string, n = 260): Candle[] {
  const s = getStock(ticker)
  const seed = [...ticker].reduce((a, c) => a + c.charCodeAt(0) * 31, 1)
  const rand = rng(seed)
  const dates = businessDays(n)
  let p = s.price * 0.72
  const drift = Math.pow(s.price / p, 1 / n) - 1
  return dates.map((time) => {
    const open = p * (1 + (rand() - 0.5) * 0.008)
    const close = open * (1 + drift + (rand() - 0.5) * 0.03)
    const high = Math.max(open, close) * (1 + rand() * 0.012)
    const low = Math.min(open, close) * (1 - rand() * 0.012)
    p = close
    return {
      time,
      open: +open.toFixed(2), high: +high.toFixed(2), low: +low.toFixed(2), close: +close.toFixed(2),
      volume: Math.round(2e6 * (0.5 + rand() * 1.5)),
    }
  })
}

export function sma(c: Candle[], n: number) {
  const out: { time: string; value: number }[] = []
  for (let i = n - 1; i < c.length; i++) {
    let sum = 0
    for (let j = i - n + 1; j <= i; j++) sum += c[j].close
    out.push({ time: c[i].time, value: +(sum / n).toFixed(2) })
  }
  return out
}

// ---------- risk card ----------
export interface RiskCard {
  entry: number; stop: number; target: number; shares: number
  positionValue: number; positionPct: number
  maxLoss: number; maxLossPct: number; rr: number; charges: number
}
export function riskCard(entry: number, stop: number, capital = CAPITAL): RiskCard {
  const riskPer = entry - stop
  const byRisk = Math.floor((capital * 0.01) / riskPer)
  const byPos = Math.floor((capital * 0.2) / entry)
  const shares = Math.max(1, Math.min(byRisk, byPos))
  const positionValue = shares * entry
  const charges = Math.round(positionValue * 0.0027)
  const maxLoss = Math.round(shares * riskPer + charges)
  const target = +(entry + riskPer * 2).toFixed(2)
  return {
    entry, stop, target, shares, positionValue,
    positionPct: +((positionValue / capital) * 100).toFixed(1),
    maxLoss, maxLossPct: +((maxLoss / capital) * 100).toFixed(2),
    rr: 2, charges,
  }
}

// ---------- opportunities ----------
export interface Opportunity {
  ticker: string; setup: 'Pullback' | 'Breakout'; confidence: 'High' | 'Medium'
  votes: [number, number]; prob: number; reading: string; hitRate: string; card: RiskCard
}
const oppRaw: [string, 'Pullback' | 'Breakout', 'High' | 'Medium', number, number, string, string][] = [
  ['SUNPHARMA', 'Breakout', 'High', 4, 0.61, 'Closed above 52-week high on 1.8x average volume; weekly chart agrees.', '57% (41 of 72)'],
  ['LT', 'Pullback', 'High', 5, 0.63, 'Hammer at the 50-day average after a tight 6-day pullback, volume drying up.', '55% (38 of 69)'],
  ['HDFCBANK', 'Pullback', 'Medium', 3, 0.57, 'Bullish engulfing near 20-day average; sector flat, so confirmation is weaker.', '54% (37 of 68)'],
  ['TITAN', 'Breakout', 'Medium', 3, 0.56, 'Breakout from a 4-week base; volume only 1.3x, below the 1.5x rule.', 'unknown (21 signals)'],
  ['ITC', 'Pullback', 'Medium', 3, 0.55, 'Holding the 50-day average with small candles; no clear trigger yet.', '52% (29 of 56)'],
]
export const opportunities: Opportunity[] = oppRaw.map(([ticker, setup, confidence, v, prob, reading, hitRate]) => {
  const s = getStock(ticker)
  const entry = +(s.price * 1.004).toFixed(2)
  const stop = +(entry * (setup === 'Breakout' ? 0.955 : 0.96)).toFixed(2)
  return { ticker, setup, confidence, votes: [v, 5], prob, reading, hitRate, card: riskCard(entry, stop) }
})

export const funnel = [
  { label: 'Scanned', value: 500 },
  { label: 'Clean data', value: 470 },
  { label: 'Passed Minervini', value: 22 },
  { label: 'Good candle reading', value: 6 },
  { label: 'Confident prediction', value: 5 },
  { label: 'Within risk limits', value: 5 },
]

export const longTerm = [
  { ticker: 'TCS', direction: 'Stable', valuation: 'Fair', base: 12.4, bull: 19, bear: 5, flag: 'None', thesis: 'Deal pipeline intact; margin above 24%.' },
  { ticker: 'ICICIBANK', direction: 'Improving', valuation: 'Fair', base: 14.1, bull: 21, bear: 6, flag: 'None', thesis: 'ROA rising, credit costs falling.' },
  { ticker: 'ASIANPAINT', direction: 'Improving', valuation: 'Cheap', base: 15.3, bull: 23, bear: 7, flag: 'None', thesis: 'Volume recovery; PE below 5-year median.' },
  { ticker: 'INFY', direction: 'Stable', valuation: 'Fair', base: 12.1, bull: 17, bear: 4, flag: 'Watch: guidance cut risk', thesis: 'Large-deal wins offset weak discretionary spend.' },
]
export const thesisAlerts = [
  { ticker: 'BAJFINANCE', text: 'Thesis breaker nearing: gross NPA up 0.4 pts over two quarters (limit 0.8).', level: 'warn' },
  { ticker: 'ITC', text: 'Q2 results in line; thesis intact.', level: 'ok' },
]

// ---------- stock detail ----------
export const rulesChecklist = (t: string) => {
  const s = getStock(t)
  const rr = rng(t.length * 13 + 5)
  const p = s.price
  const rows: [string, string, boolean][] = [
    ['T1 Price above 150 & 200-day average', `₹${p} vs ₹${(p * 0.93).toFixed(0)} / ₹${(p * 0.88).toFixed(0)}`, true],
    ['T2 150-day above 200-day', `₹${(p * 0.93).toFixed(0)} > ₹${(p * 0.88).toFixed(0)}`, true],
    ['T3 200-day rising for 1+ month', '+2.1% over 30 days', true],
    ['T4 50-day above 150 & 200-day', `₹${(p * 0.97).toFixed(0)} > ₹${(p * 0.93).toFixed(0)}`, true],
    ['T5 Price above 50-day average', `${(((p / (p * 0.97)) - 1) * 100).toFixed(1)}% above`, true],
    ['T6 At least 25% above 52-week low', `${(18 + rr() * 30).toFixed(0)}% above (needs 25%)`, s.rules !== 'Fail'],
    ['T7 Within 25% of 52-week high', `${(rr() * 20).toFixed(0)}% below`, true],
    ['T8 RS rating 70 or higher', `${s.rs} (needs 70)`, s.rs >= 70],
    ['Stage 2 uptrend', 'Confirmed', s.rules !== 'Fail'],
    ['VCP base (manual confirm)', 'Pending your confirmation', false],
    ['Market above 50-day average', 'Nifty 50 +3.4% above', true],
  ]
  return rows.map(([rule, value, ok]) => ({ rule, value, ok }))
}

export const newsFor = (t: string) => [
  { headline: `${t}: brokerages raise target price after steady quarter`, source: 'Economic Times', age: '2 h ago', score: 0.62 },
  { headline: `${t} announces capex plan for next fiscal year`, source: 'Mint', age: '9 h ago', score: 0.31 },
  { headline: `Sector outlook mixed as input costs stay elevated`, source: 'Business Standard', age: '1 d ago', score: -0.18 },
  { headline: `${t} board meeting scheduled; no dividend change expected`, source: 'Moneycontrol', age: '1 d ago', score: 0.02 },
]

export const modelVotes = [
  { model: 'Logistic regression', vote: 'Up', prob: 0.56 },
  { model: 'LightGBM', vote: 'Up', prob: 0.63 },
  { model: 'Random Forest', vote: 'Up', prob: 0.59 },
  { model: 'XGBoost', vote: 'Up', prob: 0.61 },
  { model: 'Stacking', vote: 'Flat', prob: 0.52 },
]

export const pastPredictions = (t: string) => {
  const rr = rng(t.length * 97)
  const dates = businessDays(60).filter((_, i) => i % 5 === 0).slice(-10)
  return dates.map((date) => {
    const prob = 0.5 + rr() * 0.15
    const actual = (rr() - 0.46) * 6
    const pred = prob > 0.55 ? 'Up' : 'Flat'
    const right = pred === 'Up' ? actual > 1 : Math.abs(actual) <= 1
    return { date, pred, prob: +prob.toFixed(2), actual: +actual.toFixed(1), right }
  })
}

export const patternMarkers = (c: Candle[]) => {
  const r2 = rng(99)
  const out: { time: string; kind: 'Hammer' | 'Engulfing' | 'Doji' }[] = []
  for (let i = 20; i < c.length - 1; i += 1) {
    if (r2() > 0.96) out.push({ time: c[i].time, kind: (['Hammer', 'Engulfing', 'Doji'] as const)[Math.floor(r2() * 3)] })
  }
  return out
}

// ---------- scorecard / models ----------
export const models = [
  { name: 'Logistic regression', version: 'v12', status: 'live', hit: 52.9, n: 412, weight: 0.1, baseline: false },
  { name: 'LightGBM', version: 'v14', status: 'live', hit: 55.1, n: 412, weight: 0.35, baseline: false },
  { name: 'Random Forest', version: 'v9', status: 'live', hit: 54.0, n: 412, weight: 0.2, baseline: false },
  { name: 'XGBoost', version: 'v9', status: 'live', hit: 54.6, n: 412, weight: 0.25, baseline: false },
  { name: 'Stacking', version: 'v2', status: 'benched', hit: 51.3, n: 188, weight: 0.1, baseline: false },
]
export const baselines = [
  { name: 'Always Up', hit: 49.8 },
  { name: 'Last 5 days repeats', hit: 50.6 },
  { name: 'Buy and hold (Nifty)', hit: 50.1 },
]
export const hitRateTrend = Array.from({ length: 16 }, (_, i) => {
  const rr = rng(i + 3)
  return { week: `W${i + 1}`, ensemble: +(52 + rr() * 6).toFixed(1), baseline: +(49 + rr() * 3).toFixed(1) }
})
export const calibration = [
  { bucket: '50-55%', predicted: 52.5, actual: 51.2 },
  { bucket: '55-60%', predicted: 57.5, actual: 55.8 },
  { bucket: '60-65%', predicted: 62.5, actual: 60.4 },
  { bucket: '65%+', predicted: 68, actual: 63.1 },
]
export const modelHistory = [
  { date: '12 Dec', event: 'LightGBM v14 promoted: beat v13 by 1.4 pts on last 3 months (unseen)' },
  { date: '05 Dec', event: 'XGBoost v9 candidate rejected: worse than live on unseen data' },
  { date: '28 Nov', event: 'Stacking v2 benched: 30-day hit rate below baseline for 2 weeks' },
  { date: '21 Nov', event: 'Drift alarm (PSI 0.27 on India VIX); marked low confidence, retrain started' },
]

// ---------- equity / risk dashboard ----------
export const equityCurve = (() => {
  const rr = rng(21)
  let v = CAPITAL
  const d = businessDays(60)
  return d.map((date) => {
    v *= 1 + (rr() - 0.46) * 0.01
    return { date: date.slice(5), value: Math.round(v) }
  })
})()

export const openPositions = [
  { ticker: 'LT', sector: 'Capital Goods', entry: 3702, stop: 3555, shares: 10, riskPct: 0.74, pl: 2.1 },
  { ticker: 'ICICIBANK', sector: 'Banks', entry: 1360, stop: 1305, shares: 27, riskPct: 0.74, pl: -0.6 },
  { ticker: 'ITC', sector: 'FMCG', entry: 470, stop: 452, shares: 55, riskPct: 0.5, pl: 1.3 },
]
export const limits = [
  { label: 'Daily loss', used: 0.4, max: 2 },
  { label: 'Weekly loss', used: 1.1, max: 4 },
  { label: 'Open risk', used: 1.98, max: 5 },
  { label: 'Open positions', used: 3, max: 5 },
  { label: 'New trades this week', used: 2, max: 3 },
]

export const checklist = [
  'Stock passed the Minervini rules',
  'Setup is valid (pullback or breakout)',
  'Model says Up with at least 55%',
  'News mood is not negative',
  'No results due within 5 days',
  'Risk per trade is 1% or less',
  'I am not chasing (price within entry range)',
]

export const journal = [
  { date: '15 Dec', ticker: 'LT', result: '+1.4R', emotion: 'Calm', followed: true, note: 'Waited for the close above the signal high.', mistakes: [] as string[] },
  { date: '11 Dec', ticker: 'BAJFINANCE', result: '-1.0R', emotion: 'FOMO', followed: false, note: 'Entered before confirmation because it was running.', mistakes: ['Chasing', 'Early entry'] },
  { date: '08 Dec', ticker: 'TCS', result: '+2.0R', emotion: 'Calm', followed: true, note: 'Target hit on day 6.', mistakes: [] },
  { date: '03 Dec', ticker: 'INFY', result: '-0.4R', emotion: 'Anxious', followed: true, note: 'Time stop after 10 days.', mistakes: [] },
]
export const emotionStats = [
  { emotion: 'Calm', avgR: 1.1 },
  { emotion: 'Anxious', avgR: -0.2 },
  { emotion: 'FOMO', avgR: -0.9 },
  { emotion: 'Greedy', avgR: -0.6 },
]

// ---------- scanner ----------
export const scanner = stocks.map((s) => ({ ...s, t1to8: s.rules === 'Pass' ? 8 : s.rules === 'Watch' ? 7 : 3 + Math.floor((s.rs / 100) * 3) }))

export const backtests = [
  { setup: 'Trend pullback', trades: 142, win: 54, expectancy: 0.31, maxDD: -11.2 },
  { setup: 'Breakout', trades: 96, win: 47, expectancy: 0.22, maxDD: -14.0 },
  { setup: 'Oversold bounce', trades: 38, win: 50, expectancy: 0.05, maxDD: -9.4 },
]

// ---------- pipeline health ----------
export const stages = ['Data', 'Valid.', 'Rules', 'Feat.', 'Candle', 'News', 'ML', 'Risk', 'Final']
export type StageState = 'pass' | 'degraded' | 'fail' | 'skip'
export const pipelineGrid = (() => {
  const rr = rng(55)
  return stocks.slice(0, 12).map((s) => {
    const dropAt = s.rules === 'Fail' ? 2 : s.rules === 'Watch' ? 2 : rr() > 0.85 ? 5 : 99
    const row: StageState[] = stages.map((_, i) => {
      if (i === dropAt) return s.rules === 'Pass' ? 'degraded' : 'fail'
      if (i > dropAt) return 'skip'
      return 'pass'
    })
    return { ticker: s.ticker, row }
  })
})()
export const sources = [
  { name: 'yfinance (prices)', status: 'ok', fresh: '16:41 today', note: 'Primary' },
  { name: 'EODHD (fallback)', status: 'ok', fresh: 'standby', note: 'Circuit closed' },
  { name: 'Google News RSS', status: 'degraded', fresh: '3 h ago', note: '1 retry needed' },
  { name: 'Screener.in export', status: 'ok', fresh: 'Q2 import, 02 Dec', note: 'Manual quarterly' },
]
export const recentRuns = [
  { id: 'run-1217', when: 'Today 16:30', dur: '41 min', result: 'Published 19:24', ok: true, heals: 2 },
  { id: 'run-1216', when: 'Yesterday 16:30', dur: '39 min', result: 'Published 19:11', ok: true, heals: 0 },
  { id: 'run-1215', when: '15 Dec 16:30', dur: '58 min', result: 'Published 19:40', ok: true, heals: 5 },
  { id: 'run-1212', when: '12 Dec 16:30', dur: '12 min', result: 'Safe mode: index data missing', ok: false, heals: 3 },
]
export const jobs = [
  ['Main pipeline, India', 'Weekdays 4:30 PM'],
  ['News refresh', 'Every 3 hours'],
  ['Weekly retrain', 'Saturday 10:00 AM'],
  ['Long-term track', 'Sunday 11:00 AM'],
  ['Backup', 'Daily 2:00 AM'],
]

// ---------- market strip / hero ----------
const walk = (seed: number, up: boolean, n = 24) => {
  const rr = rng(seed)
  let v = 100
  return Array.from({ length: n }, () => (v += (rr() - (up ? 0.38 : 0.62)) * 3))
}
export const indices = ([
  ['NIFTY 50', 24680.4, 0.62], ['SENSEX', 81240.1, 0.55], ['BANK NIFTY', 53210.7, -0.21], ['NIFTY IT', 41890.3, 1.14],
  ['NIFTY MIDCAP', 58120.9, 0.38], ['INDIA VIX', 13.42, -3.1], ['USD/INR', 85.12, 0.05], ['GOLD', 78450, -0.34],
] as [string, number, number][]).map(([name, value, change], i) => ({ name, value, change, spark: walk(i * 11 + 3, change >= 0) }))

export const marketMood = { label: 'Risk-on', detail: 'Nifty above its 50-day average, VIX falling', score: 72 }
export const equityValues = equityCurve.map((e) => e.value)
