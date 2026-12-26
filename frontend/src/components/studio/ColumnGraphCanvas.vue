<!-- Gene - Dec 22, 2026: Interactive SVG ego-network map for a column showing connected table columns and programs -->
<template>
  <div class="space-y-3">
    <!-- Controls Toolbar -->
    <div class="flex flex-wrap items-center justify-between gap-2 text-xs">
      <div class="flex flex-wrap items-center gap-1.5">
        <span class="mr-0.5 font-semibold text-[#4B6359] dark:text-[#98B3A7]">Show:</span>
        <button
          v-for="opt in [
            { value: 'all', label: 'All' },
            { value: 'tables', label: 'Tables Only' },
            { value: 'programs', label: 'Programs Only' }
          ]"
          :key="opt.value"
          type="button"
          @click="$emit('update:scope', opt.value)"
          class="rounded-lg px-2.5 py-1 font-semibold transition"
          :class="scope === opt.value
            ? 'bg-[#0A8F5C] text-white'
            : 'border border-[#DCEAE2] bg-white text-[#4B6359] hover:text-[#0A8F5C] dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#98B3A7]'"
        >
          {{ opt.label }}
        </button>

        <template v-if="scope !== 'programs'">
          <span class="ml-2 mr-0.5 font-semibold text-[#4B6359] dark:text-[#98B3A7]">Links:</span>
          <button
            v-for="opt in [
              { value: 'low', label: 'All' },
              { value: 'medium', label: 'Med+' },
              { value: 'high', label: 'High/FK' }
            ]"
            :key="`conf-${opt.value}`"
            type="button"
            @click="$emit('update:minConfidence', opt.value)"
            class="rounded-lg px-2 py-1 text-[11px] font-semibold transition"
            :class="minConfidence === opt.value
              ? 'bg-[#077349] text-white'
              : 'border border-[#DCEAE2] bg-white text-[#4B6359] hover:text-[#0A8F5C] dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#98B3A7]'"
          >
            {{ opt.label }}
          </button>
        </template>

        <template v-if="scope !== 'tables'">
          <span class="ml-2 mr-0.5 font-semibold text-[#4B6359] dark:text-[#98B3A7]">Programs:</span>
          <button
            v-for="opt in [
              { value: 'all', label: 'All Progs' },
              { value: 'active', label: 'Active' },
              { value: 'write', label: 'Writes' }
            ]"
            :key="`pf-${opt.value}`"
            type="button"
            @click="$emit('update:programFilter', opt.value)"
            class="rounded-lg px-2 py-1 text-[11px] font-semibold transition"
            :class="programFilter === opt.value
              ? 'bg-[#7C3AED] text-white'
              : 'border border-[#DCEAE2] bg-white text-[#4B6359] hover:text-[#7C3AED] dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#98B3A7]'"
          >
            {{ opt.label }}
          </button>
          <!-- Gene - Dec 22, 2026: Toggle upstream calling programs (Called By) lane -->
          <button
            v-if="(graph?.totals?.caller_programs || 0) > 0"
            type="button"
            @click="$emit('update:showCallers', !showCallers)"
            class="rounded-lg px-2 py-1 text-[11px] font-semibold transition"
            :class="showCallers
              ? 'bg-[#4F46E5] text-white'
              : 'border border-[#DCEAE2] bg-white text-[#4B6359] hover:text-[#4F46E5] dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#98B3A7]'"
          >
            Callers ({{ graph.totals.caller_programs }})
          </button>
        </template>
      </div>

      <div class="flex flex-wrap items-center gap-2">
        <div class="flex flex-wrap items-center gap-2.5 text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
          <span class="inline-flex items-center gap-1"><span class="h-2 w-3.5 rounded bg-[#2563EB]"></span>Incoming Col</span>
          <span class="inline-flex items-center gap-1"><span class="h-2 w-3.5 rounded bg-[#0A8F5C]"></span>Outgoing Col</span>
          <span class="inline-flex items-center gap-1"><span class="h-2 w-3.5 rounded bg-[#7C3AED]"></span>Read Prog</span>
          <span class="inline-flex items-center gap-1"><span class="h-2 w-3.5 rounded bg-[#D97706]"></span>Write Prog</span>
          <span v-if="quickJump.callers.length" class="inline-flex items-center gap-1"><span class="h-2 w-3.5 rounded bg-[#4F46E5]"></span>Caller Prog</span>
        </div>
        <button type="button" @click="zoom = Math.max(0.6, +(zoom - 0.15).toFixed(2))" class="rounded-lg border border-[#DCEAE2] bg-white px-2 py-1 hover:bg-[#ECF7F1] dark:border-[#1E332B] dark:bg-[#121F1A]" title="Zoom out">
          -
        </button>
        <span class="w-10 text-center font-mono text-[11px] text-[#4B6359] dark:text-[#98B3A7]">{{ Math.round(zoom * 100) }}%</span>
        <button type="button" @click="zoom = Math.min(1.6, +(zoom + 0.15).toFixed(2))" class="rounded-lg border border-[#DCEAE2] bg-white px-2 py-1 hover:bg-[#ECF7F1] dark:border-[#1E332B] dark:bg-[#121F1A]" title="Zoom in">
          +
        </button>
        <button type="button" @click="zoom = 1; selectedEdgeId = null" class="rounded-lg border border-[#DCEAE2] bg-white px-2.5 py-1 font-semibold hover:bg-[#ECF7F1] dark:border-[#1E332B] dark:bg-[#121F1A]">
          Reset
        </button>
        <button
          v-if="graph?.mermaid"
          type="button"
          @click="copyMermaid"
          class="myflo-btn-secondary !py-1 !px-2.5 !text-[11px]"
        >
          {{ copied ? 'Copied!' : 'Copy Mermaid' }}
        </button>
      </div>
    </div>

    <!-- SVG Canvas -->
    <div
      class="relative overflow-auto rounded-xl border border-[#DCEAE2] bg-[#F8FCFA] dark:border-[#1E332B] dark:bg-[#0D1714]"
      :style="expanded ? 'min-height: 460px; max-height: 680px;' : 'min-height: 360px; max-height: 540px;'"
    >
      <div v-if="loading" class="flex h-80 items-center justify-center text-xs text-[#4B6359] dark:text-[#98B3A7]">
        Building column connection map...
      </div>
      <div v-else-if="!graph || !graph.edges || !graph.edges.length" class="flex h-80 flex-col items-center justify-center gap-2 px-4 text-center text-xs text-[#4B6359] dark:text-[#98B3A7]">
        <!-- Gene - Dec 22, 2026: Context-aware empty states for pre-rescan scans, unused columns, and filtered views -->
        <template v-if="!hasFullColumnScan">
          <p class="font-semibold text-[#10221B] dark:text-[#EDF5F0]">No connections or SQL references found in this older scan.</p>
          <p class="max-w-md">Rescan the uniPaaS XML source to index every program that reads, selects, displays on a form, updates, passes, or queries this column—even without table links.</p>
          <button
            v-if="canScan"
            type="button"
            :disabled="scanning"
            @click="$emit('trigger-scan')"
            class="myflo-btn-primary mt-1 !py-1.5 !px-3 !text-xs disabled:opacity-60"
          >
            {{ scanning ? 'Scanning...' : 'Scan Now' }}
          </button>
        </template>
        <template v-else-if="totalConnections === 0">
          <p class="font-semibold text-[#10221B] dark:text-[#EDF5F0]">No active programs or table links reference this column.</p>
          <p>This column may be unused, deprecated, or only referenced inside skipped NU/BU/Backup programs.</p>
        </template>
        <template v-else>
          <p class="font-semibold text-[#10221B] dark:text-[#EDF5F0]">No matching connections for this filter.</p>
          <p>Try switching to "All" or lowering the confidence / program filter.</p>
          <button
            type="button"
            @click="$emit('update:scope', 'all'); $emit('update:minConfidence', 'low'); $emit('update:programFilter', 'all')"
            class="myflo-btn-secondary mt-1 !py-1 !px-2.5 !text-[11px]"
          >
            Reset Filters
          </button>
        </template>
      </div>
      <svg
        v-else
        :width="Math.round(canvasW * zoom)"
        :height="Math.round(canvasH * zoom)"
        :viewBox="`0 0 ${canvasW} ${canvasH}`"
        class="mx-auto block select-none"
      >
        <defs>
          <marker :id="`${markerPrefix}-arrow-in`" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto">
            <polygon points="0 0, 8 3, 0 6" fill="#2563EB" />
          </marker>
          <marker :id="`${markerPrefix}-arrow-out`" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto">
            <polygon points="0 0, 8 3, 0 6" fill="#0A8F5C" />
          </marker>
          <marker :id="`${markerPrefix}-arrow-read`" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto">
            <polygon points="0 0, 8 3, 0 6" fill="#7C3AED" />
          </marker>
          <marker :id="`${markerPrefix}-arrow-write`" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto">
            <polygon points="0 0, 8 3, 0 6" fill="#D97706" />
          </marker>
          <marker :id="`${markerPrefix}-arrow-caller`" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto">
            <polygon points="0 0, 8 3, 0 6" fill="#4F46E5" />
          </marker>
        </defs>

        <!-- Group Labels -->
        <text
          v-for="lbl in groupLabels"
          :key="lbl.id"
          :x="lbl.x"
          :y="lbl.y"
          text-anchor="middle"
          font-size="10"
          font-weight="700"
          letter-spacing="0.06em"
          :fill="lbl.color"
        >
          {{ lbl.text }}
        </text>

        <!-- Edges -->
        <g>
          <g
            v-for="edge in laidOutEdges"
            :key="edge.id"
            class="cursor-pointer"
            @mouseenter="hoveredEdgeId = edge.id"
            @mouseleave="hoveredEdgeId = null"
            @click="selectedEdgeId = selectedEdgeId === edge.id ? null : edge.id"
          >
            <path :d="edge.path" fill="none" stroke="transparent" stroke-width="14" />
            <path
              :d="edge.path"
              fill="none"
              :stroke="edgeColor(edge)"
              :stroke-width="isEdgeActive(edge) ? 3 : 1.75"
              :stroke-dasharray="(edge.kind === 'table_link' && edge.confidence === 'low') ? '5 4' : (edge.kind === 'program_call' ? '4 3' : 'none')"
              :opacity="activeEdgeId && !isEdgeActive(edge) ? 0.25 : 0.9"
              :marker-end="`url(#${markerPrefix}-arrow-${edgeMarkerKey(edge)})`"
            />
            <g v-if="isEdgeActive(edge) || laidOutEdges.length <= 16">
              <rect
                :x="edge.labelX - edge.labelW / 2"
                :y="edge.labelY - 9"
                :width="edge.labelW"
                height="18"
                rx="6"
                :fill="isDark ? '#121F1A' : '#FFFFFF'"
                :stroke="edgeColor(edge)"
                stroke-width="1"
              />
              <text
                :x="edge.labelX"
                :y="edge.labelY + 3.5"
                text-anchor="middle"
                font-size="9.5"
                font-family="ui-monospace, SFMono-Regular, Menlo, monospace"
                :fill="isDark ? '#EDF5F0' : '#10221B'"
              >
                {{ edge.label }}
              </text>
            </g>
          </g>
        </g>

        <!-- Nodes -->
        <g>
          <g
            v-for="node in laidOutNodes"
            :key="node.key"
            class="cursor-pointer"
            @click="onNodeClick(node)"
          >
            <rect
              :x="node.x"
              :y="node.y"
              :width="node.w"
              :height="node.h"
              rx="10"
              :fill="node.role === 'center' ? '#0A8F5C' : (isDark ? '#121F1A' : '#FFFFFF')"
              :stroke="nodeStroke(node)"
              :stroke-width="node.role === 'center' ? 2.5 : 1.6"
            />
            <rect
              v-if="node.role !== 'center'"
              :x="node.x + node.w - 50"
              :y="node.y + 6"
              width="44"
              height="14"
              rx="4"
              :fill="nodeBadgeBg(node)"
            />
            <text
              v-if="node.role !== 'center'"
              :x="node.x + node.w - 28"
              :y="node.y + 16"
              text-anchor="middle"
              font-size="8"
              font-weight="700"
              :fill="nodeStroke(node)"
            >
              {{ nodeBadgeText(node) }}
            </text>
            <text
              :x="node.role === 'center' ? node.x + node.w / 2 : node.x + 12"
              :y="node.y + 22"
              :text-anchor="node.role === 'center' ? 'middle' : 'start'"
              font-size="11.5"
              font-weight="700"
              font-family="ui-monospace, SFMono-Regular, Menlo, monospace"
              :fill="node.role === 'center' ? '#FFFFFF' : (isDark ? '#EDF5F0' : '#10221B')"
            >
              {{ truncate(node.role === 'center' ? node.column_name : (node.kind === 'column' ? node.column_name : node.name), node.role === 'center' ? 24 : 18) }}
            </text>
            <text
              :x="node.role === 'center' ? node.x + node.w / 2 : node.x + 12"
              :y="node.y + 40"
              :text-anchor="node.role === 'center' ? 'middle' : 'start'"
              font-size="10"
              :fill="node.role === 'center' ? '#D4EFE0' : (isDark ? '#98B3A7' : '#4B6359')"
            >
              {{ truncate(node.meta, 27) }}
            </text>
          </g>
        </g>
      </svg>
    </div>

    <!-- Selected Edge Inspector Bar -->
    <div
      v-if="selectedEdge"
      class="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#C8E9D7] bg-[#ECF7F1] px-4 py-2.5 text-xs dark:border-[#1E332B] dark:bg-[#122920]"
    >
      <div v-if="selectedEdge.kind === 'table_link'" class="min-w-0 space-y-0.5">
        <div class="font-mono font-bold text-[#055C3A] dark:text-[#72CA9B]">
          {{ selectedEdge.from_table }}.{{ selectedEdge.from_column }}
          &rarr;
          {{ selectedEdge.to_table }}.{{ selectedEdge.to_column }}
        </div>
        <div class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
          Origin: {{ originLabel(selectedEdge.link_origin) }}
          &bull; Confidence: {{ selectedEdge.confidence }}
          &bull; Via: {{ (selectedEdge.via_kinds || []).join(', ') || 'SQL FK' }}
          &bull; {{ selectedEdge.program_count }} program{{ selectedEdge.program_count === 1 ? '' : 's' }}
          <span v-if="selectedEdge.fk_name"> &bull; FK: {{ selectedEdge.fk_name }}</span>
        </div>
      </div>
      <div v-else-if="selectedEdge.kind === 'program_call'" class="min-w-0 space-y-0.5">
        <div class="font-bold text-indigo-700 dark:text-indigo-300">
          {{ selectedEdge.caller_name }}
          &rarr;
          {{ selectedEdge.program_name }}
        </div>
        <div class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
          Caller: <span class="font-mono">{{ selectedEdge.caller_file }}</span>
          &bull; Via: {{ (selectedEdge.call_kinds || []).join(', ') || 'call_prog' }}
        </div>
      </div>
      <div v-else class="min-w-0 space-y-0.5">
        <div class="font-bold text-[#055C3A] dark:text-[#72CA9B]">
          {{ selectedEdge.program_name }}
          <span class="font-mono text-[11px] font-normal text-[#4B6359] dark:text-[#98B3A7]">({{ selectedEdge.program_file }})</span>
        </div>
        <div class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
          Access: {{ selectedEdge.has_write ? 'WRITE' : 'READ' }}
          &bull; Roles: {{ (selectedEdge.usage_kinds || []).join(', ') || 'used' }}
          &bull; {{ selectedEdge.task_count }} task{{ selectedEdge.task_count === 1 ? '' : 's' }}
          <span v-if="selectedEdge.sample_tasks?.length" class="block truncate max-w-2xl">
            Subtasks: {{ selectedEdge.sample_tasks.slice(0, 3).join(' | ') }}
          </span>
        </div>
      </div>

      <div v-if="selectedEdge.kind === 'table_link'" class="flex shrink-0 items-center gap-2">
        <button
          type="button"
          @click="$emit('inspect-link', { ...selectedEdge, id: selectedEdge.link_id })"
          class="myflo-btn-primary !py-1 !px-2.5 !text-[11px]"
        >
          View Link Programs
        </button>
        <button
          v-if="peerForEdge(selectedEdge)"
          type="button"
          @click="$emit('select-column', peerForEdge(selectedEdge))"
          class="myflo-btn-secondary !py-1 !px-2.5 !text-[11px]"
        >
          Focus Target Column
        </button>
      </div>
      <div v-else-if="selectedEdge.kind === 'program_call'" class="flex shrink-0 items-center gap-2">
        <button
          type="button"
          @click="$emit('select-program', selectedEdge.caller_id)"
          class="myflo-btn-primary !py-1 !px-2.5 !text-[11px]"
        >
          Open Caller
        </button>
        <button
          type="button"
          @click="$emit('select-program', selectedEdge.program_id)"
          class="myflo-btn-secondary !py-1 !px-2.5 !text-[11px]"
        >
          Open Target
        </button>
      </div>
      <div v-else class="flex shrink-0 items-center gap-2">
        <button
          type="button"
          @click="$emit('select-program', selectedEdge.program_id)"
          class="myflo-btn-primary !py-1 !px-2.5 !text-[11px]"
        >
          Open Program
        </button>
        <button
          type="button"
          @click="$emit('open-program-sql', selectedEdge.program_id)"
          class="myflo-btn-secondary !py-1 !px-2.5 !text-[11px]"
        >
          View SQL
        </button>
      </div>
    </div>

    <!-- Truncation notice -->
    <div
      v-if="graph?.totals && (graph.totals.incoming_links + graph.totals.outgoing_links > shownLinksCount || graph.totals.programs > shownProgramsCount)"
      class="flex flex-wrap items-center gap-2 text-[11px] text-[#4B6359] dark:text-[#98B3A7]"
    >
      <span>
        Showing {{ shownLinksCount }} of {{ graph.totals.incoming_links + graph.totals.outgoing_links }} table column links and {{ shownProgramsCount }} of {{ graph.totals.programs }} programs.
      </span>
      <button
        v-if="graph.totals.programs > shownProgramsCount"
        type="button"
        @click="$emit('open-all-programs')"
        class="font-semibold text-[#0A8F5C] hover:underline"
      >
        View All {{ graph.totals.programs }} Programs
      </button>
    </div>

    <!-- Quick-Jump Pills Strip -->
    <div v-if="quickJump.incoming.length || quickJump.outgoing.length || quickJump.programs.length || quickJump.callers.length" class="flex flex-wrap items-center gap-1.5 pt-1 text-[11px]">
      <template v-if="quickJump.incoming.length">
        <span class="mr-0.5 font-semibold text-blue-700 dark:text-blue-300">Incoming:</span>
        <button
          v-for="n in quickJump.incoming"
          :key="`cj-in-${n.key}`"
          type="button"
          @click="$emit('select-column', { tableId: n.table_id, columnId: n.column_id })"
          class="rounded-full border border-blue-200 bg-blue-50 px-2.5 py-0.5 font-mono text-[10px] font-semibold text-blue-700 transition hover:bg-blue-100 dark:border-blue-900/60 dark:bg-blue-950/40 dark:text-blue-300"
        >
          &larr; {{ n.name }}
        </button>
      </template>
      <template v-if="quickJump.outgoing.length">
        <span class="ml-1.5 mr-0.5 font-semibold text-[#077349] dark:text-[#72CA9B]">Outgoing:</span>
        <button
          v-for="n in quickJump.outgoing"
          :key="`cj-out-${n.key}`"
          type="button"
          @click="$emit('select-column', { tableId: n.table_id, columnId: n.column_id })"
          class="rounded-full border border-[#C8E9D7] bg-[#ECF7F1] px-2.5 py-0.5 font-mono text-[10px] font-semibold text-[#077349] transition hover:bg-[#D4EFE0] dark:border-[#1E332B] dark:bg-[#173026] dark:text-[#72CA9B]"
        >
          &rarr; {{ n.name }}
        </button>
      </template>
      <template v-if="quickJump.programs.length">
        <span class="ml-1.5 mr-0.5 font-semibold text-purple-700 dark:text-purple-300">Programs:</span>
        <button
          v-for="n in quickJump.programs"
          :key="`cj-p-${n.key}`"
          type="button"
          @click="$emit('select-program', n.id)"
          class="rounded-full border px-2.5 py-0.5 text-[10px] font-semibold transition"
          :class="n.has_write
            ? 'border-amber-300 bg-amber-50 text-amber-800 hover:bg-amber-100 dark:border-amber-900 dark:bg-amber-950/40 dark:text-amber-300'
            : 'border-purple-200 bg-purple-50 text-purple-700 hover:bg-purple-100 dark:border-purple-900/60 dark:bg-purple-950/40 dark:text-purple-300'"
        >
          {{ n.name }}
        </button>
      </template>
      <template v-if="quickJump.callers.length">
        <span class="ml-1.5 mr-0.5 font-semibold text-indigo-700 dark:text-indigo-300">Called By:</span>
        <button
          v-for="n in quickJump.callers"
          :key="`cj-c-${n.key}`"
          type="button"
          @click="$emit('select-program', n.id)"
          class="rounded-full border border-indigo-200 bg-indigo-50 px-2.5 py-0.5 text-[10px] font-semibold text-indigo-700 transition hover:bg-indigo-100 dark:border-indigo-900/60 dark:bg-indigo-950/40 dark:text-indigo-300"
        >
          {{ n.name }}
        </button>
      </template>
    </div>
  </div>
</template>

<script setup>
// Gene - Dec 22, 2026: Layout and interaction logic for the interactive Column Impact SVG ego-network
import { computed, ref, watch } from 'vue'
import { useUiStore } from '@/stores/ui'

const ui = useUiStore()
const isDark = computed(() => Boolean(ui.dark))
// Gene - Dec 26, 2026: Unique per-instance SVG marker ID prefix
const markerPrefix = `col-${Math.random().toString(36).slice(2, 8)}`

const props = defineProps({
  graph: { type: Object, default: null },
  loading: { type: Boolean, default: false },
  scope: { type: String, default: 'all' },
  minConfidence: { type: String, default: 'low' },
  programFilter: { type: String, default: 'all' },
  expanded: { type: Boolean, default: false },
  hasFullColumnScan: { type: Boolean, default: true },
  showCallers: { type: Boolean, default: true },
  canScan: { type: Boolean, default: false },
  scanning: { type: Boolean, default: false }
})

const emit = defineEmits([
  'update:scope',
  'update:minConfidence',
  'update:programFilter',
  'update:showCallers',
  'select-column',
  'select-program',
  'open-program-sql',
  'inspect-link',
  'open-all-programs',
  'trigger-scan'
])

const zoom = ref(1)
const hoveredEdgeId = ref(null)
const selectedEdgeId = ref(null)
const copied = ref(false)

watch(
  () => `${props.graph?.center_column?.table_id}-${props.graph?.center_column?.column_id}`,
  () => {
    selectedEdgeId.value = null
    hoveredEdgeId.value = null
  }
)

const activeEdgeId = computed(() => hoveredEdgeId.value ?? selectedEdgeId.value)
const selectedEdge = computed(() =>
  (props.graph?.edges || []).find((e) => e.id === selectedEdgeId.value) || null
)

const quickJump = computed(() => {
  const nodes = props.graph?.nodes || []
  return {
    incoming: nodes.filter((n) => n.kind === 'column' && (n.role === 'incoming' || n.role === 'both')),
    outgoing: nodes.filter((n) => n.kind === 'column' && (n.role === 'outgoing' || n.role === 'both')),
    programs: nodes.filter((n) => n.kind === 'program'),
    callers: nodes.filter((n) => n.kind === 'caller')
  }
})

const totalConnections = computed(() => {
  const t = props.graph?.totals
  if (!t) return 0
  return Number(t.incoming_links || 0) + Number(t.outgoing_links || 0) + Number(t.programs || 0)
})

const shownLinksCount = computed(() =>
  (props.graph?.edges || []).filter((e) => e.kind === 'table_link').length
)
const shownProgramsCount = computed(() => quickJump.value.programs.length)

function truncate(s, n) {
  const str = String(s || '')
  return str.length > n ? str.slice(0, n - 1) + '...' : str
}

function originLabel(origin) {
  if (origin === 'both') return 'uniPaaS + SQL FK'
  if (origin === 'sql_fk') return 'SQL Foreign Key'
  return 'uniPaaS Range/Locate'
}

function nodeStroke(node) {
  if (node.role === 'center') return '#077349'
  if (node.kind === 'column') return node.role === 'incoming' ? '#2563EB' : '#0A8F5C'
  if (node.kind === 'caller') return '#4F46E5'
  return node.has_write ? '#D97706' : '#7C3AED'
}

function nodeBadgeBg(node) {
  if (isDark.value) {
    if (node.kind === 'column') return node.role === 'incoming' ? '#172554' : '#173026'
    if (node.kind === 'caller') return '#1E1B4B'
    return node.has_write ? '#451A03' : '#2E1065'
  }
  if (node.kind === 'column') return node.role === 'incoming' ? '#EFF6FF' : '#ECF7F1'
  if (node.kind === 'caller') return '#EEF2FF'
  return node.has_write ? '#FEF3C7' : '#F5F3FF'
}

function nodeBadgeText(node) {
  if (node.kind === 'column') return 'TBL'
  if (node.kind === 'caller') return 'CALLER'
  return node.has_write ? 'WRITE' : 'PROG'
}

function edgeMarkerKey(edge) {
  if (edge.kind === 'table_link') return edge.direction === 'in' ? 'in' : 'out'
  if (edge.kind === 'program_call') return 'caller'
  return edge.has_write ? 'write' : 'read'
}

function edgeColor(edge) {
  const k = edgeMarkerKey(edge)
  if (k === 'in') return '#2563EB'
  if (k === 'out') return '#0A8F5C'
  if (k === 'write') return '#D97706'
  if (k === 'caller') return '#4F46E5'
  return '#7C3AED'
}

function isEdgeActive(edge) {
  return edge.id === hoveredEdgeId.value || edge.id === selectedEdgeId.value
}

function peerForEdge(edge) {
  const c = props.graph?.center_column
  if (!c || edge.kind !== 'table_link') return null
  if (edge.direction === 'in') {
    return { tableId: edge.from_table_id, columnId: edge.from_column_id }
  }
  return { tableId: edge.to_table_id, columnId: edge.to_column_id }
}

function onNodeClick(node) {
  if (node.role === 'center') return
  if (node.kind === 'column') {
    emit('select-column', { tableId: node.table_id, columnId: node.column_id })
  } else {
    emit('select-program', node.id)
  }
}

const layout = computed(() => {
  const g = props.graph
  if (!g || !g.nodes?.length) {
    return { width: 940, height: 380, nodes: [], edges: [], labels: [] }
  }
  const nodeW = props.expanded ? 236 : 210
  const nodeH = 54
  const gapY = 18
  const groupGap = 42

  const centerNode = g.nodes.find((n) => n.role === 'center') || g.nodes[0]
  const incoming = g.nodes.filter((n) => n.kind === 'column' && (n.role === 'incoming' || n.role === 'both'))
  const outgoing = g.nodes.filter((n) => n.kind === 'column' && n.role === 'outgoing')
  const programs = g.nodes.filter((n) => n.kind === 'program')
  const callers = g.nodes.filter((n) => n.kind === 'caller')

  const leftH = incoming.length ? incoming.length * nodeH + (incoming.length - 1) * gapY + 50 : 0
  const outH = outgoing.length ? outgoing.length * nodeH + (outgoing.length - 1) * gapY : 0
  const progH = programs.length ? programs.length * nodeH + (programs.length - 1) * gapY : 0
  const midH = outH + progH + (outH && progH ? groupGap : 0) + (outH || progH ? 50 : 0)
  const callerH = callers.length ? callers.length * nodeH + (callers.length - 1) * gapY + 50 : 0

  const selfEdgeCount = (g.edges || []).filter((e) => e.from_key === e.to_key).length
  const selfTopPad = selfEdgeCount > 0 ? 74 + (selfEdgeCount - 1) * 22 : 0
  let height = Math.max(props.expanded ? 460 : 380, leftH + 70, midH + 70, callerH + 70)
  const has4Lanes = incoming.length > 0 && callers.length > 0
  // Gene - Dec 26, 2026: Guarantee generous inter-lane spacing for 4-lane graphs so edge pills never overlap
  const padX = 40
  let width = has4Lanes
    ? Math.max(props.expanded ? 1380 : 1220, 2 * padX + 4 * nodeW + 3 * 72)
    : (props.expanded ? 1140 : 940)

  const posMap = {}
  const placed = []
  const labels = []

  // Gene - Dec 22, 2026: Place unlinked columns on the left lane so programs and callers breathe cleanly across 3 or 4 lanes
  let cx
  let midX
  let callerX = width - nodeW - padX

  if (has4Lanes) {
    const gap = Math.round((width - 2 * padX - 4 * nodeW) / 3)
    cx = padX + nodeW + gap
    midX = cx + nodeW + gap
    callerX = midX + nodeW + gap
  } else if (incoming.length === 0 && callers.length > 0) {
    const gap = Math.round((width - 2 * padX - 3 * nodeW) / 2)
    cx = padX
    midX = cx + nodeW + gap
    callerX = midX + nodeW + gap
  } else if (incoming.length === 0) {
    cx = padX
    midX = width - nodeW - padX
  } else {
    cx = Math.round((width - nodeW) / 2)
    midX = width - nodeW - padX
  }

  let cy = Math.round((height - nodeH) / 2)
  const topShift = selfTopPad > cy ? selfTopPad - cy : 0
  if (topShift > 0) {
    cy += topShift
    height += topShift
  }
  const cObj = { ...centerNode, x: cx, y: cy, w: nodeW, h: nodeH }
  posMap[centerNode.key] = cObj
  placed.push(cObj)

  if (incoming.length) {
    const startY = Math.round((height - (incoming.length * nodeH + (incoming.length - 1) * gapY)) / 2)
    labels.push({ id: 'lbl-in', x: padX + nodeW / 2, y: startY - 14, text: 'INCOMING COLUMNS', color: '#2563EB' })
    incoming.forEach((n, idx) => {
      const obj = { ...n, x: padX, y: startY + idx * (nodeH + gapY), w: nodeW, h: nodeH }
      posMap[n.key] = obj
      placed.push(obj)
    })
  }

  const midInnerH = outH + progH + (outH && progH ? groupGap : 0)
  let curY = Math.round((height - midInnerH) / 2)
  if (outgoing.length) {
    labels.push({ id: 'lbl-out', x: midX + nodeW / 2, y: curY - 14, text: 'OUTGOING COLUMNS', color: '#077349' })
    outgoing.forEach((n, idx) => {
      const obj = { ...n, x: midX, y: curY + idx * (nodeH + gapY), w: nodeW, h: nodeH }
      posMap[n.key] = obj
      placed.push(obj)
    })
    curY += outH + groupGap
  }
  if (programs.length) {
    labels.push({ id: 'lbl-prog', x: midX + nodeW / 2, y: curY - 14, text: 'PROGRAMS USING COLUMN', color: '#7C3AED' })
    programs.forEach((n, idx) => {
      const obj = { ...n, x: midX, y: curY + idx * (nodeH + gapY), w: nodeW, h: nodeH }
      posMap[n.key] = obj
      placed.push(obj)
    })
  }

  if (callers.length) {
    const startY = Math.round((height - (callers.length * nodeH + (callers.length - 1) * gapY)) / 2)
    labels.push({ id: 'lbl-caller', x: callerX + nodeW / 2, y: startY - 14, text: 'CALLED BY PROGRAMS', color: '#4F46E5' })
    callers.forEach((n, idx) => {
      const obj = { ...n, x: callerX, y: startY + idx * (nodeH + gapY), w: nodeW, h: nodeH }
      posMap[n.key] = obj
      placed.push(obj)
    })
  }

  const edges = []
  let selfIdx = 0
  let sameLaneIdx = 0
  let maxRequiredWidth = width
  for (const e of g.edges || []) {
    const src = posMap[e.from_key]
    const dst = posMap[e.to_key]
    if (!src || !dst) continue
    const labelW = Math.max(46, Math.min(118, String(e.label || '').length * 6.5 + 16))
    if (src.key === dst.key) {
      const loopX1 = src.x + 52
      const loopX2 = src.x + src.w - 52
      const topY = src.y - 52 - selfIdx * 22
      const path = `M ${loopX1} ${src.y} C ${loopX1 - 20} ${topY}, ${loopX2 + 20} ${topY}, ${loopX2} ${src.y}`
      edges.push({
        ...e,
        path,
        labelW,
        labelX: src.x + src.w / 2,
        labelY: src.y - 40 - selfIdx * 20
      })
      selfIdx += 1
      continue
    }
    if (Math.abs(src.x - dst.x) < 10) {
      const y1 = src.y + src.h / 2
      const y2 = dst.y + dst.h / 2
      // Gene - Dec 26, 2026: Fan same-lane arcs and expand canvas width so right-edge curves and pills never clip
      const arcOffset = 46 + sameLaneIdx * 18
      const arcX = src.x + src.w + arcOffset
      const labelX = src.x + src.w + arcOffset - 10
      maxRequiredWidth = Math.max(maxRequiredWidth, Math.ceil(labelX + labelW / 2 + 24), Math.ceil(arcX + 24))
      const path = `M ${src.x + src.w} ${y1} C ${arcX} ${y1}, ${arcX} ${y2}, ${dst.x + dst.w} ${y2}`
      edges.push({
        ...e,
        path,
        labelW,
        labelX,
        labelY: (y1 + y2) / 2
      })
      sameLaneIdx += 1
      continue
    }
    const goingRight = dst.x >= src.x
    const x1 = goingRight ? src.x + src.w : src.x
    const y1 = src.y + src.h / 2
    const x2 = goingRight ? dst.x : dst.x + dst.w
    const y2 = dst.y + dst.h / 2
    const dx = Math.abs(x2 - x1) * 0.45
    const cx1 = goingRight ? x1 + dx : x1 - dx
    const cx2 = goingRight ? x2 - dx : x2 + dx
    const offset = dst.role === 'both' || src.role === 'both' ? (e.direction === 'in' ? -8 : 8) : 0
    const path = `M ${x1} ${y1 + offset} C ${cx1} ${y1 + offset}, ${cx2} ${y2 + offset}, ${x2} ${y2 + offset}`
    edges.push({
      ...e,
      path,
      labelW,
      labelX: (x1 + x2) / 2,
      labelY: (y1 + y2) / 2 + offset
    })
  }

  return { width: maxRequiredWidth, height, nodes: placed, edges, labels }
})

const canvasW = computed(() => layout.value.width)
const canvasH = computed(() => layout.value.height)
const laidOutNodes = computed(() => layout.value.nodes)
const laidOutEdges = computed(() => layout.value.edges)
const groupLabels = computed(() => layout.value.labels)

async function copyMermaid() {
  if (!props.graph?.mermaid) return
  try {
    await navigator.clipboard.writeText(props.graph.mermaid)
    copied.value = true
    setTimeout(() => { copied.value = false }, 1800)
  } catch {
    copied.value = false
  }
}
</script>
