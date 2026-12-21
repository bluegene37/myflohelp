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

// Gene - Dec 21, 2026: XHR upload helper reporting live byte progress and server processing phase
export function apiUpload(path, formData, options = {}) {
  const { method = 'POST', headers = {}, timeoutMs = 600000, onProgress } = options
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    xhr.open(method, path, true)
    xhr.withCredentials = true
    xhr.timeout = timeoutMs
    for (const [k, v] of Object.entries(headers)) {
      if (v !== undefined && v !== null) {
        xhr.setRequestHeader(k, String(v))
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
      let message = `Request failed (${xhr.status})`
      if (data && typeof data === 'object' && data.detail) {
        message = data.detail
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
