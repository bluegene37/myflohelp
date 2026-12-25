// Gene - Dec, 25, 2026: Vitest spec for SchemaDiffModal history diffing and summary tabs
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import SchemaDiffModal from '@/components/studio/SchemaDiffModal.vue'
import { apiRequest, apiUpload } from '@/services/api'

vi.mock('@/services/api', () => ({
  apiRequest: vi.fn(),
  apiUpload: vi.fn()
}))

describe('SchemaDiffModal', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('auto-loads scan history and compares the latest two digests', async () => {
    apiRequest
      .mockResolvedValueOnce({
        items: [
          { id: 2, label: 'v2', created_at: '2026-12-25T10:00:00Z', tables_count: 3 },
          { id: 1, label: 'v1', created_at: '2026-12-24T10:00:00Z', tables_count: 2 }
        ]
      })
      .mockResolvedValueOnce({
        summary: {
          tables_added: 1,
          tables_removed: 0,
          columns_added: 1,
          columns_removed: 0,
          columns_modified: 0,
          indexes_added: 0,
          indexes_removed: 0,
          programs_added: 1,
          programs_removed: 0,
          links_added: 0,
          links_removed: 0
        },
        tables: {
          added: [{ name: 'Invoices', physical_name: 'tblInvoices', column_count: 1 }],
          removed: []
        },
        columns: {
          added: [{ table_name: 'Orders', column_name: 'OrderStatus', data_type: 'varchar(12)' }],
          removed: [],
          modified: []
        },
        indexes: { added: [], removed: [] },
        programs: {
          added: [{ program_id: 30, name: 'Invoice Sync', folder_name: 'Billing' }],
          removed: []
        },
        links: { added: [], removed: [] }
      })

    const wrapper = mount(SchemaDiffModal, {
      props: { open: true },
      global: { stubs: { Teleport: true } }
    })

    await flushPromises()
    expect(apiRequest).toHaveBeenCalledWith('/api/v1/schema-map/history')
    expect(apiRequest).toHaveBeenCalledWith('/api/v1/schema-map/diff?from_id=1&to_id=2')
    expect(wrapper.text()).toContain('Invoices')

    const colsTab = wrapper.findAll('button').find((b) => b.text().includes('Columns (1)'))
    await colsTab.trigger('click')
    expect(wrapper.text()).toContain('Orders.OrderStatus')
  })

  it('supports comparing active scan against an uploaded snapshot JSON', async () => {
    apiRequest.mockResolvedValueOnce({ items: [{ id: 2, label: 'v2', created_at: '2026-12-25T10:00:00Z', tables_count: 3 }] })
    apiUpload.mockResolvedValueOnce({
      summary: {
        tables_added: 1,
        tables_removed: 0,
        columns_added: 0,
        columns_removed: 0,
        columns_modified: 0,
        indexes_added: 0,
        indexes_removed: 0,
        programs_added: 0,
        programs_removed: 0,
        links_added: 0,
        links_removed: 0
      },
      tables: { added: [{ name: 'NewTable', physical_name: 'tblNew', column_count: 2 }], removed: [] },
      columns: { added: [], removed: [], modified: [] },
      indexes: { added: [], removed: [] },
      programs: { added: [], removed: [] },
      links: { added: [], removed: [] }
    })

    const wrapper = mount(SchemaDiffModal, {
      props: { open: true },
      global: { stubs: { Teleport: true } }
    })
    await flushPromises()

    const uploadModeBtn = wrapper.findAll('button').find((b) => b.text().includes('Uploaded JSON'))
    await uploadModeBtn.trigger('click')

    const input = wrapper.find('input[type="file"]')
    const file = new File(['{"tables":[]}'], 'baseline.json', { type: 'application/json' })
    Object.defineProperty(input.element, 'files', { value: [file] })
    await input.trigger('change')
    await flushPromises()

    expect(apiUpload).toHaveBeenCalledWith('/api/v1/schema-map/diff-upload', expect.any(FormData))
    expect(wrapper.text()).toContain('NewTable')
  })
})
