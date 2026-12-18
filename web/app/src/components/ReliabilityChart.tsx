import { BAND, int } from '../lib/bands'
import { useLines } from '../lib/lines'
import type { ReliabilityBin } from '../types'

const W = 340
const H = 290
const M = { l: 40, r: 14, t: 26, b: 54 }
const PW = W - M.l - M.r
const PH = H - M.t - M.b
const x = (p: number) => M.l + p * PW
const y = (f: number) => M.t + (1 - f) * PH
const r = (count: number) => Math.min(13, Math.max(3.5, 2.5 + Math.sqrt(count) / 2.4))
const TICKS = [0, 0.25, 0.5, 0.75, 1]

/** "When it said 25%, did it freeze 25% of the time?" Hand-drawn SVG; a table of the same numbers follows. */
export function ReliabilityChart({ bins, caption }: { bins: ReliabilityBin[]; caption: string }) {
  const lines = useLines()
  const pts = bins.filter((b) => b.count > 0)
  const path = pts.map((b, i) => `${i ? 'L' : 'M'}${x(b.meanPredicted).toFixed(1)},${y(b.observedFrequency).toFixed(1)}`).join('')
  return (
    <figure>
      <svg viewBox={`0 0 ${W} ${H}`} className="h-auto w-full" role="img" aria-label={caption}>
        <text x={M.l} y={14} className="fill-muted text-[11px] font-semibold">
          How often the station fell to 4 °C or below
        </text>
        {TICKS.map((t) => (
          <g key={t}>
            <line x1={x(0)} x2={x(1)} y1={y(t)} y2={y(t)} stroke="#E2E7EE" strokeWidth={1} />
            <text x={M.l - 8} y={y(t) + 4} textAnchor="end" className="fill-muted text-[11px] tabular">
              {t * 100}%
            </text>
            <text x={x(t)} y={y(0) + 34} textAnchor="middle" className="fill-muted text-[11px] tabular">
              {t * 100}%
            </text>
          </g>
        ))}
        {/* band zones along the x axis, at the lines from config / wall.json */}
        {lines ? (
          <>
            <rect x={x(0)} y={y(0) + 8} width={x(lines.amber) - x(0)} height={6} rx={2} fill={BAND.green.hex} />
            <rect x={x(lines.amber) + 1} y={y(0) + 8} width={x(lines.red) - x(lines.amber) - 1} height={6} rx={2} fill={BAND.amber.hex} />
            <rect x={x(lines.red) + 1} y={y(0) + 8} width={x(1) - x(lines.red) - 1} height={6} rx={2} fill={BAND.red.hex} />
          </>
        ) : null}
        <text x={x(1)} y={H - 4} textAnchor="end" className="fill-muted text-[11px] font-semibold">
          What we said: frost risk →
        </text>
        <line x1={x(0)} y1={y(0)} x2={x(1)} y2={y(1)} stroke="#5B6676" strokeWidth={1.2} strokeDasharray="4 4" />
        <text
          x={x(0.62)}
          y={y(0.62) - 8}
          transform={`rotate(${(-Math.atan(PH / PW) * 180) / Math.PI} ${x(0.62)} ${y(0.62) - 8})`}
          textAnchor="middle"
          className="fill-muted text-[10px]"
        >
          said = happened
        </text>
        <path d={path} fill="none" stroke="#3730A3" strokeWidth={1.6} strokeLinejoin="round" opacity={0.55} />
        {pts.map((b) => (
          <circle key={b.binLow} cx={x(b.meanPredicted)} cy={y(b.observedFrequency)} r={r(b.count)} fill="#3730A3" fillOpacity={0.88} stroke="#fff" strokeWidth={1.5}>
            <title>
              {`Said ${Math.round(b.meanPredicted * 100)}% on average over ${b.count} nights; the station fell to 4 °C or below on ${b.events} (${Math.round(b.observedFrequency * 100)}%).`}
            </title>
          </circle>
        ))}
      </svg>
      <figcaption className="mt-2 text-sm text-muted">{caption}</figcaption>
      <details className="mt-2 text-sm">
        <summary className="inline-flex min-h-12 cursor-pointer items-center font-semibold text-accent">See the numbers</summary>
        <table className="mt-1 w-full text-left tabular">
          <thead className="text-xs text-muted">
            <tr>
              <th className="py-1 font-semibold">We said</th>
              <th className="py-1 text-right font-semibold">Nights</th>
              <th className="py-1 text-right font-semibold">Cold</th>
              <th className="py-1 text-right font-semibold">Share</th>
            </tr>
          </thead>
          <tbody>
            {bins.map((b) => (
              <tr key={b.binLow} className="border-t border-line">
                <td className="py-1.5">
                  {Math.round(b.binLow * 100)}–{Math.round(b.binHigh * 100)}% (avg {(b.meanPredicted * 100).toFixed(1)}%)
                </td>
                <td className="py-1.5 text-right">{int(b.count)}</td>
                <td className="py-1.5 text-right">{int(b.events)}</td>
                <td className="py-1.5 text-right">{(b.observedFrequency * 100).toFixed(1)}%</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </figure>
  )
}
