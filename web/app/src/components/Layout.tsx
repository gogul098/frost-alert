import { useState, type ReactNode } from 'react'
import { Link, NavLink, useLocation } from 'react-router-dom'
import { isMock } from '../api'
import { CROP_LABEL } from '../lib/bands'
import { useConfig } from '../lib/config'
import { getFarmerSummary } from '../lib/storage'
import { useWide } from '../lib/useWide'
import { FarmTransition } from './FarmTransition'
import { BrandMark, FlowIcon, GridIcon, HomeIcon, MoonIcon, UserIcon } from './Icons'

// Home first, on every screen: it is the default address and where the logo leads. Then tonight's card and the
// past days it was checked on.
const TABS = [
  { to: '/', label: 'Home', icon: HomeIcon, end: true },
  { to: '/tonight', label: 'Tonight', icon: MoonIcon, end: false },
  { to: '/score', label: 'Past days', icon: GridIcon, end: false },
]
// The laptop's top bar has room for the page that explains how it is built.
const DESK_TABS = [...TABS, { to: '/about', label: 'How it works', icon: FlowIcon, end: false }]

/** A page's section: the part of the address that picks the lit tab and the screen change. */
export function sectionOf(pathname: string): string {
  const first = pathname.split('/')[1] || 'home'
  return first === 'night' ? 'score' : first
}
const SECTION: Record<string, { label: string; icon: typeof HomeIcon; tone: string }> = {
  home: { label: 'Home', icon: HomeIcon, tone: 'mustard' },
  tonight: { label: 'Tonight', icon: MoonIcon, tone: 'mustard' },
  score: { label: 'Past days', icon: GridIcon, tone: 'ice' },
  about: { label: 'How it works', icon: FlowIcon, tone: 'leaf' },
  setup: { label: 'Set up', icon: UserIcon, tone: 'leaf' },
}

/**
 * The laptop's screen change: a full-width panel in the section's colour, with its name, covers the page under the
 * top bar and slides away. It never takes a click. The phone has its own (FarmTransition).
 */
function PageCurtain({ section, onDone }: { section: string; onDone: () => void }) {
  const s = SECTION[section] ?? SECTION.home
  const Icon = s.icon
  return (
    <div aria-hidden="true" data-testid="page-curtain" data-tone={s.tone} className="page-curtain" onAnimationEnd={(e) => e.target === e.currentTarget && onDone()}>
      <span className="page-curtain-name">
        <Icon size={44} strokeWidth={2.2} />
        {s.label}
      </span>
    </div>
  )
}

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
    <ul className="grid grid-cols-3">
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
  // At 1024 px and up every page uses the width. Only a film capture asked for by name (`frame=phone`) stays
  // phone-shaped; a link inside the app never carries it, so a laptop never lands on a phone-shaped page.
  const capture = new URLSearchParams(loc.search).get('frame') === 'phone'
  const desk = !capture
  // A full-width page on a laptop changes behind a panel that slides away (PageCurtain). The farming panel that
  // covers a phone's screen (FarmTransition) is kept for the phone column, where it fills the whole screen.
  const calm = useWide() && desk
  const section = sectionOf(loc.pathname)
  // The change plays when the section changes, never on the first load, and its classes are taken off once it has
  // played: a page at rest carries no animation at all (a whole-page screenshot restarts any it finds).
  const [seen, setSeen] = useState(section)
  const [playing, setPlaying] = useState<string | null>(null)
  if (seen !== section) {
    setSeen(section)
    setPlaying(section)
  }
  const changing = calm && playing === section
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
        </header>

        <main id="main" className={`flex-1 px-5 pb-32 pt-5 ${desk ? 'lg:mx-auto lg:w-full lg:max-w-[1240px] lg:px-8 lg:pb-16 lg:pt-8' : ''}`}>
          <div key={section} className={changing ? 'page-in' : undefined}>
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
        {changing ? <PageCurtain key={section} section={section} onDone={() => setPlaying(null)} /> : null}
        {calm ? null : <FarmTransition />}
      </div>
    </div>
  )
}
