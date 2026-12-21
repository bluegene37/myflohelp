<template>
  <!-- Gene - Dec, 19, 2026: Per-program and subtask T-SQL viewer with caller arg bindings -->
  <div class="space-y-3">
    <div v-if="loading" class="rounded-xl border border-[#E2EDE7] bg-[#F8FBFA] px-4 py-10 text-center text-xs text-[#4B6359] dark:border-[#1E332B] dark:bg-[#111D18] dark:text-[#98B3A7]">
      Loading SQL conversion...
    </div>

    <div
      v-else-if="!sqlData || !sqlData.tasks?.length"
      class="rounded-xl border border-dashed border-[#CBE0D5] bg-[#F8FBFA] px-5 py-10 text-center dark:border-[#244035] dark:bg-[#111D18]"
    >
      <p class="text-sm font-semibold text-[#182922] dark:text-[#E5F2EC]">No SQL conversion stored for this program yet.</p>
      <p class="mt-1 text-xs text-[#4B6359] dark:text-[#98B3A7]">
        Run <strong>Scan Now</strong> with the updated scanner (or import a fresh JSON snapshot) to generate per-task T-SQL and caller parameter bindings.
      </p>
    </div>

    <template v-else>
      <!-- Toolbar -->
      <div class="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#E2EDE7] bg-[#F8FBFA] px-3 py-2 dark:border-[#1E332B] dark:bg-[#111D18]">
        <div class="flex flex-wrap items-center gap-2">
          <div class="inline-flex rounded-lg border border-[#D4E6DC] bg-white p-0.5 text-[11px] font-semibold dark:border-[#233A31] dark:bg-[#0E1814]">
            <button
              type="button"
              @click="injectValues = false"
              class="rounded-md px-2.5 py-1 transition"
              :class="!injectValues
                ? 'bg-[#0A8F5C] text-white'
                : 'text-[#4B6359] hover:bg-[#ECF7F1] dark:text-[#98B3A7] dark:hover:bg-[#173026]'"
            >
              DECLARE @Params
            </button>
            <button
              type="button"
              @click="injectValues = true"
              class="rounded-md px-2.5 py-1 transition"
              :class="injectValues
                ? 'bg-[#0A8F5C] text-white'
                : 'text-[#4B6359] hover:bg-[#ECF7F1] dark:text-[#98B3A7] dark:hover:bg-[#173026]'"
            >
              Inject Values
            </button>
          </div>

          <span class="rounded-full bg-[#ECF7F1] px-2 py-0.5 text-[10px] font-semibold text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]">
            {{ sqlData.tasks.length }} {{ sqlData.tasks.length === 1 ? 'task' : 'tasks' }}
          </span>
          <span class="rounded-full bg-blue-50 px-2 py-0.5 text-[10px] font-semibold text-blue-700 dark:bg-blue-950/40 dark:text-blue-300">
            {{ sqlTasksCount }} SQL
          </span>
          <span
            v-if="directSqlCount > 0"
            class="rounded-full bg-amber-50 px-2 py-0.5 text-[10px] font-semibold text-amber-700 dark:bg-amber-950/40 dark:text-amber-300"
          >
            {{ directSqlCount }} Direct SQL
          </span>
        </div>

        <div class="flex items-center gap-1.5">
          <button
            type="button"
            @click="copySql"
            class="inline-flex items-center gap-1 rounded-lg border border-[#D4E6DC] bg-white px-2.5 py-1 text-[11px] font-semibold text-[#182922] transition hover:bg-[#ECF7F1] dark:border-[#233A31] dark:bg-[#0E1814] dark:text-[#E5F2EC] dark:hover:bg-[#173026]"
          >
            <Check v-if="copied" class="h-3.5 w-3.5 text-[#0A8F5C]" />
            <Copy v-else class="h-3.5 w-3.5" />
            {{ copied ? 'Copied' : 'Copy SQL' }}
          </button>
          <button
            type="button"
            @click="downloadSql"
            class="inline-flex items-center gap-1 rounded-lg border border-[#D4E6DC] bg-white px-2.5 py-1 text-[11px] font-semibold text-[#182922] transition hover:bg-[#ECF7F1] dark:border-[#233A31] dark:bg-[#0E1814] dark:text-[#E5F2EC] dark:hover:bg-[#173026]"
          >
            <Download class="h-3.5 w-3.5" />
            Download .sql
          </button>
        </div>
      </div>

      <!-- Used in Main Programs (callers + argument bindings) -->
      <div
        v-if="sqlData.callers?.length"
        class="rounded-xl border border-blue-200/80 bg-blue-50/40 p-3 dark:border-blue-900/60 dark:bg-blue-950/20"
      >
        <div class="mb-2 flex items-center justify-between gap-2">
          <h4 class="text-[11px] font-bold uppercase tracking-wide text-blue-800 dark:text-blue-300">
            Used in Main Programs ({{ sqlData.callers.length }})
          </h4>
          <button
            v-if="activeCallerKey"
            type="button"
            @click="clearCallerPreview"
            class="text-[11px] font-semibold text-blue-700 hover:underline dark:text-blue-300"
          >
            Clear Caller Preview
          </button>
        </div>
        <div class="space-y-2 max-h-44 overflow-y-auto pr-1">
          <div
            v-for="(caller, idx) in sqlData.callers"
            :key="callerKey(caller, idx)"
            class="rounded-lg border px-2.5 py-2 transition"
            :class="activeCallerKey === callerKey(caller, idx)
              ? 'border-blue-400 bg-white dark:border-blue-500 dark:bg-[#0F1E29]'
              : 'border-blue-100 bg-white/80 dark:border-blue-900/40 dark:bg-[#0E1814]/80'"
          >
            <div class="flex flex-wrap items-center justify-between gap-2">
              <div class="min-w-0">
                <button
                  type="button"
                  @click="emitOpenProgram(caller.program_id)"
                  class="text-left text-xs font-semibold text-blue-700 hover:underline dark:text-blue-300"
                >
                  #{{ caller.program_id }} {{ caller.program_name }}
                </button>
                <span class="ml-2 text-[10px] text-[#4B6359] dark:text-[#98B3A7]">
                  {{ caller.task_path || 'Main Task' }}
                </span>
                <span class="ml-1.5 rounded bg-blue-100 px-1.5 py-0.5 text-[10px] font-semibold text-blue-800 dark:bg-blue-900/50 dark:text-blue-200">
                  {{ callKindLabel(caller.call_kind) }}
                </span>
              </div>
              <button
                type="button"
                @click="toggleCallerPreview(caller, idx)"
                class="rounded-md px-2 py-1 text-[10px] font-semibold transition"
                :class="activeCallerKey === callerKey(caller, idx)
                  ? 'bg-blue-600 text-white hover:bg-blue-700'
                  : 'border border-blue-200 bg-blue-50 text-blue-700 hover:bg-blue-100 dark:border-blue-800 dark:bg-blue-950/60 dark:text-blue-200'"
              >
                {{ activeCallerKey === callerKey(caller, idx) ? 'Previewing Args' : 'Preview Caller Args' }}
              </button>
            </div>
            <div v-if="caller.arg_bindings?.length" class="mt-1.5 flex flex-wrap gap-1">
              <span
                v-for="(b, bi) in caller.arg_bindings"
                :key="bi"
                class="inline-flex items-center gap-1 rounded border border-[#D4E6DC] bg-[#F8FBFA] px-1.5 py-0.5 font-mono text-[10px] text-[#182922] dark:border-[#233A31] dark:bg-[#111D18] dark:text-[#DCEAE4]"
              >
                <span class="text-sky-700 dark:text-sky-300">@{{ b.param_name || `arg${b.arg_index}` }}</span>
                <span class="text-[#789689]">&lt;-</span>
                <span class="text-[#077349] dark:text-[#72CA9B]">{{ b.caller_expr || '(empty)' }}</span>
              </span>
            </div>
          </div>
        </div>
      </div>

      <!-- 2-column SQL workspace -->
      <div class="grid grid-cols-1 gap-3 lg:grid-cols-[18rem_1fr]">
        <!-- Left: Task tree + Callees -->
        <div class="space-y-3">
          <div class="rounded-xl border border-[#E2EDE7] bg-white p-2 dark:border-[#1E332B] dark:bg-[#0E1814]">
            <button
              type="button"
              @click="selectedTaskKey = 'all'"
              class="flex w-full items-center justify-between rounded-lg px-2.5 py-2 text-left text-xs font-semibold transition"
              :class="selectedTaskKey === 'all'
                ? 'bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]'
                : 'text-[#182922] hover:bg-[#F6FAF8] dark:text-[#E5F2EC] dark:hover:bg-[#172821]'"
            >
              <span>All Tasks</span>
              <span class="font-mono text-[10px] opacity-80">{{ sqlData.tasks.length }}</span>
            </button>

            <div class="mt-1 max-h-[340px] space-y-0.5 overflow-y-auto pr-0.5">
              <button
                v-for="t in sqlData.tasks"
                :key="taskKey(t)"
                type="button"
                @click="selectedTaskKey = taskKey(t)"
                class="w-full rounded-lg px-2 py-1.5 text-left transition"
                :style="{ paddingLeft: `${Math.min(t.level || 0, 5) * 12 + 8}px` }"
                :class="selectedTaskKey === taskKey(t)
                  ? 'bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]'
                  : 'text-[#182922] hover:bg-[#F6FAF8] dark:text-[#DCEAE4] dark:hover:bg-[#172821]'"
              >
                <div class="flex items-center justify-between gap-1.5">
                  <span class="truncate font-mono text-[10px] font-semibold">
                    #{{ sqlData.program.program_id }}{{ t.hierarchy_path ? `.${t.hierarchy_path}` : '' }}
                  </span>
                  <span class="shrink-0 rounded px-1 py-0.5 text-[9px] font-bold" :class="kindBadgeClass(t.task_kind)">
                    {{ kindLabel(t.task_kind) }}
                  </span>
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

          <!-- Calls Sub-Programs -->
          <div
            v-if="sqlData.callees?.length"
            class="rounded-xl border border-purple-200/80 bg-purple-50/40 p-2.5 dark:border-purple-900/60 dark:bg-purple-950/20"
          >
            <h4 class="mb-2 text-[11px] font-bold uppercase tracking-wide text-purple-800 dark:text-purple-300">
              Calls Sub-Programs ({{ sqlData.callees.length }})
            </h4>
            <div class="max-h-56 space-y-1.5 overflow-y-auto pr-0.5">
              <div
                v-for="(callee, idx) in sqlData.callees"
                :key="`callee-${idx}`"
                class="rounded-lg border border-purple-100 bg-white/80 p-2 dark:border-purple-900/40 dark:bg-[#0E1814]/80"
              >
                <button
                  type="button"
                  @click="emitOpenProgram(callee.program_id, sqlData.program.program_id)"
                  class="text-left text-xs font-semibold text-purple-700 hover:underline dark:text-purple-300"
                >
                  #{{ callee.program_id }} {{ callee.program_name }}
                </button>
                <div class="text-[10px] text-[#4B6359] dark:text-[#98B3A7]">
                  {{ callee.task_path || 'Main Task' }} &bull; {{ callKindLabel(callee.call_kind) }}
                </div>
                <div v-if="callee.arg_bindings?.length" class="mt-1 flex flex-wrap gap-1">
                  <span
                    v-for="(b, bi) in callee.arg_bindings.slice(0, 4)"
                    :key="bi"
                    class="rounded border border-[#D4E6DC] bg-[#F8FBFA] px-1 py-0.5 font-mono text-[9px] text-[#182922] dark:border-[#233A31] dark:bg-[#111D18] dark:text-[#DCEAE4]"
                  >
                    @{{ b.param_name || `arg${b.arg_index}` }} &lt;- {{ b.caller_expr || '(empty)' }}
                  </span>
                  <span v-if="callee.arg_bindings.length > 4" class="text-[9px] text-[#4B6359] dark:text-[#98B3A7]">
                    +{{ callee.arg_bindings.length - 4 }} more
                  </span>
                </div>
              </div>
            </div>
          </div>
        </div>

        <!-- Right: Parameters strip + SQL code canvas -->
        <div class="min-w-0 space-y-2.5">
          <div
            v-if="visibleParams.length"
            class="rounded-xl border border-[#E2EDE7] bg-[#F8FBFA] p-2.5 dark:border-[#1E332B] dark:bg-[#111D18]"
          >
            <div class="mb-2 flex items-center justify-between gap-2">
              <span class="text-[11px] font-bold uppercase tracking-wide text-[#4B6359] dark:text-[#98B3A7]">
                Parameters ({{ visibleParams.length }})
              </span>
              <button
                type="button"
                @click="resetParams"
                class="text-[11px] font-semibold text-[#0A8F5C] hover:underline"
              >
                Reset
              </button>
            </div>
            <div class="grid max-h-40 grid-cols-1 gap-2 overflow-y-auto pr-1 sm:grid-cols-2">
              <label
                v-for="p in visibleParams"
                :key="p.name"
                class="flex flex-col gap-0.5 rounded-lg border border-[#E2EDE7] bg-white px-2 py-1.5 dark:border-[#1E332B] dark:bg-[#0E1814]"
              >
                <div class="flex items-center justify-between gap-1">
                  <span class="truncate font-mono text-[11px] font-semibold text-sky-700 dark:text-sky-300">@{{ p.name }}</span>
                  <span class="shrink-0 rounded bg-slate-100 px-1 py-0.5 font-mono text-[9px] text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                    {{ p.sql_type }}
                  </span>
                </div>
                <span v-if="p.caller_expr || p.source_note" class="truncate text-[10px] text-[#4B6359] dark:text-[#98B3A7]">
                  {{ p.caller_expr ? `caller: ${p.caller_expr}` : p.source_note }}
                </span>
                <input
                  v-model="paramValues[p.name]"
                  type="text"
                  :placeholder="p.caller_expr || 'NULL'"
                  class="mt-0.5 w-full rounded border border-[#D4E6DC] bg-[#F8FBFA] px-1.5 py-0.5 font-mono text-[11px] text-[#182922] focus:border-[#0A8F5C] focus:outline-none dark:border-[#233A31] dark:bg-[#111D18] dark:text-[#E5F2EC]"
                />
              </label>
            </div>
          </div>

          <div class="overflow-hidden rounded-xl border border-[#1E332B] bg-[#0D1512]">
            <div class="max-h-[540px] overflow-auto">
              <table class="w-full border-collapse font-mono text-[11.5px] leading-5">
                <tbody>
                  <tr v-for="line in highlightedLines" :key="line.num" class="hover:bg-[#15241E]">
                    <td class="w-10 select-none border-r border-[#1E332B] px-2.5 text-right align-top text-[#5D7A6E]">
                      {{ line.num }}
                    </td>
                    <td class="whitespace-pre px-3 text-[#DCEAE4]" v-html="line.html"></td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </div>
    </template>
  </div>
</template>

<script setup>
// Gene - Dec, 19, 2026: interactive SQL viewer for a program and its subtasks
import { computed, reactive, ref, watch } from 'vue'
import { Check, Copy, Download } from 'lucide-vue-next'
import { buildProgramSql, collectUniqueParams, highlightSqlLines, taskKey } from '@/utils/sqlFormatter'

const props = defineProps({
  sqlData: { type: Object, default: null },
  loading: { type: Boolean, default: false },
  initialCallerId: { type: Number, default: null }
})

const emit = defineEmits(['open-program'])

const selectedTaskKey = ref('all')
const injectValues = ref(false)
const paramValues = reactive({})
const activeCallerKey = ref('')
const copied = ref(false)
let copyTimer = null

function callerKey(caller, idx) {
  return `${caller.program_id}:${caller.task_path || ''}:${idx}`
}

const activeCaller = computed(() => {
  if (!activeCallerKey.value || !props.sqlData?.callers?.length) return null
  return (
    props.sqlData.callers.find((c, idx) => callerKey(c, idx) === activeCallerKey.value) || null
  )
})

const sqlTasksCount = computed(() =>
  (props.sqlData?.tasks || []).filter((t) => t.has_data_source).length
)

const directSqlCount = computed(() =>
  (props.sqlData?.tasks || []).filter((t) => t.is_direct_sql).length
)

const targetTasks = computed(() => {
  const all = props.sqlData?.tasks || []
  if (selectedTaskKey.value === 'all') return all
  return all.filter((t) => taskKey(t) === selectedTaskKey.value)
})

const visibleParams = computed(() =>
  collectUniqueParams(targetTasks.value, activeCaller.value)
)

const renderedSql = computed(() =>
  buildProgramSql({
    program: props.sqlData?.program || null,
    tasks: props.sqlData?.tasks || [],
    selectedTaskKey: selectedTaskKey.value,
    paramValues,
    injectValues: injectValues.value,
    activeCaller: activeCaller.value
  })
)

const highlightedLines = computed(() => highlightSqlLines(renderedSql.value))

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
    copied.value = true
    if (copyTimer) clearTimeout(copyTimer)
    copyTimer = setTimeout(() => {
      copied.value = false
    }, 1800)
  } catch {
    const ta = document.createElement('textarea')
    ta.value = renderedSql.value
    document.body.appendChild(ta)
    ta.select()
    document.execCommand('copy')
    document.body.removeChild(ta)
    copied.value = true
    if (copyTimer) clearTimeout(copyTimer)
    copyTimer = setTimeout(() => {
      copied.value = false
    }, 1800)
  }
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

watch(
  () => [props.sqlData?.program?.program_id, props.initialCallerId],
  () => {
    selectedTaskKey.value = 'all'
    activeCallerKey.value = ''
    clearParamValues()
    if (props.initialCallerId && props.sqlData?.callers?.length) {
      const idx = props.sqlData.callers.findIndex((c) => Number(c.program_id) === Number(props.initialCallerId))
      if (idx >= 0) {
        const caller = props.sqlData.callers[idx]
        activeCallerKey.value = callerKey(caller, idx)
        applyCallerBindings(caller)
      }
    }
  },
  { immediate: true }
)
</script>
