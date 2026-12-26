<!-- Gene - Dec 12, 2026: Public myFLO Help Center home page with emerald ribbon hero, categories, and latest guides -->
<template>
  <!-- <div> -->
  <!-- Gene - Dec, 25, 2026: keep home view inside mobile viewport width -->
  <div class="overflow-x-hidden">
    <!-- Hero Search Banner -->
    <section class="myflo-hero-gradient relative overflow-hidden py-14 text-white">
      <div class="absolute inset-0 opacity-10 bg-[radial-gradient(circle_at_top_right,_white_0%,_transparent_60%)]"></div>
      <div class="relative mx-auto max-w-4xl px-4 text-center sm:px-6">
        <div class="inline-flex items-center gap-2 rounded-full bg-white/15 px-3.5 py-1 text-xs font-semibold backdrop-blur-sm mb-4">
          <span>myFLO User Manual &amp; Knowledge Base</span>
        </div>
        <h1 class="text-3xl font-extrabold tracking-tight sm:text-4xl">
          How can we help you with myFLO today?
        </h1>
        <p class="mt-2 text-sm text-white/90 sm:text-base">
          Search customer user guides, step-by-step workflows, screen help, and monthly release notes.
        </p>

        <form @submit.prevent="submitHeroSearch" class="mx-auto mt-7 flex max-w-2xl items-center gap-2 rounded-2xl bg-white p-2 shadow-xl">
          <Search class="ml-3 h-5 w-5 shrink-0 text-[#0A8F5C]" />
          <input
            v-model="heroQuery"
            type="text"
            placeholder="Search guides, e.g. Job Scheduler, Dashboard Studio, Gmail, Invoices..."
            class="w-full bg-transparent px-2 py-2 text-sm text-[#10221B] placeholder-[#7B9288] focus:outline-none sm:text-base"
          />
          <button type="submit" class="myflo-btn-primary !rounded-xl !px-5 !py-2.5">
            Search
          </button>
        </form>

        <div class="mt-3 flex flex-wrap items-center justify-center gap-2 text-xs text-white/90">
          <span>Quick tip: Press</span>
          <button
            type="button"
            @click="search.openPalette()"
            class="rounded bg-white/20 px-2 py-0.5 font-mono font-semibold hover:bg-white/30"
          >
            Ctrl + K
          </button>
          <span>from any page to search instantly</span>
        </div>
      </div>
    </section>

    <div class="mx-auto max-w-7xl px-4 py-10 sm:px-6 space-y-12">
      <div
        v-if="loadError"
        role="alert"
        class="rounded-2xl border border-red-200 bg-red-50 px-4 py-3 text-xs text-red-700 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-300"
      >
        {{ loadError }}
      </div>
      <!-- Category Cards -->
      <section>
        <div class="mb-5 flex items-center justify-between">
          <h2 class="text-xl font-bold text-[#10221B] dark:text-[#EDF5F0]">Browse by Module &amp; Topic</h2>
          <RouterLink to="/search" class="text-sm font-semibold text-[#0A8F5C] hover:underline">
            View all documents &rarr;
          </RouterLink>
        </div>

        <!-- Gene - Dec 22, 2026: Skeleton cards while loading to avoid empty-state flash and CLS -->
        <div v-if="loading" class="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <div
            v-for="n in 6"
            :key="`cat-skel-${n}`"
            class="animate-pulse rounded-2xl border border-[#E2EDE7] bg-white p-5 dark:border-[#1E332B] dark:bg-[#121F1A]"
          >
            <div class="flex items-start justify-between gap-3">
              <div class="h-10 w-10 rounded-xl bg-[#ECF7F1] dark:bg-[#173026]"></div>
              <div class="h-5 w-14 rounded-full bg-[#E2EDE7] dark:bg-[#1E332B]"></div>
            </div>
            <div class="mt-4 h-4 w-2/3 rounded bg-[#E2EDE7] dark:bg-[#1E332B]"></div>
            <div class="mt-2 h-3 w-full rounded bg-[#EFF5F2] dark:bg-[#172821]"></div>
          </div>
        </div>
        <div v-else class="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <RouterLink
            v-for="cat in categories"
            :key="cat.id"
            :to="`/category/${cat.slug}`"
            class="group rounded-2xl border border-[#E2EDE7] bg-white p-5 shadow-sm transition hover:-translate-y-0.5 hover:border-[#0A8F5C] hover:shadow-md dark:border-[#1E332B] dark:bg-[#121F1A]"
          >
            <div class="flex items-start justify-between gap-3">
              <div class="flex h-10 w-10 items-center justify-center rounded-xl bg-[#ECF7F1] text-[#0A8F5C] transition group-hover:bg-[#0A8F5C] group-hover:text-white dark:bg-[#173026] dark:text-[#52B667]">
                <component :is="iconFor(cat.icon)" class="h-5 w-5" />
              </div>
              <div class="flex items-center gap-1.5">
                <span
                  v-if="cat.default_audience !== 'public'"
                  class="rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-bold uppercase text-amber-800 dark:bg-amber-950 dark:text-amber-300"
                >
                  {{ cat.default_audience }}
                </span>
                <span class="rounded-full bg-[#F6FAF8] px-2.5 py-0.5 text-xs font-semibold text-[#4B6359] border border-[#E2EDE7] dark:bg-[#0B1411] dark:border-[#1E332B] dark:text-[#98B3A7]">
                  {{ cat.published_count }} docs
                </span>
              </div>
            </div>
            <h3 class="mt-4 text-base font-bold text-[#10221B] group-hover:text-[#0A8F5C] dark:text-[#EDF5F0]">
              {{ cat.name }}
            </h3>
            <p class="mt-1 text-xs leading-relaxed text-[#4B6359] dark:text-[#98B3A7]">
              {{ cat.description }}
            </p>
          </RouterLink>
        </div>
      </section>

      <!-- Popular & Recent Guides + Release Notes -->
      <section class="grid gap-8 lg:grid-cols-2">
        <!-- Gene - Dec, 25, 2026: add min-w-0 to home cards and constrain category pills on 375px screens -->
        <div class="min-w-0 rounded-2xl border border-[#E2EDE7] bg-white p-6 dark:border-[#1E332B] dark:bg-[#121F1A]">
          <div class="mb-4 flex items-center justify-between">
            <h2 class="text-lg font-bold text-[#10221B] dark:text-[#EDF5F0]">Recently Updated Guides</h2>
            <Clock class="h-4 w-4 text-[#0A8F5C]" />
          </div>
          <div v-if="loading" class="divide-y divide-[#E2EDE7] dark:divide-[#1E332B]">
            <div v-for="n in 4" :key="`rec-skel-${n}`" class="animate-pulse py-3 space-y-1.5">
              <div class="h-4 w-3/4 rounded bg-[#E2EDE7] dark:bg-[#1E332B]"></div>
              <div class="h-3 w-1/2 rounded bg-[#EFF5F2] dark:bg-[#172821]"></div>
            </div>
          </div>
          <div v-else-if="recentArticles.length === 0" class="py-6 text-sm text-[#4B6359]">No published articles yet.</div>
          <div v-else class="divide-y divide-[#E2EDE7] dark:divide-[#1E332B]">
            <RouterLink
              v-for="art in recentArticles"
              :key="art.id"
              :to="`/docs/${art.slug}`"
              class="flex items-start justify-between gap-3 py-3 group"
            >
              <div class="min-w-0 flex-1">
                <div class="text-sm font-semibold text-[#10221B] group-hover:text-[#0A8F5C] dark:text-[#EDF5F0] truncate">
                  {{ art.title }}
                </div>
                <div class="mt-0.5 text-xs text-[#4B6359] line-clamp-1 dark:text-[#98B3A7]">
                  {{ art.summary || art.category_name }}
                </div>
              </div>
              <span class="shrink-0 max-w-[42%] truncate rounded-full bg-[#ECF7F1] px-2 py-0.5 text-[11px] font-medium text-[#077349] dark:bg-[#173026] dark:text-[#52B667]">
                {{ art.category_name }}
              </span>
            </RouterLink>
          </div>
        </div>

        <div class="min-w-0 rounded-2xl border border-[#E2EDE7] bg-white p-6 dark:border-[#1E332B] dark:bg-[#121F1A]">
          <div class="mb-4 flex items-center justify-between">
            <h2 class="text-lg font-bold text-[#10221B] dark:text-[#EDF5F0]">Popular &amp; Featured Help</h2>
            <TrendingUp class="h-4 w-4 text-[#0A8F5C]" />
          </div>
          <div v-if="loading" class="divide-y divide-[#E2EDE7] dark:divide-[#1E332B]">
            <div v-for="n in 4" :key="`pop-skel-${n}`" class="animate-pulse py-3 space-y-1.5">
              <div class="h-4 w-3/4 rounded bg-[#E2EDE7] dark:bg-[#1E332B]"></div>
              <div class="h-3 w-1/2 rounded bg-[#EFF5F2] dark:bg-[#172821]"></div>
            </div>
          </div>
          <div v-else-if="popularArticles.length === 0" class="py-6 text-sm text-[#4B6359]">No published articles yet.</div>
          <div v-else class="divide-y divide-[#E2EDE7] dark:divide-[#1E332B]">
            <RouterLink
              v-for="art in popularArticles"
              :key="art.id"
              :to="`/docs/${art.slug}`"
              class="flex items-start justify-between gap-3 py-3 group"
            >
              <div class="min-w-0 flex-1">
                <div class="text-sm font-semibold text-[#10221B] group-hover:text-[#0A8F5C] dark:text-[#EDF5F0] truncate">
                  {{ art.title }}
                </div>
                <div class="mt-0.5 text-xs text-[#4B6359] line-clamp-1 dark:text-[#98B3A7]">
                  {{ art.summary || art.category_name }}
                </div>
              </div>
              <span class="shrink-0 text-xs font-mono text-[#4B6359] dark:text-[#98B3A7]">
                {{ art.doc_type.replace('_', ' ') }}
              </span>
            </RouterLink>
          </div>
        </div>
      </section>
    </div>
  </div>
</template>

<script setup>
// Gene - Dec 12, 2026: Home view data loader and dynamic module icons
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import {
  BarChart3,
  BookOpen,
  Calendar,
  Clock,
  Code2,
  CreditCard,
  Plug,
  Rocket,
  Search,
  Shield,
  Smartphone,
  Sparkles,
  TrendingUp
} from 'lucide-vue-next'
import { apiRequest } from '@/services/api'
import { useSearchStore } from '@/stores/search'

const router = useRouter()
const search = useSearchStore()

const heroQuery = ref('')
const loading = ref(true)
const loadError = ref('')
const categories = ref([])
const recentArticles = ref([])
const popularArticles = ref([])

const ICON_MAP = {
  Rocket,
  Calendar,
  BarChart3,
  Smartphone,
  Plug,
  CreditCard,
  Sparkles,
  Shield,
  Code2,
  BookOpen
}

function iconFor(name) {
  return ICON_MAP[name] || BookOpen
}

function submitHeroSearch() {
  router.push({ path: '/search', query: heroQuery.value.trim() ? { q: heroQuery.value.trim() } : {} })
}

onMounted(async () => {
  loadError.value = ''
  try {
    const [catRes, recRes, popRes] = await Promise.all([
      apiRequest('/api/v1/categories'),
      apiRequest('/api/v1/articles?sort=updated&limit=6'),
      apiRequest('/api/v1/articles?sort=popular&limit=6')
    ])
    categories.value = catRes.items || []
    recentArticles.value = recRes.items || []
    popularArticles.value = popRes.items || []
  } catch (err) {
    // Gene - Dec 26, 2026: Catch home data load errors cleanly instead of unhandled rejections
    loadError.value = err?.message || 'Unable to load guides right now. Please refresh shortly.'
  } finally {
    loading.value = false
  }
})
</script>
