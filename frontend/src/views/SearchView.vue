<!-- Gene - Dec 12, 2026: Full search and category browse view with faceted filters -->
<template>
  <div class="mx-auto max-w-7xl px-4 py-8 sm:px-6">
    <div class="flex flex-col gap-6 lg:flex-row">
      <!-- Left Faceted Filters -->
      <aside class="w-full lg:w-64 shrink-0 space-y-5">
        <div class="rounded-2xl border border-[#E2EDE7] bg-white p-4 space-y-4 dark:border-[#1E332B] dark:bg-[#121F1A]">
          <h3 class="text-xs font-bold uppercase tracking-wider text-[#4B6359]">Filter Documents</h3>

          <div>
            <label class="block text-xs font-semibold mb-1.5">Category</label>
            <select v-model="filters.category" @change="runQuery" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 text-sm dark:border-[#1E332B] dark:bg-[#0B1411]">
              <option value="">All Categories</option>
              <option v-for="c in categories" :key="c.slug" :value="c.slug">
                {{ c.name }} ({{ c.published_count }})
              </option>
            </select>
          </div>

          <div>
            <label class="block text-xs font-semibold mb-1.5">Document Type</label>
            <select v-model="filters.doc_type" @change="runQuery" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 text-sm dark:border-[#1E332B] dark:bg-[#0B1411]">
              <option value="">All Types</option>
              <option value="user_guide">User Guide</option>
              <option value="how_to">How-To</option>
              <option value="release_note">Release Note</option>
              <option value="internal_sop">Internal SOP</option>
              <option value="dev_doc">Developer Doc</option>
            </select>
          </div>

          <div v-if="auth.isAuthenticated">
            <label class="block text-xs font-semibold mb-1.5">Audience</label>
            <select v-model="filters.audience" @change="runQuery" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 text-sm dark:border-[#1E332B] dark:bg-[#0B1411]">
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
              @change="runQuery"
              class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 text-sm dark:border-[#1E332B] dark:bg-[#0B1411]"
            />
          </div>
        </div>
      </aside>

      <!-- Results List -->
      <div class="flex-1 min-w-0 space-y-4">
        <form @submit.prevent="runQuery" class="flex gap-2">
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

        <div class="flex items-center justify-between text-xs text-[#4B6359] dark:text-[#98B3A7]">
          <span>
            Showing <strong>{{ results.length }}</strong> result{{ results.length === 1 ? '' : 's' }}
            <template v-if="tookMs !== null"> in {{ tookMs }} ms</template>
          </span>
          <button v-if="hasActiveFilter" type="button" @click="clearFilters" class="text-[#0A8F5C] hover:underline">
            Reset filters
          </button>
        </div>

        <div v-if="loading" class="py-12 text-center text-sm text-[#4B6359]">Searching...</div>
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
              <h3 class="text-base font-bold text-[#10221B] dark:text-[#EDF5F0]">{{ item.title }}</h3>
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
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
// Gene - Dec 12, 2026: Full-page search and category browser logic
import DOMPurify from 'dompurify'
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Search } from 'lucide-vue-next'
import { apiRequest } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import { useSearchStore } from '@/stores/search'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const searchStore = useSearchStore()

const categories = ref([])
const results = ref([])
const tookMs = ref(null)
const loading = ref(false)

const filters = reactive({
  q: '',
  category: '',
  doc_type: '',
  audience: '',
  year: ''
})

const hasActiveFilter = computed(() =>
  Boolean(filters.q || filters.category || filters.doc_type || filters.audience || filters.year)
)

function sanitizeSnippet(html) {
  return DOMPurify.sanitize(html || '', { ALLOWED_TAGS: ['mark'] })
}

function syncFromRoute() {
  filters.q = String(route.query.q || '')
  filters.category = String(route.params.slug || route.query.category || '')
  filters.doc_type = String(route.query.doc_type || '')
  filters.audience = String(route.query.audience || '')
  filters.year = String(route.query.year || '')
}

async function runQuery() {
  loading.value = true
  try {
    if (filters.q.trim()) {
      const res = await searchStore.deepSearch(filters)
      results.value = res.items || []
      tookMs.value = res.took_ms ?? null
    } else {
      const qs = new URLSearchParams()
      if (filters.category) qs.set('category', filters.category)
      if (filters.doc_type) qs.set('doc_type', filters.doc_type)
      if (filters.audience) qs.set('audience', filters.audience)
      if (filters.year) qs.set('year', filters.year)
      qs.set('limit', '60')
      const res = await apiRequest(`/api/v1/articles?${qs.toString()}`)
      results.value = res.items || []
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
  router.push('/search')
  runQuery()
}

watch(() => [route.fullPath], () => {
  syncFromRoute()
  runQuery()
})

onMounted(async () => {
  const catRes = await apiRequest('/api/v1/categories')
  categories.value = catRes.items || []
  syncFromRoute()
  runQuery()
})
</script>
