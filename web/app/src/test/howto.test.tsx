import { act, fireEvent, render, screen, within } from '@testing-library/react'
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import wallSample from '@contracts/wall.response.json'
import { wallFrom } from '../../scripts/dev-data.mjs'
import { clearCache, getConfig } from '../api'
import { HowToRead, WorkedExample, wallOutcomeCounts, wallScope } from '../components/HowToRead'
import { WallLegend } from '../components/Wall'
import { WinterStrip } from '../components/WinterStrip'
import { BAND } from '../lib/bands'
import { ConfigProvider } from '../lib/config'
import { fmtDate } from '../lib/dates'
import { OUTCOME_LABEL, buildCells, countCells, describeCell, exampleCells } from '../lib/season'
import type { Wall } from '../lib/wall'
import { resetMock } from '../mock'
import { ScorePage } from '../pages/ScorePage'
import { clone, contractSeason, modelSeasons } from './fixtures'

const MODEL = join(__dirname, '../../../../services/forecast/model')
const readJson = (f: string) => JSON.parse(readFileSync(join(MODEL, f), 'utf8'))
const modelWall = (): Wall => wallFrom(readJson('season_index.json'), readJson) as Wall

const word = (b: keyof typeof BAND) => BAND[b].word
const day = (d: string) => fmtDate(d, { year: true })

/** The four counts shown in a 2 × 2, by outcome. */
function shown(root: HTMLElement): Record<string, string> {
  const out: Record<string, string> = {}
  for (const td of root.querySelectorAll('td[data-outcome]')) out[td.getAttribute('data-outcome')!] = td.querySelector('[data-count]')!.textContent!
  return out
}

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

describe('the 2 × 2 counts come from the data', () => {
  it('on the real wall: the four cells add up to every evening, and quiet nights are the pale bars', () => {
    const w = modelWall()
    const c = wallOutcomeCounts(w)
    expect(c).toMatchObject({ caught: w.totals.caught, missed: w.totals.missed, falseAlarms: w.totals.falseAlarms })
    const pale = w.strips.reduce((n, s) => n + [...s.codes].filter((ch) => ch === 'g').length, 0)
    expect(c.quiet).toBe(pale)
    expect(c.caught + c.missed + c.falseAlarms + c.quiet).toBe(w.totals.nights)
    expect(wallScope(w)).toBe(`all ${new Set(w.strips.map((s) => s.town)).size} towns and ${new Set(w.strips.map((s) => s.winter)).size} winters`)
  })

  it('puts each outcome in its row and column, with the row and column read out by a screen reader', () => {
    const w = clone<Wall>(wallSample)
    render(<HowToRead counts={wallOutcomeCounts(w)} thresholdC={w.thresholdC} marks="wall" scope={wallScope(w)} />)
    const table = screen.getByRole('table')
    const [head, warned, green] = within(table).getAllByRole('row')
    expect(head.textContent).toContain(`Station at ${w.thresholdC}\u00a0°C or below next morning`)
    expect(head.textContent).toContain(`Station above ${w.thresholdC}\u00a0°C`)
    expect(within(warned).getByRole('rowheader').textContent).toBe('We warned (amber or red)')
    expect(within(green).getByRole('rowheader').textContent).toBe('We said nothing to do (green)')
    expect([...warned.querySelectorAll('td')].map((td) => td.getAttribute('data-outcome'))).toEqual(['hit', 'falseAlarm'])
    expect([...green.querySelectorAll('td')].map((td) => td.getAttribute('data-outcome'))).toEqual(['miss', 'quiet'])
    // The limit is said plainly in the full block.
    expect(screen.getByText(/These counts compare our evening call with the station’s thermometer\. They do not say whether frost formed on any field\./)).toBeTruthy()
  })

  it('on #/score the top 2 × 2 holds the wall’s own counts once, and on the "One winter" tab the strip 2 × 2 equals the strip tiles', async () => {
    const cfg = await getConfig()
    const page = (path: string) =>
      render(
        <ConfigProvider value={cfg}>
          <MemoryRouter initialEntries={[path]}>
            <ScorePage />
          </MemoryRouter>
        </ConfigProvider>,
      )
    const first = page('/score')
    let container = first.container
    await screen.findByRole('button', { name: 'Show the worst winter' })
    const top = container.querySelector<HTMLElement>('[data-howto="full"]')!
    const w = clone<Wall>(wallSample)
    const n = (x: number) => x.toLocaleString('en-IN')
    expect(shown(top)).toEqual({
      hit: n(w.totals.caught),
      miss: n(w.totals.missed),
      falseAlarm: n(w.totals.falseAlarms),
      quiet: n(w.totals.nights - w.totals.caught - w.totals.missed - w.totals.falseAlarms),
    })
    // The four counts are not repeated as tiles on this tab; one line adds the two totals the 2 × 2 lacks.
    expect(container.querySelector('dl')).toBeNull()
    const line = screen.getByTestId('wall-line')
    expect(line.textContent).toContain(`${n(w.totals.nights)} evenings, ${n(w.totals.coldNights)} of them cold nights.`)
    expect(line.textContent).toContain(`a frost risk of ${Math.round(w.amberLine * 100)}% or more`)
    // The block sits above the line and the wall.
    expect(top.compareDocumentPosition(line) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()

    first.unmount()
    container = page('/score?tab=winter').container
    const strip = await screen.findByRole('region', { name: 'How to read the squares' })
    const tile = (label: string) => container.querySelector(`[data-counter="${label}"] p`)!.textContent
    const s = shown(strip)
    expect(s.hit).toBe(tile('Caught'))
    expect(s.miss).toBe(tile('Missed'))
    expect(s.falseAlarm).toBe(tile('False alarms'))
    const counts = countCells(buildCells(contractSeason().nights))
    expect(s.quiet).toBe(String(counts.quiet))
  })

  it('in the strip the 2 × 2 follows the tiles while the winter plays', () => {
    vi.useFakeTimers()
    const season = modelSeasons().find((x) => x.town === 'hisar' && x.winter === '2022-23')!
    const { container } = render(<WinterStrip cells={buildCells(season.nights)} onOpen={() => {}} placeLabel="Hisar" thresholdC={season.thresholdC} />)
    fireEvent.click(screen.getByRole('button', { name: /Play the winter/ }))
    act(() => {
      vi.advanceTimersByTime(1500)
    })
    const key = screen.getByRole('region', { name: 'How to read the squares' })
    const tile = (label: string) => container.querySelector(`[data-counter="${label}"] p`)!.textContent
    expect(shown(key).hit).toBe(tile('Caught'))
    expect(shown(key).falseAlarm).toBe(tile('False alarms'))
    act(() => {
      vi.advanceTimersByTime(20_000)
    })
    const sum = season.summary.amberOrRed
    expect(shown(key)).toMatchObject({ hit: String(sum.hits), miss: String(sum.misses), falseAlarm: String(sum.falseAlarms) })
    expect(shown(key).hit).toBe(tile('Caught'))
    vi.useRealTimers()
  })
})

describe('the tiles and the legend explain themselves', () => {
  it('each strip tile has a one-line caption', () => {
    const s = contractSeason()
    const { container } = render(<WinterStrip cells={buildCells(s.nights)} onOpen={() => {}} placeLabel="Hisar" thresholdC={s.thresholdC} />)
    const caption = (label: string) => container.querySelectorAll(`[data-counter="${label}"] p`)[2].textContent
    expect(caption('Cold mornings')).toBe(`station at ${s.thresholdC}\u00a0°C or below`)
    expect(caption('Caught')).toBe('we had warned')
    expect(caption('Missed')).toBe('we had said nothing to do')
    expect(caption('False alarms')).toBe('we warned, it stayed milder')
  })

  it('the wall legend names every mark, the quiet row and the gaps included', () => {
    const { container } = render(<WallLegend />)
    const text = container.textContent
    for (const part of ['caught: solid', 'missed: dark tick', 'false alarm: hollow', 'quiet night: pale row', 'gap: no forecast archived']) expect(text).toContain(part)
  })
})

describe('the sentence for each evening', () => {
  it('always ends with the outcome word, on every real evening', () => {
    for (const s of modelSeasons()) {
      for (const c of buildCells(s.nights)) {
        const text = describeCell(c, word, day)
        expect(text.endsWith(` ${OUTCOME_LABEL[c.outcome!]}.`)).toBe(true)
        expect(text).toContain('Next morning')
      }
    }
    const blank = { date: '2023-01-03', night: null, band: null, chancePct: null, outcome: null }
    expect(describeCell(blank, word, day)).toBe('Tue 3 Jan 2023: no forecast archived for this evening. Not scored.')
  })

  it('keyboard users reach it: focus and the arrow keys put that evening’s sentence under the grid', () => {
    const s = contractSeason()
    const cells = buildCells(s.nights)
    const { container } = render(<WinterStrip cells={cells} onOpen={() => {}} placeLabel="Hisar" thresholdC={s.thresholdC} />)
    const caption = () => container.querySelector('[data-caption]')!.textContent
    const squares = screen.getAllByRole('gridcell')
    expect(squares.filter((b) => b.getAttribute('tabindex') === '0')).toHaveLength(1)
    act(() => squares[0].focus())
    expect(caption()).toBe(describeCell(cells[0], word, day))
    fireEvent.keyDown(squares[0], { key: 'End' })
    expect(document.activeElement).toBe(squares[cells.length - 1])
    expect(caption()).toBe(describeCell(cells[cells.length - 1], word, day))
    expect(caption()).toMatch(/Caught\.$/)
    // Moving the mouse out of the grid keeps the sentence for the square that has focus.
    fireEvent.mouseLeave(screen.getByRole('grid'))
    expect(caption()).toBe(describeCell(cells[cells.length - 1], word, day))
    expect(squares[cells.length - 1].getAttribute('aria-label')).toBe(caption())
  })
})

describe('the worked example', () => {
  it('shows the first caught and the first missed evening of the strip, in the app’s own words', () => {
    const s = contractSeason()
    const cells = buildCells(s.nights)
    render(<WorkedExample cells={cells} thresholdC={s.thresholdC} />)
    const items = screen.getAllByRole('listitem')
    expect(items).toHaveLength(2)
    const hit = cells.find((c) => c.outcome === 'hit')!
    const miss = cells.find((c) => c.outcome === 'miss')!
    const sentence = (li: HTMLElement) => li.querySelector('[data-sentence]')!.textContent
    expect(sentence(items[0])).toBe(describeCell(hit, word, day))
    expect(sentence(items[1])).toBe(describeCell(miss, word, day))
    expect(sentence(items[0])).toBe(
      `${day(hit.date)}: we said ${hit.chancePct}%, ${BAND[hit.band!].word.toLowerCase()}. Next morning the station read ${hit.night!.observedTminC!.toFixed(1)}\u00a0°C. Caught.`,
    )
    expect(sentence(items[1])).toMatch(/ Missed\.$/)
    expect(items[0].textContent).toContain('so it counts as caught')
    expect(items[1].textContent).toContain('so it counts as missed')
    expect(screen.getByText('Two evenings from this winter, in words')).toBeTruthy()
  })

  it('shows only what exists: no missed night, one example; neither, nothing', () => {
    const s = contractSeason()
    const onlyCaught = buildCells(s.nights).filter((c) => c.outcome !== 'miss')
    expect(exampleCells(onlyCaught).map((c) => c.outcome)).toEqual(['hit'])
    const { container, unmount } = render(<WorkedExample cells={onlyCaught} thresholdC={s.thresholdC} />)
    expect(screen.getAllByRole('listitem')).toHaveLength(1)
    expect(screen.getByText('One evening from this winter, in words')).toBeTruthy()
    expect(container.textContent).not.toContain('Missed.')
    unmount()
    const quiet = buildCells(s.nights).filter((c) => c.outcome === 'quiet' || c.outcome === 'falseAlarm')
    const r = render(<WorkedExample cells={quiet} thresholdC={s.thresholdC} />)
    expect(r.container.innerHTML).toBe('')
  })

  it('picks real evenings on every real strip', () => {
    for (const s of modelSeasons()) {
      const cells = buildCells(s.nights)
      const ex = exampleCells(cells)
      const sum = s.summary.amberOrRed
      expect(ex.map((c) => c.outcome)).toEqual([...(sum.hits ? ['hit'] : []), ...(sum.misses ? ['miss'] : [])])
      for (const c of ex) expect(c.night!.observedTminC).not.toBeNull()
    }
  })
})
