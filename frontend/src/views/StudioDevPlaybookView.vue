<!-- Gene - Dec, 23, 2026: Developer and admin only Dev Playbook workbench with sub-tasks, snippets, and visual flow diagrams -->
<template>
  <div class="space-y-5">
    <!-- Header -->
    <div class="flex flex-wrap items-start justify-between gap-3">
      <div class="space-y-1">
        <div class="flex flex-wrap items-center gap-2">
          <h1 class="text-2xl font-extrabold text-[#10221B] dark:text-[#EDF5F0]">Dev Playbook</h1>
          <span class="rounded-full border border-indigo-200 bg-indigo-50 px-2.5 py-0.5 text-[11px] font-semibold text-indigo-700 dark:border-indigo-900/60 dark:bg-indigo-950/40 dark:text-indigo-300">
            Developers &amp; Admins
          </span>
        </div>
        <p class="text-xs text-[#4B6359] dark:text-[#98B3A7]">
          Internal standards, runbook flows with checkable sub-tasks, SQL and code snippets, QA checklists, and tool notes. Credentials and client secrets stay out of this playbook.
        </p>
      </div>

      <div class="flex flex-wrap items-center gap-2">
        <button
          type="button"
          :disabled="loading"
          @click="loadItems"
          class="myflo-btn-secondary !text-xs disabled:opacity-60"
        >
          <RefreshCw class="h-3.5 w-3.5" :class="loading ? 'animate-spin' : ''" />
          Refresh
        </button>
        <button
          v-if="canManage"
          type="button"
          :disabled="reseeding"
          @click="restoreMissingDefaults"
          class="myflo-btn-secondary !text-xs disabled:opacity-60"
          title="Restore built-in items that were deleted without overwriting your edits"
        >
          <RotateCcw class="h-3.5 w-3.5" />
          {{ reseeding ? 'Restoring...' : 'Restore Defaults' }}
        </button>
        <button
          v-if="canManage"
          type="button"
          @click="openCreateModal"
          class="myflo-btn-primary !text-xs"
        >
          <Plus class="h-3.5 w-3.5" />
          New Gem
        </button>
      </div>
    </div>

    <!-- Section Pill Tabs -->
    <div class="flex flex-wrap gap-1.5">
      <button
        v-for="tab in sectionTabs"
        :key="tab.id"
        type="button"
        @click="filters.section = tab.id; loadItems()"
        class="rounded-full border px-3 py-1.5 text-[11px] font-semibold transition"
        :class="filters.section === tab.id
          ? 'border-[#0A8F5C] bg-[#0A8F5C] text-white'
          : 'border-[#DCEAE2] bg-white text-[#4B6359] hover:border-[#0A8F5C] dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#98B3A7]'"
      >
        {{ tab.label }}
        <span class="ml-1 font-mono text-[10px] opacity-80">{{ tab.count }}</span>
      </button>
    </div>

    <!-- Search & Filter Bar -->
    <div class="rounded-2xl border border-[#E2EDE7] bg-white p-4 text-xs dark:border-[#1E332B] dark:bg-[#121F1A]">
      <div class="flex flex-wrap items-center gap-2.5">
        <div class="relative w-full sm:w-80">
          <Search class="absolute left-3 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-[#4B6359] dark:text-[#98B3A7]" />
          <input
            v-model="filters.q"
            @input="debouncedLoad"
            type="text"
            placeholder="Search title, SQL, snippet, tag, or sub-task..."
            class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] pl-8 pr-7 py-2 focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#0B1411]"
          />
          <button
            v-if="filters.q"
            type="button"
            @click="filters.q = ''; loadItems()"
            aria-label="Clear playbook search"
            class="absolute right-2 top-1/2 -translate-y-1/2 rounded p-0.5 text-[#5D7A6E] hover:bg-[#E2EDE7] dark:text-[#98B3A7] dark:hover:bg-[#1E332B]"
          >
            <X class="h-3.5 w-3.5" />
          </button>
        </div>

        <select
          v-model="filters.language"
          @change="loadItems"
          class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 text-[11px] dark:border-[#1E332B] dark:bg-[#0B1411]"
        >
          <option value="all">All Languages</option>
          <option v-for="lang in languages" :key="lang" :value="lang">{{ lang.toUpperCase() }}</option>
        </select>

        <button
          type="button"
          @click="filters.pinned_only = !filters.pinned_only; loadItems()"
          class="inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 text-[11px] font-semibold transition"
          :class="filters.pinned_only
            ? 'border-amber-400 bg-amber-50 text-amber-800 dark:border-amber-700 dark:bg-amber-950/50 dark:text-amber-300'
            : 'border-[#DCEAE2] bg-[#F6FAF8] text-[#4B6359] hover:border-[#0A8F5C] dark:border-[#1E332B] dark:bg-[#0B1411] dark:text-[#98B3A7]'"
        >
          <Pin class="h-3 w-3" />
          Pinned
        </button>

        <button
          type="button"
          @click="filters.has_diagram = !filters.has_diagram; loadItems()"
          class="inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 text-[11px] font-semibold transition"
          :class="filters.has_diagram
            ? 'border-[#0A8F5C] bg-[#ECF7F1] text-[#077349] dark:border-[#52B667] dark:bg-[#173026] dark:text-[#72CA9B]'
            : 'border-[#DCEAE2] bg-[#F6FAF8] text-[#4B6359] hover:border-[#0A8F5C] dark:border-[#1E332B] dark:bg-[#0B1411] dark:text-[#98B3A7]'"
        >
          <Workflow class="h-3 w-3" />
          Visual Flow
        </button>

        <button
          type="button"
          @click="filters.has_subtasks = !filters.has_subtasks; loadItems()"
          class="inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 text-[11px] font-semibold transition"
          :class="filters.has_subtasks
            ? 'border-blue-400 bg-blue-50 text-blue-800 dark:border-blue-700 dark:bg-blue-950/50 dark:text-blue-300'
            : 'border-[#DCEAE2] bg-[#F6FAF8] text-[#4B6359] hover:border-[#0A8F5C] dark:border-[#1E332B] dark:bg-[#0B1411] dark:text-[#98B3A7]'"
        >
          <ListChecks class="h-3 w-3" />
          Sub-Tasks
        </button>

        <span class="ml-auto text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
          Showing {{ items.length }} of {{ allTotal }}
        </span>
      </div>
    </div>

    <!-- Loading Skeleton -->
    <div v-if="loading && !items.length" class="grid gap-4 lg:grid-cols-2">
      <div
        v-for="n in 4"
        :key="`dp-skel-${n}`"
        class="h-56 animate-pulse rounded-2xl border border-[#E2EDE7] bg-white p-5 dark:border-[#1E332B] dark:bg-[#121F1A]"
      ></div>
    </div>

    <!-- Empty State -->
    <div
      v-else-if="!items.length"
      class="rounded-2xl border border-dashed border-[#C8E9D7] bg-white p-10 text-center space-y-2 text-xs text-[#4B6359] dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#98B3A7]"
    >
      <BookMarked class="mx-auto h-8 w-8 text-[#0A8F5C]" />
      <div class="font-bold text-sm text-[#10221B] dark:text-[#EDF5F0]">No playbook items match your filter.</div>
      <p>Try clearing search terms or switching section tabs.</p>
    </div>

    <!-- Card Grid -->
    <div v-else class="grid gap-4 lg:grid-cols-2">
      <article
        v-for="item in items"
        :key="item.id"
        class="flex flex-col overflow-hidden rounded-2xl border bg-white shadow-sm transition hover:border-[#0A8F5C]/60 dark:bg-[#121F1A]"
        :class="item.is_pinned ? 'border-amber-300 dark:border-amber-800/80' : 'border-[#E2EDE7] dark:border-[#1E332B]'"
      >
        <!-- Optional Flow Thumbnail -->
        <button
          v-if="item.diagram_code"
          type="button"
          @click="openDetail(item)"
          class="block w-full border-b border-[#E2EDE7] text-left hover:opacity-95 transition dark:border-[#1E332B]"
          title="Open flow diagram and sub-tasks"
        >
          <WorkflowThumbnail :kind="item.diagram_kind" :code="item.diagram_code" height-class="h-36" />
        </button>

        <div class="flex flex-1 flex-col p-5 space-y-3 text-xs">
          <!-- Badges -->
          <div class="flex flex-wrap items-center gap-1.5">
            <span :class="sectionBadgeClass(item.section)">
              {{ sectionLabel(item.section) }}
            </span>
            <span
              v-if="item.subcategory"
              class="rounded-full bg-[#F6FAF8] border border-[#DCEAE2] px-2 py-0.5 text-[10px] font-semibold text-[#4B6359] dark:bg-[#0B1411] dark:border-[#1E332B] dark:text-[#98B3A7]"
            >
              {{ item.subcategory }}
            </span>
            <span
              v-if="item.code_language"
              class="rounded bg-slate-800 px-1.5 py-0.5 font-mono text-[10px] font-bold uppercase text-emerald-300"
            >
              {{ item.code_language }}
            </span>
            <span
              v-if="item.is_pinned"
              class="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-bold text-amber-800 dark:bg-amber-950/60 dark:text-amber-300"
            >
              <Pin class="h-2.5 w-2.5" />
              Pinned
            </span>
          </div>

          <!-- Title & Summary -->
          <div>
            <button
              type="button"
              @click="openDetail(item)"
              class="text-left text-base font-extrabold text-[#10221B] hover:text-[#0A8F5C] dark:text-[#EDF5F0] dark:hover:text-[#72CA9B]"
            >
              {{ item.title }}
            </button>
            <p v-if="item.summary" class="mt-1 text-xs text-[#4B6359] dark:text-[#98B3A7] line-clamp-2">
              {{ item.summary }}
            </p>
          </div>

          <!-- Code Snippet Preview -->
          <div v-if="item.code_snippet" class="relative overflow-hidden rounded-xl border border-[#1E332B] bg-[#0B1411]">
            <pre class="max-h-24 overflow-hidden p-3 pr-16 font-mono text-[11px] leading-relaxed text-[#D8EFE2] whitespace-pre-wrap">{{ previewCode(item.code_snippet) }}</pre>
            <button
              type="button"
              @click.stop="copyText(item.code_snippet, `code-${item.id}`, 'Code copied')"
              class="absolute right-2 top-2 inline-flex items-center gap-1 rounded-md border border-white/15 bg-[#172821] px-2 py-1 text-[10px] font-semibold text-white hover:bg-[#0A8F5C]"
            >
              <Check v-if="copiedKey === `code-${item.id}`" class="h-3 w-3" />
              <Copy v-else class="h-3 w-3" />
              {{ copiedKey === `code-${item.id}` ? 'Copied' : 'Copy' }}
            </button>
          </div>

          <!-- Sub-Task Progress Bar -->
          <div v-if="item.subtask_total > 0" class="rounded-xl border border-[#E2EDE7] bg-[#F6FAF8] p-2.5 dark:border-[#1E332B] dark:bg-[#0F1B17]">
            <div class="flex items-center justify-between text-[11px] font-semibold text-[#4B6359] dark:text-[#98B3A7] mb-1.5">
              <span class="inline-flex items-center gap-1.5">
                <ListChecks class="h-3.5 w-3.5 text-[#0A8F5C]" />
                Sub-Tasks
              </span>
              <span class="font-mono">{{ item.subtask_done }} / {{ item.subtask_total }} done</span>
            </div>
            <div class="h-1.5 w-full overflow-hidden rounded-full bg-[#DCEAE2] dark:bg-[#1E332B]">
              <div
                class="h-full rounded-full bg-[#0A8F5C] transition-all"
                :style="{ width: `${progressPercent(item)}%` }"
              ></div>
            </div>
          </div>

          <!-- Tags -->
          <div v-if="item.tags?.length" class="flex flex-wrap gap-1">
            <span
              v-for="tag in item.tags.slice(0, 5)"
              :key="`${item.id}-${tag}`"
              class="rounded bg-[#ECF7F1]/70 px-1.5 py-0.5 text-[10px] font-medium text-[#2B6E52] dark:bg-[#173026] dark:text-[#98CBB0]"
            >
              #{{ tag }}
            </span>
          </div>

          <!-- Footer Actions -->
          <div class="mt-auto flex flex-wrap items-center justify-between gap-2 border-t border-[#E2EDE7] pt-3 dark:border-[#1E332B]">
            <button
              type="button"
              @click="openDetail(item)"
              class="myflo-btn-secondary !py-1 !px-3 !text-[11px]"
            >
              Open
            </button>

            <div class="flex items-center gap-1">
              <ActionIconButton
                v-if="canManage"
                :tooltip="item.is_pinned ? 'Unpin' : 'Pin to top'"
                variant="neutral"
                @click="togglePin(item)"
              >
                <Pin class="h-3.5 w-3.5" :class="item.is_pinned ? 'text-amber-600' : ''" />
              </ActionIconButton>
              <ActionIconButton
                tooltip="View audit history"
                variant="neutral"
                @click="historyItem = item"
              >
                <History class="h-3.5 w-3.5" />
              </ActionIconButton>
              <ActionIconButton
                v-if="canManage"
                tooltip="Edit item"
                variant="primary"
                @click="openEditModal(item)"
              >
                <SquarePen class="h-3.5 w-3.5" />
              </ActionIconButton>
              <ActionIconButton
                v-if="canManage"
                tooltip="Duplicate item"
                variant="neutral"
                @click="duplicateItem(item)"
              >
                <Copy class="h-3.5 w-3.5" />
              </ActionIconButton>
              <ActionIconButton
                v-if="canManage"
                tooltip="Delete item"
                variant="danger"
                @click="deleteItem(item)"
              >
                <Trash2 class="h-3.5 w-3.5" />
              </ActionIconButton>
            </div>
          </div>
        </div>
      </article>
    </div>

    <!-- Detail Modal -->
    <Teleport to="body">
      <div
        v-if="activeItem"
        class="fixed inset-0 z-[70] flex items-center justify-center bg-black/55 p-3 sm:p-5 backdrop-blur-sm"
        @click.self="activeItem = null"
      >
        <div class="flex max-h-[92vh] w-full max-w-5xl flex-col overflow-hidden rounded-2xl border border-[#DCEAE2] bg-white shadow-2xl dark:border-[#1E332B] dark:bg-[#121F1A]">
          <!-- Modal Header -->
          <div class="flex flex-wrap items-start justify-between gap-3 border-b border-[#E2EDE7] px-5 py-4 dark:border-[#1E332B]">
            <div class="min-w-0 space-y-1.5">
              <div class="flex flex-wrap items-center gap-1.5">
                <span :class="sectionBadgeClass(activeItem.section)">
                  {{ sectionLabel(activeItem.section) }}
                </span>
                <span
                  v-if="activeItem.subcategory"
                  class="rounded-full bg-[#F6FAF8] border border-[#DCEAE2] px-2 py-0.5 text-[10px] font-semibold text-[#4B6359] dark:bg-[#0B1411] dark:border-[#1E332B] dark:text-[#98B3A7]"
                >
                  {{ activeItem.subcategory }}
                </span>
                <span
                  v-if="activeItem.code_language"
                  class="rounded bg-slate-800 px-1.5 py-0.5 font-mono text-[10px] font-bold uppercase text-emerald-300"
                >
                  {{ activeItem.code_language }}
                </span>
                <span
                  v-if="activeItem.is_builtin"
                  class="rounded-full bg-[#ECF7F1] px-2 py-0.5 text-[10px] font-bold text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]"
                >
                  Built-in
                </span>
              </div>
              <h2 class="text-xl font-extrabold text-[#10221B] dark:text-[#EDF5F0]">{{ activeItem.title }}</h2>
              <p v-if="activeItem.summary" class="text-xs text-[#4B6359] dark:text-[#98B3A7]">{{ activeItem.summary }}</p>
            </div>

            <div class="flex items-center gap-1.5 shrink-0">
              <ActionIconButton
                v-if="canManage"
                :tooltip="activeItem.is_pinned ? 'Unpin' : 'Pin to top'"
                variant="neutral"
                @click="togglePin(activeItem)"
              >
                <Pin class="h-4 w-4" :class="activeItem.is_pinned ? 'text-amber-600' : ''" />
              </ActionIconButton>
              <ActionIconButton tooltip="View audit history" variant="neutral" @click="historyItem = activeItem">
                <History class="h-4 w-4" />
              </ActionIconButton>
              <ActionIconButton
                v-if="canManage"
                tooltip="Edit item"
                variant="primary"
                @click="openEditModal(activeItem)"
              >
                <SquarePen class="h-4 w-4" />
              </ActionIconButton>
              <ActionIconButton tooltip="Close" variant="ghost" @click="activeItem = null">
                <X class="h-4 w-4" />
              </ActionIconButton>
            </div>
          </div>

          <!-- Modal Body -->
          <div class="flex-1 overflow-y-auto p-5 space-y-6 text-xs">
            <!-- Visual Flow Diagram -->
            <section v-if="activeItem.diagram_html" class="space-y-2">
              <h3 class="text-xs font-bold uppercase tracking-wider text-[#4B6359] dark:text-[#98B3A7]">
                Visual Flow Diagram
              </h3>
              <ArticleRenderer :html="activeItem.diagram_html" />
            </section>

            <!-- Interactive Sub-Tasks -->
            <section v-if="activeItem.subtasks?.length || canManage" class="space-y-3 rounded-2xl border border-[#E2EDE7] bg-[#F6FAF8] p-4 dark:border-[#1E332B] dark:bg-[#0F1B17]">
              <div class="flex flex-wrap items-center justify-between gap-2">
                <div class="flex items-center gap-2">
                  <ListChecks class="h-4 w-4 text-[#0A8F5C]" />
                  <h3 class="text-sm font-bold text-[#10221B] dark:text-[#EDF5F0]">
                    Sub-Tasks Checklist
                  </h3>
                  <span class="rounded-full bg-white border border-[#DCEAE2] px-2 py-0.5 font-mono text-[10px] font-bold text-[#077349] dark:bg-[#121F1A] dark:border-[#1E332B] dark:text-[#72CA9B]">
                    {{ activeItem.subtask_done }} / {{ activeItem.subtask_total }}
                  </span>
                </div>
                <button
                  v-if="canManage && activeItem.subtask_done > 0"
                  type="button"
                  @click="resetSubtasks(activeItem)"
                  class="myflo-btn-secondary !py-1 !px-2.5 !text-[11px]"
                >
                  <RotateCcw class="h-3 w-3" />
                  Reset Checklist
                </button>
              </div>

              <div v-if="activeItem.subtask_total > 0" class="h-2 w-full overflow-hidden rounded-full bg-[#DCEAE2] dark:bg-[#1E332B]">
                <div
                  class="h-full rounded-full bg-[#0A8F5C] transition-all"
                  :style="{ width: `${progressPercent(activeItem)}%` }"
                ></div>
              </div>

              <div v-if="activeItem.subtasks?.length" class="space-y-2">
                <div
                  v-for="(st, idx) in activeItem.subtasks"
                  :key="st.id"
                  class="rounded-xl border bg-white p-3 transition dark:bg-[#121F1A]"
                  :class="st.is_done ? 'border-[#A9DFC3] bg-[#ECF7F1]/40 dark:border-[#2E7D5B]' : 'border-[#DCEAE2] dark:border-[#1E332B]'"
                >
                  <div class="flex items-start gap-2.5">
                    <input
                      type="checkbox"
                      :checked="st.is_done"
                      :disabled="!canManage"
                      @change="toggleSubtask(activeItem, st)"
                      class="mt-0.5 h-4 w-4 accent-[#0A8F5C] cursor-pointer disabled:cursor-not-allowed"
                    />
                    <div class="flex-1 min-w-0 space-y-1">
                      <div class="flex flex-wrap items-center gap-2">
                        <span class="font-mono text-[10px] font-bold text-[#4B6359] dark:text-[#98B3A7]">#{{ idx + 1 }}</span>
                        <span
                          class="font-semibold text-[#10221B] dark:text-[#EDF5F0]"
                          :class="st.is_done ? 'line-through opacity-70' : ''"
                        >
                          {{ st.title }}
                        </span>
                      </div>
                      <p v-if="st.details" class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">{{ st.details }}</p>
                      <div v-if="st.command_hint" class="relative mt-1 rounded-lg border border-[#1E332B] bg-[#0B1411] p-2 pr-14">
                        <code class="block font-mono text-[11px] text-[#D8EFE2] whitespace-pre-wrap break-all">{{ st.command_hint }}</code>
                        <button
                          type="button"
                          @click="copyText(st.command_hint, `st-${st.id}`, 'Command copied')"
                          class="absolute right-1.5 top-1.5 rounded border border-white/15 bg-[#172821] px-1.5 py-0.5 text-[10px] font-semibold text-white hover:bg-[#0A8F5C]"
                        >
                          {{ copiedKey === `st-${st.id}` ? 'Copied' : 'Copy' }}
                        </button>
                      </div>
                    </div>

                    <div v-if="canManage" class="flex items-center gap-0.5 shrink-0">
                      <button
                        type="button"
                        :disabled="idx === 0"
                        @click="moveSubtask(activeItem, idx, -1)"
                        class="rounded p-1 text-[#4B6359] hover:bg-[#ECF7F1] disabled:opacity-30 dark:text-[#98B3A7] dark:hover:bg-[#172821]"
                        title="Move up"
                      >
                        <ChevronUp class="h-3.5 w-3.5" />
                      </button>
                      <button
                        type="button"
                        :disabled="idx === activeItem.subtasks.length - 1"
                        @click="moveSubtask(activeItem, idx, 1)"
                        class="rounded p-1 text-[#4B6359] hover:bg-[#ECF7F1] disabled:opacity-30 dark:text-[#98B3A7] dark:hover:bg-[#172821]"
                        title="Move down"
                      >
                        <ChevronDown class="h-3.5 w-3.5" />
                      </button>
                      <button
                        type="button"
                        @click="deleteSubtask(activeItem, st)"
                        class="rounded p-1 text-red-600 hover:bg-red-50 dark:hover:bg-red-950/40"
                        title="Delete sub-task"
                      >
                        <Trash2 class="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                </div>
              </div>

              <!-- Add Sub-Task Form -->
              <form v-if="canManage" @submit.prevent="addSubtask(activeItem)" class="space-y-2 rounded-xl border border-dashed border-[#A9DFC3] bg-white p-3 dark:border-[#2E7D5B] dark:bg-[#121F1A]">
                <div class="grid gap-2 sm:grid-cols-2">
                  <input
                    v-model="newSubtask.title"
                    type="text"
                    required
                    placeholder="Add a sub-task step..."
                    class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-1.5 text-xs focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#0B1411]"
                  />
                  <input
                    v-model="newSubtask.details"
                    type="text"
                    placeholder="Optional notes or verification check"
                    class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-1.5 text-xs focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#0B1411]"
                  />
                </div>
                <div class="flex flex-wrap items-center gap-2">
                  <input
                    v-model="newSubtask.command_hint"
                    type="text"
                    placeholder="Optional copyable command or SQL hint"
                    class="flex-1 min-w-[220px] rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-1.5 font-mono text-[11px] focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#0B1411]"
                  />
                  <button type="submit" :disabled="subtaskSaving" class="myflo-btn-primary !py-1.5 !px-3 !text-[11px]">
                    <Plus class="h-3.5 w-3.5" />
                    Add Step
                  </button>
                </div>
              </form>
            </section>

            <!-- Code / SQL Snippet -->
            <section v-if="activeItem.code_snippet" class="space-y-2">
              <div class="flex items-center justify-between gap-2">
                <h3 class="text-xs font-bold uppercase tracking-wider text-[#4B6359] dark:text-[#98B3A7]">
                  {{ (activeItem.code_language || 'Code').toUpperCase() }} Snippet
                </h3>
                <button
                  type="button"
                  @click="copyText(activeItem.code_snippet, `modal-code-${activeItem.id}`, 'Code copied')"
                  class="myflo-btn-secondary !py-1 !px-2.5 !text-[11px]"
                >
                  <Check v-if="copiedKey === `modal-code-${activeItem.id}`" class="h-3 w-3 text-[#0A8F5C]" />
                  <Copy v-else class="h-3 w-3" />
                  {{ copiedKey === `modal-code-${activeItem.id}` ? 'Copied!' : 'Copy Code' }}
                </button>
              </div>
              <div class="max-h-[420px] overflow-auto rounded-xl border border-[#1E332B] bg-[#0B1411] p-4">
                <pre class="font-mono text-xs leading-relaxed text-[#D8EFE2] whitespace-pre"><code>{{ activeItem.code_snippet }}</code></pre>
              </div>
            </section>

            <!-- Markdown Notes & Tables -->
            <section v-if="activeItem.content_html" class="space-y-2">
              <h3 class="text-xs font-bold uppercase tracking-wider text-[#4B6359] dark:text-[#98B3A7]">
                Notes &amp; Reference
              </h3>
              <div class="rounded-2xl border border-[#E2EDE7] bg-white p-5 dark:border-[#1E332B] dark:bg-[#0F1B17]">
                <ArticleRenderer :html="activeItem.content_html" />
              </div>
            </section>
          </div>
        </div>
      </div>
    </Teleport>

    <!-- Create / Edit Gem Modal -->
    <Teleport to="body">
      <div
        v-if="editing"
        class="fixed inset-0 z-[75] flex items-center justify-center bg-black/55 p-3 sm:p-5 backdrop-blur-sm"
        @click.self="editing = null"
      >
        <form
          @submit.prevent="saveItem"
          class="flex max-h-[92vh] w-full max-w-4xl flex-col overflow-hidden rounded-2xl border border-[#DCEAE2] bg-white shadow-2xl text-xs dark:border-[#1E332B] dark:bg-[#121F1A]"
        >
          <div class="flex items-center justify-between border-b border-[#E2EDE7] px-5 py-3.5 dark:border-[#1E332B]">
            <h3 class="text-base font-bold">{{ editing.id ? 'Edit Playbook Gem' : 'New Playbook Gem' }}</h3>
            <ActionIconButton variant="ghost" tooltip="Close" @click="editing = null">
              <X class="h-4 w-4" />
            </ActionIconButton>
          </div>

          <div class="flex-1 overflow-y-auto p-5 space-y-4">
            <!-- Gene - Dec, 25, 2026: optimistic locking conflict banner with reload and force-overwrite actions -->
            <div
              v-if="conflictNotice"
              class="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-amber-300 bg-amber-50 px-3.5 py-2.5 text-amber-900 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-200"
            >
              <span>{{ conflictNotice }}</span>
              <div class="flex items-center gap-2">
                <button type="button" @click="reloadEditingLatest" class="myflo-btn-secondary !py-1 !px-2.5 !text-[11px]">
                  Reload Latest
                </button>
                <button type="button" @click="saveItem(true)" class="rounded-lg bg-amber-600 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-amber-700">
                  Overwrite Anyway
                </button>
              </div>
            </div>
            <div class="grid gap-3 sm:grid-cols-2">
              <div>
                <label class="block font-semibold mb-1">Title</label>
                <input v-model="editing.title" required type="text" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]" />
              </div>
              <div>
                <label class="block font-semibold mb-1">Subcategory</label>
                <input v-model="editing.subcategory" type="text" placeholder="e.g. Server Setup, Staging, DataTables" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]" />
              </div>
            </div>

            <div class="grid gap-3 sm:grid-cols-3">
              <div>
                <label class="block font-semibold mb-1">Section</label>
                <select v-model="editing.section" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]">
                  <option v-for="sec in SECTIONS" :key="sec.id" :value="sec.id">{{ sec.label }}</option>
                </select>
              </div>
              <div>
                <label class="block font-semibold mb-1">Code Language</label>
                <select v-model="editing.code_language" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]">
                  <option value="">None</option>
                  <option value="sql">SQL</option>
                  <option value="javascript">JavaScript</option>
                  <option value="html">HTML</option>
                  <option value="unipaas">uniPaaS</option>
                  <option value="powershell">PowerShell</option>
                  <!-- Gene - Dec 23, 2026: Add Python option to match seed snippets -->
                  <option value="python">Python</option>
                  <option value="bash">Bash</option>
                  <option value="git">Git</option>
                  <option value="csharp">C#</option>
                  <option value="dart">Dart</option>
                </select>
              </div>
              <div class="flex items-end pb-2">
                <label class="inline-flex items-center gap-2 font-semibold cursor-pointer">
                  <input v-model="editing.is_pinned" type="checkbox" class="h-4 w-4 accent-[#0A8F5C]" />
                  Pin to top
                </label>
              </div>
            </div>

            <div>
              <label class="block font-semibold mb-1">Summary</label>
              <input v-model="editing.summary" type="text" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]" />
            </div>

            <div>
              <label class="block font-semibold mb-1">Tags (comma separated)</label>
              <input v-model="editing.tagsText" type="text" placeholder="sql, staging, checklist" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]" />
            </div>

            <!-- Modal Sub-Tabs -->
            <div class="flex flex-wrap gap-1.5 border-b border-[#E2EDE7] pb-2 dark:border-[#1E332B]">
              <button
                type="button"
                @click="editTab = 'content'"
                class="rounded-lg px-3 py-1.5 font-semibold"
                :class="editTab === 'content' ? 'bg-[#0A8F5C] text-white' : 'text-[#4B6359] hover:bg-[#ECF7F1] dark:text-[#98B3A7] dark:hover:bg-[#172821]'"
              >
                Notes &amp; Code
              </button>
              <button
                type="button"
                @click="editTab = 'subtasks'"
                class="rounded-lg px-3 py-1.5 font-semibold"
                :class="editTab === 'subtasks' ? 'bg-[#0A8F5C] text-white' : 'text-[#4B6359] hover:bg-[#ECF7F1] dark:text-[#98B3A7] dark:hover:bg-[#172821]'"
              >
                Sub-Tasks ({{ editing.subtasks.length }})
              </button>
              <button
                type="button"
                @click="editTab = 'diagram'"
                class="rounded-lg px-3 py-1.5 font-semibold"
                :class="editTab === 'diagram' ? 'bg-[#0A8F5C] text-white' : 'text-[#4B6359] hover:bg-[#ECF7F1] dark:text-[#98B3A7] dark:hover:bg-[#172821]'"
              >
                Flow Diagram
              </button>
            </div>

            <!-- Tab: Notes & Code -->
            <div v-show="editTab === 'content'" class="space-y-3">
              <div>
                <label class="block font-semibold mb-1">Markdown Notes</label>
                <textarea
                  v-model="editing.content_md"
                  rows="7"
                  placeholder="Plain steps, rules, or Markdown tables..."
                  class="w-full rounded-xl border border-[#DCEAE2] bg-[#F6FAF8] p-3 font-mono text-xs focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#0B1411]"
                ></textarea>
              </div>
              <div>
                <label class="block font-semibold mb-1">Code / SQL Snippet</label>
                <textarea
                  v-model="editing.code_snippet"
                  rows="8"
                  placeholder="Paste copy-ready SQL or code (no passwords or keys)..."
                  class="w-full rounded-xl border border-[#1E332B] bg-[#0B1411] p-3 font-mono text-xs text-[#D8EFE2] focus:border-[#0A8F5C] focus:outline-none"
                ></textarea>
              </div>
            </div>

            <!-- Tab: Sub-Tasks -->
            <div v-show="editTab === 'subtasks'" class="space-y-3">
              <div
                v-for="(st, idx) in editing.subtasks"
                :key="`est-${idx}`"
                class="rounded-xl border border-[#DCEAE2] bg-[#F6FAF8] p-3 space-y-2 dark:border-[#1E332B] dark:bg-[#0F1B17]"
              >
                <div class="flex items-center gap-2">
                  <span class="font-mono text-[10px] font-bold text-[#4B6359]">#{{ idx + 1 }}</span>
                  <input
                    v-model="st.title"
                    type="text"
                    required
                    placeholder="Step title"
                    class="flex-1 rounded-lg border border-[#DCEAE2] bg-white px-2.5 py-1.5 dark:border-[#1E332B] dark:bg-[#0B1411]"
                  />
                  <button type="button" :disabled="idx === 0" @click="swapDraftSubtask(idx, idx - 1)" class="rounded p-1 hover:bg-[#ECF7F1] disabled:opacity-30">
                    <ChevronUp class="h-3.5 w-3.5" />
                  </button>
                  <button type="button" :disabled="idx === editing.subtasks.length - 1" @click="swapDraftSubtask(idx, idx + 1)" class="rounded p-1 hover:bg-[#ECF7F1] disabled:opacity-30">
                    <ChevronDown class="h-3.5 w-3.5" />
                  </button>
                  <button type="button" @click="editing.subtasks.splice(idx, 1)" class="rounded p-1 text-red-600 hover:bg-red-50">
                    <Trash2 class="h-3.5 w-3.5" />
                  </button>
                </div>
                <div class="grid gap-2 sm:grid-cols-2">
                  <input v-model="st.details" type="text" placeholder="Details / what to check" class="rounded-lg border border-[#DCEAE2] bg-white px-2.5 py-1.5 dark:border-[#1E332B] dark:bg-[#0B1411]" />
                  <input v-model="st.command_hint" type="text" placeholder="Optional command / SQL hint" class="rounded-lg border border-[#DCEAE2] bg-white px-2.5 py-1.5 font-mono text-[11px] dark:border-[#1E332B] dark:bg-[#0B1411]" />
                </div>
              </div>
              <button
                type="button"
                @click="editing.subtasks.push({ id: null, title: '', details: '', command_hint: '', is_done: false })"
                class="myflo-btn-secondary !text-xs"
              >
                <Plus class="h-3.5 w-3.5" />
                Add Sub-Task
              </button>
            </div>

            <!-- Tab: Flow Diagram -->
            <div v-show="editTab === 'diagram'" class="space-y-3">
              <div class="flex flex-wrap items-center justify-between gap-2">
                <select v-model="editing.diagram_kind" class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]">
                  <option value="">No Diagram</option>
                  <option value="workflow">Visual Workflow (JSON)</option>
                  <option value="mermaid">Mermaid Diagram</option>
                </select>
                <button
                  type="button"
                  @click="loadStarterDiagram"
                  class="myflo-btn-secondary !text-xs"
                >
                  Load Starter Flow
                </button>
              </div>
              <textarea
                v-if="editing.diagram_kind"
                v-model="editing.diagram_code"
                rows="10"
                placeholder="Workflow JSON or Mermaid syntax..."
                class="w-full rounded-xl border border-[#1E332B] bg-[#0B1411] p-3 font-mono text-[11px] text-[#D8EFE2] focus:border-[#0A8F5C] focus:outline-none"
              ></textarea>
              <div
                v-if="editing.diagram_kind && editing.diagram_code"
                class="overflow-hidden rounded-xl border border-[#DCEAE2] dark:border-[#1E332B]"
              >
                <WorkflowThumbnail :kind="editing.diagram_kind" :code="editing.diagram_code" height-class="h-44" />
              </div>
            </div>
          </div>

          <div class="flex justify-end gap-2 border-t border-[#E2EDE7] px-5 py-3 dark:border-[#1E332B]">
            <button type="button" @click="editing = null" class="myflo-btn-secondary">Cancel</button>
            <button type="submit" :disabled="saving" class="myflo-btn-primary">
              {{ saving ? 'Saving...' : 'Save Gem' }}
            </button>
          </div>
        </form>
      </div>
    </Teleport>

    <!-- Audit History Drawer -->
    <RecordHistoryDrawer
      :open="Boolean(historyItem)"
      entity-type="dev_playbook"
      :entity-id="historyItem?.id || ''"
      :title="historyItem?.title || ''"
      :subtitle="historyItem?.slug || ''"
      @close="historyItem = null"
    />
  </div>
</template>

<script setup>
// Gene - Dec, 23, 2026: Dev Playbook state, filtering, sub-task checklists, and visual flow editing
// import { computed, onMounted, reactive, ref } from 'vue'
// Gene - Dec, 25, 2026: close playbook modals cleanly on Escape key
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import {
  BookMarked,
  Check,
  ChevronDown,
  ChevronUp,
  Copy,
  History,
  ListChecks,
  Pin,
  Plus,
  RefreshCw,
  RotateCcw,
  Search,
  SquarePen,
  Trash2,
  Workflow,
  X
} from 'lucide-vue-next'
import ArticleRenderer from '@/components/reader/ArticleRenderer.vue'
import ActionIconButton from '@/components/shared/ActionIconButton.vue'
import RecordHistoryDrawer from '@/components/shared/RecordHistoryDrawer.vue'
import WorkflowThumbnail from '@/components/shared/WorkflowThumbnail.vue'
import { apiRequest } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'

const SECTIONS = [
  { id: 'standards', label: 'Standards' },
  { id: 'flows', label: 'Flows & Runbooks' },
  { id: 'sql', label: 'SQL Vault' },
  { id: 'snippets', label: 'Snippets' },
  { id: 'reusable', label: 'Reusable' },
  { id: 'testing', label: 'Testing & QA' },
  { id: 'lessons', label: 'Lessons' },
  { id: 'tools', label: 'Tools & Wrapper' }
]

const STARTER_WORKFLOW = {
  v: 1,
  title: 'Custom Runbook Flow',
  background: 'grid',
  nodes: [
    { id: 'n1', shape: 'pill', label: '1. Prepare', subtitle: 'Check prereqs', x: 48, y: 120, w: 168, h: 60, color: 'emerald' },
    { id: 'n2', shape: 'rect', label: '2. Execute', subtitle: 'Run step or SQL', x: 280, y: 114, w: 176, h: 72, color: 'blue' },
    { id: 'n3', shape: 'pill', label: '3. Verify', subtitle: 'Smoke test', x: 520, y: 120, w: 168, h: 60, color: 'teal' }
  ],
  edges: [
    { id: 'e1', from: 'n1', to: 'n2', label: '', style: 'solid', arrow: 'forward', color: 'emerald', fromPort: 'right', toPort: 'left' },
    { id: 'e2', from: 'n2', to: 'n3', label: '', style: 'solid', arrow: 'forward', color: 'blue', fromPort: 'right', toPort: 'left' }
  ]
}

const auth = useAuthStore()
const ui = useUiStore()

const loading = ref(false)
const saving = ref(false)
const reseeding = ref(false)
const subtaskSaving = ref(false)
const items = ref([])
const allTotal = ref(0)
const sectionCounts = ref({})
const languages = ref([])
const canManage = ref(auth.hasPermission('dev_playbook.manage'))
const activeItem = ref(null)
const editing = ref(null)
const editTab = ref('content')
const historyItem = ref(null)
const copiedKey = ref('')

const filters = reactive({
  q: '',
  section: 'all',
  language: 'all',
  pinned_only: false,
  has_diagram: false,
  has_subtasks: false
})

const newSubtask = reactive({
  title: '',
  details: '',
  command_hint: ''
})

let searchTimer = null

const sectionTabs = computed(() => [
  { id: 'all', label: 'All', count: allTotal.value },
  ...SECTIONS.map((s) => ({
    id: s.id,
    label: s.label,
    count: sectionCounts.value[s.id] || 0
  }))
])

function sectionLabel(id) {
  return SECTIONS.find((s) => s.id === id)?.label || id
}

function sectionBadgeClass(id) {
  const base = 'rounded-full px-2 py-0.5 text-[10px] font-bold uppercase'
  const map = {
    standards: 'bg-teal-100 text-teal-800 dark:bg-teal-950/60 dark:text-teal-300',
    flows: 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300',
    sql: 'bg-blue-100 text-blue-800 dark:bg-blue-950/60 dark:text-blue-300',
    snippets: 'bg-violet-100 text-violet-800 dark:bg-violet-950/60 dark:text-violet-300',
    reusable: 'bg-cyan-100 text-cyan-800 dark:bg-cyan-950/60 dark:text-cyan-300',
    testing: 'bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300',
    lessons: 'bg-rose-100 text-rose-800 dark:bg-rose-950/60 dark:text-rose-300',
    tools: 'bg-slate-200 text-slate-800 dark:bg-slate-800 dark:text-slate-200'
  }
  return `${base} ${map[id] || map.tools}`
}

function previewCode(text) {
  return String(text || '').split('\n').slice(0, 4).join('\n')
}

function progressPercent(item) {
  if (!item?.subtask_total) return 0
  return Math.round((item.subtask_done / item.subtask_total) * 100)
}

function debouncedLoad() {
  clearTimeout(searchTimer)
  searchTimer = setTimeout(loadItems, 220)
}

async function loadItems() {
  loading.value = true
  try {
    const params = new URLSearchParams()
    if (filters.q.trim()) params.set('q', filters.q.trim())
    if (filters.section !== 'all') params.set('section', filters.section)
    if (filters.language !== 'all') params.set('language', filters.language)
    if (filters.pinned_only) params.set('pinned_only', 'true')
    if (filters.has_diagram) params.set('has_diagram', 'true')
    if (filters.has_subtasks) params.set('has_subtasks', 'true')

    const res = await apiRequest(`/api/v1/dev-playbook?${params.toString()}`)
    items.value = res.items || []
    allTotal.value = res.all_total || 0
    sectionCounts.value = res.section_counts || {}
    languages.value = res.languages || []
    canManage.value = Boolean(res.can_manage)

    if (activeItem.value) {
      const updated = items.value.find((i) => i.id === activeItem.value.id)
      if (updated) activeItem.value = updated
    }
  } catch (err) {
    ui.notify(err?.message || 'Failed to load Dev Playbook', 'error')
  } finally {
    loading.value = false
  }
}

async function refreshActiveItem(itemId) {
  try {
    const fresh = await apiRequest(`/api/v1/dev-playbook/${itemId}`)
    activeItem.value = fresh
    const idx = items.value.findIndex((i) => i.id === itemId)
    if (idx >= 0) items.value[idx] = fresh
  } catch (err) {
    ui.notify(err?.message || 'Failed to refresh item', 'error')
  }
}

function openDetail(item) {
  activeItem.value = item
  newSubtask.title = ''
  newSubtask.details = ''
  newSubtask.command_hint = ''
}

function openCreateModal() {
  editTab.value = 'content'
  editing.value = {
    id: null,
    title: '',
    section: filters.section !== 'all' ? filters.section : 'snippets',
    subcategory: '',
    summary: '',
    content_md: '',
    code_snippet: '',
    code_language: filters.section === 'sql' ? 'sql' : '',
    diagram_kind: '',
    diagram_code: '',
    tagsText: '',
    is_pinned: false,
    subtasks: []
  }
}

function openEditModal(item) {
  editTab.value = 'content'
  // Gene - Dec, 25, 2026: clear prior conflict notice and track edit_version for optimistic locking
  conflictNotice.value = ''
  editing.value = {
    id: item.id,
    edit_version: item.edit_version || 1,
    title: item.title,
    section: item.section,
    subcategory: item.subcategory || '',
    summary: item.summary || '',
    content_md: item.content_md || '',
    code_snippet: item.code_snippet || '',
    code_language: item.code_language || '',
    diagram_kind: item.diagram_kind || '',
    diagram_code: item.diagram_code || '',
    tagsText: (item.tags || []).join(', '),
    is_pinned: Boolean(item.is_pinned),
    subtasks: (item.subtasks || []).map((st) => ({
      id: st.id,
      title: st.title,
      details: st.details || '',
      command_hint: st.command_hint || '',
      is_done: Boolean(st.is_done)
    }))
  }
}

function swapDraftSubtask(fromIdx, toIdx) {
  const arr = editing.value.subtasks
  const tmp = arr[fromIdx]
  arr[fromIdx] = arr[toIdx]
  arr[toIdx] = tmp
}

function loadStarterDiagram() {
  editing.value.diagram_kind = 'workflow'
  editing.value.diagram_code = JSON.stringify(STARTER_WORKFLOW, null, 2)
}

// async function saveItem() {
//   if (!editing.value) return
//   saving.value = true
//   try {
//     const payload = {
//       title: editing.value.title.trim(),
//       section: editing.value.section,
//       subcategory: editing.value.subcategory.trim(),
//       summary: editing.value.summary.trim(),
//       content_md: editing.value.content_md,
//       code_snippet: editing.value.code_snippet,
//       code_language: editing.value.code_language,
//       diagram_kind: editing.value.diagram_kind,
//       diagram_code: editing.value.diagram_kind ? editing.value.diagram_code : '',
//       tags: editing.value.tagsText
//         .split(',')
//         .map((t) => t.trim())
//         .filter(Boolean),
//       is_pinned: Boolean(editing.value.is_pinned),
//       subtasks: editing.value.subtasks
//         .filter((st) => st.title && st.title.trim())
//         .map((st, idx) => ({
//           id: st.id || null,
//           title: st.title.trim(),
//           details: (st.details || '').trim(),
//           command_hint: (st.command_hint || '').trim(),
//           is_done: Boolean(st.is_done),
//           sort_order: (idx + 1) * 10
//         }))
//     }
//     const saved = editing.value.id
//       ? await apiRequest(`/api/v1/dev-playbook/${editing.value.id}`, { method: 'PATCH', body: payload })
//       : await apiRequest('/api/v1/dev-playbook', { method: 'POST', body: payload })
//
//     ui.notify(editing.value.id ? 'Playbook item updated' : 'Playbook item created')
//     editing.value = null
//     await loadItems()
//     if (activeItem.value && activeItem.value.id === saved.id) {
//       activeItem.value = saved
//     }
//   } catch (err) {
//     ui.notify(err?.message || 'Unable to save playbook item', 'error')
//   } finally {
//     saving.value = false
//   }
// }
// Gene - Dec, 25, 2026: send expected_version on PATCH and surface 409 conflicts with reload/overwrite
const conflictNotice = ref('')

async function reloadEditingLatest() {
  if (!editing.value?.id) return
  try {
    const fresh = await apiRequest(`/api/v1/dev-playbook/${editing.value.id}`)
    openEditModal(fresh)
    ui.notify('Loaded latest playbook version', 'info')
  } catch (err) {
    ui.notify(err?.message || 'Unable to reload latest item', 'error')
  }
}

async function saveItem(forceOverwrite = false) {
  if (!editing.value) return
  const force = forceOverwrite === true
  saving.value = true
  conflictNotice.value = ''
  try {
    const payload = {
      title: editing.value.title.trim(),
      section: editing.value.section,
      subcategory: editing.value.subcategory.trim(),
      summary: editing.value.summary.trim(),
      content_md: editing.value.content_md,
      code_snippet: editing.value.code_snippet,
      code_language: editing.value.code_language,
      diagram_kind: editing.value.diagram_kind,
      diagram_code: editing.value.diagram_kind ? editing.value.diagram_code : '',
      tags: editing.value.tagsText
        .split(',')
        .map((t) => t.trim())
        .filter(Boolean),
      is_pinned: Boolean(editing.value.is_pinned),
      subtasks: editing.value.subtasks
        .filter((st) => st.title && st.title.trim())
        .map((st, idx) => ({
          id: st.id || null,
          title: st.title.trim(),
          details: (st.details || '').trim(),
          command_hint: (st.command_hint || '').trim(),
          is_done: Boolean(st.is_done),
          sort_order: (idx + 1) * 10
        }))
    }
    if (editing.value.id && !force && editing.value.edit_version) {
      payload.expected_version = editing.value.edit_version
    }
    const saved = editing.value.id
      ? await apiRequest(`/api/v1/dev-playbook/${editing.value.id}`, { method: 'PATCH', body: payload })
      : await apiRequest('/api/v1/dev-playbook', { method: 'POST', body: payload })

    ui.notify(editing.value.id ? 'Playbook item updated' : 'Playbook item created')
    editing.value = null
    conflictNotice.value = ''
    await loadItems()
    if (activeItem.value && activeItem.value.id === saved.id) {
      activeItem.value = saved
    }
  } catch (err) {
    if (err?.status === 409) {
      conflictNotice.value = err?.message || 'This playbook item was updated in another session.'
    } else {
      ui.notify(err?.message || 'Unable to save playbook item', 'error')
    }
  } finally {
    saving.value = false
  }
}

async function duplicateItem(item) {
  try {
    const payload = {
      title: `${item.title} (Copy)`,
      section: item.section,
      subcategory: item.subcategory || '',
      summary: item.summary || '',
      content_md: item.content_md || '',
      code_snippet: item.code_snippet || '',
      code_language: item.code_language || '',
      diagram_kind: item.diagram_kind || '',
      diagram_code: item.diagram_code || '',
      tags: item.tags || [],
      is_pinned: false,
      subtasks: (item.subtasks || []).map((st, idx) => ({
        title: st.title,
        details: st.details || '',
        command_hint: st.command_hint || '',
        is_done: false,
        sort_order: (idx + 1) * 10
      }))
    }
    await apiRequest('/api/v1/dev-playbook', { method: 'POST', body: payload })
    ui.notify('Playbook item duplicated')
    await loadItems()
  } catch (err) {
    ui.notify(err?.message || 'Unable to duplicate item', 'error')
  }
}

async function deleteItem(item) {
  const ok = await ui.confirm({
    title: 'Delete Playbook Item?',
    message: `Delete "${item.title}" from Dev Playbook?`,
    confirmLabel: 'Delete',
    tone: 'danger'
  })
  if (!ok) return
  try {
    await apiRequest(`/api/v1/dev-playbook/${item.id}`, { method: 'DELETE' })
    if (activeItem.value?.id === item.id) activeItem.value = null
    ui.notify('Playbook item deleted')
    await loadItems()
  } catch (err) {
    ui.notify(err?.message || 'Unable to delete item', 'error')
  }
}

async function togglePin(item) {
  try {
    const updated = await apiRequest(`/api/v1/dev-playbook/${item.id}`, {
      method: 'PATCH',
      body: {
        is_pinned: !item.is_pinned,
        expected_version: item.edit_version || undefined
      }
    })
    if (activeItem.value?.id === item.id) activeItem.value = updated
    await loadItems()
  } catch (err) {
    ui.notify(err?.message || 'Unable to update pin state', 'error')
  }
}

async function addSubtask(item) {
  if (!newSubtask.title.trim()) return
  subtaskSaving.value = true
  try {
    await apiRequest(`/api/v1/dev-playbook/${item.id}/subtasks`, {
      method: 'POST',
      body: {
        title: newSubtask.title.trim(),
        details: newSubtask.details.trim(),
        command_hint: newSubtask.command_hint.trim()
      }
    })
    newSubtask.title = ''
    newSubtask.details = ''
    newSubtask.command_hint = ''
    await refreshActiveItem(item.id)
  } catch (err) {
    ui.notify(err?.message || 'Unable to add sub-task', 'error')
  } finally {
    subtaskSaving.value = false
  }
}

async function toggleSubtask(item, st) {
  try {
    await apiRequest(`/api/v1/dev-playbook/${item.id}/subtasks/${st.id}`, {
      method: 'PATCH',
      body: { is_done: !st.is_done }
    })
    await refreshActiveItem(item.id)
  } catch (err) {
    ui.notify(err?.message || 'Unable to update sub-task', 'error')
  }
}

async function moveSubtask(item, idx, delta) {
  const list = [...(item.subtasks || [])]
  const target = idx + delta
  if (target < 0 || target >= list.length) return
  const tmp = list[idx]
  list[idx] = list[target]
  list[target] = tmp
  try {
    const updated = await apiRequest(`/api/v1/dev-playbook/${item.id}`, {
      method: 'PATCH',
      body: {
        expected_version: item.edit_version || undefined,
        subtasks: list.map((st, i) => ({
          id: st.id,
          title: st.title,
          details: st.details || '',
          command_hint: st.command_hint || '',
          is_done: Boolean(st.is_done),
          sort_order: (i + 1) * 10
        }))
      }
    })
    activeItem.value = updated
    const itemIdx = items.value.findIndex((i) => i.id === item.id)
    if (itemIdx >= 0) items.value[itemIdx] = updated
  } catch (err) {
    ui.notify(err?.message || 'Unable to reorder sub-tasks', 'error')
  }
}

async function deleteSubtask(item, st) {
  const ok = await ui.confirm({
    title: 'Delete Sub-Task?',
    message: `Delete sub-task "${st.title}"?`,
    confirmLabel: 'Delete',
    tone: 'danger'
  })
  if (!ok) return
  try {
    await apiRequest(`/api/v1/dev-playbook/${item.id}/subtasks/${st.id}`, { method: 'DELETE' })
    await refreshActiveItem(item.id)
  } catch (err) {
    ui.notify(err?.message || 'Unable to delete sub-task', 'error')
  }
}

async function resetSubtasks(item) {
  const ok = await ui.confirm({
    title: 'Reset Checklist?',
    message: `Reset all checked steps on "${item.title}"?`,
    confirmLabel: 'Reset Checklist',
    tone: 'warning'
  })
  if (!ok) return
  try {
    await apiRequest(`/api/v1/dev-playbook/${item.id}/subtasks/reset`, { method: 'POST' })
    ui.notify('Checklist reset')
    await refreshActiveItem(item.id)
  } catch (err) {
    ui.notify(err?.message || 'Unable to reset checklist', 'error')
  }
}

async function restoreMissingDefaults() {
  const ok = await ui.confirm({
    title: 'Restore Missing Defaults?',
    message: 'Restore any missing built-in Dev Playbook items? Your existing edits stay untouched.',
    confirmLabel: 'Restore Defaults',
    tone: 'primary'
  })
  if (!ok) return
  reseeding.value = true
  try {
    const res = await apiRequest('/api/v1/dev-playbook/reseed-missing', { method: 'POST' })
    ui.notify(`Restored ${res.added} missing default item(s)`)
    await loadItems()
  } catch (err) {
    ui.notify(err?.message || 'Unable to restore defaults', 'error')
  } finally {
    reseeding.value = false
  }
}

async function copyText(text, key, msg) {
  try {
    await navigator.clipboard.writeText(String(text || ''))
    copiedKey.value = key
    ui.notify(msg || 'Copied')
    setTimeout(() => {
      if (copiedKey.value === key) copiedKey.value = ''
    }, 1500)
  } catch {
    ui.notify('Copy failed. Select and copy manually.', 'error')
  }
}

// onMounted(loadItems)
// Gene - Dec, 25, 2026: support closing editor/detail modals with Escape key
function handleKeydown(e) {
  if (e.key !== 'Escape') return
  if (historyItem.value) {
    historyItem.value = null
  } else if (editing.value) {
    editing.value = null
  } else if (activeItem.value) {
    activeItem.value = null
  }
}

onMounted(() => {
  loadItems()
  window.addEventListener('keydown', handleKeydown)
})

onBeforeUnmount(() => {
  clearTimeout(searchTimer)
  window.removeEventListener('keydown', handleKeydown)
})
</script>
