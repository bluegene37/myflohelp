<!-- Gene - Dec 17, 2026: Email Templates editor with safe variable chips, live sandboxed preview, and test send -->
<template>
  <div class="space-y-5">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <div>
        <h1 class="text-2xl font-extrabold text-[#10221B] dark:text-[#EDF5F0]">Email Templates</h1>
        <!-- Gene - Dec, 17, 2026: Drop hardcoded SMTP wording for test emails -->
        <!--
        <p class="text-xs text-[#4B6359] dark:text-[#98B3A7]">
          Customize outgoing password-reset, document-share, and SMTP test emails with live HTML preview.
        </p>
        -->
        <p class="text-xs text-[#4B6359] dark:text-[#98B3A7]">
          Customize outgoing password-reset, document-share, and test emails with live HTML preview.
        </p>
      </div>
      <div class="flex flex-wrap items-center gap-2">
        <RouterLink v-if="auth.hasMenu('audit_logs')" to="/studio/audit-logs?tab=email" class="myflo-btn-secondary !text-xs">
          View Email Logs &rarr;
        </RouterLink>
        <button type="button" @click="startCreateNew" class="myflo-btn-primary !text-xs">
          <Plus class="h-4 w-4" />
          New Share Template
        </button>
      </div>
    </div>

    <div v-if="loading" class="py-12 text-center text-xs text-[#4B6359]">Loading email templates...</div>

    <div v-else class="grid gap-6 lg:grid-cols-12 items-start">
      <!-- Gene - Dec 17, 2026: Left Template List -->
      <div class="lg:col-span-4 space-y-2.5">
        <div
          v-for="tpl in templates"
          :key="tpl.id"
          @click="selectTemplate(tpl)"
          class="cursor-pointer rounded-2xl border p-4 transition"
          :class="selectedId === tpl.id && !creatingNew
            ? 'border-[#0A8F5C] bg-[#ECF7F1]/70 shadow-sm dark:border-[#52B667] dark:bg-[#173026]/70'
            : 'border-[#E2EDE7] bg-white hover:border-[#0A8F5C]/50 dark:border-[#1E332B] dark:bg-[#121F1A]'"
        >
          <div class="flex items-start justify-between gap-2">
            <div class="min-w-0">
              <div class="font-bold text-sm text-[#10221B] dark:text-[#EDF5F0] truncate">{{ tpl.name }}</div>
              <div class="mt-0.5 font-mono text-[11px] text-[#4B6359] dark:text-[#98B3A7]">{{ tpl.template_key }}</div>
            </div>
            <div class="flex flex-wrap justify-end gap-1 shrink-0">
              <span
                class="rounded-full px-2 py-0.5 text-[10px] font-bold uppercase"
                :class="tpl.is_builtin
                  ? 'bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#52B667]'
                  : 'bg-blue-100 text-blue-800 dark:bg-blue-950 dark:text-blue-200'"
              >
                {{ tpl.is_builtin ? 'Built-in' : 'Custom' }}
              </span>
              <span
                v-if="tpl.is_default"
                class="rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-bold uppercase text-amber-800 dark:bg-amber-950 dark:text-amber-300"
              >
                Default
              </span>
              <span
                v-if="!tpl.is_active"
                class="rounded-full bg-slate-200 px-2 py-0.5 text-[10px] font-bold uppercase text-slate-700 dark:bg-slate-800 dark:text-slate-300"
              >
                Inactive
              </span>
            </div>
          </div>
          <p v-if="tpl.description" class="mt-2 text-xs text-[#4B6359] dark:text-[#98B3A7] line-clamp-2">
            {{ tpl.description }}
          </p>
          <div class="mt-2 text-[10px] font-semibold uppercase tracking-wide text-[#4B6359] dark:text-[#98B3A7]">
            Category: {{ tpl.category.replace('_', ' ') }}
          </div>
        </div>
      </div>

      <!-- Gene - Dec 17, 2026: Right Editor + Live Preview -->
      <div class="lg:col-span-8 space-y-5">
        <form
          @submit.prevent="saveTemplate"
          class="rounded-2xl border border-[#E2EDE7] bg-white p-5 space-y-4 text-xs dark:border-[#1E332B] dark:bg-[#121F1A]"
        >
          <div class="flex flex-wrap items-center justify-between gap-2 border-b border-[#E2EDE7] pb-3 dark:border-[#1E332B]">
            <div>
              <h2 class="text-base font-bold text-[#10221B] dark:text-[#EDF5F0]">
                {{ creatingNew ? 'Create Custom Document-Share Template' : form.name || 'Edit Template' }}
              </h2>
              <p class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
                Category: <span class="font-mono font-semibold">{{ form.category }}</span>
                <template v-if="!creatingNew && selectedTemplate">
                  &bull; Key: <span class="font-mono font-semibold">{{ selectedTemplate.template_key }}</span>
                </template>
              </p>
            </div>
            <div class="flex flex-wrap items-center gap-2">
              <!-- Gene - Dec 22, 2026: Open per-record audit history drawer for selected email template -->
              <!-- Gene - Dec, 22, 2026: Swap header utility buttons for icon buttons with tooltips -->
              <!--
              <button
                v-if="!creatingNew && selectedTemplate"
                type="button"
                @click="showHistory = true"
                class="myflo-btn-secondary !text-xs"
              >
                <History class="h-3.5 w-3.5" />
                History
              </button>
              <button
                v-if="!creatingNew && selectedTemplate?.is_builtin"
                type="button"
                @click="resetToDefault"
                :disabled="saving"
                class="myflo-btn-secondary !text-xs"
              >
                <RotateCcw class="h-3.5 w-3.5" />
                Reset to Default
              </button>
              <button
                v-if="!creatingNew && selectedTemplate && !selectedTemplate.is_builtin"
                type="button"
                @click="deleteCurrentTemplate"
                :disabled="saving"
                class="rounded-xl border border-red-200 bg-red-50 px-3 py-1.5 font-semibold text-red-700 hover:bg-red-100 dark:border-red-900 dark:bg-red-950/40 dark:text-red-300"
              >
                Delete
              </button>
              -->
              <ActionIconButton
                v-if="!creatingNew && selectedTemplate"
                size="md"
                variant="neutral"
                tooltip="View audit history"
                @click="showHistory = true"
              >
                <History class="h-4 w-4" :stroke-width="1.85" />
              </ActionIconButton>
              <ActionIconButton
                v-if="!creatingNew && selectedTemplate?.is_builtin"
                size="md"
                variant="warning"
                :disabled="saving"
                tooltip="Reset to built-in default"
                @click="resetToDefault"
              >
                <RotateCcw class="h-4 w-4" :stroke-width="1.85" />
              </ActionIconButton>
              <ActionIconButton
                v-if="!creatingNew && selectedTemplate && !selectedTemplate.is_builtin"
                size="md"
                variant="danger"
                :disabled="saving"
                tooltip="Delete email template"
                @click="deleteCurrentTemplate"
              >
                <Trash2 class="h-4 w-4" :stroke-width="1.85" />
              </ActionIconButton>
              <button type="submit" :disabled="saving" class="myflo-btn-primary !text-xs">
                <Save class="h-3.5 w-3.5" />
                {{ saving ? 'Saving...' : creatingNew ? 'Create Template' : 'Save Changes' }}
              </button>
            </div>
          </div>

          <div class="grid gap-3 sm:grid-cols-2">
            <div>
              <label class="block font-semibold mb-1">Template Name</label>
              <input
                v-model="form.name"
                type="text"
                required
                maxlength="120"
                class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]"
              />
            </div>
            <div>
              <label class="block font-semibold mb-1">Accent Color</label>
              <div class="flex items-center gap-2">
                <input
                  v-model="form.accent_color"
                  type="color"
                  class="h-9 w-12 cursor-pointer rounded-lg border border-[#DCEAE2] bg-transparent p-0.5 dark:border-[#1E332B]"
                />
                <input
                  v-model="form.accent_color"
                  type="text"
                  pattern="^#[0-9A-Fa-f]{6}$"
                  placeholder="#0A8F5C"
                  class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 font-mono dark:border-[#1E332B] dark:bg-[#0B1411]"
                />
              </div>
            </div>
          </div>

          <div>
            <label class="block font-semibold mb-1">Description</label>
            <input
              v-model="form.description"
              type="text"
              maxlength="300"
              placeholder="Brief note explaining when this template is used"
              class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]"
            />
          </div>

          <div class="grid gap-3 sm:grid-cols-2">
            <div>
              <label class="block font-semibold mb-1">Subject Template</label>
              <input
                v-model="form.subject_template"
                type="text"
                required
                maxlength="200"
                @focus="activeField = 'subject_template'"
                class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]"
              />
            </div>
            <div>
              <label class="block font-semibold mb-1">Banner Heading</label>
              <input
                v-model="form.heading_template"
                type="text"
                maxlength="200"
                @focus="activeField = 'heading_template'"
                class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]"
              />
            </div>
          </div>

          <div class="grid gap-3 sm:grid-cols-2">
            <div>
              <label class="block font-semibold mb-1">CTA Button Label</label>
              <input
                v-model="form.cta_label"
                type="text"
                maxlength="80"
                placeholder="Open Guide"
                @focus="activeField = 'cta_label'"
                class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]"
              />
            </div>
            <div>
              <label class="block font-semibold mb-1">Custom Footer Text (optional)</label>
              <input
                v-model="form.footer_text"
                type="text"
                maxlength="300"
                placeholder="Leave blank for default support footer"
                @focus="activeField = 'footer_text'"
                class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]"
              />
            </div>
          </div>

          <!-- Gene - Dec 17, 2026: Placeholder chips -->
          <div>
            <div class="mb-1.5 flex items-center justify-between">
              <span class="font-semibold">Available Variables (click to insert into {{ activeFieldLabel }})</span>
            </div>
            <div class="flex flex-wrap gap-1.5">
              <button
                v-for="v in activeVariables"
                :key="v.key"
                type="button"
                @click="insertPlaceholder(v.key)"
                :title="`${v.label} (example: ${v.example})`"
                class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2 py-1 font-mono text-[11px] font-semibold text-[#0A8F5C] hover:bg-[#ECF7F1] dark:border-[#1E332B] dark:bg-[#0B1411] dark:text-[#52B667]"
              >
                &#123;&#123;{{ v.key }}&#125;&#125;
              </button>
            </div>
          </div>

          <div>
            <label class="block font-semibold mb-1">Body Text (plain paragraphs; double newline starts a new paragraph)</label>
            <textarea
              v-model="form.body_text"
              rows="5"
              required
              maxlength="5000"
              @focus="activeField = 'body_text'"
              class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 font-mono text-xs dark:border-[#1E332B] dark:bg-[#0B1411]"
            />
          </div>

          <div class="flex flex-wrap items-center gap-6">
            <label class="inline-flex items-center gap-2 font-semibold cursor-pointer">
              <input v-model="form.is_default" type="checkbox" class="rounded border-[#DCEAE2] text-[#0A8F5C]" />
              Default for {{ form.category.replace('_', ' ') }}
            </label>
            <label class="inline-flex items-center gap-2 font-semibold cursor-pointer">
              <input v-model="form.is_active" type="checkbox" class="rounded border-[#DCEAE2] text-[#0A8F5C]" />
              Active
            </label>
          </div>
        </form>

        <!-- Gene - Dec 17, 2026: Test Send Strip -->
        <!-- Gene - Dec, 17, 2026: Guard test send when email is disabled/unconfigured and warn on Resend sandbox -->
        <!--
        <div
          v-if="!creatingNew && selectedTemplate"
          class="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[#E2EDE7] bg-white p-4 text-xs dark:border-[#1E332B] dark:bg-[#121F1A]"
        >
          <div class="font-semibold text-[#10221B] dark:text-[#EDF5F0]">
            Send Test Preview Email
            <span class="block text-[11px] font-normal text-[#4B6359] dark:text-[#98B3A7]">
              Uses sample placeholder values and records the result in Email Logs.
            </span>
          </div>
          <div class="flex flex-1 min-w-[260px] max-w-md items-center gap-2">
            <input
              v-model="testEmailTo"
              type="email"
              placeholder="recipient@example.com"
              class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-1.5 dark:border-[#1E332B] dark:bg-[#0B1411]"
            />
            <button
              type="button"
              @click="sendTemplateTest"
              :disabled="sendingTest || !testEmailTo.trim()"
              class="myflo-btn-secondary !text-xs shrink-0"
            >
              <Mail class="h-3.5 w-3.5" />
              {{ sendingTest ? 'Sending...' : 'Send Test' }}
            </button>
          </div>
        </div>
        -->
        <div
          v-if="!creatingNew && selectedTemplate"
          class="rounded-2xl border border-[#E2EDE7] bg-white p-4 space-y-3 text-xs dark:border-[#1E332B] dark:bg-[#121F1A]"
        >
          <div class="flex flex-wrap items-center justify-between gap-3">
            <div class="font-semibold text-[#10221B] dark:text-[#EDF5F0]">
              Send Test Preview Email
              <span class="block text-[11px] font-normal text-[#4B6359] dark:text-[#98B3A7]">
                Uses sample placeholder values and records the result in Email Logs.
              </span>
            </div>
            <div class="flex flex-1 min-w-[260px] max-w-md items-center gap-2">
              <input
                v-model="testEmailTo"
                type="email"
                placeholder="recipient@example.com"
                class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-1.5 dark:border-[#1E332B] dark:bg-[#0B1411]"
              />
              <button
                type="button"
                @click="sendTemplateTest"
                :disabled="sendingTest || !testEmailTo.trim() || !emailReady"
                class="myflo-btn-secondary !text-xs shrink-0 disabled:opacity-50"
              >
                <Mail class="h-3.5 w-3.5" />
                {{ sendingTest ? 'Sending...' : 'Send Test' }}
              </button>
            </div>
          </div>
          <div
            v-if="!emailReady"
            class="rounded-xl border border-amber-300 bg-amber-50 px-3 py-2 text-[11px] text-amber-900 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-200"
          >
            {{
              runtime.capabilities.email_enabled === false
                ? 'Email sending is currently disabled in Studio Settings.'
                : 'Email is not configured yet. Configure an email provider in Studio Settings before sending tests.'
            }}
          </div>
          <div
            v-else-if="emailSandbox"
            class="rounded-xl border border-amber-300 bg-amber-50 px-3 py-2 text-[11px] text-amber-900 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-200"
          >
            Resend's <code class="font-mono">@resend.dev</code> test sender only delivers to your own Resend account email. Verify a domain in Studio Settings to email other recipients.
          </div>
        </div>

        <!-- Gene - Dec 17, 2026: Live Preview -->
        <div class="rounded-2xl border border-[#E2EDE7] bg-white p-5 space-y-3 text-xs dark:border-[#1E332B] dark:bg-[#121F1A]">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <div>
              <div class="font-bold text-sm text-[#10221B] dark:text-[#EDF5F0]">Live Email Preview</div>
              <div class="mt-0.5 text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
                <strong>Subject:</strong> {{ preview.subject || '(empty)' }}
              </div>
            </div>
            <div class="flex items-center gap-1 rounded-xl border border-[#DCEAE2] p-0.5 dark:border-[#1E332B]">
              <button
                type="button"
                @click="previewMode = 'html'"
                class="rounded-lg px-2.5 py-1 text-[11px] font-semibold"
                :class="previewMode === 'html' ? 'bg-[#0A8F5C] text-white' : 'text-[#4B6359] dark:text-[#98B3A7]'"
              >
                HTML
              </button>
              <button
                type="button"
                @click="previewMode = 'plain'"
                class="rounded-lg px-2.5 py-1 text-[11px] font-semibold"
                :class="previewMode === 'plain' ? 'bg-[#0A8F5C] text-white' : 'text-[#4B6359] dark:text-[#98B3A7]'"
              >
                Plain Text
              </button>
            </div>
          </div>

          <iframe
            v-if="previewMode === 'html'"
            :srcdoc="preview.html"
            sandbox=""
            title="Live email template HTML preview"
            class="w-full h-[460px] rounded-xl border border-[#DCEAE2] bg-white dark:border-[#1E332B]"
          />
          <pre
            v-else
            class="whitespace-pre-wrap rounded-xl border border-[#DCEAE2] bg-[#F6FAF8] p-4 font-mono text-[11px] text-[#10221B] dark:border-[#1E332B] dark:bg-[#0B1411] dark:text-[#EDF5F0]"
          >{{ preview.plain }}</pre>
        </div>
      </div>
    </div>

    <!-- Gene - Dec 22, 2026: Per-record audit history drawer for email templates -->
    <RecordHistoryDrawer
      :open="showHistory && Boolean(selectedTemplate)"
      entity-type="email_template"
      :entity-id="selectedTemplate?.id || ''"
      :title="selectedTemplate?.name || ''"
      :subtitle="selectedTemplate?.template_key || ''"
      @close="showHistory = false"
    />
  </div>
</template>

<script setup>
// Gene - Dec 17, 2026: Email template manager with variable insertion, sandboxed HTML preview, and test sending
// import { History, Mail, Plus, RotateCcw, Save } from 'lucide-vue-next'
// Gene - Dec, 22, 2026: Add Trash2 icon and tooltip button for email template actions
import { History, Mail, Plus, RotateCcw, Save, Trash2 } from 'lucide-vue-next'
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import ActionIconButton from '@/components/shared/ActionIconButton.vue'
// Gene - Dec 22, 2026: Reusable per-record audit history drawer
import RecordHistoryDrawer from '@/components/shared/RecordHistoryDrawer.vue'
import { apiRequest } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
// Gene - Dec, 17, 2026: Check runtime email readiness and Resend sandbox state
import { useRuntimeStore } from '@/stores/runtime'
import { useUiStore } from '@/stores/ui'

const auth = useAuthStore()
const runtime = useRuntimeStore()
const ui = useUiStore()

const emailReady = computed(() => !runtime.loaded || Boolean(runtime.capabilities.email_configured))
const emailSandbox = computed(() =>
  Boolean(runtime.loaded && runtime.capabilities.email_configured && runtime.capabilities.email_sandbox)
)

const loading = ref(true)
const saving = ref(false)
const sendingTest = ref(false)
const creatingNew = ref(false)
const previewMode = ref('html')
const templates = ref([])
const variablesMap = ref({})
const selectedId = ref(null)
const activeField = ref('body_text')
const testEmailTo = ref('')
// Gene - Dec 22, 2026: Toggle per-record audit history drawer
const showHistory = ref(false)

const form = reactive({
  category: 'document_share',
  name: '',
  description: '',
  subject_template: '',
  heading_template: '',
  body_text: '',
  cta_label: '',
  accent_color: '#0A8F5C',
  footer_text: '',
  is_default: false,
  is_active: true
})

const preview = reactive({
  subject: '',
  html: '',
  plain: ''
})

const selectedTemplate = computed(() => templates.value.find((t) => t.id === selectedId.value) || null)
const activeVariables = computed(() => variablesMap.value[form.category] || [])
const activeFieldLabel = computed(() => {
  const labels = {
    subject_template: 'Subject',
    heading_template: 'Heading',
    cta_label: 'CTA Label',
    footer_text: 'Footer',
    body_text: 'Body Text'
  }
  return labels[activeField.value] || 'Body Text'
})

let previewDebounce = null

function applyToForm(tpl) {
  form.category = tpl.category
  form.name = tpl.name
  form.description = tpl.description || ''
  form.subject_template = tpl.subject_template || ''
  form.heading_template = tpl.heading_template || ''
  form.body_text = tpl.body_text || ''
  form.cta_label = tpl.cta_label || ''
  form.accent_color = tpl.accent_color || '#0A8F5C'
  form.footer_text = tpl.footer_text || ''
  form.is_default = Boolean(tpl.is_default)
  form.is_active = Boolean(tpl.is_active)
}

function selectTemplate(tpl) {
  creatingNew.value = false
  selectedId.value = tpl.id
  applyToForm(tpl)
  refreshPreview()
}

function startCreateNew() {
  creatingNew.value = true
  selectedId.value = null
  applyToForm({
    category: 'document_share',
    name: '',
    description: '',
    subject_template: '{{article_title}} - {{site_name}}',
    heading_template: '{{article_title}}',
    body_text: '{{sender_name}} shared a guide with you from {{site_name}}.',
    cta_label: 'Open Guide',
    accent_color: '#0A8F5C',
    footer_text: '',
    is_default: false,
    is_active: true
  })
  refreshPreview()
}

function insertPlaceholder(varKey) {
  const field = activeField.value in form ? activeField.value : 'body_text'
  const current = String(form[field] || '')
  const token = `{{${varKey}}}`
  form[field] = current && !current.endsWith(' ') && !current.endsWith('\n') ? `${current} ${token}` : `${current}${token}`
}

async function refreshPreview() {
  if (!/^#[0-9A-Fa-f]{6}$/.test(String(form.accent_color || '').trim())) return
  try {
    const res = await apiRequest('/api/v1/email-templates/preview', {
      method: 'POST',
      body: {
        category: form.category,
        subject_template: form.subject_template,
        heading_template: form.heading_template,
        body_text: form.body_text,
        cta_label: form.cta_label,
        accent_color: form.accent_color,
        footer_text: form.footer_text
      }
    })
    preview.subject = res.subject || ''
    preview.html = res.html || ''
    preview.plain = res.plain || ''
  } catch {
    // Gene - Dec 17, 2026: Ignore transient preview validation errors while typing
  }
}

async function loadData(preferId = null) {
  loading.value = true
  try {
    const [tplRes, varRes] = await Promise.all([
      apiRequest('/api/v1/email-templates'),
      apiRequest('/api/v1/email-templates/variables')
    ])
    templates.value = tplRes.items || []
    variablesMap.value = varRes.variables || {}
    if (templates.value.length > 0) {
      const target = (preferId && templates.value.find((t) => t.id === preferId)) || templates.value[0]
      selectTemplate(target)
    }
  } catch (err) {
    ui.notify(err.message || 'Failed to load email templates', 'error')
  } finally {
    loading.value = false
  }
}

async function saveTemplate() {
  saving.value = true
  try {
    if (creatingNew.value) {
      const created = await apiRequest('/api/v1/email-templates', {
        method: 'POST',
        body: { ...form }
      })
      ui.notify('Email template created')
      creatingNew.value = false
      await loadData(created.id)
    } else if (selectedTemplate.value) {
      const updated = await apiRequest(`/api/v1/email-templates/${selectedTemplate.value.id}`, {
        method: 'PATCH',
        body: {
          name: form.name,
          description: form.description,
          subject_template: form.subject_template,
          heading_template: form.heading_template,
          body_text: form.body_text,
          cta_label: form.cta_label,
          accent_color: form.accent_color,
          footer_text: form.footer_text,
          is_default: form.is_default,
          is_active: form.is_active
        }
      })
      ui.notify('Email template saved')
      await loadData(updated.id)
    }
  } catch (err) {
    ui.notify(err.message || 'Failed to save email template', 'error')
  } finally {
    saving.value = false
  }
}

async function resetToDefault() {
  if (!selectedTemplate.value) return
  if (!window.confirm(`Reset "${selectedTemplate.value.name}" back to its built-in default content?`)) return
  saving.value = true
  try {
    const reset = await apiRequest(`/api/v1/email-templates/${selectedTemplate.value.id}/reset`, { method: 'POST' })
    ui.notify('Template reset to default')
    await loadData(reset.id)
  } catch (err) {
    ui.notify(err.message || 'Failed to reset template', 'error')
  } finally {
    saving.value = false
  }
}

async function deleteCurrentTemplate() {
  if (!selectedTemplate.value || selectedTemplate.value.is_builtin) return
  if (!window.confirm(`Delete custom template "${selectedTemplate.value.name}"?`)) return
  saving.value = true
  try {
    await apiRequest(`/api/v1/email-templates/${selectedTemplate.value.id}`, { method: 'DELETE' })
    ui.notify('Custom template deleted')
    await loadData()
  } catch (err) {
    ui.notify(err.message || 'Failed to delete template', 'error')
  } finally {
    saving.value = false
  }
}

async function sendTemplateTest() {
  if (!selectedTemplate.value || !testEmailTo.value.trim()) return
  sendingTest.value = true
  try {
    const res = await apiRequest(`/api/v1/email-templates/${selectedTemplate.value.id}/test-send`, {
      method: 'POST',
      body: { to_email: testEmailTo.value.trim() },
      timeoutMs: 30000
    })
    // ui.notify(`Test preview emailed to ${res.sent_to}`)
    // Gene - Dec, 17, 2026: Include active provider and sender in template test confirmation
    // Gene - Dec 18, 2026: Include Gmail label in template test confirmation
    const providerLabels = { gmail: 'Gmail', resend: 'Resend', mandrill: 'Mandrill', mailchannels: 'MailChannels', smtp: 'SMTP' }
    const viaLabel = res.provider ? (providerLabels[res.provider] || res.provider) : ''
    const senderInfo = viaLabel ? ` via ${viaLabel}${res.from_email ? ` (${res.from_email})` : ''}` : ''
    ui.notify(`Test preview emailed to ${res.sent_to}${senderInfo}`)
  } catch (err) {
    ui.notify(err.message || 'Failed to send test preview', 'error')
  } finally {
    sendingTest.value = false
  }
}

watch(
  () => [
    form.category,
    form.subject_template,
    form.heading_template,
    form.body_text,
    form.cta_label,
    form.accent_color,
    form.footer_text
  ],
  () => {
    clearTimeout(previewDebounce)
    previewDebounce = setTimeout(() => refreshPreview(), 300)
  }
)

onMounted(() => {
  if (auth.user?.email && auth.user.email.includes('@')) {
    testEmailTo.value = auth.user.email
  }
  loadData()
})

onBeforeUnmount(() => {
  clearTimeout(previewDebounce)
})
</script>
