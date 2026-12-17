<!-- Gene - Dec, 17, 2026: Lightweight live preview thumbnail for workflow SVGs, charts, and Mermaid blocks -->
<template>
  <div
    class="relative flex w-full items-center justify-center overflow-hidden bg-[#F6FAF8] dark:bg-[#0B1411]"
    :class="heightClass"
  >
    <div
      v-if="kind === 'workflow'"
      ref="svgMountRef"
      class="flex h-full w-full items-center justify-center p-2"
    ></div>

    <div
      v-else-if="kind === 'chart'"
      class="relative h-full w-full p-3"
    >
      <canvas ref="chartCanvasRef" aria-label="Chart thumbnail preview"></canvas>
    </div>

    <div
      v-else
      ref="mermaidMountRef"
      class="flex h-full w-full items-center justify-center overflow-hidden p-2 text-xs text-[#4B6359] dark:text-[#98B3A7]"
    ></div>

    <div
      v-if="fallbackText"
      class="pointer-events-none absolute inset-0 flex flex-col items-center justify-center gap-1.5 bg-[#F6FAF8]/95 px-4 text-center dark:bg-[#0B1411]/95"
    >
      <GitBranch class="h-5 w-5 text-[#0A8F5C]" />
      <span class="line-clamp-2 font-mono text-[11px] text-[#4B6359] dark:text-[#98B3A7]">{{ fallbackText }}</span>
    </div>
  </div>
</template>

<script setup>
import { GitBranch } from 'lucide-vue-next'
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useUiStore } from '@/stores/ui'
import {
  parseChartSpec,
  parseWorkflowSpec,
  renderChartToCanvas,
  renderWorkflowSvgElement
} from '@/utils/workflowModel'

const props = defineProps({
  kind: { type: String, default: 'workflow' },
  code: { type: String, default: '' },
  heightClass: { type: String, default: 'h-44' }
})

const ui = useUiStore()
const svgMountRef = ref(null)
const chartCanvasRef = ref(null)
const mermaidMountRef = ref(null)
const fallbackText = ref('')
let chartInstance = null
let renderSeq = 0

async function renderPreview() {
  const seq = ++renderSeq
  await nextTick()
  if (seq !== renderSeq) return

  fallbackText.value = ''
  if (chartInstance) {
    chartInstance.destroy()
    chartInstance = null
  }

  const rawCode = String(props.code || '')
  if (!rawCode.trim()) {
    fallbackText.value = 'No diagram preview yet'
    return
  }

  if (props.kind === 'workflow') {
    const el = svgMountRef.value
    if (!el) return
    el.textContent = ''
    const parsed = parseWorkflowSpec(rawCode)
    if (!parsed.ok) {
      fallbackText.value = 'Workflow preview unavailable'
      return
    }
    const svg = renderWorkflowSvgElement(parsed.spec, { dark: ui.dark, padding: 20, includeBackground: true })
    svg.style.width = '100%'
    svg.style.height = '100%'
    svg.setAttribute('preserveAspectRatio', 'xMidYMid meet')
    el.appendChild(svg)
    return
  }

  if (props.kind === 'chart') {
    if (!chartCanvasRef.value) return
    const parsed = parseChartSpec(rawCode)
    if (!parsed.ok) {
      fallbackText.value = 'Chart preview unavailable'
      return
    }
    try {
      const inst = await renderChartToCanvas(chartCanvasRef.value, parsed.spec, { dark: ui.dark, animation: false })
      if (seq !== renderSeq) {
        inst?.destroy()
        return
      }
      chartInstance = inst
    } catch {
      fallbackText.value = parsed.spec.title || 'Data Chart'
    }
    return
  }

  const el = mermaidMountRef.value
  if (!el) return
  el.textContent = ''
  try {
    const { default: mermaid } = await import('mermaid')
    mermaid.initialize({
      startOnLoad: false,
      securityLevel: 'strict',
      theme: ui.dark ? 'dark' : 'default',
      themeVariables: { primaryColor: '#ECF7F1', primaryBorderColor: '#0A8F5C' }
    })
    const { svg } = await mermaid.render(`mmd-thumb-${Math.random().toString(36).slice(2, 9)}`, rawCode)
    if (seq !== renderSeq) return
    const doc = new DOMParser().parseFromString(svg, 'image/svg+xml')
    const svgEl = doc.documentElement
    if (svgEl && svgEl.nodeName.toLowerCase() === 'svg') {
      svgEl.style.width = '100%'
      svgEl.style.height = '100%'
      svgEl.style.maxHeight = '100%'
      svgEl.setAttribute('preserveAspectRatio', 'xMidYMid meet')
      el.appendChild(document.importNode(svgEl, true))
    } else {
      fallbackText.value = rawCode.split(/\r?\n/)[0] || 'Mermaid Diagram'
    }
  } catch {
    fallbackText.value = rawCode.split(/\r?\n/)[0] || 'Mermaid Diagram'
  }
}

watch(() => [props.kind, props.code, ui.dark], () => {
  renderPreview()
})

onMounted(renderPreview)

onBeforeUnmount(() => {
  renderSeq++
  if (chartInstance) {
    chartInstance.destroy()
    chartInstance = null
  }
})
</script>
