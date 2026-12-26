// Gene - Dec 12, 2026: Lightweight fetch API client with cookie credentials and JSON error handling
// Gene - Dec 12, 2026: Lightweight fetch API client with cookie credentials and JSON error handling
// Gene - Dec, 16, 2026: Add request timeout and clean network/proxy error messages
// Gene - Dec, 25, 2026: format FastAPI string or Pydantic 422 array details into plain error text
function formatApiErrorDetail(detail, fallback) {
  if (typeof detail === 'string' && detail.trim()) {
    return detail
  }
  if (Array.isArray(detail) && detail.length > 0) {
    const parts = detail
      .map((item) => {
        if (typeof item === 'string') return item
        if (item && typeof item === 'object') {
          const msg = item.msg || item.message || ''
          const loc = Array.isArray(item.loc)
            ? item.loc.filter((part) => part !== 'body').join('.')
            : ''
          return loc && msg ? `${loc}: ${msg}` : msg || JSON.stringify(item)
        }
        return String(item)
      })
      .filter(Boolean)
    if (parts.length > 0) {
      return parts.join('; ')
    }
  }
  return fallback
}

// Gene - Dec, 25, 2026: read double-submit CSRF cookie and attach X-CSRF-Token on mutating calls
const CSRF_COOKIE_NAME = 'myflo_help_csrf'
const MUTATING_METHODS = new Set(['POST', 'PUT', 'PATCH', 'DELETE'])

// Gene - Dec 26, 2026: Optional 401 unauthorized listener so expired staff sessions clear cleanly
let unauthorizedHandler = null
export function setUnauthorizedHandler(fn) {
  unauthorizedHandler = typeof fn === 'function' ? fn : null
}

export function getCsrfToken() {
  if (typeof document === 'undefined' || !document.cookie) return ''
  const parts = document.cookie.split(';')
  for (const part of parts) {
    const idx = part.indexOf('=')
    if (idx === -1) continue
    const key = part.slice(0, idx).trim()
    if (key === CSRF_COOKIE_NAME) {
      try {
        return decodeURIComponent(part.slice(idx + 1).trim())
      } catch {
        return part.slice(idx + 1).trim()
      }
    }
  }
  return ''
}

function hasHeaderCaseInsensitive(headersObj, targetLower) {
  return Object.keys(headersObj || {}).some((k) => k.toLowerCase() === targetLower)
}

export async function apiRequest(path, options = {}) {
  const { method = 'GET', body, headers = {}, isFormData = false, timeoutMs = 15000 } = options
  const controller = new AbortController()
  const timer = timeoutMs > 0 ? setTimeout(() => controller.abort(), timeoutMs) : null
  const mergedHeaders = { ...headers }
  const upperMethod = String(method || 'GET').toUpperCase()
  if (MUTATING_METHODS.has(upperMethod) && !hasHeaderCaseInsensitive(mergedHeaders, 'x-csrf-token')) {
    const csrf = getCsrfToken()
    if (csrf) {
      mergedHeaders['X-CSRF-Token'] = csrf
    }
  }
  // const cfg = {
  //   method,
  //   credentials: 'include',
  //   headers: { ...headers },
  //   signal: controller.signal
  // }
  const cfg = {
    method: upperMethod,
    credentials: 'include',
    headers: mergedHeaders,
    signal: controller.signal
  }
  if (body !== undefined) {
    if (isFormData) {
      cfg.body = body
    } else {
      cfg.headers['Content-Type'] = 'application/json'
      cfg.body = JSON.stringify(body)
    }
  }

  let resp
  try {
    resp = await fetch(path, cfg)
  } catch (err) {
    if (err && err.name === 'AbortError') {
      const timeoutErr = new Error('Request timed out. Check that the Help Center backend is running.')
      timeoutErr.status = 408
      throw timeoutErr
    }
    const netErr = new Error('Cannot reach the Help Center server. Check your connection or service status.')
    netErr.status = 0
    throw netErr
  } finally {
    if (timer) clearTimeout(timer)
  }

  const contentType = resp.headers.get('content-type') || ''
  let data = null
  if (contentType.includes('application/json')) {
    data = await resp.json().catch(() => null)
  } else {
    data = await resp.text()
  }
  if (!resp.ok) {
    // Gene - Dec 26, 2026: Auto-backfill CSRF cookie once via /api/v1/auth/me when a mutating call hits 403 CSRF mismatch
    const detailStr = typeof data?.detail === 'string' ? data.detail : ''
    if (
      resp.status === 403 &&
      !options._csrfRetried &&
      MUTATING_METHODS.has(upperMethod) &&
      detailStr.toLowerCase().includes('csrf')
    ) {
      try {
        await fetch('/api/v1/auth/me', { method: 'GET', credentials: 'include' })
        if (getCsrfToken()) {
          return await apiRequest(path, { ...options, _csrfRetried: true })
        }
      } catch {
        // Fall through to surface original 403 error
      }
    }
    if (resp.status === 401 && unauthorizedHandler && !String(path || '').startsWith('/api/v1/auth/')) {
      try {
        unauthorizedHandler(path)
      } catch {
        // Ignore handler errors
      }
    }
    // Gene - Dec, 16, 2026: Keep proxy/gateway HTML pages from showing raw HTML in alerts
    // const message = (data && typeof data === 'object' && data.detail) ? data.detail : `Request failed (${resp.status})`
    // let message = `Request failed (${resp.status})`
    // if (data && typeof data === 'object' && data.detail) {
    //   message = data.detail
    // } else if (resp.status >= 502 && resp.status <= 504) {
    //   message = `Server unavailable (${resp.status}). The backend service may be restarting.`
    // }
    // Gene - Dec, 25, 2026: convert Pydantic 422 array details instead of passing raw arrays to Error()
    let message = `Request failed (${resp.status})`
    if (data && typeof data === 'object' && data.detail) {
      message = formatApiErrorDetail(data.detail, message)
    } else if (resp.status >= 502 && resp.status <= 504) {
      message = `Server unavailable (${resp.status}). The backend service may be restarting.`
    }
    const err = new Error(message)
    err.status = resp.status
    err.data = data
    throw err
  }
  return data
}

// Gene - Dec 21, 2026: XHR upload helper reporting live byte progress and server processing phase
export function apiUpload(path, formData, options = {}) {
  const { method = 'POST', headers = {}, timeoutMs = 600000, onProgress } = options
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    const upperMethod = String(method || 'POST').toUpperCase()
    xhr.open(upperMethod, path, true)
    xhr.withCredentials = true
    xhr.timeout = timeoutMs
    for (const [k, v] of Object.entries(headers)) {
      if (v !== undefined && v !== null) {
        xhr.setRequestHeader(k, String(v))
      }
    }
    // Gene - Dec, 25, 2026: send X-CSRF-Token on mutating XHR uploads too
    if (MUTATING_METHODS.has(upperMethod) && !hasHeaderCaseInsensitive(headers, 'x-csrf-token')) {
      const csrf = getCsrfToken()
      if (csrf) {
        xhr.setRequestHeader('X-CSRF-Token', csrf)
      }
    }

    let lastTotal = 0
    if (xhr.upload && typeof onProgress === 'function') {
      xhr.upload.onprogress = (e) => {
        const total = e.lengthComputable && e.total > 0 ? e.total : lastTotal
        if (total > 0) lastTotal = total
        const percent = total > 0 ? Math.min(99, Math.round((e.loaded / total) * 100)) : 0
        onProgress({ loaded: e.loaded, total, percent, phase: 'uploading' })
      }
      xhr.upload.onload = () => {
        onProgress({ loaded: lastTotal, total: lastTotal, percent: 100, phase: 'processing' })
      }
    }

    xhr.ontimeout = () => {
      const timeoutErr = new Error('Upload timed out. Check that the Help Center backend is running.')
      timeoutErr.status = 408
      reject(timeoutErr)
    }

    xhr.onerror = () => {
      const netErr = new Error('Cannot reach the Help Center server. Check your connection or service status.')
      netErr.status = 0
      reject(netErr)
    }

    xhr.onload = () => {
      const contentType = xhr.getResponseHeader('content-type') || ''
      let data = null
      if (contentType.includes('application/json')) {
        try {
          data = JSON.parse(xhr.responseText || 'null')
        } catch {
          data = null
        }
      } else {
        data = xhr.responseText
      }
      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(data)
        return
      }
      // let message = `Request failed (${xhr.status})`
      // if (data && typeof data === 'object' && data.detail) {
      //   message = data.detail
      // } else if (xhr.status === 413) {
      // Gene - Dec, 25, 2026: format Pydantic 422 array details on upload failures too
      let message = `Request failed (${xhr.status})`
      if (data && typeof data === 'object' && data.detail) {
        message = formatApiErrorDetail(data.detail, message)
      } else if (xhr.status === 413) {
        message = 'File exceeds the server upload size limit.'
      } else if (xhr.status >= 502 && xhr.status <= 504) {
        message = `Server unavailable (${xhr.status}). The backend service may be restarting.`
      }
      const err = new Error(message)
      err.status = xhr.status
      err.data = data
      reject(err)
    }

    xhr.send(formData)
  })
}

// Gene - Dec, 25, 2026: poll a backend background job until it finishes or fails
export async function pollJob(jobId, options = {}) {
  const { intervalMs = 1200, timeoutMs = 600000, onProgress, signal } = options
  const startedAt = Date.now()
  while (true) {
    if (signal?.aborted) {
      const abortErr = new Error('Polling cancelled.')
      abortErr.name = 'AbortError'
      throw abortErr
    }
    const job = await apiRequest(`/api/v1/jobs/${encodeURIComponent(String(jobId))}`)
    if (typeof onProgress === 'function') {
      onProgress(job)
    }
    if (job.status === 'succeeded') {
      return job
    }
    if (job.status === 'failed') {
      const err = new Error(job.error_text || job.message || 'Background job failed.')
      err.job = job
      throw err
    }
    if (timeoutMs > 0 && Date.now() - startedAt >= timeoutMs) {
      const timeoutErr = new Error('Background job timed out while waiting for completion.')
      timeoutErr.status = 408
      throw timeoutErr
    }
    // Gene - Dec 26, 2026: Remove abort listener when sleep finishes so long-polling jobs do not leak listeners
    await new Promise((resolve, reject) => {
      let onAbort = null
      const timer = setTimeout(() => {
        if (signal && onAbort) {
          signal.removeEventListener('abort', onAbort)
        }
        resolve()
      }, intervalMs)
      if (signal) {
        onAbort = () => {
          clearTimeout(timer)
          const abortErr = new Error('Polling cancelled.')
          abortErr.name = 'AbortError'
          reject(abortErr)
        }
        signal.addEventListener('abort', onAbort, { once: true })
      }
    })
  }
}
