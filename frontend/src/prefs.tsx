import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
import { translate, translatePage, type Lang } from './i18n'

type Theme = 'light' | 'dark'
interface Prefs { theme: Theme; toggleTheme: () => void; lang: Lang; setLang: (l: Lang) => void; t: (s: string) => string }
const Ctx = createContext<Prefs>(null as never)
export const usePrefs = () => useContext(Ctx)

function load<T extends string>(key: string, fallback: T): T {
  try { return (localStorage.getItem(key) as T) || fallback } catch { return fallback }
}

export function PrefsProvider({ children }: { children: ReactNode }) {
  const [theme, setTheme] = useState<Theme>(() => load('cc-theme', matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'))
  const [lang, setLangState] = useState<Lang>(() => load('cc-lang', 'en'))
  useEffect(() => {
    document.documentElement.classList.toggle('dark', theme === 'dark')
    localStorage.setItem('cc-theme', theme)
  }, [theme])
  useEffect(() => translatePage(lang), [lang])                 // every page, including text that arrives after loading
  useEffect(() => {
    document.documentElement.lang = lang
    localStorage.setItem('cc-lang', lang)
  }, [lang])
  const value: Prefs = {
    theme, lang,
    toggleTheme: () => setTheme((x) => (x === 'dark' ? 'light' : 'dark')),
    setLang: setLangState,
    t: (s) => translate(lang, s),
  }
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>
}
