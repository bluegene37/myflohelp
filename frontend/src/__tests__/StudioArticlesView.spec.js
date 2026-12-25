// Gene - Dec, 25, 2026: Component tests for StudioArticlesView column sorting, Needs Review filter, and pagination
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import StudioArticlesView from '@/views/StudioArticlesView.vue'
import * as api from '@/services/api'

const RouterLinkStub = {
  props: ['to'],
  template: '<a :href="typeof to === \'string\' ? to : \'\'"><slot /></a>'
}

vi.mock('vue-router', () => ({
  useRouter: () => ({ push: vi.fn() })
}))

describe('views/StudioArticlesView', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  it('sorts columns, toggles Needs Review filter, shows overdue badge, and paginates', async () => {
    const requestedUrls = []
    vi.spyOn(api, 'apiRequest').mockImplementation(async (path) => {
      requestedUrls.push(path)
      if (path === '/api/v1/categories') {
        return { items: [{ id: 1, slug: 'jobs', name: 'Job Management' }] }
      }
      if (path.startsWith('/api/v1/articles')) {
        return {
          items: [
            {
              id: 1,
              slug: 'overdue-guide',
              title: 'Overdue Scheduler Guide',
              category_name: 'Job Management',
              audience: 'public',
              status: 'published',
              view_count: 85,
              updated_at: '2026-12-01T00:00:00Z',
              review_overdue: true,
              scheduled_publish_at: null
            }
          ],
          total: 30,
          page: 1,
          limit: 25
        }
      }
      return { items: [] }
    })

    const wrapper = mount(StudioArticlesView, {
      global: {
        stubs: {
          RouterLink: RouterLinkStub,
          TemplatePickerModal: true,
          EmailDocumentModal: true,
          RecordHistoryDrawer: true
        }
      }
    })
    await flushPromises()

    expect(wrapper.text()).toContain('Overdue Scheduler Guide')
    expect(wrapper.text()).toContain('Review due')
    expect(wrapper.text()).toContain('Page 1 of 2')

    // Click Title sort header
    const titleSortBtn = wrapper.findAll('th button').find((b) => b.text().includes('Title'))
    await titleSortBtn.trigger('click')
    await flushPromises()
    expect(requestedUrls.some((u) => u.includes('sort=title'))).toBe(true)

    // Toggle Needs Review checkbox
    const reviewCheckbox = wrapper.findAll('input[type="checkbox"]').find((el) =>
      el.element.closest('label')?.textContent?.includes('Needs Review')
    )
    await reviewCheckbox.setValue(true)
    await flushPromises()
    expect(requestedUrls.some((u) => u.includes('needs_review=true'))).toBe(true)

    // Click Next page
    const nextBtn = wrapper.findAll('button').find((b) => b.text().includes('Next'))
    await nextBtn.trigger('click')
    await flushPromises()
    expect(requestedUrls.some((u) => u.includes('page=2'))).toBe(true)
  })
})
