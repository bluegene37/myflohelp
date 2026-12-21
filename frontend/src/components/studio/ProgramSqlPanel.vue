<template>
  <!-- Gene - Dec 21, 2026: Redesigned user-friendly SQL Converter workbench panel for uniPaaS programs and subtasks -->
  <div
    class="space-y-2.5"
    :class="isFullscreen
      ? 'fixed inset-0 z-50 flex flex-col bg-[#F4F9F6] p-4 dark:bg-[#0B1411]'
      : ''"
  >
    <div
      v-if="loading"
      class="flex flex-col items-center justify-center gap-2 rounded-2xl border border-[#E2EDE7] bg-[#F8FBFA] px-6 py-16 text-center dark:border-[#1E332B] dark:bg-[#111D18]"
    >
      <RefreshCw class="h-5 w-5 animate-spin text-[#0A8F5C]" />
      <p class="text-xs font-semibold text-[#182922] dark:text-[#E5F2EC]">Loading SQL conversion...</p>
      <p class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">Fetching tasks, parameters, and caller bindings.</p>
    </div>

    <div
      v-else-if="!sqlData || !sqlData.tasks?.length"
      class="rounded-2xl border border-dashed border-[#CBE0D5] bg-[#F8FBFA] px-6 py-12 text-center dark:border-[#244035] dark:bg-[#111D18]"
    >
      <Code2 class="mx-auto h-9 w-9 text-[#0A8F5C]/80" />
      <p class="mt-2.5 text-sm font-bold text-[#182922] dark:text-[#E5F2EC]">
        No SQL conversion stored for this program yet.
      </p>
      <p class="mx-auto mt-1 max-w-md text-xs text-[#4B6359] dark:text-[#98B3A7]">
        Run <strong>Scan Now</strong> with the updated scanner (or import a fresh JSON snapshot) to generate per-task T-SQL and caller parameter bindings.
      </p>
      <div v-if="canScan" class="mt-4">
        <button
          type="button"
          :disabled="scanning"
          @click="emit('trigger-scan')"
          class="myflo-btn-primary !text-xs disabled:opacity-60"
        >
          <RefreshCw v-if="scanning" class="h-3.5 w-3.5 animate-spin" />
          <ScanSearch v-else class="h-3.5 w-3.5" />
          {{ scanning ? 'Scanning...' : 'Run Scan Now' }}
        </button>
      </div>
    </div>

    <template v-else>
      <!-- Top Action Bar -->
      <div class="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-[#DCEAE2] bg-white px-3 py-2 shadow-sm dark:border-[#1E332B] dark:bg-[#121F1A]">
        <div class="flex flex-wrap items-center gap-2">
          <!-- Output Mode Toggle -->
          <div
            class="inline-flex rounded-xl border border-[#D4E6DC] bg-[#F4F9F6] p-0.5 text-[11px] font-semibold dark:border-[#233A31] dark:bg-[#0D1714]"
            role="group"
            aria-label="SQL output mode"
          >
            <button
              type="button"
              @click="injectValues = false"
              title="Output DECLARE @param statements at top of the query"
              class="rounded-lg px-2.5 py-1 transition"
              :class="!injectValues
                ? 'bg-[#0A8F5C] text-white shadow-sm'
                : 'text-[#4B6359] hover:bg-[#ECF7F1] dark:text-[#98B3A7] dark:hover:bg-[#173026]'"
            >
              Parameterized
            </button>
            <button
              type="button"
              @click="injectValues = true"
              title="Inline parameter values and Direct SQL :1 arguments for instant SSMS copy-paste"
              class="rounded-lg px-2.5 py-1 transition"
              :class="injectValues
                ? 'bg-[#0A8F5C] text-white shadow-sm'
                : 'text-[#4B6359] hover:bg-[#ECF7F1] dark:text-[#98B3A7] dark:hover:bg-[#173026]'"
            >
              Executable
            </button>
          </div>

          <!-- Compact Status Pills -->
          <div class="flex flex-wrap items-center gap-1.5 text-[10px] font-semibold">
            <span class="rounded-full bg-[#ECF7F1] px-2 py-0.5 text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]">
              {{ allTasks.length }} {{ allTasks.length === 1 ? 'task' : 'tasks' }}
            </span>
            <span class="rounded-full bg-sky-50 px-2 py-0.5 text-sky-700 dark:bg-sky-950/40 dark:text-sky-300">
              {{ sqlTasksCount }} SQL
            </span>
            <span
              v-if="directSqlCount > 0"
              class="rounded-full bg-amber-50 px-2 py-0.5 text-amber-700 dark:bg-amber-950/40 dark:text-amber-300"
            >
              {{ directSqlCount }} Direct SQL
            </span>
          </div>

          <!-- Active Caller Preview Chip -->
          <div
            v-if="activeCaller"
            class="inline-flex max-w-[260px] items-center gap-1.5 rounded-full border border-blue-200 bg-blue-50 px-2.5 py-0.5 text-[10px] font-semibold text-blue-800 dark:border-blue-800 dark:bg-blue-950/50 dark:text-blue-200"
          >
            <span class="truncate">Caller: #{{ activeCaller.program_id }} {{ activeCaller.program_name }}</span>
            <button
              type="button"
              @click="clearCallerPreview"
              class="rounded-full p-0.5 hover:bg-blue-200/70 dark:hover:bg-blue-900/70"
              title="Clear caller argument preview"
            >
              <X class="h-3 w-3" />
            </button>
          </div>
        </div>

        <!-- Right Controls -->
        <div class="flex flex-wrap items-center gap-1.5">
          <button
            v-if="!externalTasksPane || isFullscreen"
            type="button"
            @click="tasksPaneOpen = !tasksPaneOpen"
            class="inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 text-[11px] font-semibold transition"
            :class="tasksPaneOpen
              ? 'border-[#0A8F5C]/40 bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]'
              : 'border-[#D4E6DC] bg-white text-[#4B6359] hover:bg-[#F4F9F6] dark:border-[#233A31] dark:bg-[#0E1814] dark:text-[#98B3A7]'"
            title="Show or hide the task hierarchy tree"
          >
            <PanelLeft class="h-3.5 w-3.5" />
            <span class="hidden sm:inline">Tasks</span>
          </button>

          <button
            v-if="hasInspectorContent"
            type="button"
            @click="toggleInspector"
            class="inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 text-[11px] font-semibold transition"
            :class="inspectorPaneOpen
              ? 'border-[#0A8F5C]/40 bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]'
              : 'border-[#D4E6DC] bg-white text-[#4B6359] hover:bg-[#F4F9F6] dark:border-[#233A31] dark:bg-[#0E1814] dark:text-[#98B3A7]'"
            title="Show or hide Parameters, Callers, and Sub-Program Calls"
          >
            <SlidersHorizontal class="h-3.5 w-3.5" />
            <span class="hidden sm:inline">Inspector</span>
            <span class="rounded-full bg-black/5 px-1.5 py-0 font-mono text-[9px] dark:bg-white/10">
              {{ inspectorBadgeCount }}
            </span>
          </button>

          <button
            type="button"
            @click="wordWrap = !wordWrap"
            class="inline-flex items-center gap-1 rounded-lg border px-2 py-1.5 text-[11px] font-semibold transition"
            :class="wordWrap
              ? 'border-[#0A8F5C]/40 bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]'
              : 'border-[#D4E6DC] bg-white text-[#4B6359] hover:bg-[#F4F9F6] dark:border-[#233A31] dark:bg-[#0E1814] dark:text-[#98B3A7]'"
            title="Toggle line wrapping"
          >
            <WrapText class="h-3.5 w-3.5" />
          </button>

          <button
            v-if="!standalone && !isFullscreen"
            type="button"
            @click="emitOpenWorkbench"
            class="inline-flex items-center gap-1 rounded-lg border border-sky-200 bg-sky-50 px-2.5 py-1.5 text-[11px] font-semibold text-sky-700 transition hover:bg-sky-100 dark:border-sky-900/60 dark:bg-sky-950/40 dark:text-sky-300"
            title="Open in full SQL Converter workbench"
          >
            <ExternalLink class="h-3.5 w-3.5" />
            <span class="hidden sm:inline">Workbench</span>
          </button>

          <button
            type="button"
            @click="isFullscreen = !isFullscreen"
            class="inline-flex items-center gap-1 rounded-lg border border-[#D4E6DC] bg-white px-2 py-1.5 text-[11px] font-semibold text-[#4B6359] transition hover:bg-[#F4F9F6] dark:border-[#233A31] dark:bg-[#0E1814] dark:text-[#98B3A7]"
            :title="isFullscreen ? 'Exit fullscreen (Esc)' : 'Expand SQL viewer fullscreen'"
          >
            <Minimize2 v-if="isFullscreen" class="h-3.5 w-3.5" />
            <Maximize2 v-else class="h-3.5 w-3.5" />
          </button>

          <button
            type="button"
            @click="copySql"
            class="inline-flex items-center gap-1 rounded-lg bg-[#0A8F5C] px-3 py-1.5 text-[11px] font-semibold text-white shadow-sm transition hover:bg-[#077349]"
          >
            <Check v-if="copied" class="h-3.5 w-3.5" />
            <Copy v-else class="h-3.5 w-3.5" />
            {{ copied ? 'Copied!' : 'Copy SQL' }}
          </button>

          <button
            type="button"
            @click="downloadSql"
            class="inline-flex items-center gap-1 rounded-lg border border-[#D4E6DC] bg-white px-2.5 py-1.5 text-[11px] font-semibold text-[#182922] transition hover:bg-[#ECF7F1] dark:border-[#233A31] dark:bg-[#0E1814] dark:text-[#E5F2EC] dark:hover:bg-[#173026]"
            title="Download rendered SQL as a .sql file"
          >
            <Download class="h-3.5 w-3.5" />
            <span class="hidden sm:inline">.sql</span>
          </button>
        </div>
      </div>

      <!-- Compact Inspector Quick Strip (when inspector is collapsed) -->
      <div
        v-if="hasInspectorContent && !inspectorPaneOpen"
        class="flex flex-wrap items-center gap-1.5 rounded-xl border border-[#E2EDE7] bg-[#F8FBFA] px-3 py-1.5 text-[11px] dark:border-[#1E332B] dark:bg-[#111D18]"
      >
        <span class="font-semibold text-[#4B6359] dark:text-[#98B3A7]">Quick inspect:</span>
        <button
          v-if="visibleParams.length"
          type="button"
          @click="openInspectorTab('params')"
          class="inline-flex items-center gap-1 rounded-full border border-sky-200 bg-sky-50 px-2.5 py-0.5 font-semibold text-sky-700 transition hover:bg-sky-100 dark:border-sky-900/60 dark:bg-sky-950/40 dark:text-sky-300"
        >
          Params ({{ visibleParams.length }})
        </button>
        <button
          v-if="callers.length"
          type="button"
          @click="openInspectorTab('callers')"
          class="inline-flex items-center gap-1 rounded-full border border-blue-200 bg-blue-50 px-2.5 py-0.5 font-semibold text-blue-700 transition hover:bg-blue-100 dark:border-blue-900/60 dark:bg-blue-950/40 dark:text-blue-300"
        >
          Callers ({{ callers.length }})
        </button>
        <button
          v-if="callees.length"
          type="button"
          @click="openInspectorTab('calls')"
          class="inline-flex items-center gap-1 rounded-full border border-purple-200 bg-purple-50 px-2.5 py-0.5 font-semibold text-purple-700 transition hover:bg-purple-100 dark:border-purple-900/60 dark:bg-purple-950/40 dark:text-purple-300"
        >
          Calls ({{ callees.length }})
        </button>
        <span v-if="editedParamCount > 0 && !injectValues" class="ml-auto text-[10px] text-[#077349] dark:text-[#72CA9B]">
          {{ editedParamCount }} value{{ editedParamCount === 1 ? '' : 's' }} set &mdash;
          <button type="button" @click="injectValues = true" class="font-bold underline">Switch to Executable</button>
        </span>
      </div>

      <!-- Main Workbench Grid -->
      <div
        class="grid min-h-0 gap-3"
        :class="[
          isFullscreen ? 'flex-1 overflow-hidden' : '',
          workbenchGridClass
        ]"
      >
        <!-- Left Pane: Task Hierarchy Tree -->
        <aside
          v-if="showInternalTasksPane"
          class="flex min-h-0 flex-col rounded-2xl border border-[#E2EDE7] bg-white p-2.5 dark:border-[#1E332B] dark:bg-[#0E1814]"
          :class="isFullscreen ? 'h-full overflow-hidden' : ''"
        >
          <!-- All Tasks button -->
          <button
            type="button"
            @click="selectedTaskKey = 'all'"
            class="flex w-full items-center justify-between rounded-xl px-2.5 py-2 text-left text-xs font-bold transition"
            :class="selectedTaskKey === 'all'
              ? 'bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]'
              : 'text-[#182922] hover:bg-[#F6FAF8] dark:text-[#E5F2EC] dark:hover:bg-[#172821]'"
          >
            <span>All Tasks</span>
            <span class="rounded-full bg-black/5 px-2 py-0.5 font-mono text-[10px] dark:bg-white/10">
              {{ hideLogicOnly && logicOnlyCount > 0 ? `${sqlTasksCount}/${allTasks.length}` : allTasks.length }}
            </span>
          </button>

          <!-- Filter controls -->
          <div class="mt-2 space-y-1.5 border-b border-[#EEF4F1] pb-2 dark:border-[#1E332B]">
            <div class="flex flex-wrap items-center justify-between gap-1.5">
              <button
                v-if="logicOnlyCount > 0"
                type="button"
                @click="hideLogicOnly = !hideLogicOnly"
                class="inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[10px] font-semibold transition"
                :class="hideLogicOnly
                  ? 'border-[#0A8F5C]/40 bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]'
                  : 'border-[#DCEAE2] text-[#4B6359] hover:bg-[#F6FAF8] dark:border-[#233A31] dark:text-[#98B3A7]'"
                :title="hideLogicOnly ? 'Logic-only tasks are hidden. Click to show all tasks.' : 'Click to hide tasks without SQL data sources.'"
              >
                SQL Only ({{ sqlTasksCount }}/{{ allTasks.length }})
              </button>
              <span v-else class="text-[10px] font-medium text-[#4B6359] dark:text-[#98B3A7]">
                All tasks have data sources
              </span>

              <div v-if="hasNestedParents" class="flex items-center gap-1.5 text-[10px] font-semibold text-[#0A8F5C]">
                <button type="button" @click="expandAllTasks" class="hover:underline">Expand</button>
                <span class="text-[#CBE0D5]">|</span>
                <button type="button" @click="collapseAllTasks" class="hover:underline">Collapse</button>
              </div>
            </div>

            <div v-if="allTasks.length > 5" class="relative">
              <Search class="pointer-events-none absolute left-2 top-1.5 h-3.5 w-3.5 text-[#789689]" />
              <input
                v-model="taskSearch"
                type="text"
                placeholder="Filter tasks or tables..."
                class="w-full rounded-lg border border-[#DCEAE2] bg-[#F8FBFA] py-1 pl-7 pr-6 text-[11px] text-[#182922] focus:border-[#0A8F5C] focus:outline-none dark:border-[#233A31] dark:bg-[#111D18] dark:text-[#E5F2EC]"
              />
              <button
                v-if="taskSearch"
                type="button"
                @click="taskSearch = ''"
                class="absolute right-1.5 top-1 rounded p-0.5 text-[#789689] hover:text-[#182922] dark:hover:text-white"
              >
                <X class="h-3 w-3" />
              </button>
            </div>
          </div>

          <!-- Task List -->
          <div
            class="mt-1.5 space-y-0.5 overflow-y-auto pr-0.5"
            :class="treeHeightClass"
          >
            <div
              v-if="!visibleTreeTasks.length"
              class="rounded-xl border border-dashed border-[#DCEAE2] px-3 py-6 text-center text-[11px] text-[#4B6359] dark:border-[#233A31] dark:text-[#98B3A7]"
            >
              <p>No tasks match this filter.</p>
              <button
                v-if="hideLogicOnly && logicOnlyCount > 0"
                type="button"
                @click="hideLogicOnly = false"
                class="mt-2 font-semibold text-[#0A8F5C] hover:underline"
              >
                Show Logic Tasks
              </button>
            </div>

            <div
              v-for="t in visibleTreeTasks"
              :key="taskKey(t)"
              class="group flex items-start gap-1 rounded-xl px-1.5 py-1.5 transition"
              :style="{ paddingLeft: `${Math.min(t.level || 0, 5) * 10 + 6}px` }"
              :class="selectedTaskKey === taskKey(t)
                ? 'bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]'
                : 'text-[#182922] hover:bg-[#F6FAF8] dark:text-[#DCEAE4] dark:hover:bg-[#172821]'"
            >
              <button
                v-if="taskHasChildren(t) && !taskSearch.trim()"
                type="button"
                @click.stop="toggleTaskCollapse(t)"
                class="mt-0.5 shrink-0 rounded p-0.5 text-[#5D7A6E] hover:bg-black/5 dark:text-[#98B3A7] dark:hover:bg-white/10"
                :title="isTaskCollapsed(t) ? 'Expand subtasks' : 'Collapse subtasks'"
              >
                <ChevronRight v-if="isTaskCollapsed(t)" class="h-3.5 w-3.5" />
                <ChevronDown v-else class="h-3.5 w-3.5" />
              </button>
              <span v-else class="mt-0.5 w-4 shrink-0"></span>

              <button
                type="button"
                @click="selectedTaskKey = taskKey(t)"
                class="min-w-0 flex-1 text-left"
              >
                <div class="flex items-center justify-between gap-1">
                  <span class="truncate font-mono text-[10px] font-semibold">
                    #{{ sqlData.program.program_id }}{{ t.hierarchy_path ? `.${t.hierarchy_path}` : '' }}
                  </span>
                  <div class="flex shrink-0 items-center gap-1">
                    <span
                      v-if="(t.params || []).length > 0"
                      class="rounded bg-sky-50 px-1 py-0.5 font-mono text-[9px] font-bold text-sky-700 dark:bg-sky-950/50 dark:text-sky-300"
                      :title="`${t.params.length} parameters`"
                    >
                      @{{ t.params.length }}
                    </span>
                    <span class="rounded px-1 py-0.5 text-[9px] font-bold" :class="kindBadgeClass(t.task_kind)">
                      {{ kindLabel(t.task_kind) }}
                    </span>
                  </div>
                </div>
                <div class="truncate text-[11px] font-medium">
                  {{ t.description || (t.level === 0 ? 'Main Task' : 'Subtask') }}
                </div>
                <div v-if="t.main_table" class="truncate font-mono text-[10px] text-[#4B6359] dark:text-[#98B3A7]">
                  {{ t.main_table }}
                </div>
              </button>
            </div>
          </div>
        </aside>

        <!-- Center Pane: SQL Context Header + Find Bar + Dark Code Canvas -->
        <div class="flex min-h-0 min-w-0 flex-col overflow-hidden rounded-2xl border border-[#1E332B] bg-[#0D1612] shadow-sm">
          <!-- Context Sub-Header -->
          <div class="flex flex-wrap items-center justify-between gap-2 border-b border-[#1E332B] bg-[#12201A] px-3 py-2 text-[11px] text-[#DCEAE4]">
            <div class="flex min-w-0 flex-wrap items-center gap-1.5">
              <span class="truncate font-semibold text-[#EDF5F0]">
                {{ activeContextTitle }}
              </span>
              <span
                v-if="selectedTask?.initial_mode"
                class="rounded bg-[#1E332B] px-1.5 py-0.5 font-mono text-[10px] font-semibold text-[#98B3A7]"
              >
                {{ initialModeLabel(selectedTask.initial_mode) }}
              </span>
              <span
                v-if="selectedTask?.data_source"
                class="rounded bg-[#1E332B] px-1.5 py-0.5 text-[10px] text-[#98B3A7]"
              >
                {{ selectedTask.data_source }}
              </span>
              <button
                v-if="selectedTask?.main_table && resolveTableId(selectedTask.main_table)"
                type="button"
                @click="emitOpenTable(selectedTask.main_table)"
                class="inline-flex items-center gap-1 rounded border border-[#2D5947] bg-[#163126] px-1.5 py-0.5 font-mono text-[10px] font-semibold text-[#72CA9B] transition hover:bg-[#1E4435]"
                title="Jump to this table in Database Map"
              >
                <Table2 class="h-2.5 w-2.5" />
                {{ selectedTask.main_table }}
              </button>
              <span
                v-else-if="selectedTask?.main_table"
                class="rounded bg-[#1E332B] px-1.5 py-0.5 font-mono text-[10px] text-[#A7F3D0]"
              >
                {{ selectedTask.main_table }}
              </span>
            </div>

            <!-- Inline Find in SQL -->
            <div class="flex items-center gap-1">
              <div class="relative flex items-center">
                <Search class="pointer-events-none absolute left-2 h-3 w-3 text-[#6E8F81]" />
                <input
                  ref="findInputRef"
                  v-model="sqlSearch"
                  type="text"
                  placeholder="Find in SQL..."
                  @keydown.enter.exact.prevent="nextMatch"
                  @keydown.enter.shift.prevent="prevMatch"
                  @keydown.esc.stop="sqlSearch = ''"
                  class="w-36 rounded-lg border border-[#244035] bg-[#0B1310] py-1 pl-6 pr-6 text-[11px] text-[#E5F2EC] placeholder-[#5D7A6E] focus:border-[#0A8F5C] focus:outline-none sm:w-44"
                />
                <button
                  v-if="sqlSearch"
                  type="button"
                  @click="sqlSearch = ''"
                  class="absolute right-1.5 rounded p-0.5 text-[#6E8F81] hover:text-white"
                  title="Clear search"
                >
                  <X class="h-3 w-3" />
                </button>
              </div>
              <template v-if="sqlSearch.trim()">
                <span class="min-w-[44px] text-center font-mono text-[10px] text-[#98B3A7]">
                  {{ matchedLines.length ? `${activeMatchIdx + 1}/${matchedLines.length}` : '0/0' }}
                </span>
                <button
                  type="button"
                  :disabled="!matchedLines.length"
                  @click="prevMatch"
                  class="rounded border border-[#244035] bg-[#0E1814] p-1 text-[#98B3A7] transition hover:bg-[#1A2D26] hover:text-white disabled:opacity-40"
                  title="Previous match (Shift+Enter)"
                >
                  <ChevronUp class="h-3 w-3" />
                </button>
                <button
                  type="button"
                  :disabled="!matchedLines.length"
                  @click="nextMatch"
                  class="rounded border border-[#244035] bg-[#0E1814] p-1 text-[#98B3A7] transition hover:bg-[#1A2D26] hover:text-white disabled:opacity-40"
                  title="Next match (Enter)"
                >
                  <ChevronDown class="h-3 w-3" />
                </button>
              </template>
            </div>
          </div>

          <!-- Direct SQL :1 / :2 Positional Arg Strip -->
          <div
            v-if="activeDirectSqlArgs.length"
            class="flex flex-wrap items-center gap-1.5 border-b border-amber-900/50 bg-amber-950/30 px-3 py-1.5 text-[10px]"
          >
            <span class="font-bold uppercase tracking-wide text-amber-300">Direct SQL Args:</span>
            <span
              v-for="(arg, ai) in activeDirectSqlArgs"
              :key="ai"
              class="inline-flex items-center gap-1 rounded border border-amber-800/60 bg-amber-950/60 px-1.5 py-0.5 font-mono text-amber-100"
            >
              <span class="font-bold text-amber-300">:{{ arg.index }}</span>
              <span class="text-amber-500/80">&larr;</span>
              <span>{{ arg.expression || '(empty)' }}</span>
            </span>
          </div>

          <!-- Empty SQL state when logic-only tasks are filtered out -->
          <div
            v-if="allLogicHidden"
            class="flex flex-1 flex-col items-center justify-center gap-2 px-6 py-16 text-center text-[#98B3A7]"
          >
            <p class="text-sm font-semibold text-[#E5F2EC]">This program only has logic tasks (no SQL data source).</p>
            <button
              type="button"
              @click="hideLogicOnly = false"
              class="rounded-lg border border-[#2D5947] bg-[#163126] px-3 py-1.5 text-xs font-semibold text-[#72CA9B] transition hover:bg-[#1E4435]"
            >
              Show Logic Tasks ({{ allTasks.length }})
            </button>
          </div>

          <!-- Scrollable Code Table -->
          <div
            v-else
            ref="codeScrollRef"
            class="flex-1 overflow-auto"
            :class="codeHeightClass"
          >
            <table class="w-full border-collapse font-mono text-[12px] leading-[1.55]">
              <tbody>
                <tr
                  v-for="line in highlightedLines"
                  :key="line.num"
                  :data-sql-line="line.num"
                  class="transition-colors"
                  :class="line.num === activeMatchLineNum
                    ? 'bg-amber-500/15'
                    : (line.matchCount > 0 ? 'bg-amber-500/5 hover:bg-amber-500/10' : 'hover:bg-[#15241E]')"
                >
                  <td
                    class="sticky left-0 w-12 select-none border-r border-[#1E332B] bg-[#0B1310] px-2.5 text-right align-top text-[11px]"
                    :class="line.num === activeMatchLineNum ? 'font-bold text-amber-300' : 'text-[#557367]'"
                  >
                    {{ line.num }}
                  </td>
                  <td
                    class="px-3.5 text-[#DCEAE4]"
                    :class="wordWrap ? 'whitespace-pre-wrap break-words' : 'whitespace-pre'"
                    v-html="line.html"
                  ></td>
                </tr>
              </tbody>
            </table>
          </div>

          <!-- Status Footer -->
          <div class="flex flex-wrap items-center justify-between gap-2 border-t border-[#1E332B] bg-[#0B1310] px-3 py-1.5 text-[10px] text-[#789689]">
            <div class="flex flex-wrap items-center gap-2">
              <span class="font-mono">{{ highlightedLines.length }} lines</span>
              <span>&bull;</span>
              <span>{{ injectValues ? 'Executable T-SQL (inline values)' : 'Parameterized T-SQL (DECLARE @Params)' }}</span>
            </div>
            <div class="hidden sm:block">
              <template v-if="visibleParams.length && !injectValues">
                Tip: Enter parameter values in the Inspector, then switch to <strong>Executable</strong> for SSMS paste.
              </template>
              <template v-else-if="injectValues">
                Values are inlined directly into queries. Review before executing on production data.
              </template>
            </div>
          </div>
        </div>

        <!-- Right / Collapsible Inspector Pane: Params | Callers | Calls -->
        <aside
          v-if="hasInspectorContent && inspectorPaneOpen"
          class="flex min-h-0 flex-col overflow-hidden rounded-2xl border border-[#E2EDE7] bg-white dark:border-[#1E332B] dark:bg-[#0E1814]"
          :class="[
            isFullscreen ? 'h-full' : '',
            !isWideWorkbench ? 'order-first' : ''
          ]"
        >
          <!-- Inspector Tab Header -->
          <div class="flex items-center justify-between border-b border-[#E2EDE7] bg-[#F8FBFA] px-2 py-1.5 dark:border-[#1E332B] dark:bg-[#111D18]">
            <div class="flex items-center gap-1 text-[11px] font-semibold">
              <button
                type="button"
                @click="inspectorTab = 'params'"
                class="rounded-lg px-2 py-1 transition"
                :class="inspectorTab === 'params'
                  ? 'bg-[#0A8F5C] text-white'
                  : 'text-[#4B6359] hover:bg-[#ECF7F1] dark:text-[#98B3A7] dark:hover:bg-[#173026]'"
              >
                Params ({{ visibleParams.length }})
              </button>
              <button
                type="button"
                @click="inspectorTab = 'callers'"
                class="rounded-lg px-2 py-1 transition"
                :class="inspectorTab === 'callers'
                  ? 'bg-blue-600 text-white'
                  : 'text-[#4B6359] hover:bg-blue-50 dark:text-[#98B3A7] dark:hover:bg-blue-950/40'"
              >
                Callers ({{ callers.length }})
              </button>
              <button
                type="button"
                @click="inspectorTab = 'calls'"
                class="rounded-lg px-2 py-1 transition"
                :class="inspectorTab === 'calls'
                  ? 'bg-purple-600 text-white'
                  : 'text-[#4B6359] hover:bg-purple-50 dark:text-[#98B3A7] dark:hover:bg-purple-950/40'"
              >
                Calls ({{ callees.length }})
              </button>
            </div>
            <button
              type="button"
              @click="inspectorPaneOpen = false"
              class="rounded p-1 text-[#4B6359] hover:bg-[#ECF7F1] dark:text-[#98B3A7]"
              title="Hide inspector"
            >
              <X class="h-3.5 w-3.5" />
            </button>
          </div>

          <!-- Inspector Body -->
          <div
            class="flex-1 overflow-y-auto p-2.5 text-xs"
            :class="inspectorHeightClass"
          >
            <!-- PARAMS TAB -->
            <div v-if="inspectorTab === 'params'" class="space-y-2.5">
              <div v-if="!visibleParams.length" class="rounded-xl border border-dashed border-[#DCEAE2] p-4 text-center text-[11px] text-[#4B6359] dark:border-[#233A31] dark:text-[#98B3A7]">
                No parameters referenced by the current task selection.
              </div>
              <template v-else>
                <div class="flex items-center justify-between gap-2">
                  <span class="text-[10px] font-bold uppercase tracking-wide text-[#4B6359] dark:text-[#98B3A7]">
                    Editable Values
                  </span>
                  <div class="flex items-center gap-2 text-[11px]">
                    <button
                      v-if="editedParamCount > 0 && !injectValues"
                      type="button"
                      @click="injectValues = true"
                      class="font-semibold text-sky-700 hover:underline dark:text-sky-300"
                    >
                      Inline Now
                    </button>
                    <button
                      type="button"
                      @click="resetParams"
                      class="font-semibold text-[#0A8F5C] hover:underline"
                    >
                      Reset
                    </button>
                  </div>
                </div>

                <!-- Program Parameters -->
                <div v-if="programParams.length" class="space-y-1.5">
                  <div class="text-[10px] font-semibold uppercase tracking-wide text-sky-700 dark:text-sky-300">
                    Program Parameters ({{ programParams.length }})
                  </div>
                  <div
                    v-for="p in programParams"
                    :key="`pp-${p.name}`"
                    class="rounded-xl border border-[#E2EDE7] bg-[#F8FBFA] p-2 dark:border-[#1E332B] dark:bg-[#111D18]"
                  >
                    <div class="flex items-center justify-between gap-1">
                      <span class="truncate font-mono text-[11px] font-bold text-sky-700 dark:text-sky-300">@{{ p.name }}</span>
                      <span class="shrink-0 rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[9px] text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                        {{ p.sql_type }}
                      </span>
                    </div>
                    <div v-if="p.caller_expr" class="mt-0.5 flex flex-wrap items-center gap-1 text-[10px] text-[#4B6359] dark:text-[#98B3A7]">
                      <span>from #{{ activeCaller?.program_id }}:</span>
                      <button
                        v-if="p.source_table && resolveTableId(p.source_table)"
                        type="button"
                        @click="emitOpenTable(p.source_table)"
                        class="font-mono font-semibold text-[#0A8F5C] hover:underline"
                      >
                        {{ p.caller_expr }}
                      </button>
                      <span v-else class="truncate font-mono text-[#077349] dark:text-[#72CA9B]">{{ p.caller_expr }}</span>
                    </div>
                    <div v-else-if="p.source_note" class="mt-0.5 truncate text-[10px] text-[#4B6359] dark:text-[#98B3A7]">
                      {{ p.source_note }}
                    </div>
                    <div class="relative mt-1">
                      <input
                        v-model="paramValues[p.name]"
                        type="text"
                        :placeholder="p.caller_expr || 'NULL'"
                        class="w-full rounded-lg border border-[#D4E6DC] bg-white py-1 pl-2 pr-6 font-mono text-[11px] text-[#182922] focus:border-[#0A8F5C] focus:outline-none dark:border-[#233A31] dark:bg-[#0D1612] dark:text-[#E5F2EC]"
                      />
                      <button
                        v-if="paramValues[p.name]"
                        type="button"
                        @click="delete paramValues[p.name]"
                        class="absolute right-1.5 top-1 rounded p-0.5 text-[#789689] hover:text-[#182922] dark:hover:text-white"
                        title="Clear value"
                      >
                        <X class="h-3 w-3" />
                      </button>
                    </div>
                  </div>
                </div>

                <!-- Enclosing / Global Variables -->
                <div v-if="globalOrParentParams.length" class="space-y-1.5 pt-1">
                  <div class="text-[10px] font-semibold uppercase tracking-wide text-[#4B6359] dark:text-[#98B3A7]">
                    Parent / Global Variables ({{ globalOrParentParams.length }})
                  </div>
                  <div
                    v-for="p in globalOrParentParams"
                    :key="`gp-${p.name}`"
                    class="rounded-xl border border-[#E2EDE7] bg-[#F8FBFA] p-2 dark:border-[#1E332B] dark:bg-[#111D18]"
                  >
                    <div class="flex items-center justify-between gap-1">
                      <span class="truncate font-mono text-[11px] font-semibold text-sky-700 dark:text-sky-300">@{{ p.name }}</span>
                      <span class="shrink-0 rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[9px] text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                        {{ p.sql_type }}
                      </span>
                    </div>
                    <div v-if="p.source_note" class="mt-0.5 truncate text-[10px] text-[#4B6359] dark:text-[#98B3A7]">
                      {{ p.source_note }}
                    </div>
                    <div class="relative mt-1">
                      <input
                        v-model="paramValues[p.name]"
                        type="text"
                        placeholder="NULL"
                        class="w-full rounded-lg border border-[#D4E6DC] bg-white py-1 pl-2 pr-6 font-mono text-[11px] text-[#182922] focus:border-[#0A8F5C] focus:outline-none dark:border-[#233A31] dark:bg-[#0D1612] dark:text-[#E5F2EC]"
                      />
                      <button
                        v-if="paramValues[p.name]"
                        type="button"
                        @click="delete paramValues[p.name]"
                        class="absolute right-1.5 top-1 rounded p-0.5 text-[#789689] hover:text-[#182922] dark:hover:text-white"
                        title="Clear value"
                      >
                        <X class="h-3 w-3" />
                      </button>
                    </div>
                  </div>
                </div>
              </template>
            </div>

            <!-- CALLERS TAB -->
            <div v-else-if="inspectorTab === 'callers'" class="space-y-2">
              <div v-if="!callers.length" class="rounded-xl border border-dashed border-[#DCEAE2] p-4 text-center text-[11px] text-[#4B6359] dark:border-[#233A31] dark:text-[#98B3A7]">
                No main programs call this program.
              </div>
              <template v-else>
                <div class="flex items-center justify-between gap-2">
                  <span class="text-[10px] font-bold uppercase tracking-wide text-blue-700 dark:text-blue-300">
                    Used in Main Programs
                  </span>
                  <button
                    v-if="activeCallerKey"
                    type="button"
                    @click="clearCallerPreview"
                    class="text-[11px] font-semibold text-blue-700 hover:underline dark:text-blue-300"
                  >
                    Clear
                  </button>
                </div>

                <div v-if="callers.length > 4" class="relative">
                  <Search class="pointer-events-none absolute left-2 top-1.5 h-3.5 w-3.5 text-[#789689]" />
                  <input
                    v-model="callerSearch"
                    type="text"
                    placeholder="Filter callers..."
                    class="w-full rounded-lg border border-blue-200 bg-[#F8FBFA] py-1 pl-7 pr-6 text-[11px] focus:border-blue-500 focus:outline-none dark:border-blue-900/60 dark:bg-[#111D18]"
                  />
                  <button
                    v-if="callerSearch"
                    type="button"
                    @click="callerSearch = ''"
                    class="absolute right-1.5 top-1 rounded p-0.5 text-[#789689]"
                  >
                    <X class="h-3 w-3" />
                  </button>
                </div>

                <div
                  v-for="(caller, idx) in filteredCallers"
                  :key="caller._key"
                  class="space-y-1.5 rounded-xl border p-2.5 transition"
                  :class="activeCallerKey === caller._key
                    ? 'border-blue-400 bg-blue-50/70 dark:border-blue-500 dark:bg-blue-950/30'
                    : 'border-blue-100 bg-[#F8FBFA] dark:border-blue-900/40 dark:bg-[#111D18]'"
                >
                  <div class="flex items-start justify-between gap-2">
                    <div class="min-w-0">
                      <button
                        type="button"
                        @click="emitOpenProgram(caller.program_id)"
                        class="text-left text-xs font-bold text-blue-700 hover:underline dark:text-blue-300"
                      >
                        #{{ caller.program_id }} {{ caller.program_name }}
                      </button>
                      <div class="mt-0.5 flex flex-wrap items-center gap-1 text-[10px] text-[#4B6359] dark:text-[#98B3A7]">
                        <span class="truncate">{{ caller.task_path || 'Main Task' }}</span>
                        <span class="rounded bg-blue-100 px-1 py-0.5 text-[9px] font-bold text-blue-800 dark:bg-blue-900/50 dark:text-blue-200">
                          {{ callKindLabel(caller.call_kind) }}
                        </span>
                      </div>
                    </div>
                  </div>

                  <div v-if="caller.arg_bindings?.length" class="flex flex-wrap gap-1">
                    <span
                      v-for="(b, bi) in caller.arg_bindings"
                      :key="bi"
                      class="inline-flex items-center gap-1 rounded border border-[#D4E6DC] bg-white px-1.5 py-0.5 font-mono text-[9.5px] text-[#182922] dark:border-[#233A31] dark:bg-[#0D1612] dark:text-[#DCEAE4]"
                    >
                      <span class="text-sky-700 dark:text-sky-300">@{{ b.param_name || `arg${b.arg_index}` }}</span>
                      <span class="text-[#789689]">&larr;</span>
                      <span class="text-[#077349] dark:text-[#72CA9B]">{{ b.caller_expr || '(empty)' }}</span>
                    </span>
                  </div>

                  <button
                    type="button"
                    @click="toggleCallerPreview(caller, caller._origIdx ?? idx)"
                    class="inline-flex w-full items-center justify-center gap-1 rounded-lg px-2 py-1 text-[10px] font-semibold transition"
                    :class="activeCallerKey === caller._key
                      ? 'bg-blue-600 text-white hover:bg-blue-700'
                      : 'border border-blue-200 bg-white text-blue-700 hover:bg-blue-50 dark:border-blue-800 dark:bg-blue-950/60 dark:text-blue-200'"
                  >
                    <Check v-if="activeCallerKey === caller._key" class="h-3 w-3" />
                    {{ activeCallerKey === caller._key ? 'Active' : 'Apply Caller Args' }}
                  </button>
                </div>
              </template>
            </div>

            <!-- CALLS TAB -->
            <div v-else class="space-y-2">
              <div v-if="!callees.length" class="rounded-xl border border-dashed border-[#DCEAE2] p-4 text-center text-[11px] text-[#4B6359] dark:border-[#233A31] dark:text-[#98B3A7]">
                This program does not call other sub-programs.
              </div>
              <template v-else>
                <div class="text-[10px] font-bold uppercase tracking-wide text-purple-700 dark:text-purple-300">
                  Calls Sub-Programs
                </div>

                <div v-if="callees.length > 4" class="relative">
                  <Search class="pointer-events-none absolute left-2 top-1.5 h-3.5 w-3.5 text-[#789689]" />
                  <input
                    v-model="calleeSearch"
                    type="text"
                    placeholder="Filter called programs..."
                    class="w-full rounded-lg border border-purple-200 bg-[#F8FBFA] py-1 pl-7 pr-6 text-[11px] focus:border-purple-500 focus:outline-none dark:border-purple-900/60 dark:bg-[#111D18]"
                  />
                  <button
                    v-if="calleeSearch"
                    type="button"
                    @click="calleeSearch = ''"
                    class="absolute right-1.5 top-1 rounded p-0.5 text-[#789689]"
                  >
                    <X class="h-3 w-3" />
                  </button>
                </div>

                <div
                  v-for="(callee, idx) in filteredCallees"
                  :key="`callee-${idx}`"
                  class="space-y-1.5 rounded-xl border border-purple-100 bg-[#F8FBFA] p-2.5 dark:border-purple-900/40 dark:bg-[#111D18]"
                >
                  <div class="flex items-start justify-between gap-1.5">
                    <button
                      type="button"
                      @click="emitOpenProgram(callee.program_id, sqlData.program.program_id)"
                      class="text-left text-xs font-bold text-purple-700 hover:underline dark:text-purple-300"
                    >
                      #{{ callee.program_id }} {{ callee.program_name }}
                    </button>
                    <span
                      v-if="callee.sql_task_count > 0"
                      class="shrink-0 rounded bg-sky-50 px-1.5 py-0.5 text-[9px] font-bold text-sky-700 dark:bg-sky-950/50 dark:text-sky-300"
                    >
                      {{ callee.sql_task_count }} SQL
                    </span>
                  </div>
                  <div class="text-[10px] text-[#4B6359] dark:text-[#98B3A7]">
                    {{ callee.task_path || 'Main Task' }} &bull; {{ callKindLabel(callee.call_kind) }}
                  </div>
                  <div v-if="callee.arg_bindings?.length" class="flex flex-wrap gap-1">
                    <span
                      v-for="(b, bi) in callee.arg_bindings.slice(0, 5)"
                      :key="bi"
                      class="rounded border border-[#D4E6DC] bg-white px-1.5 py-0.5 font-mono text-[9.5px] text-[#182922] dark:border-[#233A31] dark:bg-[#0D1612] dark:text-[#DCEAE4]"
                    >
                      @{{ b.param_name || `arg${b.arg_index}` }} &larr; {{ b.caller_expr || '(empty)' }}
                    </span>
                    <span v-if="callee.arg_bindings.length > 5" class="text-[9px] text-[#4B6359] dark:text-[#98B3A7]">
                      +{{ callee.arg_bindings.length - 5 }} more
                    </span>
                  </div>
                  <button
                    type="button"
                    @click="emitOpenProgram(callee.program_id, sqlData.program.program_id)"
                    class="inline-flex w-full items-center justify-center gap-1 rounded-lg border border-purple-200 bg-white px-2 py-1 text-[10px] font-semibold text-purple-700 transition hover:bg-purple-50 dark:border-purple-800 dark:bg-purple-950/50 dark:text-purple-200"
                  >
                    Inspect SQL with Args &rarr;
                  </button>
                </div>
              </template>
            </div>
          </div>
        </aside>
      </div>
    </template>
  </div>
</template>

<script setup>
// Gene - Dec 21, 2026: Redesigned interactive SQL Converter panel with collapsible task tree, find-in-SQL, and 3-tab inspector
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import {
  Check,
  ChevronDown,
  ChevronRight,
  ChevronUp,
  Code2,
  Copy,
  Download,
  ExternalLink,
  Maximize2,
  Minimize2,
  PanelLeft,
  RefreshCw,
  ScanSearch,
  Search,
  SlidersHorizontal,
  Table2,
  WrapText,
  X
} from 'lucide-vue-next'
import {
  buildProgramSql,
  buildTaskTreeMeta,
  collectUniqueParams,
  highlightSqlLines,
  initialModeLabel,
  taskKey
} from '@/utils/sqlFormatter'

const props = defineProps({
  sqlData: { type: Object, default: null },
  loading: { type: Boolean, default: false },
  initialCallerId: { type: Number, default: null },
  standalone: { type: Boolean, default: false },
  canScan: { type: Boolean, default: false },
  scanning: { type: Boolean, default: false },
  // Gene - Dec 21, 2026: allow parent column to host the child task tree
  externalTasksPane: { type: Boolean, default: false },
  selectedTaskKey: { type: String, default: undefined },
  hideLogicOnly: { type: Boolean, default: undefined }
})

const emit = defineEmits(['open-program', 'open-table', 'trigger-scan', 'open-workbench', 'update:selectedTaskKey', 'update:hideLogicOnly'])

// Gene - Dec 21, 2026: support syncing selected task and SQL-only filter with parent column
const internalSelectedTaskKey = ref('all')
const selectedTaskKey = computed({
  get: () => (props.selectedTaskKey !== undefined ? props.selectedTaskKey : internalSelectedTaskKey.value),
  set: (val) => {
    internalSelectedTaskKey.value = val
    emit('update:selectedTaskKey', val)
  }
})
const injectValues = ref(false)
const paramValues = reactive({})
const activeCallerKey = ref('')
const copied = ref(false)
let copyTimer = null

// Gene - Dec 21, 2026: workbench UX controls (pane visibility, task filtering, find-in-SQL, wrap, fullscreen)
const tasksPaneOpen = ref(true)
const inspectorPaneOpen = ref(false)
const inspectorTab = ref('params')
const internalHideLogicOnly = ref(false)
const hideLogicOnly = computed({
  get: () => (props.hideLogicOnly !== undefined ? props.hideLogicOnly : internalHideLogicOnly.value),
  set: (val) => {
    internalHideLogicOnly.value = val
    emit('update:hideLogicOnly', val)
  }
})
const showInternalTasksPane = computed(() =>
  (!props.externalTasksPane || isFullscreen.value) && tasksPaneOpen.value
)
const taskSearch = ref('')
const collapsedHierarchies = reactive(new Set())
const callerSearch = ref('')
const calleeSearch = ref('')
const sqlSearch = ref('')
const activeMatchIdx = ref(0)
const wordWrap = ref(false)
const isFullscreen = ref(false)
const codeScrollRef = ref(null)
const findInputRef = ref(null)

const isWideWorkbench = computed(() => props.standalone || isFullscreen.value)

const allTasks = computed(() => props.sqlData?.tasks || [])
const callers = computed(() => props.sqlData?.callers || [])
const callees = computed(() => props.sqlData?.callees || [])

function callerKey(caller, idx) {
  return `${caller.program_id}:${caller.task_path || ''}:${idx}`
}

const activeCaller = computed(() => {
  if (!activeCallerKey.value || !callers.value.length) return null
  return callers.value.find((c, idx) => callerKey(c, idx) === activeCallerKey.value) || null
})

const sqlTasksCount = computed(() =>
  allTasks.value.filter((t) => t.has_data_source).length
)

const logicOnlyCount = computed(() =>
  allTasks.value.filter((t) => !t.has_data_source && t.task_kind === 'logic_only').length
)

const directSqlCount = computed(() =>
  allTasks.value.filter((t) => t.is_direct_sql).length
)

const taskTreeMeta = computed(() => buildTaskTreeMeta(allTasks.value))

const hasNestedParents = computed(() => {
  for (const m of taskTreeMeta.value.values()) {
    if (m.hasChildren) return true
  }
  return false
})

function taskHasChildren(t) {
  return Boolean(taskTreeMeta.value.get(taskKey(t))?.hasChildren)
}

function isTaskCollapsed(t) {
  return collapsedHierarchies.has(String(t.hierarchy_path || ''))
}

function toggleTaskCollapse(t) {
  const h = String(t.hierarchy_path || '')
  if (collapsedHierarchies.has(h)) {
    collapsedHierarchies.delete(h)
  } else {
    collapsedHierarchies.add(h)
  }
}

function expandAllTasks() {
  collapsedHierarchies.clear()
}

function collapseAllTasks() {
  collapsedHierarchies.clear()
  for (const [_, m] of taskTreeMeta.value.entries()) {
    if (m.hasChildren) {
      collapsedHierarchies.add(m.hierarchy)
    }
  }
}

const visibleTreeTasks = computed(() => {
  const q = taskSearch.value.trim().toLowerCase()
  return allTasks.value.filter((t) => {
    if (hideLogicOnly.value && !t.has_data_source && t.task_kind === 'logic_only') {
      return false
    }
    if (q) {
      const hay = `${t.hierarchy_path || ''} ${t.description || ''} ${t.main_table || ''} ${t.task_kind || ''}`.toLowerCase()
      return hay.includes(q)
    }
    const meta = taskTreeMeta.value.get(taskKey(t))
    if (meta && meta.ancestors.length) {
      for (const anc of meta.ancestors) {
        if (collapsedHierarchies.has(anc)) return false
      }
    }
    return true
  })
})

const selectedTask = computed(() => {
  if (selectedTaskKey.value === 'all') return null
  return allTasks.value.find((t) => taskKey(t) === selectedTaskKey.value) || null
})

const targetTasks = computed(() => {
  if (selectedTaskKey.value === 'all') {
    if (hideLogicOnly.value) {
      return allTasks.value.filter((t) => t.has_data_source || t.task_kind !== 'logic_only')
    }
    return allTasks.value
  }
  return allTasks.value.filter((t) => taskKey(t) === selectedTaskKey.value)
})

const allLogicHidden = computed(() =>
  selectedTaskKey.value === 'all' &&
  hideLogicOnly.value &&
  allTasks.value.length > 0 &&
  targetTasks.value.length === 0
)

const activeContextTitle = computed(() => {
  if (!props.sqlData?.program) return 'SQL Output'
  if (selectedTask.value) {
    const t = selectedTask.value
    const path = t.hierarchy_path ? `#${props.sqlData.program.program_id}.${t.hierarchy_path}` : `#${props.sqlData.program.program_id}`
    return `${path} ${t.description || (t.level === 0 ? 'Main Task' : 'Subtask')}`
  }
  if (hideLogicOnly.value && logicOnlyCount.value > 0) {
    return `All SQL Tasks (${sqlTasksCount.value} of ${allTasks.value.length})`
  }
  return `All Tasks (${allTasks.value.length})`
})

const activeDirectSqlArgs = computed(() => {
  if (selectedTask.value?.is_direct_sql && Array.isArray(selectedTask.value.direct_sql_args)) {
    return selectedTask.value.direct_sql_args
  }
  return []
})

const visibleParams = computed(() =>
  collectUniqueParams(targetTasks.value, activeCaller.value)
)

const programParams = computed(() =>
  visibleParams.value.filter((p) => p.is_parameter || !p.source_note)
)

const globalOrParentParams = computed(() =>
  visibleParams.value.filter((p) => !p.is_parameter && Boolean(p.source_note))
)

const editedParamCount = computed(() =>
  Object.values(paramValues).filter((v) => String(v ?? '').trim().length > 0).length
)

const hasInspectorContent = computed(() =>
  visibleParams.value.length > 0 || callers.value.length > 0 || callees.value.length > 0
)

const inspectorBadgeCount = computed(() =>
  visibleParams.value.length + callers.value.length + callees.value.length
)

const filteredCallers = computed(() => {
  const q = callerSearch.value.trim().toLowerCase()
  return callers.value
    .map((c, idx) => ({ ...c, _key: callerKey(c, idx), _origIdx: idx }))
    .filter((c) => {
      if (!q) return true
      return `${c.program_id} ${c.program_name || ''} ${c.task_path || ''} ${c.program_folder || ''}`
        .toLowerCase()
        .includes(q)
    })
})

const filteredCallees = computed(() => {
  const q = calleeSearch.value.trim().toLowerCase()
  if (!q) return callees.value
  return callees.value.filter((c) =>
    `${c.program_id} ${c.program_name || ''} ${c.task_path || ''} ${c.program_folder || ''}`
      .toLowerCase()
      .includes(q)
  )
})

const renderedSql = computed(() =>
  buildProgramSql({
    program: props.sqlData?.program || null,
    tasks: allTasks.value,
    selectedTaskKey: selectedTaskKey.value,
    paramValues,
    injectValues: injectValues.value,
    activeCaller: activeCaller.value,
    hideLogicOnly: hideLogicOnly.value
  })
)

const highlightedLines = computed(() => highlightSqlLines(renderedSql.value, sqlSearch.value))

const matchedLines = computed(() =>
  highlightedLines.value.filter((l) => l.matchCount > 0)
)

const activeMatchLineNum = computed(() => {
  if (!matchedLines.value.length) return -1
  const safeIdx = activeMatchIdx.value % matchedLines.value.length
  return matchedLines.value[safeIdx]?.num ?? -1
})

const workbenchGridClass = computed(() => {
  const showLeft = showInternalTasksPane.value
  const showRight = hasInspectorContent.value && inspectorPaneOpen.value
  if (isWideWorkbench.value) {
    if (showLeft && showRight) return 'grid-cols-1 lg:grid-cols-[16.5rem_minmax(0,1fr)_19rem] xl:grid-cols-[17.5rem_minmax(0,1fr)_20rem]'
    if (showLeft) return 'grid-cols-1 lg:grid-cols-[16.5rem_minmax(0,1fr)]'
    if (showRight) return 'grid-cols-1 lg:grid-cols-[minmax(0,1fr)_19rem] xl:grid-cols-[minmax(0,1fr)_20rem]'
    return 'grid-cols-1'
  }
  if (showLeft) return 'grid-cols-1 lg:grid-cols-[15rem_minmax(0,1fr)]'
  return 'grid-cols-1'
})

const codeHeightClass = computed(() => {
  if (isFullscreen.value) return 'h-[calc(100vh-14rem)]'
  if (props.standalone) return 'max-h-[640px] min-h-[420px]'
  return 'max-h-[520px] min-h-[300px]'
})

const treeHeightClass = computed(() => {
  if (isFullscreen.value) return 'flex-1'
  if (props.standalone) return 'max-h-[600px]'
  return 'max-h-[460px]'
})

const inspectorHeightClass = computed(() => {
  if (isFullscreen.value) return 'flex-1'
  if (props.standalone) return 'max-h-[620px]'
  return 'max-h-[260px]'
})

function resolveTableId(tableName) {
  const key = String(tableName || '').trim().toLowerCase()
  if (!key) return null
  return props.sqlData?.table_ids?.[key] || null
}

function emitOpenTable(tableName) {
  const tableId = resolveTableId(tableName)
  if (!tableId) return
  isFullscreen.value = false
  emit('open-table', { tableId, tableName })
}

function emitOpenWorkbench() {
  if (!props.sqlData?.program?.program_id) return
  emit('open-workbench', {
    programId: props.sqlData.program.program_id,
    callerProgramId: activeCaller.value?.program_id ?? null
  })
}

function toggleInspector() {
  inspectorPaneOpen.value = !inspectorPaneOpen.value
  if (inspectorPaneOpen.value) {
    ensureValidInspectorTab()
  }
}

function openInspectorTab(tab) {
  inspectorTab.value = tab
  inspectorPaneOpen.value = true
}

function ensureValidInspectorTab() {
  if (inspectorTab.value === 'params' && visibleParams.value.length > 0) return
  if (inspectorTab.value === 'callers' && callers.value.length > 0) return
  if (inspectorTab.value === 'calls' && callees.value.length > 0) return
  if (visibleParams.value.length > 0) inspectorTab.value = 'params'
  else if (callers.value.length > 0) inspectorTab.value = 'callers'
  else if (callees.value.length > 0) inspectorTab.value = 'calls'
}

function scrollToActiveMatch() {
  nextTick(() => {
    const lineNum = activeMatchLineNum.value
    if (lineNum < 0 || !codeScrollRef.value) return
    const row = codeScrollRef.value.querySelector(`[data-sql-line="${lineNum}"]`)
    if (row && typeof row.scrollIntoView === 'function') {
      row.scrollIntoView({ block: 'center', behavior: 'smooth' })
    }
  })
}

function nextMatch() {
  if (!matchedLines.value.length) return
  activeMatchIdx.value = (activeMatchIdx.value + 1) % matchedLines.value.length
  scrollToActiveMatch()
}

function prevMatch() {
  if (!matchedLines.value.length) return
  activeMatchIdx.value = (activeMatchIdx.value - 1 + matchedLines.value.length) % matchedLines.value.length
  scrollToActiveMatch()
}

function applyCallerBindings(caller) {
  if (!caller || !Array.isArray(caller.arg_bindings)) return
  for (const b of caller.arg_bindings) {
    if (!b || !b.param_name) continue
    paramValues[b.param_name] = b.caller_expr || ''
  }
}

function clearParamValues() {
  for (const k of Object.keys(paramValues)) {
    delete paramValues[k]
  }
}

function resetParams() {
  clearParamValues()
  if (activeCaller.value) {
    applyCallerBindings(activeCaller.value)
  }
}

function toggleCallerPreview(caller, idx) {
  const key = callerKey(caller, idx)
  if (activeCallerKey.value === key) {
    clearCallerPreview()
    return
  }
  activeCallerKey.value = key
  clearParamValues()
  applyCallerBindings(caller)
}

function clearCallerPreview() {
  activeCallerKey.value = ''
  clearParamValues()
}

function emitOpenProgram(programId, callerProgramId = null) {
  emit('open-program', { programId, tab: 'sql', callerProgramId })
}

function kindLabel(kind) {
  const map = {
    select: 'SELECT',
    direct_sql: 'DIRECT SQL',
    insert: 'INSERT',
    upsert: 'UPSERT',
    non_sql: 'NON-SQL',
    logic_only: 'LOGIC'
  }
  return map[kind] || String(kind || 'LOGIC').toUpperCase()
}

function kindBadgeClass(kind) {
  if (kind === 'direct_sql') return 'bg-amber-100 text-amber-800 dark:bg-amber-950/50 dark:text-amber-300'
  if (kind === 'select') return 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950/50 dark:text-emerald-300'
  if (kind === 'insert' || kind === 'upsert') return 'bg-blue-100 text-blue-800 dark:bg-blue-950/50 dark:text-blue-300'
  if (kind === 'non_sql') return 'bg-rose-100 text-rose-800 dark:bg-rose-950/50 dark:text-rose-300'
  return 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300'
}

function callKindLabel(kind) {
  if (kind === 'call_prog') return 'CallProg'
  if (kind === 'call_by_name') return 'By Name'
  if (kind === 'call_prog_expr') return 'Expr'
  return kind || 'Call'
}

async function copySql() {
  try {
    await navigator.clipboard.writeText(renderedSql.value)
  } catch {
    const ta = document.createElement('textarea')
    ta.value = renderedSql.value
    document.body.appendChild(ta)
    ta.select()
    document.execCommand('copy')
    document.body.removeChild(ta)
  }
  copied.value = true
  if (copyTimer) clearTimeout(copyTimer)
  copyTimer = setTimeout(() => {
    copied.value = false
  }, 1800)
}

function downloadSql() {
  const pid = props.sqlData?.program?.program_id || 'program'
  const rawName = String(props.sqlData?.program?.name || 'query')
    .replace(/[^A-Za-z0-9_-]+/g, '_')
    .replace(/^_+|_+$/g, '')
    .slice(0, 60)
  const blob = new Blob([renderedSql.value], { type: 'text/sql;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `Prg_${pid}_${rawName || 'sql'}.sql`
  document.body.appendChild(a)
  a.click()
  document.body.removeChild(a)
  URL.revokeObjectURL(url)
}

function handleGlobalKeydown(e) {
  if (e.key === 'Escape' && isFullscreen.value) {
    isFullscreen.value = false
  }
}

onMounted(() => {
  window.addEventListener('keydown', handleGlobalKeydown)
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', handleGlobalKeydown)
  if (copyTimer) clearTimeout(copyTimer)
})

watch(sqlSearch, () => {
  activeMatchIdx.value = 0
  if (sqlSearch.value.trim()) {
    scrollToActiveMatch()
  }
})

// Gene - Dec 21, 2026: reset task selection to All Tasks if SQL Only hides the currently selected logic task
watch(hideLogicOnly, (hidden) => {
  if (hidden && selectedTask.value && !selectedTask.value.has_data_source && selectedTask.value.task_kind === 'logic_only') {
    selectedTaskKey.value = 'all'
  }
})

watch(
  () => [props.sqlData?.program?.program_id, props.initialCallerId],
  () => {
    selectedTaskKey.value = 'all'
    activeCallerKey.value = ''
    taskSearch.value = ''
    callerSearch.value = ''
    calleeSearch.value = ''
    sqlSearch.value = ''
    activeMatchIdx.value = 0
    collapsedHierarchies.clear()
    clearParamValues()

    const hasSqlTasks = allTasks.value.some((t) => t.has_data_source)
    const hasLogicTasks = allTasks.value.some((t) => !t.has_data_source && t.task_kind === 'logic_only')
    hideLogicOnly.value = hasSqlTasks && hasLogicTasks

    if (props.initialCallerId && callers.value.length) {
      const idx = callers.value.findIndex((c) => Number(c.program_id) === Number(props.initialCallerId))
      if (idx >= 0) {
        const caller = callers.value[idx]
        activeCallerKey.value = callerKey(caller, idx)
        applyCallerBindings(caller)
      }
    }

    ensureValidInspectorTab()
    // Gene - Dec 21, 2026: keep Inspector collapsed by default to maximize SQL canvas width unless caller args are preselected
    inspectorPaneOpen.value = Boolean(props.initialCallerId) && hasInspectorContent.value
  },
  { immediate: true }
)

watch(
  () => isFullscreen.value,
  (open) => {
    if (open && hasInspectorContent.value) {
      ensureValidInspectorTab()
      inspectorPaneOpen.value = true
    }
  }
)
</script>
