// Gene - Dec, 26, 2026: tests for StudioLayout grouped sidebar menus, Logs submenu, RBAC filtering, and collapsed rail expansion
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import StudioLayout from '@/components/layout/StudioLayout.vue'
import { useAuthStore } from '@/stores/auth'
import { useBrokerAlertsStore } from '@/stores/brokerAlerts'
import { useJobsStore } from '@/stores/jobs'
import { useStudioStore } from '@/stores/studio'

function makeTestRouter() {
  const Dummy = { template: '<div class="studio-page-stub">Page</div>' }
  return createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', component: Dummy },
      {
        path: '/studio',
        component: StudioLayout,
        children: [
          { path: '', name: 'studio-dashboard', component: Dummy },
          { path: 'articles', name: 'studio-articles', component: Dummy },
          { path: 'workflows', name: 'studio-workflows', component: Dummy },
          { path: 'categories', name: 'studio-categories', component: Dummy },
          { path: 'templates', name: 'studio-templates', component: Dummy },
          { path: 'media', name: 'studio-media', component: Dummy },
          { path: 'import', name: 'studio-import', component: Dummy },
          { path: 'triage', name: 'studio-triage', component: Dummy },
          { path: 'broker-monitor', name: 'studio-broker-monitor', component: Dummy },
          { path: 'schema-map', name: 'studio-schema-map', component: Dummy },
          { path: 'dev-playbook', name: 'studio-dev-playbook', component: Dummy },
          { path: 'api-catalog', name: 'studio-api-catalog', component: Dummy },
          { path: 'audit-logs', name: 'studio-audit-logs', component: Dummy },
          { path: 'release-notes', name: 'studio-release-notes', component: Dummy },
          { path: 'access', name: 'studio-access', component: Dummy },
          { path: 'email-templates', name: 'studio-email-templates', component: Dummy },
          { path: 'settings', name: 'studio-settings', component: Dummy },
          { path: 'editor/:id?', name: 'studio-editor', component: Dummy }
        ]
      }
    ]
  })
}

async function mountStudioAt(path, user) {
  const pinia = createPinia()
  setActivePinia(pinia)

  const auth = useAuthStore()
  auth.user = user
  auth.initialized = true

  const studio = useStudioStore()
  vi.spyOn(studio, 'loadAnalytics').mockResolvedValue()
  studio.analytics = { status_counts: { triage: 4 } }

  const jobs = useJobsStore()
  vi.spyOn(jobs, 'loadJobs').mockResolvedValue()
  vi.spyOn(jobs, 'stopPolling').mockImplementation(() => {})

  const brokerAlerts = useBrokerAlertsStore()
  vi.spyOn(brokerAlerts, 'startBackgroundPolling').mockImplementation(() => {})
  vi.spyOn(brokerAlerts, 'stopBackgroundPolling').mockImplementation(() => {})

  const router = makeTestRouter()
  await router.push(path)
  await router.isReady()

  const wrapper = mount(StudioLayout, {
    global: {
      plugins: [pinia, router],
      stubs: {
        BackgroundJobsDrawer: true,
        Teleport: true
      }
    }
  })
  await flushPromises()
  return { wrapper, router, brokerAlerts }
}

describe('components/layout/StudioLayout', () => {
  beforeEach(() => {
    localStorage.removeItem('myflo_studio_nav_groups')
  })

  it('groups navigation into parent menus with Audit Logs, Email Logs, and Release Changelogs under Logs', async () => {
    const { wrapper, router } = await mountStudioAt('/studio', {
      full_name: 'Admin User',
      role: 'admin',
      is_super_admin: true,
      menus: {},
      permissions: {}
    })

    const nav = wrapper.find('nav')
    expect(nav.text()).toContain('Dashboard')
    expect(nav.text()).toContain('Content')
    expect(nav.text()).toContain('Imports')
    expect(nav.text()).toContain('Tools & Ops')
    expect(nav.text()).toContain('Logs')
    expect(nav.text()).toContain('Administration')

    // Logs group starts collapsed on /studio, then opens on click
    const logsBtn = nav.find('button[aria-label="Logs"]')
    expect(logsBtn.attributes('aria-expanded')).toBe('false')
    await logsBtn.trigger('click')
    await flushPromises()
    expect(logsBtn.attributes('aria-expanded')).toBe('true')

    const logsPanel = nav.find('#studio-nav-group-logs')
    expect(logsPanel.text()).toContain('Audit Logs')
    expect(logsPanel.text()).toContain('Email Logs')
    expect(logsPanel.text()).toContain('Release Changelogs')

    // Triage count rolls up onto Imports when collapsed and moves to Import Triage when expanded
    const importsBtn = nav.find('button[aria-label="Imports"]')
    expect(importsBtn.text()).toContain('4')
    await importsBtn.trigger('click')
    await flushPromises()
    expect(importsBtn.text()).not.toContain('4')
    expect(nav.find('#studio-nav-group-imports').text()).toContain('4')

    // Navigating to Email Logs highlights Email Logs without highlighting Audit Logs
    await router.push({ path: '/studio/audit-logs', query: { tab: 'email' } })
    await flushPromises()
    const auditLink = nav.find('a[aria-label="Audit Logs"]')
    const emailLink = nav.find('a[aria-label="Email Logs"]')
    expect(emailLink.classes()).toContain('font-semibold')
    expect(auditLink.classes()).not.toContain('font-semibold')

    // Navigating to Release Changelogs auto-expands Logs even if it was closed
    await logsBtn.trigger('click')
    await flushPromises()
    expect(logsBtn.attributes('aria-expanded')).toBe('false')
    await router.push('/studio/release-notes')
    await flushPromises()
    expect(logsBtn.attributes('aria-expanded')).toBe('true')
    expect(nav.find('a[aria-label="Release Changelogs"]').classes()).toContain('font-semibold')

    wrapper.unmount()
  })

  it('hides empty parent groups based on access level and scopes Logs for developers', async () => {
    const editorMount = await mountStudioAt('/studio', {
      full_name: 'Editor User',
      role: 'editor',
      is_super_admin: false,
      menus: {
        dashboard: true,
        articles: true,
        workflows: true,
        import: true,
        triage: true,
        broker_monitor: true
      },
      permissions: { 'articles.create_edit': true }
    })
    const editorNav = editorMount.wrapper.find('nav')
    expect(editorNav.find('button[aria-label="Content"]').exists()).toBe(true)
    expect(editorNav.find('button[aria-label="Tools & Ops"]').exists()).toBe(true)
    expect(editorNav.find('button[aria-label="Logs"]').exists()).toBe(false)
    expect(editorNav.find('button[aria-label="Administration"]').exists()).toBe(false)
    editorMount.wrapper.unmount()

    const devMount = await mountStudioAt('/studio/release-notes', {
      full_name: 'Dev User',
      role: 'developer',
      is_super_admin: false,
      menus: {
        dashboard: true,
        articles: true,
        api_catalog: true,
        release_notes: true
      },
      permissions: {}
    })
    const devNav = devMount.wrapper.find('nav')
    expect(devNav.find('button[aria-label="Tools & Ops"]').exists()).toBe(true)
    expect(devNav.find('a[aria-label="API Reference"]').exists()).toBe(true)
    expect(devNav.find('button[aria-label="Logs"]').exists()).toBe(true)
    expect(devNav.find('a[aria-label="Release Changelogs"]').exists()).toBe(true)
    expect(devNav.find('a[aria-label="Audit Logs"]').exists()).toBe(false)
    expect(devNav.find('a[aria-label="Email Logs"]').exists()).toBe(false)
    devMount.wrapper.unmount()
  })

  // Gene - Dec 29, 2026: Verify only Database Map auto-collapses sidebar while Broker Monitor and API Reference stay expanded
  it('auto-collapses only on Database Map and keeps sidebar expanded on other Studio pages', async () => {
    const { wrapper, router } = await mountStudioAt('/studio/schema-map', {
      full_name: 'Admin User',
      role: 'admin',
      is_super_admin: true,
      menus: {},
      permissions: {}
    })

    // Database Map auto-collapses the desktop sidebar
    expect(wrapper.find('button[aria-label="Expand sidebar"]').exists()).toBe(true)

    // Navigating away from Database Map to API Reference or Broker Monitor restores the expanded sidebar
    await router.push('/studio/api-catalog')
    await flushPromises()
    expect(wrapper.find('button[aria-label="Collapse sidebar"]').exists()).toBe(true)

    await router.push('/studio/broker-monitor')
    await flushPromises()
    expect(wrapper.find('button[aria-label="Collapse sidebar"]').exists()).toBe(true)

    // Returning to Database Map auto-collapses again, and clicking a parent group expands it
    await router.push('/studio/schema-map')
    await flushPromises()
    expect(wrapper.find('button[aria-label="Expand sidebar"]').exists()).toBe(true)

    const logsBtn = wrapper.find('nav button[aria-label="Logs"]')
    await logsBtn.trigger('click')
    await flushPromises()

    expect(wrapper.find('button[aria-label="Collapse sidebar"]').exists()).toBe(true)
    expect(logsBtn.attributes('aria-expanded')).toBe('true')

    wrapper.unmount()
  })

  // Gene - Dec 27, 2026: Verify top-bar Broker Alert Pill appears on other Studio pages and opens Cause Drawer on click
  it('shows top-bar Broker Alert Pill on other Studio pages when rules fire and opens the Cause Drawer on click', async () => {
    const { wrapper, brokerAlerts } = await mountStudioAt('/studio', {
      full_name: 'Admin User',
      role: 'admin',
      is_super_admin: true,
      menus: {},
      permissions: {}
    })

    expect(wrapper.find('[data-studio-broker-alert-pill]').exists()).toBe(false)

    brokerAlerts.ingestSnapshot(
      {
        fetched_at: '2026-12-27T01:15:00Z',
        buckets: {
          failed: [
            {
              bucket: 'failed',
              submitted_at: '2026-12-27T01:14:50',
              app_name: 'WaterBrothers',
              prog_name: 'ProgA',
              server_name: 'myfloweb19',
              status: 'FAILED',
              elapsed_sec: 0,
              response_text: 'INF-APP-NOT-FOUND'
            },
            {
              bucket: 'failed',
              submitted_at: '2026-12-27T01:14:55',
              app_name: 'WaterBrothers',
              prog_name: 'ProgB',
              server_name: 'myfloweb19',
              status: 'FAILED',
              elapsed_sec: 0,
              response_text: 'INF-APP-NOT-FOUND'
            }
          ],
          inUse: [],
          inProgress: [],
          long: [],
          autoBatch: [],
          latest: []
        }
      },
      { notify: false }
    )
    await flushPromises()

    const pill = wrapper.find('[data-studio-broker-alert-pill]')
    expect(pill.exists()).toBe(true)
    expect(pill.text()).toContain('1 Critical')
    expect(pill.text()).toContain('Click to see cause')

    await pill.trigger('click')
    await flushPromises()

    const drawer = wrapper.find('[data-alert-cause-drawer]')
    expect(drawer.exists()).toBe(true)
    expect(drawer.text()).toContain('Can anyone check WaterBrothers?')
    expect(drawer.text()).toContain('ProgA')
    expect(drawer.text()).toContain('Open Broker Monitor')

    wrapper.unmount()
  })
})
