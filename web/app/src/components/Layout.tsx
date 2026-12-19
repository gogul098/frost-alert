import type { ReactNode } from 'react'
import { Link, NavLink, useLocation } from 'react-router-dom'
import { isMock } from '../api'
import { CROP_LABEL } from '../lib/bands'
import { useConfig } from '../lib/config'
import { getFarmerSummary } from '../lib/storage'
import { useWide } from '../lib/useWide'
import { FarmTransition } from './FarmTransition'
import { BrandMark, FlowIcon, GridIcon, InfoIcon, MoonIcon, UserIcon } from './Icons'

// The phone's two tabs: tonight's card and the past days it was checked on.
const TABS = [
  { to: '/', label: 'Tonight', icon: MoonIcon, end: true },
  { to: '/score', label: 'Past days', icon: GridIcon, end: false },
]
// The laptop's top bar has room for the two pages that explain: how it is built, and what the app is.
const DESK_TABS = [
  ...TABS,
  { to: '/about', label: 'How it works', icon: FlowIcon, end: false },
  { to: '/home', label: 'What it does', icon: InfoIcon, end: false },
]

/** The app's brand link. `narrow` forces the phone's small promise line (a real phone below 380 px shows it at 10 px). */
export function BrandLink({ narrow = false }: { narrow?: boolean }) {
  const cfg = useConfig()
  return (
    <Link to="/" className="flex min-h-12 items-center gap-2.5" aria-label={`${cfg.brand.name}, home`}>
      <BrandMark size={32} />
      <span className="leading-tight">
        <span className="block text-lg font-bold tracking-[-0.01em]">{cfg.brand.name}</span>
        <span className={`block text-muted ${narrow ? 'text-[10px]' : 'text-xs max-[379px]:text-[10px]'}`}>{cfg.brand.promise}</span>
      </span>
    </Link>
  )
}

export function SetupLink() {
  const loc = useLocation()
  const mine = getFarmerSummary()
  return (
    <Link
      to="/setup"
      className={`ml-auto inline-flex min-h-11 shrink-0 items-center gap-1.5 whitespace-nowrap rounded-btn border-[3px] border-ink px-3 text-sm font-semibold shadow-btn transition-colors ${
        loc.pathname === '/setup' ? 'bg-ink text-white' : 'bg-surface text-ink hover:bg-mustard'
      }`}
    >
      <UserIcon size={18} strokeWidth={2.1} />
      {mine ? CROP_LABEL[mine.crop] ?? 'My field' : 'Set up'}
    </Link>
  )
}

/** The phone's bottom tabs. `activeTo` pins the lit tab (the framed phone on a night page shows the farmer's Tonight). */
export function TabList({ activeTo }: { activeTo?: string }) {
  const loc = useLocation()
  return (
    <ul className="grid grid-cols-2">
      {TABS.map(({ to, label, icon: Icon, end }) => (
        <li key={to}>
          <NavLink
            to={to}
            end={end}
            className={({ isActive }) =>
              `flex min-h-16 flex-col items-center justify-center gap-1 text-xs font-semibold transition-colors ${
                (activeTo ? activeTo === to : isActive || (to === '/score' && loc.pathname.startsWith('/night'))) ? 'bg-ice text-ink' : 'text-muted hover:text-ink'
              }`
            }
          >
            <Icon size={22} strokeWidth={2} />
            {label}
          </NavLink>
        </li>
      ))}
    </ul>
  )
}

export function Layout({ children }: { children: ReactNode }) {
  const loc = useLocation()
  // At 1024 px and up every page uses the width (capture modes with ?view= stay phone-shaped for the film).
  const capture = new URLSearchParams(loc.search).has('view')
  const desk = !capture
  // A full-width page on a laptop changes with a short fade and a line under the top bar. The farming panel that
  // covers a phone's screen (FarmTransition) is kept for the phone column, where it fills the whole screen.
  const calm = useWide() && desk
  const section = loc.pathname.split('/')[1] || 'tonight'
  return (
    <div className={`min-h-dvh ${desk ? 'lg:bg-page' : ''}`}>
      <div className={`relative mx-auto flex min-h-dvh max-w-[420px] flex-col bg-page min-[440px]:shadow-phone ${desk ? 'lg:max-w-none lg:shadow-none' : ''}`}>
        <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-3 focus:top-3 focus:z-50 focus:rounded-btn focus:bg-surface focus:p-3">
          Skip to content
        </a>
        <header className="sticky top-0 z-30 border-b-[3px] border-ink bg-page">
          <div className={`flex items-center gap-3 px-5 py-3 ${desk ? 'lg:mx-auto lg:w-full lg:max-w-[1240px] lg:px-8' : ''}`}>
            <BrandLink />
            {desk ? (
              <nav aria-label="Main" className="ml-10 hidden items-center gap-1 lg:flex">
                {DESK_TABS.map(({ to, label, icon: Icon, end }) => (
                  <NavLink
                    key={to}
                    to={to}
                    end={end}
                    className={({ isActive }) =>
                      `inline-flex min-h-11 items-center gap-2 rounded-btn border-[3px] px-4 text-sm font-semibold transition-colors ${
                        isActive || (to === '/score' && loc.pathname.startsWith('/night'))
                          ? 'border-ink bg-mustard text-ink'
                          : 'border-transparent text-ink-2 hover:border-ink hover:text-ink'
                      }`
                    }
                  >
                    <Icon size={18} strokeWidth={2} />
                    {label}
                  </NavLink>
                ))}
              </nav>
            ) : null}
            <SetupLink />
          </div>
          {isMock() ? (
            <p className="bg-band-amber-tint px-5 py-1.5 text-xs font-semibold text-band-amber-ink" role="note">
              Mock mode: API answers are sample numbers from /contracts, not results.
            </p>
          ) : null}
          {calm ? <span key={section} aria-hidden="true" data-testid="page-sweep" className="page-sweep" /> : null}
        </header>

        <main id="main" className={`flex-1 px-5 pb-32 pt-5 ${desk ? 'lg:mx-auto lg:w-full lg:max-w-[1240px] lg:px-8 lg:pb-16 lg:pt-8' : ''}`}>
          <div key={section} className={calm ? 'page-in' : undefined}>
            {children}
          </div>
        </main>

        <nav
          aria-label="Main"
          className={`fixed inset-x-0 bottom-0 z-30 mx-auto max-w-[420px] border-t-[3px] border-ink bg-surface ${desk ? 'lg:hidden' : ''}`}
          style={{ paddingBottom: 'env(safe-area-inset-bottom)' }}
        >
          <TabList />
        </nav>
        {calm ? null : <FarmTransition />}
      </div>
    </div>
  )
}
