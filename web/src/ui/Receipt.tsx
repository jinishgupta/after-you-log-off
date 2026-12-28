import { motion, useMotionValue, useSpring, useTransform, useVelocity } from 'motion/react'
import { useState } from 'react'
import { calm, NAMES, type Scene, type Slip } from '../stage'
import { Mark } from './Subtitles'

function Nag({ slip }: { slip: Slip }) {
  const [state, setState] = useState<'idle' | 'busy' | { url: string } | { error: string }>('idle')
  if (typeof state === 'object' && 'url' in state)
    return <a className="nag" href={state.url} target="_blank" rel="noreferrer">Open the GitHub issue</a>
  return (
    <>
      <button className="nag" disabled={state === 'busy'} onClick={async () => {
        setState('busy')
        try {
          const r = await fetch('/api/nag', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Party': '1' }, body: JSON.stringify({ id: slip.id }) })
          const got = await r.json()
          setState(r.ok ? { url: got.url } : { error: got.error })
        } catch {
          setState({ error: 'Could not reach the party. Check your connection and try again.' })
        }
      }}>{state === 'busy' ? 'Creating the issue' : 'Create a GitHub issue'}</button>
      {typeof state === 'object' && <p className="problem" role="alert">{state.error}</p>}
    </>
  )
}

/** The evidence, on a crumpled till receipt you can drag about. */
export function Receipt({ scene }: { scene: Scene }) {
  const x = useMotionValue(0)
  const swing = useSpring(useTransform(useVelocity(x), [-1400, 1400], [13, -13]), { stiffness: 130, damping: 9 })
  const still = calm()
  return (
    <motion.div className="receipt-drop" initial={still ? { opacity: 0 } : { y: '-115vh', rotate: -16 }}
      animate={still ? { opacity: 1 } : { y: 0, rotate: 2.2 }} exit={{ y: '-115vh' }} transition={{ type: 'spring', stiffness: 95, damping: 12 }}>
      <motion.aside className="receipt" drag dragElastic={0.16} dragConstraints={{ left: -320, right: 60, top: -60, bottom: 120 }}
        style={{ x, rotate: still ? 0 : swing }} aria-label="Hangover note">
        <h2>Hangover note</h2>
        <p className="thanks">{scene.who === 'santa' ? 'Things Santa let slip this year' : 'Things you let slip this year'}</p>
        <ul>
          {scene.receipt.map((s) => (
            <li key={s.id}>
              <strong>{s.title}</strong>
              <span>{s.detail}</span>
              <div className="sources">
                {s.sources.map((src, i) => src.url
                  ? <a key={i} href={src.url} target="_blank" rel="noreferrer" title={src.label}><Mark app={src.app} size={16} />{NAMES[src.app]}</a>
                  : <span key={i} title={src.label}><Mark app={src.app} size={16} />{NAMES[src.app]}</span>)}
              </div>
              {scene.can_nag && <Nag slip={s} />}
            </li>
          ))}
        </ul>
        {!scene.receipt.length && <p>Nothing slipped. Your apps are furious.</p>}
        <p className="total"><span>Total regrets</span><span>{scene.receipt.length}</span></p>
      </motion.aside>
    </motion.div>
  )
}
