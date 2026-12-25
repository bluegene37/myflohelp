// Gene - Dec, 25, 2026: Component tests for StudioEditorView local draft recovery, 409 conflict handling, and health check
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import StudioEditorView from '@/views/StudioEditorView.vue'
import * as api from '@/services/api'

const RouterLinkStub = {
  props: ['to'],
  template: '<a :href="typeof to === \'string\' ? to : \'\'"><slot /></a>'
}

vi.mock('vue-router', () => ({
  useRoute: () => ({ params: { id: '7' }, query: {} }),
  useRouter: () => ({ replace: vi.fn(), push: vi.fn() }),
  onBeforeRouteLeave: vi.fn()
}))

describe('views/StudioEditorView', () => {
  beforeEach(() => {
    localStorage.clear()
    setActivePinia(createPinia())
  })

  it('offers local draft restore, surfaces 409 edit conflict, and runs pre-publish health check', async () => {
    localStorage.setItem(
      'myflo_help_draft_7',
      JSON.stringify({
        savedAt: '10:15',
        title: 'Recovered Local Title',
        summary: 'Recovered summary',
        content_md: '# Recovered',
        tagsText: 'scheduler'
      })
    )

    const apiSpy = vi.spyOn(api, 'apiRequest').mockImplementation(async (path, opts) => {
      if (path === '/api/v1/categories') {
        return { items: [{ id: 1, slug: 'jobs', name: 'Job Management' }] }
      }
      if (path === '/api/v1/articles/7?track_view=false') {
        return {
          id: 7,
          slug: 'dispatch-guide',
          title: 'Server Title',
          summary: 'Server summary',
          category_id: 1,
          audience: 'public',
          doc_type: 'user_guide',
          status: 'draft',
          is_workflow: false,
          version_label: '1.0',
          edit_version: 3,
          content_md: '# Server Body',
          screen_keys: [],
          tags: ['jobs']
        }
      }
      if (path === '/api/v1/articles/7' && opts?.method === 'PATCH') {
        if (opts.body.expected_version === 3) {
          const err = new Error('Edit conflict: server is on version 4')
          err.status = 409
          throw err
        }
        return {
          id: 7,
          slug: 'dispatch-guide',
          status: 'draft',
          edit_version: 5,
          review_due_at: null,
          scheduled_publish_at: null
        }
      }
      if (path === '/api/v1/articles/check-health') {
        return {
          ok: false,
          issue_count: 1,
          issues: [{ kind: 'broken_link', severity: 'error', message: 'Broken internal link: /docs/missing' }]
        }
      }
      return { items: [] }
    })

    const wrapper = mount(StudioEditorView, {
      global: {
        stubs: {
          Teleport: true,
          RouterLink: RouterLinkStub,
          TipTapEditor: {
            props: ['modelValue'],
            methods: { flush() {} },
            template: '<textarea :value="modelValue" />'
          },
          RevisionDiffModal: true,
          TemplatePickerModal: true,
          EmailDocumentModal: true,
          RecordHistoryDrawer: true
        }
      }
    })
    await flushPromises()

    // Local draft recovery banner appears and restores title
    expect(wrapper.text()).toContain('Unsaved local draft found')
    const restoreBtn = wrapper.findAll('button').find((b) => b.text().includes('Restore Draft'))
    await restoreBtn.trigger('click')
    expect(wrapper.find('input[placeholder*="Guide Title"]').element.value).toBe('Recovered Local Title')
    expect(wrapper.text()).toContain('Unsaved changes')

    // Save triggers 409 conflict banner -> clicking Overwrite retries without expected_version
    const saveBtn = wrapper.findAll('button').find((b) => b.text().includes('Save Changes'))
    await saveBtn.trigger('click')
    await flushPromises()
    expect(wrapper.find('[role="alert"]').text()).toContain('Save conflict detected')

    const overwriteBtn = wrapper.findAll('button').find((b) => b.text().includes('Overwrite Server Version'))
    await overwriteBtn.trigger('click')
    await flushPromises()
    expect(wrapper.find('[role="alert"]').exists()).toBe(false)

    // Pre-publish health check shows broken link issue
    const checkBtn = wrapper.findAll('button').find((b) => b.text().includes('Run Check'))
    await checkBtn.trigger('click')
    await flushPromises()
    expect(apiSpy).toHaveBeenCalledWith('/api/v1/articles/check-health', expect.objectContaining({ method: 'POST' }))
    expect(wrapper.text()).toContain('Broken internal link: /docs/missing')
  })
})
