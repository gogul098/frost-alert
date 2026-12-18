import configSample from '@contracts/config.response.json'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError, clearCache, clearSessionReports, getSeasonCard, getTonight, postFrostReport } from '../api'
import { contractTonight } from './fixtures'

type Route = (url: string, init?: RequestInit) => Response | Promise<Response>

const json = (body: unknown, status = 200, headers: Record<string, string> = {}) =>
  new Response(JSON.stringify(body), { status, headers: { 'content-type': 'application/json', ...headers } })

function mockFetch(route: Route) {
  const fn = vi.fn((input: RequestInfo | URL, init?: RequestInit) => Promise.resolve(route(String(input), init)))
  vi.stubGlobal('fetch', fn)
  return fn
}

const CONFIG = { ...configSample, apiUrl: 'https://api.test' }
const card = { town: 'hisar', winter: '2022-23', crop: 'potato' as const, date: '2023-01-16', farmerId: 'f_demo_0001' }

beforeEach(() => {
  clearCache()
  clearSessionReports()
  vi.stubEnv('VITE_API_MODE', '')
  vi.stubEnv('VITE_API_URL', '')
})
afterEach(() => {
  vi.unstubAllGlobals()
  vi.unstubAllEnvs()
})

describe('static first, API second', () => {
  it('reads the static card and never calls the API', async () => {
    const t = contractTonight()
    const f = mockFetch((url) => (url.includes('data/cards/hisar_2022-23/potato/2023-01-16.json') ? json(t) : json({}, 500)))
    const r = await getSeasonCard(card)
    expect(r.source).toBe('static')
    expect(r.card.alert?.chancePct).toBe(t.alert?.chancePct)
    expect(f.mock.calls.some(([u]) => String(u).includes('/v1/'))).toBe(false)
  })

  it('falls back to the API when the card file is missing', async () => {
    const t = contractTonight()
    const f = mockFetch((url) => {
      if (url.includes('data/config.json')) return json(CONFIG)
      if (url.includes('data/cards/')) return json({ error: { code: 'NOT_FOUND', message: 'x' } }, 404)
      if (url.startsWith('https://api.test/v1/tonight')) return json(t)
      return json({}, 500)
    })
    const r = await getSeasonCard(card)
    expect(r.source).toBe('api')
    const apiCall = f.mock.calls.map(([u]) => String(u)).find((u) => u.includes('/v1/tonight'))!
    expect(apiCall).toContain('farmerId=f_demo_0001')
    expect(apiCall).toContain('date=2023-01-16')
  })

  it('treats the dev server’s index.html answer as a missing file', async () => {
    const t = contractTonight()
    mockFetch((url) => {
      if (url.includes('data/config.json')) return json(CONFIG)
      if (url.includes('data/cards/')) return new Response('<!doctype html>', { status: 200, headers: { 'content-type': 'text/html' } })
      if (url.includes('/v1/tonight')) return json(t)
      return json({}, 500)
    })
    expect((await getSeasonCard(card)).source).toBe('api')
  })
})

describe('API errors', () => {
  it('retries a 429 on a read quietly', async () => {
    let n = 0
    const t = contractTonight()
    mockFetch((url) => {
      if (url.includes('data/config.json')) return json(CONFIG)
      n++
      return n === 1 ? json({ error: { code: 'RATE_LIMITED', message: 'slow down', retryAfterSec: 0 } }, 429) : json(t)
    })
    const r = await getTonight({ farmerId: 'f_demo_0001' })
    expect(r.status).toBe('ready')
    expect(n).toBe(2)
  })

  it('turns an error body into an ApiError with its code', async () => {
    mockFetch((url) => (url.includes('data/config.json') ? json(CONFIG) : json({ error: { code: 'BAD_REQUEST', message: 'bad date' } }, 400)))
    await expect(getTonight({ farmerId: 'x', date: 'nope' })).rejects.toMatchObject({ status: 400, code: 'BAD_REQUEST' })
  })

  it('reports a network failure as status 0', async () => {
    vi.stubGlobal('fetch', vi.fn(() => Promise.reject(new TypeError('offline'))))
    const e = await getTonight({ farmerId: 'x' }).catch((x: unknown) => x)
    expect(e).toBeInstanceOf(ApiError)
    expect((e as ApiError).status).toBe(0)
  })
})

describe('morning tap', () => {
  it('lays the answer over a card the API still has cached', async () => {
    const t = contractTonight()
    mockFetch((url, init) => {
      if (url.includes('data/config.json')) return json(CONFIG)
      if (url.includes('/v1/frost-report') && init?.method === 'POST') return json({ reportId: 'r', area: { yes: 1, no: 0, unsure: 0 }, weSaid: { frostProb: 0.71, chancePct: 71, band: 'red' } }, 201)
      if (url.includes('/v1/tonight')) return json(t) // stale: report.frostSeen is null
      return json({}, 500)
    })
    await postFrostReport({ farmerId: t.alert!.farmerId, date: t.date, frostSeen: 'yes' })
    const again = await getTonight({ farmerId: t.alert!.farmerId, date: t.date })
    expect(again.report?.frostSeen).toBe('yes')
  })
})
