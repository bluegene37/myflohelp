<!-- Gene - Dec 22, 2026: Instant Ctrl+K Command Palette with MiniSearch fuzzy match and FTS5 snippets -->
<!-- Gene - Dec, 25, 2026: add recent searches, quick actions, staff audience chips, and ARIA listbox keyboard nav -->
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
            role="combobox"
            aria-expanded="true"
            aria-controls="cmd-palette-listbox"
            :aria-activedescendant="activeOptionId"
            placeholder="Type keywords, screen key (e.g. JOBSCHEDULER), API route, table, or #program..."
            class="w-full bg-transparent text-base text-[#10221B] placeholder-[#7B9288] focus:outline-none dark:text-[#EDF5F0]"
            @keydown.down.prevent="moveSelection(1)"
            @keydown.up.prevent="moveSelection(-1)"
            @keydown.enter.prevent="openSelected()"
            @keydown.esc="search.closePalette()"
          />
          <span v-if="tookMs !== null" class="shrink-0 text-[11px] font-mono text-[#4B6359]">{{ tookMs }}ms</span>
          <button
            v-if="query"
            type="button"
            @click="query = ''"
            aria-label="Clear query"
            class="shrink-0 rounded-md px-1.5 py-0.5 text-[11px] font-medium text-[#4B6359] hover:bg-[#ECF7F1] dark:text-[#98B3A7]"
          >
            Clear
          </button>
          <button
            type="button"
            @click="search.closePalette()"
            aria-label="Close search"
            class="shrink-0 rounded-md p-1 text-[#4B6359] hover:bg-[#ECF7F1] dark:text-[#98B3A7]"
          >
            <X class="h-4 w-4" />
          </button>
        </div>

        <!-- Gene - Dec 30, 2026: Multi-entity scope filter tabs for staff with engineering tools -->
        <div
          v-if="auth.isAuthenticated && entityScopes.length > 1"
          class="flex flex-wrap items-center gap-1.5 border-b border-[#E2EDE7] bg-[#F2F8F5] px-4 py-2 text-[11px] dark:border-[#1E332B] dark:bg-[#0C1713]"
        >
          <span class="font-semibold text-[#4B6359] dark:text-[#98B3A7] mr-1">Target:</span>
          <button
            v-for="sc in entityScopes"
            :key="sc.id"
            type="button"
            @click="selectedEntityScope = sc.id"
            class="inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 font-semibold transition"
            :class="selectedEntityScope === sc.id
              ? 'bg-[#10221B] text-white dark:bg-[#72CA9B] dark:text-[#0B1411]'
              : 'bg-white text-[#4B6359] border border-[#DCEAE2] hover:border-[#0A8F5C] dark:bg-[#121F1A] dark:border-[#1E332B] dark:text-[#98B3A7]'"
          >
            <span>{{ sc.label }}</span>
            <span
              v-if="query.trim() && sc.id !== 'all' && federatedCounts[sc.id] !== undefined"
              class="font-mono text-[10px] opacity-80"
            >
              {{ federatedCounts[sc.id] }}
            </span>
          </button>
        </div>

        <!-- Staff Audience Filter Pills -->
        <div
          v-if="auth.isAuthenticated && allowedAudiences.length > 1 && (selectedEntityScope === 'all' || selectedEntityScope === 'articles')"
          class="flex flex-wrap items-center gap-1.5 border-b border-[#E2EDE7] bg-[#F6FAF8]/80 px-4 py-2 text-[11px] dark:border-[#1E332B] dark:bg-[#0F1B17]"
        >
          <span class="font-semibold text-[#4B6359] dark:text-[#98B3A7] mr-1">Scope:</span>
          <button
            type="button"
            @click="selectedAudience = ''"
            class="rounded-full px-2.5 py-0.5 font-semibold transition"
            :class="selectedAudience === ''
              ? 'bg-[#0A8F5C] text-white'
              : 'bg-white text-[#4B6359] border border-[#DCEAE2] hover:border-[#0A8F5C] dark:bg-[#121F1A] dark:border-[#1E332B] dark:text-[#98B3A7]'"
          >
            All
          </button>
          <button
            v-for="aud in allowedAudiences"
            :key="aud"
            type="button"
            @click="selectedAudience = aud"
            class="rounded-full px-2.5 py-0.5 font-semibold capitalize transition"
            :class="selectedAudience === aud
              ? 'bg-[#0A8F5C] text-white'
              : 'bg-white text-[#4B6359] border border-[#DCEAE2] hover:border-[#0A8F5C] dark:bg-[#121F1A] dark:border-[#1E332B] dark:text-[#98B3A7]'"
          >
            {{ aud }}
          </button>
        </div>

        <div ref="listRef" id="cmd-palette-listbox" role="listbox" class="max-h-[58vh] overflow-y-auto p-2 space-y-2">
          <template v-if="!query.trim()">
            <!-- Recent Searches -->
            <div v-if="search.recentSearches.length" class="px-2 pt-1">
              <div class="mb-1.5 flex items-center justify-between text-[10px] font-bold uppercase tracking-wider text-[#4B6359] dark:text-[#98B3A7]">
                <span class="inline-flex items-center gap-1"><History class="h-3 w-3" /> Recent Searches</span>
                <button type="button" @click="search.clearRecentSearches()" class="text-[#0A8F5C] hover:underline normal-case font-semibold">
                  Clear
                </button>
              </div>
              <div class="flex flex-wrap gap-1.5">
                <button
                  v-for="term in search.recentSearches"
                  :key="term"
                  type="button"
                  @click="query = term"
                  class="rounded-full border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-1 text-xs font-medium text-[#10221B] hover:border-[#0A8F5C] hover:bg-[#ECF7F1] dark:border-[#1E332B] dark:bg-[#0B1411] dark:text-[#EDF5F0]"
                >
                  {{ term }}
                </button>
              </div>
            </div>

            <!-- Quick Actions -->
            <div class="px-1 pt-1">
              <div class="px-2 pb-1 text-[10px] font-bold uppercase tracking-wider text-[#4B6359] dark:text-[#98B3A7]">
                Quick Actions
              </div>
              <button
                v-for="(act, idx) in quickActions"
                :key="act.id"
                :id="`cmd-opt-${idx}`"
                role="option"
                :aria-selected="idx === activeIndex"
                type="button"
                @click="runQuickAction(act)"
                class="flex w-full items-center justify-between gap-2 rounded-xl px-3 py-2 text-left text-xs transition"
                :class="idx === activeIndex
                  ? 'bg-[#ECF7F1] ring-1 ring-[#0A8F5C]/40 dark:bg-[#173026]'
                  : 'hover:bg-[#F6FAF8] dark:hover:bg-[#182922]'"
              >
                <span class="font-semibold text-[#10221B] dark:text-[#EDF5F0]">{{ act.label }}</span>
                <span class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">{{ act.hint }}</span>
              </button>
            </div>
          </template>

          <template v-else>
            <div v-if="combinedResults.length === 0 && !loadingDeep" class="p-6 text-center text-sm text-[#4B6359]">
              No matching results found for "{{ query }}".
            </div>

            <button
              v-for="(item, idx) in combinedResults"
              :key="item.key || item.slug || idx"
              :id="`cmd-opt-${idx}`"
              role="option"
              :aria-selected="idx === activeIndex"
              type="button"
              @click="navigateToItem(item)"
              class="flex w-full flex-col gap-1 rounded-xl p-3 text-left transition"
              :class="idx === activeIndex
                ? 'bg-[#ECF7F1] ring-1 ring-[#0A8F5C]/40 dark:bg-[#173026]'
                : 'hover:bg-[#F6FAF8] dark:hover:bg-[#182922]'"
            >
              <div class="flex items-center justify-between gap-2">
                <div class="flex items-center gap-2 min-w-0">
                  <span
                    v-if="item.kind && item.kind !== 'article'"
                    :class="entityBadgeClass(item)"
                  >
                    {{ item.badge || item.kind.toUpperCase() }}
                  </span>
                  <span
                    v-if="item.titleHtml"
                    class="font-semibold text-sm text-[#10221B] truncate dark:text-[#EDF5F0]"
                    :class="item.kind && item.kind !== 'article' ? 'font-mono text-xs' : ''"
                    v-html="item.titleHtml"
                  ></span>
                  <span
                    v-else
                    class="font-semibold text-sm text-[#10221B] truncate dark:text-[#EDF5F0]"
                    :class="item.kind && item.kind !== 'article' ? 'font-mono text-xs' : ''"
                  >
                    {{ item.title }}
                  </span>
                </div>
                <div class="flex items-center gap-1.5 shrink-0">
                  <span
                    v-if="(!item.kind || item.kind === 'article') && item.audience && item.audience !== 'public'"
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
          </template>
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
// Gene - Dec, 25, 2026: add recent searches, quick actions, audience scope pills, and scroll-into-view
import DOMPurify from 'dompurify'
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { History, Search, X } from 'lucide-vue-next'
import { useAuthStore } from '@/stores/auth'
import { useSearchStore } from '@/stores/search'
import { useUiStore } from '@/stores/ui'

const auth = useAuthStore()
const search = useSearchStore()
const ui = useUiStore()
const router = useRouter()

const inputRef = ref(null)
const listRef = ref(null)
const query = ref('')
const selectedAudience = ref('')
// Gene - Dec 30, 2026: Track multi-entity search scope and federated engineering results
const selectedEntityScope = ref('all')
const ftsResults = ref([])
const fuzzyResults = ref([])
const federatedResults = ref([])
const federatedCounts = ref({})
const tookMs = ref(null)
const loadingDeep = ref(false)
const activeIndex = ref(0)

let debounceTimer = null
// Gene - Dec 26, 2026: Track search request sequence and mount state to prevent stale updates and unmount rejections
let searchSeq = 0
let isUnmounted = false

const allowedAudiences = computed(() => {
  const list = auth.user?.audiences
  return Array.isArray(list) && list.length ? list : ['public']
})

// Gene - Dec 30, 2026: Build permission-aware multi-entity scope tabs for staff
const entityScopes = computed(() => {
  if (!auth.isAuthenticated) return []
  const scopes = [{ id: 'articles', label: 'Guides' }]
  if (auth.hasMenu('api_catalog')) scopes.push({ id: 'apis', label: 'APIs' })
  if (auth.hasMenu('schema_map')) {
    scopes.push({ id: 'tables', label: 'Tables' })
    scopes.push({ id: 'programs', label: 'Programs' })
  }
  if (auth.hasMenu('dev_playbook')) scopes.push({ id: 'playbook', label: 'Playbook' })
  return scopes.length > 1 ? [{ id: 'all', label: 'All' }, ...scopes] : []
})

const hasEngineeringScopes = computed(() => entityScopes.value.length > 1)

function entityBadgeClass(item) {
  const kind = item?.kind || ''
  if (kind === 'api') {
    const m = String(item.badge || 'GET').toUpperCase()
    if (m === 'POST') return 'shrink-0 rounded px-1.5 py-0.5 font-mono text-[10px] font-bold bg-emerald-100 text-emerald-800 dark:bg-emerald-950/70 dark:text-emerald-300'
    if (m === 'DELETE') return 'shrink-0 rounded px-1.5 py-0.5 font-mono text-[10px] font-bold bg-rose-100 text-rose-800 dark:bg-rose-950/70 dark:text-rose-300'
    if (m === 'PUT' || m === 'PATCH') return 'shrink-0 rounded px-1.5 py-0.5 font-mono text-[10px] font-bold bg-amber-100 text-amber-800 dark:bg-amber-950/70 dark:text-amber-300'
    return 'shrink-0 rounded px-1.5 py-0.5 font-mono text-[10px] font-bold bg-sky-100 text-sky-800 dark:bg-sky-950/70 dark:text-sky-300'
  }
  if (kind === 'table' || kind === 'column') {
    return 'shrink-0 rounded px-1.5 py-0.5 font-mono text-[10px] font-bold bg-blue-100 text-blue-800 dark:bg-blue-950/70 dark:text-blue-300'
  }
  if (kind === 'program') {
    return 'shrink-0 rounded px-1.5 py-0.5 font-mono text-[10px] font-bold bg-purple-100 text-purple-800 dark:bg-purple-950/70 dark:text-purple-300'
  }
  return 'shrink-0 rounded px-1.5 py-0.5 font-mono text-[10px] font-bold bg-indigo-100 text-indigo-800 dark:bg-indigo-950/70 dark:text-indigo-300'
}

const quickActions = computed(() => {
  const actions = [
    { id: 'browse', label: 'Browse All Guides', hint: '/search', run: () => router.push('/search') },
    { id: 'workflows', label: 'Workflows & Diagrams', hint: '/workflows', run: () => router.push('/workflows') },
    {
      id: 'theme',
      label: ui.dark ? 'Switch to Light Mode' : 'Switch to Dark Mode',
      hint: 'Appearance',
      run: () => ui.toggleDark()
    }
  ]
  if (auth.isAuthenticated) {
    // Gene - Dec 26, 2026: Expose permission-aware Studio quick-navigation shortcuts in CommandPalette
    const studioShortcuts = [
      ['dashboard', 'studio', 'Studio Dashboard', '/studio'],
      ['articles', 'studio-articles', 'Studio: All Articles', '/studio/articles'],
      ['triage', 'studio-triage', 'Studio: Import Triage', '/studio/triage'],
      ['workflows', 'studio-workflows', 'Studio: Workflows', '/studio/workflows'],
      ['schema_map', 'studio-schema', 'Studio: Database Map', '/studio/schema-map'],
      ['api_catalog', 'studio-api-catalog', 'Studio: API Reference', '/studio/api-catalog'],
      ['broker_monitor', 'studio-broker-monitor', 'Studio: Broker Monitor', '/studio/broker-monitor'],
      ['dev_playbook', 'studio-playbook', 'Studio: Dev Playbook', '/studio/dev-playbook'],
      ['media', 'studio-media', 'Studio: Media Library', '/studio/media'],
      ['audit_logs', 'studio-audit', 'Studio: Audit & Email Logs', '/studio/audit-logs'],
      ['release_notes', 'studio-releases', 'Studio: Release Notes', '/studio/release-notes'],
      ['settings', 'studio-settings', 'Studio: Settings & Backup', '/studio/settings']
    ]
    for (const [menuKey, id, label, path] of studioShortcuts) {
      if (auth.hasMenu(menuKey)) {
        actions.push({ id, label, hint: path, run: () => router.push(path) })
      }
    }
    if (auth.canEdit) {
      actions.push({ id: 'new-guide', label: 'Create New Guide', hint: '/studio/editor', run: () => router.push('/studio/editor') })
    }
  }
  return actions
})

const combinedResults = computed(() => {
  const articleRows = ftsResults.value.length > 0
    ? ftsResults.value.map((r) => ({
        ...r,
        kind: 'article',
        key: `article:${r.slug}`,
        titleHtml: r.title_highlight ? DOMPurify.sanitize(r.title_highlight, { ALLOWED_TAGS: ['mark'] }) : '',
        snippetHtml: DOMPurify.sanitize(r.snippet || '', { ALLOWED_TAGS: ['mark'] })
      }))
    : fuzzyResults.value.map((r) => ({
        ...r,
        kind: 'article',
        key: `article:${r.slug}`,
        titleHtml: '',
        snippetHtml: ''
      }))

  if (!hasEngineeringScopes.value || selectedEntityScope.value === 'articles') {
    return articleRows
  }

  const nonArticleFed = federatedResults.value
    .filter((item) => item.kind !== 'article')
    .map((item) => ({
      ...item,
      titleHtml: item.title_highlight ? DOMPurify.sanitize(item.title_highlight, { ALLOWED_TAGS: ['mark'] }) : '',
      snippetHtml: DOMPurify.sanitize(item.snippet || '', { ALLOWED_TAGS: ['mark'] })
    }))

  if (selectedEntityScope.value === 'all') {
    return [...articleRows.slice(0, 6), ...nonArticleFed]
  }
  return nonArticleFed
})

const activeOptionId = computed(() => {
  const len = query.value.trim() ? combinedResults.value.length : quickActions.value.length
  return len > 0 ? `cmd-opt-${activeIndex.value}` : undefined
})

function runSearch(val) {
  activeIndex.value = 0
  clearTimeout(debounceTimer)
  const reqSeq = ++searchSeq
  if (!val.trim()) {
    fuzzyResults.value = []
    ftsResults.value = []
    federatedResults.value = []
    federatedCounts.value = {}
    tookMs.value = null
    loadingDeep.value = false
    return
  }
  if (selectedEntityScope.value === 'all' || selectedEntityScope.value === 'articles' || !hasEngineeringScopes.value) {
    fuzzyResults.value = search.fuzzySuggest(val, 8, selectedAudience.value)
  } else {
    fuzzyResults.value = []
  }
  debounceTimer = setTimeout(async () => {
    if (isUnmounted || reqSeq !== searchSeq) return
    loadingDeep.value = true
    try {
      const wantArticles = !hasEngineeringScopes.value || selectedEntityScope.value === 'all' || selectedEntityScope.value === 'articles'
      const wantFederated = hasEngineeringScopes.value
      const [docRes, fedRes] = await Promise.all([
        wantArticles
          ? search.deepSearch({
              q: val,
              audience: selectedAudience.value || undefined,
              limit: 10,
              log: false
            })
          : Promise.resolve({ items: [], took_ms: null }),
        wantFederated && typeof search.federatedSearch === 'function'
          ? search.federatedSearch({
              q: val,
              scope: selectedEntityScope.value,
              audience: selectedAudience.value || undefined,
              limit_per_group: selectedEntityScope.value === 'all' ? 5 : 12
            }).catch(() => ({ items: [], counts: {}, took_ms: null }))
          : Promise.resolve({ items: [], counts: {}, took_ms: null })
      ])
      if (isUnmounted || reqSeq !== searchSeq) return
      ftsResults.value = docRes?.items || []
      federatedResults.value = fedRes?.items || []
      federatedCounts.value = {
        ...(fedRes?.counts || {}),
        articles: (docRes?.items || []).length || fedRes?.counts?.articles || 0
      }
      tookMs.value = fedRes?.took_ms ?? docRes?.took_ms ?? null
    } catch {
      if (!isUnmounted && reqSeq === searchSeq) {
        ftsResults.value = []
        federatedResults.value = []
        tookMs.value = null
      }
    } finally {
      if (!isUnmounted && reqSeq === searchSeq) {
        loadingDeep.value = false
      }
    }
  }, 90)
}

onBeforeUnmount(() => {
  isUnmounted = true
  clearTimeout(debounceTimer)
})

watch(() => search.paletteOpen, (open) => {
  if (open) {
    activeIndex.value = 0
    nextTick(() => inputRef.value?.focus())
  }
})

watch([query, selectedAudience, selectedEntityScope], ([val]) => {
  runSearch(val)
})

function moveSelection(delta) {
  const len = query.value.trim() ? combinedResults.value.length : quickActions.value.length
  if (!len) return
  activeIndex.value = (activeIndex.value + delta + len) % len
  nextTick(() => {
    const activeEl = listRef.value?.querySelector(`#cmd-opt-${activeIndex.value}`)
    activeEl?.scrollIntoView?.({ block: 'nearest' })
  })
}

function runQuickAction(act) {
  search.closePalette()
  act.run()
}

function navigateToItem(item) {
  if (query.value.trim()) {
    search.recordRecentSearch(query.value)
  }
  search.closePalette()
  if (item.route && item.kind && item.kind !== 'article') {
    router.push(item.route)
    return
  }
  const hash = item.matched_section?.id ? `#${item.matched_section.id}` : ''
  router.push(`/docs/${item.slug}${hash}`)
}

function openSelected() {
  if (!query.value.trim()) {
    const act = quickActions.value[activeIndex.value]
    if (act) runQuickAction(act)
    return
  }
  if (combinedResults.value[activeIndex.value]) {
    navigateToItem(combinedResults.value[activeIndex.value])
  } else if (query.value.trim()) {
    goFullSearch()
  }
}

function goFullSearch() {
  const qVal = query.value.trim()
  if (qVal) {
    search.recordRecentSearch(qVal)
  }
  search.closePalette()
  const qObj = {}
  if (qVal) qObj.q = qVal
  if (selectedAudience.value) qObj.audience = selectedAudience.value
  router.push({ path: '/search', query: qObj })
}
</script>
