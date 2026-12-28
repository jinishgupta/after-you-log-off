import { RoundedBox } from '@react-three/drei'
import { useFrame } from '@react-three/fiber'
import { useLayoutEffect, useMemo, useRef } from 'react'
import * as THREE from 'three'
import { GUESTS, stage } from '../stage'
import { Puppet } from './Puppet'
import { felt, glow, lettering, rug, wallpaper } from './wool'

const BULBS = ['#FFB454', '#F2799A', '#BFE0E2', '#7FD18B', '#FF6B5E'].map((c) => new THREE.Color(c))
const m = new THREE.Matrix4()
const q = new THREE.Quaternion()
const e = new THREE.Euler()
const v = new THREE.Vector3()
const one = new THREE.Vector3(1, 1, 1)
const tint = new THREE.Color()

function StringLights() {
  const bulbs = useRef<THREE.InstancedMesh>(null!)
  const halos = useRef<THREE.InstancedMesh>(null!)
  const halo = useMemo(() => glow('round'), [])
  const { spots, wire } = useMemo(() => {
    const spots: THREE.Vector3[] = []
    const line: THREE.Vector3[] = []
    for (const [x0, x1, y, z] of [[-3.9, -1.3, 3.6, -4.9], [-1.3, 1.3, 3.6, -4.9], [1.3, 3.9, 3.6, -4.9]])
      for (let i = 0; i <= 12; i++) {
        const u = i / 12
        const p = new THREE.Vector3(x0 + (x1 - x0) * u, y - Math.sin(u * Math.PI) * 0.34, z)
        line.push(p)
        if (i % 2) spots.push(p.clone().add(new THREE.Vector3(0, -0.08, 0.05)))
      }
    return { spots, wire: new THREE.TubeGeometry(new THREE.CatmullRomCurve3(line), 120, 0.012, 5) }
  }, [])
  useLayoutEffect(() => {
    spots.forEach((p, i) => {
      bulbs.current.setMatrixAt(i, m.compose(p, q.identity(), one))
      halos.current.setMatrixAt(i, m.compose(v.copy(p).setZ(p.z + 0.06), q.identity(), one))
    })
  }, [spots])
  useFrame(() => {
    const on = Math.floor(stage.step * 3)
    spots.forEach((_, i) => {
      tint.copy(BULBS[i % 5]).multiplyScalar(stage.frozen || (i + on) % 3 ? 1 : 0.28)
      bulbs.current.setColorAt(i, tint)
      halos.current.setColorAt(i, tint.multiplyScalar(0.42))
    })
    bulbs.current.instanceColor!.needsUpdate = halos.current.instanceColor!.needsUpdate = true
  })
  return (
    <>
      <mesh geometry={wire} material={felt('#1C2F2A')} />
      <instancedMesh ref={bulbs} args={[undefined, undefined, spots.length]}>
        <sphereGeometry args={[0.065, 12, 10]} />
        <meshBasicMaterial toneMapped={false} />
      </instancedMesh>
      <instancedMesh ref={halos} args={[undefined, undefined, spots.length]}>
        <planeGeometry args={[0.7, 0.7]} />
        <meshBasicMaterial map={halo} transparent depthWrite={false} blending={THREE.AdditiveBlending} />
      </instancedMesh>
    </>
  )
}

/** Paper confetti. It runs on the party clock, so it hangs in mid-air when they are caught. */
function Confetti({ count = 110 }) {
  const ref = useRef<THREE.InstancedMesh>(null!)
  const bits = useMemo(() => Array.from({ length: count }, (_, i) => ({
    x: Math.sin(i * 91.7) * 3.2, z: -1.1 - ((i * 0.618) % 1) * 3.4, y: ((i * 0.377) % 1) * 3.4,
    fall: 0.35 + ((i * 0.713) % 1) * 0.4, spin: 1 + (i % 5),
  })), [count])
  useLayoutEffect(() => {
    bits.forEach((_, i) => ref.current.setColorAt(i, BULBS[i % 5]))
  }, [bits])
  useFrame(() => {
    const t = stage.step
    bits.forEach((b, i) => {
      const y = (((b.y - t * b.fall) % 3.4) + 3.4) % 3.4
      v.set(b.x + Math.sin(t * 1.7 + i) * 0.14, y, b.z)
      ref.current.setMatrixAt(i, m.compose(v, q.setFromEuler(e.set(t * b.spin, i, t * b.spin * 0.6)), one))
    })
    ref.current.instanceMatrix.needsUpdate = true
  })
  return (
    <instancedMesh ref={ref} args={[undefined, undefined, count]} frustumCulled={false}>
      <planeGeometry args={[0.06, 0.085]} />
      <meshStandardMaterial side={THREE.DoubleSide} roughness={0.8} />
    </instancedMesh>
  )
}

function RecordPlayer() {
  const disc = useRef<THREE.Group>(null!)
  useFrame(() => void (disc.current.rotation.y = stage.step * 3.4))
  return (
    <group position={[2.75, 0, -4.1]} rotation-y={-0.45}>
      <RoundedBox args={[1.15, 0.85, 0.7]} radius={0.05} position={[0, 0.43, 0]} material={felt('#5A3524')} castShadow receiveShadow />
      <RoundedBox args={[0.95, 0.14, 0.62]} radius={0.04} position={[0, 0.93, 0]} material={felt('#BFE0E2')} castShadow />
      <group ref={disc} position={[-0.08, 1.02, 0]}>
        <mesh material={felt('#231d1b')}><cylinderGeometry args={[0.26, 0.26, 0.02, 32]} /></mesh>
        <mesh position={[0, 0.012, 0]} material={felt('#F2799A')}><cylinderGeometry args={[0.09, 0.09, 0.02, 20]} /></mesh>
        <mesh position={[0.17, 0.013, 0]} material={felt('#F6F1E4')}><boxGeometry args={[0.09, 0.012, 0.012]} /></mesh>
      </group>
      <mesh position={[0.3, 1.07, 0.02]} rotation={[0, 0.5, Math.PI / 2]} material={felt('#D99A1E')}>
        <cylinderGeometry args={[0.013, 0.013, 0.34, 8]} />
      </mesh>
    </group>
  )
}

function Presents() {
  const boxes = [
    [-2.95, 0.35, -4.2, 0.72, '#1F6B45', '#F2799A', 0.25], [-3.15, 0.24, -3.3, 0.48, '#D99A1E', '#7A1F2B', -0.3],
    [-2.85, 0.88, -4.2, 0.36, '#BFE0E2', '#C5303C', 0.6], [2.95, 0.2, -3.05, 0.4, '#F2799A', '#1F6B45', 0.35],
  ] as const
  return boxes.map(([x, y, z, s, c, r, a], i) => (
    <group key={i} position={[x, y, z]} rotation-y={a}>
      <RoundedBox args={[s, s, s]} radius={0.03} material={felt(c)} castShadow receiveShadow />
      <mesh material={felt(r)}><boxGeometry args={[s * 0.18, s * 1.02, s * 1.02]} /></mesh>
      <mesh material={felt(r)}><boxGeometry args={[s * 1.02, s * 1.02, s * 0.18]} /></mesh>
      {[-1, 1].map((k) => (
        <mesh key={k} position={[k * s * 0.13, s * 0.56, 0]} rotation-z={k * 0.6} scale={[1, 0.6, 0.5]} material={felt(r)}>
          <torusGeometry args={[s * 0.13, s * 0.045, 8, 18]} />
        </mesh>
      ))}
    </group>
  ))
}

export function Party() {
  const look = useMemo(() => ({
    wall: wallpaper('#7A1F2B', '#8F2C38', 'stripe', [7, 1]),
    side: wallpaper('#6B1A25', '#80242F', 'stripe', [5, 1]),
    rug: rug(),
    banner: ['Finally', 'offline'].map((w) => lettering(w, 512, 160, '#FFE3B0', null, 128)),
  }), [])
  return (
    <group>
      <mesh position={[0, 1.9, -5.1]} material={look.wall} receiveShadow><planeGeometry args={[8.4, 3.8]} /></mesh>
      {[-1, 1].map((s) => (
        <mesh key={s} position={[s * 4.1, 1.9, -2.7]} rotation-y={s * -Math.PI / 2} material={look.side}>
          <planeGeometry args={[5.2, 3.8]} />
        </mesh>
      ))}
      <mesh position={[0, 0, -2.7]} rotation-x={-Math.PI / 2} material={felt('#6E452C')} receiveShadow><planeGeometry args={[8.4, 5.2]} /></mesh>
      <mesh position={[0, 3.8, -2.7]} rotation-x={Math.PI / 2} material={felt('#4E1620')}><planeGeometry args={[8.4, 5.2]} /></mesh>
      <mesh position={[0, 0.012, -3.15]} rotation-x={-Math.PI / 2} material={look.rug} receiveShadow><circleGeometry args={[2.25, 48]} /></mesh>
      <mesh position={[0, 0.17, -5.05]} material={felt('#F6F1E4')}><boxGeometry args={[8.4, 0.34, 0.08]} /></mesh>

      {/* Split so the tree can stand in the middle */}
      {look.banner.map((map, i) => (
        <mesh key={i} position={[i ? 1.6 : -1.6, 2.9, -4.98]} rotation-z={i ? -0.03 : 0.04}>
          <planeGeometry args={[1.85, 0.58]} />
          <meshStandardMaterial map={map} transparent roughness={1} />
        </mesh>
      ))}

      <group position={[-3.2, 1.75, -5.02]}>
        <RoundedBox args={[1.25, 1.45, 0.1]} radius={0.04} material={felt('#F6F1E4')} />
        <mesh position={[0, 0, 0.056]}><planeGeometry args={[1.05, 1.25]} /><meshBasicMaterial color="#16324A" /></mesh>
        {[[-0.28, 0.35], [0.3, 0.12], [-0.1, -0.2], [0.22, -0.42], [0.05, 0.48], [-0.38, -0.05]].map(([x, y], i) => (
          <mesh key={i} position={[x, y, 0.06]}><circleGeometry args={[0.022, 8]} /><meshBasicMaterial color="#E8F5F6" /></mesh>
        ))}
        <mesh position={[0, 0, 0.065]} material={felt('#F6F1E4')}><boxGeometry args={[0.05, 1.3, 0.03]} /></mesh>
        <mesh position={[0, 0, 0.065]} material={felt('#F6F1E4')}><boxGeometry args={[1.1, 0.05, 0.03]} /></mesh>
        <mesh position={[0, -0.76, 0.08]} scale={[1, 0.35, 0.5]} material={felt('#F6FBFB')}><sphereGeometry args={[0.6, 20, 12]} /></mesh>
      </group>

      <StringLights />
      <RecordPlayer />
      <Presents />
      <Confetti />
      {GUESTS.map((g) => <Puppet key={g} who={g} />)}
    </group>
  )
}
