import * as THREE from 'three'
import type { Guest } from '../stage'

/** Everything soft in the scene is drawn here: felt, knitting and hand-cut lettering. */

function canvas(w: number, h: number) {
  const c = document.createElement('canvas')
  c.width = w
  c.height = h
  return [c, c.getContext('2d')!] as const
}

function texture(c: HTMLCanvasElement, repeat?: [number, number], color = true) {
  const t = new THREE.CanvasTexture(c)
  if (color) t.colorSpace = THREE.SRGBColorSpace
  t.wrapS = t.wrapT = THREE.RepeatWrapping
  if (repeat) t.repeat.set(...repeat)
  t.anisotropy = 4
  return t
}

const shade = (hex: string, by: number) => '#' + new THREE.Color(hex).offsetHSL(0, 0, by).getHexString()

let fuzz: THREE.Texture
function fuzzMap() {
  if (fuzz) return fuzz
  const [c, g] = canvas(256, 256)
  g.fillStyle = '#808080'
  g.fillRect(0, 0, 256, 256)
  for (let i = 0; i < 5200; i++) {
    const v = 70 + Math.random() * 130
    g.strokeStyle = `rgba(${v},${v},${v},.5)`
    g.beginPath()
    const x = Math.random() * 256
    const y = Math.random() * 256
    const a = Math.random() * 7
    g.moveTo(x, y)
    g.quadraticCurveTo(x + Math.cos(a) * 5, y + Math.sin(a) * 5, x + Math.cos(a + 1) * 10, y + Math.sin(a + 1) * 10)
    g.stroke()
  }
  return (fuzz = texture(c, [2, 2], false))
}

const felts = new Map<string, THREE.MeshPhysicalMaterial>()
export function felt(color: string, sheen = 0.7) {
  let m = felts.get(color)
  if (!m) {
    m = new THREE.MeshPhysicalMaterial({
      color, roughness: 1, sheen, sheenRoughness: 0.75, sheenColor: new THREE.Color(shade(color, 0.18)),
      bumpMap: fuzzMap(), bumpScale: 1.6,
    })
    felts.set(color, m)
  }
  return m
}

type Pattern = (x: number, y: number) => string | null

/** Draw a sheet of knitting, one V-shaped stitch at a time. */
function knit(cols: number, rows: number, base: string, pattern: Pattern, repeat?: [number, number]) {
  const S = 12
  const [c, g] = canvas(cols * S, rows * S)
  const [b, h] = canvas(cols * S, rows * S)
  g.fillStyle = shade(base, -0.16)
  g.fillRect(0, 0, c.width, c.height)
  h.fillStyle = '#222'
  h.fillRect(0, 0, b.width, b.height)
  for (let y = 0; y < rows; y++)
    for (let x = 0; x < cols; x++) {
      const yarn = shade(pattern(x, y) ?? base, (Math.random() - 0.5) * 0.05)
      for (const side of [-1, 1])
        for (const [ctx, fill] of [[g, yarn], [h, '#ddd']] as const) {
          ctx.fillStyle = fill
          ctx.beginPath()
          ctx.ellipse(x * S + S / 2 + side * S * 0.23, y * S + S / 2, S * 0.24, S * 0.6, side * -0.42, 0, 7)
          ctx.fill()
        }
    }
  return new THREE.MeshPhysicalMaterial({
    map: texture(c, repeat), bumpMap: texture(b, repeat, false), bumpScale: 5, roughness: 1,
    sheen: 0.5, sheenRoughness: 0.8, sheenColor: new THREE.Color(shade(base, 0.15)),
  })
}

const DIGITS = { 2: ['11110', '00001', '00001', '01110', '10000', '10000', '11111'], 4: ['10010', '10010', '10010', '11111', '00010', '00010', '00010'] }
const COLS = 64
const ROWS = 26
const trim = (x: number, y: number, a: string, b: string) => {
  if (y < 1 || y > ROWS - 2) return a
  if (y === 3 || y === ROWS - 4) return x % 4 < 2 ? b : null
  if (y === 4 + (x % 4 < 2 ? x % 2 : 1 - (x % 2)) || y === ROWS - 6 - (x % 4 < 2 ? x % 2 : 1 - (x % 2))) return a
  return undefined
}

export const SWEATER: Record<Guest, { base: string; pattern: Pattern }> = {
  calendar: {
    base: '#D99A1E',
    pattern: (x, y) => {
      const t = trim(x, y, '#F6F1E4', '#7A1F2B')
      if (t !== undefined) return t
      for (const [d, left] of [[2, 26], [4, 33]] as const)
        if (x >= left && x < left + 5 && y >= 9 && y < 16) return DIGITS[d][y - 9][x - left] === '1' ? '#A3222F' : null
      return (x < 23 || x > 41) && x % 5 === 0 && y % 4 === 1 ? '#F2799A' : null
    },
  },
  github: {
    base: '#F2799A',
    pattern: (x, y) => {
      const t = trim(x, y, '#F6F1E4', '#12302B')
      if (t !== undefined) return t
      if (y < 8 || y > 18 || x % 3 === 2 || (y - 8) % 3 === 2) return null
      const n = Math.sin(Math.floor(x / 3) * 12.9 + Math.floor((y - 8) / 3) * 78.2) * 43758.5
      return ['#F9C3D1', '#8FC79A', '#3E9A5B', '#17603A'][Math.floor((n - Math.floor(n)) * 4)]
    },
  },
  notion: {
    base: '#BFE0E2',
    pattern: (x, y) => {
      const t = trim(x, y, '#7A1F2B', '#D99A1E')
      if (t !== undefined) return t
      const cx = (x + 4) % 12
      const cy = y - 9
      if (cy < 0 || cy > 7 || cx > 7) return null
      if (cx === 0 || cx === 7 || cy === 0 || cy === 7) return '#12302B'
      return null
    },
  },
}

export const sweater = (g: Guest) => knit(COLS, ROWS, SWEATER[g].base, SWEATER[g].pattern)
export const sleeve = (g: Guest) =>
  knit(16, 16, SWEATER[g].base, (_, y) => (y % 8 === 0 ? '#F6F1E4' : null), [1.5, 1])
export const rug = () =>
  knit(40, 40, '#D99A1E', (x, y) => {
    const r = Math.hypot(x - 19.5, y - 19.5)
    return r > 17 ? '#F6F1E4' : r > 14 ? '#7A1F2B' : Math.floor(r) % 5 === 0 ? '#F2799A' : null
  })

/** Wallpaper with a small repeated motif, slightly uneven like a hand print. */
export function wallpaper(base: string, ink: string, motif: 'stripe' | 'sprig', repeat: [number, number]) {
  const [c, g] = canvas(128, 128)
  g.fillStyle = base
  g.fillRect(0, 0, 128, 128)
  g.fillStyle = g.strokeStyle = ink
  if (motif === 'stripe') {
    g.globalAlpha = 0.55
    g.fillRect(0, 0, 38, 128)
    g.globalAlpha = 0.9
    g.fillRect(46, 0, 4, 128)
  } else {
    g.lineWidth = 3
    g.lineCap = 'round'
    for (const [x, y] of [[32, 40], [96, 104]])
      for (let k = 0; k < 4; k++) {
        g.beginPath()
        g.moveTo(x, y - k * 8)
        g.lineTo(x - 10 + k * 2, y - 8 - k * 8)
        g.moveTo(x, y - k * 8)
        g.lineTo(x + 10 - k * 2, y - 8 - k * 8)
        g.moveTo(x, y + 8)
        g.lineTo(x, y - 34)
        g.stroke()
      }
  }
  return new THREE.MeshStandardMaterial({ map: texture(c, repeat), bumpMap: fuzzMap(), bumpScale: 0.8, roughness: 1 })
}

export function lettering(text: string, w: number, h: number, ink: string, paper: string | null, size: number) {
  const [c, g] = canvas(w, h)
  if (paper) {
    g.fillStyle = paper
    g.fillRect(0, 0, w, h)
  }
  g.font = `${size}px "Bagel Fat One"`
  g.textAlign = 'center'
  g.textBaseline = 'middle'
  g.fillStyle = ink
  text.split('\n').forEach((ln, i, all) => g.fillText(ln, w / 2, h / 2 + (i - (all.length - 1) / 2) * size * 1.05))
  return texture(c)
}

/** Soft white blob for fake glow and light on the floor. */
export function glow(shape: 'round' | 'spill') {
  const [c, g] = canvas(256, 256)
  if (shape === 'round') {
    const r = g.createRadialGradient(128, 128, 0, 128, 128, 128)
    r.addColorStop(0, 'rgba(255,255,255,1)')
    r.addColorStop(0.3, 'rgba(255,255,255,.35)')
    r.addColorStop(1, 'rgba(255,255,255,0)')
    g.fillStyle = r
    g.fillRect(0, 0, 256, 256)
  } else {
    const r = g.createLinearGradient(0, 0, 0, 256)
    r.addColorStop(0, 'rgba(255,255,255,.95)')
    r.addColorStop(0.25, 'rgba(255,255,255,.3)')
    r.addColorStop(1, 'rgba(255,255,255,0)')
    g.fillStyle = r
    g.filter = 'blur(10px)'
    g.beginPath()
    g.moveTo(70, 0)
    g.lineTo(186, 0)
    g.lineTo(240, 256)
    g.lineTo(16, 256)
    g.fill()
  }
  return texture(c)
}
