<!-- Gene - Dec 21, 2026: Inline collapsible child task tree for the SQL Converter first column -->
<template>
  <div class="space-y-1.5">
    <div
      v-if="loading"
      class="flex items-center gap-1.5 px-2 py-2 text-[11px] text-[#4B6359] dark:text-[#98B3A7]"
    >
      <RefreshCw class="h-3 w-3 shrink-0 animate-spin text-[#0A8F5C]" />
      <span>Loading child tasks...</span>
    </div>

    <div
      v-else-if="!tasks.length"
      class="px-2 py-1.5 text-[10px] text-[#4B6359] dark:text-[#98B3A7]"
    >
      No tasks stored for this program yet.
    </div>

    <template v-else>
      <button
        type="button"
        @click="emit('update:selectedTaskKey', 'all')"
        class="flex w-full items-center justify-between rounded-lg px-2 py-1.5 text-left text-[11px] font-bold transition"
        :class="selectedTaskKey === 'all'
          ? 'bg-[#0A8F5C] text-white shadow-sm'
          : 'bg-white text-[#182922] hover:bg-[#ECF7F1] dark:bg-[#121F1A] dark:text-[#E5F2EC] dark:hover:bg-[#173026]'"
      >
        <span>All Tasks</span>
        <span
          class="rounded-full px-1.5 py-0 font-mono text-[9.5px]"
          :class="selectedTaskKey === 'all' ? 'bg-white/20 text-white' : 'bg-black/5 dark:bg-white/10'"
        >
          {{ hideLogicOnly && logicOnlyCount > 0 ? `${sqlTasksCount}/${tasks.length}` : tasks.length }}
        </span>
      </button>

      <div class="space-y-1.5 border-b border-[#DCEAE2]/80 pb-1.5 dark:border-[#1E332B]">
        <div class="flex flex-wrap items-center justify-between gap-1">
          <button
            v-if="logicOnlyCount > 0"
            type="button"
            @click="emit('update:hideLogicOnly', !hideLogicOnly)"
            class="inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[9.5px] font-semibold transition"
            :class="hideLogicOnly
              ? 'border-[#0A8F5C]/40 bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]'
              : 'border-[#DCEAE2] bg-white text-[#4B6359] hover:bg-[#F6FAF8] dark:border-[#233A31] dark:bg-[#121F1A] dark:text-[#98B3A7]'"
            :title="hideLogicOnly ? 'Logic-only tasks are hidden. Click to show all tasks.' : 'Click to hide tasks without SQL data sources.'"
          >
            SQL Only ({{ sqlTasksCount }}/{{ tasks.length }})
          </button>
          <span v-else class="text-[9.5px] font-medium text-[#4B6359] dark:text-[#98B3A7]">
            All tasks have data sources
          </span>

          <div v-if="hasNestedParents" class="flex items-center gap-1 text-[9.5px] font-semibold text-[#0A8F5C]">
            <button type="button" @click="expandAllTasks" class="hover:underline">Expand</button>
            <span class="text-[#CBE0D5]">|</span>
            <button type="button" @click="collapseAllTasks" class="hover:underline">Collapse</button>
          </div>
        </div>

        <div v-if="tasks.length > 5" class="relative">
          <Search class="pointer-events-none absolute left-2 top-1.5 h-3 w-3 text-[#789689]" />
          <input
            v-model="taskSearch"
            type="text"
            placeholder="Filter tasks or tables..."
            class="w-full rounded-lg border border-[#DCEAE2] bg-white py-1 pl-6 pr-6 text-[10.5px] text-[#182922] focus:border-[#0A8F5C] focus:outline-none dark:border-[#233A31] dark:bg-[#111D18] dark:text-[#E5F2EC]"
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

      <div
        v-if="!visibleTreeTasks.length"
        class="rounded-lg border border-dashed border-[#DCEAE2] px-2.5 py-3 text-center text-[10.5px] text-[#4B6359] dark:border-[#233A31] dark:text-[#98B3A7]"
      >
        <p>No tasks match this filter.</p>
        <button
          v-if="hideLogicOnly && logicOnlyCount > 0"
          type="button"
          @click="emit('update:hideLogicOnly', false)"
          class="mt-1 font-semibold text-[#0A8F5C] hover:underline"
        >
          Show Logic Tasks
        </button>
      </div>

      <div v-else class="space-y-0.5">
        <div
          v-for="t in visibleTreeTasks"
          :key="taskKey(t)"
          class="group flex items-start gap-1 rounded-lg py-1 pr-1.5 transition"
          :style="{ paddingLeft: `${Math.min(t.level || 0, 5) * 10 + 4}px` }"
          :class="selectedTaskKey === taskKey(t)
            ? 'bg-[#ECF7F1] text-[#077349] ring-1 ring-[#0A8F5C]/30 dark:bg-[#173026] dark:text-[#72CA9B]'
            : 'text-[#182922] hover:bg-white dark:text-[#DCEAE4] dark:hover:bg-[#172821]'"
        >
          <button
            v-if="taskHasChildren(t) && !taskSearch.trim()"
            type="button"
            @click.stop="toggleTaskCollapse(t)"
            class="mt-0.5 shrink-0 rounded p-0.5 text-[#5D7A6E] hover:bg-black/5 dark:text-[#98B3A7] dark:hover:bg-white/10"
            :title="isTaskCollapsed(t) ? 'Expand subtasks' : 'Collapse subtasks'"
          >
            <ChevronRight v-if="isTaskCollapsed(t)" class="h-3 w-3" />
            <ChevronDown v-else class="h-3 w-3" />
          </button>
          <span v-else class="mt-0.5 w-3.5 shrink-0"></span>

          <button
            type="button"
            @click="emit('update:selectedTaskKey', taskKey(t))"
            class="min-w-0 flex-1 text-left"
          >
            <div class="flex items-center justify-between gap-1">
              <span class="truncate font-mono text-[9.5px] font-semibold">
                #{{ programId }}{{ t.hierarchy_path ? `.${t.hierarchy_path}` : '' }}
              </span>
              <div class="flex shrink-0 items-center gap-1">
                <span
                  v-if="(t.params || []).length > 0"
                  class="rounded bg-sky-50 px-1 py-0.5 font-mono text-[8.5px] font-bold text-sky-700 dark:bg-sky-950/50 dark:text-sky-300"
                  :title="`${t.params.length} parameters`"
                >
                  @{{ t.params.length }}
                </span>
                <span class="rounded px-1 py-0.5 text-[8.5px] font-bold" :class="kindBadgeClass(t.task_kind)">
                  {{ kindLabel(t.task_kind) }}
                </span>
              </div>
            </div>
            <div class="truncate text-[10.5px] font-medium">
              {{ t.description || (t.level === 0 ? 'Main Task' : 'Subtask') }}
            </div>
            <div v-if="t.main_table" class="truncate font-mono text-[9.5px] text-[#4B6359] dark:text-[#98B3A7]">
              {{ t.main_table }}
            </div>
          </button>
        </div>
      </div>
    </template>
  </div>
</template>

<script setup>
// Gene - Dec 21, 2026: Reusable inline task hierarchy tree for SQL Converter's left program column
import { computed, reactive, ref, watch } from 'vue'
import { ChevronDown, ChevronRight, RefreshCw, Search, X } from 'lucide-vue-next'
import { buildTaskTreeMeta, taskKey } from '@/utils/sqlFormatter'

const props = defineProps({
  programId: { type: [Number, String], required: true },
  tasks: { type: Array, default: () => [] },
  loading: { type: Boolean, default: false },
  selectedTaskKey: { type: String, default: 'all' },
  hideLogicOnly: { type: Boolean, default: false }
})

const emit = defineEmits(['update:selectedTaskKey', 'update:hideLogicOnly'])

const taskSearch = ref('')
const collapsedHierarchies = reactive(new Set())

const sqlTasksCount = computed(() =>
  props.tasks.filter((t) => t.has_data_source).length
)

const logicOnlyCount = computed(() =>
  props.tasks.filter((t) => !t.has_data_source && t.task_kind === 'logic_only').length
)

const taskTreeMeta = computed(() => buildTaskTreeMeta(props.tasks))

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
  return props.tasks.filter((t) => {
    if (props.hideLogicOnly && !t.has_data_source && t.task_kind === 'logic_only') {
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

watch(
  () => props.programId,
  () => {
    taskSearch.value = ''
    collapsedHierarchies.clear()
  }
)
</script>
