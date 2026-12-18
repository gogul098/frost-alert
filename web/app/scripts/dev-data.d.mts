// Types for the DEV ONLY data script, so the tests can import it.
export function outcomeOf(band: string, frostObserved: boolean): 'hit' | 'miss' | 'falseAlarm' | 'quiet'
export function seasonFilesFrom(
  raw: unknown,
  townSlug: string,
  allTowns: string[],
  demoFarmerIds: Record<string, string>,
): { town: string; winter: string; data: unknown }[]
export function devConfig(
  sample: unknown,
  demo: unknown,
  accuracy: unknown,
  seasonNames: Record<string, string>,
  apiUrl: string,
  index?: unknown,
): unknown
export function codeOf(band: string, frostObserved: boolean): string
export function codesFor(nights: { date: string; band: string; frostObserved: boolean }[]): { firstDate: string | null; codes: string }
export function wallFrom(index: unknown, readSeason: (file: string) => unknown): unknown
