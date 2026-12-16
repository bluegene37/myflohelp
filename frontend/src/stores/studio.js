// Gene - Dec, 16, 2026: Shared Studio analytics store to avoid duplicate requests across layout and dashboard
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { apiRequest } from '@/services/api'

export const useStudioStore = defineStore('studio', () => {
  const analytics = ref({})
  // Gene - Dec, 16, 2026: Track selected trend window and fetch matching chart series
  const analyticsDays = ref(14)
  const loading = ref(false)
  let inFlight = null
  let pendingDays = null

  const triageCount = computed(() => analytics.value.status_counts?.triage || 0)

  // async function loadAnalytics(force = false) {
  //   if (inFlight && !force) return inFlight
  //   loading.value = true
  //   inFlight = (async () => {
  //     try {
  //       analytics.value = await apiRequest('/api/v1/studio/analytics')
  //     } catch {
  //       // Keep existing snapshot on transient errors
  //     } finally {
  //       loading.value = false
  //       inFlight = null
  //     }
  //     return analytics.value
  //   })()
  //   return inFlight
  // }
  async function loadAnalytics(force = false, days = null) {
    const targetDays = days ?? analyticsDays.value
    const windowChanged = days !== null && targetDays !== analyticsDays.value
    if (windowChanged) {
      analyticsDays.value = targetDays
    }
    if (inFlight && !force && !windowChanged && pendingDays === targetDays) {
      return inFlight
    }
    loading.value = true
    pendingDays = targetDays
    inFlight = (async () => {
      try {
        analytics.value = await apiRequest(`/api/v1/studio/analytics?days=${targetDays}`)
      } catch {
        // Keep existing snapshot on transient errors
      } finally {
        loading.value = false
        inFlight = null
      }
      return analytics.value
    })()
    return inFlight
  }

  return { analytics, analyticsDays, loading, triageCount, loadAnalytics }
})
