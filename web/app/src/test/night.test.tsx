import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { clearCache, getConfig } from '../api'
import { ConfigProvider } from '../lib/config'
import { fmtLongDate } from '../lib/dates'
import { RUN_MS, resetMock } from '../mock'
import { NightPage } from '../pages/NightPage'

beforeEach(() => {
  vi.stubEnv('VITE_API_MODE', 'mock')
  vi.stubGlobal('fetch', vi.fn(() => Promise.reject(new TypeError('no static files in tests'))))
  resetMock()
  clearCache()
})
afterEach(() => {
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe('an evening, run through the pipeline (mock mode)', () => {
  it('shows the card, runs the evening, follows progress and shows the fresh card', async () => {
    const cfg = await getConfig()
    render(
      <ConfigProvider value={cfg}>
        <MemoryRouter initialEntries={[`/night/${cfg.demo.heroDate}?crop=potato`]}>
          <Routes>
            <Route path="/night/:date" element={<NightPage />} />
          </Routes>
        </MemoryRouter>
      </ConfigProvider>,
    )
    expect(await screen.findByText(new RegExp(`Replay · real forecast of ${fmtLongDate(cfg.demo.heroDate)}`))).toBeTruthy()
    expect(await screen.findByText(/^Move your next potato watering to this evening/)).toBeTruthy()

    const real = Date.now()
    fireEvent.click(screen.getByRole('button', { name: 'Run this evening' }))
    expect(await screen.findByText('frost-nightly')).toBeTruthy()
    expect(screen.getByText('LoadAreas')).toBeTruthy()

    vi.spyOn(Date, 'now').mockReturnValue(real + RUN_MS + 1000)
    await waitFor(() => expect(screen.getByText(/Fresh from run/)).toBeTruthy(), { timeout: 8000 })
    expect(screen.getByRole('button', { name: 'Run it again' })).toBeTruthy()
  }, 15_000)
})
