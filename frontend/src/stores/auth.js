// Gene - Dec 12, 2026: Pinia auth store managing staff session and RBAC role helpers
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { apiRequest, setUnauthorizedHandler } from '@/services/api'
import { useSearchStore } from '@/stores/search'

export const useAuthStore = defineStore('auth', () => {
  const user = ref(null)
  const initialized = ref(false)

  const isAuthenticated = computed(() => !!user.value)
  // Gene - Dec, 16, 2026: Derive Super Admin, menus, and permissions from user's access level
  const isSuperAdmin = computed(() => Boolean(user.value?.is_super_admin))
  const accessLevelName = computed(() => user.value?.access_level_name || user.value?.role || '')

  function hasMenu(key) {
    if (!user.value) return false
    if (isSuperAdmin.value) return true
    if (user.value.menus && typeof user.value.menus === 'object') {
      return Boolean(user.value.menus[key])
    }
    // Gene - Dec 22, 2026: Restrict release_notes fallback to admin and developer roles
    // if (key === 'release_notes') {
    //   return user.value.role === 'admin' || user.value.role === 'developer'
    // }
    // return user.value.role === 'admin'
    //   ? key !== 'access_levels'
    //   : !['settings', 'access_levels', 'email_templates', 'audit_logs', 'schema_map', 'release_notes'].includes(key)
    // Gene - Dec, 23, 2026: Restrict dev_playbook fallback to admin and developer roles
    // Gene - Dec 29, 2026: Restrict api_catalog fallback to admin and developer roles
    if (key === 'release_notes' || key === 'dev_playbook' || key === 'api_catalog') {
      return user.value.role === 'admin' || user.value.role === 'developer'
    }
    return user.value.role === 'admin'
      ? key !== 'access_levels'
      : !['settings', 'access_levels', 'email_templates', 'audit_logs', 'schema_map', 'dev_playbook', 'api_catalog', 'release_notes'].includes(key)
  }

  function hasPermission(key) {
    if (!user.value) return false
    if (isSuperAdmin.value) return true
    if (user.value.permissions && typeof user.value.permissions === 'object') {
      return Boolean(user.value.permissions[key])
    }
    return false
  }

  function hasAudience(aud) {
    if (!user.value) return aud === 'public'
    if (isSuperAdmin.value) return true
    if (Array.isArray(user.value.audiences)) {
      return user.value.audiences.includes(aud)
    }
    return aud === 'public'
  }

  const firstAllowedStudioRoute = computed(() => {
    const candidates = [
      ['dashboard', '/studio'],
      ['articles', '/studio/articles'],
      // Gene - Dec, 17, 2026: Allow Workflows as fallback landing route
      ['workflows', '/studio/workflows'],
      // Gene - Dec 19, 2026: Allow Database Map as fallback landing route
      ['schema_map', '/studio/schema-map'],
      // Gene - Dec, 23, 2026: Allow Dev Playbook as fallback landing route
      ['dev_playbook', '/studio/dev-playbook'],
      // Gene - Dec 29, 2026: Allow API Reference as fallback landing route
      ['api_catalog', '/studio/api-catalog'],
      // Gene - Dec 26, 2026: Allow Broker Monitor as fallback landing route
      ['broker_monitor', '/studio/broker-monitor'],
      ['triage', '/studio/triage'],
      ['import', '/studio/import'],
      ['templates', '/studio/templates'],
      ['media', '/studio/media'],
      ['categories', '/studio/categories'],
      ['email_templates', '/studio/email-templates'],
      ['audit_logs', '/studio/audit-logs'],
      // Gene - Dec 22, 2026: Allow Release Notes as fallback landing route
      ['release_notes', '/studio/release-notes'],
      ['settings', '/studio/settings'],
      ['access_levels', '/studio/access']
    ]
    const match = candidates.find(([k]) => hasMenu(k))
    return match ? match[1] : '/'
  })

  // const isAdmin = computed(() => user.value?.role === 'admin')
  // const canEdit = computed(() => ['admin', 'editor', 'developer', 'support'].includes(user.value?.role))
  const isAdmin = computed(
    () => isSuperAdmin.value || user.value?.role === 'admin' || hasMenu('settings') || hasPermission('settings.manage')
  )
  const canEdit = computed(() => hasPermission('articles.create_edit'))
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
    // Gene - Dec 26, 2026: Refresh MiniSearch index after login so newly authorized internal/developer guides appear
    try {
      const searchStore = useSearchStore()
      if (searchStore.indexLoaded) {
        searchStore.loadSearchIndex(true)
      }
    } catch {
      // Ignore if search store is unavailable
    }
    return res.user
  }

  async function logout() {
    // Gene - Dec 26, 2026: Always clear local user state and purge restricted MiniSearch entries even if logout request fails
    try {
      await apiRequest('/api/v1/auth/logout', { method: 'POST' })
    } catch {
      // Proceed with local session teardown on 401/403/502
    } finally {
      user.value = null
      try {
        useSearchStore().loadSearchIndex(true)
      } catch {
        // Ignore if search store is unavailable
      }
    }
  }

  setUnauthorizedHandler(() => {
    if (user.value) {
      user.value = null
    }
  })

  return {
    user,
    initialized,
    isAuthenticated,
    isSuperAdmin,
    accessLevelName,
    isAdmin,
    canEdit,
    firstAllowedStudioRoute,
    hasMenu,
    hasPermission,
    hasAudience,
    fetchMe,
    login,
    logout
  }
})
