// Gene - Dec 27, 2026: Browser Web Audio alert chimes and Chrome/OS desktop notification helpers for Broker Monitor

let sharedAudioCtx = null

function getAudioContext() {
  if (typeof window === 'undefined') return null
  const Ctor = window.AudioContext || window.webkitAudioContext
  if (!Ctor) return null
  if (!sharedAudioCtx) {
    try {
      sharedAudioCtx = new Ctor()
    } catch {
      return null
    }
  }
  if (sharedAudioCtx.state === 'suspended' && typeof sharedAudioCtx.resume === 'function') {
    sharedAudioCtx.resume().catch(() => {})
  }
  return sharedAudioCtx
}

// Gene - Dec 27, 2026: Synthesize distinct browser audio alert tones (critical vs warning vs info) without external MP3 assets
export function playBrokerAlertSound(severity = 'warning') {
  const ctx = getAudioContext()
  if (!ctx) return false
  try {
    const now = ctx.currentTime
    const sev = String(severity || 'warning').toLowerCase()
    const notes =
      sev === 'critical'
        ? [
            { freq: 880, start: 0.0, dur: 0.14, gain: 0.18, type: 'triangle' },
            { freq: 1174.66, start: 0.17, dur: 0.14, gain: 0.2, type: 'triangle' },
            { freq: 880, start: 0.34, dur: 0.22, gain: 0.18, type: 'triangle' }
          ]
        : sev === 'info'
          ? [{ freq: 523.25, start: 0.0, dur: 0.16, gain: 0.12, type: 'sine' }]
          : [
              { freq: 587.33, start: 0.0, dur: 0.14, gain: 0.14, type: 'sine' },
              { freq: 783.99, start: 0.16, dur: 0.22, gain: 0.15, type: 'sine' }
            ]

    for (const n of notes) {
      const osc = ctx.createOscillator()
      const gainNode = ctx.createGain()
      osc.type = n.type
      osc.frequency.setValueAtTime(n.freq, now + n.start)

      gainNode.gain.setValueAtTime(0.0001, now + n.start)
      gainNode.gain.exponentialRampToValueAtTime(n.gain, now + n.start + 0.02)
      gainNode.gain.exponentialRampToValueAtTime(0.0001, now + n.start + n.dur)

      osc.connect(gainNode)
      gainNode.connect(ctx.destination)
      osc.start(now + n.start)
      osc.stop(now + n.start + n.dur + 0.02)
    }
    return true
  } catch {
    return false
  }
}

export function getDesktopNotificationSupport() {
  if (typeof window === 'undefined' || typeof window.Notification === 'undefined') {
    return { supported: false, permission: 'unsupported' }
  }
  return {
    supported: true,
    permission: window.Notification.permission || 'default'
  }
}

export async function requestDesktopNotificationPermission() {
  const { supported, permission } = getDesktopNotificationSupport()
  if (!supported) return 'unsupported'
  if (permission === 'granted' || permission === 'denied') return permission
  try {
    return await window.Notification.requestPermission()
  } catch {
    return window.Notification.permission || 'denied'
  }
}

// Gene - Dec 27, 2026: Show native Chrome/browser desktop notification and focus the app when clicked
export function showBrokerDesktopNotification(alert, { onClick } = {}) {
  const { supported, permission } = getDesktopNotificationSupport()
  if (!supported || permission !== 'granted') return null
  try {
    const sevLabel = String(alert?.severity || 'warning').toUpperCase()
    const title = `[${sevLabel}] ${alert?.ruleName || 'Broker Monitor Alert'}`
    const meta = [
      alert?.appName ? `App: ${alert.appName}` : '',
      alert?.appCount ? `${alert.appCount} req${alert.appCount === 1 ? '' : 's'}` : '',
      alert?.distinctPrograms ? `${alert.distinctPrograms} prog${alert.distinctPrograms === 1 ? '' : 's'}` : '',
      alert?.servers?.length ? alert.servers.join(', ') : ''
    ]
      .filter(Boolean)
      .join(' • ')
    const body = alert?.message ? `${alert.message}\n${meta}` : meta

    const notif = new window.Notification(title, {
      body,
      tag: `myflo-broker-${alert?.key || 'alert'}`,
      requireInteraction: alert?.severity === 'critical'
    })
    notif.onclick = () => {
      try {
        if (typeof window !== 'undefined' && typeof window.focus === 'function') {
          window.focus()
        }
      } catch {
        // Gene - Dec 27, 2026: Ignore window focus restrictions
      }
      if (typeof onClick === 'function') {
        onClick(alert)
      }
      notif.close()
    }
    return notif
  } catch {
    return null
  }
}
