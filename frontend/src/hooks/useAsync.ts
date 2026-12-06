import { useEffect, useState } from 'react'

/** Keep remote data, loading state, and request errors synchronized for a mounted view. */
export function useAsync<T>(loader: () => Promise<T>, fallback: T) {
  const [data, setData] = useState<T>(fallback)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    // A changed loader usually means the learner changed scope. Do not render
    // data or an error from the previous course while the new request is pending.
    setData(fallback)
    setError(null)
    setLoading(true)
    loader().then((value) => active && setData(value)).catch((reason: unknown) => {
      if (active) setError(reason instanceof Error ? reason.message : 'Unable to load data')
    }).finally(() => active && setLoading(false))
    return () => { active = false }
    // Callers intentionally pass literal fallback values; only a new memoized
    // loader denotes a new request scope and must trigger a refresh.
  }, [loader])

  return { data, loading, error }
}
