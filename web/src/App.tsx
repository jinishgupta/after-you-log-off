import { AnimatePresence, motion } from 'motion/react'
import { lazy, Suspense, useCallback, useEffect, useRef, useState } from 'react'
import { fetchAhead, PartyAudio } from './audio'
import { calm, stage, type Line, type Phase, type Scene } from './stage'
import { Keyhole } from './ui/Keyhole'
import { Receipt } from './ui/Receipt'
import { Subtitles } from './ui/Subtitles'
import { Talk } from './ui/Talk'
import { Visit } from './ui/Visit'

const loadWorld = () => import('./scene/World')
const World = lazy(loadWorld)
const FlatFallback = lazy(() => import('./ui/FlatFallback'))
const wait = (ms: number) => new Promise<void>((r) => setTimeout(r, ms))

function has3D() {
  if (new URLSearchParams(location.search).has('flat')) return false
  try {
    return !!document.createElement('canvas').getContext('webgl2')
  } catch {
    return false
  }
}

export default function App() {
  const [scene, setScene] = useState<Scene | null>(null)
  const [error, setError] = useState('')
  const [phase, setPhaseState] = useState<Phase>('loading')
  const [line, setLine] = useState<Line | null>(null)
  const [asked, setAsked] = useState('')
  const [busy, setBusy] = useState(false)
  const [muted, setMuted] = useState(false)
  const [fonts, setFonts] = useState(false)
  const [drawn, setDrawn] = useState(false)
  const [solid] = useState(has3D)
  const [santa, setSanta] = useState<Scene | null>(null)
  const [arranging, setArranging] = useState(false)
  const audio = useRef<PartyAudio | null>(null)
  /** Goes up whenever the story changes course, so an older thread knows to stop. */
  const run = useRef(0)
  /** The last few questions and answers. Only this page remembers them. */
  const talked = useRef<[string, string][]>([])

  const setPhase = useCallback((p: Phase) => {
    stage.phase = p
    setPhaseState(p)
  }, [])

  const host = useCallback((s: Scene) => {
    talked.current = []
    setScene(s)
    const [first, second, ...rest] = s.lines
    fetchAhead([first, second, s.freeze, ...rest, s.shh, ...s.canned].filter(Boolean))
  }, [])

  const fetchScene = useCallback(async () => {
    setError('')
    try {
      let r = await fetch('/api/party').catch(() => null)
      if (!r || (!r.ok && r.status !== 503)) {
        // The backup copy has no server, only a saved party beside the page.
        const saved = await fetch('party.json').catch(() => null)
        if (saved?.ok) r = saved
      }
      if (!r) throw new Error()
      const got = await r.json()
      if (!r.ok) throw new Error(got.error)
      if (got.who === 'santa') setSanta(got)
      host(got)
    } catch (e) {
      setError(e instanceof Error && e.message.startsWith('The party') ? e.message : 'Could not reach the party. Check your connection.')
    }
  }, [host])

  useEffect(() => {
    fetchScene()
    // The room is the biggest file, so fetch it alongside the party. If this fails, showing it tries again.
    if (solid) loadWorld().catch(() => {})
    // The lettering in the room is drawn with this font, so wait for it, but not forever.
    Promise.race([document.fonts.load('40px "Bagel Fat One"', 'Aa'), wait(2500)]).then(() => setFonts(true))
    const move = (e: PointerEvent) => {
      stage.pointer.x = (e.clientX / innerWidth) * 2 - 1
      stage.pointer.y = 1 - (e.clientY / innerHeight) * 2
    }
    addEventListener('pointermove', move)
    addEventListener('pointerdown', move)
    return () => {
      removeEventListener('pointermove', move)
      removeEventListener('pointerdown', move)
    }
  }, [fetchScene, solid])

  const ready = useCallback(() => setDrawn(true), [])
  useEffect(() => {
    if (scene && drawn && stage.phase === 'loading') setPhase('hallway')
  }, [scene, drawn, setPhase])

  const sound = () => {
    audio.current ??= new PartyAudio()
    audio.current.staged = scene?.staged ?? false
    audio.current.unlock()
    return audio.current
  }

  const say = async (a: PartyAudio, l: Line) => {
    setLine(l)
    await a.say(l)
  }

  const listen = async () => {
    if (!scene) return
    const mine = ++run.current
    const on = () => run.current === mine
    const a = sound()
    a.place('hall')
    a.startMusic()
    setPhase('leaning')
    await wait(calm() ? 100 : 900)
    if (!on()) return
    a.place('keyhole')
    setPhase('peeking')
    await wait(900)
    for (const l of [...scene.lines, scene.shh]) {
      if (!on()) return
      await say(a, l)
      if (!on()) return
      await wait(260)
    }
    if (on()) setLine(null)
  }

  const walkIn = async () => {
    if (!scene) return
    const mine = ++run.current
    const on = () => run.current === mine
    const a = sound()
    a.hush()
    setLine(null)
    if (stage.phase === 'hallway') a.startMusic()
    a.place('room')
    a.creak()
    setPhase('opening')
    await wait(330)
    if (!on()) return
    a.scratch()
    a.stopMusic()
    stage.frozen = true
    await wait(750)
    if (!on()) return
    setPhase('caught')
    // The silence is the joke. Leave it alone.
    await wait(2300)
    if (!on()) return
    await say(a, scene.freeze)
    if (!on()) return
    await wait(1100)
    if (!on()) return
    setLine(null)
    a.rustle()
    setPhase('hanging')
  }

  const ask = async (body: Blob | string) => {
    if (!scene || busy) return
    const mine = ++run.current
    const a = sound()
    a.hush()
    setBusy(true)
    setLine(null)
    setAsked('')
    stage.glancing = true
    const typed = typeof body === 'string'
    const answer = scene.backup ? Promise.resolve({ ...scene.canned[Math.floor(Math.random() * scene.canned.length)], question: undefined }) : fetch('/api/talk', {
      method: 'POST',
      headers: { 'X-Party': '1', 'Content-Type': typed ? 'application/json' : body.type, ...(scene.visit ? { 'X-Visit': scene.visit } : {}), 'X-Before': encodeURIComponent(JSON.stringify(talked.current)) },
      body: typed ? JSON.stringify({ text: body }) : body,
      signal: AbortSignal.timeout(20000),
    }).then((r) => {
      if (r.status === 410) return { speaker: 'calendar', text: 'This party ended a while ago. Type your username again for another.', question: undefined }
      return r.ok ? r.json() : Promise.reject(new Error())
    }).catch(() => scene.canned[Math.floor(Math.random() * scene.canned.length)])
    const [got] = await Promise.all([answer, wait(1100)])
    stage.glancing = false
    if (run.current !== mine) return setBusy(false)
    const question = got.question ?? (typed ? body : '')
    const lines: Line[] = got.then ? [got, got.then] : [got]
    if (question && got.saved === false) talked.current = [...talked.current, [question, lines.map((l) => `${l.speaker}: ${l.text}`).join('\n')] as [string, string]].slice(-3)
    fetchAhead(lines)
    setAsked(question)
    for (const l of lines) {
      await say(a, l)
      if (run.current !== mine) return setBusy(false)
    }
    setBusy(false)
    await wait(3500)
    if (run.current === mine) {
      setLine(null)
      setAsked('')
    }
  }

  const leave = () => {
    run.current++
    audio.current?.hush()
    audio.current?.stopMusic()
    audio.current?.place('hall')
    stage.frozen = stage.glancing = false
    setBusy(false)
    setLine(null)
    setAsked('')
    setPhase('hallway')
  }

  const doMe = () => {
    leave()
    setTimeout(() => document.getElementById('github-user')?.focus(), 60)
  }

  const found = scene?.receipt.length ?? 0
  const intro = scene?.who === 'santa' ? 'Santa has gone to bed. His apps are throwing a party, and they are talking about him.'
    : scene?.who === 'guest' ? `${scene.name} has gone to bed. ${found ? 'The tree brought commits, and everyone is talking.' : 'The tree found nothing suspicious, and everyone is furious.'}`
    : 'You have logged off. Your apps are throwing a party, and they are talking about you.'
  const inHall = phase === 'loading' || phase === 'hallway'
  return (
    <main data-phase={phase}>
      <div className="world">
        {fonts && scene && (
          <Suspense fallback={null}>
            {solid ? <World hat={scene.who === 'santa'} onReady={ready} /> : <FlatFallback phase={phase} onReady={ready} />}
          </Suspense>
        )}
      </div>
      <Keyhole phase={phase} />

      <AnimatePresence>
        {inHall && (
          <motion.header key="title" className="title" exit={{ opacity: 0 }} transition={{ duration: 0.25 }}>
            <h1>After You Log Off</h1>
            {error ? (
              <div role="alert"><p>{error}</p><button className="main" onClick={fetchScene}>Try again</button></div>
            ) : phase === 'loading' ? (
              <p>Someone is putting the lights on.</p>
            ) : (
              <>
                <p>{intro}</p>
                <div className="choices">
                  <button className="main" disabled={arranging} onClick={listen}>Listen at the door</button>
                  <button className="plain" disabled={arranging} onClick={walkIn}>Walk straight in</button>
                  {scene?.who === 'guest' && santa && <button className="plain" onClick={() => host(santa)}>Back to Santa's party</button>}
                </div>
                {scene?.who === 'santa' && !scene.backup && <Visit onBusy={setArranging} onParty={host} />}
              </>
            )}
          </motion.header>
        )}
      </AnimatePresence>

      <Subtitles line={line} asked={asked} />
      {phase === 'peeking' && <button className="main walk-in" onClick={walkIn}>Walk in</button>}
      <AnimatePresence>{phase === 'hanging' && scene && <Receipt key="receipt" scene={scene} />}</AnimatePresence>
      {phase === 'hanging' && <Talk busy={busy} onAsk={ask} saved={scene?.backup} />}

      <nav className="corner">
        {phase === 'hanging' && scene?.who === 'santa' && !scene.backup && <button className="plain" onClick={doMe}>Now do me</button>}
        {phase === 'hanging' && <button className="plain" onClick={leave}>Back out slowly</button>}
        {!inHall && <button className="plain" aria-pressed={muted} onClick={() => { audio.current?.mute(!muted); setMuted(!muted) }}>{muted ? 'Turn sound on' : 'Turn sound off'}</button>}
      </nav>
    </main>
  )
}
