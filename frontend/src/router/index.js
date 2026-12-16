// Gene - Dec 12, 2026: Vue Router covering public docs, context/embed routes, and auth-guarded Staff Studio
import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

import HomeView from '@/views/HomeView.vue'
import ArticleView from '@/views/ArticleView.vue'
import SearchView from '@/views/SearchView.vue'
import ContextRedirectView from '@/views/ContextRedirectView.vue'
import EmbedView from '@/views/EmbedView.vue'
import LoginView from '@/views/LoginView.vue'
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

const routes = [
  { path: '/', name: 'home', component: HomeView },
  { path: '/docs/:slug', name: 'article', component: ArticleView },
  { path: '/category/:slug', name: 'category', component: SearchView },
  { path: '/search', name: 'search', component: SearchView },
  { path: '/help', name: 'context-help', component: ContextRedirectView },
  { path: '/embed', name: 'embed', component: EmbedView, meta: { chromeless: true } },
  { path: '/embed/articles/:slug', name: 'embed-article', component: EmbedView, meta: { chromeless: true } },
  { path: '/login', name: 'login', component: LoginView },
  {
    path: '/studio',
    component: StudioLayout,
    meta: { requiresAuth: true },
    children: [
      { path: '', name: 'studio-dashboard', component: StudioDashboardView },
      { path: 'import', name: 'studio-import', component: StudioImportView },
      { path: 'triage', name: 'studio-triage', component: StudioTriageView },
      { path: 'articles', name: 'studio-articles', component: StudioArticlesView },
      { path: 'editor/:id?', name: 'studio-editor', component: StudioEditorView },
      { path: 'templates', name: 'studio-templates', component: StudioTemplatesView },
      { path: 'media', name: 'studio-media', component: StudioMediaView },
      { path: 'categories', name: 'studio-categories', component: StudioCategoriesView },
      { path: 'settings', name: 'studio-settings', component: StudioSettingsView }
    ]
  }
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
  }
  return true
})

export default router
