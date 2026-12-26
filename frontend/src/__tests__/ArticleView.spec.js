// Gene - Dec, 25, 2026: Component tests for ArticleView reading time, prev/next cards, and related guides
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import ArticleView from '@/views/ArticleView.vue'
import * as api from '@/services/api'

const RouterLinkStub = {
  props: ['to'],
  template: '<a :href="typeof to === \'string\' ? to : \'\'"><slot /></a>'
}

vi.mock('vue-router', () => ({
  useRoute: () => ({ params: { slug: 'beta-guide' }, fullPath: '/docs/beta-guide', hash: '' }),
  useRouter: () => ({ push: vi.fn(), replace: vi.fn() })
}))

describe('views/ArticleView', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  it('displays reading time, prev/next sibling navigation, and related guides', async () => {
    vi.spyOn(api, 'apiRequest').mockImplementation(async (path) => {
      if (path.startsWith('/api/v1/categories')) {
        return { items: [] }
      }
      if (path.startsWith('/api/v1/articles/beta-guide')) {
        return {
          id: 2,
          slug: 'beta-guide',
          title: 'Beta Dispatch Guide',
          summary: 'Step-by-step dispatch instructions.',
          category_slug: 'jobs',
          category_name: 'Job Management',
          audience: 'public',
          doc_type: 'user_guide',
          status: 'published',
          version_label: '2.0',
          updated_at: '2026-12-25T10:00:00Z',
          reading_time_minutes: 4,
          toc: [{ id: 'setup', level: 2, text: 'Initial Setup' }],
          screen_keys: [],
          content_html: '<h2 id="setup">Initial Setup</h2><p>Follow these steps.</p>',
          prev_article: { id: 1, slug: 'alpha-guide', title: 'Alpha Dispatch Guide' },
          next_article: { id: 3, slug: 'gamma-guide', title: 'Gamma Dispatch Guide' },
          related_articles: [
            {
              id: 4,
              slug: 'route-tips',
              title: 'Route Optimization Tips',
              summary: 'Cut technician drive times.',
              category_name: 'Job Management',
              audience: 'public'
            }
          ]
        }
      }
      return { items: [] }
    })

    const wrapper = mount(ArticleView, {
      global: {
        stubs: {
          Teleport: true,
          RouterLink: RouterLinkStub,
          CategorySidebar: true,
          FeedbackWidget: true
        }
      }
    })
    await flushPromises()

    expect(wrapper.text()).toContain('4 min read')
    expect(wrapper.text()).toContain('Alpha Dispatch Guide')
    expect(wrapper.text()).toContain('Gamma Dispatch Guide')
    expect(wrapper.text()).toContain('Related Guides')
    expect(wrapper.text()).toContain('Route Optimization Tips')
  })
})
