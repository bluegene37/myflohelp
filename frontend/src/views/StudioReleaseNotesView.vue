<!-- Gene - Dec 22, 2026: Developer and admin only Release Notes & Changelog workbench -->
<template>
  <div class="space-y-5">
    <!-- Header -->
    <div class="flex flex-wrap items-start justify-between gap-3">
      <div class="space-y-1">
        <div class="flex flex-wrap items-center gap-2">
          <h1 class="text-2xl font-extrabold text-[#10221B] dark:text-[#EDF5F0]">Release Notes &amp; Changelog</h1>
          <span class="rounded-full border border-indigo-200 bg-indigo-50 px-2.5 py-0.5 text-[11px] font-semibold text-indigo-700 dark:border-indigo-900/60 dark:bg-indigo-950/40 dark:text-indigo-300">
            Developers &amp; Admins
          </span>
        </div>
        <p class="text-xs text-[#4B6359] dark:text-[#98B3A7]">
          Internal version history, deployment reminders, and editable team notes. Not visible to public visitors, editors, or support accounts.
        </p>
        <p v-if="currentRelease" class="text-[11px] font-mono text-[#4B6359] dark:text-[#98B3A7]">
          Live: <span class="font-bold text-[#077349] dark:text-[#72CA9B]">v{{ currentRelease.version }}</span>
          <span v-if="currentRelease.build_number"> &bull; Build #{{ currentRelease.build_number }}</span>
          <span v-if="currentRelease.commit_sha"> &bull; {{ currentRelease.commit_sha }}</span>
          <span v-if="runtime.formattedReleaseDate"> &bull; Released {{ runtime.formattedReleaseDate }}</span>
        </p>
      </div>

      <div class="flex flex-wrap items-center gap-2">
        <button
          type="button"
          @click="exportMarkdown"
          class="myflo-btn-secondary !text-xs"
        >
          <Download class="h-3.5 w-3.5" />
          Export .md
        </button>
        <button
          type="button"
          :disabled="loading"
          @click="loadNotes"
          class="myflo-btn-secondary !text-xs disabled:opacity-60"
        >
          <RefreshCw class="h-3.5 w-3.5" :class="loading ? 'animate-spin' : ''" />
          Refresh
        </button>
        <button
          v-if="canManage"
          type="button"
          @click="openCreateModal"
          class="myflo-btn-primary !text-xs"
        >
          <Plus class="h-3.5 w-3.5" />
          New Release Note
        </button>
      </div>
    </div>

    <!-- Filter Bar -->
    <div class="rounded-2xl border border-[#E2EDE7] bg-white p-4 space-y-3 text-xs dark:border-[#1E332B] dark:bg-[#121F1A]">
      <div class="flex flex-wrap items-center gap-2.5">
        <div class="relative w-full sm:w-80">
          <Search class="absolute left-3 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-[#4B6359] dark:text-[#98B3A7]" />
          <input
            v-model="filters.q"
            @input="debouncedLoad"
            type="text"
            placeholder="Search version, commit SHA, change, deploy note..."
            class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] pl-8 pr-7 py-2 focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#0B1411]"
          />
          <button
            v-if="filters.q"
            type="button"
            @click="filters.q = ''; loadNotes()"
            aria-label="Clear release notes search"
            class="absolute right-2 top-1/2 -translate-y-1/2 rounded p-0.5 text-[#5D7A6E] hover:bg-[#E2EDE7] dark:text-[#98B3A7] dark:hover:bg-[#1E332B]"
          >
            <X class="h-3.5 w-3.5" />
          </button>
        </div>

        <select
          v-model="filters.source"
          @change="loadNotes"
          class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 text-[11px] dark:border-[#1E332B] dark:bg-[#0B1411]"
        >
          <option value="all">All Sources</option>
          <option value="git">Git Releases</option>
          <option value="studio">Team Notes</option>
        </select>

        <select
          v-model="filters.entry_type"
          @change="loadNotes"
          class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 text-[11px] dark:border-[#1E332B] dark:bg-[#0B1411]"
        >
          <option value="all">All Types</option>
          <option value="release">Release</option>
          <option value="hotfix">Hotfix</option>
          <option value="improvement">Improvement</option>
          <option value="security">Security</option>
          <option value="infra">Infra</option>
          <option value="note">Note</option>
        </select>

        <span class="ml-auto text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
          Showing {{ items.length }} of {{ allTotal }}
        </span>
      </div>

      <!-- Category Tag Pills -->
      <div class="flex flex-wrap gap-1.5">
        <button
          v-for="pill in tagPills"
          :key="pill.id"
          type="button"
          @click="filters.tag = pill.id; loadNotes()"
          class="rounded-full border px-2.5 py-1 text-[11px] font-semibold transition"
          :class="filters.tag === pill.id
            ? 'border-[#0A8F5C] bg-[#0A8F5C] text-white'
            : 'border-[#DCEAE2] bg-[#F8FCFA] text-[#4B6359] hover:border-[#0A8F5C] dark:border-[#1E332B] dark:bg-[#0D1714] dark:text-[#98B3A7]'"
        >
          {{ pill.label }}
          <span class="ml-1 font-mono text-[10px] opacity-80">{{ pill.count }}</span>
        </button>
      </div>
    </div>

    <!-- Loading Skeleton -->
    <div v-if="loading && !items.length" class="space-y-3">
      <div
        v-for="n in 4"
        :key="`rn-skel-${n}`"
        class="animate-pulse rounded-2xl border border-[#E2EDE7] bg-white p-5 space-y-3 dark:border-[#1E332B] dark:bg-[#121F1A]"
      >
        <div class="h-5 w-48 rounded bg-[#E2EDE7] dark:bg-[#1E332B]"></div>
        <div class="h-3 w-3/4 rounded bg-[#EFF5F2] dark:bg-[#172821]"></div>
        <div class="h-3 w-1/2 rounded bg-[#EFF5F2] dark:bg-[#172821]"></div>
      </div>
    </div>

    <!-- Empty State -->
    <div
      v-else-if="!items.length"
      class="rounded-2xl border border-dashed border-[#C8E9D7] bg-white p-10 text-center text-xs text-[#4B6359] dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#98B3A7]"
    >
      No release notes match the current filter.
    </div>

    <!-- Vertical Timeline -->
    <div v-else class="relative space-y-4 pl-0 sm:pl-6">
      <div class="hidden sm:block absolute left-2 top-3 bottom-3 w-px bg-[#DCEAE2] dark:bg-[#1E332B]"></div>

      <article
        v-for="item in items"
        :key="item.key"
        class="relative rounded-2xl border bg-white p-5 space-y-3 shadow-sm transition dark:bg-[#121F1A]"
        :class="item.is_pinned
          ? 'border-amber-300 dark:border-amber-800/80'
          : item.is_current
            ? 'border-[#0A8F5C]/70 dark:border-[#2E7D5B]'
            : 'border-[#E2EDE7] dark:border-[#1E332B]'"
      >
        <!-- Timeline Dot -->
        <span
          class="hidden sm:block absolute -left-[20px] top-6 h-2.5 w-2.5 rounded-full ring-4 ring-[#F6FAF8] dark:ring-[#0B1411]"
          :class="item.is_pinned ? 'bg-amber-500' : (item.is_current ? 'bg-[#0A8F5C]' : (item.source === 'studio' ? 'bg-indigo-500' : 'bg-[#8AA699] dark:bg-[#3A5A4C]'))"
        ></span>

        <!-- Card Top Row -->
        <div class="flex flex-wrap items-start justify-between gap-2">
          <div class="min-w-0 space-y-1">
            <div class="flex flex-wrap items-center gap-1.5">
              <span
                class="rounded-lg px-2.5 py-0.5 font-mono text-xs font-extrabold"
                :class="isUnreleased(item.version)
                  ? 'bg-indigo-100 text-indigo-800 dark:bg-indigo-950/60 dark:text-indigo-300'
                  : 'bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]'"
              >
                {{ formatVersion(item.version) }}
              </span>
              <span
                v-if="item.is_current"
                class="rounded-full bg-[#0A8F5C] px-2 py-0.5 text-[10px] font-bold text-white"
              >
                Current Live
              </span>
              <span
                v-if="item.is_pinned"
                class="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-bold text-amber-800 dark:bg-amber-950/60 dark:text-amber-300"
              >
                <Pin class="h-2.5 w-2.5" />
                Pinned
              </span>
              <span :class="entryTypeClass(item.entry_type)">
                {{ entryTypeLabel(item.entry_type) }}
              </span>
              <span
                class="rounded px-1.5 py-0.5 text-[10px] font-semibold"
                :class="item.source === 'studio'
                  ? 'bg-purple-50 text-purple-700 dark:bg-purple-950/40 dark:text-purple-300'
                  : 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300'"
              >
                {{ item.overrides_git ? 'Customized' : (item.source === 'studio' ? 'Team Note' : 'Git Release') }}
              </span>
            </div>

            <h2 class="text-base font-extrabold text-[#10221B] dark:text-[#EDF5F0]">
              {{ item.title }}
            </h2>

            <div class="flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
              <span v-if="item.release_date">{{ item.release_date }}</span>
              <button
                v-if="item.commit_sha"
                type="button"
                @click="copyText(item.commit_sha, 'Commit SHA')"
                class="inline-flex items-center gap-1 rounded border border-[#DCEAE2] bg-[#F8FCFA] px-1.5 py-0 font-mono text-[10px] hover:border-[#0A8F5C] hover:text-[#077349] dark:border-[#1E332B] dark:bg-[#0D1714]"
                title="Copy commit SHA"
              >
                {{ item.commit_sha }}
              </button>
              <span v-if="item.build_number">Build #{{ item.build_number }}</span>
              <span v-if="item.created_by_name">By {{ item.created_by_name }}</span>
            </div>
          </div>

          <!-- Actions -->
          <div class="flex flex-wrap items-center gap-1.5 shrink-0">
            <!-- Gene - Dec, 22, 2026: Compact release note actions into icon buttons with tooltips -->
            <!--
            <button
              type="button"
              @click="copyEntryMarkdown(item)"
              class="myflo-btn-secondary !py-1 !px-2 !text-[11px]"
              title="Copy this entry as Markdown"
            >
              <Copy class="h-3 w-3" />
              Copy MD
            </button>
            -->
            <!-- Gene - Dec 22, 2026: Open per-record audit history drawer for editable Studio release notes -->
            <!--
            <button
              v-if="item.editable && item.id"
              type="button"
              @click="historyNote = item"
              class="myflo-btn-secondary !py-1 !px-2 !text-[11px]"
              title="View change history for this release note"
            >
              <History class="h-3 w-3" />
              History
            </button>
            <template v-if="canManage">
              <button
                v-if="item.editable"
                type="button"
                @click="togglePin(item)"
                class="myflo-btn-secondary !py-1 !px-2 !text-[11px]"
                :title="item.is_pinned ? 'Unpin note' : 'Pin note to top'"
              >
                <Pin class="h-3 w-3" :class="item.is_pinned ? 'text-amber-600' : ''" />
                {{ item.is_pinned ? 'Unpin' : 'Pin' }}
              </button>
              <button
                type="button"
                @click="item.editable ? openEditModal(item) : openCustomizeModal(item)"
                class="myflo-btn-secondary !py-1 !px-2 !text-[11px]"
              >
                <Pencil class="h-3 w-3" />
                {{ item.editable ? 'Edit' : 'Customize' }}
              </button>
              <button
                v-if="item.editable"
                type="button"
                @click="deleteNote(item)"
                class="inline-flex items-center gap-1 rounded-lg border border-rose-200 bg-rose-50 px-2 py-1 text-[11px] font-semibold text-rose-700 hover:bg-rose-100 dark:border-rose-900 dark:bg-rose-950/40 dark:text-rose-300"
              >
                <Trash2 class="h-3 w-3" />
                {{ item.overrides_git ? 'Revert to Git' : 'Delete' }}
              </button>
            </template>
            -->
            <ActionIconButton variant="neutral" tooltip="Copy as Markdown" @click="copyEntryMarkdown(item)">
              <Copy class="h-3.5 w-3.5" :stroke-width="1.85" />
            </ActionIconButton>
            <ActionIconButton
              v-if="item.editable && item.id"
              variant="neutral"
              tooltip="View audit history"
              @click="historyNote = item"
            >
              <History class="h-3.5 w-3.5" :stroke-width="1.85" />
            </ActionIconButton>
            <template v-if="canManage">
              <ActionIconButton
                v-if="item.editable"
                :variant="item.is_pinned ? 'warning' : 'neutral'"
                :active="item.is_pinned"
                :tooltip="item.is_pinned ? 'Unpin note' : 'Pin note to top'"
                @click="togglePin(item)"
              >
                <PinOff v-if="item.is_pinned" class="h-3.5 w-3.5" :stroke-width="1.85" />
                <Pin v-else class="h-3.5 w-3.5" :stroke-width="1.85" />
              </ActionIconButton>
              <ActionIconButton
                variant="primary"
                :tooltip="item.editable ? 'Edit release note' : 'Customize release note'"
                @click="item.editable ? openEditModal(item) : openCustomizeModal(item)"
              >
                <SquarePen class="h-3.5 w-3.5" :stroke-width="1.85" />
              </ActionIconButton>
              <ActionIconButton
                v-if="item.editable"
                :variant="item.overrides_git ? 'warning' : 'danger'"
                :tooltip="item.overrides_git ? 'Revert to Git version' : 'Delete release note'"
                @click="deleteNote(item)"
              >
                <RotateCcw v-if="item.overrides_git" class="h-3.5 w-3.5" :stroke-width="1.85" />
                <Trash2 v-else class="h-3.5 w-3.5" :stroke-width="1.85" />
              </ActionIconButton>
            </template>
          </div>
        </div>

        <!-- Summary -->
        <p v-if="item.summary" class="text-xs leading-relaxed text-[#2C4239] dark:text-[#CBE0D6] max-w-[75ch]">
          {{ item.summary }}
        </p>

        <!-- Deploy Notes -->
        <div
          v-if="item.deploy_notes"
          class="flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900 dark:border-amber-900/60 dark:bg-amber-950/30 dark:text-amber-200"
        >
          <AlertTriangle class="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-600 dark:text-amber-400" />
          <div>
            <span class="font-bold">Deploy note:</span> {{ item.deploy_notes }}
          </div>
        </div>

        <!-- Changes List -->
        <ul v-if="item.changes?.length" class="space-y-1.5 pt-0.5">
          <li
            v-for="(ch, ci) in item.changes"
            :key="`${item.key}-c-${ci}`"
            class="flex items-start gap-2 text-xs text-[#1B3028] dark:text-[#DCEAE3]"
          >
            <span :class="changeTagClass(ch.tag)" class="mt-0.5 shrink-0">{{ changeTagLabel(ch.tag) }}</span>
            <span class="leading-relaxed">{{ ch.text }}</span>
          </li>
        </ul>
      </article>
    </div>

    <!-- Create / Edit / Customize Modal -->
    <div
      v-if="modalOpen"
      class="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
      @click.self="!saving && (modalOpen = false)"
    >
      <div class="w-full max-w-2xl max-h-[90vh] overflow-y-auto rounded-2xl border border-[#E2EDE7] bg-white p-5 shadow-2xl space-y-4 dark:border-[#1E332B] dark:bg-[#121F1A]">
        <div class="flex items-center justify-between border-b border-[#E2EDE7] pb-3 dark:border-[#1E332B]">
          <div>
            <h2 class="text-base font-extrabold text-[#10221B] dark:text-[#EDF5F0]">
              {{ editingId ? 'Edit Release Note' : (customizingGit ? `Customize ${formatVersion(form.version)}` : 'New Release Note') }}
            </h2>
            <p class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
              Saved notes are visible only to developers and admins.
            </p>
          </div>
          <!-- Gene - Dec, 22, 2026: Use shared close icon button with tooltip -->
          <!--
          <button type="button" :disabled="saving" @click="modalOpen = false" class="rounded-lg p-1 text-[#4B6359] hover:bg-[#ECF7F1] dark:text-[#98B3A7]">
            <X class="h-4 w-4" />
          </button>
          -->
          <ActionIconButton variant="ghost" :disabled="saving" tooltip="Close" @click="modalOpen = false">
            <X class="h-4 w-4" :stroke-width="2" />
          </ActionIconButton>
        </div>

        <form @submit.prevent="saveNote" class="space-y-3 text-xs">
          <div class="grid grid-cols-1 gap-3 sm:grid-cols-4">
            <div>
              <label class="block font-semibold mb-1">Version</label>
              <input v-model="form.version" required maxlength="40" placeholder="1.2.20" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 font-mono dark:border-[#1E332B] dark:bg-[#0B1411]" />
            </div>
            <div>
              <label class="block font-semibold mb-1">Date</label>
              <input v-model="form.release_date" type="date" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]" />
            </div>
            <div>
              <label class="block font-semibold mb-1">Entry Type</label>
              <select v-model="form.entry_type" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]">
                <option value="release">Release</option>
                <option value="hotfix">Hotfix</option>
                <option value="improvement">Improvement</option>
                <option value="security">Security</option>
                <option value="infra">Infra</option>
                <option value="note">Note</option>
              </select>
            </div>
            <div>
              <label class="block font-semibold mb-1">Commit SHA</label>
              <input v-model="form.commit_sha" maxlength="40" placeholder="abc1234" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 font-mono dark:border-[#1E332B] dark:bg-[#0B1411]" />
            </div>
          </div>

          <div>
            <label class="block font-semibold mb-1">Title</label>
            <input v-model="form.title" required maxlength="160" placeholder="Short summary of the release" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]" />
          </div>

          <div>
            <label class="block font-semibold mb-1">Summary</label>
            <textarea v-model="form.summary" rows="2" maxlength="1000" placeholder="Plain overview for developers and admins." class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]"></textarea>
          </div>

          <div>
            <label class="block font-semibold mb-1">Deploy / Action Notes (optional)</label>
            <textarea v-model="form.deploy_notes" rows="2" maxlength="1500" placeholder="Migrations, .env keys, rescan steps, or rollback reminders." class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]"></textarea>
          </div>

          <div class="space-y-2">
            <div class="flex items-center justify-between">
              <label class="font-semibold">Change Items</label>
              <button type="button" @click="addChangeRow" class="inline-flex items-center gap-1 rounded-lg border border-[#C8E9D7] bg-[#ECF7F1] px-2 py-1 text-[11px] font-semibold text-[#077349] hover:bg-[#D4EFE0] dark:border-[#1E332B] dark:bg-[#173026] dark:text-[#72CA9B]">
                <Plus class="h-3 w-3" />
                Add Item
              </button>
            </div>
            <div v-if="!form.changes.length" class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
              No change items yet. Click Add Item to list specific updates.
            </div>
            <div v-for="(row, idx) in form.changes" :key="`chg-${idx}`" class="flex items-start gap-2">
              <select v-model="row.tag" class="shrink-0 rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2 py-1.5 text-[11px] dark:border-[#1E332B] dark:bg-[#0B1411]">
                <option value="feature">Feature</option>
                <option value="performance">Perf</option>
                <option value="ux">UX</option>
                <option value="fix">Fix</option>
                <option value="security">Security</option>
                <option value="infra">Infra</option>
              </select>
              <input v-model="row.text" maxlength="500" placeholder="Describe what changed..." class="flex-1 rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-1.5 text-xs dark:border-[#1E332B] dark:bg-[#0B1411]" />
              <!-- Gene - Dec, 22, 2026: Use shared danger icon button with tooltip -->
              <!--
              <button type="button" @click="removeChangeRow(idx)" class="rounded-lg p-1.5 text-[#5D7A6E] hover:bg-rose-50 hover:text-rose-700 dark:text-[#98B3A7]" aria-label="Remove change item">
                <X class="h-3.5 w-3.5" />
              </button>
              -->
              <ActionIconButton variant="danger" tooltip="Remove change item" @click="removeChangeRow(idx)">
                <X class="h-3.5 w-3.5" :stroke-width="2" />
              </ActionIconButton>
            </div>
          </div>

          <label class="flex items-center gap-2 pt-1 cursor-pointer">
            <input v-model="form.is_pinned" type="checkbox" class="rounded accent-[#0A8F5C]" />
            <span>Pin this note to the top of the changelog</span>
          </label>

          <div class="flex justify-end gap-2 pt-2 border-t border-[#E2EDE7] dark:border-[#1E332B]">
            <button type="button" :disabled="saving" @click="modalOpen = false" class="myflo-btn-secondary !text-xs">
              Cancel
            </button>
            <button type="submit" :disabled="saving" class="myflo-btn-primary !text-xs disabled:opacity-60">
              {{ saving ? 'Saving...' : (editingId ? 'Save Changes' : 'Save Note') }}
            </button>
          </div>
        </form>
      </div>
    </div>

    <!-- Gene - Dec 22, 2026: Per-record audit history drawer for Studio release notes -->
    <RecordHistoryDrawer
      :open="Boolean(historyNote)"
      entity-type="release_note"
      :entity-id="historyNote?.id || ''"
      :title="historyNote ? `${historyNote.version}: ${historyNote.title}` : ''"
      :subtitle="historyNote?.release_date || ''"
      @close="historyNote = null"
    />
  </div>
</template>

<script setup>
// Gene - Dec 22, 2026: State and API wiring for developer and admin Release Notes & Changelog
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
// Gene - Dec, 22, 2026: Add PinOff, RotateCcw, SquarePen, and tooltip button
import {
  AlertTriangle,
  Copy,
  Download,
  History,
  Pencil,
  Pin,
  PinOff,
  Plus,
  RefreshCw,
  RotateCcw,
  Search,
  SquarePen,
  Trash2,
  X
} from 'lucide-vue-next'
import { apiRequest } from '@/services/api'
import ActionIconButton from '@/components/shared/ActionIconButton.vue'
// Gene - Dec 22, 2026: Reusable per-record audit history drawer
import RecordHistoryDrawer from '@/components/shared/RecordHistoryDrawer.vue'
import { useRuntimeStore } from '@/stores/runtime'
import { useUiStore } from '@/stores/ui'

const runtime = useRuntimeStore()
const ui = useUiStore()

const loading = ref(true)
const saving = ref(false)
const items = ref([])
// Gene - Dec 22, 2026: Track release note selected for audit history drawer
const historyNote = ref(null)
const allTotal = ref(0)
const currentRelease = ref(null)
const tagCounts = ref({})
const canManage = ref(false)

const filters = reactive({
  q: '',
  tag: 'all',
  source: 'all',
  entry_type: 'all'
})

const modalOpen = ref(false)
const editingId = ref(null)
const customizingGit = ref(false)
const form = reactive({
  version: '',
  title: '',
  release_date: '',
  commit_sha: '',
  entry_type: 'release',
  summary: '',
  deploy_notes: '',
  is_pinned: false,
  changes: []
})

let searchTimer = null

const tagPills = computed(() => {
  const tc = tagCounts.value || {}
  return [
    { id: 'all', label: 'All', count: allTotal.value },
    { id: 'feature', label: 'Feature', count: tc.feature || 0 },
    { id: 'performance', label: 'Performance', count: tc.performance || 0 },
    { id: 'ux', label: 'UX', count: tc.ux || 0 },
    { id: 'fix', label: 'Fix', count: tc.fix || 0 },
    { id: 'security', label: 'Security', count: tc.security || 0 },
    { id: 'infra', label: 'Infra', count: tc.infra || 0 }
  ]
})

function isUnreleased(ver) {
  return String(ver || '').trim().toLowerCase() === 'unreleased'
}

function formatVersion(ver) {
  const raw = String(ver || '').trim()
  if (!raw) return ''
  if (isUnreleased(raw)) return 'Unreleased'
  return raw.toLowerCase().startsWith('v') ? raw : `v${raw}`
}

function entryTypeLabel(t) {
  return {
    release: 'Release',
    hotfix: 'Hotfix',
    improvement: 'Improvement',
    security: 'Security',
    infra: 'Infra',
    note: 'Note'
  }[t] || t
}

function entryTypeClass(t) {
  const base = 'rounded-full px-2 py-0.5 text-[10px] font-bold'
  if (t === 'hotfix') return `${base} bg-rose-100 text-rose-800 dark:bg-rose-950/60 dark:text-rose-300`
  if (t === 'security') return `${base} bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300`
  if (t === 'infra') return `${base} bg-sky-100 text-sky-800 dark:bg-sky-950/60 dark:text-sky-300`
  if (t === 'improvement') return `${base} bg-teal-100 text-teal-800 dark:bg-teal-950/60 dark:text-teal-300`
  return `${base} bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300`
}

function changeTagLabel(t) {
  return {
    feature: 'Feature',
    performance: 'Perf',
    ux: 'UX',
    fix: 'Fix',
    security: 'Security',
    infra: 'Infra'
  }[t] || t
}

function changeTagClass(t) {
  const base = 'inline-block min-w-[54px] text-center rounded px-1.5 py-0.5 text-[9.5px] font-bold uppercase'
  if (t === 'performance') return `${base} bg-sky-100 text-sky-800 dark:bg-sky-950/60 dark:text-sky-300`
  if (t === 'ux') return `${base} bg-teal-100 text-teal-800 dark:bg-teal-950/60 dark:text-teal-300`
  if (t === 'fix') return `${base} bg-rose-100 text-rose-800 dark:bg-rose-950/60 dark:text-rose-300`
  if (t === 'security') return `${base} bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300`
  if (t === 'infra') return `${base} bg-slate-200 text-slate-700 dark:bg-slate-800 dark:text-slate-300`
  return `${base} bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]`
}

function debouncedLoad() {
  clearTimeout(searchTimer)
  searchTimer = setTimeout(() => loadNotes(), 220)
}

async function loadNotes() {
  loading.value = true
  try {
    const qs = new URLSearchParams({
      q: filters.q,
      tag: filters.tag,
      source: filters.source,
      entry_type: filters.entry_type
    })
    const res = await apiRequest(`/api/v1/release-notes?${qs.toString()}`)
    items.value = res.items || []
    allTotal.value = res.all_total || 0
    currentRelease.value = res.current_release || null
    tagCounts.value = res.tag_counts || {}
    canManage.value = Boolean(res.can_manage)
  } catch (err) {
    ui.notify(err.message || 'Failed to load release notes', 'error')
  } finally {
    loading.value = false
  }
}

function resetForm() {
  form.version = currentRelease.value?.version || ''
  form.title = ''
  form.release_date = new Date().toISOString().slice(0, 10)
  form.commit_sha = ''
  form.entry_type = 'release'
  form.summary = ''
  form.deploy_notes = ''
  form.is_pinned = false
  form.changes = [{ tag: 'feature', text: '' }]
}

function openCreateModal() {
  editingId.value = null
  customizingGit.value = false
  resetForm()
  modalOpen.value = true
}

function openEditModal(item) {
  editingId.value = item.id
  customizingGit.value = false
  form.version = item.version || ''
  form.title = item.title || ''
  form.release_date = item.release_date || ''
  form.commit_sha = item.commit_sha || ''
  form.entry_type = item.entry_type || 'release'
  form.summary = item.summary || ''
  form.deploy_notes = item.deploy_notes || ''
  form.is_pinned = Boolean(item.is_pinned)
  form.changes = (item.changes || []).map((c) => ({ tag: c.tag, text: c.text }))
  modalOpen.value = true
}

function openCustomizeModal(item) {
  editingId.value = null
  customizingGit.value = true
  form.version = item.version || ''
  form.title = item.title || ''
  form.release_date = item.release_date || ''
  form.commit_sha = item.commit_sha || ''
  form.entry_type = item.entry_type || 'release'
  form.summary = item.summary || ''
  form.deploy_notes = item.deploy_notes || ''
  form.is_pinned = false
  form.changes = (item.changes || []).map((c) => ({ tag: c.tag, text: c.text }))
  modalOpen.value = true
}

function addChangeRow() {
  form.changes.push({ tag: 'feature', text: '' })
}

function removeChangeRow(idx) {
  form.changes.splice(idx, 1)
}

async function saveNote() {
  saving.value = true
  try {
    const cleanChanges = form.changes
      .map((c) => ({ tag: c.tag, text: String(c.text || '').trim() }))
      .filter((c) => c.text.length > 0)
    const body = {
      version: form.version.trim(),
      title: form.title.trim(),
      release_date: form.release_date.trim(),
      commit_sha: form.commit_sha.trim(),
      entry_type: form.entry_type,
      summary: form.summary.trim(),
      deploy_notes: form.deploy_notes.trim(),
      is_pinned: form.is_pinned,
      changes: cleanChanges
    }
    if (editingId.value) {
      await apiRequest(`/api/v1/release-notes/${editingId.value}`, { method: 'PATCH', body })
      ui.notify('Release note updated.', 'success')
    } else {
      await apiRequest('/api/v1/release-notes', { method: 'POST', body })
      ui.notify('Release note saved.', 'success')
    }
    modalOpen.value = false
    await loadNotes()
  } catch (err) {
    ui.notify(err.message || 'Failed to save release note', 'error')
  } finally {
    saving.value = false
  }
}

async function togglePin(item) {
  try {
    await apiRequest(`/api/v1/release-notes/${item.id}`, {
      method: 'PATCH',
      body: { is_pinned: !item.is_pinned }
    })
    await loadNotes()
  } catch (err) {
    ui.notify(err.message || 'Failed to update pin status', 'error')
  }
}

async function deleteNote(item) {
  const promptMsg = item.overrides_git
    ? `Revert ${formatVersion(item.version)} back to the original git changelog entry?`
    : `Delete release note "${item.title}"?`
  if (!window.confirm(promptMsg)) return
  try {
    await apiRequest(`/api/v1/release-notes/${item.id}`, { method: 'DELETE' })
    ui.notify(item.overrides_git ? 'Reverted to git entry.' : 'Release note deleted.', 'success')
    await loadNotes()
  } catch (err) {
    ui.notify(err.message || 'Failed to delete release note', 'error')
  }
}

function exportMarkdown() {
  window.location.href = '/api/v1/release-notes/export.md'
}

async function copyText(text, label) {
  try {
    await navigator.clipboard.writeText(text)
    ui.notify(`${label} copied.`, 'success')
  } catch {
    ui.notify(`Unable to copy ${label.toLowerCase()}.`, 'error')
  }
}

function copyEntryMarkdown(item) {
  const lines = []
  let header = `## ${formatVersion(item.version)}`
  if (item.release_date) header += ` (${item.release_date})`
  if (item.commit_sha) header += ` \`${item.commit_sha}\``
  lines.push(header)
  if (item.title) lines.push(`**${item.title}**`)
  if (item.summary) lines.push('', item.summary)
  if (item.deploy_notes) lines.push('', `> Deploy note: ${item.deploy_notes}`)
  if (item.changes?.length) {
    lines.push('')
    for (const ch of item.changes) {
      lines.push(`- [${ch.tag}] ${ch.text}`)
    }
  }
  copyText(lines.join('\n'), 'Markdown')
}

function handleEsc(e) {
  if (e.key === 'Escape' && modalOpen.value && !saving.value) {
    modalOpen.value = false
  }
}

onBeforeUnmount(() => {
  clearTimeout(searchTimer)
  window.removeEventListener('keydown', handleEsc)
})

onMounted(() => {
  window.addEventListener('keydown', handleEsc)
  loadNotes()
})
</script>
