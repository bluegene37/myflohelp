<!-- Gene - Dec 12, 2026: Staff Authoring Studio overview dashboard with KPIs, feedback, and unanswered queries -->
<template>
  <div class="space-y-6">
    <div class="flex flex-wrap items-center justify-between gap-4">
      <div>
        <h1 class="text-2xl font-extrabold text-[#10221B] dark:text-[#EDF5F0]">Authoring Studio Overview</h1>
        <p class="text-xs text-[#4B6359] dark:text-[#98B3A7]">Knowledge base health, archive triage status, screenshot deduplication, and user feedback.</p>
      </div>
      <div class="flex gap-2">
        <RouterLink to="/studio/import" class="myflo-btn-secondary">Bulk Upload Docs</RouterLink>
        <RouterLink to="/studio/editor" class="myflo-btn-primary">Create Guide</RouterLink>
      </div>
    </div>

    <!-- KPI Cards -->
    <div class="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
      <div class="rounded-2xl border border-[#E2EDE7] bg-white p-5 dark:border-[#1E332B] dark:bg-[#121F1A]">
        <div class="text-xs font-semibold text-[#4B6359]">Published Articles</div>
        <div class="mt-2 text-3xl font-extrabold text-[#0A8F5C]">{{ data.status_counts?.published || 0 }}</div>
        <div class="mt-1 text-[11px] text-[#4B6359]">
          Public: {{ data.audience_counts?.public || 0 }} &bull; Int: {{ data.audience_counts?.internal || 0 }} &bull; Dev: {{ data.audience_counts?.developer || 0 }}
        </div>
      </div>

      <RouterLink to="/studio/triage" class="rounded-2xl border border-[#E2EDE7] bg-white p-5 transition hover:border-[#0A8F5C] dark:border-[#1E332B] dark:bg-[#121F1A]">
        <div class="text-xs font-semibold text-[#4B6359]">Pending Import Triage</div>
        <div class="mt-2 text-3xl font-extrabold text-amber-600">{{ data.status_counts?.triage || 0 }}</div>
        <div class="mt-1 text-[11px] text-[#0A8F5C] font-semibold">Review duplicates &amp; publish &rarr;</div>
      </RouterLink>

      <div class="rounded-2xl border border-[#E2EDE7] bg-white p-5 dark:border-[#1E332B] dark:bg-[#121F1A]">
        <div class="text-xs font-semibold text-[#4B6359]">Deduplicated Screenshots</div>
        <div class="mt-2 text-3xl font-extrabold text-[#10221B] dark:text-[#EDF5F0]">{{ data.media?.unique_assets || 0 }}</div>
        <div class="mt-1 text-[11px] text-[#4B6359]">
          {{ ((data.media?.total_bytes || 0) / 1048576).toFixed(2) }} MB total ({{ data.media?.imported_image_refs || 0 }} doc refs)
        </div>
      </div>

      <div class="rounded-2xl border border-[#E2EDE7] bg-white p-5 dark:border-[#1E332B] dark:bg-[#121F1A]">
        <div class="text-xs font-semibold text-[#4B6359]">Reader Rating</div>
        <div class="mt-2 text-3xl font-extrabold text-[#0A8F5C]">
          {{ data.feedback?.avg_rating ? `${data.feedback.avg_rating} / 5` : '—' }}
        </div>
        <div class="mt-1 text-[11px] text-[#4B6359]">{{ data.feedback?.total || 0 }} total ratings</div>
      </div>
    </div>

    <div class="grid gap-6 lg:grid-cols-2">
      <!-- Recent Feedback -->
      <div class="rounded-2xl border border-[#E2EDE7] bg-white p-5 dark:border-[#1E332B] dark:bg-[#121F1A]">
        <h2 class="text-base font-bold mb-3">Recent Reader Feedback</h2>
        <div v-if="!data.feedback?.recent?.length" class="py-6 text-xs text-[#4B6359]">No feedback submitted yet.</div>
        <div class="divide-y divide-[#E2EDE7] dark:divide-[#1E332B]">
          <div v-for="fb in data.feedback?.recent || []" :key="fb.id" class="py-2.5 text-xs">
            <div class="flex items-center justify-between font-semibold">
              <RouterLink :to="`/docs/${fb.article_slug}`" class="text-[#0A8F5C] hover:underline">{{ fb.article_title }}</RouterLink>
              <span class="text-amber-500">★ {{ fb.rating }}/5</span>
            </div>
            <p v-if="fb.comment" class="mt-1 text-[#4B6359] dark:text-[#98B3A7]">{{ fb.comment }}</p>
          </div>
        </div>
      </div>

      <!-- Zero Result Searches -->
      <div class="rounded-2xl border border-[#E2EDE7] bg-white p-5 dark:border-[#1E332B] dark:bg-[#121F1A]">
        <h2 class="text-base font-bold mb-3">Top Unanswered Search Queries</h2>
        <div v-if="!data.zero_result_searches?.length" class="py-6 text-xs text-[#4B6359]">No zero-result searches logged yet.</div>
        <div class="divide-y divide-[#E2EDE7] dark:divide-[#1E332B]">
          <div v-for="z in data.zero_result_searches || []" :key="z.query" class="flex items-center justify-between py-2.5 text-xs">
            <span class="font-mono font-semibold text-[#10221B] dark:text-[#EDF5F0]">"{{ z.query }}"</span>
            <span class="rounded-full bg-amber-100 px-2 py-0.5 font-semibold text-amber-800">{{ z.hits }} searches</span>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
// Gene - Dec 12, 2026: Load Studio analytics metrics
// Gene - Dec, 16, 2026: Share studioStore analytics so login avoids duplicate API calls
import { computed, onMounted } from 'vue'
import { useStudioStore } from '@/stores/studio'

const studio = useStudioStore()
const data = computed(() => studio.analytics)

onMounted(() => {
  studio.loadAnalytics()
})
</script>
