import { useSyncExternalStore } from 'react'

// "Add to Home screen". Chrome on Android (and desktop Chrome and Edge) raises `beforeinstallprompt` once the page
// can be installed; we keep the event so a button of ours can show the browser's own install sheet. An app added
// this way opens full screen, with no address bar and nothing to download. Browsers that never raise the event
// (Safari, Firefox) simply get no button.

type InstallEvent = Event & { prompt: () => Promise<unknown> }

let saved: InstallEvent | null = null
const listeners = new Set<() => void>()
const tell = () => listeners.forEach((f) => f())

if (typeof window !== 'undefined') {
  window.addEventListener('beforeinstallprompt', (e) => {
    e.preventDefault()
    saved = e as InstallEvent
    tell()
  })
  window.addEventListener('appinstalled', () => {
    saved = null
    tell()
  })
}

function subscribe(f: () => void) {
  listeners.add(f)
  return () => {
    listeners.delete(f)
  }
}

/** True inside the installed app (the Android shell or a Home-screen install): nothing left to offer. */
export function isStandalone(): boolean {
  return typeof window !== 'undefined' && Boolean(window.matchMedia?.('(display-mode: standalone)').matches)
}

/** A function that opens the browser's install sheet, or null when the browser has not offered one. */
export function useInstall(): (() => void) | null {
  const ev = useSyncExternalStore(subscribe, () => saved, () => null)
  if (!ev) return null
  return () => {
    // The browser allows one prompt per event.
    saved = null
    tell()
    void ev.prompt()
  }
}
