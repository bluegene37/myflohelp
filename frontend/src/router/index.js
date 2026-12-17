// Gene - Dec 12, 2026: Vue Router covering public docs, context/embed routes, and auth-guarded Staff Studio
import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'

import HomeView from '@/views/HomeView.vue'
import ArticleView from '@/views/ArticleView.vue'
import SearchView from '@/views/SearchView.vue'
import ContextRedirectView from '@/views/ContextRedirectView.vue'
import EmbedView from '@/views/EmbedView.vue'
import LoginView from '@/views/LoginView.vue'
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

const routes = [
  { path: '/', name: 'home', component: HomeView },
  { path: '/docs/:slug', name: 'article', component: ArticleView },
  { path: '/category/:slug', name: 'category', component: SearchView },
  { path: '/search', name: 'search', component: SearchView },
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
      { path: 'editor/:id?', name: 'studio-editor', component: StudioEditorView, meta: { permission: 'articles.create_edit' } },
      { path: 'templates', name: 'studio-templates', component: StudioTemplatesView, meta: { menuKey: 'templates' } },
      { path: 'media', name: 'studio-media', component: StudioMediaView, meta: { menuKey: 'media' } },
      { path: 'categories', name: 'studio-categories', component: StudioCategoriesView, meta: { menuKey: 'categories' } },
      { path: 'access', name: 'studio-access', component: StudioAccessLevelsView, meta: { menuKey: 'access_levels', superAdminOnly: true } },
      { path: 'email-templates', name: 'studio-email-templates', component: StudioEmailTemplatesView, meta: { menuKey: 'email_templates', permission: 'email_templates.manage' } },
      { path: 'audit-logs', name: 'studio-audit-logs', component: StudioAuditLogsView, meta: { menuKey: 'audit_logs' } },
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

export default router
