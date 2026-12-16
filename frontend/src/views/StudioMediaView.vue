<!-- Gene - Dec, 16, 2026: Studio Media Library for browsing, captioning, copying, and pruning screenshots -->
<template>
  <div class="space-y-5">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <div>
        <h1 class="text-2xl font-extrabold text-[#10221B] dark:text-[#EDF5F0]">Media Library</h1>
        <p class="text-xs text-[#4B6359] dark:text-[#98B3A7]">
          Manage deduplicated screenshots, edit Figure captions, and locate unused images.
        </p>
      </div>
      <div v-if="canUploadMedia">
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
      <label class="flex items-center gap-1.5 font-medium">
        <input v-model="unusedOnly" @change="load" type="checkbox" class="rounded text-[#0A8F5C]" />
        Unused Images Only
      </label>
      <span class="ml-auto font-mono text-[#4B6359] dark:text-[#98B3A7]">{{ items.length }} item(s)</span>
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
          <button type="button" @click="copyMarkdown(item)" class="font-semibold text-[#0A8F5C] hover:underline">
            Copy MD
          </button>
          <button
            v-if="canDelete"
            type="button"
            @click="deleteAsset(item)"
            class="font-semibold text-red-600 hover:underline"
          >
            Delete
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
// Gene - Dec, 16, 2026: Media Library grid controller for uploads, captions, and safe deletion
import { computed, onMounted, ref } from 'vue'
import { Upload } from 'lucide-vue-next'
import { apiRequest } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'

const auth = useAuthStore()
const ui = useUiStore()

const items = ref([])
const loading = ref(true)
const uploading = ref(false)
const q = ref('')
const unusedOnly = ref(false)
const fileRef = ref(null)
let timer = null

// Gene - Dec, 16, 2026: Drive media upload and delete buttons from access level permissions
// const canDelete = computed(() => ['admin', 'editor'].includes(auth.user?.role))
const canUploadMedia = computed(() => auth.hasPermission('media.upload'))
const canDelete = computed(() => auth.hasPermission('media.delete'))

async function load() {
  loading.value = true
  try {
    const qs = new URLSearchParams({ limit: '200' })
    if (q.value.trim()) qs.set('q', q.value.trim())
    if (unusedOnly.value) qs.set('unused_only', 'true')
    const res = await apiRequest(`/api/v1/media?${qs.toString()}`)
    items.value = res.items || []
  } finally {
    loading.value = false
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

async function copyMarkdown(item) {
  const cap = item.alt_text || item.filename || 'Screenshot'
  await navigator.clipboard.writeText(`![${cap}](${item.url})`)
  ui.notify('Copied Markdown image snippet')
}

async function deleteAsset(item) {
  const warn = item.usage_count > 0
    ? `"${item.filename}" is still used in ${item.usage_count} article(s). Delete it anyway?`
    : `Delete "${item.filename}" permanently?`
  if (!window.confirm(warn)) return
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

onMounted(load)
</script>
