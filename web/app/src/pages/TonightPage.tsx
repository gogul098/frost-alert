import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { ApiError, getLive, getTonight, postFrostReport } from '../api'
import { Heartbeat } from '../components/Heartbeat'
import { ChevronRight, ClockIcon, GridIcon, PhoneIcon, PlayIcon, ReplayIcon } from '../components/Icons'
import { GetApp } from '../components/GetApp'
import { OfflineBanner } from '../components/OfflineBanner'
import { PhoneFrame } from '../components/PhoneFrame'
import { PushOptIn } from '../components/PushOptIn'
import { RunProgress, useRunPoll } from '../components/RunProgress'
import { AlertCard, FailedCard, StationLine, TonightView } from '../components/TonightCard'
import { BandBadge, CardSkeleton, RetryLine } from '../components/ui'
import { BAND, actionHeadline } from '../lib/bands'
import { callMadeFor } from '../lib/callMade'
import { useConfig } from '../lib/config'
import { LangScope } from '../lib/lang'
import { addDays, fmtDate, istParts } from '../lib/dates'
import { getFarmerId, getVolunteerCode } from '../lib/storage'
import { useAsync } from '../lib/useAsync'
import { useWide } from '../lib/useWide'
import type { Live, Tonight } from '../types'
import type { Run } from '../types'

function runStub(t: Tonight): Run {
  return {
    runId: t.run?.runId ?? '',
    date: t.date,
    mode: t.mode,
    trigger: 'schedule',
    status: 'RUNNING',
    cellsTotal: 0,
    cellsScored: 0,
    cellsDone: 0,
    alertsWritten: 0,
    startedAt: '',
    finishedAt: null,
  }
}

/** "Replay a real cold night": the hero evening from config, opening on the next morning's reading. */
export function HeroTile() {
  const cfg = useConfig()
  const date = cfg.demo.heroDate
  return (
    <Link
      to={`/night/${date}?town=${cfg.season.town}&winter=${cfg.season.winter}&crop=potato&view=morning`}
      className="card group flex items-center gap-4 p-4 transition-shadow hover:shadow-phone"
    >
      <span className="grid size-14 shrink-0 place-items-center rounded-full bg-accent text-white">
        <PlayIcon size={22} className="translate-x-px" />
      </span>
      <span className="min-w-0 flex-1">
        <span className="eyebrow inline-flex items-center gap-1 text-accent">
          <ReplayIcon size={12} strokeWidth={2.4} /> Replay
        </span>
        <span className="block text-lg font-semibold leading-snug">
          Replay a real cold night ({fmtDate(date, { weekday: false, year: true })})
        </span>
        <span className="block text-sm text-muted">The call, the voice note and the station’s reading next morning.</span>
      </span>
      <ChevronRight size={20} className="shrink-0 text-muted transition-transform group-hover:translate-x-0.5" />
    </Link>
  )
}

/** Minutes since midnight, India time. */
function istMinutes(now: Date): number {
  const p = istParts(now)
  return p.hour * 60 + p.minute
}
const RUN_AT = 16 * 60 + 30 // the 4:30 PM schedule
const PHONE_VIEW_KEY = 'frost.phoneView'
const LATE_AT = 17 * 60 + 30 // the API calls a run that has not started by 5:30 PM failed

/** When the station's report is next read (the 9:30 and 11:00 AM schedules), in plain words. */
function nextCheckText(now: Date): string {
  const m = istMinutes(now)
  if (m < 9 * 60 + 30) return 'Not checked yet: the station’s 08:30 report is read at 9:30 AM India time.'
  if (m < 11 * 60) return 'Not checked yet: the report was not in at 9:30 AM; the next try is at 11:00 AM India time.'
  return 'Not checked yet: the station’s report did not come in at 9:30 or 11:00 AM.'
}

const OUTCOME_TEXT = {
  hit: 'Caught: we warned, and the station had a cold night (air at 4\u00a0°C or below).',
  miss: 'Missed: we said low risk, and the station had a cold night (air at 4\u00a0°C or below).',
  falseAlarm: 'False alarm: we warned, and the station stayed above 4\u00a0°C.',
  quiet: 'Quiet night: we said low risk, and the station stayed above 4\u00a0°C.',
} as const

function outcomeOf(t: Tonight): keyof typeof OUTCOME_TEXT | null {
  if (!t.alert || !t.truth || t.truth.frostRisk == null) return null
  const alert = t.alert.band !== 'green'
  if (alert) return t.truth.frostRisk ? 'hit' : 'falseAlarm'
  return t.truth.frostRisk ? 'miss' : 'quiet'
}

function CallMade({ text }: { text: string | null }) {
  if (!text) return null
  return (
    <p className="flex items-center justify-center gap-1.5 text-center text-xs text-muted">
      <ClockIcon size={13} strokeWidth={2.2} />
      {text}
    </p>
  )
}

/** Last night as a whole story: what we said, what the station read, and how that came out. Every value from the API. */
function LastNightStory({ farmerId, date, now, live }: { farmerId: string; date: string; now: Date; live: Live | null }) {
  const last = useAsync(() => getTonight({ farmerId, date }), `${farmerId}@${date}`)
  const d = last.data
  if (last.loading && !d) return <CardSkeleton />
  if (!d || d.status !== 'ready' || !d.alert) return null
  const a = d.alert
  const out = outcomeOf(d)
  const made = callMadeFor(live, date)
  return (
    <section className="card p-5" aria-label="Last night">
      <p className="eyebrow text-muted">Last night · {fmtDate(d.date)}</p>
      <div className="mt-2 flex items-center justify-between gap-3">
        <p className="text-lg font-semibold">We said</p>
        <BandBadge band={a.band} pctText={`${a.chancePct}%`} />
      </div>
      <p className="mt-1 text-base text-ink-2">
        {BAND[a.band].word}. {actionHeadline(a.actionCode, a.crop)}.
      </p>
      {made ? <p className="mt-1 text-xs text-muted">{made}</p> : null}
      <div className="mt-3">
        {d.truth && d.truth.observedTminC != null ? (
          <StationLine truth={d.truth} chancePct={a.chancePct} />
        ) : (
          <p className="rounded-btn bg-page px-4 py-3 text-sm text-ink-2">{nextCheckText(now)}</p>
        )}
      </div>
      {out ? <p className="mt-3 text-base font-semibold text-ink">{OUTCOME_TEXT[out]}</p> : null}
    </section>
  )
}

/** Today's call when it exists before the schedule (e.g. a run started by hand), else nothing. */
function TodaysCall({ farmerId, date, live }: { farmerId: string; date: string; live: Live | null }) {
  const today = useAsync(() => getTonight({ farmerId, date }), `${farmerId}@${date}`)
  const d = today.data
  if (!d || d.status !== 'ready' || !d.alert) return null
  return (
    <div className="space-y-2">
      <CallMade text={callMadeFor(live, date)} />
      <AlertCard alert={d.alert} farmer={d.farmer} mode={d.mode} />
    </div>
  )
}

function WaitCard({ title, line, children }: { title: string; line: string; children?: React.ReactNode }) {
  return (
    <article className="card p-5">
      <p className="eyebrow text-accent">Live</p>
      <h2 className="mt-1 text-h2 font-bold">{title}</h2>
      <p className="mt-1 text-base text-ink-2">{line}</p>
      {children ? <div className="mt-4">{children}</div> : null}
    </article>
  )
}

function WinterTile() {
  return (
    <Link to="/score" className="card group flex items-center gap-4 p-4 transition-shadow hover:shadow-phone">
      <span className="grid size-14 shrink-0 place-items-center rounded-full bg-accent-tint text-accent">
        <GridIcon size={24} />
      </span>
      <span className="min-w-0 flex-1">
        <span className="eyebrow text-muted">Past days</span>
        <span className="block text-lg font-semibold leading-snug">See every call</span>
        <span className="block text-sm text-muted">Every town and every winter tested, the misses and the worst winter too.</span>
      </span>
      <ChevronRight size={20} className="shrink-0 text-muted transition-transform group-hover:translate-x-0.5" />
    </Link>
  )
}

/**
 * Tonight, at any hour. The API's rule: before 12:00 India time "tonight" is last night (with its morning question);
 * from 12:00 it is today, whose call is made at 4:30 PM. Between noon and 4:30 PM the screen says when the call
 * comes and tells last night's whole story. Never an empty card, and never a number the API did not return.
 */
export function TonightPage() {
  const cfg = useConfig()
  const wide = useWide()
  const own = getFarmerId()
  const farmerId = own ?? cfg.demo.farmerId
  const tonight = useAsync(() => getTonight({ farmerId }), farmerId)
  const liveQ = useAsync(getLive, 'live')
  const live = liveQ.data ?? null
  const data = tonight.data

  const start = useMemo(() => (data && data.status === 'pending' ? runStub(data) : null), [data])
  const { run, lost } = useRunPoll(start)
  useEffect(() => {
    if (start && run && run.status !== 'RUNNING') tonight.reload()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [run?.status])

  // The clock is read once per page view; the states below follow from it.
  const [now] = useState(() => new Date())
  // Laptop only: the farmer's phone beside the page. The choice is remembered on this computer.
  const [phoneOn, setPhoneOn] = useState(() => {
    try {
      return localStorage.getItem(PHONE_VIEW_KEY) === '1'
    } catch {
      return false
    }
  })
  const togglePhone = () =>
    setPhoneOn((v) => {
      try {
        localStorage.setItem(PHONE_VIEW_KEY, v ? '0' : '1')
      } catch {
        // Private browsing: the choice lasts for this page view only.
      }
      return !v
    })
  const today = istParts(now).date
  const minutes = istMinutes(now)
  const isLive = data?.mode === 'live'
  const noRun = Boolean(data && isLive && data.status === 'no_run')
  // No live night before this one: the first scheduled call is still to come.
  const firstDay = Boolean(cfg.liveSince && today <= cfg.liveSince)
  // Morning with no call last night (before noon the API's "tonight" is last night).
  const morningNoRun = noRun && data!.date < today
  // Afternoon: today's call is due at 4:30 PM.
  const afternoon = noRun && data!.date === today && minutes < LATE_AT
  const lateNoRun = noRun && data!.date === today && minutes >= LATE_AT
  const green = data?.status === 'ready' && data.alert?.band === 'green'
  const made = data && data.status === 'ready' ? callMadeFor(live, data.date) : null
  const err = tonight.error
  const errMsg =
    err instanceof ApiError && err.isRateLimited
      ? 'Lots of people are checking right now. Try again in a moment.'
      : 'We could not reach tonight’s forecast.'

  let main: React.ReactNode = null
  if (tonight.loading && !data) main = <CardSkeleton />
  else if (err && !data)
    main = (
      <div className="space-y-3">
        <RetryLine message={errMsg} onRetry={tonight.reload} busy={tonight.loading} />
        <p className="text-sm text-muted">Meanwhile, a real past evening works without the live service:</p>
      </div>
    )
  else if (data && morningNoRun && firstDay)
    main = (
      <div className="space-y-4">
        <WaitCard
          title="First scheduled call: today, 4:30 PM India time"
          line="Each evening’s call is made before dusk from that evening’s forecast. Every card below says when its call was made."
        />
        <TodaysCall farmerId={farmerId} date={today} live={live} />
      </div>
    )
  else if (data && morningNoRun)
    main = (
      <WaitCard title="No call was made last night" line="The next call is made at 4:30 PM India time." />
    )
  else if (data && afternoon)
    main = (
      <div className="space-y-4">
        <WaitCard
          title={minutes < RUN_AT ? 'Tonight’s call comes at 4:30 PM India time' : 'Tonight’s call is due now (4:30 PM India time)'}
          line={
            firstDay
              ? 'First scheduled call: today, 4:30 PM India time. There is no earlier live night to show yet.'
              : minutes < RUN_AT
                ? 'It is made once a day, before dusk, from that evening’s forecast. Last night’s call and its check:'
                : 'It has not arrived yet. Last night’s call and its check:'
          }
        />
        {!firstDay ? <LastNightStory farmerId={farmerId} date={addDays(today, -1)} now={now} live={live} /> : null}
      </div>
    )
  else if (data && lateNoRun) main = <FailedCard>{<HeroTile />}</FailedCard>
  else if (data)
    main = (
      <div className="space-y-3">
        <TonightView
          data={data}
          onAnswer={(frostSeen) => postFrostReport({ farmerId, date: data.date, frostSeen, volunteerCode: getVolunteerCode() ?? undefined })}
          pendingSlot={run ? <RunProgress run={{ ...run, date: data.date }} lost={lost} /> : null}
          noRunSlot={<HeroTile />}
        />
        <CallMade text={made} />
      </div>
    )

  const eyebrowDate = data?.date ?? today
  const heading = (
    <div>
      <p className="eyebrow text-muted">
        {isLive || !data ? 'Tonight' : 'Your evening'} · {fmtDate(morningNoRun && firstDay ? today : eyebrowDate)}
      </p>
      <h1 className="mt-1 text-h1 font-bold">Should you protect the crop tonight?</h1>
    </div>
  )
  // Tonight's call: whose card it is, the card in whatever state it is in, and the dusk alert for a signed-up farmer.
  const call = (
    <>
      {!own ? (
        <div className="flex items-center gap-3 rounded-btn bg-accent-tint px-4 py-3">
          <p className="flex-1 text-sm text-ink-2">
            This is the <b className="text-ink">demo farmer’s</b> card. No sign-up needed.
          </p>
          <Link to="/setup" className="inline-flex min-h-12 shrink-0 items-center rounded-btn bg-accent px-4 text-sm font-semibold text-white">
            Set up my field
          </Link>
        </div>
      ) : null}
      <OfflineBanner />
      {main}
      {own ? <PushOptIn farmerId={own} /> : null}
    </>
  )
  // Where to go from here: a real cold night, the past days, the app.
  const more = (
    <>
      {green ? <p className="text-base text-ink-2">A quiet night here. To see what a cold night looks like:</p> : null}
      {data?.status === 'no_run' || data?.status === 'failed' || lateNoRun ? (data && (afternoon || morningNoRun) ? <HeroTile /> : null) : <HeroTile />}
      <WinterTile />
      <GetApp />
    </>
  )
  // On a phone the page that says what the app is hangs off the end; a laptop has it in the top bar.
  const phone = (
    <div className="space-y-5">
      {heading}
      {call}
      {more}
      <Link to="/home" className="link block text-base">
        What this app does
      </Link>
    </div>
  )
  if (!wide) return phone
  // Laptop: tonight's card is the page. "Phone view" puts the farmer's own screen beside it, in a third of the width.
  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-end justify-between gap-4">
        {heading}
        <button
          type="button"
          aria-pressed={phoneOn}
          onClick={togglePhone}
          className={`btn ${phoneOn ? 'bg-ink text-white' : 'bg-mustard text-ink'}`}
          data-testid="phone-toggle"
        >
          <PhoneIcon size={20} strokeWidth={2.2} />
          {phoneOn ? 'Hide phone view' : 'Phone view'}
        </button>
      </div>
      <div className={phoneOn ? 'grid grid-cols-[minmax(0,1fr)_minmax(360px,30%)] items-start gap-10' : undefined}>
        {/* The page opens in English for a visitor on a laptop; the farmer's phone beside it stays Hindi first. */}
        <LangScope storageKey="frostAlert.lang.laptop" first="en">
          <div className={`grid items-start gap-8 ${phoneOn ? 'xl:grid-cols-2' : 'grid-cols-[minmax(0,1.15fr)_minmax(0,0.85fr)] gap-10'}`}>
            <div className="min-w-0 space-y-5">{call}</div>
            <div className="min-w-0 space-y-5">
              <Heartbeat />
              {more}
            </div>
          </div>
        </LangScope>
        {phoneOn ? (
          <aside aria-label="Phone view" data-testid="phone-panel">
            <LangScope>
              <PhoneFrame label="What the farmer sees on the phone" offset={72}>
                {phone}
              </PhoneFrame>
            </LangScope>
          </aside>
        ) : null}
      </div>
    </div>
  )
}
