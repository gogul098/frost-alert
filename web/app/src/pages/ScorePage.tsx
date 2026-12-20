import { useEffect, useMemo, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { getAccuracy, getDecember, getLive, getSeason, getSeasonIndex, getWall } from '../api'
import { HowToRead, WorkedExample, wallOutcomeCounts, wallScope } from '../components/HowToRead'
import { BandIcon, ChevronRight } from '../components/Icons'
import { ReliabilityChart } from '../components/ReliabilityChart'
import { BandBadge, RetryLine, Section, Segmented, Skeleton, Tag } from '../components/ui'
import { WallLegend, WallSvg, computeWallLayout, stripSummary, useWidth } from '../components/Wall'
import { WinterStrip } from '../components/WinterStrip'
import { BAND, bandRange, int, isFallback, obsC, stateName, townLabel } from '../lib/bands'
import { useConfig } from '../lib/config'
import { fmtDate, fmtTimeIst, fmtWinter, istDateOf } from '../lib/dates'
import { callMadeText } from '../lib/callMade'
import { useLines } from '../lib/lines'
import { useWide } from '../lib/useWide'
import { buildCells, countCells, markFor, missingNights } from '../lib/season'
import { useAsync, type AsyncState } from '../lib/useAsync'
import { ofText, type Wall, type WallStrip } from '../lib/wall'
import type { Accuracy, Band, December, LineEvidence, Live, ReliabilityBin, ScoreBlock, Season, SeasonIndex } from '../types'

type Scope = 'stations' | 'winters'

// Three tests appear on this page; each section says which one it shows, so counts from different tests are never read as
// disagreeing (e.g. a winter can be caught 2 of 27 on the wall and 1 of 27 with that winter held out alone).
const TESTS = {
  both: { label: 'Test: unseen town and unseen winter', note: 'Each town-winter scored by a model fitted without that town and without that winter.' },
  stations: { label: 'Test: unseen town', note: 'Each town scored by a model fitted without that town; its winters were seen.' },
  winters: { label: 'Test: unseen winter', note: 'Each winter scored by a model fitted without that winter; its towns were seen.' },
} as const

function TestNote({ test }: { test: keyof typeof TESTS }) {
  return (
    <p className="mb-3 flex flex-wrap items-baseline gap-x-2 gap-y-1 text-xs text-ink-2">
      <span className="rounded-full bg-accent-tint px-2 py-0.5 font-semibold text-accent">{TESTS[test].label}</span>
      <span>{TESTS[test].note}</span>
    </p>
  )
}

function Select({ label, value, options, onChange }: { label: string; value: string; options: { value: string; label: string }[]; onChange: (v: string) => void }) {
  return (
    <label className="block">
      <span className="eyebrow text-muted">{label}</span>
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="mt-1 block min-h-12 w-full appearance-none rounded-btn border border-line-strong bg-surface bg-[length:16px] bg-[right_12px_center] bg-no-repeat px-3 pr-9 text-base font-semibold text-ink"
        style={{
          backgroundImage:
            "url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%235B6676' stroke-width='2.2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='m5 9 7 7 7-7'/%3E%3C/svg%3E\")",
        }}
      >
        {options.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
    </label>
  )
}

// ------------------------------------------------------------------ U1: the wall
function WallSection({
  wall,
  current,
  onPick,
  wide = false,
}: {
  wall: Wall
  current: { town: string; winter: string }
  onPick: (town: string, winter: string) => void
  wide?: boolean
}) {
  const [worstFirst, setWorstFirst] = useState(false)
  const [hover, setHover] = useState<WallStrip | null>(null)
  const { ref, width } = useWidth<HTMLDivElement>(356)
  const layout = useMemo(() => computeWallLayout(wall, { width, worstFirst, wide, cols: 1, newestFirst: true }), [wall, width, worstFirst, wide])
  const worst = wall.byWinter.find((b) => b.winter === wall.worstWinter)
  return (
    <section aria-labelledby="wall-h" className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-3">
        <div className="min-w-0">
          <h2 id="wall-h" className="text-h2 font-bold">
            Every town and winter
          </h2>
          {/* Caught, missed, false alarm and quiet night are counted in the 2 × 2 above; this line adds the two totals it lacks. */}
          <p className="mt-1 text-base text-ink-2" data-testid="wall-line">
            <b className="tabular text-ink">{wall.totals.nights.toLocaleString('en-IN')}</b> evenings,{' '}
            <b className="tabular text-ink">{wall.totals.coldNights.toLocaleString('en-IN')}</b> of them cold nights. An alert is amber or red: a frost risk of{' '}
            {Math.round(wall.amberLine * 100)}% or more.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setWorstFirst((v) => !v)}
            aria-pressed={worstFirst}
            className={`btn min-h-11 px-4 text-sm ${worstFirst ? 'bg-ink text-white' : 'bg-surface text-ink'}`}
          >
            {worstFirst ? 'Show the latest winter first' : 'Show the worst winter'}
          </button>
          <Link to="/wall" className="btn min-h-11 bg-surface px-4 text-sm text-ink">
            Full screen
          </Link>
        </div>
      </div>
      {/* The key comes before the chart, not after it. */}
      <div className="rounded-btn bg-page px-4 py-3">
        <WallLegend big={wide} />
      </div>
      {worstFirst && worst ? (
        <p key="worst" className="animate-rise rounded-btn bg-accent-tint px-4 py-3 text-base text-ink" role="status">
          <b>Worst winter: {worst.winter.replace('-', '–')}.</b> We caught{' '}
          <b className="tabular text-accent">{ofText(worst.caught, worst.coldNights)}</b> cold nights and missed{' '}
          <b className="tabular">{worst.missed}</b>, with {worst.falseAlarms} false {worst.falseAlarms === 1 ? 'alarm' : 'alarms'}. It is at the top.
        </p>
      ) : null}
      <div>
        <p className="mb-3 min-h-9 text-sm text-ink-2" aria-live="polite">
          {hover ? stripSummary(hover) : `One winter at a time, the latest first. Every row is one town, one bar per evening. ${wide ? 'Click' : 'Tap'} a row to open it.`}
        </p>
        <div ref={ref}>
          <WallSvg
            wall={wall}
            layout={layout}
            current={current}
            highlightWorst={worstFirst}
            onPick={onPick}
            onHover={setHover}
            title={`The wall: ${wall.totals.nights} evenings, ${wall.strips.length} town-winters`}
          />
        </div>
      </div>
      <TestNote test="both" />
    </section>
  )
}

// ------------------------------------------------------------------ one winter, evening by evening
function StripSection({ town, winter, autoPlay }: { town: string; winter: string; autoPlay: boolean }) {
  const nav = useNavigate()
  const [, setParams] = useSearchParams()
  const season = useAsync(() => getSeason(town, winter), `${town}_${winter}`)
  const s = season.data
  const cells = useMemo(() => (s ? buildCells(s.nights) : []), [s])
  const totals = useMemo(() => countCells(cells), [cells])
  const missing = useMemo(() => (s ? missingNights(s.winter, s.nights) : 0), [s])
  const towns = s?.availableTowns?.length ? s.availableTowns : [town]
  const winters = s?.availableWinters?.length ? s.availableWinters : [winter]
  const place = s?.name ?? townLabel(town)
  const set = (k: 'town' | 'winter', v: string) =>
    setParams((p) => {
      p.set(k, v)
      p.delete('play')
      return p
    })

  return (
    <section id="strip" className="scroll-mt-20 space-y-4" aria-labelledby="strip-h">
      <div>
        <h2 id="strip-h" className="text-h2 font-bold">
          One winter, evening by evening
        </h2>
        <p className="mt-1 text-sm text-muted">Each square is that evening’s call, made with only that day’s forecast, and the station’s reading next morning.</p>
      </div>
      <div className="grid grid-cols-2 gap-3">
        <Select label="Town" value={town} options={towns.map((t) => ({ value: t, label: t === s?.town ? s.name : townLabel(t) }))} onChange={(v) => set('town', v)} />
        <Select label="Winter" value={winter} options={winters.map((w) => ({ value: w, label: w.replace('-', '–') }))} onChange={(v) => set('winter', v)} />
      </div>
      {season.loading && !s ? (
        <Skeleton className="h-96" />
      ) : season.error && !s ? (
        <RetryLine message="Could not load this winter’s strip." onRetry={season.reload} />
      ) : s ? (
        <>
          <WinterStrip
            cells={cells}
            onOpen={(date) => nav(`/night/${date}?town=${s.town}&winter=${s.winter}`)}
            autoPlay={autoPlay}
            placeLabel={`${place}, ${s.winter.replace('-', '–')}`}
            missing={missing}
            thresholdC={s.thresholdC}
          />
          <div className="rounded-btn bg-accent-tint p-4">
            <p className="text-base text-ink">
              <b>
                {place}, {fmtWinter(s.winter).toLowerCase()}:
              </b>{' '}
              {totals.frostMornings} cold nights. We caught <b className="tabular">{totals.hits}</b>, missed <b className="tabular">{totals.misses}</b>,
              and raised <b className="tabular">{totals.falseAlarms}</b> false {totals.falseAlarms === 1 ? 'alarm' : 'alarms'} in {totals.evenings} evenings.
            </p>
            <p className="mt-2 text-sm font-semibold text-accent">This winter and this station were not used to fit the model that made these calls.</p>
          </div>
          <WorkedExample cells={cells} thresholdC={s.thresholdC} />
          <WinterMisses season={s} cells={cells} />
        </>
      ) : null}
    </section>
  )
}

function WinterMisses({ season, cells }: { season: Season; cells: ReturnType<typeof buildCells> }) {
  const misses = cells.filter((c) => c.outcome === 'miss')
  if (!misses.length) return null
  return (
    <div>
      <p className="text-sm font-semibold">Missed this winter at {season.name}</p>
      <ul className="mt-2 divide-y divide-line rounded-btn bg-surface ring-1 ring-line">
        {misses.map((c) => (
          <li key={c.date}>
            <Link to={`/night/${c.date}?town=${season.town}&winter=${season.winter}`} className="flex min-h-12 items-center gap-3 px-3 py-2 text-sm hover:bg-page">
              <span className="sq inline-block size-5 shrink-0" data-mark="ring" aria-hidden="true" />
              <span className="flex-1">
                <b>{fmtDate(c.date, { year: true })}:</b> we said {c.chancePct}% ({BAND[c.band ?? 'green'].word.toLowerCase()}); the station fell to{' '}
                {obsC(c.night?.observedTminC, isFallback(c.night?.truthSource))}.
              </span>
              <ChevronRight size={16} className="text-muted" />
            </Link>
          </li>
        ))}
      </ul>
    </div>
  )
}

// ------------------------------------------------------------------ U11: the truth card
/** Why the model was retrained on the official reading. Every figure from accuracy.json truthCheck.synopComparison. */
function TruthCard({ acc }: { acc: Accuracy }) {
  const c = acc.truthCheck?.synopComparison
  if (!c) return null
  return (
    <section className="card p-5" aria-labelledby="truth-h">
      <p className="eyebrow text-accent">What counts as the truth</p>
      <h2 id="truth-h" className="mt-1 text-h2 font-bold">
        We retrained on the official reading
      </h2>
      <p className="mt-2 text-base text-ink">
        We found the archive’s daily minimum often is not the official one: on <b className="tabular">{int(c.coldBySynopNotMeteostat)}</b> nights the
        official 08:30 station report was cold and the archive was not, and on <b className="tabular">{int(c.coldByMeteostatNotSynop)}</b> the other
        way. So we retrained on the official reading.
      </p>
      <p className="mt-2 text-sm text-muted">
        {int(c.pairs)} nights compared. The archive read {c.meanMeteostatMinusSynopC.toFixed(2)}&nbsp;°C warmer on average, and{' '}
        {c.maeMeteostatVsSynopC.toFixed(2)}&nbsp;°C apart in either direction.
      </p>
    </section>
  )
}

// ------------------------------------------------------------------ U4: the bad numbers first
function ByWinterTable({ index }: { index: SeasonIndex }) {
  return (
    <Section title="Winter by winter" kicker="All towns together, the same counts as the wall. The worst winter is marked, not hidden.">
      <TestNote test="both" />
      <table className="w-full text-left text-sm tabular">
        <thead className="text-xs text-muted">
          <tr>
            <th className="py-1 font-semibold">Winter</th>
            <th className="py-1 text-right font-semibold">Cold nights</th>
            <th className="py-1 text-right font-semibold">Caught</th>
            <th className="py-1 text-right font-semibold">Missed</th>
            <th className="py-1 text-right font-semibold">Alerts</th>
            <th className="py-1 text-right font-semibold">False</th>
          </tr>
        </thead>
        <tbody>
          {index.byWinter.map((w) => {
            const worst = w.winter === index.worstWinterOverall
            return (
              <tr key={w.winter} className={`border-t border-line ${worst ? 'bg-accent-tint' : ''}`}>
                <td className="py-2 font-semibold">
                  {w.winter.replace('-', '–')}
                  {worst ? <span className="ml-1 text-xs font-bold text-accent">worst</span> : null}
                </td>
                <td className="py-2 text-right">{int(w.coldNights)}</td>
                <td className="py-2 text-right font-bold">{int(w.caught)}</td>
                <td className="py-2 text-right">{int(w.missed)}</td>
                <td className="py-2 text-right">{int(w.alerts)}</td>
                <td className="py-2 text-right">{int(w.falseAlarms)}</td>
              </tr>
            )
          })}
          <tr className="border-t-2 border-ink/20 font-bold">
            <td className="py-2">All</td>
            <td className="py-2 text-right">{int(index.totals.coldNights)}</td>
            <td className="py-2 text-right">{int(index.totals.caught)}</td>
            <td className="py-2 text-right">{int(index.totals.missed)}</td>
            <td className="py-2 text-right">{int(index.totals.alerts)}</td>
            <td className="py-2 text-right">{int(index.totals.falseAlarms)}</td>
          </tr>
        </tbody>
      </table>
    </Section>
  )
}

function lineEvidence(acc: Accuracy, part: 'allNights' | 'currentSourceOnly'): { ev: LineEvidence; test: 'both' | 'stations' } | null {
  const e = acc.bandLineEvidence as Record<string, Record<string, LineEvidence> | undefined> | undefined
  if (e?.leaveOneStationAndWinterOut?.[part]) return { ev: e.leaveOneStationAndWinterOut[part], test: 'both' }
  if (e?.leaveOneStationOut?.[part]) return { ev: e.leaveOneStationOut[part], test: 'stations' }
  return null
}

interface LineDecision {
  rule?: string
  checks: {
    amberLine: number
    falseAlarmsPerTownWinterUnseenStations: number
    falseAlarmsPerTownWinterUnseenWinters: number
    passes: boolean
  }[]
  ruleChooses: number
  inUse?: number
}

/**
 * Why the amber line is where it is, from bandLineEvidence.decision: the cost/loss sentence, then the false-alarm cap
 * written before the test, checked on today's forecast source (the one used live). Every figure from the file.
 */
function LineDecisionNote({ acc, allWinters }: { acc: Accuracy; allWinters: boolean }) {
  const ev = acc.bandLineEvidence
  const costRule = (ev?.costLossRule as string | undefined) ?? null
  const d = ev?.decision as LineDecision | undefined
  if (!d?.checks?.length) return costRule ? <p className="mt-3 text-sm text-ink-2">{costRule}</p> : null
  const pctOf = (x: number) => `${Math.round(x * 100)}%`
  const fa = (c: LineDecision['checks'][number]) => Math.max(c.falseAlarmsPerTownWinterUnseenStations, c.falseAlarmsPerTownWinterUnseenWinters)
  const limit = d.rule?.match(/false alarms\s*<=\s*([\d.]+)/)?.[1] ?? null
  const chosen = d.checks.find((c) => Math.abs(c.amberLine - d.ruleChooses) < 1e-9)
  const failed = d.checks.filter((c) => c.amberLine < d.ruleChooses && !c.passes).sort((a, b) => a.amberLine - b.amberLine)
  return (
    <div className="mt-3 space-y-2 text-sm text-ink-2">
      {costRule ? <p>{costRule}</p> : null}
      <p>
        The rule written before the test adds a cap: use the lowest line whose false alarms stay
        {limit ? ` at or under ${limit}` : ' under the cap'} per town per winter on today’s forecast source, the one used live.
        {failed.length ? ` ${failed.map((c) => `${pctOf(c.amberLine)} gave about ${fa(c).toFixed(1)}`).join('; ')}` : ''}
        {chosen ? `, so the line is ${pctOf(d.ruleChooses)} (about ${fa(chosen).toFixed(1)}).` : '.'}
        {d.inUse != null && Math.abs(d.inUse - d.ruleChooses) > 1e-9 ? ` In use: ${pctOf(d.inUse)}.` : ''}
      </p>
      {allWinters ? (
        <p>
          On this tab the false alarms per town-winter cover every winter in the archive. The cap is checked on today’s forecast source instead,
          because the older forecasts in the archive came from a different forecast model.
        </p>
      ) : null}
    </div>
  )
}

function RuleAndLines({ acc }: { acc: Accuracy }) {
  const [part, setPart] = useState<'allNights' | 'currentSourceOnly'>('allNights')
  const found = lineEvidence(acc, part)
  const ev = found?.ev
  const current = acc.bandLineEvidence?.currentAmberLine ?? acc.amberLine
  if (!ev || !found) return null
  const eq = ev.equalAlertsWithRule
  return (
    <Section
      title="Against a simple rule, and where to draw the amber line"
      kicker="The rule: warn when the forecast low is 5 °C or below."
    >
      <TestNote test={found.test} />
      <Segmented
        label="Which nights"
        value={part}
        onChange={setPart}
        options={[
          { value: 'allNights', label: 'All winters' },
          { value: 'currentSourceOnly', label: 'Today’s forecast source' },
        ]}
      />
      {eq ? (
        <p className="mt-4 rounded-btn bg-page p-3 text-base text-ink-2">
          With as many alerts as the rule (<b className="text-ink tabular">{int(eq.alerts)}</b>), the model caught{' '}
          <b className="text-ink tabular">{int(eq.caught)}</b> cold nights; the rule caught <b className="text-ink tabular">{int(eq.ruleCaught)}</b>.
          {eq.caught <= eq.ruleCaught ? ' Here the rule does as well or better.' : ''}
        </p>
      ) : null}
      <table className="mt-4 w-full text-left text-sm tabular">
        <thead className="text-xs text-muted">
          <tr>
            <th className="py-1 font-semibold">Alert at</th>
            <th className="py-1 text-right font-semibold">Caught</th>
            <th className="py-1 text-right font-semibold">Alerts</th>
            <th className="py-1 text-right font-semibold">False</th>
            <th className="py-1 text-right font-semibold">False per town-winter</th>
          </tr>
        </thead>
        <tbody>
          {[...ev.lines, ev.rule].map((l) => {
            const isCur = l.amberLine != null && current != null && Math.abs(l.amberLine - current) < 1e-9
            return (
              <tr key={l.line} className={`border-t border-line ${isCur ? 'bg-accent-tint' : ''}`}>
                <td className="py-2 font-semibold">
                  {l.amberLine != null ? `${Math.round(l.amberLine * 100)}% or more` : 'Simple 5 °C rule'}
                  {isCur ? <span className="ml-1 text-xs font-bold text-accent">in use</span> : null}
                </td>
                <td className="py-2 text-right">{ofText(l.caught, l.coldNights)}</td>
                <td className="py-2 text-right">{int(l.alerts)}</td>
                <td className="py-2 text-right">{int(l.falseAlarms)}</td>
                <td className="py-2 text-right">{l.falseAlarmsPerTownWinter != null ? l.falseAlarmsPerTownWinter.toFixed(1) : '–'}</td>
              </tr>
            )
          })}
        </tbody>
      </table>
      <LineDecisionNote acc={acc} allWinters={part === 'allNights'} />
    </Section>
  )
}

function TownWinterTable({ index }: { index: SeasonIndex }) {
  const winters = index.byWinter.map((w) => w.winter)
  const [all, setAll] = useState(false)
  const towns = all ? index.towns : index.towns.slice(0, 8)
  return (
    <Section title="Alerts and false alarms, town by town" kicker="Each cell: cold nights caught of cold nights, then false alarms (F).">
      <TestNote test="both" />
      <div className="-mx-1 overflow-x-auto">
        <table className="w-full min-w-[264px] text-left text-xs tabular">
          <thead className="text-muted">
            <tr>
              <th className="px-0.5 py-1 font-semibold sm:px-1">Town</th>
              {winters.map((w) => (
                <th key={w} className="px-0.5 py-1 text-right font-semibold sm:px-1">
                  {w.slice(2).replace('-', '–')}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {towns.map((t) => (
              <tr key={t.station} className="border-t border-line">
                <td className="px-0.5 py-1.5 font-semibold sm:px-1">{t.town}</td>
                {winters.map((w) => {
                  const x = t.winters.find((y) => y.winter === w)
                  return (
                    <td key={w} className="px-0.5 py-1.5 text-right sm:px-1">
                      {x ? (
                        <>
                          <b className={x.missed ? '' : 'text-band-green-ink'}>
                            {x.caught}/{x.coldNights}
                          </b>{' '}
                          {/* under the count on a phone, so the four winters fit without sideways scrolling */}
                          <span className="block text-muted sm:inline">F{x.falseAlarms}</span>
                        </>
                      ) : (
                        '–'
                      )}
                    </td>
                  )
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {index.towns.length > 8 ? (
        <button type="button" className="mt-2 inline-flex min-h-12 items-center text-sm font-semibold text-accent" onClick={() => setAll((v) => !v)}>
          {all ? 'Show fewer' : `Show all ${index.towns.length} towns`}
        </button>
      ) : null}
    </Section>
  )
}

function ReliabilityTable({ bins, title }: { bins: ReliabilityBin[]; title: string }) {
  return (
    <div>
      <p className="text-sm font-semibold">{title}</p>
      <table className="mt-1 w-full text-left text-sm tabular">
        <thead className="text-xs text-muted">
          <tr>
            <th className="py-1 font-semibold">We said</th>
            <th className="py-1 text-right font-semibold">Nights</th>
            <th className="py-1 text-right font-semibold">Cold</th>
            <th className="py-1 text-right font-semibold">Happened</th>
          </tr>
        </thead>
        <tbody>
          {bins.map((b) => (
            <tr key={b.binLow} className="border-t border-line">
              <td className="py-1.5">{(b.meanPredicted * 100).toFixed(b.meanPredicted < 0.1 ? 1 : 0)}%</td>
              <td className="py-1.5 text-right">{int(b.count)}</td>
              <td className="py-1.5 text-right">{int(b.events)}</td>
              <td className="py-1.5 text-right font-semibold">{(b.observedFrequency * 100).toFixed(b.observedFrequency < 0.1 ? 1 : 0)}%</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function TrustByBand({ block }: { block: ScoreBlock }) {
  const lines = useLines()
  return (
    <ul className="space-y-3">
      {(['red', 'amber', 'green'] as Band[]).map((b) => {
        const row = block.byBand[b]
        const f = row.nights ? row.coldNights / row.nights : 0
        return (
          <li key={b} className={`rounded-btn p-3.5 ${BAND[b].tint}`}>
            <div className="flex items-center justify-between gap-2">
              <span className={`inline-flex items-center gap-1.5 text-base font-bold ${BAND[b].ink}`}>
                <BandIcon band={b} size={18} strokeWidth={2.3} />
                When it said {BAND[b].word.toLowerCase()}
              </span>
              <span className="text-xs font-semibold text-ink-2">{bandRange(b, lines)}</span>
            </div>
            <p className="mt-1 text-base text-ink">
              the station fell to 4 °C or below on <b className="tabular">{int(row.coldNights)}</b> of <b className="tabular">{int(row.nights)}</b> nights
            </p>
            <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-white/70">
              <div className="h-full rounded-full" style={{ width: `${Math.max(1, f * 100)}%`, background: BAND[b].hex }} />
            </div>
          </li>
        )
      })}
    </ul>
  )
}

function ChanceChecked({ acc }: { acc: Accuracy }) {
  const [scope, setScope] = useState<Scope>('stations')
  const block = scope === 'stations' ? acc.leaveOneStationOut : acc.leaveOneWinterOut
  return (
    <Section
      title="Is the chance itself right?"
      kicker="Two more tests, each holding out one thing only. Their counts differ from the wall’s, which holds out both."
    >
      <TestNote test={scope} />
      <Segmented<Scope>
        label="Which test"
        value={scope}
        onChange={setScope}
        options={[
          { value: 'stations', label: 'Unseen town' },
          { value: 'winters', label: 'Unseen winter' },
        ]}
      />
      <div className="mt-4">
        <TrustByBand block={block} />
      </div>
      <div className="mt-5">
        <ReliabilityChart
          bins={scope === 'stations' ? acc.reliabilityLeaveOneStationOut : acc.reliabilityLeaveOneWinterOut}
          caption={`${TESTS[scope].label}: ${int(block.n)} nights; dots sized by the number of nights.`}
        />
      </div>
      <div className="mt-5 grid gap-5">
        <ReliabilityTable bins={acc.reliabilityLeaveOneStationOut} title={TESTS.stations.label} />
        <ReliabilityTable bins={acc.reliabilityLeaveOneWinterOut} title={TESTS.winters.label} />
      </div>
    </Section>
  )
}

function StationTable({ acc }: { acc: Accuracy }) {
  const stations = [...acc.perStationLeaveOneStationOut].sort((a, b) => a.name.localeCompare(b.name))
  const [all, setAll] = useState(false)
  const block = acc.leaveOneStationOut
  return (
    <Section title="Station by station" kicker="Typical error in the night’s lowest temperature.">
      <TestNote test="stations" />
      <table className="w-full text-left text-sm tabular">
        <thead className="text-xs text-muted">
          <tr>
            <th className="py-1 font-semibold">Station</th>
            <th className="py-1 text-right font-semibold">Nights</th>
            <th className="py-1 text-right font-semibold">Cold</th>
            <th className="py-1 text-right font-semibold">Forecast → ours</th>
          </tr>
        </thead>
        <tbody>
          {(all ? stations : stations.slice(0, 8)).map((st) => (
            <tr key={st.station} className="border-t border-line">
              <td className="py-2">
                <span className="font-semibold">{st.name}</span>
                <span className="block text-xs text-muted">{stateName(st.state)}</span>
              </td>
              <td className="py-2 text-right">{int(st.nights)}</td>
              <td className="py-2 text-right">{int(st.coldNights)}</td>
              <td className="py-2 text-right">
                <span className="text-muted">{st.maeRawC.toFixed(1)}</span> → <b>{st.maeEmosC.toFixed(1)}&nbsp;°C</b>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {stations.length > 8 ? (
        <button type="button" className="mt-2 inline-flex min-h-12 items-center text-sm font-semibold text-accent" onClick={() => setAll((v) => !v)}>
          {all ? 'Show fewer' : `Show all ${stations.length} stations`}
        </button>
      ) : null}
      <p className="mt-2 text-sm text-ink-2">
        Across all of them: forecast {block.maeRawC.toFixed(2)}&nbsp;°C → ours {block.maeEmosC.toFixed(2)}&nbsp;°C. On today’s forecast source the two are
        about the same; the model’s value is the chance.
      </p>
    </Section>
  )
}

// ------------------------------------------------------------------ U3: this winter so far
function ThisWinter({ live }: { live: AsyncState<Live> }) {
  const cfg = useConfig()
  const dec = useAsync<December>(getDecember, 'december')
  const d = dec.data
  const l = live.data
  const t = l?.totals
  // Live rows by town name, newest night last.
  const liveByTown = useMemo(() => {
    const m = new Map<string, { date: string; made: string | null; row: Live['liveNights'][number]['rows'][number] }[]>()
    for (const n of [...(l?.liveNights ?? [])].sort((a, b) => (a.date < b.date ? -1 : 1))) {
      for (const r of n.rows) {
        const k = r.town
        if (!m.has(k)) m.set(k, [])
        m.get(k)!.push({ date: n.date, made: callMadeText(n.issuedAt, n.trigger), row: r })
      }
    }
    return m
  }, [l])
  const names = d ? d.stations.map((s) => s.name) : [...liveByTown.keys()]
  const latest = [...(l?.liveNights ?? [])].sort((a, b) => (a.date < b.date ? 1 : -1))[0]
  const latestMade = latest ? callMadeText(latest.issuedAt, latest.trigger) : null
  return (
    <Section id="so-far" title="This winter so far" kicker={`From ${fmtDate(cfg.retroSince ?? cfg.liveSince, { weekday: false })}. Each square gets the station’s 08:30 reading the next morning, by code.`}>
      {t ? (
        <p className="mb-3 text-base text-ink">
          Since {fmtDate(cfg.liveSince, { weekday: false })}: <b className="tabular">{int(t.calls)}</b> calls, <b className="tabular">{int(t.checked)}</b> checked against the station’s 08:30
          report.
          {latestMade ? <span className="block text-xs text-muted">Latest live night: {latestMade.charAt(0).toLowerCase() + latestMade.slice(1)}.</span> : null}
        </p>
      ) : null}
      {d ? (
        <p className="mb-3 text-xs text-muted">
          <Tag>Retro</Tag> Squares before {fmtDate(cfg.liveSince, { weekday: false })} were scored on {fmtDate(d.scoredOn, { weekday: false })} from the
          archived previous-day forecast.
        </p>
      ) : dec.error ? null : dec.loading ? (
        <Skeleton className="h-24" />
      ) : null}
      {names.length ? (
        <ul className="space-y-1.5">
          {names.map((name) => {
            const retro = d?.stations.find((s) => s.name === name)?.nights ?? []
            const liveRows = liveByTown.get(name) ?? []
            const vol = liveRows.reduce((acc, x) => acc + (x.row.reportsBySource?.volunteer?.yes ?? 0) + (x.row.reportsBySource?.volunteer?.no ?? 0), 0)
            const rel = liveRows.reduce((acc, x) => acc + (x.row.reportsBySource?.relayed?.yes ?? 0) + (x.row.reportsBySource?.relayed?.no ?? 0), 0)
            const vis = liveRows.reduce((acc, x) => acc + (x.row.reportsBySource?.visitor?.yes ?? 0) + (x.row.reportsBySource?.visitor?.no ?? 0), 0)
            return (
              <li key={name} className="grid grid-cols-[76px_1fr_auto] items-center gap-2">
                <span className="truncate text-xs font-semibold">{name}</span>
                <span className="flex flex-wrap gap-[2px]">
                  {retro.map((n) => (
                    <span
                      key={n.date}
                      className="sq relative inline-block size-[9px] rounded-[2px]"
                      data-mark={markFor(n.outcome)}
                      data-band={n.band}
                      title={`${fmtDate(n.date)} (retro): we would have said ${n.chancePct}%. Station ${obsC(n.observedTminC, isFallback(n.observedSource))}.`}
                    >
                      <span className="absolute -top-[3px] left-1/2 h-[2px] w-[2px] -translate-x-1/2 rounded-full bg-muted" aria-hidden="true" />
                    </span>
                  ))}
                  {liveRows.map(({ date, made, row }) => {
                    const checked = row.outcome && row.outcome !== 'unscored'
                    return checked ? (
                      <span key={date} className="sq inline-block size-[9px] rounded-[2px]" data-mark={markFor(row.outcome as never)} data-band={row.band ?? undefined} title={`${fmtDate(date)}: we said ${row.chancePct}%${made ? ` (${made})` : ''}. Station ${obsC(row.observedTminC, isFallback(row.observedSource))}.`} />
                    ) : (
                      <span key={date} className="inline-block size-[9px] rounded-[2px] border border-dashed border-muted" title={`${fmtDate(date)}: we said ${row.chancePct ?? '–'}%${made ? ` (${made})` : ''}. Not checked yet.`} />
                    )
                  })}
                </span>
                <span className="text-[10px] text-muted tabular" title="Morning answers: volunteers, relayed by us, other visitors">
                  {vol || rel || vis ? `V${vol} R${rel} O${vis}` : ''}
                </span>
              </li>
            )
          })}
        </ul>
      ) : null}
      {!d && !l ? (
        <p className="text-base text-ink-2">The December retro and the live nights are not published yet.</p>
      ) : null}
      {live.error && !l ? (
        <div className="mt-3">
          <RetryLine message="Live nights need the live service, which did not answer. The retro part above is from static files." onRetry={live.reload} busy={live.loading} />
        </div>
      ) : null}
      <p className="mt-3 text-xs text-muted">
        Dot above a square: retro. Dashed square: not checked yet. V, R, O: morning answers from volunteers, relayed by a teammate, and other visitors
        (we cannot verify who visitors are).
      </p>
    </Section>
  )
}

function LiveSections({ live }: { live: AsyncState<Live> }) {
  const cfg = useConfig()
  const l = live.data
  const failed = Boolean(live.error) && !l
  return (
    <>
      <Section id="live" title={`Live nights since ${fmtDate(cfg.liveSince, { weekday: false })}`} kicker="Real evenings. The schedule runs at 4:30 PM India time; each call shows when it was made.">
        {live.loading && !l ? (
          <Skeleton className="h-24" />
        ) : failed ? (
          <RetryLine message="Live nights need the live service, which did not answer." onRetry={live.reload} busy={live.loading} />
        ) : l && l.liveNights.length ? (
          <ul className="space-y-4">
            {l.liveNights.map((n) => (
              <li key={n.date} className="rounded-btn ring-1 ring-line">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-3 py-2">
                  <p className="font-semibold">{fmtDate(n.date, { year: true })}</p>
                  <p className="flex items-center gap-2 text-xs text-muted tabular">
                    {(['red', 'amber', 'green'] as Band[]).map((b) => (
                      <span key={b} className={`inline-flex items-center gap-0.5 ${BAND[b].ink}`}>
                        <BandIcon band={b} size={12} strokeWidth={2.4} />
                        {n.areas?.[b] ?? 0}
                      </span>
                    ))}
                    <span>areas · {n.runStatus ? n.runStatus.toLowerCase() : 'no run'}</span>
                  </p>
                  {callMadeText(n.issuedAt, n.trigger) ? <p className="w-full text-xs text-muted">{callMadeText(n.issuedAt, n.trigger)}</p> : null}
                </div>
                <table className="w-full text-left text-sm tabular">
                  <thead className="text-xs text-muted">
                    <tr>
                      <th className="px-3 py-1 font-semibold">Town</th>
                      <th className="py-1 font-semibold">We said</th>
                      <th className="px-3 py-1 text-right font-semibold">Station</th>
                    </tr>
                  </thead>
                  <tbody>
                    {n.rows.map((r) => (
                      <tr key={r.cellId + r.town} className="border-t border-line">
                        <td className="px-3 py-2 font-semibold">{r.town}</td>
                        <td className="py-2">{r.band ? <BandBadge band={r.band} size="sm" pctText={`${r.chancePct}%`} /> : '–'}</td>
                        <td className="px-3 py-2 text-right">
                          {r.observedTminC != null ? obsC(r.observedTminC, isFallback(r.observedSource)) : <span className="text-muted">not checked yet</span>}
                          {r.observedSource ? <span className="block text-[10px] text-muted">{r.observedSource}</span> : null}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-base text-ink-2">The first live night is {fmtDate(cfg.liveSince, { year: true })}. Each evening’s call appears here, then the station reading.</p>
        )}
        {l?.lastRun ? (
          <p className="mt-3 text-xs text-muted">
            Last run: {fmtDate(l.lastRun.date)} ({l.lastRun.mode}), {l.lastRun.status.toLowerCase()}
            {l.lastRun.finishedAt ? ` at ${fmtTimeIst(l.lastRun.finishedAt)}` : ''}.
          </p>
        ) : null}
      </Section>

      <Section id="reports" title="Recent morning answers" kicker="“Did frost hit your field?” The latest answers, next to what we said that evening.">
        {live.loading && !l ? (
          <Skeleton className="h-24" />
        ) : failed ? (
          <RetryLine message="Recent answers need the live service, which did not answer." onRetry={live.reload} busy={live.loading} />
        ) : l && l.recentReports.length ? (
          <ul className="divide-y divide-line">
            {l.recentReports.slice(0, 12).map((r, i) => (
              <li key={`${r.reportedAt}-${i}`} className="flex items-center gap-3 py-2.5 text-sm">
                <span
                  className={`grid h-8 min-w-14 place-items-center rounded-full px-2 text-xs font-bold ${
                    r.frostSeen === 'yes' ? 'bg-ink text-white' : r.frostSeen === 'no' ? 'bg-page text-ink ring-1 ring-line' : 'bg-page text-muted ring-1 ring-line'
                  }`}
                >
                  {r.frostSeen === 'yes' ? 'Frost' : r.frostSeen === 'no' ? 'No frost' : 'Not sure'}
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block font-semibold">{r.town}</span>
                  <span className="block text-xs text-muted">
                    Night of {fmtDate(r.date, { year: r.mode === 'replay' })}
                    {istDateOf(r.reportedAt) ? ` · ${fmtTimeIst(r.reportedAt)}` : ''}
                  </span>
                </span>
                <span className="flex flex-col items-end gap-1">
                  {r.weSaid ? <BandBadge band={r.weSaid.band} size="sm" pctText={`${r.weSaid.chancePct}%`} /> : null}
                  {r.source && r.source !== 'demo' ? <Tag>{r.source}</Tag> : null}
                  {r.mode === 'replay' ? <Tag>Replay</Tag> : null}
                  {r.simulated || r.source === 'demo' ? <Tag tone="warn">Simulated</Tag> : null}
                </span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-base text-ink-2">No morning answers yet.</p>
        )}
      </Section>
    </>
  )
}

const WORDS = ['no', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten']
const word = (n: number) => WORDS[n] ?? String(n)

/** U8: self-correction was built and tested; a rule written before the test switched it off. Every figure from the files. */
function SelfCorrection({ acc }: { acc: Accuracy }) {
  const cfg = useConfig()
  const dec = useAsync<December>(getDecember, 'december')
  const sel = acc.loopWeightSelection
  const t = sel?.temperature
  const corr = t ? t.byAlpha[String(t.chosenAlpha)] : undefined
  const base = sel?.base
  const d = dec.data?.summary
  if (!base || !corr || !d || d.caughtCorrected == null) return null
  const winters = acc.data.winters.length
  const helpedPast = corr.brier < base.brier
  const helpedDec = d.caughtCorrected > d.caughtBase
  return (
    <Section title="We built self-correction and tested it" kicker="It shifts an area’s next calls by how far its recent station mornings were off.">
      <table className="w-full text-left text-sm tabular">
        <thead className="text-xs text-muted">
          <tr>
            <th className="py-1 font-semibold">Test</th>
            <th className="py-1 text-right font-semibold">Without</th>
            <th className="py-1 text-right font-semibold">With</th>
          </tr>
        </thead>
        <tbody>
          <tr className="border-t border-line">
            <td className="py-2">
              <span className="font-semibold">{winters} past winters</span>
              <span className="block text-xs text-muted">Probability score (Brier), lower is better</span>
            </td>
            <td className="py-2 text-right">{base.brier.toFixed(4)}</td>
            <td className={`py-2 text-right ${helpedPast ? 'font-bold' : ''}`}>{corr.brier.toFixed(4)}</td>
          </tr>
          <tr className="border-t border-line">
            <td className="py-2">
              <span className="font-semibold">This December</span>
              <span className="block text-xs text-muted">Cold mornings caught, of {d.coldNights}</span>
            </td>
            <td className="py-2 text-right">{ofText(d.caughtBase, d.coldNights)}</td>
            <td className="py-2 text-right">{ofText(d.caughtCorrected, d.coldNights)}</td>
          </tr>
        </tbody>
      </table>
      <p className="mt-3 text-base text-ink">
        It {helpedPast ? 'helped' : 'did not help'} on {word(winters)} past winters and {helpedDec ? 'helped' : 'did not help'} on this December’s{' '}
        {word(d.coldNights)} cold {d.coldNights === 1 ? 'morning' : 'mornings'}
        {cfg.features.learn ? '. It is on for live nights.' : ', so it is switched off. A rule written before the test decided this.'}
      </p>
    </Section>
  )
}

function Method({ acc }: { acc: Accuracy | null }) {
  const lines = useLines()
  const d = acc?.data
  return (
    <Section title="How the score is made">
      <ol className="list-decimal space-y-2 pl-5 text-base text-ink-2">
        <li>
          Each evening takes one weather forecast for the area (Open-Meteo) and corrects it with a statistical model fitted on{' '}
          {d ? `${d.winters.length} winters at ${d.stations}` : 'past winters at North India'} weather stations.
        </li>
        <li>
          The model gives the chance that the station air falls to 4 °C or below.
          {lines ? ` Under ${Math.round(lines.amber * 100)}% is green, ${bandRange('amber', lines)} amber, ${bandRange('red', lines)} red.` : ''}
        </li>
        <li>The next morning, the station’s lowest reading scores the call. Every call on this page was made by a model that had not seen that station or that winter.</li>
      </ol>
      <p className="mt-4 rounded-btn bg-page p-3 text-sm text-ink-2">
        <b className="text-ink">Cold night:</b> station air at 4 °C or below. Frost on leaves is likely on such nights and is not measured.
        {acc ? ` Model ${acc.modelVersion}, scored on ${acc.generatedOn}.` : ''}
      </p>
    </Section>
  )
}

// The page is four short tabs, not one long scroll. The tab is in the address (?tab=), so a link can open any of them.
const TAB_LIST = [
  { id: 'wall', label: 'All winters' },
  { id: 'winter', label: 'One winter' },
  { id: 'now', label: 'This winter' },
  { id: 'accuracy', label: 'How accurate' },
] as const
type TabId = (typeof TAB_LIST)[number]['id']
// Older links name a section of the long page; each section now lives on one tab.
const SECTION_TAB: Record<string, TabId> = { strip: 'winter', 'so-far': 'now', live: 'now', reports: 'now' }

function tabFrom(params: URLSearchParams): TabId {
  const asked = params.get('tab')
  const known = TAB_LIST.find((t) => t.id === asked)
  if (known) return known.id
  const section = params.get('section')
  if (section && SECTION_TAB[section]) return SECTION_TAB[section]
  // A link that names a town or a winter (from a night's page, from the wall) means that winter's strip.
  return params.has('town') || params.has('winter') ? 'winter' : 'wall'
}

/** Four folder tabs spread across the width. The chosen one is white and opens into the white panel below it. */
function Tabs({ tab, onPick }: { tab: TabId; onPick: (t: TabId) => void }) {
  return (
    <div role="tablist" aria-label="Past days" id="score-tabs" className="folder-tabs scroll-mt-28">
      {TAB_LIST.map((t, i) => {
        const on = t.id === tab
        return (
          <button key={t.id} type="button" role="tab" id={`tab-${t.id}`} aria-selected={on} aria-controls="score-panel" onClick={() => onPick(t.id)} className="folder-tab">
            <span className="folder-num" aria-hidden="true">
              {i + 1}
            </span>
            <span>{t.label}</span>
          </button>
        )
      })}
    </div>
  )
}

export function ScorePage() {
  const cfg = useConfig()
  const nav = useNavigate()
  const [params, setParams] = useSearchParams()
  const town = params.get('town') || cfg.season.town
  const winter = params.get('winter') || cfg.season.winter
  const section = params.get('section')
  const tab = tabFrom(params)
  const wall = useAsync(getWall, 'wall')
  const index = useAsync(getSeasonIndex, 'season-index')
  const acc = useAsync(getAccuracy, 'accuracy')
  const live = useAsync(getLive, 'live')
  const wide = useWide()

  useEffect(() => {
    if (!section) return
    const t = setTimeout(() => document.getElementById(section)?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 350)
    return () => clearTimeout(t)
  }, [section, live.data, wall.data])

  const pickTab = (t: TabId) =>
    setParams((p) => {
      p.set('tab', t)
      p.delete('section')
      p.delete('play')
      return p
    })

  const header = (
    <div>
      <p className="eyebrow text-accent">Past days</p>
      <h1 className="mt-1 text-h1 font-bold">Every call it would have made, worst winter included</h1>
      <p className="mt-2 text-base text-ink-2">Every evening’s call, checked against the station’s reading the next morning.</p>
    </div>
  )

  let panel: React.ReactNode
  if (tab === 'wall') {
    // What caught, missed, false alarm and quiet night mean, with the wall's own counts, directly above the wall.
    panel = (
      <div className="space-y-6 lg:space-y-8">
        {wall.data ? <HowToRead counts={wallOutcomeCounts(wall.data)} thresholdC={wall.data.thresholdC} marks="wall" scope={wallScope(wall.data)} /> : null}
        {wall.data ? (
          <WallSection
            wall={wall.data}
            current={{ town, winter }}
            wide={wide}
            onPick={(t, w) => {
              nav(`/score?town=${t}&winter=${w}&tab=winter&section=strip`)
            }}
          />
        ) : wall.error ? (
          <RetryLine message="Could not load the wall." onRetry={wall.reload} />
        ) : (
          <Skeleton className="h-[480px]" />
        )}
      </div>
    )
  } else if (tab === 'winter') {
    const strip = <StripSection town={town} winter={winter} autoPlay={params.get('play') === '1'} />
    const tables = (
      <>
        {index.data ? <ByWinterTable index={index.data} /> : index.error ? <RetryLine message="Could not load the winter-by-winter counts." onRetry={index.reload} /> : <Skeleton className="h-64" />}
        {index.data ? <TownWinterTable index={index.data} /> : null}
      </>
    )
    panel = wide ? (
      <div className="grid grid-cols-2 items-start gap-6">
        <div className="min-w-0 space-y-6">{strip}</div>
        <div className="min-w-0 space-y-6">{tables}</div>
      </div>
    ) : (
      <div className="space-y-6">
        {strip}
        {tables}
      </div>
    )
  } else if (tab === 'now') {
    const soFar = <ThisWinter live={live} />
    const liveNights = <LiveSections live={live} />
    panel = wide ? (
      <div className="grid grid-cols-2 items-start gap-6">
        <div className="min-w-0 space-y-6">{soFar}</div>
        <div className="min-w-0 space-y-6">{liveNights}</div>
      </div>
    ) : (
      <div className="space-y-6">
        {soFar}
        {liveNights}
      </div>
    )
  } else {
    const a = acc.data
    const first = a ? (
      <>
        <TruthCard acc={a} />
        <ChanceChecked acc={a} />
        <StationTable acc={a} />
      </>
    ) : acc.error ? (
      <RetryLine message="Could not load the score for all stations." onRetry={acc.reload} />
    ) : (
      <Skeleton className="h-64" />
    )
    const second = (
      <>
        {a ? <RuleAndLines acc={a} /> : null}
        {a ? <SelfCorrection acc={a} /> : null}
        <Method acc={a} />
      </>
    )
    panel = wide ? (
      <div className="grid grid-cols-2 items-start gap-6">
        <div className="min-w-0 space-y-6">{first}</div>
        <div className="min-w-0 space-y-6">{second}</div>
      </div>
    ) : (
      <div className="space-y-6">
        {first}
        {second}
      </div>
    )
  }

  // The way on: each tab ends with a button to the next, so a visitor is led through all four.
  const at = TAB_LIST.findIndex((t) => t.id === tab)
  const next = TAB_LIST[(at + 1) % TAB_LIST.length]
  const goNext = () => {
    pickTab(next.id)
    document.getElementById('score-tabs')?.scrollIntoView?.({ behavior: 'smooth', block: 'start' })
  }

  return (
    <div className="space-y-6 lg:space-y-8">
      {header}
      <div>
        <Tabs tab={tab} onPick={pickTab} />
        <div role="tabpanel" id="score-panel" aria-labelledby={`tab-${tab}`} className="folder-panel">
          <div key={tab} className="animate-fade">
            {panel}
          </div>
          <div className="mt-8 flex flex-wrap items-center justify-between gap-3 border-t-[3px] border-ink pt-5">
            <p className="text-sm text-muted">
              Part {at + 1} of {TAB_LIST.length}
            </p>
            <button type="button" onClick={goNext} className={`btn ${at === TAB_LIST.length - 1 ? 'bg-surface' : 'bg-mustard'}`} data-testid="next-tab">
              {at === TAB_LIST.length - 1 ? `Back to the start: ${next.label}` : `Next: ${next.label}`}
              <ChevronRight size={18} strokeWidth={2.4} />
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}
