import { RoundedBox } from '@react-three/drei'
import { useFrame } from '@react-three/fiber'
import { useMemo, useRef } from 'react'
import * as THREE from 'three'
import { calm, stage } from '../stage'
import { felt, glow, lettering } from './wool'

export const DOOR = { w: 1.9, h: 2.55 }
export const KEYHOLE = new THREE.Vector3(0.7, 1.12, 0.06)
const OPEN = 2.4

/** Swings into the room with a little overshoot, like a door that was pushed too hard. */
export function Door() {
  const hinge = useRef<THREE.Group>(null!)
  const all = useRef<THREE.Group>(null!)
  const leaks = useRef<THREE.Group>(null!)
  const spill = useRef<THREE.MeshBasicMaterial>(null!)
  const speed = useRef(0)
  const look = useMemo(() => ({ sign: lettering('Apps only', 512, 160, '#7A1F2B', '#F6F1E4', 100), spill: glow('spill'), round: glow('round') }), [])

  useFrame(({ clock }, dt) => {
    const open = stage.phase === 'opening' || stage.phase === 'caught' || stage.phase === 'hanging'
    const to = open ? OPEN : 0
    // At the keyhole we are looking past the door, so it must not be in the way.
    all.current.visible = stage.phase !== 'peeking'
    const a = hinge.current.rotation
    if (calm() || !open) {
      a.y = to
      speed.current = 0
    } else {
      const step = Math.min(dt, 1 / 30)
      speed.current += ((to - a.y) * 90 - speed.current * 11) * step
      a.y = Math.min(a.y + speed.current * step, 2.75)
    }
    // Light under the door jumps with the music.
    const t = Math.floor(clock.elapsedTime * 12) / 12
    const loading = stage.phase === 'loading' ? 0 : 1
    spill.current.opacity = loading * (0.5 + Math.sin(t * 9.6) * 0.09 + Math.sin(t * 23) * 0.05)
    leaks.current.visible = !open && loading > 0
  })

  const wood = felt('#A3392F')
  const panel = felt('#8C2D27')
  return (
    <group ref={all}>
      {[-1, 1].map((s) => (
        <RoundedBox key={s} args={[0.2, DOOR.h + 0.2, 0.34]} radius={0.04} position={[s * (DOOR.w / 2 + 0.11), DOOR.h / 2 + 0.1, -0.08]} material={felt('#F0E6D0')} />
      ))}
      <RoundedBox args={[DOOR.w + 0.64, 0.24, 0.38]} radius={0.05} position={[0, DOOR.h + 0.13, -0.07]} material={felt('#F0E6D0')} />

      <group ref={hinge} position={[-DOOR.w / 2 + 0.015, 0, -0.05]}>
        <group position={[DOOR.w / 2 - 0.015, DOOR.h / 2 + 0.02, 0]}>
          <RoundedBox args={[DOOR.w - 0.05, DOOR.h - 0.06, 0.09]} radius={0.03} material={wood} />
          {[-1, 1].map((x) => [0.62, -0.62].map((y) => (
            <RoundedBox key={`${x}${y}`} args={[0.68, 0.98, 0.05]} radius={0.04} position={[x * 0.42, y, 0.04]} material={panel} />
          )))}
          <group position={[0, 0.48, 0.12]}>
            {Array.from({ length: 16 }, (_, i) => {
              const a = (i / 16) * Math.PI * 2
              return (
                <mesh key={i} position={[Math.cos(a) * 0.36, Math.sin(a) * 0.36, (i % 2) * 0.03]} material={felt(i % 2 ? '#1F6B45' : '#2C8557')}>
                  <sphereGeometry args={[0.12, 12, 9]} />
                </mesh>
              )
            })}
            {[0.6, 1.9, 3.3, 5.2].map((a) => (
              <mesh key={a} position={[Math.cos(a) * 0.36, Math.sin(a) * 0.36, 0.12]} material={felt('#D99A1E', 1)}>
                <sphereGeometry args={[0.05, 10, 8]} />
              </mesh>
            ))}
          </group>
          <mesh position={[0, -0.24, 0.13]} rotation-z={-0.05}>
            <planeGeometry args={[0.72, 0.225]} />
            <meshStandardMaterial map={look.sign} roughness={1} />
          </mesh>
          <group position={[KEYHOLE.x, KEYHOLE.y - DOOR.h / 2 - 0.02, 0.05]}>
            <RoundedBox args={[0.17, 0.42, 0.04]} radius={0.02} position={[0, 0.06, 0.02]}>
              <meshStandardMaterial color="#C98F2B" metalness={0.75} roughness={0.35} />
            </RoundedBox>
            <mesh position={[0, 0.17, 0.12]}>
              <sphereGeometry args={[0.075, 20, 16]} />
              <meshStandardMaterial color="#E0A83C" metalness={0.8} roughness={0.28} />
            </mesh>
            <mesh position={[0, 0, 0.043]}><circleGeometry args={[0.03, 16]} /><meshBasicMaterial color="#FFD58A" toneMapped={false} /></mesh>
            <mesh position={[0, -0.04, 0.043]}><planeGeometry args={[0.026, 0.07]} /><meshBasicMaterial color="#FFD58A" toneMapped={false} /></mesh>
            <mesh position={[0, 0, 0.06]}>
              <planeGeometry args={[0.5, 0.5]} />
              <meshBasicMaterial map={look.round} color="#FFB454" transparent opacity={0.55} depthWrite={false} blending={THREE.AdditiveBlending} />
            </mesh>
          </group>
        </group>
      </group>

      <group ref={leaks}>
        {([[0, 0.022, DOOR.w, 0.05], [0, DOOR.h - 0.005, DOOR.w, 0.022], [DOOR.w / 2 - 0.012, DOOR.h / 2, 0.022, DOOR.h]] as const).map(([x, y, w, h], i) => (
          <mesh key={i} position={[x, y, 0.0]}><planeGeometry args={[w, h]} /><meshBasicMaterial color="#FFCB7D" toneMapped={false} /></mesh>
        ))}
      </group>
      <mesh position={[0, 0.02, 1.0]} rotation-x={-Math.PI / 2}>
        <planeGeometry args={[4.1, 2]} />
        <meshBasicMaterial ref={spill} map={look.spill} color="#FFB454" transparent depthWrite={false} blending={THREE.AdditiveBlending} />
      </mesh>
    </group>
  )
}
