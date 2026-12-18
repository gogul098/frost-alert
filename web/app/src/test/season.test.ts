import { describe, expect, it } from 'vitest'
import { buildCells, countCells, markFor, missingNights, outcomeFor } from '../lib/season'
import { contractSeason, modelSeasons } from './fixtures'

describe('outcome -> mark', () => {
  it('draws hits solid, misses ringed, false alarms hollow, quiet nights pale', () => {
    expect(markFor('hit')).toBe('solid')
    expect(markFor('miss')).toBe('ring')
    expect(markFor('falseAlarm')).toBe('hollow')
    expect(markFor('quiet')).toBe('quiet')
    expect(markFor(null)).toBe('nodata')
  })

  it('counts amber and red as alerts', () => {
    expect(outcomeFor('red', true)).toBe('hit')
    expect(outcomeFor('amber', true)).toBe('hit')
    expect(outcomeFor('amber', false)).toBe('falseAlarm')
    expect(outcomeFor('green', true)).toBe('miss')
    expect(outcomeFor('green', false)).toBe('quiet')
  })
})

describe('counters', () => {
  it('count the contract sample', () => {
    const cells = buildCells(contractSeason().nights)
    const c = countCells(cells)
    expect(c).toMatchObject({ evenings: 5, frostMornings: 2, hits: 1, misses: 1, falseAlarms: 1, quiet: 2, alerts: 2 })
  })

  it('run evening by evening while the strip plays', () => {
    const cells = buildCells(contractSeason().nights)
    expect(countCells(cells, 0).evenings).toBe(0)
    expect(countCells(cells, 3)).toMatchObject({ evenings: 3, misses: 1, hits: 0, falseAlarms: 0 })
  })

  it('equal the fit script summary for every real town and winter', () => {
    const seasons = modelSeasons()
    expect(seasons.length).toBeGreaterThanOrEqual(24)
    for (const s of seasons) {
      const c = countCells(buildCells(s.nights))
      const sum = s.summary.amberOrRed
      expect({ town: s.town, winter: s.winter, hits: c.hits, misses: c.misses, falseAlarms: c.falseAlarms, events: c.frostMornings }).toEqual({
        town: s.town,
        winter: s.winter,
        hits: sum.hits,
        misses: sum.misses,
        falseAlarms: sum.falseAlarms,
        events: sum.events,
      })
      expect(c.evenings).toBe(s.summary.nights)
    }
  })
})

describe('layout from the real rows', () => {
  it('never pads missing nights and says how many are missing', () => {
    const s = modelSeasons().find((x) => x.winter === '2023-24')!
    const cells = buildCells(s.nights)
    expect(cells.length).toBe(s.nights.length)
    expect(cells.every((c) => c.night)).toBe(true)
    expect(missingNights(s.winter, s.nights)).toBe(91 - s.nights.length)
  })

  it('keeps date order', () => {
    const nights = [...contractSeason().nights].reverse()
    const cells = buildCells(nights)
    expect(cells.map((c) => c.date)).toEqual([...cells.map((c) => c.date)].sort())
  })

  it('uses the corrected call and outcome for the morning-reports switch', () => {
    const s = contractSeason()
    s.nights[3] = { ...s.nights[3], bandCorrectedYesNoReports: 'green', frostProbCorrectedYesNoReports: 0.12, chancePctCorrectedYesNoReports: 12, outcomeCorrectedYesNoReports: 'quiet' }
    const cells = buildCells(s.nights, true)
    expect(cells[3]).toMatchObject({ band: 'green', chancePct: 12, outcome: 'quiet' })
    expect(buildCells(s.nights, false)[3]).toMatchObject({ band: 'amber', outcome: 'falseAlarm' })
  })
})
