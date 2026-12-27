import { Line, OrbitControls } from '@react-three/drei'
import { Canvas, useFrame } from '@react-three/fiber'
import { useMemo, useRef } from 'react'
import * as THREE from 'three'

const RADIUS = 2

/** Evenly spread points on a sphere (Fibonacci lattice). */
function sphere(count: number, radius: number) {
  return Array.from({ length: count }, (_, i) => {
    const y = 1 - (2 * (i + 0.5)) / count
    const r = Math.sqrt(1 - y * y)
    const theta = i * Math.PI * (3 - Math.sqrt(5))
    return new THREE.Vector3(Math.cos(theta) * r, y, Math.sin(theta) * r).multiplyScalar(radius)
  })
}

function Network() {
  const group = useRef<THREE.Group>(null)
  const { dots, nodes, arcs } = useMemo(() => {
    const dots = new Float32Array(sphere(900, RADIUS).flatMap((v) => v.toArray()))
    const nodes = sphere(14, RADIUS * 1.02)
    const arcs = nodes.map((a, i) => {
      const b = nodes[(i + 5) % nodes.length]
      const mid = a.clone().add(b).normalize().multiplyScalar(RADIUS * 1.45)
      return new THREE.QuadraticBezierCurve3(a, mid, b).getPoints(32)
    })
    return { dots, nodes, arcs }
  }, [])

  useFrame((_, delta) => {
    if (group.current) group.current.rotation.y += delta * 0.12
  })

  return (
    <group ref={group} rotation={[0.25, 0, 0]}>
      <points>
        <bufferGeometry>
          <bufferAttribute attach="attributes-position" args={[dots, 3]} />
        </bufferGeometry>
        <pointsMaterial color="#3b82f6" size={0.028} />
      </points>
      {nodes.map((p, i) => (
        <mesh key={i} position={p}>
          <sphereGeometry args={[0.045, 12, 12]} />
          <meshBasicMaterial color="#22d3ee" />
        </mesh>
      ))}
      {arcs.map((points, i) => (
        <Line key={i} points={points} color="#8b5cf6" transparent opacity={0.55} lineWidth={1} />
      ))}
    </group>
  )
}

export default function SecurityGlobe() {
  return (
    <Canvas camera={{ position: [0, 0, 5.6], fov: 45 }} dpr={[1, 1.5]}>
      <Network />
      <OrbitControls enableZoom={false} enablePan={false} />
    </Canvas>
  )
}
