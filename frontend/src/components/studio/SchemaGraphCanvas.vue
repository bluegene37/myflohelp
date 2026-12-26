<!-- Gene - Dec 19, 2026: Interactive SVG ego-network relationship map for uniPaaS tables and SQL foreign keys -->
<template>
  <div class="space-y-3">
    <!-- Controls Toolbar -->
    <div class="flex flex-wrap items-center justify-between gap-2 text-xs">
      <div class="flex flex-wrap items-center gap-1.5">
        <span class="text-[#4B6359] dark:text-[#98B3A7] font-semibold mr-1">Links:</span>
        <button
          v-for="opt in [
            { value: 'low', label: 'All' },
            { value: 'medium', label: 'High & Medium' },
            { value: 'high', label: 'High / FK Only' }
          ]"
          :key="opt.value"
          type="button"
          @click="$emit('update:minConfidence', opt.value)"
          class="rounded-lg px-2.5 py-1 font-semibold transition"
          :class="minConfidence === opt.value
            ? 'bg-[#0A8F5C] text-white'
            : 'border border-[#DCEAE2] bg-white text-[#4B6359] hover:text-[#0A8F5C] dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#98B3A7]'"
        >
          {{ opt.label }}
        </button>
      </div>

      <div class="flex flex-wrap items-center gap-2">
        <div class="flex items-center gap-3 text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
          <span class="inline-flex items-center gap-1"><span class="h-2 w-4 rounded bg-[#0A8F5C]"></span>High / FK</span>
          <span class="inline-flex items-center gap-1"><span class="h-2 w-4 rounded bg-[#2563EB]"></span>Medium</span>
          <span class="inline-flex items-center gap-1"><span class="h-2 w-4 rounded bg-[#94A3B8]"></span>Low</span>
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
          {{ copied ? 'Copied!' : 'Copy Mermaid ER' }}
        </button>
      </div>
    </div>

    <!-- SVG Canvas -->
    <div
      class="relative overflow-auto rounded-xl border border-[#DCEAE2] bg-[#F8FCFA] dark:border-[#1E332B] dark:bg-[#0D1714]"
      :style="expanded ? 'min-height: 460px; max-height: 680px;' : 'min-height: 360px; max-height: 540px;'"
    >
      <div v-if="loading" class="flex h-80 items-center justify-center text-xs text-[#4B6359] dark:text-[#98B3A7]">
        Building connection map...
      </div>
      <div v-else-if="!graph || !graph.nodes || graph.nodes.length <= 1 && !hasSelfJoin" class="flex h-80 flex-col items-center justify-center gap-2 text-xs text-[#4B6359] dark:text-[#98B3A7] px-4 text-center">
        <p class="font-semibold text-[#10221B] dark:text-[#EDF5F0]">No matching connections at this confidence level.</p>
        <p>Try switching the filter above to "All" or run a fresh XML scan.</p>
      </div>
      <svg
        v-else
        :width="Math.round(canvasW * zoom)"
        :height="Math.round(canvasH * zoom)"
        :viewBox="`0 0 ${canvasW} ${canvasH}`"
        class="mx-auto block select-none"
      >
        <defs>
          <marker :id="`${markerPrefix}-arrow-high`" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto">
            <polygon points="0 0, 8 3, 0 6" fill="#0A8F5C" />
          </marker>
          <marker :id="`${markerPrefix}-arrow-medium`" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto">
            <polygon points="0 0, 8 3, 0 6" fill="#2563EB" />
          </marker>
          <marker :id="`${markerPrefix}-arrow-low`" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto">
            <polygon points="0 0, 8 3, 0 6" fill="#94A3B8" />
          </marker>
        </defs>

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
            <path
              :d="edge.path"
              fill="none"
              stroke="transparent"
              stroke-width="14"
            />
            <path
              :d="edge.path"
              fill="none"
              :stroke="edgeColor(edge)"
              :stroke-width="isEdgeActive(edge) ? 3 : 1.75"
              :stroke-dasharray="edge.link_origin === 'unipaas' && edge.confidence === 'low' ? '5 4' : 'none'"
              :opacity="activeEdgeId && !isEdgeActive(edge) ? 0.25 : 0.9"
              :marker-end="`url(#${markerPrefix}-arrow-${edgeKey(edge)})`"
            />
            <g v-if="isEdgeActive(edge) || laidOutEdges.length <= 12">
              <rect
                :x="edge.labelX - edge.labelW / 2"
                :y="edge.labelY - 10"
                :width="edge.labelW"
                height="20"
                rx="6"
                :fill="isDark ? '#121F1A' : '#FFFFFF'"
                :stroke="edgeColor(edge)"
                stroke-width="1"
              />
              <text
                :x="edge.labelX"
                :y="edge.labelY + 3.5"
                text-anchor="middle"
                font-size="10"
                font-family="ui-monospace, SFMono-Regular, Menlo, monospace"
                :fill="isDark ? '#EDF5F0' : '#10221B'"
              >
                {{ edge.shortLabel }}
              </text>
            </g>
          </g>
        </g>

        <!-- Nodes -->
        <g>
          <g
            v-for="node in laidOutNodes"
            :key="node.id"
            class="cursor-pointer"
            @click="node.id !== graph.center_table_id && $emit('select-table', node.id)"
          >
            <rect
              :x="node.x"
              :y="node.y"
              :width="node.w"
              :height="node.h"
              rx="10"
              :fill="node.role === 'center' ? '#0A8F5C' : (isDark ? '#121F1A' : '#FFFFFF')"
              :stroke="node.role === 'center' ? '#077349' : (node.role === 'incoming' ? '#2563EB' : '#0A8F5C')"
              :stroke-width="node.role === 'center' ? 2.5 : 1.5"
            />
            <text
              :x="node.x + node.w / 2"
              :y="node.y + 21"
              text-anchor="middle"
              font-size="12"
              font-weight="700"
              :fill="node.role === 'center' ? '#FFFFFF' : (isDark ? '#EDF5F0' : '#10221B')"
            >
              {{ truncate(node.name, 22) }}
            </text>
            <text
              :x="node.x + node.w / 2"
              :y="node.y + 39"
              text-anchor="middle"
              font-size="10"
              :fill="node.role === 'center' ? '#D4EFE0' : (isDark ? '#98B3A7' : '#4B6359')"
            >
              {{ nodeMetaLabel(node) }}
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
      <div class="space-y-0.5">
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
      <div class="flex items-center gap-2">
        <button
          type="button"
          @click="$emit('inspect-link', selectedEdge)"
          class="myflo-btn-primary !py-1 !px-2.5 !text-[11px]"
        >
          View Programs
        </button>
        <button
          v-if="selectedEdge.from_table_id !== graph.center_table_id"
          type="button"
          @click="$emit('select-table', selectedEdge.from_table_id)"
          class="myflo-btn-secondary !py-1 !px-2.5 !text-[11px]"
        >
          Focus {{ selectedEdge.from_table }}
        </button>
        <button
          v-if="selectedEdge.to_table_id !== graph.center_table_id"
          type="button"
          @click="$emit('select-table', selectedEdge.to_table_id)"
          class="myflo-btn-secondary !py-1 !px-2.5 !text-[11px]"
        >
          Focus {{ selectedEdge.to_table }}
        </button>
      </div>
    </div>

    <div v-if="graph && graph.total_matching_edges > (graph.edges || []).length" class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
      Showing top {{ graph.nodes.length - 1 }} connected tables ({{ graph.edges.length }} of {{ graph.total_matching_edges }} matching edges). See the Connections tab for the complete list.
    </div>

    <!-- Gene - Dec 19, 2026: Clickable connected-tables strip for one-click jumping on dense graphs -->
    <div v-if="neighborNodes.incoming.length || neighborNodes.outgoing.length" class="flex flex-wrap items-center gap-1.5 pt-1 text-[11px]">
      <span v-if="neighborNodes.incoming.length" class="font-semibold text-blue-700 dark:text-blue-300 mr-0.5">Incoming:</span>
      <button
        v-for="n in neighborNodes.incoming"
        :key="`chip-in-${n.id}`"
        type="button"
        @click="$emit('select-table', n.id)"
        class="rounded-full border border-blue-200 bg-blue-50 px-2.5 py-0.5 font-mono text-[10px] font-semibold text-blue-700 transition hover:bg-blue-100 dark:border-blue-900/60 dark:bg-blue-950/40 dark:text-blue-300"
      >
        &larr; {{ n.name }}
      </button>
      <span v-if="neighborNodes.outgoing.length" class="font-semibold text-[#077349] dark:text-[#72CA9B] ml-2 mr-0.5">Outgoing:</span>
      <button
        v-for="n in neighborNodes.outgoing"
        :key="`chip-out-${n.id}`"
        type="button"
        @click="$emit('select-table', n.id)"
        class="rounded-full border border-[#C8E9D7] bg-[#ECF7F1] px-2.5 py-0.5 font-mono text-[10px] font-semibold text-[#077349] transition hover:bg-[#D4EFE0] dark:border-[#1E332B] dark:bg-[#173026] dark:text-[#72CA9B]"
      >
        &rarr; {{ n.name }}
      </button>
    </div>
  </div>
</template>

<script setup>
// Gene - Dec 19, 2026: Layout and interaction logic for the SVG ego-network schema map
import { computed, ref, watch } from 'vue'
import { useUiStore } from '@/stores/ui'

const ui = useUiStore()
const isDark = computed(() => Boolean(ui.dark))
// Gene - Dec 26, 2026: Unique per-instance SVG marker ID prefix so multiple canvases never collide
const markerPrefix = `sm-${Math.random().toString(36).slice(2, 8)}`

const props = defineProps({
  graph: { type: Object, default: null },
  loading: { type: Boolean, default: false },
  minConfidence: { type: String, default: 'medium' },
  // Gene - Dec 19, 2026: Larger layout dimensions for Full Map view mode
  expanded: { type: Boolean, default: false }
})

defineEmits(['update:minConfidence', 'select-table', 'inspect-link'])

const zoom = ref(1)
const hoveredEdgeId = ref(null)
const selectedEdgeId = ref(null)
const copied = ref(false)

watch(
  () => props.graph?.center_table_id,
  () => {
    selectedEdgeId.value = null
    hoveredEdgeId.value = null
  }
)

const hasSelfJoin = computed(() =>
  (props.graph?.edges || []).some((e) => e.from_table_id === e.to_table_id)
)

const activeEdgeId = computed(() => hoveredEdgeId.value ?? selectedEdgeId.value)

const selectedEdge = computed(() =>
  (props.graph?.edges || []).find((e) => e.id === selectedEdgeId.value) || null
)

const neighborNodes = computed(() => {
  const g = props.graph
  if (!g?.nodes?.length) return { incoming: [], outgoing: [] }
  const others = g.nodes.filter((n) => n.id !== g.center_table_id)
  return {
    incoming: others.filter((n) => n.role === 'incoming'),
    outgoing: others.filter((n) => n.role === 'outgoing' || n.role === 'both')
  }
})

function truncate(s, n) {
  const str = String(s || '')
  return str.length > n ? str.slice(0, n - 1) + '...' : str
}

function edgeKey(edge) {
  if (edge.link_origin === 'sql_fk' || edge.link_origin === 'both' || edge.confidence === 'high') return 'high'
  if (edge.confidence === 'medium') return 'medium'
  return 'low'
}

function edgeColor(edge) {
  const k = edgeKey(edge)
  if (k === 'high') return '#0A8F5C'
  if (k === 'medium') return '#2563EB'
  return '#94A3B8'
}

function originLabel(origin) {
  if (origin === 'both') return 'uniPaaS + SQL FK'
  if (origin === 'sql_fk') return 'SQL Foreign Key'
  return 'uniPaaS Range/Locate'
}

function isEdgeActive(edge) {
  return edge.id === hoveredEdgeId.value || edge.id === selectedEdgeId.value
}

function nodeMetaLabel(node) {
  const pk = node.pk_columns?.length ? `PK: ${truncate(node.pk_columns[0], 14)}` : 'No PK'
  return `${node.column_count} cols · ${pk}`
}

const layout = computed(() => {
  const g = props.graph
  if (!g || !g.nodes?.length) {
    return { width: 920, height: 380, nodes: [], edges: [] }
  }
  const nodeW = props.expanded ? 220 : 200
  const nodeH = 54
  const gapY = 22
  const centerNode = g.nodes.find((n) => n.role === 'center') || g.nodes[0]
  const incoming = g.nodes.filter((n) => n.id !== centerNode.id && n.role === 'incoming')
  const outgoing = g.nodes.filter((n) => n.id !== centerNode.id && (n.role === 'outgoing' || n.role === 'both'))

  const maxSide = Math.max(incoming.length, outgoing.length, 1)
  // Gene - Dec 26, 2026: Reserve top headroom when self-joins arc above the center table so curves never clip at y < 0
  const selfJoinCount = (g.edges || []).filter((e) => e.from_table_id === e.to_table_id).length
  const selfTopPad = selfJoinCount > 0 ? 74 + (selfJoinCount - 1) * 24 : 0
  let height = Math.max(props.expanded ? 460 : 380, maxSide * (nodeH + gapY) + 110)
  const width = props.expanded ? 1140 : 940

  const posMap = {}
  const placed = []

  const cx = Math.round((width - nodeW) / 2)
  let cy = Math.round((height - nodeH) / 2)
  const topShift = selfTopPad > cy ? selfTopPad - cy : 0
  if (topShift > 0) {
    cy += topShift
    height += topShift
  }
  const cObj = { ...centerNode, x: cx, y: cy, w: nodeW, h: nodeH }
  posMap[centerNode.id] = cObj
  placed.push(cObj)

  const placeColumn = (list, x) => {
    if (!list.length) return
    const totalH = list.length * nodeH + (list.length - 1) * gapY
    const startY = Math.round((height - totalH) / 2) + Math.round(topShift / 2)
    list.forEach((n, idx) => {
      const obj = { ...n, x, y: startY + idx * (nodeH + gapY), w: nodeW, h: nodeH }
      posMap[n.id] = obj
      placed.push(obj)
    })
  }

  placeColumn(incoming, 40)
  placeColumn(outgoing, width - nodeW - 40)

  // Group parallel edges between the same table pair to fan out Bezier curves
  const pairGroups = {}
  for (const e of g.edges || []) {
    const key = `${e.from_table_id}->${e.to_table_id}`
    if (!pairGroups[key]) pairGroups[key] = []
    pairGroups[key].push(e)
  }

  const edges = []
  for (const [key, list] of Object.entries(pairGroups)) {
    const count = list.length
    list.forEach((e, idx) => {
      const src = posMap[e.from_table_id]
      const dst = posMap[e.to_table_id]
      if (!src || !dst) return
      const spread = (idx - (count - 1) / 2) * 24
      const shortLabel = `${truncate(e.from_column, 12)} → ${truncate(e.to_column, 12)}`
      const labelW = Math.max(92, Math.min(200, shortLabel.length * 6.4 + 16))

      if (src.id === dst.id) {
        // Self-join arc above the center table
        const loopX1 = src.x + 55
        const loopX2 = src.x + src.w - 55
        const topY = src.y - 52 - idx * 24
        const path = `M ${loopX1} ${src.y} C ${loopX1 - 20} ${topY}, ${loopX2 + 20} ${topY}, ${loopX2} ${src.y}`
        edges.push({
          ...e,
          path,
          shortLabel,
          labelW,
          labelX: src.x + src.w / 2,
          labelY: src.y - 42 - idx * 20
        })
        return
      }

      const goingRight = dst.x >= src.x
      const x1 = goingRight ? src.x + src.w : src.x
      const y1 = src.y + src.h / 2 + spread * 0.45
      const x2 = goingRight ? dst.x : dst.x + dst.w
      const y2 = dst.y + dst.h / 2 + spread * 0.45
      const dx = Math.abs(x2 - x1) * 0.48
      const cx1 = goingRight ? x1 + dx : x1 - dx
      const cx2 = goingRight ? x2 - dx : x2 + dx
      const path = `M ${x1} ${y1} C ${cx1} ${y1 + spread}, ${cx2} ${y2 - spread}, ${x2} ${y2}`
      edges.push({
        ...e,
        path,
        shortLabel,
        labelW,
        labelX: (x1 + x2) / 2,
        labelY: (y1 + y2) / 2 + spread * 0.6
      })
    })
  }

  return { width, height, nodes: placed, edges }
})

const canvasW = computed(() => layout.value.width)
const canvasH = computed(() => layout.value.height)
const laidOutNodes = computed(() => layout.value.nodes)
const laidOutEdges = computed(() => layout.value.edges)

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
