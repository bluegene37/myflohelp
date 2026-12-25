// Gene - Dec, 25, 2026: Component tests for SearchView URL sync, clickable facets, fuzzy notice, and pagination
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import SearchView from '@/views/SearchView.vue'
import * as api from '@/services/api'

const replaceMock = vi.fn()
const mockRoute = {
  fullPath: '/search?q=disptch',
  params: {},
  query: { q: 'disptch' }
}

const RouterLinkStub = {
  props: ['to'],
  template: '<a :href="typeof to === \'string\' ? to : \'\'"><slot /></a>'
}

vi.mock('vue-router', () => ({
  useRoute: () => mockRoute,
  useRouter: () => ({ replace: replaceMock, push: vi.fn() })
}))

describe('views/SearchView', () => {
  beforeEach(() => {
    replaceMock.mockReset()
    setActivePinia(createPinia())
  })

  it('renders fuzzy notice, facet count chips, pagination, and syncs filter clicks to URL', async () => {
    vi.spyOn(api, 'apiRequest').mockImplementation(async (path) => {
      if (path.startsWith('/api/v1/categories')) {
        return {
          items: [{ id: 1, slug: 'jobs', name: 'Job Management', published_count: 10 }]
        }
      }
      if (path.startsWith('/api/v1/search')) {
        return {
          items: [
            {
              id: 10,
              slug: 'dispatch-basics',
              title: 'Dispatch Basics',
              summary: 'Dispatch scheduling guide',
              category_name: 'Job Management',
              category_slug: 'jobs',
              audience: 'public',
              doc_type: 'user_guide',
              source_year: 2026,
              snippet: '<mark>Dispatch</mark> scheduling guide'
            }
          ],
          total: 25,
          page: 1,
          limit: 20,
          fuzzy_fallback: true,
          took_ms: 3.1,
          facets: {
            categories: { jobs: 25 },
            doc_types: { user_guide: 20, how_to: 5 },
            audiences: { public: 25 },
            years: { '2026': 18, '2025': 7 }
          }
        }
      }
      return { items: [], total: 0 }
    })

    const wrapper = mount(SearchView, {
      global: { stubs: { RouterLink: RouterLinkStub } }
    })
    await flushPromises()

    expect(wrapper.text()).toContain('Showing closest fuzzy matches')
    expect(wrapper.text()).toContain('Page 1 of 2')
    expect(wrapper.text()).toContain('User Guide (20)')
    expect(wrapper.text()).toContain('2026 (18)')

    // Click a facet chip and verify URL query sync
    const howToChip = wrapper.findAll('button').find((b) => b.text().includes('How-To (5)'))
    await howToChip.trigger('click')
    await flushPromises()
    expect(replaceMock).toHaveBeenCalledWith({
      path: '/search',
      query: { q: 'disptch', doc_type: 'how_to' }
    })

    // Click Next page and verify page=2 URL sync
    const nextBtn = wrapper.findAll('button').find((b) => b.text().includes('Next'))
    await nextBtn.trigger('click')
    await flushPromises()
    expect(replaceMock).toHaveBeenLastCalledWith({
      path: '/search',
      query: { q: 'disptch', doc_type: 'how_to', page: '2' }
    })
  })
})
