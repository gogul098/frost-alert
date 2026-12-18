// Dates are plain 'YYYY-MM-DD' strings for the evening a night starts, in India time (BUILD_PLAN 3.1).
// Formatting is done by hand (not Intl month names) so it is the same on every phone and in tests.

const WEEKDAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat']
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
const MONTHS_LONG = [
  'January', 'February', 'March', 'April', 'May', 'June',
  'July', 'August', 'September', 'October', 'November', 'December',
]

function parse(iso: string): Date {
  const [y, m, d] = iso.slice(0, 10).split('-').map(Number)
  return new Date(Date.UTC(y, m - 1, d))
}

function toIso(d: Date): string {
  return d.toISOString().slice(0, 10)
}

export function addDays(iso: string, n: number): string {
  const d = parse(iso)
  d.setUTCDate(d.getUTCDate() + n)
  return toIso(d)
}

export function datesBetween(start: string, end: string): string[] {
  const out: string[] = []
  for (let d = start; d <= end; d = addDays(d, 1)) out.push(d)
  return out
}

/** "Mon 16 Jan" or, with year, "Mon 16 Jan 2023". */
export function fmtDate(iso: string, opts: { year?: boolean; weekday?: boolean } = {}): string {
  const d = parse(iso)
  const parts = [] as string[]
  if (opts.weekday !== false) parts.push(WEEKDAYS[d.getUTCDay()])
  parts.push(`${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]}`)
  if (opts.year) parts.push(String(d.getUTCFullYear()))
  return parts.join(' ')
}

/** "16 January 2023" for the replay tag. */
export function fmtLongDate(iso: string): string {
  const d = parse(iso)
  return `${d.getUTCDate()} ${MONTHS_LONG[d.getUTCMonth()]} ${d.getUTCFullYear()}`
}

/** "20:00" -> "8 PM", "19:30" -> "7:30 PM". */
export function fmtHour(hhmm: string | null | undefined): string | null {
  if (!hhmm) return null
  const [h, m] = hhmm.split(':').map(Number)
  if (Number.isNaN(h)) return null
  const suffix = h >= 12 ? 'PM' : 'AM'
  const h12 = h % 12 === 0 ? 12 : h % 12
  return m ? `${h12}:${String(m).padStart(2, '0')} ${suffix}` : `${h12} ${suffix}`
}

interface IstParts {
  date: string
  hour: number
  minute: number
}

/** The current date and time in India (Asia/Kolkata), whatever the phone's own time zone. */
export function istParts(now: Date = new Date()): IstParts {
  const f = new Intl.DateTimeFormat('en-GB', {
    timeZone: 'Asia/Kolkata',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23',
  })
  const p: Record<string, string> = {}
  for (const part of f.formatToParts(now)) p[part.type] = part.value
  return { date: `${p.year}-${p.month}-${p.day}`, hour: Number(p.hour), minute: Number(p.minute) }
}

/** The night the app means by "tonight": yesterday before 12:00 India time, today after (frostkit.clock). */
export function nightDate(now: Date = new Date()): string {
  const p = istParts(now)
  return p.hour < 12 ? addDays(p.date, -1) : p.date
}

/** The morning question opens at 05:00 India time on the morning after the night. Replays are always open. */
export function isMorningOpen(date: string, mode: string, now: Date = new Date()): boolean {
  if (mode === 'replay') return true
  const p = istParts(now)
  const morning = addDays(date, 1)
  if (p.date > morning) return true
  return p.date === morning && p.hour >= 5
}

/** "2026-12-18T16:31:42+05:30" -> "4:31 PM" in India time. */
export function fmtTimeIst(isoDateTime: string | null | undefined): string | null {
  if (!isoDateTime) return null
  const d = new Date(isoDateTime)
  if (Number.isNaN(d.getTime())) return null
  const p = istParts(d)
  return fmtHour(`${p.hour}:${p.minute}`)
}

/** Date part of an ISO date-time in India time. */
export function istDateOf(isoDateTime: string): string | null {
  const d = new Date(isoDateTime)
  return Number.isNaN(d.getTime()) ? null : istParts(d).date
}

/** "2022-23" -> 1 Dec 2022 .. last day of Feb 2023 (the model's winter). */
export function winterRange(winter: string): { start: string; end: string } {
  const y0 = Number(winter.slice(0, 4))
  const y1 = y0 + 1
  const leap = (y1 % 4 === 0 && y1 % 100 !== 0) || y1 % 400 === 0
  return { start: `${y0}-12-01`, end: `${y1}-02-${leap ? '29' : '28'}` }
}

export function fmtWinter(winter: string): string {
  return `Winter ${winter.replace('-', '–')}`
}

/** Seconds since an ISO date-time, never negative. */
export function secondsSince(isoDateTime: string | null | undefined, now: number = Date.now()): number {
  if (!isoDateTime) return 0
  const t = new Date(isoDateTime).getTime()
  return Number.isNaN(t) ? 0 : Math.max(0, Math.round((now - t) / 1000))
}
