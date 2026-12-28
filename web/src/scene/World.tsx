import { PerformanceMonitor } from '@react-three/drei'
import { Canvas, useFrame, useThree } from '@react-three/fiber'
import { useEffect, useRef, useState } from 'react'
import * as THREE from 'three'
import { calm, stage, type Phase } from '../stage'
import { Door, KEYHOLE } from './Door'
import { Hallway } from './Hallway'
import { Party } from './Party'
import { SPEC } from './Puppet'

const inside = (p: Phase) => p === 'opening' || p === 'caught' || p === 'hanging'

function Clock() {
  useFrame((_, dt) => {
    if (!stage.frozen) stage.t += Math.min(dt, 0.1)
    stage.step = Math.floor(stage.t * 12) / 12
  }, -1)
  return null
}

const pos = new THREE.Vector3()
const look = new THREE.Vector3()
const seen = new THREE.Vector3(0, 1.4, 0)

function Rig() {
  const { camera, size } = useThree()
  const last = useRef<Phase>('loading')
  useFrame((_, dt) => {
    const cam = camera as THREE.PerspectiveCamera
    const p = stage.phase
    const tall = size.width / size.height < 0.85
    const drift = calm() ? 0 : 1
    let ease = 3
    let fov = tall ? 62 : 42

    if (p === 'loading' || p === 'hallway') {
      // On wide screens the door sits to the right, leaving room for the title.
      pos.set(stage.pointer.x * 0.25 * drift, 1.55 + stage.pointer.y * 0.1 * drift, tall ? 5 : 5.3)
      look.set(tall ? 0 : -1.05, tall ? 0.6 : 1.42, 0)
    } else if (p === 'leaning') {
      pos.copy(KEYHOLE).add(look.set(0, 0, 0.42))
      look.copy(KEYHOLE)
      ease = 6
    } else if (p === 'peeking') {
      const x = stage.speaker ? SPEC[stage.speaker].at[0] : 0
      pos.set(0.25 + stage.pointer.x * 0.15 * drift, 1.45, 0.75)
      look.set(x * (tall ? 0.95 : 0.7) + stage.pointer.x * 0.3 * drift, 1.4 + stage.pointer.y * 0.15 * drift, -3.1)
      fov = tall ? 50 : 40
    } else {
      // Once the receipt drops in on the right, everyone shuffles left to make room.
      const aside = p === 'hanging' && !tall ? 0.55 : 0
      pos.set(aside * 0.35, 1.62, tall ? 1.5 : p === 'opening' ? 1.9 : 1.05)
      look.set(aside, tall ? (p === 'hanging' ? 0.25 : 1.05) : 1.32, -3.1)
      fov = tall ? 66 : 46
      ease = 4
    }

    const cut = p !== last.current && (p === 'peeking' || p === 'opening' || p === 'hallway')
    last.current = p
    if (cut && p === 'opening') pos.z = 3.1
    const k = cut || calm() ? 1 : 1 - Math.exp(-ease * dt)
    cam.position.lerp(pos, k)
    seen.lerp(look, k)
    cam.lookAt(seen)
    if (Math.abs(cam.fov - fov) > 0.05) {
      cam.fov = cut ? fov : THREE.MathUtils.damp(cam.fov, fov, ease, dt)
      cam.updateProjectionMatrix()
    }
  })
  return null
}

function Lights() {
  const key = useRef<THREE.SpotLight>(null!)
  const fill = useRef<THREE.PointLight>(null!)
  const pink = useRef<THREE.PointLight>(null!)
  const out = useRef<THREE.SpotLight>(null!)
  const crack = useRef<THREE.PointLight>(null!)
  const hall = useRef<THREE.PointLight>(null!)
  useEffect(() => {
    key.current.target.position.set(0, 0.6, -3.3)
    out.current.target.position.set(0, 0, 4)
    key.current.target.updateMatrixWorld()
    out.current.target.updateMatrixWorld()
  }, [])
  useFrame((_, dt) => {
    const p = stage.phase
    const room = inside(p) || p === 'peeking' ? 1 : 0
    const pulse = stage.frozen ? 1 : 1 + Math.sin(stage.step * 9.6) * 0.05
    key.current.intensity = room * 62 * pulse
    fill.current.intensity = room * 15
    pink.current.intensity = room * 7
    out.current.intensity = THREE.MathUtils.damp(out.current.intensity, inside(p) ? 26 : 0, 7, dt)
    crack.current.intensity = THREE.MathUtils.damp(crack.current.intensity, p === 'loading' ? 0 : inside(p) ? 0 : 2.4, 5, dt)
    hall.current.intensity = p === 'peeking' ? 0 : 26
  })
  return (
    <>
      <hemisphereLight args={['#9FD0C2', '#2A1512', 0.55]} />
      <pointLight ref={hall} position={[-1.8, 3, 3.4]} color="#A9D6CC" distance={9} />
      <pointLight ref={crack} position={[0, 0.2, 0.5]} color="#FFB454" distance={3.4} decay={1.4} />
      <spotLight ref={key} position={[0.6, 3.7, -0.7]} angle={1.0} penumbra={0.7} color="#FFD49A" castShadow
        shadow-mapSize={[1024, 1024]} shadow-bias={-0.0006} shadow-normalBias={0.03} />
      <pointLight ref={fill} position={[2.6, 2.5, -2]} color="#FFB454" distance={8} />
      <pointLight ref={pink} position={[-3, 1.6, -2]} color="#F2799A" distance={7} />
      <spotLight ref={out} position={[0, 2.3, -1.2]} angle={0.7} penumbra={0.8} color="#FFB454" distance={9} />
    </>
  )
}

function Ready({ onReady }: { onReady: () => void }) {
  const frames = useRef(0)
  useFrame(() => {
    if (++frames.current === 4) onReady()
  })
  return null
}

export default function World({ hat, onReady }: { hat: boolean; onReady: () => void }) {
  const [sharp, setSharp] = useState(1.75)
  return (
    <Canvas shadows={{ type: THREE.PCFShadowMap }} dpr={[1, sharp]} camera={{ fov: 42, near: 0.08, far: 30, position: [0, 1.55, 5.3] }}
      gl={{ antialias: true, powerPreference: 'high-performance' }} aria-hidden="true">
      <color attach="background" args={['#0D241F']} />
      <Clock />
      <Rig />
      <Lights />
      <Hallway hat={hat} />
      <Door />
      <Party />
      <PerformanceMonitor onDecline={() => setSharp((s) => Math.max(1, s - 0.35))} />
      <Ready onReady={onReady} />
    </Canvas>
  )
}
