import { useContext, useSyncExternalStore } from 'react'
import { ConfigContext } from './config'
import { S, type Lang } from './strings'

// The card's language: Hindi first when config.features.hindiFirst is on; one tap switches to English and the choice is
// kept on this phone. The score page and the rest of the app stay in English.

const KEY = 'frostAlert.lang'
const listeners = new Set<() => void>()

function read(): Lang | null {
  try {
    const v = localStorage.getItem(KEY)
    return v === 'hi' || v === 'en' ? v : null
  } catch {
    return null
  }
}

export function setLang(lang: Lang): void {
  try {
    localStorage.setItem(KEY, lang)
  } catch {
    // ignore: the switch still works for this page view
  }
  listeners.forEach((f) => f())
}

function subscribe(f: () => void) {
  listeners.add(f)
  const onStorage = (e: StorageEvent) => {
    if (e.key === KEY) f()
  }
  window.addEventListener('storage', onStorage)
  return () => {
    listeners.delete(f)
    window.removeEventListener('storage', onStorage)
  }
}

export function useLang(): Lang {
  const cfg = useContext(ConfigContext)
  const stored = useSyncExternalStore(subscribe, read, () => null)
  return stored ?? (cfg?.features.hindiFirst ? 'hi' : 'en')
}

/** One tap: हिन्दी | English. */
export function LangSwitch() {
  const lang = useLang()
  return (
    <div className="flex justify-end">
      <div role="group" aria-label={S.langSwitch[lang]} className="inline-flex rounded-full bg-surface p-1 ring-1 ring-line">
        {(['hi', 'en'] as Lang[]).map((l) => (
          <button
            key={l}
            type="button"
            lang={l}
            aria-pressed={lang === l}
            onClick={() => setLang(l)}
            className={`min-h-11 min-w-[84px] rounded-full px-4 text-sm font-semibold transition-colors ${
              lang === l ? 'bg-ink text-white' : 'text-ink-2 hover:text-ink'
            }`}
          >
            {l === 'hi' ? S.langHi.hi : S.langEn.en}
          </button>
        ))}
      </div>
    </div>
  )
}
