import { AnimatePresence, motion } from 'motion/react'
import type { ReactNode } from 'react'
import { calm, NAMES, type Guest, type Line } from '../stage'

const Eyes = ({ y }: { y: number }) => (
  <>{[8.6, 15.4].map((x) => <g key={x}><circle cx={x} cy={y} r="2.7" fill="#fff" stroke="#23211d" strokeWidth=".6" /><circle cx={x} cy={y} r="1.2" fill="#23211d" /></g>)}</>
)
// Our own puppets, not the companies' logos: Google asks for permission to show its icon.
const FACES: Record<Guest, ReactNode> = {
  calendar: <><rect x="2.5" y="3" width="19" height="18.5" rx="2" fill="#efe6d0" stroke="#23211d" strokeWidth=".6" /><path d="M2.5 9V5a2 2 0 0 1 2-2h15a2 2 0 0 1 2 2v4z" fill="#c0392f" /><Eyes y={14.5} /></>,
  github: <><path d="M12 1 22.5 22h-21z" fill="#3f8f4f" stroke="#1d4a2a" strokeWidth=".6" strokeLinejoin="round" /><Eyes y={15} /></>,
  notion: <><rect x="3.5" y="2" width="17" height="20" rx="1.5" fill="#efe6d0" stroke="#23211d" strokeWidth=".6" /><path d="M3.5 3.5A1.5 1.5 0 0 1 5 2h1.5v20H5a1.5 1.5 0 0 1-1.500-1.500z" fill="#5a3d28" /><Eyes y={11.5} /></>,
}

export function Mark({ app, size = 20 }: { app: Guest; size?: number }) {
  return <svg className="mark" width={size} height={size} viewBox="0 0 24 24" aria-hidden="true">{FACES[app]}</svg>
}

export function Subtitles({ line, asked }: { line: Line | null; asked?: string }) {
  return (
    <div className="subtitles" aria-live="polite">
      <AnimatePresence mode="wait">
        {line && (
          <motion.div key={line.speaker + line.text} className="subtitle" exit={{ opacity: 0 }} transition={{ duration: 0.1 }}>
            {asked && <p className="asked">You asked: {asked}</p>}
            <p className="speaker"><Mark app={line.speaker} />{NAMES[line.speaker]}</p>
            <p className="said" aria-label={line.text}>
              {line.text.split(' ').map((w, i) => (
                <motion.span key={i} aria-hidden="true" initial={calm() ? false : { opacity: 0, y: 7 }} animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: i * 0.07, duration: 0.16 }}>{w}{' '}</motion.span>
              ))}
            </p>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}
