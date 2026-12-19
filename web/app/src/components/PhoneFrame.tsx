import { useEffect, useState, type ReactNode } from 'react'
import { BrandLink, SetupLink, TabList } from './Layout'

// On a laptop the farmer's screen is shown inside a plain Android phone: thin even bezel with a lighter metal edge,
// punch-hole camera, power button and volume rocker on the right, a status bar with the real time in India, the app's
// own header and bottom tabs, and the gesture pill. The frame is decorative; the app inside is the real components at
// phone width and scrolls on its own. Pure CSS, no images. Used only in wide layouts.

const IST = new Intl.DateTimeFormat('en-IN', { timeZone: 'Asia/Kolkata', hour: 'numeric', minute: '2-digit', hour12: true })

/** "9:41": the current time in India, as an Android status bar shows it. */
export function istClock(now: Date = new Date()): string {
  const p = Object.fromEntries(IST.formatToParts(now).map((x) => [x.type, x.value]))
  return `${p.hour}:${p.minute}`
}

function useIstClock(): string {
  const [time, setTime] = useState(() => istClock())
  useEffect(() => {
    let timer: number | undefined
    const tick = () => {
      setTime(istClock())
      const now = new Date()
      // Next update on the next whole minute.
      timer = window.setTimeout(tick, 60_000 - (now.getSeconds() * 1000 + now.getMilliseconds()) + 50)
    }
    tick()
    return () => window.clearTimeout(timer)
  }, [])
  return time
}

function StatusBar() {
  const time = useIstClock()
  return (
    <div aria-hidden="true" className="relative flex h-7 shrink-0 items-center justify-between bg-page px-6 text-[12px] font-semibold text-ink">
      <span data-testid="phone-time" className="tabular">
        {time}
      </span>
      {/* punch-hole camera */}
      <span className="absolute left-1/2 top-[7px] size-[12px] -translate-x-1/2 rounded-full bg-[#07090c] shadow-[0_0_0_2px_#1d222a]" />
      <span className="flex items-center gap-1.5">
        <svg width="15" height="11" viewBox="0 0 15 11" fill="currentColor">
          <rect x="0" y="7.5" width="2.6" height="3.5" rx="0.6" />
          <rect x="4" y="5" width="2.6" height="6" rx="0.6" />
          <rect x="8" y="2.5" width="2.6" height="8.5" rx="0.6" />
          <rect x="12" y="0" width="2.6" height="11" rx="0.6" />
        </svg>
        <svg width="14" height="11" viewBox="0 0 14 11" fill="currentColor">
          <path d="M7 11 0.3 3.6a10 10 0 0 1 13.4 0L7 11Z" />
        </svg>
        <svg width="22" height="11" viewBox="0 0 22 11" fill="none">
          <rect x="0.6" y="0.6" width="18.6" height="9.8" rx="2.6" stroke="currentColor" strokeWidth="1.2" />
          <rect x="2.4" y="2.4" width="12.4" height="6.2" rx="1.3" fill="currentColor" />
          <rect x="20" y="3.6" width="1.6" height="3.8" rx="0.8" fill="currentColor" />
        </svg>
      </span>
    </div>
  )
}

const metal = 'linear-gradient(180deg, #6a7380 0%, #2e343d 50%, #6a7380 100%)'

/**
 * The phone. Height: min(820 px, viewport height − header − margin − caption − `offset`); width from a 9:19.5 screen,
 * never narrower than 320 px of screen. Sticky under the page header.
 */
export function PhoneFrame({ children, label, activeTo = '/tonight', offset = 0 }: { children: ReactNode; label?: string; activeTo?: string; offset?: number }) {
  return (
    <div className="sticky top-[88px] flex flex-col items-center">
      <div className="relative" style={{ height: `min(820px, calc(100dvh - ${152 + offset}px))`, aspectRatio: '378 / 798', minWidth: 338 }}>
        {/* power button and volume rocker on the right edge */}
        <span aria-hidden="true" className="absolute -right-[4px] top-[19%] h-[7%] w-[4px] rounded-r-[3px]" style={{ background: metal }} />
        <span aria-hidden="true" className="absolute -right-[4px] top-[30%] h-[13%] w-[4px] rounded-r-[3px]" style={{ background: metal }} />
        <div
          className="absolute inset-0 rounded-[48px] p-[9px]"
          style={{
            background: 'linear-gradient(150deg, #3b424d 0%, #161a20 16%, #0c0f13 62%, #272d36 100%)',
            boxShadow:
              '0 0 0 1.5px #5d6672, inset 0 0 0 1px rgb(255 255 255 / 0.07), 0 44px 80px -28px rgb(14 23 38 / 0.5), 0 18px 36px -20px rgb(14 23 38 / 0.4)',
          }}
        >
          <div className="relative flex h-full flex-col overflow-hidden rounded-[39px] bg-page">
            <StatusBar />
            <div className="shrink-0 border-b border-line/70 bg-page/90">
              <div className="flex items-center gap-3 px-5 py-3">
                <BrandLink narrow />
                <SetupLink />
              </div>
            </div>
            <div
              role="region"
              aria-label="Phone screen"
              tabIndex={0}
              className="min-h-0 flex-1 overflow-y-auto overscroll-contain px-5 pb-6 pt-5 outline-none [-webkit-overflow-scrolling:touch] [scrollbar-width:none] focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-accent [&::-webkit-scrollbar]:hidden"
            >
              {children}
            </div>
            <nav aria-label="Phone tabs" className="shrink-0 border-t border-line bg-surface">
              <TabList activeTo={activeTo} />
            </nav>
            <div aria-hidden="true" className="flex h-5 shrink-0 items-center justify-center bg-surface">
              <span className="h-[4px] w-[108px] rounded-full bg-ink/80" />
            </div>
            {/* faint screen glare */}
            <div
              aria-hidden="true"
              className="pointer-events-none absolute inset-0 rounded-[39px]"
              style={{ background: 'linear-gradient(118deg, rgb(255 255 255 / 0.10) 0%, rgb(255 255 255 / 0.025) 24%, transparent 40%)' }}
            />
          </div>
        </div>
      </div>
      {label ? <p className="mt-3 text-center text-xs font-semibold text-muted">{label}</p> : null}
    </div>
  )
}
