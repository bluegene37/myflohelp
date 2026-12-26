<!-- Gene - Dec 12, 2026: Full search and category browse view with faceted filters -->
<!-- Gene - Dec, 25, 2026: add URL-synced filters, clickable facet counts, sorting, pagination, fuzzy notice, and skeletons -->
<template>
  <div class="mx-auto max-w-7xl px-4 py-8 sm:px-6">
    <div class="flex flex-col gap-6 lg:flex-row">
      <!-- Left Faceted Filters -->
      <aside class="w-full lg:w-64 shrink-0 space-y-5">
        <div class="rounded-2xl border border-[#E2EDE7] bg-white p-4 space-y-4 dark:border-[#1E332B] dark:bg-[#121F1A]">
          <div class="flex items-center justify-between">
            <h3 class="text-xs font-bold uppercase tracking-wider text-[#4B6359]">Filter Documents</h3>
            <button v-if="hasActiveFilter" type="button" @click="clearFilters" class="text-[11px] font-semibold text-[#0A8F5C] hover:underline">
              Reset
            </button>
          </div>

          <div>
            <label class="block text-xs font-semibold mb-1.5">Category</label>
            <select v-model="filters.category" @change="applyFilters()" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 text-sm dark:border-[#1E332B] dark:bg-[#0B1411]">
              <option value="">All Categories</option>
              <option v-for="c in categories" :key="c.slug" :value="c.slug">
                {{ c.name }} ({{ facetCategoryCount(c.slug, c.published_count) }})
              </option>
            </select>
          </div>

          <div>
            <label class="block text-xs font-semibold mb-1.5">Document Type</label>
            <select v-model="filters.doc_type" @change="applyFilters()" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 text-sm dark:border-[#1E332B] dark:bg-[#0B1411]">
              <option value="">All Types</option>
              <option value="user_guide">User Guide</option>
              <option value="how_to">How-To</option>
              <option value="release_note">Release Note</option>
              <option value="internal_sop">Internal SOP</option>
              <option value="dev_doc">Developer Doc</option>
            </select>
            <div v-if="docTypeFacetChips.length" class="mt-2 flex flex-wrap gap-1">
              <button
                v-for="chip in docTypeFacetChips"
                :key="chip.key"
                type="button"
                @click="toggleFacet('doc_type', chip.key)"
                class="rounded-full border px-2 py-0.5 text-[11px] font-medium transition"
                :class="filters.doc_type === chip.key
                  ? 'border-[#0A8F5C] bg-[#0A8F5C] text-white'
                  : 'border-[#DCEAE2] bg-[#F6FAF8] text-[#4B6359] hover:border-[#0A8F5C] dark:border-[#1E332B] dark:bg-[#0B1411] dark:text-[#98B3A7]'"
              >
                {{ chip.label }} ({{ chip.count }})
              </button>
            </div>
          </div>

          <div v-if="auth.isAuthenticated">
            <label class="block text-xs font-semibold mb-1.5">Audience</label>
            <select v-model="filters.audience" @change="applyFilters()" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 text-sm dark:border-[#1E332B] dark:bg-[#0B1411]">
              <option value="">All Allowed</option>
              <option value="public">Public (Customers)</option>
              <option value="internal">Internal Support</option>
              <option value="developer">Developer Docs</option>
            </select>
          </div>

          <div>
            <label class="block text-xs font-semibold mb-1.5">Year</label>
            <input
              v-model="filters.year"
              type="number"
              placeholder="e.g. 2026"
              @change="applyFilters()"
              class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 text-sm dark:border-[#1E332B] dark:bg-[#0B1411]"
            />
            <div v-if="yearFacetChips.length" class="mt-2 flex flex-wrap gap-1">
              <button
                v-for="chip in yearFacetChips"
                :key="chip.key"
                type="button"
                @click="toggleFacet('year', chip.key)"
                class="rounded-full border px-2 py-0.5 text-[11px] font-mono transition"
                :class="String(filters.year) === String(chip.key)
                  ? 'border-[#0A8F5C] bg-[#0A8F5C] text-white'
                  : 'border-[#DCEAE2] bg-[#F6FAF8] text-[#4B6359] hover:border-[#0A8F5C] dark:border-[#1E332B] dark:bg-[#0B1411] dark:text-[#98B3A7]'"
              >
                {{ chip.key }} ({{ chip.count }})
              </button>
            </div>
          </div>
        </div>
      </aside>

      <!-- Results List -->
      <div class="flex-1 min-w-0 space-y-4">
        <!-- Gene - Dec 26, 2026: Accessible page heading for search and category browse views -->
        <h1 class="text-xl font-extrabold tracking-tight text-[#10221B] dark:text-[#EDF5F0]">
          {{ activeCategoryName ? `${activeCategoryName} Guides` : 'Search & Browse Guides' }}
        </h1>
        <form @submit.prevent="applyFilters()" class="flex gap-2">
          <div class="relative flex-1">
            <Search class="absolute left-3.5 top-3 h-4 w-4 text-[#0A8F5C]" />
            <input
              v-model="filters.q"
              type="text"
              placeholder="Search keywords across titles, headings, body, and screen keys..."
              class="w-full rounded-xl border border-[#DCEAE2] bg-white py-2.5 pl-10 pr-4 text-sm shadow-sm focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#121F1A]"
            />
          </div>
          <button type="submit" class="myflo-btn-primary">Search</button>
        </form>

        <div class="flex flex-wrap items-center justify-between gap-2 text-xs text-[#4B6359] dark:text-[#98B3A7]">
          <span>
            Showing <strong>{{ results.length }}</strong> of <strong>{{ totalCount }}</strong> result{{ totalCount === 1 ? '' : 's' }}
            <template v-if="tookMs !== null"> in {{ tookMs }} ms</template>
          </span>
          <div class="flex items-center gap-2">
            <label for="search-sort" class="font-semibold">Sort:</label>
            <select
              id="search-sort"
              v-model="filters.sort"
              @change="applyFilters()"
              class="rounded-lg border border-[#DCEAE2] bg-white px-2.5 py-1 text-xs font-medium text-[#10221B] dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#EDF5F0]"
            >
              <option v-if="filters.q.trim()" value="relevance">Best match</option>
              <option value="updated">Recently updated</option>
              <option value="popular">Most popular</option>
              <option value="title">Title (A–Z)</option>
            </select>
            <button v-if="hasActiveFilter" type="button" @click="clearFilters" class="text-[#0A8F5C] hover:underline">
              Reset filters
            </button>
          </div>
        </div>

        <!-- Fuzzy Fallback Notice -->
        <div
          v-if="fuzzyFallback && results.length > 0"
          class="rounded-xl border border-amber-200 bg-amber-50 px-4 py-2.5 text-xs text-amber-900 dark:border-amber-900/60 dark:bg-amber-950/30 dark:text-amber-200"
        >
          No exact match for <strong>"{{ filters.q }}"</strong>. Showing closest fuzzy matches instead.
        </div>

        <!-- Skeleton Loading State -->
        <div v-if="loading" class="space-y-3" aria-label="Searching guides">
          <div
            v-for="n in 4"
            :key="`search-skel-${n}`"
            class="animate-pulse rounded-2xl border border-[#E2EDE7] bg-white p-5 space-y-2.5 dark:border-[#1E332B] dark:bg-[#121F1A]"
          >
            <div class="flex items-center justify-between gap-4">
              <div class="h-4 w-2/3 rounded bg-[#E2EDE7] dark:bg-[#1E332B]"></div>
              <div class="h-5 w-20 rounded-full bg-[#ECF7F1] dark:bg-[#173026]"></div>
            </div>
            <div class="h-3 w-full rounded bg-[#EFF5F2] dark:bg-[#172821]"></div>
            <div class="h-3 w-4/5 rounded bg-[#EFF5F2] dark:bg-[#172821]"></div>
          </div>
        </div>

        <div v-else-if="results.length === 0" class="rounded-2xl border border-[#E2EDE7] bg-white p-10 text-center text-sm text-[#4B6359] dark:border-[#1E332B] dark:bg-[#121F1A]">
          No guides matched your filters. Try broader keywords or clear a filter.
        </div>

        <div v-else class="space-y-3">
          <RouterLink
            v-for="item in results"
            :key="item.id"
            :to="item.matched_section ? `/docs/${item.slug}#${item.matched_section.id}` : `/docs/${item.slug}`"
            class="block rounded-2xl border border-[#E2EDE7] bg-white p-5 shadow-sm transition hover:border-[#0A8F5C] dark:border-[#1E332B] dark:bg-[#121F1A]"
          >
            <div class="flex flex-wrap items-center justify-between gap-2">
              <h3
                v-if="item.title_highlight"
                class="text-base font-bold text-[#10221B] dark:text-[#EDF5F0]"
                v-html="sanitizeSnippet(item.title_highlight)"
              ></h3>
              <h3 v-else class="text-base font-bold text-[#10221B] dark:text-[#EDF5F0]">{{ item.title }}</h3>
              <div class="flex items-center gap-1.5">
                <span v-if="item.audience !== 'public'" class="rounded px-2 py-0.5 text-[10px] font-bold uppercase bg-amber-100 text-amber-800">
                  {{ item.audience }}
                </span>
                <span class="rounded-full bg-[#ECF7F1] px-2.5 py-0.5 text-xs font-medium text-[#077349] dark:bg-[#173026] dark:text-[#52B667]">
                  {{ item.category_name }}
                </span>
              </div>
            </div>
            <p
              v-if="item.snippet"
              class="mt-1.5 text-xs leading-relaxed text-[#4B6359] dark:text-[#98B3A7]"
              v-html="sanitizeSnippet(item.snippet)"
            ></p>
            <p v-else-if="item.summary" class="mt-1.5 text-xs text-[#4B6359] dark:text-[#98B3A7]">
              {{ item.summary }}
            </p>
            <div class="mt-2 flex items-center gap-3 text-[11px] text-[#4B6359]">
              <span>{{ item.doc_type.replace('_', ' ') }}</span>
              <span v-if="item.source_year">&bull; {{ item.source_year }}</span>
              <span v-if="item.matched_section" class="font-semibold text-[#0A8F5C]">
                &bull; Section: {{ item.matched_section.text }}
              </span>
            </div>
          </RouterLink>

          <!-- Pagination Bar -->
          <div
            v-if="totalPages > 1"
            class="flex items-center justify-between gap-3 rounded-xl border border-[#E2EDE7] bg-white px-4 py-3 text-xs dark:border-[#1E332B] dark:bg-[#121F1A]"
          >
            <button
              type="button"
              :disabled="page <= 1"
              @click="goToPage(page - 1)"
              class="myflo-btn-secondary !px-3 !py-1.5 !text-xs disabled:opacity-40"
            >
              &larr; Previous
            </button>
            <span class="font-medium text-[#4B6359] dark:text-[#98B3A7]">
              Page <strong class="text-[#10221B] dark:text-[#EDF5F0]">{{ page }}</strong> of {{ totalPages }}
            </span>
            <button
              type="button"
              :disabled="page >= totalPages"
              @click="goToPage(page + 1)"
              class="myflo-btn-secondary !px-3 !py-1.5 !text-xs disabled:opacity-40"
            >
              Next &rarr;
            </button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
// Gene - Dec 12, 2026: Full-page search and category browser logic
// Gene - Dec, 25, 2026: sync filters/sort/page to URL, display facet chips, fuzzy banner, and pagination
import DOMPurify from 'dompurify'
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Search } from 'lucide-vue-next'
import { apiRequest } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import { useSearchStore } from '@/stores/search'

const PAGE_SIZE = 20
const DOC_TYPE_LABELS = {
  user_guide: 'User Guide',
  how_to: 'How-To',
  release_note: 'Release Note',
  internal_sop: 'Internal SOP',
  dev_doc: 'Dev Doc'
}

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const searchStore = useSearchStore()

const categories = ref([])
const results = ref([])
const totalCount = ref(0)
const page = ref(1)
const facets = ref({ categories: {}, doc_types: {}, audiences: {}, years: {} })
const fuzzyFallback = ref(false)
const tookMs = ref(null)
const loading = ref(false)

const filters = reactive({
  q: '',
  category: '',
  doc_type: '',
  audience: '',
  year: '',
  sort: 'updated'
})

const hasActiveFilter = computed(() =>
  Boolean(filters.q || filters.category || filters.doc_type || filters.audience || filters.year)
)
const activeCategoryName = computed(() => {
  if (!filters.category) return ''
  return categories.value.find((c) => c.slug === filters.category)?.name || ''
})

const totalPages = computed(() => Math.max(1, Math.ceil(totalCount.value / PAGE_SIZE)))

const docTypeFacetChips = computed(() =>
  Object.entries(facets.value.doc_types || {})
    .filter(([, count]) => count > 0)
    .map(([key, count]) => ({ key, label: DOC_TYPE_LABELS[key] || key.replace('_', ' '), count }))
)

const yearFacetChips = computed(() =>
  Object.entries(facets.value.years || {})
    .filter(([, count]) => count > 0)
    .sort((a, b) => Number(b[0]) - Number(a[0]))
    .map(([key, count]) => ({ key, count }))
)

function facetCategoryCount(slug, fallbackCount) {
  if (filters.q.trim() && facets.value.categories && Object.keys(facets.value.categories).length > 0) {
    return facets.value.categories[slug] ?? 0
  }
  return fallbackCount
}

function sanitizeSnippet(html) {
  return DOMPurify.sanitize(html || '', { ALLOWED_TAGS: ['mark'] })
}

function syncFromRoute() {
  filters.q = String(route.query.q || '')
  filters.category = String(route.params.slug || route.query.category || '')
  filters.doc_type = String(route.query.doc_type || '')
  filters.audience = String(route.query.audience || '')
  filters.year = String(route.query.year || '')
  const rawSort = String(route.query.sort || '')
  filters.sort = rawSort || (filters.q.trim() ? 'relevance' : 'updated')
  const parsedPage = Number.parseInt(String(route.query.page || '1'), 10)
  page.value = Number.isFinite(parsedPage) && parsedPage > 0 ? parsedPage : 1
}

function buildRouteQuery(targetPage = 1) {
  const query = {}
  if (filters.q.trim()) query.q = filters.q.trim()
  if (filters.category) query.category = filters.category
  if (filters.doc_type) query.doc_type = filters.doc_type
  if (filters.audience) query.audience = filters.audience
  if (filters.year) query.year = String(filters.year)
  const defaultSort = filters.q.trim() ? 'relevance' : 'updated'
  if (filters.sort && filters.sort !== defaultSort) query.sort = filters.sort
  if (targetPage > 1) query.page = String(targetPage)
  return query
}

async function navigateFilters(targetPage = 1) {
  const nextRoute = { path: '/search', query: buildRouteQuery(targetPage) }
  const resolved = typeof router.resolve === 'function' ? router.resolve(nextRoute) : null
  // Gene - Dec 26, 2026: Avoid double-querying when route.fullPath watcher triggers runQuery()
  if (resolved && resolved.fullPath !== route.fullPath) {
    await router.replace(nextRoute)
  } else if (!resolved) {
    await router.replace(nextRoute)
    await runQuery()
  } else {
    await runQuery()
  }
}

function applyFilters() {
  if (!filters.q.trim() && filters.sort === 'relevance') {
    filters.sort = 'updated'
  }
  page.value = 1
  if (filters.q.trim()) {
    searchStore.recordRecentSearch(filters.q)
  }
  navigateFilters(1)
}

function toggleFacet(field, value) {
  filters[field] = String(filters[field]) === String(value) ? '' : String(value)
  applyFilters()
}

function goToPage(nextPage) {
  const clamped = Math.min(totalPages.value, Math.max(1, nextPage))
  if (clamped === page.value) return
  page.value = clamped
  navigateFilters(clamped)
  window.scrollTo?.({ top: 0, behavior: 'smooth' })
}

async function runQuery() {
  loading.value = true
  try {
    if (filters.q.trim()) {
      const res = await searchStore.deepSearch({
        q: filters.q.trim(),
        category: filters.category,
        doc_type: filters.doc_type,
        audience: filters.audience,
        year: filters.year,
        sort: filters.sort || 'relevance',
        page: page.value,
        limit: PAGE_SIZE
      })
      results.value = res.items || []
      totalCount.value = Number(res.total ?? results.value.length)
      facets.value = res.facets || { categories: {}, doc_types: {}, audiences: {}, years: {} }
      fuzzyFallback.value = Boolean(res.fuzzy_fallback)
      tookMs.value = res.took_ms ?? null
    } else {
      const qs = new URLSearchParams()
      if (filters.category) qs.set('category', filters.category)
      if (filters.doc_type) qs.set('doc_type', filters.doc_type)
      if (filters.audience) qs.set('audience', filters.audience)
      if (filters.year) qs.set('year', filters.year)
      qs.set('sort', filters.sort === 'relevance' ? 'updated' : filters.sort)
      qs.set('page', String(page.value))
      qs.set('limit', String(PAGE_SIZE))
      const res = await apiRequest(`/api/v1/articles?${qs.toString()}`)
      results.value = res.items || []
      totalCount.value = Number(res.total ?? results.value.length)
      facets.value = { categories: {}, doc_types: {}, audiences: {}, years: {} }
      fuzzyFallback.value = false
      tookMs.value = null
    }
  } finally {
    loading.value = false
  }
}

function clearFilters() {
  filters.q = ''
  filters.category = ''
  filters.doc_type = ''
  filters.audience = ''
  filters.year = ''
  filters.sort = 'updated'
  page.value = 1
  navigateFilters(1)
}

watch(() => route.fullPath, () => {
  syncFromRoute()
  runQuery()
})

onMounted(async () => {
  try {
    const catRes = await apiRequest('/api/v1/categories')
    categories.value = catRes.items || []
  } catch {
    categories.value = []
  }
  syncFromRoute()
  runQuery()
})
</script>
