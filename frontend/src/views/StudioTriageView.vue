<!-- Gene - Dec 22, 2026: Import Triage Queue for deduplicating, classifying, and publishing imported docs -->
<template>
  <div class="space-y-5">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <div>
        <h1 class="text-2xl font-extrabold text-[#10221B] dark:text-[#EDF5F0]">Import Triage Queue</h1>
        <p class="text-xs text-[#4B6359] dark:text-[#98B3A7]">
          Review converted docs grouped by duplicate cluster &amp; year before approving to Draft or Publishing.
        </p>
      </div>
      <!-- Gene - Dec, 22, 2026: Add upload icon to import button -->
      <!-- <RouterLink to="/studio/import" class="myflo-btn-secondary !text-xs">+ Import More</RouterLink> -->
      <RouterLink to="/studio/import" class="myflo-btn-secondary !text-xs">
        <Upload class="h-3.5 w-3.5" />
        Import More
      </RouterLink>
    </div>

    <!-- Filters -->
    <div class="flex flex-wrap items-center gap-3 rounded-2xl border border-[#E2EDE7] bg-white p-4 text-xs dark:border-[#1E332B] dark:bg-[#121F1A]">
      <input
        v-model="filters.q"
        @input="debouncedLoadTriage"
        type="text"
        placeholder="Search title, filename, cluster..."
        class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-1.5 w-56 dark:border-[#1E332B] dark:bg-[#0B1411]"
      />
      <input
        v-model="filters.year"
        @change="resetAndLoadTriage"
        type="number"
        placeholder="Year (e.g. 2026)"
        class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-1.5 w-32 dark:border-[#1E332B] dark:bg-[#0B1411]"
      />
      <select v-model="filters.audience" @change="resetAndLoadTriage" class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-1.5 dark:border-[#1E332B] dark:bg-[#0B1411]">
        <option value="">All Audiences</option>
        <option value="public">Public (Customer)</option>
        <option value="internal">Internal Support</option>
        <option value="developer">Developer Docs</option>
      </select>
      <label class="flex items-center gap-1.5 font-medium">
        <input v-model="filters.duplicates_only" @change="resetAndLoadTriage" type="checkbox" class="rounded text-[#0A8F5C]" />
        Duplicates / Clusters Only
      </label>
      <label class="flex items-center gap-1.5 font-medium">
        <input v-model="filters.sent_only" @change="resetAndLoadTriage" type="checkbox" class="rounded text-[#0A8F5C]" />
        \Sent\ Copies Only
      </label>
    </div>

    <!-- Bulk Action Bar -->
    <div
      v-if="selectedIds.length > 0"
      class="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#0A8F5C] bg-[#ECF7F1] px-4 py-2.5 text-xs dark:bg-[#173026]"
    >
      <span class="font-bold text-[#077349] dark:text-[#52B667]">{{ selectedIds.length }} selected</span>
      <div class="flex flex-wrap items-center gap-2">
        <!-- Gene - Dec, 22, 2026: Add icons to triage bulk actions -->
        <!--
        <div v-if="canCreateEdit" class="inline-flex items-center gap-1">
          <select
            v-model="bulkAudience"
            aria-label="Set audience for selected items"
            class="rounded-lg border border-[#DCEAE2] bg-white px-2 py-1 text-xs dark:border-[#1E332B] dark:bg-[#121F1A]"
          >
            <option value="">Set Audience...</option>
            <option v-if="auth.hasAudience('public')" value="public">Public</option>
            <option v-if="auth.hasAudience('internal')" value="internal">Internal</option>
            <option v-if="auth.hasAudience('developer')" value="developer">Developer</option>
          </select>
          <button
            v-if="bulkAudience"
            type="button"
            @click="bulkAction('set_metadata', { audience: bulkAudience })"
            class="myflo-btn-secondary !py-1 !text-xs"
          >
            Apply
          </button>
        </div>
        <button v-if="canCreateEdit" type="button" @click="bulkAction('approve_draft')" class="myflo-btn-secondary !py-1 !text-xs">Move to Draft</button>
        <button v-if="canPublish" type="button" @click="bulkAction('publish')" class="myflo-btn-primary !py-1 !text-xs">Publish Selected</button>
        <button v-if="canPublish" type="button" @click="bulkAction('archive')" class="myflo-btn-secondary !py-1 !text-xs">Archive</button>
        <button v-if="canDelete" type="button" @click="bulkAction('delete')" class="rounded-lg bg-red-600 px-3 py-1 text-xs font-semibold text-white hover:bg-red-700">Delete</button>
        -->
        <div v-if="canCreateEdit" class="inline-flex items-center gap-1">
          <select
            v-model="bulkAudience"
            aria-label="Set audience for selected items"
            class="rounded-lg border border-[#DCEAE2] bg-white px-2 py-1 text-xs dark:border-[#1E332B] dark:bg-[#121F1A]"
          >
            <option value="">Set Audience...</option>
            <option v-if="auth.hasAudience('public')" value="public">Public</option>
            <option v-if="auth.hasAudience('internal')" value="internal">Internal</option>
            <option v-if="auth.hasAudience('developer')" value="developer">Developer</option>
          </select>
          <button
            v-if="bulkAudience"
            type="button"
            @click="bulkAction('set_metadata', { audience: bulkAudience })"
            class="myflo-btn-secondary !py-1 !text-xs"
          >
            Apply
          </button>
        </div>
        <button v-if="canCreateEdit" type="button" @click="bulkAction('approve_draft')" class="myflo-btn-secondary !py-1 !text-xs">
          <SquarePen class="h-3.5 w-3.5" />
          Move to Draft
        </button>
        <button v-if="canPublish" type="button" @click="bulkAction('publish')" class="myflo-btn-primary !py-1 !text-xs">
          <Globe class="h-3.5 w-3.5" />
          Publish Selected
        </button>
        <button v-if="canPublish" type="button" @click="bulkAction('archive')" class="myflo-btn-secondary !py-1 !text-xs">
          <Archive class="h-3.5 w-3.5" />
          Archive
        </button>
        <button v-if="canDelete" type="button" @click="bulkAction('delete')" class="inline-flex items-center gap-1.5 rounded-lg bg-red-600 px-3 py-1 text-xs font-semibold text-white hover:bg-red-700">
          <Trash2 class="h-3.5 w-3.5" />
          Delete
        </button>
      </div>
    </div>

    <!-- Triage Table -->
    <div class="rounded-2xl border border-[#E2EDE7] bg-white overflow-hidden dark:border-[#1E332B] dark:bg-[#121F1A]">
      <div class="overflow-x-auto">
        <table class="w-full text-left text-xs">
          <thead class="border-b border-[#E2EDE7] bg-[#F6FAF8] text-[#4B6359] dark:border-[#1E332B] dark:bg-[#0F1B17]">
            <tr>
              <th class="p-3 w-8"><input type="checkbox" :checked="allSelected" @change="toggleAll" /></th>
              <th class="p-3">Title &amp; Source File</th>
              <th class="p-3">Year / Flags</th>
              <th class="p-3">Suggested Audience</th>
              <th class="p-3">Cluster / Duplicate</th>
              <th class="p-3">Images</th>
              <th class="p-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-[#E2EDE7] dark:divide-[#1E332B]">
            <tr v-if="items.length === 0">
              <td colspan="7" class="p-8 text-center text-[#4B6359]">No items in Triage Queue matching filters.</td>
            </tr>
            <tr v-for="item in items" :key="item.article_id" class="hover:bg-[#F6FAF8]/60 dark:hover:bg-[#172821]">
              <td class="p-3">
                <input type="checkbox" :value="item.article_id" v-model="selectedIds" />
              </td>
              <td class="p-3 max-w-sm">
                <div class="font-bold text-[#10221B] dark:text-[#EDF5F0] truncate">{{ item.title }}</div>
                <div class="text-[11px] text-[#4B6359] font-mono truncate">{{ item.relative_path || item.original_filename }}</div>
              </td>
              <td class="p-3">
                <span v-if="item.source_year" class="rounded bg-slate-100 px-1.5 py-0.5 font-semibold dark:bg-slate-800">{{ item.source_year }}</span>
                <span v-if="item.is_sent_copy" class="ml-1 rounded bg-blue-100 px-1.5 py-0.5 text-[10px] font-bold text-blue-800">Sent</span>
              </td>
              <td class="p-3">
                <span
                  class="rounded-full px-2 py-0.5 text-[11px] font-semibold uppercase"
                  :class="item.audience === 'public' ? 'bg-[#ECF7F1] text-[#0A8F5C]' : 'bg-amber-100 text-amber-800'"
                >
                  {{ item.audience }}
                </span>
              </td>
              <td class="p-3 max-w-xs">
                <div v-if="item.cluster_count > 1" class="text-amber-700 font-semibold dark:text-amber-300">
                  Cluster ({{ item.cluster_count }}): {{ item.cluster_key }}
                </div>
                <div v-if="item.similar_article_id" class="text-[11px] text-[#4B6359] truncate">
                  {{ Math.round(item.similarity_score * 100) }}% match &rarr; {{ item.similar_article_title }}
                </div>
                <span v-if="item.cluster_count <= 1 && !item.similar_article_id" class="text-[#4B6359]">Unique</span>
              </td>
              <td class="p-3 font-mono">{{ item.image_count || 0 }}</td>
              <td class="p-3 text-right whitespace-nowrap">
                <!-- Gene - Dec, 17, 2026: Prevent reverse tabnabbing on external new-tab preview link -->
                <!-- <RouterLink :to="`/docs/${item.slug}`" target="_blank" class="text-[#4B6359] hover:text-[#0A8F5C] font-semibold">Preview</RouterLink> -->
                <!-- Gene - Dec, 22, 2026: Swap text-only triage actions for icon buttons with tooltips -->
                <!-- <RouterLink :to="`/docs/${item.slug}`" target="_blank" rel="noopener noreferrer" class="text-[#4B6359] hover:text-[#0A8F5C] font-semibold">Preview</RouterLink> -->
                <!-- <RouterLink v-if="canCreateEdit" :to="`/studio/editor/${item.article_id}`" class="text-[#0A8F5C] font-semibold hover:underline">Edit</RouterLink> -->
                <div class="inline-flex items-center justify-end gap-1.5">
                  <ActionIconButton
                    :to="`/docs/${item.slug}`"
                    target="_blank"
                    rel="noopener noreferrer"
                    tooltip="Preview article"
                    variant="neutral"
                  >
                    <Eye class="h-3.5 w-3.5" :stroke-width="1.85" />
                  </ActionIconButton>
                  <ActionIconButton
                    v-if="canCreateEdit"
                    :to="`/studio/editor/${item.article_id}`"
                    tooltip="Edit article"
                    variant="primary"
                  >
                    <SquarePen class="h-3.5 w-3.5" :stroke-width="1.85" />
                  </ActionIconButton>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <!-- Gene - Dec 26, 2026: Pagination bar for large triage queues -->
      <div
        v-if="totalCount > pageSize"
        class="flex flex-wrap items-center justify-between gap-3 border-t border-[#E2EDE7] bg-[#F6FAF8] px-4 py-3 text-xs dark:border-[#1E332B] dark:bg-[#0F1B17]"
      >
        <span class="text-[#4B6359] dark:text-[#98B3A7]">
          Showing <strong>{{ items.length }}</strong> of <strong>{{ totalCount }}</strong> triage items (Page {{ page }} of {{ totalPages }})
        </span>
        <div class="flex items-center gap-2">
          <button type="button" :disabled="page <= 1" @click="changePage(page - 1)" class="myflo-btn-secondary !px-3 !py-1 !text-xs disabled:opacity-40">
            &larr; Previous
          </button>
          <button type="button" :disabled="page >= totalPages" @click="changePage(page + 1)" class="myflo-btn-secondary !px-3 !py-1 !text-xs disabled:opacity-40">
            Next &rarr;
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
// Gene - Dec 12, 2026: Triage queue filtering and bulk action controller
// Gene - Dec, 16, 2026: Gate triage bulk actions and Edit links on access level permissions
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
// Gene - Dec, 22, 2026: Icons and tooltip button for triage actions
import { Archive, Eye, Globe, SquarePen, Trash2, Upload } from 'lucide-vue-next'
import ActionIconButton from '@/components/shared/ActionIconButton.vue'
import { apiRequest } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import { useSearchStore } from '@/stores/search'
import { useUiStore } from '@/stores/ui'

const emit = defineEmits(['refresh-counts'])
const auth = useAuthStore()
const ui = useUiStore()
const searchStore = useSearchStore()

const canCreateEdit = computed(() => auth.hasPermission('articles.create_edit'))
const canPublish = computed(() => auth.hasPermission('articles.publish'))
const canDelete = computed(() => auth.hasPermission('articles.delete'))

const items = ref([])
const selectedIds = ref([])
const bulkAudience = ref('')
const page = ref(1)
const pageSize = 50
const totalCount = ref(0)
const totalPages = computed(() => Math.max(1, Math.ceil(totalCount.value / pageSize)))
let searchTimer = null

const filters = reactive({
  q: '',
  year: '',
  audience: '',
  duplicates_only: false,
  sent_only: false
})

const allSelected = computed(() => items.value.length > 0 && selectedIds.value.length === items.value.length)

function toggleAll(e) {
  selectedIds.value = e.target.checked ? items.value.map((i) => i.article_id) : []
}

function resetAndLoadTriage() {
  page.value = 1
  loadTriage()
}

function debouncedLoadTriage() {
  clearTimeout(searchTimer)
  searchTimer = setTimeout(resetAndLoadTriage, 200)
}

function changePage(nextPage) {
  const clamped = Math.min(totalPages.value, Math.max(1, nextPage))
  if (clamped === page.value) return
  page.value = clamped
  loadTriage()
}

async function loadTriage() {
  try {
    const qs = new URLSearchParams({
      limit: String(pageSize),
      page: String(page.value)
    })
    if (filters.q.trim()) qs.set('q', filters.q.trim())
    if (filters.year) qs.set('year', String(filters.year))
    if (filters.audience) qs.set('audience', filters.audience)
    if (filters.duplicates_only) qs.set('duplicates_only', 'true')
    if (filters.sent_only) qs.set('sent_only', 'true')
    const res = await apiRequest(`/api/v1/imports/triage?${qs.toString()}`)
    items.value = res.items || []
    totalCount.value = Number(res.total ?? items.value.length)
    // Gene - Dec 26, 2026: Clear stale checkbox selection whenever the triage result set reloads
    selectedIds.value = []
  } catch (err) {
    ui.notify(err?.message || 'Failed to load triage queue', 'error')
  }
}

async function bulkAction(action, extra = {}) {
  if (!selectedIds.value.length) return
  if (action === 'delete') {
    const ok = await ui.confirm({
      title: 'Delete Triage Items?',
      message: `Permanently delete ${selectedIds.value.length} selected triage item(s)? This cannot be undone.`,
      confirmLabel: 'Delete Items',
      tone: 'danger'
    })
    if (!ok) return
  }
  try {
    await apiRequest('/api/v1/imports/triage/bulk-action', {
      method: 'POST',
      body: { article_ids: selectedIds.value, action, ...extra }
    })
    ui.notify(`Updated ${selectedIds.value.length} item(s)`)
    selectedIds.value = []
    bulkAudience.value = ''
    emit('refresh-counts')
    searchStore.loadSearchIndex(true)
    await loadTriage()
  } catch (err) {
    ui.notify(err?.message || 'Bulk action failed', 'error')
  }
}

onMounted(loadTriage)
onBeforeUnmount(() => clearTimeout(searchTimer))
</script>
