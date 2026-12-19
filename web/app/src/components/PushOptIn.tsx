import { useEffect, useState } from 'react'
import { useLang } from '../lib/lang'
import { disablePush, enablePush, pushOffered, pushStatus, type PushStatus } from '../lib/push'
import { t } from '../lib/strings'
import { BellIcon } from './Icons'

/** "Get the dusk alert on this phone": shown only to a signed-up farmer, on a phone that can, when the server offers it. */
export function PushOptIn({ farmerId }: { farmerId: string }) {
  const lang = useLang()
  const [status, setStatus] = useState<PushStatus | null>(null)
  const [busy, setBusy] = useState(false)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    let live = true
    void (async () => {
      const offered = await pushOffered()
      const now = offered ? await pushStatus() : 'unsupported'
      if (live) setStatus(now)
    })()
    return () => {
      live = false
    }
  }, [])

  if (status === null || status === 'unsupported') return null

  async function change(turnOn: boolean) {
    setBusy(true)
    setFailed(false)
    try {
      setStatus(turnOn ? await enablePush(farmerId, lang) : await disablePush(farmerId))
    } catch {
      setFailed(true)
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="card p-4" lang={lang} aria-label={t('pushAsk', lang)}>
      <div className="flex items-start gap-3">
        <span className="mt-0.5 grid size-9 shrink-0 place-items-center rounded-full bg-accent-tint text-accent">
          <BellIcon size={18} strokeWidth={2.1} />
        </span>
        <div className="min-w-0 flex-1">
          {status === 'on' ? (
            <>
              <p className="font-semibold">{t('pushOn', lang)}</p>
              <p className="text-sm text-muted">{t('pushWhy', lang)}</p>
              <button type="button" className="mt-1 min-h-12 text-sm font-semibold text-muted hover:text-ink" disabled={busy} onClick={() => change(false)}>
                {t('pushTurnOff', lang)}
              </button>
            </>
          ) : status === 'denied' ? (
            <p className="text-sm text-ink-2">{t('pushDenied', lang)}</p>
          ) : (
            <>
              <p className="text-sm text-ink-2">{t('pushWhy', lang)}</p>
              <button type="button" className="btn mt-3 w-full bg-accent text-white" disabled={busy} onClick={() => change(true)}>
                {busy ? t('sending', lang) : t('pushAsk', lang)}
              </button>
            </>
          )}
          {failed ? <p className="mt-2 text-sm text-ink-2">{t('pushFailed', lang)}</p> : null}
        </div>
      </div>
    </section>
  )
}
