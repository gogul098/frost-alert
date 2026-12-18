// The farmer's ID is the only thing kept on the phone (no password, no account).
const KEY = 'frostAlert.farmerId'
const FARMER_KEY = 'frostAlert.farmer'

export function getFarmerId(): string | null {
  try {
    return localStorage.getItem(KEY)
  } catch {
    return null
  }
}

export function setFarmerId(id: string, summary?: { crop: string; village: string }): void {
  try {
    localStorage.setItem(KEY, id)
    if (summary) localStorage.setItem(FARMER_KEY, JSON.stringify(summary))
  } catch {
    // Private mode: the app still works with the demo farmer.
  }
}

export function getFarmerSummary(): { crop: string; village: string } | null {
  try {
    const raw = localStorage.getItem(FARMER_KEY)
    return raw ? (JSON.parse(raw) as { crop: string; village: string }) : null
  } catch {
    return null
  }
}

export function clearFarmer(): void {
  try {
    localStorage.removeItem(KEY)
    localStorage.removeItem(FARMER_KEY)
  } catch {
    // ignore
  }
}

const VOLUNTEER_KEY = 'frostAlert.volunteerCode'

/** The opaque code from a volunteer's link (`#/go?...&v=`), sent with each morning answer. */
export function getVolunteerCode(): string | null {
  try {
    return localStorage.getItem(VOLUNTEER_KEY)
  } catch {
    return null
  }
}

export function setVolunteerCode(code: string): void {
  try {
    localStorage.setItem(VOLUNTEER_KEY, code)
  } catch {
    // ignore
  }
}
