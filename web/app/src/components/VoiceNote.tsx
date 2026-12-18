import { useEffect, useRef, useState } from 'react'
import { audioSrc } from '../api'
import { hasHindi, t, type Lang } from '../lib/strings'
import { PauseIcon, PlayIcon, SpeakerIcon } from './Icons'

/** The Hindi voice note with English subtitles. No audio (or a broken link) hides the button, never the text. */
export function VoiceNote({ url, textEn, textHi, lang = 'en' }: { url: string | null; textEn: string; textHi?: string; lang?: Lang }) {
  const src = audioSrc(url)
  const ref = useRef<HTMLAudioElement | null>(null)
  const [playing, setPlaying] = useState(false)
  const [progress, setProgress] = useState(0)
  const [duration, setDuration] = useState<number | null>(null)
  const [broken, setBroken] = useState(false)
  const [showHi, setShowHi] = useState(false)

  useEffect(() => {
    setBroken(false)
    setPlaying(false)
    setProgress(0)
    setDuration(null)
  }, [src])

  const available = Boolean(src) && !broken

  function toggle() {
    const a = ref.current
    if (!a) return
    if (a.paused) {
      a.play().catch(() => setBroken(true))
    } else {
      a.pause()
    }
  }

  const hasHi = hasHindi(textHi)
  const L: Lang = lang === 'hi' && hasHi ? 'hi' : 'en'

  return (
    <div className="rounded-[16px] bg-page p-4 ring-1 ring-line">
      <div className="flex items-center gap-4">
        {available ? (
          <button
            type="button"
            onClick={toggle}
            aria-label={t(playing ? 'voicePause' : 'voicePlay', L)}
            className="relative grid size-16 shrink-0 place-items-center rounded-full bg-accent text-white shadow-card transition-transform duration-150 active:scale-95"
          >
            <svg className="absolute inset-0 -rotate-90" viewBox="0 0 64 64" aria-hidden="true">
              <circle cx="32" cy="32" r="30" fill="none" stroke="rgb(255 255 255 / 0.22)" strokeWidth="3" />
              <circle
                cx="32"
                cy="32"
                r="30"
                fill="none"
                stroke="#fff"
                strokeWidth="3"
                strokeLinecap="round"
                strokeDasharray={2 * Math.PI * 30}
                strokeDashoffset={2 * Math.PI * 30 * (1 - progress)}
                style={{ transition: 'stroke-dashoffset 200ms linear' }}
              />
            </svg>
            {playing ? <PauseIcon size={24} /> : <PlayIcon size={24} className="translate-x-px" />}
          </button>
        ) : (
          <span className="grid size-16 shrink-0 place-items-center rounded-full bg-surface text-muted ring-1 ring-line">
            <SpeakerIcon size={24} />
          </span>
        )}
        <div className="min-w-0" lang={L}>
          <p className="text-lg font-semibold">{t('voiceTitle', L)}</p>
          <p className="text-sm text-muted">
            {available
              ? `${duration ? `${t('voiceSeconds', L, { n: Math.round(duration) })} · ` : ''}${t('voiceSubtitles', L)}`
              : t('voiceMissing', L)}
          </p>
        </div>
      </div>
      {src ? (
        <audio
          ref={ref}
          src={src}
          preload="metadata"
          onPlay={() => setPlaying(true)}
          onPause={() => setPlaying(false)}
          onEnded={() => {
            setPlaying(false)
            setProgress(0)
          }}
          onLoadedMetadata={(e) => setDuration(Number.isFinite(e.currentTarget.duration) ? e.currentTarget.duration : null)}
          onTimeUpdate={(e) => {
            const a = e.currentTarget
            if (a.duration) setProgress(a.currentTime / a.duration)
          }}
          onError={() => setBroken(true)}
        />
      ) : null}
      {L === 'hi' ? (
        <>
          <blockquote lang="hi" className={`mt-4 border-l-[3px] pl-3 text-lg leading-[1.6] text-ink ${playing ? 'border-accent' : 'border-line-strong'}`}>
            {textHi}
          </blockquote>
          <p lang="en" className="mt-2 pl-3 text-sm text-ink-2">
            <span className="font-semibold text-muted">{t('inEnglish', 'en')}: </span>“{textEn}”
          </p>
        </>
      ) : (
        <blockquote className={`mt-4 border-l-[3px] pl-3 text-base text-ink-2 ${playing ? 'border-accent' : 'border-line-strong'}`}>
          <span className="sr-only">English subtitle: </span>“{textEn}”
        </blockquote>
      )}
      {hasHi && L === 'en' ? (
        <div className="mt-2">
          <button
            type="button"
            className="inline-flex min-h-12 items-center text-sm font-semibold text-accent"
            aria-expanded={showHi}
            onClick={() => setShowHi((v) => !v)}
          >
            {t(showHi ? 'hideHindi' : 'showHindi', 'en')}
          </button>
          {showHi ? (
            <p lang="hi" className="animate-fade text-base leading-[1.6] text-ink-2">
              {textHi}
            </p>
          ) : null}
        </div>
      ) : null}
    </div>
  )
}
