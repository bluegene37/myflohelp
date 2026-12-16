// Gene - Dec 12, 2026: Pinia auth store managing staff session and RBAC role helpers
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { apiRequest } from '@/services/api'

export const useAuthStore = defineStore('auth', () => {
  const user = ref(null)
  const initialized = ref(false)

  const isAuthenticated = computed(() => !!user.value)
  const isAdmin = computed(() => user.value?.role === 'admin')
  const canEdit = computed(() => ['admin', 'editor', 'developer', 'support'].includes(user.value?.role))
  // Gene - Dec, 16, 2026: Deduplicate concurrent fetchMe calls on page boot
  let inFlightMe = null

  async function fetchMe(force = false) {
    if (inFlightMe && !force) return inFlightMe
    inFlightMe = (async () => {
      try {
        const res = await apiRequest('/api/v1/auth/me', { timeoutMs: 8000 })
        user.value = res.authenticated ? res.user : null
      } catch {
        user.value = null
      } finally {
        initialized.value = true
        inFlightMe = null
      }
    })()
    return inFlightMe
  }

  async function login(email, password) {
    const res = await apiRequest('/api/v1/auth/login', {
      method: 'POST',
      body: { email, password }
    })
    user.value = res.user
    initialized.value = true
    return res.user
  }

  async function logout() {
    await apiRequest('/api/v1/auth/logout', { method: 'POST' })
    user.value = null
  }

  return { user, initialized, isAuthenticated, isAdmin, canEdit, fetchMe, login, logout }
})
