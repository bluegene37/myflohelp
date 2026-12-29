// Gene - Dec 12, 2026: Vue Router covering public docs, context/embed routes, and auth-guarded Staff Studio
import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'

import HomeView from '@/views/HomeView.vue'
// Gene - Dec 22, 2026: Lazy-load non-home public routes so initial bundle stays lean
const ArticleView = () => import('@/views/ArticleView.vue')
const SearchView = () => import('@/views/SearchView.vue')
const ContextRedirectView = () => import('@/views/ContextRedirectView.vue')
const EmbedView = () => import('@/views/EmbedView.vue')
const LoginView = () => import('@/views/LoginView.vue')
// Gene - Dec, 17, 2026: Lazy-load password reset screen for email links
const ResetPasswordView = () => import('@/views/ResetPasswordView.vue')
// Gene - Dec 14, 2026: Lazy-load Staff Studio layout and views so TipTap/editor code stays out of public bundles
const StudioLayout = () => import('@/components/layout/StudioLayout.vue')
const StudioDashboardView = () => import('@/views/StudioDashboardView.vue')
const StudioImportView = () => import('@/views/StudioImportView.vue')
const StudioTriageView = () => import('@/views/StudioTriageView.vue')
const StudioArticlesView = () => import('@/views/StudioArticlesView.vue')
const StudioEditorView = () => import('@/views/StudioEditorView.vue')
const StudioCategoriesView = () => import('@/views/StudioCategoriesView.vue')
const StudioSettingsView = () => import('@/views/StudioSettingsView.vue')
// Gene - Dec, 16, 2026: Lazy-load Template Studio and Media Library views
const StudioTemplatesView = () => import('@/views/StudioTemplatesView.vue')
const StudioMediaView = () => import('@/views/StudioMediaView.vue')
// Gene - Dec, 16, 2026: Lazy-load Super Admin Access Levels & Permissions view
const StudioAccessLevelsView = () => import('@/views/StudioAccessLevelsView.vue')
// Gene - Dec 17, 2026: Lazy-load Email Templates and Audit & Email Logs views
const StudioEmailTemplatesView = () => import('@/views/StudioEmailTemplatesView.vue')
const StudioAuditLogsView = () => import('@/views/StudioAuditLogsView.vue')
// Gene - Dec, 17, 2026: Lazy-load 404 Not Found view
const NotFoundView = () => import('@/views/NotFoundView.vue')
// Gene - Dec, 17, 2026: Lazy-load dedicated public and Studio Workflows views
const WorkflowsView = () => import('@/views/WorkflowsView.vue')
const StudioWorkflowsView = () => import('@/views/StudioWorkflowsView.vue')
// Gene - Dec 19, 2026: Lazy-load Studio Database Map view
const StudioSchemaMapView = () => import('@/views/StudioSchemaMapView.vue')
// Gene - Dec, 23, 2026: Lazy-load developer and admin Dev Playbook view
const StudioDevPlaybookView = () => import('@/views/StudioDevPlaybookView.vue')
// Gene - Dec 29, 2026: Lazy-load developer and admin API Reference view
const StudioApiCatalogView = () => import('@/views/StudioApiCatalogView.vue')
// Gene - Dec 22, 2026: Lazy-load developer and admin Release Notes & Changelog view
const StudioReleaseNotesView = () => import('@/views/StudioReleaseNotesView.vue')
// Gene - Dec 26, 2026: Lazy-load live Broker Monitor view
const StudioBrokerMonitorView = () => import('@/views/StudioBrokerMonitorView.vue')

const routes = [
  { path: '/', name: 'home', component: HomeView },
  { path: '/docs/:slug', name: 'article', component: ArticleView },
  { path: '/category/:slug', name: 'category', component: SearchView },
  { path: '/search', name: 'search', component: SearchView },
  // Gene - Dec, 17, 2026: Dedicated public Workflows & Diagrams gallery route
  { path: '/workflows', name: 'workflows', component: WorkflowsView },
  { path: '/help', name: 'context-help', component: ContextRedirectView },
  { path: '/embed', name: 'embed', component: EmbedView, meta: { chromeless: true } },
  { path: '/embed/articles/:slug', name: 'embed-article', component: EmbedView, meta: { chromeless: true } },
  { path: '/login', name: 'login', component: LoginView },
  { path: '/reset-password', name: 'reset-password', component: ResetPasswordView },
  {
    path: '/studio',
    component: StudioLayout,
    meta: { requiresAuth: true },
    children: [
      { path: '', name: 'studio-dashboard', component: StudioDashboardView, meta: { menuKey: 'dashboard' } },
      { path: 'import', name: 'studio-import', component: StudioImportView, meta: { menuKey: 'import' } },
      { path: 'triage', name: 'studio-triage', component: StudioTriageView, meta: { menuKey: 'triage' } },
      { path: 'articles', name: 'studio-articles', component: StudioArticlesView, meta: { menuKey: 'articles' } },
      // Gene - Dec, 17, 2026: Dedicated Studio Workflows manager route guarded by workflows menu key
      { path: 'workflows', name: 'studio-workflows', component: StudioWorkflowsView, meta: { menuKey: 'workflows' } },
      // Gene - Dec 19, 2026: Database Map route guarded by schema_map menu key
      { path: 'schema-map', name: 'studio-schema-map', component: StudioSchemaMapView, meta: { menuKey: 'schema_map' } },
      // Gene - Dec, 23, 2026: Dev Playbook route guarded by dev_playbook menu key
      { path: 'dev-playbook', name: 'studio-dev-playbook', component: StudioDevPlaybookView, meta: { menuKey: 'dev_playbook' } },
      // Gene - Dec 29, 2026: Developer API Reference route guarded by api_catalog menu key
      { path: 'api-catalog', name: 'studio-api-catalog', component: StudioApiCatalogView, meta: { menuKey: 'api_catalog' } },
      // Gene - Dec 26, 2026: Live Broker Monitor route guarded by broker_monitor menu key
      { path: 'broker-monitor', name: 'studio-broker-monitor', component: StudioBrokerMonitorView, meta: { menuKey: 'broker_monitor' } },
      { path: 'editor/:id?', name: 'studio-editor', component: StudioEditorView, meta: { permission: 'articles.create_edit' } },
      { path: 'templates', name: 'studio-templates', component: StudioTemplatesView, meta: { menuKey: 'templates' } },
      { path: 'media', name: 'studio-media', component: StudioMediaView, meta: { menuKey: 'media' } },
      { path: 'categories', name: 'studio-categories', component: StudioCategoriesView, meta: { menuKey: 'categories' } },
      { path: 'access', name: 'studio-access', component: StudioAccessLevelsView, meta: { menuKey: 'access_levels', superAdminOnly: true } },
      { path: 'email-templates', name: 'studio-email-templates', component: StudioEmailTemplatesView, meta: { menuKey: 'email_templates', permission: 'email_templates.manage' } },
      { path: 'audit-logs', name: 'studio-audit-logs', component: StudioAuditLogsView, meta: { menuKey: 'audit_logs' } },
      // Gene - Dec 22, 2026: Developer and admin only Release Notes & Changelog route
      { path: 'release-notes', name: 'studio-release-notes', component: StudioReleaseNotesView, meta: { menuKey: 'release_notes' } },
      { path: 'settings', name: 'studio-settings', component: StudioSettingsView, meta: { menuKey: 'settings' } }
    ]
  },
  // Gene - Dec, 17, 2026: Catch unknown paths with 404 page instead of blank screen
  { path: '/:pathMatch(.*)*', name: 'not-found', component: NotFoundView }
]

const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior(to) {
    if (to.hash) {
      return { el: to.hash, top: 84, behavior: 'smooth' }
    }
    return { top: 0 }
  }
})

router.beforeEach(async (to) => {
  const auth = useAuthStore()
  const needsAuth = to.matched.some((r) => r.meta.requiresAuth)
  // Gene - Dec, 16, 2026: Only block protected routes on auth.fetchMe; public pages load right away
  // if (!auth.initialized) {
  //   await auth.fetchMe()
  // }
  // if (to.matched.some((r) => r.meta.requiresAuth) && !auth.isAuthenticated) {
  //   return { path: '/login', query: { redirect: to.fullPath } }
  // }
  if (needsAuth) {
    if (!auth.initialized) {
      await auth.fetchMe()
    }
    if (!auth.isAuthenticated) {
      return { path: '/login', query: { redirect: to.fullPath } }
    }
    // Gene - Dec, 16, 2026: Enforce menu visibility and granular permission guards on Studio routes
    const superAdminOnly = to.matched.some((r) => r.meta.superAdminOnly)
    const menuKey = [...to.matched].reverse().find((r) => r.meta.menuKey)?.meta.menuKey
    const requiredPerm = [...to.matched].reverse().find((r) => r.meta.permission)?.meta.permission
    if (
      (superAdminOnly && !auth.isSuperAdmin) ||
      (menuKey && !auth.hasMenu(menuKey)) ||
      (requiredPerm && !auth.hasPermission(requiredPerm))
    ) {
      useUiStore().notify('You do not have access to that area.', 'error')
      const fallback = auth.firstAllowedStudioRoute
      return { path: fallback === to.path ? '/' : fallback }
    }
  }
  return true
})

// Gene - Dec, 17, 2026: Reload once when an open tab requests a hashed JS chunk replaced by a new deploy
const CHUNK_RELOAD_KEY = 'myflo_chunk_reload_at'
const CHUNK_RELOAD_WINDOW_MS = 15000

export function isChunkLoadError(err) {
  const msg = String(err?.message || err || '')
  return (
    /Failed to fetch dynamically imported module/i.test(msg) ||
    /Importing a module script failed/i.test(msg) ||
    /error loading dynamically imported module/i.test(msg) ||
    /Unable to preload CSS/i.test(msg) ||
    /Loading (CSS )?chunk [\w-]+ failed/i.test(msg)
  )
}

export function recoverFromChunkError(err, targetFullPath = '') {
  if (!isChunkLoadError(err)) return false
  if (typeof window === 'undefined') return false
  if (typeof navigator !== 'undefined' && navigator.onLine === false) return false

  try {
    const lastRaw = window.sessionStorage.getItem(CHUNK_RELOAD_KEY)
    const last = Number(lastRaw || 0)
    if (Number.isFinite(last) && last > 0 && Date.now() - last < CHUNK_RELOAD_WINDOW_MS) {
      return false
    }
    window.sessionStorage.setItem(CHUNK_RELOAD_KEY, String(Date.now()))
  } catch {
    return false
  }

  const cleanTarget =
    typeof targetFullPath === 'string' &&
    targetFullPath.startsWith('/') &&
    !targetFullPath.startsWith('//') &&
    !targetFullPath.includes('\\')
      ? targetFullPath
      : ''
  const currentPath = `${window.location.pathname}${window.location.search}${window.location.hash}`
  if (cleanTarget && cleanTarget !== currentPath) {
    window.location.assign(cleanTarget)
  } else {
    window.location.reload()
  }
  return true
}

router.onError((err, to) => {
  recoverFromChunkError(err, to?.fullPath)
})

export default router
