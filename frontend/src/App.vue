<!-- Gene - Dec 12, 2026: Root application shell with global Ctrl+K listener and toast notifications -->
<template>
  <div class="min-h-screen flex flex-col">
    <!-- Gene - Dec 26, 2026: Keyboard skip-to-content accessibility link -->
    <a
      href="#main-content"
      class="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-[120] focus:rounded-lg focus:bg-[#0A8F5C] focus:px-3 focus:py-2 focus:text-xs focus:font-semibold focus:text-white focus:shadow-lg"
    >
      Skip to main content
    </a>
    <StagingBanner v-if="!route.meta.chromeless" />
    <TopNav v-if="!route.meta.chromeless && !isStudioRoute" />
    <main id="main-content" class="flex-1">
      <RouterView />
    </main>

    <footer
      v-if="!route.meta.chromeless && !isStudioRoute"
      class="no-print border-t border-[#E2EDE7] bg-white/80 py-6 text-xs text-[#4B6359] dark:border-[#1E332B] dark:bg-[#0B1411] dark:text-[#98B3A7]"
    >
      <div class="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 sm:px-6">
        <div class="flex items-center gap-3">
          <img src="/myflo-logo.png" alt="myFLO" class="h-5 w-auto" />
          <span>&bull; Copyright e-Net Solutions</span>
          <!-- Gene - Dec, 16, 2026: Show release version and local release timestamp -->
          <span
            v-if="runtime.releaseBadgeText"
            class="rounded-full bg-[#ECF7F1] px-2 py-0.5 font-mono text-[11px] font-medium text-[#077349] dark:bg-[#173026] dark:text-[#52B667]"
          >
            {{ runtime.releaseBadgeText }}
          </span>
        </div>
        <div class="flex flex-wrap items-center gap-4">
          <a :href="`mailto:${runtime.support.email}`" class="hover:text-[#0A8F5C]">{{ runtime.support.email }}</a>
          <span v-if="runtime.support.phone">&bull; {{ runtime.support.phone }}</span>
          <RouterLink v-if="!auth.isAuthenticated" to="/login" class="hover:text-[#0A8F5C]">Staff Login</RouterLink>
          <RouterLink v-else to="/studio" class="font-medium text-[#0A8F5C] hover:underline">Authoring Studio</RouterLink>
        </div>
      </div>
    </footer>

    <!-- Gene - Dec 22, 2026: Mount CommandPalette lazily on first open to trim initial JS bundle -->
    <CommandPalette v-if="!route.meta.chromeless && (search.paletteOpen || paletteActivated)" />

    <!-- Gene - Dec 26, 2026: Global accessible confirmation modal -->
    <ConfirmDialog />

    <!-- Toast Container -->
    <!-- Gene - Dec, 25, 2026: accessible live region with dismissible success/error/warning/info toasts -->
    <div
      role="status"
      aria-live="polite"
      aria-atomic="false"
      class="no-print fixed bottom-4 right-4 z-[90] flex max-w-sm flex-col gap-2"
    >
      <div
        v-for="t in ui.toasts"
        :key="t.id"
        class="flex items-start justify-between gap-3 rounded-xl border px-4 py-2.5 text-sm font-medium shadow-lg backdrop-blur transition"
        :class="t.type === 'error'
          ? 'border-red-200 bg-red-50/95 text-red-800 dark:border-red-900 dark:bg-red-950/90 dark:text-red-200'
          : t.type === 'warning'
            ? 'border-amber-300 bg-amber-50/95 text-amber-900 dark:border-amber-800 dark:bg-amber-950/90 dark:text-amber-200'
            : t.type === 'info'
              ? 'border-sky-200 bg-sky-50/95 text-sky-900 dark:border-sky-900 dark:bg-sky-950/90 dark:text-sky-200'
              : 'border-[#A9DFC3] bg-white/95 text-[#055C3A] dark:border-[#1E332B] dark:bg-[#121F1A]/95 dark:text-[#72CA9B]'"
      >
        <span class="min-w-0 break-words">{{ t.message }}</span>
        <button
          type="button"
          @click="ui.dismissToast(t.id)"
          aria-label="Dismiss notification"
          class="shrink-0 rounded p-0.5 opacity-70 hover:opacity-100"
        >
          &times;
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
// Gene - Dec 12, 2026: Global Ctrl+K shortcut handler and layout state
// Gene - Dec 22, 2026: Async-load CommandPalette and defer search index load on Studio/login routes
import { computed, defineAsyncComponent, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useRuntimeStore } from '@/stores/runtime'
import { useSearchStore } from '@/stores/search'
import { useUiStore } from '@/stores/ui'
import StagingBanner from '@/components/layout/StagingBanner.vue'
import TopNav from '@/components/layout/TopNav.vue'
import ConfirmDialog from '@/components/shared/ConfirmDialog.vue'
const CommandPalette = defineAsyncComponent(() => import('@/components/search/CommandPalette.vue'))

const route = useRoute()
const auth = useAuthStore()
const runtime = useRuntimeStore()
const search = useSearchStore()
const ui = useUiStore()

const isStudioRoute = computed(() => route.path.startsWith('/studio'))
const paletteActivated = ref(false)

watch(
  () => search.paletteOpen,
  (open) => {
    if (open) paletteActivated.value = true
  }
)

watch(isStudioRoute, (inStudio) => {
  if (!inStudio && !route.meta.chromeless && route.path !== '/login' && !search.indexLoaded) {
    search.loadSearchIndex()
  }
})

function handleGlobalKeydown(e) {
  // Gene - Dec 26, 2026: Do not trigger global Ctrl+K palette inside chromeless Chips embed iframes
  if (route.meta.chromeless) return
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
    e.preventDefault()
    if (search.paletteOpen) {
      search.closePalette()
    } else {
      search.openPalette()
    }
  }
}

onMounted(() => {
  window.addEventListener('keydown', handleGlobalKeydown)
  // Gene - Dec, 16, 2026: Check auth session in background without blocking public routes
  auth.fetchMe()
  runtime.loadRuntime()
  // Gene - Dec 22, 2026: Skip eager search index fetch on Studio/login/chromeless routes
  if (!isStudioRoute.value && !route.meta.chromeless && route.path !== '/login') {
    search.loadSearchIndex()
  }
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', handleGlobalKeydown)
})
</script>
