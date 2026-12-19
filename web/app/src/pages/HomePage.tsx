import { Link } from 'react-router-dom'
import { getSeason, getWall } from '../api'
import { BandIcon, BrandMark, ChevronRight, DownloadIcon, SunriseIcon } from '../components/Icons'
import { Skeleton } from '../components/ui'
import { WallTotals } from '../components/Wall'
import { BAND, obsC } from '../lib/bands'
import { useConfig } from '../lib/config'
import { addDays, fmtDate } from '../lib/dates'
import { isStandalone, useInstall } from '../lib/install'
import { OUTCOME_LABEL } from '../lib/season'
import { useAsync } from '../lib/useAsync'
import { useWide } from '../lib/useWide'

/**
 * What the app does and the way in. A phone reads it as one column; a laptop gets the same blocks side by side.
 * The numbers on this page come from the data files (the hero night's row, the wall's totals), never typed here.
 */
type Use = { title: string; hi: string; text: string }

const AT_DUSK: Use[] = [
  { title: 'Tonight’s frost chance', hi: 'आज रात पाले का खतरा', text: 'One number for your area, in green, amber or red.' },
  { title: 'One thing to do', hi: 'क्या करें', text: 'One action for your potato or mustard crop, to finish before night.' },
  { title: 'A Hindi voice note', hi: 'आवाज़ संदेश', text: 'The same advice read aloud, for anyone who would rather listen.' },
  { title: 'Works with no signal', hi: 'बिना नेटवर्क', text: 'The last card you opened stays on the phone.' },
]

const NEXT_MORNING: Use[] = [
  { title: 'Checked against the station', hi: 'अगली सुबह जाँच', text: 'The weather station’s reading goes beside last night’s call, right or wrong.' },
  { title: 'Your field’s answer', hi: 'क्या आपके खेत में पाला पड़ा?', text: 'One tap, yes or no. You then see what others in your area said.' },
  { title: 'A public record', hi: 'सबके सामने स्कोर', text: 'Every call it would have made over four winters, misses and false alarms included.' },
]

function Uses({ id, title, note, items, start, chip, cols }: { id: string; title: string; note: string; items: Use[]; start: number; chip: string; cols: string }) {
  return (
    <section aria-labelledby={id}>
      <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <h2 id={id} className="text-h1 font-bold">
          {title}
        </h2>
        <p className="text-base text-muted">{note}</p>
      </div>
      <ul className={`mt-4 grid gap-3 lg:gap-5 ${cols}`}>
        {items.map((u, i) => (
          <li key={u.title} className="card flex gap-3 p-4 lg:flex-col lg:gap-4 lg:p-5">
            <span className={`grid size-9 shrink-0 place-items-center rounded-full border-[3px] border-ink font-bold tabular ${chip}`}>{start + i}</span>
            <span className="min-w-0">
              <span className="block text-lg font-bold leading-snug">{u.title}</span>
              <span className="block text-sm font-semibold text-muted" lang="hi">
                {u.hi}
              </span>
              <span className="mt-1 block text-base text-ink-2">{u.text}</span>
            </span>
          </li>
        ))}
      </ul>
    </section>
  )
}

/** The hero evening: the call, then what the station read next morning. Both from that night's row in the season file. */
function RealNight() {
  const cfg = useConfig()
  const date = cfg.demo.heroDate
  const season = useAsync(() => getSeason(cfg.season.town, cfg.season.winter), `${cfg.season.town}_${cfg.season.winter}`)
  const n = season.data?.nights.find((x) => x.date === date)
  const b = n ? BAND[n.band] : null
  return (
    <section aria-label="A real cold night" className="card flex flex-col gap-3 p-4 lg:p-5" data-testid="home-night">
      <p className="eyebrow text-muted">A real cold night · {cfg.season.name}</p>
      {n && b ? (
        <>
          <div className={`rounded-btn border-[3px] border-ink p-4 ${b.fill}`}>
            <p className="text-sm font-semibold">Evening of {fmtDate(date, { year: true })} · our call</p>
            <p className="mt-2 flex flex-wrap items-end gap-x-3 gap-y-1">
              <span className="text-[52px] font-bold leading-none tracking-[-0.03em] tabular">{n.chancePct}%</span>
              <span className="inline-flex items-center gap-1.5 pb-1 text-lg font-semibold">
                <BandIcon band={n.band} size={20} strokeWidth={2.2} />
                {b.word}
              </span>
            </p>
          </div>
          <div className="rounded-btn border-[3px] border-ink bg-ink p-4 text-white">
            <p className="inline-flex items-center gap-1.5 text-sm font-semibold">
              <SunriseIcon size={15} strokeWidth={2.2} />
              Next morning, {fmtDate(addDays(date, 1))} · the station
            </p>
            <p className="mt-2 flex flex-wrap items-end gap-x-3 gap-y-1">
              <span className="text-[52px] font-bold leading-none tracking-[-0.03em] tabular">{obsC(n.observedTminC)}</span>
              <span className="pb-1 text-lg font-semibold">{OUTCOME_LABEL[n.outcome]}</span>
            </p>
          </div>
        </>
      ) : season.loading ? (
        <Skeleton className="h-48 w-full" />
      ) : (
        <p className="text-base text-ink-2">The call, the Hindi card and what the station read next morning.</p>
      )}
      <Link to={`/night/${date}?town=${cfg.season.town}&winter=${cfg.season.winter}&crop=potato`} className="btn bg-surface">
        Replay that evening
        <ChevronRight size={18} strokeWidth={2.4} />
      </Link>
    </section>
  )
}

export function HomePage() {
  const apk = isStandalone() ? undefined : (import.meta.env.VITE_APK_URL as string | undefined)
  const install = useInstall()
  const wide = useWide()
  const wall = useAsync(getWall, 'wall')
  // On a phone the way in is the app; on a laptop it is tonight's card.
  const main = 'btn bg-accent text-white hover:bg-accent-deep'
  const quiet = 'btn bg-surface'
  return (
    <div className="flex flex-col gap-8 pb-8 lg:gap-14" data-testid="home-page">
      <section className="card grid gap-5 bg-mustard p-5 lg:grid-cols-[minmax(0,1.15fr)_minmax(0,0.85fr)] lg:items-center lg:gap-12 lg:p-12">
        <div className="flex flex-col gap-4 lg:gap-6">
          <div className="flex items-center gap-3">
            <BrandMark size={44} />
            <p className="text-sm font-bold uppercase tracking-wide">
              Frost Alert · <span lang="hi">पाला चेतावनी</span>
            </p>
          </div>
          <h1 className="text-4xl font-bold leading-tight lg:text-[60px] lg:leading-[1.04] lg:tracking-[-0.02em]">Know tonight’s frost risk before dark.</h1>
          <p className="max-w-[52ch] text-lg text-ink-2 lg:text-xl">
            One call at dusk for potato and mustard farmers in north India, with one thing to do about it. Every call is checked against the weather
            station the next morning.
          </p>
          <div className="flex flex-col gap-3 sm:flex-row sm:flex-wrap">
            {wide ? (
              <Link to="/" className={main}>
                Open tonight’s card
              </Link>
            ) : null}
            {apk ? (
              <a href={apk} download className={wide ? quiet : main} data-testid="home-apk">
                <DownloadIcon size={22} strokeWidth={2.4} /> Install the Android app
              </a>
            ) : null}
            {wide ? null : (
              <Link to="/" className={apk ? quiet : main}>
                Open tonight’s card
              </Link>
            )}
          </div>
          {apk ? <p className="text-sm text-ink-2">For Android phones. A small download; the phone may ask you to allow installs from the browser.</p> : null}
          {install && !wide ? (
            <button type="button" onClick={install} className="link min-h-12 self-start text-left text-base" data-testid="home-install">
              {apk ? 'Or add it to your Home screen: full screen, nothing to download' : 'Add it to your Home screen: full screen, nothing to download'}
            </button>
          ) : null}
        </div>
        <RealNight />
      </section>

      <Uses
        id="dusk-h"
        title="At dusk"
        note="Before the cold arrives."
        items={AT_DUSK}
        start={1}
        chip="bg-mustard"
        cols="sm:grid-cols-2 lg:grid-cols-4"
      />
      <Uses
        id="morning-h"
        title="Next morning"
        note="The call is checked in the open."
        items={NEXT_MORNING}
        start={AT_DUSK.length + 1}
        chip="bg-ice"
        cols="sm:grid-cols-2 lg:grid-cols-3"
      />

      <section aria-labelledby="record-h" className="card flex flex-col gap-4 p-5 lg:gap-6 lg:p-10">
        <div>
          <h2 id="record-h" className="text-h1 font-bold">
            The record, misses included
          </h2>
          <p className="mt-2 max-w-[62ch] text-base text-ink-2 lg:text-lg">
            Every call it would have made is on the wall, each one checked against the station’s reading the next morning.
          </p>
        </div>
        {wall.data ? <WallTotals wall={wall.data} size={wide ? 'lg' : 'sm'} /> : wall.loading ? <Skeleton className="h-24 w-full" /> : null}
        <div className="flex flex-col gap-3 sm:flex-row">
          <Link to="/wall" className={quiet}>
            Every call, on the wall
          </Link>
          <Link to="/score" className={quiet}>
            How the score is counted
          </Link>
        </div>
      </section>
    </div>
  )
}
