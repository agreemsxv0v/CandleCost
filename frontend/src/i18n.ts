import { hiMore } from './i18n.hi'

export type Lang = 'en' | 'hi'
export const languages: { code: Lang; label: string }[] = [
  { code: 'en', label: 'Eng' },
  { code: 'hi', label: 'Hin' },
]

// Keys are the English strings used in the UI. Missing translations fall back to English.
// To add a language, add its code above and a new column here.
const hi: Record<string, string> = {
  // navigation and layout
  'Today’s opportunities': 'आज के अवसर',
  'Watchlist': 'वॉचलिस्ट',
  'Discover': 'खोजें',
  'Rules scanner': 'नियम स्कैनर',
  'Trade planner & risk': 'ट्रेड प्लानर और जोखिम',
  'Journal & review': 'जर्नल और समीक्षा',
  'Scorecard & models': 'स्कोरकार्ड और मॉडल',
  'Long-term': 'दीर्घकालिक',
  'Paper trading': 'पेपर ट्रेडिंग',
  'Daily brief': 'दैनिक सारांश',
  'Pipeline health': 'पाइपलाइन स्थिति',
  'Settings': 'सेटिंग्स',
  'Personal research tool': 'व्यक्तिगत शोध उपकरण',
  'Pipeline healthy': 'पाइपलाइन स्वस्थ',
  'Last run 7:24 PM IST': 'पिछला रन शाम 7:24 IST',
  'Thu 17 Dec 2026 · NSE closed · Nifty 50 above 50-day average': 'गुरु 17 दिस 2026 · NSE बंद · निफ्टी 50, 50-दिन औसत से ऊपर',
  'UI preview: all numbers are random sample data': 'UI पूर्वावलोकन: सभी संख्याएँ नमूना डेटा हैं',
  'Personal research tool. Predictions are experimental and often wrong. Not investment advice.': 'व्यक्तिगत शोध उपकरण। अनुमान प्रयोगात्मक हैं और अक्सर गलत होते हैं। निवेश सलाह नहीं।',
  'Collapse': 'छोटा करें',
  'Light': 'लाइट',
  'Dark': 'डार्क',
  'Sign in to your research dashboard': 'अपने शोध डैशबोर्ड में साइन इन करें',
  'Username': 'यूज़रनेम', 'Password': 'पासवर्ड', 'Show': 'दिखाएँ', 'Hide': 'छिपाएँ',
  'Sign in': 'साइन इन', 'Signing in…': 'साइन इन हो रहा है…', 'Sign out': 'साइन आउट', 'Logout': 'लॉगआउट', 'Signed in as': 'इस रूप में साइन इन',
  'Enter your username and password.': 'अपना यूज़रनेम और पासवर्ड दर्ज करें।',
  'Incorrect username or password.': 'यूज़रनेम या पासवर्ड गलत है।',
  'More': 'और', 'Search': 'खोजें', 'Search pages and stocks…': 'पेज और स्टॉक खोजें…', 'No results': 'कोई परिणाम नहीं', 'navigate': 'चुनें', 'open': 'खोलें',
  'Risk-on': 'जोखिम-ऑन', 'Paper equity': 'पेपर इक्विटी', 'Good morning': 'सुप्रभात', 'Good afternoon': 'नमस्कार', 'Good evening': 'शुभ संध्या',
  // page headers
  'Published 7:24 PM IST · every stock below passed all nine checks in the same run · sitting out is a valid decision': 'शाम 7:24 IST पर प्रकाशित · नीचे हर स्टॉक ने उसी रन में सभी नौ जाँचें पास कीं · न खरीदना भी एक सही निर्णय है',
  'Up to about 50 stocks. Click a stock for its full report card.': 'लगभग 50 स्टॉक तक। पूरी रिपोर्ट के लिए स्टॉक पर क्लिक करें।',
  'Rules scanner & strategy lab': 'नियम स्कैनर और रणनीति लैब',
  'Trade planner & risk dashboard': 'ट्रेड प्लानर और जोखिम डैशबोर्ड',
  'Journal & weekly review': 'जर्नल और साप्ताहिक समीक्षा',
  'Scorecard & models ': 'स्कोरकार्ड और मॉडल',
  'Long-term track': 'दीर्घकालिक ट्रैक',
  'Weekly. Is the business improving, at a sensible price, and what could go wrong? Never a daily prediction.': 'साप्ताहिक। क्या कंपनी सुधर रही है, सही कीमत पर है, और क्या गलत हो सकता है? कभी दैनिक अनुमान नहीं।',
  'Every threshold in the rules is a setting.': 'नियमों की हर सीमा एक सेटिंग है।',
  'Rules and limits': 'नियम और सीमाएँ',
  // tabs
  'Swing (daily)': 'स्विंग (दैनिक)',
  'Long-term (weekly)': 'दीर्घकालिक (साप्ताहिक)',
  // stats
  'Opportunities': 'अवसर',
  'Paper P&L (30d)': 'पेपर P&L (30 दिन)',
  'Live hit rate': 'लाइव सफलता दर',
  'Open risk': 'खुला जोखिम',
  'Plan followed': 'योजना का पालन',
  'You vs model': 'आप बनाम मॉडल',
  // cards
  'Where stocks dropped out today': 'आज स्टॉक कहाँ बाहर हुए',
  'Long-term candidates': 'दीर्घकालिक उम्मीदवार',
  'Thesis alerts': 'थीसिस अलर्ट',
  'Candidates': 'उम्मीदवार',
  '1-year chart': '1 वर्ष का चार्ट',
  'Chart reading': 'चार्ट विश्लेषण',
  'Risk card': 'जोखिम कार्ड',
  'News and sentiment': 'समाचार और भावना',
  'Past predictions for this stock': 'इस स्टॉक के पिछले अनुमान',
  'Prediction (next 5 trading days)': 'अनुमान (अगले 5 ट्रेडिंग दिन)',
  'Plan a trade': 'ट्रेड की योजना बनाएँ',
  'Limits': 'सीमाएँ',
  'Open positions': 'खुली पोज़िशन',
  'Paper equity curve (60 days)': 'पेपर इक्विटी कर्व (60 दिन)',
  'Trade journal': 'ट्रेड जर्नल',
  'Models': 'मॉडल',
  'Model history': 'मॉडल इतिहास',
  'Data sources': 'डेटा स्रोत',
  'Scheduled jobs (IST)': 'निर्धारित कार्य (IST)',
  'Recent runs and incidents': 'हाल के रन और घटनाएँ',
  'Long-term risk rules': 'दीर्घकालिक जोखिम नियम',
  // table heads
  'Stock': 'स्टॉक', 'Sector': 'सेक्टर', 'Price': 'कीमत', 'Day': 'दिन', 'Minervini': 'मिनरविनी',
  'Prediction (5d)': 'अनुमान (5 दिन)', 'Chance': 'संभावना', 'Result': 'परिणाम', 'Date': 'तारीख',
  'Predicted': 'अनुमानित', '5-day move': '5-दिन चाल', 'Direction': 'दिशा', 'Valuation': 'मूल्यांकन',
  'Red flags': 'रेड फ्लैग', 'Thesis': 'थीसिस', 'Model': 'मॉडल', 'Version': 'संस्करण', 'Status': 'स्थिति',
  'Hit rate': 'सफलता दर', 'Scored': 'स्कोर', 'Weight': 'वज़न', 'Rules met': 'पूरे नियम', 'Setup': 'सेटअप',
  'Trades': 'ट्रेड', 'Win rate': 'जीत दर', 'Job': 'कार्य', 'When': 'कब', 'Run': 'रन', 'Started': 'शुरू',
  'Duration': 'अवधि', 'Auto-heals': 'ऑटो-हील', 'Risk': 'जोखिम', 'P/L': 'लाभ/हानि',
  // misc buttons
  'Plan this trade': 'यह ट्रेड प्लान करें',
  'Save paper plan': 'पेपर प्लान सहेजें',
  'Pre-trade checklist': 'ट्रेड से पहले की जाँच-सूची',
  'I understand I can lose this money.': 'मैं समझता हूँ कि मैं यह पैसा खो सकता हूँ।',
  'Clean view (hide noise)': 'साफ़ दृश्य (शोर छिपाएँ)',
  'Rerun': 'फिर चलाएँ',
}

const apos = (x: string) => x.replace(/’/g, "'")
const hiAll: Record<string, string> = {}
for (const [k, v] of Object.entries({ ...hi, ...hiMore })) hiAll[apos(k.trim())] = v
const dict: Record<Lang, Record<string, string>> = { en: {}, hi: hiAll }

const MONTH: Record<string, string> = { Jan: 'जन', Feb: 'फ़र', Mar: 'मार्च', Apr: 'अप्रै', May: 'मई', Jun: 'जून', Jul: 'जुला', Aug: 'अग', Sep: 'सित', Sept: 'सित', Oct: 'अक्टू', Nov: 'नव', Dec: 'दिस' }
const WEEK: Record<string, string> = { Mon: 'सोम', Tue: 'मंगल', Wed: 'बुध', Thu: 'गुरु', Fri: 'शुक्र', Sat: 'शनि', Sun: 'रवि' }
const MON_RE = 'Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sept|Sep|Oct|Nov|Dec'
const hits = (x: string, ch: string) => x.split(ch).length - 1

// Sentences that carry a name or a word that changes. Everything else is a plain phrase in the dictionary.
const RULES: [RegExp, (m: RegExpMatchArray) => string][] = [
  [/^Remove (.+)$/, (m) => `${m[1]} हटाएँ`],
  [/^Delete (.+)$/, (m) => `${m[1]} मिटाएँ`],
  [/^(\S+) report$/, (m) => `${m[1]} रिपोर्ट`],
  [/^Added (\S+)\.$/, (m) => `${m[1]} जोड़ा गया।`],
]

function lookup(core: string, d: Record<string, string>, depth = 0): string | null {
  const c = apos(core)
  if (d[c] !== undefined) return d[c]
  const nums: string[] = [], months: string[] = [], days: string[] = []
  let key = c.replace(/\d+(?:,\d{2,3})*(?:\.\d+)?/g, (m) => { nums.push(m); return '#' })
  key = key.replace(new RegExp(`# (${MON_RE})\\b`, 'g'), (_, m) => { months.push(m); return '# @M' })
  key = key.replace(new RegExp(`\\b(${MON_RE})\\b #`, 'g'), (_, m) => { months.push(m); return '@M #' })
  key = key.replace(/\b(Mon|Tue|Wed|Thu|Fri|Sat|Sun)(?=, #)/g, (_, m) => { days.push(m); return '@W' })
  if (key !== c && d[key] !== undefined) {
    const t = d[key]
    if (hits(t, '#') === nums.length && hits(t, '@M') === months.length && hits(t, '@W') === days.length)
      { let i = 0; return t.replace(/#\d?|@M|@W/g, (tok) => (tok === '@M' ? MONTH[months.shift()!] : tok === '@W' ? WEEK[days.shift()!] : tok.length > 1 ? nums[+tok[1] - 1] : nums[i++])) }   // #2 means "the second number" when Hindi puts them in another order
  }
  if (depth > 2) return null
  for (const [re, f] of RULES) { const m = c.match(re); if (m) return f(m) }
  const part = (x: string) => lookup(x, d, depth + 1)
  if (c.startsWith('· ')) { const r = part(c.slice(2)); if (r) return `· ${r}` }
  if (c.includes(' · ')) {
    const bits = c.split(' · '); const out = bits.map((b) => part(b)); if (out.some(Boolean)) return bits.map((b, i) => out[i] ?? b).join(' · ')
  }
  let m = c.match(/^(.*\S) (\(.+\))$/)
  if (m) { const a = part(m[1]); if (a) return `${a} ${part(m[2]) ?? m[2]}` }
  m = c.match(/^(.+?): (.+)$/)
  if (m) { const a = part(m[1]); if (a) return `${a}: ${part(m[2]) ?? m[2]}` }
  return null
}

/** Hindi (or the same text when there is none). Keeps the spaces around the text; numbers and dates keep their place in the sentence. */
export const translate = (lang: Lang, s: string) => {
  const d = dict[lang]
  if (!s || lang === 'en') return s
  const core = s.replace(/\s+/g, ' ').trim()
  if (!core) return s
  const r = lookup(core, d)
  if (r === null) return s
  return s.slice(0, s.length - s.trimStart().length) + r + s.slice(s.trimEnd().length)
}

// ---- translate what is already on screen (every page, including text that arrives later) ----
const SKIP = new Set(['SCRIPT', 'STYLE', 'TEXTAREA', 'INPUT', 'CODE'])
const ATTRS = ['placeholder', 'title', 'aria-label']
const original = new WeakMap<Node, string>()
const originalAttr = new WeakMap<Element, Record<string, string>>()

function textNode(n: Text, lang: Lang) { if (n.parentElement?.closest('[translate=no]')) return;
  const now = n.nodeValue ?? '', was = original.get(n)
  if (was !== undefined && translate(lang, was) === now) return          // already done
  if (!/[A-Za-z]/.test(now)) return
  const t = translate(lang, now)
  original.set(n, now)
  if (t !== now) n.nodeValue = t
}
function attrs(e: Element, lang: Lang) {
  for (const a of ATTRS) {
    const now = e.getAttribute(a); if (!now) continue
    const store = originalAttr.get(e) ?? {}; const was = store[a]
    if (was !== undefined && translate(lang, was) === now) continue
    const t = translate(lang, now); store[a] = now; originalAttr.set(e, store)
    if (t !== now) e.setAttribute(a, t)
  }
}
function walk(root: Node, lang: Lang) {
  if (root.nodeType === 3) { if (!SKIP.has((root.parentElement?.tagName) ?? '')) textNode(root as Text, lang); return }
  if (root.nodeType !== 1) return
  const el = root as Element
  if (SKIP.has(el.tagName)) return
  attrs(el, lang)
  const w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT)
  for (let n = w.nextNode(); n; n = w.nextNode()) {
    if (n.nodeType === 3) { if (!SKIP.has(n.parentElement?.tagName ?? '')) textNode(n as Text, lang) } else attrs(n as Element, lang)
  }
}
function restore(root: Node, lang: Lang) {
  const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT)
  for (let n: Node | null = w.currentNode; n; n = w.nextNode()) {
    if (n.nodeType === 3) { const o = original.get(n); if (o !== undefined && n.nodeValue !== o && n.nodeValue === translate(lang, o)) n.nodeValue = o }   // only our own translation, never newer text React wrote
    else if (n.nodeType === 1) {
      const st = originalAttr.get(n as Element); if (st) for (const a of Object.keys(st)) if ((n as Element).getAttribute(a) === translate(lang, st[a])) (n as Element).setAttribute(a, st[a])
    }
  }
}

/** Start translating the page into `lang`. Returns a function that stops and puts the English back. */
export function translatePage(lang: Lang): () => void {
  if (lang === 'en') return () => {}
  walk(document.body, lang)
  const obs = new MutationObserver((list) => {
    for (const m of list) {
      if (m.type === 'childList') m.addedNodes.forEach((n) => walk(n, lang))
      else if (m.type === 'characterData') { if (m.target.parentElement && !SKIP.has(m.target.parentElement.tagName)) textNode(m.target as Text, lang) }
      else if (m.type === 'attributes') attrs(m.target as Element, lang)
    }
  })
  obs.observe(document.body, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ATTRS })
  return () => { obs.disconnect(); restore(document.body, lang) }
}
