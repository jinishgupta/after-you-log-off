import { RoundedBox } from '@react-three/drei'
import { useFrame, useThree } from '@react-three/fiber'
import { useMemo, useRef } from 'react'
import * as THREE from 'three'
import { calm, stage, type Guest } from '../stage'
import { felt, sleeve, sweater } from './wool'

const { damp } = THREE.MathUtils
const INK = new THREE.MeshStandardMaterial({ color: '#1b1512', roughness: 0.35 })
const WHITE = new THREE.MeshStandardMaterial({ color: '#fbf8f0', roughness: 0.3 })
const TONGUE = felt('#C2475A')
const METAL = new THREE.MeshStandardMaterial({ color: '#c9ced0', metalness: 0.85, roughness: 0.35 })

type Spec = {
  at: [number, number, number]
  beat: number
  headY: number
  /** centre of the eyes in head space */
  face: [number, number, number]
  gap: number
  cup: string
}
export const SPEC: Record<Guest, Spec> = {
  calendar: { at: [-1.42, 0, -3.0], beat: 0, headY: 1.62, face: [0, -0.02, 0.17], gap: 0.2, cup: '#BFE0E2' },
  github: { at: [0, 0, -3.55], beat: 0.5, headY: 1.3, face: [0, 0.57, 0.5], gap: 0.17, cup: '#D99A1E' },
  notion: { at: [1.42, 0, -3.0], beat: 0.25, headY: 1.68, face: [0, 0.04, 0.15], gap: 0.21, cup: '#F2799A' },
}

function CalendarHead() {
  return (
    <group>
      {[0.05, 0.025, 0].map((o, i) => (
        <RoundedBox key={i} args={[1.02, 0.98, 0.08]} radius={0.03} position={[o, -o, -0.07 + i * 0.075]} rotation-z={o * 0.7}
          material={felt(i === 2 ? '#F6F1E4' : '#DDD5C3')} castShadow />
      ))}
      <RoundedBox args={[1.06, 0.25, 0.3]} radius={0.06} position={[0, 0.42, 0]} material={felt('#C5303C')} castShadow />
    </group>
  )
}

function TreeHead() {
  const baubles = useMemo(() => {
    const out: { p: [number, number, number]; c: string }[] = []
    const colours = ['#F2799A', '#D99A1E', '#BFE0E2', '#C5303C']
    ;[[0.12, 0.62, 9], [0.5, 0.48, 7], [0.86, 0.34, 5]].forEach(([y, r, n], tier) => {
      for (let k = 0; k < n; k++) {
        const a = (k / n) * Math.PI * 2 + tier * 0.5 + 0.35
        // Leave the front clear for the face.
        if (tier < 2 && Math.cos(a) > 0.55) continue
        out.push({ p: [Math.sin(a) * r, y, Math.cos(a) * r], c: colours[(k + tier) % 4] })
      }
    })
    return out
  }, [])
  return (
    <group>
      {[[0.3, 0.74, 0.72], [0.68, 0.6, 0.66], [1.03, 0.43, 0.6]].map(([y, r, h], i) => (
        <mesh key={i} position={[0, y, 0]} rotation-y={i} material={felt(['#1F6B45', '#25774D', '#2C8557'][i])} castShadow>
          <coneGeometry args={[r, h, 22]} />
        </mesh>
      ))}
      {baubles.map((b, i) => (
        <mesh key={i} position={b.p} material={felt(b.c, 1)}>
          <sphereGeometry args={[0.068, 14, 10]} />
        </mesh>
      ))}
      <mesh position={[0.06, 1.42, 0]} rotation-z={-0.35} material={felt('#FFC861', 1)} castShadow>
        <octahedronGeometry args={[0.16, 0]} />
      </mesh>
    </group>
  )
}

function NotebookHead() {
  return (
    <group>
      <RoundedBox args={[0.98, 1.12, 0.2]} radius={0.05} material={felt('#F6F1E4')} castShadow />
      <RoundedBox args={[0.17, 1.16, 0.24]} radius={0.05} position={[-0.46, 0, 0]} material={felt('#2B2622')} castShadow />
      <RoundedBox args={[0.06, 1.17, 0.245]} radius={0.02} position={[0.37, 0, 0]} material={felt('#C5303C')} />
      <mesh position={[0.18, -0.66, 0]} rotation-z={0.12} material={felt('#C5303C')}>
        <boxGeometry args={[0.08, 0.28, 0.02]} />
      </mesh>
      {[-1, 1].map((s) => (
        <mesh key={s} position={[s * 0.21, 0.04, 0.24]} material={INK}>
          <torusGeometry args={[0.185, 0.016, 8, 32]} />
        </mesh>
      ))}
      <mesh position={[0, 0.06, 0.25]} rotation-z={Math.PI / 2} material={INK}>
        <cylinderGeometry args={[0.013, 0.013, 0.07, 6]} />
      </mesh>
    </group>
  )
}

const HEADS: Record<Guest, () => React.JSX.Element> = { calendar: CalendarHead, github: TreeHead, notion: NotebookHead }

const aim = new THREE.Vector3()
const side = new THREE.Vector3()
const up = new THREE.Vector3()

export function Puppet({ who }: { who: Guest }) {
  const spec = SPEC[who]
  const Head = HEADS[who]
  const camera = useThree((s) => s.camera)
  const body = useRef<THREE.Group>(null!)
  const head = useRef<THREE.Group>(null!)
  const arms = useRef<(THREE.Group | null)[]>([])
  const pupils = useRef<(THREE.Mesh | null)[]>([])
  const eyes = useRef<(THREE.Group | null)[]>([])
  const brows = useRef<(THREE.Mesh | null)[]>([])
  const mouth = useRef<THREE.Group>(null!)
  const grin = useRef<THREE.Group>(null!)
  const wool = useMemo(() => ({ body: sweater(who), arm: sleeve(who) }), [who])
  const torso = useMemo(
    () => [[0.36, 0], [0.47, 0.06], [0.52, 0.28], [0.49, 0.55], [0.4, 0.78], [0.24, 0.92]].map(([x, y]) => new THREE.Vector2(x, y)),
    [],
  )
  const [fx, fy, fz] = spec.face

  useFrame(({ clock }, dt) => {
    const speaking = stage.speaker === who
    const s = stage.step
    const beat = (s * 184) / 120 + spec.beat

    // Dancing. When the party clock stops, this pose simply holds.
    if (!stage.frozen) {
      const quiet = calm() ? 0.25 : 1
      body.current.position.y = Math.abs(Math.sin(beat * Math.PI)) * 0.09 * quiet
      body.current.rotation.z = Math.sin(beat * Math.PI) * 0.06 * quiet
      body.current.rotation.x = speaking ? 0.08 : 0
      const lift = speaking ? 0.55 : 0
      arms.current[0]!.rotation.z = -0.55 - lift - Math.sin(beat * Math.PI) * 0.35 * quiet
      arms.current[1]!.rotation.z = 0.85 + Math.sin(beat * Math.PI + 1) * 0.22 * quiet
    }

    // Heads turn to whoever is talking, then snap to the door.
    let yaw = 0
    let tilt = 0
    if (stage.frozen) {
      yaw = Math.atan2(camera.position.x - spec.at[0], camera.position.z - spec.at[2])
      tilt = who === 'notion' ? 0.05 : 0
    } else if (stage.speaker && !speaking) {
      yaw = THREE.MathUtils.clamp((SPEC[stage.speaker].at[0] - spec.at[0]) * 0.42, -0.75, 0.75)
    } else {
      yaw = Math.sin(s * 0.9 + spec.beat * 9) * 0.35 - spec.at[0] * 0.18
      tilt = speaking ? Math.sin(s * 7) * 0.07 : 0
    }
    const quick = stage.frozen ? 16 : 7
    head.current.rotation.y = damp(head.current.rotation.y, yaw, quick, dt)
    head.current.rotation.z = damp(head.current.rotation.z, tilt, quick, dt)

    // Eyes. Once caught, they are the only thing that moves, and they follow you.
    camera.matrixWorld.extractBasis(side, up, aim)
    aim.copy(camera.position)
    if (stage.frozen) aim.addScaledVector(side, stage.pointer.x * 3.4).addScaledVector(up, stage.pointer.y * 2.2)
    if (stage.glancing) aim.set(spec.at[0] ? 0 : Math.sin(clock.elapsedTime * 5) > 0 ? 3 : -3, 1.8, spec.at[2] + 0.9)
    head.current.worldToLocal(aim)
    const blink = Math.sin(clock.elapsedTime * 0.9 + spec.beat * 17) > 0.992 ? 0.08 : 1
    for (let i = 0; i < 2; i++) {
      const x = fx + (i ? 1 : -1) * spec.gap
      const d = Math.hypot(aim.x - x, aim.y - fy, aim.z - fz) || 1
      const reach = stage.frozen ? 1.9 : 0.8
      const px = THREE.MathUtils.clamp(((aim.x - x) / d) * reach, -1, 1) * 0.07
      const py = THREE.MathUtils.clamp(((aim.y - fy) / d) * reach, -1, 1) * 0.06
      const p = pupils.current[i]!
      p.position.x = damp(p.position.x, px, 14, dt)
      p.position.y = damp(p.position.y, py, 14, dt)
      const wide = stage.frozen ? 1.18 : 1
      eyes.current[i]!.scale.set(wide, wide * blink, 1)
      const b = brows.current[i]
      if (b) b.position.y = damp(b.position.y, stage.frozen ? 0.3 : speaking ? 0.24 : 0.2, 14, dt)
    }

    // Swap between four mouth shapes, as a stop-motion animator would.
    const open = speaking ? Math.round(stage.level * 4) / 4 : 0
    const caught = stage.frozen && !speaking
    grin.current.visible = caught
    mouth.current.visible = !caught
    mouth.current.scale.set(1 - open * 0.15, 0.22 + open * 1.05, 1)
  })

  return (
    <group position={spec.at}>
      <group ref={body}>
        {[-1, 1].map((s) => (
          <group key={s} position={[s * 0.2, 0, 0]}>
            <mesh position={[0, 0.17, 0]} material={felt('#2B3F3A')} castShadow>
              <cylinderGeometry args={[0.11, 0.12, 0.34, 14]} />
            </mesh>
            <mesh position={[0, 0.06, 0.08]} scale={[1, 0.6, 1.5]} material={felt('#4A2C22')} castShadow>
              <sphereGeometry args={[0.14, 16, 12]} />
            </mesh>
          </group>
        ))}
        <mesh position={[0, 0.27, 0]} rotation-y={Math.PI} material={wool.body} castShadow receiveShadow>
          <latheGeometry args={[torso, 40]} />
        </mesh>
        <mesh position={[0, 0.3, 0]} rotation-x={Math.PI / 2} material={felt('#F6F1E4')}>
          <torusGeometry args={[0.4, 0.07, 12, 36]} />
        </mesh>
        <mesh position={[0, 1.16, 0]} rotation-x={Math.PI / 2} material={felt('#F6F1E4')}>
          <torusGeometry args={[0.23, 0.075, 12, 30]} />
        </mesh>
        {[-1, 1].map((s, i) => (
          <group key={s} ref={(g) => void (arms.current[i] = g)} position={[s * 0.4, 1.0, 0.04]} rotation-x={-0.5}>
            <mesh position={[0, -0.26, 0]} material={wool.arm} castShadow>
              <capsuleGeometry args={[0.115, 0.36, 6, 16]} />
            </mesh>
            <mesh position={[0, -0.55, 0.02]} material={felt('#C5303C')} castShadow>
              <sphereGeometry args={[0.125, 16, 12]} />
            </mesh>
            {i === 1 && (
              <group position={[0, -0.6, 0.15]} rotation-x={0.5}>
                <mesh material={felt(spec.cup)} castShadow>
                  <cylinderGeometry args={[0.105, 0.085, 0.22, 18]} />
                </mesh>
                <mesh position={[0, 0.112, 0]} material={felt('#F6F1E4')}>
                  <cylinderGeometry args={[0.09, 0.09, 0.02, 18]} />
                </mesh>
              </group>
            )}
          </group>
        ))}
        <group ref={head} position={[0, spec.headY, 0]} scale={who === 'github' ? 0.92 : 1}>
          <Head />
          <group position={spec.face}>
            {[-1, 1].map((s, i) => (
              <group key={s} position={[s * spec.gap, 0, 0]}>
                <group ref={(g) => void (eyes.current[i] = g)}>
                  <mesh scale={[1, 1.08, 0.5]} material={WHITE}>
                    <sphereGeometry args={[0.135, 24, 18]} />
                  </mesh>
                  <mesh ref={(m) => void (pupils.current[i] = m)} position={[0, 0, 0.062]} scale={[1, 1, 0.3]} material={INK}>
                    <sphereGeometry args={[0.058, 18, 14]} />
                  </mesh>
                </group>
                {who === 'calendar' ? (
                  <mesh ref={(m) => void (brows.current[i] = m)} position={[0, 0.2, 0.04]} rotation-z={s * -0.25} material={METAL}>
                    <torusGeometry args={[0.1, 0.022, 10, 24, Math.PI]} />
                  </mesh>
                ) : who === 'github' ? (
                  <mesh ref={(m) => void (brows.current[i] = m)} position={[0, 0.2, 0.05]} rotation-z={s * 0.32} material={felt('#0F3B26')}>
                    <boxGeometry args={[0.24, 0.06, 0.05]} />
                  </mesh>
                ) : null}
              </group>
            ))}
            <group ref={mouth} position={[0, -0.27, who === 'github' ? 0.13 : 0.02]}>
              <mesh scale={[1, 0.8, 0.18]} material={INK}>
                <sphereGeometry args={[0.115, 20, 14]} />
              </mesh>
              <mesh position={[0, -0.045, 0.012]} scale={[0.65, 0.35, 0.18]} material={TONGUE}>
                <sphereGeometry args={[0.115, 16, 10]} />
              </mesh>
            </group>
            <group ref={grin} position={[0, -0.27, who === 'github' ? 0.14 : 0.03]} visible={false}>
              <RoundedBox args={[0.36, 0.12, 0.03]} radius={0.015} material={INK} />
              {[-1.5, -0.5, 0.5, 1.5].map((k) => (
                <RoundedBox key={k} args={[0.076, 0.085, 0.03]} radius={0.012} position={[k * 0.082, 0, 0.012]} material={WHITE} />
              ))}
            </group>
          </group>
        </group>
      </group>
    </group>
  )
}
