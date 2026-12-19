import { useMemo, useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { ApiError, signup } from '../api'
import { CheckIcon, CropIcon, LocateIcon } from '../components/Icons'
import { RetryLine } from '../components/ui'
import { CROP_LABEL, stateName } from '../lib/bands'
import { useConfig } from '../lib/config'
import { istParts } from '../lib/dates'
import { clearFarmer, getFarmerId, getFarmerSummary, setFarmerId } from '../lib/storage'
import type { Crop } from '../types'

const MY_LOCATION = '__me__'

// Shown beside the form on a laptop: what signing up starts.
const NEXT = [
  'At 4:30 PM India time your area gets tonight’s call.',
  'Your card shows the chance, one thing to do and a Hindi voice note.',
  'Next morning the weather station’s reading goes beside the call.',
]

type Geo = { lat: number; lon: number } | null

/** Set-up in 20 seconds: town or "use my location", crop, sowing date, low-lying switch, optional name. */
export function SetupPage() {
  const cfg = useConfig()
  const nav = useNavigate()
  const towns = useMemo(() => [...cfg.towns].sort((a, b) => a.name.localeCompare(b.name)), [cfg.towns])
  const [town, setTown] = useState('')
  const [geo, setGeo] = useState<Geo>(null)
  const [geoMsg, setGeoMsg] = useState<string | null>(null)
  const [locating, setLocating] = useState(false)
  const [crop, setCrop] = useState<Crop | null>(null)
  const [sowing, setSowing] = useState('')
  const [lowLying, setLowLying] = useState(false)
  const [name, setName] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [touched, setTouched] = useState(false)
  const existing = getFarmerId()
  const summary = getFarmerSummary()
  const today = istParts().date

  function useMyLocation() {
    setGeoMsg(null)
    if (!('geolocation' in navigator)) {
      setGeoMsg('This browser cannot share its location. Pick the nearest town instead.')
      return
    }
    setLocating(true)
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setLocating(false)
        const lat = Math.round(pos.coords.latitude * 100) / 100
        const lon = Math.round(pos.coords.longitude * 100) / 100
        if (lat < 6 || lat > 38 || lon < 68 || lon > 98) {
          setGeoMsg('That location is outside India. Pick the nearest town instead.')
          return
        }
        setGeo({ lat, lon })
        setTown(MY_LOCATION)
      },
      () => {
        setLocating(false)
        setGeoMsg('We could not get your location. Pick the nearest town instead.')
      },
      { enableHighAccuracy: false, timeout: 10_000, maximumAge: 600_000 },
    )
  }

  const place = town === MY_LOCATION ? (geo ? { name: 'My location', ...geo } : null) : towns.find((t) => t.name === town) ?? null
  const missing = [!place && 'where your field is', !crop && 'your crop', !sowing && 'the sowing date'].filter(Boolean) as string[]

  async function submit(e: FormEvent) {
    e.preventDefault()
    setTouched(true)
    setError(null)
    if (missing.length || !place || !crop) return
    setBusy(true)
    try {
      const f = await signup({
        ...(name.trim() ? { name: name.trim().slice(0, 60) } : {}),
        village: place.name.slice(0, 80),
        lat: place.lat,
        lon: place.lon,
        crop,
        sowingDate: sowing,
        lowLying,
        language: 'hi',
      })
      setFarmerId(f.farmerId, { crop: f.crop, village: f.village })
      nav('/tonight', { replace: true })
    } catch (err) {
      setError(
        err instanceof ApiError && err.isRateLimited
          ? 'Many people are signing up right now. Try again in a moment.'
          : err instanceof ApiError && err.status === 400
            ? `That did not work: ${err.message}`
            : 'We could not save your field. Your answers are still here.',
      )
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="space-y-5 lg:grid lg:grid-cols-[minmax(0,0.8fr)_minmax(0,1.2fr)] lg:items-start lg:gap-12 lg:space-y-0">
      {/* Laptop: the why and what-happens-next on the left, the form on the right. Phone: one column, form first. */}
      <div className="space-y-5 lg:sticky lg:top-[104px]">
      <div>
        <p className="eyebrow text-accent">Set up · about 20 seconds</p>
        <h1 className="mt-1 text-h1 font-bold lg:text-4xl">Your field</h1>
        <p className="mt-2 text-base text-ink-2 lg:text-lg">No password and no account. We keep one ID on this device so your card opens next time.</p>
      </div>

      {existing ? (
        <div className="flex items-center gap-3 rounded-btn bg-accent-tint px-4 py-3 text-sm text-ink-2">
          <span className="flex-1">
            You are set up{summary ? ` (${CROP_LABEL[summary.crop] ?? summary.crop}, ${summary.village})` : ''}. Saving again replaces it.
          </span>
          <button
            type="button"
            className="inline-flex min-h-12 shrink-0 items-center rounded-btn px-3 font-semibold text-accent hover:bg-surface"
            onClick={() => {
              clearFarmer()
              nav('/tonight', { replace: true })
            }}
          >
            Use the demo farmer
          </button>
        </div>
      ) : null}

      <ol className="hidden space-y-3 lg:block" aria-label="What happens next">
        {NEXT.map((step, i) => (
          <li key={step} className="card flex items-center gap-3 p-4">
            <span className="grid size-9 shrink-0 place-items-center rounded-full border-[3px] border-ink bg-mustard font-bold tabular">{i + 1}</span>
            <span className="text-base text-ink-2">{step}</span>
          </li>
        ))}
      </ol>
      </div>

      <form onSubmit={submit} className="space-y-5" noValidate>
        <div className="space-y-5 lg:grid lg:grid-cols-2 lg:items-stretch lg:gap-5 lg:space-y-0">
        <fieldset className="card space-y-3 p-5">
          <legend className="sr-only">Where is your field?</legend>
          <label htmlFor="town" className="block text-lg font-semibold">
            Where is your field?
          </label>
          <select
            id="town"
            value={town}
            onChange={(e) => setTown(e.target.value)}
            className="block min-h-12 w-full rounded-btn border border-line-strong bg-surface px-3 text-base font-medium"
            aria-invalid={touched && !place}
          >
            <option value="">Choose the nearest town</option>
            {geo ? <option value={MY_LOCATION}>My location ({geo.lat.toFixed(2)}, {geo.lon.toFixed(2)})</option> : null}
            {towns.map((t) => (
              <option key={t.name} value={t.name}>
                {t.name}
                {t.state ? `, ${stateName(t.state)}` : ''}
              </option>
            ))}
          </select>
          <button type="button" className="btn-quiet w-full" onClick={useMyLocation} disabled={locating}>
            <LocateIcon size={20} />
            {locating ? 'Finding you…' : geo ? 'Location found' : 'Use my location'}
          </button>
          {geoMsg ? <p className="text-sm text-band-red-ink">{geoMsg}</p> : null}
          <p className="text-xs text-muted">Your position is rounded to about 1 km. The forecast is for your 25 km area.</p>
        </fieldset>

        <fieldset className="card p-5">
          <legend className="float-left mb-3 w-full text-lg font-semibold">Your crop</legend>
          <div className="clear-both grid grid-cols-2 gap-3" role="radiogroup" aria-label="Your crop">
            {(cfg.crops.length ? cfg.crops : (['potato', 'mustard'] as Crop[])).map((c) => {
              const on = crop === c
              return (
                <button
                  key={c}
                  type="button"
                  role="radio"
                  aria-checked={on}
                  onClick={() => setCrop(c)}
                  className={`relative flex min-h-28 flex-col items-center justify-center gap-2 rounded-[16px] border-2 text-lg font-semibold transition-colors ${
                    on ? 'border-accent bg-accent-tint text-accent' : 'border-line bg-surface text-ink hover:border-line-strong'
                  }`}
                >
                  <CropIcon crop={c} size={40} strokeWidth={1.6} />
                  {CROP_LABEL[c]}
                  {on ? (
                    <span className="absolute right-2.5 top-2.5 grid size-6 place-items-center rounded-full bg-accent text-white">
                      <CheckIcon size={14} strokeWidth={3} />
                    </span>
                  ) : null}
                </button>
              )
            })}
          </div>
        </fieldset>
        </div>

        <div className="card space-y-5 p-5 lg:grid lg:grid-cols-2 lg:gap-x-8 lg:gap-y-5 lg:space-y-0">
          <div>
            <label htmlFor="sowing" className="block text-lg font-semibold">
              Sowing date
            </label>
            <p className="text-sm text-muted">The crop’s age changes the advice.</p>
            <input
              id="sowing"
              type="date"
              value={sowing}
              max={today}
              onChange={(e) => setSowing(e.target.value)}
              className="mt-2 block min-h-12 w-full rounded-btn border border-line-strong bg-surface px-3 text-base font-medium"
              aria-invalid={touched && !sowing}
            />
          </div>

          <label className="flex min-h-12 cursor-pointer items-start justify-between gap-4 lg:col-span-2 lg:row-start-2">
            <span>
              <span className="block text-lg font-semibold">My field is low-lying</span>
              <span className="block text-sm text-muted">Cold air settles in low fields, so we warn at 5 °C instead of 4 °C.</span>
            </span>
            <span className="relative mt-1 inline-flex shrink-0">
              <input type="checkbox" role="switch" className="peer sr-only" checked={lowLying} onChange={(e) => setLowLying(e.target.checked)} />
              <span className="h-8 w-14 rounded-full bg-line-strong transition-colors peer-checked:bg-accent peer-focus-visible:outline peer-focus-visible:outline-3 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-accent" />
              <span className="absolute left-1 top-1 size-6 rounded-full bg-white shadow transition-transform peer-checked:translate-x-6" />
            </span>
          </label>

          <div>
            <label htmlFor="name" className="block text-lg font-semibold">
              Your name <span className="text-sm font-normal text-muted">(optional)</span>
            </label>
            <input
              id="name"
              type="text"
              autoComplete="given-name"
              maxLength={60}
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="mt-2 block min-h-12 w-full rounded-btn border border-line-strong bg-surface px-3 text-base"
            />
          </div>
        </div>

        {touched && missing.length ? (
          <p className="text-sm font-semibold text-band-red-ink" role="alert">
            Still needed: {missing.join(', ')}.
          </p>
        ) : null}
        {error ? <RetryLine message={error} /> : null}

        <button type="submit" className="btn-primary w-full lg:w-auto lg:px-10" disabled={busy}>
          {busy ? 'Saving…' : 'Start my evening calls'}
        </button>
        <p className="text-center text-xs text-muted lg:text-left">The voice note is in Hindi. The card can be read in Hindi or English.</p>
      </form>
    </div>
  )
}
