import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react'
import { endpoints } from '../services/api'
import { WS_BASE_URL } from '../services/networkConfig'

const AppContext = createContext(null)

function useWebSocket(channel, onMessage, setStatus) {
  const callback = useRef(onMessage)
  callback.current = onMessage

  useEffect(() => {
    let socket
    let timer
    let attempt = 0
    let disposed = false

    const scheduleReconnect = () => {
      if (disposed || timer) return
      const backoff = Math.min(1000 * 2 ** attempt, 30000)
      attempt += 1
      timer = setTimeout(() => {
        timer = null
        connect()
      }, backoff + Math.floor(Math.random() * 500))
    }

    const connect = () => {
      if (disposed) return
      setStatus((s) => ({ ...s, [channel]: 'connecting' }))
      try {
        socket = new WebSocket(`${WS_BASE_URL}/ws/${channel}`)
      } catch {
        setStatus((s) => ({ ...s, [channel]: 'error' }))
        scheduleReconnect()
        return
      }
      socket.onopen = () => {
        attempt = 0
        setStatus((s) => ({ ...s, [channel]: 'connected' }))
      }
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
        scheduleReconnect()
      }
    }

    connect()
    return () => {
      disposed = true
      clearTimeout(timer)
      if (socket) {
        socket.onclose = null
        socket.close()
      }
    }
  }, [channel, setStatus])
}

/** Warm a sleeping Render instance and expose a simple status to the layout. */
function useBackendHealth() {
  const [backendStatus, setBackendStatus] = useState('checking')

  useEffect(() => {
    let disposed = false
    let attempt = 0
    let timer

    const check = async () => {
      try {
        await endpoints.health()
        if (disposed) return
        attempt = 0
        setBackendStatus('online')
      } catch {
        if (disposed) return
        attempt += 1
        setBackendStatus(attempt >= 4 ? 'offline' : 'waking')
        timer = setTimeout(check, Math.min(1500 * 2 ** (attempt - 1), 30000))
      }
    }

    check()
    return () => {
      disposed = true
      clearTimeout(timer)
    }
  }, [])

  return backendStatus
}

export function AppProvider({ children }) {
  const [theme, setTheme] = useState(() => localStorage.getItem('gg-theme') || 'light')
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [liveReadings, setLiveReadings] = useState({})
  const [liveAlerts, setLiveAlerts] = useState([])
  const [wsStatus, setWsStatus] = useState({ sensors: 'connecting', alerts: 'connecting', monitoring: 'connecting' })
  const [lastMessageAt, setLastMessageAt] = useState(null)
  const [refreshKey, setRefreshKey] = useState(0)
  const backendStatus = useBackendHealth()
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
    backendStatus,
    connected: Object.values(wsStatus).some((status) => status === 'connected'),
  }), [theme, sidebarOpen, liveReadings, liveAlerts, wsStatus, lastMessageAt, refreshKey, backendStatus])

  return <AppContext.Provider value={value}>{children}</AppContext.Provider>
}

export function useApp() {
  const context = useContext(AppContext)
  if (!context) throw new Error('useApp must be used inside AppProvider')
  return context
}
