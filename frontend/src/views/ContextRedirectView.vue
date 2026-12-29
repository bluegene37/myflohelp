<!-- Gene - Dec 12, 2026: Context-sensitive deep-link resolver (/help?screen=... or ?legacyDocId=...) -->
<template>
  <div class="mx-auto max-w-2xl px-4 py-16 text-center">
    <div class="rounded-2xl border border-[#E2EDE7] bg-white p-8 shadow-sm dark:border-[#1E332B] dark:bg-[#121F1A]">
      <div v-if="loading" class="text-sm text-[#4B6359]">Looking up help guide for your MyFlo screen...</div>
      <div v-else-if="errorMsg" class="space-y-3">
        <h2 class="text-lg font-bold text-[#10221B] dark:text-[#EDF5F0]">Unable to look up contextual help</h2>
        <p class="text-sm text-red-700 dark:text-red-300">{{ errorMsg }}</p>
        <div class="mt-4 flex justify-center gap-3">
          <RouterLink :to="{ path: '/search', query: fallbackQuery ? { q: fallbackQuery } : {} }" class="myflo-btn-primary">
            Search Help Center
          </RouterLink>
          <RouterLink to="/" class="myflo-btn-secondary">Home</RouterLink>
        </div>
      </div>
      <div v-else>
        <h2 class="text-lg font-bold text-[#10221B] dark:text-[#EDF5F0]">
          No exact guide mapped for "{{ screen || legacyDocId || fallbackQuery || 'this screen' }}" yet
        </h2>
        <p class="mt-2 text-sm text-[#4B6359] dark:text-[#98B3A7]">
          Browse all customer guides or search by feature name below.
        </p>
        <div class="mt-5 flex justify-center gap-3">
          <RouterLink :to="{ path: '/search', query: fallbackQuery ? { q: fallbackQuery } : {} }" class="myflo-btn-primary">
            Search Help Center
          </RouterLink>
          <RouterLink to="/" class="myflo-btn-secondary">Home</RouterLink>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
// Gene - Dec 12, 2026: Context redirect lookup on mount
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { apiRequest } from '@/services/api'

const route = useRoute()
const router = useRouter()
const loading = ref(true)
const errorMsg = ref('')
const screen = ref(String(route.query.screen || ''))
const legacyDocId = ref(String(route.query.legacyDocId || ''))
const rawQ = ref(String(route.query.q || ''))
const fallbackQuery = computed(() => screen.value || legacyDocId.value || rawQ.value)

onMounted(async () => {
  let redirected = false
  try {
    const qs = new URLSearchParams()
    if (screen.value) qs.set('screen', screen.value)
    if (legacyDocId.value) qs.set('legacyDocId', legacyDocId.value)
    if (rawQ.value) qs.set('q', rawQ.value)

    const res = await apiRequest(`/api/v1/context?${qs.toString()}`)
    if (res.primaryArticle?.slug) {
      // Gene - Dec 30, 2026: Keep loading state active across async route transition so the "not mapped yet" fallback never flashes
      redirected = true
      await router.replace(`/docs/${res.primaryArticle.slug}`)
      return
    }
  } catch (err) {
    // Gene - Dec 26, 2026: Surface API/network errors cleanly instead of leaving an unhandled rejection
    redirected = false
    errorMsg.value = err?.message || 'The Help Center could not resolve this screen right now.'
  } finally {
    if (!redirected) {
      loading.value = false
    }
  }
})
</script>
