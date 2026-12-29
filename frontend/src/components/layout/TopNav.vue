<!-- Gene - Dec 12, 2026: Public top navigation bar with myFLO logo, Ctrl+K trigger, theme switch, and Staff Studio link -->
<template>
  <header class="no-print sticky top-[var(--myflo-banner-h,0px)] z-40 border-b border-[#E2EDE7] bg-white/90 backdrop-blur-md dark:border-[#1E332B] dark:bg-[#0B1411]/90">
    <div class="h-1 w-full myflo-hero-gradient"></div>
    <!--
    <div class="mx-auto flex h-14 max-w-7xl items-center justify-between gap-3 px-4 sm:px-6">
      <div class="flex items-center gap-3">
        <RouterLink to="/" class="flex items-center gap-2.5 group">
          <img src="/myflo-logo.png" alt="myFLO" class="h-7 w-auto transition group-hover:opacity-90" />
          <span class="hidden sm:inline-flex items-center rounded-full bg-[#ECF7F1] px-2.5 py-0.5 text-xs font-semibold text-[#0A8F5C] border border-[#C8E9D7] dark:bg-[#122920] dark:border-[#1E332B] dark:text-[#52B667]">
            Help Center
          </span>
        </RouterLink>
      </div>

      <button
        type="button"
        @click="search.openPalette()"
        class="flex flex-1 max-w-md items-center justify-between gap-3 rounded-xl border border-[#DCEAE2] bg-[#F6FAF8] px-3.5 py-1.5 text-sm text-[#4B6359] transition hover:border-[#0A8F5C] hover:bg-white dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#98B3A7] dark:hover:border-[#52B667]"
      >
        <span class="flex items-center gap-2 truncate">
          <Search class="h-4 w-4 text-[#0A8F5C]" />
          <span class="truncate">Search manuals, screens, release notes...</span>
        </span>
        <kbd class="hidden sm:inline-flex items-center rounded border border-[#DCEAE2] bg-white px-1.5 py-0.5 font-mono text-[11px] font-medium text-[#4B6359] dark:border-[#2A4238] dark:bg-[#0B1411] dark:text-[#98B3A7]">
          Ctrl K
        </kbd>
      </button>

      <div class="flex items-center gap-2">
    -->
    <!-- Gene - Dec, 25, 2026: add min-w-0 and shrink-0 so mobile header stays inside 375px viewports -->
    <div class="mx-auto flex h-14 max-w-7xl items-center justify-between gap-2 sm:gap-3 px-3 sm:px-6">
      <div class="flex shrink-0 items-center gap-2 sm:gap-3">
        <RouterLink to="/" class="flex items-center gap-2.5 group">
          <img src="/myflo-logo.png" alt="myFLO" class="h-6 sm:h-7 w-auto shrink-0 transition group-hover:opacity-90" />
          <span class="hidden sm:inline-flex items-center rounded-full bg-[#ECF7F1] px-2.5 py-0.5 text-xs font-semibold text-[#0A8F5C] border border-[#C8E9D7] dark:bg-[#122920] dark:border-[#1E332B] dark:text-[#52B667]">
            Help Center
          </span>
        </RouterLink>
      </div>

      <!-- Ctrl+K Trigger Pill -->
      <button
        type="button"
        @click="search.openPalette()"
        aria-label="Open quick search"
        class="flex min-w-0 flex-1 max-w-md items-center justify-between gap-2 sm:gap-3 rounded-xl border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 sm:px-3.5 py-1.5 text-sm text-[#4B6359] transition hover:border-[#0A8F5C] hover:bg-white dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#98B3A7] dark:hover:border-[#52B667]"
      >
        <span class="flex min-w-0 items-center gap-2">
          <Search class="h-4 w-4 shrink-0 text-[#0A8F5C]" />
          <span class="truncate sm:hidden">Search help...</span>
          <span class="hidden sm:inline truncate">Search manuals, screens, release notes...</span>
        </span>
        <kbd class="hidden sm:inline-flex shrink-0 items-center rounded border border-[#DCEAE2] bg-white px-1.5 py-0.5 font-mono text-[11px] font-medium text-[#4B6359] dark:border-[#2A4238] dark:bg-[#0B1411] dark:text-[#98B3A7]">
          Ctrl K
        </kbd>
      </button>

      <div class="flex shrink-0 items-center gap-1 sm:gap-2">
        <RouterLink
          to="/search"
          class="hidden lg:inline-flex items-center rounded-lg px-2.5 py-1.5 text-sm font-medium text-[#4B6359] hover:bg-[#ECF7F1] hover:text-[#0A8F5C] dark:text-[#98B3A7] dark:hover:bg-[#121F1A]"
        >
          Browse All
        </RouterLink>

        <!-- Gene - Dec, 17, 2026: Top-level navigation link to the public Workflows gallery -->
        <RouterLink
          to="/workflows"
          class="hidden sm:inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-sm font-medium text-[#4B6359] hover:bg-[#ECF7F1] hover:text-[#0A8F5C] dark:text-[#98B3A7] dark:hover:bg-[#121F1A]"
        >
          <Workflow class="h-4 w-4 text-[#0A8F5C]" />
          Workflows
        </RouterLink>

        <!-- Gene - Dec 29, 2026: Developer/admin quick link to the categorized API Reference -->
        <RouterLink
          v-if="auth.hasMenu('api_catalog')"
          to="/studio/api-catalog"
          class="hidden md:inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-sm font-medium text-[#4B6359] hover:bg-[#ECF7F1] hover:text-[#0A8F5C] dark:text-[#98B3A7] dark:hover:bg-[#121F1A]"
        >
          <Code2 class="h-4 w-4 text-[#0A8F5C]" />
          API Reference
        </RouterLink>

        <button
          type="button"
          @click="ui.toggleDark()"
          :title="ui.dark ? 'Switch to light mode' : 'Switch to dark mode'"
          :aria-label="ui.dark ? 'Switch to light mode' : 'Switch to dark mode'"
          class="rounded-lg p-2 text-[#4B6359] hover:bg-[#ECF7F1] hover:text-[#0A8F5C] dark:text-[#98B3A7] dark:hover:bg-[#121F1A]"
        >
          <Sun v-if="ui.dark" class="h-4 w-4" />
          <Moon v-else class="h-4 w-4" />
        </button>

        <template v-if="auth.isAuthenticated">
          <RouterLink
            to="/studio"
            class="myflo-btn-primary !px-3 !py-1.5 !text-xs"
          >
            <LayoutDashboard class="h-3.5 w-3.5" />
            <span class="hidden sm:inline">Studio</span>
          </RouterLink>
        </template>
        <template v-else>
          <RouterLink
            to="/login"
            class="myflo-btn-secondary !px-3 !py-1.5 !text-xs"
          >
            <LogIn class="h-3.5 w-3.5" />
            <span class="hidden sm:inline">Staff Login</span>
          </RouterLink>
        </template>

        <!-- Gene - Dec, 25, 2026: mobile menu button exposing Browse All and Workflows on narrow screens -->
        <button
          type="button"
          @click="mobileMenuOpen = !mobileMenuOpen"
          :aria-expanded="mobileMenuOpen"
          aria-label="Toggle navigation menu"
          class="lg:hidden rounded-lg p-2 text-[#4B6359] hover:bg-[#ECF7F1] hover:text-[#0A8F5C] dark:text-[#98B3A7] dark:hover:bg-[#121F1A]"
        >
          <X v-if="mobileMenuOpen" class="h-4 w-4" />
          <Menu v-else class="h-4 w-4" />
        </button>
      </div>
    </div>

    <!-- Gene - Dec, 25, 2026: responsive mobile navigation dropdown panel -->
    <nav
      v-if="mobileMenuOpen"
      aria-label="Mobile navigation"
      class="lg:hidden border-t border-[#E2EDE7] bg-white px-4 py-3 space-y-1 text-sm shadow-lg dark:border-[#1E332B] dark:bg-[#0B1411]"
    >
      <RouterLink
        to="/"
        @click="mobileMenuOpen = false"
        class="flex items-center gap-2 rounded-lg px-3 py-2 font-medium text-[#10221B] hover:bg-[#ECF7F1] hover:text-[#0A8F5C] dark:text-[#EDF5F0] dark:hover:bg-[#121F1A]"
      >
        <Home class="h-4 w-4 text-[#0A8F5C]" />
        Help Center Home
      </RouterLink>
      <RouterLink
        to="/search"
        @click="mobileMenuOpen = false"
        class="flex items-center gap-2 rounded-lg px-3 py-2 font-medium text-[#10221B] hover:bg-[#ECF7F1] hover:text-[#0A8F5C] dark:text-[#EDF5F0] dark:hover:bg-[#121F1A]"
      >
        <BookOpen class="h-4 w-4 text-[#0A8F5C]" />
        Browse All Guides
      </RouterLink>
      <RouterLink
        to="/workflows"
        @click="mobileMenuOpen = false"
        class="flex items-center gap-2 rounded-lg px-3 py-2 font-medium text-[#10221B] hover:bg-[#ECF7F1] hover:text-[#0A8F5C] dark:text-[#EDF5F0] dark:hover:bg-[#121F1A]"
      >
        <Workflow class="h-4 w-4 text-[#0A8F5C]" />
        Workflows &amp; Diagrams
      </RouterLink>
      <!-- Gene - Dec 29, 2026: Mobile menu link to developer API Reference -->
      <RouterLink
        v-if="auth.hasMenu('api_catalog')"
        to="/studio/api-catalog"
        @click="mobileMenuOpen = false"
        class="flex items-center gap-2 rounded-lg px-3 py-2 font-medium text-[#10221B] hover:bg-[#ECF7F1] hover:text-[#0A8F5C] dark:text-[#EDF5F0] dark:hover:bg-[#121F1A]"
      >
        <Code2 class="h-4 w-4 text-[#0A8F5C]" />
        API Reference
      </RouterLink>
      <RouterLink
        v-if="auth.isAuthenticated"
        to="/studio"
        @click="mobileMenuOpen = false"
        class="flex items-center gap-2 rounded-lg px-3 py-2 font-semibold text-[#0A8F5C] hover:bg-[#ECF7F1] dark:text-[#52B667] dark:hover:bg-[#121F1A]"
      >
        <LayoutDashboard class="h-4 w-4" />
        Authoring Studio
      </RouterLink>
      <RouterLink
        v-else
        to="/login"
        @click="mobileMenuOpen = false"
        class="flex items-center gap-2 rounded-lg px-3 py-2 font-medium text-[#10221B] hover:bg-[#ECF7F1] hover:text-[#0A8F5C] dark:text-[#EDF5F0] dark:hover:bg-[#121F1A]"
      >
        <LogIn class="h-4 w-4 text-[#0A8F5C]" />
        Staff Login
      </RouterLink>
    </nav>
  </header>
</template>

<script setup>
// Gene - Dec 12, 2026: TopNav logic
// Gene - Dec 22, 2026: Remove unused Sparkles icon after removing Ask AI
// import { LayoutDashboard, LogIn, Moon, Search, Sun, Workflow } from 'lucide-vue-next'
// Gene - Dec, 25, 2026: add mobile menu toggle state and icons
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
// Gene - Dec 29, 2026: Import Code2 icon for developer API Reference top nav link
import { BookOpen, Code2, Home, LayoutDashboard, LogIn, Menu, Moon, Search, Sun, Workflow, X } from 'lucide-vue-next'
import { useAuthStore } from '@/stores/auth'
import { useSearchStore } from '@/stores/search'
import { useUiStore } from '@/stores/ui'

const route = useRoute()
const auth = useAuthStore()
const search = useSearchStore()
const ui = useUiStore()
const mobileMenuOpen = ref(false)

watch(() => route.fullPath, () => {
  mobileMenuOpen.value = false
})

function handleKeydown(e) {
  if (e.key === 'Escape') mobileMenuOpen.value = false
}

onMounted(() => window.addEventListener('keydown', handleKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', handleKeydown))
</script>
