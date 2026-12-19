import { createContext, useContext, useMemo, useSyncExternalStore, type ReactNode } from 'react'
import { ConfigContext } from './config'
import { S, type Lang } from './strings'

// The card's language: Hindi first when config.features.hindiFirst is on; one tap switches to English and the choice is
// kept on this phone. The score page and the rest of the app stay in English.
//
// A part of the screen can keep its own choice (LangScope). The laptop's Tonight page uses this: the page itself opens
// in English for a visitor reading on a laptop, while the farmer's phone beside it stays Hindi first.

const KEY = 'frostAlert.lang'
const listeners = new Set<() => void>()

interface Scope {
  key: string
  first: Lang | null
}
const ScopeContext = createContext<Scope>({ key: KEY, first: null })

/** Everything inside keeps its own language choice under `storageKey`, and opens in `first` until one is made. */
export function LangScope({ storageKey = KEY, first = null, children }: { storageKey?: string; first?: Lang | null; children: ReactNode }) {
  const value = useMemo(() => ({ key: storageKey, first }), [storageKey, first])
  return <ScopeContext.Provider value={value}>{children}</ScopeContext.Provider>
}

function read(key: string): Lang | null {
  try {
    const v = localStorage.getItem(key)
    return v === 'hi' || v === 'en' ? v : null
  } catch {
    return null
  }
}

export function setLang(lang: Lang, key: string = KEY): void {
  try {
    localStorage.setItem(key, lang)
  } catch {
    // ignore: the switch still works for this page view
  }
  listeners.forEach((f) => f())
}

function subscribe(f: () => void) {
  listeners.add(f)
  const onStorage = (e: StorageEvent) => {
    if (e.key?.startsWith(KEY)) f()
  }
  window.addEventListener('storage', onStorage)
  return () => {
    listeners.delete(f)
    window.removeEventListener('storage', onStorage)
  }
}

export function useLang(): Lang {
  const cfg = useContext(ConfigContext)
  const scope = useContext(ScopeContext)
  const stored = useSyncExternalStore(subscribe, () => read(scope.key), () => null)
  return stored ?? scope.first ?? (cfg?.features.hindiFirst ? 'hi' : 'en')
}

/** One tap: हिन्दी | English. */
export function LangSwitch() {
  const lang = useLang()
  const { key } = useContext(ScopeContext)
  return (
    <div className="flex justify-end">
      <div role="group" aria-label={S.langSwitch[lang]} className="inline-flex gap-1 rounded-btn border-[3px] border-ink bg-surface p-1">
        {(['hi', 'en'] as Lang[]).map((l) => (
          <button
            key={l}
            type="button"
            lang={l}
            aria-pressed={lang === l}
            onClick={() => setLang(l, key)}
            className={`min-h-11 min-w-[84px] rounded-[9px] px-4 text-sm font-semibold transition-colors ${
              lang === l ? 'bg-ink text-white' : 'text-ink-2 hover:bg-mustard hover:text-ink'
            }`}
          >
            {l === 'hi' ? S.langHi.hi : S.langEn.en}
          </button>
        ))}
      </div>
    </div>
  )
}
