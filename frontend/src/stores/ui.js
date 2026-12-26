// Gene - Dec 12, 2026: Pinia store for UI theme, notifications, and sidebar toggles
import { defineStore } from 'pinia'
import { ref } from 'vue'

// Gene - Dec 26, 2026: Safe localStorage wrappers for restricted iframes and privacy modes
function safeReadStorage(key) {
  try {
    return typeof localStorage !== 'undefined' ? localStorage.getItem(key) : null
  } catch {
    return null
  }
}

function safeWriteStorage(key, value) {
  try {
    if (typeof localStorage !== 'undefined') {
      localStorage.setItem(key, value)
    }
  } catch {
    // Ignore storage quota or iframe restrictions
  }
}

export const useUiStore = defineStore('ui', () => {
  const dark = ref(safeReadStorage('myflo_help_theme') === 'dark')
  const toasts = ref([])
  const mobileSidebarOpen = ref(false)
  // Gene - Dec, 16, 2026: Persist left category sidebar collapse state for wider reading
  const sidebarCollapsed = ref(safeReadStorage('myflo_help_sidebar_collapsed') === '1')
  // Gene - Dec 26, 2026: Unified in-app confirmation modal state replacing native window.confirm()
  const confirmState = ref(null)
  let confirmResolver = null

  function applyTheme() {
    if (typeof document !== 'undefined') {
      document.documentElement.classList.toggle('dark', dark.value)
    }
  }

  function toggleDark() {
    dark.value = !dark.value
    safeWriteStorage('myflo_help_theme', dark.value ? 'dark' : 'light')
    applyTheme()
  }

  function toggleSidebarCollapsed() {
    sidebarCollapsed.value = !sidebarCollapsed.value
    safeWriteStorage('myflo_help_sidebar_collapsed', sidebarCollapsed.value ? '1' : '0')
  }

  // function notify(message, type = 'success', timeoutMs = 3800) {
  //   const id = Date.now() + Math.random()
  //   toasts.value.push({ id, message, type })
  //   setTimeout(() => {
  //     toasts.value = toasts.value.filter((t) => t.id !== id)
  //   }, timeoutMs)
  // }
  // Gene - Dec, 25, 2026: support manual toast dismissal and warning/info toast types
  const toastTimers = new Map()

  function dismissToast(id) {
    const timer = toastTimers.get(id)
    if (timer) {
      clearTimeout(timer)
      toastTimers.delete(id)
    }
    toasts.value = toasts.value.filter((t) => t.id !== id)
  }

  function notify(message, type = 'success', timeoutMs = 3800) {
    const id = Date.now() + Math.random()
    toasts.value.push({ id, message, type })
    if (timeoutMs > 0) {
      const timer = setTimeout(() => {
        toastTimers.delete(id)
        toasts.value = toasts.value.filter((t) => t.id !== id)
      }, timeoutMs)
      toastTimers.set(id, timer)
    }
    return id
  }

  // Gene - Dec 26, 2026: Promise-based branded confirmation dialog helper
  function confirm(options = {}) {
    const cfg = typeof options === 'string' ? { message: options } : options
    if (confirmResolver) {
      confirmResolver(false)
      confirmResolver = null
    }
    confirmState.value = {
      title: cfg.title || 'Please Confirm',
      message: cfg.message || 'Are you sure you want to proceed?',
      confirmLabel: cfg.confirmLabel || 'Confirm',
      cancelLabel: cfg.cancelLabel || 'Cancel',
      tone: cfg.tone || 'danger'
    }
    return new Promise((resolve) => {
      confirmResolver = resolve
    })
  }

  function resolveConfirm(accepted) {
    const resolver = confirmResolver
    confirmResolver = null
    confirmState.value = null
    if (resolver) resolver(Boolean(accepted))
  }

  applyTheme()

  return {
    dark,
    toasts,
    mobileSidebarOpen,
    sidebarCollapsed,
    confirmState,
    toggleDark,
    toggleSidebarCollapsed,
    notify,
    dismissToast,
    confirm,
    resolveConfirm
  }
})
