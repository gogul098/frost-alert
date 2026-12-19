// Small shared pieces: band badge, tags, retry line, skeleton, section card.
import type { ReactNode } from 'react'
import { BAND } from '../lib/bands'
import type { Band } from '../types'
import { BandIcon, InfoIcon, RetryIcon } from './Icons'

export function BandBadge({ band, size = 'md', pctText }: { band: Band; size?: 'sm' | 'md'; pctText?: string }) {
  const b = BAND[band]
  const sm = size === 'sm'
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full font-semibold ${b.tint} ${b.ink} ${
        sm ? 'px-2 py-0.5 text-xs' : 'px-2.5 py-1 text-sm'
      }`}
    >
      <BandIcon band={band} size={sm ? 13 : 16} strokeWidth={2.2} />
      {pctText ? <span className="tabular">{pctText}</span> : null}
      <span>{sm ? b.short : b.word}</span>
    </span>
  )
}

export function Tag({ children, tone = 'neutral' }: { children: ReactNode; tone?: 'neutral' | 'accent' | 'warn' }) {
  const cls =
    tone === 'accent'
      ? 'bg-accent-tint text-accent'
      : tone === 'warn'
        ? 'bg-band-amber-tint text-band-amber-ink'
        : 'bg-page text-ink-2 ring-1 ring-line'
  return <span className={`eyebrow inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 ${cls}`}>{children}</span>
}

/** A failed fetch never leaves a blank space: one quiet line and a button. */
export function RetryLine({
  message,
  onRetry,
  busy,
  retryLabel = 'Try again',
}: {
  message: string
  onRetry?: () => void
  busy?: boolean
  retryLabel?: string
}) {
  return (
    <div role="status" className="flex items-center gap-3 rounded-btn bg-page px-4 py-3 text-sm text-ink-2 ring-1 ring-line">
      <InfoIcon size={18} className="shrink-0 text-muted" />
      <span className="flex-1">{message}</span>
      {onRetry ? (
        <button
          type="button"
          onClick={onRetry}
          disabled={busy}
          className="inline-flex min-h-12 items-center gap-1.5 rounded-btn px-3 font-semibold text-accent hover:bg-accent-tint"
        >
          <RetryIcon size={16} />
          {retryLabel}
        </button>
      ) : null}
    </div>
  )
}

export function Skeleton({ className = '' }: { className?: string }) {
  return <div className={`skeleton rounded-btn ${className}`} aria-hidden="true" />
}

export function CardSkeleton() {
  return (
    <div className="card overflow-hidden" aria-busy="true" aria-label="Loading">
      <Skeleton className="h-44 rounded-none" />
      <div className="space-y-3 p-5">
        <Skeleton className="h-6 w-3/4" />
        <Skeleton className="h-4 w-1/2" />
        <Skeleton className="h-16 w-full" />
      </div>
    </div>
  )
}

export function Section({
  id,
  title,
  kicker,
  children,
  className = '',
}: {
  id?: string
  title: string
  kicker?: ReactNode
  children: ReactNode
  className?: string
}) {
  return (
    <section id={id} className={`card scroll-mt-20 p-5 ${className}`} aria-labelledby={id ? `${id}-h` : undefined}>
      <h2 id={id ? `${id}-h` : undefined} className="text-h2 font-bold">
        {title}
      </h2>
      {kicker ? <p className="mt-1 text-sm text-muted">{kicker}</p> : null}
      <div className="mt-4">{children}</div>
    </section>
  )
}

/** Segmented control with 48 px targets. */
export function Segmented<T extends string>({
  label,
  value,
  options,
  onChange,
}: {
  label: string
  value: T
  options: { value: T; label: ReactNode }[]
  onChange: (v: T) => void
}) {
  return (
    <div role="radiogroup" aria-label={label} className="grid auto-cols-fr grid-flow-col gap-1 rounded-btn border-[3px] border-ink bg-surface p-1">
      {options.map((o) => {
        const on = o.value === value
        return (
          <button
            key={o.value}
            type="button"
            role="radio"
            aria-checked={on}
            onClick={() => onChange(o.value)}
            className={`inline-flex min-h-11 items-center justify-center gap-2 rounded-[9px] px-3 text-sm font-semibold transition-colors duration-150 ${
              on ? 'bg-ink text-white' : 'text-ink-2 hover:bg-mustard hover:text-ink'
            }`}
          >
            {o.label}
          </button>
        )
      })}
    </div>
  )
}
