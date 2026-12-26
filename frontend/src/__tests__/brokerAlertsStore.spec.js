// Gene - Dec 27, 2026: Unit tests for Broker Alerts store (browser sound chimes, Chrome desktop notifications, cooldowns, snooze, and tab title)
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { useBrokerAlertsStore } from '@/stores/brokerAlerts'

function makeCriticalSnapshot() {
  return {
    fetched_at: '2026-12-27T01:00:00Z',
    buckets: {
      failed: [
        {
          bucket: 'failed',
          submitted_at: '2026-12-27T01:00:00',
          app_name: 'WaterBrothers',
          prog_name: 'ProgA',
          server_name: 'myfloweb19',
          status: 'FAILED',
          elapsed_sec: 0,
          response_text: 'INF-APP-NOT-FOUND'
        },
        {
          bucket: 'failed',
          submitted_at: '2026-12-27T01:00:02',
          app_name: 'WaterBrothers',
          prog_name: 'ProgB',
          server_name: 'myfloweb19',
          status: 'FAILED',
          elapsed_sec: 0,
          response_text: 'INF-APP-NOT-FOUND'
        }
      ],
      inUse: [],
      inProgress: [],
      long: [],
      autoBatch: [],
      latest: []
    }
  }
}

describe('stores/brokerAlerts', () => {
  const originalAudioContext = window.AudioContext
  const originalNotification = window.Notification
  const originalTitle = document.title

  let oscillatorStarts = 0
  let createdNotifications = []

  beforeEach(() => {
    setActivePinia(createPinia())
    localStorage.removeItem('myflo_broker_alert_sound_enabled')
    localStorage.removeItem('myflo_broker_alert_desktop_enabled')
    document.title = 'myFLO Help Center'
    oscillatorStarts = 0
    createdNotifications = []

    // Gene - Dec 27, 2026: Mock Web Audio API for browser sound assertions
    window.AudioContext = class FakeAudioContext {
      constructor() {
        this.currentTime = 0
        this.state = 'running'
        this.destination = {}
      }
      createOscillator() {
        return {
          type: 'sine',
          frequency: { setValueAtTime: vi.fn() },
          connect: vi.fn(),
          start: () => {
            oscillatorStarts += 1
          },
          stop: vi.fn()
        }
      }
      createGain() {
        return {
          gain: {
            setValueAtTime: vi.fn(),
            exponentialRampToValueAtTime: vi.fn()
          },
          connect: vi.fn()
        }
      }
    }

    // Gene - Dec 27, 2026: Mock Chrome Notification API
    class FakeNotification {
      constructor(title, options) {
        this.title = title
        this.options = options
        this.close = vi.fn()
        createdNotifications.push(this)
      }
    }
    FakeNotification.permission = 'default'
    FakeNotification.requestPermission = vi.fn(async () => {
      FakeNotification.permission = 'granted'
      return 'granted'
    })
    window.Notification = FakeNotification
  })

  afterEach(() => {
    window.AudioContext = originalAudioContext
    window.Notification = originalNotification
    document.title = originalTitle
  })

  it('plays browser sound, sends Chrome notification when enabled, deduplicates on repeat polls, and updates tab title', async () => {
    const store = useBrokerAlertsStore()

    // Gene - Dec 27, 2026: Enable Chrome desktop popups via permission prompt
    const permRes = await store.toggleDesktopNotifications()
    expect(permRes.enabled).toBe(true)
    expect(permRes.permission).toBe('granted')

    // Gene - Dec 27, 2026: First snapshot with critical multi-program 0s fail fires sound + Chrome popup + tab title
    store.ingestSnapshot(makeCriticalSnapshot(), { notify: true })
    expect(store.counts.critical).toBe(1)
    expect(store.counts.warning).toBe(1)
    expect(oscillatorStarts).toBeGreaterThan(0)
    expect(createdNotifications.length).toBe(2)
    expect(createdNotifications[0].title).toContain('[CRITICAL]')
    expect(createdNotifications[0].options.body).toContain('Can anyone check WaterBrothers?')
    expect(document.title).toContain('(1!) Broker Alert')

    // Gene - Dec 27, 2026: Clicking Chrome notification opens the Cause Drawer
    expect(store.drawerOpen).toBe(false)
    createdNotifications[0].onclick()
    expect(store.drawerOpen).toBe(true)

    // Gene - Dec 27, 2026: Repeat poll within cooldown does NOT spam sound or notifications
    const prevOsc = oscillatorStarts
    const prevNotifs = createdNotifications.length
    store.ingestSnapshot(makeCriticalSnapshot(), { notify: true })
    expect(oscillatorStarts).toBe(prevOsc)
    expect(createdNotifications.length).toBe(prevNotifs)

    // Gene - Dec 27, 2026: Snoozing the critical alert drops critical count and updates tab title
    const critKey = store.activeAlerts.find((a) => a.severity === 'critical').key
    store.snoozeAlert(critKey, 15)
    expect(store.counts.critical).toBe(0)
    expect(store.snoozedAlertsCount).toBe(1)
    expect(document.title).toContain('(1) Broker Warning')

    // Gene - Dec 27, 2026: Clearing all failures restores original tab title
    store.ingestSnapshot({ buckets: { failed: [], inUse: [], inProgress: [], long: [], autoBatch: [], latest: [] } }, { notify: true })
    expect(store.counts.total).toBe(0)
    expect(document.title).toBe('myFLO Help Center')
  })
})
