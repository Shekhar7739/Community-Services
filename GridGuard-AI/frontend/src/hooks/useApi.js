import { useCallback, useEffect, useRef, useState } from 'react'

/** Small data-fetching hook with loading, error and manual refresh support. */
export function useApi(fetcher, deps = [], { immediate = true } = {}) {
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const [errorInfo, setErrorInfo] = useState(null)
  const [loading, setLoading] = useState(immediate)
  const fetcherRef = useRef(fetcher)
  const mountedRef = useRef(true)
  const requestIdRef = useRef(0)
  fetcherRef.current = fetcher

  useEffect(() => {
    mountedRef.current = true
    return () => {
      mountedRef.current = false
    }
  }, [])

  const refresh = useCallback(async () => {
    if (!mountedRef.current) return null
    // If filters change while a request is in flight, only the newest
    // request is allowed to update state.
    const requestId = ++requestIdRef.current
    const isCurrent = () => mountedRef.current && requestId === requestIdRef.current
    setLoading(true)
    setError(null)
    setErrorInfo(null)
    try {
      const result = await fetcherRef.current()
      if (isCurrent()) setData(result)
      return result
    } catch (err) {
      if (isCurrent()) {
        setError(err.userMessage || err.message || 'Unable to load data')
        setErrorInfo(err)
      }
      return null
    } finally {
      if (isCurrent()) setLoading(false)
    }
  }, [])

  useEffect(() => {
    if (immediate) refresh()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps)

  return { data, error, errorInfo, loading, refresh, setData }
}
