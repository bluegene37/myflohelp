<!-- Gene - Dec, 17, 2026: Dedicated public Workflows, Business Flows, and Data Charts gallery -->
<template>
  <div class="mx-auto max-w-7xl px-4 py-8 sm:px-6 space-y-6">
    <div class="flex flex-wrap items-center justify-between gap-4">
      <div>
        <div class="inline-flex items-center gap-2 rounded-full border border-[#C8E9D7] bg-[#ECF7F1] px-3 py-1 text-xs font-semibold text-[#077349] dark:border-[#1E332B] dark:bg-[#173026] dark:text-[#72CA9B]">
          <Workflow class="h-3.5 w-3.5" />
          Visual Process Maps &amp; Charts
        </div>
        <h1 class="mt-2 text-2xl sm:text-3xl font-extrabold text-[#10221B] dark:text-[#EDF5F0]">
          Workflows &amp; Business Flows
        </h1>
        <p class="mt-1 text-sm text-[#4B6359] dark:text-[#98B3A7]">
          Step-by-step business workflows, color-coded flowcharts, and operational charts.
        </p>
      </div>

      <RouterLink
        v-if="auth.hasMenu('workflows')"
        to="/studio/workflows"
        class="myflo-btn-primary !text-xs"
      >
        <Pencil class="h-3.5 w-3.5" />
        Manage Workflows in Studio
      </RouterLink>
    </div>

    <!-- Search & Kind Filters -->
    <div class="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[#E2EDE7] bg-white p-4 text-xs dark:border-[#1E332B] dark:bg-[#121F1A]">
      <div class="flex flex-wrap items-center gap-2 flex-1 min-w-[220px]">
        <div class="relative flex-1 max-w-sm">
          <Search class="pointer-events-none absolute left-3 top-2.5 h-3.5 w-3.5 text-[#4B6359]" />
          <input
            v-model="qFilter"
            type="text"
            placeholder="Filter workflows by title, step, or tag..."
            class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] pl-8 pr-3 py-2 focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#0B1411]"
          />
        </div>

        <select
          v-model="categoryFilter"
          aria-label="Filter by category"
          class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]"
        >
          <option value="">All Categories</option>
          <option v-for="cat in categories" :key="cat.slug" :value="cat.slug">{{ cat.name }}</option>
        </select>
      </div>

      <div class="flex flex-wrap items-center gap-1.5">
        <button
          v-for="tab in KIND_FILTERS"
          :key="tab.id"
          type="button"
          @click="kindFilter = tab.id"
          class="rounded-lg px-3 py-1.5 font-semibold transition"
          :class="kindFilter === tab.id
            ? 'bg-[#0A8F5C] text-white'
            : 'border border-[#DCEAE2] bg-[#F6FAF8] text-[#4B6359] hover:text-[#0A8F5C] dark:border-[#1E332B] dark:bg-[#0B1411] dark:text-[#98B3A7]'"
        >
          {{ tab.label }}
        </button>
      </div>
    </div>

    <div v-if="loading" class="grid grid-cols-1 gap-5 md:grid-cols-2 xl:grid-cols-3">
      <div
        v-for="i in 3"
        :key="i"
        class="h-72 animate-pulse rounded-2xl border border-[#E2EDE7] bg-white dark:border-[#1E332B] dark:bg-[#121F1A]"
      ></div>
    </div>

    <div
      v-else-if="filteredItems.length === 0"
      class="rounded-2xl border border-dashed border-[#C8E9D7] bg-white p-10 text-center space-y-3 dark:border-[#1E332B] dark:bg-[#121F1A]"
    >
      <Workflow class="mx-auto h-9 w-9 text-[#0A8F5C]" />
      <h2 class="text-base font-bold text-[#10221B] dark:text-[#EDF5F0]">
        {{ items.length === 0 ? 'No published workflows yet' : 'No workflows match your filters' }}
      </h2>
      <p class="text-xs text-[#4B6359] dark:text-[#98B3A7]">
        {{ items.length === 0
          ? 'Staff authors can build visual workflows, charts, and Mermaid flows in the Studio Workflows menu.'
          : 'Try clearing the search box or switching the category and type filter.' }}
      </p>
      <div class="flex justify-center gap-2 pt-1">
        <button
          v-if="items.length > 0"
          type="button"
          @click="resetFilters"
          class="myflo-btn-secondary !text-xs"
        >
          Reset Filters
        </button>
        <RouterLink
          v-if="auth.hasMenu('workflows')"
          to="/studio/workflows"
          class="myflo-btn-primary !text-xs"
        >
          Create Workflow in Studio
        </RouterLink>
      </div>
    </div>

    <div v-else class="grid grid-cols-1 gap-5 md:grid-cols-2 xl:grid-cols-3">
      <RouterLink
        v-for="entry in filteredItems"
        :key="entry.item.id"
        :to="`/docs/${entry.item.slug}`"
        class="group flex flex-col overflow-hidden rounded-2xl border border-[#E2EDE7] bg-white shadow-sm transition hover:-translate-y-0.5 hover:border-[#0A8F5C] hover:shadow-md dark:border-[#1E332B] dark:bg-[#121F1A]"
      >
        <div class="border-b border-[#E2EDE7] dark:border-[#1E332B]">
          <WorkflowThumbnail
            v-if="entry.diagram"
            :kind="entry.diagram.kind"
            :code="entry.diagram.code"
            height-class="h-48"
          />
          <div
            v-else
            class="flex h-48 flex-col items-center justify-center gap-2 bg-[#F6FAF8] px-4 text-center dark:bg-[#0B1411]"
          >
            <Workflow class="h-7 w-7 text-[#0A8F5C]" />
            <span class="text-xs font-medium text-[#4B6359] dark:text-[#98B3A7]">Visual workflow guide</span>
          </div>
        </div>

        <div class="flex flex-1 flex-col p-4 space-y-2.5">
          <div class="flex flex-wrap items-center gap-1.5 text-[10px] font-bold uppercase">
            <span class="rounded-full bg-[#ECF7F1] px-2 py-0.5 text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]">
              {{ kindLabelFor(entry.kind) }}
            </span>
            <span
              v-if="entry.item.category_name"
              class="rounded-full bg-[#F6FAF8] px-2 py-0.5 text-[#4B6359] border border-[#DCEAE2] dark:bg-[#0B1411] dark:border-[#1E332B] dark:text-[#98B3A7]"
            >
              {{ entry.item.category_name }}
            </span>
            <span
              v-if="entry.item.audience !== 'public'"
              class="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2 py-0.5 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300"
            >
              <Lock class="h-2.5 w-2.5" />
              {{ entry.item.audience }}
            </span>
          </div>

          <h2 class="text-base font-bold text-[#10221B] group-hover:text-[#0A8F5C] dark:text-[#EDF5F0] line-clamp-1">
            {{ entry.item.title }}
          </h2>
          <p class="flex-1 text-xs text-[#4B6359] dark:text-[#98B3A7] line-clamp-2">
            {{ entry.item.summary || entry.diagram?.stats?.title || 'Open to view the full workflow diagram and notes.' }}
          </p>

          <div class="flex items-center justify-between border-t border-[#E2EDE7] pt-2.5 text-[11px] text-[#4B6359] dark:border-[#1E332B] dark:text-[#98B3A7]">
            <span>{{ formatStats(entry.diagram, entry.diagramCount) }}</span>
            <span class="inline-flex items-center gap-1 font-semibold text-[#0A8F5C]">
              Open
              <ArrowRight class="h-3.5 w-3.5 transition-transform group-hover:translate-x-0.5" />
            </span>
          </div>
        </div>
      </RouterLink>
    </div>
  </div>
</template>

<script setup>
import { ArrowRight, Lock, Pencil, Search, Workflow } from 'lucide-vue-next'
import { computed, onMounted, ref } from 'vue'
import WorkflowThumbnail from '@/components/shared/WorkflowThumbnail.vue'
import { apiRequest } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'
import { countDiagramBlocks, extractPrimaryDiagram } from '@/utils/workflowModel'

const auth = useAuthStore()
const ui = useUiStore()

const items = ref([])
const categories = ref([])
const loading = ref(true)
const qFilter = ref('')
const kindFilter = ref('all')
const categoryFilter = ref('')

const KIND_FILTERS = [
  { id: 'all', label: 'All' },
  { id: 'workflow', label: 'Visual Workflow' },
  { id: 'chart', label: 'Data Chart' },
  { id: 'mermaid', label: 'Mermaid' }
]

function kindLabelFor(kind) {
  if (kind === 'chart') return 'Data Chart'
  if (kind === 'mermaid') return 'Mermaid'
  return 'Workflow'
}

function formatStats(diagram, totalCount) {
  if (!diagram) return 'Article workflow'
  const suffix = totalCount > 1 ? ` · ${totalCount} diagrams` : ''
  if (diagram.kind === 'workflow') {
    return `${diagram.stats.nodes} steps, ${diagram.stats.edges} arrows${suffix}`
  }
  if (diagram.kind === 'chart') {
    return `${diagram.stats.items} items (${diagram.stats.chartType})${suffix}`
  }
  return `${diagram.stats.lines} lines${suffix}`
}

const decoratedItems = computed(() =>
  items.value.map((item) => {
    const diagram = extractPrimaryDiagram(item.content_md)
    const diagramCount = countDiagramBlocks(item.content_md)
    return {
      item,
      diagram,
      diagramCount,
      kind: diagram?.kind || 'workflow'
    }
  })
)

const filteredItems = computed(() => {
  const q = qFilter.value.trim().toLowerCase()
  return decoratedItems.value.filter(({ item, diagram, kind }) => {
    if (kindFilter.value !== 'all' && kind !== kindFilter.value) return false
    if (categoryFilter.value && item.category_slug !== categoryFilter.value) return false
    if (!q) return true
    const haystack = [
      item.title,
      item.summary,
      item.category_name,
      ...(item.tags || []),
      diagram?.stats?.title || ''
    ]
      .join(' ')
      .toLowerCase()
    return haystack.includes(q)
  })
})

function resetFilters() {
  qFilter.value = ''
  kindFilter.value = 'all'
  categoryFilter.value = ''
}

onMounted(async () => {
  loading.value = true
  try {
    const [wfRes, catRes] = await Promise.all([
      apiRequest('/api/v1/articles?is_workflow=true&status=published&include_content=true&limit=50'),
      apiRequest('/api/v1/categories')
    ])
    items.value = wfRes.items || []
    categories.value = catRes.items || []
  } catch (err) {
    ui.notify(err.message || 'Failed to load workflows', 'error')
  } finally {
    loading.value = false
  }
})
</script>
