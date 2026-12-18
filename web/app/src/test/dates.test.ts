import { describe, expect, it } from 'vitest'
import { fmtDate, fmtHour, isMorningOpen, nightDate, winterRange } from '../lib/dates'

describe('India-time night date', () => {
  it('is yesterday before noon IST and today after', () => {
    expect(nightDate(new Date('2026-12-18T05:00:00Z'))).toBe('2026-12-17') // 10:30 IST
    expect(nightDate(new Date('2026-12-18T07:00:00Z'))).toBe('2026-12-18') // 12:30 IST
  })

  it('opens the morning question at 05:00 IST the next day; replays are always open', () => {
    expect(isMorningOpen('2026-12-18', 'live', new Date('2026-12-18T13:00:00Z'))).toBe(false) // 18:30 IST same evening
    expect(isMorningOpen('2026-12-18', 'live', new Date('2026-12-18T23:00:00Z'))).toBe(false) // 04:30 IST
    expect(isMorningOpen('2026-12-18', 'live', new Date('2026-12-19T00:00:00Z'))).toBe(true) // 05:30 IST
    expect(isMorningOpen('2023-01-16', 'replay', new Date('2023-01-16T12:00:00Z'))).toBe(true)
  })
})

describe('formatting', () => {
  it('formats dates and hours the same on every phone', () => {
    expect(fmtDate('2023-01-16', { year: true })).toBe('Mon 16 Jan 2023')
    expect(fmtHour('20:00')).toBe('8 PM')
    expect(fmtHour('19:30')).toBe('7:30 PM')
    expect(fmtHour(null)).toBeNull()
  })

  it('knows leap winters', () => {
    expect(winterRange('2023-24')).toEqual({ start: '2023-12-01', end: '2024-02-29' })
    expect(winterRange('2022-23').end).toBe('2023-02-28')
  })
})
