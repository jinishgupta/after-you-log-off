import { useEffect, useState } from 'react'
import { calm, type Scene } from '../stage'

const WAITING = ['Your apps are putting their sweaters on.', 'The tree is reading your commits.', 'They are getting their stories straight.', 'Nearly there. The calendar wants another rehearsal.']

const offset = () => {
  const m = -new Date().getTimezoneOffset()
  const two = (n: number) => String(Math.floor(n)).padStart(2, '0')
  return `${m < 0 ? '-' : '+'}${two(Math.abs(m) / 60)}:${two(Math.abs(m) % 60)}`
}

/** Type a GitHub username and the same three apps gossip about that instead. */
export function Visit({ onParty, onBusy }: { onParty: (s: Scene) => void; onBusy: (b: boolean) => void }) {
  const [user, setUser] = useState('')
  const [busy, setBusy] = useState(false)
  const [step, setStep] = useState(0)
  const [problem, setProblem] = useState('')

  useEffect(() => {
    if (!busy) return
    setStep(0)
    const t = setInterval(() => setStep((s) => Math.min(s + 1, WAITING.length - 1)), calm() ? 8000 : 4500)
    return () => clearInterval(t)
  }, [busy])

  return (
    <form className="visit" aria-busy={busy} onSubmit={async (e) => {
      e.preventDefault()
      if (busy || !user.trim()) return
      setBusy(true)
      onBusy(true)
      setProblem('')
      try {
        const r = await fetch('/api/visit', {
          method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Party': '1' },
          body: JSON.stringify({ user: user.trim(), offset: offset() }), signal: AbortSignal.timeout(80000),
        })
        const got = await r.json()
        if (r.ok) onParty(got)
        else setProblem(got.error)
      } catch {
        setProblem('Could not set up your party. Check your connection and try again.')
      }
      setBusy(false)
      onBusy(false)
    }}>
      <label htmlFor="github-user">Now hear what they say about you</label>
      <div className="row">
        <input id="github-user" value={user} onChange={(e) => setUser(e.target.value)} maxLength={40} placeholder="GitHub username"
          autoComplete="off" autoCapitalize="none" spellCheck={false} disabled={busy} />
        <button type="submit" disabled={busy || !user.trim()}>Throw my party</button>
      </div>
      <p className="small" role={problem ? 'alert' : 'status'}>
        {problem ? <span className="problem">{problem}</span> : busy && WAITING[step]}
      </p>
    </form>
  )
}
