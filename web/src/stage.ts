export type Guest = 'calendar' | 'github' | 'notion'
export type Phase = 'loading' | 'hallway' | 'leaning' | 'peeking' | 'opening' | 'caught' | 'hanging'

export type Line = { speaker: Guest; text: string; mood?: string; audio?: string }
export type Source = { app: Guest; label: string; url: string }
export type Slip = { id: string; check: string; title: string; detail: string; sources: Source[] }
export type Scene = {
  who: 'santa' | 'me' | 'guest'
  /** A visitor's GitHub username, and the key to their short-lived party */
  name?: string
  visit?: string
  staged: boolean
  can_nag: boolean
  /** True in the copy that runs without a server */
  backup?: boolean
  lines: Line[]
  shh: Line
  freeze: Line
  canned: Line[]
  receipt: Slip[]
}

export const GUESTS: Guest[] = ['calendar', 'github', 'notion']
export const NAMES: Record<Guest, string> = { calendar: 'Google Calendar', github: 'GitHub', notion: 'Notion' }

/** Things the 3D scene reads every frame. Kept out of React so frames stay cheap. */
export const stage = {
  phase: 'loading' as Phase,
  speaker: null as Guest | null,
  /** 0 to 1, how open the speaker's mouth is */
  level: 0,
  frozen: false,
  glancing: false,
  /** -1 to 1 on both axes, y up */
  pointer: { x: 0, y: 0 },
  /** party clock. It stops when they are caught. */
  t: 0,
  /** the same clock at 12 frames a second, like stop-motion */
  step: 0,
}

export const calm = () => matchMedia('(prefers-reduced-motion: reduce)').matches
