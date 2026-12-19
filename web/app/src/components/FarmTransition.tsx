import { useEffect, useState } from 'react'
import { useLocation } from 'react-router-dom'

// A farming transition each time the screen changes (docs/design/app): a sickle cuts a wall of wheat for Tonight,
// ploughed furrows slide away for set-up, a tied sheaf lifts for the score pages, a sprout for the rest.
// The panel only decorates: it never takes a tap, is hidden from screen readers and is removed once it has played.

type Kind = 'sickle' | 'plough' | 'sheaf' | 'sprout'

export function kindFor(pathname: string): Kind {
  if (pathname.startsWith('/tonight')) return 'sickle'
  if (pathname.startsWith('/setup')) return 'plough'
  if (pathname.startsWith('/score') || pathname.startsWith('/night') || pathname.startsWith('/wall')) return 'sheaf'
  return 'sprout'
}

const INK = { fill: 'none', stroke: '#111111', strokeLinecap: 'round', strokeLinejoin: 'round' } as const

function Wheat() {
  const stalk = (x: number, y: number) => (
    <g key={`${x}-${y}`} transform={`translate(${x} ${y})`}>
      <path d="M0 0v-300" />
      <path
        fill="#FFFFFF"
        d="M0-300c-14-10-14-30 0-44 14 14 14 34 0 44ZM0-262c-22-4-30-22-24-40 18 4 28 20 24 40ZM0-262c22-4 30-22 24-40-18 4-28 20-24 40ZM0-222c-22-4-30-22-24-40 18 4 28 20 24 40ZM0-222c22-4 30-22 24-40-18 4-28 20-24 40Z"
      />
    </g>
  )
  return (
    <svg className="absolute inset-0 h-full w-full" viewBox="0 0 390 844" preserveAspectRatio="xMidYMax slice" {...INK} strokeWidth={5}>
      {[[70, 844], [150, 800], [230, 844], [310, 790], [110, 470], [270, 440]].map(([x, y]) => stalk(x, y))}
    </svg>
  )
}

function Tool({ kind }: { kind: Kind }) {
  if (kind === 'sickle')
    return (
      <svg className="farm-tool relative" width="190" height="190" viewBox="0 0 64 64" {...INK} strokeWidth={3}>
        <path d="M22 46C14 26 28 8 50 8 36 14 28 28 30 44Z" fill="#FFFFFF" />
        <path d="M26 45 16 60" strokeWidth={7} />
      </svg>
    )
  if (kind === 'sheaf')
    return (
      <svg className="farm-tool" width="200" height="200" viewBox="0 0 64 64" {...INK} strokeWidth={3}>
        <path d="M32 60 20 10M32 60 44 10M32 60V6M32 60 12 18M32 60 52 18" />
        <path d="M20 38h24" strokeWidth={7} stroke="#FFC93C" />
        <path d="M19 35h26M19 41h26" />
      </svg>
    )
  return (
    <svg className="farm-tool" width="170" height="170" viewBox="0 0 24 24" {...INK} strokeWidth={1.8}>
      <path d="M12 21v-9" />
      <path d="M12 13c0-4-3-6-7-6 0 4 3 6 7 6Z" fill={kind === 'plough' ? '#FFC93C' : 'none'} />
      <path d="M12 11c0-4 3-6 7-6 0 4-3 6-7 6Z" fill={kind === 'plough' ? '#FFC93C' : 'none'} />
    </svg>
  )
}

export function FarmTransition() {
  const { pathname } = useLocation()
  const [playing, setPlaying] = useState<string | null>(pathname)
  useEffect(() => setPlaying(pathname), [pathname])
  if (playing !== pathname) return null
  const kind = kindFor(pathname)
  return (
    <div key={pathname} aria-hidden="true" data-testid="farm-transition" className="pointer-events-none fixed inset-0 z-40 mx-auto max-w-[420px] overflow-hidden">
      <div className="farm-panel" data-kind={kind} onAnimationEnd={(e) => e.target === e.currentTarget && setPlaying(null)}>
        {kind === 'sickle' ? <Wheat /> : null}
        <Tool kind={kind} />
      </div>
    </div>
  )
}
