// Mock mode (VITE_API_MODE=mock): answers from the samples in /contracts so the whole app can be clicked
// through before any other part exists. Sample numbers are placeholders, and the app says so in a banner.
// A run started with "Run this evening" goes RUNNING -> DONE over RUN_MS, and the card for that run is
// `pending` until it is done, exactly as the real API behaves.

import configSample from '@contracts/config.response.json'
import decemberSample from '@contracts/december.response.json'
import wallSample from '@contracts/wall.response.json'
import farmerSample from '@contracts/farmers.create.response.json'
import reportSample from '@contracts/frost-report.response.json'
import liveSample from '@contracts/live.response.json'
import runSample from '@contracts/run.response.json'
import seasonSample from '@contracts/season.response.json'
import tonightSample from '@contracts/tonight.response.json'
import { ApiError } from '../api'
import { nightDate } from '../lib/dates'
import type { Config, Farmer, FrostSeen, Live, RecentReport, Run, Season, Tonight } from '../types'

export const RUN_MS = 15_000
const LIMIT_SEC = 60

const clone = <T>(x: unknown): T => JSON.parse(JSON.stringify(x)) as T

interface MockState {
  run: (Run & { startedMs: number }) | null
  lastStartMs: number
  reports: Map<string, FrostSeen>
  recent: RecentReport[]
  farmers: Map<string, Farmer>
}

let state: MockState = fresh()

function fresh(): MockState {
  return { run: null, lastStartMs: 0, reports: new Map(), recent: [], farmers: new Map() }
}

export function resetMock(): void {
  state = fresh()
}

const delay = (ms = 220) => new Promise<void>((r) => setTimeout(r, ms))

function istIso(ms: number): string {
  return new Date(ms + 5.5 * 3600_000).toISOString().replace(/\.\d+Z$/, '+05:30')
}

function runId(date: string, ms: number): string {
  const t = new Date(ms + 5.5 * 3600_000).toISOString()
  const hhmmss = t.slice(11, 19).replace(/:/g, '')
  return `r_${date.replace(/-/g, '')}_${hhmmss}_m0ck`
}

function snapshot(): Run | null {
  const r = state.run
  if (!r) return null
  const elapsed = Date.now() - r.startedMs
  const f = Math.min(1, elapsed / RUN_MS)
  const total = runSample.cellsTotal
  const perCell = runSample.alertsWritten / Math.max(1, runSample.cellsDone)
  const done = Math.min(total, Math.floor(total * f))
  const { startedMs: _ignored, ...rest } = r
  void _ignored
  return {
    ...rest,
    status: f >= 1 ? 'DONE' : 'RUNNING',
    cellsTotal: elapsed < 1500 ? 0 : total,
    cellsScored: elapsed < 1500 ? 0 : Math.min(total, Math.ceil(total * Math.min(1, f * 1.2))),
    cellsDone: elapsed < 1500 ? 0 : done,
    alertsWritten: Math.round(done * perCell),
    finishedAt: f >= 1 ? istIso(r.startedMs + RUN_MS) : null,
  }
}

function tonight(farmerId: string, date?: string, rid?: string): Tonight {
  const t = clone<Tonight>(tonightSample)
  const d = date ?? nightDate()
  const mode = date ? 'replay' : 'live'
  t.date = d
  t.mode = mode
  const own = state.farmers.get(farmerId)
  if (t.farmer) t.farmer = { ...t.farmer, ...(own ?? {}), farmerId }
  if (t.alert) Object.assign(t.alert, { date: d, mode, farmerId })
  const run = snapshot()
  if (run && run.date === d) {
    t.run = { runId: run.runId, status: run.status, finishedAt: run.finishedAt }
    if (t.alert) t.alert.runId = run.runId
  }
  if (rid && (!run || run.runId !== rid || run.status !== 'DONE')) {
    t.status = 'pending'
    t.alert = null
  }
  t.report = { ...(t.report ?? { area: null }), frostSeen: state.reports.get(`${farmerId}#${d}`) ?? null }
  if (mode === 'live') t.truth = null
  return t
}

export async function mockStatic(path: string): Promise<unknown> {
  await delay(120)
  if (path === 'data/config.json') {
    const c = clone<Config>(configSample)
    return { ...c, apiUrl: null }
  }
  if (path === 'data/accuracy.json') return (await import('@model/accuracy.json')).default
  if (path === 'data/season_index.json') return (await import('@model/season_index.json')).default
  if (path === 'data/wall.json') return clone(wallSample)
  if (path === 'data/december.json') return clone(decemberSample)
  const m = /^data\/season\/(.+)_(\d{4}-\d{2})\.json$/.exec(path)
  if (m) {
    const s = clone<Season>(seasonSample)
    return { ...s, town: m[1], winter: m[2] }
  }
  throw new ApiError(404, 'NOT_FOUND', `No mock file for ${path}`)
}

export async function mockApi(method: string, pathWithQuery: string, body?: unknown): Promise<unknown> {
  await delay()
  const url = new URL(pathWithQuery, 'http://mock.local')
  const q = url.searchParams
  const path = url.pathname
  const b = (body ?? {}) as Record<string, unknown>

  if (method === 'GET' && path === '/v1/ping') return { ok: true, version: 'mock' }

  if (method === 'POST' && path === '/v1/signup') {
    const id = `f_mock${Math.random().toString(36).slice(2, 10)}`
    const f = { ...clone<Farmer>(farmerSample), ...b, farmerId: id, createdAt: istIso(Date.now()) } as Farmer
    state.farmers.set(id, f)
    return f
  }

  const fm = /^\/v1\/farmers\/(.+)$/.exec(path)
  if (method === 'GET' && fm) {
    const f = state.farmers.get(decodeURIComponent(fm[1]))
    if (!f) throw new ApiError(404, 'NOT_FOUND', 'No such farmer.')
    return f
  }

  if (method === 'GET' && path === '/v1/tonight') {
    const farmerId = q.get('farmerId')
    if (!farmerId) throw new ApiError(400, 'BAD_REQUEST', 'farmerId is required.')
    return tonight(farmerId, q.get('date') ?? undefined, q.get('runId') ?? undefined)
  }

  if (method === 'POST' && path === '/v1/frost-report') {
    const farmerId = String(b.farmerId ?? '')
    const date = String(b.date ?? '')
    const seen = b.frostSeen as FrostSeen
    if (!farmerId || !date || !['yes', 'no', 'unsure'].includes(seen)) {
      throw new ApiError(400, 'BAD_REQUEST', 'farmerId, date and frostSeen are required.')
    }
    state.reports.set(`${farmerId}#${date}`, seen)
    const r = clone<typeof reportSample>(reportSample)
    state.recent.unshift({
      date,
      mode: 'replay',
      town: 'Demo farm (mock)',
      cellId: r.area.cellId,
      frostSeen: seen,
      reportedAt: istIso(Date.now()),
      simulated: false,
      weSaid: { chancePct: r.weSaid.chancePct, band: r.weSaid.band as 'red' },
    })
    return r
  }

  if (method === 'GET' && path === '/v1/live') {
    const l = clone<Live>(liveSample)
    l.recentReports = [...state.recent, ...l.recentReports].slice(0, 50)
    return l
  }

  if (method === 'POST' && path === '/v1/replay') {
    const date = String(b.date ?? '')
    if (!/^\d{4}-\d{2}-\d{2}$/.test(date)) throw new ApiError(400, 'BAD_REQUEST', 'date is required.')
    const now = Date.now()
    const since = (now - state.lastStartMs) / 1000
    if (state.lastStartMs && since < LIMIT_SEC) {
      throw new ApiError(429, 'RATE_LIMITED', 'A run started less than a minute ago.', Math.ceil(LIMIT_SEC - since))
    }
    state.lastStartMs = now
    const base = clone<Run>(runSample)
    state.run = {
      ...base,
      runId: runId(date, now),
      date,
      mode: 'replay',
      trigger: 'button',
      status: 'RUNNING',
      startedAt: istIso(now),
      finishedAt: null,
      executionArn: base.executionArn?.replace(base.runId, runId(date, now)),
      startedMs: now,
    }
    return snapshot()
  }

  if (method === 'GET' && path === '/v1/runs') {
    const run = snapshot()
    const date = q.get('date')
    const rid = q.get('runId')
    if (!run || (date && run.date !== date) || (rid && run.runId !== rid)) {
      throw new ApiError(404, 'NOT_FOUND', 'No run for that date.')
    }
    return run
  }

  throw new ApiError(404, 'NOT_FOUND', `No mock route ${method} ${path}`)
}
