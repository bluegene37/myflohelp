// Gene - Dec 26, 2026: Component tests for StudioBrokerMonitorView live feed, synchronized filtering, and inspector drawer
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import StudioBrokerMonitorView from '@/views/StudioBrokerMonitorView.vue'
import * as api from '@/services/api'

const RouterLinkStub = {
  props: ['to'],
  template: '<a :href="typeof to === \'string\' ? to : \'\'"><slot /></a>'
}

const StudioChartStub = {
  props: ['type', 'data', 'options', 'heightClass', 'ariaLabel'],
  template: '<div class="studio-chart-stub" :data-datasets="data?.datasets?.length || 0"></div>'
}

function makeSnapshot() {
  return {
    fetched_at: '2026-12-26T07:20:00Z',
    source_url: 'http://192.168.100.70:58801',
    upstream_latency_ms: 84,
    cached: false,
    stale: false,
    upstream_warning: '',
    summary: {
      failed_count: 1,
      in_use_count: 1,
      in_progress_count: 1,
      long_count: 1,
      auto_batch_count: 2,
      latest_count: 1,
      attention_count: 3,
      longest_in_progress_sec: 15,
      longest_request_sec: 22,
      current_rpm: 48,
      peak_rpm: 92,
      avg_rpm: 38.5,
      total_window_requests: 4200,
      server_count: 2,
      unique_apps: ['ETS-WA', 'HKI', 'WaterBrothers', 'myFloDemo'],
      health_state: 'critical'
    },
    servers: [
      {
        server_name: 'myfloweb19',
        server_fqdn: 'myfloweb19.myflo.enets.local',
        role: 'web',
        in_progress: 1,
        failed: 1,
        in_use: 0,
        long: 1,
        auto_batch: 0,
        latest_count: 0,
        latest_rpm: 30,
        peak_rpm: 60,
        avg_rpm: 24.0,
        total_window_requests: 2800,
        max_elapsed_sec: 22,
        status: 'critical'
      },
      {
        server_name: 'myflobatch3',
        server_fqdn: 'myflobatch3.myflo.enets.local',
        role: 'batch',
        in_progress: 0,
        failed: 0,
        in_use: 1,
        long: 0,
        auto_batch: 2,
        latest_count: 1,
        latest_rpm: 18,
        peak_rpm: 32,
        avg_rpm: 14.5,
        total_window_requests: 1400,
        max_elapsed_sec: 0,
        status: 'critical'
      }
    ],
    traffic: {
      minutes: ['2026-12-26T18:18:00', '2026-12-26T18:19:00'],
      total_per_minute: [36, 48],
      series: [
        {
          server_name: 'myfloweb19',
          server_fqdn: 'myfloweb19.myflo.enets.local',
          counts: [22, 30],
          total_requests: 52,
          latest_rpm: 30,
          peak_rpm: 30,
          avg_rpm: 26.0
        },
        {
          server_name: 'myflobatch3',
          server_fqdn: 'myflobatch3.myflo.enets.local',
          counts: [14, 18],
          total_requests: 32,
          latest_rpm: 18,
          peak_rpm: 18,
          avg_rpm: 16.0
        }
      ]
    },
    buckets: {
      failed: [
        {
          bucket: 'failed',
          submitted_at: '2026-12-26T18:18:22',
          app_name: 'WaterBrothers',
          prog_name: 'GetFormSummary',
          server_name: 'myfloweb19',
          server_fqdn: 'myfloweb19.myflo.enets.local',
          status: 'FAILED',
          elapsed_sec: 4,
          response_text: 'INF-APP-NOT-FOUND'
        }
      ],
      inUse: [
        {
          bucket: 'inUse',
          submitted_at: '2026-12-26T18:17:05',
          app_name: 'ETS-WA',
          prog_name: 'AutoBatchRequester',
          server_name: 'myflobatch3',
          server_fqdn: 'myflobatch3.myflo.enets.local',
          status: 'FAILED',
          elapsed_sec: 0,
          response_text: 'INF-APP-IN-USE'
        }
      ],
      inProgress: [
        {
          bucket: 'inProgress',
          submitted_at: '2026-12-26T18:19:02',
          app_name: 'HKI',
          prog_name: 'SYSWebListReportQuestions',
          server_name: 'myfloweb19',
          server_fqdn: 'myfloweb19.myflo.enets.local',
          status: 'IN_PROGRESS',
          elapsed_sec: 15,
          response_text: ''
        }
      ],
      long: [
        {
          bucket: 'long',
          submitted_at: '2026-12-26T18:18:50',
          app_name: 'HKI',
          prog_name: 'SYSWebListReportQuestions',
          server_name: 'myfloweb19',
          server_fqdn: 'myfloweb19.myflo.enets.local',
          status: 'IN_PROGRESS',
          elapsed_sec: 22,
          response_text: ''
        }
      ],
      autoBatch: [
        {
          bucket: 'autoBatch',
          submitted_at: '2026-12-26T18:19:14',
          app_name: 'myFloDemo',
          prog_name: 'AutoBatchRequester',
          server_name: 'myflobatch3',
          server_fqdn: 'myflobatch3.myflo.enets.local',
          status: 'DONE',
          elapsed_sec: 1,
          response_text: '-OK'
        }
      ],
      latest: [
        {
          bucket: 'latest',
          submitted_at: '2026-12-26T18:19:15',
          app_name: 'myFloDemo',
          prog_name: 'AutoBatchRequester',
          server_name: 'myflobatch3',
          server_fqdn: 'myflobatch3.myflo.enets.local',
          status: 'DONE',
          elapsed_sec: 1,
          response_text: '-OK'
        }
      ]
    }
  }
}

describe('views/StudioBrokerMonitorView', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  it('renders live KPIs, synchronizes server filtering with chart, and opens inspector with graceful 500 fallback', async () => {
    const requestedUrls = []
    vi.spyOn(api, 'apiRequest').mockImplementation(async (path) => {
      requestedUrls.push(path)
      if (path.startsWith('/api/v1/broker-monitor/snapshot')) {
        return makeSnapshot()
      }
      if (path.startsWith('/api/v1/broker-monitor/details')) {
        return {
          app_name: 'WaterBrothers',
          server: 'myfloweb19',
          available: false,
          upstream_status: 500,
          message: 'Upstream /api/Wrapper/GetBrokerDetails returned HTTP 500.',
          items: []
        }
      }
      return {}
    })

    const wrapper = mount(StudioBrokerMonitorView, {
      global: {
        stubs: {
          RouterLink: RouterLinkStub,
          StudioChart: StudioChartStub,
          Teleport: true
        }
      }
    })
    await flushPromises()

    expect(wrapper.text()).toContain('Broker Monitor')
    expect(wrapper.text()).toContain('Failures Detected')
    expect(wrapper.text()).toContain('WaterBrothers')
    expect(wrapper.text()).toContain('ETS-WA')
    expect(wrapper.find('.studio-chart-stub').attributes('data-datasets')).toBe('2')

    // Click myfloweb19 chip to synchronize chart and tables to that server
    const web19Chip = wrapper.findAll('button').find((b) => b.text().includes('myfloweb19') && b.text().includes('30/m'))
    expect(web19Chip).toBeTruthy()
    await web19Chip.trigger('click')
    await flushPromises()

    expect(wrapper.find('.studio-chart-stub').attributes('data-datasets')).toBe('1')
    expect(wrapper.text()).toContain('Focused: myfloweb19')
    expect(wrapper.text()).toContain('WaterBrothers')
    expect(wrapper.text()).not.toContain('AutoBatchRequester')

    // Click WaterBrothers row to open Inspector Drawer and verify graceful 500 fallback + diagnostic SQL
    const wbRowBtn = wrapper.findAll('button').find((b) => b.text().includes('WaterBrothers') && b.text().includes('GetFormSummary'))
    await wbRowBtn.trigger('click')
    await flushPromises()

    expect(requestedUrls.some((u) => u.includes('/api/v1/broker-monitor/details?app_name=WaterBrothers&server=myfloweb19'))).toBe(true)
    expect(wrapper.text()).toContain('Engine wrapper unavailable')
    expect(wrapper.text()).toContain("WHERE rqsAppName = 'WaterBrothers'")

    // Force refresh button triggers ?force=true
    const refreshBtn = wrapper.findAll('button').find((b) => b.text().trim() === 'Refresh')
    await refreshBtn.trigger('click')
    await flushPromises()
    expect(requestedUrls.some((u) => u === '/api/v1/broker-monitor/snapshot?force=true')).toBe(true)

    wrapper.unmount()
  })
})
