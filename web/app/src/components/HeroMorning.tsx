import { BAND, isFallback, obsC } from '../lib/bands'
import { addDays, fmtDate } from '../lib/dates'
import type { Band } from '../types'
import { BandIcon, SunriseIcon } from './Icons'

/**
 * The morning view that opens the film: the station's night minimum first, then what we said the evening before.
 * Every value is passed in from the card file (or the strip row when there is no card); nothing is typed here.
 */
export function HeroMorning({
  date,
  place,
  observedTminC,
  coldNight,
  chancePct,
  band,
  sourceLabel,
  thresholdC,
}: {
  date: string
  place: string
  observedTminC: number | null
  coldNight: boolean | null
  chancePct: number
  band: Band
  sourceLabel?: string | null
  thresholdC?: number | null
}) {
  const b = BAND[band]
  const fallback = isFallback(sourceLabel)
  return (
    <section className="card overflow-hidden" aria-label="Next morning">
      <div className="bg-ink px-5 pb-6 pt-5 text-white">
        <p className="eyebrow inline-flex items-center gap-1.5 text-white/75">
          <SunriseIcon size={15} strokeWidth={2.2} />
          {fmtDate(addDays(date, 1), { year: true })} · {place} weather station
        </p>
        <p className="mt-4 text-base font-semibold text-white/80">Night minimum</p>
        <p className="mt-1 text-[56px] font-bold leading-none tracking-[-0.03em] tabular">{obsC(observedTminC, fallback)}</p>
        <p className="mt-3 text-base text-white/85">
          {fallback ? 'Meteostat daily minimum (fall-back source)' : 'From the 08:30 station report'}, air at 2 m
          {coldNight && thresholdC != null ? `: a cold night (${thresholdC}\u00a0°C or below).` : '.'}
        </p>
      </div>
      <div className={`flex items-center gap-3 px-5 py-4 ${b.tint}`}>
        <span className={`grid size-11 shrink-0 place-items-center rounded-full ${b.fill}`}>
          <BandIcon band={band} size={22} strokeWidth={2.2} />
        </span>
        <p className="text-lg text-ink">
          The evening before: <b className="tabular">{chancePct}%</b> <span className={`font-semibold ${b.ink}`}>{b.word.toLowerCase()}</span>
        </p>
      </div>
    </section>
  )
}
