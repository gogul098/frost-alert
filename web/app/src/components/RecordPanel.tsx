import { useMemo } from 'react'
import { Link } from 'react-router-dom'
import { getLive, getWall } from '../api'
import { callMadeText } from '../lib/callMade'
import { useConfig } from '../lib/config'
import { addDays, fmtDate, fmtTimeIst, istDateOf, istParts } from '../lib/dates'
import { useAsync } from '../lib/useAsync'
import type { Live } from '../types'
import { HowToRead, wallOutcomeCounts, wallScope } from './HowToRead'
import { ChevronRight } from './Icons'
import { Skeleton } from './ui'
import { WallSvg, WallTotals, computeWallLayout, useWidth } from './Wall'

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

function lastCheck(l: Live): { date: string; checked: number; rows: number; at: string | null } | null {
  for (const n of [...l.liveNights].sort((a, b) => (a.date < b.date ? 1 : -1))) {
    const checked = n.rows.filter((r) => r.observedTminC != null)
    if (checked.length) {
      const at = checked.map((r) => r.observedAt ?? '').sort().at(-1) || null
      return { date: n.date, checked: checked.length, rows: n.rows.length, at }
    }
  }
  return null
}

function Heartbeat() {
  const cfg = useConfig()
  const live = useAsync(getLive, 'live')
  const l = live.data
  const run = l?.lastRun ?? null
  const night = run ? l?.liveNights.find((n) => n.date === run.date) : undefined
  const areas = night?.areas ? night.areas.green + night.areas.amber + night.areas.red : null
  const check = l ? lastCheck(l) : null
  const next = nextRunText(cfg.liveSince)
  return (
    <section className="rounded-card bg-surface p-4 ring-1 ring-line" aria-labelledby="hb-h">
      <h3 id="hb-h" className="flex items-center gap-2 text-sm font-bold">
        <span className={`size-2 rounded-full ${run?.status === 'DONE' ? 'bg-band-green' : 'bg-muted'}`} aria-hidden="true" />
        Still running
      </h3>
      <ul className="mt-2 space-y-1 text-sm text-ink-2">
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
            {check.at ? ` against the ${fmtTimeIst(check.at)} report` : ''}.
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

function MiniWall() {
  const wall = useAsync(getWall, 'wall')
  const { ref, width } = useWidth<HTMLDivElement>(640)
  const L = useMemo(() => (wall.data ? computeWallLayout(wall.data, { width, mini: true }) : null), [wall.data, width])
  return (
    <div ref={ref}>
      {wall.data && L ? <WallSvg wall={wall.data} layout={L} title="The wall, small" /> : <Skeleton className="h-48" />}
    </div>
  )
}

/** The right-hand panel on a laptop: the record behind the farmer's card, for someone evaluating the project. */
export function RecordPanel() {
  const cfg = useConfig()
  const wall = useAsync(getWall, 'wall')
  const w = wall.data
  const towns = w ? new Set(w.strips.map((s) => s.town)).size : null
  const winters = w ? new Set(w.strips.map((s) => s.winter)).size : null
  const hero = cfg.demo.heroDate
  const steps = [
    {
      to: `/night/${hero}?town=${cfg.season.town}&winter=${cfg.season.winter}&crop=potato&view=morning`,
      title: 'A real cold night',
      text: `${fmtDate(hero, { year: true })}, ${cfg.season.name}: the station’s reading next morning, then the call made the evening before.`,
    },
    {
      to: '/wall',
      title: 'The wall',
      text: towns && winters ? `Every call in ${towns} towns over ${winters} winters, worst winter first.` : 'Every call, worst winter first.',
    },
    { to: '/score', title: 'The score', text: 'Misses, false alarms, the simple rule beside the model, and which test made each number.' },
    { to: '/about', title: 'How it runs on AWS', text: 'The 4:30 PM pipeline, the voice note and the morning check.' },
  ]
  return (
    <section aria-labelledby="record-h" className="min-w-0 space-y-6">
      <div>
        <h2 id="record-h" className="text-h1 font-bold">
          The record behind this card
        </h2>
        <p className="mt-2 max-w-[62ch] text-base text-ink-2">
          Every evening a call like the one on the left would have been made, then checked against the station’s reading the next morning. The
          misses stay in.
        </p>
      </div>
      {w ? <WallTotals wall={w} size="md" /> : <Skeleton className="h-24" />}
      <Link to="/wall" className="card group block p-4 transition-shadow hover:shadow-phone" aria-label="Open the wall, full screen">
        <MiniWall />
        <p className="mt-3 flex items-center gap-1 text-sm font-semibold text-accent">
          One row per town and winter, one bar per evening. Open the wall
          <ChevronRight size={16} strokeWidth={2.4} className="transition-transform group-hover:translate-x-0.5" />
        </p>
      </Link>
      {w ? <HowToRead compact headingLevel={3} marks="wall" counts={wallOutcomeCounts(w)} thresholdC={w.thresholdC} scope={wallScope(w)} /> : null}
      <Heartbeat />
      <section aria-labelledby="path-h">
        <h3 id="path-h" className="text-lg font-bold">
          A 60-second path
        </h3>
        <ol className="mt-3 grid grid-cols-2 gap-3">
          {steps.map((s, i) => (
            <li key={s.to}>
              <Link to={s.to} className="card group flex h-full gap-3 p-4 transition-shadow hover:shadow-phone">
                <span className="grid size-8 shrink-0 place-items-center rounded-full bg-accent text-sm font-bold text-white">{i + 1}</span>
                <span className="min-w-0">
                  <span className="block font-semibold text-ink">{s.title}</span>
                  <span className="mt-0.5 block text-sm text-ink-2">{s.text}</span>
                </span>
              </Link>
            </li>
          ))}
        </ol>
      </section>
    </section>
  )
}
