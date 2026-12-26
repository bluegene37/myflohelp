<!-- Gene - Dec, 16, 2026: Modal template picker for starting new guides from built-in or custom templates -->
<template>
  <Teleport to="body">
    <div
      class="fixed inset-0 z-[75] flex items-center justify-center bg-black/55 p-4 backdrop-blur-sm"
      @click.self="$emit('close')"
    >
      <div role="dialog" aria-modal="true" aria-label="Choose a Guide Template" class="flex max-h-[85vh] w-full max-w-4xl flex-col overflow-hidden rounded-2xl border border-[#DCEAE2] bg-white shadow-2xl dark:border-[#1E332B] dark:bg-[#121F1A]">
        <div class="flex items-center justify-between border-b border-[#E2EDE7] px-5 py-3.5 dark:border-[#1E332B]">
          <div>
            <h3 class="text-base font-bold text-[#10221B] dark:text-[#EDF5F0]">Choose a Guide Template</h3>
            <p class="text-xs text-[#4B6359] dark:text-[#98B3A7]">Start from a structured myFLO template or begin with a blank guide.</p>
          </div>
          <button type="button" @click="$emit('close')" class="rounded-lg p-1.5 text-[#4B6359] hover:bg-[#ECF7F1] dark:text-[#98B3A7]">
            <X class="h-4 w-4" />
          </button>
        </div>

        <div class="border-b border-[#E2EDE7] bg-[#F6FAF8] px-5 py-2.5 dark:border-[#1E332B] dark:bg-[#0B1411]">
          <input
            v-model="q"
            type="text"
            placeholder="Filter templates by name, doc type, or tag..."
            class="w-full rounded-lg border border-[#DCEAE2] bg-white px-3 py-1.5 text-xs focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#121F1A]"
          />
        </div>

        <div class="flex-1 overflow-y-auto p-5">
          <div v-if="loading" class="py-10 text-center text-xs text-[#4B6359]">Loading templates...</div>
          <div v-else class="grid gap-4 sm:grid-cols-2">
            <!-- Blank Starter -->
            <button
              type="button"
              @click="$emit('select', null)"
              class="flex flex-col justify-between rounded-xl border-2 border-dashed border-[#CBE5D6] bg-[#F6FAF8] p-4 text-left transition hover:border-[#0A8F5C] hover:bg-[#ECF7F1]/70 dark:border-[#1E332B] dark:bg-[#0B1411]"
            >
              <div>
                <div class="flex items-center gap-2 text-sm font-bold text-[#0A8F5C]">
                  <FilePlus2 class="h-4 w-4" />
                  Blank Guide
                </div>
                <p class="mt-1 text-xs text-[#4B6359] dark:text-[#98B3A7]">
                  Start from an empty canvas with default metadata.
                </p>
              </div>
              <span class="mt-3 text-[11px] font-semibold text-[#0A8F5C]">Start blank &rarr;</span>
            </button>

            <!-- Templates -->
            <button
              v-for="tpl in filteredTemplates"
              :key="tpl.id"
              type="button"
              @click="$emit('select', tpl)"
              class="flex flex-col justify-between rounded-xl border border-[#DCEAE2] bg-white p-4 text-left transition hover:border-[#0A8F5C] hover:shadow-sm dark:border-[#1E332B] dark:bg-[#0B1411]"
            >
              <div>
                <div class="flex items-start justify-between gap-2">
                  <div class="flex items-center gap-2 text-sm font-bold text-[#10221B] dark:text-[#EDF5F0]">
                    <FileText class="h-4 w-4 shrink-0 text-[#0A8F5C]" />
                    <span>{{ tpl.name }}</span>
                  </div>
                  <span
                    class="shrink-0 rounded-full px-2 py-0.5 text-[10px] font-bold uppercase"
                    :class="tpl.is_builtin ? 'bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#52B667]' : 'bg-blue-100 text-blue-800 dark:bg-blue-950 dark:text-blue-200'"
                  >
                    {{ tpl.is_builtin ? 'Built-in' : 'Custom' }}
                  </span>
                </div>
                <p class="mt-1 text-xs text-[#4B6359] dark:text-[#98B3A7]">{{ tpl.description }}</p>
              </div>
              <div class="mt-3 flex flex-wrap items-center gap-1.5 text-[10px] font-semibold uppercase">
                <span class="rounded bg-slate-100 px-1.5 py-0.5 text-slate-700 dark:bg-slate-800 dark:text-slate-200">
                  {{ tpl.doc_type.replace('_', ' ') }}
                </span>
                <span class="rounded bg-amber-100 px-1.5 py-0.5 text-amber-800 dark:bg-amber-950 dark:text-amber-300">
                  {{ tpl.audience }}
                </span>
              </div>
            </button>
          </div>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
// Gene - Dec, 16, 2026: Fetch and filter article templates for the picker modal
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { FilePlus2, FileText, X } from 'lucide-vue-next'
import { apiRequest } from '@/services/api'

const emit = defineEmits(['close', 'select'])

const templates = ref([])
const loading = ref(true)
const q = ref('')

const filteredTemplates = computed(() => {
  const needle = q.value.trim().toLowerCase()
  if (!needle) return templates.value
  return templates.value.filter((t) =>
    `${t.name} ${t.description} ${t.doc_type} ${(t.tags || []).join(' ')}`.toLowerCase().includes(needle)
  )
})

function handleEscape(e) {
  if (e.key === 'Escape') emit('close')
}

onMounted(async () => {
  window.addEventListener('keydown', handleEscape)
  try {
    const res = await apiRequest('/api/v1/templates?kind=article')
    templates.value = res.items || []
  } catch {
    templates.value = []
  } finally {
    loading.value = false
  }
})

onBeforeUnmount(() => window.removeEventListener('keydown', handleEscape))
</script>
