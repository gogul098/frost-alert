import { forwardRef, useEffect, useMemo, useRef, useState, type KeyboardEvent, type ReactNode } from 'react'
import { BAND } from '../lib/bands'
import { addDays, datesBetween } from '../lib/dates'
import { countCodes, decode, groupWall, offsetOf, ofText, wallSpan, type Wall, type WallStrip, type WinterGroup } from '../lib/wall'
import type { Band, Outcome } from '../types'

// THE WALL. Every town-winter strip on one screen, lined up by date so cold spells read as columns.
// Marks (docs/design-system.md): caught = solid bar in the call's colour; missed = dark tick taller than the row
// (the ring of the big strip); false alarm = hollow outline; quiet nights = the pale row itself; gaps = page colour.

const C = {
  quiet: '#CFE5E9',
  page: '#F3F5F8',
  ink: '#0E1726',
  muted: '#5B6676',
  line: '#E2E7EE',
  accent: '#3730A3',
  accentTint: '#EEF0FA',
  white: '#FFFFFF',
}

export interface RowBox {
  strip: WallStrip
  x: number
  y: number
  barsX: number
  offset: number
}

export interface GroupBox {
  group: WinterGroup
  x: number
  y: number
  w: number
  h: number
  rows: RowBox[]
}

export interface WallLayout {
  width: number
  height: number
  cellW: number
  rowH: number
  labelW: number
  headerH: number
  span: number
  wide: boolean
  mini: boolean
  /** One winter per row on a laptop. Marks stay the plain ones the key describes (no stars). */
  single: boolean
  groups: GroupBox[]
  months: { label: string; offset: number }[]
}

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

/**
 * `wide` is the laptop drawing (full town names, larger type). It is two winters side by side unless `cols: 1`, which
 * gives each winter the full width, one below the other. `newestFirst` puts the latest winter at the top.
 */
export function computeWallLayout(
  wall: Wall,
  opts: { width: number; wide?: boolean; worstFirst?: boolean; mini?: boolean; cols?: 1 | 2; newestFirst?: boolean },
): WallLayout {
  const mini = Boolean(opts.mini)
  const wide = Boolean(opts.wide) || mini
  const groups = groupWall(wall, Boolean(opts.worstFirst), Boolean(opts.newestFirst))
  const span = Math.max(1, wallSpan(wall))
  const cols = wide ? (mini ? 2 : (opts.cols ?? 2)) : 1
  const single = wide && cols === 1
  const gapX = mini ? 24 : wide ? 56 : 0
  const colW = (opts.width - gapX * (cols - 1)) / cols
  const labelW = mini ? 0 : wide ? 128 : Math.round(Math.min(96, Math.max(70, colW * 0.2)))
  const cellW = (colW - labelW) / span
  const rowH = mini ? Math.max(3, Math.round(cellW * 1.1)) : wide ? Math.min(16, Math.max(8, Math.round(cellW * 1.3))) : 9
  const rowGap = mini ? 1.5 : wide ? 3 : 2
  const headerH = mini ? 24 : wide ? 44 : 50
  const groupGap = mini ? 18 : single ? 64 : wide ? 40 : 22
  const placed: GroupBox[] = []
  const colY = Array.from({ length: cols }, () => 0)
  groups.forEach((g, i) => {
    const col = i % cols
    const x = col * (colW + gapX)
    const y = colY[col]
    const rows = g.strips.map((s, r) => ({
      strip: s,
      x,
      y: y + headerH + r * (rowH + rowGap),
      barsX: x + labelW,
      offset: offsetOf(s),
    }))
    const h = headerH + g.strips.length * (rowH + rowGap)
    placed.push({ group: g, x, y, w: colW, h, rows })
    colY[col] = y + h + groupGap
  })
  // Month ticks come from the calendar (1 Dec onwards), not from the data.
  const start = `${(groups[0]?.winter ?? '2000-01').slice(0, 4)}-12-01`
  const months: { label: string; offset: number }[] = []
  datesBetween(start, addDays(start, span - 1)).forEach((d, i) => {
    if (d.endsWith('-01') && i <= span - 4) months.push({ label: MONTHS[Number(d.slice(5, 7)) - 1], offset: i })
  })
  return { width: opts.width, height: Math.max(...colY) - groupGap, cellW, rowH, labelW, headerH, span, wide, mini, single, groups: placed, months }
}

export function findRow(layout: WallLayout, town: string, winter: string): RowBox | null {
  for (const g of layout.groups) for (const r of g.rows) if (r.strip.town === town && r.strip.winter === winter) return r
  return null
}

function indexOfDate(strip: WallStrip, date: string): number {
  if (!strip.firstDate) return 0
  let i = 0
  for (let d = strip.firstDate; d < date && i < 400; d = addDays(d, 1)) i++
  return i
}

/** The box of one evening in wall coordinates (for the pull-back zoom). */
export function cellBox(layout: WallLayout, town: string, winter: string, date: string) {
  const r = findRow(layout, town, winter)
  if (!r || !r.strip.firstDate) return null
  const i = indexOfDate(r.strip, date)
  return { x: r.barsX + (r.offset + i) * layout.cellW, y: r.y, w: layout.cellW, h: layout.rowH }
}

function FrostStar({ cx, cy, r, color }: { cx: number; cy: number; r: number; color: string }) {
  const d = [0, 60, 120]
    .map((a) => {
      const rad = (a * Math.PI) / 180
      const dx = r * Math.sin(rad)
      const dy = r * Math.cos(rad)
      return `M${(cx - dx).toFixed(2)},${(cy - dy).toFixed(2)}L${(cx + dx).toFixed(2)},${(cy + dy).toFixed(2)}`
    })
    .join('')
  return <path d={d} stroke={color} strokeWidth={r * 0.32} strokeLinecap="round" />
}

/** Town names that fit the label column: "New Delhi Safdarjung" becomes "Delhi Safdarjung", then "Delhi Safdarj…". */
export function shortName(name: string, maxChars: number): string {
  const n = name.replace(/^New Delhi /, 'Delhi ')
  return n.length <= maxChars ? n : `${n.slice(0, Math.max(1, maxChars - 1)).trimEnd()}…`
}

function RowMarks({ row, L, mark, current }: { row: RowBox; L: WallLayout; mark?: string | null; current: boolean }) {
  const { strip } = row
  const cw = L.cellW
  const h = L.rowH
  const big = cw >= 6 && !L.single
  const x0 = row.barsX + row.offset * cw
  const els: ReactNode[] = [<rect key="bg" x={x0} y={row.y} width={strip.codes.length * cw} height={h} fill={C.quiet} />]
  for (let i = 0; i < strip.codes.length; i++) {
    const ch = strip.codes[i]
    if (ch === 'g') continue
    const x = x0 + i * cw
    const d = decode(ch)
    if (!d.outcome || !d.band) {
      els.push(<rect key={i} x={x} y={row.y} width={cw} height={h} fill={C.page} />)
    } else if (d.outcome === 'hit') {
      els.push(<rect key={i} x={x} y={row.y} width={cw} height={h} fill={BAND[d.band].hex} />)
      if (big) els.push(<FrostStar key={`s${i}`} cx={x + cw / 2} cy={row.y + h / 2} r={Math.min(cw, h) * 0.3} color={d.band === 'amber' ? C.ink : C.white} />)
    } else if (d.outcome === 'falseAlarm') {
      const sw = Math.max(0.8, Math.min(cw, h) * 0.22)
      els.push(
        <rect key={i} x={x + sw / 2} y={row.y + sw / 2} width={Math.max(0.1, cw - sw)} height={h - sw} fill={C.white} stroke={BAND[d.band].hex} strokeWidth={sw} />,
      )
    } else {
      const over = big ? 2 : L.mini ? 1 : 2.5
      els.push(<rect key={i} x={x - (big ? 1 : 0.4)} y={row.y - over} width={cw + (big ? 2 : 0.8)} height={h + over * 2} fill={C.ink} rx={big ? 1.5 : 0} />)
      if (big) {
        els.push(<rect key={`m${i}`} x={x + 0.7} y={row.y} width={cw - 1.4} height={h} fill={BAND.green.hex} />)
        els.push(<FrostStar key={`s${i}`} cx={x + cw / 2} cy={row.y + h / 2} r={Math.min(cw, h) * 0.3} color={C.white} />)
      }
    }
  }
  if (mark) {
    const i = indexOfDate(strip, mark)
    const pad = big ? 2.5 : 1.5
    els.push(
      <rect key="mark" x={x0 + i * cw - pad} y={row.y - pad - 1} width={cw + pad * 2} height={h + pad * 2 + 2} fill="none" stroke={C.accent} strokeWidth={big ? 2 : 1.4} rx={2} />,
    )
  }
  return (
    <>
      {current ? <rect x={row.x - 4} y={row.y - 2} width={L.labelW + L.span * cw + 8} height={h + 4} rx={3} fill={C.accentTint} /> : null}
      {L.mini ? null : (
      <text
        x={row.x + L.labelW - (L.wide ? 10 : 6)}
        y={row.y + h / 2}
        dominantBaseline="central"
        textAnchor="end"
        fontSize={L.wide ? Math.min(11, L.rowH + 2) : 8}
        fontWeight={current ? 700 : 500}
        fill={current ? C.accent : C.muted}
      >
        {L.wide ? strip.name : shortName(strip.name, Math.floor((L.labelW - 6) / 4.3))}
      </text>
      )}
      {els}
    </>
  )
}

/** Pure SVG of the wall at a given layout. The pull-back zoom animates its viewBox through the ref. */
export const WallSvg = forwardRef<
  SVGSVGElement,
  {
    wall: Wall
    layout: WallLayout
    mark?: { town: string; winter: string; date: string } | null
    current?: { town: string; winter: string } | null
    highlightWorst?: boolean
    onPick?: (town: string, winter: string) => void
    onHover?: (s: WallStrip | null) => void
    className?: string
    title: string
    viewBox?: string
  }
>(function WallSvg({ layout: L, mark, current, highlightWorst, onPick, onHover, className, title, viewBox }, ref) {
  const rows = useMemo(() => L.groups.flatMap((g) => g.rows), [L])
  const indexOf = useMemo(() => new Map(rows.map((r, i) => [`${r.strip.town}_${r.strip.winter}`, i])), [rows])
  const [focusIdx, setFocusIdx] = useState(0)
  const rowRefs = useRef<(SVGGElement | null)[]>([])

  function onKey(e: KeyboardEvent<SVGGElement>, i: number) {
    let next = i
    if (e.key === 'ArrowDown') next = Math.min(rows.length - 1, i + 1)
    else if (e.key === 'ArrowUp') next = Math.max(0, i - 1)
    else if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault()
      onPick?.(rows[i].strip.town, rows[i].strip.winter)
      return
    } else return
    e.preventDefault()
    setFocusIdx(next)
    rowRefs.current[next]?.focus()
  }

  return (
    <svg
      ref={ref}
      viewBox={viewBox ?? `0 0 ${L.width} ${L.height}`}
      width="100%"
      className={className}
      role="group"
      aria-label={title}
      data-layout={L.mini ? 'mini' : L.wide ? 'wide' : 'phone'}
      style={{ display: 'block', overflow: viewBox ? 'hidden' : 'visible', textRendering: 'geometricPrecision' }}
      onMouseLeave={() => onHover?.(null)}
    >
      {L.groups.map((g) => {
        const t = g.group.totals
        const worstOn = Boolean(highlightWorst && g.group.worst)
        const barsLeft = g.x + L.labelW
        return (
          <g key={g.group.winter}>
            {worstOn ? (
              <rect x={g.x - 8} y={g.y - 8} width={g.w + 16} height={g.h + 12} rx={10} fill="none" stroke={C.accent} strokeWidth={2} className="wall-worst" />
            ) : null}
            <text x={g.x} y={g.y + (L.mini ? 11 : L.wide ? 15 : 12)} fontSize={L.mini ? 11.5 : L.wide ? 16 : 13} fontWeight={700} fill={C.ink}>
              Winter {g.group.winter.replace('-', '–')}
              {worstOn ? ' · worst' : ''}
            </text>
            {t ? (
              <text
                x={L.wide ? g.x + g.w : g.x}
                y={g.y + (L.mini ? 11 : L.wide ? 15 : 27)}
                textAnchor={L.wide ? 'end' : 'start'}
                fontSize={L.mini ? 10 : L.wide ? 12.5 : 10.5}
                fill={worstOn ? C.accent : C.muted}
                fontWeight={worstOn ? 700 : 500}
              >
                {L.mini ? `${ofText(t.caught, t.coldNights)} caught` : `${ofText(t.caught, t.coldNights)} cold nights caught · ${t.missed} missed · ${t.falseAlarms} false`}
              </text>
            ) : null}
            {(L.mini ? [] : L.months).map((m) => (
              <g key={m.label} aria-hidden="true">
                <line
                  x1={barsLeft + m.offset * L.cellW}
                  x2={barsLeft + m.offset * L.cellW}
                  y1={g.y + L.headerH - 6}
                  y2={g.y + g.h}
                  stroke={C.line}
                  strokeWidth={1}
                />
                <text x={barsLeft + m.offset * L.cellW + 2} y={g.y + L.headerH - 9} fontSize={L.wide ? 10 : 8} fill={C.muted}>
                  {m.label}
                </text>
              </g>
            ))}
            {g.rows.map((r) => {
              const s = r.strip
              const i = indexOf.get(`${s.town}_${s.winter}`) ?? 0
              const isCur = Boolean(current && current.town === s.town && current.winter === s.winter)
              const markDate = mark && mark.town === s.town && mark.winter === s.winter ? mark.date : null
              return (
                <g
                  key={s.town}
                  ref={(el) => {
                    rowRefs.current[i] = el
                  }}
                  role={onPick ? 'button' : undefined}
                  tabIndex={onPick ? (i === focusIdx ? 0 : -1) : undefined}
                  aria-label={`${s.name}, winter ${s.winter}: ${s.coldNights} cold nights, ${s.caught} caught, ${s.missed} missed, ${s.falseAlarms} false alarms.${onPick ? ' Open this winter.' : ''}`}
                  onClick={() => onPick?.(s.town, s.winter)}
                  onKeyDown={(e) => onKey(e, i)}
                  onMouseEnter={() => onHover?.(s)}
                  onFocus={() => {
                    setFocusIdx(i)
                    onHover?.(s)
                  }}
                  className="wall-row"
                  style={{ cursor: onPick ? 'pointer' : undefined }}
                >
                  <rect x={r.x} y={r.y - 1} width={g.w} height={L.rowH + 2} fill="transparent" />
                  <RowMarks row={r} L={L} mark={markDate} current={isCur} />
                </g>
              )
            })}
          </g>
        )
      })}
    </svg>
  )
})

/** Width of an element, kept up to date. */
export function useWidth<T extends HTMLElement>(fallback = 380) {
  const ref = useRef<T | null>(null)
  const [w, setW] = useState(fallback)
  useEffect(() => {
    const el = ref.current
    if (!el) return
    if (el.clientWidth) setW(el.clientWidth)
    if (typeof ResizeObserver === 'undefined') return
    const ro = new ResizeObserver(([e]) => {
      const nw = Math.round(e.contentRect.width)
      if (nw) setW(nw)
    })
    ro.observe(el)
    return () => ro.disconnect()
  }, [])
  return { ref, width: w }
}

/** One wall mark as a small picture, for the legend and the "How to read this" key. Same shapes as RowMarks. */
export function WallGlyph({ outcome, band = 'red', size = 12 }: { outcome: Outcome | null; band?: Band; size?: number }) {
  const h = (size * 14) / 12
  return (
    <svg width={size} height={h} viewBox="0 0 12 14" aria-hidden="true" focusable="false" className="shrink-0">
      {outcome === 'hit' ? <rect x="0" y="2" width="12" height="10" fill={BAND[band].hex} /> : null}
      {outcome === 'miss' ? <rect x="3" y="0" width="6" height="14" fill={C.ink} /> : null}
      {outcome === 'falseAlarm' ? <rect x="1" y="3" width="10" height="8" fill="#fff" stroke={BAND[band].hex} strokeWidth="2" /> : null}
      {outcome === 'quiet' ? <rect x="0" y="2" width="12" height="10" fill={C.quiet} /> : null}
      {outcome === null ? <rect x="0.5" y="2.5" width="11" height="9" fill={C.page} stroke={C.line} strokeWidth="1" /> : null}
    </svg>
  )
}

export function WallLegend({ big = false }: { big?: boolean }) {
  const items: [Outcome | null, Band, string][] = [
    ['hit', 'red', 'caught: solid'],
    ['miss', 'red', 'missed: dark tick'],
    ['falseAlarm', 'amber', 'false alarm: hollow'],
    ['quiet', 'red', 'quiet night: pale row'],
    [null, 'red', 'gap: no forecast archived'],
  ]
  return (
    <p className={`flex flex-wrap items-center gap-x-3 gap-y-1 text-ink-2 ${big ? 'text-sm' : 'text-[11px]'}`}>
      {items.map(([o, b, text]) => (
        <span key={text} className="inline-flex items-center gap-1">
          <WallGlyph outcome={o} band={b} />
          {text}
        </span>
      ))}
      <span>Bar colour: our evening call.</span>
    </p>
  )
}

/** The headline numbers over the wall, straight from wall.json totals. */
export function WallTotals({
  wall,
  wide = false,
  testLine = true,
  size = wide ? 'lg' : 'sm',
}: {
  wall: Wall
  wide?: boolean
  testLine?: boolean
  size?: 'sm' | 'md' | 'lg'
}) {
  const t = wall.totals
  const towns = new Set(wall.strips.map((s) => s.town)).size
  const winters = new Set(wall.strips.map((s) => s.winter)).size
  const items: [string, number][] = [
    ['evenings', t.nights],
    ['cold nights', t.coldNights],
    ['caught', t.caught],
    ['missed', t.missed],
    ['false alarms', t.falseAlarms],
  ]
  return (
    <div>
      <dl className={`grid grid-cols-5 ${size === 'lg' ? 'max-w-[980px] gap-3' : size === 'md' ? 'gap-2' : 'gap-1.5'}`}>
        {items.map(([label, v]) => (
          <div key={label} className={`rounded-btn bg-surface ring-1 ring-line ${size === 'lg' ? 'px-4 py-3' : size === 'md' ? 'px-3 py-2.5' : 'px-1.5 py-2'}`}>
            <dd
              className={`font-bold leading-none tracking-[-0.02em] tabular ${
                size === 'lg' ? 'text-[40px]' : size === 'md' ? 'text-[26px]' : 'text-[17px] min-[400px]:text-[20px]'
              }`}
            >
              {v.toLocaleString('en-IN')}
            </dd>
            <dt
              className={`mt-1 font-semibold leading-tight text-ink-2 ${
                size === 'lg' ? 'text-base' : size === 'md' ? 'text-xs' : 'text-[10px] min-[400px]:text-[10.5px]'
              }`}
            >
              {label}
            </dt>
          </div>
        ))}
      </dl>
      <p className={`mt-2 text-ink-2 ${size === 'lg' ? 'text-base' : size === 'md' ? 'text-sm' : 'text-xs'}`}>
        {towns} towns, {winters} winters.{testLine ? ' Each town-winter was scored by a model that never saw that town or that winter.' : ''} An alert is amber
        or red: a frost risk of {Math.round(wall.amberLine * 100)}% or more. A cold night: station air at {wall.thresholdC} °C or below.
      </p>
    </div>
  )
}

export function stripSummary(s: WallStrip): string {
  const c = countCodes(s.codes)
  return `${s.name}, ${s.winter.replace('-', '–')}: ${ofText(s.caught, s.coldNights)} cold nights caught, ${s.missed} missed, ${s.falseAlarms} false ${s.falseAlarms === 1 ? 'alarm' : 'alarms'} in ${c.evenings} evenings.`
}
