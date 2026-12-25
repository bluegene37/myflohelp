// Gene - Dec, 25, 2026: Component tests for TopNav mobile navigation menu drawer
import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import TopNav from '@/components/layout/TopNav.vue'

const RouterLinkStub = {
  props: ['to'],
  template: '<a :href="typeof to === \'string\' ? to : \'\'"><slot /></a>'
}

vi.mock('vue-router', () => ({
  useRoute: () => ({ fullPath: '/' })
}))

describe('components/layout/TopNav', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  it('toggles mobile navigation drawer with Browse All and Workflows links', async () => {
    const wrapper = mount(TopNav, {
      global: { stubs: { RouterLink: RouterLinkStub } }
    })
    expect(wrapper.find('nav[aria-label="Mobile navigation"]').exists()).toBe(false)

    const toggleBtn = wrapper.find('button[aria-label="Toggle navigation menu"]')
    expect(toggleBtn.exists()).toBe(true)
    await toggleBtn.trigger('click')

    const mobileNav = wrapper.find('nav[aria-label="Mobile navigation"]')
    expect(mobileNav.exists()).toBe(true)
    expect(mobileNav.text()).toContain('Browse All Guides')
    expect(mobileNav.text()).toContain('Workflows & Diagrams')

    await toggleBtn.trigger('click')
    expect(wrapper.find('nav[aria-label="Mobile navigation"]').exists()).toBe(false)
  })
})
