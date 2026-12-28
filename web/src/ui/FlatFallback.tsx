import { motion } from 'motion/react'
import { useEffect, useRef } from 'react'
import { GUESTS, stage, type Guest, type Phase } from '../stage'

const X: Record<Guest, number> = { calendar: 105, github: 200, notion: 295 }
const WOOL: Record<Guest, string> = { calendar: '#D99A1E', github: '#F2799A', notion: '#BFE0E2' }

/** The same party as a paper cut-out, for devices without 3D. */
export default function FlatFallback({ phase, onReady }: { phase: Phase; onReady: () => void }) {
  const root = useRef<SVGSVGElement>(null)
  const open = phase === 'opening' || phase === 'caught' || phase === 'hanging'
  const seen = open || phase === 'peeking'
  const wide = innerWidth / innerHeight > 0.85
  useEffect(onReady, [onReady])
  useEffect(() => {
    let id = 0
    const draw = (now: number) => {
      const svg = root.current
      if (svg) for (const g of GUESTS) {
        const el = svg.querySelector<SVGGElement>(`#${g}`)!
        if (!stage.frozen) el.setAttribute('transform', `translate(${X[g]} ${210 - Math.abs(Math.sin(now / 210 + X[g])) * 7})`)
        const look = stage.frozen ? stage.pointer : { x: Math.sin(now / 900 + X[g]) * 0.6, y: 0 }
        el.querySelectorAll('.pupil').forEach((p) => p.setAttribute('transform', `translate(${look.x * 4} ${-look.y * 3.4})`))
        el.querySelector('.mouth')!.setAttribute('ry', String(stage.speaker === g ? 2 + stage.level * 8 : stage.frozen ? 1.2 : 2.5))
      }
      id = requestAnimationFrame(draw)
    }
    id = requestAnimationFrame(draw)
    return () => cancelAnimationFrame(id)
  }, [])
  return (
    <svg ref={root} className="flat" viewBox="0 0 400 300" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
      <rect width="400" height="300" fill="#7A1F2B" />
      <rect y="240" width="400" height="60" fill="#6E452C" />
      {Array.from({ length: 15 }, (_, i) => <circle key={i} cx={14 + i * 26.6} cy={44 + Math.sin((i % 5) * 0.78) * 12} r="4" fill={['#FFB454', '#F2799A', '#BFE0E2'][i % 3]} />)}
      {GUESTS.map((g) => (
        <g key={g} id={g} transform={`translate(${X[g]} 210)`}>
          <path d="M-27 45 Q-32 0 -14 -12 L14 -12 Q32 0 27 45 Z" fill={WOOL[g]} />
          <path d="M-28 18 l7 -7 7 7 7 -7 7 7 7 -7 7 7 7 -7 7 7" stroke="#7A1F2B" strokeWidth="3" fill="none" />
          {g === 'github' ? <path d="M0 -112 L42 -14 L-42 -14 Z" fill="#25774D" /> : <rect x="-34" y="-84" width="68" height="70" rx="5" fill="#F6F1E4" />}
          {g === 'calendar' && <rect x="-35" y="-86" width="70" height="16" rx="4" fill="#C5303C" />}
          {g === 'notion' && <rect x="-35" y="-86" width="11" height="74" rx="4" fill="#2B2622" />}
          {[-12, 12].map((x) => (
            <g key={x} transform={`translate(${x} -48)`}>
              <circle r="9" fill="#fff" /><circle className="pupil" r="4" fill="#1b1512" />
            </g>
          ))}
          <ellipse className="mouth" cy="-29" rx="8" ry="2" fill="#1b1512" />
        </g>
      ))}
      <motion.g initial={false} animate={{ x: seen ? -420 : 0 }} transition={{ duration: open ? 0.35 : 0 }}>
        <rect width="400" height="300" fill="#17403A" />
        <g transform={wide ? 'translate(88 0)' : 'translate(0 -30)'}>
        <rect x="140" y="52" width="120" height="196" rx="4" fill="#FFB454" />
        <rect x="143" y="55" width="114" height="188" rx="3" fill="#A3392F" />
        <circle cx="244" cy="158" r="5" fill="#E0A83C" />
        <path d="M140 248 H260 L300 300 H100 Z" fill="#FFB454" opacity=".35" />
        </g>
      </motion.g>
    </svg>
  )
}
