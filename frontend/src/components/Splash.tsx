import { useEffect, useState } from 'react'
import { config } from '../config'
import CCLogo from './CCLogo'
import Wordmark from './Wordmark'

/** Full-screen intro, shown once per browser tab session. Click or press any key to skip. */
export default function Splash() {
  const [phase, setPhase] = useState<'show' | 'fade' | 'gone'>(() => (sessionStorage.getItem('cc-splash') ? 'gone' : 'show'))
  useEffect(() => {
    if (phase !== 'show') return
    sessionStorage.setItem('cc-splash', '1')
    const a = setTimeout(() => setPhase('fade'), 2800)
    const skip = () => setPhase('fade')
    window.addEventListener('keydown', skip)
    return () => { clearTimeout(a); window.removeEventListener('keydown', skip) }
  }, [phase])
  useEffect(() => {
    if (phase !== 'fade') return
    const b = setTimeout(() => setPhase('gone'), 600)
    return () => clearTimeout(b)
  }, [phase])
  if (phase === 'gone') return null
  return (
    <div onClick={() => setPhase('fade')} className={`fixed inset-0 z-[300] flex cursor-pointer flex-col items-center justify-center bg-[#08090b] transition-opacity duration-500 ${phase === 'fade' ? 'opacity-0' : 'opacity-100'}`}
      style={{ backgroundImage: 'radial-gradient(circle at 30% 20%, rgb(29 111 232 / .28), transparent 45%), radial-gradient(circle at 75% 80%, rgb(139 92 246 / .22), transparent 45%)' }}>
      <CCLogo className="h-28 w-64" />
      <div className="page-enter mt-6" style={{ animationDelay: '1.6s' }}><Wordmark className="text-4xl" onDark /></div>
      <div className="page-enter mt-1 text-sm text-[#94a3b8]" style={{ animationDelay: '1.9s' }}>Disciplined decisions, honest numbers</div>
    </div>
  )
}
