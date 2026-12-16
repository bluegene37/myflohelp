// Gene - Dec 12, 2026: Lightweight fetch API client with cookie credentials and JSON error handling
// Gene - Dec 12, 2026: Lightweight fetch API client with cookie credentials and JSON error handling
// Gene - Dec, 16, 2026: Add request timeout and clean network/proxy error messages
export async function apiRequest(path, options = {}) {
  const { method = 'GET', body, headers = {}, isFormData = false, timeoutMs = 15000 } = options
  const controller = new AbortController()
  const timer = timeoutMs > 0 ? setTimeout(() => controller.abort(), timeoutMs) : null
  const cfg = {
    method,
    credentials: 'include',
    headers: { ...headers },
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
    // Gene - Dec, 16, 2026: Keep proxy/gateway HTML pages from showing raw HTML in alerts
    // const message = (data && typeof data === 'object' && data.detail) ? data.detail : `Request failed (${resp.status})`
    let message = `Request failed (${resp.status})`
    if (data && typeof data === 'object' && data.detail) {
      message = data.detail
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
