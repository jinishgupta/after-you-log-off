import { RoundedBox } from '@react-three/drei'
import { useMemo } from 'react'
import { DOOR } from './Door'
import { felt, wallpaper } from './wool'

export function Hallway({ hat }: { hat: boolean }) {
  const look = useMemo(() => ({
    wall: wallpaper('#1F5C50', '#2B7364', 'sprig', [1, 1]),
    side: wallpaper('#1F5C50', '#2B7364', 'sprig', [6, 3]),
  }), [])
  const side = (4 - DOOR.w / 2)
  return (
    <group>
      {[-1, 1].map((s) => (
        <group key={s}>
          <mesh position={[s * (DOOR.w / 2 + side / 2), 1.9, 0]} material={look.side}><planeGeometry args={[side, 3.8]} /></mesh>
          <mesh position={[s * 3.1, 1.9, 4]} rotation-y={s * -Math.PI / 2} material={look.side}><planeGeometry args={[8, 3.8]} /></mesh>
          <mesh position={[s * (DOOR.w / 2 + side / 2), 0.5, 0.03]} material={felt('#184A40')}><boxGeometry args={[side, 1, 0.06]} /></mesh>
          <mesh position={[s * (DOOR.w / 2 + side / 2), 1.02, 0.05]} material={felt('#2E7A69')}><boxGeometry args={[side, 0.07, 0.1]} /></mesh>
          <mesh position={[s * 3.07, 0.5, 4]} material={felt('#184A40')}><boxGeometry args={[0.06, 1, 8]} /></mesh>
        </group>
      ))}
      <mesh position={[0, 3.24, 0]} material={look.wall}><planeGeometry args={[DOOR.w + 0.1, 1.12]} /></mesh>
      <mesh position={[0, 0, 4]} rotation-x={-Math.PI / 2} material={felt('#2F3B2F')}><planeGeometry args={[6.2, 8]} /></mesh>
      <mesh position={[0, 0.01, 4.2]} rotation-x={-Math.PI / 2} material={felt('#7A1F2B')}><planeGeometry args={[2.1, 8]} /></mesh>
      {/* Coat hooks. Santa's hat is still here, which should have been a clue. */}
      <group position={[2.05, 1.75, 0.08]}>
        <RoundedBox args={[0.9, 0.12, 0.06]} radius={0.02} material={felt('#5A3524')} />
        {[-0.28, 0.28].map((x) => (
          <mesh key={x} position={[x, -0.03, 0.09]} material={felt('#C98F2B')}><sphereGeometry args={[0.045, 12, 10]} /></mesh>
        ))}
        {hat && (
          <group position={[-0.28, -0.22, 0.14]} rotation-z={0.12}>
            <mesh material={felt('#C5303C')} rotation-z={Math.PI}><coneGeometry args={[0.2, 0.55, 20]} /></mesh>
            <mesh position={[0, 0.27, 0]} rotation-x={Math.PI / 2} material={felt('#F6F1E4')}><torusGeometry args={[0.18, 0.06, 10, 24]} /></mesh>
            <mesh position={[0.02, -0.32, 0]} material={felt('#F6F1E4')}><sphereGeometry args={[0.075, 14, 10]} /></mesh>
          </group>
        )}
      </group>
    </group>
  )
}
