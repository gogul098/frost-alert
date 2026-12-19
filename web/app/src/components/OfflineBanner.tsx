import { useSyncExternalStore } from 'react'
import { useLang } from '../lib/lang'
import { t } from '../lib/strings'

function subscribe(f: () => void) {
  window.addEventListener('online', f)
  window.addEventListener('offline', f)
  return () => {
    window.removeEventListener('online', f)
    window.removeEventListener('offline', f)
  }
}

/** True while the phone says it has no connection at all. */
export function useOffline(): boolean {
  return useSyncExternalStore(subscribe, () => navigator.onLine === false, () => false)
}

/** No signal: say that what is on screen is the copy saved on this phone, not tonight's fresh call. */
export function OfflineBanner() {
  const lang = useLang()
  if (!useOffline()) return null
  return (
    <p role="status" lang={lang} className="rounded-btn bg-accent-tint px-4 py-3 text-sm text-ink-2">
      {t('offline', lang)}
    </p>
  )
}
