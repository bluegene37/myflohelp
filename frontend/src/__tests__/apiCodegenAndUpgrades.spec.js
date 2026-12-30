// Gene - Dec 30, 2026: Unit and component tests for multi-language API codegen, Contract Audit modal, Schema Index Advisor modal, and federated CommandPalette
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import CommandPalette from '@/components/search/CommandPalette.vue'
import ApiContractAuditModal from '@/components/studio/ApiContractAuditModal.vue'
import SchemaAdvisorModal from '@/components/studio/SchemaAdvisorModal.vue'
import { useAuthStore } from '@/stores/auth'
import { useSearchStore } from '@/stores/search'
import { extractRoutePlaceholders, generateApiSnippet } from '@/utils/apiCodegen'

const pushMock = vi.fn()
vi.mock('vue-router', () => ({
  useRouter: () => ({ push: pushMock })
}))

describe('utils/apiCodegen', () => {
  const sampleEndpoint = {
    http_method: 'POST',
    route: '/api/v2/offline/jobs/{jobId:int}/reschedule',
    auth_mode: 'jwt',
    params: [
      { name: 'X-System-ID', in: 'header', type: 'string', default: 'MYFLODEMO' },
      { name: 'notify', in: 'query', type: 'bool', default: 'true' }
    ],
    body_fields: [
      { name: 'rescheduleGuid', type: 'string', required: true },
      { name: 'returnDate', type: 'string', required: false }
    ],
    sample_request: '{"rescheduleGuid":"abc-123","returnDate":"2026-12-31"}'
  }

  it('extracts typed route placeholders and generates snippets across all 6 client targets', () => {
    expect(extractRoutePlaceholders(sampleEndpoint.route)).toEqual([{ name: 'jobId', type: 'int' }])

    const curl = generateApiSnippet(sampleEndpoint, 'curl', 'https://api.myflo.com.au')
    expect(curl).toContain('curl -X POST "https://api.myflo.com.au/api/v2/offline/jobs/<jobId>/reschedule?notify=true"')
    expect(curl).toContain('X-System-ID: MYFLODEMO')

    const jsFetch = generateApiSnippet(sampleEndpoint, 'fetch', 'https://api.myflo.com.au')
    expect(jsFetch).toContain("await fetch('https://api.myflo.com.au/api/v2/offline/jobs/<jobId>/reschedule?notify=true'")

    const csharp = generateApiSnippet(sampleEndpoint, 'csharp', 'https://api.myflo.com.au')
    expect(csharp).toContain('HttpRequestMessage(HttpMethod.Post')

    const dart = generateApiSnippet(sampleEndpoint, 'dart', 'https://api.myflo.com.au')
    expect(dart).toContain('await dio.request(')

    const py = generateApiSnippet(sampleEndpoint, 'python', 'https://api.myflo.com.au')
    expect(py).toContain('import httpx')

    const ps = generateApiSnippet(sampleEndpoint, 'powershell', 'https://api.myflo.com.au')
    expect(ps).toContain('Invoke-RestMethod -Method POST')
  })
})

describe('studio intelligence modals & federated CommandPalette', () => {
  beforeEach(() => {
    pushMock.mockReset()
    setActivePinia(createPinia())
  })

  it('filters API Contract Audit findings by severity and emits select-endpoint', async () => {
    const wrapper = mount(ApiContractAuditModal, {
      props: {
        open: true,
        audit: {
          health_score: 88,
          summary: {
            total_endpoints: 360,
            verified_usage_count: 290,
            critical_count: 1,
            warning_count: 1,
            anonymous_count: 4
          },
          findings: [
            {
              severity: 'critical',
              kind: 'deprecated_active_callers',
              endpoint_id: 55,
              http_method: 'POST',
              route: '/api/v1/legacy/save',
              message: 'Deprecated endpoint still has 2 verified code reference(s).'
            },
            {
              severity: 'warning',
              kind: 'route_param_mismatch',
              endpoint_id: 77,
              http_method: 'GET',
              route: '/api/v2/jobs/{id}',
              message: 'Route parameter mismatch.'
            }
          ]
        }
      },
      global: { stubs: { Teleport: true } }
    })

    expect(wrapper.text()).toContain('88 / 100')
    const critTab = wrapper.findAll('button').find((b) => b.text().includes('Critical (1)'))
    await critTab.trigger('click')
    expect(wrapper.text()).toContain('/api/v1/legacy/save')
    expect(wrapper.text()).not.toContain('/api/v2/jobs/{id}')

    const inspectBtn = wrapper.findAll('button').find((b) => b.text().includes('Inspect'))
    await inspectBtn.trigger('click')
    expect(wrapper.emitted('select-endpoint')?.[0]).toEqual([55])
  })

  it('renders SQL Index Advisor CREATE NONCLUSTERED INDEX recommendations', async () => {
    const wrapper = mount(SchemaAdvisorModal, {
      props: {
        open: true,
        report: {
          has_sql_sync: true,
          summary: {
            missing_indexes_count: 1,
            xml_only_indexes_count: 0,
            missing_pk_count: 0,
            write_hotspots_count: 0,
            drift_tables_count: 0
          },
          missing_indexes: [
            {
              table_id: 11,
              table_name: 'JobAuditStage',
              column_id: 3,
              column_name: 'ParentJobID',
              db_column_name: 'ParentJobID',
              link_count: 1,
              program_hits: 5,
              exact_lookups: 6,
              range_scans: 2,
              has_sql_fk: true,
              impact_score: 44,
              ddl: 'CREATE NONCLUSTERED INDEX [IX_dJobAuditStage_ParentJobID] ON [dbo].[dJobAuditStage] ([ParentJobID]);'
            }
          ]
        }
      },
      global: { stubs: { Teleport: true } }
    })

    expect(wrapper.text()).toContain('JobAuditStage.ParentJobID')
    expect(wrapper.text()).toContain('CREATE NONCLUSTERED INDEX [IX_dJobAuditStage_ParentJobID]')
  })

  it('displays federated API and Database Map results in CommandPalette for authenticated developers', async () => {
    vi.useFakeTimers()
    try {
      const auth = useAuthStore()
      auth.user = {
        id: 1,
        email: 'dev@myflo.com.au',
        role: 'admin',
        is_super_admin: true,
        audiences: ['public', 'internal', 'developer'],
        menus: { api_catalog: true, schema_map: true, dev_playbook: true },
        permissions: {}
      }
      const search = useSearchStore()
      search.paletteOpen = true
      vi.spyOn(search, 'fuzzySuggest').mockReturnValue([])
      vi.spyOn(search, 'deepSearch').mockResolvedValue({ items: [], took_ms: 2 })
      vi.spyOn(search, 'federatedSearch').mockResolvedValue({
        items: [
          {
            kind: 'api',
            key: 'api:101',
            id: 101,
            title: 'POST /api/v2/offline/jobs/{jobId}/reschedule',
            snippet: 'Reschedule Job',
            badge: 'POST',
            category_name: 'API · V2-OFFLINE',
            route: '/studio/api-catalog?endpoint=101'
          }
        ],
        counts: { articles: 0, apis: 1, tables: 0, programs: 0, playbook: 0 },
        took_ms: 3
      })

      const wrapper = mount(CommandPalette, {
        global: { stubs: { Teleport: true } }
      })

      const input = wrapper.find('input[type="text"]')
      await input.setValue('reschedule')
      vi.advanceTimersByTime(150)
      await flushPromises()

      expect(wrapper.text()).toContain('POST /api/v2/offline/jobs/{jobId}/reschedule')
      await input.trigger('keydown.enter')
      expect(pushMock).toHaveBeenCalledWith('/studio/api-catalog?endpoint=101')
    } finally {
      vi.useRealTimers()
    }
  })
})
