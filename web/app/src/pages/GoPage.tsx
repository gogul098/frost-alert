import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { signup } from '../api'
import { CardSkeleton, RetryLine } from '../components/ui'
import { townLabel } from '../lib/bands'
import { getFarmerId, setFarmerId, setVolunteerCode } from '../lib/storage'
import type { Crop } from '../types'

/** Reads a `#/go?...` link into a sign-up request. Returns null when the link lacks a place or a crop. */
export function goRequest(p: URLSearchParams) {
  const lat = Number(p.get('lat'))
  const lon = Number(p.get('lon'))
  const crop = p.get('crop')
  const sown = p.get('sown')
  const town = p.get('town')
  if (!p.get('lat') || !p.get('lon') || !Number.isFinite(lat) || !Number.isFinite(lon)) return null
  if (crop !== 'potato' && crop !== 'mustard') return null
  if (!sown || !/^\d{4}-\d{2}-\d{2}$/.test(sown)) return null
  return {
    village: p.get('village') || (town ? townLabel(town) : 'My field'),
    lat,
    lon,
    crop: crop as Crop,
    sowingDate: sown,
    lowLying: p.get('low') === '1' || p.get('low') === 'true',
    language: 'hi' as const,
  }
}

/**
 * `#/go?town=&crop=&sown=&low=&lat=&lon=&v=`: a link sent to a volunteer or a group. Signs this phone up once,
 * keeps the volunteer code for the morning answers, then opens Tonight. A second visit goes straight to Tonight.
 */
export function GoPage() {
  const [params] = useSearchParams()
  const nav = useNavigate()
  const [error, setError] = useState<string | null>(null)
  const [attempt, setAttempt] = useState(0)
  const started = useRef<number | null>(null)

  useEffect(() => {
    const v = params.get('v')
    if (v) setVolunteerCode(v)
    if (getFarmerId()) {
      nav('/tonight', { replace: true })
      return
    }
    const req = goRequest(params)
    if (!req) {
      setError('This link is missing the field’s place, crop or sowing date.')
      return
    }
    if (started.current === attempt) return
    started.current = attempt
    signup(req)
      .then((f) => {
        setFarmerId(f.farmerId, { crop: f.crop, village: f.village })
        nav('/tonight', { replace: true })
      })
      .catch(() => setError('We could not set up this phone just now.'))
  }, [params, nav, attempt])

  return (
    <div className="space-y-4">
      <p className="eyebrow text-muted">Setting up</p>
      <h1 className="text-h1 font-bold">Getting your field’s card ready</h1>
      {error ? (
        <>
          <RetryLine message={error} onRetry={() => (setError(null), setAttempt((a) => a + 1))} />
          <Link to="/setup" className="link text-base">
            Set up the field by hand
          </Link>
        </>
      ) : (
        <CardSkeleton />
      )}
    </div>
  )
}
