// Gene - Dec 26, 2026: Pinia store for Studio background jobs polling, drawer visibility, and cancellation
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { apiRequest } from '@/services/api'

export const useJobsStore = defineStore('jobs', () => {
  const jobs = ref([])
  const loading = ref(false)
  const drawerOpen = ref(false)
  const cancellingIds = ref(new Set())
  let pollTimer = null

  const activeJobs = computed(() =>
    jobs.value.filter((j) => j.status === 'queued' || j.status === 'running')
  )
  const activeCount = computed(() => activeJobs.value.length)
  const hasActive = computed(() => activeCount.value > 0)

  function stopPolling() {
    if (pollTimer) {
      clearInterval(pollTimer)
      pollTimer = null
    }
  }

  function ensurePolling() {
    if (pollTimer) return
    pollTimer = setInterval(() => {
      loadJobs({ silent: true })
    }, 2000)
  }

  async function loadJobs(options = {}) {
    const { silent = false } = options
    if (!silent) loading.value = true
    try {
      const res = await apiRequest('/api/v1/jobs?limit=30', { timeoutMs: 10000 })
      jobs.value = res.items || []
      if (hasActive.value) {
        ensurePolling()
      } else {
        stopPolling()
      }
      return jobs.value
    } catch {
      if (!hasActive.value) stopPolling()
      return jobs.value
    } finally {
      if (!silent) loading.value = false
    }
  }

  async function trackJob(jobOrId) {
    if (jobOrId && typeof jobOrId === 'object' && jobOrId.id) {
      const idx = jobs.value.findIndex((j) => j.id === jobOrId.id)
      if (idx >= 0) {
        jobs.value[idx] = jobOrId
      } else {
        jobs.value = [jobOrId, ...jobs.value].slice(0, 30)
      }
    }
    ensurePolling()
    await loadJobs({ silent: true })
  }

  async function cancelJob(jobId) {
    if (!jobId) return null
    cancellingIds.value = new Set([...cancellingIds.value, jobId])
    try {
      const updated = await apiRequest(`/api/v1/jobs/${encodeURIComponent(String(jobId))}/cancel`, {
        method: 'POST'
      })
      const idx = jobs.value.findIndex((j) => j.id === jobId)
      if (idx >= 0 && updated) {
        jobs.value[idx] = updated
      }
      await loadJobs({ silent: true })
      return updated
    } finally {
      const next = new Set(cancellingIds.value)
      next.delete(jobId)
      cancellingIds.value = next
    }
  }

  function openDrawer() {
    drawerOpen.value = true
    loadJobs()
  }

  function closeDrawer() {
    drawerOpen.value = false
  }

  function reset() {
    stopPolling()
    jobs.value = []
    drawerOpen.value = false
  }

  return {
    jobs,
    loading,
    drawerOpen,
    cancellingIds,
    activeJobs,
    activeCount,
    hasActive,
    loadJobs,
    trackJob,
    cancelJob,
    openDrawer,
    closeDrawer,
    stopPolling,
    reset
  }
})
