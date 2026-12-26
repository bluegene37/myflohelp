// Gene - Dec 27, 2026: Shared Pinia store for Broker Monitor alert rules, live evaluation, browser sound/desktop notifications, and cause drawer
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { apiRequest } from '@/services/api'
import {
  cloneRulesPayload,
  DEFAULT_BROKER_ALERT_RULES,
  evaluateBrokerRules
} from '@/utils/brokerAlertRules'
import {
  getDesktopNotificationSupport,
  playBrokerAlertSound,
  requestDesktopNotificationPermission,
  showBrokerDesktopNotification
} from '@/utils/brokerNotifications'

const SOUND_STORAGE_KEY = 'myflo_broker_alert_sound_enabled'
const DESKTOP_STORAGE_KEY = 'myflo_broker_alert_desktop_enabled'
const DEFAULT_COOLDOWN_MIN = 5
const BACKGROUND_POLL_MS = 30000

function safeReadBool(key, fallback) {
  try {
    if (typeof localStorage === 'undefined') return fallback
    const raw = localStorage.getItem(key)
    if (raw === null) return fallback
    return raw === '1' || raw === 'true'
  } catch {
    return fallback
  }
}

function safeWriteBool(key, val) {
  try {
    if (typeof localStorage !== 'undefined') {
      localStorage.setItem(key, val ? '1' : '0')
    }
  } catch {
    // Gene - Dec 27, 2026: Ignore storage restrictions in private browsing or embedded frames
  }
}

export const useBrokerAlertsStore = defineStore('brokerAlerts', () => {
  const rulesPayload = ref(cloneRulesPayload(DEFAULT_BROKER_ALERT_RULES))
  const rulesLoaded = ref(false)
  const rulesSaving = ref(false)

  // Gene - Dec 27, 2026: Latest broker snapshot buckets shared across Broker Monitor and global Studio top bar
  const latestBuckets = ref({
    failed: [],
    inUse: [],
    inProgress: [],
    long: [],
    autoBatch: [],
    latest: []
  })
  const lastEvaluatedAt = ref('')

  // Gene - Dec 27, 2026: Drawer, sound, desktop notification, and per-alert snooze state
  const drawerOpen = ref(false)
  const soundEnabled = ref(safeReadBool(SOUND_STORAGE_KEY, true))
  const desktopEnabled = ref(safeReadBool(DESKTOP_STORAGE_KEY, false))
  const desktopPermission = ref(getDesktopNotificationSupport().permission)
  const snoozedUntil = ref({})
  const recentHistory = ref([])

  // Gene - Dec 27, 2026: Internal notification cooldown tracking & background polling handle
  const lastNotifiedAt = new Map()
  const activeAlertKeys = new Set()
  let bgPollTimer = null
  let baseDocumentTitle = ''

  const rulesById = computed(() => {
    const map = new Map()
    for (const r of rulesPayload.value?.rules || []) {
      if (r && r.id) map.set(r.id, r)
    }
    return map
  })

  const enabledRulesCount = computed(() =>
    (rulesPayload.value?.rules || []).filter((r) => r && r.enabled !== false).length
  )

  const evaluation = computed(() => evaluateBrokerRules(rulesPayload.value, latestBuckets.value))

  const activeAlerts = computed(() => {
    const now = Date.now()
    return evaluation.value.alerts.filter((a) => {
      const until = Number(snoozedUntil.value[a.key] || 0)
      return until <= now
    })
  })

  const snoozedAlertsCount = computed(() => Math.max(0, evaluation.value.alerts.length - activeAlerts.value.length))

  const counts = computed(() => {
    const list = activeAlerts.value
    return {
      total: list.length,
      critical: list.filter((a) => a.severity === 'critical').length,
      warning: list.filter((a) => a.severity === 'warning').length,
      info: list.filter((a) => a.severity === 'info').length
    }
  })

  function syncDocumentTitle() {
    if (typeof document === 'undefined') return
    if (!baseDocumentTitle) {
      baseDocumentTitle = document.title || 'myFLO Help Center'
    }
    const c = counts.value
    if (c.critical > 0) {
      document.title = `(${c.critical}!) Broker Alert - ${baseDocumentTitle}`
    } else if (c.warning > 0) {
      document.title = `(${c.warning}) Broker Warning - ${baseDocumentTitle}`
    } else if (document.title !== baseDocumentTitle) {
      document.title = baseDocumentTitle
    }
  }

  function restoreDocumentTitle() {
    if (typeof document !== 'undefined' && baseDocumentTitle) {
      document.title = baseDocumentTitle
    }
  }

  function recordAndNotify(alertsList) {
    const now = Date.now()
    const currentKeys = new Set(alertsList.map((a) => a.key))

    // Gene - Dec 27, 2026: Clear resolved alert keys so recurring incidents notify immediately next time
    for (const prevKey of [...activeAlertKeys]) {
      if (!currentKeys.has(prevKey)) {
        activeAlertKeys.delete(prevKey)
        lastNotifiedAt.delete(prevKey)
      }
    }

    let highestSoundSeverity = ''
    const severityOrder = { critical: 3, warning: 2, info: 1 }

    for (const alert of alertsList) {
      const rule = rulesById.value.get(alert.ruleId)
      const cooldownMin =
        rule && rule.cooldownMinutes !== null && rule.cooldownMinutes !== undefined && Number(rule.cooldownMinutes) > 0
          ? Number(rule.cooldownMinutes)
          : DEFAULT_COOLDOWN_MIN
      const cooldownMs = cooldownMin * 60 * 1000
      const prevTime = lastNotifiedAt.get(alert.key) || 0
      const isNewOrCooledDown = !activeAlertKeys.has(alert.key) || now - prevTime >= cooldownMs

      activeAlertKeys.add(alert.key)
      if (!isNewOrCooledDown) continue

      lastNotifiedAt.set(alert.key, now)
      recentHistory.value = [
        {
          id: `${alert.key}-${now}`,
          at: new Date(now).toISOString(),
          ruleId: alert.ruleId,
          ruleName: alert.ruleName,
          severity: alert.severity,
          appName: alert.appName,
          message: alert.message,
          appCount: alert.appCount,
          distinctPrograms: alert.distinctPrograms,
          maxElapsed: alert.maxElapsed,
          primaryTable: alert.primaryTable
        },
        ...recentHistory.value
      ].slice(0, 20)

      if (soundEnabled.value && (!rule || rule.sound !== false)) {
        if ((severityOrder[alert.severity] || 0) > (severityOrder[highestSoundSeverity] || 0)) {
          highestSoundSeverity = alert.severity
        }
      }

      if (desktopEnabled.value && desktopPermission.value === 'granted' && (!rule || rule.desktop !== false)) {
        showBrokerDesktopNotification(alert, {
          onClick: () => {
            drawerOpen.value = true
          }
        })
      }
    }

    if (highestSoundSeverity) {
      playBrokerAlertSound(highestSoundSeverity)
    }
    syncDocumentTitle()
  }

  // Gene - Dec 27, 2026: Update buckets from Broker Monitor view or background poll and run notifications
  function ingestSnapshot(snapshot, { notify = true } = {}) {
    const raw = snapshot?.buckets || {}
    latestBuckets.value = {
      failed: Array.isArray(raw.failed) ? raw.failed : [],
      inUse: Array.isArray(raw.inUse) ? raw.inUse : [],
      inProgress: Array.isArray(raw.inProgress) ? raw.inProgress : [],
      long: Array.isArray(raw.long) ? raw.long : [],
      autoBatch: Array.isArray(raw.autoBatch) ? raw.autoBatch : [],
      latest: Array.isArray(raw.latest) ? raw.latest : []
    }
    lastEvaluatedAt.value = snapshot?.fetched_at || new Date().toISOString()
    if (notify) {
      recordAndNotify(activeAlerts.value)
    } else {
      syncDocumentTitle()
    }
  }

  async function loadRules(force = false) {
    if (rulesLoaded.value && !force) return rulesPayload.value
    try {
      const data = await apiRequest('/api/v1/broker-monitor/rules', { timeoutMs: 8000 })
      if (data && Array.isArray(data.rules)) {
        rulesPayload.value = cloneRulesPayload(data)
      }
      rulesLoaded.value = true
    } catch {
      // Gene - Dec 27, 2026: Fall back cleanly to built-in default rules if rules API is unreachable
    }
    return rulesPayload.value
  }

  async function saveRules(nextPayload) {
    rulesSaving.value = true
    try {
      const saved = await apiRequest('/api/v1/broker-monitor/rules', {
        method: 'PUT',
        body: nextPayload,
        timeoutMs: 10000
      })
      rulesPayload.value = cloneRulesPayload(saved && Array.isArray(saved.rules) ? saved : nextPayload)
      rulesLoaded.value = true
      syncDocumentTitle()
      return rulesPayload.value
    } finally {
      rulesSaving.value = false
    }
  }

  async function resetRules() {
    rulesSaving.value = true
    try {
      const restored = await apiRequest('/api/v1/broker-monitor/rules/reset', {
        method: 'POST',
        timeoutMs: 10000
      })
      rulesPayload.value = cloneRulesPayload(
        restored && Array.isArray(restored.rules) ? restored : DEFAULT_BROKER_ALERT_RULES
      )
      rulesLoaded.value = true
      syncDocumentTitle()
      return rulesPayload.value
    } finally {
      rulesSaving.value = false
    }
  }

  function setSoundEnabled(enabled) {
    soundEnabled.value = Boolean(enabled)
    safeWriteBool(SOUND_STORAGE_KEY, soundEnabled.value)
  }

  function toggleSound() {
    setSoundEnabled(!soundEnabled.value)
    if (soundEnabled.value) {
      playBrokerAlertSound('info')
    }
  }

  function testSound(severity = 'critical') {
    return playBrokerAlertSound(severity)
  }

  async function toggleDesktopNotifications() {
    if (desktopEnabled.value) {
      desktopEnabled.value = false
      safeWriteBool(DESKTOP_STORAGE_KEY, false)
      return { enabled: false, permission: desktopPermission.value }
    }
    const perm = await requestDesktopNotificationPermission()
    desktopPermission.value = perm
    if (perm === 'granted') {
      desktopEnabled.value = true
      safeWriteBool(DESKTOP_STORAGE_KEY, true)
      return { enabled: true, permission: perm }
    }
    desktopEnabled.value = false
    safeWriteBool(DESKTOP_STORAGE_KEY, false)
    return { enabled: false, permission: perm }
  }

  function isSnoozed(alertKey) {
    return Number(snoozedUntil.value[alertKey] || 0) > Date.now()
  }

  function snoozeAlert(alertKey, minutes = 15) {
    snoozedUntil.value = {
      ...snoozedUntil.value,
      [alertKey]: Date.now() + minutes * 60 * 1000
    }
    syncDocumentTitle()
  }

  function clearSnoozes() {
    snoozedUntil.value = {}
    syncDocumentTitle()
  }

  function openDrawer() {
    drawerOpen.value = true
  }

  function closeDrawer() {
    drawerOpen.value = false
  }

  async function pollOnceSilent() {
    if (typeof document !== 'undefined' && document.visibilityState === 'hidden') return
    try {
      if (!rulesLoaded.value) {
        await loadRules()
      }
      const data = await apiRequest('/api/v1/broker-monitor/snapshot', { timeoutMs: 10000 })
      if (data && data.buckets) {
        ingestSnapshot(data, { notify: true })
      }
    } catch {
      // Gene - Dec 27, 2026: Silent background poll ignores transient upstream blips
    }
  }

  // Gene - Dec 27, 2026: Background polling for Studio pages away from Broker Monitor
  function startBackgroundPolling() {
    if (bgPollTimer) return
    pollOnceSilent()
    bgPollTimer = setInterval(() => {
      pollOnceSilent()
    }, BACKGROUND_POLL_MS)
  }

  function stopBackgroundPolling() {
    if (bgPollTimer) {
      clearInterval(bgPollTimer)
      bgPollTimer = null
    }
  }

  function reset() {
    stopBackgroundPolling()
    drawerOpen.value = false
    latestBuckets.value = {
      failed: [],
      inUse: [],
      inProgress: [],
      long: [],
      autoBatch: [],
      latest: []
    }
    snoozedUntil.value = {}
    recentHistory.value = []
    lastNotifiedAt.clear()
    activeAlertKeys.clear()
    restoreDocumentTitle()
  }

  return {
    rulesPayload,
    rulesLoaded,
    rulesSaving,
    rulesById,
    enabledRulesCount,
    latestBuckets,
    lastEvaluatedAt,
    evaluation,
    activeAlerts,
    snoozedAlertsCount,
    counts,
    drawerOpen,
    soundEnabled,
    desktopEnabled,
    desktopPermission,
    recentHistory,
    ingestSnapshot,
    loadRules,
    saveRules,
    resetRules,
    setSoundEnabled,
    toggleSound,
    testSound,
    toggleDesktopNotifications,
    isSnoozed,
    snoozeAlert,
    clearSnoozes,
    openDrawer,
    closeDrawer,
    startBackgroundPolling,
    stopBackgroundPolling,
    restoreDocumentTitle,
    reset
  }
})
