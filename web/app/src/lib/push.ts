// The service worker (public/sw.js) and the dusk alert on this phone. Nothing here runs in mock mode or in dev.
import { getApiBase, getPushKey, isMock, pushSubscribe, pushUnsubscribe } from '../api'
import type { Lang } from './strings'

const META_CACHE = 'frost-meta'
const META_URL = '/frost-meta'

export type PushStatus = 'unsupported' | 'off' | 'on' | 'denied'

export function workerSupported(): boolean {
  return typeof navigator !== 'undefined' && 'serviceWorker' in navigator && !isMock()
}

export function pushSupported(): boolean {
  return workerSupported() && typeof window !== 'undefined' && 'PushManager' in window && 'Notification' in window
}

/** Registered once, after load, in the built app only: the last card then opens with no signal. */
export function registerServiceWorker(): void {
  if (!workerSupported() || !import.meta.env.PROD) return
  window.addEventListener('load', () => {
    navigator.serviceWorker.register(`${import.meta.env.BASE_URL ?? './'}sw.js`).catch(() => {
      // No worker: the app still works online, as before.
    })
  })
}

async function registration(): Promise<ServiceWorkerRegistration | null> {
  if (!workerSupported()) return null
  return (await navigator.serviceWorker.getRegistration()) ?? null
}

function keyBytes(key: string): Uint8Array<ArrayBuffer> {
  const b64 = key.replace(/-/g, '+').replace(/_/g, '/')
  const raw = atob(b64 + '='.repeat((4 - (b64.length % 4)) % 4))
  const out = new Uint8Array(new ArrayBuffer(raw.length))
  for (let i = 0; i < raw.length; i++) out[i] = raw.charCodeAt(i)
  return out
}

/** What the worker needs when a push wakes it: whose card to fetch, from where, in which language. */
async function saveMeta(meta: { farmerId: string; apiUrl: string; lang: Lang } | null): Promise<void> {
  if (typeof caches === 'undefined') return
  const cache = await caches.open(META_CACHE)
  if (meta) await cache.put(META_URL, new Response(JSON.stringify(meta), { headers: { 'Content-Type': 'application/json' } }))
  else await cache.delete(META_URL)
}

/** Whether the server offers push at all (it answers "off" until the team switches it on). */
export async function pushOffered(): Promise<boolean> {
  if (!pushSupported() || !(await registration())) return false
  try {
    return (await getPushKey()).enabled
  } catch {
    return false
  }
}

export async function pushStatus(): Promise<PushStatus> {
  if (!pushSupported()) return 'unsupported'
  if (Notification.permission === 'denied') return 'denied'
  const reg = await registration()
  if (!reg) return 'unsupported'
  return (await reg.pushManager.getSubscription()) ? 'on' : 'off'
}

export async function enablePush(farmerId: string, lang: Lang): Promise<PushStatus> {
  const reg = await registration()
  if (!reg || !pushSupported()) return 'unsupported'
  const key = await getPushKey()
  if (!key.enabled || !key.publicKey) return 'unsupported'
  if ((await Notification.requestPermission()) !== 'granted') return Notification.permission === 'denied' ? 'denied' : 'off'
  const sub =
    (await reg.pushManager.getSubscription()) ??
    (await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: keyBytes(key.publicKey) }))
  await pushSubscribe({ farmerId, subscription: sub.toJSON(), lang })
  await saveMeta({ farmerId, apiUrl: await getApiBase(), lang })
  return 'on'
}

export async function disablePush(farmerId: string): Promise<PushStatus> {
  const reg = await registration()
  const sub = reg ? await reg.pushManager.getSubscription() : null
  if (sub) await sub.unsubscribe()
  await saveMeta(null)
  await pushUnsubscribe(farmerId).catch(() => {
    // The phone is unsubscribed either way; the server forgets the address at its next push.
  })
  return 'off'
}
