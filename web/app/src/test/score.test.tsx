import { fireEvent, render, screen } from '@testing-library/react'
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
        <MemoryRouter initialEntries={['/score?tab=accuracy']}>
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
    // Each test is named where its counts appear (the wall names it again on its own tab).
    expect(screen.getAllByText('Test: unseen town and unseen winter').length).toBeGreaterThan(0)
  })

  it('is four tabs, not one long page: one tab’s sections at a time, and old section links land on the right tab', async () => {
    const cfg = await getConfig()
    const open = (path: string) =>
      render(
        <ConfigProvider value={cfg}>
          <MemoryRouter initialEntries={[path]}>
            <ScorePage />
          </MemoryRouter>
        </ConfigProvider>,
      )
    // A tab reads as its number and its label; the number is decoration, so compare the label.
    const label = (t: HTMLElement) => t.textContent!.replace(/^\d/, '')
    const selected = () => label(screen.getByRole('tab', { selected: true }))
    const first = open('/score')
    expect(screen.getAllByRole('tab').map(label)).toEqual(['All winters', 'One winter', 'This winter', 'How accurate'])
    expect(screen.getAllByRole('tab').map((t) => t.textContent![0])).toEqual(['1', '2', '3', '4'])
    expect(selected()).toBe('All winters')
    await screen.findByRole('button', { name: 'Show the worst winter' })
    // Sections of the other tabs are not on the page.
    expect(screen.queryByText('One winter, evening by evening')).toBeNull()
    expect(screen.queryByText('How the score is made')).toBeNull()
    fireEvent.click(screen.getByRole('tab', { name: 'One winter' }))
    expect(selected()).toBe('One winter')
    expect(screen.getByText('One winter, evening by evening')).toBeTruthy()
    expect(screen.queryByRole('button', { name: 'Show the worst winter' })).toBeNull()
    fireEvent.click(screen.getByRole('tab', { name: 'How accurate' }))
    expect(screen.getByText('How the score is made')).toBeTruthy()
    // Each tab ends with the way on to the next, and the last leads back to the first.
    expect(screen.getByTestId('next-tab').textContent).toBe('Back to the start: All winters')
    fireEvent.click(screen.getByTestId('next-tab'))
    expect(selected()).toBe('All winters')
    expect(screen.getByTestId('next-tab').textContent).toBe('Next: One winter')
    fireEvent.click(screen.getByTestId('next-tab'))
    expect(selected()).toBe('One winter')
    first.unmount()
    // A link written for the long page still opens the part it named.
    const byLink: [string, string][] = [
      ['/score?section=reports', 'This winter'],
      ['/score?section=so-far', 'This winter'],
      ['/score?section=strip', 'One winter'],
      ['/score?town=hisar&winter=2022-23', 'One winter'],
      ['/score?tab=nonsense', 'All winters'],
    ]
    for (const [path, tab] of byLink) {
      const r = open(path)
      expect(selected(), path).toBe(tab)
      r.unmount()
    }
  })

  it('on a laptop (≥ 1024 px) the wall is the wide drawing, one winter per row with the latest on top', async () => {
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
    const heads = [...svg!.querySelectorAll('text')].map((t) => t.textContent ?? '').filter((t) => /^Winter \d{4}/.test(t))
    expect(heads.length).toBeGreaterThan(0)
    expect(heads).toEqual([...heads].sort().reverse())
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
