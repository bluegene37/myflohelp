<!-- Gene - Dec 22, 2026: Studio Media Library for browsing, captioning, and pruning screenshots -->
<template>
  <div class="space-y-5">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <div>
        <h1 class="text-2xl font-extrabold text-[#10221B] dark:text-[#EDF5F0]">Media Library</h1>
        <p class="text-xs text-[#4B6359] dark:text-[#98B3A7]">
          <!-- Manage deduplicated screenshots, edit Figure captions, and locate unused images. -->
          <!-- Gene - Dec, 19, 2026: mention category sorting in subtitle -->
          Manage deduplicated screenshots, sort by category, edit Figure captions, and locate unused images.
        </p>
      </div>
      <!-- <div v-if="canUploadMedia">
        <input ref="fileRef" type="file" accept="image/*" multiple class="hidden" @change="handleUpload" />
        <button type="button" :disabled="uploading" @click="fileRef?.click()" class="myflo-btn-primary">
          <Upload class="h-4 w-4" />
          {{ uploading ? 'Uploading...' : 'Upload Screenshots' }}
        </button>
      </div> -->
      <!-- Gene - Dec, 19, 2026: allow choosing a category before uploading screenshots -->
      <div v-if="canUploadMedia" class="flex flex-wrap items-center gap-2">
        <select
          v-model="uploadCategoryId"
          aria-label="Upload category"
          class="max-w-[220px] rounded-lg border border-[#DCEAE2] bg-white px-3 py-2 text-xs text-[#10221B] focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#EDF5F0]"
        >
          <option value="">Upload: Uncategorized</option>
          <option v-for="c in categories" :key="c.id" :value="String(c.id)">{{ c.name }}</option>
        </select>
        <input ref="fileRef" type="file" accept="image/*" multiple class="hidden" @change="handleUpload" />
        <button type="button" :disabled="uploading" @click="fileRef?.click()" class="myflo-btn-primary">
          <Upload class="h-4 w-4" />
          {{ uploading ? 'Uploading...' : 'Upload Screenshots' }}
        </button>
      </div>
    </div>

    <div class="flex flex-wrap items-center gap-3 rounded-2xl border border-[#E2EDE7] bg-white p-4 text-xs dark:border-[#1E332B] dark:bg-[#121F1A]">
      <input
        v-model="q"
        @input="debouncedLoad"
        type="text"
        placeholder="Search filename, caption, or hash..."
        class="w-full sm:w-72 rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-1.5 focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#0B1411]"
      />
      <!-- Gene - Dec, 19, 2026: filter media grid by Help Center category -->
      <select
        v-model="categoryFilter"
        @change="load"
        aria-label="Filter by category"
        class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-1.5 focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#0B1411]"
      >
        <option value="">All Categories</option>
        <option value="uncategorized">Uncategorized</option>
        <option v-for="c in categories" :key="c.slug" :value="c.slug">{{ c.name }}</option>
      </select>
      <label class="flex items-center gap-1.5 font-medium">
        <input v-model="unusedOnly" @change="load" type="checkbox" class="rounded text-[#0A8F5C]" />
        Unused Images Only
      </label>
      <!-- Gene - Dec 26, 2026: Show storage stats and one-click orphan media pruning -->
      <div class="ml-auto flex flex-wrap items-center gap-2">
        <span class="font-mono text-[#4B6359] dark:text-[#98B3A7]">
          {{ items.length }} item(s) &bull; {{ ((stats.total_bytes || 0) / 1048576).toFixed(2) }} MB
          <template v-if="stats.unused_count > 0">
            ({{ stats.unused_count }} unused, {{ ((stats.unused_bytes || 0) / 1048576).toFixed(2) }} MB)
          </template>
        </span>
        <button
          v-if="canDelete && unusedVisibleIds.length > 0"
          type="button"
          :disabled="pruningUnused"
          @click="pruneUnusedAssets"
          class="rounded-lg border border-red-200 bg-red-50 px-2.5 py-1 text-[11px] font-semibold text-red-700 hover:bg-red-100 disabled:opacity-50 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-300"
        >
          {{ pruningUnused ? 'Pruning...' : `Prune ${unusedVisibleIds.length} Unused` }}
        </button>
      </div>
    </div>

    <div v-if="loading" class="py-12 text-center text-xs text-[#4B6359]">Loading screenshots...</div>
    <div v-else-if="items.length === 0" class="rounded-2xl border border-[#E2EDE7] bg-white p-10 text-center text-xs text-[#4B6359] dark:border-[#1E332B] dark:bg-[#121F1A]">
      No screenshots found matching your filters.
    </div>

    <div v-else class="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
      <div
        v-for="item in items"
        :key="item.id"
        class="flex flex-col justify-between overflow-hidden rounded-2xl border border-[#E2EDE7] bg-white shadow-sm dark:border-[#1E332B] dark:bg-[#121F1A]"
      >
        <div>
          <a :href="item.url" target="_blank" rel="noopener noreferrer" class="block aspect-video bg-[#F6FAF8] dark:bg-[#0B1411]">
            <img :src="item.url" :alt="item.alt_text || item.filename" class="h-full w-full object-contain p-2" />
          </a>
          <div class="p-3.5 space-y-2 text-xs">
            <div class="truncate font-bold text-[#10221B] dark:text-[#EDF5F0]" :title="item.filename">
              {{ item.filename }}
            </div>
            <div class="flex items-center justify-between text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
              <span>{{ item.width }}x{{ item.height }} &bull; {{ (item.size_bytes / 1024).toFixed(1) }} KB</span>
              <span
                class="rounded-full px-2 py-0.5 font-semibold"
                :class="item.usage_count > 0 ? 'bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#52B667]' : 'bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300'"
              >
                {{ item.usage_count }} article{{ item.usage_count === 1 ? '' : 's' }}
              </span>
            </div>

            <div>
              <label class="block text-[10px] font-semibold uppercase text-[#4B6359] mb-0.5">Default Caption</label>
              <input
                v-model="item.alt_text"
                :disabled="!canUploadMedia"
                @blur="canUploadMedia && saveCaption(item)"
                type="text"
                placeholder="Figure N: caption..."
                class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-1.5 text-xs focus:border-[#0A8F5C] focus:outline-none disabled:opacity-70 dark:border-[#1E332B] dark:bg-[#0B1411]"
              />
            </div>

            <!-- Gene - Dec, 19, 2026: assign or clear the category for each screenshot -->
            <div>
              <label class="block text-[10px] font-semibold uppercase text-[#4B6359] mb-0.5">Category</label>
              <select
                :value="item.category_id == null ? '' : String(item.category_id)"
                :disabled="!canUploadMedia"
                @change="canUploadMedia && saveCategory(item, $event)"
                class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-1.5 text-xs focus:border-[#0A8F5C] focus:outline-none disabled:opacity-70 dark:border-[#1E332B] dark:bg-[#0B1411]"
              >
                <option value="">Uncategorized</option>
                <option v-for="c in categories" :key="c.id" :value="String(c.id)">{{ c.name }}</option>
              </select>
            </div>

            <div v-if="item.used_in?.length" class="space-y-0.5 pt-1">
              <div class="text-[10px] font-semibold uppercase text-[#4B6359]">Used In</div>
              <RouterLink
                v-for="art in item.used_in"
                :key="art.id"
                :to="`/studio/editor/${art.id}`"
                class="block truncate text-[11px] text-[#0A8F5C] hover:underline"
              >
                {{ art.title }}
              </RouterLink>
            </div>
          </div>
        </div>

        <div class="flex items-center justify-between gap-2 border-t border-[#E2EDE7] bg-[#F6FAF8]/60 px-3.5 py-2 text-[11px] dark:border-[#1E332B] dark:bg-[#0B1411]">
          <div class="flex items-center gap-1.5">
            <!-- Gene - Dec, 22, 2026: Swap text-only media actions for icon buttons with tooltips -->
            <!-- Gene - Dec 26, 2026: One-click Copy Markdown snippet for inserting screenshots into guides -->
            <ActionIconButton variant="neutral" tooltip="Copy Markdown image syntax" @click="copyMarkdown(item)">
              <Copy class="h-3.5 w-3.5" :stroke-width="1.85" />
            </ActionIconButton>
            <!-- Gene - Dec 22, 2026: Open per-record audit history drawer for this media item -->
            <ActionIconButton variant="neutral" tooltip="View audit history" @click="historyMedia = item">
              <History class="h-3.5 w-3.5" :stroke-width="1.85" />
            </ActionIconButton>
          </div>
          <!--
          <button
            v-if="canDelete"
            type="button"
            @click="deleteAsset(item)"
            class="font-semibold text-red-600 hover:underline"
          >
            Delete
          </button>
          -->
          <ActionIconButton
            v-if="canDelete"
            variant="danger"
            tooltip="Delete media asset"
            @click="deleteAsset(item)"
          >
            <Trash2 class="h-3.5 w-3.5" :stroke-width="1.85" />
          </ActionIconButton>
        </div>
      </div>
    </div>

    <!-- Gene - Dec 22, 2026: Per-record audit history drawer for media items -->
    <RecordHistoryDrawer
      :open="Boolean(historyMedia)"
      entity-type="media"
      :entity-id="historyMedia?.id || ''"
      :title="historyMedia?.filename || ''"
      :subtitle="historyMedia?.alt_text || ''"
      @close="historyMedia = null"
    />
  </div>
</template>

<script setup>
// Gene - Dec, 16, 2026: Media Library grid controller for uploads, captions, and safe deletion
// import { computed, onMounted, ref } from 'vue'
// import { Upload } from 'lucide-vue-next'
// Gene - Dec, 22, 2026: Icons, tooltip button, and timer cleanup for copy feedback
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { Copy, History, Trash2, Upload } from 'lucide-vue-next'
import ActionIconButton from '@/components/shared/ActionIconButton.vue'
// Gene - Dec 22, 2026: Reusable per-record audit history drawer
import RecordHistoryDrawer from '@/components/shared/RecordHistoryDrawer.vue'
import { apiRequest } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'

const auth = useAuthStore()
const ui = useUiStore()

const items = ref([])
const stats = ref({ total_bytes: 0, unused_count: 0, unused_bytes: 0 })
const pruningUnused = ref(false)
// Gene - Dec, 19, 2026: track available categories, active filter, and upload target
const categories = ref([])
const loading = ref(true)
const uploading = ref(false)
const q = ref('')
const categoryFilter = ref('')
const uploadCategoryId = ref('')
const unusedOnly = ref(false)
const fileRef = ref(null)
// Gene - Dec 22, 2026: Track media asset selected for audit history drawer
const historyMedia = ref(null)
let timer = null

// Gene - Dec, 16, 2026: Drive media upload and delete buttons from access level permissions
// const canDelete = computed(() => ['admin', 'editor'].includes(auth.user?.role))
const canUploadMedia = computed(() => auth.hasPermission('media.upload'))
const canDelete = computed(() => auth.hasPermission('media.delete'))
const unusedVisibleIds = computed(() => items.value.filter((i) => Number(i.usage_count || 0) === 0).map((i) => i.id))

async function loadCategories() {
  try {
    const res = await apiRequest('/api/v1/categories')
    categories.value = res.items || []
  } catch (err) {
    ui.notify(err.message || 'Failed to load categories', 'error')
  }
}

async function load() {
  loading.value = true
  try {
    const qs = new URLSearchParams({ limit: '200' })
    if (q.value.trim()) qs.set('q', q.value.trim())
    if (categoryFilter.value) qs.set('category', categoryFilter.value)
    if (unusedOnly.value) qs.set('unused_only', 'true')
    const res = await apiRequest(`/api/v1/media?${qs.toString()}`)
    items.value = res.items || []
    stats.value = res.stats || { total_bytes: 0, unused_count: 0, unused_bytes: 0 }
  } catch (err) {
    ui.notify(err?.message || 'Failed to load screenshots', 'error')
  } finally {
    loading.value = false
  }
}

async function copyMarkdown(item) {
  const alt = (item.alt_text || item.filename || 'Screenshot').replace(/[\[\]]/g, '')
  const snippet = `![${alt}](${item.url})`
  try {
    await navigator.clipboard.writeText(snippet)
    ui.notify('Copied Markdown image snippet')
  } catch {
    ui.notify('Copy failed. Select the URL manually.', 'error')
  }
}

async function pruneUnusedAssets() {
  const ids = unusedVisibleIds.value
  if (!ids.length || pruningUnused.value) return
  const ok = await ui.confirm({
    title: 'Prune Unused Screenshots?',
    message: `Permanently delete ${ids.length} unused screenshot(s) shown in the current view? Only images with zero article references will be removed.`,
    confirmLabel: 'Prune Unused',
    tone: 'danger'
  })
  if (!ok) return
  pruningUnused.value = true
  try {
    const res = await apiRequest('/api/v1/media/bulk-delete', {
      method: 'POST',
      body: { media_ids: ids }
    })
    ui.notify(`Pruned ${res.deleted_count || 0} unused screenshot(s)`)
    await load()
  } catch (err) {
    ui.notify(err?.message || 'Unable to prune unused screenshots', 'error')
  } finally {
    pruningUnused.value = false
  }
}

function debouncedLoad() {
  clearTimeout(timer)
  timer = setTimeout(load, 200)
}

async function handleUpload(e) {
  const files = Array.from(e.target.files || [])
  if (!files.length) return
  uploading.value = true
  try {
    for (const f of files) {
      const fd = new FormData()
      fd.append('file', f)
      // Gene - Dec, 19, 2026: send selected category when uploading new screenshots
      if (uploadCategoryId.value) fd.append('category_id', uploadCategoryId.value)
      await apiRequest('/api/v1/media/upload', {
        method: 'POST',
        body: fd,
        isFormData: true,
        timeoutMs: 60000
      })
    }
    ui.notify(`Uploaded ${files.length} screenshot(s)`)
    await load()
  } catch (err) {
    ui.notify(err.message || 'Upload failed', 'error')
  } finally {
    uploading.value = false
    e.target.value = ''
  }
}

async function saveCaption(item) {
  try {
    await apiRequest(`/api/v1/media/${item.id}`, {
      method: 'PATCH',
      body: { alt_text: item.alt_text || '' }
    })
    ui.notify('Caption updated')
  } catch (err) {
    ui.notify(err.message || 'Failed to update caption', 'error')
  }
}

function matchesCategoryFilter(res) {
  if (!categoryFilter.value) return true
  if (categoryFilter.value === 'uncategorized') return res.category_id == null
  return res.category_slug === categoryFilter.value
}

async function saveCategory(item, event) {
  const rawValue = event.target.value
  const nextId = rawValue === '' ? null : Number(rawValue)
  const prevValue = item.category_id == null ? '' : String(item.category_id)
  try {
    const res = await apiRequest(`/api/v1/media/${item.id}`, {
      method: 'PATCH',
      body: { category_id: nextId }
    })
    item.category_id = res.category_id
    item.category_name = res.category_name
    item.category_slug = res.category_slug
    if (!matchesCategoryFilter(res)) {
      items.value = items.value.filter((entry) => entry.id !== item.id)
    }
    ui.notify('Category updated')
  } catch (err) {
    event.target.value = prevValue
    ui.notify(err.message || 'Failed to update category', 'error')
  }
}

async function deleteAsset(item) {
  const warn = item.usage_count > 0
    ? `"${item.filename}" is still used in ${item.usage_count} article(s). Delete it anyway?`
    : `Delete "${item.filename}" permanently?`
  const ok = await ui.confirm({
    title: 'Delete Media Asset?',
    message: warn,
    confirmLabel: 'Delete',
    tone: 'danger'
  })
  if (!ok) return
  try {
    await apiRequest(`/api/v1/media/${item.id}?force=${item.usage_count > 0 ? 'true' : 'false'}`, {
      method: 'DELETE'
    })
    ui.notify('Screenshot deleted')
    await load()
  } catch (err) {
    ui.notify(err.message || 'Delete failed', 'error')
  }
}

// onMounted(load)
// Gene - Dec, 19, 2026: load category options before rendering media cards
onMounted(async () => {
  await loadCategories()
  await load()
})

// Gene - Dec, 22, 2026: Clear pending timers on unmount
onBeforeUnmount(() => {
  clearTimeout(timer)
})
</script>
