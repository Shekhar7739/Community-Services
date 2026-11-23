import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react'

const AppContext = createContext(null)

const wsBase = () => {
  const explicit = import.meta.env.VITE_WS_URL
  if (explicit) return explicit.replace(/\/$/, '')
  if (import.meta.env.DEV) return `${window.location.protocol === 'https:' ? 'wss' : 'ws'}://${window.location.hostname}:8000`
  return `${window.location.protocol === 'https:' ? 'wss' : 'ws'}://${window.location.host}`
}

function useWebSocket(channel, onMessage, setStatus) {
  const callback = useRef(onMessage)
  callback.current = onMessage

  useEffect(() => {
    let socket
    let timer
    let disposed = false

    const connect = () => {
      if (disposed) return
      setStatus((s) => ({ ...s, [channel]: 'connecting' }))
      try {
        socket = new WebSocket(`${wsBase()}/ws/${channel}`)
      } catch {
        setStatus((s) => ({ ...s, [channel]: 'error' }))
        timer = setTimeout(connect, 5000)
        return
      }
      socket.onopen = () => setStatus((s) => ({ ...s, [channel]: 'connected' }))
      socket.onmessage = (event) => {
        try {
          callback.current(JSON.parse(event.data), channel)
        } catch {
          /* ignore malformed frames */
        }
      }
      socket.onerror = () => setStatus((s) => ({ ...s, [channel]: 'error' }))
      socket.onclose = () => {
        setStatus((s) => ({ ...s, [channel]: 'disconnected' }))
        if (!disposed) timer = setTimeout(connect, 4000)
      }
    }
    connect()
    return () => {
      disposed = true
      clearTimeout(timer)
      if (socket) socket.close()
    }
  }, [channel, setStatus])
}

export function AppProvider({ children }) {
  const [theme, setTheme] = useState(() => localStorage.getItem('gg-theme') || 'light')
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [liveReadings, setLiveReadings] = useState({})
  const [liveAlerts, setLiveAlerts] = useState([])
  const [wsStatus, setWsStatus] = useState({ sensors: 'connecting', alerts: 'connecting', monitoring: 'connecting' })
  const [lastMessageAt, setLastMessageAt] = useState(null)
  const [refreshKey, setRefreshKey] = useState(0)
  const batchRef = useRef(0)

  useEffect(() => {
    const root = document.documentElement
    if (theme === 'dark') root.classList.add('dark')
    else root.classList.remove('dark')
    localStorage.setItem('gg-theme', theme)
  }, [theme])

  const handleMessage = useCallback((message) => {
    setLastMessageAt(new Date().toISOString())
    if (message.type === 'sensor_batch') {
      setLiveReadings((previous) => {
        const next = { ...previous }
        for (const frame of message.frames || []) {
          next[frame.reading.battery_id] = frame
        }
        return next
      })
      batchRef.current += 1
      if (batchRef.current % 3 === 0) setRefreshKey((value) => value + 1)
    }
    if (message.type === 'alert_batch') {
      setLiveAlerts((previous) => [...(message.alerts || []), ...previous].slice(0, 40))
      setRefreshKey((value) => value + 1)
    }
  }, [])

  useWebSocket('sensors', handleMessage, setWsStatus)
  useWebSocket('alerts', handleMessage, setWsStatus)
  useWebSocket('monitoring', handleMessage, setWsStatus)

  const value = useMemo(() => ({
    theme,
    toggleTheme: () => setTheme((value) => (value === 'dark' ? 'light' : 'dark')),
    sidebarOpen,
    setSidebarOpen,
    liveReadings,
    liveAlerts,
    wsStatus,
    lastMessageAt,
    refreshKey,
    connected: Object.values(wsStatus).some((status) => status === 'connected'),
  }), [theme, sidebarOpen, liveReadings, liveAlerts, wsStatus, lastMessageAt, refreshKey])

  return <AppContext.Provider value={value}>{children}</AppContext.Provider>
}

export function useApp() {
  const context = useContext(AppContext)
  if (!context) throw new Error('useApp must be used inside AppProvider')
  return context
}
