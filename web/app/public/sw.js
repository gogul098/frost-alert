/* Frost Alert service worker: the last card works with no signal, and the dusk push wakes the phone.
 *
 * What is kept on the phone:
 *   frost-shell  the app itself and its static data files (network first, the saved copy when there is no signal)
 *   frost-data   the latest answers of /v1/tonight, /v1/farmers and /v1/live (same rule)
 *   frost-audio  voice notes, saved once (their signed links change, so they are kept by path)
 *   frost-meta   which farmer this phone belongs to, for the push (written by the page when alerts are turned on)
 * Nothing is ever answered from the phone while the network answers in time: a saved copy is only a fallback.
 * The push carries no content. This worker fetches tonight's card from our own API and shows it.
 * To switch all of this off later, ship a sw.js that unregisters itself; old copies are dropped on activate.
 */
const VERSION = 'v2'
const SHELL = `frost-shell-${VERSION}`
const DATA = `frost-data-${VERSION}`
const AUDIO = `frost-audio-${VERSION}`
const META = 'frost-meta'
const META_URL = '/frost-meta'
const NETWORK_WAIT_MS = 4000
const PUSH_FETCH_MS = 8000
const KEEP = { [DATA]: 40, [AUDIO]: 20 }
const FONT_HOSTS = ['fonts.googleapis.com', 'fonts.gstatic.com']
const API_READS = /\/v1\/(tonight|live|farmers\/[^/]+)$/

self.addEventListener('install', () => self.skipWaiting())

self.addEventListener('activate', (event) => {
  event.waitUntil(
    (async () => {
      const keep = [SHELL, DATA, AUDIO, META]
      for (const name of await caches.keys()) if (name.startsWith('frost-') && !keep.includes(name)) await caches.delete(name)
      await self.clients.claim()
    })(),
  )
})

async function trim(name) {
  const max = KEEP[name]
  if (!max) return
  const cache = await caches.open(name)
  const keys = await cache.keys()
  for (const key of keys.slice(0, Math.max(0, keys.length - max))) await cache.delete(key)
}

async function save(name, key, response) {
  const cache = await caches.open(name)
  await cache.put(key, response)
  await trim(name)
}

/** The network's answer when it comes in time; the saved copy when it does not, or when the server fails. */
async function networkFirst(event, name) {
  const request = event.request
  const cache = await caches.open(name)
  const saved = await cache.match(request)
  const fresh = fetch(request).then((response) => {
    if (response.ok) event.waitUntil(save(name, request, response.clone()).catch(() => {}))
    return response.status >= 500 && saved ? saved : response
  })
  if (!saved) return fresh
  event.waitUntil(fresh.catch(() => {}))
  return Promise.race([fresh.catch(() => saved), new Promise((resolve) => setTimeout(() => resolve(saved), NETWORK_WAIT_MS))])
}

/** A saved voice note, whole or the byte range the player asked for. */
async function ranged(request, response) {
  const range = /^bytes=(\d+)-(\d*)$/.exec(request.headers.get('range') || '')
  if (!range) return response
  const bytes = await response.arrayBuffer()
  const start = Number(range[1])
  const end = range[2] ? Math.min(Number(range[2]), bytes.byteLength - 1) : bytes.byteLength - 1
  if (start > end) return new Response(null, { status: 416, headers: { 'Content-Range': `bytes */${bytes.byteLength}` } })
  return new Response(bytes.slice(start, end + 1), {
    status: 206,
    headers: {
      'Content-Type': response.headers.get('Content-Type') || 'audio/mpeg',
      'Content-Range': `bytes ${start}-${end}/${bytes.byteLength}`,
      'Content-Length': String(end - start + 1),
      'Accept-Ranges': 'bytes',
    },
  })
}

async function audio(event, url) {
  const key = url.origin + url.pathname // without the signature in the query
  const cache = await caches.open(AUDIO)
  const saved = await cache.match(key)
  if (saved) return ranged(event.request, saved)
  // Fetch the whole clip (no Range) so the saved copy is complete, then answer this request from it.
  const response = await fetch(url.href, { mode: 'cors', credentials: 'omit' })
  if (!response.ok || response.status !== 200) return response
  event.waitUntil(save(AUDIO, key, response.clone()).catch(() => {}))
  return ranged(event.request, response)
}

/** Web fonts: the saved copy first (they never change under one address), the network otherwise. */
async function fontFirst(event) {
  const cache = await caches.open(SHELL)
  const saved = await cache.match(event.request)
  if (saved) return saved
  const response = await fetch(event.request)
  if (response.ok || response.type === 'opaque') event.waitUntil(cache.put(event.request, response.clone()).catch(() => {}))
  return response
}

self.addEventListener('fetch', (event) => {
  const request = event.request
  if (request.method !== 'GET') return
  const url = new URL(request.url)
  if (url.protocol !== 'https:' && url.protocol !== 'http:') return
  if (url.pathname.endsWith('.mp3')) return event.respondWith(audio(event, url).catch(() => fetch(request)))
  if (url.origin === self.location.origin) return event.respondWith(networkFirst(event, SHELL))
  if (API_READS.test(url.pathname)) return event.respondWith(networkFirst(event, DATA))
  if (FONT_HOSTS.includes(url.hostname)) return event.respondWith(fontFirst(event).catch(() => fetch(request)))
})

// ------------------------------------------------------------------ the dusk push
async function meta() {
  const saved = await (await caches.open(META)).match(META_URL)
  return saved ? saved.json() : null
}

async function tonightFor(m) {
  if (!m || !m.apiUrl || !m.farmerId) return null
  const ctrl = new AbortController()
  const timer = setTimeout(() => ctrl.abort(), PUSH_FETCH_MS)
  try {
    const url = `${m.apiUrl}/v1/tonight?farmerId=${encodeURIComponent(m.farmerId)}`
    const response = await fetch(url, { signal: ctrl.signal, headers: { Accept: 'application/json' } })
    if (!response.ok) return null
    await save(DATA, url, response.clone()).catch(() => {}) // so the card opens even if the signal goes again
    return await response.json()
  } catch {
    return null
  } finally {
    clearTimeout(timer)
  }
}

async function showTonight() {
  const m = await meta().catch(() => null)
  const lang = m && m.lang === 'en' ? 'en' : 'hi'
  const alert = ((await tonightFor(m)) || {}).alert
  let title = lang === 'hi' ? 'आज रात की पाला सूचना आ गई है' : 'Tonight’s frost call is ready'
  let body = lang === 'hi' ? 'अपना कार्ड देखने के लिए दबाएँ।' : 'Tap to open your card.'
  if (alert && typeof alert.chancePct === 'number') {
    title = lang === 'hi' ? `आज रात पाले का खतरा ${alert.chancePct}%` : `Frost risk tonight: ${alert.chancePct}%`
    body = (alert.text && (alert.text[lang] || alert.text.en)) || body
  }
  return self.registration.showNotification(title, {
    body,
    lang,
    tag: 'frost-tonight', // tonight's notice replaces last night's
    renotify: true,
    icon: './icon-192.png',
    badge: './icon-192.png',
    data: { url: './#/' },
  })
}

self.addEventListener('push', (event) => event.waitUntil(showTonight()))

self.addEventListener('notificationclick', (event) => {
  event.notification.close()
  const target = new URL((event.notification.data && event.notification.data.url) || './#/', self.registration.scope).href
  event.waitUntil(
    (async () => {
      const open = await self.clients.matchAll({ type: 'window', includeUncontrolled: true })
      for (const client of open) if (client.url.startsWith(self.registration.scope) && 'focus' in client) return client.focus()
      return self.clients.openWindow(target)
    })(),
  )
})
