import { useCallback, useEffect, useRef, useState } from 'react'

export interface AsyncState<T> {
  data: T | null
  error: unknown
  loading: boolean
  reload: () => void
  setData: (d: T | null) => void
}

/** Load once per `key`; `reload()` runs it again. Keeps the last good data while reloading. */
export function useAsync<T>(load: () => Promise<T>, key: string | null): AsyncState<T> {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<unknown>(null)
  const [loading, setLoading] = useState<boolean>(key !== null)
  const [n, setN] = useState(0)
  const loadRef = useRef(load)
  useEffect(() => {
    loadRef.current = load
  })

  useEffect(() => {
    if (key === null) {
      setLoading(false)
      return
    }
    let alive = true
    setLoading(true)
    setError(null)
    loadRef
      .current()
      .then((d) => {
        if (alive) setData(d)
      })
      .catch((e: unknown) => {
        if (alive) setError(e)
      })
      .finally(() => {
        if (alive) setLoading(false)
      })
    return () => {
      alive = false
    }
  }, [key, n])

  const reload = useCallback(() => setN((x) => x + 1), [])
  return { data, error, loading, reload, setData }
}
