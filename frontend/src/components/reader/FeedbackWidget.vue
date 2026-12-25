<!-- Gene - Dec 12, 2026: 5-star helpfulness rating and feedback widget (with optional Chips screen_key tag) -->
<template>
  <div class="no-print mt-10 rounded-2xl border border-[#DCEAE2] bg-[#F6FAF8] p-5 dark:border-[#1E332B] dark:bg-[#121F1A]">
    <div v-if="submitted" class="flex items-center gap-2 text-sm font-semibold text-[#0A8F5C]">
      <CheckCircle2 class="h-5 w-5" />
      Thank you for your feedback! It helps us improve myFLO documentation.
    </div>

    <div v-else class="space-y-3">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h4 class="text-sm font-bold text-[#10221B] dark:text-[#EDF5F0]">Was this guide helpful?</h4>
          <p class="text-xs text-[#4B6359] dark:text-[#98B3A7]">Rate from 1 to 5 stars or leave a quick note for our docs team.</p>
        </div>
        <div class="flex items-center gap-1">
          <button
            v-for="n in 5"
            :key="n"
            type="button"
            :aria-label="`Rate ${n} out of 5 stars`"
            @mouseenter="hover = n"
            @mouseleave="hover = 0"
            @click="selectRating(n)"
            class="p-1 transition-transform hover:scale-110"
          >
            <Star
              class="h-5 w-5"
              :class="(hover || rating) >= n ? 'fill-amber-400 text-amber-400' : 'text-slate-300 dark:text-slate-600'"
            />
          </button>
        </div>
      </div>

      <div v-if="rating > 0" class="space-y-2.5 pt-1">
        <!-- Gene - Dec, 25, 2026: quick-reason chips for low ratings so authors get actionable notes -->
        <div v-if="rating <= 3" class="flex flex-wrap items-center gap-1.5">
          <span class="text-[11px] font-semibold text-[#4B6359] dark:text-[#98B3A7] mr-1">What went wrong?</span>
          <button
            v-for="reason in QUICK_REASONS"
            :key="reason"
            type="button"
            @click="toggleReason(reason)"
            class="rounded-full border px-2.5 py-0.5 text-[11px] font-medium transition"
            :class="selectedReasons.includes(reason)
              ? 'border-[#0A8F5C] bg-[#0A8F5C] text-white'
              : 'border-[#DCEAE2] bg-white text-[#4B6359] hover:border-[#0A8F5C] dark:border-[#1E332B] dark:bg-[#0B1411] dark:text-[#98B3A7]'"
          >
            {{ reason }}
          </button>
        </div>

        <textarea
          v-model="comment"
          rows="2"
          placeholder="Optional: Tell us what worked well or what is missing..."
          class="w-full rounded-xl border border-[#DCEAE2] bg-white px-3 py-2 text-sm focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#0B1411]"
        ></textarea>

        <!-- Gene - Dec, 25, 2026: surface submission failures inline instead of silent rejection -->
        <div
          v-if="submitError"
          role="alert"
          class="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-300"
        >
          {{ submitError }}
        </div>

        <div class="flex justify-end">
          <button type="button" :disabled="sending" @click="submitFeedback" class="myflo-btn-primary !py-1.5 !text-xs">
            {{ sending ? 'Sending...' : submitError ? 'Retry Feedback' : 'Submit Feedback' }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
// Gene - Dec 12, 2026: Feedback submission logic
// Gene - Dec, 25, 2026: add quick-reason chips, error handling, and reset on article change
import { ref, watch } from 'vue'
import { CheckCircle2, Star } from 'lucide-vue-next'
import { apiRequest } from '@/services/api'

const QUICK_REASONS = [
  'Outdated screenshots',
  'Missing steps',
  'Wrong screen',
  'Unclear wording'
]

const props = defineProps({
  articleId: { type: Number, required: true },
  screenKey: { type: String, default: '' }
})

const rating = ref(0)
const hover = ref(0)
const comment = ref('')
const selectedReasons = ref([])
const sending = ref(false)
const submitted = ref(false)
const submitError = ref('')

watch(
  () => props.articleId,
  () => {
    rating.value = 0
    hover.value = 0
    comment.value = ''
    selectedReasons.value = []
    submitted.value = false
    submitError.value = ''
  }
)

function selectRating(n) {
  rating.value = n
  submitError.value = ''
  if (n > 3) {
    selectedReasons.value = []
  }
}

function toggleReason(reason) {
  if (selectedReasons.value.includes(reason)) {
    selectedReasons.value = selectedReasons.value.filter((r) => r !== reason)
  } else {
    selectedReasons.value = [...selectedReasons.value, reason]
  }
}

async function submitFeedback() {
  sending.value = true
  submitError.value = ''
  try {
    const trimmed = comment.value.trim()
    const reasonPrefix = selectedReasons.value.length ? `[${selectedReasons.value.join(', ')}]` : ''
    const combinedComment = [reasonPrefix, trimmed].filter(Boolean).join(' ')
    await apiRequest(`/api/v1/articles/${props.articleId}/feedback`, {
      method: 'POST',
      body: {
        rating: rating.value,
        helpful: rating.value >= 3,
        comment: combinedComment,
        screen_key: props.screenKey
      }
    })
    submitted.value = true
  } catch (err) {
    submitError.value = err?.message || 'Unable to submit feedback right now. Please try again.'
  } finally {
    sending.value = false
  }
}
</script>
