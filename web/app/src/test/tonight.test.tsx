import { fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import configSample from '@contracts/config.response.json'
import liveSample from '@contracts/live.response.json'
import { getLive, getTonight } from '../api'
import { ConfigProvider } from '../lib/config'
import { TonightPage } from '../pages/TonightPage'
import type { Config, Live, Tonight } from '../types'
import { clone, contractTonight } from './fixtures'

vi.mock('../api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../api')>()),
  getTonight: vi.fn(),
  getLive: vi.fn(),
  postFrostReport: vi.fn(async () => ({})),
}))

// A live card for one evening, built from the contract sample (numbers are the sample's, not results).
function card(date: string, opts: { status?: Tonight['status']; checked?: boolean } = {}): Tonight {
  const t = contractTonight()
  t.mode = 'live'
  t.date = date
  t.status = opts.status ?? 'ready'
  t.report = { frostSeen: null }
  if (t.status !== 'ready') {
    t.alert = null
    t.truth = null
    return t
  }
  t.alert!.date = date
  t.alert!.mode = 'live'
  t.truth = opts.checked === false ? null : { ...t.truth!, observedTminC: 3.1, frostRisk: true, sourceLabel: '08:30 weather report (SYNOP)' }
  return t
}

function live(nights: { date: string; issuedAt: string; trigger: string }[]): Live {
  const l = clone<Live>(liveSample)
  const tpl = l.liveNights[0]
  l.liveNights = nights.map((n) => ({ ...tpl, date: n.date, issuedAt: n.issuedAt, trigger: n.trigger }))
  return l
}

function at(iso: string) {
  vi.useFakeTimers({ toFake: ['Date'] })
  vi.setSystemTime(new Date(iso))
}

function renderAt(liveSince: string, hindiFirst = false) {
  const cfg = clone<Config>(configSample)
  cfg.features.hindiFirst = hindiFirst
  cfg.liveSince = liveSince
  return render(
    <ConfigProvider value={cfg}>
      <MemoryRouter>
        <TonightPage />
      </MemoryRouter>
    </ConfigProvider>,
  )
}

const tonightMock = vi.mocked(getTonight)
const liveMock = vi.mocked(getLive)

beforeEach(() => {
  localStorage.clear()
  tonightMock.mockReset()
  liveMock.mockReset()
})
afterEach(() => {
  vi.useRealTimers()
})

describe('Tonight at any hour (fixed clock, mocked API)', () => {
  it('10:00: last night’s card, the morning question and the station reading', async () => {
    at('2026-12-20T10:00:00+05:30')
    tonightMock.mockImplementation(async ({ date }) => card(date ?? '2026-12-19'))
    liveMock.mockResolvedValue(live([{ date: '2026-12-19', issuedAt: '2026-12-19T16:31:00+05:30', trigger: 'schedule' }]))
    renderAt('2026-12-18')
    expect(await screen.findByRole('article', { name: /frost risk$/ })).toBeTruthy()
    expect(screen.getByText('Did frost hit your field?')).toBeTruthy()
    expect(await screen.findByText('Call made Sat 19 Dec, 4:31 PM')).toBeTruthy()
  })

  it('14:00 with last night present: when the call comes, then last night as a whole story', async () => {
    at('2026-12-20T14:00:00+05:30')
    tonightMock.mockImplementation(async ({ date }) => (date === '2026-12-19' ? card('2026-12-19') : card('2026-12-20', { status: 'no_run' })))
    liveMock.mockResolvedValue(live([{ date: '2026-12-19', issuedAt: '2026-12-19T16:31:00+05:30', trigger: 'schedule' }]))
    renderAt('2026-12-18')
    expect(await screen.findByText('Tonight’s call comes at 4:30 PM India time')).toBeTruthy()
    const story = await screen.findByRole('region', { name: 'Last night' })
    expect(story.textContent).toContain('Last night · Sat 19 Dec')
    expect(story.textContent).toContain(`${contractTonight().alert!.chancePct}%`)
    expect(story.textContent).toContain('Station: 3.1')
    expect(story.textContent).toMatch(/Caught: we warned/)
  })

  it('14:00 on the very first day: no last night, the first scheduled call', async () => {
    at('2026-12-18T14:00:00+05:30')
    tonightMock.mockImplementation(async ({ date }) => card(date ?? '2026-12-18', { status: 'no_run' }))
    liveMock.mockResolvedValue(live([]))
    renderAt('2026-12-18')
    expect(await screen.findByText(/First scheduled call: today, 4:30 PM India time/)).toBeTruthy()
    expect(screen.queryByRole('region', { name: 'Last night' })).toBeNull()
  })

  it('morning of the first day with a call started by hand: the card says when it was made', async () => {
    at('2026-12-18T03:00:00+05:30')
    tonightMock.mockImplementation(async ({ date }) => (date === '2026-12-18' ? card('2026-12-18', { checked: false }) : card('2026-12-17', { status: 'no_run' })))
    liveMock.mockResolvedValue(live([{ date: '2026-12-18', issuedAt: '2026-12-18T02:08:00+05:30', trigger: 'manual' }]))
    renderAt('2026-12-18')
    expect(await screen.findByText('First scheduled call: today, 4:30 PM India time')).toBeTruthy()
    expect(await screen.findByText('Call made Fri 18 Dec, 2:08 AM · started by hand')).toBeTruthy()
  })

  it('17:00 with a done run: tonight’s card and when it was made', async () => {
    at('2026-12-20T17:00:00+05:30')
    tonightMock.mockImplementation(async ({ date }) => card(date ?? '2026-12-20', { checked: false }))
    liveMock.mockResolvedValue(live([{ date: '2026-12-20', issuedAt: '2026-12-20T16:31:00+05:30', trigger: 'schedule' }]))
    renderAt('2026-12-18')
    expect(await screen.findByRole('article', { name: /frost risk$/ })).toBeTruthy()
    expect(await screen.findByText('Call made Sun 20 Dec, 4:31 PM')).toBeTruthy()
    expect(screen.queryByText('Did frost hit your field?')).toBeNull()
  })

  it('18:00 with no run: no call tonight, never read as safe', async () => {
    at('2026-12-20T18:00:00+05:30')
    tonightMock.mockImplementation(async ({ date }) => card(date ?? '2026-12-20', { status: 'no_run' }))
    liveMock.mockResolvedValue(live([]))
    renderAt('2026-12-18')
    expect(await screen.findByText('The 4:30 PM run failed.')).toBeTruthy()
    expect(screen.getByText('Do not read this as safe.')).toBeTruthy()
  })

  it('on a laptop the card is the page; "Phone view" puts the farmer’s phone beside it, with the India time in its status bar', async () => {
    at('2026-12-20T17:00:00+05:30')
    vi.stubGlobal('matchMedia', vi.fn((q: string) => ({ matches: q.includes('min-width: 1024px'), media: q, addEventListener() {}, removeEventListener() {} })))
    tonightMock.mockImplementation(async ({ date }) => card(date ?? '2026-12-20', { checked: false }))
    liveMock.mockResolvedValue(live([{ date: '2026-12-20', issuedAt: '2026-12-20T16:31:00+05:30', trigger: 'schedule' }]))
    renderAt('2026-12-18')
    // The card and the "Still running" block are on the page itself, and there is no phone until it is asked for.
    expect(await screen.findByRole('article', { name: /frost risk$/ })).toBeTruthy()
    expect(screen.getByRole('heading', { name: 'Still running' })).toBeTruthy()
    expect(screen.queryByRole('region', { name: 'Phone screen' })).toBeNull()
    const toggle = screen.getByRole('button', { name: 'Phone view' })
    expect(toggle.getAttribute('aria-pressed')).toBe('false')
    fireEvent.click(toggle)
    expect(screen.getByRole('button', { name: 'Hide phone view' }).getAttribute('aria-pressed')).toBe('true')
    // A third of the width, never narrower than the phone itself.
    expect(screen.getByTestId('phone-panel').parentElement!.className).toContain('minmax(360px,30%)')
    const screenRegion = await screen.findByRole('region', { name: 'Phone screen' })
    expect(await within(screenRegion).findByRole('article', { name: /frost risk$/ })).toBeTruthy()
    expect(screenRegion.className).toContain('overflow-y-auto')
    expect(screenRegion.className).toContain('overscroll-contain')
    expect(screen.getByTestId('phone-time').textContent).toBe('5:00')
    vi.unstubAllGlobals()
  })

  it('with Hindi first, a laptop’s page opens in English and the phone beside it in Hindi; each keeps its own switch', async () => {
    at('2026-12-20T17:00:00+05:30')
    vi.stubGlobal('matchMedia', vi.fn((q: string) => ({ matches: q.includes('min-width: 1024px'), media: q, addEventListener() {}, removeEventListener() {} })))
    tonightMock.mockImplementation(async ({ date }) => card(date ?? '2026-12-20', { checked: false }))
    liveMock.mockResolvedValue(live([{ date: '2026-12-20', issuedAt: '2026-12-20T16:31:00+05:30', trigger: 'schedule' }]))
    renderAt('2026-12-18', true)
    await screen.findByRole('article', { name: /frost risk$/ })
    // Which language a card is in shows on its own switch.
    const pressed = (root: HTMLElement) => within(root).getAllByRole('button', { pressed: true }).map((x) => x.textContent)
    const page = screen.getByRole('group', { name: /language|भाषा/i }).parentElement!
    expect(pressed(page)).toEqual(['English'])
    fireEvent.click(screen.getByRole('button', { name: 'Phone view' }))
    const phone = await screen.findByRole('region', { name: 'Phone screen' })
    expect(pressed(phone)).toEqual(['हिन्दी'])
    expect(pressed(page)).toEqual(['English'])
    // Switching the phone to English leaves the page's own choice alone.
    fireEvent.click(within(phone).getByRole('button', { name: 'English' }))
    expect(pressed(phone)).toEqual(['English'])
    expect(localStorage.getItem('frostAlert.lang')).toBe('en')
    expect(localStorage.getItem('frostAlert.lang.laptop')).toBeNull()
    // And the page's switch is kept under its own name.
    fireEvent.click(within(page).getByRole('button', { name: 'हिन्दी' }))
    expect(pressed(page)).toEqual(['हिन्दी'])
    expect(localStorage.getItem('frostAlert.lang.laptop')).toBe('hi')
    expect(localStorage.getItem('frostAlert.lang')).toBe('en')
    vi.unstubAllGlobals()
  })
})
