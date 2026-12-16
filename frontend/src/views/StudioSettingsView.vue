<!-- Gene - Dec 12, 2026: Admin settings, Gemini AI configuration, RBAC staff users, and portable backup download -->
<!-- Gene - Dec, 16, 2026: Assign customizable access levels to users and restrict user deletion strictly to Super Admin -->
<template>
  <div class="space-y-6">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <div>
        <h1 class="text-2xl font-extrabold text-[#10221B] dark:text-[#EDF5F0]">Settings, Users &amp; Portable Backup</h1>
        <p class="text-xs text-[#4B6359]">Configure optional Google Gemini AI, manage staff accounts &amp; access levels, or download a complete SQLite + media backup.</p>
      </div>
      <RouterLink v-if="auth.isSuperAdmin" to="/studio/access" class="myflo-btn-secondary !text-xs">
        Manage Access Levels &amp; Menus &rarr;
      </RouterLink>
    </div>

    <div
      v-if="runtime.ephemeralStorage"
      class="rounded-2xl border border-amber-300 bg-amber-50 p-4 text-xs text-amber-900 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-200"
    >
      <strong>Vercel Ephemeral Staging Storage:</strong> Changes made in this preview instance are stored in serverless <code class="font-mono">/tmp</code> and persist only for the active warm container. They reset on cold starts or redeploys — use <strong>Download Full Backup (.zip)</strong> below to export test data.
    </div>

    <div class="grid gap-6 lg:grid-cols-2 items-start">
      <!-- Site & Gemini AI Settings -->
      <form
        v-if="canManageSettings"
        @submit.prevent="saveSettings"
        class="rounded-2xl border border-[#E2EDE7] bg-white p-6 space-y-4 text-xs dark:border-[#1E332B] dark:bg-[#121F1A]"
      >
        <h2 class="text-base font-bold">General &amp; Google Gemini AI Settings</h2>

        <div>
          <label class="block font-semibold mb-1">Help Center Name</label>
          <input v-model="settings.site_name" type="text" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]" />
        </div>
        <div class="grid grid-cols-2 gap-3">
          <div>
            <label class="block font-semibold mb-1">Support Email</label>
            <input v-model="settings.support_email" type="email" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]" />
          </div>
          <div>
            <label class="block font-semibold mb-1">Support Phone</label>
            <input v-model="settings.support_phone" type="text" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]" />
          </div>
        </div>
        <div class="border-t border-[#E2EDE7] pt-3 space-y-3 dark:border-[#1E332B]">
          <div class="flex items-center justify-between">
            <span class="font-bold">Gemini AI Integration</span>
            <span class="rounded-full px-2 py-0.5 font-semibold" :class="settings.gemini_configured ? 'bg-[#ECF7F1] text-[#0A8F5C]' : 'bg-slate-100 text-slate-600'">
              {{ settings.gemini_configured ? `Active (${settings.gemini_key_masked})` : 'Not Configured' }}
            </span>
          </div>
          <div>
            <label class="block font-semibold mb-1">New Gemini API Key (leave blank to keep current)</label>
            <input v-model="newGeminiKey" type="password" placeholder="AIza..." class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 font-mono dark:border-[#1E332B] dark:bg-[#0B1411]" />
          </div>
          <div>
            <label class="block font-semibold mb-1">Gemini Model</label>
            <input v-model="settings.gemini_model" type="text" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 font-mono dark:border-[#1E332B] dark:bg-[#0B1411]" />
          </div>
        </div>
        <button type="submit" class="myflo-btn-primary">Save Settings</button>
      </form>

      <!-- One-Click Portable Backup & Users -->
      <div class="space-y-6" :class="{ 'lg:col-span-2': !canManageSettings }">
        <div
          v-if="canDownloadBackup"
          class="rounded-2xl border border-[#A9DFC3] bg-[#ECF7F1] p-6 space-y-3 dark:border-[#1E332B] dark:bg-[#173026]"
        >
          <h2 class="text-base font-bold text-[#055C3A] dark:text-[#72CA9B]">Portable Server Migration &amp; Backup</h2>
          <p class="text-xs text-[#354F44] dark:text-[#98B3A7]">
            Downloads a consistent hot SQLite snapshot (<code class="font-mono">myflo_help.db</code>) and all deduplicated screenshots (<code class="font-mono">data/media/</code>) in a single ZIP archive ready to copy to any server.
          </p>
          <a href="/api/v1/studio/backup" class="myflo-btn-primary !text-xs">
            Download Full Backup (.zip)
          </a>
        </div>

        <div
          v-if="canViewUsers"
          class="rounded-2xl border border-[#E2EDE7] bg-white p-6 space-y-4 text-xs dark:border-[#1E332B] dark:bg-[#121F1A]"
        >
          <div class="flex flex-wrap items-center justify-between gap-2">
            <h2 class="text-base font-bold">Staff Accounts (Access Levels)</h2>
            <span v-if="!auth.isSuperAdmin" class="rounded-full bg-amber-100 px-2.5 py-0.5 text-[10px] font-bold uppercase text-amber-800 dark:bg-amber-950/60 dark:text-amber-300">
              Only Super Admin can delete users
            </span>
          </div>

          <form v-if="canManageUsers" @submit.prevent="createUser" class="grid grid-cols-2 gap-2">
            <input v-model="newUser.full_name" required type="text" placeholder="Full Name" class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]" />
            <!-- Gene - Dec 15, 2026: Allow usernames or email addresses when creating staff accounts -->
            <input v-model="newUser.email" required type="text" placeholder="Username or Email" class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]" />
            <input v-model="newUser.password" required minlength="6" type="password" placeholder="Temp Password" class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]" />
            <div class="flex gap-1.5">
              <!-- Replaced fixed 4-role select with customizable Access Level dropdown
              <select v-model="newUser.role" ...><option value="editor">Editor</option>...</select>
              -->
              <select
                v-model.number="newUser.access_level_id"
                aria-label="New user access level"
                class="flex-1 rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]"
              >
                <option v-for="lvl in assignableLevels" :key="lvl.id" :value="lvl.id">
                  {{ lvl.name }}
                </option>
              </select>
              <button type="submit" class="myflo-btn-primary !px-3 !text-xs">Add</button>
            </div>
          </form>

          <!-- Gene - Dec 15, 2026: Inline staff role, password reset, enable/disable, and Super Admin delete controls -->
          <div class="divide-y divide-[#E2EDE7] dark:divide-[#1E332B]">
            <div v-for="u in users" :key="u.id" class="py-2.5 space-y-2">
              <div class="flex flex-wrap items-center justify-between gap-2">
                <div class="min-w-0">
                  <div class="flex flex-wrap items-center gap-2">
                    <span class="font-bold">{{ u.full_name }}</span>
                    <span
                      v-if="u.is_super_admin"
                      class="rounded-full bg-[#0A8F5C] px-2 py-0.5 text-[10px] font-bold uppercase text-white"
                    >
                      Super Admin
                    </span>
                    <span
                      v-if="!u.is_active"
                      class="rounded-full bg-red-100 px-2 py-0.5 text-[10px] font-bold uppercase text-red-700 dark:bg-red-950 dark:text-red-300"
                    >
                      Inactive
                    </span>
                  </div>
                  <div class="text-[#4B6359]">{{ u.email }}</div>
                </div>
                <div class="flex flex-wrap items-center gap-1.5">
                  <select
                    :value="u.access_level_id"
                    :disabled="!canManageUsers || u.id === auth.user?.id || (u.is_super_admin && !auth.isSuperAdmin)"
                    @change="updateUserAccessLevel(u, Number($event.target.value))"
                    aria-label="Access level"
                    class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2 py-1 text-[11px] font-semibold disabled:opacity-60 dark:border-[#1E332B] dark:bg-[#0B1411]"
                  >
                    <option
                      v-for="lvl in levels"
                      :key="lvl.id"
                      :value="lvl.id"
                      :disabled="lvl.is_super_admin && !auth.isSuperAdmin"
                    >
                      {{ lvl.name }}
                    </option>
                  </select>
                  <button
                    v-if="canManageUsers"
                    type="button"
                    :disabled="u.is_super_admin && !auth.isSuperAdmin"
                    @click="startResetPassword(u)"
                    class="myflo-btn-secondary !px-2 !py-1 !text-[11px] disabled:opacity-50"
                  >
                    Reset PW
                  </button>
                  <button
                    v-if="canManageUsers"
                    type="button"
                    :disabled="u.id === auth.user?.id || (u.is_super_admin && !auth.isSuperAdmin)"
                    @click="toggleUserActive(u)"
                    class="myflo-btn-secondary !px-2 !py-1 !text-[11px] disabled:opacity-50"
                  >
                    {{ u.is_active ? 'Disable' : 'Enable' }}
                  </button>
                  <!-- Only Super Admin can delete users -->
                  <button
                    v-if="auth.isSuperAdmin"
                    type="button"
                    :disabled="u.id === auth.user?.id"
                    @click="removeUser(u)"
                    class="rounded-lg border border-red-200 px-2 py-1 text-[11px] font-semibold text-red-700 hover:bg-red-50 disabled:opacity-50 dark:border-red-900 dark:text-red-300 dark:hover:bg-red-950/40"
                  >
                    Delete
                  </button>
                </div>
              </div>
              <form
                v-if="resettingUserId === u.id"
                @submit.prevent="saveUserPassword(u)"
                class="flex flex-wrap items-center gap-2 pt-1"
              >
                <input
                  v-model="resetPasswordValue"
                  type="password"
                  required
                  minlength="6"
                  placeholder="New password (min 6 chars)"
                  class="flex-1 min-w-[180px] rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-1.5 text-xs dark:border-[#1E332B] dark:bg-[#0B1411]"
                />
                <button type="submit" class="myflo-btn-primary !px-2.5 !py-1 !text-[11px]">Save</button>
                <button type="button" @click="cancelResetPassword" class="myflo-btn-secondary !px-2.5 !py-1 !text-[11px]">Cancel</button>
              </form>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
// Gene - Dec 12, 2026: Admin settings and user creation logic
// Gene - Dec, 16, 2026: Integrate access level dropdowns and Super Admin user deletion guards
import { computed, onMounted, reactive, ref } from 'vue'
import { apiRequest } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import { useRuntimeStore } from '@/stores/runtime'
import { useSearchStore } from '@/stores/search'
import { useUiStore } from '@/stores/ui'

const auth = useAuthStore()
const runtime = useRuntimeStore()
const ui = useUiStore()
const searchStore = useSearchStore()

const canManageSettings = computed(() => auth.hasPermission('settings.manage'))
const canDownloadBackup = computed(() => auth.hasPermission('backup.download'))
const canViewUsers = computed(() => auth.hasPermission('users.view'))
const canManageUsers = computed(() => auth.hasPermission('users.manage'))

const settings = reactive({
  site_name: '',
  support_email: '',
  support_phone: '',
  gemini_model: 'gemini-2.5-flash',
  gemini_configured: false,
  gemini_key_masked: ''
})
const newGeminiKey = ref('')
const users = ref([])
const levels = ref([])
const newUser = reactive({ full_name: '', email: '', password: '', role: 'editor', access_level_id: null })
const resettingUserId = ref(null)
const resetPasswordValue = ref('')

const assignableLevels = computed(() =>
  levels.value.filter((lvl) => auth.isSuperAdmin || !lvl.is_super_admin)
)

async function load() {
  const tasks = []
  if (canManageSettings.value) {
    tasks.push(apiRequest('/api/v1/settings').then((sRes) => Object.assign(settings, sRes)))
  }
  if (canViewUsers.value) {
    tasks.push(apiRequest('/api/v1/users').then((uRes) => { users.value = uRes.items || [] }))
    tasks.push(
      apiRequest('/api/v1/access-levels').then((aRes) => {
        levels.value = aRes.items || []
        if (!newUser.access_level_id && assignableLevels.value.length) {
          const def = assignableLevels.value.find((l) => l.slug === 'support') || assignableLevels.value[0]
          newUser.access_level_id = def.id
        }
      })
    )
  }
  await Promise.all(tasks)
}

async function saveSettings() {
  const body = {
    site_name: settings.site_name,
    support_email: settings.support_email,
    support_phone: settings.support_phone,
    gemini_model: settings.gemini_model
  }
  if (newGeminiKey.value.trim()) {
    body.gemini_api_key = newGeminiKey.value.trim()
  }
  const updated = await apiRequest('/api/v1/settings', { method: 'PATCH', body })
  Object.assign(settings, updated)
  newGeminiKey.value = ''
  searchStore.loadSearchIndex(true)
  ui.notify('Settings saved')
}

async function createUser() {
  try {
    const selectedLevel = levels.value.find((l) => l.id === newUser.access_level_id)
    await apiRequest('/api/v1/users', {
      method: 'POST',
      body: {
        full_name: newUser.full_name,
        email: newUser.email,
        password: newUser.password,
        role: selectedLevel?.base_role || newUser.role,
        access_level_id: newUser.access_level_id
      }
    })
    newUser.full_name = ''
    newUser.email = ''
    newUser.password = ''
    ui.notify('Staff user created')
    await load()
  } catch (err) {
    ui.notify(err.message || 'Failed to create user', 'error')
  }
}

// Gene - Dec 15, 2026: Staff management actions for access level updates, activation toggle, password reset, and removal
async function updateUserAccessLevel(user, levelId) {
  try {
    await apiRequest(`/api/v1/users/${user.id}`, {
      method: 'PATCH',
      body: { access_level_id: levelId }
    })
    ui.notify(`Updated access level for ${user.email}`)
    await load()
  } catch (err) {
    ui.notify(err.message || 'Failed to update access level', 'error')
    await load()
  }
}

async function toggleUserActive(user) {
  try {
    await apiRequest(`/api/v1/users/${user.id}`, { method: 'PATCH', body: { is_active: !user.is_active } })
    ui.notify(`${user.is_active ? 'Disabled' : 'Enabled'} ${user.email}`)
    await load()
  } catch (err) {
    ui.notify(err.message || 'Failed to update account status', 'error')
  }
}

function startResetPassword(user) {
  resettingUserId.value = user.id
  resetPasswordValue.value = ''
}

function cancelResetPassword() {
  resettingUserId.value = null
  resetPasswordValue.value = ''
}

async function saveUserPassword(user) {
  try {
    await apiRequest(`/api/v1/users/${user.id}`, { method: 'PATCH', body: { password: resetPasswordValue.value } })
    ui.notify(`Password updated for ${user.email}`)
    cancelResetPassword()
  } catch (err) {
    ui.notify(err.message || 'Failed to reset password', 'error')
  }
}

async function removeUser(user) {
  if (!window.confirm(`Delete staff user "${user.email}"? This cannot be undone.`)) return
  try {
    await apiRequest(`/api/v1/users/${user.id}`, { method: 'DELETE' })
    ui.notify(`Deleted ${user.email}`)
    await load()
  } catch (err) {
    ui.notify(err.message || 'Failed to delete user', 'error')
  }
}

onMounted(load)
</script>
