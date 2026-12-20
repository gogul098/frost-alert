// The wall (C7): every town-winter strip as one string of codes, one character per evening.
import type { Band, Outcome } from '../types'
import { addDays } from './dates'

export interface WallStrip {
  town: string
  name: string
  state?: string
  winter: string
  cellId?: string
  firstDate: string | null
  coldNights: number
  caught: number
  missed: number
  alerts: number
  falseAlarms: number
  ruleCaught?: number
  ruleAlerts?: number
  forecastSource?: string
  codes: string
}

export interface WinterTotals {
  winter: string
  towns: number
  nights: number
  coldNights: number
  caught: number
  missed: number
  alerts: number
  falseAlarms: number
  ruleCaught?: number
  ruleAlerts?: number
}

export interface Wall {
  amberLine: number
  redLine: number
  thresholdC: number
  totals: {
    townWinters: number
    nights: number
    coldNights: number
    caught: number
    missed: number
    alerts: number
    falseAlarms: number
    ruleCaught?: number
    ruleAlerts?: number
  }
  byWinter: WinterTotals[]
  worstWinter: string
  strips: WallStrip[]
}

export interface Decoded {
  code: string
  band: Band | null
  outcome: Outcome | null
}

const DECODE: Record<string, Decoded> = {
  g: { code: 'g', band: 'green', outcome: 'quiet' },
  G: { code: 'G', band: 'green', outcome: 'miss' },
  a: { code: 'a', band: 'amber', outcome: 'falseAlarm' },
  A: { code: 'A', band: 'amber', outcome: 'hit' },
  r: { code: 'r', band: 'red', outcome: 'falseAlarm' },
  R: { code: 'R', band: 'red', outcome: 'hit' },
}
const NONE: Decoded = { code: '-', band: null, outcome: null }

export function decode(code: string): Decoded {
  return DECODE[code] ?? NONE
}

/** Days from 1 December of the strip's winter to its first evening, so every strip lines up by date. */
export function offsetOf(strip: WallStrip): number {
  if (!strip.firstDate) return 0
  const start = `${strip.winter.slice(0, 4)}-12-01`
  let n = 0
  for (let d = start; d < strip.firstDate && n < 400; d = addDays(d, 1)) n++
  return n
}

export function dateAt(strip: WallStrip, i: number): string | null {
  return strip.firstDate ? addDays(strip.firstDate, i) : null
}

export interface CodeCounts {
  evenings: number
  coldNights: number
  caught: number
  missed: number
  falseAlarms: number
  alerts: number
}

export function countCodes(codes: string): CodeCounts {
  const c: CodeCounts = { evenings: 0, coldNights: 0, caught: 0, missed: 0, falseAlarms: 0, alerts: 0 }
  for (const ch of codes) {
    const d = decode(ch)
    if (!d.outcome) continue
    c.evenings++
    if (d.outcome === 'hit') c.caught++
    else if (d.outcome === 'miss') c.missed++
    else if (d.outcome === 'falseAlarm') c.falseAlarms++
    if (d.outcome === 'hit' || d.outcome === 'miss') c.coldNights++
    if (d.outcome === 'hit' || d.outcome === 'falseAlarm') c.alerts++
  }
  return c
}

export interface WinterGroup {
  winter: string
  totals: WinterTotals | null
  strips: WallStrip[]
  worst: boolean
}

/** Strips grouped by winter, oldest first, or the worst winter moved to the top. Towns keep the file's order. */
export function groupWall(wall: Wall, worstFirst: boolean, newestFirst = false): WinterGroup[] {
  const winters = [...new Set(wall.strips.map((s) => s.winter))].sort()
  if (newestFirst) winters.reverse()
  const groups = winters.map((w) => ({
    winter: w,
    totals: wall.byWinter.find((b) => b.winter === w) ?? null,
    strips: wall.strips.filter((s) => s.winter === w),
    worst: w === wall.worstWinter,
  }))
  if (!worstFirst) return groups
  return [...groups.filter((g) => g.worst), ...groups.filter((g) => !g.worst)]
}

/** The longest strip, counted from 1 December: the wall's width in evenings. */
export function wallSpan(wall: Wall): number {
  let n = 0
  for (const s of wall.strips) n = Math.max(n, offsetOf(s) + s.codes.length)
  return n
}

/** Share as "13 of 13" style text, never a bare percentage. */
export function ofText(a: number, b: number): string {
  return `${a.toLocaleString('en-IN')} of ${b.toLocaleString('en-IN')}`
}
