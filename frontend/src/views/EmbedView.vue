<!-- Gene - Dec 12, 2026: Chromeless iframe embed view (/embed?screen=...) for future Chips integration -->
<template>
  <!-- Gene - Dec 26, 2026: Drop min-h-screen so ResizeObserver iframe height can shrink cleanly instead of ratcheting -->
  <div ref="rootRef" class="bg-white p-4 text-[#10221B] dark:bg-[#121F1A] dark:text-[#EDF5F0]">
    <div class="mb-4 flex flex-wrap items-center justify-between gap-3 border-b border-[#E2EDE7] pb-3 dark:border-[#1E332B]">
      <div class="flex items-center gap-2.5">
        <img src="/myflo-logo.png" alt="myFLO" class="h-5 w-auto" />
        <span v-if="screenKey" class="rounded bg-[#ECF7F1] px-2 py-0.5 font-mono text-[11px] font-semibold text-[#0A8F5C]">
          {{ screenKey }}
        </span>
      </div>

      <div class="flex items-center gap-2">
        <form @submit.prevent="quickSearch" class="flex items-center gap-1">
          <input
            v-model="q"
            type="text"
            placeholder="Search help..."
            class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-1 text-xs focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#0B1411]"
          />
        </form>
        <a
          v-if="article"
          :href="`/docs/${article.slug}`"
          target="_blank"
          rel="noopener noreferrer"
          class="inline-flex items-center gap-1 rounded-lg border border-[#DCEAE2] px-2.5 py-1 text-xs font-semibold text-[#0A8F5C] hover:bg-[#ECF7F1]"
        >
          Open Full Guide
          <ExternalLink class="h-3 w-3" />
        </a>
      </div>
    </div>

    <div v-if="loading" class="py-10 text-center text-sm text-[#4B6359]">Loading help...</div>

    <!-- Gene - Dec, 25, 2026: render inline error state when embed requests fail -->
    <div v-else-if="errorMsg" class="rounded-xl border border-red-200 bg-red-50 p-4 text-xs text-red-700 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-300">
      {{ errorMsg }}
    </div>

    <div v-else-if="hasSearched && searchHits.length === 0" class="rounded-xl border border-[#E2EDE7] bg-[#F6FAF8] p-5 text-center text-xs text-[#4B6359] dark:border-[#1E332B] dark:bg-[#0B1411] dark:text-[#98B3A7]">
      <p>No help guides matched "{{ q }}".</p>
      <button type="button" @click="clearSearch" class="mt-2 font-semibold text-[#0A8F5C] hover:underline">
        Back to screen help
      </button>
    </div>

    <div v-else-if="searchHits.length > 0" class="space-y-2">
      <div class="flex items-center justify-between text-xs text-[#4B6359] mb-2">
        <span>Search results for "{{ q }}"</span>
        <button type="button" @click="clearSearch" class="text-[#0A8F5C] hover:underline">Clear</button>
      </div>
      <button
        v-for="hit in searchHits"
        :key="hit.id"
        type="button"
        @click="openSlug(hit.slug)"
        class="block w-full rounded-xl border border-[#E2EDE7] p-3 text-left hover:border-[#0A8F5C] dark:border-[#1E332B]"
      >
        <div class="text-sm font-bold">{{ hit.title }}</div>
        <div class="text-xs text-[#4B6359] mt-0.5">{{ hit.summary }}</div>
      </button>
    </div>

    <div v-else-if="article">
      <h1 class="text-xl font-extrabold text-[#10221B] dark:text-[#EDF5F0]">{{ article.title }}</h1>
      <p v-if="article.summary" class="mt-1 mb-4 text-xs text-[#4B6359] dark:text-[#98B3A7]">{{ article.summary }}</p>
      <ArticleRenderer :html="article.content_html" :embed-mode="true" @navigate-doc="openSlug" />

      <div v-if="related.length" class="mt-6 border-t border-[#E2EDE7] pt-4 dark:border-[#1E332B]">
        <div class="text-xs font-bold uppercase text-[#4B6359] mb-2">Related for this Screen</div>
        <div class="flex flex-wrap gap-2">
          <button
            v-for="rel in related"
            :key="rel.id"
            type="button"
            @click="openSlug(rel.slug)"
            class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-1.5 text-xs font-medium hover:border-[#0A8F5C] dark:border-[#1E332B] dark:bg-[#0B1411]"
          >
            {{ rel.title }}
          </button>
        </div>
      </div>

      <FeedbackWidget :article-id="article.id" :screen-key="screenKey" />
    </div>

    <div v-else class="py-10 text-center text-sm text-[#4B6359]">
      <p>Unfortunately there is no help available for this screen yet.</p>
      <p class="mt-1">
        Please email
        <a :href="`mailto:${runtime.support.email}`" class="text-[#0A8F5C] underline">{{ runtime.support.email }}</a>
        <template v-if="runtime.support.phone"> or call {{ runtime.support.phone }}</template>.
      </p>
    </div>
  </div>
</template>

<script setup>
// Gene - Dec 12, 2026: Embed loader + ResizeObserver postMessage emitter for iframe parent sizing
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ExternalLink } from 'lucide-vue-next'
import { apiRequest } from '@/services/api'
import { useRuntimeStore } from '@/stores/runtime'
import ArticleRenderer from '@/components/reader/ArticleRenderer.vue'
import FeedbackWidget from '@/components/reader/FeedbackWidget.vue'

const route = useRoute()
const runtime = useRuntimeStore()
const rootRef = ref(null)
const loading = ref(true)
// Gene - Dec, 25, 2026: track embed fetch errors instead of throwing unhandled rejections
const errorMsg = ref('')
const article = ref(null)
const related = ref([])
const q = ref('')
const searchHits = ref([])
const hasSearched = ref(false)
const screenKey = ref(String(route.query.screen || ''))
let resizeObs = null

function notifyParentHeight() {
  if (!rootRef.value || window.parent === window) return
  const height = Math.max(360, rootRef.value.scrollHeight + 16)
  window.parent.postMessage({ type: 'myflo-help:resize', height }, '*')
}

function clearSearch() {
  searchHits.value = []
  hasSearched.value = false
  q.value = ''
  setTimeout(notifyParentHeight, 80)
}

async function openSlug(slug) {
  loading.value = true
  errorMsg.value = ''
  searchHits.value = []
  hasSearched.value = false
  try {
    article.value = await apiRequest(`/api/v1/articles/${encodeURIComponent(slug)}`)
  } catch (err) {
    // Gene - Dec, 25, 2026: surface embed article fetch errors cleanly
    article.value = null
    errorMsg.value = err?.message || 'Unable to load this help guide.'
  } finally {
    loading.value = false
    setTimeout(notifyParentHeight, 100)
  }
}

async function quickSearch() {
  if (!q.value.trim()) {
    clearSearch()
    return
  }
  errorMsg.value = ''
  try {
    const res = await apiRequest(`/api/v1/search?q=${encodeURIComponent(q.value.trim())}&limit=10`)
    searchHits.value = res.items || []
    hasSearched.value = true
  } catch (err) {
    // Gene - Dec, 25, 2026: catch search failures in embed view
    searchHits.value = []
    hasSearched.value = true
    errorMsg.value = err?.message || 'Unable to search help guides right now.'
  } finally {
    setTimeout(notifyParentHeight, 80)
  }
}

async function loadEmbed() {
  loading.value = true
  errorMsg.value = ''
  searchHits.value = []
  hasSearched.value = false
  screenKey.value = String(route.query.screen || '')
  try {
    if (route.params.slug) {
      await openSlug(String(route.params.slug))
      return
    }
    const qs = new URLSearchParams()
    if (route.query.screen) qs.set('screen', String(route.query.screen))
    if (route.query.legacyDocId) qs.set('legacyDocId', String(route.query.legacyDocId))
    if (route.query.q) qs.set('q', String(route.query.q))
    const res = await apiRequest(`/api/v1/context?${qs.toString()}`)
    article.value = res.primaryArticle || null
    related.value = res.relatedArticles || []
  } catch (err) {
    // Gene - Dec, 25, 2026: catch initial context lookup errors cleanly
    article.value = null
    errorMsg.value = err?.message || 'Unable to load contextual help.'
  } finally {
    loading.value = false
    setTimeout(notifyParentHeight, 120)
  }
}

watch(() => route.fullPath, loadEmbed)

onMounted(async () => {
  await loadEmbed()
  if (typeof ResizeObserver !== 'undefined' && rootRef.value) {
    resizeObs = new ResizeObserver(notifyParentHeight)
    resizeObs.observe(rootRef.value)
  }
})

onBeforeUnmount(() => resizeObs?.disconnect())
</script>
