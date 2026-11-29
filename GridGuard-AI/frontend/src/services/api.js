import axios from 'axios'
import { API_BASE_URL, API_PREFIX } from './networkConfig'

export { API_BASE_URL, WS_BASE_URL } from './networkConfig'

const REQUEST_TIMEOUT_MS = 30000
const MAX_RETRIES = 3
const RETRY_BASE_DELAY_MS = 800

// Retry transport-level failures that can recover when a sleeping Render
// instance wakes. Do not retry ERR_NETWORK: in a browser it is also produced
// by CORS/mixed-content failures, which cannot recover without a redeploy.
const RETRYABLE_CODES = new Set(['ECONNABORTED', 'ETIMEDOUT', 'ECONNRESET'])
const RETRYABLE_STATUSES = new Set([408, 425, 429, 502, 503, 504, 524])
const IDEMPOTENT_METHODS = new Set(['get', 'head', 'options'])

export class ApiError extends Error {
  constructor(message, { kind = 'unknown', status = null, code = null, details = null } = {}) {
    super(message)
    this.name = 'ApiError'
    this.kind = kind
    this.status = status
    this.code = code
    this.details = details
    this.userMessage = message
  }
}

const delay = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

const statusMessage = (status) => ({
  400: 'The backend rejected the request.',
  401: 'Authentication is required.',
  403: 'Access to this resource was denied.',
  404: 'The requested resource was not found.',
  405: 'This action is not supported by the backend.',
  409: 'The request conflicts with the current backend state.',
  422: 'The submitted data was invalid.',
  429: 'Too many requests. Please retry shortly.',
  500: 'The backend encountered an internal error.',
  502: 'The backend is unavailable or still starting.',
  503: 'The backend is unavailable or still starting.',
  504: 'The backend took too long to respond.',
}[status] || `Request failed (HTTP ${status}).`)

const toApiError = (error) => {
  if (error instanceof ApiError) return error
  if (axios.isCancel(error)) {
    return new ApiError('Request cancelled.', { kind: 'cancelled', code: error.code })
  }

  const status = error.response?.status ?? null
  const code = error.code ?? null
  const backendMessage =
    error.response?.data?.error?.message || error.response?.data?.detail || null

  if (status) {
    const base = statusMessage(status)
    const message = backendMessage && backendMessage !== base ? `${base} ${backendMessage}` : base
    return new ApiError(message, {
      kind: status >= 500 ? 'server' : status === 429 ? 'rate-limit' : 'http',
      status,
      code,
      details: error.response?.data ?? null,
    })
  }

  if (code === 'ECONNABORTED' || /timeout/i.test(error.message || '')) {
    return new ApiError(
      'The backend took too long to respond. On Render, the free instance may be waking up.',
      { kind: 'timeout', code },
    )
  }

  if (code === 'ERR_NETWORK' || error.message === 'Network Error') {
    return new ApiError(
      'Cannot reach the backend. It may be starting up briefly on Render, or the browser is blocking this origin (CORS).',
      { kind: 'network', code },
    )
  }

  return new ApiError(error.message || 'Unexpected network error.', { kind: 'unknown', code })
}

const shouldRetry = (error) => {
  const config = error.config || {}
  const method = (config.method || 'get').toLowerCase()
  if (!IDEMPOTENT_METHODS.has(method)) return false
  if ((config._retryCount || 0) >= MAX_RETRIES) return false
  return RETRYABLE_STATUSES.has(error.response?.status) || RETRYABLE_CODES.has(error.code)
}

export const api = axios.create({
  baseURL: `${API_BASE_URL}${API_PREFIX}`,
  timeout: REQUEST_TIMEOUT_MS,
  headers: { 'Content-Type': 'application/json' },
})

api.interceptors.request.use((config) => {
  config._retryCount = config._retryCount || 0
  return config
})

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    if (shouldRetry(error)) {
      const config = error.config
      config._retryCount += 1
      const backoff = RETRY_BASE_DELAY_MS * 2 ** (config._retryCount - 1)
      await delay(backoff + Math.floor(Math.random() * 250))
      return api(config)
    }
    throw toApiError(error)
  },
)

/** Validate the backend envelope instead of rendering malformed payloads. */
const unwrap = (response) => {
  const payload = response.data
  if (!payload || typeof payload !== 'object' || payload.status !== 'success' || !('data' in payload)) {
    throw new ApiError('The backend returned an invalid response.', {
      kind: 'invalid-response',
      status: response.status,
      details: payload,
    })
  }
  return payload.data
}

export const endpoints = {
  health: () => api.get('/health').then(unwrap),
  config: () => api.get('/config').then(unwrap),
  dashboard: () => api.get('/dashboard/overview').then(unwrap),
  batteries: (params) => api.get('/batteries', { params }).then(unwrap),
  battery: (id) => api.get(`/batteries/${encodeURIComponent(id)}`).then(unwrap),
  batteryHistory: (id, params) => api.get(`/batteries/${encodeURIComponent(id)}/history`, { params }).then(unwrap),
  sensorsLatest: (params) => api.get('/sensors/latest', { params }).then(unwrap),
  sensorHistory: (id, params) => api.get(`/sensors/history/${encodeURIComponent(id)}`, { params }).then(unwrap),
  sensorStatus: () => api.get('/sensors/status').then(unwrap),
  predictions: () => api.get('/predictions').then(unwrap),
  batteryPredictions: (id) => api.get(`/predictions/${encodeURIComponent(id)}`).then(unwrap),
  analyze: (payload) => api.post('/predictions/analyze', payload).then(unwrap),
  faults: (params) => api.get('/faults', { params }).then(unwrap),
  faultStats: () => api.get('/faults/stats').then(unwrap),
  alerts: (params) => api.get('/alerts', { params }).then(unwrap),
  alertStats: () => api.get('/alerts/stats').then(unwrap),
  resolveAlert: (id) => api.patch(`/alerts/${encodeURIComponent(id)}/resolve`).then(unwrap),
  maintenance: (params) => api.get('/maintenance', { params }).then(unwrap),
  maintenanceSummary: () => api.get('/maintenance/summary').then(unwrap),
  analytics: (params) => api.get('/analytics', { params }).then(unwrap),
  exportCsv: (params) => api.get('/analytics/export', { params, responseType: 'blob' }).then((response) => response.data),
  edgeStatus: () => api.get('/edge/status').then(unwrap),
  edgeLogs: (params) => api.get('/edge/logs', { params }).then(unwrap),
  modelMetrics: () => api.get('/model/metrics').then(unwrap),
  modelInfo: () => api.get('/model/info').then(unwrap),
  impact: () => api.get('/impact').then(unwrap),
}

export function downloadBlob(blob, filename) {
  const url = URL.createObjectURL(blob)
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = filename
  anchor.click()
  URL.revokeObjectURL(url)
}
