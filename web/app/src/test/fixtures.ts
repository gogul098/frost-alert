import { readFileSync, readdirSync } from 'node:fs'
import { join } from 'node:path'
import seasonSample from '@contracts/season.response.json'
import tonightSample from '@contracts/tonight.response.json'
import { seasonFilesFrom } from '../../scripts/dev-data.mjs'
import type { Season, Tonight } from '../types'

export const MODEL_SEASON_DIR = join(__dirname, '../../../../services/forecast/model/season')

export const clone = <T>(x: unknown): T => JSON.parse(JSON.stringify(x)) as T

export const contractSeason = (): Season => clone<Season>(seasonSample)
export const contractTonight = (): Tonight => clone<Tonight>(tonightSample)

/** Every town and winter of the model's own season files, in the contract shape. */
export function modelSeasons(): Season[] {
  const out: Season[] = []
  for (const f of readdirSync(MODEL_SEASON_DIR).filter((x) => x.endsWith('.json'))) {
    const raw = JSON.parse(readFileSync(join(MODEL_SEASON_DIR, f), 'utf8'))
    const slug = f.replace(/\.json$/, '')
    for (const s of seasonFilesFrom(raw, slug, [slug], {})) out.push(s.data as Season)
  }
  return out
}
