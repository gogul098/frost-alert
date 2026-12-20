import { Link } from 'react-router-dom'
import { getWall } from '../api'
import { ArchitectureDiagram } from '../components/ArchitectureDiagram'
import { BrandMark, ChevronRight, ClockIcon, GridIcon, SunriseIcon, SpeakerIcon } from '../components/Icons'
import { Section } from '../components/ui'
import { useConfig } from '../lib/config'
import { useAsync } from '../lib/useAsync'
import { useWide } from '../lib/useWide'
import { ofText } from '../lib/wall'

const LOOP = [
  { icon: ClockIcon, time: '4:30 PM', text: 'The pipeline scores every area with that evening’s forecast.' },
  { icon: SpeakerIcon, time: 'By dusk', text: 'One card and a short Hindi voice note: protect the crop tonight, or sleep.' },
  { icon: SunriseIcon, time: 'Morning', text: '“Did frost hit your field?” One tap. At 9:30 AM the station’s 08:30 report checks the call.' },
  { icon: GridIcon, time: 'Every day', text: 'Every call is scored in public against the station’s 08:30 reading: hits, misses and false alarms.' },
]

export function AboutPage() {
  const cfg = useConfig()
  const wide = useWide()
  return (
    <div className="space-y-6">
      <div>
        <p className="eyebrow text-accent">How it works</p>
        <h1 className="mt-1 text-h1 font-bold">{cfg.brand.promise}</h1>
        <p className="mt-2 text-base text-ink-2">
          A weather forecast says how cold the night may get. Frost Alert turns it into tonight’s call for a potato or mustard field, and checks
          itself against the station the next morning.
        </p>
      </div>

      <ol className="card divide-y divide-line lg:grid lg:grid-cols-4 lg:divide-x lg:divide-y-0">
        {LOOP.map(({ icon: Icon, time, text }) => (
          <li key={time} className="flex gap-4 p-4">
            <span className="grid size-11 shrink-0 place-items-center rounded-full bg-accent-tint text-accent">
              <Icon size={20} />
            </span>
            <span>
              <span className="block text-base font-bold">{time}</span>
              <span className="block text-base text-ink-2">{text}</span>
            </span>
          </li>
        ))}
      </ol>

      <Section title="Where AWS fits" kicker="Fully serverless. The step names match the real Step Functions graph.">
        <ArchitectureDiagram wide={wide} />
        <Link to="/diagram" className="link mt-3 inline-flex min-h-12 items-center gap-1 text-sm">
          Open the wide view
          <ChevronRight size={16} strokeWidth={2.4} />
        </Link>
      </Section>

      <div className="space-y-6 lg:grid lg:grid-cols-3 lg:items-start lg:gap-6 lg:space-y-0">
      <Section title="How a call is made">
        <ul className="space-y-3 text-base text-ink-2">
          <li>
            <b className="text-ink">The chance is statistics.</b> A model fitted on station readings, tested on stations and winters it never saw.
          </li>
          <li>
            <b className="text-ink">The action comes from a fixed table</b> built on university advice. Red moves a planned watering to the evening; it
            never adds one. Amber never asks for water.
          </li>
          <li>
            <b className="text-ink">Every number in the words is checked by code.</b> A sentence with a number that is not in the facts is never spoken.
          </li>
        </ul>
      </Section>

      <Limits />

      <Section title="Where it runs">
        <ul className="space-y-2 text-base text-ink-2">
          <li>
            <b className="text-ink">One AWS project</b> in Asia Pacific (Sydney), with one CloudFormation stack, <span className="font-mono text-sm">frost-alert</span>.
            It holds everything in the diagram: the schedules, the pipeline, the three functions, the API, the tables, the bucket, the alarm and the
            Amplify app that serves this page.
          </li>
          <li>The schedules run on India time (Asia/Kolkata), whatever the Region.</li>
          <li>The model is fitted offline from public station records; only its files go to the bucket. Nothing is trained in the cloud.</li>
        </ul>
      </Section>

      </div>

      <PublishedWork />

      <Section title="Data and credits">
        <p className="text-sm text-ink-2">
          Forecasts: Open-Meteo (CC BY 4.0). Station readings: the official SYNOP night minimum (via OGIMET), with Meteostat (CC BY-NC 4.0) as a
          fall-back. Advice: Punjab Agricultural University and IMD agromet advisories. Voice: Amazon Polly.
        </p>
      </Section>
    </div>
  )
}

// What published work says, each with the source we read (docs/claims.md, rows L1 to L5; the reading notes are
// services/forecast/FROST_LITERATURE.md and RESEARCH.md). These are other people's results, never ours.
const PUBLISHED: { head: string; body: string; source: string; url: string }[] = [
  {
    head: 'The method is a standard one.',
    body: 'We correct a weather forecast with past station readings and give a chance, not a yes or no. Forecasters call this EMOS.',
    source: 'Gneiting and others, Monthly Weather Review, 2005',
    url: 'https://sites.stat.washington.edu/raftery/Research/PDF/gneiting2005.pdf',
  },
  {
    head: 'Frost forecasts with real frost records look like ours.',
    body: 'In South Korea, an evening forecast scored against frost seen at staffed stations caught 84% of frost mornings, and 63% of its alerts were false.',
    source: 'Noh and others, Atmosphere, 2021',
    url: 'https://www.mdpi.com/2073-4433/12/7/846',
  },
  {
    head: 'A line above 0 °C at the station is normal.',
    body: 'Australia’s weather bureau reads 2.2 °C at the station’s height as ground close to 0 °C. On a clear, still night the ground runs colder than the air above it.',
    source: 'Bureau of Meteorology, “About frost”',
    url: 'https://www.bom.gov.au/climate/map/frost/what-is-frost.shtml',
  },
  {
    head: 'Frost is common in this region.',
    body: 'At Hisar, the agricultural university’s observatory recorded frost at grass level on about 27 days a winter between 1982 and 2002.',
    source: 'Satyawan, Ram Niwas and Khichar, Annals of Arid Zone, 2008',
    url: 'https://epubs.icar.org.in/index.php/AAZ/article/download/64849/27197/163178',
  },
  {
    head: 'The action is the farm university’s advice.',
    body: 'Punjab Agricultural University advises light irrigation to protect crops from frost, and the weather office advises covering young plants. Every row of our advice table names its source.',
    source: 'PAU advisory, reported by The Tribune, 15 Dec 2024',
    url: 'https://www.tribuneindia.com/news/punjab/pau-advises-farmers-to-protect-crops-from-frost',
  },
]

/** The research the idea stands on: five short lines, each with its source. Kept at the foot of the page. */
function PublishedWork() {
  return (
    <Section title="What published work says" kicker="Other people’s results, with the source we read. None of it proves our own calls: those are checked on Past days.">
      <ul className="grid gap-x-8 gap-y-4 lg:grid-cols-2" data-testid="published-work">
        {PUBLISHED.map((p) => (
          <li key={p.url} className="text-sm text-ink-2">
            <b className="text-base text-ink">{p.head}</b> {p.body}{' '}
            <a className="link whitespace-normal" href={p.url} target="_blank" rel="noreferrer">
              {p.source}
            </a>
          </li>
        ))}
      </ul>
    </Section>
  )
}

/** What it cannot do. The bad winter is read from wall.json, never typed in. */
function Limits() {
  const wall = useAsync(getWall, 'wall')
  const w = wall.data
  const worst = w?.byWinter.find((b) => b.winter === w.worstWinter)
  return (
    <section className="card bg-band-amber-tint p-5" aria-labelledby="limits-h">
      <h2 id="limits-h" className="text-h2 font-bold">
        What it cannot do
      </h2>
      <ul className="mt-3 space-y-3 text-base text-ink">
        <li>
          <b>It measures air, not frost.</b> Weather stations read the air 2 m above the ground. Leaves and soil get colder, so frost can form on a
          night the station stays above {w ? `${w.thresholdC} °C` : 'the line'}. We call such nights cold nights, never frost.
        </li>
        <li>
          <b>One forecast per 25 km square.</b> Every field in the square gets the same call; a hollow or a river bank can be colder.
        </li>
        <li>
          <b>The low-lying switch is a rule of thumb.</b> It moves the line from 4 °C to 5 °C because cold air settles in low spots. It was not fitted
          from data.
        </li>
        <li>
          <b>Some winters go badly.</b>{' '}
          {worst
            ? `In winter ${worst.winter.replace('-', '–')} it caught ${ofText(worst.caught, worst.coldNights)} cold nights across ${worst.towns} towns. That winter is on the Past days page, not hidden.`
            : 'The worst winter is on the Past days page, not hidden.'}{' '}
          <Link to="/score" className="link">
            See every call
          </Link>
        </li>
        <li>
          <b>No farmer has used it through a whole season yet.</b> Replays and simulated answers are labelled wherever they appear.
        </li>
      </ul>
    </section>
  )
}

/** Full-width diagram for screen capture (#/diagram): no phone frame. */
export function DiagramPage() {
  const cfg = useConfig()
  return (
    <div className="min-h-dvh bg-page px-10 py-10">
      <div className="mx-auto max-w-[1400px]">
        <div className="mb-8 flex items-center gap-3">
          <BrandMark size={40} />
          <div>
            <p className="text-h2 font-bold">{cfg.brand.name} on AWS</p>
            <p className="text-sm text-muted">{cfg.brand.promise}</p>
          </div>
          <Link to="/about" className="btn ml-auto min-h-11 bg-surface px-4 text-sm text-ink">
            Back to How it works
          </Link>
        </div>
        <ArchitectureDiagram wide />
      </div>
    </div>
  )
}
