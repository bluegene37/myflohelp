<!-- Gene - Dec 22, 2026: Full article editor with TipTap WYSIWYG, screen-key tagging, and revisions -->
<template>
  <div class="space-y-5">
    <!-- Top Action Bar -->
    <div class="flex flex-wrap items-center justify-between gap-3">
      <div class="flex flex-wrap items-center gap-3">
        <RouterLink to="/studio/articles" class="myflo-btn-secondary !px-2.5 !py-1.5 !text-xs">&larr; Back</RouterLink>
        <h1 class="text-xl font-extrabold text-[#10221B] dark:text-[#EDF5F0]">
          {{ isEdit ? 'Edit Guide' : 'Create New Guide' }}
        </h1>
        <!-- Gene - Dec, 25, 2026: show unsaved dirty badge and local autosave status -->
        <span
          v-if="isDirty"
          class="rounded-full bg-amber-100 px-2.5 py-0.5 text-[11px] font-bold text-amber-800 dark:bg-amber-950/60 dark:text-amber-300"
        >
          Unsaved changes
        </span>
        <span
          v-if="lastAutosavedAt"
          class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]"
        >
          Draft backed up locally at {{ lastAutosavedAt }}
        </span>
      </div>

      <div class="flex flex-wrap items-center gap-2">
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
        <button v-if="canPublish" type="button" :disabled="saving" @click="saveArticle('published')" class="myflo-btn-primary !text-xs">
          <Send class="h-3.5 w-3.5" />
          Save &amp; Publish
        </button>
      </div>
    </div>

    <!-- Gene - Dec, 25, 2026: local unsaved draft recovery banner -->
    <div
      v-if="recoverableDraft"
      role="status"
      class="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-sky-200 bg-sky-50 px-4 py-3 text-xs text-sky-900 dark:border-sky-900/60 dark:bg-sky-950/40 dark:text-sky-100"
    >
      <div>
        <strong>Unsaved local draft found</strong>
        <span v-if="recoverableDraft.savedAt"> (saved {{ recoverableDraft.savedAt }})</span>.
        Restore it into the editor or discard it.
      </div>
      <div class="flex items-center gap-2">
        <button type="button" @click="restoreLocalDraft" class="myflo-btn-primary !px-3 !py-1 !text-xs">Restore Draft</button>
        <button type="button" @click="discardLocalDraft" class="myflo-btn-secondary !px-3 !py-1 !text-xs">Discard</button>
      </div>
    </div>

    <!-- Gene - Dec, 25, 2026: 409 optimistic edit conflict banner with reload or explicit overwrite -->
    <div
      v-if="conflictError"
      role="alert"
      class="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-red-300 bg-red-50 px-4 py-3 text-xs text-red-900 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-200"
    >
      <div class="min-w-0 flex-1">
        <strong>Save conflict detected:</strong> {{ conflictError }}
      </div>
      <div class="flex items-center gap-2 shrink-0">
        <button type="button" @click="reloadLatestFromServer" class="myflo-btn-secondary !px-3 !py-1 !text-xs">
          Reload Latest
        </button>
        <button
          type="button"
          :disabled="saving"
          @click="saveArticle(pendingConflictStatus, { forceOverwrite: true })"
          class="rounded-lg bg-red-600 px-3 py-1 text-xs font-semibold text-white hover:bg-red-700 disabled:opacity-50"
        >
          Overwrite Server Version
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
                <option v-if="canPublish || form.status === 'published'" value="published">Published</option>
                <option v-if="canPublish || form.status === 'archived'" value="archived">Archived</option>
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
            <!-- Gene - Dec 26, 2026: Display and manage automatic legacy URL slug redirects -->
            <div v-if="isEdit && slugRedirects.length > 0" class="mt-2 space-y-1 rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] p-2 dark:border-[#1E332B] dark:bg-[#0B1411]">
              <div class="text-[10px] font-bold uppercase tracking-wider text-[#4B6359] dark:text-[#98B3A7]">
                Active Redirects ({{ slugRedirects.length }})
              </div>
              <div
                v-for="redir in slugRedirects"
                :key="redir.old_slug"
                class="flex items-center justify-between gap-1.5 text-[11px]"
              >
                <code class="truncate font-mono text-[#077349] dark:text-[#72CA9B]">/docs/{{ redir.old_slug }}</code>
                <button
                  type="button"
                  @click="removeSlugRedirect(redir.old_slug)"
                  class="shrink-0 text-red-600 hover:underline text-[10px] font-semibold"
                >
                  Remove
                </button>
              </div>
            </div>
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

          <!-- Gene - Dec, 25, 2026: review due date and optional scheduled publish date -->
          <div class="grid grid-cols-1 gap-3 border-t border-[#E2EDE7] pt-3 dark:border-[#1E332B]">
            <div>
              <div class="flex items-center justify-between gap-2 mb-1">
                <label class="block font-semibold">Next Review Due Date</label>
                <button
                  v-if="isEdit"
                  type="button"
                  :disabled="markingReviewed"
                  @click="markGuideReviewed"
                  class="text-[11px] font-bold text-[#0A8F5C] hover:underline disabled:opacity-50"
                >
                  {{ markingReviewed ? 'Updating...' : 'Mark Reviewed (+90d)' }}
                </button>
              </div>
              <input
                v-model="form.review_due_at"
                type="date"
                class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]"
              />
            </div>
            <div v-if="form.status !== 'published' && form.status !== 'archived'">
              <label class="block font-semibold mb-1">Scheduled Auto-Publish (UTC)</label>
              <input
                v-model="scheduledPublishInput"
                type="datetime-local"
                class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]"
              />
              <p class="mt-1 text-[10px] text-[#4B6359] dark:text-[#98B3A7]">
                Draft or In Review guides publish automatically once this UTC time arrives.
              </p>
            </div>
          </div>

          <div>
            <label class="block font-semibold mb-1">Revision Change Note</label>
            <input v-model="form.change_note" type="text" placeholder="What changed in this edit?" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]" />
          </div>

          <!-- Gene - Dec, 25, 2026: live pre-publish content health check panel -->
          <div class="border-t border-[#E2EDE7] pt-3 space-y-2 dark:border-[#1E332B]">
            <div class="flex items-center justify-between gap-2">
              <span class="font-semibold text-[#10221B] dark:text-[#EDF5F0]">Pre-Publish Health Check</span>
              <button
                type="button"
                :disabled="checkingHealth"
                @click="runHealthCheck"
                class="text-[11px] font-bold text-[#0A8F5C] hover:underline disabled:opacity-50"
              >
                {{ checkingHealth ? 'Checking...' : 'Run Check' }}
              </button>
            </div>
            <div v-if="healthReport" class="space-y-1.5">
              <div
                v-if="healthReport.issue_count === 0"
                class="rounded-lg border border-[#A9DFC3] bg-[#ECF7F1] px-2.5 py-2 text-[11px] font-semibold text-[#055C3A] dark:border-[#1E332B] dark:bg-[#173026] dark:text-[#72CA9B]"
              >
                All checks passed: no broken doc links or missing media found.
              </div>
              <ul v-else class="space-y-1">
                <li
                  v-for="(issue, idx) in healthReport.issues"
                  :key="idx"
                  class="rounded-lg px-2.5 py-1.5 text-[11px]"
                  :class="issue.severity === 'error'
                    ? 'bg-red-50 text-red-800 border border-red-200 dark:bg-red-950/40 dark:border-red-900/60 dark:text-red-300'
                    : 'bg-amber-50 text-amber-900 border border-amber-200 dark:bg-amber-950/30 dark:border-amber-900/60 dark:text-amber-200'"
                >
                  {{ issue.message }}
                </li>
              </ul>
            </div>
          </div>
        </div>
      </div>
    </div>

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
          role="dialog"
          aria-modal="true"
          aria-label="Save as Reusable Template"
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
// Gene - Dec 22, 2026: Article editor state and revision rollback
// Gene - Dec, 16, 2026: Add template loading/saving, collapsible metadata inspector, Ctrl+S save, and PDF fallback
// import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
// import { useRoute, useRouter } from 'vue-router'
// Gene - Dec, 25, 2026: add watch and onBeforeRouteLeave for dirty tracking, local draft autosave, and leave guards
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { onBeforeRouteLeave, useRoute, useRouter } from 'vue-router'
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
  X
} from 'lucide-vue-next'
import { apiRequest } from '@/services/api'
import ActionIconButton from '@/components/shared/ActionIconButton.vue'
import { useAuthStore } from '@/stores/auth'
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
const auth = useAuthStore()
const ui = useUiStore()
const runtime = useRuntimeStore()
const searchStore = useSearchStore()

const isEdit = computed(() => Boolean(route.params.id))
const canPublish = computed(() => auth.hasPermission('articles.publish'))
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
const tagsText = ref('')
// Gene - Dec, 25, 2026: track optimistic edit version, dirty state, local draft recovery, conflict banner, and health check
const editVersion = ref(1)
const lastSavedSnapshot = ref('')
const lastAutosavedAt = ref('')
const recoverableDraft = ref(null)
const conflictError = ref('')
const pendingConflictStatus = ref(undefined)
const scheduledPublishInput = ref('')
const checkingHealth = ref(false)
const healthReport = ref(null)
// Gene - Dec 26, 2026: Track slug redirects and Mark Reviewed action state
const slugRedirects = ref([])
const markingReviewed = ref(false)
let autosaveTimer = null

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
  review_due_at: '',
  change_note: ''
})

function draftStorageKey() {
  return `myflo_help_draft_${route.params.id || 'new'}`
}

function serializeEditableState() {
  return JSON.stringify({
    title: form.title,
    slug: form.slug,
    summary: form.summary,
    category_id: form.category_id,
    audience: form.audience,
    doc_type: form.doc_type,
    status: form.status,
    is_workflow: form.is_workflow,
    superseded_by_id: form.superseded_by_id,
    version_label: form.version_label,
    content_md: form.content_md,
    screen_keys: form.screen_keys,
    review_due_at: form.review_due_at,
    scheduled_publish_at: scheduledPublishInput.value,
    tags: tagsText.value
  })
}

const isDirty = computed(() => Boolean(lastSavedSnapshot.value) && serializeEditableState() !== lastSavedSnapshot.value)

function markCleanSnapshot() {
  lastSavedSnapshot.value = serializeEditableState()
}

function clearLocalDraft() {
  try {
    localStorage.removeItem(draftStorageKey())
  } catch {
    // Ignore storage errors
  }
  recoverableDraft.value = null
  lastAutosavedAt.value = ''
}

function saveLocalDraftNow() {
  if (!isDirty.value) return
  try {
    const savedAt = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
    localStorage.setItem(
      draftStorageKey(),
      JSON.stringify({
        savedAt,
        title: form.title,
        summary: form.summary,
        content_md: form.content_md,
        tagsText: tagsText.value,
        review_due_at: form.review_due_at,
        scheduledPublishInput: scheduledPublishInput.value
      })
    )
    lastAutosavedAt.value = savedAt
  } catch {
    // Storage might be full or blocked
  }
}

function checkRecoverableDraft() {
  try {
    const raw = localStorage.getItem(draftStorageKey())
    if (!raw) return
    const parsed = JSON.parse(raw)
    if (!parsed || typeof parsed !== 'object') return
    const differs =
      parsed.title !== form.title ||
      parsed.summary !== form.summary ||
      parsed.content_md !== form.content_md ||
      (parsed.tagsText || '') !== tagsText.value
    if (differs && (parsed.title || parsed.content_md)) {
      recoverableDraft.value = parsed
    }
  } catch {
    // Ignore invalid JSON
  }
}

function restoreLocalDraft() {
  if (!recoverableDraft.value) return
  form.title = recoverableDraft.value.title ?? form.title
  form.summary = recoverableDraft.value.summary ?? form.summary
  form.content_md = recoverableDraft.value.content_md ?? form.content_md
  tagsText.value = recoverableDraft.value.tagsText ?? tagsText.value
  if (recoverableDraft.value.review_due_at !== undefined) {
    form.review_due_at = recoverableDraft.value.review_due_at
  }
  if (recoverableDraft.value.scheduledPublishInput !== undefined) {
    scheduledPublishInput.value = recoverableDraft.value.scheduledPublishInput
  }
  recoverableDraft.value = null
  ui.notify('Restored unsaved local draft', 'info')
}

function discardLocalDraft() {
  clearLocalDraft()
  ui.notify('Discarded local draft', 'info')
}

function formatIsoToDatetimeLocal(iso) {
  if (!iso) return ''
  return String(iso).slice(0, 16)
}

function formatDatetimeLocalToIso(localVal) {
  const s = String(localVal || '').trim()
  if (!s) return null
  return s.length === 16 ? `${s}:00Z` : (s.endsWith('Z') ? s : `${s}Z`)
}

async function runHealthCheck() {
  editorRef.value?.flush()
  checkingHealth.value = true
  try {
    healthReport.value = await apiRequest('/api/v1/articles/check-health', {
      method: 'POST',
      body: {
        article_id: isEdit.value ? Number(route.params.id) : null,
        title: form.title,
        summary: form.summary,
        content_md: form.content_md,
        review_due_at: form.review_due_at || null
      }
    })
  } catch (err) {
    ui.notify(err?.message || 'Unable to run health check', 'error')
  } finally {
    checkingHealth.value = false
  }
}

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

async function applyTemplate(tpl) {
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
  if (form.content_md.trim()) {
    const ok = await ui.confirm({
      title: 'Replace Editor Content?',
      message: `Replace current editor content with template "${tpl.name}"?`,
      confirmLabel: 'Replace Content',
      tone: 'warning'
    })
    if (!ok) return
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

// async function saveArticle(overrideStatus) {
// Gene - Dec, 25, 2026: send optimistic expected_version, handle 409 conflicts, persist schedule/review date, and clear local draft
async function saveArticle(overrideStatus, options = {}) {
  const { forceOverwrite = false } = options
  editorRef.value?.flush()
  if (!form.title.trim()) {
    ui.notify('Title is required', 'error')
    return
  }
  saving.value = true
  conflictError.value = ''
  try {
    const nextStatus = overrideStatus || form.status
    // Gene - Dec 26, 2026: Normalize blank superseded_by_id inputs to null before PATCH/POST
    const rawSuperseded = form.superseded_by_id
    const normalizedSuperseded =
      rawSuperseded === '' || rawSuperseded === null || rawSuperseded === undefined || Number.isNaN(Number(rawSuperseded))
        ? null
        : Number(rawSuperseded)
    const payload = {
      ...form,
      superseded_by_id: normalizedSuperseded,
      status: nextStatus,
      tags: tagsText.value.split(',').map((t) => t.trim()).filter(Boolean),
      slug: form.slug.trim() || null,
      review_due_at: form.review_due_at ? form.review_due_at.trim() : null,
      scheduled_publish_at:
        nextStatus === 'published' || nextStatus === 'archived'
          ? null
          : formatDatetimeLocalToIso(scheduledPublishInput.value)
    }
    if (isEdit.value && !forceOverwrite) {
      payload.expected_version = editVersion.value
    }
    let res
    if (isEdit.value) {
      res = await apiRequest(`/api/v1/articles/${route.params.id}`, { method: 'PATCH', body: payload })
    } else {
      res = await apiRequest('/api/v1/articles', { method: 'POST', body: payload })
      clearLocalDraft()
      router.replace(`/studio/editor/${res.id}`)
    }
    form.slug = res.slug
    form.status = res.status
    form.superseded_by_id = res.superseded_by_id ?? null
    form.review_due_at = (res.review_due_at || '').slice(0, 10)
    scheduledPublishInput.value = formatIsoToDatetimeLocal(res.scheduled_publish_at)
    editVersion.value = Number(res.edit_version || editVersion.value + 1)
    form.change_note = ''
    pendingConflictStatus.value = undefined
    clearLocalDraft()
    markCleanSnapshot()
    if (isEdit.value) {
      loadSlugRedirects()
    }
    ui.notify(overrideStatus === 'published' ? 'Guide saved & published!' : 'Changes saved')
    emit('refresh-counts')
    searchStore.loadSearchIndex(true)
  } catch (err) {
    if (err?.status === 409) {
      conflictError.value = err.message
      pendingConflictStatus.value = overrideStatus
      ui.notify('Save conflict detected. Reload or overwrite to resolve.', 'warning')
    } else {
      ui.notify(err.message, 'error')
    }
  } finally {
    saving.value = false
  }
}

async function loadSlugRedirects() {
  if (!isEdit.value) {
    slugRedirects.value = []
    return
  }
  try {
    const res = await apiRequest(`/api/v1/articles/${route.params.id}/redirects`)
    slugRedirects.value = res.items || []
  } catch {
    slugRedirects.value = []
  }
}

async function removeSlugRedirect(oldSlug) {
  if (!isEdit.value) return
  try {
    await apiRequest(`/api/v1/articles/${route.params.id}/redirects/${encodeURIComponent(oldSlug)}`, {
      method: 'DELETE'
    })
    slugRedirects.value = slugRedirects.value.filter((r) => r.old_slug !== oldSlug)
    ui.notify(`Removed redirect /docs/${oldSlug}`)
  } catch (err) {
    ui.notify(err?.message || 'Unable to remove redirect', 'error')
  }
}

async function markGuideReviewed() {
  if (!isEdit.value || markingReviewed.value) return
  markingReviewed.value = true
  try {
    const res = await apiRequest(`/api/v1/articles/${route.params.id}/mark-reviewed`, {
      method: 'POST',
      body: { next_review_days: 90 }
    })
    form.review_due_at = (res.review_due_at || '').slice(0, 10)
    if (res.edit_version) editVersion.value = Number(res.edit_version)
    markCleanSnapshot()
    ui.notify(`Marked reviewed (next due ${form.review_due_at})`)
  } catch (err) {
    ui.notify(err?.message || 'Unable to mark guide reviewed', 'error')
  } finally {
    markingReviewed.value = false
  }
}

function resetEditorForm() {
  form.title = ''
  form.slug = ''
  form.summary = ''
  form.category_id = categories.value[0]?.id ?? null
  form.audience = 'public'
  form.doc_type = 'user_guide'
  form.status = 'draft'
  form.is_workflow = false
  form.superseded_by_id = null
  form.version_label = '1.0'
  form.content_md = ''
  form.screen_keys = []
  form.review_due_at = ''
  form.change_note = ''
  tagsText.value = ''
  scheduledPublishInput.value = ''
  editVersion.value = 1
  conflictError.value = ''
  pendingConflictStatus.value = undefined
  healthReport.value = null
  slugRedirects.value = []
  recoverableDraft.value = null
  lastAutosavedAt.value = ''
}

async function loadArticleFromServer() {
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
  form.superseded_by_id = art.superseded_by_id ?? null
  form.version_label = art.version_label
  form.content_md = art.content_md || ''
  form.screen_keys = art.screen_keys || []
  form.review_due_at = (art.review_due_at || '').slice(0, 10)
  scheduledPublishInput.value = formatIsoToDatetimeLocal(art.scheduled_publish_at)
  editVersion.value = Number(art.edit_version || 1)
  tagsText.value = (art.tags || []).join(', ')
  conflictError.value = ''
  healthReport.value = null
  markCleanSnapshot()
  loadSlugRedirects()
}

async function reloadLatestFromServer() {
  if (!isEdit.value) return
  try {
    await loadArticleFromServer()
    clearLocalDraft()
    ui.notify('Reloaded latest version from server', 'info')
  } catch (err) {
    ui.notify(err?.message || 'Unable to reload guide', 'error')
  }
}

async function handleRollback(revId) {
  // Gene - Dec 26, 2026: Catch rollback errors and sync editVersion/clean snapshot to prevent false 409 conflicts
  try {
    const res = await apiRequest(`/api/v1/articles/${route.params.id}/revisions/${revId}/rollback`, {
      method: 'POST'
    })
    form.title = res.title
    form.content_md = res.content_md
    if (res.status) form.status = res.status
    if (res.edit_version) editVersion.value = Number(res.edit_version)
    scheduledPublishInput.value = formatIsoToDatetimeLocal(res.scheduled_publish_at)
    conflictError.value = ''
    showRevisions.value = false
    clearLocalDraft()
    markCleanSnapshot()
    ui.notify('Rolled back to selected revision')
  } catch (err) {
    ui.notify(err?.message || 'Unable to roll back revision', 'error')
  }
}

function handleSaveShortcut(e) {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') {
    e.preventDefault()
    saveArticle()
  } else if (e.key === 'Escape' && showSaveTemplate.value) {
    showSaveTemplate.value = false
  }
}

function handleBeforeUnload(e) {
  if (!isDirty.value) return
  e.preventDefault()
  e.returnValue = ''
}

async function initializeRouteState() {
  clearTimeout(autosaveTimer)
  lastSavedSnapshot.value = ''
  recoverableDraft.value = null
  if (isEdit.value) {
    try {
      await loadArticleFromServer()
    } catch (err) {
      ui.notify(err?.message || 'Unable to load guide', 'error')
      return
    }
  } else {
    resetEditorForm()
    if (route.query.template) {
      try {
        const tpl = await apiRequest(`/api/v1/templates/${encodeURIComponent(String(route.query.template))}`)
        await applyTemplate(tpl)
      } catch {
        // Ignore invalid template ID
      }
    }
    // Gene - Dec 30, 2026: Pre-populate draft fields from URL query shortcuts (Dashboard unanswered search or Database Map screen)
    if (route.query.title && !form.title) {
      form.title = String(route.query.title).trim().slice(0, 240)
    }
    if (route.query.audience && ['public', 'internal', 'developer'].includes(String(route.query.audience))) {
      form.audience = String(route.query.audience)
    }
    if (route.query.doc_type && ['user_guide', 'release_note', 'how_to', 'dev_doc', 'internal_sop'].includes(String(route.query.doc_type))) {
      form.doc_type = String(route.query.doc_type)
    }
    if (route.query.tags && !tagsText.value) {
      tagsText.value = String(route.query.tags).trim()
    }
    if (route.query.screen) {
      const sk = String(route.query.screen).trim().toUpperCase()
      if (sk && !form.screen_keys.some((item) => item.screen_key === sk)) {
        form.screen_keys.push({ screen_key: sk, legacy_doc_id: '', is_primary: form.screen_keys.length === 0 })
      }
    }
    markCleanSnapshot()
  }
  checkRecoverableDraft()
}

watch(
  [
    () => form.title,
    () => form.summary,
    () => form.content_md,
    () => form.review_due_at,
    scheduledPublishInput,
    tagsText
  ],
  () => {
    if (!lastSavedSnapshot.value) return
    clearTimeout(autosaveTimer)
    if (isDirty.value) {
      autosaveTimer = setTimeout(saveLocalDraftNow, 1500)
    }
  }
)

// Gene - Dec 26, 2026: Reload editor cleanly when switching article IDs or opening New Article while already in StudioEditorView
watch(
  () => [route.params.id, route.query.template],
  ([nextId, nextTpl], [prevId, prevTpl]) => {
    if (nextId !== prevId || nextTpl !== prevTpl) {
      initializeRouteState()
    }
  }
)

onBeforeRouteLeave(async () => {
  if (isDirty.value) {
    return ui.confirm({
      title: 'Unsaved Changes',
      message: 'You have unsaved changes in this guide. Leave the editor without saving?',
      confirmLabel: 'Leave Editor',
      tone: 'warning'
    })
  }
  return true
})

onMounted(async () => {
  window.addEventListener('keydown', handleSaveShortcut)
  window.addEventListener('beforeunload', handleBeforeUnload)
  try {
    const catRes = await apiRequest('/api/v1/categories')
    categories.value = catRes.items || []
  } catch {
    categories.value = []
  }
  await initializeRouteState()
})

onBeforeUnmount(() => {
  clearTimeout(autosaveTimer)
  window.removeEventListener('keydown', handleSaveShortcut)
  window.removeEventListener('beforeunload', handleBeforeUnload)
})
</script>
