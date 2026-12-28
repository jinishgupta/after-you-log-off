import { motion } from 'motion/react'
import { calm, type Phase } from '../stage'

/** Darkness with a keyhole cut in it. */
export function Keyhole({ phase }: { phase: Phase }) {
  const on = phase === 'leaning' || phase === 'peeking'
  if (!on) return null
  const still = calm()
  return (
    <motion.svg className="keyhole" viewBox="-100 -100 200 200" preserveAspectRatio="xMidYMid slice" aria-hidden="true"
      initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={still ? { duration: 0 } : { delay: 0.5, duration: 0.28 }}>
      <defs>
        <filter id="soft"><feGaussianBlur stdDeviation="1.1" /></filter>
        <mask id="hole">
          <rect x="-300" y="-300" width="600" height="600" fill="#fff" />
          <motion.g initial={{ scale: 0 }} animate={{ scale: phase === 'peeking' ? 1 : 0 }} transition={still ? { duration: 0 } : { duration: 0.65, ease: [0.2, 0.9, 0.3, 1] }}>
            <g filter="url(#soft)" fill="#000">
              <circle cx="0" cy="-10" r="33" />
              <path d="M-13 12 L13 12 L23 52 Q0 57 -23 52 Z" />
            </g>
          </motion.g>
        </mask>
      </defs>
      <rect x="-300" y="-300" width="600" height="600" fill="#0A1C18" mask="url(#hole)" />
    </motion.svg>
  )
}
