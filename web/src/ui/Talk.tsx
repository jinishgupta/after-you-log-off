import { useEffect, useRef, useState } from 'react'

const LONGEST = 8000

/** Hold to ask out loud, or type. The microphone is on only while the button is held. */
export function Talk({ busy, onAsk, saved }: { busy: boolean; onAsk: (body: Blob | string) => void; saved?: boolean }) {
  const [live, setLive] = useState(false)
  const [problem, setProblem] = useState('')
  const [text, setText] = useState('')
  const held = useRef(false)
  const rec = useRef<MediaRecorder | null>(null)
  const canRecord = !saved && 'MediaRecorder' in window && !!navigator.mediaDevices

  const stop = () => {
    held.current = false
    if (rec.current?.state === 'recording') rec.current.stop()
  }
  useEffect(() => stop, [])

  const start = async () => {
    if (busy || held.current) return
    held.current = true
    setProblem('')
    let mic: MediaStream
    try {
      mic = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } })
    } catch {
      held.current = false
      setProblem('The microphone is blocked. Allow it in your browser, or type your question.')
      return
    }
    const off = () => mic.getTracks().forEach((t) => t.stop())
    if (!held.current) {
      off()
      setProblem('Hold the button while you speak.')
      return
    }
    const parts: Blob[] = []
    const r = new MediaRecorder(mic, { audioBitsPerSecond: 32000 })
    const began = performance.now()
    const cap = setTimeout(stop, LONGEST)
    rec.current = r
    r.ondataavailable = (e) => e.data.size && parts.push(e.data)
    r.onstop = () => {
      clearTimeout(cap)
      off()
      setLive(false)
      if (performance.now() - began < 350) return setProblem('Hold the button while you speak.')
      onAsk(new Blob(parts, { type: r.mimeType || 'audio/webm' }))
    }
    r.start()
    setLive(true)
  }

  return (
    <form className={canRecord ? 'talk' : 'talk typed'} onSubmit={(e) => {
      e.preventDefault()
      const q = text.trim()
      if (!q || busy) return
      setText('')
      setProblem('')
      onAsk(q)
    }}>
      {canRecord && (
        <button type="button" className={live ? 'hold live' : 'hold'} disabled={busy}
          onPointerDown={(e) => { e.currentTarget.setPointerCapture(e.pointerId); start() }}
          onPointerUp={stop} onPointerCancel={stop} onContextMenu={(e) => e.preventDefault()}
          onKeyDown={(e) => { if ((e.key === ' ' || e.key === 'Enter') && !e.repeat) { e.preventDefault(); start() } }}
          onKeyUp={(e) => { if (e.key === ' ' || e.key === 'Enter') stop() }} onBlur={stop}>
          {live ? 'Listening' : 'Hold to talk'}
        </button>
      )}
      <input value={text} onChange={(e) => setText(e.target.value)} maxLength={200} aria-label="Ask them something" placeholder="Were you talking about me?" />
      <button type="submit" disabled={busy || !text.trim()}>Ask</button>
      <p className="fine">{problem ? <span className="problem" role="alert">{problem}</span> : saved ? 'This is a saved copy of the party, so the answers were written in advance.' : 'Questions are sent to Deepgram and Google to be answered. We do not keep recordings.'}</p>
    </form>
  )
}
