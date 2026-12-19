// Hand-drawn 24 px line icons. Band icons have different outlines (round, pointed, sharp) so they read in grey.
import type { SVGProps } from 'react'
import type { Band } from '../types'

type P = SVGProps<SVGSVGElement> & { size?: number }

function Svg({ size = 24, children, ...rest }: P) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.9}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
      {...rest}
    >
      {children}
    </svg>
  )
}

export const DownloadIcon = (p: P) => (
  <Svg {...p}>
    <path d="M12 4v11M7 11l5 5 5-5M5 20h14" />
  </Svg>
)

export const PhoneIcon = (p: P) => (
  <Svg {...p}>
    <rect x="6.5" y="2.8" width="11" height="18.4" rx="2.6" />
    <path d="M10.5 18h3" />
  </Svg>
)

export const BellIcon = (p: P) => (
  <Svg {...p}>
    <path d="M6 16.5V11a6 6 0 0 1 12 0v5.5l1.5 2h-15l1.5-2Z" />
    <path d="M10 20.5a2.2 2.2 0 0 0 4 0" />
  </Svg>
)

export const MoonIcon = (p: P) => (
  <Svg {...p}>
    <path d="M19.5 14.6A8 8 0 0 1 9.4 4.5a8 8 0 1 0 10.1 10.1Z" />
  </Svg>
)

export const WatchIcon = (p: P) => (
  <Svg {...p}>
    <path d="M12 3.6 21.4 20H2.6L12 3.6Z" />
    <path d="M12 10v4.4" />
    <path d="M12 17.2v.1" strokeWidth={2.4} />
  </Svg>
)

const ARM = 'M12 2.8v18.4M9.4 4.6 12 7l2.6-2.4M9.4 19.4 12 17l2.6 2.4'
export const FrostIcon = (p: P) => (
  <Svg {...p}>
    <path d={ARM} />
    <path d={ARM} transform="rotate(60 12 12)" />
    <path d={ARM} transform="rotate(120 12 12)" />
  </Svg>
)

export function BandIcon({ band, ...p }: P & { band: Band }) {
  if (band === 'red') return <FrostIcon {...p} />
  if (band === 'amber') return <WatchIcon {...p} />
  return <MoonIcon {...p} />
}

/** The frost mark in the strip: a small six-arm star, filled so it reads at 12 px. */
export function FrostMark({ size = 14, className }: { size?: number; className?: string }) {
  return (
    <svg width={size || undefined} height={size || undefined} viewBox="0 0 16 16" aria-hidden="true" focusable="false" className={className}>
      <g stroke="currentColor" strokeWidth={2} strokeLinecap="round">
        <path d="M8 1.6v12.8" />
        <path d="M8 1.6v12.8" transform="rotate(60 8 8)" />
        <path d="M8 1.6v12.8" transform="rotate(120 8 8)" />
      </g>
    </svg>
  )
}

export const PlayIcon = (p: P) => (
  <Svg {...p} stroke="none" fill="currentColor">
    <path d="M8 5.2v13.6a1 1 0 0 0 1.5.86l11-6.8a1 1 0 0 0 0-1.72l-11-6.8A1 1 0 0 0 8 5.2Z" />
  </Svg>
)

export const PauseIcon = (p: P) => (
  <Svg {...p} stroke="none" fill="currentColor">
    <rect x="6" y="5" width="4.2" height="14" rx="1.2" />
    <rect x="13.8" y="5" width="4.2" height="14" rx="1.2" />
  </Svg>
)

export const ReplayIcon = (p: P) => (
  <Svg {...p}>
    <path d="M4 12a8 8 0 1 0 2.4-5.7" />
    <path d="M4 4.5v4h4" />
  </Svg>
)

export const ChevronRight = (p: P) => (
  <Svg {...p}>
    <path d="m9 5 7 7-7 7" />
  </Svg>
)

export const ChevronLeft = (p: P) => (
  <Svg {...p}>
    <path d="m15 5-7 7 7 7" />
  </Svg>
)

export const ChevronDown = (p: P) => (
  <Svg {...p}>
    <path d="m5 9 7 7 7-7" />
  </Svg>
)

export const CheckIcon = (p: P) => (
  <Svg {...p}>
    <path d="m4.5 12.5 5 5 10-11" />
  </Svg>
)

export const ClockIcon = (p: P) => (
  <Svg {...p}>
    <circle cx="12" cy="12" r="8.5" />
    <path d="M12 7.5V12l3 2" />
  </Svg>
)

export const PinIcon = (p: P) => (
  <Svg {...p}>
    <path d="M12 21s-6.5-5.6-6.5-11a6.5 6.5 0 0 1 13 0c0 5.4-6.5 11-6.5 11Z" />
    <circle cx="12" cy="10" r="2.3" />
  </Svg>
)

export const LocateIcon = (p: P) => (
  <Svg {...p}>
    <circle cx="12" cy="12" r="6.5" />
    <circle cx="12" cy="12" r="1.6" fill="currentColor" />
    <path d="M12 2.5v3M12 18.5v3M2.5 12h3M18.5 12h3" />
  </Svg>
)

export const GridIcon = (p: P) => (
  <Svg {...p}>
    <rect x="3.5" y="3.5" width="7" height="7" rx="1.6" />
    <rect x="13.5" y="3.5" width="7" height="7" rx="1.6" fill="currentColor" />
    <rect x="3.5" y="13.5" width="7" height="7" rx="1.6" fill="currentColor" />
    <rect x="13.5" y="13.5" width="7" height="7" rx="1.6" />
  </Svg>
)

export const FlowIcon = (p: P) => (
  <Svg {...p}>
    <rect x="3" y="3.5" width="7" height="5" rx="1.4" />
    <rect x="14" y="15.5" width="7" height="5" rx="1.4" />
    <path d="M6.5 8.5v4.5a2 2 0 0 0 2 2H14" />
  </Svg>
)

export const HomeIcon = (p: P) => (
  <Svg {...p}>
    <path d="M4 11.2 12 4.5l8 6.7" />
    <path d="M6.2 9.8V19.5h11.6V9.8" />
    <path d="M10 19.5v-5h4v5" />
  </Svg>
)

export const InfoIcon = (p: P) => (
  <Svg {...p}>
    <circle cx="12" cy="12" r="8.5" />
    <path d="M12 11v5" />
    <path d="M12 7.8v.1" strokeWidth={2.4} />
  </Svg>
)

export const RetryIcon = (p: P) => (
  <Svg {...p}>
    <path d="M20 12a8 8 0 1 1-2.4-5.7" />
    <path d="M20 4.5v4h-4" />
  </Svg>
)

export const SpeakerIcon = (p: P) => (
  <Svg {...p}>
    <path d="M4 9.5h3.5L12 5.5v13l-4.5-4H4z" />
    <path d="M15.5 9a4 4 0 0 1 0 6M18 6.5a7.5 7.5 0 0 1 0 11" />
  </Svg>
)

export const UserIcon = (p: P) => (
  <Svg {...p}>
    <circle cx="12" cy="8.5" r="3.8" />
    <path d="M4.5 20.5a7.5 7.5 0 0 1 15 0" />
  </Svg>
)

export const SunriseIcon = (p: P) => (
  <Svg {...p}>
    <path d="M5 17a7 7 0 0 1 14 0" />
    <path d="M2.5 20.5h19M12 3.5V7M4.9 7.9l1.8 1.8M19.1 7.9l-1.8 1.8" />
  </Svg>
)

export const PotatoIcon = (p: P) => (
  <Svg {...p}>
    <path d="M6.2 7.4c2.4-3.6 9-4 11.6-.6 2.4 3.1 1.2 9.4-3.6 11.5-4.4 2-9.6.2-10.4-3.9-.4-2.4.8-4.8 2.4-7Z" />
    <path d="M9 10.2h.1M13.6 9h.1M11.6 14.2h.1M15.4 13.4h.1" strokeWidth={2.4} />
  </Svg>
)

export const MustardIcon = (p: P) => (
  <Svg {...p}>
    <path d="M12 21.5V9" />
    <path d="M12 14c-2.6 0-4.5-1.6-5-4 2.6 0 4.5 1.6 5 4ZM12 12c2.6 0 4.5-1.6 5-4-2.6 0-4.5 1.6-5 4Z" />
    <circle cx="12" cy="5" r="1.7" />
    <circle cx="8.6" cy="3.9" r="1.2" />
    <circle cx="15.4" cy="3.9" r="1.2" />
  </Svg>
)

export function CropIcon({ crop, ...p }: P & { crop: string }) {
  return crop === 'mustard' ? <MustardIcon {...p} /> : <PotatoIcon {...p} />
}

/** The brand mark: crescent moon with a frost star on dusk indigo. Same drawing as public/icon.svg. */
export function BrandMark({ size = 28 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" aria-hidden="true" focusable="false">
      <rect x="2.5" y="2.5" width="59" height="59" rx="15" fill="#FFC93C" stroke="#111111" strokeWidth="5" />
      <g fill="none" stroke="#111111" strokeWidth="5" strokeLinecap="round" strokeLinejoin="round">
        <path d="M32 50V30" />
        <path d="M32 33c0-9-6.5-13.5-15-13.5 0 9 6.5 13.5 15 13.5Z" />
        <path d="M32 29c0-9 6.5-13.5 15-13.5 0 9-6.5 13.5-15 13.5Z" />
      </g>
    </svg>
  )
}
