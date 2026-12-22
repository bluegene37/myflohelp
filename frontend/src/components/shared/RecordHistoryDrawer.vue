<!-- Gene - Dec 22, 2026: Reusable slide-over drawer showing per-record audit trail with field-level Before/After diffs -->
<template>
  <Teleport to="body">
    <div
      v-if="open"
      class="fixed inset-0 z-50 flex justify-end bg-black/40 backdrop-blur-[1px]"
      role="dialog"
      aria-modal="true"
      :aria-label="`Record history for ${title || entityType}`"
      @click.self="$emit('close')"
    >
      <div class="flex h-full w-full max-w-2xl flex-col bg-white shadow-2xl dark:bg-[#0F1C17]">
        <!-- Header -->
        <div class="flex items-start justify-between gap-3 border-b border-[#E2EDE7] px-5 py-4 dark:border-[#1E332B]">
          <div class="min-w-0">
            <div class="flex flex-wrap items-center gap-2">
              <History class="h-4 w-4 shrink-0 text-[#0A8F5C]" />
              <h2 class="text-base font-extrabold text-[#10221B] dark:text-[#EDF5F0]">Record History</h2>
              <span class="rounded-full bg-[#ECF7F1] px-2 py-0.5 font-mono text-[10px] font-bold uppercase text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]">
                {{ entityBadge }}
              </span>
              <span
                v-if="!loading && !error"
                class="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-700 dark:bg-slate-800 dark:text-slate-200"
              >
                {{ total }} event{{ total === 1 ? '' : 's' }}
              </span>
            </div>
            <p v-if="title || subtitle" class="mt-1 truncate text-xs text-[#4B6359] dark:text-[#98B3A7]">
              <span v-if="title" class="font-semibold text-[#10221B] dark:text-[#EDF5F0]">{{ title }}</span>
              <span v-if="title && subtitle"> &middot; </span>
              <span v-if="subtitle">{{ subtitle }}</span>
            </p>
          </div>
          <div class="flex shrink-0 items-center gap-1.5">
            <button
              type="button"
              @click="loadHistory(false)"
              :disabled="loading"
              class="myflo-btn-secondary !px-2.5 !py-1.5 !text-xs"
              title="Refresh history"
              aria-label="Refresh history"
            >
              <RefreshCw class="h-3.5 w-3.5" :class="loading ? 'animate-spin' : ''" />
            </button>
            <button
              type="button"
              @click="$emit('close')"
              class="myflo-btn-secondary !px-2.5 !py-1.5 !text-xs"
              title="Close history drawer"
              aria-label="Close history drawer"
            >
              <X class="h-3.5 w-3.5" />
            </button>
          </div>
        </div>

        <!-- Body -->
        <div class="flex-1 overflow-y-auto px-5 py-4 space-y-3">
          <div v-if="loading && items.length === 0" class="py-16 text-center text-xs text-[#4B6359] dark:text-[#98B3A7]">
            Loading record history...
          </div>

          <div
            v-else-if="error"
            class="rounded-xl border border-red-200 bg-red-50 p-4 text-xs text-red-700 dark:border-red-900 dark:bg-red-950/40 dark:text-red-300"
          >
            {{ error }}
          </div>

          <div
            v-else-if="items.length === 0"
            class="rounded-2xl border border-dashed border-[#CFE2D7] bg-[#F6FAF8] p-10 text-center text-xs text-[#4B6359] dark:border-[#1E332B] dark:bg-[#0B1411] dark:text-[#98B3A7]"
          >
            No recorded history for this item yet. Future changes will appear here.
          </div>

          <div v-else class="space-y-3">
            <article
              v-for="item in items"
              :key="item.id"
              class="rounded-2xl border border-[#E2EDE7] bg-[#FCFDFC] p-4 text-xs space-y-2.5 dark:border-[#1E332B] dark:bg-[#121F1A]"
            >
              <div class="flex flex-wrap items-start justify-between gap-2">
                <div class="min-w-0 space-y-0.5">
                  <div class="flex flex-wrap items-center gap-2">
                    <span class="rounded-md px-2 py-0.5 font-mono text-[10px] font-bold" :class="actionBadgeClass(item)">
                      {{ item.action }}
                    </span>
                    <span
                      v-if="item.status === 'failed'"
                      class="rounded-full bg-red-100 px-2 py-0.5 text-[10px] font-bold uppercase text-red-700 dark:bg-red-950/60 dark:text-red-300"
                    >
                      failed
                    </span>
                    <span class="font-semibold text-[#10221B] dark:text-[#EDF5F0]">
                      {{ item.actor_name || item.actor_email || 'System' }}
                    </span>
                    <span
                      v-if="item.actor_role"
                      class="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-slate-600 dark:bg-slate-800 dark:text-slate-300"
                    >
                      {{ item.actor_role }}
                    </span>
                  </div>
                  <div v-if="item.actor_email && item.actor_name" class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
                    {{ item.actor_email }}
                  </div>
                </div>
                <div class="shrink-0 text-right font-mono text-[11px] text-[#4B6359] dark:text-[#98B3A7]" :title="item.created_at">
                  <div>{{ formatRelativeTime(item.created_at) }}</div>
                  <div class="text-[10px] opacity-80">{{ formatLocalTime(item.created_at) }}</div>
                </div>
              </div>

              <p class="text-xs text-[#10221B] dark:text-[#EDF5F0]">{{ item.summary }}</p>

              <!-- Visual Field Diff Table -->
              <div
                v-if="getChanges(item).length > 0"
                class="overflow-x-auto rounded-xl border border-[#DCEAE2] bg-white dark:border-[#1E332B] dark:bg-[#0B1411]"
              >
                <table class="w-full text-left text-[11px]">
                  <thead class="border-b border-[#E2EDE7] bg-[#F6FAF8] text-[10px] uppercase tracking-wider text-[#4B6359] dark:border-[#1E332B] dark:bg-[#0F1C17] dark:text-[#98B3A7]">
                    <tr>
                      <th class="px-3 py-1.5 w-32">Field</th>
                      <th class="px-3 py-1.5">Before</th>
                      <th class="px-3 py-1.5">After</th>
                    </tr>
                  </thead>
                  <tbody class="divide-y divide-[#E2EDE7] dark:divide-[#1E332B]">
                    <tr v-for="(chg, idx) in getChanges(item)" :key="`${item.id}-${chg.field}-${idx}`">
                      <td class="px-3 py-2 align-top font-semibold text-[#10221B] dark:text-[#EDF5F0]">
                        {{ chg.label || chg.field }}
                      </td>
                      <td class="px-3 py-2 align-top">
                        <span
                          v-if="chg.from !== undefined && chg.from !== null && String(chg.from) !== ''"
                          class="inline-block max-w-full break-words rounded bg-red-50 px-1.5 py-0.5 font-mono text-[11px] text-red-800 dark:bg-red-950/50 dark:text-red-200"
                        >
                          {{ chg.from }}
                        </span>
                        <span v-else class="italic text-[#7A9188]">(empty)</span>
                      </td>
                      <td class="px-3 py-2 align-top">
                        <span
                          v-if="chg.to !== undefined && chg.to !== null && String(chg.to) !== ''"
                          class="inline-block max-w-full break-words rounded bg-[#ECF7F1] px-1.5 py-0.5 font-mono text-[11px] text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]"
                        >
                          {{ chg.to }}
                        </span>
                        <span v-else class="italic text-[#7A9188]">(empty)</span>
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>

              <!-- Collapsible Raw Details -->
              <details class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
                <summary class="cursor-pointer select-none font-semibold hover:text-[#0A8F5C]">Raw details</summary>
                <div class="mt-2 space-y-1.5">
                  <div v-if="item.ip_address || item.user_agent" class="flex flex-wrap gap-3 font-mono text-[10px]">
                    <span v-if="item.ip_address">IP: {{ item.ip_address }}</span>
                    <span v-if="item.user_agent" class="truncate max-w-md">UA: {{ item.user_agent }}</span>
                  </div>
                  <pre class="overflow-x-auto rounded-lg border border-[#DCEAE2] bg-white p-2.5 font-mono text-[10px] text-[#10221B] dark:border-[#1E332B] dark:bg-[#0B1411] dark:text-[#EDF5F0]">{{ JSON.stringify(item.details || {}, null, 2) }}</pre>
                </div>
              </details>
            </article>

            <div v-if="hasMore" class="flex justify-center pt-1">
              <button
                type="button"
                @click="loadHistory(true)"
                :disabled="loadingMore"
                class="myflo-btn-secondary !text-xs"
              >
                {{ loadingMore ? 'Loading...' : 'Load older entries' }}
              </button>
            </div>
          </div>
        </div>

        <!-- Footer -->
        <div class="flex flex-wrap items-center justify-between gap-2 border-t border-[#E2EDE7] bg-[#F6FAF8] px-5 py-3 text-xs dark:border-[#1E332B] dark:bg-[#0B1411]">
          <RouterLink
            v-if="canViewGlobalAudit"
            :to="globalAuditRoute"
            @click="$emit('close')"
            class="inline-flex items-center gap-1.5 font-semibold text-[#0A8F5C] hover:underline"
          >
            Open in Global Audit Trail
            <ArrowRight class="h-3.5 w-3.5" />
          </RouterLink>
          <span v-else class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
            Showing audit entries permitted for your role.
          </span>
          <button type="button" @click="$emit('close')" class="myflo-btn-secondary !py-1.5 !text-xs">
            Close
          </button>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
// Gene - Dec 22, 2026: Load per-record history with keyset pagination and stale-request protection
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { ArrowRight, History, RefreshCw, X } from 'lucide-vue-next'
import { apiRequest } from '@/services/api'

const props = defineProps({
  open: { type: Boolean, default: false },
  entityType: { type: String, default: '' },
  entityId: { type: [String, Number], default: '' },
  title: { type: String, default: '' },
  subtitle: { type: String, default: '' }
})

const emit = defineEmits(['close'])

const items = ref([])
const total = ref(0)
const hasMore = ref(false)
const nextCursor = ref(null)
const canViewGlobalAudit = ref(false)
const loading = ref(false)
const loadingMore = ref(false)
const error = ref('')
let requestSeq = 0

const entityBadge = computed(() => {
  if (!props.entityType) return ''
  if (props.entityType === 'settings' && String(props.entityId) === '_all') return 'settings'
  return props.entityId !== '' && props.entityId !== null && props.entityId !== undefined
    ? `${props.entityType} #${props.entityId}`
    : props.entityType
})

const globalAuditRoute = computed(() => {
  const query =
    props.entityType === 'settings' && String(props.entityId) === '_all'
      ? { entity_type: 'settings' }
      : { entity_type: props.entityType, entity_id: String(props.entityId) }
  return { path: '/studio/audit-logs', query }
})

function getChanges(item) {
  if (Array.isArray(item.changes)) return item.changes
  if (Array.isArray(item.details?.changes)) return item.details.changes
  return []
}

function actionBadgeClass(item) {
  const act = String(item.action || '')
  if (item.status === 'failed' || act.includes('delete')) {
    return 'bg-red-100 text-red-700 dark:bg-red-950/60 dark:text-red-300'
  }
  if (act.includes('create') || act.includes('publish') || act.includes('upload')) {
    return 'bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]'
  }
  if (act.includes('update') || act.includes('status') || act.includes('rollback')) {
    return 'bg-blue-100 text-blue-800 dark:bg-blue-950/60 dark:text-blue-200'
  }
  return 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-200'
}

function formatLocalTime(isoStr) {
  if (!isoStr) return '-'
  const d = new Date(isoStr)
  if (Number.isNaN(d.getTime())) return isoStr
  return d.toLocaleString()
}

function formatRelativeTime(isoStr) {
  if (!isoStr) return '-'
  const d = new Date(isoStr)
  if (Number.isNaN(d.getTime())) return isoStr
  const diffSec = Math.round((Date.now() - d.getTime()) / 1000)
  if (diffSec < 60) return 'just now'
  if (diffSec < 3600) return `${Math.floor(diffSec / 60)}m ago`
  if (diffSec < 86400) return `${Math.floor(diffSec / 3600)}h ago`
  if (diffSec < 86400 * 14) return `${Math.floor(diffSec / 86400)}d ago`
  return d.toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' })
}

async function loadHistory(append = false) {
  if (!props.open || !props.entityType || props.entityId === '' || props.entityId === null || props.entityId === undefined) {
    return
  }
  const seq = ++requestSeq
  error.value = ''
  if (append) loadingMore.value = true
  else loading.value = true

  try {
    const base = `/api/v1/audit-logs/record/${encodeURIComponent(props.entityType)}/${encodeURIComponent(String(props.entityId))}`
    const params = new URLSearchParams({ limit: '30' })
    if (append && nextCursor.value) params.set('before_id', String(nextCursor.value))
    const res = await apiRequest(`${base}?${params.toString()}`)
    if (seq !== requestSeq) return
    items.value = append ? [...items.value, ...(res.items || [])] : (res.items || [])
    total.value = Number(res.total ?? items.value.length)
    hasMore.value = Boolean(res.has_more)
    nextCursor.value = res.next_cursor ?? null
    canViewGlobalAudit.value = Boolean(res.can_view_global_audit)
  } catch (err) {
    if (seq !== requestSeq) return
    if (!append) items.value = []
    error.value = err.message || 'Failed to load record history.'
  } finally {
    if (seq === requestSeq) {
      loading.value = false
      loadingMore.value = false
    }
  }
}

function handleKeydown(e) {
  if (e.key === 'Escape' && props.open) {
    emit('close')
  }
}

watch(
  () => [props.open, props.entityType, props.entityId],
  ([isOpen]) => {
    if (isOpen) {
      items.value = []
      total.value = 0
      hasMore.value = false
      nextCursor.value = null
      loadHistory(false)
    }
  },
  { immediate: true }
)

onMounted(() => window.addEventListener('keydown', handleKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', handleKeydown))
</script>
