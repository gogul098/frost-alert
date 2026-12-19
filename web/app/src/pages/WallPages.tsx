import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { getSeason, getSeasonCard, getWall } from '../api'
import { HeroMorning } from '../components/HeroMorning'
import { HowToRead, wallOutcomeCounts, wallScope } from '../components/HowToRead'
import { BrandMark, ReplayIcon } from '../components/Icons'
import { RetryLine } from '../components/ui'
import { WallLegend, WallSvg, WallTotals, cellBox, computeWallLayout, findRow, stripSummary, useWidth, type WallLayout } from '../components/Wall'
import { townLabel } from '../lib/bands'
import { useConfig } from '../lib/config'
import { useAsync } from '../lib/useAsync'
import { fmtLongDate } from '../lib/dates'
import { ofText } from '../lib/wall'
import type { Crop } from '../types'

/** #/wall: the wall full screen, for a desktop recording. */
export function WallPage() {
  const cfg = useConfig()
  const wall = useAsync(getWall, 'wall')
  const [worstFirst, setWorstFirst] = useState(false)
  const { ref, width } = useWidth<HTMLDivElement>(1500)
  const layout = useMemo(() => (wall.data ? computeWallLayout(wall.data, { width, wide: true, worstFirst }) : null), [wall.data, width, worstFirst])
  const worst = wall.data?.byWinter.find((b) => b.winter === wall.data?.worstWinter)
  return (
    <div className="min-h-dvh bg-page px-10 py-8">
      <div className="mx-auto max-w-[1760px]">
        <header className="mb-6 flex items-center gap-3">
          <BrandMark size={40} />
          <div>
            <p className="text-h2 font-bold">{cfg.brand.name}: every call it would have made</p>
            <p className="text-sm text-muted">{cfg.brand.promise}</p>
          </div>
          <div className="ml-auto flex items-center gap-3">
            <button
              type="button"
              onClick={() => setWorstFirst((v) => !v)}
              aria-pressed={worstFirst}
              className={`btn min-h-11 px-4 text-sm ${worstFirst ? 'bg-ink text-white' : 'bg-surface text-ink'}`}
            >
              {worstFirst ? 'Show in date order' : 'Show the worst winter'}
            </button>
            <Link to="/score" className="btn min-h-11 bg-surface px-4 text-sm text-ink">
              Back to Past days
            </Link>
          </div>
        </header>
        {wall.data && layout ? (
          <>
            <div className="flex flex-wrap items-start gap-x-10 gap-y-4">
              <div className="min-w-0 flex-1 basis-[640px]">
                <WallTotals wall={wall.data} wide />
              </div>
              <HowToRead
                compact
                marks="wall"
                counts={wallOutcomeCounts(wall.data)}
                thresholdC={wall.data.thresholdC}
                scope={wallScope(wall.data)}
                className="w-full max-w-[460px] shrink-0"
              />
            </div>
            {worstFirst && worst ? (
              <p className="mt-4 animate-rise text-xl text-ink">
                <b>Worst winter: {worst.winter.replace('-', '–')}.</b> Caught <b className="text-accent">{ofText(worst.caught, worst.coldNights)}</b> cold
                nights; {worst.missed} missed.
              </p>
            ) : null}
            <div ref={ref} className="mt-8">
              <WallSvg wall={wall.data} layout={layout} highlightWorst={worstFirst} title="The wall" />
            </div>
            <div className="mt-6">
              <WallLegend big />
            </div>
          </>
        ) : wall.error ? (
          <RetryLine message="Could not load the wall." onRetry={wall.reload} />
        ) : (
          <div ref={ref} className="skeleton h-[560px] rounded-card" />
        )}
      </div>
    </div>
  )
}

interface Box {
  x: number
  y: number
  w: number
  h: number
}

const vbOf = (b: Box) => `${b.x.toFixed(2)} ${b.y.toFixed(2)} ${b.w.toFixed(2)} ${b.h.toFixed(2)}`
const ease = (t: number) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2)

/** A box with the SVG's own aspect ratio, centred on (cx, cy), at least `w` wide and `h` high. */
function fit(L: WallLayout, cx: number, cy: number, w: number, h: number): Box {
  const aspect = L.width / L.height
  if (w / h < aspect) w = h * aspect
  else h = w / aspect
  return { x: cx - w / 2, y: cy - h / 2, w, h }
}

type Stage = 'card' | 'cell' | 'row' | 'wall' | 'worst'

// The timeline in ms at speed 1 (about 11 s, the length of film shot 3). `?speed=0.5` plays it at half speed.
const TIMELINE = {
  holdCard: 1000, // the first frame holds still for 1 s
  shrink: 700, // the card shrinks into its bar
  holdCell: 1100,
  toRow: 2000,
  holdRow: 1200,
  toWall: 2600,
  holdWall: 1000,
  holdWorst: 2000, // the worst winter and its count hold for 2 s at the end
}

/**
 * #/pullback?town=&winter=&date=&crop=&speed= : the opening shot, for a 1920×1080 recording. The morning card holds,
 * shrinks into that evening's bar, then one continuous zoom out to the town's winter and the whole wall; the worst
 * winter lights up and holds. Defaults come from config (hero night and season town).
 * `auto=0` waits for Space; `at=card|cell|row|wall|worst` holds one stage still (stills and checks).
 */
export function PullbackPage() {
  const cfg = useConfig()
  const [params] = useSearchParams()
  const town = params.get('town') || cfg.season.town
  const winter = params.get('winter') || cfg.season.winter
  const date = params.get('date') || cfg.demo.heroDate
  const crop = (params.get('crop') === 'mustard' ? 'mustard' : 'potato') as Crop
  const auto = params.get('auto') !== '0'
  const speedRaw = Number(params.get('speed'))
  const speed = Number.isFinite(speedRaw) && speedRaw > 0 ? Math.min(4, Math.max(0.1, speedRaw)) : 1
  const ms = (x: number) => x / speed
  const atParam = params.get('at')
  const at: Stage | null = atParam && ['card', 'cell', 'row', 'wall', 'worst'].includes(atParam) ? (atParam as Stage) : null
  const demoTown = town === cfg.season.town && winter === cfg.season.winter

  const wall = useAsync(getWall, 'wall')
  const season = useAsync(() => getSeason(town, winter), `${town}_${winter}`)
  const card = useAsync(
    () => getSeasonCard({ town, winter, crop, date, farmerId: cfg.season.farmerIds[crop] }),
    demoTown ? `${town}_${winter}/${crop}/${date}` : null,
  )
  const { ref, width } = useWidth<HTMLDivElement>(1800)
  const L = useMemo(() => (wall.data ? computeWallLayout(wall.data, { width, wide: true }) : null), [wall.data, width])
  const svgRef = useRef<SVGSVGElement | null>(null)
  const raf = useRef<number | null>(null)
  const timers = useRef<number[]>([])
  const [stage, setStage] = useState<Stage>('card')
  const [vb, setVb] = useState<Box | null>(null)

  // No scrollbars while recording.
  useEffect(() => {
    const html = document.documentElement
    const prev = html.style.overflow
    html.style.overflow = 'hidden'
    return () => {
      html.style.overflow = prev
    }
  }, [])

  const row = season.data?.nights.find((n) => n.date === date) ?? null
  const c = card.data?.card
  const morning =
    c?.alert && c.truth
      ? {
          observedTminC: c.truth.observedTminC,
          coldNight: c.truth.frostRisk,
          chancePct: c.alert.chancePct,
          band: c.alert.band,
          sourceLabel: c.truth.sourceLabel ?? c.truth.source,
        }
      : row
        ? { observedTminC: row.observedTminC, coldNight: row.frostObserved, chancePct: row.chancePct, band: row.band, sourceLabel: row.truthSource ?? null }
        : null

  const boxes = useMemo(() => {
    if (!L) return null
    const cell = cellBox(L, town, winter, date)
    const r = findRow(L, town, winter)
    if (!cell || !r) return null
    const rowW = L.labelW + L.span * L.cellW
    return {
      cell: fit(L, cell.x + cell.w / 2, cell.y + cell.h / 2, cell.w * 22, cell.h * 4),
      row: fit(L, r.x + rowW / 2, r.y + L.rowH / 2, rowW * 1.08, L.rowH * 8),
      wall: { x: -12, y: -12, w: L.width + 24, h: L.height + 24 },
    }
  }, [L, town, winter, date])

  const animate = useCallback((from: Box, to: Box, dur: number) => {
    return new Promise<void>((resolve) => {
      if (raf.current) cancelAnimationFrame(raf.current)
      const t0 = performance.now()
      const step = (now: number) => {
        const p = Math.min(1, (now - t0) / dur)
        const e = ease(p)
        const w = from.w * Math.pow(to.w / from.w, e)
        const h = from.h * Math.pow(to.h / from.h, e)
        const cx = from.x + from.w / 2 + (to.x + to.w / 2 - (from.x + from.w / 2)) * e
        const cy = from.y + from.h / 2 + (to.y + to.h / 2 - (from.y + from.h / 2)) * e
        svgRef.current?.setAttribute('viewBox', vbOf({ x: cx - w / 2, y: cy - h / 2, w, h }))
        if (p < 1) raf.current = requestAnimationFrame(step)
        else {
          setVb(to)
          resolve()
        }
      }
      raf.current = requestAnimationFrame(step)
    })
  }, [])

  const run = useCallback(() => {
    if (!boxes) return
    timers.current.forEach((t) => clearTimeout(t))
    timers.current = []
    if (raf.current) cancelAnimationFrame(raf.current)
    setVb(boxes.cell)
    svgRef.current?.setAttribute('viewBox', vbOf(boxes.cell))
    setStage('card')
    const T = TIMELINE
    let t = ms(T.holdCard)
    const at = (when: number, f: () => void) => timers.current.push(window.setTimeout(f, when))
    at(t, () => setStage('cell'))
    t += ms(T.shrink + T.holdCell)
    const toRow = ms(T.toRow)
    at(t, () => {
      setStage('row')
      void animate(boxes.cell, boxes.row, toRow)
    })
    t += toRow + ms(T.holdRow)
    const toWall = ms(T.toWall)
    at(t, () => {
      setStage('wall')
      void animate(boxes.row, boxes.wall, toWall)
    })
    t += toWall + ms(T.holdWall)
    at(t, () => setStage('worst'))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [boxes, animate, speed])

  useEffect(() => {
    if (!boxes) return
    if (at) {
      setStage(at)
      setVb(at === 'card' || at === 'cell' ? boxes.cell : at === 'row' ? boxes.row : boxes.wall)
      return
    }
    setVb(boxes.cell)
    if (auto) run()
  }, [boxes, auto, run, at])

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === ' ' || e.key === 'Enter' || e.key === 'r') {
        e.preventDefault()
        run()
      }
    }
    window.addEventListener('keydown', onKey)
    return () => {
      window.removeEventListener('keydown', onKey)
      timers.current.forEach((t) => clearTimeout(t))
      if (raf.current) cancelAnimationFrame(raf.current)
    }
  }, [run])

  const w = wall.data
  const strip = w?.strips.find((s) => s.town === town && s.winter === winter) ?? null
  const worst = w?.byWinter.find((b) => b.winter === w.worstWinter)
  const place = season.data?.name ?? strip?.name ?? townLabel(town)
  const showWall = stage !== 'card'
  const fade = (on: boolean, dur = 600): React.CSSProperties => ({ opacity: on ? 1 : 0, transition: `opacity ${ms(dur)}ms ease-out` })

  return (
    <div className="relative h-dvh w-full overflow-hidden bg-page" style={{ textRendering: 'geometricPrecision' }}>
      <div className="absolute inset-x-[4%] top-[5%] z-10">
        <div style={fade(stage === 'row', 500)} aria-hidden={stage !== 'row'}>
          {strip ? <p className="text-[32px] font-bold tracking-[-0.02em] text-ink">{stripSummary(strip)}</p> : null}
        </div>
        <div className="absolute inset-x-0 top-0" style={fade(stage === 'wall' || stage === 'worst', 700)} aria-hidden={!(stage === 'wall' || stage === 'worst')}>
          {w ? <WallTotals wall={w} wide /> : null}
          {worst ? (
            <p className="mt-3 text-[24px] text-ink" style={fade(stage === 'worst', 500)}>
              <b>Worst winter: {worst.winter.replace('-', '–')}.</b> Caught <b className="text-accent">{ofText(worst.caught, worst.coldNights)}</b> cold
              nights; {worst.missed} missed. Shown, not hidden.
            </p>
          ) : null}
        </div>
      </div>

      <div ref={ref} className="absolute inset-x-[4%] bottom-[5%] top-[25%] flex items-center overflow-hidden">
        {w && L && vb ? (
          <div className="w-full" style={fade(showWall, 500)}>
            <WallSvg
              ref={svgRef}
              wall={w}
              layout={L}
              viewBox={vbOf(vb)}
              mark={{ town, winter, date }}
              current={stage === 'row' || stage === 'cell' ? { town, winter } : null}
              highlightWorst={stage === 'worst'}
              title="The wall"
            />
          </div>
        ) : wall.error ? (
          <RetryLine message="Could not load the wall." onRetry={wall.reload} />
        ) : null}
        {/* The card sits over the wall box, centred where the evening's bar is, and shrinks into it. */}
        <div
          className="pointer-events-none absolute inset-0 z-20 flex items-center justify-center"
          style={{
            opacity: stage === 'card' ? 1 : 0,
            transform: stage === 'card' ? 'scale(1)' : 'scale(0.04)',
            transition: `opacity ${ms(TIMELINE.shrink)}ms ease-in, transform ${ms(TIMELINE.shrink)}ms cubic-bezier(0.4, 0, 0.2, 1)`,
          }}
          aria-hidden={stage !== 'card'}
        >
          <div className="w-[460px]">
            {morning ? <HeroMorning date={date} place={place} thresholdC={season.data?.thresholdC ?? null} {...morning} /> : null}
            <p className="mt-3 text-center text-sm font-semibold text-accent">Replay · real forecast of {fmtLongDate(date)}</p>
          </div>
        </div>
      </div>

      <button
        type="button"
        onClick={run}
        className="absolute bottom-3 right-3 z-30 inline-flex min-h-12 items-center gap-2 rounded-full px-4 text-sm font-semibold text-muted opacity-0 hover:opacity-100 focus-visible:opacity-100"
      >
        <ReplayIcon size={16} strokeWidth={2.4} />
        Play again
      </button>
    </div>
  )
}
