import type { ActionCode, Band } from '../types'

// Full class strings (not built from the band name) so Tailwind can see them.
// Words follow the wording rule: we measure cold air at the station, not frost on a leaf.
export const BAND: Record<Band, { word: string; short: string; fill: string; tint: string; ink: string; hex: string }> = {
  green: {
    word: 'Low frost risk',
    short: 'Low',
    fill: 'bg-band-green text-white',
    tint: 'bg-band-green-tint',
    ink: 'text-band-green-ink',
    hex: '#127B8A',
  },
  amber: {
    word: 'Some frost risk',
    short: 'Some',
    fill: 'bg-band-amber text-ink',
    tint: 'bg-band-amber-tint',
    ink: 'text-band-amber-ink',
    hex: '#F0A202',
  },
  red: {
    word: 'High frost risk',
    short: 'High',
    fill: 'bg-band-red text-white',
    tint: 'bg-band-red-tint',
    ink: 'text-band-red-ink',
    hex: '#C0262D',
  },
}

export interface Lines {
  amber: number
  red: number
}

/** "under 20%", "20–50%", "50% or more" from the band lines in config or wall.json (never typed in). */
export function bandRange(b: Band, lines: Lines | null): string {
  if (!lines) return ''
  const a = Math.round(lines.amber * 100)
  const r = Math.round(lines.red * 100)
  if (b === 'green') return `under ${a}%`
  if (b === 'amber') return `${a}–${r}%`
  return `${r}% or more`
}

export function isBand(b: unknown): b is Band {
  return b === 'green' || b === 'amber' || b === 'red'
}

// The big line on the card is a label for the action code (the contract's codes). The full advice sentence is
// the alert's own text (hand-checked templates in services/advisory), shown under it and spoken in Hindi.
export const ACTION_HEADLINE: Record<ActionCode, string> = {
  WATER_TONIGHT: 'Move your watering to this evening',
  COVER_AND_CHECK: 'Cover and check the crop',
  SKIP_RAIN: 'Skip watering tonight',
  NO_ACTION: 'Nothing to do tonight',
}

export function actionHeadline(code: string, crop?: string): string {
  if (code === 'WATER_TONIGHT' && crop && CROP_LABEL[crop]) {
    return `Move your next ${CROP_LABEL[crop].toLowerCase()} watering to this evening and keep it light`
  }
  return (ACTION_HEADLINE as Record<string, string>)[code] ?? 'See the advice below'
}

export const CROP_LABEL: Record<string, string> = { potato: 'Potato', mustard: 'Mustard' }

export function pct(x: number | null | undefined, digits = 0): string {
  if (x == null || Number.isNaN(x)) return '–'
  return `${(x * 100).toFixed(digits)}%`
}

export function degC(x: number | null | undefined, digits = 1): string {
  if (x == null || Number.isNaN(x)) return '–'
  return `${x.toFixed(digits)} °C`
}

/** True when a reading comes from the Meteostat fall-back, which reads 0.0 on some nights the official minimum was below 0. */
export function isFallback(...sources: (string | null | undefined)[]): boolean {
  return sources.some((x) => Boolean(x && /meteostat/i.test(x)))
}

/**
 * A station reading. Official readings (SYNOP, METAR) are shown as numbers, below 0 °C too. A Meteostat fall-back value at
 * or below 0 °C is not quoted as a number.
 */
export function obsC(x: number | null | undefined, fallback = false): string {
  if (x == null || Number.isNaN(x)) return '–'
  return fallback && x <= 0 ? '0\u00a0°C or below' : degC(x)
}

export function int(n: number | null | undefined): string {
  if (n == null || Number.isNaN(n)) return '–'
  return n.toLocaleString('en-IN')
}

export function townLabel(slug: string): string {
  return slug
    .split('-')
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join(' ')
}

const STATES: Record<string, string> = {
  PB: 'Punjab',
  HR: 'Haryana',
  RJ: 'Rajasthan',
  CH: 'Chandigarh',
  DL: 'Delhi',
  UP: 'Uttar Pradesh',
  HP: 'Himachal Pradesh',
  UK: 'Uttarakhand',
  UT: 'Uttarakhand',
  MP: 'Madhya Pradesh',
  JK: 'Jammu and Kashmir',
  GJ: 'Gujarat',
  BR: 'Bihar',
}

export function stateName(code: string | undefined): string {
  if (!code) return ''
  return STATES[code] ?? code
}
