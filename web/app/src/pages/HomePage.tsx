import { Link } from 'react-router-dom'
import { BrandMark, DownloadIcon } from '../components/Icons'

/** What the app does, one card per use, and the way in: install the Android app or open tonight's card. */
const USES: { title: string; hi: string; text: string; tone: string }[] = [
  { title: 'Tonight’s frost chance', hi: 'आज रात पाले का खतरा', text: 'One number for your area every evening, with a colour: green, amber or red.', tone: 'bg-mustard' },
  { title: 'One thing to do', hi: 'क्या करें', text: 'A single action for your crop, potato or mustard, to finish before night.', tone: 'bg-surface' },
  { title: 'Read aloud in Hindi', hi: 'आवाज़ संदेश', text: 'The same advice as a short Hindi voice note, for anyone who would rather listen.', tone: 'bg-ice' },
  { title: 'Works with no signal', hi: 'बिना नेटवर्क', text: 'The last card you opened stays on the phone and opens without the internet.', tone: 'bg-surface' },
  { title: 'Checked every morning', hi: 'अगली सुबह जाँच', text: 'The weather station’s reading is shown beside last night’s call, right or wrong.', tone: 'bg-accent-tint' },
  { title: 'Tell us what your field saw', hi: 'क्या आपके खेत में पाला पड़ा?', text: 'One tap, yes or no. Your answer joins the public score for your area.', tone: 'bg-surface' },
  { title: 'A public record', hi: 'सबके सामने स्कोर', text: 'Every call it would have made over four winters, misses and false alarms included.', tone: 'bg-ice' },
]

export function HomePage() {
  const apk = import.meta.env.VITE_APK_URL as string | undefined
  return (
    <div className="flex flex-col gap-5 pb-8" data-testid="home-page">
      <section className="card flex flex-col gap-4 bg-mustard p-5">
        <div className="flex items-center gap-3">
          <BrandMark size={44} />
          <p className="text-sm font-bold uppercase tracking-wide">Frost Alert · पाला चेतावनी</p>
        </div>
        <h1 className="font-display text-4xl font-bold leading-tight">Know tonight’s frost risk before dark.</h1>
        <p className="text-lg text-ink-2">One call at dusk for potato and mustard farmers in north India, and one thing to do about it. Scored against the weather station every morning.</p>
        <div className="flex flex-col gap-3">
          {apk ? (
            <a href={apk} download className="btn flex items-center justify-center gap-2 bg-accent text-lg font-bold text-white" data-testid="home-apk">
              <DownloadIcon size={22} strokeWidth={2.4} /> Install the Android app
            </a>
          ) : null}
          <Link to="/" className="btn flex items-center justify-center bg-surface text-lg font-bold">Open tonight’s card</Link>
        </div>
        {apk ? <p className="text-sm text-ink-2">A small download. Your phone may ask you to allow installing from the browser.</p> : null}
      </section>

      <h2 className="font-display text-2xl font-bold">What you can do with it</h2>
      <ul className="flex flex-col gap-3">
        {USES.map((u, i) => (
          <li key={u.title} className={`card flex gap-3 p-4 ${u.tone}`}>
            <span className="grid size-9 shrink-0 place-items-center rounded-full border-[3px] border-ink bg-surface font-display font-bold">{i + 1}</span>
            <span>
              <span className="block text-lg font-bold">{u.title}</span>
              <span className="block text-base font-semibold" lang="hi">{u.hi}</span>
              <span className="block text-base text-ink-2">{u.text}</span>
            </span>
          </li>
        ))}
      </ul>

      <section className="card flex flex-col gap-3 p-4">
        <h2 className="font-display text-xl font-bold">See it on a real cold night</h2>
        <p className="text-base text-ink-2">Amritsar, 10 January 2026: the call, the Hindi card and what the station read next morning.</p>
        <Link to="/night/2026-01-10?town=amritsar&winter=2025-26&crop=potato" className="btn flex items-center justify-center bg-surface font-bold">Replay that evening</Link>
        <Link to="/wall" className="btn flex items-center justify-center bg-surface font-bold">Every call, on the wall</Link>
      </section>
    </div>
  )
}
