<!-- Gene - Dec 12, 2026: Single/Bulk file converter (.docx, .md, .pdf, .html, .zip) + local folder archive scanner -->
<template>
  <div class="space-y-6">
    <div>
      <h1 class="text-2xl font-extrabold text-[#10221B] dark:text-[#EDF5F0]">Upload &amp; Convert Documents</h1>
      <p class="text-xs text-[#4B6359] dark:text-[#98B3A7]">
        Upload single or bulk Word (.docx), Markdown (.md), PDF, HTML, or .zip archives into the Triage Queue with automatic screenshot extraction and duplicate clustering.
      </p>
    </div>

    <div class="grid gap-6 lg:grid-cols-2">
      <!-- Upload Dropzone -->
      <div class="rounded-2xl border border-[#E2EDE7] bg-white p-6 space-y-4 dark:border-[#1E332B] dark:bg-[#121F1A]">
        <h2 class="text-base font-bold">Upload Files or ZIP Archive</h2>

        <div
          @dragover.prevent="dragging = true"
          @dragleave.prevent="dragging = false"
          @drop.prevent="handleDrop"
          class="flex flex-col items-center justify-center rounded-2xl border-2 border-dashed p-8 text-center transition"
          :class="dragging ? 'border-[#0A8F5C] bg-[#ECF7F1]' : 'border-[#CBE5D6] bg-[#F6FAF8] dark:border-[#1E332B] dark:bg-[#0B1411]'"
        >
          <UploadCloud class="h-10 w-10 text-[#0A8F5C]" />
          <p class="mt-2 text-sm font-semibold">Drag &amp; drop .docx, .md, .pdf, .html, or .zip files here</p>
          <p class="mt-1 text-xs text-[#4B6359]">All embedded screenshots are extracted &amp; deduplicated automatically</p>
          <!-- Gene - Dec, 22, 2026: removed Vercel 4.5 MB upload warning
          <p v-if="runtime.isServerless" class="mt-1 text-[11px] font-medium text-amber-700 dark:text-amber-300">
            Vercel serverless uploads are limited to 4.5 MB per request.
          </p>
          -->
          <input ref="fileInput" type="file" multiple accept=".docx,.md,.markdown,.pdf,.html,.htm,.zip" class="hidden" @change="handlePick" />
          <button type="button" @click="fileInput?.click()" class="myflo-btn-secondary mt-4 !text-xs">
            Choose Files
          </button>
        </div>

        <div v-if="selectedFiles.length" class="space-y-2">
          <div class="text-xs font-semibold">{{ selectedFiles.length }} file(s) queued</div>
          <div class="max-h-32 overflow-y-auto rounded-xl border border-[#E2EDE7] p-2 text-xs space-y-1 dark:border-[#1E332B]">
            <div v-for="(f, idx) in selectedFiles" :key="idx" class="flex justify-between">
              <span class="truncate">{{ f.name }}</span>
              <span class="text-[#4B6359]">{{ (f.size / 1024).toFixed(1) }} KB</span>
            </div>
          </div>
          <div class="flex gap-2">
            <input v-model="batchName" type="text" placeholder="Optional batch name (e.g. 2026 Guides)" class="flex-1 rounded-lg border border-[#DCEAE2] px-3 py-2 text-xs dark:border-[#1E332B] dark:bg-[#0B1411]" />
            <button type="button" :disabled="uploading" @click="runUpload" class="myflo-btn-primary">
              {{ uploading ? (uploadProgress.phase === 'processing' ? 'Converting...' : `Uploading ${uploadProgress.percent}%...`) : 'Convert to Triage' }}
            </button>
          </div>
          <!-- Gene - Dec 21, 2026: Live upload progress bar and conversion spinner -->
          <div
            v-if="uploading"
            class="rounded-xl border border-sky-200 bg-sky-50 px-3 py-2.5 text-[11px] text-sky-900 space-y-1.5 dark:border-sky-900/60 dark:bg-sky-950/30 dark:text-sky-100"
          >
            <div class="flex items-center justify-between gap-2 font-semibold">
              <span>
                {{ uploadProgress.message || (uploadProgress.phase === 'processing' ? 'Upload complete — converting documents into Triage Queue...' : `Uploading files (${uploadProgress.percent}%)`) }}
              </span>
              <span class="font-mono text-[10px]">{{ uploadProgress.elapsedSec }}s</span>
            </div>
            <div class="h-1.5 w-full overflow-hidden rounded-full bg-black/10 dark:bg-white/10">
              <div
                class="h-full rounded-full bg-[#0A8F5C] transition-all duration-200"
                :style="{ width: `${Math.max(4, uploadProgress.percent)}%` }"
              ></div>
            </div>
          </div>
        </div>
      </div>

      <!-- Local Server Folder Scanner (Admin/Editor) -->
      <div class="rounded-2xl border border-[#E2EDE7] bg-white p-6 space-y-4 dark:border-[#1E332B] dark:bg-[#121F1A]">
        <h2 class="text-base font-bold">Scan Local Document Folder</h2>
        <p class="text-xs text-[#4B6359] dark:text-[#98B3A7]">
          Directly import a local folder (such as your 2018–2026 archive subfolder) into the Triage Queue with folder-year and <code class="font-mono">\Sent\</code> detection.
        </p>

        <div
          v-if="!runtime.capabilities.folder_scan"
          class="rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs text-amber-900 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-200"
        >
          <!-- Gene - Dec 15, 2026: Explain disabled server folder scanning in production as well as serverless -->
          <!-- Gene - Dec, 22, 2026: drop Vercel serverless branch -->
          <!--
          <template v-if="runtime.isServerless">
            Server folder scanning is disabled in Vercel serverless staging because cloud functions cannot browse local workstation drives. Use file or <code>.zip</code> upload instead.
          </template>
          <template v-else>
            Server folder scanning is disabled in production for security. Use file or <code>.zip</code> upload instead.
          </template>
          -->
          Server folder scanning is disabled in production for security. Use file or <code>.zip</code> upload instead.
        </div>

        <div class="space-y-3">
          <div>
            <label class="block text-xs font-semibold mb-1">Server Folder Path</label>
            <input
              v-model="folderPath"
              type="text"
              :disabled="!runtime.capabilities.folder_scan"
              placeholder="e.g. C:\Docs\myFLO\2026"
              class="w-full rounded-xl border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 text-xs font-mono focus:border-[#0A8F5C] focus:outline-none disabled:opacity-60 dark:border-[#1E332B] dark:bg-[#0B1411]"
            />
          </div>
          <div class="grid grid-cols-2 gap-3">
            <div>
              <label class="block text-xs font-semibold mb-1">Max Files per Batch</label>
              <input v-model.number="folderLimit" type="number" min="1" max="500" :disabled="!runtime.capabilities.folder_scan" class="w-full rounded-xl border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 text-xs disabled:opacity-60 dark:border-[#1E332B] dark:bg-[#0B1411]" />
            </div>
            <div class="flex items-end pb-2">
              <label class="flex items-center gap-2 text-xs font-medium">
                <input v-model="includeSubfolders" type="checkbox" :disabled="!runtime.capabilities.folder_scan" class="rounded text-[#0A8F5C]" />
                Include subfolders
              </label>
            </div>
          </div>
          <button type="button" :disabled="!runtime.capabilities.folder_scan || scanning || !folderPath.trim()" @click="runFolderScan" class="myflo-btn-primary w-full">
            {{ scanning ? (folderProgress.message || `Scanning (${folderProgress.percent}%)...`) : 'Scan Folder into Triage Queue' }}
          </button>
          <div
            v-if="scanning"
            class="h-1.5 w-full overflow-hidden rounded-full bg-black/10 dark:bg-white/10"
          >
            <div
              class="h-full rounded-full bg-[#0A8F5C] transition-all duration-200"
              :style="{ width: `${Math.max(6, folderProgress.percent)}%` }"
            ></div>
          </div>
        </div>
      </div>
    </div>

    <!-- Last Result Banner -->
    <div v-if="lastBatch" class="rounded-2xl border border-[#A9DFC3] bg-[#ECF7F1] p-4 flex flex-wrap items-center justify-between gap-3 dark:border-[#1E332B] dark:bg-[#173026]">
      <div class="text-sm">
        <strong>Batch "{{ lastBatch.name }}" complete:</strong>
        {{ lastBatch.processed_files }} converted, {{ lastBatch.failed_files }} failed.
      </div>
      <RouterLink to="/studio/triage" class="myflo-btn-primary !text-xs">
        Open Triage Queue &rarr;
      </RouterLink>
    </div>

    <!-- Import History -->
    <div class="rounded-2xl border border-[#E2EDE7] bg-white p-5 dark:border-[#1E332B] dark:bg-[#121F1A]">
      <h2 class="text-base font-bold mb-3">Recent Import Batches</h2>
      <div class="overflow-x-auto">
        <table class="w-full text-left text-xs">
          <thead class="border-b border-[#E2EDE7] text-[#4B6359] dark:border-[#1E332B]">
            <tr>
              <th class="py-2 pr-4">Batch</th>
              <th class="py-2 pr-4">Source</th>
              <th class="py-2 pr-4">Processed</th>
              <th class="py-2 pr-4">Failed</th>
              <th class="py-2">Date</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-[#E2EDE7] dark:divide-[#1E332B]">
            <tr v-for="b in batches" :key="b.id">
              <td class="py-2.5 pr-4 font-semibold">{{ b.name }}</td>
              <td class="py-2.5 pr-4">{{ b.source_type }}</td>
              <td class="py-2.5 pr-4 text-[#0A8F5C] font-bold">{{ b.processed_files }} / {{ b.total_files }}</td>
              <td class="py-2.5 pr-4">{{ b.failed_files }}</td>
              <td class="py-2.5 text-[#4B6359]">{{ (b.created_at || '').slice(0, 16).replace('T', ' ') }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<script setup>
// Gene - Dec 12, 2026: Upload and folder scan submission logic
import { onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { UploadCloud } from 'lucide-vue-next'
import { apiRequest, apiUpload, pollJob } from '@/services/api'
import { useJobsStore } from '@/stores/jobs'
import { useRuntimeStore } from '@/stores/runtime'
import { useUiStore } from '@/stores/ui'

const emit = defineEmits(['refresh-counts'])
const jobsStore = useJobsStore()
const runtime = useRuntimeStore()
const ui = useUiStore()

const fileInput = ref(null)
const dragging = ref(false)
const selectedFiles = ref([])
const batchName = ref('')
const uploading = ref(false)
// Gene - Dec 21, 2026: live progress state for document/ZIP uploads
const uploadProgress = reactive({
  phase: 'idle',
  percent: 0,
  elapsedSec: 0,
  message: ''
})
const folderProgress = reactive({
  percent: 0,
  message: ''
})
let uploadTimer = null
let activeAbortController = null

const folderPath = ref('')
const folderLimit = ref(100)
const includeSubfolders = ref(true)
const scanning = ref(false)

const lastBatch = ref(null)
const batches = ref([])

function handleDrop(e) {
  dragging.value = false
  selectedFiles.value = Array.from(e.dataTransfer?.files || [])
}

function handlePick(e) {
  selectedFiles.value = Array.from(e.target.files || [])
}

async function loadBatches() {
  try {
    const res = await apiRequest('/api/v1/imports/batches')
    batches.value = res.items || []
  } catch (err) {
    ui.notify(err?.message || 'Failed to load import history', 'error')
  }
}

async function runUpload() {
  if (!selectedFiles.value.length || uploading.value) return
  uploading.value = true
  uploadProgress.phase = 'uploading'
  uploadProgress.percent = 0
  uploadProgress.elapsedSec = 0
  uploadProgress.message = ''
  const startedAt = Date.now()
  if (uploadTimer) clearInterval(uploadTimer)
  uploadTimer = setInterval(() => {
    uploadProgress.elapsedSec = Math.floor((Date.now() - startedAt) / 1000)
  }, 500)
  activeAbortController = new AbortController()
  try {
    const fd = new FormData()
    selectedFiles.value.forEach((f) => fd.append('files', f))
    if (batchName.value.trim()) fd.append('batch_name', batchName.value.trim())
    // Gene - Dec 26, 2026: Queue uploads via async_mode=true and track live job progress without blocking IIS/proxy timeouts
    const initial = await apiUpload('/api/v1/imports/upload?async_mode=true', fd, {
      timeoutMs: 300000,
      onProgress: ({ percent, phase }) => {
        uploadProgress.percent = phase === 'uploading' ? Math.round(percent * 0.45) : 50
        uploadProgress.phase = phase
        uploadProgress.message = phase === 'uploading' ? `Uploading files (${percent}%)...` : 'Queued for conversion...'
      }
    })
    let res = initial
    if (initial?.job?.id) {
      jobsStore.trackJob(initial.job)
      const finished = await pollJob(initial.job.id, {
        signal: activeAbortController.signal,
        onProgress: (job) => {
          uploadProgress.phase = 'processing'
          uploadProgress.percent = Math.max(50, Number(job.progress_pct || 50))
          uploadProgress.message = job.message || 'Converting documents...'
        }
      })
      res = finished.result || initial
      jobsStore.loadJobs({ silent: true })
    }
    lastBatch.value = res
    selectedFiles.value = []
    batchName.value = ''
    ui.notify(`Converted ${res.processed_files ?? 0} document(s) into Triage Queue`)
    emit('refresh-counts')
    await loadBatches()
  } catch (err) {
    if (err?.name !== 'AbortError') {
      ui.notify(err.message || 'Upload failed', 'error')
    }
  } finally {
    if (uploadTimer) {
      clearInterval(uploadTimer)
      uploadTimer = null
    }
    activeAbortController = null
    uploading.value = false
    uploadProgress.phase = 'idle'
    uploadProgress.message = ''
  }
}

async function runFolderScan() {
  scanning.value = true
  folderProgress.percent = 10
  folderProgress.message = 'Starting folder scan...'
  activeAbortController = new AbortController()
  try {
    // Gene - Dec 26, 2026: Queue folder scans asynchronously with live job polling
    const initial = await apiRequest('/api/v1/imports/scan-folder?async_mode=true', {
      method: 'POST',
      body: {
        folder_path: folderPath.value.trim(),
        limit: folderLimit.value,
        include_subfolders: includeSubfolders.value
      },
      timeoutMs: 120000
    })
    let res = initial
    if (initial?.job?.id) {
      jobsStore.trackJob(initial.job)
      const finished = await pollJob(initial.job.id, {
        signal: activeAbortController.signal,
        onProgress: (job) => {
          folderProgress.percent = Number(job.progress_pct || 15)
          folderProgress.message = job.message || 'Scanning folder...'
        }
      })
      res = finished.result || initial
      jobsStore.loadJobs({ silent: true })
    }
    lastBatch.value = res
    ui.notify(`Scanned & converted ${res.processed_files ?? 0} document(s)`)
    emit('refresh-counts')
    await loadBatches()
  } catch (err) {
    if (err?.name !== 'AbortError') {
      ui.notify(err.message || 'Folder scan failed', 'error')
    }
  } finally {
    activeAbortController = null
    scanning.value = false
    folderProgress.percent = 0
    folderProgress.message = ''
  }
}

onBeforeUnmount(() => {
  if (uploadTimer) clearInterval(uploadTimer)
  activeAbortController?.abort()
})

onMounted(loadBatches)
</script>
