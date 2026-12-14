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

      <div v-if="rating > 0" class="space-y-2 pt-1">
        <textarea
          v-model="comment"
          rows="2"
          placeholder="Optional: Tell us what worked well or what is missing..."
          class="w-full rounded-xl border border-[#DCEAE2] bg-white px-3 py-2 text-sm focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#0B1411]"
        ></textarea>
        <div class="flex justify-end">
          <button type="button" :disabled="sending" @click="submitFeedback" class="myflo-btn-primary !py-1.5 !text-xs">
            {{ sending ? 'Sending...' : 'Submit Feedback' }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
// Gene - Dec 12, 2026: Feedback submission logic
import { ref } from 'vue'
import { CheckCircle2, Star } from 'lucide-vue-next'
import { apiRequest } from '@/services/api'

const props = defineProps({
  articleId: { type: Number, required: true },
  screenKey: { type: String, default: '' }
})

const rating = ref(0)
const hover = ref(0)
const comment = ref('')
const sending = ref(false)
const submitted = ref(false)

function selectRating(n) {
  rating.value = n
}

async function submitFeedback() {
  sending.value = true
  try {
    await apiRequest(`/api/v1/articles/${props.articleId}/feedback`, {
      method: 'POST',
      body: {
        rating: rating.value,
        helpful: rating.value >= 3,
        comment: comment.value,
        screen_key: props.screenKey
      }
    })
    submitted.value = true
  } finally {
    sending.value = false
  }
}
</script>
