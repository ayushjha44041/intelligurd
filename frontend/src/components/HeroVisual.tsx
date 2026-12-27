import { Component, lazy, Suspense, useState, type ReactNode } from 'react'

const SecurityGlobe = lazy(() => import('./SecurityGlobe'))

function Fallback() {
  return (
    <svg viewBox="0 0 200 200" className="h-full w-full" aria-hidden data-testid="globe-fallback">
      <g fill="none" stroke="#3b82f6" strokeOpacity="0.6">
        <circle cx="100" cy="100" r="70" />
        <ellipse cx="100" cy="100" rx="35" ry="70" />
        <ellipse cx="100" cy="100" rx="70" ry="28" />
      </g>
      {[[100, 30], [65, 100], [155, 60], [130, 148]].map(([x, y]) => (
        <circle key={`${x}-${y}`} cx={x} cy={y} r="3.5" fill="#22d3ee" />
      ))}
    </svg>
  )
}

class Boundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false }
  static getDerivedStateFromError() {
    return { failed: true }
  }
  render() {
    return this.state.failed ? <Fallback /> : this.props.children
  }
}

function canRender3d() {
  if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return false
  return !!document.createElement('canvas').getContext('webgl2')
}

export default function HeroVisual() {
  const [use3d] = useState(canRender3d)
  return (
    <div
      className="h-72 w-full sm:h-96 lg:h-[34rem]"
      role="img"
      aria-label="Decorative illustration of a connected surveillance network"
    >
      {use3d ? (
        <Boundary>
          <Suspense fallback={<Fallback />}>
            <SecurityGlobe />
          </Suspense>
        </Boundary>
      ) : (
        <Fallback />
      )}
    </div>
  )
}
