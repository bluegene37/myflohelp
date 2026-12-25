// Gene - Dec, 25, 2026: Unit tests for apiRequest, CSRF header injection, error formatting, and pollJob
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { apiRequest, getCsrfToken, pollJob } from '@/services/api'

describe('services/api', () => {
  beforeEach(() => {
    document.cookie = 'myflo_help_csrf=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/'
  })

  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('reads myflo_help_csrf cookie value cleanly', () => {
    expect(getCsrfToken()).toBe('')
    document.cookie = 'other=123; path=/'
    document.cookie = 'myflo_help_csrf=abc%2B123_xyz; path=/'
    expect(getCsrfToken()).toBe('abc+123_xyz')
  })

  it('attaches X-CSRF-Token on mutating requests and omits it on GET', async () => {
    document.cookie = 'myflo_help_csrf=tok-secret-42; path=/'
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      headers: new Headers({ 'content-type': 'application/json' }),
      json: async () => ({ ok: true })
    })
    vi.stubGlobal('fetch', fetchMock)

    await apiRequest('/api/v1/categories')
    const getHeaders = fetchMock.mock.calls[0][1].headers
    expect(getHeaders['X-CSRF-Token']).toBeUndefined()

    await apiRequest('/api/v1/categories', { method: 'POST', body: { name: 'Test' } })
    const postHeaders = fetchMock.mock.calls[1][1].headers
    expect(postHeaders['X-CSRF-Token']).toBe('tok-secret-42')
  })

  it('formats Pydantic 422 array errors and 502 proxy errors into readable text', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce({
        ok: false,
        status: 422,
        headers: new Headers({ 'content-type': 'application/json' }),
        json: async () => ({
          detail: [{ loc: ['body', 'email'], msg: 'value is not a valid email address' }]
        })
      })
      .mockResolvedValueOnce({
        ok: false,
        status: 502,
        headers: new Headers({ 'content-type': 'text/html' }),
        text: async () => '<html><body>502 Bad Gateway</body></html>'
      })
    vi.stubGlobal('fetch', fetchMock)

    await expect(apiRequest('/api/v1/users', { method: 'POST', body: {} })).rejects.toThrow(
      'email: value is not a valid email address'
    )
    await expect(apiRequest('/api/v1/categories')).rejects.toThrow('Server unavailable (502)')
  })

  it('polls background jobs until succeeded or failed', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce({
        ok: true,
        status: 200,
        headers: new Headers({ 'content-type': 'application/json' }),
        json: async () => ({ id: 'job1', status: 'running', progress_pct: 45, stage: 'parsing' })
      })
      .mockResolvedValueOnce({
        ok: true,
        status: 200,
        headers: new Headers({ 'content-type': 'application/json' }),
        json: async () => ({ id: 'job1', status: 'succeeded', progress_pct: 100, result: { processed_files: 3 } })
      })
    vi.stubGlobal('fetch', fetchMock)

    const seen = []
    const done = await pollJob('job1', { intervalMs: 1, onProgress: (j) => seen.push(j.status) })
    expect(seen).toEqual(['running', 'succeeded'])
    expect(done.result.processed_files).toBe(3)

    const failFetch = vi.fn().mockResolvedValueOnce({
      ok: true,
      status: 200,
      headers: new Headers({ 'content-type': 'application/json' }),
      json: async () => ({ id: 'job2', status: 'failed', error_text: 'Scanner exited 1' })
    })
    vi.stubGlobal('fetch', failFetch)
    await expect(pollJob('job2', { intervalMs: 1 })).rejects.toThrow('Scanner exited 1')
  })
})
