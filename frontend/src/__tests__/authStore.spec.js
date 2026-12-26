// Gene - Dec 26, 2026: Unit tests for auth store resilient logout and MiniSearch index refresh on login
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { useAuthStore } from '@/stores/auth'
import { useSearchStore } from '@/stores/search'
import { apiRequest } from '@/services/api'

vi.mock('@/services/api', () => ({
  apiRequest: vi.fn(),
  setUnauthorizedHandler: vi.fn()
}))

describe('stores/auth', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    setActivePinia(createPinia())
  })

  it('clears user state even when logout API fails', async () => {
    const auth = useAuthStore()
    auth.user = { id: 1, email: 'staff@example.com', role: 'admin' }
    apiRequest.mockRejectedValueOnce(new Error('Network offline'))

    await expect(auth.logout()).resolves.toBeUndefined()
    expect(auth.user).toBeNull()
    expect(auth.isAuthenticated).toBe(false)
  })

  it('refreshes loaded MiniSearch index on login so restricted audiences become searchable', async () => {
    const auth = useAuthStore()
    const search = useSearchStore()
    search.indexLoaded = true
    const reloadSpy = vi.spyOn(search, 'loadSearchIndex').mockResolvedValue()

    apiRequest.mockResolvedValueOnce({
      user: { id: 2, email: 'dev@example.com', role: 'developer', audiences: ['public', 'internal', 'developer'] }
    })

    await auth.login('dev@example.com', 'secret')
    expect(auth.isAuthenticated).toBe(true)
    expect(reloadSpy).toHaveBeenCalledWith(true)
  })
})
