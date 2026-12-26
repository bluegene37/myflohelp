<!-- Gene - Dec 12, 2026: Staff Studio full article inventory manager across statuses and audiences -->
<template>
  <div class="space-y-5">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <div>
        <h1 class="text-2xl font-extrabold text-[#10221B] dark:text-[#EDF5F0]">All Articles</h1>
        <p class="text-xs text-[#4B6359]">Manage Drafts, In Review, Published, Archived, and Triage documents.</p>
      </div>
      <!-- Gene - Dec, 16, 2026: Add template picker launch alongside blank article creation -->
      <div v-if="canCreateEdit" class="flex flex-wrap gap-2">
        <!-- Gene - Dec, 22, 2026: Add icons to header actions -->
        <!--
        <button type="button" @click="showTemplatePicker = true" class="myflo-btn-secondary">
          New from Template
        </button>
        <RouterLink to="/studio/editor" class="myflo-btn-primary">+ New Article</RouterLink>
        -->
        <button type="button" @click="showTemplatePicker = true" class="myflo-btn-secondary">
          <LayoutTemplate class="h-3.5 w-3.5 text-[#0A8F5C]" />
          New from Template
        </button>
        <RouterLink to="/studio/editor" class="myflo-btn-primary">
          <Plus class="h-4 w-4" />
          New Article
        </RouterLink>
      </div>
    </div>

    <div class="flex flex-wrap gap-3 rounded-2xl border border-[#E2EDE7] bg-white p-4 text-xs dark:border-[#1E332B] dark:bg-[#121F1A]">
      <input
        v-model="qFilter"
        @input="debouncedLoad"
        type="text"
        placeholder="Search title, slug, or tag..."
        class="w-full sm:w-64 rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-1.5 focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#0B1411]"
      />

      <select v-model="statusFilter" @change="resetAndLoad" class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-1.5 dark:border-[#1E332B] dark:bg-[#0B1411]">
        <option value="all">All Statuses</option>
        <option value="published">Published</option>
        <option value="draft">Draft</option>
        <option value="in_review">In Review</option>
        <option value="triage">Triage</option>
        <option value="archived">Archived</option>
      </select>

      <select v-model="audienceFilter" @change="resetAndLoad" class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-1.5 dark:border-[#1E332B] dark:bg-[#0B1411]">
        <option value="">All Audiences</option>
        <option value="public">Public</option>
        <option value="internal">Internal</option>
        <option value="developer">Developer</option>
      </select>

      <select v-model="categoryFilter" @change="resetAndLoad" class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-1.5 dark:border-[#1E332B] dark:bg-[#0B1411]">
        <option value="">All Categories</option>
        <option v-for="c in categories" :key="c.slug" :value="c.slug">{{ c.name }}</option>
      </select>

      <!-- Gene - Dec, 17, 2026: Filter between standard articles and dedicated workflow entries -->
      <select v-model="workflowFilter" @change="resetAndLoad" class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-1.5 dark:border-[#1E332B] dark:bg-[#0B1411]">
        <option value="">All Types</option>
        <option value="false">Articles Only</option>
        <option value="true">Workflows Only</option>
      </select>

      <!-- Gene - Dec, 25, 2026: quick toggle for articles past their review_due_at date -->
      <label class="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-1.5 font-semibold text-[#10221B] dark:border-[#1E332B] dark:bg-[#0B1411] dark:text-[#EDF5F0]">
        <input v-model="needsReviewOnly" @change="resetAndLoad" type="checkbox" class="rounded accent-[#0A8F5C]" />
        Needs Review
      </label>
    </div>

    <!-- Bulk Action Bar -->
    <div
      v-if="selectedIds.length > 0"
      class="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#0A8F5C] bg-[#ECF7F1] px-4 py-2.5 text-xs dark:bg-[#173026]"
    >
      <span class="font-bold text-[#077349] dark:text-[#52B667]">{{ selectedIds.length }} selected</span>
      <div class="flex flex-wrap items-center gap-2">
        <!-- Gene - Dec, 22, 2026: Add icons to bulk action buttons -->
        <!--
        <button v-if="canPublish" type="button" @click="runBulk('publish')" class="myflo-btn-primary !py-1 !text-xs">Publish</button>
        <button v-if="canCreateEdit" type="button" @click="runBulk('draft')" class="myflo-btn-secondary !py-1 !text-xs">Move to Draft</button>
        <button v-if="canPublish" type="button" @click="runBulk('archive')" class="myflo-btn-secondary !py-1 !text-xs">Archive</button>
        <button
          v-if="canDelete"
          type="button"
          @click="runBulk('delete')"
          class="rounded-lg bg-red-600 px-3 py-1 text-xs font-semibold text-white hover:bg-red-700"
        >
          Delete
        </button>
        -->
        <button v-if="canPublish" type="button" @click="runBulk('publish')" class="myflo-btn-primary !py-1 !text-xs">
          <Globe class="h-3.5 w-3.5" />
          Publish
        </button>
        <button v-if="canCreateEdit" type="button" @click="runBulk('draft')" class="myflo-btn-secondary !py-1 !text-xs">
          <SquarePen class="h-3.5 w-3.5" />
          Move to Draft
        </button>
        <button v-if="canPublish" type="button" @click="runBulk('archive')" class="myflo-btn-secondary !py-1 !text-xs">
          <Archive class="h-3.5 w-3.5" />
          Archive
        </button>
        <button
          v-if="canDelete"
          type="button"
          @click="runBulk('delete')"
          class="inline-flex items-center gap-1.5 rounded-lg bg-red-600 px-3 py-1 text-xs font-semibold text-white hover:bg-red-700"
        >
          <Trash2 class="h-3.5 w-3.5" />
          Delete
        </button>
      </div>
    </div>

    <div class="rounded-2xl border border-[#E2EDE7] bg-white overflow-hidden dark:border-[#1E332B] dark:bg-[#121F1A]">
      <div class="overflow-x-auto">
        <table class="w-full text-left text-xs">
          <thead class="border-b border-[#E2EDE7] bg-[#F6FAF8] text-[#4B6359] dark:border-[#1E332B] dark:bg-[#0F1B17]">
            <tr>
              <th class="p-3 w-8"><input type="checkbox" :checked="allSelected" @change="toggleAll" /></th>
              <!-- Gene - Dec, 25, 2026: make Title, Views, and Updated headers sortable -->
              <th class="p-3">
                <button type="button" @click="toggleSort('title')" class="inline-flex items-center gap-1 font-bold hover:text-[#0A8F5C]">
                  Title <span class="text-[10px]">{{ sortIndicator('title') }}</span>
                </button>
              </th>
              <th class="p-3">Category</th>
              <th class="p-3">Audience</th>
              <th class="p-3">Status</th>
              <th class="p-3">
                <button type="button" @click="toggleSort('views')" class="inline-flex items-center gap-1 font-bold hover:text-[#0A8F5C]">
                  Views <span class="text-[10px]">{{ sortIndicator('views') }}</span>
                </button>
              </th>
              <th class="p-3">
                <button type="button" @click="toggleSort('updated')" class="inline-flex items-center gap-1 font-bold hover:text-[#0A8F5C]">
                  Updated <span class="text-[10px]">{{ sortIndicator('updated') }}</span>
                </button>
              </th>
              <th class="p-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-[#E2EDE7] dark:divide-[#1E332B]">
            <tr v-if="articles.length === 0">
              <td colspan="8" class="p-8 text-center text-[#4B6359]">No articles match your filters.</td>
            </tr>
            <tr v-for="art in articles" :key="art.id" class="hover:bg-[#F6FAF8]/60 dark:hover:bg-[#172821]">
              <td class="p-3">
                <input type="checkbox" :value="art.id" v-model="selectedIds" />
              </td>
              <td class="p-3 max-w-sm">
                <div class="flex flex-wrap items-center gap-1.5">
                  <RouterLink :to="`/studio/editor/${art.id}`" class="font-bold text-[#10221B] hover:text-[#0A8F5C] dark:text-[#EDF5F0]">
                    {{ art.title }}
                  </RouterLink>
                  <!-- Gene - Dec, 17, 2026: Badge entries listed in the Workflows menu -->
                  <span
                    v-if="art.is_workflow"
                    class="rounded-full bg-[#ECF7F1] px-2 py-0.5 text-[10px] font-bold text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]"
                  >
                    Workflow
                  </span>
                  <!-- Gene - Dec, 25, 2026: flag overdue review dates and scheduled auto-publish articles -->
                  <span
                    v-if="art.review_overdue && art.status !== 'archived'"
                    class="rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-bold text-amber-800 dark:bg-amber-950/60 dark:text-amber-300"
                  >
                    Review due
                  </span>
                  <span
                    v-if="art.scheduled_publish_at && art.status !== 'published'"
                    class="rounded-full bg-sky-100 px-2 py-0.5 text-[10px] font-bold text-sky-800 dark:bg-sky-950/60 dark:text-sky-300"
                    :title="`Scheduled for ${art.scheduled_publish_at}`"
                  >
                    Scheduled
                  </span>
                </div>
                <div class="text-[11px] font-mono text-[#4B6359] truncate">/docs/{{ art.slug }}</div>
              </td>
              <td class="p-3">{{ art.category_name || 'General' }}</td>
              <td class="p-3 uppercase font-semibold">{{ art.audience }}</td>
              <td class="p-3">
                <span class="rounded-full px-2 py-0.5 text-[10px] font-bold uppercase" :class="badgeClass(art.status)">
                  {{ art.status }}
                </span>
              </td>
              <td class="p-3 font-mono">{{ art.view_count }}</td>
              <td class="p-3 text-[#4B6359]">{{ (art.updated_at || '').slice(0, 10) }}</td>
              <td class="p-3 text-right whitespace-nowrap">
                <!-- Gene - Dec, 17, 2026: Prevent reverse tabnabbing on external new-tab preview link -->
                <!-- <RouterLink :to="`/docs/${art.slug}`" target="_blank" class="text-[#4B6359] hover:text-[#0A8F5C]">View</RouterLink> -->
                <!-- Gene - Dec, 22, 2026: Swap text-only row actions for icon buttons with tooltips -->
                <!-- <RouterLink :to="`/docs/${art.slug}`" target="_blank" rel="noopener noreferrer" class="text-[#4B6359] hover:text-[#0A8F5C]">View</RouterLink> -->
                <!-- Gene - Dec, 17, 2026: Open document email popup from Studio article list -->
                <!-- <button type="button" @click="emailArticle = art" class="text-[#4B6359] hover:text-[#0A8F5C]">Email</button> -->
                <!-- Gene - Dec 22, 2026: Open per-record audit history drawer for this article -->
                <!-- <button type="button" @click="historyArticle = art" class="text-[#4B6359] hover:text-[#0A8F5C]">History</button> -->
                <!-- <RouterLink v-if="canCreateEdit" :to="`/studio/editor/${art.id}`" class="font-semibold text-[#0A8F5C] hover:underline">Edit</RouterLink> -->
                <!-- <button v-if="canCreateEdit" type="button" @click="duplicateArticle(art)" class="text-[#4B6359] hover:text-[#0A8F5C]">Copy</button> -->
                <!-- <button v-if="canDelete" type="button" @click="removeArticle(art)" class="text-red-600 hover:underline">Delete</button> -->
                <div class="inline-flex items-center justify-end gap-1.5">
                  <ActionIconButton
                    :to="`/docs/${art.slug}`"
                    target="_blank"
                    rel="noopener noreferrer"
                    tooltip="View live article"
                    variant="neutral"
                  >
                    <Eye class="h-3.5 w-3.5" :stroke-width="1.85" />
                  </ActionIconButton>
                  <ActionIconButton tooltip="Email article link" variant="info" @click="emailArticle = art">
                    <Mail class="h-3.5 w-3.5" :stroke-width="1.85" />
                  </ActionIconButton>
                  <ActionIconButton tooltip="View audit history" variant="neutral" @click="historyArticle = art">
                    <History class="h-3.5 w-3.5" :stroke-width="1.85" />
                  </ActionIconButton>
                  <ActionIconButton
                    v-if="canCreateEdit"
                    :to="`/studio/editor/${art.id}`"
                    tooltip="Edit article"
                    variant="primary"
                  >
                    <SquarePen class="h-3.5 w-3.5" :stroke-width="1.85" />
                  </ActionIconButton>
                  <ActionIconButton
                    v-if="canCreateEdit"
                    tooltip="Duplicate article"
                    variant="neutral"
                    @click="duplicateArticle(art)"
                  >
                    <Copy class="h-3.5 w-3.5" :stroke-width="1.85" />
                  </ActionIconButton>
                  <ActionIconButton
                    v-if="canDelete"
                    tooltip="Delete article"
                    variant="danger"
                    @click="removeArticle(art)"
                  >
                    <Trash2 class="h-3.5 w-3.5" :stroke-width="1.85" />
                  </ActionIconButton>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <!-- Gene - Dec, 25, 2026: pagination footer for Studio article inventory -->
      <div
        v-if="totalCount > pageSize"
        class="flex flex-wrap items-center justify-between gap-3 border-t border-[#E2EDE7] bg-[#F6FAF8] px-4 py-3 text-xs dark:border-[#1E332B] dark:bg-[#0F1B17]"
      >
        <span class="text-[#4B6359] dark:text-[#98B3A7]">
          Showing <strong>{{ articles.length }}</strong> of <strong>{{ totalCount }}</strong> articles (Page {{ page }} of {{ totalPages }})
        </span>
        <div class="flex items-center gap-2">
          <button
            type="button"
            :disabled="page <= 1"
            @click="changePage(page - 1)"
            class="myflo-btn-secondary !px-3 !py-1 !text-xs disabled:opacity-40"
          >
            &larr; Previous
          </button>
          <button
            type="button"
            :disabled="page >= totalPages"
            @click="changePage(page + 1)"
            class="myflo-btn-secondary !px-3 !py-1 !text-xs disabled:opacity-40"
          >
            Next &rarr;
          </button>
        </div>
      </div>
    </div>

    <TemplatePickerModal
      v-if="showTemplatePicker"
      @close="showTemplatePicker = false"
      @select="startFromTemplate"
    />

    <EmailDocumentModal
      v-if="emailArticle"
      :article="emailArticle"
      @close="emailArticle = null"
    />

    <!-- Gene - Dec 22, 2026: Per-record audit history drawer -->
    <RecordHistoryDrawer
      :open="Boolean(historyArticle)"
      entity-type="article"
      :entity-id="historyArticle?.id || ''"
      :title="historyArticle?.title || ''"
      :subtitle="historyArticle ? `/docs/${historyArticle.slug}` : ''"
      @close="historyArticle = null"
    />
  </div>
</template>

<script setup>
// Gene - Dec 12, 2026: Article list filter and delete actions
// Gene - Dec, 16, 2026: Added search, bulk actions, duplicate, and template picker modal
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
// Gene - Dec, 22, 2026: Icons and tooltip button for article actions
import {
  Archive,
  Copy,
  Eye,
  Globe,
  History,
  LayoutTemplate,
  Mail,
  Plus,
  SquarePen,
  Trash2
} from 'lucide-vue-next'
import ActionIconButton from '@/components/shared/ActionIconButton.vue'
// Gene - Dec, 17, 2026: Import document email modal for sharing links from All Articles
import EmailDocumentModal from '@/components/shared/EmailDocumentModal.vue'
// Gene - Dec 22, 2026: Reusable per-record audit history drawer
import RecordHistoryDrawer from '@/components/shared/RecordHistoryDrawer.vue'
import TemplatePickerModal from '@/components/studio/TemplatePickerModal.vue'
import { apiRequest } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import { useSearchStore } from '@/stores/search'
import { useStudioStore } from '@/stores/studio'
import { useUiStore } from '@/stores/ui'

const emit = defineEmits(['refresh-counts'])
const router = useRouter()
const auth = useAuthStore()
const ui = useUiStore()
const searchStore = useSearchStore()
const studioStore = useStudioStore()

const articles = ref([])
const categories = ref([])
const selectedIds = ref([])
const qFilter = ref('')
const statusFilter = ref('all')
const audienceFilter = ref('')
const categoryFilter = ref('')
// Gene - Dec, 17, 2026: Track workflow filter dropdown in All Articles
const workflowFilter = ref('')
// Gene - Dec, 25, 2026: track Needs Review filter, column sorting, and pagination state
const needsReviewOnly = ref(false)
const sortKey = ref('updated')
const page = ref(1)
const pageSize = 25
const totalCount = ref(0)
const totalPages = computed(() => Math.max(1, Math.ceil(totalCount.value / pageSize)))
const showTemplatePicker = ref(false)
const emailArticle = ref(null)
// Gene - Dec 22, 2026: Track article selected for audit history drawer
const historyArticle = ref(null)
let searchTimer = null

// Gene - Dec, 16, 2026: Check user permissions before showing create, publish, or delete controls
// const canDelete = computed(() => ['admin', 'editor'].includes(auth.user?.role))
const canCreateEdit = computed(() => auth.hasPermission('articles.create_edit'))
const canPublish = computed(() => auth.hasPermission('articles.publish'))
const canDelete = computed(() => auth.hasPermission('articles.delete'))
const allSelected = computed(() => articles.value.length > 0 && selectedIds.value.length === articles.value.length)

function toggleAll(e) {
  selectedIds.value = e.target.checked ? articles.value.map((i) => i.id) : []
}

function badgeClass(status) {
  return {
    published: 'bg-[#ECF7F1] text-[#0A8F5C]',
    draft: 'bg-blue-100 text-blue-800',
    in_review: 'bg-purple-100 text-purple-800',
    triage: 'bg-amber-100 text-amber-800',
    archived: 'bg-slate-200 text-slate-700'
  }[status] || 'bg-slate-100 text-slate-700'
}

function startFromTemplate(tpl) {
  showTemplatePicker.value = false
  if (tpl) {
    router.push(`/studio/editor?template=${tpl.id}`)
  } else {
    router.push('/studio/editor')
  }
}

function toggleSort(column) {
  if (column === 'title') {
    sortKey.value = sortKey.value === 'title' ? 'title_desc' : 'title'
  } else if (column === 'views') {
    sortKey.value = sortKey.value === 'views' ? 'views_asc' : 'views'
  } else {
    sortKey.value = sortKey.value === 'updated' ? 'updated_asc' : 'updated'
  }
  page.value = 1
  loadArticles()
}

function sortIndicator(column) {
  if (column === 'title') return sortKey.value === 'title' ? '▲' : sortKey.value === 'title_desc' ? '▼' : ''
  if (column === 'views') return sortKey.value === 'views' ? '▼' : sortKey.value === 'views_asc' ? '▲' : ''
  return sortKey.value === 'updated' ? '▼' : sortKey.value === 'updated_asc' ? '▲' : ''
}

function resetAndLoad() {
  page.value = 1
  loadArticles()
}

function changePage(nextPage) {
  const clamped = Math.min(totalPages.value, Math.max(1, nextPage))
  if (clamped === page.value) return
  page.value = clamped
  loadArticles()
}

// async function loadArticles() {
//   const qs = new URLSearchParams({ status: statusFilter.value, limit: '200' })
//   if (audienceFilter.value) qs.set('audience', audienceFilter.value)
//   if (categoryFilter.value) qs.set('category', categoryFilter.value)
//   // Gene - Dec, 17, 2026: Pass is_workflow query filter when selected
//   if (workflowFilter.value !== '') qs.set('is_workflow', workflowFilter.value)
//   if (qFilter.value.trim()) qs.set('q', qFilter.value.trim())
//   const res = await apiRequest(`/api/v1/articles?${qs.toString()}`)
//   articles.value = res.items || []
//   selectedIds.value = []
// }
// Gene - Dec, 25, 2026: pass sort, pagination, and needs_review params to /api/v1/articles
async function loadArticles() {
  try {
    const qs = new URLSearchParams({
      status: statusFilter.value,
      sort: sortKey.value,
      page: String(page.value),
      limit: String(pageSize)
    })
    if (audienceFilter.value) qs.set('audience', audienceFilter.value)
    if (categoryFilter.value) qs.set('category', categoryFilter.value)
    if (workflowFilter.value !== '') qs.set('is_workflow', workflowFilter.value)
    if (needsReviewOnly.value) qs.set('needs_review', 'true')
    if (qFilter.value.trim()) qs.set('q', qFilter.value.trim())
    const res = await apiRequest(`/api/v1/articles?${qs.toString()}`)
    articles.value = res.items || []
    totalCount.value = Number(res.total ?? articles.value.length)
    selectedIds.value = []
  } catch (err) {
    ui.notify(err?.message || 'Failed to load articles', 'error')
  }
}

function debouncedLoad() {
  clearTimeout(searchTimer)
  searchTimer = setTimeout(resetAndLoad, 180)
}

async function runBulk(action) {
  if (!selectedIds.value.length) return
  if (action === 'delete') {
    const ok = await ui.confirm({
      title: 'Delete Articles?',
      message: `Permanently delete ${selectedIds.value.length} selected article(s)? This cannot be undone.`,
      confirmLabel: 'Delete Articles',
      tone: 'danger'
    })
    if (!ok) return
  }
  try {
    await apiRequest('/api/v1/articles/bulk-action', {
      method: 'POST',
      body: { article_ids: selectedIds.value, action }
    })
    ui.notify(`Updated ${selectedIds.value.length} article(s)`)
    emit('refresh-counts')
    searchStore.loadSearchIndex(true)
    await loadArticles()
  } catch (err) {
    ui.notify(err.message || 'Bulk action failed', 'error')
  }
}

async function duplicateArticle(art) {
  try {
    const copy = await apiRequest(`/api/v1/articles/${art.id}/duplicate`, { method: 'POST' })
    ui.notify(`Created draft copy "${copy.title}"`)
    emit('refresh-counts')
    await loadArticles()
  } catch (err) {
    ui.notify(err.message || 'Duplicate failed', 'error')
  }
}

async function removeArticle(art) {
  const ok = await ui.confirm({
    title: 'Delete Article?',
    message: `Permanently delete "${art.title}"? This cannot be undone.`,
    confirmLabel: 'Delete',
    tone: 'danger'
  })
  if (!ok) return
  try {
    await apiRequest(`/api/v1/articles/${art.id}`, { method: 'DELETE' })
    ui.notify('Article deleted')
    emit('refresh-counts')
    searchStore.loadSearchIndex(true)
    await loadArticles()
  } catch (err) {
    ui.notify(err?.message || 'Delete failed', 'error')
  }
}

onMounted(async () => {
  try {
    const catRes = await apiRequest('/api/v1/categories')
    categories.value = catRes.items || []
  } catch {
    categories.value = []
  }
  await loadArticles()
})

onBeforeUnmount(() => clearTimeout(searchTimer))
</script>
