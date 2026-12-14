<!-- Gene - Dec 12, 2026: Click-to-zoom screenshot lightbox modal -->
<template>
  <Teleport to="body">
    <div
      class="fixed inset-0 z-[80] flex flex-col items-center justify-center bg-black/85 p-4 backdrop-blur-sm"
      @click.self="$emit('close')"
    >
      <button
        type="button"
        @click="$emit('close')"
        class="absolute right-4 top-4 rounded-full bg-white/15 p-2 text-white hover:bg-white/25"
      >
        <X class="h-6 w-6" />
      </button>
      <img :src="src" :alt="caption" class="max-h-[85vh] max-w-[92vw] rounded-xl border border-white/20 shadow-2xl" />
      <p v-if="caption" class="mt-3 max-w-2xl text-center text-sm text-white/90">{{ caption }}</p>
    </div>
  </Teleport>
</template>

<script setup>
// Gene - Dec 12, 2026: Lightbox keyboard escape handling
import { onBeforeUnmount, onMounted } from 'vue'
import { X } from 'lucide-vue-next'

defineProps({
  src: { type: String, required: true },
  caption: { type: String, default: '' }
})
const emit = defineEmits(['close'])

function onKey(e) {
  if (e.key === 'Escape') emit('close')
}
onMounted(() => window.addEventListener('keydown', onKey))
onBeforeUnmount(() => window.removeEventListener('keydown', onKey))
</script>
