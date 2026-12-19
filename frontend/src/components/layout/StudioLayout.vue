<!-- Gene - Dec 12, 2026: Staff Authoring Studio layout with emerald sidebar navigation and triage count badge -->
<!-- Gene - Dec, 16, 2026: Added Templates, Media Library, mobile drawer toggle, shared studio store, and release badge -->
<template>
  <div class="min-h-[calc(100vh-var(--myflo-banner-h,0px))] flex flex-col md:flex-row bg-[#F6FAF8] dark:bg-[#0B1411]">
    <!-- Mobile Studio Top Bar -->
    <div class="flex items-center justify-between border-b border-[#E2EDE7] bg-white px-4 py-2.5 md:hidden dark:border-[#1E332B] dark:bg-[#121F1A]">
      <RouterLink to="/" class="flex items-center gap-2">
        <img src="/myflo-logo.png" alt="myFLO" class="h-5 w-auto" />
        <span class="rounded bg-[#ECF7F1] px-1.5 py-0.5 text-[10px] font-bold uppercase text-[#0A8F5C] dark:bg-[#1A2D26] dark:text-[#52B667]">
          Studio
        </span>
      </RouterLink>
      <button
        type="button"
        @click="mobileOpen = !mobileOpen"
        class="myflo-btn-secondary !px-2.5 !py-1 !text-xs"
      >
        <Menu class="h-4 w-4" />
        Menu
      </button>
    </div>

    <aside
      :class="mobileOpen ? 'flex' : 'hidden md:flex'"
      class="w-full md:w-64 shrink-0 border-r border-[#E2EDE7] bg-white flex-col dark:border-[#1E332B] dark:bg-[#121F1A]"
    >
      <div class="h-1 w-full myflo-hero-gradient hidden md:block"></div>
      <div class="hidden md:flex items-center justify-between border-b border-[#E2EDE7] px-4 py-3.5 dark:border-[#1E332B]">
        <RouterLink to="/" class="flex items-center gap-2">
          <img src="/myflo-logo.png" alt="myFLO" class="h-6 w-auto" />
          <span class="rounded bg-[#ECF7F1] px-1.5 py-0.5 text-[10px] font-bold uppercase text-[#0A8F5C] dark:bg-[#1A2D26] dark:text-[#52B667]">
            Studio
          </span>
        </RouterLink>
      </div>

      <nav class="flex-1 space-y-1 p-3 text-sm">
        <RouterLink
          v-for="item in navItems"
          :key="item.to"
          :to="item.to"
          @click="mobileOpen = false"
          exact-active-class="bg-[#ECF7F1] text-[#0A8F5C] font-semibold dark:bg-[#1A2D26] dark:text-[#52B667]"
          class="flex items-center justify-between rounded-xl px-3 py-2.5 text-[#4B6359] transition hover:bg-[#F6FAF8] hover:text-[#10221B] dark:text-[#98B3A7] dark:hover:bg-[#172821]"
        >
          <span class="flex items-center gap-2.5">
            <component :is="item.icon" class="h-4 w-4" />
            <span>{{ item.label }}</span>
          </span>
          <span
            v-if="item.badge !== undefined && item.badge > 0"
            class="rounded-full bg-[#0A8F5C] px-2 py-0.5 text-[11px] font-bold text-white"
          >
            {{ item.badge }}
          </span>
        </RouterLink>

        <div v-if="auth.hasPermission('articles.create_edit')" class="pt-4 mt-4 border-t border-[#E2EDE7] dark:border-[#1E332B]">
          <RouterLink
            to="/studio/editor"
            @click="mobileOpen = false"
            class="myflo-btn-primary w-full"
          >
            <PlusCircle class="h-4 w-4" />
            New Article
          </RouterLink>
        </div>
      </nav>

      <div class="border-t border-[#E2EDE7] p-3 space-y-2 text-xs dark:border-[#1E332B]">
        <div class="flex items-center justify-between px-2">
          <div class="truncate">
            <div class="font-semibold text-[#10221B] dark:text-[#EDF5F0] truncate">{{ auth.user?.full_name }}</div>
            <div class="text-[11px] uppercase text-[#0A8F5C] font-bold">{{ auth.accessLevelName }}</div>
          </div>
          <button
            type="button"
            @click="ui.toggleDark()"
            class="rounded-lg p-1.5 text-[#4B6359] hover:bg-[#ECF7F1] dark:text-[#98B3A7]"
          >
            <Sun v-if="ui.dark" class="h-4 w-4" />
            <Moon v-else class="h-4 w-4" />
          </button>
        </div>
        <div class="flex gap-2">
          <RouterLink to="/" class="myflo-btn-secondary flex-1 !py-1.5 !text-xs">
            <ExternalLink class="h-3.5 w-3.5" />
            Public Site
          </RouterLink>
          <button type="button" @click="handleLogout" class="myflo-btn-secondary !px-2.5 !py-1.5 !text-xs text-red-600">
            <LogOut class="h-3.5 w-3.5" />
          </button>
        </div>
        <div v-if="runtime.releaseBadgeText" class="px-2 pt-1 font-mono text-[10px] text-[#4B6359] dark:text-[#98B3A7]">
          {{ runtime.releaseBadgeText }}
        </div>
      </div>
    </aside>

    <div class="flex-1 min-w-0 p-4 sm:p-6 lg:p-8">
      <RouterView @refresh-counts="loadTriageCount" />
    </div>
  </div>
</template>

<script setup>
// Gene - Dec 12, 2026: Studio navigation items and triage badge loading
// Gene - Dec, 16, 2026: Share studioStore analytics and include Templates & Media Library routes
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import {
  BarChart3,
  // Gene - Dec 19, 2026: Icon for Database Map menu item
  Database,
  ExternalLink,
  FileText,
  FolderTree,
  Images,
  Inbox,
  LayoutTemplate,
  LogOut,
  Mail,
  Menu,
  Moon,
  PlusCircle,
  ScrollText,
  Settings,
  ShieldCheck,
  Sun,
  UploadCloud,
  // Gene - Dec, 17, 2026: Icon for dedicated Studio Workflows menu item
  Workflow
} from 'lucide-vue-next'
import { useAuthStore } from '@/stores/auth'
import { useRuntimeStore } from '@/stores/runtime'
import { useStudioStore } from '@/stores/studio'
import { useUiStore } from '@/stores/ui'

const auth = useAuthStore()
const runtime = useRuntimeStore()
const studio = useStudioStore()
const ui = useUiStore()
const router = useRouter()
const mobileOpen = ref(false)

// Gene - Dec, 16, 2026: Filter sidebar navigation by the signed-in user's access level menus
const navItems = computed(() => {
  // const base = [ ... ]
  // if (auth.isAdmin) { base.push(...) }
  const all = [
    { to: '/studio', label: 'Dashboard', icon: BarChart3, menuKey: 'dashboard' },
    { to: '/studio/import', label: 'Upload & Scan', icon: UploadCloud, menuKey: 'import' },
    { to: '/studio/triage', label: 'Import Triage', icon: Inbox, badge: studio.triageCount, menuKey: 'triage' },
    { to: '/studio/articles', label: 'All Articles', icon: FileText, menuKey: 'articles' },
    // Gene - Dec, 17, 2026: Dedicated Studio Workflows navigation menu item
    { to: '/studio/workflows', label: 'Workflows', icon: Workflow, menuKey: 'workflows' },
    // Gene - Dec 19, 2026: Studio Database Map navigation menu item
    { to: '/studio/schema-map', label: 'Database Map', icon: Database, menuKey: 'schema_map' },
    { to: '/studio/templates', label: 'Templates', icon: LayoutTemplate, menuKey: 'templates' },
    { to: '/studio/media', label: 'Media Library', icon: Images, menuKey: 'media' },
    { to: '/studio/categories', label: 'Categories', icon: FolderTree, menuKey: 'categories' },
    { to: '/studio/access', label: 'Access & Permissions', icon: ShieldCheck, menuKey: 'access_levels' },
    // Gene - Dec 17, 2026: Add Email Templates and Audit & Email Logs navigation items
    { to: '/studio/email-templates', label: 'Email Templates', icon: Mail, menuKey: 'email_templates' },
    { to: '/studio/audit-logs', label: 'Audit & Email Logs', icon: ScrollText, menuKey: 'audit_logs' },
    { to: '/studio/settings', label: 'Settings & Backup', icon: Settings, menuKey: 'settings' }
  ]
  return all.filter((item) => auth.hasMenu(item.menuKey))
})

async function loadTriageCount() {
  await studio.loadAnalytics(true)
}

async function handleLogout() {
  await auth.logout()
  router.push('/')
}

onMounted(() => {
  studio.loadAnalytics()
})
</script>
