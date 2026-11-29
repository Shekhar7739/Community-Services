/**
 * Single source of truth for the deployed API and WebSocket origins.
 *
 * Vite replaces `import.meta.env.*` at build time, so these values are baked
 * into the production bundle. Set VITE_API_URL / VITE_WS_URL in Vercel and
 * redeploy after changing them.
 */

const DEV_PROXY_API = ''
const PRODUCTION_FALLBACK_API = 'https://community-services-ohos.onrender.com'

const trimTrailingSlashes = (value) => String(value).replace(/\/+$/, '')

const normalizeHttpBase = (value) => {
  if (!value) return ''
  // Strip a trailing /api so calls cannot become /api/api when an operator
  // includes the prefix in the environment variable by mistake.
  return trimTrailingSlashes(String(value).trim()).replace(/\/api\/?$/i, '')
}

const httpToWs = (value) => value
  .replace(/^http:\/\//i, 'ws://')
  .replace(/^https:\/\//i, 'wss://')

const normalizeWsBase = (explicit, apiBase) => {
  let base = explicit ? trimTrailingSlashes(String(explicit).trim()) : apiBase
  base = base.replace(/\/ws\/?$/i, '')

  // In local development with no overrides, Vite proxies /api and /ws. The
  // dev proxy only listens on port 8000, so point WS there explicitly.
  if (!base) {
    const hostname = typeof window !== 'undefined' && window.location.hostname
      ? window.location.hostname
      : 'localhost'
    return `${window.location.protocol === 'https:' ? 'wss' : 'ws'}://${hostname}:8000`
  }

  base = httpToWs(base)

  // A page served over HTTPS must never open a plain ws:// connection.
  if (typeof window !== 'undefined' && window.location.protocol === 'https:') {
    base = base.replace(/^ws:\/\//i, 'wss://')
  }
  return trimTrailingSlashes(base)
}

export const API_BASE_URL = normalizeHttpBase(
  import.meta.env.VITE_API_URL || (import.meta.env.DEV ? DEV_PROXY_API : PRODUCTION_FALLBACK_API),
)

export const WS_BASE_URL = normalizeWsBase(import.meta.env.VITE_WS_URL, API_BASE_URL)

export const API_PREFIX = '/api'
