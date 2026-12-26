<!-- Gene - Dec 26, 2026: Slide-over Studio Background Jobs Activity Drawer with live progress and cancellation -->
<template>
  <Teleport to="body">
    <div
      v-if="jobsStore.drawerOpen"
      class="fixed inset-0 z-[95] flex justify-end bg-black/50 backdrop-blur-sm"
      @click.self="jobsStore.closeDrawer()"
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Background Jobs Activity"
        class="flex h-full w-full max-w-md flex-col border-l border-[#DCEAE2] bg-white shadow-2xl dark:border-[#1E332B] dark:bg-[#121F1A]"
      >
        <div class="flex items-center justify-between gap-3 border-b border-[#E2EDE7] px-5 py-4 dark:border-[#1E332B]">
          <div>
            <h2 class="flex items-center gap-2 text-base font-bold text-[#10221B] dark:text-[#EDF5F0]">
              <Activity class="h-4 w-4 text-[#0A8F5C]" />
              Background Jobs
            </h2>
            <p class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
              Live progress for document imports, uniPaaS scans, and SQL metadata syncs.
            </p>
          </div>
          <div class="flex items-center gap-1.5">
            <button
              type="button"
              @click="jobsStore.loadJobs()"
              :disabled="jobsStore.loading"
              aria-label="Refresh background jobs"
              title="Refresh jobs"
              class="rounded-lg p-1.5 text-[#4B6359] hover:bg-[#ECF7F1] dark:text-[#98B3A7] dark:hover:bg-[#172821]"
            >
              <RefreshCw class="h-4 w-4" :class="{ 'animate-spin text-[#0A8F5C]': jobsStore.loading }" />
            </button>
            <button
              type="button"
              @click="jobsStore.closeDrawer()"
              aria-label="Close background jobs drawer"
              class="rounded-lg p-1.5 text-[#4B6359] hover:bg-[#ECF7F1] dark:text-[#98B3A7] dark:hover:bg-[#172821]"
            >
              <X class="h-4 w-4" />
            </button>
          </div>
        </div>

        <div class="flex-1 overflow-y-auto p-4 space-y-3 text-xs">
          <div v-if="jobsStore.loading && jobsStore.jobs.length === 0" class="py-10 text-center text-[#4B6359] dark:text-[#98B3A7]">
            Loading background jobs...
          </div>
          <div
            v-else-if="jobsStore.jobs.length === 0"
            class="rounded-2xl border border-dashed border-[#DCEAE2] p-8 text-center text-[#4B6359] dark:border-[#1E332B] dark:text-[#98B3A7]"
          >
            No background jobs recorded yet.
          </div>

          <div
            v-for="job in jobsStore.jobs"
            :key="job.id"
            class="rounded-2xl border border-[#E2EDE7] bg-[#F6FAF8]/70 p-3.5 space-y-2 dark:border-[#1E332B] dark:bg-[#0B1411]"
          >
            <div class="flex items-start justify-between gap-2">
              <div class="min-w-0">
                <div class="truncate font-bold text-[#10221B] dark:text-[#EDF5F0]">
                  {{ job.title || job.job_type }}
                </div>
                <div class="mt-0.5 text-[10px] font-mono text-[#4B6359] dark:text-[#98B3A7]">
                  {{ job.job_type }} &bull; {{ (job.created_at || '').slice(0, 19).replace('T', ' ') }} UTC
                </div>
              </div>
              <span
                class="shrink-0 rounded-full px-2 py-0.5 text-[10px] font-bold uppercase"
                :class="statusBadgeClass(job.status)"
              >
                {{ job.status }}
              </span>
            </div>

            <div v-if="job.status === 'queued' || job.status === 'running'" class="space-y-1">
              <div class="flex items-center justify-between text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
                <span class="truncate">{{ job.message || job.stage || 'Running...' }}</span>
                <span class="font-mono font-semibold">{{ job.progress_pct ?? 0 }}%</span>
              </div>
              <div class="h-1.5 w-full overflow-hidden rounded-full bg-[#DCEAE2] dark:bg-[#1E332B]">
                <div
                  class="h-full rounded-full bg-[#0A8F5C] transition-all duration-300"
                  :style="{ width: `${Math.max(4, Number(job.progress_pct || 0))}%` }"
                ></div>
              </div>
              <div class="flex justify-end pt-1">
                <button
                  type="button"
                  :disabled="jobsStore.cancellingIds.has(job.id)"
                  @click="handleCancel(job)"
                  class="rounded-lg border border-red-200 bg-white px-2.5 py-1 text-[11px] font-semibold text-red-700 hover:bg-red-50 disabled:opacity-50 dark:border-red-900/60 dark:bg-[#121F1A] dark:text-red-300"
                >
                  {{ jobsStore.cancellingIds.has(job.id) ? 'Cancelling...' : 'Cancel Job' }}
                </button>
              </div>
            </div>

            <div
              v-else-if="job.status === 'failed'"
              class="rounded-lg border border-red-200 bg-red-50 px-2.5 py-1.5 text-[11px] text-red-700 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-300"
            >
              {{ job.error_text || job.message || 'Job failed' }}
            </div>

            <div v-else class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
              {{ job.message || 'Completed successfully' }}
            </div>
          </div>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
// Gene - Dec 26, 2026: Background jobs drawer controller with Escape close and cancel notifications
import { Activity, RefreshCw, X } from 'lucide-vue-next'
import { onBeforeUnmount, onMounted } from 'vue'
import { useJobsStore } from '@/stores/jobs'
import { useUiStore } from '@/stores/ui'

const jobsStore = useJobsStore()
const ui = useUiStore()

function statusBadgeClass(status) {
  if (status === 'succeeded') {
    return 'bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]'
  }
  if (status === 'failed') {
    return 'bg-red-100 text-red-700 dark:bg-red-950/60 dark:text-red-300'
  }
  return 'bg-sky-100 text-sky-700 dark:bg-sky-950/60 dark:text-sky-300'
}

async function handleCancel(job) {
  try {
    await jobsStore.cancelJob(job.id)
    ui.notify(`Cancelled "${job.title || job.job_type}"`, 'info')
  } catch (err) {
    ui.notify(err?.message || 'Unable to cancel job', 'error')
  }
}

function handleEscape(e) {
  if (e.key === 'Escape' && jobsStore.drawerOpen) {
    jobsStore.closeDrawer()
  }
}

onMounted(() => window.addEventListener('keydown', handleEscape))
onBeforeUnmount(() => window.removeEventListener('keydown', handleEscape))
</script>
