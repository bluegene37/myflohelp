// Gene - Dec, 25, 2026: Unit tests for router dynamic-chunk error detection and reload loop guard
import { beforeEach, describe, expect, it } from 'vitest'
import { isChunkLoadError, recoverFromChunkError } from '@/router'

describe('router chunk error recovery', () => {
  beforeEach(() => {
    window.sessionStorage.clear()
  })

  it('detects dynamic import and CSS chunk errors accurately', () => {
    expect(isChunkLoadError(new Error('Failed to fetch dynamically imported module: /assets/Foo.js'))).toBe(true)
    expect(isChunkLoadError(new Error('Loading CSS chunk 42 failed'))).toBe(true)
    expect(isChunkLoadError(new Error('Network timeout on /api/v1/articles'))).toBe(false)
  })

  it('ignores non-chunk errors and blocks rapid reload loops inside the cooldown window', () => {
    expect(recoverFromChunkError(new Error('Regular error'))).toBe(false)

    // Pre-seed a recent reload timestamp to verify cooldown prevents infinite reload loops
    window.sessionStorage.setItem('myflo_chunk_reload_at', String(Date.now()))
    const blocked = recoverFromChunkError(new Error('Failed to fetch dynamically imported module: /assets/A.js'))
    expect(blocked).toBe(false)
  })
})
