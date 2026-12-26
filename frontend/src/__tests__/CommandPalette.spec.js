// Gene - Dec, 25, 2026: Component tests for CommandPalette keyboard navigation and selection
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import CommandPalette from '@/components/search/CommandPalette.vue'
import { useSearchStore } from '@/stores/search'

const pushMock = vi.fn()
vi.mock('vue-router', () => ({
  useRouter: () => ({ push: pushMock })
}))

describe('components/search/CommandPalette', () => {
  beforeEach(() => {
    pushMock.mockReset()
    setActivePinia(createPinia())
  })

  it('navigates fuzzy results with arrow keys, opens selected result on Enter, and closes on Escape', async () => {
    const search = useSearchStore()
    search.paletteOpen = true
    vi.spyOn(search, 'fuzzySuggest').mockReturnValue([
      {
        slug: 'job-scheduler-guide',
        title: 'Job Scheduler Guide',
        summary: 'Schedule and dispatch jobs',
        category_name: 'Job Management',
        audience: 'public'
      },
      {
        slug: 'internal-dispatch-sop',
        title: 'Internal Dispatch SOP',
        summary: 'Support escalation steps',
        category_name: 'Internal Support',
        audience: 'internal'
      }
    ])
    vi.spyOn(search, 'deepSearch').mockResolvedValue({ items: [], took_ms: 4 })

    const wrapper = mount(CommandPalette, {
      global: {
        stubs: { Teleport: true }
      }
    })

    const input = wrapper.find('input[type="text"]')
    await input.setValue('dispatch')
    await flushPromises()

    expect(wrapper.text()).toContain('Job Scheduler Guide')
    expect(wrapper.text()).toContain('Internal Dispatch SOP')
    expect(wrapper.text()).toContain('internal')

    // Move selection down to second item and press Enter
    await input.trigger('keydown.down')
    await input.trigger('keydown.enter')

    expect(pushMock).toHaveBeenCalledWith('/docs/internal-dispatch-sop')
    expect(search.paletteOpen).toBe(false)

    // Reopen and verify Escape closes the modal
    search.paletteOpen = true
    await flushPromises()
    await input.trigger('keydown.esc')
    expect(search.paletteOpen).toBe(false)
  })

  it('shows quick actions and recent searches when query is empty and runs quick action on Enter', async () => {
    localStorage.clear()
    const search = useSearchStore()
    search.recordRecentSearch('invoices')
    search.paletteOpen = true

    const wrapper = mount(CommandPalette, {
      global: {
        stubs: { Teleport: true }
      }
    })
    await flushPromises()

    expect(wrapper.text()).toContain('Recent Searches')
    expect(wrapper.text()).toContain('invoices')
    expect(wrapper.text()).toContain('Browse All Guides')

    const input = wrapper.find('input[type="text"]')
    await input.trigger('keydown.enter')
    expect(pushMock).toHaveBeenCalledWith('/search')
    expect(search.paletteOpen).toBe(false)
  })

  // Gene - Dec 26, 2026: Ensure palette deep search disables analytics logging (log: false) and cleans up timers on unmount
  it('passes log: false to deepSearch and cancels pending debounce on unmount', async () => {
    vi.useFakeTimers()
    try {
      const search = useSearchStore()
      search.paletteOpen = true
      vi.spyOn(search, 'fuzzySuggest').mockReturnValue([])
      const deepSpy = vi.spyOn(search, 'deepSearch').mockResolvedValue({ items: [], took_ms: 2 })

      const wrapper = mount(CommandPalette, {
        global: { stubs: { Teleport: true } }
      })
      const input = wrapper.find('input[type="text"]')
      await input.setValue('billing')
      vi.advanceTimersByTime(300)
      await flushPromises()
      expect(deepSpy).toHaveBeenCalledWith(expect.objectContaining({ q: 'billing', log: false }))

      deepSpy.mockClear()
      await input.setValue('invoices')
      wrapper.unmount()
      vi.advanceTimersByTime(500)
      await flushPromises()
      expect(deepSpy).not.toHaveBeenCalled()
    } finally {
      vi.useRealTimers()
    }
  })
})
