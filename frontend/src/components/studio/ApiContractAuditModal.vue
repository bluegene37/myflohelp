<!-- Gene - Dec 30, 2026: Modal displaying API Reference catalog health score, contract drift warnings, and active deprecated endpoint alerts -->
<template>
  <Teleport to="body">
    <div
      v-if="open"
      class="fixed inset-0 z-[72] flex items-center justify-center bg-black/55 p-3 sm:p-5 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
      aria-label="API Contract and Catalog Health Audit"
      @click.self="$emit('close')"
    >
      <div class="flex max-h-[90vh] w-full max-w-4xl flex-col overflow-hidden rounded-2xl border border-[#DCEAE2] bg-white shadow-2xl dark:border-[#1E332B] dark:bg-[#121F1A]">
        <div class="flex items-center justify-between gap-3 border-b border-[#E2EDE7] px-5 py-4 dark:border-[#1E332B]">
          <div class="flex items-center gap-2.5 min-w-0">
            <span class="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-[#ECF7F1] text-[#0A8F5C] dark:bg-[#173026] dark:text-[#72CA9B]">
              <ShieldCheck class="h-4 w-4" />
            </span>
            <div class="min-w-0">
              <h2 class="text-base font-extrabold text-[#10221B] dark:text-[#EDF5F0]">
                API Catalog &amp; Contract Health Audit
              </h2>
              <p class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
                Checks route parameter parity, missing mutation DTOs, duplicate routes, public surface area, and deprecated endpoints with active callers.
              </p>
            </div>
          </div>
          <div class="flex items-center gap-2 shrink-0">
            <button
              type="button"
              :disabled="loading"
              @click="$emit('refresh')"
              class="myflo-btn-secondary !px-2.5 !py-1.5 !text-xs disabled:opacity-60"
            >
              <RefreshCw class="h-3.5 w-3.5" :class="loading ? 'animate-spin' : ''" />
              Re-run
            </button>
            <button
              type="button"
              @click="$emit('close')"
              aria-label="Close audit modal"
              class="rounded-lg p-1.5 text-[#4B6359] hover:bg-[#ECF7F1] dark:text-[#98B3A7] dark:hover:bg-[#172821]"
            >
              <X class="h-4 w-4" />
            </button>
          </div>
        </div>

        <div v-if="loading && !audit" class="p-10 text-center text-xs text-[#4B6359] dark:text-[#98B3A7]">
          Auditing API catalog contracts and Where Used coverage...
        </div>

        <div v-else-if="audit" class="flex-1 overflow-y-auto p-5 space-y-4 text-xs">
          <!-- Gene - Dec 30, 2026: KPI Row -->
          <div class="grid gap-3 sm:grid-cols-4">
            <div class="rounded-xl border border-[#DCEAE2] bg-[#F8FCFA] p-3.5 dark:border-[#1E332B] dark:bg-[#0D1814]">
              <div class="text-[10px] font-bold uppercase tracking-wider text-[#4B6359] dark:text-[#98B3A7]">Health Score</div>
              <div
                class="mt-1 text-2xl font-extrabold tabular-nums"
                :class="audit.health_score >= 85 ? 'text-[#0A8F5C] dark:text-[#72CA9B]' : audit.health_score >= 65 ? 'text-amber-600 dark:text-amber-400' : 'text-rose-600 dark:text-rose-400'"
              >
                {{ audit.health_score }} / 100
              </div>
              <div class="text-[11px] text-[#5D7A6E] dark:text-[#84A396]">{{ audit.summary?.total_endpoints || 0 }} endpoints scanned</div>
            </div>

            <div class="rounded-xl border border-[#DCEAE2] bg-[#F8FCFA] p-3.5 dark:border-[#1E332B] dark:bg-[#0D1814]">
              <div class="text-[10px] font-bold uppercase tracking-wider text-[#4B6359] dark:text-[#98B3A7]">Verified Callers</div>
              <div class="mt-1 text-2xl font-extrabold tabular-nums text-[#10221B] dark:text-[#EDF5F0]">
                {{ audit.summary?.verified_usage_count || 0 }}
              </div>
              <div class="text-[11px] text-[#5D7A6E] dark:text-[#84A396]">Matched in codebases</div>
            </div>

            <div class="rounded-xl border border-[#DCEAE2] bg-[#F8FCFA] p-3.5 dark:border-[#1E332B] dark:bg-[#0D1814]">
              <div class="text-[10px] font-bold uppercase tracking-wider text-[#4B6359] dark:text-[#98B3A7]">Critical / Warnings</div>
              <div class="mt-1 text-2xl font-extrabold tabular-nums">
                <span class="text-rose-600 dark:text-rose-400">{{ audit.summary?.critical_count || 0 }}</span>
                <span class="mx-1 text-sm text-[#5D7A6E]">/</span>
                <span class="text-amber-600 dark:text-amber-400">{{ audit.summary?.warning_count || 0 }}</span>
              </div>
              <div class="text-[11px] text-[#5D7A6E] dark:text-[#84A396]">Contract or deprecation issues</div>
            </div>

            <div class="rounded-xl border border-[#DCEAE2] bg-[#F8FCFA] p-3.5 dark:border-[#1E332B] dark:bg-[#0D1814]">
              <div class="text-[10px] font-bold uppercase tracking-wider text-[#4B6359] dark:text-[#98B3A7]">Public Surface</div>
              <div class="mt-1 text-2xl font-extrabold tabular-nums text-indigo-600 dark:text-indigo-300">
                {{ audit.summary?.anonymous_count || 0 }}
              </div>
              <div class="text-[11px] text-[#5D7A6E] dark:text-[#84A396]">No [Authorize] attribute</div>
            </div>
          </div>

          <!-- Gene - Dec 30, 2026: Severity Filter Pills -->
          <div class="flex flex-wrap items-center gap-1.5">
            <button
              v-for="tab in severityTabs"
              :key="tab.id"
              type="button"
              @click="activeSeverity = tab.id"
              class="rounded-full border px-3 py-1 text-[11px] font-semibold transition"
              :class="activeSeverity === tab.id
                ? 'border-[#0A8F5C] bg-[#0A8F5C] text-white'
                : 'border-[#DCEAE2] bg-[#F6FAF8] text-[#4B6359] hover:border-[#0A8F5C] dark:border-[#1E332B] dark:bg-[#0B1411] dark:text-[#98B3A7]'"
            >
              {{ tab.label }} ({{ tab.count }})
            </button>
          </div>

          <!-- Gene - Dec 30, 2026: Findings List -->
          <div
            v-if="!filteredFindings.length"
            class="rounded-xl border border-[#C8E9D7] bg-[#ECF7F1]/70 p-6 text-center font-semibold text-[#077349] dark:border-[#1E332B] dark:bg-[#173026] dark:text-[#72CA9B]"
          >
            No findings in this severity tier.
          </div>

          <div v-else class="divide-y divide-[#E2EDE7] rounded-xl border border-[#E2EDE7] overflow-hidden dark:divide-[#1E332B] dark:border-[#1E332B]">
            <div
              v-for="(item, idx) in filteredFindings"
              :key="`${item.endpoint_id}-${item.kind}-${idx}`"
              class="flex flex-wrap items-start justify-between gap-3 bg-white p-3.5 hover:bg-[#F8FCFA] dark:bg-[#121F1A] dark:hover:bg-[#162720]"
            >
              <div class="min-w-0 flex-1 space-y-1">
                <div class="flex flex-wrap items-center gap-1.5">
                  <span :class="severityPill(item.severity)">{{ item.severity }}</span>
                  <span class="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] font-bold text-slate-700 dark:bg-slate-800 dark:text-slate-200">
                    {{ item.http_method }}
                  </span>
                  <code class="font-mono text-xs font-bold text-[#10221B] break-all dark:text-[#EDF5F0]">
                    {{ item.route }}
                  </code>
                </div>
                <p class="text-[#233E33] dark:text-[#CDE3D7]">{{ item.message }}</p>
              </div>
              <button
                type="button"
                @click="$emit('select-endpoint', item.endpoint_id)"
                class="shrink-0 myflo-btn-secondary !px-2.5 !py-1 !text-[11px]"
              >
                Inspect &rarr;
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
// Gene - Dec 30, 2026: Filterable API contract audit modal component
import { computed, ref } from 'vue'
import { RefreshCw, ShieldCheck, X } from 'lucide-vue-next'

const props = defineProps({
  open: { type: Boolean, default: false },
  audit: { type: Object, default: null },
  loading: { type: Boolean, default: false }
})

defineEmits(['close', 'refresh', 'select-endpoint'])

const activeSeverity = ref('all')

const findings = computed(() => props.audit?.findings || [])

const severityTabs = computed(() => {
  const all = findings.value
  return [
    { id: 'all', label: 'All Findings', count: all.length },
    { id: 'critical', label: 'Critical', count: all.filter((f) => f.severity === 'critical').length },
    { id: 'warning', label: 'Warnings', count: all.filter((f) => f.severity === 'warning').length },
    { id: 'info', label: 'Public / Info', count: all.filter((f) => f.severity === 'info').length }
  ]
})

const filteredFindings = computed(() => {
  if (activeSeverity.value === 'all') return findings.value
  return findings.value.filter((f) => f.severity === activeSeverity.value)
})

function severityPill(sev) {
  const base = 'rounded-full px-2 py-0.5 text-[10px] font-extrabold uppercase tracking-wider'
  if (sev === 'critical') return `${base} bg-rose-600 text-white`
  if (sev === 'warning') return `${base} bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300`
  return `${base} bg-sky-100 text-sky-800 dark:bg-sky-950/60 dark:text-sky-300`
}
</script>
