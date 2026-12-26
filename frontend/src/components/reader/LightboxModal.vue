<!-- Gene - Dec 12, 2026: Click-to-zoom screenshot lightbox modal -->
<!-- Gene - Dec, 16, 2026: Upgraded lightbox with zoom, pan, gallery navigation, and image download -->
<template>
  <Teleport to="body">
    <div
      role="dialog"
      aria-modal="true"
      :aria-label="activeImage.caption || 'Screenshot Preview'"
      class="fixed inset-0 z-[80] flex flex-col bg-black/90 backdrop-blur-sm select-none"
      @click.self="$emit('close')"
    >
      <!-- Top Controls Bar -->
      <div class="flex items-center justify-between gap-3 border-b border-white/10 bg-black/40 px-4 py-2.5 text-white">
        <div class="flex items-center gap-3 min-w-0">
          <span v-if="gallery.length > 1" class="rounded-full bg-white/15 px-2.5 py-0.5 font-mono text-xs font-semibold">
            {{ activeIndex + 1 }} / {{ gallery.length }}
          </span>
          <span class="truncate text-xs text-white/80">{{ activeImage.caption || 'Screenshot Preview' }}</span>
        </div>

        <div class="flex items-center gap-1.5 shrink-0">
          <button
            type="button"
            @click="adjustZoom(-0.25)"
            title="Zoom out (-)"
            class="rounded-lg bg-white/10 p-1.5 hover:bg-white/20 disabled:opacity-40"
            :disabled="zoom <= 0.5"
          >
            <ZoomOut class="h-4 w-4" />
          </button>
          <span class="min-w-[48px] text-center font-mono text-xs">{{ Math.round(zoom * 100) }}%</span>
          <button
            type="button"
            @click="adjustZoom(0.25)"
            title="Zoom in (+)"
            class="rounded-lg bg-white/10 p-1.5 hover:bg-white/20 disabled:opacity-40"
            :disabled="zoom >= 4"
          >
            <ZoomIn class="h-4 w-4" />
          </button>
          <button
            type="button"
            @click="resetView"
            title="Reset zoom (0)"
            class="rounded-lg bg-white/10 px-2 py-1 text-xs font-medium hover:bg-white/20"
          >
            <RotateCcw class="h-3.5 w-3.5 inline mr-1" />
            Fit
          </button>
          <a
            :href="activeImage.src"
            download
            title="Download image"
            class="rounded-lg bg-white/10 p-1.5 hover:bg-white/20"
          >
            <Download class="h-4 w-4" />
          </a>
          <button
            type="button"
            @click="$emit('close')"
            title="Close (Esc)"
            class="ml-1 rounded-lg bg-white/15 p-1.5 hover:bg-white/25"
          >
            <X class="h-5 w-5" />
          </button>
        </div>
      </div>

      <!-- Main Image Viewport -->
      <div
        class="relative flex-1 flex items-center justify-center overflow-hidden p-4"
        @click.self="$emit('close')"
        @wheel.prevent="onWheel"
        @pointermove="onPointerMove"
        @pointerup="stopPan"
        @pointercancel="stopPan"
      >
        <button
          v-if="gallery.length > 1"
          type="button"
          @click.stop="step(-1)"
          title="Previous image (Left arrow)"
          class="absolute left-3 z-10 rounded-full bg-black/55 p-2.5 text-white border border-white/15 hover:bg-black/80"
        >
          <ChevronLeft class="h-6 w-6" />
        </button>

        <img
          :src="activeImage.src"
          :alt="activeImage.caption"
          draggable="false"
          @dblclick="toggleDoubleZoom"
          @pointerdown="startPan"
          :style="imgStyle"
          class="max-h-[82vh] max-w-[90vw] rounded-xl border border-white/20 shadow-2xl transition-transform duration-75"
          :class="zoom > 1 ? (dragging ? 'cursor-grabbing' : 'cursor-grab') : 'cursor-zoom-in'"
        />

        <button
          v-if="gallery.length > 1"
          type="button"
          @click.stop="step(1)"
          title="Next image (Right arrow)"
          class="absolute right-3 z-10 rounded-full bg-black/55 p-2.5 text-white border border-white/15 hover:bg-black/80"
        >
          <ChevronRight class="h-6 w-6" />
        </button>
      </div>

      <div v-if="activeImage.caption" class="border-t border-white/10 bg-black/40 px-4 py-2.5 text-center text-xs text-white/90">
        {{ activeImage.caption }}
      </div>
    </div>
  </Teleport>
</template>

<script setup>
// Gene - Dec 12, 2026: Lightbox keyboard escape handling
// Gene - Dec, 16, 2026: Gallery navigation, zoom/pan state, and keyboard shortcuts
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { ChevronLeft, ChevronRight, Download, RotateCcw, X, ZoomIn, ZoomOut } from 'lucide-vue-next'

const props = defineProps({
  src: { type: String, default: '' },
  caption: { type: String, default: '' },
  images: { type: Array, default: () => [] },
  initialIndex: { type: Number, default: 0 }
})
const emit = defineEmits(['close'])

const activeIndex = ref(props.initialIndex || 0)
const zoom = ref(1)
const panX = ref(0)
const panY = ref(0)
const dragging = ref(false)
let dragStartX = 0
let dragStartY = 0
let startPanX = 0
let startPanY = 0

const gallery = computed(() => {
  if (props.images && props.images.length > 0) return props.images
  return props.src ? [{ src: props.src, caption: props.caption }] : []
})

const activeImage = computed(() => gallery.value[activeIndex.value] || { src: props.src, caption: props.caption })

const imgStyle = computed(() => ({
  transform: `translate3d(${panX.value}px, ${panY.value}px, 0) scale(${zoom.value})`
}))

function resetView() {
  zoom.value = 1
  panX.value = 0
  panY.value = 0
}

function adjustZoom(delta) {
  const next = Math.min(4, Math.max(0.5, Number((zoom.value + delta).toFixed(2))))
  zoom.value = next
  if (next <= 1) {
    panX.value = 0
    panY.value = 0
  }
}

function toggleDoubleZoom() {
  if (zoom.value > 1.1) {
    resetView()
  } else {
    zoom.value = 2
  }
}

function step(delta) {
  if (gallery.value.length <= 1) return
  activeIndex.value = (activeIndex.value + delta + gallery.value.length) % gallery.value.length
  resetView()
}

function onWheel(e) {
  adjustZoom(e.deltaY < 0 ? 0.2 : -0.2)
}

function startPan(e) {
  if (zoom.value <= 1) return
  dragging.value = true
  dragStartX = e.clientX
  dragStartY = e.clientY
  startPanX = panX.value
  startPanY = panY.value
}

function onPointerMove(e) {
  if (!dragging.value) return
  panX.value = startPanX + (e.clientX - dragStartX)
  panY.value = startPanY + (e.clientY - dragStartY)
}

function stopPan() {
  dragging.value = false
}

function onKey(e) {
  if (e.key === 'Escape') emit('close')
  else if (e.key === 'ArrowLeft') step(-1)
  else if (e.key === 'ArrowRight') step(1)
  else if (e.key === '+' || e.key === '=') adjustZoom(0.25)
  else if (e.key === '-') adjustZoom(-0.25)
  else if (e.key === '0') resetView()
}

watch(() => props.initialIndex, (idx) => {
  activeIndex.value = idx || 0
  resetView()
})

onMounted(() => window.addEventListener('keydown', onKey))
onBeforeUnmount(() => window.removeEventListener('keydown', onKey))
</script>
