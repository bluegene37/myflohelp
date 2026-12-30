// Gene - Dec 22, 2026: Two-tier search store (MiniSearch 0ms fuzzy autocomplete + FTS5 deep search)
// Gene - Dec, 25, 2026: add persisted recent searches and optional audience filter in fuzzySuggest
import MiniSearch from 'minisearch'
import { defineStore } from 'pinia'
import { ref } from 'vue'
import { apiRequest } from '@/services/api'

const RECENT_SEARCHES_KEY = 'myflo_help_recent_searches'
const MAX_RECENT_SEARCHES = 6

function loadStoredRecents() {
  try {
    const raw = localStorage.getItem(RECENT_SEARCHES_KEY)
    const parsed = JSON.parse(raw || '[]')
    if (Array.isArray(parsed)) {
      return parsed.filter((item) => typeof item === 'string' && item.trim()).slice(0, MAX_RECENT_SEARCHES)
    }
  } catch {
    // Ignore storage errors
  }
  return []
}

export const useSearchStore = defineStore('search', () => {
  const paletteOpen = ref(false)
  const indexLoaded = ref(false)
  const recentSearches = ref(loadStoredRecents())
  let miniSearch = null

  function saveRecents() {
    try {
      localStorage.setItem(RECENT_SEARCHES_KEY, JSON.stringify(recentSearches.value))
    } catch {
      // Ignore storage quota errors
    }
  }

  function recordRecentSearch(rawQuery) {
    const cleaned = String(rawQuery || '').trim().slice(0, 120)
    if (!cleaned) return
    const next = [
      cleaned,
      ...recentSearches.value.filter((item) => item.toLowerCase() !== cleaned.toLowerCase())
    ].slice(0, MAX_RECENT_SEARCHES)
    recentSearches.value = next
    saveRecents()
  }

  function clearRecentSearches() {
    recentSearches.value = []
    saveRecents()
  }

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

  // function fuzzySuggest(query, limit = 8) {
  //   if (!miniSearch || !query.trim()) return []
  //   return miniSearch.search(query.trim()).slice(0, limit)
  // }
  function fuzzySuggest(query, limit = 8, audience = '') {
    if (!miniSearch || !query.trim()) return []
    const hits = miniSearch.search(query.trim())
    const filtered = audience ? hits.filter((h) => h.audience === audience) : hits
    return filtered.slice(0, limit)
  }

  async function deepSearch(params) {
    const qs = new URLSearchParams()
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== '') qs.set(k, String(v))
    })
    return apiRequest(`/api/v1/search?${qs.toString()}`)
  }

  // Gene - Dec 30, 2026: Federated search across Help Guides, API Reference, Database Map, Programs, and Dev Playbook
  async function federatedSearch(params) {
    const qs = new URLSearchParams()
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== '') qs.set(k, String(v))
    })
    return apiRequest(`/api/v1/search/federated?${qs.toString()}`)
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
    recentSearches,
    loadSearchIndex,
    fuzzySuggest,
    deepSearch,
    federatedSearch,
    recordRecentSearch,
    clearRecentSearches,
    openPalette,
    closePalette
  }
})
