// Gene - Dec, 25, 2026: Unit tests for Pinia UI store (theme, sidebar collapse, toast queue)
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { useUiStore } from '@/stores/ui'

describe('stores/ui', () => {
  beforeEach(() => {
    localStorage.clear()
    document.documentElement.classList.remove('dark')
    setActivePinia(createPinia())
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  it('toggles dark mode and persists to localStorage and html class', () => {
    const ui = useUiStore()
    expect(ui.dark).toBe(false)
    ui.toggleDark()
    expect(ui.dark).toBe(true)
    expect(localStorage.getItem('myflo_help_theme')).toBe('dark')
    expect(document.documentElement.classList.contains('dark')).toBe(true)

    ui.toggleDark()
    expect(ui.dark).toBe(false)
    expect(localStorage.getItem('myflo_help_theme')).toBe('light')
    expect(document.documentElement.classList.contains('dark')).toBe(false)
  })

  it('persists sidebar collapse state', () => {
    const ui = useUiStore()
    expect(ui.sidebarCollapsed).toBe(false)
    ui.toggleSidebarCollapsed()
    expect(ui.sidebarCollapsed).toBe(true)
    expect(localStorage.getItem('myflo_help_sidebar_collapsed')).toBe('1')
  })

  it('enqueues toasts and removes them after timeout', () => {
    vi.useFakeTimers()
    const ui = useUiStore()
    ui.notify('Saved guide', 'success', 2000)
    expect(ui.toasts).toHaveLength(1)
    expect(ui.toasts[0].message).toBe('Saved guide')

    vi.advanceTimersByTime(2000)
    expect(ui.toasts).toHaveLength(0)
  })

  it('supports manual dismissToast and warning/info types', () => {
    vi.useFakeTimers()
    const ui = useUiStore()
    const id = ui.notify('Check links before publishing', 'warning', 5000)
    expect(ui.toasts).toHaveLength(1)
    expect(ui.toasts[0].type).toBe('warning')

    ui.dismissToast(id)
    expect(ui.toasts).toHaveLength(0)
  })
})
