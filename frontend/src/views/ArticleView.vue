<!-- Gene - Dec 12, 2026: 3-column modern documentation reader view with exports, lightbox, TOC, and feedback -->
<template>
  <!-- Gene - Dec, 16, 2026: Widen reader container and remove fixed right-rail TOC -->
  <!-- <div class="mx-auto max-w-7xl px-4 py-8 sm:px-6"> -->
  <div class="mx-auto max-w-[1440px] px-4 py-8 sm:px-6">
    <div v-if="loading" class="py-16 text-center text-sm text-[#4B6359]">Loading guide...</div>

    <div v-else-if="errorMsg" class="mx-auto max-w-lg rounded-2xl border border-[#DCEAE2] bg-white p-8 text-center shadow-sm dark:border-[#1E332B] dark:bg-[#121F1A]">
      <Lock class="mx-auto h-10 w-10 text-[#0A8F5C]" />
      <h2 class="mt-3 text-lg font-bold">{{ errorMsg }}</h2>
      <p class="mt-1 text-sm text-[#4B6359] dark:text-[#98B3A7]">
        Sign in with your myFLO staff account if this is an internal or developer guide.
      </p>
      <div class="mt-5 flex justify-center gap-3">
        <RouterLink to="/" class="myflo-btn-secondary">Back Home</RouterLink>
        <RouterLink v-if="!auth.isAuthenticated" :to="`/login?redirect=${encodeURIComponent(route.fullPath)}`" class="myflo-btn-primary">
          Staff Sign In
        </RouterLink>
      </div>
    </div>

    <div v-else-if="article" class="flex gap-6 items-start">
      <!-- Left Category Sidebar (Collapsible on desktop) -->
      <aside
        v-show="!ui.sidebarCollapsed"
        class="no-print hidden lg:block w-64 shrink-0 sticky top-[calc(var(--myflo-banner-h,0px)+5rem)] max-h-[calc(100vh-var(--myflo-banner-h,0px)-6rem)] overflow-y-auto pr-2"
      >
        <CategorySidebar
          :active-category-slug="article.category_slug || ''"
          :current-slug="article.slug"
        />
      </aside>

      <!-- Mobile Category Drawer -->
      <Teleport to="body">
        <div
          v-if="ui.mobileSidebarOpen"
          class="no-print fixed inset-0 z-50 flex lg:hidden bg-black/50 backdrop-blur-sm"
          @click.self="ui.mobileSidebarOpen = false"
        >
          <div class="h-full w-72 max-w-[85vw] overflow-y-auto border-r border-[#E2EDE7] bg-white p-4 shadow-2xl dark:border-[#1E332B] dark:bg-[#121F1A]">
            <div class="mb-3 flex items-center justify-between border-b border-[#E2EDE7] pb-2.5 dark:border-[#1E332B]">
              <span class="text-xs font-bold uppercase tracking-wider text-[#0A8F5C]">All Guides</span>
              <button
                type="button"
                @click="ui.mobileSidebarOpen = false"
                class="rounded-lg p-1 text-[#4B6359] hover:bg-[#ECF7F1] dark:text-[#98B3A7]"
              >
                <X class="h-4 w-4" />
              </button>
            </div>
            <CategorySidebar
              :active-category-slug="article.category_slug || ''"
              :current-slug="article.slug"
            />
          </div>
        </div>
      </Teleport>

      <!-- Center Article Content (Full-width when right rail is removed) -->
      <article class="min-w-0 flex-1 rounded-2xl border border-[#E2EDE7] bg-white p-6 shadow-sm sm:p-9 dark:border-[#1E332B] dark:bg-[#121F1A]">
        <!-- Superseded / Archived Banner -->
        <div
          v-if="article.status === 'archived'"
          class="mb-6 rounded-xl border border-amber-300 bg-amber-50 p-4 text-sm text-amber-900 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-200"
        >
          <strong>Archived Guide:</strong> This document is archived.
          <template v-if="article.superseded_by">
            Please view the latest version:
            <RouterLink :to="`/docs/${article.superseded_by.slug}`" class="font-bold underline ml-1">
              {{ article.superseded_by.title }} &rarr;
            </RouterLink>
          </template>
        </div>

        <!-- Breadcrumb & Action Bar -->
        <div class="no-print mb-5 flex flex-wrap items-center justify-between gap-3">
          <div class="flex flex-wrap items-center gap-1.5 text-xs text-[#4B6359] dark:text-[#98B3A7]">
            <!-- Gene - Dec, 16, 2026: Mobile guides drawer toggle and desktop sidebar collapse button -->
            <button
              type="button"
              @click="ui.mobileSidebarOpen = true"
              class="lg:hidden myflo-btn-secondary !px-2 !py-1 !text-xs mr-1"
              title="Browse guides"
            >
              <Menu class="h-3.5 w-3.5" />
              Guides
            </button>
            <button
              type="button"
              @click="ui.toggleSidebarCollapsed()"
              class="hidden lg:inline-flex items-center rounded-lg border border-[#DCEAE2] p-1 text-[#4B6359] hover:bg-[#ECF7F1] hover:text-[#0A8F5C] mr-1 dark:border-[#1E332B] dark:text-[#98B3A7] dark:hover:bg-[#172821]"
              :title="ui.sidebarCollapsed ? 'Show categories sidebar' : 'Hide categories sidebar for wider view'"
            >
              <PanelLeftOpen v-if="ui.sidebarCollapsed" class="h-3.5 w-3.5" />
              <PanelLeftClose v-else class="h-3.5 w-3.5" />
            </button>

            <RouterLink to="/" class="hover:text-[#0A8F5C]">Help Center</RouterLink>
            <span>/</span>
            <RouterLink
              v-if="article.category_slug"
              :to="`/category/${article.category_slug}`"
              class="hover:text-[#0A8F5C]"
            >
              {{ article.category_name }}
            </RouterLink>
            <span v-if="article.category_slug">/</span>
            <span class="font-medium text-[#10221B] dark:text-[#EDF5F0] truncate max-w-xs">{{ article.title }}</span>
          </div>

          <div class="flex flex-wrap items-center gap-2">
            <!-- Gene - Dec, 16, 2026: Compact header section jumper replaces fixed right-rail On This Page -->
            <div v-if="article.toc?.length" ref="tocMenuRef" class="relative">
              <button
                type="button"
                @click="tocMenuOpen = !tocMenuOpen"
                class="myflo-btn-secondary !px-2.5 !py-1 !text-xs"
                title="Jump to section in this guide"
              >
                <List class="h-3.5 w-3.5 text-[#0A8F5C]" />
                Jump to section
                <ChevronDown class="h-3 w-3" />
              </button>
              <div
                v-if="tocMenuOpen"
                class="absolute right-0 mt-1.5 z-40 w-72 max-h-80 overflow-y-auto rounded-xl border border-[#DCEAE2] bg-white p-2 shadow-xl dark:border-[#1E332B] dark:bg-[#121F1A]"
              >
                <div class="px-2 py-1 text-[10px] font-bold uppercase tracking-wider text-[#4B6359] dark:text-[#98B3A7]">
                  Sections in this guide
                </div>
                <button
                  v-for="item in article.toc"
                  :key="item.id"
                  type="button"
                  @click="jumpToSection(item.id)"
                  class="block w-full rounded-lg px-2.5 py-1.5 text-left text-xs transition hover:bg-[#ECF7F1] hover:text-[#0A8F5C] dark:hover:bg-[#172821]"
                  :class="item.level === 3 ? 'pl-5 text-[#4B6359] dark:text-[#98B3A7]' : 'font-semibold text-[#10221B] dark:text-[#EDF5F0]'"
                >
                  {{ item.text }}
                </button>
              </div>
            </div>
            <a
              v-if="runtime.capabilities.pdf_export"
              :href="`/api/v1/articles/${article.slug}/export/pdf`"
              class="myflo-btn-secondary !px-2.5 !py-1 !text-xs"
              title="Download branded PDF"
            >
              <FileDown class="h-3.5 w-3.5 text-[#0A8F5C]" />
              PDF
            </a>
            <a
              v-else
              :href="`/api/v1/articles/${article.slug}/export/print?autoprint=1`"
              target="_blank"
              rel="noopener noreferrer"
              class="myflo-btn-secondary !px-2.5 !py-1 !text-xs"
              title="Open branded print / Save as PDF view"
            >
              <FileDown class="h-3.5 w-3.5 text-[#0A8F5C]" />
              PDF
            </a>
            <a
              :href="`/api/v1/articles/${article.slug}/export/docx`"
              class="myflo-btn-secondary !px-2.5 !py-1 !text-xs"
              title="Download branded Word document"
            >
              <FileText class="h-3.5 w-3.5 text-[#0A8F5C]" />
              Word
            </a>
            <button type="button" @click="printPage" class="myflo-btn-secondary !px-2.5 !py-1 !text-xs">
              <Printer class="h-3.5 w-3.5" />
              Print
            </button>
            <!-- Gene - Dec, 17, 2026: Open popup to email this guide link to one or more recipients -->
            <button
              v-if="auth.isAuthenticated"
              type="button"
              @click="showEmailModal = true"
              class="myflo-btn-secondary !px-2.5 !py-1 !text-xs"
              title="Email guide link"
            >
              <Mail class="h-3.5 w-3.5 text-[#0A8F5C]" />
              Email
            </button>
            <RouterLink
              v-if="auth.canEdit"
              :to="`/studio/editor/${article.id}`"
              class="myflo-btn-primary !px-2.5 !py-1 !text-xs"
            >
              <Edit3 class="h-3.5 w-3.5" />
              Edit
            </RouterLink>
          </div>
        </div>

        <!-- Article Header -->
        <header class="border-b border-[#E2EDE7] pb-6 mb-7 dark:border-[#1E332B]">
          <div class="flex flex-wrap items-center gap-2 mb-3">
            <span class="rounded-full bg-[#ECF7F1] px-2.5 py-0.5 text-xs font-semibold text-[#0A8F5C] dark:bg-[#173026] dark:text-[#52B667]">
              {{ article.doc_type.replace('_', ' ').toUpperCase() }}
            </span>
            <span
              v-if="article.audience !== 'public'"
              class="rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-bold uppercase text-amber-800 dark:bg-amber-950 dark:text-amber-300"
            >
              {{ article.audience }} only
            </span>
            <span
              v-if="article.status !== 'published'"
              class="rounded-full bg-slate-200 px-2.5 py-0.5 text-xs font-semibold uppercase text-slate-700 dark:bg-slate-800 dark:text-slate-200"
            >
              {{ article.status }}
            </span>
            <span class="text-xs text-[#4B6359] dark:text-[#98B3A7]">
              v{{ article.version_label }} &bull; Updated {{ (article.updated_at || '').slice(0, 10) }}
            </span>
          </div>

          <h1 class="text-2xl font-extrabold tracking-tight text-[#10221B] sm:text-3xl dark:text-[#EDF5F0]">
            {{ article.title }}
          </h1>
          <p v-if="article.summary" class="mt-2 text-base text-[#4B6359] dark:text-[#98B3A7]">
            {{ article.summary }}
          </p>

          <div v-if="article.screen_keys?.length" class="mt-3 flex flex-wrap items-center gap-1.5">
            <span class="text-[11px] font-semibold text-[#4B6359]">Screens:</span>
            <span
              v-for="sk in article.screen_keys"
              :key="sk.screen_key"
              class="rounded bg-[#F6FAF8] border border-[#DCEAE2] px-2 py-0.5 font-mono text-[11px] text-[#077349] dark:border-[#1E332B] dark:bg-[#0B1411] dark:text-[#52B667]"
            >
              {{ sk.screen_key }}
            </span>
          </div>

          <div v-if="article.companion_article" class="no-print mt-4 rounded-xl border border-[#C8E9D7] bg-[#ECF7F1]/70 px-3.5 py-2 text-xs flex items-center justify-between dark:border-[#1E332B] dark:bg-[#173026]">
            <span>
              <strong>Companion Guide:</strong> {{ article.companion_article.title }}
              <span class="ml-1 uppercase text-[10px] font-bold text-[#0A8F5C]">({{ article.companion_article.audience }})</span>
            </span>
            <RouterLink :to="`/docs/${article.companion_article.slug}`" class="font-semibold text-[#0A8F5C] hover:underline">
              Open &rarr;
            </RouterLink>
          </div>
        </header>

        <!-- Body -->
        <ArticleRenderer :html="article.content_html" />

        <!-- Feedback -->
        <FeedbackWidget :article-id="article.id" />
      </article>

      <!-- Gene - Dec, 16, 2026: Removed fixed right-rail TOC so screenshots and details have full width -->
      <!-- <RightToc :toc="article.toc || []" /> -->
    </div>

    <EmailDocumentModal
      v-if="showEmailModal && article"
      :article="article"
      @close="showEmailModal = false"
    />
  </div>
</template>

<script setup>
// Gene - Dec 12, 2026: Article reader state and route param watcher
// Gene - Dec, 16, 2026: Added header section jumper, sidebar collapse, and mobile guide drawer
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
// import { ChevronDown, Edit3, FileDown, FileText, List, Lock, Menu, PanelLeftClose, PanelLeftOpen, Printer, X } from 'lucide-vue-next'
// Gene - Dec, 17, 2026: Import Mail icon and document email popup modal
import { ChevronDown, Edit3, FileDown, FileText, List, Lock, Mail, Menu, PanelLeftClose, PanelLeftOpen, Printer, X } from 'lucide-vue-next'
import EmailDocumentModal from '@/components/shared/EmailDocumentModal.vue'
import { apiRequest } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import { useRuntimeStore } from '@/stores/runtime'
import { useUiStore } from '@/stores/ui'
import CategorySidebar from '@/components/layout/CategorySidebar.vue'
// import RightToc from '@/components/layout/RightToc.vue'
import ArticleRenderer from '@/components/reader/ArticleRenderer.vue'
import FeedbackWidget from '@/components/reader/FeedbackWidget.vue'

const route = useRoute()
const auth = useAuthStore()
const runtime = useRuntimeStore()
const ui = useUiStore()

const article = ref(null)
const loading = ref(true)
const errorMsg = ref('')
const tocMenuOpen = ref(false)
const tocMenuRef = ref(null)
const showEmailModal = ref(false)

function printPage() {
  window.print()
}

function jumpToSection(id) {
  tocMenuOpen.value = false
  const el = document.getElementById(id)
  if (el) {
    el.scrollIntoView({ behavior: 'smooth', block: 'start' })
    window.history.replaceState(null, '', `#${id}`)
  }
}

function handleDocumentClick(e) {
  if (tocMenuOpen.value && tocMenuRef.value && !tocMenuRef.value.contains(e.target)) {
    tocMenuOpen.value = false
  }
}

function handleEscape(e) {
  if (e.key === 'Escape') {
    tocMenuOpen.value = false
    ui.mobileSidebarOpen = false
  }
}

async function loadArticle() {
  loading.value = true
  errorMsg.value = ''
  tocMenuOpen.value = false
  showEmailModal.value = false
  ui.mobileSidebarOpen = false
  try {
    article.value = await apiRequest(`/api/v1/articles/${encodeURIComponent(route.params.slug)}`)
    document.title = `${article.value.title} — myFLO Help Center`
  } catch (err) {
    article.value = null
    errorMsg.value = err.message || 'Unable to load article'
  } finally {
    loading.value = false
  }
}

watch(() => route.params.slug, loadArticle)
onMounted(() => {
  loadArticle()
  document.addEventListener('click', handleDocumentClick)
  window.addEventListener('keydown', handleEscape)
})
onBeforeUnmount(() => {
  document.removeEventListener('click', handleDocumentClick)
  window.removeEventListener('keydown', handleEscape)
})
</script>
