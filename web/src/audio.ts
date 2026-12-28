import { stage, type Guest, type Line } from './stage'

// Jingle Bells (J. L. Pierpont, 1857, public domain). [semitones from C5, beats]
const TUNE: [number, number][] = [
  [4, 1], [4, 1], [4, 2], [4, 1], [4, 1], [4, 2], [4, 1], [7, 1], [0, 1.5], [2, 0.5], [4, 4],
  [5, 1], [5, 1], [5, 1.5], [5, 0.5], [5, 1], [4, 1], [4, 1], [4, 0.5], [4, 0.5],
  [4, 1], [2, 1], [2, 1], [4, 1], [2, 2], [7, 2],
]
const BASS = [0, 0, 0, 0, 5, 0, 2, 7]
const BEAT = 60 / 184
const hz = (semi: number, base = 523.25) => base * 2 ** (semi / 12)

// Used only when a line has no recording yet. Voice names are tried in order, most natural first.
const STAND_IN: Record<Guest, { pitch: number; rate: number; names: string[] }> = {
  calendar: { pitch: 1.08, rate: 1.12, names: ['Sonia', 'Libby', 'Google UK English Female', 'Hazel', 'Zira'] },
  github: { pitch: 0.8, rate: 0.92, names: ['Ryan', 'Thomas', 'Google UK English Male', 'George', 'David'] },
  notion: { pitch: 1.2, rate: 0.98, names: ['Maisie', 'Neerja', 'Aria', 'Susan', 'Heera', 'Zira', 'Google US English'] },
}
const FEEL: Record<string, [pitch: number, rate: number]> = {
  gleeful: [1.12, 1.1], smug: [0.95, 0.88], bossy: [1.04, 1.06], deadpan: [0.9, 0.9], wounded: [1.05, 0.84], panicked: [1.18, 1.2],
}

const wait = (ms: number) => new Promise<void>((r) => setTimeout(r, ms))
export const readingTime = (text: string) => 650 + text.split(/\s+/).length * 290

const files = new Map<string, Promise<ArrayBuffer>>()
const get = (url: string) => fetch(url).then((r) => (r.ok ? r.arrayBuffer() : Promise.reject(new Error(String(r.status)))))

/** A recording, asked for again if the first try hangs. On long routes some downloads stall for 10 seconds. */
function file(url: string) {
  let got = files.get(url)
  if (!got) {
    let done = false
    const first = get(url).finally(() => (done = true))
    got = Promise.any([first, wait(2500).then(() => (done ? first : get(url)))])
    got.catch(() => files.delete(url))
    files.set(url, got)
  }
  return got
}

/** Fetch recordings before anyone clicks, two at a time: many at once is what makes them stall. */
export function fetchAhead(lines: Line[]) {
  const urls = lines.flatMap((l) => l.audio ?? [])
  const lane = async () => {
    for (let url = urls.shift(); url; url = urls.shift()) await file(url).catch(() => {})
  }
  lane()
  lane()
}

export class PartyAudio {
  private ctx = new AudioContext()
  private out = this.ctx.createGain()
  private music = this.ctx.createGain()
  private wall = this.ctx.createBiquadFilter()
  private voice = this.ctx.createGain()
  private voiceWall = this.ctx.createBiquadFilter()
  private ears = this.ctx.createAnalyser()
  private wave = new Uint8Array(this.ears.fftSize)
  private buffers = new Map<string, Promise<AudioBuffer | null>>()
  private timer = 0
  private stopLine: (() => void) | null = null
  /** Goes up with every line or hush, so a line that finishes loading late knows not to start */
  private turn = 0
  muted = false
  /** Online voices send the words to the browser's maker, so only the made-up party may use them */
  staged = false

  constructor() {
    this.wall.type = this.voiceWall.type = 'lowpass'
    this.wall.frequency.value = 420
    this.voiceWall.frequency.value = 1500
    this.music.gain.value = 0.5
    this.music.connect(this.wall).connect(this.out)
    this.voice.connect(this.voiceWall).connect(this.ears).connect(this.out)
    this.out.connect(this.ctx.destination)
  }

  unlock() {
    return this.ctx.resume()
  }

  mute(on: boolean) {
    this.muted = on
    this.out.gain.setTargetAtTime(on ? 0 : 1, this.ctx.currentTime, 0.02)
    if (on) speechSynthesis?.cancel()
  }

  /** Behind the door, at the keyhole, or in the room */
  place(where: 'hall' | 'keyhole' | 'room') {
    const now = this.ctx.currentTime
    this.wall.frequency.setTargetAtTime({ hall: 420, keyhole: 1100, room: 16000 }[where], now, 0.12)
    this.voiceWall.frequency.setTargetAtTime({ hall: 900, keyhole: 3400, room: 18000 }[where], now, 0.1)
  }

  load(line: Line) {
    if (!line.audio) return Promise.resolve(null)
    let got = this.buffers.get(line.audio)
    if (!got) {
      got = file(line.audio)
        .then((b) => this.ctx.decodeAudioData(b.slice(0))) // decoding empties what it is given
        .catch(() => null)
      this.buffers.set(line.audio, got)
    }
    return got
  }

  private note(freq: number, at: number, len: number, type: OscillatorType, vol: number) {
    const o = this.ctx.createOscillator()
    const g = this.ctx.createGain()
    o.type = type
    o.frequency.value = freq
    g.gain.setValueAtTime(0, at)
    g.gain.linearRampToValueAtTime(vol, at + 0.008)
    g.gain.exponentialRampToValueAtTime(0.001, at + len)
    o.connect(g).connect(this.music)
    o.start(at)
    o.stop(at + len + 0.02)
  }

  private noise(at: number, len: number, freq: number, vol: number, to: AudioNode, q = 1) {
    const buf = this.ctx.createBuffer(1, Math.ceil(this.ctx.sampleRate * len), this.ctx.sampleRate)
    const d = buf.getChannelData(0)
    for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1
    const src = this.ctx.createBufferSource()
    const band = this.ctx.createBiquadFilter()
    const g = this.ctx.createGain()
    src.buffer = buf
    band.type = 'bandpass'
    band.frequency.setValueAtTime(freq, at)
    band.Q.value = q
    g.gain.setValueAtTime(vol, at)
    g.gain.exponentialRampToValueAtTime(0.001, at + len)
    src.connect(band).connect(g).connect(to)
    src.start(at)
    return band
  }

  startMusic() {
    if (this.timer) return
    this.music.gain.cancelScheduledValues(0)
    this.music.gain.value = 0.5
    let i = 0
    let beat = 0
    let at = this.ctx.currentTime + 0.08
    const ahead = () => {
      while (at < this.ctx.currentTime + 0.5) {
        const [semi, beats] = TUNE[i]
        this.note(hz(semi), at, 0.5, 'triangle', 0.28)
        this.note(hz(semi + 12), at, 0.25, 'sine', 0.1)
        for (let b = 0; b < beats; b += 1) {
          const when = at + b * BEAT
          const n = Math.floor(beat + b)
          const root = BASS[Math.floor(n / 4) % BASS.length]
          this.note(hz(root + (n % 2 ? 7 : 0), 130.8), when, 0.22, 'square', 0.07)
          this.noise(when + BEAT / 2, 0.05, 7500, 0.12, this.music)
        }
        at += beats * BEAT
        beat += beats
        i = (i + 1) % TUNE.length
        if (i === 0) beat = 0
      }
    }
    ahead()
    this.timer = window.setInterval(ahead, 120)
  }

  stopMusic() {
    clearInterval(this.timer)
    this.timer = 0
    this.music.gain.setTargetAtTime(0, this.ctx.currentTime, 0.015)
  }

  scratch() {
    const now = this.ctx.currentTime
    for (const [dt, from, to, len] of [[0, 900, 4200, 0.13], [0.12, 4600, 700, 0.3]]) {
      const band = this.noise(now + dt, len, from, 1.1, this.out, 4)
      band.frequency.exponentialRampToValueAtTime(to, now + dt + len)
    }
  }

  creak() {
    const now = this.ctx.currentTime
    const o = this.ctx.createOscillator()
    const g = this.ctx.createGain()
    const f = this.ctx.createBiquadFilter()
    o.type = 'sawtooth'
    o.frequency.setValueAtTime(70, now)
    o.frequency.linearRampToValueAtTime(140, now + 0.4)
    f.type = 'bandpass'
    f.frequency.value = 900
    f.Q.value = 6
    g.gain.setValueAtTime(0.0001, now)
    g.gain.linearRampToValueAtTime(0.35, now + 0.08)
    g.gain.linearRampToValueAtTime(0.0001, now + 0.45)
    o.connect(f).connect(g).connect(this.out)
    o.start(now)
    o.stop(now + 0.5)
  }

  rustle() {
    this.noise(this.ctx.currentTime, 0.28, 3200, 0.35, this.out, 0.7)
  }

  private standIn(guest: Guest) {
    const all = speechSynthesis.getVoices().filter((v) => v.lang.startsWith('en') && (this.staged || v.localService))
    for (const name of STAND_IN[guest].names) {
      const found = all.filter((v) => v.name.includes(name))
      if (found.length) return found.find((v) => v.name.includes('Natural')) ?? found[0]
    }
    return all[0] ?? null
  }

  /** One sentence at a time, each pitched a little differently, so it rises and falls */
  private readOut(line: Line, done: () => void) {
    const { pitch, rate } = STAND_IN[line.speaker]
    const [high, fast] = FEEL[line.mood ?? ''] ?? [1, 1]
    const voice = this.standIn(line.speaker)
    if (!voice && !this.staged) return false
    const parts = line.text.match(/[^.!?]+[.!?]+["']?\s*|[^.!?]+$/g) ?? [line.text]
    parts.forEach((part, i) => {
      const u = new SpeechSynthesisUtterance(part.trim())
      const swing = part.includes('?') ? 1.1 : i % 2 ? 0.93 : 1.03
      u.voice = voice
      u.lang = voice?.lang ?? 'en-GB'
      u.pitch = Math.min(2, pitch * high * swing)
      u.rate = rate * fast * (i === parts.length - 1 && i > 0 ? 0.93 : 1)
      u.volume = 0.9
      if (i === parts.length - 1) u.onend = u.onerror = done
      speechSynthesis.speak(u)
    })
    return true
  }

  /** Read once a frame by the scene */
  mouth() {
    this.ears.getByteTimeDomainData(this.wave)
    let peak = 0
    for (const v of this.wave) peak = Math.max(peak, Math.abs(v - 128))
    return Math.min(1, peak / 46)
  }

  hush() {
    this.turn++
    this.stopLine?.()
    this.stopLine = null
    window.speechSynthesis?.cancel()
    stage.speaker = null
    stage.level = 0
  }

  async say(line: Line) {
    this.hush()
    const turn = this.turn
    let late = false
    const buffer = await Promise.race([this.load(line), wait(8000).then(() => ((late = true), null))])
    if (turn !== this.turn) return
    stage.speaker = line.speaker
    let live = true
    let done!: () => void
    const ended = new Promise<void>((r) => (done = r))
    let halt!: () => void
    const halted = new Promise<void>((r) => (halt = r))
    this.stopLine = () => {
      live = false
      done()
      halt()
    }
    const expected = readingTime(line.text)

    if (buffer) {
      const src = this.ctx.createBufferSource()
      src.buffer = buffer
      src.connect(this.voice)
      src.onended = () => done()
      const quit = this.stopLine
      this.stopLine = () => {
        quit()
        src.stop()
      }
      src.start()
      const read = () => {
        if (!live) return
        stage.level = this.mouth()
        requestAnimationFrame(read)
      }
      read()
      await Promise.race([ended, wait(buffer.duration * 1000 + 400)])
    } else {
      const speaks = !late && 'speechSynthesis' in window && !this.muted && this.readOut(line, done)
      const started = performance.now()
      const flap = () => {
        if (!live) return
        const s = (performance.now() - started) / 1000
        stage.level = Math.max(0, Math.sin(s * 21) * 0.6 + Math.sin(s * 13) * 0.4)
        requestAnimationFrame(flap)
      }
      flap()
      await Promise.race([ended, wait(speaks ? expected * 2.2 : expected)])
      // Browsers without a voice finish at once. Leave time to read the line anyway.
      const left = expected * 0.7 - (performance.now() - started)
      if (live && left > 0) await Promise.race([wait(left), halted])
    }
    const mine = live
    live = false
    if (mine && stage.speaker === line.speaker) {
      stage.speaker = null
      stage.level = 0
    }
  }
}
