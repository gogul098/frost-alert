import { createContext, useContext, type ReactNode } from 'react'
import type { Config } from '../types'

export const ConfigContext = createContext<Config | null>(null)

export function ConfigProvider({ value, children }: { value: Config; children: ReactNode }) {
  return <ConfigContext.Provider value={value}>{children}</ConfigContext.Provider>
}

export function useConfig(): Config {
  const c = useContext(ConfigContext)
  if (!c) throw new Error('useConfig outside ConfigProvider')
  return c
}
