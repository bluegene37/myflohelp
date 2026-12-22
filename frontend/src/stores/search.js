// Gene - Dec 22, 2026: Two-tier search store (MiniSearch 0ms fuzzy autocomplete + FTS5 deep search)
import MiniSearch from 'minisearch'
import { defineStore } from 'pinia'
import { ref } from 'vue'
import { apiRequest } from '@/services/api'

export const useSearchStore = defineStore('search', () => {
  const paletteOpen = ref(false)
  const indexLoaded = ref(false)
  let miniSearch = null

  async function loadSearchIndex(force = false) {
    if (indexLoaded.value && !force) return
    try {
      const idxRes = await apiRequest('/api/v1/search/index')
      miniSearch = new MiniSearch({
        fields: ['title', 'headings', 'tags', 'screen_keys', 'summary', 'category_name'],
        storeFields: ['id', 'slug', 'title', 'summary', 'category_name', 'category_slug', 'doc_type', 'audience', 'source_year', 'headings'],
        searchOptions: {
          boost: { title: 4, screen_keys: 3.5, headings: 2.5, tags: 2 },
          fuzzy: 0.22,
          prefix: true
        }
      })
      miniSearch.addAll(idxRes.items || [])
      indexLoaded.value = true
    } catch {
      // Keep non-fatal fallback
    }
  }

  function fuzzySuggest(query, limit = 8) {
    if (!miniSearch || !query.trim()) return []
    return miniSearch.search(query.trim()).slice(0, limit)
  }

  async function deepSearch(params) {
    const qs = new URLSearchParams()
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== '') qs.set(k, String(v))
    })
    return apiRequest(`/api/v1/search?${qs.toString()}`)
  }

  function openPalette() {
    paletteOpen.value = true
    loadSearchIndex()
  }

  function closePalette() {
    paletteOpen.value = false
  }

  return {
    paletteOpen,
    indexLoaded,
    loadSearchIndex,
    fuzzySuggest,
    deepSearch,
    openPalette,
    closePalette
  }
})
