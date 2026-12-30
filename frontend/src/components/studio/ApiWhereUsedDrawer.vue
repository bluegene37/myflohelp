<!-- Gene - Dec 30, 2026: Slide-over drawer showing where a myFLO API endpoint is used across uniPaaS, Chips HTML/JS, Offline/Mobile App, and External integrations -->
<template>
  <Teleport to="body">
    <div
      v-if="open && endpoint"
      class="fixed inset-0 z-[65] flex justify-end bg-black/45 backdrop-blur-[1px]"
      role="dialog"
      aria-modal="true"
      :aria-label="`Where used for ${endpoint.http_method} ${endpoint.route}`"
      @click.self="$emit('close')"
    >
      <div class="flex h-full w-full max-w-2xl flex-col bg-white shadow-2xl dark:bg-[#0F1C17]">
        <!-- Header -->
        <div class="flex items-start justify-between gap-3 border-b border-[#E2EDE7] px-5 py-4 dark:border-[#1E332B]">
          <div class="min-w-0 space-y-1.5">
            <div class="flex flex-wrap items-center gap-2">
              <Compass class="h-4 w-4 shrink-0 text-[#0A8F5C]" />
              <h2 class="text-base font-extrabold text-[#10221B] dark:text-[#EDF5F0]">Where Used</h2>
              <span
                v-if="verifiedCount > 0"
                class="rounded-full border border-[#C8E9D7] bg-[#ECF7F1] px-2 py-0.5 font-mono text-[10px] font-bold text-[#077349] dark:border-[#1E332B] dark:bg-[#173026] dark:text-[#72CA9B]"
              >
                {{ verifiedCount }} code reference{{ verifiedCount === 1 ? '' : 's' }}
              </span>
              <span
                v-else
                class="rounded-full border border-slate-200 bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
              >
                Area mapping
              </span>
            </div>

            <div class="flex flex-wrap items-center gap-1.5">
              <span :class="methodBadgeClass(endpoint.http_method)">{{ endpoint.http_method }}</span>
              <code class="font-mono text-xs font-bold text-[#10221B] break-all dark:text-[#EDF5F0]">
                {{ endpoint.route }}
              </code>
            </div>

            <p v-if="endpoint.title" class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
              {{ endpoint.title }}
              <span v-if="endpoint.controller_name">
                &middot; <span class="font-mono">{{ endpoint.controller_name }}</span>
              </span>
            </p>
          </div>

          <div class="flex shrink-0 items-center gap-1.5">
            <button
              v-if="canManage"
              type="button"
              @click="$emit('edit', endpoint)"
              class="myflo-btn-secondary !px-2.5 !py-1.5 !text-xs"
              title="Edit endpoint & manual Where Used locations"
            >
              <SquarePen class="h-3.5 w-3.5" />
              Edit
            </button>
            <button
              type="button"
              @click="$emit('close')"
              class="myflo-btn-secondary !px-2.5 !py-1.5 !text-xs"
              title="Close Where Used drawer"
              aria-label="Close Where Used drawer"
            >
              <X class="h-3.5 w-3.5" />
            </button>
          </div>
        </div>

        <!-- Product Areas Summary & Surface Tabs -->
        <div class="border-b border-[#E2EDE7] bg-[#F8FCFA] px-5 py-3 space-y-2.5 dark:border-[#1E332B] dark:bg-[#0B1411]">
          <!-- Product Areas -->
          <div v-if="areas.length" class="space-y-1">
            <div class="text-[10px] font-bold uppercase tracking-wider text-[#4B6359] dark:text-[#98B3A7]">
              Product Parts &amp; Areas
            </div>
            <div class="flex flex-wrap gap-1.5">
              <span
                v-for="area in areas"
                :key="area"
                class="rounded-full border border-[#DCEAE2] bg-white px-2.5 py-0.5 text-[11px] font-semibold text-[#194A35] dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#CDE3D7]"
              >
                {{ area }}
              </span>
            </div>
          </div>

          <!-- Surface Filter Tabs -->
          <div class="flex flex-wrap items-center gap-1.5">
            <button
              v-for="tab in surfaceTabs"
              :key="tab.id"
              type="button"
              @click="activeTab = tab.id"
              class="inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-semibold transition"
              :class="activeTab === tab.id
                ? 'border-[#0A8F5C] bg-[#0A8F5C] text-white'
                : 'border-[#DCEAE2] bg-white text-[#4B6359] hover:border-[#0A8F5C] dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#98B3A7]'"
            >
              <component :is="tab.icon" class="h-3 w-3 shrink-0" />
              <span>{{ tab.label }}</span>
              <span class="font-mono text-[10px] opacity-85">{{ tab.count }}</span>
            </button>
          </div>

          <!-- Drawer Search (shown when multiple entries exist) -->
          <div v-if="usages.length > 4" class="relative">
            <Search class="absolute left-3 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-[#4B6359] dark:text-[#98B3A7]" />
            <input
              v-model="drawerQuery"
              type="text"
              placeholder="Filter programs, HTML files, JS functions, or app modules..."
              class="w-full rounded-lg border border-[#DCEAE2] bg-white pl-8 pr-7 py-1.5 text-xs focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#121F1A]"
            />
            <button
              v-if="drawerQuery"
              type="button"
              @click="drawerQuery = ''"
              aria-label="Clear filter"
              class="absolute right-2 top-1/2 -translate-y-1/2 rounded p-0.5 text-[#5D7A6E] hover:bg-[#E2EDE7] dark:text-[#98B3A7] dark:hover:bg-[#1E332B]"
            >
              <X class="h-3.5 w-3.5" />
            </button>
          </div>
        </div>

        <!-- Body: Grouped Where Used References -->
        <div class="flex-1 overflow-y-auto px-5 py-4 space-y-4">
          <!-- Offline / Mobile App Callout when endpoint is exclusively app-used -->
          <div
            v-if="isAppOnlyEndpoint && activeTab === 'all'"
            class="flex items-start gap-3 rounded-xl border border-indigo-200 bg-indigo-50/70 px-3.5 py-2.5 text-xs text-indigo-900 dark:border-indigo-900/60 dark:bg-indigo-950/35 dark:text-indigo-200"
          >
            <Smartphone class="mt-0.5 h-4 w-4 shrink-0 text-indigo-600 dark:text-indigo-300" />
            <div class="space-y-0.5">
              <div class="font-bold">
                {{ endpoint.api_group === 'v2-offline' ? 'Used in the myFLO Offline Mobile App (V2)' : 'Used in the myFLO Mobile App' }}
              </div>
              <p class="text-[11px] opacity-90">
                This endpoint serves the Flutter mobile app rather than Chips HTML web templates or uniPaaS desktop screens.
              </p>
            </div>
          </div>

          <div
            v-if="!filteredUsages.length"
            class="rounded-2xl border border-dashed border-[#CFE2D7] bg-[#F6FAF8] p-10 text-center text-xs text-[#4B6359] space-y-1.5 dark:border-[#1E332B] dark:bg-[#0B1411] dark:text-[#98B3A7]"
          >
            <Compass class="mx-auto h-7 w-7 text-[#0A8F5C]" />
            <div class="font-bold text-sm text-[#10221B] dark:text-[#EDF5F0]">
              {{ usages.length ? 'No references match this tab or filter.' : 'No usage locations recorded yet.' }}
            </div>
            <p v-if="!usages.length">
              Run a local Where Used scan or edit this endpoint to document where it is called.
            </p>
          </div>

          <div v-for="group in groupedUsages" :key="group.key" class="space-y-2">
            <div class="flex items-center justify-between">
              <div class="flex items-center gap-2">
                <span :class="group.badgeClass">{{ group.title }}</span>
                <span class="font-mono text-[10px] text-[#4B6359] dark:text-[#98B3A7]">
                  {{ group.items.length }}
                </span>
              </div>
              <span class="text-[10px] text-[#5D7A6E] dark:text-[#84A396]">{{ group.subtitle }}</span>
            </div>

            <div class="space-y-2">
              <article
                v-for="(u, idx) in group.items"
                :key="`${group.key}-${idx}-${u.target}-${u.file}-${u.line || 0}`"
                class="rounded-xl border border-[#E2EDE7] bg-[#FCFDFC] p-3.5 text-xs space-y-2 dark:border-[#1E332B] dark:bg-[#121F1A]"
              >
                <div class="flex flex-wrap items-start justify-between gap-2">
                  <div class="min-w-0 space-y-1">
                    <div class="flex flex-wrap items-center gap-1.5">
                      <span :class="sourcePillClass(u.source_type)">
                        {{ sourceShortLabel(u.source_type) }}
                      </span>
                      <span class="font-bold text-[#10221B] break-all dark:text-[#EDF5F0]">
                        {{ u.target }}
                      </span>
                      <span
                        v-if="u.line"
                        class="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-slate-700 dark:bg-slate-800 dark:text-slate-300"
                      >
                        line {{ u.line }}
                      </span>
                      <span
                        v-if="u.inferred"
                        class="rounded-full border border-amber-200 bg-amber-50 px-2 py-0.5 text-[10px] font-semibold text-amber-800 dark:border-amber-900/60 dark:bg-amber-950/40 dark:text-amber-300"
                        title="Mapped from endpoint group, controller, or architecture rather than a static string match"
                      >
                        Area match
                      </span>
                      <span
                        v-else
                        class="rounded-full border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-[10px] font-semibold text-emerald-800 dark:border-emerald-900/60 dark:bg-emerald-950/40 dark:text-emerald-300"
                      >
                        Verified
                      </span>
                    </div>

                    <div v-if="u.area" class="text-[11px] font-semibold text-[#077349] dark:text-[#72CA9B]">
                      {{ u.area }}
                    </div>
                  </div>

                  <div class="flex shrink-0 items-center gap-1.5">
                    <!-- Jump directly to uniPaaS program in Database Map -->
                    <RouterLink
                      v-if="u.source_type === 'unipaas' && u.program_id"
                      :to="{ path: '/studio/schema-map', query: { tab: 'programs', prog: String(u.program_id) } }"
                      @click="$emit('close')"
                      class="inline-flex items-center gap-1 rounded-lg border border-purple-200 bg-purple-50 px-2.5 py-1 text-[11px] font-semibold text-purple-700 hover:bg-purple-100 transition dark:border-purple-900/60 dark:bg-purple-950/40 dark:text-purple-300 dark:hover:bg-purple-950/70"
                      title="Inspect this uniPaaS program in Database Map"
                    >
                      <ExternalLink class="h-3 w-3" />
                      Database Map
                    </RouterLink>

                    <button
                      v-if="u.file"
                      type="button"
                      @click="copyFilePath(u.file, `${group.key}-${idx}`)"
                      class="inline-flex items-center gap-1 rounded-lg border border-[#DCEAE2] bg-white px-2 py-1 text-[10px] font-semibold text-[#4B6359] hover:border-[#0A8F5C] hover:text-[#0A8F5C] dark:border-[#1E332B] dark:bg-[#0B1411] dark:text-[#98B3A7]"
                      title="Copy file path"
                    >
                      <Check v-if="copiedId === `${group.key}-${idx}`" class="h-3 w-3 text-[#0A8F5C]" />
                      <Copy v-else class="h-3 w-3" />
                      {{ copiedId === `${group.key}-${idx}` ? 'Copied' : 'Copy Path' }}
                    </button>
                  </div>
                </div>

                <!-- File / Symbol / uniPaaS Metadata Row -->
                <div class="flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
                  <span v-if="u.file" class="inline-flex items-center gap-1 min-w-0">
                    <FileCode2 class="h-3 w-3 shrink-0 opacity-75" />
                    <code class="rounded bg-[#F0F6F3] px-1.5 py-0.5 font-mono text-[10px] break-all dark:bg-[#0B1411]">
                      {{ u.file }}<template v-if="u.line">:{{ u.line }}</template>
                    </code>
                  </span>
                  <span v-if="u.symbol && u.source_type !== 'unipaas'" class="inline-flex items-center gap-1">
                    Function:
                    <code class="rounded bg-[#F0F6F3] px-1.5 py-0.5 font-mono text-[10px] dark:bg-[#0B1411]">
                      {{ u.symbol }}
                    </code>
                  </span>
                  <span v-if="u.program_folder" class="inline-flex items-center gap-1">
                    Folder:
                    <strong class="text-[#10221B] dark:text-[#EDF5F0]">{{ u.program_folder }}</strong>
                  </span>
                  <span v-if="u.program_public" class="inline-flex items-center gap-1">
                    Public Name:
                    <code class="rounded bg-purple-50 px-1.5 py-0.5 font-mono text-[10px] text-purple-800 dark:bg-purple-950/40 dark:text-purple-200">
                      {{ u.program_public }}
                    </code>
                  </span>
                </div>

                <p v-if="u.relation" class="text-[11px] text-[#233E33] dark:text-[#CDE3D7]">
                  {{ u.relation }}
                </p>

                <div v-if="u.snippet" class="rounded-lg border border-[#E2EDE7] bg-[#F6FAF8] px-2.5 py-1.5 dark:border-[#1E332B] dark:bg-[#0B1411]">
                  <code class="font-mono text-[10px] text-[#194A35] break-all dark:text-[#98CBB0]">
                    {{ u.snippet }}
                  </code>
                </div>
              </article>
            </div>
          </div>
        </div>

        <!-- Footer -->
        <div class="flex flex-wrap items-center justify-between gap-2 border-t border-[#E2EDE7] bg-[#F8FCFA] px-5 py-3 text-[11px] text-[#4B6359] dark:border-[#1E332B] dark:bg-[#0B1411] dark:text-[#98B3A7]">
          <span>
            Showing {{ filteredUsages.length }} of {{ usages.length }} usage reference{{ usages.length === 1 ? '' : 's' }}
          </span>
          <span v-if="canManage">
            Need to add a custom screen or partner caller? Click <strong>Edit</strong>.
          </span>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
// Gene - Dec 30, 2026: Interactive slide-over drawer displaying Where Used references across uniPaaS, Chips HTML/JS, and Mobile/Offline App
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'
import {
  Check,
  Compass,
  Copy,
  Database,
  ExternalLink,
  FileCode2,
  Globe,
  Layers,
  Plug,
  Search,
  Smartphone,
  SquarePen,
  X
} from 'lucide-vue-next'
import { useUiStore } from '@/stores/ui'

const props = defineProps({
  open: { type: Boolean, default: false },
  endpoint: { type: Object, default: null },
  canManage: { type: Boolean, default: false }
})

const emit = defineEmits(['close', 'edit'])
const ui = useUiStore()

const activeTab = ref('all')
const drawerQuery = ref('')
const copiedId = ref('')
let copyTimer = null

watch(
  () => [props.open, props.endpoint?.id],
  () => {
    activeTab.value = 'all'
    drawerQuery.value = ''
  }
)

const usages = computed(() => {
  const list = props.endpoint?.usages
  return Array.isArray(list) ? list : []
})

const areas = computed(() => {
  const list = props.endpoint?.usage_areas
  return Array.isArray(list) ? list : []
})

const verifiedCount = computed(() => usages.value.filter((u) => !u.inferred).length)

const isAppOnlyEndpoint = computed(() => {
  if (!usages.value.length) return false
  return usages.value.every((u) => u.source_type === 'offline_app' || u.source_type === 'mobile_app')
})

const tabCounts = computed(() => {
  let unipaas = 0
  let web = 0
  let app = 0
  let external = 0
  for (const u of usages.value) {
    if (u.source_type === 'unipaas') unipaas += 1
    else if (u.source_type === 'chips_html' || u.source_type === 'chips_js') web += 1
    else if (u.source_type === 'offline_app' || u.source_type === 'mobile_app') app += 1
    else external += 1
  }
  return { all: usages.value.length, unipaas, web, app, external }
})

const surfaceTabs = computed(() => {
  const c = tabCounts.value
  const tabs = [{ id: 'all', label: 'All', count: c.all, icon: Layers }]
  if (c.unipaas > 0) tabs.push({ id: 'unipaas', label: 'uniPaaS', count: c.unipaas, icon: Database })
  if (c.web > 0) tabs.push({ id: 'web', label: 'HTML / Web', count: c.web, icon: Globe })
  if (c.app > 0) tabs.push({ id: 'app', label: 'Offline / Mobile App', count: c.app, icon: Smartphone })
  if (c.external > 0) tabs.push({ id: 'external', label: 'External / Utility', count: c.external, icon: Plug })
  return tabs
})

const filteredUsages = computed(() => {
  const q = drawerQuery.value.trim().toLowerCase()
  return usages.value.filter((u) => {
    if (activeTab.value === 'unipaas' && u.source_type !== 'unipaas') return false
    if (activeTab.value === 'web' && u.source_type !== 'chips_html' && u.source_type !== 'chips_js') return false
    if (activeTab.value === 'app' && u.source_type !== 'offline_app' && u.source_type !== 'mobile_app') return false
    if (activeTab.value === 'external' && u.source_type !== 'external') return false
    if (!q) return true
    const hay = [
      u.target,
      u.area,
      u.file,
      u.symbol,
      u.program_public,
      u.program_folder,
      u.relation,
      u.via,
      u.snippet
    ]
      .filter(Boolean)
      .join(' ')
      .toLowerCase()
    return hay.includes(q)
  })
})

const groupedUsages = computed(() => {
  const defs = [
    {
      key: 'unipaas',
      title: 'uniPaaS Programs',
      subtitle: 'Programs rendering templates or invoking this endpoint',
      badgeClass: 'rounded-full bg-purple-100 px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wider text-purple-800 dark:bg-purple-950/60 dark:text-purple-300',
      match: (u) => u.source_type === 'unipaas'
    },
    {
      key: 'web',
      title: 'Web Portal (Chips HTML & JS)',
      subtitle: 'HTML Merge templates and client scripts',
      badgeClass: 'rounded-full bg-emerald-100 px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wider text-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300',
      match: (u) => u.source_type === 'chips_html' || u.source_type === 'chips_js'
    },
    {
      key: 'app',
      title: 'myFLO Offline & Mobile App',
      subtitle: 'Flutter V2 offline-first & mobile app consumers',
      badgeClass: 'rounded-full bg-indigo-100 px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wider text-indigo-800 dark:bg-indigo-950/60 dark:text-indigo-300',
      match: (u) => u.source_type === 'offline_app' || u.source_type === 'mobile_app'
    },
    {
      key: 'external',
      title: 'External Integrations & Utilities',
      subtitle: 'Webhooks, third-party services, or internal API utilities',
      badgeClass: 'rounded-full bg-slate-200 px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wider text-slate-700 dark:bg-slate-800 dark:text-slate-200',
      match: (u) => u.source_type === 'external'
    }
  ]

  return defs
    .map((d) => ({ ...d, items: filteredUsages.value.filter(d.match) }))
    .filter((g) => g.items.length > 0)
})

function sourceShortLabel(src) {
  const map = {
    unipaas: 'uniPaaS',
    chips_html: 'HTML',
    chips_js: 'JS',
    offline_app: 'Offline App',
    mobile_app: 'Mobile App',
    external: 'External'
  }
  return map[src] || src
}

function sourcePillClass(src) {
  const base = 'rounded px-1.5 py-0.5 text-[10px] font-bold uppercase tracking-wide'
  if (src === 'unipaas') return `${base} bg-purple-100 text-purple-800 dark:bg-purple-950/70 dark:text-purple-300`
  if (src === 'chips_html') return `${base} bg-emerald-100 text-emerald-800 dark:bg-emerald-950/70 dark:text-emerald-300`
  if (src === 'chips_js') return `${base} bg-teal-100 text-teal-800 dark:bg-teal-950/70 dark:text-teal-300`
  if (src === 'offline_app') return `${base} bg-violet-100 text-violet-800 dark:bg-violet-950/70 dark:text-violet-300`
  if (src === 'mobile_app') return `${base} bg-sky-100 text-sky-800 dark:bg-sky-950/70 dark:text-sky-300`
  return `${base} bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300`
}

function methodBadgeClass(method) {
  const m = String(method || 'GET').toUpperCase()
  const base = 'inline-flex items-center justify-center rounded-md px-1.5 py-0.5 font-mono text-[10px] font-extrabold tracking-wide'
  if (m === 'GET') return `${base} bg-emerald-100 text-emerald-800 dark:bg-emerald-950/70 dark:text-emerald-300`
  if (m === 'POST') return `${base} bg-blue-100 text-blue-800 dark:bg-blue-950/70 dark:text-blue-300`
  if (m === 'PATCH') return `${base} bg-amber-100 text-amber-800 dark:bg-amber-950/70 dark:text-amber-300`
  if (m === 'PUT') return `${base} bg-violet-100 text-violet-800 dark:bg-violet-950/70 dark:text-violet-300`
  if (m === 'DELETE') return `${base} bg-rose-100 text-rose-800 dark:bg-rose-950/70 dark:text-rose-300`
  if (m === 'SIGNALR') return `${base} bg-cyan-100 text-cyan-800 dark:bg-cyan-950/70 dark:text-cyan-300`
  return `${base} bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-200`
}

async function copyFilePath(path, id) {
  try {
    await navigator.clipboard.writeText(path)
    copiedId.value = id
    if (copyTimer) clearTimeout(copyTimer)
    copyTimer = setTimeout(() => {
      copiedId.value = ''
    }, 1600)
    ui.notify('Path copied to clipboard.', 'success')
  } catch {
    ui.notify('Clipboard copy failed.', 'error')
  }
}

function handleKeydown(e) {
  if (props.open && e.key === 'Escape') {
    emit('close')
  }
}

onMounted(() => {
  window.addEventListener('keydown', handleKeydown)
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', handleKeydown)
  if (copyTimer) clearTimeout(copyTimer)
})
</script>
