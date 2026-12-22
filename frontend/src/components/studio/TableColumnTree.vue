<!-- Gene - Dec 22, 2026: Inline collapsible child column tree for the Database Map Split List -->
<template>
  <div class="space-y-1.5">
    <div
      v-if="loading"
      class="flex items-center gap-1.5 px-2 py-2 text-[11px] text-[#4B6359] dark:text-[#98B3A7]"
    >
      <RefreshCw class="h-3 w-3 shrink-0 animate-spin text-[#0A8F5C]" />
      <span>Loading columns...</span>
    </div>

    <div
      v-else-if="!columns.length"
      class="px-2 py-1.5 text-[10px] text-[#4B6359] dark:text-[#98B3A7]"
    >
      No columns stored for this table.
    </div>

    <template v-else>
      <button
        type="button"
        @click="emit('select-table-overview')"
        class="flex w-full items-center justify-between rounded-lg px-2 py-1.5 text-left text-[11px] font-bold transition"
        :class="selectedColumnId === null
          ? 'bg-[#0A8F5C] text-white shadow-sm'
          : 'bg-white text-[#182922] hover:bg-[#ECF7F1] dark:bg-[#121F1A] dark:text-[#E5F2EC] dark:hover:bg-[#173026]'"
      >
        <span>All Columns (Table View)</span>
        <span
          class="rounded-full px-1.5 py-0 font-mono text-[9.5px]"
          :class="selectedColumnId === null ? 'bg-white/20 text-white' : 'bg-black/5 dark:bg-white/10'"
        >
          {{ columns.length }}
        </span>
      </button>

      <div class="space-y-1.5 border-b border-[#DCEAE2]/80 pb-1.5 dark:border-[#1E332B]">
        <div class="flex flex-wrap items-center gap-1">
          <button
            v-for="pill in filterPills"
            :key="pill.id"
            type="button"
            @click="colFilter = pill.id"
            class="rounded-full border px-2 py-0.5 text-[9.5px] font-semibold transition"
            :class="colFilter === pill.id
              ? 'border-[#0A8F5C]/40 bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]'
              : 'border-[#DCEAE2] bg-white text-[#4B6359] hover:bg-[#F6FAF8] dark:border-[#233A31] dark:bg-[#121F1A] dark:text-[#98B3A7]'"
          >
            {{ pill.label }} ({{ pill.count }})
          </button>
        </div>

        <div v-if="columns.length > 6" class="relative">
          <Search class="pointer-events-none absolute left-2 top-1.5 h-3 w-3 text-[#789689]" />
          <input
            v-model="colSearch"
            type="text"
            placeholder="Filter columns..."
            class="w-full rounded-lg border border-[#DCEAE2] bg-white py-1 pl-6 pr-6 text-[10.5px] text-[#182922] focus:border-[#0A8F5C] focus:outline-none dark:border-[#233A31] dark:bg-[#111D18] dark:text-[#E5F2EC]"
          />
          <button
            v-if="colSearch"
            type="button"
            @click="colSearch = ''"
            class="absolute right-1.5 top-1 rounded p-0.5 text-[#789689] hover:text-[#182922] dark:hover:text-white"
          >
            <X class="h-3 w-3" />
          </button>
        </div>
      </div>

      <div
        v-if="!filteredColumns.length"
        class="rounded-lg border border-dashed border-[#DCEAE2] px-2.5 py-3 text-center text-[10.5px] text-[#4B6359] dark:border-[#233A31] dark:text-[#98B3A7]"
      >
        No columns match this filter.
      </div>

      <div v-else class="max-h-[300px] space-y-0.5 overflow-y-auto pr-0.5">
        <button
          v-for="col in filteredColumns"
          :key="col.id"
          type="button"
          @click="emit('select-column', { tableId: Number(tableId), columnId: col.id })"
          class="flex w-full items-start justify-between gap-1.5 rounded-lg px-2 py-1.5 text-left transition"
          :class="selectedColumnId === col.id
            ? 'bg-[#ECF7F1] text-[#077349] ring-1 ring-[#0A8F5C]/30 dark:bg-[#173026] dark:text-[#72CA9B]'
            : 'text-[#182922] hover:bg-white dark:text-[#DCEAE4] dark:hover:bg-[#172821]'"
        >
          <div class="min-w-0 flex-1">
            <div class="flex items-center gap-1">
              <span class="font-mono text-[9.5px] text-[#5D7A6E] dark:text-[#98B3A7]">#{{ col.ordinal }}</span>
              <span class="truncate font-mono text-[10.5px] font-semibold">{{ col.name }}</span>
              <span
                v-if="col.is_pk_sql || col.is_pk_xml"
                class="shrink-0 rounded bg-[#0A8F5C] px-1 py-0 text-[8.5px] font-bold text-white"
              >PK</span>
              <span
                v-if="col.is_fk_sql"
                class="shrink-0 rounded bg-blue-100 px-1 py-0 text-[8.5px] font-bold text-blue-800 dark:bg-blue-950/60 dark:text-blue-300"
              >FK</span>
            </div>
            <div class="truncate font-mono text-[9px] text-[#4B6359] dark:text-[#98B3A7]">
              {{ col.sql_data_type || col.data_type || '-' }}
            </div>
          </div>

          <div class="flex shrink-0 items-center gap-1 pt-0.5">
            <span
              v-if="linkTotal(col) > 0"
              class="rounded bg-[#ECF7F1] px-1 py-0.5 font-mono text-[8.5px] font-bold text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]"
              :title="`${linkTotal(col)} table column link${linkTotal(col) === 1 ? '' : 's'}`"
            >
              {{ linkTotal(col) }} tbl
            </span>
            <span
              v-if="(col.program_usage_count || 0) > 0"
              class="rounded px-1 py-0.5 font-mono text-[8.5px] font-bold"
              :class="(col.write_program_count || 0) > 0
                ? 'bg-amber-100 text-amber-800 dark:bg-amber-950/50 dark:text-amber-300'
                : 'bg-purple-50 text-purple-700 dark:bg-purple-950/40 dark:text-purple-300'"
              :title="`${col.program_usage_count} program${col.program_usage_count === 1 ? '' : 's'}${(col.write_program_count || 0) > 0 ? ` (${col.write_program_count} write)` : ''}`"
            >
              {{ col.program_usage_count }}p
            </span>
          </div>
        </button>
      </div>
    </template>
  </div>
</template>

<script setup>
// Gene - Dec 22, 2026: Filterable inline child column list for expanding tables in Database Map Split List
import { computed, ref, watch } from 'vue'
import { RefreshCw, Search, X } from 'lucide-vue-next'

const props = defineProps({
  tableId: { type: [Number, String], required: true },
  columns: { type: Array, default: () => [] },
  loading: { type: Boolean, default: false },
  selectedColumnId: { type: Number, default: null }
})

const emit = defineEmits(['select-table-overview', 'select-column'])

const colSearch = ref('')
const colFilter = ref('all')

function linkTotal(col) {
  return Number(col.outgoing_link_count || 0) + Number(col.incoming_link_count || 0)
}

const linkedCount = computed(() => props.columns.filter((c) => linkTotal(c) > 0).length)
// Gene - Dec 22, 2026: Count columns used by at least one program (even with zero table links)
const usedCount = computed(() => props.columns.filter((c) => Number(c.program_usage_count || 0) > 0).length)
const keysCount = computed(() => props.columns.filter((c) => c.is_pk_sql || c.is_pk_xml || c.is_fk_sql).length)

const filterPills = computed(() => [
  { id: 'all', label: 'All', count: props.columns.length },
  { id: 'used', label: 'Used', count: usedCount.value },
  { id: 'linked', label: 'Linked', count: linkedCount.value },
  { id: 'keys', label: 'Keys', count: keysCount.value }
])

const filteredColumns = computed(() => {
  const q = colSearch.value.trim().toLowerCase()
  return props.columns.filter((c) => {
    if (colFilter.value === 'used' && Number(c.program_usage_count || 0) === 0) return false
    if (colFilter.value === 'linked' && linkTotal(c) === 0) return false
    if (colFilter.value === 'keys' && !(c.is_pk_sql || c.is_pk_xml || c.is_fk_sql)) return false
    if (q) {
      const hay = `${c.ordinal} ${c.name || ''} ${c.db_column_name || ''} ${c.data_type || ''} ${c.sql_data_type || ''}`.toLowerCase()
      return hay.includes(q)
    }
    return true
  })
})

watch(
  () => props.tableId,
  () => {
    colSearch.value = ''
    colFilter.value = 'all'
  }
)
</script>
