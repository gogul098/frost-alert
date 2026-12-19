import { getLive } from '../api'
import { callMadeText } from '../lib/callMade'
import { useConfig } from '../lib/config'
import { addDays, fmtDate, fmtTimeIst, istDateOf, istParts } from '../lib/dates'
import { useAsync } from '../lib/useAsync'
import type { Live } from '../types'
import { Skeleton } from './ui'

/** "Next run" from the fixed 4:30 PM India-time schedule; before the first live evening, that evening. */
function nextRunText(liveSince: string | undefined, now = new Date()): string {
  const p = istParts(now)
  const beforeRun = p.hour < 16 || (p.hour === 16 && p.minute < 30)
  let d = beforeRun ? p.date : addDays(p.date, 1)
  const first = Boolean(liveSince && d <= liveSince)
  if (liveSince && d < liveSince) d = liveSince
  const day = d === p.date ? `today, ${fmtDate(d)}` : fmtDate(d)
  return first ? `First scheduled run: ${day}, 4:30 PM India time` : `Next run: ${day}, 4:30 PM India time`
}

/**
 * The latest night with station readings. `official` says every reading came from the station's own 08:30 report
 * (SYNOP). `observedAt` is when we read a reading, not when the station made it, so it is never shown as the
 * report's time.
 */
function lastCheck(l: Live): { date: string; checked: number; rows: number; official: boolean } | null {
  for (const n of [...l.liveNights].sort((a, b) => (a.date < b.date ? 1 : -1))) {
    const checked = n.rows.filter((r) => r.observedTminC != null)
    if (checked.length) {
      return { date: n.date, checked: checked.length, rows: n.rows.length, official: checked.every((r) => r.observedSource === 'synop') }
    }
  }
  return null
}

/** Proof the service is alive: the last live call, the last station check and when the next call is due. */
export function Heartbeat() {
  const cfg = useConfig()
  const live = useAsync(getLive, 'live')
  const l = live.data
  const run = l?.lastRun ?? null
  const night = run ? l?.liveNights.find((n) => n.date === run.date) : undefined
  const areas = night?.areas ? night.areas.green + night.areas.amber + night.areas.red : null
  const check = l ? lastCheck(l) : null
  const next = nextRunText(cfg.liveSince)
  return (
    <section className="card p-5" aria-labelledby="hb-h">
      <h2 id="hb-h" className="flex items-center gap-2 text-h2 font-bold">
        <span className={`size-2.5 rounded-full ${run?.status === 'DONE' ? 'bg-band-green' : 'bg-muted'}`} aria-hidden="true" />
        Still running
      </h2>
      <ul className="mt-3 space-y-1.5 text-base text-ink-2">
        {live.loading && !l ? (
          <li>
            <Skeleton className="h-4 w-2/3" />
          </li>
        ) : null}
        {run ? (
          <li>
            Last live call: night of {fmtDate(run.date)}, {run.status.toLowerCase()}
            {night?.issuedAt
              ? `. ${callMadeText(night.issuedAt, night.trigger)}`
              : run.finishedAt
                ? `, finished ${fmtTimeIst(run.finishedAt)}${istDateOf(run.finishedAt) && istDateOf(run.finishedAt) !== run.date ? ` on ${fmtDate(istDateOf(run.finishedAt)!)}` : ''}`
                : ''}
            {areas != null ? `; ${areas} areas scored` : ''}.
          </li>
        ) : l ? (
          <li>No pipeline run yet.</li>
        ) : null}
        {check ? (
          <li>
            Last station check: night of {fmtDate(check.date)}, {check.checked} of {check.rows} areas checked
            {check.official ? ' against the station’s 08:30 report' : ' against the station’s morning reading'}.
          </li>
        ) : l ? (
          <li>No morning station check yet.</li>
        ) : null}
        {live.error && !l ? <li>The live service did not answer just now; the record below is from static files.</li> : null}
        <li className="font-semibold text-ink">{next}</li>
      </ul>
    </section>
  )
}
