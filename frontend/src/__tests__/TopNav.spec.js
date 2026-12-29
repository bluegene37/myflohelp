// Gene - Dec, 25, 2026: Component tests for TopNav mobile navigation menu drawer
import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import TopNav from '@/components/layout/TopNav.vue'
import { useAuthStore } from '@/stores/auth'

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
    expect(wrapper.text()).not.toContain('API Reference')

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

  // Gene - Dec 29, 2026: Verify API Reference link appears only for users with api_catalog menu access
  it('shows API Reference link when authenticated user has api_catalog menu access', async () => {
    const auth = useAuthStore()
    auth.user = { id: 2, role: 'developer', menus: { api_catalog: true } }
    const wrapper = mount(TopNav, {
      global: { stubs: { RouterLink: RouterLinkStub } }
    })
    expect(wrapper.text()).toContain('API Reference')
    wrapper.unmount()
  })
})
