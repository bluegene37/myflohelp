// Gene - Dec 12, 2026: Lightweight fetch API client with cookie credentials and JSON error handling
export async function apiRequest(path, options = {}) {
  const { method = 'GET', body, headers = {}, isFormData = false } = options
  const cfg = {
    method,
    credentials: 'include',
    headers: { ...headers }
  }
  if (body !== undefined) {
    if (isFormData) {
      cfg.body = body
    } else {
      cfg.headers['Content-Type'] = 'application/json'
      cfg.body = JSON.stringify(body)
    }
  }

  const resp = await fetch(path, cfg)
  const contentType = resp.headers.get('content-type') || ''
  const data = contentType.includes('application/json') ? await resp.json() : await resp.text()
  if (!resp.ok) {
    const message = (data && typeof data === 'object' && data.detail) ? data.detail : `Request failed (${resp.status})`
    const err = new Error(message)
    err.status = resp.status
    err.data = data
    throw err
  }
  return data
}
