// Gene - Dec 26, 2026: Component tests for ConfirmDialog modal promise resolution and Escape handling
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it } from 'vitest'
import ConfirmDialog from '@/components/shared/ConfirmDialog.vue'
import { useUiStore } from '@/stores/ui'

describe('components/shared/ConfirmDialog', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  it('resolves true when confirmed and false on Escape', async () => {
    const ui = useUiStore()
    const wrapper = mount(ConfirmDialog, {
      global: { stubs: { Teleport: true } }
    })

    const p1 = ui.confirm({
      title: 'Delete article?',
      message: 'This action cannot be undone.',
      confirmLabel: 'Delete',
      tone: 'danger'
    })
    await flushPromises()

    expect(wrapper.text()).toContain('Delete article?')
    const confirmBtn = wrapper.findAll('button').find((b) => b.text() === 'Delete')
    await confirmBtn.trigger('click')
    await expect(p1).resolves.toBe(true)
    expect(ui.confirmState).toBeNull()

    const p2 = ui.confirm({
      title: 'Prune media?',
      message: 'Remove unused uploads.'
    })
    await flushPromises()
    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    await expect(p2).resolves.toBe(false)
    wrapper.unmount()
  })
})
