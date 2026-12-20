import { fireEvent, render, screen } from '@testing-library/react'
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import wallSample from '@contracts/wall.response.json'
import { wallFrom } from '../../scripts/dev-data.mjs'
import { WallSvg, WallTotals, cellBox, computeWallLayout } from '../components/Wall'
import { countCodes, decode, groupWall, offsetOf, wallSpan, type Wall } from '../lib/wall'
import { clone } from './fixtures'

const MODEL = join(__dirname, '../../../../services/forecast/model')
const readJson = (f: string) => JSON.parse(readFileSync(join(MODEL, f), 'utf8'))

/** The wall built from the model's own files, the way the export script builds it. */
const modelWall = (): Wall => wallFrom(readJson('season_index.json'), readJson) as Wall

describe('wall codes', () => {
  it('decodes every code to a band and an outcome', () => {
    expect(decode('R')).toMatchObject({ band: 'red', outcome: 'hit' })
    expect(decode('r')).toMatchObject({ band: 'red', outcome: 'falseAlarm' })
    expect(decode('A')).toMatchObject({ band: 'amber', outcome: 'hit' })
    expect(decode('a')).toMatchObject({ band: 'amber', outcome: 'falseAlarm' })
    expect(decode('G')).toMatchObject({ band: 'green', outcome: 'miss' })
    expect(decode('g')).toMatchObject({ band: 'green', outcome: 'quiet' })
    expect(decode('-')).toMatchObject({ band: null, outcome: null })
  })

  it('on the real model data, every strip and the totals match the codes', () => {
    const w = modelWall()
    expect(w.strips.length).toBe(w.totals.townWinters)
    let caught = 0
    let cold = 0
    let evenings = 0
    let falseAlarms = 0
    for (const s of w.strips) {
      const c = countCodes(s.codes)
      expect(c.caught).toBe(s.caught)
      expect(c.missed).toBe(s.missed)
      expect(c.falseAlarms).toBe(s.falseAlarms)
      caught += c.caught
      cold += c.coldNights
      evenings += c.evenings
      falseAlarms += c.falseAlarms
    }
    expect(caught).toBe(w.totals.caught)
    expect(cold).toBe(w.totals.coldNights)
    expect(evenings).toBe(w.totals.nights)
    expect(falseAlarms).toBe(w.totals.falseAlarms)
  })

  it('"worst first" moves the worst winter to the top and keeps the rest in order', () => {
    const w = modelWall()
    const plain = groupWall(w, false).map((g) => g.winter)
    const worst = groupWall(w, true).map((g) => g.winter)
    expect(plain).toEqual([...plain].sort())
    expect(worst[0]).toBe(w.worstWinter)
    expect(worst.slice(1)).toEqual(plain.filter((x) => x !== w.worstWinter))
  })
})

describe('wall layout', () => {
  it('fits a 360 px phone: nothing drawn past the right edge', () => {
    const w = modelWall()
    const width = 360 - 2 * 16 - 2 * 12
    const L = computeWallLayout(w, { width })
    for (const g of L.groups)
      for (const r of g.rows) {
        expect(r.barsX + (r.offset + r.strip.codes.length) * L.cellW).toBeLessThanOrEqual(width + 0.001)
      }
    expect(wallSpan(w)).toBe(L.span)
  })

  it('with one column, each winter takes the full width, one below the other, latest first', () => {
    const w = modelWall()
    const L = computeWallLayout(w, { width: 1100, wide: true, cols: 1, newestFirst: true })
    const winters = L.groups.map((g) => g.group.winter)
    expect(winters).toEqual([...winters].sort().reverse())
    L.groups.forEach((g, i) => {
      expect(g.x).toBe(0)
      expect(g.w).toBe(1100)
      if (i > 0) expect(g.y).toBeGreaterThanOrEqual(L.groups[i - 1].y + L.groups[i - 1].h)
    })
    // The film's wall keeps two winters side by side, in date order.
    const two = computeWallLayout(w, { width: 1100, wide: true })
    expect(new Set(two.groups.map((g) => g.x)).size).toBe(2)
    expect(two.groups.map((g) => g.group.winter)).toEqual([...winters].sort())
  })

  it('finds the box of one evening for the pull-back zoom', () => {
    const w = clone<Wall>(wallSample)
    const L = computeWallLayout(w, { width: 1200, wide: true })
    const s = w.strips[0]
    const box = cellBox(L, s.town, s.winter, s.firstDate!)
    expect(box).not.toBeNull()
    expect(box!.w).toBeCloseTo(L.cellW)
    expect(offsetOf(s)).toBe(0)
  })

  it('shows the totals from the file and opens a row on Enter', () => {
    const w = modelWall()
    const picked: string[] = []
    const L = computeWallLayout(w, { width: 340 })
    const { container } = render(
      <MemoryRouter>
        <WallTotals wall={w} />
        <WallSvg wall={w} layout={L} title="The wall" onPick={(t, wi) => picked.push(`${t}_${wi}`)} />
      </MemoryRouter>,
    )
    const shown = [...container.querySelectorAll('dd')].map((d) => d.textContent)
    const t = w.totals
    expect(shown).toEqual([t.nights, t.coldNights, t.caught, t.missed, t.falseAlarms].map((v) => v.toLocaleString('en-IN')))
    const first = groupWall(w, false)[0].strips[0]
    const row = screen.getByRole('button', { name: new RegExp(`^${first.name}, winter ${first.winter}`) })
    fireEvent.keyDown(row, { key: 'Enter' })
    expect(picked).toEqual([`${first.town}_${first.winter}`])
  })
})
