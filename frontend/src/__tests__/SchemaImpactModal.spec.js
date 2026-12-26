// Gene - Dec, 25, 2026: Vitest spec for SchemaImpactModal blast-radius report, write filtering, and CSV/JSON export
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import SchemaImpactModal from '@/components/studio/SchemaImpactModal.vue'
import { apiRequest } from '@/services/api'

vi.mock('@/services/api', () => ({
  apiRequest: vi.fn()
}))

const SAMPLE_REPORT = {
  target_type: 'column',
  target: { table_id: 1, table_name: 'Orders', id: 2, name: 'CustCode' },
  risk_level: 'medium',
  summary: {
    direct_programs: 2,
    write_programs: 1,
    read_programs: 1,
    connected_links: 1,
    sql_tasks: 1,
    upstream_callers: 1
  },
  direct_programs: [
    { program_id: 10, name: 'Order Entry', folder_name: 'Sales', roles: ['select', 'update'], access_modes: ['W'], is_write: true, task_count: 1 },
    { program_id: 11, name: 'Order Viewer', folder_name: 'Sales', roles: ['select'], access_modes: ['R'], is_write: false, task_count: 1 }
  ],
  upstream_callers: [
    { program_id: 20, name: 'Dispatch Launcher', folder_name: 'Sales', depth: 1, calls_program_id: 10, calls_program_name: 'Order Entry', call_kind: 'call_prog' }
  ],
  connected_links: [
    { id: 1, direction: 'outgoing', from_table: 'Orders', from_column: 'CustCode', to_table: 'Customers', to_column: 'CustCode', link_type: 'unipaas', confidence: 'high', evidence_count: 1 }
  ],
  sql_tasks: [
    { program_id: 10, program_name: 'Order Entry', task_path: '1', task_name: 'Order Entry' }
  ]
}

describe('SchemaImpactModal', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    global.URL.createObjectURL = vi.fn(() => 'blob:mock')
    global.URL.revokeObjectURL = vi.fn()
  })

  it('loads column impact report, filters write-only programs, and exports CSV/JSON without Markdown', async () => {
    apiRequest.mockResolvedValueOnce(SAMPLE_REPORT)

    const wrapper = mount(SchemaImpactModal, {
      props: { open: true, tableId: 1, columnId: 2, title: 'Orders.CustCode' },
      global: { stubs: { Teleport: true } }
    })

    await flushPromises()
    expect(apiRequest).toHaveBeenCalledWith('/api/v1/schema-map/tables/1/columns/2/impact')
    expect(wrapper.text()).toContain('medium risk')
    expect(wrapper.text()).toContain('Order Entry')
    expect(wrapper.text()).toContain('Order Viewer')
    expect(wrapper.text()).not.toContain('Markdown')

    // Toggle write-only filter
    const writeOnlyBox = wrapper.find('input[type="checkbox"]')
    await writeOnlyBox.setValue(true)
    expect(wrapper.text()).toContain('Order Entry')
    expect(wrapper.text()).not.toContain('Order Viewer')

    // Switch to Upstream Callers tab
    const callersTab = wrapper.findAll('button').find((b) => b.text().includes('Upstream Callers (1)'))
    await callersTab.trigger('click')
    expect(wrapper.text()).toContain('Dispatch Launcher')
    expect(wrapper.text()).toContain('Hop 1')

    // Trigger CSV and JSON export buttons
    await wrapper.find('[data-testid="export-impact-csv"]').trigger('click')
    await wrapper.find('[data-testid="export-impact-json"]').trigger('click')
    expect(global.URL.createObjectURL).toHaveBeenCalledTimes(2)
  })

  // Gene - Dec 26, 2026: Verify CSV formula injection neutralization and Escape close handling
  it('neutralizes CSV formula prefixes and closes on Escape', async () => {
    const origBlob = global.Blob
    const capturedBlobs = []
    global.Blob = function MockBlob(parts, opts) {
      capturedBlobs.push({ text: parts.join(''), type: opts?.type })
      return new origBlob(parts, opts)
    }
    try {
      apiRequest.mockResolvedValueOnce({
        ...SAMPLE_REPORT,
        direct_programs: [
          {
            program_id: 99,
            name: '=CMD|\' /C calc\'!A0',
            folder_name: '+Dangerous',
            roles: ['update'],
            access_modes: ['W'],
            is_write: true,
            task_count: 1
          }
        ]
      })

      const wrapper = mount(SchemaImpactModal, {
        props: { open: true, tableId: 1, columnId: 2, title: 'Orders.CustCode' },
        global: { stubs: { Teleport: true } }
      })
      await flushPromises()

      await wrapper.find('[data-testid="export-impact-csv"]').trigger('click')
      expect(capturedBlobs.length).toBe(1)
      expect(capturedBlobs[0].text).toContain("'=CMD|")
      expect(capturedBlobs[0].text).toContain("'+Dangerous")

      window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
      expect(wrapper.emitted('close')).toBeTruthy()
      wrapper.unmount()
    } finally {
      global.Blob = origBlob
    }
  })
})
