import { useEffect, useMemo, useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { ApiError, getRun, getSeason, getSeasonCard, getTonight, isMock, postFrostReport, startReplay } from '../api'
import { HeroMorning } from '../components/HeroMorning'
import { BandIcon, ChevronLeft, ChevronRight, CropIcon, FrostMark, PlayIcon } from '../components/Icons'
import { RunProgress, useRunPoll } from '../components/RunProgress'
import { ReplayTag, TonightView } from '../components/TonightCard'
import { CardSkeleton, RetryLine, Segmented, Tag } from '../components/ui'
import { BAND, CROP_LABEL, degC, isFallback, obsC, townLabel } from '../lib/bands'
import { useConfig } from '../lib/config'
import { LangScope } from '../lib/lang'
import { useWide } from '../lib/useWide'
import { getVolunteerCode } from '../lib/storage'
import { fmtDate, fmtTimeIst } from '../lib/dates'
import { OUTCOME_LABEL, markFor, outcomeFor } from '../lib/season'
import { useAsync } from '../lib/useAsync'
import type { Crop, FrostSeen, Run, Season, SeasonNight, Tonight } from '../types'

/** The station's own call from the strip row: always available from static files, even with no API. */
function StationCall({ row, season }: { row: SeasonNight; season: Season }) {
  const b = BAND[row.band]
  return (
    <article className="card overflow-hidden">
      <div className={`${b.fill} px-5 pb-5 pt-4`}>
        <p className="text-xs font-semibold uppercase tracking-[0.06em] opacity-90">
          The evening call for {season.name} · {fmtDate(row.date, { year: true })}
        </p>
        <div className="mt-4 flex items-center gap-2">
          <BandIcon band={row.band} size={24} strokeWidth={2.2} />
          <span className="text-h2 font-bold">{b.word}</span>
        </div>
        <p className="mt-2 flex items-baseline gap-3">
          <span className="text-display font-bold tabular">{row.chancePct}%</span>
          <span className="text-lg font-medium leading-tight opacity-95">
            frost risk: chance the
            <br />
            station air falls to {season.thresholdC} °C or below
          </span>
        </p>
      </div>
      <dl className="grid grid-cols-2 gap-px bg-line text-sm">
        <div className="bg-surface p-4">
          <dt className="text-muted">Raw forecast low</dt>
          <dd className="mt-0.5 text-lg font-bold tabular">{degC(row.forecastTminC)}</dd>
        </div>
        <div className="bg-surface p-4">
          <dt className="text-muted">Our model expected</dt>
          <dd className="mt-0.5 text-lg font-bold tabular">
            {degC(row.predictedTminC)} <span className="text-sm font-medium text-muted">± {row.sdC.toFixed(1)}</span>
          </dd>
        </div>
      </dl>
    </article>
  )
}

function MorningTruth({ row, season }: { row: SeasonNight; season: Season }) {
  const outcome = row.outcome ?? outcomeFor(row.band, row.frostObserved)
  return (
    <div className={`rounded-btn px-4 py-3 ${row.frostObserved ? 'bg-band-red-tint' : 'bg-band-green-tint'}`}>
      <div className="flex items-start gap-3">
        <span className="sq mt-1 inline-block size-6 shrink-0" data-mark={markFor(outcome)} data-band={row.band} aria-hidden="true">
          {row.frostObserved ? <FrostMark size={0} className="h-[46%] w-[46%]" /> : null}
        </span>
        <div>
          <p className="text-lg text-ink">
            Station: <b className="tabular">{obsC(row.observedTminC, isFallback(row.truthSource))}</b>. We said <b className="tabular">{row.chancePct}%</b>.
          </p>
          <p className="text-sm text-ink-2">
            {season.name} station, next morning{row.frostObserved ? `: a cold night (${season.thresholdC} °C or below)` : ''}. It counts as:{' '}
            <b className="text-ink">{OUTCOME_LABEL[outcome]}</b>.
          </p>
        </div>
      </div>
    </div>
  )
}

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms))

export function NightPage() {
  const cfg = useConfig()
  const nav = useNavigate()
  const { date = '' } = useParams()
  const [params, setParams] = useSearchParams()
  const town = params.get('town') || cfg.season.town
  const winter = params.get('winter') || cfg.season.winter
  const crop = (params.get('crop') === 'mustard' ? 'mustard' : 'potato') as Crop
  const view = params.get('view')
  // Only a film capture asked for by name keeps the phone shape on a laptop (see Layout).
  const capture = params.get('frame') === 'phone'
  const laptop = useWide() && !capture
  const morningFirst = view === 'morning'
  // Evening view (film shot 2): only the card as the farmer saw it that evening, no morning answer, no run button.
  const evening = view === 'evening'
  const demoTown = town === cfg.season.town && winter === cfg.season.winter
  const farmerId = cfg.season.farmerIds[crop]

  const season = useAsync(() => getSeason(town, winter), `${town}_${winter}`)
  const s = season.data
  const idx = s ? s.nights.findIndex((n) => n.date === date) : -1
  const row = idx >= 0 && s ? s.nights[idx] : null
  const prev = idx > 0 && s ? s.nights[idx - 1].date : null
  const next = s && idx >= 0 && idx < s.nights.length - 1 ? s.nights[idx + 1].date : null

  const card = useAsync(
    () => getSeasonCard({ town, winter, crop, date, farmerId }),
    demoTown ? `${town}_${winter}/${crop}/${date}` : null,
  )

  // ---- "Run this evening": the real pipeline for this archived date (any square of the strip).
  const apiAvailable = isMock() || Boolean(cfg.apiUrl) || Boolean(import.meta.env.VITE_API_URL)
  const canRun = apiAvailable && (Boolean(row) || cfg.demo.replayDates.includes(date))
  const [started, setStarted] = useState<Run | null>(null)
  const [runCard, setRunCard] = useState<Tonight | null>(null)
  const [flash, setFlash] = useState(false)
  const [runMsg, setRunMsg] = useState<string | null>(null)
  const [limitUntil, setLimitUntil] = useState(0)
  const [nowMs, setNowMs] = useState(() => Date.now())
  const [starting, setStarting] = useState(false)
  const { run, lost } = useRunPoll(started)

  useEffect(() => {
    setStarted(null)
    setRunCard(null)
    setRunMsg(null)
    setFlash(false)
  }, [date, crop, town, winter])

  useEffect(() => {
    if (limitUntil <= Date.now()) return
    const t = setInterval(() => setNowMs(Date.now()), 1000)
    return () => clearInterval(t)
  }, [limitUntil])
  const waitSec = Math.max(0, Math.ceil((limitUntil - nowMs) / 1000))

  async function runThisEvening() {
    setRunMsg(null)
    setStarting(true)
    try {
      const r = await startReplay(date)
      setRunCard(null)
        setStarted(r)
    } catch (e) {
      if (e instanceof ApiError && e.isRateLimited) {
        setLimitUntil(Date.now() + (e.retryAfterSec ?? 60) * 1000)
        setNowMs(Date.now())
        // If this evening is already running, follow that run instead of waiting.
        const going = await getRun({ date }).catch(() => null)
        if (going && going.status === 'RUNNING') {
          setRunCard(null)
                setStarted(going)
          setRunMsg('This evening is already running. Following that run.')
        } else {
          setRunMsg('A run started less than a minute ago, and only one runs at a time. The stored card is shown.')
        }
      } else if (e instanceof ApiError && (e.status === 400 || e.status === 404)) {
        setRunMsg('This evening cannot be re-run: its forecast is not in the pipeline’s archive.')
      } else {
        setRunMsg('The pipeline did not answer. The stored card is shown.')
      }
    } finally {
      setStarting(false)
    }
  }

  // When the run is done, read the demo farmer's card from that run (`pending` until it reaches their area).
  // Keyed on primitives so a re-render (or StrictMode's double effect) restarts the loop instead of dropping it.
  const doneRunId = run?.status === 'DONE' ? run.runId : null
  useEffect(() => {
    if (!demoTown || !doneRunId) return
    let alive = true
    void (async () => {
      for (let i = 0; i < 6 && alive; i++) {
        try {
          const t = await getTonight({ farmerId, date, runId: doneRunId })
          if (t.status === 'ready' && t.alert) {
            if (alive) {
              setRunCard(t)
              setFlash(true)
            }
            return
          }
        } catch {
          // retried below
        }
        await sleep(3000)
      }
      if (alive) setRunMsg('The run finished, but its card did not arrive. The stored card is shown.')
    })()
    return () => {
      alive = false
    }
  }, [doneRunId, demoTown, farmerId, date])

  useEffect(() => {
    if (run?.status === 'FAILED') setRunMsg('The run failed. The stored card is shown. A CloudWatch alarm fires on failed runs.')
  }, [run?.status])

  const shown: Tonight | null = runCard ?? card.data?.card ?? null
  const place = s?.name ?? townLabel(town)
  const go = (d: string) =>
    nav(`/night/${d}?${new URLSearchParams({ town, winter, ...(demoTown ? { crop } : {}), ...(view ? { view } : {}), ...(capture ? { frame: 'phone' } : {}) }).toString()}`)

  // The morning view (U2): the card file's own truth and chance, else the strip row's. Nothing typed in.
  const morning =
    shown?.alert && shown.truth
      ? {
          observedTminC: shown.truth.observedTminC,
          coldNight: shown.truth.frostRisk,
          chancePct: shown.alert.chancePct,
          band: shown.alert.band,
          sourceLabel: shown.truth.sourceLabel ?? (shown.truth.typedByHand ? 'typed by hand' : shown.truth.source),
        }
      : row
        ? { observedTminC: row.observedTminC, coldNight: row.frostObserved, chancePct: row.chancePct, band: row.band, sourceLabel: row.truthSource ?? null }
        : null

  const answerFarmer = shown?.alert?.farmerId ?? farmerId
  const onAnswer = useMemo(
    () => (frostSeen: FrostSeen) => postFrostReport({ farmerId: answerFarmer, date, frostSeen, volunteerCode: getVolunteerCode() ?? undefined }),
    [answerFarmer, date],
  )

  const navRow = (
      <div className="flex items-center justify-between gap-2">
        <Link to={`/score?town=${town}&winter=${winter}`} className="inline-flex min-h-12 items-center gap-1 text-sm font-semibold text-accent">
          <ChevronLeft size={18} strokeWidth={2.4} />
          Past days
        </Link>
        <div className="flex gap-1">
          <button
            type="button"
            className="grid size-12 place-items-center rounded-full text-ink hover:bg-surface disabled:opacity-30"
            disabled={!prev}
            onClick={() => prev && go(prev)}
            aria-label="Previous evening"
          >
            <ChevronLeft size={22} />
          </button>
          <button
            type="button"
            className="grid size-12 place-items-center rounded-full text-ink hover:bg-surface disabled:opacity-30"
            disabled={!next}
            onClick={() => next && go(next)}
            aria-label="Next evening"
          >
            <ChevronRight size={22} />
          </button>
        </div>
      </div>
  )
  const titleBlock = (
      <div>
        <ReplayTag date={date} />
        <h1 className="mt-3 text-h1 font-bold">{fmtDate(date, { year: true })}, evening</h1>
        <p className="mt-1 text-base text-ink-2">{place}. The call made with only that day’s forecast, and what the station saw next morning.</p>
      </div>
  )
  const cropSwitch = demoTown && !evening ? (
        <Segmented<Crop>
          label="Demo farmer"
          value={crop}
          onChange={(c) =>
            setParams((p) => {
              p.set('crop', c)
              return p
            })
          }
          options={(cfg.crops.length ? cfg.crops : (['potato', 'mustard'] as Crop[])).map((c) => ({
            value: c,
            label: (
              <>
                <CropIcon crop={c} size={18} strokeWidth={2.1} /> {CROP_LABEL[c]} farmer
              </>
            ),
          }))}
        />
      ) : null
  const cardArea = demoTown && card.loading && !shown ? (
        <CardSkeleton />
      ) : shown && shown.alert ? (
        <>
          <TonightView data={shown} onAnswer={onAnswer} flash={flash} hideMorning={evening} />
          {row && shown.alert.lowLying && !evening ? (
            <p className="text-sm text-muted">
              This farmer’s field is low-lying, so the card uses a 5 °C frost line. The station’s own call for {place} (4 °C line) was{' '}
              {row.chancePct}%, {BAND[row.band].word.toLowerCase()}.
            </p>
          ) : null}
          {row && s && !evening && !laptop ? (
            <section className="card p-5">
              <p className="eyebrow text-muted">How this evening counts in Past days</p>
              <div className="mt-2">
                <MorningTruth row={row} season={s} />
              </div>
            </section>
          ) : null}
        </>
      ) : row && s ? (
        <div className="space-y-4">
          <StationCall row={row} season={s} />
          {demoTown && card.error ? (
            <RetryLine message="The demo farmer’s card for this evening did not load. The station’s call is shown." onRetry={card.reload} busy={card.loading} />
          ) : !demoTown ? (
            <p className="text-sm text-muted">The demo farmers live near {cfg.season.name}. For {place}, this is the station’s own call.</p>
          ) : null}
          <section className="card p-5">
            <p className="eyebrow text-muted">Next morning</p>
            <h2 className="mt-1 text-h2 font-bold">What the station read</h2>
            <div className="mt-3">
              <MorningTruth row={row} season={s} />
            </div>
          </section>
        </div>
      ) : season.error ? (
        <RetryLine message="Could not load this evening." onRetry={season.reload} />
      ) : season.loading ? (
        <CardSkeleton />
      ) : (
        <RetryLine message="This evening is not among the past days we tested." />
      )
  const runSection = canRun && !evening ? (
        <section className="card p-5" aria-labelledby="run-h">
          <div className="flex items-center justify-between gap-2">
            <h2 id="run-h" className="text-h2 font-bold">
              Run this evening
            </h2>
            <Tag tone="accent">Replay</Tag>
          </div>
          <p className="mt-1 text-base text-ink-2">
            Sends {fmtDate(date, { year: true })} through the same pipeline that runs every evening at 4:30 PM: Step Functions scores each area, a
            fixed table picks the action, Polly speaks it.
          </p>
          {run ? (
            <div className="mt-4">
              <RunProgress run={run} lost={lost} />
              {runCard ? (
                <p className="mt-3 text-sm font-semibold text-accent" role="status">
                  Fresh from run <span className="font-mono text-[12px]">{run.runId}</span>
                  {run.finishedAt ? `, done at ${fmtTimeIst(run.finishedAt)}` : ''}. The card above is the one it wrote.
                </p>
              ) : null}
            </div>
          ) : null}
          {runMsg ? (
            <div className="mt-3">
              <RetryLine message={waitSec > 0 && !run ? `${runMsg} You can run it again in ${waitSec} s.` : runMsg} />
            </div>
          ) : null}
          <button
            type="button"
            className="btn-primary mt-4 w-full"
            onClick={runThisEvening}
            disabled={starting || run?.status === 'RUNNING' || waitSec > 0}
          >
            <PlayIcon size={18} />
            {starting ? 'Starting…' : run?.status === 'RUNNING' ? 'Running…' : waitSec > 0 ? `Wait ${waitSec} s` : run ? 'Run it again' : 'Run this evening'}
          </button>
        </section>
      ) : null

  // Laptop: the page uses the width. The morning's reading and the test result on the left, the card the farmer
  // got that evening on the right, drawn as a card (no phone picture).
  if (laptop) {
    return (
      <div className="grid grid-cols-[minmax(0,1.15fr)_minmax(0,0.85fr)] items-start gap-10 xl:gap-12">
        <div className="min-w-0 space-y-5">
          {navRow}
          {titleBlock}
          {morning && !evening ? <HeroMorning date={date} place={place} thresholdC={s?.thresholdC ?? null} {...morning} /> : null}
          {shown?.alert && row && s && !evening ? (
            <section className="card p-5">
              <p className="eyebrow text-muted">How this evening counts in Past days</p>
              <div className="mt-2">
                <MorningTruth row={row} season={s} />
              </div>
            </section>
          ) : null}
          {runSection}
        </div>
        <div className="min-w-0 space-y-4">
          <h2 className="eyebrow text-muted">What the farmer got that evening</h2>
          {cropSwitch}
          {/* As on the laptop's Tonight page: the card opens in English here, and keeps its own switch. */}
          <LangScope storageKey="frostAlert.lang.laptop" first="en">
            <div className="space-y-5">{cardArea}</div>
          </LangScope>
        </div>
      </div>
    )
  }

  return (
    <div className="space-y-5">
      {navRow}
      {titleBlock}
      {morningFirst && morning ? (
        <HeroMorning date={date} place={place} thresholdC={s?.thresholdC ?? null} {...morning} />
      ) : null}
      {cropSwitch}
      {cardArea}
      {runSection}
    </div>
  )
}
