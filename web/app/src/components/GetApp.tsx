import { isStandalone, useInstall } from '../lib/install'
import { useWide } from '../lib/useWide'
import { DownloadIcon } from './Icons'

/**
 * "Get the Android app": shown on the website only. The APK card appears when the build was given the APK's
 * address (VITE_APK_URL); "add it to your Home screen" appears when the browser offers its own install sheet.
 */
export function GetApp() {
  const url = import.meta.env.VITE_APK_URL as string | undefined
  // The Home-screen line is for phones; a laptop's browser can raise the same offer, and there it would only confuse.
  const wide = useWide()
  const offered = useInstall()
  const install = wide ? null : offered
  // Inside the installed app (and an installed PWA) the page runs "standalone": no point offering either.
  if (isStandalone()) return null
  if (!url && !install) return null
  return (
    <div className="flex flex-col gap-2">
      {url ? (
        <a href={url} className="card flex items-center gap-3 bg-mustard p-4" download>
          <span className="grid size-10 shrink-0 place-items-center rounded-full border-[3px] border-ink bg-surface">
            <DownloadIcon size={20} strokeWidth={2.4} />
          </span>
          <span>
            <span className="block text-lg font-bold">Get the Android app</span>
            <span className="block text-sm text-ink-2">The same card, on your home screen.</span>
          </span>
        </a>
      ) : null}
      {install ? (
        <button type="button" onClick={install} className="link min-h-12 self-start text-left text-base" data-testid="add-to-home">
          {url ? 'Or add it to your Home screen: full screen, nothing to download' : 'Add it to your Home screen: full screen, nothing to download'}
        </button>
      ) : null}
    </div>
  )
}
