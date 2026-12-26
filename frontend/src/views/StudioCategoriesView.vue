<!-- Gene - Dec 12, 2026: Staff Studio Category manager -->
<template>
  <div class="space-y-6">
    <div>
      <h1 class="text-2xl font-extrabold text-[#10221B] dark:text-[#EDF5F0]">Categories &amp; Modules</h1>
      <p class="text-xs text-[#4B6359]">Organize how guides appear on the Help Center home page and left sidebar.</p>
    </div>

    <div class="grid gap-6 lg:grid-cols-3 items-start">
      <form v-if="canManageCategories" @submit.prevent="saveCat" class="rounded-2xl border border-[#E2EDE7] bg-white p-5 space-y-3 text-xs dark:border-[#1E332B] dark:bg-[#121F1A]">
        <div class="flex items-center justify-between">
          <h2 class="text-sm font-bold">{{ editingId ? 'Edit Category' : 'Add Category' }}</h2>
          <!-- Gene - Dec, 22, 2026: Use close icon with tooltip for cancel editing -->
          <!--
          <button v-if="editingId" type="button" @click="cancelEdit" class="text-[#4B6359] hover:text-[#0A8F5C]">
            Cancel
          </button>
          -->
          <ActionIconButton v-if="editingId" size="xs" variant="ghost" tooltip="Cancel editing" @click="cancelEdit">
            <X class="h-3.5 w-3.5" :stroke-width="2" />
          </ActionIconButton>
        </div>
        <input v-model="form.name" required type="text" placeholder="Category Name" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]" />
        <input v-if="editingId" v-model="form.slug" type="text" placeholder="URL Slug" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 font-mono dark:border-[#1E332B] dark:bg-[#0B1411]" />
        <input v-model="form.description" type="text" placeholder="Short description" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]" />
        <div class="grid grid-cols-3 gap-2">
          <select v-model="form.default_audience" class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]">
            <option value="public">Public</option>
            <option value="internal">Internal</option>
            <option value="developer">Developer</option>
          </select>
          <select v-model="form.icon" class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]">
            <option v-for="ic in ICONS" :key="ic" :value="ic">{{ ic }}</option>
          </select>
          <input v-model.number="form.sort_order" type="number" placeholder="Order" class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]" />
        </div>
        <button type="submit" class="myflo-btn-primary w-full">
          {{ editingId ? 'Save Category Changes' : 'Create Category' }}
        </button>
      </form>

      <div :class="canManageCategories ? 'lg:col-span-2' : 'lg:col-span-3'" class="rounded-2xl border border-[#E2EDE7] bg-white overflow-hidden dark:border-[#1E332B] dark:bg-[#121F1A]">
        <div class="overflow-x-auto">
        <table class="w-full text-left text-xs">
          <thead class="border-b border-[#E2EDE7] bg-[#F6FAF8] text-[#4B6359] dark:border-[#1E332B] dark:bg-[#0F1B17]">
            <tr>
              <th class="p-3">Order</th>
              <th class="p-3">Category</th>
              <th class="p-3">Audience</th>
              <th class="p-3">Published</th>
              <th class="p-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-[#E2EDE7] dark:divide-[#1E332B]">
            <tr v-for="(c, idx) in categories" :key="c.id">
              <td class="p-3 font-mono whitespace-nowrap">
                <div class="flex items-center gap-1">
                  <span>{{ c.sort_order }}</span>
                  <!-- Gene - Dec, 22, 2026: Swap text arrows for icon reorder buttons with tooltips -->
                  <!--
                  <button
                    v-if="canManageCategories"
                    type="button"
                    :disabled="idx === 0"
                    @click="bumpOrder(c, -10)"
                    title="Move earlier"
                    class="rounded px-1 text-[#4B6359] hover:bg-[#ECF7F1] disabled:opacity-30"
                  >
                    &uarr;
                  </button>
                  <button
                    v-if="canManageCategories"
                    type="button"
                    :disabled="idx === categories.length - 1"
                    @click="bumpOrder(c, 10)"
                    title="Move later"
                    class="rounded px-1 text-[#4B6359] hover:bg-[#ECF7F1] disabled:opacity-30"
                  >
                    &darr;
                  </button>
                  -->
                  <ActionIconButton
                    v-if="canManageCategories"
                    size="xs"
                    variant="ghost"
                    :disabled="idx === 0"
                    tooltip="Move earlier"
                    @click="bumpOrder(c, -10)"
                  >
                    <ArrowUp class="h-3.5 w-3.5" :stroke-width="2" />
                  </ActionIconButton>
                  <ActionIconButton
                    v-if="canManageCategories"
                    size="xs"
                    variant="ghost"
                    :disabled="idx === categories.length - 1"
                    tooltip="Move later"
                    @click="bumpOrder(c, 10)"
                  >
                    <ArrowDown class="h-3.5 w-3.5" :stroke-width="2" />
                  </ActionIconButton>
                </div>
              </td>
              <td class="p-3">
                <div class="font-bold">{{ c.name }}</div>
                <div class="text-[11px] text-[#4B6359]">{{ c.description }}</div>
              </td>
              <td class="p-3 uppercase font-semibold">{{ c.default_audience }}</td>
              <td class="p-3 font-mono font-bold text-[#0A8F5C]">{{ c.published_count }}</td>
              <td class="p-3 text-right whitespace-nowrap">
                <!-- Gene - Dec 22, 2026: Open per-record audit history drawer for this category -->
                <!-- Gene - Dec, 22, 2026: Swap text-only category actions for icon buttons with tooltips -->
                <!-- <button type="button" @click="historyCategory = c" class="text-[#4B6359] hover:text-[#0A8F5C]">History</button> -->
                <!-- <button v-if="canManageCategories" type="button" @click="startEdit(c)" class="font-semibold text-[#0A8F5C] hover:underline">Edit</button> -->
                <!-- <button v-if="canDeleteCategories" type="button" @click="removeCat(c)" class="text-red-600 hover:underline">Delete</button> -->
                <div class="inline-flex items-center justify-end gap-1.5">
                  <ActionIconButton tooltip="View audit history" variant="neutral" @click="historyCategory = c">
                    <History class="h-3.5 w-3.5" :stroke-width="1.85" />
                  </ActionIconButton>
                  <ActionIconButton
                    v-if="canManageCategories"
                    tooltip="Update category"
                    variant="primary"
                    @click="startEdit(c)"
                  >
                    <SquarePen class="h-3.5 w-3.5" :stroke-width="1.85" />
                  </ActionIconButton>
                  <ActionIconButton
                    v-if="canDeleteCategories"
                    tooltip="Delete category"
                    variant="danger"
                    @click="removeCat(c)"
                  >
                    <Trash2 class="h-3.5 w-3.5" :stroke-width="1.85" />
                  </ActionIconButton>
                  <span v-if="!canManageCategories && !canDeleteCategories" class="text-[11px] text-[#4B6359]">Read only</span>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
        </div>
      </div>
    </div>

    <!-- Gene - Dec 22, 2026: Per-record audit history drawer for categories -->
    <RecordHistoryDrawer
      :open="Boolean(historyCategory)"
      entity-type="category"
      :entity-id="historyCategory?.id || ''"
      :title="historyCategory?.name || ''"
      :subtitle="historyCategory?.slug || ''"
      @close="historyCategory = null"
    />
  </div>
</template>

<script setup>
// Gene - Dec 12, 2026: Category listing and creation logic
// Gene - Dec, 16, 2026: Added edit, icon selection, sort reorder, and admin delete
// Gene - Dec, 16, 2026: Check granular category manage and delete permissions
import { computed, onMounted, reactive, ref } from 'vue'
// Gene - Dec, 22, 2026: Icons and tooltip button for category actions
import { ArrowDown, ArrowUp, History, SquarePen, Trash2, X } from 'lucide-vue-next'
import ActionIconButton from '@/components/shared/ActionIconButton.vue'
// Gene - Dec 22, 2026: Reusable per-record audit history drawer
import RecordHistoryDrawer from '@/components/shared/RecordHistoryDrawer.vue'
import { apiRequest } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'

const ICONS = ['BookOpen', 'Rocket', 'Calendar', 'BarChart3', 'Smartphone', 'Plug', 'CreditCard', 'Sparkles', 'Shield', 'Code2']

const auth = useAuthStore()
const ui = useUiStore()
const canManageCategories = computed(() => auth.hasPermission('categories.manage'))
const canDeleteCategories = computed(() => auth.hasPermission('categories.delete'))
const categories = ref([])
const editingId = ref(null)
// Gene - Dec 22, 2026: Track category selected for audit history drawer
const historyCategory = ref(null)
const form = reactive({ name: '', slug: '', description: '', default_audience: 'public', icon: 'BookOpen', sort_order: 100 })

async function load() {
  try {
    const res = await apiRequest('/api/v1/categories')
    categories.value = res.items || []
  } catch (err) {
    ui.notify(err?.message || 'Failed to load categories', 'error')
  }
}

function resetForm() {
  editingId.value = null
  form.name = ''
  form.slug = ''
  form.description = ''
  form.default_audience = 'public'
  form.icon = 'BookOpen'
  form.sort_order = 100
}

function startEdit(c) {
  editingId.value = c.id
  form.name = c.name
  form.slug = c.slug
  form.description = c.description || ''
  form.default_audience = c.default_audience || 'public'
  form.icon = c.icon || 'BookOpen'
  form.sort_order = c.sort_order ?? 100
}

function cancelEdit() {
  resetForm()
}

async function saveCat() {
  try {
    if (editingId.value) {
      await apiRequest(`/api/v1/categories/${editingId.value}`, { method: 'PATCH', body: { ...form } })
      ui.notify('Category updated')
    } else {
      await apiRequest('/api/v1/categories', { method: 'POST', body: { ...form, slug: null } })
      ui.notify('Category created')
    }
    resetForm()
    await load()
  } catch (err) {
    ui.notify(err.message || 'Failed to save category', 'error')
  }
}

async function bumpOrder(c, delta) {
  try {
    await apiRequest(`/api/v1/categories/${c.id}`, {
      method: 'PATCH',
      body: { sort_order: (c.sort_order || 0) + delta }
    })
    await load()
  } catch (err) {
    ui.notify(err.message || 'Failed to reorder category', 'error')
  }
}

async function removeCat(c) {
  const ok = await ui.confirm({
    title: 'Delete Category?',
    message: `Delete category "${c.name}"? Articles in this category will remain unassigned.`,
    confirmLabel: 'Delete Category',
    tone: 'danger'
  })
  if (!ok) return
  try {
    await apiRequest(`/api/v1/categories/${c.id}`, { method: 'DELETE' })
    ui.notify('Category deleted')
    if (editingId.value === c.id) resetForm()
    await load()
  } catch (err) {
    ui.notify(err.message || 'Failed to delete category', 'error')
  }
}

onMounted(load)
</script>
