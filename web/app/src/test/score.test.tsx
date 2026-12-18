import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import accuracy from '@model/accuracy.json'
import decemberSample from '@contracts/december.response.json'
import { clearCache, getConfig } from '../api'
import { ConfigProvider } from '../lib/config'
import { resetMock } from '../mock'
import { ScorePage } from '../pages/ScorePage'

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

describe('score page cards read their figures from the files', () => {
  it('truth card (U11) and self-correction card (U8)', async () => {
    const cfg = await getConfig()
    render(
      <ConfigProvider value={{ ...cfg, features: { ...cfg.features, learn: false } }}>
        <MemoryRouter initialEntries={['/score']}>
          <ScorePage />
        </MemoryRouter>
      </ConfigProvider>,
    )
    const truth = await screen.findByRole('region', { name: 'We retrained on the official reading' })
    const c = accuracy.truthCheck.synopComparison
    expect(truth.textContent).toContain(`on ${c.coldBySynopNotMeteostat} nights the official 08:30 station report was cold`)
    expect(truth.textContent).toContain(`and on ${c.coldByMeteostatNotSynop} the other way`)

    const sc = (await screen.findByText('We built self-correction and tested it')).closest('section')!
    const d = decemberSample.summary
    expect(sc.textContent).toContain(`${d.caughtBase} of ${d.coldNights}`)
    expect(sc.textContent).toContain(accuracy.loopWeightSelection.base.brier.toFixed(4))
    expect(sc.textContent).toContain('so it is switched off. A rule written before the test decided this.')
    // The amber-line note finishes with the written rule's decision, from the file.
    const dec = accuracy.bandLineEvidence.decision
    const rules = (await screen.findByText('Against a simple rule, and where to draw the amber line')).closest('section')!
    expect(rules.textContent).toContain(`so the line is ${Math.round(dec.ruleChooses * 100)}%`)
    expect(rules.textContent).toContain('on today’s forecast source, the one used live')
    expect(rules.textContent).toContain('came from a different forecast model')
    // Each test is named where its counts appear.
    expect(screen.getAllByText('Test: unseen town and unseen winter').length).toBeGreaterThan(1)
  })

  it('on a laptop (≥ 1024 px) the wall renders in the wide 2 × 2 layout, with the worst-winter button', async () => {
    vi.stubGlobal(
      'matchMedia',
      vi.fn((q: string) => ({ matches: q.includes('min-width: 1024px'), media: q, addEventListener() {}, removeEventListener() {} })),
    )
    const cfg = await getConfig()
    const { container } = render(
      <ConfigProvider value={cfg}>
        <MemoryRouter initialEntries={['/score']}>
          <ScorePage />
        </MemoryRouter>
      </ConfigProvider>,
    )
    await screen.findByRole('button', { name: 'Show the worst winter' })
    const svg = container.querySelector('svg[data-layout]')
    expect(svg?.getAttribute('data-layout')).toBe('wide')
  })

  it('on a phone the wall keeps the single-column layout', async () => {
    vi.stubGlobal('matchMedia', vi.fn((q: string) => ({ matches: false, media: q, addEventListener() {}, removeEventListener() {} })))
    const cfg = await getConfig()
    const { container } = render(
      <ConfigProvider value={cfg}>
        <MemoryRouter initialEntries={['/score']}>
          <ScorePage />
        </MemoryRouter>
      </ConfigProvider>,
    )
    await screen.findByRole('button', { name: 'Show the worst winter' })
    expect(container.querySelector('svg[data-layout]')?.getAttribute('data-layout')).toBe('phone')
  })
})
