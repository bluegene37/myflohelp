<!-- Gene - Dec, 16, 2026: Modal browser for reusing, uploading, and captioning Media Library screenshots -->
<template>
  <Teleport to="body">
    <div
      class="fixed inset-0 z-[75] flex items-center justify-center bg-black/55 p-4 backdrop-blur-sm"
      @click.self="$emit('close')"
    >
      <div role="dialog" aria-modal="true" aria-label="Media Library" class="flex max-h-[85vh] w-full max-w-4xl flex-col overflow-hidden rounded-2xl border border-[#DCEAE2] bg-white shadow-2xl dark:border-[#1E332B] dark:bg-[#121F1A]">
        <div class="flex flex-wrap items-center justify-between gap-3 border-b border-[#E2EDE7] px-5 py-3.5 dark:border-[#1E332B]">
          <div>
            <h3 class="text-base font-bold text-[#10221B] dark:text-[#EDF5F0]">Media Library</h3>
            <p class="text-xs text-[#4B6359] dark:text-[#98B3A7]">Pick an existing screenshot or upload a new one.</p>
          </div>
          <!-- <div class="flex items-center gap-2">
            <input ref="uploadRef" type="file" accept="image/*" class="hidden" @change="handleUpload" />
            <button type="button" :disabled="uploading" @click="uploadRef?.click()" class="myflo-btn-primary !px-3 !py-1.5 !text-xs">
              <Upload class="h-3.5 w-3.5" />
              {{ uploading ? 'Uploading...' : 'Upload Image' }}
            </button>
            <button type="button" @click="$emit('close')" class="rounded-lg p-1.5 text-[#4B6359] hover:bg-[#ECF7F1] dark:text-[#98B3A7]">
              <X class="h-4 w-4" />
            </button>
          </div> -->
          <!-- Gene - Dec, 19, 2026: guard upload controls by permission and allow picking an upload category -->
          <div class="flex flex-wrap items-center gap-2">
            <template v-if="canUploadMedia">
              <select
                v-model="uploadCategoryId"
                aria-label="Upload category"
                class="max-w-[200px] rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-1.5 text-xs text-[#10221B] focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#0B1411] dark:text-[#EDF5F0]"
              >
                <option value="">Upload: Uncategorized</option>
                <option v-for="c in categories" :key="c.id" :value="String(c.id)">{{ c.name }}</option>
              </select>
              <input ref="uploadRef" type="file" accept="image/*" class="hidden" @change="handleUpload" />
              <button type="button" :disabled="uploading" @click="uploadRef?.click()" class="myflo-btn-primary !px-3 !py-1.5 !text-xs">
                <Upload class="h-3.5 w-3.5" />
                {{ uploading ? 'Uploading...' : 'Upload Image' }}
              </button>
            </template>
            <button type="button" @click="$emit('close')" class="rounded-lg p-1.5 text-[#4B6359] hover:bg-[#ECF7F1] dark:text-[#98B3A7]">
              <X class="h-4 w-4" />
            </button>
          </div>
        </div>

        <div class="flex flex-wrap items-center gap-3 border-b border-[#E2EDE7] bg-[#F6FAF8] px-5 py-2.5 text-xs dark:border-[#1E332B] dark:bg-[#0B1411]">
          <input
            v-model="q"
            @input="debouncedLoad"
            type="text"
            placeholder="Search filename or caption..."
            class="flex-1 min-w-[200px] rounded-lg border border-[#DCEAE2] bg-white px-3 py-1.5 focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#121F1A]"
          />
          <!-- Gene - Dec, 19, 2026: filter modal screenshots by category -->
          <select
            v-model="categoryFilter"
            @change="loadMedia"
            aria-label="Filter by category"
            class="rounded-lg border border-[#DCEAE2] bg-white px-3 py-1.5 focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#121F1A]"
          >
            <option value="">All Categories</option>
            <option value="uncategorized">Uncategorized</option>
            <option v-for="c in categories" :key="c.slug" :value="c.slug">{{ c.name }}</option>
          </select>
          <label class="flex items-center gap-1.5 font-medium">
            <input v-model="unusedOnly" @change="loadMedia" type="checkbox" class="rounded text-[#0A8F5C]" />
            Unused only
          </label>
        </div>

        <div class="flex-1 overflow-y-auto p-5">
          <div v-if="loading" class="py-12 text-center text-xs text-[#4B6359]">Loading media...</div>
          <div v-else-if="items.length === 0" class="py-12 text-center text-xs text-[#4B6359]">
            No matching screenshots found. Upload an image above to add one.
          </div>

          <div v-else class="grid gap-4 sm:grid-cols-2 md:grid-cols-3">
            <div
              v-for="item in items"
              :key="item.id"
              class="group flex flex-col overflow-hidden rounded-xl border border-[#DCEAE2] bg-white transition hover:border-[#0A8F5C] dark:border-[#1E332B] dark:bg-[#0B1411]"
            >
              <button
                type="button"
                @click="$emit('select', { url: item.url, alt_text: item.alt_text || item.filename })"
                class="relative aspect-video w-full overflow-hidden bg-[#F6FAF8] dark:bg-[#0F1B17]"
              >
                <img :src="item.url" :alt="item.alt_text || item.filename" class="h-full w-full object-contain p-1" />
                <span class="absolute right-2 top-2 rounded bg-[#0A8F5C] px-2 py-0.5 text-[10px] font-bold text-white opacity-0 transition group-hover:opacity-100">
                  Insert
                </span>
              </button>
              <div class="p-3 space-y-1.5 text-xs">
                <div class="truncate font-semibold text-[#10221B] dark:text-[#EDF5F0]" :title="item.filename">
                  {{ item.filename }}
                </div>
                <div class="flex items-center justify-between text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
                  <span>{{ item.width }}x{{ item.height }} &bull; {{ (item.size_bytes / 1024).toFixed(1) }} KB</span>
                  <span>{{ item.usage_count }} ref{{ item.usage_count === 1 ? '' : 's' }}</span>
                </div>
                <input
                  v-model="item.alt_text"
                  @blur="saveCaption(item)"
                  type="text"
                  placeholder="Add Figure caption..."
                  class="w-full rounded border border-[#DCEAE2] bg-[#F6FAF8] px-2 py-1 text-[11px] focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#121F1A]"
                />
                <!-- Gene - Dec, 19, 2026: change or clear image category inside the modal -->
                <select
                  aria-label="Image category"
                  :value="item.category_id == null ? '' : String(item.category_id)"
                  :disabled="!canUploadMedia"
                  @change="canUploadMedia && saveCategory(item, $event)"
                  class="w-full rounded border border-[#DCEAE2] bg-[#F6FAF8] px-2 py-1 text-[11px] focus:border-[#0A8F5C] focus:outline-none disabled:opacity-70 dark:border-[#1E332B] dark:bg-[#121F1A]"
                >
                  <option value="">Uncategorized</option>
                  <option v-for="c in categories" :key="c.id" :value="String(c.id)">{{ c.name }}</option>
                </select>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
// Gene - Dec, 16, 2026: Media Library browser state, inline caption save, and image upload
// import { onMounted, ref } from 'vue'
// Gene - Dec, 19, 2026: check media.upload permission and accept defaultCategoryId prop
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { Upload, X } from 'lucide-vue-next'
import { apiRequest } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'

// Gene - Dec, 19, 2026: prefill upload category when opened from an article
const props = defineProps({
  defaultCategoryId: { type: Number, default: null }
})
const emit = defineEmits(['close', 'select'])
const auth = useAuthStore()
const ui = useUiStore()
const canUploadMedia = computed(() => auth.hasPermission('media.upload'))

const items = ref([])
const categories = ref([])
const loading = ref(true)
const uploading = ref(false)
const q = ref('')
const categoryFilter = ref('')
const uploadCategoryId = ref(props.defaultCategoryId ? String(props.defaultCategoryId) : '')
const unusedOnly = ref(false)
const uploadRef = ref(null)
let searchTimer = null

async function loadCategories() {
  try {
    const res = await apiRequest('/api/v1/categories')
    categories.value = res.items || []
    if (
      uploadCategoryId.value &&
      !categories.value.some((c) => String(c.id) === uploadCategoryId.value)
    ) {
      uploadCategoryId.value = ''
    }
  } catch (err) {
    ui.notify(err.message || 'Failed to load categories', 'error')
  }
}

async function loadMedia() {
  loading.value = true
  try {
    const qs = new URLSearchParams({ limit: '120' })
    if (q.value.trim()) qs.set('q', q.value.trim())
    if (categoryFilter.value) qs.set('category', categoryFilter.value)
    if (unusedOnly.value) qs.set('unused_only', 'true')
    const res = await apiRequest(`/api/v1/media?${qs.toString()}`)
    items.value = res.items || []
  } catch (err) {
    ui.notify(err.message || 'Failed to load media library', 'error')
  } finally {
    loading.value = false
  }
}

function debouncedLoad() {
  clearTimeout(searchTimer)
  searchTimer = setTimeout(loadMedia, 180)
}

async function handleUpload(e) {
  const file = e.target.files?.[0]
  if (!file) return
  uploading.value = true
  try {
    const fd = new FormData()
    fd.append('file', file)
    // Gene - Dec, 19, 2026: attach selected category on modal upload
    if (uploadCategoryId.value) fd.append('category_id', uploadCategoryId.value)
    const res = await apiRequest('/api/v1/media/upload', {
      method: 'POST',
      body: fd,
      isFormData: true,
      timeoutMs: 60000
    })
    ui.notify('Image uploaded to Media Library')
    await loadMedia()
    emit('select', { url: res.url, alt_text: file.name })
  } catch (err) {
    ui.notify(err.message || 'Image upload failed', 'error')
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
  } catch {
    // Non-fatal on blur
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

function handleEscape(e) {
  if (e.key === 'Escape') emit('close')
}

// onMounted(loadMedia)
// Gene - Dec, 19, 2026: load category options before rendering media cards
onMounted(async () => {
  window.addEventListener('keydown', handleEscape)
  await loadCategories()
  await loadMedia()
})

onBeforeUnmount(() => {
  clearTimeout(searchTimer)
  window.removeEventListener('keydown', handleEscape)
})
</script>
