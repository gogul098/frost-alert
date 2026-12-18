import { degC } from '../lib/bands'
import { useContext } from 'react'
import { ConfigContext } from '../lib/config'
import type { Alert } from '../types'
import { ChevronDown } from './Icons'

const INPUTS: { key: string; label: string; unit: string; digits: number }[] = [
  { key: 'tmin_fc', label: 'Raw forecast low tonight', unit: '°C', digits: 1 },
  { key: 'tmax_day', label: 'Daytime high', unit: '°C', digits: 1 },
  { key: 'dew20', label: 'Dew point at 8 PM', unit: '°C', digits: 1 },
  { key: 'rh20', label: 'Humidity at 8 PM', unit: '%', digits: 0 },
  { key: 'cloud_night', label: 'Cloud overnight', unit: '%', digits: 0 },
  { key: 'wind_night', label: 'Wind overnight', unit: 'km/h', digits: 1 },
]

function sourceLabel(src: string): string {
  if (src.startsWith('replay')) return `Replay of an archived forecast (${src})`
  if (src === 'live') return 'Live forecast from Open-Meteo, fetched at 4:30 PM India time'
  return src
}

/** "Why this number?": every figure comes from alert.why; the limits are always stated. */
export function WhyPanel({ alert }: { alert: Alert }) {
  const w = alert.why
  const line = w.thresholdC
  const learn = Boolean(useContext(ConfigContext)?.features.learn)
  return (
    <details className="group rounded-[16px] ring-1 ring-line [&_summary::-webkit-details-marker]:hidden">
      <summary className="flex min-h-12 cursor-pointer list-none items-center justify-between gap-3 rounded-[16px] px-4 text-lg font-semibold">
        Why this number?
        <ChevronDown size={20} className="text-muted transition-transform duration-200 group-open:rotate-180" />
      </summary>
      <div className="space-y-4 px-4 pb-5 text-base text-ink-2">
        <p>
          Our model expects tonight’s low to be <b className="text-ink tabular">{degC(w.tminC)}</b>, give or take{' '}
          <b className="text-ink tabular">{w.sdC.toFixed(1)} °C</b>. The chance that the air falls to{' '}
          <b className="text-ink">{line.toFixed(0)} °C or below</b> is <b className="text-ink tabular">{alert.chancePct}%</b>.
        </p>
        <p>
          {w.lowLyingApplied
            ? `Your field is low-lying, and cold air settles there, so we use a ${line.toFixed(0)} °C frost line instead of 4 °C. This is a stated assumption; it was not fitted from data.`
            : `We use a ${line.toFixed(0)} °C line for the air at 2 m. On such nights frost on leaves is likely; it is not measured.`}
        </p>
        <dl className="grid grid-cols-[1fr_auto] gap-x-4 gap-y-2 rounded-btn bg-page p-3 text-sm">
          {INPUTS.filter((i) => w.inputs?.[i.key] != null).map((i) => (
            <div key={i.key} className="contents">
              <dt className="text-muted">{i.label}</dt>
              <dd className="text-right font-semibold text-ink tabular">
                {w.inputs[i.key].toFixed(i.digits)} {i.unit}
              </dd>
            </div>
          ))}
          {learn ? (
            <div className="contents">
              <dt className="text-muted">Area adjustment from morning reports</dt>
              <dd className="text-right font-semibold text-ink tabular">
                {w.areaCorrectionC.toFixed(1)} °C · {w.reportsUsed} reports
              </dd>
            </div>
          ) : null}
          <div className="contents">
            <dt className="text-muted">Rain or cloud tonight</dt>
            <dd className="text-right font-semibold text-ink">{w.rainOrCloudyNight ? 'Yes' : 'No'}</dd>
          </div>
        </dl>
        <p className="text-sm">
          For your area (one 25 km forecast square), adjusted for your field. Data: {sourceLabel(w.source)}. Model{' '}
          {w.modelVersion}.
        </p>
        <div className="rounded-btn bg-band-amber-tint p-3 text-sm text-ink">
          <p className="font-semibold">What this cannot see</p>
          <ul className="mt-1 list-disc space-y-1 pl-5">
            <li>Weather stations measure the air at 2 m, not frost on a leaf. The ground is colder.</li>
            <li>The forecast covers a 25 km square, not your exact field.</li>
          </ul>
        </div>
        {alert.source?.url ? (
          <p className="text-sm">
            The action comes from a fixed advice table, not from a model:{' '}
            <a className="link" href={alert.source.url} target="_blank" rel="noreferrer">
              {alert.source.name}
            </a>
            .
          </p>
        ) : null}
      </div>
    </details>
  )
}
