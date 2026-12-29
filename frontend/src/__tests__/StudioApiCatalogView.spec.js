// Gene - Dec 29, 2026: Component tests for StudioApiCatalogView categorized API Reference and parameter inspector
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import StudioApiCatalogView from '@/views/StudioApiCatalogView.vue'
import { apiRequest } from '@/services/api'

vi.mock('@/services/api', () => ({
  apiRequest: vi.fn(),
  setUnauthorizedHandler: vi.fn()
}))

const SAMPLE_LIST = {
  items: [
    {
      id: 101,
      slug: 'post-api-v2-offline-jobs-jobid-reschedule',
      http_method: 'POST',
      route: '/api/v2/offline/jobs/{jobId:int}/reschedule',
      title: 'Reschedule Job',
      category: 'offline-sync',
      category_name: 'Offline Mobile Sync (V2)',
      api_group: 'v2-offline',
      api_group_label: 'V2 Offline',
      controller_name: 'OfflineJobLifecycleController',
      action_name: 'RescheduleJob',
      source_file: 'V2Controller/Offline/OfflineJobLifecycleController.cs',
      auth_mode: 'jwt',
      summary: 'Reschedules a job for the V2 offline mobile app using OfflineRescheduleJobRequest.',
      body_schema_name: 'OfflineRescheduleJobRequest',
      param_count: 4,
      body_field_count: 2,
      status_codes: [200, 400],
      tags: ['v2-offline', 'offline-sync', 'post'],
      is_deprecated: false,
      is_builtin: true,
      is_custom_edited: false,
      edit_version: 1
    },
    {
      id: 102,
      slug: 'get-api-v2-scheduler-bootstrap',
      http_method: 'GET',
      route: '/api/v2/scheduler/bootstrap',
      title: 'Bootstrap',
      category: 'job-scheduler',
      category_name: 'Job Scheduler (V2)',
      api_group: 'v2-scheduler',
      api_group_label: 'V2 Scheduler',
      controller_name: 'JobSchedulerV2Controller',
      action_name: 'Bootstrap',
      source_file: 'V2Controller/Scheduler/JobSchedulerV2Controller.cs',
      auth_mode: 'jwt',
      summary: 'Loads bootstrap data for Job Scheduler v2.',
      body_schema_name: '',
      param_count: 4,
      body_field_count: 0,
      status_codes: [200, 403],
      tags: ['v2-scheduler', 'get'],
      is_deprecated: false,
      is_builtin: true,
      is_custom_edited: false,
      edit_version: 1
    }
  ],
  total: 2,
  all_total: 2,
  categories: [
    {
      slug: 'offline-sync',
      name: 'Offline Mobile Sync (V2)',
      icon: 'WifiOff',
      description: 'Offline-first Flutter app endpoints.',
      sort_order: 40,
      count: 1
    },
    {
      slug: 'job-scheduler',
      name: 'Job Scheduler (V2)',
      icon: 'CalendarRange',
      description: 'Job Scheduler v2 preview endpoints.',
      sort_order: 30,
      count: 1
    }
  ],
  group_counts: { 'v2-offline': 1, 'v2-scheduler': 1 },
  method_counts: { POST: 1, GET: 1 },
  auth_counts: { jwt: 2 },
  controllers: ['JobSchedulerV2Controller', 'OfflineJobLifecycleController'],
  can_manage: true,
  scan_enabled: true,
  default_source_dir: 'C:\\myFloAPI'
}

const SAMPLE_DETAIL_101 = {
  ...SAMPLE_LIST.items[0],
  usage_notes: 'Idempotent mutation: safely retries without creating duplicates.',
  params: [
    { name: 'Authorization', in: 'header', type: 'string', required: true, default: '', description: 'JWT Bearer access token.' },
    { name: 'X-System-ID', in: 'header', type: 'string', required: true, default: '', description: 'Tenant system ID.' },
    { name: 'jobId', in: 'route', type: 'int', required: true, default: '', description: 'Target job ID.' }
  ],
  body_fields: [
    { name: 'rescheduleGuid', type: 'string', required: true, nullable: false, default: '', description: 'Client idempotency GUID.' },
    { name: 'returnDate', type: 'string', required: false, nullable: true, default: '', description: 'Next scheduled date.' }
  ],
  sample_request: '{\n  "rescheduleGuid": "00000000-0000-0000-0000-000000000000",\n  "returnDate": "2026-01-15"\n}',
  response_shape: 'APIResponseModel JSON ({ status, message, data })',
  curl_example: 'curl -X POST "https://<api-host>/api/v2/offline/jobs/<jobId>/reschedule"'
}

describe('views/StudioApiCatalogView', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    setActivePinia(createPinia())
    apiRequest.mockImplementation(async (path) => {
      if (path.startsWith('/api/v1/api-catalog/101')) return SAMPLE_DETAIL_101
      if (path.startsWith('/api/v1/api-catalog')) return SAMPLE_LIST
      return {}
    })
  })

  it('renders categorized endpoints and displays headers, route params, body DTO fields, and cURL example', async () => {
    const wrapper = mount(StudioApiCatalogView, {
      global: {
        stubs: {
          RouterLink: true,
          Teleport: true,
          RecordHistoryDrawer: true,
          ConfirmDialog: true
        }
      }
    })
    await flushPromises()

    expect(wrapper.text()).toContain('API Reference')
    expect(wrapper.text()).toContain('Offline Mobile Sync (V2)')
    expect(wrapper.text()).toContain('Job Scheduler (V2)')
    expect(wrapper.text()).toContain('/api/v2/offline/jobs/{jobId:int}/reschedule')
    expect(wrapper.text()).toContain('OfflineRescheduleJobRequest')
    expect(wrapper.text()).toContain('Authorization')
    expect(wrapper.text()).toContain('X-System-ID')
    expect(wrapper.text()).toContain('rescheduleGuid')
    expect(wrapper.text()).toContain('Idempotent mutation')
    expect(wrapper.text()).toContain('curl -X POST')

    // Switch Request Body panel to Sample JSON tab
    const jsonBtn = wrapper.findAll('button').find((b) => b.text().trim() === 'Sample JSON')
    expect(jsonBtn).toBeTruthy()
    await jsonBtn.trigger('click')
    expect(wrapper.text()).toContain('"rescheduleGuid"')

    // Open New Endpoint modal
    const newBtn = wrapper.findAll('button').find((b) => b.text().includes('New Endpoint'))
    expect(newBtn).toBeTruthy()
    await newBtn.trigger('click')
    expect(wrapper.text()).toContain('Add API Endpoint')

    wrapper.unmount()
  })
})
