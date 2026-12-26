<!-- Gene - Dec 12, 2026: Revision history viewer with line diff and one-click rollback -->
<template>
  <Teleport to="body">
    <div class="fixed inset-0 z-[75] flex items-center justify-center bg-black/55 p-4 backdrop-blur-sm" @click.self="$emit('close')">
      <div role="dialog" aria-modal="true" aria-label="Revision History and Rollback" class="flex h-[82vh] w-full max-w-5xl flex-col overflow-hidden rounded-2xl border border-[#DCEAE2] bg-white shadow-2xl dark:border-[#1E332B] dark:bg-[#121F1A]">
        <div class="flex items-center justify-between border-b border-[#E2EDE7] px-5 py-3.5 dark:border-[#1E332B]">
          <div>
            <h3 class="text-base font-bold">Revision History &amp; Rollback</h3>
            <p class="text-xs text-[#4B6359]">Compare any past snapshot against the current Markdown and roll back in one click.</p>
          </div>
          <button type="button" @click="$emit('close')" class="rounded-lg p-1.5 text-[#4B6359] hover:bg-[#ECF7F1]">
            <X class="h-5 w-5" />
          </button>
        </div>

        <div class="flex flex-1 min-h-0">
          <!-- Left list -->
          <div class="w-72 shrink-0 overflow-y-auto border-r border-[#E2EDE7] p-3 space-y-1.5 dark:border-[#1E332B]">
            <button
              v-for="rev in revisions"
              :key="rev.id"
              type="button"
              @click="selectedRev = rev"
              class="w-full rounded-xl border p-3 text-left text-xs transition"
              :class="selectedRev?.id === rev.id
                ? 'border-[#0A8F5C] bg-[#ECF7F1] dark:bg-[#173026]'
                : 'border-transparent hover:bg-[#F6FAF8] dark:hover:bg-[#182922]'"
            >
              <div class="flex items-center justify-between">
                <span class="font-bold text-[#0A8F5C]">Rev #{{ rev.revision_number }}</span>
                <span class="rounded bg-slate-200/70 px-1.5 py-0.5 text-[10px] uppercase dark:bg-slate-800">{{ rev.change_source }}</span>
              </div>
              <div class="mt-1 font-medium text-[#10221B] dark:text-[#EDF5F0] truncate">{{ rev.change_note || 'Saved' }}</div>
              <div class="mt-0.5 text-[11px] text-[#4B6359]">{{ rev.author_name || 'System' }} &bull; {{ rev.created_at.slice(0, 16).replace('T', ' ') }}</div>
            </button>
          </div>

          <!-- Right Diff -->
          <div class="flex-1 flex flex-col min-w-0 p-4 overflow-y-auto">
            <div v-if="selectedRev" class="space-y-3">
              <div class="flex items-center justify-between">
                <div class="text-sm font-bold">Diff: Rev #{{ selectedRev.revision_number }} &rarr; Current Draft</div>
                <button type="button" @click="$emit('rollback', selectedRev.id)" class="myflo-btn-primary !py-1.5 !text-xs">
                  Restore Rev #{{ selectedRev.revision_number }}
                </button>
              </div>
              <pre class="rounded-xl border border-[#E2EDE7] bg-[#0B1411] p-4 font-mono text-xs leading-relaxed overflow-x-auto text-slate-100"><template v-for="(part, idx) in diffParts" :key="idx"><span :class="part.added ? 'bg-emerald-900/60 text-emerald-200 block' : part.removed ? 'bg-red-900/60 text-red-200 block' : 'text-slate-300'">{{ part.value }}</span></template></pre>
            </div>
            <div v-else class="py-12 text-center text-sm text-[#4B6359]">Select a revision to inspect changes.</div>
          </div>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
// Gene - Dec 12, 2026: Line diff computation using diff package
import { diffLines } from 'diff'
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { X } from 'lucide-vue-next'
import { apiRequest } from '@/services/api'

const props = defineProps({
  articleId: { type: Number, required: true },
  currentMd: { type: String, default: '' }
})
const emit = defineEmits(['close', 'rollback'])

const revisions = ref([])
const selectedRev = ref(null)

const diffParts = computed(() => {
  if (!selectedRev.value) return []
  return diffLines(selectedRev.value.content_md || '', props.currentMd || '')
})

function handleEscape(e) {
  if (e.key === 'Escape') emit('close')
}

onMounted(async () => {
  window.addEventListener('keydown', handleEscape)
  try {
    const res = await apiRequest(`/api/v1/articles/${props.articleId}/revisions`)
    revisions.value = res.items || []
    if (revisions.value.length) selectedRev.value = revisions.value[0]
  } catch {
    revisions.value = []
  }
})

onBeforeUnmount(() => window.removeEventListener('keydown', handleEscape))
</script>
