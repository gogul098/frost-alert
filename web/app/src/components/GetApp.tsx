import { DownloadIcon } from './Icons'

/** "Get the Android app": shown on the website only, when the build was given the APK's address (VITE_APK_URL). */
export function GetApp() {
  const url = import.meta.env.VITE_APK_URL as string | undefined
  if (!url) return null
  // Inside the installed app (and an installed PWA) the page runs "standalone": no point offering the download.
  if (typeof window !== 'undefined' && window.matchMedia?.('(display-mode: standalone)').matches) return null
  return (
    <a href={url} className="card flex items-center gap-3 bg-mustard p-4" download>
      <span className="grid size-10 shrink-0 place-items-center rounded-full border-[3px] border-ink bg-surface">
        <DownloadIcon size={20} strokeWidth={2.4} />
      </span>
      <span>
        <span className="block text-lg font-bold">Get the Android app</span>
        <span className="block text-sm text-ink-2">The same card, on your home screen, with the dusk alert.</span>
      </span>
    </a>
  )
}
