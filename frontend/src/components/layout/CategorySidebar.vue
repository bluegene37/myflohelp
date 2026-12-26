<!-- Gene - Dec 12, 2026: Collapsible left category & article navigation sidebar -->
<template>
  <nav class="space-y-1">
    <div
      v-for="cat in categories"
      :key="cat.id"
      class="rounded-xl"
    >
      <button
        type="button"
        @click="toggleCat(cat)"
        class="flex w-full items-center justify-between rounded-lg px-2.5 py-2 text-left text-sm font-semibold transition"
        :class="activeCategorySlug === cat.slug
          ? 'bg-[#ECF7F1] text-[#0A8F5C] dark:bg-[#122920] dark:text-[#52B667]'
          : 'text-[#10221B] hover:bg-[#ECF7F1]/60 dark:text-[#EDF5F0] dark:hover:bg-[#121F1A]'"
      >
        <span class="flex items-center gap-2 truncate">
          <Lock v-if="cat.default_audience !== 'public'" class="h-3.5 w-3.5 shrink-0 text-amber-600" />
          <span class="truncate">{{ cat.name }}</span>
        </span>
        <span class="flex items-center gap-1.5 shrink-0">
          <span class="text-[11px] font-medium text-[#4B6359] dark:text-[#98B3A7]">{{ cat.published_count }}</span>
          <ChevronDown
            class="h-3.5 w-3.5 text-[#4B6359] transition-transform"
            :class="expanded[cat.slug] ? 'rotate-180' : ''"
          />
        </span>
      </button>

      <div v-if="expanded[cat.slug]" class="mt-1 ml-2.5 border-l border-[#DCEAE2] pl-2.5 space-y-0.5 dark:border-[#1E332B]">
        <div v-if="loadingSlug === cat.slug" class="py-1.5 text-xs text-[#4B6359]">Loading...</div>
        <RouterLink
          v-for="art in articlesByCat[cat.slug] || []"
          :key="art.id"
          :to="`/docs/${art.slug}`"
          class="flex items-center justify-between gap-1.5 rounded-md px-2 py-1.5 text-xs transition"
          :class="art.slug === currentSlug
            ? 'bg-[#0A8F5C] font-semibold text-white'
            : 'text-[#4B6359] hover:bg-[#ECF7F1] hover:text-[#0A8F5C] dark:text-[#98B3A7] dark:hover:bg-[#121F1A]'"
        >
          <span class="truncate">{{ art.title }}</span>
          <span
            v-if="art.audience !== 'public'"
            class="shrink-0 rounded px-1 py-0.5 text-[9px] uppercase font-bold"
            :class="art.slug === currentSlug ? 'bg-white/20 text-white' : 'bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300'"
          >
            {{ art.audience === 'developer' ? 'Dev' : 'Int' }}
          </span>
        </RouterLink>
      </div>
    </div>
  </nav>
</template>

<script setup>
// Gene - Dec 12, 2026: Lazy-loading category article tree
import { onMounted, reactive, ref, watch } from 'vue'
import { ChevronDown, Lock } from 'lucide-vue-next'
import { apiRequest } from '@/services/api'

const props = defineProps({
  activeCategorySlug: { type: String, default: '' },
  currentSlug: { type: String, default: '' }
})

const categories = ref([])
const expanded = reactive({})
const articlesByCat = reactive({})
const loadingSlug = ref('')

async function loadCategories() {
  try {
    const res = await apiRequest('/api/v1/categories')
    categories.value = res.items || []
    if (props.activeCategorySlug) {
      expanded[props.activeCategorySlug] = true
      await ensureArticles(props.activeCategorySlug)
    }
  } catch {
    // Gene - Dec 26, 2026: Keep sidebar resilient if category API is temporarily unavailable
    categories.value = []
  }
}

async function ensureArticles(slug) {
  if (articlesByCat[slug]) return
  loadingSlug.value = slug
  try {
    const res = await apiRequest(`/api/v1/articles?category=${encodeURIComponent(slug)}&limit=50`)
    articlesByCat[slug] = res.items || []
  } catch {
    articlesByCat[slug] = []
  } finally {
    loadingSlug.value = ''
  }
}

async function toggleCat(cat) {
  expanded[cat.slug] = !expanded[cat.slug]
  if (expanded[cat.slug]) {
    await ensureArticles(cat.slug)
  }
}

watch(() => props.activeCategorySlug, (slug) => {
  if (slug) {
    expanded[slug] = true
    ensureArticles(slug)
  }
})

onMounted(loadCategories)
</script>
