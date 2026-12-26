<!-- Gene - Dec, 25, 2026: Blast-radius change impact report modal for a table or column with CSV and JSON export -->
<template>
  <Teleport to="body">
    <div
      v-if="open"
      role="dialog"
      aria-modal="true"
      aria-label="Change Blast-Radius Impact Report"
      class="fixed inset-0 z-[80] flex items-center justify-center bg-black/55 p-3 sm:p-5 backdrop-blur-sm"
      @click.self="$emit('close')"
    >
      <div class="flex max-h-[90vh] w-full max-w-5xl flex-col overflow-hidden rounded-2xl border border-[#DCEAE2] bg-white shadow-2xl text-xs dark:border-[#1E332B] dark:bg-[#121F1A]">
        <!-- Header -->
        <div class="flex flex-wrap items-center justify-between gap-2 border-b border-[#E2EDE7] px-5 py-3.5 dark:border-[#1E332B]">
          <div class="min-w-0">
            <div class="flex flex-wrap items-center gap-2">
              <h3 class="text-base font-extrabold text-[#10221B] dark:text-[#EDF5F0]">
                Impact Report: <span class="font-mono text-[#0A8F5C]">{{ displayTitle }}</span>
              </h3>
              <span
                v-if="report"
                class="rounded-full px-2.5 py-0.5 text-[10.5px] font-bold uppercase tracking-wide"
                :class="riskBadgeClass"
              >
                {{ report.risk_level }} risk
              </span>
            </div>
            <p class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
              Direct read/write programs, upstream callers (up to 3 hops), table links, and SQL tasks affected by modifying this {{ columnId ? 'column' : 'table' }}.
            </p>
          </div>
          <div class="flex items-center gap-1.5">
            <button
              v-if="report"
              type="button"
              @click="downloadCsv"
              class="myflo-btn-secondary !py-1.5 !px-2.5 !text-[11px]"
              data-testid="export-impact-csv"
            >
              <Download class="h-3.5 w-3.5" />
              Export CSV
            </button>
            <button
              v-if="report"
              type="button"
              @click="downloadJson"
              class="myflo-btn-secondary !py-1.5 !px-2.5 !text-[11px]"
              data-testid="export-impact-json"
            >
              <Download class="h-3.5 w-3.5" />
              Export JSON
            </button>
            <button
              type="button"
              @click="$emit('close')"
              class="rounded-lg p-1.5 text-[#4B6359] hover:bg-[#ECF7F1] dark:text-[#98B3A7] dark:hover:bg-[#173026]"
              aria-label="Close impact report"
            >
              <X class="h-4 w-4" />
            </button>
          </div>
        </div>

        <!-- Body -->
        <div class="flex-1 overflow-y-auto p-5 space-y-4">
          <div v-if="errorMsg" class="rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-rose-800 dark:border-rose-900 dark:bg-rose-950/40 dark:text-rose-200">
            {{ errorMsg }}
          </div>

          <div v-else-if="loading" class="py-12 text-center text-[#4B6359] dark:text-[#98B3A7]">
            Calculating blast-radius impact...
          </div>

          <template v-else-if="report">
            <!-- Summary strip -->
            <div class="grid grid-cols-2 gap-2.5 sm:grid-cols-5">
              <div class="rounded-xl border border-[#E2EDE7] bg-[#F8FBF9] p-3 dark:border-[#1E332B] dark:bg-[#0F1B16]">
                <div class="text-[10.5px] font-semibold text-[#4B6359] dark:text-[#98B3A7]">Direct Programs</div>
                <div class="mt-1 text-lg font-extrabold text-[#10221B] dark:text-[#EDF5F0]">{{ report.summary.direct_programs }}</div>
              </div>
              <div class="rounded-xl border border-amber-200 bg-amber-50/70 p-3 dark:border-amber-900/60 dark:bg-amber-950/30">
                <div class="text-[10.5px] font-semibold text-amber-800 dark:text-amber-300">Write Programs</div>
                <div class="mt-1 text-lg font-extrabold text-amber-800 dark:text-amber-200">{{ report.summary.write_programs }}</div>
              </div>
              <div class="rounded-xl border border-[#E2EDE7] bg-[#F8FBF9] p-3 dark:border-[#1E332B] dark:bg-[#0F1B16]">
                <div class="text-[10.5px] font-semibold text-[#4B6359] dark:text-[#98B3A7]">Upstream Callers</div>
                <div class="mt-1 text-lg font-extrabold text-indigo-700 dark:text-indigo-300">{{ report.summary.upstream_callers }}</div>
              </div>
              <div class="rounded-xl border border-[#E2EDE7] bg-[#F8FBF9] p-3 dark:border-[#1E332B] dark:bg-[#0F1B16]">
                <div class="text-[10.5px] font-semibold text-[#4B6359] dark:text-[#98B3A7]">Connected Links</div>
                <div class="mt-1 text-lg font-extrabold text-[#10221B] dark:text-[#EDF5F0]">{{ report.summary.connected_links }}</div>
              </div>
              <div class="rounded-xl border border-[#E2EDE7] bg-[#F8FBF9] p-3 dark:border-[#1E332B] dark:bg-[#0F1B16]">
                <div class="text-[10.5px] font-semibold text-[#4B6359] dark:text-[#98B3A7]">SQL Tasks</div>
                <div class="mt-1 text-lg font-extrabold text-[#10221B] dark:text-[#EDF5F0]">{{ report.summary.sql_tasks }}</div>
              </div>
            </div>

            <!-- Tabs -->
            <div class="flex flex-wrap items-center justify-between gap-2 border-b border-[#E2EDE7] pb-2 dark:border-[#1E332B]">
              <div class="flex flex-wrap items-center gap-1.5">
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
              <div v-if="activeTab === 'direct'" class="flex items-center gap-2">
                <label class="inline-flex items-center gap-1.5 text-[11px] font-semibold text-[#355146] dark:text-[#B9D3C7] cursor-pointer">
                  <input v-model="writeOnly" type="checkbox" class="accent-[#0A8F5C]" />
                  Write only
                </label>
                <input
                  v-model="filterText"
                  type="search"
                  placeholder="Filter programs..."
                  class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-1 text-[11px] dark:border-[#1E332B] dark:bg-[#0B1411]"
                />
              </div>
            </div>

            <!-- Direct Programs -->
            <div v-if="activeTab === 'direct'">
              <div v-if="!filteredDirectPrograms.length" class="py-6 text-center text-[#4B6359] dark:text-[#98B3A7]">
                No direct programs match this filter.
              </div>
              <div v-else class="overflow-x-auto">
                <table class="w-full text-left text-xs">
                  <thead class="border-b border-[#E2EDE7] text-[11px] text-[#4B6359] dark:border-[#1E332B] dark:text-[#98B3A7]">
                    <tr>
                      <th class="py-2 pr-3">Program</th>
                      <th class="py-2 pr-3">Access</th>
                      <th class="py-2 pr-3">Roles</th>
                      <th class="py-2 pr-3">Folder</th>
                      <th class="py-2">Tasks</th>
                    </tr>
                  </thead>
                  <tbody class="divide-y divide-[#EEF4F1] dark:divide-[#1E332B]">
                    <tr v-for="p in filteredDirectPrograms" :key="`dp-${p.program_id}`">
                      <td class="py-2 pr-3 font-semibold text-[#10221B] dark:text-[#EDF5F0]">
                        #{{ p.program_id }} {{ p.name }}
                      </td>
                      <td class="py-2 pr-3">
                        <span
                          class="rounded px-1.5 py-0.5 text-[10px] font-bold"
                          :class="p.is_write
                            ? 'bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300'
                            : 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300'"
                        >
                          {{ p.is_write ? 'WRITE' : 'READ' }}
                        </span>
                      </td>
                      <td class="py-2 pr-3 font-mono text-[11px]">{{ (p.roles || []).join(', ') || '-' }}</td>
                      <td class="py-2 pr-3 text-[#4B6359] dark:text-[#98B3A7]">{{ p.folder_name || '-' }}</td>
                      <td class="py-2 font-mono">{{ p.task_count }}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>

            <!-- Upstream Callers -->
            <div v-else-if="activeTab === 'callers'">
              <p v-if="report.truncated?.upstream_callers" class="mb-2 text-[11px] text-amber-700 dark:text-amber-300">
                Showing first {{ report.upstream_callers.length }} of {{ report.summary.upstream_callers }} upstream callers.
              </p>
              <div v-if="!report.upstream_callers.length" class="py-6 text-center text-[#4B6359] dark:text-[#98B3A7]">
                No upstream callers found within 3 call hops.
              </div>
              <div v-else class="overflow-x-auto">
                <table class="w-full text-left text-xs">
                  <thead class="border-b border-[#E2EDE7] text-[11px] text-[#4B6359] dark:border-[#1E332B] dark:text-[#98B3A7]">
                    <tr>
                      <th class="py-2 pr-3">Hop</th>
                      <th class="py-2 pr-3">Caller Program</th>
                      <th class="py-2 pr-3">Calls</th>
                      <th class="py-2">Folder</th>
                    </tr>
                  </thead>
                  <tbody class="divide-y divide-[#EEF4F1] dark:divide-[#1E332B]">
                    <tr v-for="c in report.upstream_callers" :key="`uc-${c.program_id}-${c.calls_program_id}`">
                      <td class="py-2 pr-3">
                        <span class="rounded bg-indigo-100 px-1.5 py-0.5 text-[10px] font-bold text-indigo-800 dark:bg-indigo-950/60 dark:text-indigo-300">
                          Hop {{ c.depth }}
                        </span>
                      </td>
                      <td class="py-2 pr-3 font-semibold">#{{ c.program_id }} {{ c.name }}</td>
                      <td class="py-2 pr-3 font-mono text-[11px]">#{{ c.calls_program_id }} {{ c.calls_program_name }}</td>
                      <td class="py-2 text-[#4B6359] dark:text-[#98B3A7]">{{ c.folder_name || '-' }}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>

            <!-- Connected Links -->
            <div v-else-if="activeTab === 'links'">
              <p v-if="report.truncated?.connected_links" class="mb-2 text-[11px] text-amber-700 dark:text-amber-300">
                Showing top {{ report.connected_links.length }} of {{ report.summary.connected_links }} connected links.
              </p>
              <div v-if="!report.connected_links.length" class="py-6 text-center text-[#4B6359] dark:text-[#98B3A7]">
                No table links reference this target.
              </div>
              <ul v-else class="divide-y divide-[#EEF4F1] rounded-xl border border-[#E2EDE7] dark:divide-[#1E332B] dark:border-[#1E332B]">
                <li v-for="lnk in report.connected_links" :key="`il-${lnk.id}`" class="flex flex-wrap items-center justify-between gap-2 px-3 py-2">
                  <span class="font-mono font-semibold">
                    {{ lnk.from_table }}.{{ lnk.from_column }} &rarr; {{ lnk.to_table }}.{{ lnk.to_column }}
                  </span>
                  <span class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
                    {{ lnk.direction }} &bull; {{ lnk.confidence }} &bull; {{ lnk.evidence_count }} hits
                  </span>
                </li>
              </ul>
            </div>

            <!-- SQL Tasks -->
            <div v-else-if="activeTab === 'sql'">
              <p v-if="report.truncated?.sql_tasks" class="mb-2 text-[11px] text-amber-700 dark:text-amber-300">
                Showing first {{ report.sql_tasks.length }} of {{ report.summary.sql_tasks }} SQL tasks.
              </p>
              <div v-if="!report.sql_tasks.length" class="py-6 text-center text-[#4B6359] dark:text-[#98B3A7]">
                No converted SQL tasks reference this target.
              </div>
              <ul v-else class="divide-y divide-[#EEF4F1] rounded-xl border border-[#E2EDE7] dark:divide-[#1E332B] dark:border-[#1E332B]">
                <li v-for="(st, idx) in report.sql_tasks" :key="`st-${st.program_id}-${st.task_path}-${idx}`" class="flex flex-wrap items-center justify-between gap-2 px-3 py-2">
                  <span class="font-semibold">#{{ st.program_id }} {{ st.program_name }}</span>
                  <span class="font-mono text-[11px] text-[#4B6359] dark:text-[#98B3A7]">{{ st.task_path }} &bull; {{ st.task_name }}</span>
                </li>
              </ul>
            </div>
          </template>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
// Gene - Dec, 25, 2026: SchemaImpactModal loader, filters, and CSV/JSON export helpers
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { Download, X } from 'lucide-vue-next'
import { apiRequest } from '@/services/api'

const props = defineProps({
  open: { type: Boolean, default: false },
  tableId: { type: [Number, String], default: null },
  columnId: { type: [Number, String], default: null },
  title: { type: String, default: '' }
})
const emit = defineEmits(['close'])

let loadSeq = 0

function onKeydown(e) {
  if (props.open && e.key === 'Escape') {
    e.preventDefault()
    emit('close')
  }
}

onMounted(() => window.addEventListener('keydown', onKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown))

const loading = ref(false)
const errorMsg = ref('')
const report = ref(null)
const activeTab = ref('direct')
const writeOnly = ref(false)
const filterText = ref('')

const displayTitle = computed(() => {
  if (props.title) return props.title
  if (!report.value?.target) return ''
  if (report.value.target_type === 'column') {
    return `${report.value.target.table_name}.${report.value.target.name}`
  }
  return report.value.target.name || ''
})

const riskBadgeClass = computed(() => {
  const level = report.value?.risk_level
  if (level === 'high') return 'bg-rose-100 text-rose-800 dark:bg-rose-950/60 dark:text-rose-300'
  if (level === 'medium') return 'bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300'
  return 'bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]'
})

const tabs = computed(() => {
  const s = report.value?.summary || {}
  return [
    { id: 'direct', label: 'Direct Programs', count: s.direct_programs || 0 },
    { id: 'callers', label: 'Upstream Callers', count: s.upstream_callers || 0 },
    { id: 'links', label: 'Connected Links', count: s.connected_links || 0 },
    { id: 'sql', label: 'SQL Tasks', count: s.sql_tasks || 0 }
  ]
})

const filteredDirectPrograms = computed(() => {
  const rows = report.value?.direct_programs || []
  const q = filterText.value.trim().toLowerCase()
  return rows.filter((p) => {
    if (writeOnly.value && !p.is_write) return false
    if (q) {
      const hay = `${p.program_id} ${p.name} ${p.folder_name} ${(p.roles || []).join(' ')}`.toLowerCase()
      if (!hay.includes(q)) return false
    }
    return true
  })
})

// Gene - Dec 26, 2026: Neutralize spreadsheet formula injection (=, +, -, @, tab, CR) in exported CSV cells
function csvCell(val) {
  let s = String(val ?? '')
  if (/^[=+\-@\t\r]/.test(s)) {
    s = `'${s}`
  }
  return /[",\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s
}

function triggerDownload(filename, content, mime) {
  const blob = new Blob([content], { type: mime })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  document.body.appendChild(a)
  a.click()
  a.remove()
  URL.revokeObjectURL(url)
}

function downloadCsv() {
  if (!report.value) return
  const lines = [['Category', 'ID', 'Name', 'AccessOrDirection', 'Detail', 'Folder'].map(csvCell).join(',')]
  for (const p of report.value.direct_programs || []) {
    lines.push(['direct_program', p.program_id, p.name, p.is_write ? 'WRITE' : 'READ', (p.roles || []).join(';'), p.folder_name].map(csvCell).join(','))
  }
  for (const c of report.value.upstream_callers || []) {
    lines.push(['upstream_caller', c.program_id, c.name, `hop_${c.depth}`, `calls #${c.calls_program_id} ${c.calls_program_name}`, c.folder_name].map(csvCell).join(','))
  }
  for (const l of report.value.connected_links || []) {
    lines.push(['link', l.id, `${l.from_table}.${l.from_column} -> ${l.to_table}.${l.to_column}`, l.direction, `${l.confidence} (${l.evidence_count})`, ''].map(csvCell).join(','))
  }
  for (const s of report.value.sql_tasks || []) {
    lines.push(['sql_task', s.program_id, s.program_name, 'SQL', `${s.task_path} ${s.task_name}`.trim(), ''].map(csvCell).join(','))
  }
  const safeName = (displayTitle.value || 'schema-target').replace(/[^a-zA-Z0-9._-]+/g, '_')
  triggerDownload(`impact-${safeName}.csv`, lines.join('\n'), 'text/csv;charset=utf-8')
}

function downloadJson() {
  if (!report.value) return
  const safeName = (displayTitle.value || 'schema-target').replace(/[^a-zA-Z0-9._-]+/g, '_')
  triggerDownload(`impact-${safeName}.json`, JSON.stringify(report.value, null, 2), 'application/json')
}

async function loadImpact() {
  if (!props.open || !props.tableId) return
  const reqId = ++loadSeq
  loading.value = true
  errorMsg.value = ''
  report.value = null
  activeTab.value = 'direct'
  writeOnly.value = false
  filterText.value = ''
  try {
    const url = props.columnId
      ? `/api/v1/schema-map/tables/${encodeURIComponent(props.tableId)}/columns/${encodeURIComponent(props.columnId)}/impact`
      : `/api/v1/schema-map/tables/${encodeURIComponent(props.tableId)}/impact`
    const res = await apiRequest(url)
    if (reqId !== loadSeq) return
    report.value = res
  } catch (err) {
    if (reqId !== loadSeq) return
    errorMsg.value = err?.message || 'Unable to load impact report.'
  } finally {
    if (reqId === loadSeq) {
      loading.value = false
    }
  }
}

watch(
  () => [props.open, props.tableId, props.columnId],
  ([isOpen]) => {
    if (isOpen) loadImpact()
  },
  { immediate: true }
)
</script>
