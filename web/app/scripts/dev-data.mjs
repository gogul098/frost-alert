#!/usr/bin/env node
// DEV ONLY. Stand-in for the lead's scripts/export_static.py until it exists.
//
// Copies the model's own files into web/app/public/data in the shapes of the contracts:
//   services/forecast/model/accuracy.json        -> public/data/accuracy.json (unchanged)
//   services/forecast/model/season/<town>.json    -> public/data/season/<town>_<winter>.json (contracts/season.response.json)
//   contracts/config.response.json + demo.json    -> public/data/config.json (marked "devOnly": true)
//   services/forecast/model/season_index.json     -> public/data/season_index.json (C6, unchanged)
//   season_index + season/ + season_extra/         -> public/data/wall.json (C7: one string of codes per strip)
//   services/forecast/model/retro/2026-12.json     -> public/data/december.json (C9), only when that file exists
//
// Files written by export_static.py are never overwritten: config.json (no "devOnly" marker) is left alone, and
// season files that already exist are kept. wall.json / season_index.json / december.json are rewritten only if
// they carry the devOnly marker or do not exist (use --force to override).
//
// It never invents a number: every value is copied from those files. The only fields it derives are the ones
// the contract says the export adds: `chancePct` = round(frostProb * 100) and `outcome` (hit, miss, falseAlarm,
// quiet) from the row's own band and frostObserved. It writes no cards and no audio; the app then reads those
// from the API, or shows the station's call from the strip.
//
// It refuses to overwrite a config.json written by export_static.py (no "devOnly" marker) unless --force.
//
// Usage (from web/app): node scripts/dev-data.mjs [--force] [--out <dir>]   env FROST_API_URL sets config.apiUrl.

import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { basename, dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const HERE = dirname(fileURLToPath(import.meta.url))
const REPO = resolve(HERE, '../../..')
const MODEL = join(REPO, 'services/forecast/model')
const CONTRACTS = join(REPO, 'contracts')
// --out <dir> writes somewhere else (for a check against new model files without touching the export's public/data).
const outArg = process.argv.indexOf('--out')
const OUT = outArg > 0 && process.argv[outArg + 1] ? resolve(process.argv[outArg + 1]) : resolve(HERE, '../public/data')

const NIGHT_FIELDS = [
  'date', 'forecastTminC', 'predictedTminC', 'sdC', 'frostProb', 'band', 'observedTminC', 'frostObserved',
  'simpleRuleAlert', 'frostProbCorrectedYesNoReports', 'bandCorrectedYesNoReports', 'truthSource', 'truthQuotable',
]

/** Outcome of one scored evening: amber or red counts as an alert; frost-risk = the row's frostObserved. */
export function outcomeOf(band, frostObserved) {
  const alert = band === 'amber' || band === 'red'
  if (alert) return frostObserved ? 'hit' : 'falseAlarm'
  return frostObserved ? 'miss' : 'quiet'
}

/** One model season file (all winters of one town) -> one contract-shaped file per winter. */
export function seasonFilesFrom(raw, townSlug, allTowns, demoFarmerIds) {
  const winters = raw.winters.map((w) => w.winter)
  return raw.winters.map((w) => {
    const { nightsDetail, winter, ...summary } = w
    const nights = nightsDetail.map((row) => {
      const out = {}
      for (const k of NIGHT_FIELDS) if (k in row) out[k] = row[k]
      out.chancePct = Math.round(row.frostProb * 100)
      out.outcome = outcomeOf(row.band, row.frostObserved)
      return out
    })
    return {
      town: townSlug,
      winter,
      data: {
        _note: 'DEV ONLY: written by web/app/scripts/dev-data.mjs from services/forecast/model/season. Replaced by scripts/export_static.py.',
        devOnly: true,
        town: townSlug,
        station: raw.station,
        name: raw.name,
        state: raw.state,
        lat: raw.lat,
        lon: raw.lon,
        winter,
        method: raw.method,
        thresholdC: raw.thresholdC,
        ruleC: raw.ruleC,
        summary,
        availableTowns: allTowns,
        availableWinters: winters,
        demoFarmerIds,
        nights,
      },
    }
  })
}

export function devConfig(sample, demo, accuracy, seasonNames, apiUrl, index = {}) {
  const towns = (accuracy.perStationLeaveOneStationOut ?? [])
    .map((s) => ({ name: s.name, lat: s.lat, lon: s.lon, state: s.state }))
    .sort((a, b) => a.name.localeCompare(b.name))
  return {
    _note: 'DEV ONLY: written by web/app/scripts/dev-data.mjs (town list = the 20 stations in accuracy.json). Replaced by scripts/export_static.py.',
    devOnly: true,
    brand: sample.brand,
    demo: { farmerId: demo.demoFarmers.potato, heroDate: demo.heroDate, replayDates: demo.replayDates },
    season: {
      town: demo.seasonTown,
      name: seasonNames[demo.seasonTown] ?? demo.seasonTown,
      winter: demo.seasonWinter,
      farmerIds: demo.demoFarmers,
    },
    towns,
    crops: sample.crops,
    features: sample.features,
    vapidPublicKey: null,
    map: null,
    modelVersion: accuracy.modelVersion ?? sample.modelVersion,
    apiUrl,
    liveSince: demo.liveSince,
    amberLine: index.amberLine ?? accuracy.amberLine ?? null,
    redLine: index.redLine ?? accuracy.redLine ?? null,
  }
}

/** One character per evening (C7): g quiet, G green and cold (miss), a/A amber false alarm/hit, r/R red, - no data. */
export function codeOf(band, frostObserved) {
  if (band === 'red') return frostObserved ? 'R' : 'r'
  if (band === 'amber') return frostObserved ? 'A' : 'a'
  return frostObserved ? 'G' : 'g'
}

function addDays(iso, n) {
  const d = new Date(`${iso}T00:00:00Z`)
  d.setUTCDate(d.getUTCDate() + n)
  return d.toISOString().slice(0, 10)
}

/** Codes from the first to the last row, '-' for evenings with no row (never invented). */
export function codesFor(nights) {
  const rows = [...nights].sort((a, b) => (a.date < b.date ? -1 : 1))
  if (!rows.length) return { firstDate: null, codes: '' }
  const byDate = new Map(rows.map((r) => [r.date, r]))
  let out = ''
  for (let d = rows[0].date; d <= rows[rows.length - 1].date; d = addDays(d, 1)) {
    const r = byDate.get(d)
    out += r ? codeOf(r.band, r.frostObserved) : '-'
  }
  return { firstDate: rows[0].date, codes: out }
}

export function slugOf(file) {
  return basename(file, '.json')
}

/** wall.json (C7) from season_index.json and the season files it points to. */
export function wallFrom(index, readSeason) {
  const strips = []
  for (const t of index.towns) {
    const raw = readSeason(t.file)
    const byWinter = new Map(raw.winters.map((w) => [w.winter, w]))
    for (const w of t.winters) {
      const detail = byWinter.get(w.winter)
      const { firstDate, codes } = codesFor(detail ? detail.nightsDetail : [])
      strips.push({
        town: slugOf(t.file),
        name: t.town,
        state: t.state,
        winter: w.winter,
        cellId: t.cellId,
        firstDate,
        coldNights: w.coldNights,
        caught: w.caught,
        missed: w.missed,
        alerts: w.alerts,
        falseAlarms: w.falseAlarms,
        ruleCaught: w.ruleCaught,
        ruleAlerts: w.ruleAlerts,
        forecastSource: w.forecastSource,
        codes,
      })
    }
  }
  return {
    _note: 'DEV ONLY: written by web/app/scripts/dev-data.mjs from services/forecast/model. Replaced by scripts/export_static.py.',
    devOnly: true,
    amberLine: index.amberLine,
    redLine: index.redLine,
    thresholdC: index.thresholdC,
    totals: index.totals,
    byWinter: index.byWinter,
    worstWinter: index.worstWinterOverall,
    strips,
  }
}

function readJson(p) {
  return JSON.parse(readFileSync(p, 'utf8'))
}

function mayWrite(path, force) {
  if (force || !existsSync(path)) return true
  try {
    return Boolean(readJson(path).devOnly)
  } catch {
    return false
  }
}

function main() {
  const force = process.argv.includes('--force')
  mkdirSync(join(OUT, 'season'), { recursive: true })
  const accuracy = readJson(join(MODEL, 'accuracy.json'))
  const demo = readJson(join(CONTRACTS, 'demo.json'))
  const sample = readJson(join(CONTRACTS, 'config.response.json'))
  const index = readJson(join(MODEL, 'season_index.json'))
  const readSeason = (file) => readJson(join(MODEL, file))
  const towns = index.towns.map((t) => slugOf(t.file))
  const names = Object.fromEntries(index.towns.map((t) => [slugOf(t.file), t.town]))
  const log = []

  // Season strips for all 80 town-winters (C8); keep any file export_static.py already wrote.
  let written = 0
  for (const t of index.towns) {
    for (const s of seasonFilesFrom(readSeason(t.file), slugOf(t.file), towns, demo.demoFarmers)) {
      const path = join(OUT, 'season', `${s.town}_${s.winter}.json`)
      if (!mayWrite(path, force)) continue
      writeFileSync(path, JSON.stringify(s.data))
      written++
    }
  }
  log.push(`${written} season files`)

  const idxPath = join(OUT, 'season_index.json')
  if (mayWrite(idxPath, force)) {
    writeFileSync(idxPath, JSON.stringify({ ...index, devOnly: true }))
    log.push('season_index.json')
  }
  const wallPath = join(OUT, 'wall.json')
  if (mayWrite(wallPath, force)) {
    const wall = wallFrom(index, readSeason)
    writeFileSync(wallPath, JSON.stringify(wall))
    log.push(`wall.json (${wall.strips.length} strips)`)
  }
  const retro = join(MODEL, 'retro', '2026-12.json')
  const decPath = join(OUT, 'december.json')
  if (existsSync(retro) && mayWrite(decPath, force)) {
    writeFileSync(decPath, JSON.stringify({ ...readJson(retro), devOnly: true }))
    log.push('december.json')
  }
  const accPath = join(OUT, 'accuracy.json')
  if (force || !existsSync(accPath)) {
    writeFileSync(accPath, JSON.stringify(accuracy))
    log.push('accuracy.json')
  }
  const cfgPath = join(OUT, 'config.json')
  if (mayWrite(cfgPath, force)) {
    const apiUrl = process.env.FROST_API_URL || 'http://localhost:8100'
    writeFileSync(cfgPath, JSON.stringify(devConfig(sample, demo, accuracy, names, apiUrl, index), null, 2))
    log.push('config.json')
  }
  console.log(`dev-data (DEV ONLY) wrote to ${OUT}: ${log.join(', ') || 'nothing (export files present)'}`)
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) main()
