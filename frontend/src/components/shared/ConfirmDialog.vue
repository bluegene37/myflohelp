<!-- Gene - Dec 26, 2026: Accessible branded confirmation modal replacing native window.confirm() -->
<template>
  <Teleport to="body">
    <div
      v-if="ui.confirmState"
      class="fixed inset-0 z-[110] flex items-center justify-center bg-black/55 p-4 backdrop-blur-sm"
      @click.self="ui.resolveConfirm(false)"
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="myflo-confirm-title"
        aria-describedby="myflo-confirm-message"
        class="w-full max-w-md overflow-hidden rounded-2xl border border-[#DCEAE2] bg-white shadow-2xl dark:border-[#1E332B] dark:bg-[#121F1A]"
      >
        <div class="p-5 space-y-3">
          <div class="flex items-start gap-3">
            <span
              class="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl"
              :class="ui.confirmState.tone === 'danger'
                ? 'bg-red-50 text-red-600 dark:bg-red-950/60 dark:text-red-400'
                : ui.confirmState.tone === 'warning'
                  ? 'bg-amber-50 text-amber-600 dark:bg-amber-950/60 dark:text-amber-400'
                  : 'bg-[#ECF7F1] text-[#0A8F5C] dark:bg-[#173026] dark:text-[#72CA9B]'"
            >
              <AlertTriangle class="h-5 w-5" />
            </span>
            <div class="min-w-0 flex-1">
              <h3 id="myflo-confirm-title" class="text-base font-bold text-[#10221B] dark:text-[#EDF5F0]">
                {{ ui.confirmState.title }}
              </h3>
              <p id="myflo-confirm-message" class="mt-1 text-xs leading-relaxed text-[#4B6359] dark:text-[#98B3A7]">
                {{ ui.confirmState.message }}
              </p>
            </div>
          </div>
        </div>
        <div class="flex items-center justify-end gap-2 border-t border-[#E2EDE7] bg-[#F6FAF8] px-5 py-3 dark:border-[#1E332B] dark:bg-[#0B1411]">
          <button
            ref="cancelBtnRef"
            type="button"
            @click="ui.resolveConfirm(false)"
            class="myflo-btn-secondary !text-xs"
          >
            {{ ui.confirmState.cancelLabel }}
          </button>
          <button
            type="button"
            @click="ui.resolveConfirm(true)"
            :class="ui.confirmState.tone === 'danger'
              ? 'inline-flex items-center justify-center rounded-lg bg-red-600 px-4 py-2 text-xs font-semibold text-white shadow-sm transition hover:bg-red-700 focus:outline-none focus:ring-2 focus:ring-red-500/40'
              : 'myflo-btn-primary !text-xs'"
          >
            {{ ui.confirmState.confirmLabel }}
          </button>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
// Gene - Dec 26, 2026: Keyboard Escape handling and initial focus management for ConfirmDialog
import { AlertTriangle } from 'lucide-vue-next'
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useUiStore } from '@/stores/ui'

const ui = useUiStore()
const cancelBtnRef = ref(null)

function onKeydown(e) {
  if (!ui.confirmState) return
  if (e.key === 'Escape') {
    e.preventDefault()
    ui.resolveConfirm(false)
  }
}

watch(
  () => ui.confirmState,
  (val) => {
    if (val) {
      nextTick(() => cancelBtnRef.value?.focus?.())
    }
  }
)

onMounted(() => window.addEventListener('keydown', onKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown))
</script>
