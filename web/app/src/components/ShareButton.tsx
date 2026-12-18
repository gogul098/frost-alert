import { useState } from 'react'
import { fetchAudioFile } from '../api'
import { t, type Lang } from '../lib/strings'
import type { Alert } from '../types'

/** Share to WhatsApp, live cards only: the mp3 and text where the phone can share files, else a wa.me link. */
export function ShareButton({ alert, lang = 'en' }: { alert: Alert; lang?: Lang }) {
  const [busy, setBusy] = useState(false)
  const shareText = alert.text.share
  if (!shareText) return null
  const text: string = shareText

  async function share() {
    setBusy(true)
    try {
      const nav = navigator as Navigator & { canShare?: (d: ShareData) => boolean }
      if (alert.audioUrl && alert.shareAudioName && nav.canShare && nav.share) {
        try {
          const file = await fetchAudioFile(alert.audioUrl, alert.shareAudioName)
          if (nav.canShare({ files: [file] })) {
            await nav.share({ files: [file], text })
            return
          }
        } catch (e) {
          if (e instanceof DOMException && e.name === 'AbortError') return
        }
      }
      window.open(`https://wa.me/?text=${encodeURIComponent(text)}`, '_blank', 'noopener,noreferrer')
    } finally {
      setBusy(false)
    }
  }

  return (
    <button type="button" onClick={share} disabled={busy} className="btn w-full bg-[#1F7A4D] text-white hover:bg-[#17603C]">
      <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M4 20l1.3-3.9A8 8 0 1 1 8 19.2L4 20Z" />
        <path d="M9 9.5c.3 1.6 1.9 3.6 4 4.4l1.2-1.1 1.8.8-.4 1.6c-3.5.4-7.4-3.3-7.5-6.9L9.6 8l.9 1.7L9 9.5Z" />
      </svg>
      <span lang={lang}>{busy ? t('opening', lang) : t('share', lang)}</span>
    </button>
  )
}
