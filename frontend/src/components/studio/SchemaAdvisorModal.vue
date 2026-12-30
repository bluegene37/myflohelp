<!-- Gene - Dec 30, 2026: SQL Index & Schema Health Advisor modal generating copyable CREATE INDEX T-SQL and schema drift diagnostics -->
<template>
  <Teleport to="body">
    <div
      v-if="open"
      class="fixed inset-0 z-[72] flex items-center justify-center bg-black/55 p-3 sm:p-5 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
      aria-label="SQL Index and Schema Health Advisor"
      @click.self="$emit('close')"
    >
      <div class="flex max-h-[90vh] w-full max-w-5xl flex-col overflow-hidden rounded-2xl border border-[#DCEAE2] bg-white shadow-2xl dark:border-[#1E332B] dark:bg-[#121F1A]">
        <div class="flex flex-wrap items-center justify-between gap-3 border-b border-[#E2EDE7] px-5 py-4 dark:border-[#1E332B]">
          <div class="flex items-center gap-2.5 min-w-0">
            <span class="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-[#ECF7F1] text-[#0A8F5C] dark:bg-[#173026] dark:text-[#72CA9B]">
              <Sparkles class="h-4 w-4" />
            </span>
            <div class="min-w-0">
              <h2 class="text-base font-extrabold text-[#10221B] dark:text-[#EDF5F0]">
                SQL Index &amp; Schema Health Advisor
              </h2>
              <p class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
                Ranks unindexed join/locate/FK columns, XML-only indexes missing in SQL Server, tables without primary keys, and write hotspots.
              </p>
            </div>
          </div>
          <div class="flex items-center gap-2 shrink-0">
            <button
              v-if="activeDdlScript"
              type="button"
              @click="copyScript(activeDdlScript, 'all-ddl')"
              class="myflo-btn-secondary !px-2.5 !py-1.5 !text-xs"
            >
              <Check v-if="copiedId === 'all-ddl'" class="h-3.5 w-3.5 text-[#0A8F5C]" />
              <Copy v-else class="h-3.5 w-3.5" />
              {{ copiedId === 'all-ddl' ? 'Copied DDL' : 'Copy All T-SQL' }}
            </button>
            <button
              type="button"
              @click="$emit('close')"
              aria-label="Close schema advisor"
              class="rounded-lg p-1.5 text-[#4B6359] hover:bg-[#ECF7F1] dark:text-[#98B3A7] dark:hover:bg-[#172821]"
            >
              <X class="h-4 w-4" />
            </button>
          </div>
        </div>

        <div v-if="loading" class="p-10 text-center text-xs text-[#4B6359] dark:text-[#98B3A7]">
          Analyzing Range/Locate links, SQL indexes, primary keys, and program write paths...
        </div>

        <div v-else-if="report" class="flex-1 overflow-y-auto p-5 space-y-4 text-xs">
          <!-- Gene - Dec 30, 2026: Tabs -->
          <div class="flex flex-wrap gap-1.5">
            <button
              v-for="tab in advisorTabs"
              :key="tab.id"
              type="button"
              @click="activeTab = tab.id"
              class="rounded-full border px-3 py-1 text-[11px] font-semibold transition"
              :class="activeTab === tab.id
                ? 'border-[#0A8F5C] bg-[#0A8F5C] text-white'
                : 'border-[#DCEAE2] bg-[#F6FAF8] text-[#4B6359] hover:border-[#0A8F5C] dark:border-[#1E332B] dark:bg-[#0B1411] dark:text-[#98B3A7]'"
            >
              {{ tab.label }} ({{ tab.count }})
            </button>
          </div>

          <!-- Gene - Dec 30, 2026: TAB 1: Missing Supporting Indexes -->
          <div v-if="activeTab === 'missing_indexes'" class="space-y-2.5">
            <div v-if="!report.missing_indexes?.length" class="rounded-xl border border-[#C8E9D7] bg-[#ECF7F1]/70 p-6 text-center font-semibold text-[#077349] dark:border-[#1E332B] dark:bg-[#173026] dark:text-[#72CA9B]">
              Every active join, locate, and foreign-key target column already has a leading index or primary key.
            </div>
            <div
              v-for="rec in report.missing_indexes"
              :key="`mi-${rec.table_id}-${rec.db_column_name}`"
              class="rounded-xl border border-[#E2EDE7] bg-[#FCFDFC] p-3.5 space-y-2 dark:border-[#1E332B] dark:bg-[#0F1B17]"
            >
              <div class="flex flex-wrap items-start justify-between gap-2">
                <div class="space-y-0.5">
                  <div class="flex flex-wrap items-center gap-1.5">
                    <button
                      type="button"
                      @click="$emit('select-column', { tableId: rec.table_id, columnId: rec.column_id })"
                      class="font-mono text-xs font-extrabold text-[#0A8F5C] hover:underline dark:text-[#72CA9B]"
                    >
                      {{ rec.table_name }}.{{ rec.column_name }}
                    </button>
                    <span v-if="rec.has_sql_fk" class="rounded bg-rose-100 px-1.5 py-0.5 text-[10px] font-bold text-rose-700 dark:bg-rose-950/60 dark:text-rose-300">
                      Unindexed FK
                    </span>
                    <span class="rounded bg-amber-100 px-1.5 py-0.5 font-mono text-[10px] font-bold text-amber-800 dark:bg-amber-950/60 dark:text-amber-300">
                      Score {{ rec.impact_score }}
                    </span>
                    <span v-if="rec.sql_row_count !== null && rec.sql_row_count !== undefined" class="text-[11px] text-[#5D7A6E] dark:text-[#84A396]">
                      ~{{ Number(rec.sql_row_count).toLocaleString() }} rows
                    </span>
                  </div>
                  <div class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
                    {{ rec.link_count }} link(s) &bull; {{ rec.program_hits }} program references &bull;
                    {{ rec.exact_lookups }} exact locate(s) &bull; {{ rec.range_scans }} range filter(s)
                  </div>
                </div>
                <button
                  type="button"
                  @click="copyScript(rec.ddl, `mi-${rec.table_id}-${rec.db_column_name}`)"
                  class="myflo-btn-secondary !px-2.5 !py-1 !text-[11px]"
                >
                  <Check v-if="copiedId === `mi-${rec.table_id}-${rec.db_column_name}`" class="h-3 w-3 text-[#0A8F5C]" />
                  <Copy v-else class="h-3 w-3" />
                  {{ copiedId === `mi-${rec.table_id}-${rec.db_column_name}` ? 'Copied' : 'Copy SQL' }}
                </button>
              </div>
              <pre class="overflow-x-auto rounded-lg bg-[#0B1411] px-3 py-2 font-mono text-[11px] text-[#D8EFE2]">{{ rec.ddl }}</pre>
            </div>
          </div>

          <!-- Gene - Dec 30, 2026: TAB 2: XML-Only Indexes Missing in SQL Server -->
          <div v-else-if="activeTab === 'xml_only_indexes'" class="space-y-2.5">
            <div v-if="!report.has_sql_sync" class="rounded-xl border border-amber-200 bg-amber-50 p-5 text-center text-amber-900 dark:border-amber-900/60 dark:bg-amber-950/30 dark:text-amber-200">
              Sync SQL Server metadata on this scan to compare uniPaaS XML indexes against live SQL Server indexes.
            </div>
            <div v-else-if="!report.xml_only_indexes?.length" class="rounded-xl border border-[#C8E9D7] bg-[#ECF7F1]/70 p-6 text-center font-semibold text-[#077349] dark:border-[#1E332B] dark:bg-[#173026] dark:text-[#72CA9B]">
              All uniPaaS XML indexes on synced tables exist in SQL Server.
            </div>
            <div
              v-for="xi in report.xml_only_indexes"
              :key="`xi-${xi.index_id}`"
              class="rounded-xl border border-[#E2EDE7] bg-[#FCFDFC] p-3.5 space-y-2 dark:border-[#1E332B] dark:bg-[#0F1B17]"
            >
              <div class="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <button
                    type="button"
                    @click="$emit('select-table', xi.table_id)"
                    class="font-mono text-xs font-extrabold text-[#0A8F5C] hover:underline dark:text-[#72CA9B]"
                  >
                    {{ xi.table_name }}
                  </button>
                  <span class="ml-2 font-mono text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
                    XML Index: {{ xi.index_name }} ({{ xi.columns.join(', ') }})
                  </span>
                </div>
                <button
                  type="button"
                  @click="copyScript(xi.ddl, `xi-${xi.index_id}`)"
                  class="myflo-btn-secondary !px-2.5 !py-1 !text-[11px]"
                >
                  {{ copiedId === `xi-${xi.index_id}` ? 'Copied' : 'Copy SQL' }}
                </button>
              </div>
              <pre class="overflow-x-auto rounded-lg bg-[#0B1411] px-3 py-2 font-mono text-[11px] text-[#D8EFE2]">{{ xi.ddl }}</pre>
            </div>
          </div>

          <!-- Gene - Dec 30, 2026: TAB 3: Tables Missing Primary Keys -->
          <div v-else-if="activeTab === 'missing_pk'">
            <div v-if="!report.missing_pk_tables?.length" class="rounded-xl border border-[#C8E9D7] bg-[#ECF7F1]/70 p-6 text-center font-semibold text-[#077349] dark:border-[#1E332B] dark:bg-[#173026] dark:text-[#72CA9B]">
              Every active table has a primary key defined.
            </div>
            <div v-else class="overflow-x-auto rounded-xl border border-[#E2EDE7] dark:border-[#1E332B]">
              <table class="min-w-full divide-y divide-[#E2EDE7] text-left dark:divide-[#1E332B]">
                <thead class="bg-[#F6FAF8] text-[10px] font-bold uppercase text-[#4B6359] dark:bg-[#0F1B17] dark:text-[#98B3A7]">
                  <tr>
                    <th class="px-3.5 py-2.5">Table</th>
                    <th class="px-3.5 py-2.5">Physical Name</th>
                    <th class="px-3.5 py-2.5">Columns</th>
                    <th class="px-3.5 py-2.5">Programs</th>
                    <th class="px-3.5 py-2.5">SQL Rows</th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-[#EDF4F0] dark:divide-[#1A2B24]">
                  <tr v-for="t in report.missing_pk_tables" :key="`pk-${t.table_id}`">
                    <td class="px-3.5 py-2">
                      <button type="button" @click="$emit('select-table', t.table_id)" class="font-mono font-bold text-[#0A8F5C] hover:underline">
                        {{ t.table_name }}
                      </button>
                    </td>
                    <td class="px-3.5 py-2 font-mono text-[11px]">{{ t.physical_name }}</td>
                    <td class="px-3.5 py-2 tabular-nums">{{ t.column_count }}</td>
                    <td class="px-3.5 py-2 tabular-nums font-semibold">{{ t.program_usage_count }}</td>
                    <td class="px-3.5 py-2 tabular-nums">{{ t.sql_row_count !== null ? Number(t.sql_row_count).toLocaleString() : '-' }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>

          <!-- Gene - Dec 30, 2026: TAB 4: Write Hotspots -->
          <div v-else-if="activeTab === 'write_hotspots'">
            <div v-if="!report.write_hotspots?.length" class="p-6 text-center text-[#4B6359]">
              No program write usages recorded in this scan.
            </div>
            <div v-else class="overflow-x-auto rounded-xl border border-[#E2EDE7] dark:border-[#1E332B]">
              <table class="min-w-full divide-y divide-[#E2EDE7] text-left dark:divide-[#1E332B]">
                <thead class="bg-[#F6FAF8] text-[10px] font-bold uppercase text-[#4B6359] dark:bg-[#0F1B17] dark:text-[#98B3A7]">
                  <tr>
                    <th class="px-3.5 py-2.5">Table</th>
                    <th class="px-3.5 py-2.5">Writing Programs</th>
                    <th class="px-3.5 py-2.5">Total Programs</th>
                    <th class="px-3.5 py-2.5">Indexes</th>
                    <th class="px-3.5 py-2.5">Primary Key</th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-[#EDF4F0] dark:divide-[#1A2B24]">
                  <tr v-for="wh in report.write_hotspots" :key="`wh-${wh.table_id}`">
                    <td class="px-3.5 py-2">
                      <button type="button" @click="$emit('select-table', wh.table_id)" class="font-mono font-bold text-[#0A8F5C] hover:underline">
                        {{ wh.table_name }}
                      </button>
                    </td>
                    <td class="px-3.5 py-2 font-bold text-amber-700 dark:text-amber-300 tabular-nums">{{ wh.write_programs }}</td>
                    <td class="px-3.5 py-2 tabular-nums">{{ wh.total_programs }}</td>
                    <td class="px-3.5 py-2 tabular-nums">{{ wh.index_count }}</td>
                    <td class="px-3.5 py-2">
                      <span v-if="wh.has_pk" class="text-[#0A8F5C] font-bold">Yes</span>
                      <span v-else class="text-rose-600 font-bold">Missing</span>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>

          <!-- Gene - Dec 30, 2026: TAB 5: XML vs SQL Drift -->
          <div v-else-if="activeTab === 'drift'">
            <div v-if="!report.has_sql_sync" class="rounded-xl border border-amber-200 bg-amber-50 p-5 text-center text-amber-900 dark:border-amber-900/60 dark:bg-amber-950/30 dark:text-amber-200">
              Sync SQL Server metadata on this scan to inspect XML vs SQL table drift.
            </div>
            <div v-else-if="!report.drift_tables?.length" class="rounded-xl border border-[#C8E9D7] bg-[#ECF7F1]/70 p-6 text-center font-semibold text-[#077349] dark:border-[#1E332B] dark:bg-[#173026] dark:text-[#72CA9B]">
              Zero table drift detected between uniPaaS XML and SQL Server.
            </div>
            <div v-else class="overflow-x-auto rounded-xl border border-[#E2EDE7] dark:border-[#1E332B]">
              <table class="min-w-full divide-y divide-[#E2EDE7] text-left dark:divide-[#1E332B]">
                <thead class="bg-[#F6FAF8] text-[10px] font-bold uppercase text-[#4B6359] dark:bg-[#0F1B17] dark:text-[#98B3A7]">
                  <tr>
                    <th class="px-3.5 py-2.5">Table</th>
                    <th class="px-3.5 py-2.5">Drift Status</th>
                    <th class="px-3.5 py-2.5">Programs</th>
                    <th class="px-3.5 py-2.5">SQL Rows</th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-[#EDF4F0] dark:divide-[#1A2B24]">
                  <tr v-for="dt in report.drift_tables" :key="`dt-${dt.table_id}`">
                    <td class="px-3.5 py-2">
                      <button type="button" @click="$emit('select-table', dt.table_id)" class="font-mono font-bold text-[#0A8F5C] hover:underline">
                        {{ dt.table_name }}
                      </button>
                    </td>
                    <td class="px-3.5 py-2">
                      <span
                        class="rounded-full px-2 py-0.5 text-[10px] font-bold"
                        :class="dt.drift_kind === 'xml_only'
                          ? 'bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300'
                          : 'bg-blue-100 text-blue-800 dark:bg-blue-950/60 dark:text-blue-300'"
                      >
                        {{ dt.drift_kind === 'xml_only' ? 'In XML Only (Missing in SQL)' : 'In SQL Only (Not in XML)' }}
                      </span>
                    </td>
                    <td class="px-3.5 py-2 tabular-nums">{{ dt.program_usage_count }}</td>
                    <td class="px-3.5 py-2 tabular-nums">{{ dt.sql_row_count !== null ? Number(dt.sql_row_count).toLocaleString() : '-' }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
// Gene - Dec 30, 2026: Schema & Index Advisor modal state and DDL copy helper
import { computed, ref } from 'vue'
import { Check, Copy, Sparkles, X } from 'lucide-vue-next'
import { useUiStore } from '@/stores/ui'

const props = defineProps({
  open: { type: Boolean, default: false },
  report: { type: Object, default: null },
  loading: { type: Boolean, default: false }
})

defineEmits(['close', 'select-table', 'select-column'])

const ui = useUiStore()
const activeTab = ref('missing_indexes')
const copiedId = ref('')

const advisorTabs = computed(() => {
  const s = props.report?.summary || {}
  return [
    { id: 'missing_indexes', label: 'Missing Indexes', count: s.missing_indexes_count || 0 },
    { id: 'xml_only_indexes', label: 'XML-Only Indexes', count: s.xml_only_indexes_count || 0 },
    { id: 'missing_pk', label: 'No Primary Key', count: s.missing_pk_count || 0 },
    { id: 'write_hotspots', label: 'Write Hotspots', count: s.write_hotspots_count || 0 },
    { id: 'drift', label: 'XML vs SQL Drift', count: s.drift_tables_count || 0 }
  ]
})

const activeDdlScript = computed(() => {
  if (activeTab.value === 'missing_indexes') {
    return (props.report?.missing_indexes || []).map((r) => r.ddl).filter(Boolean).join('\n')
  }
  if (activeTab.value === 'xml_only_indexes') {
    return (props.report?.xml_only_indexes || []).map((r) => r.ddl).filter(Boolean).join('\n')
  }
  return ''
})

async function copyScript(sql, idKey) {
  try {
    await navigator.clipboard.writeText(sql)
    copiedId.value = idKey
    setTimeout(() => {
      if (copiedId.value === idKey) copiedId.value = ''
    }, 1600)
    ui.notify('T-SQL copied to clipboard.', 'success')
  } catch {
    ui.notify('Clipboard copy failed.', 'error')
  }
}
</script>
