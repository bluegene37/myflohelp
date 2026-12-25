<!-- Gene - Dec, 16, 2026: Reusable tree-shaken Chart.js wrapper for Authoring Studio dashboard -->
<template>
  <!-- <div class="relative w-full" :class="heightClass"> -->
  <!-- Gene - Dec, 25, 2026: keep Chart.js canvases from forcing horizontal overflow on narrow mobile screens -->
  <div class="relative w-full min-w-0 overflow-hidden" :class="heightClass">
    <canvas ref="canvasEl" :aria-label="ariaLabel" role="img"></canvas>
    <slot />
  </div>
</template>

<script setup>
import { onBeforeUnmount, onMounted, ref, toRaw, watch } from 'vue'
// Gene - Dec, 22, 2026: register pie, polar area, and radar chart types
// import {
//   ArcElement,
//   BarController,
//   BarElement,
//   CategoryScale,
//   Chart,
//   DoughnutController,
//   Filler,
//   Legend,
//   LinearScale,
//   LineController,
//   LineElement,
//   PointElement,
//   Tooltip
// } from 'chart.js'
//
// Chart.register(
//   LineController,
//   BarController,
//   DoughnutController,
//   LineElement,
//   BarElement,
//   ArcElement,
//   PointElement,
//   CategoryScale,
//   LinearScale,
//   Filler,
//   Tooltip,
//   Legend
// )
import {
  ArcElement,
  BarController,
  BarElement,
  CategoryScale,
  Chart,
  DoughnutController,
  Filler,
  Legend,
  LinearScale,
  LineController,
  LineElement,
  PieController,
  PointElement,
  PolarAreaController,
  RadarController,
  RadialLinearScale,
  Tooltip
} from 'chart.js'

Chart.register(
  LineController,
  BarController,
  DoughnutController,
  PieController,
  PolarAreaController,
  RadarController,
  LineElement,
  BarElement,
  ArcElement,
  PointElement,
  CategoryScale,
  LinearScale,
  RadialLinearScale,
  Filler,
  Tooltip,
  Legend
)

const props = defineProps({
  type: { type: String, required: true },
  data: { type: Object, required: true },
  options: { type: Object, default: () => ({}) },
  heightClass: { type: String, default: 'h-64' },
  ariaLabel: { type: String, default: 'Dashboard chart' }
})

const emit = defineEmits(['element-click'])

const canvasEl = ref(null)
let chartInstance = null
let activeIndexAxis = null

// Clone Vue reactive objects into plain JS values so Chart.js internal mutations do not touch proxies
function cloneConfig(value) {
  const raw = toRaw(value)
  if (raw === null || typeof raw !== 'object') {
    return raw
  }
  if (Array.isArray(raw)) {
    return raw.map((item) => cloneConfig(item))
  }
  if (Object.getPrototypeOf(raw) !== Object.prototype) {
    return raw
  }
  const copy = {}
  for (const [k, v] of Object.entries(raw)) {
    copy[k] = cloneConfig(v)
  }
  return copy
}

function prepareOptions(rawOptions) {
  const next = cloneConfig(rawOptions || {})
  if (next.responsive === undefined) next.responsive = true
  if (next.maintainAspectRatio === undefined) next.maintainAspectRatio = false

  const userOnClick = next.onClick
  next.onClick = (event, elements, chart) => {
    if (typeof userOnClick === 'function') {
      userOnClick(event, elements, chart)
    }
    if (elements && elements.length > 0) {
      emit('element-click', {
        datasetIndex: elements[0].datasetIndex,
        index: elements[0].index
      })
    }
  }
  return next
}

function mountChart() {
  if (!canvasEl.value) return
  if (chartInstance) {
    chartInstance.destroy()
    chartInstance = null
  }
  const nextData = cloneConfig(props.data)
  const nextOptions = prepareOptions(props.options)
  activeIndexAxis = nextOptions.indexAxis || 'x'

  chartInstance = new Chart(canvasEl.value.getContext('2d'), {
    type: props.type,
    data: nextData,
    options: nextOptions
  })
}

watch(
  [() => props.type, () => props.data, () => props.options],
  () => {
    if (!canvasEl.value) return
    const nextAxis = props.options?.indexAxis || 'x'
    if (!chartInstance || chartInstance.config.type !== props.type || activeIndexAxis !== nextAxis) {
      mountChart()
      return
    }
    chartInstance.data = cloneConfig(props.data)
    chartInstance.options = prepareOptions(props.options)
    chartInstance.update()
  },
  { deep: true }
)

onMounted(() => {
  mountChart()
})

onBeforeUnmount(() => {
  if (chartInstance) {
    chartInstance.destroy()
    chartInstance = null
  }
})
</script>
