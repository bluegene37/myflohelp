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

        <button v-if="isEdit" type="button" @click="showRevisions = true" class="myflo-btn-secondary !text-xs">
          <History class="h-3.5 w-3.5" />
          Revisions
        </button>

        <a
          v-if="isEdit"
          :href="`/api/v1/articles/${form.slug}/export/pdf`"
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

        <button type="button" :disabled="saving" @click="saveArticle()" class="myflo-btn-secondary !text-xs">
          {{ saving ? 'Saving...' : 'Save Changes' }}
        </button>
        <button type="button" :disabled="saving" @click="saveArticle('published')" class="myflo-btn-primary !text-xs">
          Save &amp; Publish
        </button>
      </div>
    </div>

    <div class="grid gap-6 xl:grid-cols-12 items-start">
      <!-- Main Editor Column -->
      <div class="xl:col-span-8 space-y-4">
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

        <TipTapEditor v-model="form.content_md" />
      </div>

      <!-- Right Metadata Column -->
      <div class="xl:col-span-4 space-y-4">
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
              <button type="button" @click="form.screen_keys.splice(idx, 1)" class="text-red-500 px-1">&times;</button>
            </div>
          </div>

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
            <button type="button" @click="aiProposal = null" class="text-sm text-[#4B6359]">Close</button>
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
  </div>
</template>

<script setup>
// Gene - Dec 12, 2026: Article editor state, AI standardization preview, and revision rollback
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { History, Sparkles } from 'lucide-vue-next'
import { apiRequest } from '@/services/api'
import { useSearchStore } from '@/stores/search'
import { useUiStore } from '@/stores/ui'
import TipTapEditor from '@/components/studio/TipTapEditor.vue'
import RevisionDiffModal from '@/components/studio/RevisionDiffModal.vue'

const emit = defineEmits(['refresh-counts'])
const route = useRoute()
const router = useRouter()
const ui = useUiStore()
const searchStore = useSearchStore()

const isEdit = computed(() => Boolean(route.params.id))
const categories = ref([])
const saving = ref(false)
const showRevisions = ref(false)
const aiLoading = ref(false)
const aiProposal = ref(null)
const tagsText = ref('')

const form = reactive({
  title: '',
  slug: '',
  summary: '',
  category_id: null,
  audience: 'public',
  doc_type: 'user_guide',
  status: 'draft',
  superseded_by_id: null,
  version_label: '1.0',
  content_md: '',
  screen_keys: [],
  change_note: ''
})

function addScreenKey() {
  form.screen_keys.push({ screen_key: '', legacy_doc_id: '', is_primary: form.screen_keys.length === 0 })
}

async function saveArticle(overrideStatus) {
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
      body: { apply_revision: false }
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

onMounted(async () => {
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
    form.superseded_by_id = art.superseded_by_id
    form.version_label = art.version_label
    form.content_md = art.content_md || ''
    form.screen_keys = art.screen_keys || []
    tagsText.value = (art.tags || []).join(', ')
  }
})
</script>
