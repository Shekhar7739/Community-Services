import axios from 'axios'

const baseURL = import.meta.env.VITE_API_URL || (import.meta.env.DEV ? '' : 'http://localhost:8000')

export const api = axios.create({
  baseURL: `${baseURL}/api`,
  timeout: 20000,
  headers: { 'Content-Type': 'application/json' },
})

api.interceptors.response.use(
  (response) => response,
  (error) => {
    const message =
      error.response?.data?.error?.message ||
      (error.code === 'ECONNABORTED' ? 'Request timed out' : null) ||
      error.message ||
      'Unexpected network error'
    return Promise.reject(new Error(message))
  },
)

const unwrap = (response) => response.data.data

export const endpoints = {
  health: () => api.get('/health').then(unwrap),
  config: () => api.get('/config').then(unwrap),
  dashboard: () => api.get('/dashboard/overview').then(unwrap),
  batteries: (params) => api.get('/batteries', { params }).then(unwrap),
  battery: (id) => api.get(`/batteries/${id}`).then(unwrap),
  batteryHistory: (id, params) => api.get(`/batteries/${id}/history`, { params }).then(unwrap),
  sensorsLatest: (params) => api.get('/sensors/latest', { params }).then(unwrap),
  sensorHistory: (id, params) => api.get(`/sensors/history/${id}`, { params }).then(unwrap),
  sensorStatus: () => api.get('/sensors/status').then(unwrap),
  predictions: () => api.get('/predictions').then(unwrap),
  batteryPredictions: (id) => api.get(`/predictions/${id}`).then(unwrap),
  analyze: (payload) => api.post('/predictions/analyze', payload).then(unwrap),
  faults: (params) => api.get('/faults', { params }).then(unwrap),
  faultStats: () => api.get('/faults/stats').then(unwrap),
  alerts: (params) => api.get('/alerts', { params }).then(unwrap),
  alertStats: () => api.get('/alerts/stats').then(unwrap),
  resolveAlert: (id) => api.patch(`/alerts/${id}/resolve`).then(unwrap),
  maintenance: (params) => api.get('/maintenance', { params }).then(unwrap),
  maintenanceSummary: () => api.get('/maintenance/summary').then(unwrap),
  analytics: (params) => api.get('/analytics', { params }).then(unwrap),
  exportCsv: (params) => api.get('/analytics/export', { params, responseType: 'blob' }).then((r) => r.data),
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
