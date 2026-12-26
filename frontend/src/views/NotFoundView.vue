<template>
  <div class="mx-auto max-w-xl px-4 py-16 text-center">
    <div class="rounded-2xl border border-[#E2EDE7] bg-white p-8 shadow-sm space-y-5 dark:border-[#1E332B] dark:bg-[#121F1A]">
      <div class="mx-auto inline-flex h-14 w-14 items-center justify-center rounded-2xl bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#52B667]">
        <FileQuestion class="h-7 w-7" />
      </div>
      <div class="space-y-2">
        <p class="text-xs font-bold uppercase tracking-wider text-[#077349] dark:text-[#52B667]">Error 404</p>
        <h1 class="text-2xl font-bold text-[#055C3A] dark:text-[#E8F1EC]">Page Not Found</h1>
        <p class="text-sm text-[#4B6359] dark:text-[#98B3A7]">
          The help article or page you are looking for may have moved or been removed.
        </p>
      </div>

      <!-- Gene - Dec 26, 2026: Suggest closest matching guides derived from the missing URL tokens -->
      <div v-if="suggestions.length > 0" class="rounded-xl border border-[#E2EDE7] bg-[#F6FAF8] p-4 text-left space-y-2 dark:border-[#1E332B] dark:bg-[#0B1411]">
        <div class="text-[11px] font-bold uppercase tracking-wider text-[#4B6359] dark:text-[#98B3A7]">
          Were you looking for one of these guides?
        </div>
        <RouterLink
          v-for="item in suggestions"
          :key="item.slug"
          :to="`/docs/${item.slug}`"
          class="block rounded-lg border border-transparent bg-white px-3 py-2 text-xs transition hover:border-[#0A8F5C] dark:bg-[#121F1A]"
        >
          <div class="font-bold text-[#10221B] dark:text-[#EDF5F0]">{{ item.title }}</div>
          <div v-if="item.category_name" class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">{{ item.category_name }}</div>
        </RouterLink>
      </div>

      <div class="flex flex-wrap items-center justify-center gap-3 pt-2">
        <RouterLink to="/" class="myflo-btn-primary">
          <Home class="h-4 w-4" />
          Back to Help Center
        </RouterLink>
        <RouterLink :to="suggestedQuery ? { path: '/search', query: { q: suggestedQuery } } : '/search'" class="myflo-btn-secondary">
          Search Guides
        </RouterLink>
      </div>
    </div>
  </div>
</template>

<script setup>
// Gene - Dec 26, 2026: Derive suggested articles from the missing URL path
import { computed, onMounted, ref } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import { FileQuestion, Home } from 'lucide-vue-next'
import { useSearchStore } from '@/stores/search'

const route = useRoute()
const searchStore = useSearchStore()
const suggestions = ref([])

const suggestedQuery = computed(() => {
  const segs = String(route.path || '')
    .split('/')
    .filter((s) => s && !['docs', 'category', 'studio', 'embed'].includes(s.toLowerCase()))
  return segs
    .join(' ')
    .replace(/[-_]+/g, ' ')
    .replace(/[^a-z0-9\s]+/gi, ' ')
    .trim()
    .slice(0, 80)
})

onMounted(async () => {
  if (!suggestedQuery.value) return
  try {
    await searchStore.loadSearchIndex()
    const hits = searchStore.fuzzySuggest(suggestedQuery.value, 4)
    if (hits.length > 0) {
      suggestions.value = hits
      return
    }
    const res = await searchStore.deepSearch({ q: suggestedQuery.value, limit: 4, log: false })
    suggestions.value = res?.items || []
  } catch {
    suggestions.value = []
  }
})
</script>
