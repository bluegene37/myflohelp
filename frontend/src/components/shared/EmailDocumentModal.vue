<!-- Gene - Dec, 17, 2026: Popup modal to email a Help Center document link to comma-separated recipients -->
<template>
  <Teleport to="body">
    <div
      class="fixed inset-0 z-[75] flex items-center justify-center bg-black/55 p-4 backdrop-blur-sm"
      @click.self="closeModal"
    >
      <div role="dialog" aria-modal="true" aria-label="Email Document Link" class="flex max-h-[90vh] w-full max-w-lg flex-col overflow-hidden rounded-2xl border border-[#DCEAE2] bg-white shadow-2xl dark:border-[#1E332B] dark:bg-[#121F1A]">
        <div class="flex items-start justify-between gap-3 border-b border-[#E2EDE7] px-5 py-3.5 dark:border-[#1E332B]">
          <div class="min-w-0">
            <h3 class="flex items-center gap-2 text-base font-bold text-[#10221B] dark:text-[#EDF5F0]">
              <Mail class="h-4 w-4 shrink-0 text-[#0A8F5C]" />
              Email Document Link
            </h3>
            <p class="mt-0.5 truncate text-xs text-[#4B6359] dark:text-[#98B3A7]">
              {{ article.title }}
            </p>
          </div>
          <button
            type="button"
            :disabled="sending"
            @click="closeModal"
            class="rounded-lg p-1.5 text-[#4B6359] hover:bg-[#ECF7F1] disabled:opacity-50 dark:text-[#98B3A7]"
            aria-label="Close"
          >
            <X class="h-4 w-4" />
          </button>
        </div>

        <form @submit.prevent="submit" class="overflow-y-auto p-5 space-y-4 text-xs">
          <div class="flex items-center justify-between gap-2 rounded-xl border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]">
            <span class="truncate font-mono text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
              {{ docUrl }}
            </span>
            <button
              type="button"
              @click="copyLink"
              class="shrink-0 inline-flex items-center gap-1 rounded-md border border-[#DCEAE2] bg-white px-2 py-1 text-[11px] font-semibold text-[#0A8F5C] hover:bg-[#ECF7F1] dark:border-[#1E332B] dark:bg-[#121F1A]"
            >
              <Check v-if="copied" class="h-3 w-3" />
              <Copy v-else class="h-3 w-3" />
              {{ copied ? 'Copied' : 'Copy Link' }}
            </button>
          </div>

          <div
            v-if="isRestricted"
            class="rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs text-amber-900 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-200"
          >
            This guide is <strong>{{ accessLabel }}</strong>. Recipients will need a staff account with access to open it.
          </div>

          <div
            v-if="runtime.loaded && !runtime.capabilities.email_configured"
            class="rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs text-amber-900 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-200"
          >
            {{
              runtime.capabilities.email_enabled === false
                ? 'Email sending is currently disabled in Studio Settings.'
                : /* 'Email (SMTP) is not configured yet. Ask an admin to set it up in Studio Settings.' */
                  'Email is not configured yet. Ask an admin to set it up in Studio Settings.'
            }}
          </div>

          <!-- Gene - Dec, 17, 2026: Warn when Resend uses @resend.dev test sender -->
          <div
            v-if="runtime.loaded && runtime.capabilities.email_configured && runtime.capabilities.email_sandbox"
            class="rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs text-amber-900 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-200"
          >
            Resend's <code class="font-mono">@resend.dev</code> test sender only delivers to your own Resend account email. Other recipients will be rejected until a verified domain is set in Studio Settings.
          </div>

          <div>
            <label class="block font-semibold mb-1">
              Recipient Emails (separate multiple emails with commas)
            </label>
            <textarea
              v-model="recipients"
              rows="2"
              required
              placeholder="alice@example.com, bob@example.com"
              class="w-full rounded-xl border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 text-xs focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#0B1411]"
            />
            <div class="mt-1 flex flex-wrap items-center justify-between gap-2 text-[11px]">
              <span v-if="parsed.invalid.length" class="text-red-600 dark:text-red-400">
                Invalid: {{ parsed.invalid.slice(0, 3).join(', ') }}{{ parsed.invalid.length > 3 ? '...' : '' }}
              </span>
              <span v-else-if="parsed.valid.length > 20" class="text-red-600 dark:text-red-400">
                Too many recipients ({{ parsed.valid.length }}/20 max).
              </span>
              <span v-else class="text-[#4B6359] dark:text-[#98B3A7]">
                {{ parsed.valid.length }} recipient{{ parsed.valid.length === 1 ? '' : 's' }} ready (sent individually).
              </span>
            </div>
          </div>

          <div v-if="shareTemplates.length > 1">
            <label class="block font-semibold mb-1">Email Template</label>
            <select
              v-model="selectedTemplateKey"
              class="w-full rounded-xl border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 text-xs focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#0B1411]"
            >
              <option v-for="tpl in shareTemplates" :key="tpl.template_key" :value="tpl.template_key">
                {{ tpl.name }}{{ tpl.is_default ? ' (Default)' : '' }}
              </option>
            </select>
          </div>

          <!-- Gene - Dec, 17, 2026: Keep subject optional so template subject and saved site name apply -->
          <!--
          <div>
            <label class="block font-semibold mb-1">Subject</label>
            <input
              v-model="subject"
              type="text"
              maxlength="200"
              class="w-full rounded-xl border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 text-xs focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#0B1411]"
            />
          </div>
          -->
          <div>
            <label class="block font-semibold mb-1">Subject (optional)</label>
            <input
              v-model="subject"
              type="text"
              maxlength="200"
              :placeholder="subjectPlaceholder"
              class="w-full rounded-xl border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 text-xs focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#0B1411]"
            />
          </div>

          <div>
            <label class="block font-semibold mb-1">Message (optional)</label>
            <textarea
              v-model="message"
              rows="3"
              maxlength="2000"
              placeholder="Add a short note for the recipients..."
              class="w-full rounded-xl border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 text-xs focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#0B1411]"
            />
          </div>

          <div v-if="errorMsg" class="rounded-xl bg-red-50 p-3 text-xs text-red-700 dark:bg-red-950/50 dark:text-red-300">
            {{ errorMsg }}
          </div>

          <div class="flex justify-end gap-2 pt-1">
            <button type="button" :disabled="sending" @click="closeModal" class="myflo-btn-secondary !text-xs">
              Cancel
            </button>
            <button
              type="submit"
              :disabled="!canSubmit"
              class="myflo-btn-primary !text-xs"
            >
              <Mail class="h-3.5 w-3.5" />
              {{ sending ? 'Sending...' : 'Send Email' }}
            </button>
          </div>
        </form>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
// Gene - Dec, 17, 2026: Comma-separated recipient parser and document email submission
import { Check, Copy, Mail, X } from 'lucide-vue-next'
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { apiRequest } from '@/services/api'
import { useRuntimeStore } from '@/stores/runtime'
import { useUiStore } from '@/stores/ui'

const EMAIL_RE = /^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]{1,64}@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+$/

const props = defineProps({
  article: { type: Object, required: true }
})
const emit = defineEmits(['close'])

const runtime = useRuntimeStore()
const ui = useUiStore()

const recipients = ref('')
// const subject = ref(`${props.article.title || 'Help Guide'} - myFLO Help Center`)
// Gene - Dec, 17, 2026: Leave subject blank by default so template subject and site_name apply
const subject = ref('')
const message = ref('')
// Gene - Dec 17, 2026: Optional share email template selector
const shareTemplates = ref([])
const selectedTemplateKey = ref('')
const sending = ref(false)
const errorMsg = ref('')
const copied = ref(false)
let copyTimer = null

const subjectPlaceholder = computed(() => {
  const siteName = String(runtime.site?.name || '').trim() || 'myFLO Help Center'
  return `${props.article.title || 'Help Guide'} - ${siteName} (blank uses template default)`
})

// const docUrl = computed(() => {
//   const path = `/docs/${props.article.slug || ''}`
//   if (typeof window !== 'undefined' && window.location?.origin) {
//     return `${window.location.origin}${path}`
//   }
//   return path
// })
// Gene - Dec, 17, 2026: Prefer configured public_base_url from Settings before browser origin
const docUrl = computed(() => {
  const path = `/docs/${props.article.slug || ''}`
  const configuredBase = String(runtime.site?.public_base_url || '').trim().replace(/\/+$/, '')
  if (configuredBase) {
    return `${configuredBase}${path}`
  }
  if (typeof window !== 'undefined' && window.location?.origin) {
    return `${window.location.origin}${path}`
  }
  return path
})

const isRestricted = computed(() => props.article.audience !== 'public' || props.article.status !== 'published')
const accessLabel = computed(() => {
  if (props.article.audience && props.article.audience !== 'public') return `${props.article.audience} only`
  return props.article.status || 'unpublished'
})

const parsed = computed(() => {
  const parts = String(recipients.value || '')
    .split(/[,;\n\r]+/)
    .map((s) => s.trim())
    .filter(Boolean)
  const valid = []
  const invalid = []
  const seen = new Set()
  for (const part of parts) {
    if (part.length <= 254 && !part.includes('..') && EMAIL_RE.test(part)) {
      const lower = part.toLowerCase()
      if (!seen.has(lower)) {
        seen.add(lower)
        valid.push(lower)
      }
    } else if (!invalid.includes(part)) {
      invalid.push(part)
    }
  }
  return { valid, invalid }
})

const emailEnabled = computed(() => !runtime.loaded || runtime.capabilities.email_configured)
const canSubmit = computed(
  () =>
    !sending.value &&
    emailEnabled.value &&
    parsed.value.valid.length > 0 &&
    parsed.value.valid.length <= 20 &&
    parsed.value.invalid.length === 0
)

function closeModal() {
  if (!sending.value) emit('close')
}

async function copyLink() {
  try {
    await navigator.clipboard.writeText(docUrl.value)
    copied.value = true
    ui.notify('Guide link copied')
    clearTimeout(copyTimer)
    copyTimer = setTimeout(() => {
      copied.value = false
    }, 2000)
  } catch {
    ui.notify('Could not copy link', 'error')
  }
}

async function submit() {
  errorMsg.value = ''
  sending.value = true
  try {
    const slugOrId = props.article.slug || props.article.id
    const body = {
      recipients: recipients.value,
      // subject: subject.value,
      // Gene - Dec, 17, 2026: Send null when blank so selected template subject_template runs
      subject: subject.value.trim() || null,
      message: message.value
    }
    if (selectedTemplateKey.value) {
      body.template_key = selectedTemplateKey.value
    }
    const res = await apiRequest(`/api/v1/articles/${encodeURIComponent(slugOrId)}/email`, {
      method: 'POST',
      body,
      timeoutMs: 30000
    })
    if (res.failed && res.failed.length > 0) {
      recipients.value = res.failed.map((f) => f.email).join(', ')
      const failSummary = res.failed.map((f) => `${f.email} (${f.error})`).join('; ')
      errorMsg.value = `Sent to ${res.sent_to?.length || 0}, failed for: ${failSummary}`
      ui.notify(`Sent to ${res.sent_to?.length || 0}, failed for ${res.failed.length}`, 'error')
      return
    }
    // ui.notify(`Guide emailed to ${res.count || parsed.value.valid.length} recipient(s)`)
    // Gene - Dec, 17, 2026: Show active provider in document share confirmation
    // Gene - Dec 18, 2026: Include Gmail label in document share confirmation
    const providerLabels = { gmail: 'Gmail', resend: 'Resend', mandrill: 'Mandrill', mailchannels: 'MailChannels', smtp: 'SMTP' }
    const viaLabel = res.provider ? (providerLabels[res.provider] || res.provider) : ''
    ui.notify(`Guide emailed to ${res.count || parsed.value.valid.length} recipient(s)${viaLabel ? ` via ${viaLabel}` : ''}`)
    emit('close')
  } catch (err) {
    errorMsg.value = err.message || 'Failed to send email'
  } finally {
    sending.value = false
  }
}

function handleEscape(e) {
  if (e.key === 'Escape') closeModal()
}

onMounted(async () => {
  window.addEventListener('keydown', handleEscape)
  try {
    const res = await apiRequest('/api/v1/email-templates?category=document_share&active_only=true')
    const items = res.items || []
    shareTemplates.value = items
    const def = items.find((t) => t.is_default) || items[0]
    if (def) selectedTemplateKey.value = def.template_key
  } catch {
    // Gene - Dec 17, 2026: Fall back gracefully to server default template if template fetch fails
  }
})
onBeforeUnmount(() => {
  clearTimeout(copyTimer)
  window.removeEventListener('keydown', handleEscape)
})
</script>
