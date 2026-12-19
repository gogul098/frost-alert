import { useId } from 'react'
import { BAND } from '../lib/bands'
import { fmtDate } from '../lib/dates'
import { OUTCOME_LABEL, describeCell, exampleCells, markFor, type Cell, type Counters } from '../lib/season'
import type { Wall } from '../lib/wall'
import type { Band, Outcome } from '../types'
import { FrostMark } from './Icons'
import { WallGlyph } from './Wall'

// "How to read this": the four outcomes as a 2 × 2 a first-time reader gets in five seconds.
// Rows are what we said that evening, columns what the station read next morning. Every count comes from the data
// already on screen (wall.json totals, or the strip's own counters); none is typed in here.

export interface OutcomeCounts {
  caught: number
  missed: number
  falseAlarms: number
  quiet: number
}

/** The four counts for the whole wall, from wall.json totals. Quiet nights are the evenings left over. */
export function wallOutcomeCounts(wall: Wall): OutcomeCounts {
  const t = wall.totals
  return { caught: t.caught, missed: t.missed, falseAlarms: t.falseAlarms, quiet: t.nights - t.caught - t.missed - t.falseAlarms }
}

/** The four counts for one strip, from the same counters as its tiles. */
export function stripOutcomeCounts(c: Counters): OutcomeCounts {
  return { caught: c.hits, missed: c.misses, falseAlarms: c.falseAlarms, quiet: c.quiet }
}

/** "all 20 towns and 4 winters", from the strips in wall.json. */
export function wallScope(wall: Wall): string {
  const n = (k: 'town' | 'winter') => new Set(wall.strips.map((s) => s[k])).size
  return `all ${n('town')} towns and ${n('winter')} winters`
}

type Marks = 'wall' | 'strip'

const COUNT: Record<Outcome, keyof OutcomeCounts> = { hit: 'caught', falseAlarm: 'falseAlarms', miss: 'missed', quiet: 'quiet' }
const ROWS: [string, string, Outcome[]][] = [
  ['We warned', '(amber or red)', ['hit', 'falseAlarm']],
  ['We said nothing to do', '(green)', ['miss', 'quiet']],
]

/** The real mark the grid uses for an outcome: a wall bar, or a strip square with the frost mark on cold mornings. */
function Mark({ marks, outcome, band, small }: { marks: Marks; outcome: Outcome; band: Band; small: boolean }) {
  if (marks === 'wall') return <WallGlyph outcome={outcome} band={band} size={small ? 12 : 14} />
  return (
    <span className={`sq inline-grid shrink-0 ${small ? 'size-4' : 'size-5'}`} data-mark={markFor(outcome)} data-band={band}>
      {outcome === 'hit' || outcome === 'miss' ? <FrostMark size={0} className="h-[46%] w-[46%]" /> : null}
    </span>
  )
}

/** The 2 × 2 itself: a real table, so a screen reader reads each count with its row and column. */
function OutcomeTable({ counts, thresholdC, marks, scope, small }: { counts: OutcomeCounts; thresholdC: number; marks: Marks; scope: string; small: boolean }) {
  const t = `${thresholdC}\u00a0°C`
  const txt = small ? 'text-[11px]' : 'text-xs'
  return (
    <table className="w-full table-fixed border-separate border-spacing-1.5 text-left">
      <caption className={`caption-top px-1.5 text-left text-muted ${txt}`}>Counts for {scope}</caption>
      <thead className={`font-semibold leading-tight text-ink-2 ${txt}`}>
        <tr>
          <td className="w-[30%]" />
          <th scope="col" className="px-1 align-bottom">
            Station at {t} or below next morning
          </th>
          <th scope="col" className="px-1 align-bottom">
            Station above {t}
          </th>
        </tr>
      </thead>
      <tbody>
        {ROWS.map(([said, colour, outcomes]) => (
          <tr key={said}>
            <th scope="row" className={`pr-1 font-semibold leading-tight text-ink ${txt}`}>
              {said} <span className="font-normal text-ink-2">{colour}</span>
            </th>
            {outcomes.map((o) => (
              <td key={o} data-outcome={o} className={`rounded-btn bg-page align-top ring-1 ring-line ${small ? 'p-2' : 'p-2.5'}`}>
                <span className="grid gap-1 @lg:flex @lg:items-center @lg:gap-2">
                  <span className="flex items-center gap-1.5" aria-hidden="true">
                    {(said === 'We warned' ? (['amber', 'red'] as Band[]) : (['green'] as Band[])).map((b) => (
                      <Mark key={b} marks={marks} outcome={o} band={b} small={small} />
                    ))}
                  </span>
                  <span className={`font-semibold leading-tight text-ink ${small ? 'text-xs' : 'text-sm'}`}>{OUTCOME_LABEL[o]}</span>
                  <span data-count className={`font-bold leading-none tracking-[-0.02em] tabular @lg:ml-auto ${small ? 'text-[17px]' : 'text-[22px]'}`}>
                    {counts[COUNT[o]].toLocaleString('en-IN')}
                  </span>
                </span>
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  )
}

/**
 * The block over the first counts on #/score (full), and the compact key on #/wall, the laptop landing page and beside
 * the evening-by-evening grid. The full block defines a cold night and states the limit once.
 */
export function HowToRead({
  counts,
  thresholdC,
  marks,
  scope,
  compact = false,
  title = 'How to read this',
  headingLevel = 2,
  className = '',
}: {
  counts: OutcomeCounts
  thresholdC: number
  marks: Marks
  scope: string
  compact?: boolean
  title?: string
  headingLevel?: 2 | 3
  className?: string
}) {
  const id = useId()
  const H = headingLevel === 2 ? 'h2' : 'h3'
  const heading = (
    <H id={id} className={`eyebrow ${compact ? 'text-muted' : 'text-accent'}`}>
      {title}
    </H>
  )
  const table = (
    <div className="-mx-1.5">
      <OutcomeTable counts={counts} thresholdC={thresholdC} marks={marks} scope={scope} small={compact} />
    </div>
  )
  return (
    <section aria-labelledby={id} className={`@container ${compact ? '' : 'card p-4 @3xl:p-6'} ${className}`} data-howto={compact ? 'compact' : 'full'}>
      {compact ? (
        <>
          {heading}
          {table}
        </>
      ) : (
        <div className="grid gap-3 @3xl:grid-cols-[minmax(0,1fr)_minmax(0,1.35fr)] @3xl:items-center @3xl:gap-10">
          <div>
            {heading}
            <p className="mt-1.5 text-base text-ink">
              A cold night is a night when the weather station’s lowest air temperature was {thresholdC}&nbsp;°C or below.
            </p>
            <p className="mt-2 text-sm text-ink-2">
              These counts compare our evening call with the station’s thermometer. They do not say whether frost formed on any field.
            </p>
          </div>
          {table}
        </div>
      )}
    </section>
  )
}

/** One caught and one missed evening of the selected strip, in words, if the strip has them. */
export function WorkedExample({ cells, thresholdC }: { cells: Cell[]; thresholdC: number }) {
  const shown = exampleCells(cells)
  if (!shown.length) return null
  return (
    <section aria-labelledby="example-h">
      <h3 id="example-h" className="text-sm font-semibold">
        {shown.length === 2 ? 'Two evenings' : 'One evening'} from this winter, in words
      </h3>
      <ul className="mt-2 space-y-2">
        {shown.map((c) => {
          const band = c.band ?? 'green'
          const hit = c.outcome === 'hit'
          return (
            <li key={c.date} className="flex gap-3 rounded-btn bg-surface p-3 ring-1 ring-line">
              <span className="mt-0.5" aria-hidden="true">
                <Mark marks="strip" outcome={c.outcome!} band={band} small={false} />
              </span>
              <span className="min-w-0">
                <span className="block text-sm text-ink" data-sentence>
                  {describeCell(c, (b) => BAND[b].word, (d) => fmtDate(d, { year: true }))}
                </span>
                <span className="mt-1 block text-xs text-ink-2">
                  {hit ? 'We had warned' : 'We had said nothing to do'} ({BAND[band].word.toLowerCase()} is {band}) and the station was at{' '}
                  {thresholdC}&nbsp;°C or below, so it counts as {hit ? 'caught' : 'missed'}.
                </span>
              </span>
            </li>
          )
        })}
      </ul>
    </section>
  )
}
