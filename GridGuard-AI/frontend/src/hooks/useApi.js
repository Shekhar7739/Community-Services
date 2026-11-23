import { useCallback, useEffect, useRef, useState } from 'react'

/** Small data-fetching hook with loading, error and manual refresh support. */
export function useApi(fetcher, deps = [], { immediate = true } = {}) {
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const [loading, setLoading] = useState(immediate)
  const fetcherRef = useRef(fetcher)
  fetcherRef.current = fetcher

  const refresh = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const result = await fetcherRef.current()
      setData(result)
      return result
    } catch (err) {
      setError(err.message || 'Unable to load data')
      return null
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    if (immediate) refresh()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps)

  return { data, error, loading, refresh, setData }
}
