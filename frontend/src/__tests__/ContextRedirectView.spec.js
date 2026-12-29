// Gene - Dec 30, 2026: Regression tests for ContextRedirectView ensuring no "not mapped" flash during async redirects
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import ContextRedirectView from '@/views/ContextRedirectView.vue'

const { apiRequestMock } = vi.hoisted(() => ({
  apiRequestMock: vi.fn()
}))

vi.mock('@/services/api', () => ({
  apiRequest: apiRequestMock
}))

function makeRouter() {
  const Dummy = { template: '<div class="doc-stub">Doc</div>' }
  return createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', component: Dummy },
      { path: '/search', component: Dummy },
      { path: '/help', component: ContextRedirectView },
      { path: '/docs/:slug', component: Dummy }
    ]
  })
}

describe('views/ContextRedirectView', () => {
  beforeEach(() => {
    apiRequestMock.mockReset()
  })

  it('keeps loading state active while router.replace is pending instead of flashing fallback text', async () => {
    const router = makeRouter()
    await router.push('/help?screen=JOBSCHEDULER_V2')
    await router.isReady()

    let finishReplace
    const replaceSpy = vi.spyOn(router, 'replace').mockImplementation(
      () =>
        new Promise((resolve) => {
          finishReplace = resolve
        })
    )
    apiRequestMock.mockResolvedValue({
      primaryArticle: { slug: 'job-scheduler-v2-user-guide' }
    })

    const wrapper = mount(ContextRedirectView, {
      global: { plugins: [router] }
    })
    await flushPromises()

    expect(replaceSpy).toHaveBeenCalledWith('/docs/job-scheduler-v2-user-guide')
    expect(wrapper.text()).toContain('Looking up help guide')
    expect(wrapper.text()).not.toContain('No exact guide mapped')

    finishReplace()
    await flushPromises()
    expect(wrapper.text()).not.toContain('No exact guide mapped')
    wrapper.unmount()
  })

  it('shows the unmapped screen fallback when no primaryArticle is returned', async () => {
    const router = makeRouter()
    await router.push('/help?screen=UNKNOWN_SCREEN')
    await router.isReady()

    apiRequestMock.mockResolvedValue({ primaryArticle: null, relatedArticles: [] })

    const wrapper = mount(ContextRedirectView, {
      global: { plugins: [router] }
    })
    await flushPromises()

    expect(wrapper.text()).toContain('No exact guide mapped for "UNKNOWN_SCREEN" yet')
    wrapper.unmount()
  })

  it('surfaces API/timeout errors cleanly', async () => {
    const router = makeRouter()
    await router.push('/help?screen=JOBSCHEDULER_V2')
    await router.isReady()

    apiRequestMock.mockRejectedValue(new Error('Request timed out. Check that the Help Center backend is running.'))

    const wrapper = mount(ContextRedirectView, {
      global: { plugins: [router] }
    })
    await flushPromises()

    expect(wrapper.text()).toContain('Unable to look up contextual help')
    expect(wrapper.text()).toContain('Request timed out.')
    wrapper.unmount()
  })
})
