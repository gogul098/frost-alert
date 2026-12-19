import { useId, useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { ApiError } from '../api'
import { BAND, actionHeadline, isFallback, obsC } from '../lib/bands'
import { addDays, fmtDate, fmtHour, fmtLongDate, isMorningOpen } from '../lib/dates'
import { LangSwitch, useLang } from '../lib/lang'
import { ANSWER, BAND_SHORT, BAND_WORD, CROP, actionFromHi, fmtDateHi, hasHindi, t, type Lang } from '../lib/strings'
import type { Alert, AreaReports, Band, Farmer, FrostReportResponse, FrostSeen, Tonight, Truth } from '../types'
import { BandIcon, CheckIcon, ChevronRight, ClockIcon, CropIcon, ReplayIcon, SunriseIcon } from './Icons'
import { RetryLine, Tag } from './ui'
import { ShareButton } from './ShareButton'
import { VoiceNote } from './VoiceNote'
import { WhyPanel } from './WhyPanel'

export function ReplayTag({ date }: { date: string }) {
  return (
    <Tag tone="accent">
      <ReplayIcon size={13} strokeWidth={2.4} />
      Replay · real forecast of {fmtLongDate(date)}
    </Tag>
  )
}

function placeOf(farmer: Farmer | null): string | null {
  if (!farmer) return null
  return farmer.village
}

const dateIn = (lang: Lang, iso: string, year: boolean) => (lang === 'hi' ? fmtDateHi(iso, { year }) : fmtDate(iso, { year }))

/** The card: band, chance, one action with its "do it by" time, the voice note, next nights, why. Hindi first when set. */
export function AlertCard({
  alert,
  farmer,
  flash,
  mode = alert.mode,
}: {
  alert: Alert
  farmer: Farmer | null
  flash?: boolean
  mode?: string
}) {
  const lang = useLang()
  const b = BAND[alert.band]
  const live = mode === 'live'
  const doBy = fmtHour(alert.doBy)
  const nothing = alert.actionCode === 'NO_ACTION'
  const place = placeOf(farmer)
  // In Hindi the action and its time are cut from the alert's own text.hi; we never translate them ourselves.
  const hi = lang === 'hi' && hasHindi(alert.text.hi) ? actionFromHi(alert.text.hi, alert.actionCode, Boolean(doBy && !nothing)) : null
  const showHi = lang === 'hi' && hasHindi(alert.text.hi)
  const L: Lang = showHi ? 'hi' : 'en'
  return (
    <article
      className="card overflow-hidden"
      style={flash ? { animation: 'flash 900ms ease-out 2' } : undefined}
      aria-label={`${BAND_WORD[alert.band].en}, ${alert.chancePct}% frost risk`}
    >
      <div className={`${b.fill} px-5 pb-6 pt-4`}>
        <div className={`flex items-center justify-between gap-3 text-xs font-semibold opacity-90 ${L === 'hi' ? '' : 'uppercase tracking-[0.06em]'}`} lang={L}>
          <span>
            {t(live ? 'tonight' : 'thatEvening', L)} · {dateIn(L, alert.date, !live)}
          </span>
          <span className="inline-flex items-center gap-1.5 normal-case tracking-normal">
            <CropIcon crop={alert.crop} size={15} strokeWidth={2.2} />
            {CROP[alert.crop]?.[L] ?? alert.crop}
          </span>
        </div>
        <div className="mt-5 flex items-center gap-2">
          <BandIcon band={alert.band} size={26} strokeWidth={2.2} />
          <span className={`text-h2 font-bold ${L === 'hi' ? 'leading-snug' : ''}`} lang={L}>
            {BAND_WORD[alert.band][L]}
          </span>
        </div>
        <p className="mt-2 flex items-baseline gap-3">
          <span className="text-display font-bold tabular">{alert.chancePct}%</span>
          <span className={`text-lg font-medium opacity-95 ${L === 'hi' ? 'leading-snug' : 'leading-tight'}`} lang={L}>
            {t('frostRisk', L)}
            <br />
            {t(live ? 'tonightLower' : 'thatNight', L)}
          </span>
        </p>
        {place ? (
          <p className="mt-3 text-sm font-medium opacity-90">
            {place}
            {alert.lowLying ? <span lang={L}> · {t('lowLying', L)}</span> : null}
          </p>
        ) : null}
      </div>

      <div className="space-y-5 px-5 pb-5 pt-5">
        <div>
          <p className={`text-muted ${L === 'hi' ? 'text-sm font-semibold' : 'eyebrow'}`} lang={L}>
            {nothing ? t('tonight', L) : t('whatToDo', L)}
          </p>
          {showHi ? (
            <>
              <h2 lang="hi" className="mt-1 text-[22px] font-bold leading-[1.5]">
                {hi?.action ?? alert.text.hi}
              </h2>
              <p lang="en" className="mt-1 text-sm text-muted">
                {actionHeadline(alert.actionCode, alert.crop)}
              </p>
            </>
          ) : (
            <h2 className="mt-1 text-[24px] font-bold leading-tight tracking-[-0.01em]">{actionHeadline(alert.actionCode, alert.crop)}</h2>
          )}
          {doBy && !nothing ? (
            <p className="mt-3 inline-flex items-center gap-2 rounded-full bg-ink px-3 py-1.5 text-sm font-semibold text-white" lang={hi?.doBy ? 'hi' : 'en'}>
              <ClockIcon size={16} strokeWidth={2.2} />
              {hi?.doBy ?? `Before ${doBy}`}
            </p>
          ) : null}
        </div>

        <VoiceNote url={alert.audioUrl} textEn={alert.text.en} textHi={alert.text.hi} lang={L} />

        {live && alert.text.share ? <ShareButton alert={alert} lang={L} /> : null}

        {/* Live cards only: on a replayed evening the later nights' numbers come from those nights' own
            forecasts, which nobody had that evening. */}
        {live && alert.next3Nights?.some((n) => n.date > alert.date) ? (
          <NextNights nights={alert.next3Nights.filter((n) => n.date > alert.date)} lang={L} />
        ) : null}

        <WhyPanel alert={alert} />

        <p className="flex flex-wrap gap-x-3 gap-y-1 text-xs text-muted" lang={L}>
          <span>{t(alert.wording === 'bedrock' ? 'wordsBedrock' : 'wordsTemplate', L)}</span>
          {alert.numbersChecked ? (
            <span className="inline-flex items-center gap-1">
              <CheckIcon size={12} strokeWidth={2.6} />
              {t('numbersChecked', L)}
            </span>
          ) : null}
        </p>
      </div>
    </article>
  )
}

function NextNights({ nights, lang }: { nights: { date: string; frostProb: number; chancePct?: number; band: Band }[]; lang: Lang }) {
  return (
    <div>
      <p className={`text-muted ${lang === 'hi' ? 'text-sm font-semibold' : 'eyebrow'}`} lang={lang}>
        {t('nextNights', lang)}
      </p>
      <ul className="mt-2 grid grid-cols-3 gap-2">
        {nights.slice(0, 3).map((n) => {
          const b = BAND[n.band]
          const p = n.chancePct ?? Math.round(n.frostProb * 100)
          return (
            <li key={n.date} className={`rounded-btn px-3 py-2.5 ${b.tint}`}>
              <p className="text-xs font-semibold text-ink-2" lang={lang}>
                {lang === 'hi' ? fmtDateHi(n.date, { weekday: false }) : fmtDate(n.date)}
              </p>
              <p className={`mt-1 flex items-center gap-1.5 text-lg font-bold tabular ${b.ink}`}>
                <BandIcon band={n.band} size={16} strokeWidth={2.4} />
                {p}%
              </p>
              <p className={`text-xs font-semibold ${b.ink}`} lang={lang}>
                {BAND_SHORT[n.band][lang]}
              </p>
            </li>
          )
        })}
      </ul>
    </div>
  )
}

const ANSWERS: FrostSeen[] = ['yes', 'no', 'unsure']

/** Morning state: "Did frost hit your field?" then the station line and the link to the public score. */
export function MorningCheck({
  date,
  chancePct,
  truth,
  initial,
  mode,
  onAnswer,
}: {
  date: string
  chancePct: number
  truth: Truth | null
  initial: FrostSeen | null
  mode: string
  onAnswer?: (v: FrostSeen) => Promise<FrostReportResponse | void>
}) {
  const lang = useLang()
  const [answer, setAnswer] = useState<FrostSeen | null>(initial)
  const [busy, setBusy] = useState<FrostSeen | null>(null)
  const [error, setError] = useState<'sendFailed' | 'tooMany' | null>(null)
  const [editing, setEditing] = useState(false)
  const [last, setLast] = useState<FrostSeen | null>(null)
  const [area, setArea] = useState<AreaReports | null>(null)
  const headingId = useId()

  async function send(v: FrostSeen) {
    setLast(v)
    setError(null)
    if (!onAnswer) {
      setAnswer(v)
      setEditing(false)
      return
    }
    setBusy(v)
    try {
      const saved = await onAnswer(v)
      setArea(saved?.area ?? null)
      setAnswer(v)
      setEditing(false)
    } catch (e) {
      setError(e instanceof ApiError && e.isRateLimited ? 'tooMany' : 'sendFailed')
    } finally {
      setBusy(null)
    }
  }

  const asked = answer === null || editing
  const hi = lang === 'hi'
  return (
    <section className="card animate-rise p-5" aria-labelledby={headingId} lang={lang}>
      <div className="flex items-center justify-between gap-2">
        <p className={`inline-flex items-center gap-1.5 text-muted ${hi ? 'text-sm font-semibold' : 'eyebrow'}`}>
          <SunriseIcon size={15} strokeWidth={2.2} />
          {t('nextMorning', lang)} · {dateIn(lang, addDays(date, 1), mode === 'replay')}
        </p>
        {mode === 'replay' ? <Tag>{t('replay', lang)}</Tag> : null}
      </div>
      <h2 id={headingId} className={`mt-2 text-h2 font-bold ${hi ? 'leading-snug' : ''}`}>
        {t('question', lang)}
      </h2>
      {hi ? (
        <p lang="en" className="text-sm text-muted">
          {t('question', 'en')}
        </p>
      ) : null}
      {asked ? (
        <>
          <p className="mt-1 text-sm text-muted">{t('oneTap', lang)}</p>
          <div className="mt-4 grid grid-cols-3 gap-2">
            {ANSWERS.map((a) => (
              <button
                key={a}
                type="button"
                className={`btn min-h-14 px-2 ${a === answer ? 'bg-accent text-white' : 'border border-line-strong bg-surface text-ink hover:border-accent'}`}
                aria-pressed={a === answer}
                disabled={busy !== null}
                onClick={() => send(a)}
              >
                {busy === a ? t('sending', lang) : t(ANSWER[a], lang)}
              </button>
            ))}
          </div>
          {error ? (
            <div className="mt-3">
              <RetryLine message={t(error, lang)} onRetry={last ? () => send(last) : undefined} retryLabel={t('tryAgain', lang)} />
            </div>
          ) : null}
        </>
      ) : (
        <div className="mt-3 space-y-3">
          <p className="flex items-center gap-2 text-lg">
            <span className="grid size-7 shrink-0 place-items-center rounded-full bg-accent text-white">
              <CheckIcon size={16} strokeWidth={2.6} />
            </span>
            <span>{t('youSaid', lang, { answer: t(ANSWER[answer as FrostSeen], lang) })}</span>
          </p>
          {area && area.yes + area.no >= 2 ? (
            <p className="text-base text-ink-2">
              {t('areaAnswers', lang, { yes: area.yes, no: area.no })}
              {area.simulated ? ` ${t('areaDemo', lang)}` : ''}
            </p>
          ) : null}
          <StationLine truth={truth} chancePct={chancePct} />
          <div className="flex flex-wrap items-center justify-between gap-2">
            <Link to="/score?section=reports" className="link inline-flex min-h-12 items-center gap-1">
              {t('onScore', lang)}
              <ChevronRight size={16} strokeWidth={2.4} />
            </Link>
            <button type="button" className="min-h-12 text-sm font-semibold text-muted hover:text-ink" onClick={() => setEditing(true)}>
              {t('change', lang)}
            </button>
          </div>
        </div>
      )}
    </section>
  )
}

export function StationLine({ truth, chancePct }: { truth: Truth | null; chancePct: number }) {
  const lang = useLang()
  if (!truth || truth.observedTminC == null) {
    return (
      <p className="rounded-btn bg-page px-4 py-3 text-base text-ink-2" lang={lang}>
        {t('stationNotIn', lang, { pct: chancePct })}
      </p>
    )
  }
  const risk = truth.frostRisk
  const temp = obsC(truth.observedTminC, isFallback(truth.sourceLabel, truth.observedSource))
  return (
    <div className={`rounded-btn px-4 py-3 ${risk ? 'bg-band-red-tint' : 'bg-band-green-tint'}`} lang={lang}>
      <p className="text-lg font-semibold text-ink tabular">{t('stationSaid', lang, { temp, pct: chancePct })}</p>
      <p className="mt-0.5 text-sm text-ink-2">
        {t('stationDetail', lang, { station: truth.station })}
        {risk ? `: ${t('coldNight', lang, { line: 4 })}` : ''}
        {lang === 'hi' ? '।' : '.'}{' '}
        <span lang="en">
          {truth.typedByHand ? 'Typed by hand from the IMD bulletin.' : `Source: ${truth.sourceLabel ?? truth.source}.`}
        </span>
      </p>
    </div>
  )
}

export function PendingCard({ children }: { children?: ReactNode }) {
  const lang = useLang()
  return (
    <article className="card p-5" aria-live="polite" lang={lang}>
      <p className={`text-accent ${lang === 'hi' ? 'text-sm font-semibold' : 'eyebrow'}`}>{t('pendingEyebrow', lang)}</p>
      <h2 className="mt-1 text-h2 font-bold">{t('pendingTitle', lang)}</h2>
      <p className="mt-1 text-base text-ink-2">{t('pendingBody', lang)}</p>
      {children ? (
        <div className="mt-4" lang="en">
          {children}
        </div>
      ) : null}
    </article>
  )
}

export function NoRunCard({ heroLink }: { heroLink?: ReactNode }) {
  const lang = useLang()
  return (
    <article className="card p-5" lang={lang}>
      <p className={`text-muted ${lang === 'hi' ? 'text-sm font-semibold' : 'eyebrow'}`}>{t('noRunEyebrow', lang)}</p>
      <h2 className="mt-1 text-h2 font-bold">{t('noRunTitle', lang)}</h2>
      <p className="mt-1 text-base text-ink-2">{t('noRunBody', lang)}</p>
      {heroLink ? (
        <div className="mt-4" lang="en">
          {heroLink}
        </div>
      ) : null}
    </article>
  )
}

export function FailedCard({ children }: { children?: ReactNode }) {
  const lang = useLang()
  return (
    <article className="card overflow-hidden" role="alert" lang={lang}>
      <div className="bg-ink px-5 py-4 text-white">
        <p className={`text-white/70 ${lang === 'hi' ? 'text-sm font-semibold' : 'eyebrow'}`}>{t('failedEyebrow', lang)}</p>
        <h2 className="mt-1 text-h2 font-bold">{t('failedTitle', lang)}</h2>
      </div>
      <div className="px-5 py-4">
        <p className="text-lg font-semibold text-ink">{t('failedSafe', lang)}</p>
        <p className="mt-1 text-base text-ink-2">{t('failedBody', lang)}</p>
        {lang === 'hi' ? (
          <p lang="en" className="mt-1 text-sm text-muted">
            {t('failedTitle', 'en')} {t('failedSafe', 'en')}
          </p>
        ) : null}
        {children ? (
          <div className="mt-4" lang="en">
            {children}
          </div>
        ) : null}
      </div>
    </article>
  )
}

/** One card in any state (ready, pending, no_run, failed), plus the morning question once morning has come. */
export function TonightView({
  data,
  now,
  onAnswer,
  pendingSlot,
  noRunSlot,
  flash,
  hideMorning = false,
}: {
  data: Tonight
  now?: Date
  hideMorning?: boolean
  onAnswer?: (v: FrostSeen) => Promise<FrostReportResponse | void>
  pendingSlot?: ReactNode
  noRunSlot?: ReactNode
  flash?: boolean
}) {
  let body: ReactNode
  if (data.status === 'failed') body = <FailedCard>{noRunSlot}</FailedCard>
  else if (data.status === 'pending' || (data.status === 'ready' && !data.alert)) body = <PendingCard>{pendingSlot}</PendingCard>
  else if (data.status === 'no_run' || !data.alert) body = <NoRunCard heroLink={noRunSlot} />
  else {
    const alert = data.alert
    const morning = !hideMorning && isMorningOpen(data.date, data.mode, now)
    body = (
      <>
        <AlertCard alert={alert} farmer={data.farmer} flash={flash} mode={data.mode} />
        {morning ? (
          <MorningCheck
            key={`${alert.farmerId}#${data.date}`}
            date={data.date}
            chancePct={alert.chancePct}
            truth={data.truth}
            initial={data.report?.frostSeen ?? null}
            mode={data.mode}
            onAnswer={onAnswer}
          />
        ) : null}
      </>
    )
  }
  return (
    <div className="space-y-3">
      <LangSwitch />
      <div className="space-y-4">{body}</div>
    </div>
  )
}
