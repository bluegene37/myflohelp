// Gene - Dec 12, 2026: Pinia store for UI theme, notifications, and sidebar toggles
import { defineStore } from 'pinia'
import { ref } from 'vue'

export const useUiStore = defineStore('ui', () => {
  const dark = ref(localStorage.getItem('myflo_help_theme') === 'dark')
  const toasts = ref([])
  const mobileSidebarOpen = ref(false)
  // Gene - Dec, 16, 2026: Persist left category sidebar collapse state for wider reading
  const sidebarCollapsed = ref(localStorage.getItem('myflo_help_sidebar_collapsed') === '1')

  function applyTheme() {
    document.documentElement.classList.toggle('dark', dark.value)
  }

  function toggleDark() {
    dark.value = !dark.value
    localStorage.setItem('myflo_help_theme', dark.value ? 'dark' : 'light')
    applyTheme()
  }

  function toggleSidebarCollapsed() {
    sidebarCollapsed.value = !sidebarCollapsed.value
    localStorage.setItem('myflo_help_sidebar_collapsed', sidebarCollapsed.value ? '1' : '0')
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

  applyTheme()

  return { dark, toasts, mobileSidebarOpen, sidebarCollapsed, toggleDark, toggleSidebarCollapsed, notify, dismissToast }
})
