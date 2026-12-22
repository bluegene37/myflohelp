<!-- Gene - Dec 12, 2026: Full article editor with TipTap WYSIWYG, screen-key tagging, AI standardization diff, and revisions -->
<template>
  <div class="space-y-5">
    <!-- Top Action Bar -->
    <div class="flex flex-wrap items-center justify-between gap-3">
      <div class="flex items-center gap-3">
        <RouterLink to="/studio/articles" class="myflo-btn-secondary !px-2.5 !py-1.5 !text-xs">&larr; Back</RouterLink>
        <h1 class="text-xl font-extrabold text-[#10221B] dark:text-[#EDF5F0]">
          {{ isEdit ? 'Edit Guide' : 'Create New Guide' }}
        </h1>
      </div>

      <div class="flex flex-wrap items-center gap-2">
        <button
          v-if="isEdit && searchStore.aiConfigured"
          type="button"
          :disabled="aiLoading"
          @click="runAiStandardize"
          class="myflo-btn-secondary !text-xs"
        >
          <Sparkles class="h-3.5 w-3.5 text-[#0A8F5C]" />
          {{ aiLoading ? 'Standardizing...' : 'AI Standardize' }}
        </button>

        <!-- Gene - Dec, 22, 2026: Swap secondary editor toolbar actions for icon buttons with tooltips -->
        <!--
        <button v-if="isEdit" type="button" @click="showRevisions = true" class="myflo-btn-secondary !text-xs">
          <History class="h-3.5 w-3.5" />
          Revisions
        </button>
        -->
        <!-- Gene - Dec 22, 2026: Open field-level per-record Audit History drawer -->
        <!--
        <button v-if="isEdit" type="button" @click="showAuditHistory = true" class="myflo-btn-secondary !text-xs">
          <Clock class="h-3.5 w-3.5" />
          Audit History
        </button>
        -->
        <!-- Gene - Dec, 16, 2026: Load template, save as reusable template, toggle metadata inspector, and fallback print PDF -->
        <!--
        <button type="button" @click="showTemplatePicker = true" class="myflo-btn-secondary !text-xs">
          <LayoutTemplate class="h-3.5 w-3.5 text-[#0A8F5C]" />
          Templates
        </button>
        <button type="button" @click="openSaveTemplateModal" class="myflo-btn-secondary !text-xs">
          Save as Template
        </button>
        <button
          type="button"
          @click="showInspector = !showInspector"
          class="myflo-btn-secondary !text-xs"
          :title="showInspector ? 'Hide metadata panel' : 'Show metadata panel'"
        >
          <PanelRightClose v-if="showInspector" class="h-3.5 w-3.5" />
          <PanelRightOpen v-else class="h-3.5 w-3.5" />
          Settings
        </button>

        <a
          v-if="isEdit && runtime.capabilities.pdf_export"
          :href="`/api/v1/articles/${form.slug}/export/pdf`"
          class="myflo-btn-secondary !text-xs"
        >
          PDF
        </a>
        <a
          v-else-if="isEdit"
          :href="`/api/v1/articles/${form.slug}/export/print?autoprint=1`"
          target="_blank"
          rel="noopener noreferrer"
          class="myflo-btn-secondary !text-xs"
        >
          PDF
        </a>
        <a
          v-if="isEdit"
          :href="`/api/v1/articles/${form.slug}/export/docx`"
          class="myflo-btn-secondary !text-xs"
        >
          Word
        </a>
        -->
        <!-- Gene - Dec, 17, 2026: Share article link via email modal from the editor toolbar -->
        <!--
        <button
          v-if="isEdit && form.slug"
          type="button"
          @click="showEmailModal = true"
          class="myflo-btn-secondary !text-xs"
        >
          <Mail class="h-3.5 w-3.5 text-[#0A8F5C]" />
          Email
        </button>

        <button type="button" :disabled="saving" @click="saveArticle()" class="myflo-btn-secondary !text-xs">
          {{ saving ? 'Saving...' : 'Save Changes' }}
        </button>
        <button type="button" :disabled="saving" @click="saveArticle('published')" class="myflo-btn-primary !text-xs">
          Save &amp; Publish
        </button>
        -->
        <ActionIconButton v-if="isEdit" size="md" variant="neutral" tooltip="Version revisions" @click="showRevisions = true">
          <History class="h-4 w-4" :stroke-width="1.85" />
        </ActionIconButton>
        <ActionIconButton v-if="isEdit" size="md" variant="neutral" tooltip="Audit history" @click="showAuditHistory = true">
          <Clock class="h-4 w-4" :stroke-width="1.85" />
        </ActionIconButton>
        <ActionIconButton size="md" variant="neutral" tooltip="Load from template" @click="showTemplatePicker = true">
          <LayoutTemplate class="h-4 w-4" :stroke-width="1.85" />
        </ActionIconButton>
        <ActionIconButton size="md" variant="primary" tooltip="Save as template" @click="openSaveTemplateModal">
          <BookmarkPlus class="h-4 w-4" :stroke-width="1.85" />
        </ActionIconButton>
        <ActionIconButton
          size="md"
          variant="neutral"
          :active="showInspector"
          :tooltip="showInspector ? 'Hide metadata panel' : 'Show metadata panel'"
          @click="showInspector = !showInspector"
        >
          <PanelRightClose v-if="showInspector" class="h-4 w-4" :stroke-width="1.85" />
          <PanelRightOpen v-else class="h-4 w-4" :stroke-width="1.85" />
        </ActionIconButton>
        <ActionIconButton
          v-if="isEdit && runtime.capabilities.pdf_export"
          size="md"
          variant="neutral"
          :href="`/api/v1/articles/${form.slug}/export/pdf`"
          tooltip="Download branded PDF"
        >
          <FileDown class="h-4 w-4" :stroke-width="1.85" />
        </ActionIconButton>
        <ActionIconButton
          v-else-if="isEdit"
          size="md"
          variant="neutral"
          :href="`/api/v1/articles/${form.slug}/export/print?autoprint=1`"
          target="_blank"
          rel="noopener noreferrer"
          tooltip="Print or save as PDF"
        >
          <FileDown class="h-4 w-4" :stroke-width="1.85" />
        </ActionIconButton>
        <ActionIconButton
          v-if="isEdit"
          size="md"
          variant="neutral"
          :href="`/api/v1/articles/${form.slug}/export/docx`"
          tooltip="Download Word document (.docx)"
        >
          <FileText class="h-4 w-4" :stroke-width="1.85" />
        </ActionIconButton>
        <ActionIconButton
          v-if="isEdit && form.slug"
          size="md"
          variant="info"
          tooltip="Email guide link"
          @click="showEmailModal = true"
        >
          <Mail class="h-4 w-4" :stroke-width="1.85" />
        </ActionIconButton>

        <button type="button" :disabled="saving" @click="saveArticle()" class="myflo-btn-secondary !text-xs">
          <Save class="h-3.5 w-3.5" />
          {{ saving ? 'Saving...' : 'Save Changes' }}
        </button>
        <button type="button" :disabled="saving" @click="saveArticle('published')" class="myflo-btn-primary !text-xs">
          <Send class="h-3.5 w-3.5" />
          Save &amp; Publish
        </button>
      </div>
    </div>

    <div class="grid gap-6 xl:grid-cols-12 items-start">
      <!-- Main Editor Column -->
      <div :class="showInspector ? 'xl:col-span-8' : 'xl:col-span-12'" class="space-y-4">
        <div class="rounded-2xl border border-[#DCEAE2] bg-white p-5 space-y-3 dark:border-[#1E332B] dark:bg-[#121F1A]">
          <input
            v-model="form.title"
            type="text"
            placeholder="Guide Title (e.g. Job Scheduler Date Range User Guide)"
            class="w-full text-xl font-extrabold bg-transparent border-b border-transparent focus:border-[#0A8F5C] pb-1 focus:outline-none text-[#10221B] dark:text-[#EDF5F0]"
          />
          <input
            v-model="form.summary"
            type="text"
            placeholder="Short 1-2 sentence summary shown in search results and hero cards..."
            class="w-full text-sm bg-transparent text-[#4B6359] focus:outline-none dark:text-[#98B3A7]"
          />
        </div>

        <!-- <TipTapEditor ref="editorRef" v-model="form.content_md" /> -->
        <!-- Gene - Dec, 19, 2026: pass current article category to image uploads -->
        <TipTapEditor ref="editorRef" v-model="form.content_md" :category-id="form.category_id || null" />
      </div>

      <!-- Right Metadata Column -->
      <div v-show="showInspector" class="xl:col-span-4 space-y-4">
        <div class="rounded-2xl border border-[#DCEAE2] bg-white p-5 space-y-4 text-xs dark:border-[#1E332B] dark:bg-[#121F1A]">
          <h2 class="text-sm font-bold text-[#10221B] dark:text-[#EDF5F0]">Publishing &amp; Metadata</h2>

          <div class="grid grid-cols-2 gap-3">
            <div>
              <label class="block font-semibold mb-1">Workflow Status</label>
              <select v-model="form.status" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]">
                <option value="triage">Triage</option>
                <option value="draft">Draft</option>
                <option value="in_review">In Review</option>
                <option value="published">Published</option>
                <option value="archived">Archived</option>
              </select>
            </div>
            <div>
              <label class="block font-semibold mb-1">Audience</label>
              <select v-model="form.audience" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]">
                <option value="public">Public (Customers)</option>
                <option value="internal">Internal Support</option>
                <option value="developer">Developer Only</option>
              </select>
            </div>
          </div>

          <div v-if="form.status === 'archived'">
            <label class="block font-semibold mb-1">Superseded By Article ID (Optional Redirect)</label>
            <input v-model.number="form.superseded_by_id" type="number" placeholder="Latest article ID" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]" />
          </div>

          <div>
            <label class="block font-semibold mb-1">Category</label>
            <select v-model="form.category_id" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]">
              <option v-for="c in categories" :key="c.id" :value="c.id">{{ c.name }}</option>
            </select>
          </div>

          <div class="grid grid-cols-2 gap-3">
            <div>
              <label class="block font-semibold mb-1">Document Type</label>
              <select v-model="form.doc_type" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]">
                <option value="user_guide">User Guide</option>
                <option value="how_to">How-To</option>
                <option value="release_note">Release Note</option>
                <option value="internal_sop">Internal SOP</option>
                <option value="dev_doc">Developer Doc</option>
              </select>
            </div>
            <div>
              <label class="block font-semibold mb-1">Version</label>
              <input v-model="form.version_label" type="text" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]" />
            </div>
          </div>

          <div>
            <label class="block font-semibold mb-1">URL Slug</label>
            <input v-model="form.slug" type="text" placeholder="auto-generated-from-title" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 font-mono dark:border-[#1E332B] dark:bg-[#0B1411]" />
          </div>

          <div>
            <label class="block font-semibold mb-1">Tags (comma separated)</label>
            <input v-model="tagsText" type="text" placeholder="scheduler, dispatch, jobs" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]" />
          </div>

          <!-- MyFlo Screen Keys for Future Chips Integration -->
          <div class="border-t border-[#E2EDE7] pt-3 space-y-2 dark:border-[#1E332B]">
            <div class="flex items-center justify-between">
              <label class="font-semibold">MyFlo Screen Keys (Chips Integration)</label>
              <button type="button" @click="addScreenKey" class="text-[#0A8F5C] font-bold hover:underline">+ Add</button>
            </div>
            <div v-for="(sk, idx) in form.screen_keys" :key="idx" class="flex gap-1.5 items-center">
              <input v-model="sk.screen_key" type="text" placeholder="e.g. JOBSCHEDULER" class="flex-1 rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2 py-1.5 font-mono uppercase dark:border-[#1E332B] dark:bg-[#0B1411]" />
              <input v-model="sk.legacy_doc_id" type="text" placeholder="DocID" class="w-20 rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2 py-1.5 font-mono dark:border-[#1E332B] dark:bg-[#0B1411]" />
              <!-- Gene - Dec, 22, 2026: Replace x character with icon button and tooltip -->
              <!-- <button type="button" @click="form.screen_keys.splice(idx, 1)" class="text-red-500 px-1">&times;</button> -->
              <ActionIconButton size="xs" variant="danger" tooltip="Remove screen key" @click="form.screen_keys.splice(idx, 1)">
                <X class="h-3.5 w-3.5" :stroke-width="2" />
              </ActionIconButton>
            </div>
          </div>

          <!-- Gene - Dec, 17, 2026: Toggle inclusion in the dedicated Workflows menu -->
          <label class="flex items-center gap-2 rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]">
            <input v-model="form.is_workflow" type="checkbox" class="rounded accent-[#0A8F5C]" />
            <span class="font-semibold">Show in Workflows menu</span>
          </label>

          <div>
            <label class="block font-semibold mb-1">Revision Change Note</label>
            <input v-model="form.change_note" type="text" placeholder="What changed in this edit?" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]" />
          </div>
        </div>
      </div>
    </div>

    <!-- AI Standardize Diff Preview Modal -->
    <Teleport to="body">
      <div v-if="aiProposal" class="fixed inset-0 z-[75] flex items-center justify-center bg-black/55 p-4 backdrop-blur-sm">
        <div class="flex max-h-[85vh] w-full max-w-4xl flex-col overflow-hidden rounded-2xl border border-[#DCEAE2] bg-white shadow-2xl dark:border-[#1E332B] dark:bg-[#121F1A]">
          <div class="flex items-center justify-between border-b border-[#E2EDE7] px-5 py-3.5 dark:border-[#1E332B]">
            <h3 class="font-bold text-base">AI Standardized Proposal (Screenshots Preserved)</h3>
            <!-- Gene - Dec, 22, 2026: Use close icon with tooltip on modal header -->
            <!-- <button type="button" @click="aiProposal = null" class="text-sm text-[#4B6359]">Close</button> -->
            <ActionIconButton variant="ghost" tooltip="Close" @click="aiProposal = null">
              <X class="h-4 w-4" :stroke-width="2" />
            </ActionIconButton>
          </div>
          <div class="flex-1 overflow-y-auto p-5 space-y-3 text-xs">
            <div><strong>Proposed Title:</strong> {{ aiProposal.title }}</div>
            <div><strong>Proposed Summary:</strong> {{ aiProposal.summary }}</div>
            <pre class="rounded-xl bg-[#0B1411] p-4 font-mono text-slate-100 whitespace-pre-wrap">{{ aiProposal.content_md }}</pre>
          </div>
          <div class="flex justify-end gap-2 border-t border-[#E2EDE7] px-5 py-3 dark:border-[#1E332B]">
            <button type="button" @click="aiProposal = null" class="myflo-btn-secondary">Discard</button>
            <button type="button" @click="applyAiProposal" class="myflo-btn-primary">Apply Into Editor</button>
          </div>
        </div>
      </div>
    </Teleport>

    <RevisionDiffModal
      v-if="showRevisions && isEdit"
      :article-id="Number(route.params.id)"
      :current-md="form.content_md"
      @close="showRevisions = false"
      @rollback="handleRollback"
    />

    <TemplatePickerModal
      v-if="showTemplatePicker"
      @close="showTemplatePicker = false"
      @select="applyTemplate"
    />

    <EmailDocumentModal
      v-if="showEmailModal && isEdit && form.slug"
      :article="emailArticlePayload"
      @close="showEmailModal = false"
    />

    <!-- Save As Template Modal -->
    <Teleport to="body">
      <div
        v-if="showSaveTemplate"
        class="fixed inset-0 z-[75] flex items-center justify-center bg-black/55 p-4 backdrop-blur-sm"
        @click.self="showSaveTemplate = false"
      >
        <form
          @submit.prevent="submitSaveTemplate"
          class="w-full max-w-md rounded-2xl border border-[#DCEAE2] bg-white p-6 space-y-4 shadow-2xl text-xs dark:border-[#1E332B] dark:bg-[#121F1A]"
        >
          <div class="flex items-center justify-between">
            <h3 class="text-base font-bold text-[#10221B] dark:text-[#EDF5F0]">Save as Reusable Template</h3>
            <!-- Gene - Dec, 22, 2026: Use close icon with tooltip on modal header -->
            <!-- <button type="button" @click="showSaveTemplate = false" class="text-[#4B6359]">Close</button> -->
            <ActionIconButton variant="ghost" tooltip="Close" @click="showSaveTemplate = false">
              <X class="h-4 w-4" :stroke-width="2" />
            </ActionIconButton>
          </div>
          <div>
            <label class="block font-semibold mb-1">Template Name</label>
            <input v-model="tplForm.name" required type="text" placeholder="e.g. Monthly Billing SOP" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]" />
          </div>
          <div>
            <label class="block font-semibold mb-1">Template Kind</label>
            <select v-model="tplForm.template_kind" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]">
              <option value="article">Full Article Template</option>
              <option value="snippet">Reusable Snippet Block</option>
            </select>
          </div>
          <div>
            <label class="block font-semibold mb-1">Short Description</label>
            <input v-model="tplForm.description" type="text" placeholder="When authors should use this template" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]" />
          </div>
          <div class="flex justify-end gap-2 pt-2">
            <button type="button" @click="showSaveTemplate = false" class="myflo-btn-secondary">Cancel</button>
            <button type="submit" :disabled="savingTemplate" class="myflo-btn-primary">
              {{ savingTemplate ? 'Saving...' : 'Save Template' }}
            </button>
          </div>
        </form>
      </div>
    </Teleport>

    <!-- Gene - Dec 22, 2026: Field-level per-record Audit History drawer -->
    <RecordHistoryDrawer
      :open="showAuditHistory"
      entity-type="article"
      :entity-id="route.params.id || ''"
      :title="form.title"
      :subtitle="form.slug ? `/docs/${form.slug}` : ''"
      @close="showAuditHistory = false"
    />
  </div>
</template>

<script setup>
// Gene - Dec 12, 2026: Article editor state, AI standardization preview, and revision rollback
// Gene - Dec, 16, 2026: Add template loading/saving, collapsible metadata inspector, Ctrl+S save, and PDF fallback
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
// import { History, LayoutTemplate, PanelRightClose, PanelRightOpen, Sparkles } from 'lucide-vue-next'
// Gene - Dec, 17, 2026: Import Mail icon and document email modal for editor sharing
// import { Clock, History, LayoutTemplate, Mail, PanelRightClose, PanelRightOpen, Sparkles } from 'lucide-vue-next'
// Gene - Dec, 22, 2026: Add icons and tooltip button for editor toolbar and modals
import {
  BookmarkPlus,
  Clock,
  FileDown,
  FileText,
  History,
  LayoutTemplate,
  Mail,
  PanelRightClose,
  PanelRightOpen,
  Save,
  Send,
  Sparkles,
  X
} from 'lucide-vue-next'
import { apiRequest } from '@/services/api'
import ActionIconButton from '@/components/shared/ActionIconButton.vue'
import { useRuntimeStore } from '@/stores/runtime'
import { useSearchStore } from '@/stores/search'
import { useUiStore } from '@/stores/ui'
import EmailDocumentModal from '@/components/shared/EmailDocumentModal.vue'
// Gene - Dec 22, 2026: Reusable per-record audit history drawer
import RecordHistoryDrawer from '@/components/shared/RecordHistoryDrawer.vue'
import TipTapEditor from '@/components/studio/TipTapEditor.vue'
import RevisionDiffModal from '@/components/studio/RevisionDiffModal.vue'
import TemplatePickerModal from '@/components/studio/TemplatePickerModal.vue'

const emit = defineEmits(['refresh-counts'])
const route = useRoute()
const router = useRouter()
const ui = useUiStore()
const runtime = useRuntimeStore()
const searchStore = useSearchStore()

const isEdit = computed(() => Boolean(route.params.id))
const categories = ref([])
const saving = ref(false)
const showRevisions = ref(false)
// Gene - Dec 22, 2026: Toggle field-level audit history drawer in editor toolbar
const showAuditHistory = ref(false)
const showInspector = ref(true)
const showTemplatePicker = ref(false)
const showSaveTemplate = ref(false)
const showEmailModal = ref(false)
const savingTemplate = ref(false)
const editorRef = ref(null)
const aiLoading = ref(false)
const aiProposal = ref(null)
const tagsText = ref('')

const tplForm = reactive({
  name: '',
  description: '',
  template_kind: 'article'
})

const form = reactive({
  title: '',
  slug: '',
  summary: '',
  category_id: null,
  audience: 'public',
  doc_type: 'user_guide',
  status: 'draft',
  // Gene - Dec, 17, 2026: Track dedicated Workflows menu membership in editor form
  is_workflow: false,
  superseded_by_id: null,
  version_label: '1.0',
  content_md: '',
  screen_keys: [],
  change_note: ''
})

const emailArticlePayload = computed(() => ({
  id: Number(route.params.id),
  slug: form.slug,
  title: form.title,
  summary: form.summary,
  audience: form.audience,
  status: form.status,
  doc_type: form.doc_type
}))

function addScreenKey() {
  form.screen_keys.push({ screen_key: '', legacy_doc_id: '', is_primary: form.screen_keys.length === 0 })
}

function applyTemplate(tpl) {
  showTemplatePicker.value = false
  if (!tpl) {
    if (!isEdit.value) {
      form.title = ''
      form.summary = ''
      form.content_md = ''
      tagsText.value = ''
    }
    return
  }
  if (form.content_md.trim() && !window.confirm(`Replace current editor content with template "${tpl.name}"?`)) {
    return
  }
  if (!form.title.trim()) form.title = tpl.name
  form.summary = form.summary || tpl.description || ''
  form.doc_type = tpl.doc_type || form.doc_type
  form.audience = tpl.audience || form.audience
  if (tpl.category_slug) {
    const matchCat = categories.value.find((c) => c.slug === tpl.category_slug)
    if (matchCat) form.category_id = matchCat.id
  }
  if (tpl.tags?.length) {
    tagsText.value = tpl.tags.join(', ')
  }
  form.content_md = tpl.content_md || ''
  ui.notify(`Loaded template "${tpl.name}"`)
}

function openSaveTemplateModal() {
  editorRef.value?.flush()
  tplForm.name = form.title ? `${form.title} Template` : ''
  tplForm.description = form.summary || ''
  tplForm.template_kind = 'article'
  showSaveTemplate.value = true
}

async function submitSaveTemplate() {
  editorRef.value?.flush()
  if (!tplForm.name.trim()) return
  savingTemplate.value = true
  try {
    const activeCat = categories.value.find((c) => c.id === form.category_id)
    await apiRequest('/api/v1/templates', {
      method: 'POST',
      body: {
        name: tplForm.name.trim(),
        description: tplForm.description.trim(),
        template_kind: tplForm.template_kind,
        doc_type: form.doc_type,
        audience: form.audience,
        category_slug: activeCat?.slug || '',
        tags: tagsText.value.split(',').map((t) => t.trim()).filter(Boolean),
        content_md: form.content_md
      }
    })
    showSaveTemplate.value = false
    ui.notify('Saved to Template Studio')
  } catch (err) {
    ui.notify(err.message || 'Failed to save template', 'error')
  } finally {
    savingTemplate.value = false
  }
}

async function saveArticle(overrideStatus) {
  editorRef.value?.flush()
  if (!form.title.trim()) {
    ui.notify('Title is required', 'error')
    return
  }
  saving.value = true
  try {
    const payload = {
      ...form,
      status: overrideStatus || form.status,
      tags: tagsText.value.split(',').map((t) => t.trim()).filter(Boolean),
      slug: form.slug.trim() || null
    }
    let res
    if (isEdit.value) {
      res = await apiRequest(`/api/v1/articles/${route.params.id}`, { method: 'PATCH', body: payload })
    } else {
      res = await apiRequest('/api/v1/articles', { method: 'POST', body: payload })
      router.replace(`/studio/editor/${res.id}`)
    }
    form.slug = res.slug
    form.status = res.status
    form.change_note = ''
    ui.notify(overrideStatus === 'published' ? 'Guide saved & published!' : 'Changes saved')
    emit('refresh-counts')
    searchStore.loadSearchIndex(true)
  } catch (err) {
    ui.notify(err.message, 'error')
  } finally {
    saving.value = false
  }
}

async function runAiStandardize() {
  aiLoading.value = true
  try {
    const res = await apiRequest(`/api/v1/ai/standardize/${route.params.id}`, {
      method: 'POST',
      body: { apply_revision: false },
      timeoutMs: 120000
    })
    aiProposal.value = res.proposal
  } catch (err) {
    ui.notify(err.message, 'error')
  } finally {
    aiLoading.value = false
  }
}

function applyAiProposal() {
  if (!aiProposal.value) return
  form.title = aiProposal.value.title
  form.summary = aiProposal.value.summary
  form.content_md = aiProposal.value.content_md
  if (aiProposal.value.suggested_tags?.length) {
    tagsText.value = aiProposal.value.suggested_tags.join(', ')
  }
  form.change_note = 'Applied Gemini AI standardization'
  aiProposal.value = null
  ui.notify('Standardized content loaded into editor — click Save to keep.')
}

async function handleRollback(revId) {
  const res = await apiRequest(`/api/v1/articles/${route.params.id}/revisions/${revId}/rollback`, {
    method: 'POST'
  })
  form.title = res.title
  form.content_md = res.content_md
  showRevisions.value = false
  ui.notify('Rolled back to selected revision')
}

function handleSaveShortcut(e) {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') {
    e.preventDefault()
    saveArticle()
  }
}

onMounted(async () => {
  window.addEventListener('keydown', handleSaveShortcut)
  const catRes = await apiRequest('/api/v1/categories')
  categories.value = catRes.items || []
  if (!isEdit.value && categories.value.length) {
    form.category_id = categories.value[0].id
  }
  if (isEdit.value) {
    const art = await apiRequest(`/api/v1/articles/${route.params.id}?track_view=false`)
    form.title = art.title
    form.slug = art.slug
    form.summary = art.summary || ''
    form.category_id = art.category_id
    form.audience = art.audience
    form.doc_type = art.doc_type
    form.status = art.status
    // Gene - Dec, 17, 2026: Populate workflow menu checkbox from article record
    form.is_workflow = Boolean(art.is_workflow)
    form.superseded_by_id = art.superseded_by_id
    form.version_label = art.version_label
    form.content_md = art.content_md || ''
    form.screen_keys = art.screen_keys || []
    tagsText.value = (art.tags || []).join(', ')
  } else if (route.query.template) {
    try {
      const tpl = await apiRequest(`/api/v1/templates/${encodeURIComponent(String(route.query.template))}`)
      applyTemplate(tpl)
    } catch {
      // Ignore invalid template ID
    }
  }
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', handleSaveShortcut)
})
</script>
