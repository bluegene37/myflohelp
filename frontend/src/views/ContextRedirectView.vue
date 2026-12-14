<!-- Gene - Dec 12, 2026: Context-sensitive deep-link resolver (/help?screen=... or ?legacyDocId=...) -->
<template>
  <div class="mx-auto max-w-2xl px-4 py-16 text-center">
    <div class="rounded-2xl border border-[#E2EDE7] bg-white p-8 shadow-sm dark:border-[#1E332B] dark:bg-[#121F1A]">
      <div v-if="loading" class="text-sm text-[#4B6359]">Looking up help guide for your MyFlo screen...</div>
      <div v-else>
        <h2 class="text-lg font-bold text-[#10221B] dark:text-[#EDF5F0]">
          No exact guide mapped for "{{ screen || legacyDocId || 'this screen' }}" yet
        </h2>
        <p class="mt-2 text-sm text-[#4B6359] dark:text-[#98B3A7]">
          Browse all customer guides or search by feature name below.
        </p>
        <div class="mt-5 flex justify-center gap-3">
          <RouterLink :to="{ path: '/search', query: screen ? { q: screen } : {} }" class="myflo-btn-primary">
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
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { apiRequest } from '@/services/api'

const route = useRoute()
const router = useRouter()
const loading = ref(true)
const screen = ref(String(route.query.screen || ''))
const legacyDocId = ref(String(route.query.legacyDocId || ''))

onMounted(async () => {
  try {
    const qs = new URLSearchParams()
    if (screen.value) qs.set('screen', screen.value)
    if (legacyDocId.value) qs.set('legacyDocId', legacyDocId.value)
    if (route.query.q) qs.set('q', String(route.query.q))

    const res = await apiRequest(`/api/v1/context?${qs.toString()}`)
    if (res.primaryArticle?.slug) {
      router.replace(`/docs/${res.primaryArticle.slug}`)
      return
    }
  } finally {
    loading.value = false
  }
})
</script>
