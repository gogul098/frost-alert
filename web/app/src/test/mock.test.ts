import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError, clearCache, getConfig, getRun, getTonight, postFrostReport, startReplay } from '../api'
import { RUN_MS, resetMock } from '../mock'

beforeEach(() => {
  vi.stubEnv('VITE_API_MODE', 'mock')
  vi.stubGlobal('fetch', vi.fn(() => Promise.reject(new TypeError('no static files in tests'))))
  resetMock()
  clearCache()
})
afterEach(() => {
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe('mock mode', () => {
  it('serves config from the contract sample when there is no static file', async () => {
    const c = await getConfig()
    expect(c.brand.name).toBe('Frost Alert')
  })

  it('runs a replay from RUNNING to DONE, and the card is pending until then', async () => {
    const t0 = Date.now()
    const now = vi.spyOn(Date, 'now').mockReturnValue(t0)
    const run = await startReplay('2023-01-16')
    expect(run.status).toBe('RUNNING')
    expect(run.runId).toMatch(/^r_20230116_/)

    now.mockReturnValue(t0 + RUN_MS / 2)
    expect((await getRun({ date: '2023-01-16', runId: run.runId })).status).toBe('RUNNING')
    const pending = await getTonight({ farmerId: 'f_demo_0001', date: '2023-01-16', runId: run.runId })
    expect(pending.status).toBe('pending')
    expect(pending.alert).toBeNull()

    now.mockReturnValue(t0 + RUN_MS + 10)
    const done = await getRun({ date: '2023-01-16', runId: run.runId })
    expect(done.status).toBe('DONE')
    expect(done.cellsDone).toBe(done.cellsTotal)
    const ready = await getTonight({ farmerId: 'f_demo_0001', date: '2023-01-16', runId: run.runId })
    expect(ready.status).toBe('ready')
    expect(ready.alert?.runId).toBe(run.runId)
  })

  it('answers a second start within a minute with 429 and a wait time', async () => {
    await startReplay('2023-01-16')
    const e = await startReplay('2023-01-17').catch((x: unknown) => x)
    expect(e).toBeInstanceOf(ApiError)
    expect((e as ApiError).status).toBe(429)
    expect((e as ApiError).retryAfterSec).toBeGreaterThan(0)
  })

  it('keeps a morning answer for the card', async () => {
    await postFrostReport({ farmerId: 'f_demo_0001', date: '2023-01-16', frostSeen: 'no' })
    const t = await getTonight({ farmerId: 'f_demo_0001', date: '2023-01-16' })
    expect(t.report?.frostSeen).toBe('no')
  })
})
