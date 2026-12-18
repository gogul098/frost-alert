import type { Live } from '../types'
import { fmtDate, fmtTimeIst, istDateOf } from './dates'

/** "Call made Fri 18 Dec, 2:08 AM · started by hand", from a live night's issuedAt and trigger (C13). */
export function callMadeText(issuedAt: string | null | undefined, trigger?: string | null): string | null {
  if (!issuedAt) return null
  const day = istDateOf(issuedAt)
  const time = fmtTimeIst(issuedAt)
  if (!day || !time) return null
  return `Call made ${fmtDate(day)}, ${time}${trigger === 'manual' ? ' · started by hand' : ''}`
}

export function callMadeFor(live: Live | null | undefined, date: string): string | null {
  const n = live?.liveNights.find((x) => x.date === date)
  return n ? callMadeText(n.issuedAt, n.trigger) : null
}
