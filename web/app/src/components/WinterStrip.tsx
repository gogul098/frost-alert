import { useCallback, useEffect, useMemo, useRef, useState, type KeyboardEvent, type ReactNode } from 'react'
import { BAND } from '../lib/bands'
import { fmtDate } from '../lib/dates'
import { countCells, describeCell, markFor, type Cell } from '../lib/season'
import type { Band } from '../types'
import { BandIcon, FrostMark, PauseIcon, PlayIcon, ReplayIcon } from './Icons'

const COLS = 10
const PLAY_MS = 5200

function prefersReducedMotion(): boolean {
  return typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches === true
}

function Swatch({ mark, band }: { mark: string; band?: Band }) {
  return <span className="sq inline-block size-3.5 shrink-0" data-mark={mark} data-band={band} aria-hidden="true" />
}

function Counter({ value, label, glyph }: { value: number; label: string; glyph: ReactNode }) {
  return (
    <div className="rounded-btn bg-surface px-2.5 py-2.5 ring-1 ring-line">
      <p className="text-[26px] font-bold leading-none tracking-[-0.02em] tabular">{value}</p>
      <p className="mt-1.5 flex items-start gap-1.5 text-xs font-semibold leading-tight text-ink-2">
        <span className="mt-px shrink-0">{glyph}</span>
        {label}
      </p>
    </div>
  )
}

const word = (b: Band) => BAND[b].word
const dayWithYear = (d: string) => fmtDate(d, { year: true })

/**
 * THE WINTER TEST. One square per evening in date order, read left to right, laid out from the real rows.
 * Square colour = our 6 PM call; shape = what the next morning showed (hits solid, misses ringed, false alarms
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
}: {
  cells: Cell[]
  selected?: string | null
  onOpen: (date: string) => void
  autoPlay?: boolean
  placeLabel: string
  missing?: number
}) {
  const n = cells.length
  const [revealed, setRevealed] = useState(n)
  const [playing, setPlaying] = useState(false)
  const [played, setPlayed] = useState(false)
  const [focusIdx, setFocusIdx] = useState(() => Math.max(0, cells.findIndex((c) => c.date === selected)))
  const [hoverIdx, setHoverIdx] = useState<number | null>(null)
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
  const current = !finished ? cells[Math.max(0, revealed - 1)] : hoverIdx != null ? cells[hoverIdx] : null
  const caption = current ? describeCell(current, word, dayWithYear) : 'Tap a square to open that evening’s card.'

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
        <Counter value={counters.frostMornings} label="Cold mornings" glyph={<FrostMark size={12} />} />
        <Counter value={counters.hits} label="Caught" glyph={<Swatch mark="solid" band="red" />} />
        <Counter value={counters.misses} label="Missed" glyph={<Swatch mark="ring" />} />
        <Counter value={counters.falseAlarms} label="False alarms" glyph={<Swatch mark="hollow" band="red" />} />
      </div>

      <div className="mt-4 flex items-center justify-between gap-3">
        <p className="text-sm font-semibold text-ink-2 tabular">
          {!finished ? `Evening ${Math.max(1, revealed)} of ${n}` : `${n} evenings · ${placeLabel}`}
        </p>
        <button
          type="button"
          onClick={() => (playing ? setPlaying(false) : play())}
          className="inline-flex min-h-12 shrink-0 items-center gap-2 whitespace-nowrap rounded-full bg-accent px-4 text-sm font-semibold text-white shadow-card transition-transform active:scale-95"
        >
          {playing ? <PauseIcon size={16} /> : played && finished ? <ReplayIcon size={16} strokeWidth={2.4} /> : <PlayIcon size={16} />}
          {label}
        </button>
      </div>

      <div className="mt-3 rounded-[16px] bg-surface p-3 shadow-card ring-1 ring-line">
        <div
          role="grid"
          aria-label={`Winter test: ${n} evenings, ${placeLabel}. Arrow keys move between evenings, Enter opens one.`}
          className="grid grid-cols-10 gap-1 min-[400px]:gap-[5px]"
          onKeyDown={onKeyDown}
          onMouseLeave={() => setHoverIdx(null)}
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
        <p className="mt-3 min-h-10 text-sm text-ink-2" aria-hidden={playing ? 'true' : undefined}>
          {caption}
        </p>
      </div>

      <div className="mt-3 space-y-2 text-xs text-ink-2">
        <p className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
          <span className="font-semibold text-ink">Our 6 PM call:</span>
          {(['green', 'amber', 'red'] as Band[]).map((b) => (
            <span key={b} className="inline-flex items-center gap-1">
              <span className="inline-block size-3.5 rounded-[4px]" style={{ background: BAND[b].hex }} aria-hidden="true" />
              <BandIcon band={b} size={13} strokeWidth={2.3} className={BAND[b].ink} />
              {BAND[b].short}
            </span>
          ))}
        </p>
        <p className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
          <span className="inline-flex items-center gap-1">
            <Swatch mark="solid" band="amber" /> solid: caught
          </span>
          <span className="inline-flex items-center gap-1">
            <Swatch mark="ring" /> ringed: missed
          </span>
          <span className="inline-flex items-center gap-1">
            <Swatch mark="hollow" band="amber" /> hollow: false alarm
          </span>
          <span className="inline-flex items-center gap-1">
            <Swatch mark="quiet" /> pale: quiet night
          </span>
          <span className="inline-flex items-center gap-1">
            <FrostMark size={12} /> station at 4 °C or below
          </span>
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
