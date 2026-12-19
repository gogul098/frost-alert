import { render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { clearCache, getConfig } from '../api'
import { TonightView } from '../components/TonightCard'
import { isFallback, obsC } from '../lib/bands'
import { ConfigProvider } from '../lib/config'
import { getFarmerId, getVolunteerCode } from '../lib/storage'
import { resetMock } from '../mock'
import { GoPage, goRequest } from '../pages/GoPage'
import { NightPage } from '../pages/NightPage'
import { contractTonight } from './fixtures'

beforeEach(() => {
  vi.stubEnv('VITE_API_MODE', 'mock')
  vi.stubGlobal('fetch', vi.fn(() => Promise.reject(new TypeError('no static files in tests'))))
  resetMock()
  clearCache()
  localStorage.clear()
})
afterEach(() => {
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
})

describe('the hero morning view (?view=morning)', () => {
  it('shows the station reading and the evening-before chance first, from the card', async () => {
    const cfg = await getConfig()
    const card = contractTonight()
    render(
      <ConfigProvider value={cfg}>
        <MemoryRouter initialEntries={[`/night/${cfg.demo.heroDate}?town=${cfg.season.town}&winter=${cfg.season.winter}&crop=potato&view=morning`]}>
          <Routes>
            <Route path="/night/:date" element={<NightPage />} />
          </Routes>
        </MemoryRouter>
      </ConfigProvider>,
    )
    const morning = await screen.findByRole('region', { name: 'Next morning' })
    await waitFor(() =>
      expect(morning.textContent).toContain(`Night minimum${obsC(card.truth!.observedTminC, isFallback(card.truth!.sourceLabel ?? card.truth!.source))}`),
    )
    expect(morning.textContent).toContain(`The evening before: ${card.alert!.chancePct}%`)
    // The morning block comes before the card.
    const article = screen.getAllByRole('article')[0]
    expect(morning.compareDocumentPosition(article) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
  })
})

describe('the no-sign-up link (#/go)', () => {
  it('reads the link and refuses one without a place', () => {
    const ok = goRequest(new URLSearchParams('town=amritsar&crop=potato&sown=2025-11-01&low=1&lat=31.63&lon=74.87&v=abc'))
    expect(ok).toMatchObject({ crop: 'potato', sowingDate: '2025-11-01', lowLying: true, lat: 31.63, lon: 74.87, village: 'Amritsar' })
    expect(goRequest(new URLSearchParams('crop=potato&sown=2025-11-01'))).toBeNull()
  })

  it('signs the phone up once, keeps the volunteer code and opens Tonight', async () => {
    const cfg = await getConfig()
    render(
      <ConfigProvider value={cfg}>
        <MemoryRouter initialEntries={['/go?town=amritsar&crop=potato&sown=2025-11-01&low=0&lat=31.63&lon=74.87&v=vol-7']}>
          <Routes>
            <Route path="/go" element={<GoPage />} />
            <Route path="/tonight" element={<p>TONIGHT</p>} />
          </Routes>
        </MemoryRouter>
      </ConfigProvider>,
    )
    expect(await screen.findByText('TONIGHT')).toBeTruthy()
    expect(getFarmerId()).toMatch(/^f_/)
    expect(getVolunteerCode()).toBe('vol-7')
  })
})

describe('a judge on a quiet or broken night', () => {
  it('a failed run never reads as safe', () => {
    const t = { ...contractTonight(), status: 'failed' as const, alert: null }
    render(<TonightView data={t} />)
    expect(screen.getByText('The 4:30 PM run failed.')).toBeTruthy()
    expect(screen.getByText('Do not read this as safe.')).toBeTruthy()
  })

  it('archived cards have no share button', () => {
    const t = contractTonight()
    render(<TonightView data={t} />)
    expect(screen.queryByRole('button', { name: /Share to WhatsApp/ })).toBeNull()
  })
})
