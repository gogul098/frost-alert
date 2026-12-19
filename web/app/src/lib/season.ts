import type { Band, Outcome, SeasonNight } from '../types'
import { isFallback, obsC } from './bands'
import { datesBetween, winterRange } from './dates'

/** How each outcome is drawn in the strip (docs/design-system.md). */
export type Mark = 'solid' | 'ring' | 'hollow' | 'quiet' | 'nodata'

export function markFor(outcome: Outcome | null | undefined): Mark {
  switch (outcome) {
    case 'hit':
      return 'solid'
    case 'miss':
      return 'ring'
    case 'falseAlarm':
      return 'hollow'
    case 'quiet':
      return 'quiet'
    default:
      return 'nodata'
  }
}

/** Amber or red counts as an alert; a cold morning is station air at 4 °C or below. */
export function outcomeFor(band: Band, frostObserved: boolean): Outcome {
  const alert = band === 'amber' || band === 'red'
  if (alert) return frostObserved ? 'hit' : 'falseAlarm'
  return frostObserved ? 'miss' : 'quiet'
}

export const OUTCOME_LABEL: Record<Outcome, string> = {
  hit: 'Caught',
  miss: 'Missed',
  falseAlarm: 'False alarm',
  quiet: 'Quiet night',
}

export interface Cell {
  date: string
  night: SeasonNight | null
  band: Band | null
  chancePct: number | null
  outcome: Outcome | null
}

/**
 * One cell per evening that has a row, in date order. Missing evenings are not padded in (the strip is laid out
 * from the real row count); `missingNights` says how many the archive lacks.
 * `corrected` uses the fit script's "with morning reports" calls (only shown when config enables it).
 */
export function buildCells(nights: SeasonNight[], corrected = false): Cell[] {
  return [...nights]
    .sort((a, b) => (a.date < b.date ? -1 : a.date > b.date ? 1 : 0))
    .map((n) => {
      if (corrected && n.bandCorrectedYesNoReports && n.frostProbCorrectedYesNoReports != null) {
        const band = n.bandCorrectedYesNoReports
        return {
          date: n.date,
          night: n,
          band,
          chancePct: n.chancePctCorrectedYesNoReports ?? Math.round(n.frostProbCorrectedYesNoReports * 100),
          outcome: n.outcomeCorrectedYesNoReports ?? outcomeFor(band, n.frostObserved),
        }
      }
      return {
        date: n.date,
        night: n,
        band: n.band,
        chancePct: n.chancePct ?? Math.round(n.frostProb * 100),
        outcome: n.outcome ?? outcomeFor(n.band, n.frostObserved),
      }
    })
}

/** Evenings of the winter (1 Dec to the end of Feb) that have no row in the season file. */
export function missingNights(winter: string, nights: SeasonNight[]): number {
  const { start, end } = winterRange(winter)
  const have = new Set(nights.map((n) => n.date))
  return datesBetween(start, end).filter((d) => !have.has(d)).length
}

export interface Counters {
  evenings: number
  frostMornings: number
  hits: number
  misses: number
  falseAlarms: number
  quiet: number
  alerts: number
  noData: number
}

export function emptyCounters(): Counters {
  return { evenings: 0, frostMornings: 0, hits: 0, misses: 0, falseAlarms: 0, quiet: 0, alerts: 0, noData: 0 }
}

/** Running counters over the first `upTo` cells (all of them by default). */
export function countCells(cells: Cell[], upTo: number = cells.length): Counters {
  const c = emptyCounters()
  for (const cell of cells.slice(0, upTo)) {
    if (!cell.outcome) {
      c.noData++
      continue
    }
    c.evenings++
    if (cell.outcome === 'hit') c.hits++
    else if (cell.outcome === 'miss') c.misses++
    else if (cell.outcome === 'falseAlarm') c.falseAlarms++
    else c.quiet++
    if (cell.outcome === 'hit' || cell.outcome === 'miss') c.frostMornings++
    if (cell.outcome === 'hit' || cell.outcome === 'falseAlarm') c.alerts++
  }
  return c
}

/**
 * Plain-words sentence for one evening: the square's accessible name, the caption under the strip and the worked
 * example. It always ends with the outcome word (or "Not scored." when the evening has no row).
 * Shape: "<day>: we said <chance>%, <band word>. Next morning the station read <reading>. <Outcome>."
 */
export function describeCell(cell: Cell, bandWord: (b: Band) => string, fmt: (d: string) => string): string {
  const day = fmt(cell.date)
  if (!cell.night || !cell.band || !cell.outcome) return `${day}: no forecast archived for this evening. Not scored.`
  const obs = cell.night.observedTminC
  const station = obs == null ? 'there was no station reading' : `the station read ${obsC(obs, isFallback(cell.night.truthSource))}`
  return `${day}: we said ${cell.chancePct}%, ${bandWord(cell.band).toLowerCase()}. Next morning ${station}. ${OUTCOME_LABEL[cell.outcome]}.`
}

/** The first caught and the first missed evening of a strip, in date order, for the worked example. */
export function exampleCells(cells: Cell[]): Cell[] {
  const caught = cells.find((c) => c.outcome === 'hit' && c.night)
  const missed = cells.find((c) => c.outcome === 'miss' && c.night)
  return [caught, missed].filter((c): c is Cell => Boolean(c))
}
