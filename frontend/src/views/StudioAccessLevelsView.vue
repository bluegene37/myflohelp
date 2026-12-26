<!-- Gene - Dec, 16, 2026: Split-pane Super Admin manager for Access Levels, Studio menus, and granular permissions -->
<template>
  <div class="space-y-6">
    <!-- Header -->
    <div class="flex flex-wrap items-center justify-between gap-4">
      <div>
        <h1 class="text-2xl font-extrabold text-[#10221B] dark:text-[#EDF5F0]">Access Levels &amp; Menu Permissions</h1>
        <p class="text-xs text-[#4B6359] dark:text-[#98B3A7]">
          Pick an access level on the left, then toggle visible menus, document audiences, and permissions on the right.
        </p>
      </div>
      <div class="flex items-center gap-2">
        <RouterLink v-if="auth.hasMenu('settings')" to="/studio/settings" class="myflo-btn-secondary">
          Staff Accounts
        </RouterLink>
        <button type="button" @click="openCreateModal" class="myflo-btn-primary">
          <Plus class="h-4 w-4" />
          New Access Level
        </button>
      </div>
    </div>

    <div v-if="loading" class="py-12 text-center text-xs text-[#4B6359]">Loading access levels...</div>

    <!-- Split Pane: Left (Access Levels) | Right (Menu, Audience & Permission Toggles) -->
    <div v-else class="grid gap-6 lg:grid-cols-12 items-start">
      <!-- Left Pane: Access Levels -->
      <div class="lg:col-span-4 space-y-3">
        <div class="flex items-center justify-between px-1">
          <span class="text-xs font-bold uppercase tracking-wider text-[#4B6359] dark:text-[#98B3A7]">
            Access Areas ({{ levels.length }})
          </span>
        </div>

        <button
          v-for="lvl in levels"
          :key="lvl.id"
          type="button"
          @click="selectLevel(lvl.id)"
          :class="
            selectedId === lvl.id
              ? 'border-[#0A8F5C] bg-[#ECF7F1]/70 ring-1 ring-[#0A8F5C] dark:border-[#52B667] dark:bg-[#173026]/80 dark:ring-[#52B667]'
              : 'border-[#E2EDE7] bg-white hover:border-[#0A8F5C]/50 dark:border-[#1E332B] dark:bg-[#121F1A]'
          "
          class="w-full rounded-2xl border p-4 text-left transition shadow-sm"
        >
          <div class="flex items-start justify-between gap-2">
            <div class="flex items-center gap-2 min-w-0">
              <span
                class="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl"
                :class="
                  lvl.is_super_admin
                    ? 'bg-[#0A8F5C] text-white'
                    : 'bg-[#F6FAF8] text-[#0A8F5C] dark:bg-[#0B1411] dark:text-[#52B667]'
                "
              >
                <ShieldCheck v-if="lvl.is_super_admin" class="h-4 w-4" />
                <Shield v-else class="h-4 w-4" />
              </span>
              <div class="min-w-0">
                <div class="truncate text-sm font-bold text-[#10221B] dark:text-[#EDF5F0]">
                  {{ lvl.name }}
                </div>
                <div class="text-[10px] font-mono text-[#4B6359] dark:text-[#98B3A7]">
                  base: {{ lvl.base_role }} &bull; {{ lvl.user_count }} user{{ lvl.user_count === 1 ? '' : 's' }}
                </div>
              </div>
            </div>
            <span
              class="shrink-0 rounded-full px-2 py-0.5 text-[10px] font-bold uppercase"
              :class="
                lvl.is_super_admin
                  ? 'bg-[#0A8F5C] text-white'
                  : lvl.is_system
                    ? 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300'
                    : 'bg-sky-100 text-sky-800 dark:bg-sky-950 dark:text-sky-300'
              "
            >
              {{ lvl.is_super_admin ? 'Super Admin' : lvl.is_system ? 'Built-in' : 'Custom' }}
            </span>
          </div>
          <p class="mt-2 line-clamp-2 text-xs text-[#4B6359] dark:text-[#98B3A7]">
            {{ lvl.description }}
          </p>
          <div class="mt-3 flex flex-wrap items-center gap-2 text-[10px] font-semibold text-[#4B6359] dark:text-[#98B3A7]">
            <span class="rounded bg-white/80 px-2 py-0.5 border border-[#E2EDE7] dark:bg-[#0B1411] dark:border-[#1E332B]">
              {{ countEnabled(lvl.menus) }}/{{ catalog.menus.length }} menus
            </span>
            <span class="rounded bg-white/80 px-2 py-0.5 border border-[#E2EDE7] dark:bg-[#0B1411] dark:border-[#1E332B]">
              {{ countEnabled(lvl.permissions) }}/{{ catalog.permissions.length }} permissions
            </span>
          </div>
        </button>
      </div>

      <!-- Right Pane: Active Level Menus & Permissions -->
      <div v-if="draft" class="lg:col-span-8 space-y-5">
        <!-- Level Metadata & Actions -->
        <div class="rounded-2xl border border-[#E2EDE7] bg-white p-5 space-y-4 dark:border-[#1E332B] dark:bg-[#121F1A]">
          <div class="flex flex-wrap items-start justify-between gap-3">
            <div class="flex-1 min-w-[240px] space-y-2">
              <div class="flex flex-wrap items-center gap-2">
                <input
                  v-model="draft.name"
                  :disabled="draft.is_super_admin"
                  type="text"
                  aria-label="Access level name"
                  class="text-lg font-extrabold bg-transparent border-b border-transparent focus:border-[#0A8F5C] focus:outline-none text-[#10221B] dark:text-[#EDF5F0] disabled:opacity-90"
                />
                <span
                  v-if="hasUnsavedChanges"
                  class="rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-bold uppercase text-amber-800 dark:bg-amber-950 dark:text-amber-300"
                >
                  Unsaved changes
                </span>
              </div>
              <input
                v-model="draft.description"
                :disabled="draft.is_super_admin"
                type="text"
                placeholder="Describe who uses this access level..."
                class="w-full rounded-lg border border-[#E2EDE7] bg-[#F6FAF8] px-3 py-1.5 text-xs text-[#4B6359] focus:border-[#0A8F5C] focus:outline-none disabled:opacity-75 dark:border-[#1E332B] dark:bg-[#0B1411] dark:text-[#98B3A7]"
              />
            </div>

            <div class="flex flex-wrap items-center gap-2">
              <!-- Gene - Dec 22, 2026: Open per-record audit history drawer for selected access level -->
              <!-- Gene - Dec, 22, 2026: Swap utility buttons for icon buttons with tooltips -->
              <!--
              <button
                v-if="selectedSaved"
                type="button"
                @click="showHistory = true"
                class="myflo-btn-secondary !px-2.5 !py-1.5 !text-xs"
              >
                <History class="h-3.5 w-3.5" />
                History
              </button>
              -->
              <ActionIconButton
                v-if="selectedSaved"
                size="md"
                variant="neutral"
                tooltip="View audit history"
                @click="showHistory = true"
              >
                <History class="h-4 w-4" :stroke-width="1.85" />
              </ActionIconButton>
              <template v-if="!draft.is_super_admin">
              <!--
              <button type="button" @click="applyPreset('allow_all')" class="myflo-btn-secondary !px-2.5 !py-1.5 !text-xs">
                Allow Standard
              </button>
              <button
                type="button"
                @click="resetDraft"
                :disabled="!hasUnsavedChanges"
                class="myflo-btn-secondary !px-2.5 !py-1.5 !text-xs disabled:opacity-40"
              >
                Reset
              </button>
              <button
                v-if="!draft.is_system"
                type="button"
                @click="removeLevel"
                :disabled="draft.user_count > 0"
                :title="draft.user_count > 0 ? 'Reassign users before deleting' : 'Delete custom access level'"
                class="rounded-lg border border-red-200 px-2.5 py-1.5 text-xs font-semibold text-red-700 hover:bg-red-50 disabled:opacity-40 dark:border-red-900 dark:text-red-300 dark:hover:bg-red-950/40"
              >
                Delete
              </button>
              -->
              <button type="button" @click="applyPreset('allow_all')" class="myflo-btn-secondary !px-2.5 !py-1.5 !text-xs">
                <ShieldCheck class="h-3.5 w-3.5 text-[#0A8F5C]" />
                Allow Standard
              </button>
              <ActionIconButton
                size="md"
                variant="warning"
                :disabled="!hasUnsavedChanges"
                tooltip="Discard unsaved changes"
                @click="resetDraft"
              >
                <RotateCcw class="h-4 w-4" :stroke-width="1.85" />
              </ActionIconButton>
              <ActionIconButton
                v-if="!draft.is_system"
                size="md"
                variant="danger"
                :disabled="draft.user_count > 0"
                :tooltip="draft.user_count > 0 ? 'Reassign users before deleting' : 'Delete custom access level'"
                @click="removeLevel"
              >
                <Trash2 class="h-4 w-4" :stroke-width="1.85" />
              </ActionIconButton>
              <button
                type="button"
                @click="saveLevel"
                :disabled="saving || !hasUnsavedChanges"
                class="myflo-btn-primary !px-3.5 !py-1.5 !text-xs"
              >
                <Save class="h-3.5 w-3.5" />
                {{ saving ? 'Saving...' : 'Save Changes' }}
              </button>
              </template>
            </div>
          </div>

          <div
            v-if="draft.is_super_admin"
            class="flex items-center gap-2 rounded-xl border border-[#A9DFC3] bg-[#ECF7F1] px-3.5 py-2.5 text-xs text-[#055C3A] dark:border-[#1E332B] dark:bg-[#173026] dark:text-[#72CA9B]"
          >
            <Lock class="h-4 w-4 shrink-0" />
            <span>
              <strong>Super Admin is locked:</strong> This level keeps full access across every menu and permission, including user deletion and access configuration.
            </span>
          </div>
        </div>

        <!-- Studio Sidebar Menus -->
        <div class="rounded-2xl border border-[#E2EDE7] bg-white p-5 space-y-3 dark:border-[#1E332B] dark:bg-[#121F1A]">
          <div class="flex items-center justify-between">
            <div>
              <h2 class="text-sm font-bold text-[#10221B] dark:text-[#EDF5F0]">Studio Sidebar Menus</h2>
              <p class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
                Choose which Studio navigation pages appear in the sidebar for {{ draft.name }}.
              </p>
            </div>
            <span class="rounded-full bg-[#F6FAF8] px-2.5 py-1 text-[11px] font-bold text-[#0A8F5C] dark:bg-[#0B1411] dark:text-[#52B667]">
              {{ countEnabled(draft.menus) }} / {{ catalog.menus.length }} visible
            </span>
          </div>

          <div class="grid gap-2.5 sm:grid-cols-2">
            <div
              v-for="m in catalog.menus"
              :key="m.key"
              class="flex items-center justify-between gap-3 rounded-xl border p-3 transition"
              :class="
                draft.menus[m.key]
                  ? 'border-[#A9DFC3] bg-[#F6FAF8]/80 dark:border-[#1E332B] dark:bg-[#172821]/60'
                  : 'border-[#E2EDE7] bg-white dark:border-[#1E332B] dark:bg-[#0F1B17]'
              "
            >
              <div class="flex items-start gap-2.5 min-w-0">
                <component
                  :is="menuIcon(m.key)"
                  class="h-4 w-4 mt-0.5 shrink-0"
                  :class="draft.menus[m.key] ? 'text-[#0A8F5C] dark:text-[#52B667]' : 'text-[#4B6359] dark:text-[#98B3A7]'"
                />
                <div class="min-w-0">
                  <div class="flex flex-wrap items-center gap-1.5">
                    <span class="text-xs font-bold text-[#10221B] dark:text-[#EDF5F0]">{{ m.label }}</span>
                    <span
                      v-if="m.super_admin_only"
                      class="inline-flex items-center gap-0.5 rounded bg-amber-100 px-1.5 py-0.5 text-[9px] font-bold uppercase text-amber-800 dark:bg-amber-950/70 dark:text-amber-300"
                    >
                      <Lock class="h-2.5 w-2.5" />
                      Super Admin Only
                    </span>
                  </div>
                  <p class="mt-0.5 text-[11px] text-[#4B6359] dark:text-[#98B3A7]">{{ m.description }}</p>
                </div>
              </div>

              <button
                type="button"
                role="switch"
                :aria-checked="Boolean(draft.menus[m.key])"
                :aria-label="`Toggle menu ${m.label}`"
                :disabled="draft.is_super_admin || m.super_admin_only"
                @click="toggleMenu(m.key)"
                :class="
                  draft.menus[m.key]
                    ? 'bg-[#0A8F5C]'
                    : 'bg-slate-300 dark:bg-slate-700'
                "
                class="relative inline-flex h-6 w-11 shrink-0 cursor-pointer items-center rounded-full transition disabled:cursor-not-allowed disabled:opacity-50"
              >
                <span
                  :class="draft.menus[m.key] ? 'translate-x-5' : 'translate-x-1'"
                  class="inline-block h-4 w-4 transform rounded-full bg-white shadow transition"
                ></span>
              </button>
            </div>
          </div>
        </div>

        <!-- Document Audiences -->
        <div class="rounded-2xl border border-[#E2EDE7] bg-white p-5 space-y-3 dark:border-[#1E332B] dark:bg-[#121F1A]">
          <div>
            <h2 class="text-sm font-bold text-[#10221B] dark:text-[#EDF5F0]">Document Audience Visibility</h2>
            <p class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
              Control which help guide audiences users in this level can view, search, and edit.
            </p>
          </div>
          <div class="grid gap-3 sm:grid-cols-3">
            <div
              v-for="aud in catalog.audiences"
              :key="aud.key"
              class="flex items-start justify-between gap-2 rounded-xl border p-3"
              :class="
                draft.audiences.includes(aud.key)
                  ? 'border-[#A9DFC3] bg-[#ECF7F1]/60 dark:border-[#1E332B] dark:bg-[#173026]/60'
                  : 'border-[#E2EDE7] bg-white dark:border-[#1E332B] dark:bg-[#0F1B17]'
              "
            >
              <div>
                <div class="flex items-center gap-1.5 text-xs font-bold text-[#10221B] dark:text-[#EDF5F0]">
                  <span>{{ aud.label }}</span>
                  <Lock v-if="aud.locked" class="h-3 w-3 text-[#0A8F5C]" />
                </div>
                <p class="mt-0.5 text-[11px] text-[#4B6359] dark:text-[#98B3A7]">{{ aud.description }}</p>
              </div>
              <button
                type="button"
                role="switch"
                :aria-checked="draft.audiences.includes(aud.key)"
                :aria-label="`Toggle audience ${aud.label}`"
                :disabled="draft.is_super_admin || aud.locked"
                @click="toggleAudience(aud.key)"
                :class="draft.audiences.includes(aud.key) ? 'bg-[#0A8F5C]' : 'bg-slate-300 dark:bg-slate-700'"
                class="relative inline-flex h-6 w-11 shrink-0 cursor-pointer items-center rounded-full transition disabled:cursor-not-allowed disabled:opacity-60"
              >
                <span
                  :class="draft.audiences.includes(aud.key) ? 'translate-x-5' : 'translate-x-1'"
                  class="inline-block h-4 w-4 transform rounded-full bg-white shadow transition"
                ></span>
              </button>
            </div>
          </div>
        </div>

        <!-- Grouped Granular Permissions -->
        <div
          v-for="group in permissionGroups"
          :key="group.name"
          class="rounded-2xl border border-[#E2EDE7] bg-white p-5 space-y-3 dark:border-[#1E332B] dark:bg-[#121F1A]"
        >
          <div class="flex items-center justify-between">
            <h2 class="text-sm font-bold text-[#10221B] dark:text-[#EDF5F0]">{{ group.name }}</h2>
            <span class="text-[11px] font-semibold text-[#4B6359] dark:text-[#98B3A7]">
              {{ group.items.filter((p) => draft.permissions[p.key]).length }} / {{ group.items.length }} enabled
            </span>
          </div>

          <div class="divide-y divide-[#E2EDE7] dark:divide-[#1E332B]">
            <div
              v-for="p in group.items"
              :key="p.key"
              class="flex items-center justify-between gap-4 py-3 first:pt-1 last:pb-0"
            >
              <div class="min-w-0">
                <div class="flex flex-wrap items-center gap-2">
                  <span class="text-xs font-bold text-[#10221B] dark:text-[#EDF5F0]">{{ p.label }}</span>
                  <span
                    v-if="p.super_admin_only"
                    class="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-bold uppercase text-amber-800 dark:bg-amber-950/70 dark:text-amber-300"
                  >
                    <Lock class="h-2.5 w-2.5" />
                    Super Admin Only
                  </span>
                </div>
                <p class="mt-0.5 text-[11px] text-[#4B6359] dark:text-[#98B3A7]">{{ p.description }}</p>
              </div>

              <button
                type="button"
                role="switch"
                :aria-checked="Boolean(draft.permissions[p.key])"
                :aria-label="`Toggle permission ${p.label}`"
                :disabled="draft.is_super_admin || p.super_admin_only"
                @click="togglePermission(p.key)"
                :class="draft.permissions[p.key] ? 'bg-[#0A8F5C]' : 'bg-slate-300 dark:bg-slate-700'"
                class="relative inline-flex h-6 w-11 shrink-0 cursor-pointer items-center rounded-full transition disabled:cursor-not-allowed disabled:opacity-50"
              >
                <span
                  :class="draft.permissions[p.key] ? 'translate-x-5' : 'translate-x-1'"
                  class="inline-block h-4 w-4 transform rounded-full bg-white shadow transition"
                ></span>
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- Create Access Level Modal -->
    <Teleport to="body">
      <div
        v-if="showCreate"
        class="fixed inset-0 z-[75] flex items-center justify-center bg-black/55 p-4 backdrop-blur-sm"
        @click.self="showCreate = false"
      >
        <form
          role="dialog"
          aria-modal="true"
          aria-label="New Custom Access Level"
          @submit.prevent="createLevel"
          class="w-full max-w-md rounded-2xl border border-[#DCEAE2] bg-white p-5 shadow-2xl space-y-4 text-xs dark:border-[#1E332B] dark:bg-[#121F1A]"
        >
          <div class="flex items-center justify-between">
            <h3 class="text-base font-bold text-[#10221B] dark:text-[#EDF5F0]">New Custom Access Level</h3>
            <!-- Gene - Dec, 22, 2026: Use close icon with tooltip on modal header -->
            <!-- <button type="button" @click="showCreate = false" class="text-[#4B6359] hover:text-[#10221B]">Close</button> -->
            <ActionIconButton variant="ghost" tooltip="Close" @click="showCreate = false">
              <X class="h-4 w-4" :stroke-width="2" />
            </ActionIconButton>
          </div>
          <div>
            <label class="block font-semibold mb-1">Level Name</label>
            <input
              v-model="createForm.name"
              required
              type="text"
              placeholder="e.g. QA Support Lead"
              class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]"
            />
          </div>
          <div>
            <label class="block font-semibold mb-1">Description</label>
            <input
              v-model="createForm.description"
              type="text"
              placeholder="Who gets this level and what it covers"
              class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]"
            />
          </div>
          <div class="grid grid-cols-2 gap-3">
            <div>
              <label class="block font-semibold mb-1">Base Role Tier</label>
              <select
                v-model="createForm.base_role"
                class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]"
              >
                <option value="support">Support</option>
                <option value="developer">Developer</option>
                <option value="editor">Editor</option>
                <option value="admin">Admin</option>
              </select>
            </div>
            <div>
              <label class="block font-semibold mb-1">Copy Settings From</label>
              <select
                v-model="createForm.copy_from_slug"
                class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]"
              >
                <option v-for="lvl in levels" :key="lvl.slug" :value="lvl.slug">{{ lvl.name }}</option>
              </select>
            </div>
          </div>
          <div class="flex justify-end gap-2 pt-2">
            <button type="button" @click="showCreate = false" class="myflo-btn-secondary">Cancel</button>
            <button type="submit" :disabled="creating" class="myflo-btn-primary">
              {{ creating ? 'Creating...' : 'Create Level' }}
            </button>
          </div>
        </form>
      </div>
    </Teleport>

    <!-- Gene - Dec 22, 2026: Per-record audit history drawer for access levels -->
    <RecordHistoryDrawer
      :open="showHistory && Boolean(selectedSaved)"
      entity-type="access_level"
      :entity-id="selectedSaved?.id || ''"
      :title="selectedSaved?.name || ''"
      :subtitle="selectedSaved?.slug || ''"
      @close="showHistory = false"
    />
  </div>
</template>

<script setup>
// Gene - Dec, 16, 2026: Split-pane access level editor controller
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import {
  BarChart3,
  BookMarked,
  Database,
  FileText,
  FolderTree,
  History,
  Images,
  Inbox,
  LayoutTemplate,
  Lock,
  Mail,
  Plus,
  // Gene - Dec, 22, 2026: Add icons for reset, delete, and modal close actions
  RotateCcw,
  Save,
  ScrollText,
  Settings,
  Shield,
  ShieldCheck,
  Trash2,
  UploadCloud,
  Workflow,
  X
} from 'lucide-vue-next'
import { apiRequest } from '@/services/api'
import ActionIconButton from '@/components/shared/ActionIconButton.vue'
// Gene - Dec 22, 2026: Reusable per-record audit history drawer
import RecordHistoryDrawer from '@/components/shared/RecordHistoryDrawer.vue'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'

const auth = useAuthStore()
const ui = useUiStore()

const loading = ref(true)
const saving = ref(false)
const creating = ref(false)
const showCreate = ref(false)
// Gene - Dec 22, 2026: Toggle per-record audit history drawer
const showHistory = ref(false)

const catalog = reactive({ menus: [], permissions: [], audiences: [] })
const levels = ref([])
const selectedId = ref(null)
const draft = ref(null)

const createForm = reactive({
  name: '',
  description: '',
  base_role: 'support',
  copy_from_slug: 'support'
})

const selectedSaved = computed(() => levels.value.find((l) => l.id === selectedId.value) || null)

const hasUnsavedChanges = computed(() => {
  if (!draft.value || !selectedSaved.value) return false
  return JSON.stringify({
    name: draft.value.name,
    description: draft.value.description,
    base_role: draft.value.base_role,
    menus: draft.value.menus,
    permissions: draft.value.permissions,
    audiences: draft.value.audiences
  }) !== JSON.stringify({
    name: selectedSaved.value.name,
    description: selectedSaved.value.description,
    base_role: selectedSaved.value.base_role,
    menus: selectedSaved.value.menus,
    permissions: selectedSaved.value.permissions,
    audiences: selectedSaved.value.audiences
  })
})

const permissionGroups = computed(() => {
  const groups = []
  const byName = new Map()
  for (const p of catalog.permissions) {
    if (!byName.has(p.group)) {
      const bucket = { name: p.group, items: [] }
      byName.set(p.group, bucket)
      groups.push(bucket)
    }
    byName.get(p.group).items.push(p)
  }
  return groups
})

function menuIcon(key) {
  return {
    dashboard: BarChart3,
    import: UploadCloud,
    triage: Inbox,
    articles: FileText,
    workflows: Workflow,
    schema_map: Database,
    dev_playbook: BookMarked,
    templates: LayoutTemplate,
    media: Images,
    categories: FolderTree,
    access_levels: ShieldCheck,
    // Gene - Dec 17, 2026: Icons for Email Templates and Audit & Email Logs menus
    email_templates: Mail,
    audit_logs: ScrollText,
    release_notes: History,
    settings: Settings
  }[key] || Shield
}

function countEnabled(mapObj) {
  if (!mapObj) return 0
  return Object.values(mapObj).filter(Boolean).length
}

function cloneLevel(lvl) {
  return JSON.parse(JSON.stringify(lvl))
}

function selectLevel(id) {
  selectedId.value = id
  const found = levels.value.find((l) => l.id === id)
  draft.value = found ? cloneLevel(found) : null
}

function resetDraft() {
  if (selectedSaved.value) {
    draft.value = cloneLevel(selectedSaved.value)
  }
}

function toggleMenu(key) {
  if (!draft.value || draft.value.is_super_admin) return
  draft.value.menus[key] = !draft.value.menus[key]
}

function togglePermission(key) {
  if (!draft.value || draft.value.is_super_admin) return
  draft.value.permissions[key] = !draft.value.permissions[key]
}

function toggleAudience(key) {
  if (!draft.value || draft.value.is_super_admin || key === 'public') return
  const set = new Set(draft.value.audiences || ['public'])
  if (set.has(key)) set.delete(key)
  else set.add(key)
  set.add('public')
  draft.value.audiences = catalog.audiences.map((a) => a.key).filter((k) => set.has(k))
}

function applyPreset(kind) {
  if (!draft.value || draft.value.is_super_admin) return
  if (kind === 'allow_all') {
    for (const m of catalog.menus) {
      if (!m.super_admin_only) draft.value.menus[m.key] = true
    }
    for (const p of catalog.permissions) {
      if (!p.super_admin_only) draft.value.permissions[p.key] = true
    }
  }
}

async function loadLevels(preferId = null) {
  loading.value = true
  try {
    const res = await apiRequest('/api/v1/access-levels')
    catalog.menus = res.catalog?.menus || []
    catalog.permissions = res.catalog?.permissions || []
    catalog.audiences = res.catalog?.audiences || []
    levels.value = res.items || []
    const targetId = preferId ?? selectedId.value ?? levels.value[0]?.id ?? null
    if (targetId && levels.value.some((l) => l.id === targetId)) {
      selectLevel(targetId)
    } else if (levels.value[0]) {
      selectLevel(levels.value[0].id)
    }
  } catch (err) {
    ui.notify(err.message || 'Failed to load access levels', 'error')
  } finally {
    loading.value = false
  }
}

async function saveLevel() {
  if (!draft.value || draft.value.is_super_admin) return
  saving.value = true
  try {
    const updated = await apiRequest(`/api/v1/access-levels/${draft.value.id}`, {
      method: 'PATCH',
      body: {
        name: draft.value.name,
        description: draft.value.description,
        base_role: draft.value.base_role,
        menus: draft.value.menus,
        permissions: draft.value.permissions,
        audiences: draft.value.audiences
      }
    })
    ui.notify(`Saved "${updated.name}" access level`)
    await loadLevels(updated.id)
    await auth.fetchMe(true)
  } catch (err) {
    ui.notify(err.message || 'Failed to save access level', 'error')
  } finally {
    saving.value = false
  }
}

function openCreateModal() {
  createForm.name = ''
  createForm.description = ''
  createForm.base_role = 'support'
  createForm.copy_from_slug = selectedSaved.value?.is_super_admin ? 'admin' : (selectedSaved.value?.slug || 'support')
  showCreate.value = true
}

async function createLevel() {
  creating.value = true
  try {
    const src = levels.value.find((l) => l.slug === createForm.copy_from_slug)
    const menus = {}
    const permissions = {}
    for (const m of catalog.menus) {
      menus[m.key] = m.super_admin_only ? false : Boolean(src?.menus?.[m.key])
    }
    for (const p of catalog.permissions) {
      permissions[p.key] = p.super_admin_only ? false : Boolean(src?.permissions?.[p.key])
    }
    const created = await apiRequest('/api/v1/access-levels', {
      method: 'POST',
      body: {
        name: createForm.name,
        description: createForm.description,
        base_role: createForm.base_role,
        menus,
        permissions,
        audiences: src?.audiences || ['public', 'internal']
      }
    })
    showCreate.value = false
    ui.notify(`Created access level "${created.name}"`)
    await loadLevels(created.id)
  } catch (err) {
    ui.notify(err.message || 'Failed to create access level', 'error')
  } finally {
    creating.value = false
  }
}

async function removeLevel() {
  if (!draft.value || draft.value.is_system) return
  const ok = await ui.confirm({
    title: 'Delete Access Level?',
    message: `Delete custom access level "${draft.value.name}"?`,
    confirmLabel: 'Delete Level',
    tone: 'danger'
  })
  if (!ok) return
  try {
    await apiRequest(`/api/v1/access-levels/${draft.value.id}`, { method: 'DELETE' })
    ui.notify(`Deleted "${draft.value.name}"`)
    selectedId.value = null
    await loadLevels()
  } catch (err) {
    ui.notify(err.message || 'Failed to delete access level', 'error')
  }
}

function handleEscape(e) {
  if (e.key === 'Escape' && showCreate.value) {
    showCreate.value = false
  }
}

onMounted(() => {
  loadLevels()
  window.addEventListener('keydown', handleEscape)
})
onBeforeUnmount(() => window.removeEventListener('keydown', handleEscape))
</script>
