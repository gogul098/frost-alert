import { useSyncExternalStore } from 'react'

// Laptop and desktop layouts start at 1024 px. Below that every screen is the phone layout, unchanged.
const QUERY = '(min-width: 1024px)'

function mql(): MediaQueryList | null {
  return typeof window !== 'undefined' && typeof window.matchMedia === 'function' ? window.matchMedia(QUERY) : null
}

function subscribe(f: () => void) {
  const m = mql()
  if (!m) return () => {}
  m.addEventListener('change', f)
  return () => m.removeEventListener('change', f)
}

export function useWide(): boolean {
  return useSyncExternalStore(subscribe, () => Boolean(mql()?.matches), () => false)
}
