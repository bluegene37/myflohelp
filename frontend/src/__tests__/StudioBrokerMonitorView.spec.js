// Gene - Dec 26, 2026: Component tests for StudioBrokerMonitorView multi-chart modes (Diff, Uptime, Load, Apps), multi-server picker, compare view, and inspector drawer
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
  template: '<div class="studio-chart-stub" :data-type="type" :data-datasets="data?.datasets?.length || 0" :data-points="data?.labels?.length || 0"></div>'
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
        active_minutes: 4,
        total_minutes: 4,
        uptime_pct: 100.0,
        last_active_minute: '2026-12-26T18:19:00',
        silent_minutes_trailing: 0,
        delta_rpm: 8,
        trend_pct: 25.0,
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
        active_minutes: 3,
        total_minutes: 4,
        uptime_pct: 75.0,
        last_active_minute: '2026-12-26T18:19:00',
        silent_minutes_trailing: 0,
        delta_rpm: -4,
        trend_pct: -12.5,
        status: 'critical'
      }
    ],
    traffic: {
      minutes: [
        '2026-12-26T18:16:00',
        '2026-12-26T18:17:00',
        '2026-12-26T18:18:00',
        '2026-12-26T18:19:00'
      ],
      total_per_minute: [14, 32, 44, 48],
      series: [
        {
          server_name: 'myfloweb19',
          server_fqdn: 'myfloweb19.myflo.enets.local',
          counts: [14, 18, 22, 30],
          total_requests: 84,
          latest_rpm: 30,
          peak_rpm: 30,
          avg_rpm: 21.0
        },
        {
          server_name: 'myflobatch3',
          server_fqdn: 'myflobatch3.myflo.enets.local',
          counts: [0, 14, 22, 18],
          total_requests: 54,
          latest_rpm: 18,
          peak_rpm: 22,
          avg_rpm: 13.5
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
    localStorage.removeItem('myflo_broker_chart_time_format')
  })

  it('switches across Traffic, Up/Down Diff, Server Uptime, Load Share, Top Apps, and Compare 2 Charts with host filtering', async () => {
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
    expect(wrapper.find('.studio-chart-stub').attributes('data-datasets')).toBe('2')

    // Switch to Up / Down Diff chart and verify diverging bar chart + surge/drop badges
    const diffTab = wrapper.findAll('button[role="tab"]').find((b) => b.text().includes('Up / Down Diff'))
    expect(diffTab).toBeTruthy()
    await diffTab.trigger('click')
    await flushPromises()
    expect(wrapper.find('.studio-chart-stub').attributes('data-type')).toBe('bar')
    expect(wrapper.text()).toContain('Max +18')

    // Switch diff sub-mode to This Hr vs Prev Hr
    const periodBtn = wrapper.findAll('button').find((b) => b.text().includes('This Hr vs Prev Hr'))
    await periodBtn.trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('Comparing latest 2m vs previous 2m')

    // Switch to Server Uptime Heartbeat timeline
    const uptimeTab = wrapper.findAll('button[role="tab"]').find((b) => b.text().includes('Server Uptime'))
    await uptimeTab.trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('100% active')
    expect(wrapper.text()).toContain('75% active')

    // Switch to Load Share Doughnut
    const loadTab = wrapper.findAll('button[role="tab"]').find((b) => b.text().includes('Load Share'))
    await loadTab.trigger('click')
    await flushPromises()
    expect(wrapper.find('.studio-chart-stub').attributes('data-type')).toBe('bar')
    const shareBtn = wrapper.findAll('button').find((b) => b.text().trim() === 'Fleet Share')
    await shareBtn.trigger('click')
    await flushPromises()
    expect(wrapper.find('.studio-chart-stub').attributes('data-type')).toBe('doughnut')

    // Switch back to Traffic and toggle Compare 2 Charts side-by-side mode
    const trafficTab = wrapper.findAll('button[role="tab"]').find((b) => b.text().trim() === 'Traffic')
    await trafficTab.trigger('click')
    await flushPromises()

    const compareBtn = wrapper.findAll('button').find((b) => b.text().includes('Compare 2 Charts'))
    await compareBtn.trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('Chart A')
    expect(wrapper.text()).toContain('Chart B')
    expect(wrapper.findAll('.studio-chart-stub').length).toBe(2)

    // Exit compare mode and select Web preset to synchronize chart + request workspace
    const singleBtn = wrapper.findAll('button').find((b) => b.text().includes('Single Chart View'))
    await singleBtn.trigger('click')
    await flushPromises()

    const webPreset = wrapper.findAll('button').find((b) => b.text().includes('Web (1)'))
    await webPreset.trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('1 of 2 selected')
    expect(wrapper.find('.studio-chart-stub').attributes('data-datasets')).toBe('1')
    expect(wrapper.text()).toContain('WaterBrothers')
    expect(wrapper.text()).not.toContain('AutoBatchRequester')

    // Open Request & Engine Inspector Drawer and verify graceful 500 fallback + diagnostic SQL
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

  // Gene - Dec 26, 2026: Verify 24 hr / 12 hr time axis option at the bottom of time-based charts
  it('toggles chart bottom time axis between 24 hr and 12 hr AM/PM across Traffic, Diff, Heartbeat, and Compare charts', async () => {
    const snap = makeSnapshot()
    snap.traffic.minutes = [
      '2026-12-26T00:05:00',
      '2026-12-26T12:00:00',
      '2026-12-26T18:18:00',
      '2026-12-26T23:59:00'
    ]
    vi.spyOn(api, 'apiRequest').mockResolvedValue(snap)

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

    // Gene - Dec 26, 2026: Defaults to 24 hr clock format
    expect(wrapper.findComponent(StudioChartStub).props('data').labels).toEqual([
      '00:05',
      '12:00',
      '18:18',
      '23:59'
    ])
    expect(wrapper.text()).toContain('00:05 to 23:59')

    // Gene - Dec 26, 2026: Click 12 hr toggle at the bottom of the chart
    const btn12h = wrapper.findAll('button').find((b) => b.text().trim() === '12 hr')
    expect(btn12h).toBeTruthy()
    await btn12h.trigger('click')
    await flushPromises()

    expect(wrapper.findComponent(StudioChartStub).props('data').labels).toEqual([
      '12:05 AM',
      '12:00 PM',
      '6:18 PM',
      '11:59 PM'
    ])
    expect(wrapper.text()).toContain('12:05 AM to 11:59 PM')
    expect(localStorage.getItem('myflo_broker_chart_time_format')).toBe('12h')

    // Gene - Dec 26, 2026: Diff chart and its callout badge also reflect 12 hr formatting
    const diffTab = wrapper.findAll('button[role="tab"]').find((b) => b.text().includes('Up / Down Diff'))
    await diffTab.trigger('click')
    await flushPromises()
    expect(wrapper.findComponent(StudioChartStub).props('data').labels).toEqual([
      '12:00 PM',
      '6:18 PM',
      '11:59 PM'
    ])
    expect(wrapper.text()).toContain('12:00 PM')

    // Gene - Dec 26, 2026: Heartbeat uptime endpoints use 12 hr formatting
    const uptimeTab = wrapper.findAll('button[role="tab"]').find((b) => b.text().includes('Server Uptime'))
    await uptimeTab.trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('12:05 AM')
    expect(wrapper.text()).toContain('11:59 PM')

    // Gene - Dec 26, 2026: Non-time charts (Load Share) hide the bottom time format toggle
    const loadTab = wrapper.findAll('button[role="tab"]').find((b) => b.text().includes('Load Share'))
    await loadTab.trigger('click')
    await flushPromises()
    expect(wrapper.find('[aria-label="Chart time format"]').exists()).toBe(false)

    // Gene - Dec 26, 2026: Compare 2 Charts syncs 12 hr / 24 hr across Chart A and Chart B
    const trafficTab = wrapper.findAll('button[role="tab"]').find((b) => b.text().trim() === 'Traffic')
    await trafficTab.trigger('click')
    await flushPromises()
    const compareBtn = wrapper.findAll('button').find((b) => b.text().includes('Compare 2 Charts'))
    await compareBtn.trigger('click')
    await flushPromises()

    const charts = wrapper.findAllComponents(StudioChartStub)
    expect(charts.length).toBe(2)
    expect(charts[0].props('data').labels[0]).toBe('12:05 AM')
    expect(charts[1].props('data').labels[0]).toBe('12:00 PM')

    // Gene - Dec 26, 2026: Toggling back to 24 hr on Chart A updates both charts
    const btn24h = wrapper.findAll('button').find((b) => b.text().trim() === '24 hr')
    await btn24h.trigger('click')
    await flushPromises()
    expect(wrapper.findAllComponents(StudioChartStub)[0].props('data').labels[0]).toBe('00:05')
    expect(wrapper.findAllComponents(StudioChartStub)[1].props('data').labels[0]).toBe('12:00')
    expect(localStorage.getItem('myflo_broker_chart_time_format')).toBe('24h')

    wrapper.unmount()
  })

  // Gene - Dec, 26, 2026: verify Traffic defaults to gradient Lines and can switch to Stacked fill
  it('defaults Traffic chart to gradient Lines and switches to Stacked fill on click', async () => {
    vi.spyOn(api, 'apiRequest').mockResolvedValue(makeSnapshot())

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

    const chart = wrapper.findComponent(StudioChartStub)
    const defaultDataset = chart.props('data').datasets[0]
    expect(chart.props('options').scales.y.stacked).toBe(false)
    expect(defaultDataset.fill).toBe(true)
    expect(typeof defaultDataset.backgroundColor).toBe('function')

    // Fallback returns top rgba when chartArea is not ready yet
    expect(defaultDataset.backgroundColor({ chart: {} })).toMatch(/^rgba\(\d+, \d+, \d+, 0\.28\)$/)

    // When chartArea exists, creates a top-to-bottom vertical gradient fading to 0 alpha
    const stops = []
    const fakeGrad = { addColorStop: (offset, color) => stops.push([offset, color]) }
    const createLinearGradient = vi.fn(() => fakeGrad)
    const result = defaultDataset.backgroundColor({
      chart: {
        chartArea: { top: 10, bottom: 210 },
        ctx: { createLinearGradient }
      }
    })
    expect(result).toBe(fakeGrad)
    expect(createLinearGradient).toHaveBeenCalledWith(0, 10, 0, 210)
    expect(stops[0][0]).toBe(0)
    expect(stops[0][1]).toMatch(/^rgba\(\d+, \d+, \d+, 0\.28\)$/)
    expect(stops[1][0]).toBe(1)
    expect(stops[1][1]).toMatch(/^rgba\(\d+, \d+, \d+, 0\)$/)

    // Clicking Stacked enables stacked y-axis and solid translucent area fill
    const stackedBtn = wrapper.findAll('button').find((b) => b.text().trim() === 'Stacked')
    expect(stackedBtn).toBeTruthy()
    await stackedBtn.trigger('click')
    await flushPromises()

    const stackedChart = wrapper.findComponent(StudioChartStub)
    expect(stackedChart.props('options').scales.y.stacked).toBe(true)
    expect(stackedChart.props('data').datasets[0].fill).toBe(true)
    expect(typeof stackedChart.props('data').datasets[0].backgroundColor).toBe('string')
    expect(stackedChart.props('data').datasets[0].backgroundColor).toMatch(/^rgba\(\d+, \d+, \d+, 0\.55\)$/)

    wrapper.unmount()
  })

  // Gene - Dec 27, 2026: Verify all 6 Broker Monitor tables render immediately with live alerts, Hide Empty toggle, and Expand/Collapse
  it('shows all 6 scrollable request tables with alert highlights by default and supports Hide Empty and Expand/Collapse', async () => {
    const snap = makeSnapshot()
    snap.buckets.latest = Array.from({ length: 25 }, (_, i) => ({
      bucket: 'latest',
      submitted_at: `2026-12-26T18:${String(10 + Math.floor(i / 2)).padStart(2, '0')}:${String((i * 17) % 60).padStart(2, '0')}`,
      app_name: `LatestApp${i + 1}`,
      prog_name: `RunReport${i + 1}`,
      server_name: 'myflobatch3',
      server_fqdn: 'myflobatch3.myflo.enets.local',
      status: 'DONE',
      elapsed_sec: 1,
      response_text: '-OK'
    }))
    vi.spyOn(api, 'apiRequest').mockResolvedValue(snap)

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

    // Gene - Dec 27, 2026: All 6 separate tables render immediately without clicking
    const panels = wrapper.findAll('[data-table-panel]')
    expect(panels.length).toBe(6)
    expect(panels.map((p) => p.attributes('data-table-panel'))).toEqual([
      'failed',
      'inUse',
      'inProgress',
      'long',
      'autoBatch',
      'latest'
    ])
    expect(wrapper.findAll('[data-table-panel] table').length).toBe(6)

    // Gene - Dec 27, 2026: Active failures, contention, long requests, and batch activity show clear status signals
    const failedPanel = wrapper.find('[data-table-panel="failed"]')
    expect(failedPanel.attributes('data-alert')).toBe('true')
    expect(failedPanel.text()).toContain('Action Needed')
    expect(failedPanel.text()).toContain('WaterBrothers')

    const inUsePanel = wrapper.find('[data-table-panel="inUse"]')
    expect(inUsePanel.attributes('data-alert')).toBe('true')
    expect(inUsePanel.text()).toContain('Contention')
    expect(inUsePanel.text()).toContain('ETS-WA')

    const longPanel = wrapper.find('[data-table-panel="long"]')
    expect(longPanel.attributes('data-alert')).toBe('true')
    expect(longPanel.text()).toContain('Slow • Max 22s')

    const autoBatchPanel = wrapper.find('[data-table-panel="autoBatch"]')
    expect(autoBatchPanel.text()).toContain('Batch Active')
    expect(autoBatchPanel.text()).toContain('myFloDemo')
    expect(autoBatchPanel.text()).toContain('AutoBatchRequester')

    // Gene - Dec 27, 2026: All 25 Latest rows are immediately scrollable in compact container
    const latestPanel = wrapper.find('[data-table-panel="latest"]')
    expect(latestPanel.findAll('tbody tr').length).toBe(25)
    expect(latestPanel.text()).toContain('LatestApp25')
    expect(latestPanel.attributes('data-expanded')).toBe('false')
    expect(latestPanel.html()).toContain('max-h-[300px]')

    // Gene - Dec 27, 2026: Clicking Expand widens and uncaps the table; clicking Collapse restores compact scroll
    const expandBtn = latestPanel.findAll('button').find((b) => b.text().trim() === 'Expand')
    expect(expandBtn).toBeTruthy()
    await expandBtn.trigger('click')
    await flushPromises()

    expect(latestPanel.attributes('data-expanded')).toBe('true')
    expect(latestPanel.classes()).toContain('xl:col-span-2')
    expect(latestPanel.html()).not.toContain('max-h-[300px]')
    expect(latestPanel.text()).toContain('Collapse')

    const collapseBtn = latestPanel.findAll('button').find((b) => b.text().trim() === 'Collapse')
    await collapseBtn.trigger('click')
    await flushPromises()

    expect(latestPanel.attributes('data-expanded')).toBe('false')
    expect(latestPanel.classes()).not.toContain('xl:col-span-2')
    expect(latestPanel.html()).toContain('max-h-[300px]')

    // Gene - Dec 27, 2026: Hide Empty filters out empty tables when a host filter leaves some buckets empty
    const webPreset = wrapper.findAll('button').find((b) => b.text().includes('Web (1)'))
    await webPreset.trigger('click')
    await flushPromises()
    expect(wrapper.findAll('[data-table-panel]').length).toBe(6)

    const hideEmptyBtn = wrapper.findAll('button').find((b) => b.text().trim() === 'Hide Empty')
    await hideEmptyBtn.trigger('click')
    await flushPromises()
    expect(wrapper.findAll('[data-table-panel]').map((p) => p.attributes('data-table-panel'))).toEqual([
      'failed',
      'inProgress',
      'long'
    ])

    wrapper.unmount()
  })

  // Gene - Dec 27, 2026: Verify top-bar Alert Pill, Cause Drawer with offending requests, and adding + saving a new rule via Rules Manager
  it('shows top-bar Alert Pill, opens Cause Drawer on click, and saves a newly added rule via PUT /api/v1/broker-monitor/rules', async () => {
    const snap = makeSnapshot()
    snap.buckets.failed = [
      {
        bucket: 'failed',
        submitted_at: '2026-12-27T00:05:00',
        app_name: 'WaterBrothers',
        prog_name: 'GetFormSummary',
        server_name: 'myfloweb19',
        server_fqdn: 'myfloweb19.myflo.enets.local',
        status: 'FAILED',
        elapsed_sec: 0,
        response_text: 'INF-APP-NOT-FOUND'
      },
      {
        bucket: 'failed',
        submitted_at: '2026-12-27T00:05:04',
        app_name: 'WaterBrothers',
        prog_name: 'SaveJobForm',
        server_name: 'myfloweb19',
        server_fqdn: 'myfloweb19.myflo.enets.local',
        status: 'FAILED',
        elapsed_sec: 0,
        response_text: 'INF-APP-NOT-FOUND'
      }
    ]
    snap.buckets.long = [
      {
        bucket: 'long',
        submitted_at: '2026-12-27T00:00:10',
        app_name: 'HKI',
        prog_name: 'HeavyExport',
        server_name: 'myfloweb19',
        server_fqdn: 'myfloweb19.myflo.enets.local',
        status: 'IN_PROGRESS',
        elapsed_sec: 1600,
        response_text: ''
      }
    ]

    let savedPayload = null
    vi.spyOn(api, 'apiRequest').mockImplementation(async (path, opts) => {
      if (path.startsWith('/api/v1/broker-monitor/snapshot')) {
        return snap
      }
      if (path === '/api/v1/broker-monitor/rules' && (!opts?.method || opts.method === 'GET')) {
        return {}
      }
      if (path === '/api/v1/broker-monitor/rules' && opts?.method === 'PUT') {
        savedPayload = opts.body
        return { ...opts.body, is_default: false, updated_at: '2026-12-27T00:10:00Z' }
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

    // Gene - Dec 27, 2026: Top-bar Alert Pill lights up with critical & warning counts and opens the Cause Drawer when clicked
    const pill = wrapper.find('[data-broker-alert-pill]')
    expect(pill.exists()).toBe(true)
    expect(pill.text()).toContain('1 Critical')
    expect(pill.text()).toContain('View Cause')
    expect(wrapper.find('[data-alert-cause-drawer]').exists()).toBe(false)

    await pill.trigger('click')
    await flushPromises()

    const drawer = wrapper.find('[data-alert-cause-drawer]')
    expect(drawer.exists()).toBe(true)
    expect(drawer.text()).toContain('Can anyone check WaterBrothers?')
    expect(drawer.text()).toContain('watch out for this WaterBrothers.')
    expect(drawer.text()).toContain('Review (Long Requests 1500+)')
    expect(drawer.text()).toContain('Cause Breakdown')
    expect(drawer.text()).toContain('SaveJobForm')
    expect(drawer.text()).toContain('HeavyExport')

    // Gene - Dec 27, 2026: Open Rules Manager modal from Cause Drawer, add App In Use Contention template rule, and save
    const manageBtn = drawer.findAll('button').find((b) => b.text().trim() === 'Manage Rules')
    expect(manageBtn).toBeTruthy()
    await manageBtn.trigger('click')
    await flushPromises()

    expect(wrapper.text()).toContain('Broker Alert & Warning Rules')
    const tplBtn = wrapper.findAll('button').find((b) => b.text().includes('App In Use Contention'))
    expect(tplBtn).toBeTruthy()
    await tplBtn.trigger('click')
    await flushPromises()

    const addToListBtn = wrapper.findAll('button').find((b) => b.text().includes('Add to List'))
    await addToListBtn.trigger('click')
    await flushPromises()

    const saveBtn = wrapper.findAll('button').find((b) => b.text().includes('Save Rules'))
    await saveBtn.trigger('click')
    await flushPromises()

    expect(savedPayload).toBeTruthy()
    expect(savedPayload.rules.length).toBe(10)

    // Gene - Dec 27, 2026: Re-open Cause Drawer via top-bar Alert Pill and confirm newly added rule matched ETS-WA
    await wrapper.find('[data-broker-alert-pill]').trigger('click')
    await flushPromises()
    expect(wrapper.find('[data-alert-cause-drawer]').text()).toContain('INF-APP-IN-USE detected for ETS-WA.')

    wrapper.unmount()
  })
})
