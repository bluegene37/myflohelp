<!-- Gene - Dec, 25, 2026: Modal to compare saved Database Map scan digests or diff against an uploaded snapshot JSON -->
<template>
  <Teleport to="body">
    <div
      v-if="open"
      role="dialog"
      aria-modal="true"
      aria-label="Compare Schema Scans"
      class="fixed inset-0 z-[80] flex items-center justify-center bg-black/55 p-3 sm:p-5 backdrop-blur-sm"
      @click.self="$emit('close')"
    >
      <div class="flex max-h-[90vh] w-full max-w-5xl flex-col overflow-hidden rounded-2xl border border-[#DCEAE2] bg-white shadow-2xl text-xs dark:border-[#1E332B] dark:bg-[#121F1A]">
        <!-- Header -->
        <div class="flex items-center justify-between border-b border-[#E2EDE7] px-5 py-3.5 dark:border-[#1E332B]">
          <div>
            <h3 class="text-base font-extrabold text-[#10221B] dark:text-[#EDF5F0]">Compare Schema Scans</h3>
            <p class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
              Inspect added, removed, or changed tables, columns, indexes, programs, and links between scans.
            </p>
          </div>
          <button
            type="button"
            @click="$emit('close')"
            class="rounded-lg p-1.5 text-[#4B6359] hover:bg-[#ECF7F1] dark:text-[#98B3A7] dark:hover:bg-[#173026]"
            aria-label="Close modal"
          >
            <X class="h-4 w-4" />
          </button>
        </div>

        <!-- Mode bar & selectors -->
        <div class="border-b border-[#E2EDE7] bg-[#F6FAF8] px-5 py-3 space-y-3 dark:border-[#1E332B] dark:bg-[#0D1713]">
          <div class="flex flex-wrap items-center gap-2">
            <button
              type="button"
              @click="mode = 'history'"
              class="rounded-lg px-3 py-1.5 font-semibold transition"
              :class="mode === 'history'
                ? 'bg-[#0A8F5C] text-white'
                : 'border border-[#DCEAE2] bg-white text-[#355146] hover:bg-[#ECF7F1] dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#B9D3C7]'"
            >
              Saved Scan History ({{ history.length }})
            </button>
            <button
              type="button"
              @click="mode = 'upload'"
              class="rounded-lg px-3 py-1.5 font-semibold transition"
              :class="mode === 'upload'
                ? 'bg-[#0A8F5C] text-white'
                : 'border border-[#DCEAE2] bg-white text-[#355146] hover:bg-[#ECF7F1] dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#B9D3C7]'"
            >
              Compare Active Scan vs Uploaded JSON
            </button>
          </div>

          <div v-if="mode === 'history'" class="grid gap-2.5 sm:grid-cols-[1fr_1fr_auto] items-end">
            <div>
              <label class="block text-[11px] font-semibold text-[#4B6359] dark:text-[#98B3A7] mb-1">Baseline (From)</label>
              <select
                v-model="fromId"
                class="w-full rounded-lg border border-[#DCEAE2] bg-white px-2.5 py-1.5 dark:border-[#1E332B] dark:bg-[#121F1A]"
              >
                <option v-for="h in history" :key="`from-${h.id}`" :value="h.id">
                  #{{ h.id }} - {{ h.label || 'Scan' }} ({{ formatStamp(h.created_at) }}, {{ h.tables_count }} tables)
                </option>
              </select>
            </div>
            <div>
              <label class="block text-[11px] font-semibold text-[#4B6359] dark:text-[#98B3A7] mb-1">Target (To)</label>
              <select
                v-model="toId"
                class="w-full rounded-lg border border-[#DCEAE2] bg-white px-2.5 py-1.5 dark:border-[#1E332B] dark:bg-[#121F1A]"
              >
                <option v-for="h in history" :key="`to-${h.id}`" :value="h.id">
                  #{{ h.id }} - {{ h.label || 'Scan' }} ({{ formatStamp(h.created_at) }}, {{ h.tables_count }} tables)
                </option>
              </select>
            </div>
            <button
              type="button"
              :disabled="loading || !fromId || !toId"
              @click="runHistoryDiff"
              class="myflo-btn-primary !py-1.5 !text-xs disabled:opacity-50"
            >
              <RefreshCw v-if="loading" class="h-3.5 w-3.5 animate-spin" />
              <span>{{ loading ? 'Comparing...' : 'Compare' }}</span>
            </button>
          </div>

          <div v-else class="flex flex-wrap items-center gap-3">
            <label class="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-dashed border-[#0A8F5C] bg-white px-3.5 py-2 font-semibold text-[#077349] hover:bg-[#ECF7F1] dark:bg-[#121F1A] dark:text-[#72CA9B]">
              <Upload class="h-3.5 w-3.5" />
              <span>{{ uploadFileName || 'Choose baseline snapshot .json' }}</span>
              <input type="file" accept=".json,application/json" class="hidden" @change="onFileSelect" />
            </label>
            <span class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
              Uploaded JSON acts as the older baseline; the current active Database Map scan is the target.
            </span>
          </div>
        </div>

        <!-- Body -->
        <div class="flex-1 overflow-y-auto p-5 space-y-4">
          <div v-if="errorMsg" class="rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-rose-800 dark:border-rose-900 dark:bg-rose-950/40 dark:text-rose-200">
            {{ errorMsg }}
          </div>

          <div v-else-if="loading" class="py-12 text-center text-[#4B6359] dark:text-[#98B3A7]">
            Computing structural diff...
          </div>

          <div v-else-if="mode === 'history' && history.length < 2 && !diffResult" class="rounded-xl border border-[#E2EDE7] bg-[#F6FAF8] p-6 text-center text-[#4B6359] dark:border-[#1E332B] dark:bg-[#0D1713] dark:text-[#98B3A7]">
            At least two saved scans are needed to compare history. Run or import another scan, or switch to <strong>Compare Active Scan vs Uploaded JSON</strong> above.
          </div>

          <template v-else-if="diffResult">
            <!-- Summary KPI cards -->
            <div class="grid grid-cols-2 gap-2.5 sm:grid-cols-5">
              <div class="rounded-xl border border-[#E2EDE7] bg-[#F8FBF9] p-3 dark:border-[#1E332B] dark:bg-[#0F1B16]">
                <div class="text-[10.5px] font-semibold text-[#4B6359] dark:text-[#98B3A7]">Tables</div>
                <div class="mt-1 flex items-center gap-2 font-mono text-sm font-bold">
                  <span class="text-[#0A8F5C]">+{{ diffResult.summary.tables_added }}</span>
                  <span class="text-rose-600 dark:text-rose-400">-{{ diffResult.summary.tables_removed }}</span>
                </div>
              </div>
              <div class="rounded-xl border border-[#E2EDE7] bg-[#F8FBF9] p-3 dark:border-[#1E332B] dark:bg-[#0F1B16]">
                <div class="text-[10.5px] font-semibold text-[#4B6359] dark:text-[#98B3A7]">Columns</div>
                <div class="mt-1 flex items-center gap-2 font-mono text-sm font-bold">
                  <span class="text-[#0A8F5C]">+{{ diffResult.summary.columns_added }}</span>
                  <span class="text-rose-600 dark:text-rose-400">-{{ diffResult.summary.columns_removed }}</span>
                  <span class="text-amber-600 dark:text-amber-400">~{{ diffResult.summary.columns_modified }}</span>
                </div>
              </div>
              <div class="rounded-xl border border-[#E2EDE7] bg-[#F8FBF9] p-3 dark:border-[#1E332B] dark:bg-[#0F1B16]">
                <div class="text-[10.5px] font-semibold text-[#4B6359] dark:text-[#98B3A7]">Indexes</div>
                <div class="mt-1 flex items-center gap-2 font-mono text-sm font-bold">
                  <span class="text-[#0A8F5C]">+{{ diffResult.summary.indexes_added }}</span>
                  <span class="text-rose-600 dark:text-rose-400">-{{ diffResult.summary.indexes_removed }}</span>
                  <span v-if="diffResult.summary.indexes_modified" class="text-amber-600 dark:text-amber-400">~{{ diffResult.summary.indexes_modified }}</span>
                </div>
              </div>
              <div class="rounded-xl border border-[#E2EDE7] bg-[#F8FBF9] p-3 dark:border-[#1E332B] dark:bg-[#0F1B16]">
                <div class="text-[10.5px] font-semibold text-[#4B6359] dark:text-[#98B3A7]">Programs</div>
                <div class="mt-1 flex items-center gap-2 font-mono text-sm font-bold">
                  <span class="text-[#0A8F5C]">+{{ diffResult.summary.programs_added }}</span>
                  <span class="text-rose-600 dark:text-rose-400">-{{ diffResult.summary.programs_removed }}</span>
                  <span v-if="diffResult.summary.programs_modified" class="text-amber-600 dark:text-amber-400">~{{ diffResult.summary.programs_modified }}</span>
                </div>
              </div>
              <div class="rounded-xl border border-[#E2EDE7] bg-[#F8FBF9] p-3 dark:border-[#1E332B] dark:bg-[#0F1B16]">
                <div class="text-[10.5px] font-semibold text-[#4B6359] dark:text-[#98B3A7]">Links</div>
                <div class="mt-1 flex items-center gap-2 font-mono text-sm font-bold">
                  <span class="text-[#0A8F5C]">+{{ diffResult.summary.links_added }}</span>
                  <span class="text-rose-600 dark:text-rose-400">-{{ diffResult.summary.links_removed }}</span>
                </div>
              </div>
            </div>

            <div
              v-if="totalChanges === 0"
              class="rounded-xl border border-[#C8E9D7] bg-[#ECF7F1] px-4 py-3 text-[#077349] dark:border-[#1E332B] dark:bg-[#173026] dark:text-[#72CA9B]"
            >
              No structural differences detected between these two scans.
            </div>

            <!-- Tabs -->
            <template v-else>
              <div class="flex flex-wrap items-center gap-1.5 border-b border-[#E2EDE7] pb-2 dark:border-[#1E332B]">
                <button
                  v-for="tab in tabs"
                  :key="tab.id"
                  type="button"
                  @click="activeTab = tab.id"
                  class="rounded-lg px-3 py-1.5 font-semibold transition"
                  :class="activeTab === tab.id
                    ? 'bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]'
                    : 'text-[#4B6359] hover:bg-[#F6FAF8] dark:text-[#98B3A7] dark:hover:bg-[#173026]/50'"
                >
                  {{ tab.label }} ({{ tab.count }})
                </button>
              </div>

              <!-- Tables tab -->
              <div v-if="activeTab === 'tables'" class="space-y-3">
                <div v-if="diffResult.tables.added.length">
                  <h4 class="font-bold text-[#077349] dark:text-[#72CA9B] mb-1.5">Added Tables ({{ diffResult.tables.added.length }})</h4>
                  <ul class="divide-y divide-[#EEF4F1] rounded-xl border border-[#E2EDE7] dark:divide-[#1E332B] dark:border-[#1E332B]">
                    <li v-for="t in diffResult.tables.added" :key="`ta-${t.name}`" class="flex flex-wrap items-center justify-between gap-2 px-3 py-2">
                      <span class="font-mono font-semibold text-[#10221B] dark:text-[#EDF5F0]">+ {{ t.name }}</span>
                      <span class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">{{ t.physical_name }} &bull; {{ t.column_count }} cols</span>
                    </li>
                  </ul>
                </div>
                <div v-if="diffResult.tables.removed.length">
                  <h4 class="font-bold text-rose-700 dark:text-rose-300 mb-1.5">Removed Tables ({{ diffResult.tables.removed.length }})</h4>
                  <ul class="divide-y divide-[#EEF4F1] rounded-xl border border-[#E2EDE7] dark:divide-[#1E332B] dark:border-[#1E332B]">
                    <li v-for="t in diffResult.tables.removed" :key="`tr-${t.name}`" class="flex flex-wrap items-center justify-between gap-2 px-3 py-2">
                      <span class="font-mono font-semibold text-rose-700 dark:text-rose-300">- {{ t.name }}</span>
                      <span class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">{{ t.physical_name }} &bull; {{ t.column_count }} cols</span>
                    </li>
                  </ul>
                </div>
                <p v-if="!diffResult.tables.added.length && !diffResult.tables.removed.length" class="text-[#4B6359] dark:text-[#98B3A7]">No table additions or removals.</p>
              </div>

              <!-- Columns tab -->
              <div v-else-if="activeTab === 'columns'" class="space-y-3">
                <div v-if="diffResult.columns.added.length">
                  <h4 class="font-bold text-[#077349] dark:text-[#72CA9B] mb-1.5">Added Columns ({{ diffResult.columns.added.length }})</h4>
                  <ul class="divide-y divide-[#EEF4F1] rounded-xl border border-[#E2EDE7] dark:divide-[#1E332B] dark:border-[#1E332B]">
                    <li v-for="c in diffResult.columns.added" :key="`ca-${c.table_name}-${c.column_name}`" class="flex items-center justify-between px-3 py-2">
                      <span class="font-mono font-semibold">+ {{ c.table_name }}.{{ c.column_name }}</span>
                      <code class="font-mono text-[11px] text-[#4B6359] dark:text-[#98B3A7]">{{ c.data_type }}</code>
                    </li>
                  </ul>
                </div>
                <div v-if="diffResult.columns.modified.length">
                  <h4 class="font-bold text-amber-700 dark:text-amber-300 mb-1.5">Modified Columns ({{ diffResult.columns.modified.length }})</h4>
                  <ul class="divide-y divide-[#EEF4F1] rounded-xl border border-[#E2EDE7] dark:divide-[#1E332B] dark:border-[#1E332B]">
                    <li v-for="c in diffResult.columns.modified" :key="`cm-${c.table_name}-${c.column_name}`" class="flex flex-wrap items-center justify-between gap-2 px-3 py-2">
                      <span class="font-mono font-semibold">~ {{ c.table_name }}.{{ c.column_name }}</span>
                      <span class="font-mono text-[11px] text-amber-700 dark:text-amber-300">{{ c.changes.join(', ') }}</span>
                    </li>
                  </ul>
                </div>
                <div v-if="diffResult.columns.removed.length">
                  <h4 class="font-bold text-rose-700 dark:text-rose-300 mb-1.5">Removed Columns ({{ diffResult.columns.removed.length }})</h4>
                  <ul class="divide-y divide-[#EEF4F1] rounded-xl border border-[#E2EDE7] dark:divide-[#1E332B] dark:border-[#1E332B]">
                    <li v-for="c in diffResult.columns.removed" :key="`cr-${c.table_name}-${c.column_name}`" class="flex items-center justify-between px-3 py-2">
                      <span class="font-mono font-semibold text-rose-700 dark:text-rose-300">- {{ c.table_name }}.{{ c.column_name }}</span>
                      <code class="font-mono text-[11px] text-[#4B6359] dark:text-[#98B3A7]">{{ c.data_type }}</code>
                    </li>
                  </ul>
                </div>
                <p v-if="!diffResult.columns.added.length && !diffResult.columns.modified.length && !diffResult.columns.removed.length" class="text-[#4B6359] dark:text-[#98B3A7]">No column changes.</p>
              </div>

              <!-- Indexes tab -->
              <div v-else-if="activeTab === 'indexes'" class="space-y-3">
                <div v-if="diffResult.indexes.added.length">
                  <h4 class="font-bold text-[#077349] dark:text-[#72CA9B] mb-1.5">Added Indexes ({{ diffResult.summary.indexes_added }})</h4>
                  <ul class="divide-y divide-[#EEF4F1] rounded-xl border border-[#E2EDE7] dark:divide-[#1E332B] dark:border-[#1E332B]">
                    <li v-for="idx in diffResult.indexes.added" :key="`ia-${idx.table_name}-${idx.index_name}`" class="flex items-center justify-between px-3 py-2">
                      <span class="font-mono font-semibold">+ {{ idx.table_name }}.{{ idx.index_name }}</span>
                      <span class="font-mono text-[11px] text-[#4B6359] dark:text-[#98B3A7]">({{ (idx.columns || []).join(', ') }})</span>
                    </li>
                  </ul>
                </div>
                <div v-if="(diffResult.indexes.modified || []).length">
                  <h4 class="font-bold text-amber-700 dark:text-amber-300 mb-1.5">Modified Indexes ({{ diffResult.summary.indexes_modified || diffResult.indexes.modified.length }})</h4>
                  <ul class="divide-y divide-[#EEF4F1] rounded-xl border border-[#E2EDE7] dark:divide-[#1E332B] dark:border-[#1E332B]">
                    <li v-for="idx in diffResult.indexes.modified" :key="`im-${idx.table_name}-${idx.index_name}`" class="flex flex-wrap items-center justify-between gap-2 px-3 py-2">
                      <span class="font-mono font-semibold">~ {{ idx.table_name }}.{{ idx.index_name }}</span>
                      <span class="font-mono text-[11px] text-amber-700 dark:text-amber-300">{{ (idx.changes || []).join(', ') }}</span>
                    </li>
                  </ul>
                </div>
                <div v-if="diffResult.indexes.removed.length">
                  <h4 class="font-bold text-rose-700 dark:text-rose-300 mb-1.5">Removed Indexes ({{ diffResult.summary.indexes_removed }})</h4>
                  <ul class="divide-y divide-[#EEF4F1] rounded-xl border border-[#E2EDE7] dark:divide-[#1E332B] dark:border-[#1E332B]">
                    <li v-for="idx in diffResult.indexes.removed" :key="`ir-${idx.table_name}-${idx.index_name}`" class="flex items-center justify-between px-3 py-2">
                      <span class="font-mono font-semibold text-rose-700 dark:text-rose-300">- {{ idx.table_name }}.{{ idx.index_name }}</span>
                      <span class="font-mono text-[11px] text-[#4B6359] dark:text-[#98B3A7]">({{ (idx.columns || []).join(', ') }})</span>
                    </li>
                  </ul>
                </div>
                <p v-if="!diffResult.indexes.added.length && !(diffResult.indexes.modified || []).length && !diffResult.indexes.removed.length" class="text-[#4B6359] dark:text-[#98B3A7]">No index changes.</p>
              </div>

              <!-- Programs tab -->
              <div v-else-if="activeTab === 'programs'" class="space-y-3">
                <div v-if="diffResult.programs.added.length">
                  <h4 class="font-bold text-[#077349] dark:text-[#72CA9B] mb-1.5">Added Programs ({{ diffResult.summary.programs_added }})</h4>
                  <ul class="divide-y divide-[#EEF4F1] rounded-xl border border-[#E2EDE7] dark:divide-[#1E332B] dark:border-[#1E332B]">
                    <li v-for="p in diffResult.programs.added" :key="`pa-${p.program_id}`" class="flex items-center justify-between px-3 py-2">
                      <span class="font-semibold">+ #{{ p.program_id }} {{ p.name }}</span>
                      <span class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">{{ p.folder_name || '-' }}</span>
                    </li>
                  </ul>
                </div>
                <div v-if="(diffResult.programs.modified || []).length">
                  <h4 class="font-bold text-amber-700 dark:text-amber-300 mb-1.5">Modified Programs ({{ diffResult.summary.programs_modified || diffResult.programs.modified.length }})</h4>
                  <ul class="divide-y divide-[#EEF4F1] rounded-xl border border-[#E2EDE7] dark:divide-[#1E332B] dark:border-[#1E332B]">
                    <li v-for="p in diffResult.programs.modified" :key="`pm-${p.program_id}`" class="flex flex-wrap items-center justify-between gap-2 px-3 py-2">
                      <span class="font-semibold">~ #{{ p.program_id }} {{ p.name }}</span>
                      <span class="font-mono text-[11px] text-amber-700 dark:text-amber-300">{{ (p.changes || []).join(', ') }}</span>
                    </li>
                  </ul>
                </div>
                <div v-if="diffResult.programs.removed.length">
                  <h4 class="font-bold text-rose-700 dark:text-rose-300 mb-1.5">Removed Programs ({{ diffResult.summary.programs_removed }})</h4>
                  <ul class="divide-y divide-[#EEF4F1] rounded-xl border border-[#E2EDE7] dark:divide-[#1E332B] dark:border-[#1E332B]">
                    <li v-for="p in diffResult.programs.removed" :key="`pr-${p.program_id}`" class="flex items-center justify-between px-3 py-2">
                      <span class="font-semibold text-rose-700 dark:text-rose-300">- #{{ p.program_id }} {{ p.name }}</span>
                      <span class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">{{ p.folder_name || '-' }}</span>
                    </li>
                  </ul>
                </div>
                <p v-if="!diffResult.programs.added.length && !(diffResult.programs.modified || []).length && !diffResult.programs.removed.length" class="text-[#4B6359] dark:text-[#98B3A7]">No program changes.</p>
              </div>

              <!-- Links tab -->
              <div v-else-if="activeTab === 'links'" class="space-y-3">
                <div v-if="diffResult.links.added.length">
                  <h4 class="font-bold text-[#077349] dark:text-[#72CA9B] mb-1.5">Added Links ({{ diffResult.links.added.length }})</h4>
                  <ul class="divide-y divide-[#EEF4F1] rounded-xl border border-[#E2EDE7] dark:divide-[#1E332B] dark:border-[#1E332B]">
                    <li v-for="lnk in diffResult.links.added" :key="`la-${lnk}`" class="px-3 py-2 font-mono">+ {{ lnk }}</li>
                  </ul>
                </div>
                <div v-if="diffResult.links.removed.length">
                  <h4 class="font-bold text-rose-700 dark:text-rose-300 mb-1.5">Removed Links ({{ diffResult.links.removed.length }})</h4>
                  <ul class="divide-y divide-[#EEF4F1] rounded-xl border border-[#E2EDE7] dark:divide-[#1E332B] dark:border-[#1E332B]">
                    <li v-for="lnk in diffResult.links.removed" :key="`lr-${lnk}`" class="px-3 py-2 font-mono text-rose-700 dark:text-rose-300">- {{ lnk }}</li>
                  </ul>
                </div>
                <p v-if="!diffResult.links.added.length && !diffResult.links.removed.length" class="text-[#4B6359] dark:text-[#98B3A7]">No link changes.</p>
              </div>
            </template>
          </template>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
// Gene - Dec, 25, 2026: SchemaDiffModal logic for scan history diff and uploaded baseline snapshot diff
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { RefreshCw, Upload, X } from 'lucide-vue-next'
import { apiRequest, apiUpload } from '@/services/api'

const props = defineProps({
  open: { type: Boolean, default: false }
})
const emit = defineEmits(['close'])

let diffSeq = 0

function onKeydown(e) {
  if (props.open && e.key === 'Escape') {
    e.preventDefault()
    emit('close')
  }
}

onMounted(() => window.addEventListener('keydown', onKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown))

const mode = ref('history')
const history = ref([])
const fromId = ref(null)
const toId = ref(null)
const loading = ref(false)
const errorMsg = ref('')
const diffResult = ref(null)
const activeTab = ref('tables')
const uploadFileName = ref('')

const totalChanges = computed(() => {
  const s = diffResult.value?.summary
  if (!s) return 0
  return (
    (s.tables_added || 0) +
    (s.tables_removed || 0) +
    (s.columns_added || 0) +
    (s.columns_removed || 0) +
    (s.columns_modified || 0) +
    (s.indexes_added || 0) +
    (s.indexes_removed || 0) +
    (s.indexes_modified || 0) +
    (s.programs_added || 0) +
    (s.programs_removed || 0) +
    (s.programs_modified || 0) +
    (s.links_added || 0) +
    (s.links_removed || 0)
  )
})

const tabs = computed(() => {
  const s = diffResult.value?.summary || {}
  return [
    { id: 'tables', label: 'Tables', count: (s.tables_added || 0) + (s.tables_removed || 0) },
    { id: 'columns', label: 'Columns', count: (s.columns_added || 0) + (s.columns_removed || 0) + (s.columns_modified || 0) },
    { id: 'indexes', label: 'Indexes', count: (s.indexes_added || 0) + (s.indexes_removed || 0) + (s.indexes_modified || 0) },
    { id: 'programs', label: 'Programs', count: (s.programs_added || 0) + (s.programs_removed || 0) + (s.programs_modified || 0) },
    { id: 'links', label: 'Links', count: (s.links_added || 0) + (s.links_removed || 0) }
  ]
})

function formatStamp(iso) {
  if (!iso) return ''
  return String(iso).slice(0, 16).replace('T', ' ')
}

function pickInitialTab() {
  const firstWithChanges = tabs.value.find((t) => t.count > 0)
  activeTab.value = firstWithChanges ? firstWithChanges.id : 'tables'
}

async function loadHistory() {
  errorMsg.value = ''
  try {
    const res = await apiRequest('/api/v1/schema-map/history')
    history.value = res.items || []
    if (history.value.length >= 2) {
      toId.value = history.value[0].id
      fromId.value = history.value[1].id
      await runHistoryDiff()
    } else if (history.value.length === 1) {
      toId.value = history.value[0].id
      fromId.value = history.value[0].id
    }
  } catch (err) {
    errorMsg.value = err?.message || 'Unable to load scan history.'
  }
}

async function runHistoryDiff() {
  if (!fromId.value || !toId.value) return
  const reqId = ++diffSeq
  loading.value = true
  errorMsg.value = ''
  try {
    const res = await apiRequest(
      `/api/v1/schema-map/diff?from_id=${encodeURIComponent(fromId.value)}&to_id=${encodeURIComponent(toId.value)}`
    )
    if (reqId !== diffSeq) return
    diffResult.value = res
    pickInitialTab()
  } catch (err) {
    if (reqId !== diffSeq) return
    errorMsg.value = err?.message || 'Failed to compute schema diff.'
  } finally {
    if (reqId === diffSeq) {
      loading.value = false
    }
  }
}

async function onFileSelect(event) {
  const file = event.target?.files?.[0]
  // Gene - Dec 26, 2026: Reset file input so re-selecting the same baseline JSON fires change again
  if (event.target) event.target.value = ''
  if (!file) return
  const reqId = ++diffSeq
  uploadFileName.value = file.name
  loading.value = true
  errorMsg.value = ''
  try {
    const fd = new FormData()
    fd.append('file', file)
    const res = await apiUpload('/api/v1/schema-map/diff-upload', fd)
    if (reqId !== diffSeq) return
    diffResult.value = res
    pickInitialTab()
  } catch (err) {
    if (reqId !== diffSeq) return
    errorMsg.value = err?.message || 'Failed to diff uploaded snapshot.'
  } finally {
    if (reqId === diffSeq) {
      loading.value = false
    }
  }
}

watch(
  () => props.open,
  (isOpen) => {
    if (isOpen) {
      diffResult.value = null
      uploadFileName.value = ''
      loadHistory()
    }
  },
  { immediate: true }
)
</script>
