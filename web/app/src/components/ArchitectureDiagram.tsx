import { useEffect, useState, type ReactNode } from 'react'
import { PauseIcon, PlayIcon } from './Icons'

// The architecture as it runs: one SAM stack. Labels are real AWS service names and the real resource names.

type Kind = 'clock' | 'flow' | 'lambda' | 'voice' | 'bucket' | 'table' | 'web' | 'gate' | 'alarm' | 'station'

interface Node {
  id: string
  service: string
  name?: string
  job: string
  kind: Kind
}

function Glyph({ kind }: { kind: Kind }) {
  const p = { width: 20, height: 20, viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', strokeWidth: 1.9, strokeLinecap: 'round' as const, strokeLinejoin: 'round' as const, 'aria-hidden': true }
  switch (kind) {
    case 'clock':
      return (
        <svg {...p}>
          <circle cx="12" cy="12" r="8.5" />
          <path d="M12 7.5V12l3 2" />
        </svg>
      )
    case 'flow':
      return (
        <svg {...p}>
          <rect x="8" y="2.5" width="8" height="5" rx="1.3" />
          <rect x="2.5" y="16.5" width="8" height="5" rx="1.3" />
          <rect x="13.5" y="16.5" width="8" height="5" rx="1.3" />
          <path d="M12 7.5v4M6.5 16.5v-2.5h11v2.5" />
        </svg>
      )
    case 'lambda':
      return (
        <svg {...p}>
          <path d="M6 20 11.5 9M8 4h2.5L18 20" />
        </svg>
      )
    case 'voice':
      return (
        <svg {...p}>
          <path d="M4 9.5h3.5L12 5.5v13l-4.5-4H4z" />
          <path d="M15.5 9a4 4 0 0 1 0 6M18 6.5a7.5 7.5 0 0 1 0 11" />
        </svg>
      )
    case 'bucket':
      return (
        <svg {...p}>
          <ellipse cx="12" cy="6" rx="8" ry="2.8" />
          <path d="M4 6l1.8 12.2c.2 1.5 3 2.6 6.2 2.6s6-1.1 6.2-2.6L20 6" />
        </svg>
      )
    case 'table':
      return (
        <svg {...p}>
          <ellipse cx="12" cy="5.5" rx="7.5" ry="2.8" />
          <path d="M4.5 5.5v13c0 1.5 3.4 2.8 7.5 2.8s7.5-1.3 7.5-2.8v-13M4.5 12c0 1.5 3.4 2.8 7.5 2.8s7.5-1.3 7.5-2.8" />
        </svg>
      )
    case 'web':
      return (
        <svg {...p}>
          <circle cx="12" cy="12" r="8.5" />
          <path d="M3.5 12h17M12 3.5c2.4 2.4 3.6 5.2 3.6 8.5s-1.2 6.1-3.6 8.5c-2.4-2.4-3.6-5.2-3.6-8.5S9.6 5.9 12 3.5Z" />
        </svg>
      )
    case 'gate':
      return (
        <svg {...p}>
          <path d="M4 20V9l8-5 8 5v11" />
          <path d="M9 20v-6h6v6" />
        </svg>
      )
    case 'station':
      return (
        <svg {...p}>
          <path d="M12 21V9M8 21h8M12 9l-4-5M12 9l4-5M7 11.5a7 7 0 0 1 0-5M17 11.5a7 7 0 0 0 0-5" />
        </svg>
      )
    case 'alarm':
      return (
        <svg {...p}>
          <path d="M6 17V11a6 6 0 0 1 12 0v6l1.5 2h-15z" />
          <path d="M10 21h4" />
        </svg>
      )
  }
}

// Only what the frost-alert stack runs (template.yaml): 4 schedules, 1 state machine, 3 functions, 1 HTTP API,
// DynamoDB tables, 1 bucket, Polly, Amplify Hosting and 1 alarm. Nothing behind a switched-off flag is drawn; the
// monthly field retrain (1 schedule, 1 function, 1 alarm) is deployed but off, and the line under the diagram says so.
const EVENING: Node[] = [
  { id: 'sched', service: 'Amazon EventBridge Scheduler', name: 'frost-nightly-1630-ist', job: 'Starts the run at 4:30 PM India time', kind: 'clock' },
  { id: 'sfn', service: 'AWS Step Functions', name: 'frost-nightly', job: 'LoadAreas, CloseLastNight, then each area three at a time, MarkRunDone', kind: 'flow' },
  { id: 'fc', service: 'AWS Lambda', name: 'frost-forecast-steps', job: 'ScoreArea: the evening’s forecast in, frost risk out (the fitted model)', kind: 'lambda' },
  { id: 'adv', service: 'AWS Lambda', name: 'frost-advisory-steps', job: 'PickAction from a fixed advice table; code checks every number in the words', kind: 'lambda' },
  { id: 'polly', service: 'Amazon Polly', name: 'VoiceNote', job: 'The Hindi voice note, Kajal voice', kind: 'voice' },
  { id: 's3', service: 'Amazon S3', job: 'Model files and the voice notes', kind: 'bucket' },
  { id: 'ddb', service: 'Amazon DynamoDB', job: 'Tonight’s risk, each farmer’s card, the run’s progress', kind: 'table' },
]
const APP: Node[] = [
  { id: 'amplify', service: 'AWS Amplify Hosting', job: 'The app, the wall and the replay cards, as static files', kind: 'web' },
  { id: 'apigw', service: 'Amazon API Gateway', name: 'frost-alert-api', job: 'HTTP API, throttled to 5 requests a second', kind: 'gate' },
  { id: 'api', service: 'AWS Lambda', name: 'frost-api', job: 'The live card, the morning tap, “Run this evening”', kind: 'lambda' },
  { id: 'ddb2', service: 'Amazon DynamoDB', job: 'Farmers and morning answers', kind: 'table' },
]
const MORNING: Node[] = [
  {
    id: 'sched2',
    service: 'Amazon EventBridge Scheduler',
    name: '0730 · 0930 · 1100 IST',
    job: '7:30 closes last night’s answers; 9:30 fetches the station reports; 11:00 tries late stations again',
    kind: 'clock',
  },
  { id: 'truth', service: 'AWS Lambda', name: 'frost-forecast-steps', job: 'fetchTruth: each station’s official night minimum (08:30 report)', kind: 'lambda' },
  { id: 'ddb3', service: 'Amazon DynamoDB', job: 'Every call gets its check: caught, missed or false alarm', kind: 'table' },
]

// On a laptop the lanes run left to right in columns; the weather office's report (outside AWS) is drawn there too.
const STATION: Node = {
  id: 'station',
  service: 'Weather office report',
  name: 'SYNOP · 08:30 IST',
  job: 'The official night minimum for each station (outside AWS)',
  kind: 'station',
}
const EVENING_COLS: Node[][] = [[EVENING[0]], [EVENING[1]], [EVENING[2], EVENING[3]], [EVENING[4], EVENING[5], EVENING[6]]]
const APP_COLS: Node[][] = APP.map((n) => [n])
const MORNING_COLS: Node[][] = [[MORNING[0]], [MORNING[1]], [STATION], [MORNING[2]]]

const STEP_MS = 1000

function NodeBox({ n, lit, done, wide }: { n: Node; lit: boolean; done: boolean; wide: boolean }) {
  return (
    <div
      className={`relative z-10 flex items-start gap-3 rounded-[14px] border bg-surface p-3 transition-[box-shadow,border-color,transform] duration-300 ${
        lit ? 'border-accent shadow-[0_0_0_4px_rgb(55_48_163/0.14),0_8px_24px_rgb(14_23_38/0.08)]' : done ? 'border-line-strong' : 'border-line'
      } ${wide ? 'h-full flex-col' : ''}`}
      style={lit ? { transform: 'translateY(-1px)' } : undefined}
    >
      <span
        className={`grid size-9 shrink-0 place-items-center rounded-[10px] transition-colors duration-300 ${
          lit ? 'bg-accent text-white' : done ? 'bg-accent-tint text-accent' : 'bg-page text-muted'
        }`}
      >
        <Glyph kind={n.kind} />
      </span>
      <span className="min-w-0">
        <span className="block text-sm font-bold leading-tight text-ink">{n.service}</span>
        {n.name ? <span className="mt-0.5 block font-mono text-[11px] text-accent">{n.name}</span> : null}
        <span className="mt-1 block text-xs leading-snug text-ink-2">{n.job}</span>
      </span>
    </div>
  )
}

function Connector({ active, wide }: { active: boolean; wide: boolean }) {
  return wide ? (
    <div className="relative h-0.5 w-6 shrink-0 self-center bg-line-strong" aria-hidden="true">
      {active ? <span className="absolute top-[-3px] size-2 rounded-full bg-accent" style={{ animation: `travel-x ${STEP_MS}ms linear infinite` }} /> : null}
    </div>
  ) : (
    <div className="relative ml-[29px] h-5 w-0.5 bg-line-strong" aria-hidden="true">
      {active ? <span className="absolute left-[-3px] size-2 rounded-full bg-accent" style={{ animation: `travel-y ${STEP_MS}ms linear infinite` }} /> : null}
    </div>
  )
}

/** Wide lane: columns left to right; nodes in one column are stacked (they work side by side in the same step). */
function ColumnLane({ title, cols, offset, active }: { title: ReactNode; cols: Node[][]; offset: number; active: number }) {
  const starts = cols.map((_, ci) => offset + cols.slice(0, ci).reduce((sum, c) => sum + c.length, 0))
  return (
    <div>
      <p className="eyebrow mb-3 text-muted">{title}</p>
      <div className="flex items-stretch">
        {cols.map((col, ci) => {
          const first = starts[ci]
          const items = col.map((n, k) => ({ n, i: first + k }))
          return (
            <div key={col[0].id} className="flex min-w-0 flex-1 items-stretch">
              {ci > 0 ? <Connector active={active === first} wide /> : null}
              <div className="flex min-w-0 flex-1 flex-col justify-center gap-2">
                {items.map(({ n, i }) => (
                  <div key={n.id} className={n.kind === 'station' ? '[&>div]:border-dashed' : ''}>
                    <NodeBox n={n} lit={active === i || active < 0} done={active > i} wide={false} />
                  </div>
                ))}
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}

function Lane({ title, nodes, offset, active, wide }: { title: ReactNode; nodes: Node[]; offset: number; active: number; wide: boolean }) {
  return (
    <div>
      <p className="eyebrow mb-3 text-muted">{title}</p>
      <div className={wide ? 'flex items-stretch' : ''}>
        {nodes.map((n, i) => {
          const g = offset + i
          return (
            <div key={n.id} className={wide ? 'flex min-w-0 flex-1 items-stretch' : ''}>
              {i > 0 ? <Connector active={active === g} wide={wide} /> : null}
              <div className={wide ? 'min-w-0 flex-1' : ''}>
                <NodeBox n={n} lit={active === g || active < 0} done={active > g} wide={wide} />
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}

/**
 * HTML/CSS diagram for screen capture: a pulse runs along the arrows and each service lights up with its job.
 * One pass is 15 steps of 1 s on a phone: evening (7), app (4), next morning (3), the alarm (1); 16 on a laptop, which also
 * draws the weather office's report.
 */
export function ArchitectureDiagram({ wide = false }: { wide?: boolean }) {
  const total = EVENING.length + APP.length + MORNING.length + (wide ? 1 : 0)
  const reduced = typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
  const [playing, setPlaying] = useState(!reduced)
  const [active, setActive] = useState(reduced ? -1 : 0)

  useEffect(() => {
    if (!playing) return
    const t = setInterval(() => setActive((a) => (a + 1) % (total + 2)), STEP_MS)
    return () => clearInterval(t)
  }, [playing, total])

  return (
    <div className={`rounded-card border border-dashed border-line-strong bg-page/60 ${wide ? 'p-8' : 'p-4'}`}>
      <div className="mb-4 flex items-center justify-between gap-3">
        <p className="text-sm font-semibold text-ink">
          One stack · <span className="whitespace-nowrap font-mono text-[12px] text-accent">frost-alert</span>
        </p>
        <button
          type="button"
          onClick={() => {
            if (playing) {
              setPlaying(false)
              setActive(-1)
            } else {
              setActive(0)
              setPlaying(true)
            }
          }}
          className="inline-flex min-h-12 items-center gap-1.5 rounded-full px-3 text-sm font-semibold text-accent hover:bg-accent-tint"
        >
          {playing ? <PauseIcon size={14} /> : <PlayIcon size={14} />}
          {playing ? 'Pause' : 'Play'}
        </button>
      </div>
      {wide ? (
        <div className="space-y-10">
          <ColumnLane title="Every evening at 4:30 PM" cols={EVENING_COLS} offset={0} active={active} />
          <ColumnLane title="When someone opens the app" cols={APP_COLS} offset={EVENING.length} active={active} />
          <ColumnLane title="Next morning" cols={MORNING_COLS} offset={EVENING.length + APP.length} active={active} />
        </div>
      ) : (
        <div className="space-y-6">
          <Lane title="Every evening at 4:30 PM" nodes={EVENING} offset={0} active={active} wide={false} />
          <Lane title="When someone opens the app" nodes={APP} offset={EVENING.length} active={active} wide={false} />
          <Lane title="Next morning" nodes={MORNING} offset={EVENING.length + APP.length} active={active} wide={false} />
        </div>
      )}
      <div
        className={`mt-5 flex items-start gap-3 rounded-[14px] border bg-surface p-3 transition-colors duration-300 ${
          active === total || active < 0 ? 'border-accent' : 'border-line'
        }`}
      >
        <span className={`grid size-9 shrink-0 place-items-center rounded-[10px] ${active === total ? 'bg-accent text-white' : 'bg-page text-muted'}`}>
          <Glyph kind="alarm" />
        </span>
        <span>
          <span className="block text-sm font-bold">Amazon CloudWatch</span>
          <span className="mt-0.5 block font-mono text-[11px] text-accent">frost-nightly-failed</span>
          <span className="mt-1 block text-xs text-ink-2">An alarm when a nightly run fails, and the logs of all three functions.</span>
        </span>
      </div>
      <p className="mt-4 text-xs text-muted">
        Running: 4 schedules · 1 state machine · 3 Lambda functions · 1 HTTP API · DynamoDB tables · 1 S3 bucket · Amazon Polly · AWS Amplify
        Hosting · 1 CloudWatch alarm. Also deployed, switched off and not drawn: the monthly field retrain (1 schedule, 1 Lambda function, 1 alarm).
      </p>
    </div>
  )
}
