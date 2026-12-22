<!-- Gene - Dec 22, 2026: Instant Ctrl+K Command Palette with MiniSearch fuzzy match and FTS5 snippets -->
<template>
  <Teleport to="body">
    <div
      v-if="search.paletteOpen"
      class="fixed inset-0 z-[70] flex items-start justify-center bg-black/50 p-4 pt-[8vh] backdrop-blur-sm"
      @click.self="search.closePalette()"
    >
      <!-- Gene - Dec 22, 2026: Mark CommandPalette container as an accessible modal dialog -->
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Search myFLO Help Center"
        class="w-full max-w-2xl overflow-hidden rounded-2xl border border-[#DCEAE2] bg-white shadow-2xl dark:border-[#1E332B] dark:bg-[#121F1A]"
      >
        <div class="flex items-center gap-3 border-b border-[#E2EDE7] px-4 py-3 dark:border-[#1E332B]">
          <Search class="h-5 w-5 text-[#0A8F5C]" />
          <input
            ref="inputRef"
            v-model="query"
            type="text"
            placeholder="Type keywords, screen key (e.g. JOBSCHEDULER), or topic..."
            class="w-full bg-transparent text-base text-[#10221B] placeholder-[#7B9288] focus:outline-none dark:text-[#EDF5F0]"
            @keydown.down.prevent="moveSelection(1)"
            @keydown.up.prevent="moveSelection(-1)"
            @keydown.enter.prevent="openSelected()"
            @keydown.esc="search.closePalette()"
          />
          <span v-if="tookMs !== null" class="shrink-0 text-[11px] font-mono text-[#4B6359]">{{ tookMs }}ms</span>
          <button
            type="button"
            @click="search.closePalette()"
            aria-label="Close search"
            class="shrink-0 rounded-md p-1 text-[#4B6359] hover:bg-[#ECF7F1] dark:text-[#98B3A7]"
          >
            <X class="h-4 w-4" />
          </button>
        </div>

        <div class="max-h-[58vh] overflow-y-auto p-2">
          <div v-if="!query.trim()" class="p-6 text-center text-sm text-[#4B6359] dark:text-[#98B3A7]">
            Start typing for instant fuzzy results, or press Enter for full search.
          </div>
          <div v-else-if="combinedResults.length === 0 && !loadingDeep" class="p-6 text-center text-sm text-[#4B6359]">
            No matching articles found for "{{ query }}".
          </div>

          <button
            v-for="(item, idx) in combinedResults"
            :key="item.slug"
            type="button"
            @click="navigateToItem(item)"
            class="flex w-full flex-col gap-1 rounded-xl p-3 text-left transition"
            :class="idx === activeIndex
              ? 'bg-[#ECF7F1] ring-1 ring-[#0A8F5C]/40 dark:bg-[#173026]'
              : 'hover:bg-[#F6FAF8] dark:hover:bg-[#182922]'"
          >
            <div class="flex items-center justify-between gap-2">
              <span class="font-semibold text-sm text-[#10221B] dark:text-[#EDF5F0]">{{ item.title }}</span>
              <div class="flex items-center gap-1.5 shrink-0">
                <span
                  v-if="item.audience !== 'public'"
                  class="rounded px-1.5 py-0.5 text-[10px] font-bold uppercase bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300"
                >
                  {{ item.audience }}
                </span>
                <span class="rounded-full bg-[#D4EFE0] px-2 py-0.5 text-[11px] font-medium text-[#077349] dark:bg-[#1E332B] dark:text-[#52B667]">
                  {{ item.category_name }}
                </span>
              </div>
            </div>
            <div
              v-if="item.snippetHtml"
              class="text-xs text-[#4B6359] line-clamp-2 dark:text-[#98B3A7]"
              v-html="item.snippetHtml"
            ></div>
            <div v-else-if="item.summary" class="text-xs text-[#4B6359] line-clamp-1 dark:text-[#98B3A7]">
              {{ item.summary }}
            </div>
            <div v-if="item.matched_section" class="text-[11px] font-medium text-[#0A8F5C]">
              Jump to section: § {{ item.matched_section.text }}
            </div>
          </button>
        </div>

        <div class="flex items-center justify-between border-t border-[#E2EDE7] bg-[#F6FAF8] px-4 py-2 text-[11px] text-[#4B6359] dark:border-[#1E332B] dark:bg-[#0B1411] dark:text-[#98B3A7]">
          <span>↑↓ Navigate &bull; Enter Open &bull; Esc Close</span>
          <button type="button" @click="goFullSearch()" class="font-semibold text-[#0A8F5C] hover:underline">
            Open full search page &rarr;
          </button>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
// Gene - Dec 12, 2026: Hybrid Tier-1 MiniSearch + Tier-2 FTS5 Command Palette
import DOMPurify from 'dompurify'
import { computed, nextTick, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { Search, X } from 'lucide-vue-next'
import { useSearchStore } from '@/stores/search'

const search = useSearchStore()
const router = useRouter()

const inputRef = ref(null)
const query = ref('')
const ftsResults = ref([])
const fuzzyResults = ref([])
const tookMs = ref(null)
const loadingDeep = ref(false)
const activeIndex = ref(0)

let debounceTimer = null

const combinedResults = computed(() => {
  if (ftsResults.value.length > 0) {
    return ftsResults.value.map((r) => ({
      ...r,
      snippetHtml: DOMPurify.sanitize(r.snippet || '', { ALLOWED_TAGS: ['mark'] })
    }))
  }
  return fuzzyResults.value.map((r) => ({
    ...r,
    snippetHtml: ''
  }))
})

watch(() => search.paletteOpen, (open) => {
  if (open) {
    activeIndex.value = 0
    nextTick(() => inputRef.value?.focus())
  }
})

watch(query, (val) => {
  activeIndex.value = 0
  if (!val.trim()) {
    fuzzyResults.value = []
    ftsResults.value = []
    tookMs.value = null
    return
  }
  fuzzyResults.value = search.fuzzySuggest(val, 8)
  clearTimeout(debounceTimer)
  debounceTimer = setTimeout(async () => {
    loadingDeep.value = true
    try {
      const res = await search.deepSearch({ q: val, limit: 10 })
      ftsResults.value = res.items || []
      tookMs.value = res.took_ms ?? null
    } finally {
      loadingDeep.value = false
    }
  }, 90)
})

function moveSelection(delta) {
  const len = combinedResults.value.length
  if (!len) return
  activeIndex.value = (activeIndex.value + delta + len) % len
}

function navigateToItem(item) {
  search.closePalette()
  const hash = item.matched_section?.id ? `#${item.matched_section.id}` : ''
  router.push(`/docs/${item.slug}${hash}`)
}

function openSelected() {
  if (combinedResults.value[activeIndex.value]) {
    navigateToItem(combinedResults.value[activeIndex.value])
  } else if (query.value.trim()) {
    goFullSearch()
  }
}

function goFullSearch() {
  const qVal = query.value.trim()
  search.closePalette()
  router.push({ path: '/search', query: qVal ? { q: qVal } : {} })
}
</script>
