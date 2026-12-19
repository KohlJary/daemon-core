import { useCallback, useEffect, useState } from 'react'
import { AccessError, get } from './api'

export type Loaded<T> = { data: T | null; error: Error | null; loading: boolean; reload: () => void }

/** GET a route once (and on reload). An AccessError is reported to `onAccess` so the shell can
 *  show the access screen instead of a half-empty view. */
export function useGet<T>(path: string, onAccess: (e: AccessError) => void): Loaded<T> {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<Error | null>(null)
  const [loading, setLoading] = useState(true)
  const [n, setN] = useState(0)
  useEffect(() => {
    let live = true
    setLoading(true)
    get<T>(path)
      .then(d => { if (live) { setData(d); setError(null) } })
      .catch((e: Error) => {
        if (!live) return
        if (e instanceof AccessError) onAccess(e)
        setError(e)
      })
      .finally(() => { if (live) setLoading(false) })
    return () => { live = false }
  }, [path, n, onAccess])
  return { data, error, loading, reload: useCallback(() => setN(x => x + 1), []) }
}
