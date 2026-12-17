<!-- Gene - Dec, 17, 2026: Live TipTap NodeView card rendering workflow SVGs, charts, and Mermaid diagrams -->
<template>
  <NodeViewWrapper
    as="div"
    class="my-4 overflow-hidden rounded-xl border border-[#DCEAE2] bg-white shadow-sm dark:border-[#1E332B] dark:bg-[#121F1A]"
    contenteditable="false"
  >
    <div class="flex items-center justify-between gap-2 border-b border-[#E2EDE7] bg-[#F6FAF8] px-3 py-1.5 text-xs dark:border-[#1E332B] dark:bg-[#0F1B17]">
      <div class="flex items-center gap-2 min-w-0">
        <span class="rounded-full bg-[#ECF7F1] px-2 py-0.5 text-[10px] font-bold uppercase text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]">
          {{ kindLabel }}
        </span>
        <span class="truncate font-semibold text-[#10221B] dark:text-[#EDF5F0]">
          {{ diagramTitle }}
        </span>
      </div>
      <div class="flex items-center gap-1 shrink-0">
        <button
          type="button"
          @click="editDiagram"
          class="inline-flex items-center gap-1 rounded-md border border-[#DCEAE2] bg-white px-2 py-0.5 text-[11px] font-semibold text-[#0A8F5C] hover:bg-[#ECF7F1] dark:border-[#1E332B] dark:bg-[#121F1A]"
        >
          <Pencil class="h-3 w-3" />
          Edit
        </button>
        <button
          type="button"
          @click="deleteNode()"
          title="Delete diagram"
          class="rounded-md p-1 text-red-600 hover:bg-red-50 dark:text-red-400 dark:hover:bg-red-950/40"
        >
          <Trash2 class="h-3.5 w-3.5" />
        </button>
      </div>
    </div>

    <div
      @dblclick="editDiagram"
      class="cursor-pointer p-4 flex justify-center overflow-x-auto bg-white dark:bg-[#0F1B17]"
    >
      <div v-if="renderError" class="text-xs text-red-600 dark:text-red-400">
        {{ renderError }}
      </div>
      <div v-else-if="kind === 'workflow'" ref="svgMountRef" class="myflo-diagram-card w-full flex justify-center"></div>
      <div v-else-if="kind === 'chart'" class="relative h-64 w-full max-w-xl">
        <canvas ref="chartCanvasRef" aria-label="Embedded data chart"></canvas>
      </div>
      <div v-else ref="mermaidMountRef" class="myflo-diagram-card w-full flex justify-center"></div>
    </div>
  </NodeViewWrapper>
</template>

<script setup>
// Gene - Dec, 17, 2026: Render live workflow, chart, or Mermaid diagram preview inside TipTap editor
import { NodeViewWrapper, nodeViewProps } from '@tiptap/vue-3'
import { Pencil, Trash2 } from 'lucide-vue-next'
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useUiStore } from '@/stores/ui'
import {
  parseChartSpec,
  parseWorkflowSpec,
  renderChartToCanvas,
  renderWorkflowSvgElement
} from '@/utils/workflowModel'

const props = defineProps(nodeViewProps)
const ui = useUiStore()

const svgMountRef = ref(null)
const chartCanvasRef = ref(null)
const mermaidMountRef = ref(null)
const renderError = ref('')
let chartInstance = null

const kind = computed(() => {
  const k = String(props.node?.attrs?.kind || 'workflow').toLowerCase()
  return ['workflow', 'chart', 'mermaid'].includes(k) ? k : 'workflow'
})

const kindLabel = computed(() => {
  if (kind.value === 'chart') return 'Chart'
  if (kind.value === 'mermaid') return 'Mermaid'
  return 'Workflow'
})

const diagramTitle = computed(() => {
  const raw = String(props.node?.attrs?.code || '')
  if (kind.value === 'workflow') {
    const res = parseWorkflowSpec(raw)
    if (res.ok && res.spec.title) return res.spec.title
    return 'Workflow Diagram'
  }
  if (kind.value === 'chart') {
    const res = parseChartSpec(raw)
    if (res.ok && res.spec.title) return res.spec.title
    return 'Data Chart'
  }
  return 'Mermaid Diagram'
})

function editDiagram() {
  props.extension?.options?.onEdit?.({
    getPos: props.getPos,
    kind: kind.value,
    code: String(props.node?.attrs?.code || '')
  })
}

async function renderDiagram() {
  await nextTick()
  renderError.value = ''
  if (chartInstance) {
    chartInstance.destroy()
    chartInstance = null
  }

  const rawCode = String(props.node?.attrs?.code || '')
  if (kind.value === 'workflow') {
    const el = svgMountRef.value
    if (!el) return
    el.textContent = ''
    const parsed = parseWorkflowSpec(rawCode)
    if (!parsed.ok) {
      renderError.value = parsed.error
      return
    }
    const svg = renderWorkflowSvgElement(parsed.spec, { dark: ui.dark, padding: 24 })
    el.appendChild(svg)
    return
  }

  if (kind.value === 'chart') {
    if (!chartCanvasRef.value) return
    const parsed = parseChartSpec(rawCode)
    if (!parsed.ok) {
      renderError.value = parsed.error
      return
    }
    try {
      chartInstance = await renderChartToCanvas(chartCanvasRef.value, parsed.spec, { dark: ui.dark })
    } catch (err) {
      renderError.value = err?.message || 'Unable to render chart'
    }
    return
  }

  const el = mermaidMountRef.value
  if (!el) return
  el.textContent = ''
  if (!rawCode.trim()) return
  try {
    const { default: mermaid } = await import('mermaid')
    mermaid.initialize({
      startOnLoad: false,
      securityLevel: 'strict',
      theme: ui.dark ? 'dark' : 'default',
      themeVariables: { primaryColor: '#ECF7F1', primaryBorderColor: '#0A8F5C' }
    })
    const { svg } = await mermaid.render(`mmd-ed-${Math.random().toString(36).slice(2, 9)}`, rawCode)
    el.innerHTML = svg
  } catch (err) {
    renderError.value = err?.message || 'Invalid Mermaid syntax'
  }
}

watch(
  [() => props.node?.attrs?.kind, () => props.node?.attrs?.code, () => ui.dark],
  () => {
    renderDiagram()
  }
)

onMounted(renderDiagram)

onBeforeUnmount(() => {
  if (chartInstance) {
    chartInstance.destroy()
    chartInstance = null
  }
})
</script>
