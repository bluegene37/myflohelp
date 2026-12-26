<!-- Gene - Dec 19, 2026: Interactive SVG ego-network map for uniPaaS programs, callers, linked tables, and called programs -->
<template>
  <div class="space-y-3">
    <!-- Controls Toolbar -->
    <div class="flex flex-wrap items-center justify-between gap-2 text-xs">
      <div class="flex flex-wrap items-center gap-1.5">
        <span class="text-[#4B6359] dark:text-[#98B3A7] font-semibold mr-1">Show:</span>
        <button
          v-for="opt in [
            { value: 'all', label: 'All Connections' },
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
      </div>

      <div class="flex flex-wrap items-center gap-2">
        <div class="flex flex-wrap items-center gap-3 text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
          <span class="inline-flex items-center gap-1"><span class="h-2 w-3.5 rounded bg-[#0A8F5C]"></span>Read Table</span>
          <span class="inline-flex items-center gap-1"><span class="h-2 w-3.5 rounded bg-[#D97706]"></span>Write Table</span>
          <span class="inline-flex items-center gap-1"><span class="h-2 w-3.5 rounded bg-[#2563EB]"></span>Called By</span>
          <span class="inline-flex items-center gap-1"><span class="h-2 w-3.5 rounded bg-[#7C3AED]"></span>Calls</span>
        </div>
        <button type="button" @click="zoom = Math.max(0.6, +(zoom - 0.15).toFixed(2))" class="rounded-lg border border-[#DCEAE2] bg-white px-2 py-1 hover:bg-[#ECF7F1] dark:border-[#1E332B] dark:bg-[#121F1A]" title="Zoom out">
          -
        </button>
        <span class="font-mono text-[11px] text-[#4B6359] dark:text-[#98B3A7] w-10 text-center">{{ Math.round(zoom * 100) }}%</span>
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
        Building program connection map...
      </div>
      <div v-else-if="!graph || !graph.edges || !graph.edges.length" class="flex h-80 flex-col items-center justify-center gap-2 text-xs text-[#4B6359] dark:text-[#98B3A7] px-4 text-center">
        <p class="font-semibold text-[#10221B] dark:text-[#EDF5F0]">No connections found for this view.</p>
        <p>Try switching to "All Connections" or pick another program.</p>
      </div>
      <svg
        v-else
        :width="Math.round(canvasW * zoom)"
        :height="Math.round(canvasH * zoom)"
        :viewBox="`0 0 ${canvasW} ${canvasH}`"
        class="mx-auto block select-none"
      >
        <defs>
          <marker :id="`${markerPrefix}-arrow-read`" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto">
            <polygon points="0 0, 8 3, 0 6" fill="#0A8F5C" />
          </marker>
          <marker :id="`${markerPrefix}-arrow-write`" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto">
            <polygon points="0 0, 8 3, 0 6" fill="#D97706" />
          </marker>
          <marker :id="`${markerPrefix}-arrow-caller`" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto">
            <polygon points="0 0, 8 3, 0 6" fill="#2563EB" />
          </marker>
          <marker :id="`${markerPrefix}-arrow-callee`" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto">
            <polygon points="0 0, 8 3, 0 6" fill="#7C3AED" />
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
              :opacity="activeEdgeId && !isEdgeActive(edge) ? 0.25 : 0.9"
              :marker-end="`url(#${markerPrefix}-arrow-${edgeMarkerKey(edge)})`"
            />
            <g v-if="isEdgeActive(edge) || laidOutEdges.length <= 14">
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
            <!-- Small Kind Badge -->
            <rect
              v-if="node.role !== 'center'"
              :x="node.x + node.w - 46"
              :y="node.y + 6"
              width="38"
              height="14"
              rx="4"
              :fill="nodeBadgeBg(node)"
            />
            <text
              v-if="node.role !== 'center'"
              :x="node.x + node.w - 27"
              :y="node.y + 16"
              text-anchor="middle"
              font-size="8"
              font-weight="700"
              :fill="nodeStroke(node)"
            >
              {{ node.kind === 'table' ? 'TABLE' : 'PROG' }}
            </text>
            <text
              :x="node.role === 'center' ? node.x + node.w / 2 : node.x + 12"
              :y="node.y + 22"
              :text-anchor="node.role === 'center' ? 'middle' : 'start'"
              font-size="11.5"
              font-weight="700"
              :fill="node.role === 'center' ? '#FFFFFF' : (isDark ? '#EDF5F0' : '#10221B')"
            >
              {{ truncate(node.name, node.role === 'center' ? 24 : 19) }}
            </text>
            <text
              :x="node.role === 'center' ? node.x + node.w / 2 : node.x + 12"
              :y="node.y + 40"
              :text-anchor="node.role === 'center' ? 'middle' : 'start'"
              font-size="10"
              :fill="node.role === 'center' ? '#D4EFE0' : (isDark ? '#98B3A7' : '#4B6359')"
            >
              {{ truncate(node.meta, 26) }}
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
      <div class="space-y-0.5 min-w-0">
        <div class="font-mono font-bold text-[#055C3A] dark:text-[#72CA9B]">
          {{ selectedEdge.target_name }} &bull; {{ selectedEdge.label }} ({{ selectedEdge.detail }})
        </div>
        <div v-if="selectedEdge.task_paths?.length" class="text-[11px] text-[#4B6359] dark:text-[#98B3A7] truncate max-w-2xl">
          Subtask: {{ selectedEdge.task_paths.slice(0, 3).join(' | ') }}
          <span v-if="selectedEdge.task_paths.length > 3"> (+{{ selectedEdge.task_paths.length - 3 }} more)</span>
        </div>
      </div>
      <div class="flex items-center gap-2 shrink-0">
        <button
          v-if="selectedEdge.target_kind === 'table'"
          type="button"
          @click="$emit('select-table', selectedEdge.target_id)"
          class="myflo-btn-primary !py-1 !px-2.5 !text-[11px]"
        >
          Open Table
        </button>
        <button
          v-else-if="selectedEdge.target_id !== graph.center_program?.program_id"
          type="button"
          @click="$emit('select-program', selectedEdge.target_id)"
          class="myflo-btn-primary !py-1 !px-2.5 !text-[11px]"
        >
          Focus Program
        </button>
      </div>
    </div>

    <!-- Truncation notice -->
    <div
      v-if="graph?.totals && (graph.totals.tables > shownTablesCount || graph.totals.callers + graph.totals.callees > shownProgramsCount)"
      class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]"
    >
      Showing {{ shownTablesCount }} of {{ graph.totals.tables }} linked tables and {{ shownProgramsCount }} of {{ graph.totals.callers + graph.totals.callees }} linked programs. See the Tables Touched and Program Calls tabs for the full list.
    </div>

    <!-- Quick-Jump Pills Strip -->
    <div v-if="quickJump.callers.length || quickJump.tables.length || quickJump.callees.length" class="flex flex-wrap items-center gap-1.5 pt-1 text-[11px]">
      <template v-if="quickJump.callers.length">
        <span class="font-semibold text-blue-700 dark:text-blue-300 mr-0.5">Called By:</span>
        <button
          v-for="n in quickJump.callers"
          :key="`qp-in-${n.id}`"
          type="button"
          @click="$emit('select-program', n.id)"
          class="rounded-full border border-blue-200 bg-blue-50 px-2.5 py-0.5 text-[10px] font-semibold text-blue-700 transition hover:bg-blue-100 dark:border-blue-900/60 dark:bg-blue-950/40 dark:text-blue-300"
        >
          &larr; {{ n.name }}
        </button>
      </template>
      <template v-if="quickJump.tables.length">
        <span class="font-semibold text-[#077349] dark:text-[#72CA9B] ml-1.5 mr-0.5">Tables:</span>
        <button
          v-for="n in quickJump.tables"
          :key="`qt-${n.id}`"
          type="button"
          @click="$emit('select-table', n.id)"
          class="rounded-full border px-2.5 py-0.5 font-mono text-[10px] font-semibold transition"
          :class="n.has_write
            ? 'border-amber-300 bg-amber-50 text-amber-800 hover:bg-amber-100 dark:border-amber-900 dark:bg-amber-950/40 dark:text-amber-300'
            : 'border-[#C8E9D7] bg-[#ECF7F1] text-[#077349] hover:bg-[#D4EFE0] dark:border-[#1E332B] dark:bg-[#173026] dark:text-[#72CA9B]'"
        >
          {{ n.name }}
        </button>
      </template>
      <template v-if="quickJump.callees.length">
        <span class="font-semibold text-purple-700 dark:text-purple-300 ml-1.5 mr-0.5">Calls:</span>
        <button
          v-for="n in quickJump.callees"
          :key="`qp-out-${n.id}`"
          type="button"
          @click="$emit('select-program', n.id)"
          class="rounded-full border border-purple-200 bg-purple-50 px-2.5 py-0.5 text-[10px] font-semibold text-purple-700 transition hover:bg-purple-100 dark:border-purple-900/60 dark:bg-purple-950/40 dark:text-purple-300"
        >
          &rarr; {{ n.name }}
        </button>
      </template>
    </div>
  </div>
</template>

<script setup>
// Gene - Dec 19, 2026: Layout and interaction logic for the SVG program relationship map
import { computed, ref, watch } from 'vue'
import { useUiStore } from '@/stores/ui'

const ui = useUiStore()
const isDark = computed(() => Boolean(ui.dark))
// Gene - Dec 26, 2026: Unique per-instance SVG marker ID prefix
const markerPrefix = `pg-${Math.random().toString(36).slice(2, 8)}`

const props = defineProps({
  graph: { type: Object, default: null },
  loading: { type: Boolean, default: false },
  scope: { type: String, default: 'all' },
  expanded: { type: Boolean, default: false }
})

const emit = defineEmits(['update:scope', 'select-table', 'select-program'])

const zoom = ref(1)
const hoveredEdgeId = ref(null)
const selectedEdgeId = ref(null)
const copied = ref(false)

watch(
  () => props.graph?.center_program?.program_id,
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
    callers: nodes.filter((n) => n.role === 'caller' || n.role === 'both'),
    tables: nodes.filter((n) => n.role === 'table'),
    callees: nodes.filter((n) => n.role === 'callee' || n.role === 'both')
  }
})

const shownTablesCount = computed(() => quickJump.value.tables.length)
const shownProgramsCount = computed(() =>
  (props.graph?.nodes || []).filter((n) => n.kind === 'program' && n.role !== 'center').length
)

function truncate(s, n) {
  const str = String(s || '')
  return str.length > n ? str.slice(0, n - 1) + '...' : str
}

function nodeStroke(node) {
  if (node.role === 'center') return '#077349'
  if (node.kind === 'table') return node.has_write ? '#D97706' : '#0A8F5C'
  if (node.role === 'caller') return '#2563EB'
  return '#7C3AED'
}

function nodeBadgeBg(node) {
  if (isDark.value) {
    if (node.kind === 'table') return node.has_write ? '#451A03' : '#173026'
    if (node.role === 'caller') return '#172554'
    return '#2E1065'
  }
  if (node.kind === 'table') return node.has_write ? '#FEF3C7' : '#ECF7F1'
  if (node.role === 'caller') return '#EFF6FF'
  return '#F5F3FF'
}

function edgeMarkerKey(edge) {
  if (edge.kind === 'table_usage') return edge.has_write ? 'write' : 'read'
  const centerKey = `prog:${props.graph?.center_program?.program_id}`
  return edge.to_key === centerKey ? 'caller' : 'callee'
}

function edgeColor(edge) {
  const k = edgeMarkerKey(edge)
  if (k === 'write') return '#D97706'
  if (k === 'read') return '#0A8F5C'
  if (k === 'caller') return '#2563EB'
  return '#7C3AED'
}

function isEdgeActive(edge) {
  return edge.id === hoveredEdgeId.value || edge.id === selectedEdgeId.value
}

function onNodeClick(node) {
  if (node.role === 'center') return
  if (node.kind === 'table') {
    emit('select-table', node.id)
  } else {
    emit('select-program', node.id)
  }
}

const layout = computed(() => {
  const g = props.graph
  if (!g || !g.nodes?.length) {
    return { width: 920, height: 380, nodes: [], edges: [], labels: [] }
  }
  const nodeW = props.expanded ? 228 : 206
  const nodeH = 54
  const gapY = 18
  const groupGap = 42

  const centerNode = g.nodes.find((n) => n.role === 'center') || g.nodes[0]
  const callers = g.nodes.filter((n) => n.role === 'caller' || n.role === 'both')
  const tables = g.nodes.filter((n) => n.role === 'table')
  const callees = g.nodes.filter((n) => n.role === 'callee')

  const leftH = callers.length ? callers.length * nodeH + (callers.length - 1) * gapY + 50 : 0
  const tblH = tables.length ? tables.length * nodeH + (tables.length - 1) * gapY : 0
  const calH = callees.length ? callees.length * nodeH + (callees.length - 1) * gapY : 0
  const rightH = tblH + calH + (tblH && calH ? groupGap : 0) + (tblH || calH ? 50 : 0)

  const selfCallCount = (g.edges || []).filter((e) => e.from_key === e.to_key).length
  const selfTopPad = selfCallCount > 0 ? 74 + (selfCallCount - 1) * 22 : 0
  let height = Math.max(props.expanded ? 460 : 380, leftH + 70, rightH + 70)
  const width = props.expanded ? 1140 : 940

  const posMap = {}
  const placed = []
  const labels = []

  const cx = Math.round((width - nodeW) / 2)
  let cy = Math.round((height - nodeH) / 2)
  const topShift = selfTopPad > cy ? selfTopPad - cy : 0
  if (topShift > 0) {
    cy += topShift
    height += topShift
  }
  const cObj = { ...centerNode, x: cx, y: cy, w: nodeW, h: nodeH }
  posMap[centerNode.key] = cObj
  placed.push(cObj)

  if (callers.length) {
    const startY = Math.round((height - (callers.length * nodeH + (callers.length - 1) * gapY)) / 2)
    labels.push({ id: 'lbl-callers', x: 40 + nodeW / 2, y: startY - 14, text: 'CALLED BY', color: '#2563EB' })
    callers.forEach((n, idx) => {
      const obj = { ...n, x: 40, y: startY + idx * (nodeH + gapY), w: nodeW, h: nodeH }
      posMap[n.key] = obj
      placed.push(obj)
    })
  }

  const rightX = width - nodeW - 40
  const rightInnerH = tblH + calH + (tblH && calH ? groupGap : 0)
  let curY = Math.round((height - rightInnerH) / 2)
  if (tables.length) {
    labels.push({ id: 'lbl-tables', x: rightX + nodeW / 2, y: curY - 14, text: 'LINKED TABLES', color: '#077349' })
    tables.forEach((n, idx) => {
      const obj = { ...n, x: rightX, y: curY + idx * (nodeH + gapY), w: nodeW, h: nodeH }
      posMap[n.key] = obj
      placed.push(obj)
    })
    curY += tblH + groupGap
  }
  if (callees.length) {
    labels.push({ id: 'lbl-callees', x: rightX + nodeW / 2, y: curY - 14, text: 'CALLS PROGRAMS', color: '#7C3AED' })
    callees.forEach((n, idx) => {
      const obj = { ...n, x: rightX, y: curY + idx * (nodeH + gapY), w: nodeW, h: nodeH }
      posMap[n.key] = obj
      placed.push(obj)
    })
  }

  const edges = []
  let selfIdx = 0
  for (const e of g.edges || []) {
    const src = posMap[e.from_key]
    const dst = posMap[e.to_key]
    if (!src || !dst) continue
    const labelW = Math.max(54, Math.min(130, String(e.label || '').length * 6.5 + 16))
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
    const goingRight = dst.x >= src.x
    const x1 = goingRight ? src.x + src.w : src.x
    const y1 = src.y + src.h / 2
    const x2 = goingRight ? dst.x : dst.x + dst.w
    const y2 = dst.y + dst.h / 2
    const dx = Math.abs(x2 - x1) * 0.45
    const cx1 = goingRight ? x1 + dx : x1 - dx
    const cx2 = goingRight ? x2 - dx : x2 + dx
    // Slight offset for reciprocal edges so arrows don't perfectly overlap
    const offset = dst.role === 'both' || src.role === 'both' ? (e.id.startsWith('in-') ? -8 : 8) : 0
    const path = `M ${x1} ${y1 + offset} C ${cx1} ${y1 + offset}, ${cx2} ${y2 + offset}, ${x2} ${y2 + offset}`
    edges.push({
      ...e,
      path,
      labelW,
      labelX: (x1 + x2) / 2,
      labelY: (y1 + y2) / 2 + offset
    })
  }

  return { width, height, nodes: placed, edges, labels }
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
