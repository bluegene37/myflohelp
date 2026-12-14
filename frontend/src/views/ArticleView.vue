<!-- Gene - Dec 12, 2026: 3-column modern documentation reader view with exports, lightbox, TOC, and feedback -->
<template>
  <div class="mx-auto max-w-7xl px-4 py-8 sm:px-6">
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

    <div v-else-if="article" class="flex gap-8 items-start">
      <!-- Left Category Sidebar -->
      <aside class="no-print hidden lg:block w-64 shrink-0 sticky top-[calc(var(--myflo-banner-h,0px)+5rem)] max-h-[calc(100vh-var(--myflo-banner-h,0px)-6rem)] overflow-y-auto pr-2">
        <CategorySidebar
          :active-category-slug="article.category_slug || ''"
          :current-slug="article.slug"
        />
      </aside>

      <!-- Center Article Content -->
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

      <!-- Right On-This-Page TOC -->
      <RightToc :toc="article.toc || []" />
    </div>
  </div>
</template>

<script setup>
// Gene - Dec 12, 2026: Article reader state and route param watcher
import { onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { Edit3, FileDown, FileText, Lock, Printer } from 'lucide-vue-next'
import { apiRequest } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import { useRuntimeStore } from '@/stores/runtime'
import CategorySidebar from '@/components/layout/CategorySidebar.vue'
import RightToc from '@/components/layout/RightToc.vue'
import ArticleRenderer from '@/components/reader/ArticleRenderer.vue'
import FeedbackWidget from '@/components/reader/FeedbackWidget.vue'

const route = useRoute()
const auth = useAuthStore()
const runtime = useRuntimeStore()

const article = ref(null)
const loading = ref(true)
const errorMsg = ref('')

function printPage() {
  window.print()
}

async function loadArticle() {
  loading.value = true
  errorMsg.value = ''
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
onMounted(loadArticle)
</script>
