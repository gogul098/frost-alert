import { useEffect, useRef, useState } from 'react'
import { getRun } from '../api'
import { fmtTimeIst, secondsSince } from '../lib/dates'
import type { Run } from '../types'
import { CheckIcon } from './Icons'

export const POLL_MS = 3000

/**
 * Polls GET /v1/runs every 3 s while the run is RUNNING (BUILD_PLAN 0, rule 5). Stops on DONE or FAILED.
 * A failed poll keeps the last state and says so; it never clears the screen.
 */
export function useRunPoll(start: Run | null): { run: Run | null; lost: boolean } {
  const [run, setRun] = useState<Run | null>(start)
  const [lost, setLost] = useState(false)
  const key = start ? `${start.date}#${start.runId}` : null

  useEffect(() => {
    setRun(start)
    setLost(false)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key])

  const status = run?.status
  useEffect(() => {
    if (!start || status !== 'RUNNING') return
    let alive = true
    const t = setTimeout(async () => {
      try {
        const next = await getRun({ date: start.date, runId: start.runId })
        if (alive) {
          setRun(next)
          setLost(false)
        }
      } catch {
        if (alive) {
          setLost(true)
          // Keep polling: re-set the same run to schedule another attempt.
          setRun((r) => (r ? { ...r } : r))
        }
      }
    }, POLL_MS)
    return () => {
      alive = false
      clearTimeout(t)
    }
  }, [start, status, run])

  return { run, lost }
}

type StepState = 'done' | 'active' | 'waiting' | 'failed'

export function stepsFor(run: Run): { name: string; state: string; label: string; detail?: string; status: StepState }[] {
  const done = run.status === 'DONE'
  const failed = run.status === 'FAILED'
  const loaded = done || run.cellsTotal > 0
  const scoring = done || run.cellsScored > 0
  const allDone = done || (run.cellsTotal > 0 && run.cellsDone >= run.cellsTotal)
  const st = (isDone: boolean, isActive: boolean): StepState =>
    isDone ? 'done' : failed && isActive ? 'failed' : isActive ? 'active' : 'waiting'
  return [
    { name: 'LoadAreas', state: 'Lambda', label: 'Load the areas with farmers', status: st(loaded, !loaded) },
    { name: 'CloseLastNight', state: 'Lambda', label: 'Count last night’s morning reports', status: st(scoring, loaded && !scoring) },
    {
      name: 'EachArea',
      state: 'Map · 3 at a time',
      label: 'Score each area, pick the action, make the voice note',
      detail: run.cellsTotal
        ? `${run.cellsScored} of ${run.cellsTotal} areas scored · ${run.cellsDone} done · ${run.alertsWritten} cards written`
        : undefined,
      status: st(allDone, scoring && !allDone),
    },
    { name: 'MarkRunDone', state: 'DynamoDB', label: 'Mark the run done', status: st(done, allDone && !done) },
  ]
}

/** Run progress, step names as on the Step Functions graph (state machine frost-nightly). */
export function RunProgress({ run, lost }: { run: Run; lost?: boolean }) {
  const [, tick] = useState(0)
  const timer = useRef<number | null>(null)
  useEffect(() => {
    if (run.status !== 'RUNNING') return
    timer.current = window.setInterval(() => tick((n) => n + 1), 1000)
    return () => {
      if (timer.current) window.clearInterval(timer.current)
    }
  }, [run.status])

  const steps = stepsFor(run)
  const frac = run.status === 'DONE' ? 1 : run.cellsTotal ? run.cellsDone / run.cellsTotal : 0
  const secs = run.status === 'RUNNING' ? secondsSince(run.startedAt) : null
  return (
    <div className="rounded-[16px] bg-page p-4 ring-1 ring-line" aria-live="polite">
      <div className="flex items-center justify-between gap-2">
        <p className="text-sm font-semibold">
          Step Functions · <span className="font-mono text-[12px]">frost-nightly</span>
        </p>
        <p className="text-xs text-muted tabular">
          {run.status === 'DONE'
            ? `Done${run.finishedAt ? ` at ${fmtTimeIst(run.finishedAt)}` : ''}`
            : run.status === 'FAILED'
              ? 'Failed'
              : `Running · ${secs}s`}
        </p>
      </div>
      <div className="mt-3 h-2 overflow-hidden rounded-full bg-line" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(frac * 100)} aria-label="Run progress">
        <div
          className={`h-full rounded-full ${run.status === 'FAILED' ? 'bg-band-red' : 'bg-accent'}`}
          style={{ width: `${Math.max(4, frac * 100)}%`, transition: 'width 600ms cubic-bezier(.2,.8,.2,1)' }}
        />
      </div>
      <ol className="mt-4 space-y-3">
        {steps.map((s) => (
          <li key={s.name} className="flex gap-3">
            <span
              className={`mt-0.5 grid size-6 shrink-0 place-items-center rounded-full ${
                s.status === 'done'
                  ? 'bg-accent text-white'
                  : s.status === 'active'
                    ? 'bg-accent-tint text-accent ring-2 ring-accent'
                    : s.status === 'failed'
                      ? 'bg-band-red text-white'
                      : 'bg-surface text-muted ring-1 ring-line'
              }`}
              aria-hidden="true"
            >
              {s.status === 'done' ? (
                <CheckIcon size={14} strokeWidth={3} />
              ) : s.status === 'active' ? (
                <span className="size-2 animate-pulse rounded-full bg-accent" />
              ) : null}
            </span>
            <div className="min-w-0">
              <p className={`text-sm font-semibold ${s.status === 'waiting' ? 'text-muted' : 'text-ink'}`}>
                <span className="font-mono text-[12px]">{s.name}</span>
                <span className="font-normal text-muted"> · {s.state}</span>
              </p>
              <p className="text-sm text-ink-2">{s.label}</p>
              {s.detail ? <p className="text-xs text-muted tabular">{s.detail}</p> : null}
            </div>
          </li>
        ))}
      </ol>
      {lost ? <p className="mt-3 text-xs text-muted">Lost touch with the run for a moment. Still checking every 3 seconds.</p> : null}
    </div>
  )
}
