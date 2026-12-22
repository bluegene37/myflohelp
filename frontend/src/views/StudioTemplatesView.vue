<!-- Gene - Dec, 16, 2026: Template Studio for managing article templates and reusable snippet blocks -->
<template>
  <div class="space-y-5">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <div>
        <h1 class="text-2xl font-extrabold text-[#10221B] dark:text-[#EDF5F0]">Template Studio</h1>
        <p class="text-xs text-[#4B6359] dark:text-[#98B3A7]">
          Create and manage reusable guide templates and snippet blocks for the editor.
        </p>
      </div>
      <button v-if="canManageTemplates" type="button" @click="openCreate" class="myflo-btn-primary">
        <Plus class="h-4 w-4" />
        New Template
      </button>
    </div>

    <!-- Tabs & Search -->
    <div class="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[#E2EDE7] bg-white p-3 text-xs dark:border-[#1E332B] dark:bg-[#121F1A]">
      <div class="flex items-center gap-1.5">
        <button
          v-for="tab in TABS"
          :key="tab.value"
          type="button"
          @click="kindFilter = tab.value"
          class="rounded-lg px-3 py-1.5 font-semibold transition"
          :class="kindFilter === tab.value
            ? 'bg-[#0A8F5C] text-white'
            : 'text-[#4B6359] hover:bg-[#ECF7F1] dark:text-[#98B3A7] dark:hover:bg-[#172821]'"
        >
          {{ tab.label }}
        </button>
      </div>
      <input
        v-model="q"
        type="text"
        placeholder="Search templates..."
        class="w-full sm:w-64 rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-1.5 focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#0B1411]"
      />
    </div>

    <div v-if="loading" class="py-12 text-center text-xs text-[#4B6359]">Loading templates...</div>
    <div v-else-if="filtered.length === 0" class="rounded-2xl border border-[#E2EDE7] bg-white p-10 text-center text-xs text-[#4B6359] dark:border-[#1E332B] dark:bg-[#121F1A]">
      No templates match your filter.
    </div>

    <div v-else class="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
      <div
        v-for="tpl in filtered"
        :key="tpl.id"
        class="flex flex-col justify-between rounded-2xl border border-[#E2EDE7] bg-white p-5 shadow-sm dark:border-[#1E332B] dark:bg-[#121F1A]"
      >
        <div>
          <div class="flex items-start justify-between gap-2">
            <h3 class="text-sm font-bold text-[#10221B] dark:text-[#EDF5F0]">{{ tpl.name }}</h3>
            <span
              class="shrink-0 rounded-full px-2 py-0.5 text-[10px] font-bold uppercase"
              :class="tpl.is_builtin ? 'bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#52B667]' : 'bg-blue-100 text-blue-800 dark:bg-blue-950 dark:text-blue-200'"
            >
              {{ tpl.is_builtin ? 'Built-in' : 'Custom' }}
            </span>
          </div>
          <p class="mt-1 text-xs text-[#4B6359] dark:text-[#98B3A7]">{{ tpl.description }}</p>
          <div class="mt-3 flex flex-wrap gap-1.5 text-[10px] font-semibold uppercase">
            <span class="rounded bg-slate-100 px-1.5 py-0.5 text-slate-700 dark:bg-slate-800 dark:text-slate-200">
              {{ tpl.template_kind }}
            </span>
            <span class="rounded bg-[#ECF7F1] px-1.5 py-0.5 text-[#077349] dark:bg-[#173026] dark:text-[#52B667]">
              {{ tpl.doc_type.replace('_', ' ') }}
            </span>
            <span class="rounded bg-amber-100 px-1.5 py-0.5 text-amber-800 dark:bg-amber-950 dark:text-amber-300">
              {{ tpl.audience }}
            </span>
          </div>
        </div>

        <div class="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-[#E2EDE7] pt-3 text-xs dark:border-[#1E332B]">
          <RouterLink
            v-if="tpl.template_kind === 'article'"
            :to="`/studio/editor?template=${tpl.id}`"
            class="font-semibold text-[#0A8F5C] hover:underline"
          >
            Use Template &rarr;
          </RouterLink>
          <span v-else class="text-[11px] text-[#4B6359]">Insert via / or Snippet menu</span>

          <div class="flex items-center gap-1.5">
            <!-- Gene - Dec 22, 2026: Open per-record audit history drawer for this template -->
            <!-- Gene - Dec, 22, 2026: Swap text-only template actions for icon buttons with tooltips -->
            <!-- <button type="button" @click="historyTemplate = tpl" class="text-[#4B6359] hover:text-[#0A8F5C] font-medium">History</button> -->
            <!-- <button v-if="canManageTemplates" type="button" @click="openEdit(tpl)" class="text-[#4B6359] hover:text-[#0A8F5C] font-medium">Edit</button> -->
            <!-- <button v-if="canManageTemplates" type="button" @click="duplicateTemplate(tpl)" class="text-[#4B6359] hover:text-[#0A8F5C] font-medium">Copy</button> -->
            <!--
            <button
              v-if="!tpl.is_builtin && canDelete"
              type="button"
              @click="deleteTemplate(tpl)"
              class="text-red-600 hover:underline font-medium"
            >
              Delete
            </button>
            -->
            <ActionIconButton tooltip="View audit history" variant="neutral" @click="historyTemplate = tpl">
              <History class="h-3.5 w-3.5" :stroke-width="1.85" />
            </ActionIconButton>
            <ActionIconButton v-if="canManageTemplates" tooltip="Edit template" variant="primary" @click="openEdit(tpl)">
              <SquarePen class="h-3.5 w-3.5" :stroke-width="1.85" />
            </ActionIconButton>
            <ActionIconButton v-if="canManageTemplates" tooltip="Duplicate template" variant="neutral" @click="duplicateTemplate(tpl)">
              <Copy class="h-3.5 w-3.5" :stroke-width="1.85" />
            </ActionIconButton>
            <ActionIconButton
              v-if="!tpl.is_builtin && canDelete"
              tooltip="Delete template"
              variant="danger"
              @click="deleteTemplate(tpl)"
            >
              <Trash2 class="h-3.5 w-3.5" :stroke-width="1.85" />
            </ActionIconButton>
          </div>
        </div>
      </div>
    </div>

    <!-- Create / Edit Template Modal -->
    <Teleport to="body">
      <div
        v-if="editing"
        class="fixed inset-0 z-[75] flex items-center justify-center bg-black/55 p-4 backdrop-blur-sm"
        @click.self="editing = null"
      >
        <form
          @submit.prevent="saveTemplate"
          class="flex max-h-[90vh] w-full max-w-4xl flex-col overflow-hidden rounded-2xl border border-[#DCEAE2] bg-white shadow-2xl text-xs dark:border-[#1E332B] dark:bg-[#121F1A]"
        >
          <div class="flex items-center justify-between border-b border-[#E2EDE7] px-5 py-3.5 dark:border-[#1E332B]">
            <h3 class="text-base font-bold">{{ editing.id ? 'Edit Template' : 'Create Template' }}</h3>
            <!-- Gene - Dec, 22, 2026: Use close icon with tooltip on modal header -->
            <!-- <button type="button" @click="editing = null" class="text-[#4B6359]">Close</button> -->
            <ActionIconButton variant="ghost" tooltip="Close" @click="editing = null">
              <X class="h-4 w-4" :stroke-width="2" />
            </ActionIconButton>
          </div>

          <div class="flex-1 overflow-y-auto p-5 space-y-4">
            <div class="grid gap-3 sm:grid-cols-2">
              <div>
                <label class="block font-semibold mb-1">Template Name</label>
                <input v-model="editing.name" required type="text" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]" />
              </div>
              <div>
                <label class="block font-semibold mb-1">Description</label>
                <input v-model="editing.description" type="text" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]" />
              </div>
            </div>

            <div class="grid gap-3 sm:grid-cols-4">
              <div>
                <label class="block font-semibold mb-1">Kind</label>
                <select v-model="editing.template_kind" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]">
                  <option value="article">Article Template</option>
                  <option value="snippet">Snippet Block</option>
                </select>
              </div>
              <div>
                <label class="block font-semibold mb-1">Doc Type</label>
                <select v-model="editing.doc_type" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]">
                  <option value="user_guide">User Guide</option>
                  <option value="how_to">How-To</option>
                  <option value="release_note">Release Note</option>
                  <option value="internal_sop">Internal SOP</option>
                  <option value="dev_doc">Developer Doc</option>
                </select>
              </div>
              <div>
                <label class="block font-semibold mb-1">Audience</label>
                <select v-model="editing.audience" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]">
                  <option value="public">Public</option>
                  <option value="internal">Internal</option>
                  <option value="developer">Developer</option>
                </select>
              </div>
              <div>
                <label class="block font-semibold mb-1">Default Category</label>
                <select v-model="editing.category_slug" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]">
                  <option value="">(Default)</option>
                  <option v-for="c in categories" :key="c.slug" :value="c.slug">{{ c.name }}</option>
                </select>
              </div>
            </div>

            <div>
              <label class="block font-semibold mb-1">Tags (comma separated)</label>
              <input v-model="editing.tagsText" type="text" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]" />
            </div>

            <div class="grid gap-4 lg:grid-cols-2">
              <div>
                <label class="block font-semibold mb-1">Template Markdown</label>
                <textarea
                  v-model="editing.content_md"
                  rows="14"
                  class="w-full rounded-xl border border-[#DCEAE2] bg-[#0F1B17] p-3.5 font-mono text-xs text-[#E2EDE7] focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B]"
                ></textarea>
              </div>
              <div>
                <label class="block font-semibold mb-1">Live Preview</label>
                <div class="h-[290px] overflow-y-auto rounded-xl border border-[#DCEAE2] bg-[#F6FAF8]/70 p-4 dark:border-[#1E332B] dark:bg-[#0B1411]">
                  <ArticleRenderer :html="modalPreviewHtml" />
                </div>
              </div>
            </div>
          </div>

          <div class="flex justify-end gap-2 border-t border-[#E2EDE7] px-5 py-3 dark:border-[#1E332B]">
            <button type="button" @click="editing = null" class="myflo-btn-secondary">Cancel</button>
            <button type="submit" :disabled="saving" class="myflo-btn-primary">
              {{ saving ? 'Saving...' : 'Save Template' }}
            </button>
          </div>
        </form>
      </div>
    </Teleport>

    <!-- Gene - Dec 22, 2026: Per-record audit history drawer for templates -->
    <RecordHistoryDrawer
      :open="Boolean(historyTemplate)"
      entity-type="template"
      :entity-id="historyTemplate?.id || ''"
      :title="historyTemplate?.name || ''"
      :subtitle="historyTemplate?.slug || ''"
      @close="historyTemplate = null"
    />
  </div>
</template>

<script setup>
// Gene - Dec, 16, 2026: Template Studio listing, preview, and CRUD management
import { computed, onMounted, ref } from 'vue'
// import { Plus } from 'lucide-vue-next'
// Gene - Dec, 22, 2026: Icons and tooltip button for template card and modal actions
import { Copy, History, Plus, SquarePen, Trash2, X } from 'lucide-vue-next'
import ActionIconButton from '@/components/shared/ActionIconButton.vue'
import ArticleRenderer from '@/components/reader/ArticleRenderer.vue'
// Gene - Dec 22, 2026: Reusable per-record audit history drawer
import RecordHistoryDrawer from '@/components/shared/RecordHistoryDrawer.vue'
import { markdownToPreviewHtml } from '@/components/studio/tiptapExtensions'
import { apiRequest } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'

const TABS = [
  { label: 'All', value: 'all' },
  { label: 'Article Templates', value: 'article' },
  { label: 'Reusable Snippets', value: 'snippet' }
]

const auth = useAuthStore()
const ui = useUiStore()

const templates = ref([])
const categories = ref([])
const loading = ref(true)
const saving = ref(false)
const kindFilter = ref('all')
const q = ref('')
const editing = ref(null)
// Gene - Dec 22, 2026: Track template selected for audit history drawer
const historyTemplate = ref(null)

// Gene - Dec, 16, 2026: Derive template create/delete controls from access level permissions
// const canDelete = computed(() => ['admin', 'editor'].includes(auth.user?.role))
const canManageTemplates = computed(() => auth.hasPermission('templates.manage'))
const canDelete = computed(() => auth.hasPermission('templates.delete'))

const filtered = computed(() => {
  const needle = q.value.trim().toLowerCase()
  return templates.value.filter((t) => {
    if (kindFilter.value !== 'all' && t.template_kind !== kindFilter.value) return false
    if (!needle) return true
    return `${t.name} ${t.description} ${t.doc_type} ${(t.tags || []).join(' ')}`.toLowerCase().includes(needle)
  })
})

const modalPreviewHtml = computed(() => markdownToPreviewHtml(editing.value?.content_md || ''))

async function load() {
  loading.value = true
  try {
    const [tplRes, catRes] = await Promise.all([
      apiRequest('/api/v1/templates'),
      apiRequest('/api/v1/categories')
    ])
    templates.value = tplRes.items || []
    categories.value = catRes.items || []
  } finally {
    loading.value = false
  }
}

function openCreate() {
  editing.value = {
    id: null,
    name: '',
    description: '',
    template_kind: kindFilter.value === 'snippet' ? 'snippet' : 'article',
    doc_type: 'user_guide',
    audience: 'public',
    category_slug: '',
    tagsText: '',
    content_md: '## Section Title\n\nWrite your template instructions here.\n'
  }
}

function openEdit(tpl) {
  editing.value = {
    id: tpl.id,
    name: tpl.name,
    description: tpl.description || '',
    template_kind: tpl.template_kind,
    doc_type: tpl.doc_type,
    audience: tpl.audience,
    category_slug: tpl.category_slug || '',
    tagsText: (tpl.tags || []).join(', '),
    content_md: tpl.content_md || ''
  }
}

async function saveTemplate() {
  if (!editing.value) return
  saving.value = true
  try {
    const payload = {
      name: editing.value.name,
      description: editing.value.description,
      template_kind: editing.value.template_kind,
      doc_type: editing.value.doc_type,
      audience: editing.value.audience,
      category_slug: editing.value.category_slug,
      tags: editing.value.tagsText.split(',').map((t) => t.trim()).filter(Boolean),
      content_md: editing.value.content_md
    }
    if (editing.value.id) {
      await apiRequest(`/api/v1/templates/${editing.value.id}`, { method: 'PATCH', body: payload })
      ui.notify('Template updated')
    } else {
      await apiRequest('/api/v1/templates', { method: 'POST', body: payload })
      ui.notify('Template created')
    }
    editing.value = null
    await load()
  } catch (err) {
    ui.notify(err.message || 'Failed to save template', 'error')
  } finally {
    saving.value = false
  }
}

async function duplicateTemplate(tpl) {
  try {
    await apiRequest(`/api/v1/templates/${tpl.id}/duplicate`, { method: 'POST' })
    ui.notify(`Copied "${tpl.name}"`)
    await load()
  } catch (err) {
    ui.notify(err.message || 'Failed to duplicate template', 'error')
  }
}

async function deleteTemplate(tpl) {
  if (!window.confirm(`Delete template "${tpl.name}"?`)) return
  try {
    await apiRequest(`/api/v1/templates/${tpl.id}`, { method: 'DELETE' })
    ui.notify('Template deleted')
    await load()
  } catch (err) {
    ui.notify(err.message || 'Failed to delete template', 'error')
  }
}

onMounted(load)
</script>
