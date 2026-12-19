// The only place in the app that fetches (BUILD_PLAN 4.4b).
//
// Two sources:
//   1. Static files on the web host: /data/config.json, /data/accuracy.json, /data/season/<town>_<winter>.json,
//      /data/cards/<town>_<winter>/<crop>/<date>.json and /audio/... (no Lambda; written by export_static.py).
//   2. The HTTP API at config.apiUrl (or VITE_API_URL), one Lambda per request.
// VITE_API_MODE=mock answers the API from the samples in /contracts (src/mock), and the static files from
// public/data when they exist, else from the samples too. Nothing else in the app calls fetch.

import type { Wall } from './lib/wall'
import type {
  Accuracy,
  Config,
  Crop,
  Farmer,
  FrostReportResponse,
  FrostSeen,
  Live,
  Run,
  December,
  Season,
  SeasonIndex,
  SignupRequest,
  Tonight,
} from './types'

export class ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly retryAfterSec?: number

  constructor(status: number, code: string, message: string, retryAfterSec?: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.retryAfterSec = retryAfterSec
  }

  get isRateLimited(): boolean {
    return this.status === 429
  }

  /** A static file that is not there (404, or the dev server's index.html fallback). */
  get isMissing(): boolean {
    return this.status === 404
  }
}

export function isMock(): boolean {
  return import.meta.env.VITE_API_MODE === 'mock'
}

const TIMEOUT_MS = 10_000
const MAX_QUIET_RETRIES = 2

const sleep = (ms: number) => new Promise<void>((r) => setTimeout(r, ms))

interface ErrorBody {
  error?: { code?: string; message?: string; retryAfterSec?: number }
}

async function request<T>(url: string, init: RequestInit = {}): Promise<T> {
  const ctrl = new AbortController()
  const timer = setTimeout(() => ctrl.abort(), TIMEOUT_MS)
  let res: Response
  try {
    res = await fetch(url, {
      ...init,
      signal: ctrl.signal,
      headers: { Accept: 'application/json', ...(init.body ? { 'Content-Type': 'application/json' } : {}) },
    })
  } catch {
    throw new ApiError(0, 'NETWORK', 'Could not reach the server.')
  } finally {
    clearTimeout(timer)
  }
  const type = res.headers.get('content-type') ?? ''
  if (!res.ok) {
    let body: ErrorBody | null = null
    if (type.includes('json')) body = (await res.json().catch(() => null)) as ErrorBody | null
    const header = Number(res.headers.get('retry-after'))
    const retryAfter = body?.error?.retryAfterSec ?? (Number.isFinite(header) && header > 0 ? header : undefined)
    const code =
      body?.error?.code ?? (res.status === 404 ? 'NOT_FOUND' : res.status === 429 ? 'RATE_LIMITED' : 'INTERNAL')
    throw new ApiError(res.status, code, body?.error?.message ?? (res.statusText || 'Request failed'), retryAfter)
  }
  // The dev server (and some hosts) answer a missing file with index.html: treat that as missing.
  if (!type.includes('json')) throw new ApiError(404, 'NOT_FOUND', 'Not a data file.')
  try {
    return (await res.json()) as T
  } catch {
    throw new ApiError(502, 'BAD_DATA', 'The data could not be read.')
  }
}

// ------------------------------------------------------------------ cache (config, accuracy, seasons, cards)
const cache = new Map<string, Promise<unknown>>()

function once<T>(key: string, load: () => Promise<T>): Promise<T> {
  const hit = cache.get(key)
  if (hit) return hit as Promise<T>
  const p = load()
  cache.set(key, p)
  p.catch(() => cache.delete(key))
  return p
}

/** For tests and for "try again" buttons that must not reuse a failed or stale answer. */
export function clearCache(prefix = ''): void {
  for (const k of [...cache.keys()]) if (k.startsWith(prefix)) cache.delete(k)
}

// ------------------------------------------------------------------ static files
function staticUrl(path: string): string {
  const base = import.meta.env.BASE_URL ?? '/'
  return `${base.endsWith('/') ? base : `${base}/`}${path}`
}

async function getStatic<T>(path: string): Promise<T> {
  try {
    return await request<T>(staticUrl(path))
  } catch (e) {
    if (isMock() && e instanceof ApiError && (e.isMissing || e.status === 0)) {
      const mock = await import('./mock')
      return (await mock.mockStatic(path)) as T
    }
    throw e
  }
}

/** Audio paths on static cards are absolute ("/audio/..."); signed API links are full URLs. */
export function audioSrc(url: string | null | undefined): string | null {
  if (!url) return null
  if (/^https?:\/\//.test(url) || url.startsWith('blob:') || url.startsWith('data:')) return url
  if (url.startsWith('/')) return staticUrl(url.slice(1))
  return staticUrl(url)
}

/** The voice clip as a file, for "Share to WhatsApp" on phones that can share files. */
export async function fetchAudioFile(url: string, name: string): Promise<File> {
  const src = audioSrc(url)
  if (!src) throw new ApiError(404, 'NOT_FOUND', 'No audio.')
  const res = await fetch(src)
  if (!res.ok) throw new ApiError(res.status, 'NOT_FOUND', 'Audio not available.')
  return new File([await res.blob()], name, { type: 'audio/mpeg' })
}

export function getConfig(): Promise<Config> {
  return once('config', () => getStatic<Config>('data/config.json'))
}

export function getAccuracy(): Promise<Accuracy> {
  return once('accuracy', () => getStatic<Accuracy>('data/accuracy.json'))
}

export function getSeason(town: string, winter: string): Promise<Season> {
  return once(`season:${town}_${winter}`, () => getStatic<Season>(`data/season/${town}_${winter}.json`))
}

/** /data/wall.json (C7): every strip as one string of codes. */
export function getWall(): Promise<Wall> {
  return once('wall', () => getStatic<Wall>('data/wall.json'))
}

/** /data/season_index.json (C6). */
export function getSeasonIndex(): Promise<SeasonIndex> {
  return once('season-index', () => getStatic<SeasonIndex>('data/season_index.json'))
}

/** /data/december.json (C9): the retro part of "this winter so far". */
export function getDecember(): Promise<December> {
  return once('december', () => getStatic<December>('data/december.json'))
}

// ------------------------------------------------------------------ API
export async function getApiBase(): Promise<string> {
  const fromEnv = import.meta.env.VITE_API_URL as string | undefined
  if (fromEnv) return fromEnv.replace(/\/$/, '')
  const cfg = await getConfig()
  if (!cfg.apiUrl) throw new ApiError(0, 'NO_API', 'No API address is set.')
  return cfg.apiUrl.replace(/\/$/, '')
}

function qs(params: Record<string, string | undefined | null>): string {
  const u = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) if (v) u.set(k, v)
  const s = u.toString()
  return s ? `?${s}` : ''
}

async function api<T>(method: 'GET' | 'POST', path: string, body?: unknown): Promise<T> {
  if (isMock()) {
    const mock = await import('./mock')
    return (await mock.mockApi(method, path, body)) as T
  }
  const base = await getApiBase()
  const init: RequestInit = { method, ...(body !== undefined ? { body: JSON.stringify(body) } : {}) }
  // A 429 on a read is retried quietly (BUILD_PLAN 0: "the app retries a 429 quietly"). Writes are not.
  for (let attempt = 0; ; attempt++) {
    try {
      return await request<T>(base + path, init)
    } catch (e) {
      if (method === 'GET' && e instanceof ApiError && e.isRateLimited && attempt < MAX_QUIET_RETRIES) {
        await sleep(Math.min(e.retryAfterSec ?? 2, 5) * 1000)
        continue
      }
      throw e
    }
  }
}

// Archived cards are cached for 5 minutes by the API, so a morning tap made in this session is laid over any
// card read afterwards (the POST answer is the truth; the cached card may not have it yet).
const sessionReports = new Map<string, FrostSeen>()

export function withSessionReport(t: Tonight): Tonight {
  const id = t.alert?.farmerId ?? t.farmer?.farmerId
  const seen = id ? sessionReports.get(`${id}#${t.date}`) : undefined
  if (!seen) return t
  return { ...t, report: { area: t.report?.area ?? null, ...t.report, frostSeen: seen } }
}

export async function getTonight(p: { farmerId: string; date?: string; runId?: string }): Promise<Tonight> {
  const t = await api<Tonight>('GET', `/v1/tonight${qs({ farmerId: p.farmerId, date: p.date, runId: p.runId })}`)
  return withSessionReport(t)
}

export interface CardResult {
  card: Tonight
  source: 'static' | 'api'
}

/**
 * A season evening for a demo farmer: the static card first, the API only if the file is missing
 * (BUILD_PLAN 4.4b rule). Errors other than "missing" on the static file also fall back to the API.
 */
export function getSeasonCard(p: {
  town: string
  winter: string
  crop: Crop
  date: string
  farmerId: string
}): Promise<CardResult> {
  const path = `data/cards/${p.town}_${p.winter}/${p.crop}/${p.date}.json`
  return once(`card:${path}`, async (): Promise<CardResult> => {
    try {
      return { card: await request<Tonight>(staticUrl(path)), source: 'static' }
    } catch {
      return { card: await getTonight({ farmerId: p.farmerId, date: p.date }), source: 'api' }
    }
  }).then((r) => ({ ...r, card: withSessionReport(r.card) }))
}

export function signup(body: SignupRequest): Promise<Farmer> {
  return api<Farmer>('POST', '/v1/signup', body)
}

export function getFarmer(farmerId: string): Promise<Farmer> {
  return api<Farmer>('GET', `/v1/farmers/${encodeURIComponent(farmerId)}`)
}

export async function postFrostReport(body: {
  farmerId: string
  date: string
  frostSeen: FrostSeen
  volunteerCode?: string
}): Promise<FrostReportResponse> {
  const res = await api<FrostReportResponse>('POST', '/v1/frost-report', body)
  sessionReports.set(`${body.farmerId}#${body.date}`, body.frostSeen)
  clearCache('live')
  return res
}

/** For tests. */
export function clearSessionReports(): void {
  sessionReports.clear()
}

export function getLive(): Promise<Live> {
  return api<Live>('GET', '/v1/live')
}

export function startReplay(date: string): Promise<Run> {
  return api<Run>('POST', '/v1/replay', { date })
}

export function getRun(p: { date: string; runId?: string }): Promise<Run> {
  return api<Run>('GET', `/v1/runs${qs({ date: p.date, runId: p.runId })}`)
}

// ------------------------------------------------------------------ dusk push (off until the server says otherwise)
export interface PushKey {
  enabled: boolean
  publicKey: string | null
}

export function getPushKey(): Promise<PushKey> {
  if (isMock()) return Promise.resolve({ enabled: false, publicKey: null })
  return once('push-key', () => api<PushKey>('GET', '/v1/push/key'))
}

export function pushSubscribe(body: { farmerId: string; subscription: PushSubscriptionJSON; lang: string }): Promise<{ subscribed: boolean }> {
  return api('POST', '/v1/push/subscribe', body)
}

export function pushUnsubscribe(farmerId: string): Promise<{ subscribed: boolean }> {
  return api('POST', '/v1/push/unsubscribe', { farmerId })
}
