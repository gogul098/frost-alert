import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { act, fireEvent, render, screen } from '@testing-library/react'
import { Link, MemoryRouter } from 'react-router-dom'
import { clearCache, getConfig } from '../api'
import { Layout } from '../components/Layout'
import { BAND, obsC } from '../lib/bands'
import { ConfigProvider } from '../lib/config'
import { OUTCOME_LABEL } from '../lib/season'
import { resetMock } from '../mock'
import { HomePage } from '../pages/HomePage'
import type { Config } from '../types'
import { contractSeason } from './fixtures'

// Sample data, as in the other page tests: no network, no static files.
beforeEach(() => {
  vi.stubEnv('VITE_API_MODE', 'mock')
  vi.stubGlobal('fetch', vi.fn(() => Promise.reject(new TypeError('no static files in tests'))))
  resetMock()
  clearCache()
})
afterEach(() => {
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
})

const page = (cfg: Config) => (
  <ConfigProvider value={cfg}>
    <MemoryRouter>
      <HomePage />
    </MemoryRouter>
  </ConfigProvider>
)

/** Pretend the window is a laptop (true) or a phone (false) for `useWide`. */
function screenIs(wide: boolean) {
  vi.stubGlobal('matchMedia', (q: string) => ({ matches: wide && q.includes('min-width: 1024px'), media: q, addEventListener() {}, removeEventListener() {} }))
}

describe('the home page', () => {
  it('lists what the app does and opens tonight’s card', async () => {
    render(page(await getConfig()))
    expect(screen.getByRole('heading', { level: 1 }).textContent).toMatch(/frost risk before dark/)
    expect(screen.getAllByRole('listitem')).toHaveLength(7)
    expect(screen.getByRole('link', { name: /Open tonight/ }).getAttribute('href')).toBe('/tonight')
    expect(screen.queryByTestId('home-apk')).toBeNull()
    expect(screen.queryByTestId('home-install')).toBeNull()
  })

  it('offers the Android app only when the build knows where the APK is', async () => {
    vi.stubEnv('VITE_APK_URL', './frost-alert.apk')
    render(page(await getConfig()))
    const a = screen.getByTestId('home-apk')
    expect(a.getAttribute('href')).toBe('./frost-alert.apk')
    expect(a.hasAttribute('download')).toBe(true)
  })

  it('shows the hero evening from its row in the season file: the call, then the station', async () => {
    // The sample season has five evenings; take a checked one as the hero so the row is there to read.
    const row = contractSeason().nights.find((n) => n.observedTminC != null)!
    const base = await getConfig()
    const cfg = { ...base, demo: { ...base.demo, heroDate: row.date } }
    render(page(cfg))
    const night = screen.getByTestId('home-night')
    await screen.findByText(`${row.chancePct}%`)
    expect(night.textContent).toContain(BAND[row.band].word)
    expect(night.textContent).toContain(obsC(row.observedTminC))
    expect(night.textContent).toContain(OUTCOME_LABEL[row.outcome])
    expect(night.querySelector('a')!.getAttribute('href')).toBe(`/night/${row.date}?town=${cfg.season.town}&winter=${cfg.season.winter}&crop=potato`)
  })

  it('with no row for the hero evening it types no numbers, and still links to the replay', async () => {
    const cfg = await getConfig()
    render(page(cfg))
    const night = screen.getByTestId('home-night')
    await screen.findByText(/what the station read next morning/)
    expect(night.textContent).not.toMatch(/\d+%|°C/)
    expect(night.querySelector('a')!.getAttribute('href')).toContain(`/night/${cfg.demo.heroDate}?`)
  })

  it('on a phone, offers "Add to Home screen" once the browser says the page can be installed', async () => {
    screenIs(false)
    render(page(await getConfig()))
    const prompt = vi.fn(() => Promise.resolve())
    const ev = Object.assign(new Event('beforeinstallprompt', { cancelable: true }), { prompt })
    act(() => {
      window.dispatchEvent(ev)
    })
    expect(ev.defaultPrevented).toBe(true)
    const button = screen.getByTestId('home-install')
    act(() => button.click())
    expect(prompt).toHaveBeenCalledTimes(1)
    expect(screen.queryByTestId('home-install')).toBeNull() // one prompt per offer
  })
})

describe('screen changes', () => {
  const shell = (cfg: Config, path: string) => (
    <ConfigProvider value={cfg}>
      <MemoryRouter initialEntries={[path]}>
        <Layout>
          <p>page</p>
          <Link to="/score">go on</Link>
        </Layout>
      </MemoryRouter>
    </ConfigProvider>
  )

  it('Home is the default address, the first tab and where the logo leads', async () => {
    screenIs(true)
    render(shell(await getConfig(), '/'))
    // The laptop's top bar: Home first, then the phone's other tabs, then the page that explains the build.
    const bar = screen.getAllByRole('navigation', { name: 'Main' })[0]
    expect([...bar.querySelectorAll('a')].map((a) => [a.textContent, a.getAttribute('href')])).toEqual([
      ['Home', '/'],
      ['Tonight', '/tonight'],
      ['Past days', '/score'],
      ['How it works', '/about'],
    ])
    expect(bar.querySelector('[aria-current="page"]')!.textContent).toBe('Home')
    expect(screen.getByRole('link', { name: /Frost Alert, home/ }).getAttribute('href')).toBe('/')
  })

  it('on a laptop a change of page plays a full-width panel with the page’s name, then removes it; the phone’s panel is not used', async () => {
    screenIs(true)
    render(shell(await getConfig(), '/'))
    expect(screen.queryByTestId('farm-transition')).toBeNull()
    // Not on the first load: a page at rest carries no animation.
    expect(screen.queryByTestId('page-curtain')).toBeNull()
    expect(screen.getByText('page').parentElement!.className).toBe('')
    fireEvent.click(screen.getByRole('link', { name: 'go on' }))
    const curtain = screen.getByTestId('page-curtain')
    expect(curtain.textContent).toBe('Past days')
    expect(curtain.getAttribute('aria-hidden')).toBe('true')
    expect(screen.getByText('page').parentElement!.className).toBe('page-in')
    fireEvent.animationEnd(curtain)
    fireEvent(curtain, new Event('webkitAnimationEnd', { bubbles: true })) // the name React listens for in jsdom
    expect(screen.queryByTestId('page-curtain')).toBeNull() // gone once it has played
    expect(screen.getByText('page').parentElement!.className).toBe('')
  })

  it('on a phone the farming panel plays as before, and the bottom tabs start with Home', async () => {
    screenIs(false)
    render(shell(await getConfig(), '/'))
    expect(screen.getByTestId('farm-transition')).toBeTruthy()
    expect(screen.queryByTestId('page-curtain')).toBeNull()
    // "How it works" is for the laptop.
    const tabs = screen.getAllByRole('navigation', { name: 'Main' }).at(-1)!
    expect([...tabs.querySelectorAll('a')].map((a) => a.textContent)).toEqual(['Home', 'Tonight', 'Past days'])
  })

  it('a link inside the app never makes a laptop page phone-shaped: only a capture asked for by name does', async () => {
    screenIs(true)
    const cfg = await getConfig()
    // "Replay a real cold night" opens the morning first (?view=morning). On a laptop that is still a laptop page.
    const first = render(shell(cfg, '/night/2026-01-10?view=morning'))
    expect(screen.queryByTestId('farm-transition')).toBeNull()
    const bar = screen.getAllByRole('navigation', { name: 'Main' })[0]
    expect([...bar.querySelectorAll('a')].find((a) => a.textContent === 'Past days')!.className).toContain('bg-mustard') // an evening belongs to Past days
    first.unmount()
    // The film's capture address keeps the phone shape and the phone's panel.
    render(shell(cfg, '/night/2026-01-10?view=evening&frame=phone'))
    expect(screen.getByTestId('farm-transition')).toBeTruthy()
  })
})
