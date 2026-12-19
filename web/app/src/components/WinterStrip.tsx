import { useCallback, useEffect, useMemo, useRef, useState, type KeyboardEvent, type ReactNode } from 'react'
import { BAND } from '../lib/bands'
import { fmtDate } from '../lib/dates'
import { useWide } from '../lib/useWide'
import { countCells, describeCell, markFor, type Cell } from '../lib/season'
import type { Band } from '../types'
import { HowToRead, stripOutcomeCounts } from './HowToRead'
import { BandIcon, FrostMark, PauseIcon, PlayIcon, ReplayIcon } from './Icons'

const COLS = 10
const PLAY_MS = 5200

function prefersReducedMotion(): boolean {
  return typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches === true
}

function Swatch({ mark, band, className = '' }: { mark: string; band?: Band; className?: string }) {
  return <span className={`sq inline-block size-3.5 shrink-0 ${className}`} data-mark={mark} data-band={band} aria-hidden="true" />
}

/** One tile: the number, its name with its mark, and a one-line caption saying what it counts. */
function Counter({ value, label, caption, glyph }: { value: number; label: string; caption: string; glyph: ReactNode }) {
  return (
    <div className="rounded-btn bg-surface px-2.5 py-2.5 ring-1 ring-line" data-counter={label}>
      <p className="text-[26px] font-bold leading-none tracking-[-0.02em] tabular">{value}</p>
      <p className="mt-1.5 flex items-start gap-1.5 text-xs font-semibold leading-tight text-ink-2">
        <span className="mt-px shrink-0">{glyph}</span>
        {label}
      </p>
      <p className="mt-1 text-xs leading-tight text-muted">{caption}</p>
    </div>
  )
}

const word = (b: Band) => BAND[b].word
const dayWithYear = (d: string) => fmtDate(d, { year: true })

/**
 * THE WINTER TEST. One square per evening in date order, read left to right, laid out from the real rows.
 * Square colour = our evening call; shape = what the next morning showed (hits solid, misses ringed, false alarms
 * hollow, quiet nights pale); a frost mark on every cold morning. "Play" draws the winter evening by
 * evening while the counters run.
 */
export function WinterStrip({
  cells,
  selected,
  onOpen,
  autoPlay = false,
  placeLabel,
  missing = 0,
  thresholdC,
}: {
  cells: Cell[]
  selected?: string | null
  onOpen: (date: string) => void
  autoPlay?: boolean
  placeLabel: string
  missing?: number
  /** The cold-night line from the season file (°C), for the tile caption and the 2 × 2 key under the grid. */
  thresholdC: number
}) {
  const n = cells.length
  const wide = useWide()
  const [revealed, setRevealed] = useState(n)
  const [playing, setPlaying] = useState(false)
  const [played, setPlayed] = useState(false)
  const [focusIdx, setFocusIdx] = useState(() => Math.max(0, cells.findIndex((c) => c.date === selected)))
  const [hoverIdx, setHoverIdx] = useState<number | null>(null)
  const [gridFocused, setGridFocused] = useState(false)
  const refs = useRef<(HTMLButtonElement | null)[]>([])

  // A new winter (or the reports switch) shows whole, unless autoplay was asked for.
  const sig = cells.map((c) => c.outcome?.[0] ?? '-').join('') + (cells[0]?.date ?? '')
  useEffect(() => {
    setPlaying(false)
    setPlayed(false)
    setRevealed(n)
    setHoverIdx(null)
    setFocusIdx(Math.max(0, cells.findIndex((c) => c.date === selected)))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sig])

  const play = useCallback(() => {
    if (prefersReducedMotion()) {
      setRevealed(n)
      return
    }
    setRevealed((r) => (r >= n ? 0 : r))
    setPlayed(true)
    setPlaying(true)
  }, [n])

  useEffect(() => {
    if (!autoPlay || !n) return
    const t = setTimeout(play, 500)
    return () => clearTimeout(t)
  }, [autoPlay, n, sig, play])

  useEffect(() => {
    if (!playing) return
    const step = Math.min(90, Math.max(35, PLAY_MS / Math.max(1, n)))
    const t = setInterval(() => {
      setRevealed((r) => Math.min(n, r + 1))
    }, step)
    return () => clearInterval(t)
  }, [playing, n])

  useEffect(() => {
    if (playing && revealed >= n) setPlaying(false)
  }, [playing, revealed, n])

  const counters = useMemo(() => countCells(cells, revealed), [cells, revealed])
  const finished = revealed >= n
  // The sentence under the grid: the evening being played, else the one under the pointer, else the one with keyboard focus.
  const current = !finished
    ? cells[Math.max(0, revealed - 1)]
    : hoverIdx != null
      ? cells[hoverIdx]
      : gridFocused
        ? cells[focusIdx]
        : null
  const caption = current
    ? describeCell(current, word, dayWithYear)
    : wide
      ? 'Point at a square, or tab to the grid and use the arrow keys, to read that evening here. Click it, or press Enter, to open its card.'
      : 'Tap a square to open that evening’s card.'
  const cold = `station at ${thresholdC}\u00a0°C or below`

  function onKeyDown(e: KeyboardEvent<HTMLDivElement>) {
    const step: Record<string, number> = { ArrowRight: 1, ArrowLeft: -1, ArrowDown: COLS, ArrowUp: -COLS }
    let next: number | null = null
    if (e.key in step) next = focusIdx + step[e.key]
    else if (e.key === 'Home') next = 0
    else if (e.key === 'End') next = n - 1
    if (next == null) return
    e.preventDefault()
    next = Math.min(n - 1, Math.max(0, next))
    setFocusIdx(next)
    refs.current[next]?.focus()
  }

  const first = cells[0]?.date
  const last = cells[n - 1]?.date
  const label = playing ? 'Pause' : played && finished ? 'Play again' : !finished ? 'Resume' : 'Play the winter'

  return (
    <div>
      <div className="grid grid-cols-4 gap-2" aria-live={playing ? 'off' : 'polite'} aria-atomic="true">
        <Counter value={counters.frostMornings} label="Cold mornings" caption={cold} glyph={<FrostMark size={12} />} />
        <Counter value={counters.hits} label="Caught" caption="we had warned" glyph={<Swatch mark="solid" band="red" />} />
        <Counter value={counters.misses} label="Missed" caption="we had said nothing to do" glyph={<Swatch mark="ring" className="mx-[3px]" />} />
        <Counter value={counters.falseAlarms} label="False alarms" caption="we warned, it stayed milder" glyph={<Swatch mark="hollow" band="red" />} />
      </div>

      <div className="mt-4 flex items-center justify-between gap-3">
        <p className="text-sm font-semibold text-ink-2 tabular">
          {!finished ? `Evening ${Math.max(1, revealed)} of ${n}` : `${n} evenings · ${placeLabel}`}
        </p>
        <button
          type="button"
          onClick={() => (playing ? setPlaying(false) : play())}
          className="btn-primary min-h-11 shrink-0 whitespace-nowrap px-4 text-sm"
        >
          {playing ? <PauseIcon size={16} /> : played && finished ? <ReplayIcon size={16} strokeWidth={2.4} /> : <PlayIcon size={16} />}
          {label}
        </button>
      </div>

      <div className="mt-3 rounded-[16px] bg-surface p-3 shadow-card ring-1 ring-line">
        <div
          role="grid"
          aria-label={`Past days: ${n} evenings, ${placeLabel}. Arrow keys move between evenings, Enter opens one.`}
          className="grid grid-cols-10 gap-1 min-[400px]:gap-[5px]"
          onKeyDown={onKeyDown}
          onMouseLeave={() => setHoverIdx(null)}
          onFocus={() => setGridFocused(true)}
          onBlur={(e) => {
            if (!e.currentTarget.contains(e.relatedTarget as Node | null)) setGridFocused(false)
          }}
        >
          {cells.map((c, i) => {
            const hidden = i >= revealed
            const isSel = c.date === selected
            return (
              <button
                key={c.date}
                ref={(el) => {
                  refs.current[i] = el
                }}
                type="button"
                role="gridcell"
                tabIndex={i === focusIdx ? 0 : -1}
                className="sq"
                data-mark={hidden ? 'hidden' : markFor(c.outcome)}
                data-band={c.band ?? undefined}
                data-revealed={played && !hidden ? 'true' : undefined}
                data-selected={isSel ? 'true' : undefined}
                aria-current={isSel ? 'date' : undefined}
                aria-label={describeCell(c, word, dayWithYear)}
                onMouseEnter={() => setHoverIdx(i)}
                onFocus={() => {
                  setFocusIdx(i)
                  setHoverIdx(i)
                }}
                onClick={() => onOpen(c.date)}
              >
                {!hidden && c.night?.frostObserved ? <FrostMark size={0} className="h-[46%] w-[46%]" /> : null}
              </button>
            )
          })}
        </div>
        <p className="mt-3 min-h-10 text-sm text-ink-2" aria-hidden={playing ? 'true' : undefined} data-caption>
          {caption}
        </p>
      </div>

      <HowToRead
        compact
        marks="strip"
        headingLevel={3}
        title="How to read the squares"
        counts={stripOutcomeCounts(counters)}
        thresholdC={thresholdC}
        scope={!finished ? `${placeLabel}, evenings so far` : placeLabel}
        className="mt-4"
      />

      <div className="mt-3 space-y-2 text-xs text-ink-2">
        <p className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
          <span className="font-semibold text-ink">Our evening call:</span>
          {(['green', 'amber', 'red'] as Band[]).map((b) => (
            <span key={b} className="inline-flex items-center gap-1">
              <span className="inline-block size-3.5 rounded-[4px]" style={{ background: BAND[b].hex }} aria-hidden="true" />
              <BandIcon band={b} size={13} strokeWidth={2.3} className={BAND[b].ink} />
              {BAND[b].short}
            </span>
          ))}
        </p>
        <p className="flex items-center gap-1">
          <FrostMark size={12} /> on a square: the station read {thresholdC} °C or below
        </p>
        {first && last ? (
          <p className="text-muted">
            {fmtDate(first, { year: true, weekday: false })} to {fmtDate(last, { year: true, weekday: false })}, one square per
            evening, read left to right.
            {missing > 0 ? ` ${missing} ${missing === 1 ? 'night is' : 'nights are'} missing from the forecast archive and not shown.` : ''}
          </p>
        ) : null}
      </div>
    </div>
  )
}
