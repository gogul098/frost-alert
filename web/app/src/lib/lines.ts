import { getWall } from '../api'
import type { Lines } from './bands'
import { useConfig } from './config'
import { useAsync } from './useAsync'

/** The band lines (amber, red) from config, else from wall.json. Never typed into the code. */
export function useLines(): Lines | null {
  const cfg = useConfig()
  const fromCfg = cfg.amberLine != null && cfg.redLine != null ? { amber: cfg.amberLine, red: cfg.redLine } : null
  const wall = useAsync(getWall, fromCfg ? null : 'wall')
  if (fromCfg) return fromCfg
  if (wall.data) return { amber: wall.data.amberLine, red: wall.data.redLine }
  return null
}
