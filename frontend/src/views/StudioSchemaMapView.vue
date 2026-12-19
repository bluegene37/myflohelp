<!-- Gene - Dec 19, 2026: Staff Studio Database & Table Map view for uniPaaS XML tables, Range/Locate links, SQL indexes/PKs/FKs, and program usage -->
<template>
  <div class="space-y-5">
    <!-- Header -->
    <div class="flex flex-wrap items-start justify-between gap-3">
      <div class="space-y-1">
        <div class="flex flex-wrap items-center gap-2">
          <h1 class="text-2xl font-extrabold text-[#10221B] dark:text-[#EDF5F0]">Database Map</h1>
          <span
            v-if="scan"
            class="rounded-full border border-[#C8E9D7] bg-[#ECF7F1] px-2.5 py-0.5 text-[11px] font-semibold text-[#077349] dark:border-[#1E332B] dark:bg-[#173026] dark:text-[#72CA9B]"
          >
            {{ scan.include_unused ? 'Includes NU/BU/Backup' : 'NU/BU/Backup Filtered' }}
          </span>
          <span
            v-if="scan?.sql_database"
            class="rounded-full border border-blue-200 bg-blue-50 px-2.5 py-0.5 text-[11px] font-semibold text-blue-700 dark:border-blue-900/60 dark:bg-blue-950/40 dark:text-blue-300"
          >
            SQL: {{ scan.sql_server }}/{{ scan.sql_database }}
          </span>
        </div>
        <p class="text-xs text-[#4B6359] dark:text-[#98B3A7]">
          Inspect uniPaaS tables, inferred Range &amp; Locate column links, SQL Server indexes, primary/foreign keys, and where each connection is used.
        </p>
        <p v-if="scan" class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
          Last scan: <span class="font-semibold">{{ formatDate(scan.created_at) }}</span>
          <span v-if="scan.duration_ms"> &bull; Rust scan {{ (scan.duration_ms / 1000).toFixed(1) }}s</span>
          <span v-if="scan.sql_synced_at"> &bull; SQL synced {{ formatDate(scan.sql_synced_at) }}</span>
          <span v-if="scan.programs_skipped_unused"> &bull; {{ scan.programs_skipped_unused }} unused programs &amp; {{ scan.subtasks_skipped_unused }} subtasks skipped</span>
        </p>
      </div>

      <div class="flex flex-wrap items-center gap-2">
        <button
          v-if="scan"
          type="button"
          @click="exportSnapshot"
          class="myflo-btn-secondary !text-xs"
        >
          <Download class="h-3.5 w-3.5" />
          Export JSON
        </button>
        <template v-if="canScan">
          <label class="myflo-btn-secondary !text-xs cursor-pointer">
            <Upload class="h-3.5 w-3.5" />
            Import JSON
            <input type="file" accept=".json,application/json" class="hidden" @change="handleImportJson" />
          </label>
          <button
            v-if="scan && capabilities.local_scan_enabled"
            type="button"
            @click="openModal('sql')"
            class="myflo-btn-secondary !text-xs"
          >
            <RefreshCw class="h-3.5 w-3.5 text-[#0A8F5C]" />
            Sync SQL Only
          </button>
          <button
            v-if="capabilities.local_scan_enabled"
            type="button"
            @click="openModal('scan')"
            class="myflo-btn-primary !text-xs"
          >
            <ScanSearch class="h-3.5 w-3.5" />
            Scan XML + SQL
          </button>
        </template>
      </div>
    </div>

    <!-- Empty State -->
    <div
      v-if="!loadingSummary && !scan"
      class="rounded-2xl border border-dashed border-[#C8E9D7] bg-white p-10 text-center space-y-3 dark:border-[#1E332B] dark:bg-[#121F1A]"
    >
      <Database class="mx-auto h-10 w-10 text-[#0A8F5C]" />
      <h2 class="text-base font-bold text-[#10221B] dark:text-[#EDF5F0]">No schema scan loaded yet</h2>
      <p class="mx-auto max-w-md text-xs text-[#4B6359] dark:text-[#98B3A7]">
        Run the native Rust scanner against your uniPaaS source XML folder (and optionally sync SQL Server indexes, primary keys, and foreign keys), or import an exported JSON snapshot.
      </p>
      <div class="flex flex-wrap items-center justify-center gap-2 pt-2">
        <button
          v-if="canScan && capabilities.local_scan_enabled"
          type="button"
          @click="openModal('scan')"
          class="myflo-btn-primary !text-xs"
        >
          <ScanSearch class="h-3.5 w-3.5" />
          Run First Scan
        </button>
        <label v-if="canScan" class="myflo-btn-secondary !text-xs cursor-pointer">
          <Upload class="h-3.5 w-3.5" />
          Import JSON Snapshot
          <input type="file" accept=".json,application/json" class="hidden" @change="handleImportJson" />
        </label>
      </div>
    </div>

    <template v-else-if="scan">
      <!-- KPI Strip -->
      <div class="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
        <div
          v-for="kpi in kpiCards"
          :key="kpi.label"
          class="rounded-xl border border-[#E2EDE7] bg-white px-3.5 py-3 dark:border-[#1E332B] dark:bg-[#121F1A]"
        >
          <div class="text-[11px] font-medium text-[#4B6359] dark:text-[#98B3A7]">{{ kpi.label }}</div>
          <div class="mt-0.5 text-xl font-extrabold text-[#10221B] dark:text-[#EDF5F0]">{{ kpi.value }}</div>
          <div class="text-[10px] text-[#4B6359] dark:text-[#98B3A7] truncate">{{ kpi.sub }}</div>
        </div>
      </div>

      <!-- Main Tabs & View Mode Toggle -->
      <div class="flex flex-wrap items-center justify-between gap-2 border-b border-[#E2EDE7] pb-2 dark:border-[#1E332B]">
        <div class="flex flex-wrap items-center gap-1.5">
          <button
            v-for="tab in [
              { id: 'tables', label: 'Tables & Connections', icon: Table2 },
              { id: 'links', label: 'All Links', icon: Link2 },
              { id: 'programs', label: 'Programs', icon: FileCode2 }
            ]"
            :key="tab.id"
            type="button"
            @click="switchMainTab(tab.id)"
            class="inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold transition"
            :class="mainTab === tab.id
              ? 'bg-[#0A8F5C] text-white'
              : 'text-[#4B6359] hover:bg-[#ECF7F1] hover:text-[#0A8F5C] dark:text-[#98B3A7] dark:hover:bg-[#172821]'"
          >
            <component :is="tab.icon" class="h-3.5 w-3.5" />
            {{ tab.label }}
          </button>
        </div>

        <!-- Gene - Dec 19, 2026: Switch between Split List, Card Grid, and Full Map views -->
        <div v-if="mainTab === 'tables'" class="flex items-center gap-1 rounded-xl border border-[#DCEAE2] bg-[#F6FAF8] p-1 text-xs dark:border-[#1E332B] dark:bg-[#0D1714]">
          <button
            v-for="vm in [
              { id: 'split', label: 'Split List', icon: List },
              { id: 'grid', label: 'Card Grid', icon: LayoutGrid },
              { id: 'map', label: 'Full Map', icon: Network }
            ]"
            :key="vm.id"
            type="button"
            @click="setTableViewMode(vm.id)"
            class="inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 font-semibold transition"
            :class="tableViewMode === vm.id
              ? 'bg-white text-[#077349] shadow-sm dark:bg-[#173026] dark:text-[#72CA9B]'
              : 'text-[#4B6359] hover:text-[#0A8F5C] dark:text-[#98B3A7]'"
          >
            <component :is="vm.icon" class="h-3.5 w-3.5" />
            {{ vm.label }}
          </button>
        </div>
      </div>

      <!-- Breadcrumb Navigation Trail -->
      <div
        v-if="mainTab === 'tables' && navHistory.length > 0"
        class="flex flex-wrap items-center gap-1.5 text-[11px]"
      >
        <button
          v-if="navHistory.length > 1"
          type="button"
          @click="goBackTable"
          class="inline-flex items-center gap-1 rounded-lg border border-[#DCEAE2] bg-white px-2.5 py-1 font-semibold text-[#4B6359] hover:bg-[#ECF7F1] hover:text-[#077349] dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#98B3A7]"
        >
          <ArrowLeft class="h-3 w-3" />
          Back
        </button>
        <span class="text-[#4B6359] dark:text-[#98B3A7] ml-1">Trail:</span>
        <template v-for="(item, idx) in navHistory" :key="`${item.id}-${idx}`">
          <span v-if="idx > 0" class="text-[#94A3B8]">&rsaquo;</span>
          <button
            type="button"
            @click="selectTable(item.id, { fromTrail: true, openDrawer: tableViewMode === 'grid' })"
            class="rounded-full px-2 py-0.5 font-mono transition"
            :class="idx === navHistory.length - 1
              ? 'bg-[#0A8F5C] text-white font-semibold'
              : 'bg-[#ECF7F1] text-[#077349] hover:bg-[#D4EFE0] dark:bg-[#173026] dark:text-[#72CA9B]'"
          >
            {{ item.name }}
          </button>
        </template>
      </div>

      <!-- TAB 1A: Card Grid Horizontal Filter Bar & Cards -->
      <div v-if="mainTab === 'tables' && tableViewMode === 'grid'" class="space-y-4">
        <div class="rounded-2xl border border-[#E2EDE7] bg-white p-4 space-y-3 text-xs dark:border-[#1E332B] dark:bg-[#121F1A]">
          <div class="flex flex-wrap items-center gap-2.5">
            <input
              v-model="tableFilters.q"
              @input="debouncedLoadTables"
              type="text"
              placeholder="Search table, physical name, or column..."
              class="w-full sm:w-72 rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#0B1411]"
            />
            <button
              type="button"
              @click="tableFilters.data_source = tableFilters.data_source === 'MyFlo' ? '' : 'MyFlo'; resetTablePageAndLoad()"
              class="rounded-full px-3 py-1 text-[11px] font-semibold border transition"
              :class="tableFilters.data_source === 'MyFlo'
                ? 'border-[#0A8F5C] bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]'
                : 'border-[#DCEAE2] text-[#4B6359] dark:border-[#1E332B] dark:text-[#98B3A7]'"
            >
              MyFlo DB only
            </button>
            <button
              type="button"
              @click="tableFilters.has_links = tableFilters.has_links === 'yes' ? 'all' : 'yes'; resetTablePageAndLoad()"
              class="rounded-full px-3 py-1 text-[11px] font-semibold border transition"
              :class="tableFilters.has_links === 'yes'
                ? 'border-[#0A8F5C] bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]'
                : 'border-[#DCEAE2] text-[#4B6359] dark:border-[#1E332B] dark:text-[#98B3A7]'"
            >
              Connected only
            </button>
            <button
              type="button"
              @click="tableFilters.pk_status = tableFilters.pk_status === 'missing_pk' ? 'all' : 'missing_pk'; resetTablePageAndLoad()"
              class="rounded-full px-3 py-1 text-[11px] font-semibold border transition"
              :class="tableFilters.pk_status === 'missing_pk'
                ? 'border-amber-500 bg-amber-50 text-amber-800 dark:bg-amber-950/40 dark:text-amber-300'
                : 'border-[#DCEAE2] text-[#4B6359] dark:border-[#1E332B] dark:text-[#98B3A7]'"
            >
              Missing PK
            </button>
            <span class="ml-auto text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
              {{ tablesTotal.toLocaleString() }} table{{ tablesTotal === 1 ? '' : 's' }}
            </span>
          </div>
          <div class="grid grid-cols-2 gap-2 sm:grid-cols-4">
            <select v-model="tableFilters.data_source" @change="resetTablePageAndLoad" class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-1.5 text-[11px] dark:border-[#1E332B] dark:bg-[#0B1411]">
              <option value="">All Sources</option>
              <option v-for="ds in facets.data_sources" :key="ds.name" :value="ds.name">{{ ds.name }} ({{ ds.count }})</option>
            </select>
            <select v-model="tableFilters.folder" @change="resetTablePageAndLoad" class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-1.5 text-[11px] dark:border-[#1E332B] dark:bg-[#0B1411]">
              <option value="">All Folders</option>
              <option v-for="f in facets.folders" :key="f.raw || '__root__'" :value="f.raw || '__root__'">{{ f.name }} ({{ f.count }})</option>
            </select>
            <select v-model="tableFilters.sync_status" @change="resetTablePageAndLoad" class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-1.5 text-[11px] dark:border-[#1E332B] dark:bg-[#0B1411]">
              <option value="all">XML &amp; SQL</option>
              <option value="both">Matched (XML + SQL)</option>
              <option value="xml_only">XML Only</option>
              <option value="sql_only">SQL Only</option>
            </select>
            <select v-model="tableFilters.sort" @change="resetTablePageAndLoad" class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-1.5 text-[11px] dark:border-[#1E332B] dark:bg-[#0B1411]">
              <option value="connections">Most Connected</option>
              <option value="programs">Most Used</option>
              <option value="name">Name (A-Z)</option>
              <option value="columns">Most Columns</option>
              <option value="indexes">Most Indexes</option>
              <option value="rows">Most Rows (SQL)</option>
            </select>
          </div>
        </div>

        <div v-if="loadingTables" class="rounded-2xl border border-[#E2EDE7] bg-white p-10 text-center text-xs text-[#4B6359] dark:border-[#1E332B] dark:bg-[#121F1A]">
          Loading tables...
        </div>
        <div v-else-if="!tables.length" class="rounded-2xl border border-[#E2EDE7] bg-white p-10 text-center text-xs text-[#4B6359] dark:border-[#1E332B] dark:bg-[#121F1A]">
          No tables match the current filter.
        </div>
        <div v-else class="grid grid-cols-1 gap-3.5 md:grid-cols-2 xl:grid-cols-3">
          <div
            v-for="t in tables"
            :key="`card-${t.id}`"
            @click="selectTable(t.id, { openDrawer: true })"
            class="cursor-pointer rounded-2xl border bg-white p-4 space-y-3 transition hover:border-[#0A8F5C] hover:shadow-md dark:bg-[#121F1A]"
            :class="selectedTableId === t.id && drawerOpen
              ? 'border-[#0A8F5C] ring-2 ring-[#0A8F5C]/20'
              : 'border-[#E2EDE7] dark:border-[#1E332B]'"
          >
            <div class="flex items-start justify-between gap-2">
              <div class="min-w-0">
                <h3 class="truncate font-mono text-sm font-extrabold text-[#10221B] dark:text-[#EDF5F0]">{{ t.name }}</h3>
                <p class="truncate text-[10px] text-[#4B6359] dark:text-[#98B3A7]">
                  {{ t.data_source || 'N/A' }}<span v-if="t.folder_name"> &bull; {{ t.folder_name }}</span>
                  <span v-if="t.sql_row_count !== null"> &bull; ~{{ t.sql_row_count.toLocaleString() }} rows</span>
                </p>
              </div>
              <span
                class="shrink-0 rounded px-1.5 py-0.5 text-[10px] font-semibold"
                :class="t.in_xml && t.in_sql
                  ? 'bg-[#ECF7F1] text-[#077349] dark:bg-[#122920] dark:text-[#72CA9B]'
                  : (t.in_sql ? 'bg-blue-50 text-blue-700 dark:bg-blue-950/50 dark:text-blue-300' : 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300')"
              >
                {{ t.in_xml && t.in_sql ? 'XML+SQL' : (t.in_sql ? 'SQL' : 'XML') }}
              </span>
            </div>

            <div class="flex flex-wrap items-center gap-1.5 text-[10px]">
              <span
                v-if="t.pk_columns?.length"
                class="rounded-full border border-[#C8E9D7] bg-[#ECF7F1] px-2 py-0.5 font-mono font-semibold text-[#077349] dark:border-[#1E332B] dark:bg-[#173026] dark:text-[#72CA9B]"
              >
                PK: {{ t.pk_columns.slice(0, 2).join(', ') }}<span v-if="t.pk_columns.length > 2">...</span>
              </span>
              <span
                v-else
                class="rounded-full border border-amber-200 bg-amber-50 px-2 py-0.5 font-semibold text-amber-800 dark:border-amber-900 dark:bg-amber-950/40 dark:text-amber-300"
              >
                No PK
              </span>
            </div>

            <div class="grid grid-cols-4 gap-1.5 text-center text-[10px]">
              <div class="rounded-lg bg-[#F6FAF8] py-1.5 dark:bg-[#0D1714]">
                <div class="font-bold text-[#10221B] dark:text-[#EDF5F0]">{{ t.column_count }}</div>
                <div class="text-[#4B6359] dark:text-[#98B3A7]">Cols</div>
              </div>
              <div class="rounded-lg bg-[#F6FAF8] py-1.5 dark:bg-[#0D1714]">
                <div class="font-bold text-[#077349] dark:text-[#72CA9B]">{{ t.outgoing_link_count + t.incoming_link_count }}</div>
                <div class="text-[#4B6359] dark:text-[#98B3A7]">Links</div>
              </div>
              <div class="rounded-lg bg-[#F6FAF8] py-1.5 dark:bg-[#0D1714]">
                <div class="font-bold text-[#10221B] dark:text-[#EDF5F0]">{{ t.index_count }}</div>
                <div class="text-[#4B6359] dark:text-[#98B3A7]">Idx</div>
              </div>
              <div class="rounded-lg bg-[#F6FAF8] py-1.5 dark:bg-[#0D1714]">
                <div class="font-bold text-[#10221B] dark:text-[#EDF5F0]">{{ t.program_usage_count }}</div>
                <div class="text-[#4B6359] dark:text-[#98B3A7]">Progs</div>
              </div>
            </div>

            <div v-if="t.connected_tables?.length" class="space-y-1 pt-0.5">
              <div class="text-[10px] font-semibold uppercase tracking-wide text-[#4B6359] dark:text-[#98B3A7]">Connected To</div>
              <div class="flex flex-wrap gap-1">
                <button
                  v-for="peer in t.connected_tables"
                  :key="`${t.id}-${peer.table_id}-${peer.direction}`"
                  type="button"
                  @click.stop="selectTable(peer.table_id, { openDrawer: true })"
                  class="rounded-full px-2 py-0.5 font-mono text-[10px] border transition"
                  :class="peer.direction === 'in'
                    ? 'border-blue-200 bg-blue-50 text-blue-700 hover:bg-blue-100 dark:border-blue-900/60 dark:bg-blue-950/40 dark:text-blue-300'
                    : 'border-[#C8E9D7] bg-[#ECF7F1] text-[#077349] hover:bg-[#D4EFE0] dark:border-[#1E332B] dark:bg-[#173026] dark:text-[#72CA9B]'"
                >
                  {{ peer.direction === 'in' ? '←' : (peer.direction === 'self' ? '↻' : '→') }} {{ peer.table_name }}
                </button>
              </div>
            </div>
            <div v-else class="text-[10px] text-[#94A3B8]">No inferred column links yet. Click to inspect schema.</div>
          </div>
        </div>

        <div class="flex items-center justify-between rounded-2xl border border-[#E2EDE7] bg-white px-4 py-2.5 text-xs dark:border-[#1E332B] dark:bg-[#121F1A]">
          <button
            type="button"
            :disabled="tablePage <= 1"
            @click="tablePage -= 1; loadTables()"
            class="myflo-btn-secondary !py-1 !px-3 !text-xs disabled:opacity-40"
          >
            Prev
          </button>
          <span class="text-[#4B6359] dark:text-[#98B3A7]">
            Page {{ tablePage }} / {{ Math.max(1, Math.ceil(tablesTotal / 40)) }} ({{ tablesTotal.toLocaleString() }} tables)
          </span>
          <button
            type="button"
            :disabled="tablePage * 40 >= tablesTotal"
            @click="tablePage += 1; loadTables()"
            class="myflo-btn-secondary !py-1 !px-3 !text-xs disabled:opacity-40"
          >
            Next
          </button>
        </div>
      </div>

      <!-- TAB 1B: Full Map View -->
      <div v-if="mainTab === 'tables' && tableViewMode === 'map'" class="space-y-4">
        <div class="flex flex-wrap items-center gap-3 rounded-2xl border border-[#E2EDE7] bg-white p-4 text-xs dark:border-[#1E332B] dark:bg-[#121F1A]">
          <input
            v-model="tableFilters.q"
            @input="debouncedLoadTables"
            type="text"
            placeholder="Filter tables in dropdown..."
            class="w-full sm:w-56 rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#0B1411]"
          />
          <select
            :value="selectedTableId || ''"
            @change="selectTable(Number($event.target.value))"
            class="min-w-[220px] rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 font-mono font-semibold dark:border-[#1E332B] dark:bg-[#0B1411]"
          >
            <option v-for="t in tables" :key="`opt-${t.id}`" :value="t.id">
              {{ t.name }} ({{ t.outgoing_link_count + t.incoming_link_count }} links)
            </option>
          </select>
          <div v-if="tableDetail" class="flex flex-wrap items-center gap-2 ml-auto text-[11px]">
            <span v-if="tableDetail.table.pk_columns?.length" class="rounded-full bg-[#ECF7F1] px-2.5 py-0.5 font-semibold text-[#077349] border border-[#C8E9D7] dark:bg-[#173026] dark:border-[#1E332B] dark:text-[#72CA9B]">
              PK: {{ tableDetail.table.pk_columns.join(', ') }}
            </span>
            <span v-if="tableDetail.table.sql_row_count !== null" class="text-[#4B6359] dark:text-[#98B3A7]">
              ~{{ tableDetail.table.sql_row_count.toLocaleString() }} rows
            </span>
            <button
              type="button"
              @click="tableViewMode = 'split'; detailTab = 'columns'"
              class="myflo-btn-secondary !py-1 !px-2.5 !text-[11px]"
            >
              Inspect Table Details
            </button>
          </div>
        </div>

        <div class="rounded-2xl border border-[#E2EDE7] bg-white p-4 dark:border-[#1E332B] dark:bg-[#121F1A]">
          <SchemaGraphCanvas
            :graph="tableGraph"
            :loading="loadingGraph"
            :min-confidence="graphMinConfidence"
            :expanded="true"
            @update:min-confidence="graphMinConfidence = $event; loadTableGraph(selectedTableId)"
            @select-table="selectTable"
            @inspect-link="openLinkUsagesModal"
          />
        </div>

        <div v-if="tableDetail" class="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <div class="rounded-2xl border border-[#E2EDE7] bg-white p-4 space-y-2.5 dark:border-[#1E332B] dark:bg-[#121F1A]">
            <h3 class="text-xs font-bold uppercase tracking-wide text-[#077349] dark:text-[#72CA9B]">
              Outgoing Connections ({{ tableDetail.outgoing_links.length }})
            </h3>
            <div v-if="!tableDetail.outgoing_links.length" class="text-xs text-[#4B6359]">No outgoing links.</div>
            <div v-else class="grid grid-cols-1 gap-2 sm:grid-cols-2 max-h-[360px] overflow-y-auto">
              <div
                v-for="l in tableDetail.outgoing_links"
                :key="`mo-${l.id}`"
                class="rounded-xl border border-[#E2EDE7] bg-[#F8FCFA] p-2.5 text-xs space-y-1 dark:border-[#1E332B] dark:bg-[#0D1714]"
              >
                <div class="flex items-center justify-between gap-1">
                  <button type="button" @click="selectTable(l.to_table_id)" class="truncate font-mono font-bold text-[#0A8F5C] hover:underline">
                    &rarr; {{ l.to_table }}
                  </button>
                  <span :class="confBadgeClass(l.confidence)">{{ l.confidence }}</span>
                </div>
                <div class="font-mono text-[10px] text-[#4B6359] dark:text-[#98B3A7] truncate">
                  {{ l.from_column }} &rarr; {{ l.to_column }}
                </div>
                <button type="button" @click="openLinkUsagesModal(l)" class="text-[10px] font-semibold text-[#0A8F5C] hover:underline">
                  {{ l.program_count }} prog{{ l.program_count === 1 ? '' : 's' }} ({{ l.via_kinds.join(', ') || 'FK' }})
                </button>
              </div>
            </div>
          </div>

          <div class="rounded-2xl border border-[#E2EDE7] bg-white p-4 space-y-2.5 dark:border-[#1E332B] dark:bg-[#121F1A]">
            <h3 class="text-xs font-bold uppercase tracking-wide text-blue-700 dark:text-blue-300">
              Incoming Connections ({{ tableDetail.incoming_links.length }})
            </h3>
            <div v-if="!tableDetail.incoming_links.length" class="text-xs text-[#4B6359]">No incoming links.</div>
            <div v-else class="grid grid-cols-1 gap-2 sm:grid-cols-2 max-h-[360px] overflow-y-auto">
              <div
                v-for="l in tableDetail.incoming_links"
                :key="`mi-${l.id}`"
                class="rounded-xl border border-[#E2EDE7] bg-[#F8FCFA] p-2.5 text-xs space-y-1 dark:border-[#1E332B] dark:bg-[#0D1714]"
              >
                <div class="flex items-center justify-between gap-1">
                  <button type="button" @click="selectTable(l.from_table_id)" class="truncate font-mono font-bold text-blue-700 dark:text-blue-300 hover:underline">
                    &larr; {{ l.from_table }}
                  </button>
                  <span :class="confBadgeClass(l.confidence)">{{ l.confidence }}</span>
                </div>
                <div class="font-mono text-[10px] text-[#4B6359] dark:text-[#98B3A7] truncate">
                  {{ l.from_column }} &rarr; {{ l.to_column }}
                </div>
                <button type="button" @click="openLinkUsagesModal(l)" class="text-[10px] font-semibold text-[#0A8F5C] hover:underline">
                  {{ l.program_count }} prog{{ l.program_count === 1 ? '' : 's' }} ({{ l.via_kinds.join(', ') || 'FK' }})
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- TAB 1C: Tables & Connections (Split List + Shared Slide-Over Drawer for Grid Mode) -->
      <div v-show="mainTab === 'tables' && (tableViewMode === 'split' || (tableViewMode === 'grid' && drawerOpen))" class="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <!-- Left Pane: Table List -->
        <div v-show="tableViewMode === 'split'" class="lg:col-span-4 space-y-3">
          <div class="rounded-2xl border border-[#E2EDE7] bg-white p-3.5 space-y-2.5 text-xs dark:border-[#1E332B] dark:bg-[#121F1A]">
            <input
              v-model="tableFilters.q"
              @input="debouncedLoadTables"
              type="text"
              placeholder="Search table, physical name, or column..."
              class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#0B1411]"
            />
            <div class="flex flex-wrap gap-1.5">
              <button
                type="button"
                @click="tableFilters.data_source = tableFilters.data_source === 'MyFlo' ? '' : 'MyFlo'; resetTablePageAndLoad()"
                class="rounded-full px-2.5 py-0.5 text-[11px] font-semibold border transition"
                :class="tableFilters.data_source === 'MyFlo'
                  ? 'border-[#0A8F5C] bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]'
                  : 'border-[#DCEAE2] text-[#4B6359] dark:border-[#1E332B] dark:text-[#98B3A7]'"
              >
                MyFlo DB only
              </button>
              <button
                type="button"
                @click="tableFilters.has_links = tableFilters.has_links === 'yes' ? 'all' : 'yes'; resetTablePageAndLoad()"
                class="rounded-full px-2.5 py-0.5 text-[11px] font-semibold border transition"
                :class="tableFilters.has_links === 'yes'
                  ? 'border-[#0A8F5C] bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]'
                  : 'border-[#DCEAE2] text-[#4B6359] dark:border-[#1E332B] dark:text-[#98B3A7]'"
              >
                Connected only
              </button>
              <button
                type="button"
                @click="tableFilters.pk_status = tableFilters.pk_status === 'missing_pk' ? 'all' : 'missing_pk'; resetTablePageAndLoad()"
                class="rounded-full px-2.5 py-0.5 text-[11px] font-semibold border transition"
                :class="tableFilters.pk_status === 'missing_pk'
                  ? 'border-amber-500 bg-amber-50 text-amber-800 dark:bg-amber-950/40 dark:text-amber-300'
                  : 'border-[#DCEAE2] text-[#4B6359] dark:border-[#1E332B] dark:text-[#98B3A7]'"
              >
                Missing PK
              </button>
            </div>
            <div class="grid grid-cols-2 gap-2">
              <select v-model="tableFilters.data_source" @change="resetTablePageAndLoad" class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2 py-1.5 text-[11px] dark:border-[#1E332B] dark:bg-[#0B1411]">
                <option value="">All Sources</option>
                <option v-for="ds in facets.data_sources" :key="ds.name" :value="ds.name">{{ ds.name }} ({{ ds.count }})</option>
              </select>
              <select v-model="tableFilters.folder" @change="resetTablePageAndLoad" class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2 py-1.5 text-[11px] dark:border-[#1E332B] dark:bg-[#0B1411]">
                <option value="">All Folders</option>
                <option v-for="f in facets.folders" :key="f.raw || '__root__'" :value="f.raw || '__root__'">{{ f.name }} ({{ f.count }})</option>
              </select>
              <select v-model="tableFilters.sync_status" @change="resetTablePageAndLoad" class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2 py-1.5 text-[11px] dark:border-[#1E332B] dark:bg-[#0B1411]">
                <option value="all">XML &amp; SQL</option>
                <option value="both">Matched (XML + SQL)</option>
                <option value="xml_only">XML Only</option>
                <option value="sql_only">SQL Only</option>
              </select>
              <select v-model="tableFilters.sort" @change="resetTablePageAndLoad" class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2 py-1.5 text-[11px] dark:border-[#1E332B] dark:bg-[#0B1411]">
                <option value="connections">Most Connected</option>
                <option value="programs">Most Used</option>
                <option value="name">Name (A-Z)</option>
                <option value="columns">Most Columns</option>
                <option value="indexes">Most Indexes</option>
                <option value="rows">Most Rows (SQL)</option>
              </select>
            </div>
          </div>

          <div class="rounded-2xl border border-[#E2EDE7] bg-white overflow-hidden dark:border-[#1E332B] dark:bg-[#121F1A]">
            <div class="flex items-center justify-between border-b border-[#E2EDE7] px-3.5 py-2 text-[11px] text-[#4B6359] dark:border-[#1E332B] dark:text-[#98B3A7]">
              <span>{{ tablesTotal.toLocaleString() }} table{{ tablesTotal === 1 ? '' : 's' }}</span>
              <span>Page {{ tablePage }} / {{ Math.max(1, Math.ceil(tablesTotal / 40)) }}</span>
            </div>
            <div v-if="loadingTables" class="p-6 text-center text-xs text-[#4B6359]">Loading tables...</div>
            <div v-else-if="tables.length === 0" class="p-6 text-center text-xs text-[#4B6359]">No tables match the current filter.</div>
            <div v-else class="divide-y divide-[#EEF4F1] max-h-[600px] overflow-y-auto dark:divide-[#1E332B]">
              <button
                v-for="t in tables"
                :key="t.id"
                type="button"
                @click="selectTable(t.id)"
                class="w-full px-3.5 py-2.5 text-left transition hover:bg-[#F6FAF8] dark:hover:bg-[#172821]"
                :class="selectedTableId === t.id ? 'bg-[#ECF7F1] border-l-4 border-l-[#0A8F5C] dark:bg-[#173026]' : ''"
              >
                <div class="flex items-center justify-between gap-2">
                  <span class="truncate text-xs font-bold text-[#10221B] dark:text-[#EDF5F0]">{{ t.name }}</span>
                  <span
                    class="shrink-0 rounded px-1.5 py-0.5 text-[10px] font-semibold"
                    :class="t.in_xml && t.in_sql
                      ? 'bg-[#ECF7F1] text-[#077349] dark:bg-[#122920] dark:text-[#72CA9B]'
                      : (t.in_sql ? 'bg-blue-50 text-blue-700 dark:bg-blue-950/50 dark:text-blue-300' : 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300')"
                  >
                    {{ t.in_xml && t.in_sql ? 'XML+SQL' : (t.in_sql ? 'SQL' : 'XML') }}
                  </span>
                </div>
                <div class="mt-0.5 flex flex-wrap items-center gap-x-2 gap-y-0.5 text-[10px] text-[#4B6359] dark:text-[#98B3A7]">
                  <span>{{ t.data_source || 'N/A' }}</span>
                  <span>&bull; {{ t.column_count }} cols</span>
                  <span>&bull; {{ t.outgoing_link_count + t.incoming_link_count }} links</span>
                  <span>&bull; {{ t.program_usage_count }} progs</span>
                  <span v-if="!t.pk_columns?.length" class="font-semibold text-amber-700 dark:text-amber-400">&bull; No PK</span>
                </div>
              </button>
            </div>
            <div class="flex items-center justify-between border-t border-[#E2EDE7] px-3 py-2 text-[11px] dark:border-[#1E332B]">
              <button
                type="button"
                :disabled="tablePage <= 1"
                @click="tablePage -= 1; loadTables()"
                class="myflo-btn-secondary !py-1 !px-2.5 !text-[11px] disabled:opacity-40"
              >
                Prev
              </button>
              <button
                type="button"
                :disabled="tablePage * 40 >= tablesTotal"
                @click="tablePage += 1; loadTables()"
                class="myflo-btn-secondary !py-1 !px-2.5 !text-[11px] disabled:opacity-40"
              >
                Next
              </button>
            </div>
          </div>
        </div>

        <!-- Right Pane: Table Inspector (inline in Split List, slide-over drawer in Card Grid) -->
        <div
          :class="tableViewMode === 'grid'
            ? 'fixed inset-0 z-40 flex justify-end bg-black/45 p-0 sm:p-4'
            : 'lg:col-span-8'"
          @click.self="tableViewMode === 'grid' && (drawerOpen = false)"
        >
          <div
            :class="tableViewMode === 'grid'
              ? 'w-full max-w-4xl h-full overflow-y-auto rounded-none sm:rounded-2xl shadow-2xl bg-white dark:bg-[#121F1A] border border-[#E2EDE7] dark:border-[#1E332B]'
              : ''"
          >
          <div v-if="loadingDetail" class="rounded-2xl border border-[#E2EDE7] bg-white p-10 text-center text-xs text-[#4B6359] dark:border-[#1E332B] dark:bg-[#121F1A]">
            Loading table schema and links...
          </div>
          <div v-else-if="!tableDetail" class="rounded-2xl border border-[#E2EDE7] bg-white p-10 text-center text-xs text-[#4B6359] dark:border-[#1E332B] dark:bg-[#121F1A]">
            Select a table on the left to inspect its connection map, columns, indexes, keys, and program usages.
          </div>
          <div v-else class="rounded-2xl border border-[#E2EDE7] bg-white overflow-hidden dark:border-[#1E332B] dark:bg-[#121F1A]" :class="tableViewMode === 'grid' ? '!border-0' : ''">
            <!-- Table Header -->
            <div class="border-b border-[#E2EDE7] p-4 space-y-2 dark:border-[#1E332B]">
              <div class="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <h2 class="text-lg font-extrabold text-[#10221B] dark:text-[#EDF5F0]">
                    {{ tableDetail.table.name }}
                  </h2>
                  <p class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
                    Physical: <code class="font-mono">{{ tableDetail.table.physical_name }}</code>
                    <span v-if="tableDetail.table.sql_schema"> &bull; Schema: {{ tableDetail.table.sql_schema }}</span>
                    &bull; Source: {{ tableDetail.table.data_source || 'N/A' }}
                    <span v-if="tableDetail.table.folder_name"> &bull; Folder: {{ tableDetail.table.folder_name }}</span>
                    <span v-if="tableDetail.table.xml_id"> &bull; XML ID #{{ tableDetail.table.xml_id }}</span>
                    <span v-if="tableDetail.table.sql_row_count !== null"> &bull; ~{{ tableDetail.table.sql_row_count.toLocaleString() }} rows</span>
                  </p>
                </div>
                <div class="flex flex-wrap items-center gap-1.5 text-[11px]">
                  <span v-if="tableDetail.table.pk_columns?.length" class="rounded-full bg-[#ECF7F1] px-2.5 py-0.5 font-semibold text-[#077349] border border-[#C8E9D7] dark:bg-[#173026] dark:border-[#1E332B] dark:text-[#72CA9B]">
                    PK: {{ tableDetail.table.pk_columns.join(', ') }}
                  </span>
                  <span v-else class="rounded-full bg-amber-50 px-2.5 py-0.5 font-semibold text-amber-800 border border-amber-200 dark:bg-amber-950/40 dark:border-amber-900 dark:text-amber-300">
                    No Primary Key
                  </span>
                  <button
                    v-if="tableViewMode === 'grid'"
                    type="button"
                    @click="drawerOpen = false"
                    class="rounded-lg p-1.5 text-[#4B6359] hover:bg-[#ECF7F1] dark:text-[#98B3A7]"
                    title="Close drawer"
                  >
                    <X class="h-4 w-4" />
                  </button>
                </div>
              </div>

              <!-- Sub-tabs -->
              <div class="flex flex-wrap gap-1.5 pt-1 text-xs">
                <button
                  v-for="st in [
                    { id: 'map', label: 'Map' },
                    { id: 'columns', label: `Columns (${tableDetail.columns.length})` },
                    { id: 'connections', label: `Connections (${tableDetail.outgoing_links.length + tableDetail.incoming_links.length})` },
                    { id: 'indexes', label: `Indexes & Keys (${tableDetail.indexes.length})` },
                    { id: 'usage', label: `Where Used (${tableDetail.table.program_usage_count} progs)` }
                  ]"
                  :key="st.id"
                  type="button"
                  @click="detailTab = st.id"
                  class="rounded-lg px-3 py-1.5 font-semibold transition"
                  :class="detailTab === st.id
                    ? 'bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]'
                    : 'text-[#4B6359] hover:bg-[#F6FAF8] dark:text-[#98B3A7] dark:hover:bg-[#172821]'"
                >
                  {{ st.label }}
                </button>
              </div>
            </div>

            <!-- Sub-tab Content -->
            <div class="p-4">
              <!-- SUB-TAB: Map -->
              <div v-if="detailTab === 'map'" class="space-y-4">
                <SchemaGraphCanvas
                  :graph="tableGraph"
                  :loading="loadingGraph"
                  :min-confidence="graphMinConfidence"
                  @update:min-confidence="graphMinConfidence = $event; loadTableGraph(selectedTableId)"
                  @select-table="selectTable"
                  @inspect-link="openLinkUsagesModal"
                />
              </div>

              <!-- SUB-TAB: Columns -->
              <div v-else-if="detailTab === 'columns'" class="space-y-3">
                <input
                  v-model="colSearch"
                  type="text"
                  placeholder="Filter columns by name or type..."
                  class="w-full sm:w-72 rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-1.5 text-xs focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#0B1411]"
                />
                <div class="overflow-x-auto">
                  <table class="w-full text-left text-xs">
                    <thead class="border-b border-[#E2EDE7] text-[11px] text-[#4B6359] dark:border-[#1E332B] dark:text-[#98B3A7]">
                      <tr>
                        <th class="py-2 pr-2">#</th>
                        <th class="py-2 pr-3">Column</th>
                        <th class="py-2 pr-3">Type (XML / SQL)</th>
                        <th class="py-2 pr-3">Keys</th>
                        <th class="py-2">Connected Tables</th>
                      </tr>
                    </thead>
                    <tbody class="divide-y divide-[#EEF4F1] dark:divide-[#1E332B]">
                      <tr v-for="col in filteredColumns" :key="col.id" class="align-top">
                        <td class="py-2 pr-2 font-mono text-[11px] text-[#4B6359] dark:text-[#98B3A7]">{{ col.ordinal }}</td>
                        <td class="py-2 pr-3">
                          <div class="font-mono font-semibold text-[#10221B] dark:text-[#EDF5F0]">{{ col.name }}</div>
                          <div v-if="col.db_column_name && col.db_column_name !== col.name" class="text-[10px] text-[#4B6359] dark:text-[#98B3A7]">
                            DB: {{ col.db_column_name }}
                          </div>
                        </td>
                        <td class="py-2 pr-3 font-mono text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
                          <div>{{ col.data_type || '-' }}<span v-if="col.size_len">({{ col.size_len }})</span></div>
                          <div v-if="col.sql_data_type" class="text-blue-700 dark:text-blue-300">{{ col.sql_data_type }}</div>
                        </td>
                        <td class="py-2 pr-3">
                          <div class="flex flex-wrap gap-1">
                            <span v-if="col.is_pk_sql || col.is_pk_xml" class="rounded bg-[#ECF7F1] px-1.5 py-0.5 text-[10px] font-bold text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]">PK</span>
                            <span v-if="col.is_fk_sql" class="rounded bg-blue-100 px-1.5 py-0.5 text-[10px] font-bold text-blue-800 dark:bg-blue-950/60 dark:text-blue-300">FK</span>
                            <span v-if="col.nullable" class="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] text-slate-600 dark:bg-slate-800 dark:text-slate-300">NULL</span>
                          </div>
                        </td>
                        <td class="py-2">
                          <div v-if="!col.outgoing_links.length && !col.incoming_links.length" class="text-[11px] text-[#94A3B8]">-</div>
                          <div v-else class="flex flex-wrap gap-1">
                            <button
                              v-for="lnk in col.outgoing_links.slice(0, 4)"
                              :key="`out-${lnk.link_id}`"
                              type="button"
                              @click="selectTable(lnk.table_id)"
                              class="rounded-full border border-[#C8E9D7] bg-[#ECF7F1] px-2 py-0.5 font-mono text-[10px] text-[#077349] hover:bg-[#D4EFE0] dark:border-[#1E332B] dark:bg-[#173026] dark:text-[#72CA9B]"
                              :title="`${lnk.program_count} programs (${lnk.confidence})`"
                            >
                              &rarr; {{ lnk.table }}.{{ lnk.column }}
                            </button>
                            <button
                              v-for="lnk in col.incoming_links.slice(0, 4)"
                              :key="`in-${lnk.link_id}`"
                              type="button"
                              @click="selectTable(lnk.table_id)"
                              class="rounded-full border border-blue-200 bg-blue-50 px-2 py-0.5 font-mono text-[10px] text-blue-700 hover:bg-blue-100 dark:border-blue-900/60 dark:bg-blue-950/40 dark:text-blue-300"
                              :title="`${lnk.program_count} programs (${lnk.confidence})`"
                            >
                              &larr; {{ lnk.table }}.{{ lnk.column }}
                            </button>
                            <button
                              v-if="col.outgoing_links.length + col.incoming_links.length > 8"
                              type="button"
                              @click="detailTab = 'connections'"
                              class="text-[10px] font-semibold text-[#0A8F5C] underline px-1"
                            >
                              +{{ col.outgoing_links.length + col.incoming_links.length - 8 }} more
                            </button>
                          </div>
                        </td>
                      </tr>
                    </tbody>
                  </table>
                </div>
              </div>

              <!-- SUB-TAB: Connections -->
              <div v-else-if="detailTab === 'connections'" class="space-y-5">
                <div class="flex flex-wrap items-center gap-2 text-xs">
                  <input
                    v-model="connSearch"
                    type="text"
                    placeholder="Filter by column, table, or program..."
                    class="w-full sm:w-72 rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-1.5 focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#0B1411]"
                  />
                  <select v-model="connConf" class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-1.5 dark:border-[#1E332B] dark:bg-[#0B1411]">
                    <option value="all">All Confidence</option>
                    <option value="high">High / FK Only</option>
                    <option value="medium">Medium</option>
                    <option value="low">Low</option>
                  </select>
                </div>

                <div>
                  <h3 class="mb-2 text-xs font-bold uppercase tracking-wide text-[#077349] dark:text-[#72CA9B]">
                    Outgoing Links ({{ filteredOutgoing.length }})
                  </h3>
                  <div v-if="!filteredOutgoing.length" class="text-xs text-[#4B6359] dark:text-[#98B3A7]">No outgoing links match.</div>
                  <div v-else class="overflow-x-auto">
                    <table class="w-full text-left text-xs">
                      <thead class="border-b border-[#E2EDE7] text-[11px] text-[#4B6359] dark:border-[#1E332B] dark:text-[#98B3A7]">
                        <tr>
                          <th class="py-1.5 pr-2">From Column</th>
                          <th class="py-1.5 pr-2">Target Table.Column</th>
                          <th class="py-1.5 pr-2">Origin / Via</th>
                          <th class="py-1.5 pr-2">Confidence</th>
                          <th class="py-1.5">Programs</th>
                        </tr>
                      </thead>
                      <tbody class="divide-y divide-[#EEF4F1] dark:divide-[#1E332B]">
                        <tr v-for="l in filteredOutgoing" :key="l.id">
                          <td class="py-2 pr-2 font-mono font-semibold text-[#10221B] dark:text-[#EDF5F0]">{{ l.from_column }}</td>
                          <td class="py-2 pr-2">
                            <button type="button" @click="selectTable(l.to_table_id)" class="font-mono text-[#0A8F5C] hover:underline font-semibold">
                              {{ l.to_table }}.{{ l.to_column }}
                            </button>
                          </td>
                          <td class="py-2 pr-2 text-[11px]">
                            <span :class="originBadgeClass(l.link_origin)">{{ originShort(l.link_origin) }}</span>
                            <span v-if="l.via_kinds?.length" class="ml-1 text-[#4B6359] dark:text-[#98B3A7]">{{ l.via_kinds.join(', ') }}</span>
                          </td>
                          <td class="py-2 pr-2">
                            <span :class="confBadgeClass(l.confidence)">{{ l.confidence }}</span>
                          </td>
                          <td class="py-2">
                            <button type="button" @click="openLinkUsagesModal(l)" class="text-[#0A8F5C] font-semibold hover:underline">
                              {{ l.program_count }} prog{{ l.program_count === 1 ? '' : 's' }}
                            </button>
                            <div v-if="l.top_programs?.length" class="text-[10px] text-[#4B6359] dark:text-[#98B3A7] truncate max-w-[220px]">
                              {{ l.top_programs.join(', ') }}
                            </div>
                          </td>
                        </tr>
                      </tbody>
                    </table>
                  </div>
                </div>

                <div>
                  <h3 class="mb-2 text-xs font-bold uppercase tracking-wide text-blue-700 dark:text-blue-300">
                    Incoming Links ({{ filteredIncoming.length }})
                  </h3>
                  <div v-if="!filteredIncoming.length" class="text-xs text-[#4B6359] dark:text-[#98B3A7]">No incoming links match.</div>
                  <div v-else class="overflow-x-auto">
                    <table class="w-full text-left text-xs">
                      <thead class="border-b border-[#E2EDE7] text-[11px] text-[#4B6359] dark:border-[#1E332B] dark:text-[#98B3A7]">
                        <tr>
                          <th class="py-1.5 pr-2">Source Table.Column</th>
                          <th class="py-1.5 pr-2">To Column</th>
                          <th class="py-1.5 pr-2">Origin / Via</th>
                          <th class="py-1.5 pr-2">Confidence</th>
                          <th class="py-1.5">Programs</th>
                        </tr>
                      </thead>
                      <tbody class="divide-y divide-[#EEF4F1] dark:divide-[#1E332B]">
                        <tr v-for="l in filteredIncoming" :key="l.id">
                          <td class="py-2 pr-2">
                            <button type="button" @click="selectTable(l.from_table_id)" class="font-mono text-blue-700 dark:text-blue-300 hover:underline font-semibold">
                              {{ l.from_table }}.{{ l.from_column }}
                            </button>
                          </td>
                          <td class="py-2 pr-2 font-mono font-semibold text-[#10221B] dark:text-[#EDF5F0]">{{ l.to_column }}</td>
                          <td class="py-2 pr-2 text-[11px]">
                            <span :class="originBadgeClass(l.link_origin)">{{ originShort(l.link_origin) }}</span>
                            <span v-if="l.via_kinds?.length" class="ml-1 text-[#4B6359] dark:text-[#98B3A7]">{{ l.via_kinds.join(', ') }}</span>
                          </td>
                          <td class="py-2 pr-2">
                            <span :class="confBadgeClass(l.confidence)">{{ l.confidence }}</span>
                          </td>
                          <td class="py-2">
                            <button type="button" @click="openLinkUsagesModal(l)" class="text-[#0A8F5C] font-semibold hover:underline">
                              {{ l.program_count }} prog{{ l.program_count === 1 ? '' : 's' }}
                            </button>
                            <div v-if="l.top_programs?.length" class="text-[10px] text-[#4B6359] dark:text-[#98B3A7] truncate max-w-[220px]">
                              {{ l.top_programs.join(', ') }}
                            </div>
                          </td>
                        </tr>
                      </tbody>
                    </table>
                  </div>
                </div>
              </div>

              <!-- SUB-TAB: Indexes & Keys -->
              <div v-else-if="detailTab === 'indexes'" class="space-y-4">
                <div v-if="!tableDetail.indexes.length" class="text-xs text-[#4B6359] dark:text-[#98B3A7]">No indexes recorded for this table.</div>
                <div v-else class="overflow-x-auto">
                  <table class="w-full text-left text-xs">
                    <thead class="border-b border-[#E2EDE7] text-[11px] text-[#4B6359] dark:border-[#1E332B] dark:text-[#98B3A7]">
                      <tr>
                        <th class="py-2 pr-3">Index Name</th>
                        <th class="py-2 pr-3">Source</th>
                        <th class="py-2 pr-3">Flags</th>
                        <th class="py-2 pr-3">Key Columns</th>
                        <th class="py-2">Included / Filter</th>
                      </tr>
                    </thead>
                    <tbody class="divide-y divide-[#EEF4F1] dark:divide-[#1E332B]">
                      <tr v-for="idx in tableDetail.indexes" :key="idx.id" class="align-top">
                        <td class="py-2 pr-3 font-mono font-semibold text-[#10221B] dark:text-[#EDF5F0]">
                          <div>{{ idx.name }}</div>
                          <div v-if="idx.index_type" class="text-[10px] font-sans font-normal text-[#4B6359] dark:text-[#98B3A7]">{{ idx.index_type }}</div>
                        </td>
                        <td class="py-2 pr-3">
                          <span
                            class="rounded px-1.5 py-0.5 text-[10px] font-bold"
                            :class="idx.source === 'both'
                              ? 'bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]'
                              : (idx.source === 'sql_only' ? 'bg-blue-100 text-blue-800 dark:bg-blue-950/60 dark:text-blue-300' : 'bg-amber-100 text-amber-800 dark:bg-amber-950/50 dark:text-amber-300')"
                          >
                            {{ idx.source === 'both' ? 'XML + SQL' : (idx.source === 'sql_only' ? 'SQL Only' : 'XML Only') }}
                          </span>
                        </td>
                        <td class="py-2 pr-3">
                          <div class="flex flex-wrap gap-1">
                            <span v-if="idx.is_primary" class="rounded bg-[#0A8F5C] px-1.5 py-0.5 text-[10px] font-bold text-white">PK</span>
                            <span v-if="idx.is_unique && !idx.is_primary" class="rounded bg-purple-100 px-1.5 py-0.5 text-[10px] font-bold text-purple-800 dark:bg-purple-950/50 dark:text-purple-300">UNIQUE</span>
                            <span v-if="idx.is_clustered" class="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold text-slate-700 dark:bg-slate-800 dark:text-slate-300">CLUSTERED</span>
                            <span v-if="idx.is_position_index" class="rounded bg-emerald-50 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-700 dark:bg-emerald-950/40 dark:text-emerald-300">POS</span>
                          </div>
                        </td>
                        <td class="py-2 pr-3 font-mono text-[11px] text-[#10221B] dark:text-[#EDF5F0]">
                          {{ (idx.columns || []).map(c => `${c.name}${c.order === 'DESC' ? ' DESC' : ''}`).join(', ') || '-' }}
                        </td>
                        <td class="py-2 text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
                          <div v-if="idx.included_columns?.length">INCLUDE ({{ idx.included_columns.join(', ') }})</div>
                          <div v-if="idx.filter_definition" class="font-mono text-[10px]">WHERE {{ idx.filter_definition }}</div>
                          <span v-if="!idx.included_columns?.length && !idx.filter_definition">-</span>
                        </td>
                      </tr>
                    </tbody>
                  </table>
                </div>
              </div>

              <!-- SUB-TAB: Where Used -->
              <div v-else-if="detailTab === 'usage'" class="space-y-3">
                <div class="flex flex-wrap items-center gap-2 text-xs">
                  <input
                    v-model="usageFilters.q"
                    @input="debouncedReloadDetail"
                    type="text"
                    placeholder="Filter program, file, folder, or subtask..."
                    class="w-full sm:w-72 rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-1.5 focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#0B1411]"
                  />
                  <select v-model="usageFilters.kind" @change="loadTableDetail(selectedTableId)" class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-1.5 dark:border-[#1E332B] dark:bg-[#0B1411]">
                    <option value="all">All Usage Types</option>
                    <option value="main">Main Source</option>
                    <option value="link_query">Link Query</option>
                    <option value="link_inner">Link Inner Join</option>
                    <option value="link_outer">Link Outer Join</option>
                    <option value="link_write">Link Write</option>
                    <option value="link_create">Link Create</option>
                    <option value="direct_sql">Direct SQL</option>
                    <option value="declare">Declared Only</option>
                  </select>
                  <span class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
                    Showing {{ tableDetail.usages.length }} of {{ tableDetail.usages_total }}
                  </span>
                </div>
                <div v-if="!tableDetail.usages.length" class="text-xs text-[#4B6359] dark:text-[#98B3A7]">No program usages match.</div>
                <div v-else class="overflow-x-auto max-h-[520px] overflow-y-auto">
                  <table class="w-full text-left text-xs">
                    <thead class="sticky top-0 bg-white dark:bg-[#121F1A] border-b border-[#E2EDE7] text-[11px] text-[#4B6359] dark:border-[#1E332B] dark:text-[#98B3A7]">
                      <tr>
                        <th class="py-2 pr-3">Program</th>
                        <th class="py-2 pr-3">Subtask Path</th>
                        <th class="py-2 pr-3">Usage</th>
                        <th class="py-2">Access</th>
                      </tr>
                    </thead>
                    <tbody class="divide-y divide-[#EEF4F1] dark:divide-[#1E332B]">
                      <tr v-for="(u, i) in tableDetail.usages" :key="i">
                        <td class="py-2 pr-3">
                          <button type="button" @click="openProgram(u.program_id)" class="font-semibold text-[#0A8F5C] hover:underline text-left">
                            {{ u.program_name }}
                          </button>
                          <div class="font-mono text-[10px] text-[#4B6359] dark:text-[#98B3A7]">
                            {{ u.program_file }}<span v-if="u.program_folder"> &bull; {{ u.program_folder }}</span>
                          </div>
                        </td>
                        <td class="py-2 pr-3 text-[11px] text-[#4B6359] dark:text-[#98B3A7]">{{ u.task_path }}</td>
                        <td class="py-2 pr-3 text-[11px]">{{ usageKindLabel(u.usage_kind) }}</td>
                        <td class="py-2">
                          <span
                            class="rounded px-1.5 py-0.5 text-[10px] font-bold"
                            :class="u.access_mode === 'W'
                              ? 'bg-amber-100 text-amber-800 dark:bg-amber-950/50 dark:text-amber-300'
                              : 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300'"
                          >
                            {{ u.access_mode === 'W' ? 'WRITE' : 'READ' }}
                          </span>
                        </td>
                      </tr>
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          </div>
          </div>
        </div>
      </div>

      <!-- TAB 2: All Links Explorer -->
      <div v-show="mainTab === 'links'" class="space-y-3">
        <div class="flex flex-wrap items-center gap-2 rounded-2xl border border-[#E2EDE7] bg-white p-4 text-xs dark:border-[#1E332B] dark:bg-[#121F1A]">
          <input
            v-model="linkFilters.q"
            @input="debouncedLoadLinks"
            type="text"
            placeholder="Search table, column, or FK name..."
            class="w-full sm:w-64 rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-1.5 dark:border-[#1E332B] dark:bg-[#0B1411]"
          />
          <input
            v-model="linkFilters.program"
            @input="debouncedLoadLinks"
            type="text"
            placeholder="Filter by program name / Prg_ID..."
            class="w-full sm:w-56 rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-1.5 dark:border-[#1E332B] dark:bg-[#0B1411]"
          />
          <select v-model="linkFilters.via" @change="linkPage = 1; loadLinks()" class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-1.5 dark:border-[#1E332B] dark:bg-[#0B1411]">
            <option value="all">All Link Sources</option>
            <option value="locate">Locate</option>
            <option value="range">Range</option>
            <option value="link_write_init">Link Write Init</option>
            <option value="sql_fk">SQL FK</option>
          </select>
          <select v-model="linkFilters.origin" @change="linkPage = 1; loadLinks()" class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-1.5 dark:border-[#1E332B] dark:bg-[#0B1411]">
            <option value="all">All Origins</option>
            <option value="both">uniPaaS + SQL FK</option>
            <option value="sql_fk">SQL FK Only</option>
            <option value="unipaas">uniPaaS Only</option>
          </select>
          <select v-model="linkFilters.confidence" @change="linkPage = 1; loadLinks()" class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-1.5 dark:border-[#1E332B] dark:bg-[#0B1411]">
            <option value="all">All Confidence</option>
            <option value="high">High</option>
            <option value="medium">Medium</option>
            <option value="low">Low</option>
          </select>
          <span class="ml-auto text-[11px] text-[#4B6359] dark:text-[#98B3A7]">{{ linksTotal.toLocaleString() }} links</span>
        </div>

        <div class="rounded-2xl border border-[#E2EDE7] bg-white overflow-x-auto dark:border-[#1E332B] dark:bg-[#121F1A]">
          <table class="w-full text-left text-xs">
            <thead class="border-b border-[#E2EDE7] text-[11px] text-[#4B6359] dark:border-[#1E332B] dark:text-[#98B3A7]">
              <tr>
                <th class="px-4 py-2.5">From Table.Column</th>
                <th class="px-3 py-2.5">To Table.Column</th>
                <th class="px-3 py-2.5">Origin / Via</th>
                <th class="px-3 py-2.5">Confidence</th>
                <th class="px-4 py-2.5">Programs</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-[#EEF4F1] dark:divide-[#1E332B]">
              <tr v-if="loadingLinks"><td colspan="5" class="p-6 text-center text-[#4B6359]">Loading links...</td></tr>
              <tr v-else-if="!linksList.length"><td colspan="5" class="p-6 text-center text-[#4B6359]">No links match your filters.</td></tr>
              <tr v-for="l in linksList" :key="l.id">
                <td class="px-4 py-2 font-mono">
                  <button type="button" @click="jumpToTable(l.from_table_id)" class="text-[#0A8F5C] font-semibold hover:underline">{{ l.from_table }}</button>.{{ l.from_column }}
                </td>
                <td class="px-3 py-2 font-mono">
                  <button type="button" @click="jumpToTable(l.to_table_id)" class="text-[#0A8F5C] font-semibold hover:underline">{{ l.to_table }}</button>.{{ l.to_column }}
                </td>
                <td class="px-3 py-2 text-[11px]">
                  <span :class="originBadgeClass(l.link_origin)">{{ originShort(l.link_origin) }}</span>
                  <span v-if="l.via_kinds?.length" class="ml-1 text-[#4B6359] dark:text-[#98B3A7]">{{ l.via_kinds.join(', ') }}</span>
                </td>
                <td class="px-3 py-2"><span :class="confBadgeClass(l.confidence)">{{ l.confidence }}</span></td>
                <td class="px-4 py-2">
                  <button type="button" @click="openLinkUsagesModal(l)" class="text-[#0A8F5C] font-semibold hover:underline">
                    {{ l.program_count }} prog{{ l.program_count === 1 ? '' : 's' }}
                  </button>
                  <div v-if="l.top_programs?.length" class="text-[10px] text-[#4B6359] dark:text-[#98B3A7] truncate max-w-[260px]">
                    {{ l.top_programs.join(', ') }}
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
          <div class="flex items-center justify-between border-t border-[#E2EDE7] px-4 py-2.5 text-[11px] dark:border-[#1E332B]">
            <button type="button" :disabled="linkPage <= 1" @click="linkPage -= 1; loadLinks()" class="myflo-btn-secondary !py-1 !px-2.5 !text-[11px] disabled:opacity-40">Prev</button>
            <span>Page {{ linkPage }} / {{ Math.max(1, Math.ceil(linksTotal / 50)) }}</span>
            <button type="button" :disabled="linkPage * 50 >= linksTotal" @click="linkPage += 1; loadLinks()" class="myflo-btn-secondary !py-1 !px-2.5 !text-[11px] disabled:opacity-40">Next</button>
          </div>
        </div>
      </div>

      <!-- TAB 3: Programs Explorer -->
      <div v-show="mainTab === 'programs'" class="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <div class="lg:col-span-4 space-y-3">
          <div class="rounded-2xl border border-[#E2EDE7] bg-white p-3.5 dark:border-[#1E332B] dark:bg-[#121F1A]">
            <input
              v-model="programSearch"
              @input="debouncedLoadPrograms"
              type="text"
              placeholder="Search program name, Prg_ID, or folder..."
              class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 text-xs dark:border-[#1E332B] dark:bg-[#0B1411]"
            />
          </div>
          <div class="rounded-2xl border border-[#E2EDE7] bg-white overflow-hidden dark:border-[#1E332B] dark:bg-[#121F1A]">
            <div class="divide-y divide-[#EEF4F1] max-h-[560px] overflow-y-auto dark:divide-[#1E332B]">
              <button
                v-for="p in programsList"
                :key="p.program_id"
                type="button"
                @click="loadProgramDetail(p.program_id)"
                class="w-full px-3.5 py-2.5 text-left transition hover:bg-[#F6FAF8] dark:hover:bg-[#172821]"
                :class="selectedProgramId === p.program_id ? 'bg-[#ECF7F1] border-l-4 border-l-[#0A8F5C] dark:bg-[#173026]' : ''"
              >
                <div class="truncate text-xs font-bold text-[#10221B] dark:text-[#EDF5F0]">{{ p.name }}</div>
                <div class="text-[10px] text-[#4B6359] dark:text-[#98B3A7]">
                  {{ p.filename }} &bull; {{ p.table_count }} tables &bull; {{ p.link_count }} links
                  <span v-if="p.folder_name"> &bull; {{ p.folder_name }}</span>
                </div>
              </button>
            </div>
            <div class="flex items-center justify-between border-t border-[#E2EDE7] px-3 py-2 text-[11px] dark:border-[#1E332B]">
              <button type="button" :disabled="programPage <= 1" @click="programPage -= 1; loadPrograms()" class="myflo-btn-secondary !py-1 !px-2.5 !text-[11px] disabled:opacity-40">Prev</button>
              <span>{{ programsTotal.toLocaleString() }} progs</span>
              <button type="button" :disabled="programPage * 40 >= programsTotal" @click="programPage += 1; loadPrograms()" class="myflo-btn-secondary !py-1 !px-2.5 !text-[11px] disabled:opacity-40">Next</button>
            </div>
          </div>
        </div>

        <div class="lg:col-span-8">
          <div v-if="!programDetail" class="rounded-2xl border border-[#E2EDE7] bg-white p-10 text-center text-xs text-[#4B6359] dark:border-[#1E332B] dark:bg-[#121F1A]">
            Select a program on the left to inspect every table and Range/Locate connection it uses.
          </div>
          <div v-else class="rounded-2xl border border-[#E2EDE7] bg-white p-4 space-y-5 dark:border-[#1E332B] dark:bg-[#121F1A]">
            <div>
              <h2 class="text-lg font-extrabold text-[#10221B] dark:text-[#EDF5F0]">{{ programDetail.program.name }}</h2>
              <p class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
                <code class="font-mono">{{ programDetail.program.filename }}</code>
                <span v-if="programDetail.program.folder_name"> &bull; Folder: {{ programDetail.program.folder_name }}</span>
                <span v-if="programDetail.program.public_name"> &bull; Public: {{ programDetail.program.public_name }}</span>
                <span v-if="programDetail.program.last_modified"> &bull; Modified: {{ programDetail.program.last_modified }}</span>
              </p>
            </div>

            <div>
              <h3 class="mb-2 text-xs font-bold uppercase tracking-wide text-[#077349] dark:text-[#72CA9B]">
                Column Links Used ({{ programDetail.links.length }})
              </h3>
              <div v-if="!programDetail.links.length" class="text-xs text-[#4B6359]">No inferred column links in this program.</div>
              <div v-else class="overflow-x-auto max-h-[300px] overflow-y-auto">
                <table class="w-full text-left text-xs">
                  <thead class="border-b border-[#E2EDE7] text-[11px] text-[#4B6359] dark:border-[#1E332B]">
                    <tr>
                      <th class="py-1.5 pr-2">From &rarr; To</th>
                      <th class="py-1.5 pr-2">Subtask</th>
                      <th class="py-1.5 pr-2">Via / Mode</th>
                      <th class="py-1.5">Expression</th>
                    </tr>
                  </thead>
                  <tbody class="divide-y divide-[#EEF4F1] dark:divide-[#1E332B]">
                    <tr v-for="(l, idx) in programDetail.links" :key="idx">
                      <td class="py-2 pr-2 font-mono text-[11px]">
                        <button type="button" @click="jumpToTable(l.from_table_id)" class="text-[#0A8F5C] hover:underline">{{ l.from_table }}</button>.{{ l.from_column }}
                        &rarr;
                        <button type="button" @click="jumpToTable(l.to_table_id)" class="text-[#0A8F5C] hover:underline">{{ l.to_table }}</button>.{{ l.to_column }}
                      </td>
                      <td class="py-2 pr-2 text-[11px] text-[#4B6359] dark:text-[#98B3A7]">{{ l.task_path }}</td>
                      <td class="py-2 pr-2 text-[11px]">{{ l.via }} / {{ l.link_mode }} ({{ l.match_kind }})</td>
                      <td class="py-2 font-mono text-[10px] text-[#4B6359] dark:text-[#98B3A7] max-w-[200px] truncate">{{ l.expression_snippet }}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>

            <div>
              <h3 class="mb-2 text-xs font-bold uppercase tracking-wide text-blue-700 dark:text-blue-300">
                Tables Touched ({{ programDetail.tables.length }})
              </h3>
              <div class="overflow-x-auto max-h-[300px] overflow-y-auto">
                <table class="w-full text-left text-xs">
                  <thead class="border-b border-[#E2EDE7] text-[11px] text-[#4B6359] dark:border-[#1E332B]">
                    <tr>
                      <th class="py-1.5 pr-2">Table</th>
                      <th class="py-1.5 pr-2">Subtask</th>
                      <th class="py-1.5 pr-2">Usage</th>
                      <th class="py-1.5">Access</th>
                    </tr>
                  </thead>
                  <tbody class="divide-y divide-[#EEF4F1] dark:divide-[#1E332B]">
                    <tr v-for="(t, idx) in programDetail.tables" :key="idx">
                      <td class="py-2 pr-2">
                        <button type="button" @click="jumpToTable(t.table_id)" class="font-semibold text-[#0A8F5C] hover:underline">{{ t.table_name }}</button>
                      </td>
                      <td class="py-2 pr-2 text-[11px] text-[#4B6359] dark:text-[#98B3A7]">{{ t.task_path }}</td>
                      <td class="py-2 pr-2 text-[11px]">{{ usageKindLabel(t.usage_kind) }}</td>
                      <td class="py-2 text-[10px] font-bold">{{ t.access_mode === 'W' ? 'WRITE' : 'READ' }}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        </div>
      </div>
    </template>

    <!-- Link Usages Modal -->
    <div v-if="usagesModalLink" class="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4" @click.self="usagesModalLink = null">
      <div class="w-full max-w-4xl max-h-[85vh] flex flex-col rounded-2xl bg-white shadow-2xl dark:bg-[#121F1A] border border-[#E2EDE7] dark:border-[#1E332B]">
        <div class="flex items-start justify-between border-b border-[#E2EDE7] p-4 dark:border-[#1E332B]">
          <div>
            <h3 class="font-mono text-sm font-bold text-[#10221B] dark:text-[#EDF5F0]">
              {{ usagesModalLink.from_table }}.{{ usagesModalLink.from_column }}
              &rarr;
              {{ usagesModalLink.to_table }}.{{ usagesModalLink.to_column }}
            </h3>
            <p class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
              Programs and subtasks connecting these columns ({{ linkUsages.length }} entries)
            </p>
          </div>
          <button type="button" @click="usagesModalLink = null" class="rounded-lg p-1 text-[#4B6359] hover:bg-[#ECF7F1]">
            <X class="h-4 w-4" />
          </button>
        </div>
        <div class="overflow-y-auto p-4 text-xs">
          <div v-if="loadingLinkUsages" class="py-8 text-center text-[#4B6359]">Loading usages...</div>
          <div v-else-if="!linkUsages.length" class="py-8 text-center text-[#4B6359]">
            <span v-if="usagesModalLink.link_origin === 'sql_fk'">Defined as an enforced SQL Server Foreign Key ({{ usagesModalLink.fk_name }}). No uniPaaS Range/Locate usages recorded.</span>
            <span v-else>No program usages recorded.</span>
          </div>
          <table v-else class="w-full text-left">
            <thead class="border-b border-[#E2EDE7] text-[11px] text-[#4B6359] dark:border-[#1E332B]">
              <tr>
                <th class="py-2 pr-3">Program</th>
                <th class="py-2 pr-3">Subtask Path</th>
                <th class="py-2 pr-3">Via / Mode</th>
                <th class="py-2">Expression</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-[#EEF4F1] dark:divide-[#1E332B]">
              <tr v-for="(u, i) in linkUsages" :key="i">
                <td class="py-2 pr-3">
                  <button type="button" @click="usagesModalLink = null; openProgram(u.program_id)" class="font-semibold text-[#0A8F5C] hover:underline text-left">
                    {{ u.program_name }}
                  </button>
                  <div class="font-mono text-[10px] text-[#4B6359] dark:text-[#98B3A7]">{{ u.program_file }}</div>
                </td>
                <td class="py-2 pr-3 text-[11px] text-[#4B6359] dark:text-[#98B3A7]">{{ u.task_path }}</td>
                <td class="py-2 pr-3 text-[11px]">
                  {{ u.via }} / {{ u.link_mode }} ({{ u.match_kind }})
                  <span v-if="u.resolution !== 'direct'" class="ml-1 rounded bg-slate-100 px-1 py-0.5 text-[9px] dark:bg-slate-800">{{ u.resolution }}</span>
                </td>
                <td class="py-2 font-mono text-[10px] text-[#4B6359] dark:text-[#98B3A7] break-all">{{ u.expression_snippet }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>

    <!-- Scan / Sync Modal -->
    <div v-if="modalMode" class="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4" @click.self="!scanning && (modalMode = null)">
      <div class="w-full max-w-lg rounded-2xl bg-white p-5 shadow-2xl space-y-4 border border-[#E2EDE7] dark:bg-[#121F1A] dark:border-[#1E332B]">
        <div class="flex items-center justify-between">
          <h3 class="text-base font-extrabold text-[#10221B] dark:text-[#EDF5F0]">
            {{ modalMode === 'scan' ? 'Scan uniPaaS XML + SQL Server' : 'Sync SQL Server Metadata' }}
          </h3>
          <button type="button" :disabled="scanning" @click="modalMode = null" class="rounded-lg p-1 text-[#4B6359] hover:bg-[#ECF7F1]">
            <X class="h-4 w-4" />
          </button>
        </div>

        <form @submit.prevent="submitScanOrSync" class="space-y-3 text-xs">
          <template v-if="modalMode === 'scan'">
            <div>
              <label class="block font-semibold mb-1">uniPaaS Source Folder</label>
              <input
                v-model="scanForm.source_dir"
                required
                type="text"
                placeholder="C:\Data\MV101Apps\MyFlo\source"
                class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 font-mono dark:border-[#1E332B] dark:bg-[#0B1411]"
              />
            </div>
            <div class="space-y-1.5 pt-1">
              <label class="flex items-center gap-2 cursor-pointer">
                <input v-model="scanForm.skip_unused" type="checkbox" class="rounded accent-[#0A8F5C]" />
                <span>Skip NU / BU / Backup programs and subtasks (recommended)</span>
              </label>
              <label class="flex items-center gap-2 cursor-pointer">
                <input v-model="scanForm.include_orphans" type="checkbox" class="rounded accent-[#0A8F5C]" />
                <span>Include orphan <code>Prg_*.xml</code> files not listed in Progs.xml</span>
              </label>
              <label class="flex items-center gap-2 cursor-pointer">
                <input v-model="scanForm.sync_sql" type="checkbox" class="rounded accent-[#0A8F5C]" />
                <span>Also sync SQL Server indexes, primary keys &amp; foreign keys</span>
              </label>
            </div>
          </template>

          <div v-if="modalMode === 'sql' || scanForm.sync_sql" class="space-y-2.5 rounded-xl border border-[#DCEAE2] bg-[#F8FCFA] p-3 dark:border-[#1E332B] dark:bg-[#0D1714]">
            <div class="grid grid-cols-2 gap-2.5">
              <div>
                <label class="block font-semibold mb-1">SQL Server</label>
                <input v-model="scanForm.sql_server" type="text" required class="w-full rounded-lg border border-[#DCEAE2] bg-white px-2.5 py-1.5 font-mono dark:border-[#1E332B] dark:bg-[#0B1411]" />
              </div>
              <div>
                <label class="block font-semibold mb-1">Database</label>
                <input v-model="scanForm.sql_database" type="text" required class="w-full rounded-lg border border-[#DCEAE2] bg-white px-2.5 py-1.5 font-mono dark:border-[#1E332B] dark:bg-[#0B1411]" />
              </div>
            </div>
            <div>
              <label class="block font-semibold mb-1">Authentication</label>
              <select v-model="scanForm.sql_auth_mode" class="w-full rounded-lg border border-[#DCEAE2] bg-white px-2.5 py-1.5 dark:border-[#1E332B] dark:bg-[#0B1411]">
                <option value="windows">Windows Integrated Auth (-E)</option>
                <option value="sql">SQL Server Login (password not saved)</option>
              </select>
            </div>
            <div v-if="scanForm.sql_auth_mode === 'sql'" class="grid grid-cols-2 gap-2.5">
              <div>
                <label class="block font-semibold mb-1">Username</label>
                <input v-model="scanForm.sql_user" type="text" autocomplete="off" class="w-full rounded-lg border border-[#DCEAE2] bg-white px-2.5 py-1.5 dark:border-[#1E332B] dark:bg-[#0B1411]" />
              </div>
              <div>
                <label class="block font-semibold mb-1">Password</label>
                <input v-model="scanForm.sql_password" type="password" autocomplete="new-password" class="w-full rounded-lg border border-[#DCEAE2] bg-white px-2.5 py-1.5 dark:border-[#1E332B] dark:bg-[#0B1411]" />
              </div>
            </div>
          </div>

          <div class="flex justify-end gap-2 pt-2">
            <button type="button" :disabled="scanning" @click="modalMode = null" class="myflo-btn-secondary !text-xs">Cancel</button>
            <button type="submit" :disabled="scanning" class="myflo-btn-primary !text-xs disabled:opacity-60">
              <RefreshCw v-if="scanning" class="h-3.5 w-3.5 animate-spin" />
              {{ scanning ? 'Scanning...' : (modalMode === 'scan' ? 'Run Scan' : 'Sync SQL Metadata') }}
            </button>
          </div>
        </form>
      </div>
    </div>
  </div>
</template>

<script setup>
// Gene - Dec 19, 2026: State and API wiring for the Studio Database Map view
import { computed, onMounted, reactive, ref } from 'vue'
import {
  ArrowLeft,
  Database,
  Download,
  FileCode2,
  LayoutGrid,
  Link2,
  List,
  Network,
  RefreshCw,
  ScanSearch,
  Table2,
  Upload,
  X
} from 'lucide-vue-next'
import SchemaGraphCanvas from '@/components/studio/SchemaGraphCanvas.vue'
import { apiRequest } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'

const auth = useAuthStore()
const ui = useUiStore()

const canScan = computed(() => auth.hasPermission('schema_map.scan'))

const loadingSummary = ref(true)
const scan = ref(null)
const facets = reactive({ data_sources: [], folders: [] })
const capabilities = reactive({ local_scan_enabled: false, rust_scanner_available: false, sqlcmd_available: false })

const mainTab = ref('tables')
const detailTab = ref('map')
// Gene - Dec 19, 2026: Table view mode (split list, card grid, full map), slide-over drawer, and navigation trail
const tableViewMode = ref('split')
const drawerOpen = ref(false)
const navHistory = ref([])

// Tables master-detail
const tableFilters = reactive({
  q: '',
  data_source: '',
  folder: '',
  has_links: 'all',
  pk_status: 'all',
  sync_status: 'all',
  sort: 'connections'
})
const tables = ref([])
const tablesTotal = ref(0)
const tablePage = ref(1)
const loadingTables = ref(false)
const selectedTableId = ref(null)
const tableDetail = ref(null)
const loadingDetail = ref(false)
const tableGraph = ref(null)
const loadingGraph = ref(false)
const graphMinConfidence = ref('medium')

// Sub-tab filters
const colSearch = ref('')
const connSearch = ref('')
const connConf = ref('all')
const usageFilters = reactive({ q: '', kind: 'all' })

// All Links tab
const linkFilters = reactive({ q: '', program: '', via: 'all', origin: 'all', confidence: 'all' })
const linksList = ref([])
const linksTotal = ref(0)
const linkPage = ref(1)
const loadingLinks = ref(false)

// Programs tab
const programSearch = ref('')
const programsList = ref([])
const programsTotal = ref(0)
const programPage = ref(1)
const selectedProgramId = ref(null)
const programDetail = ref(null)

// Modals
const usagesModalLink = ref(null)
const linkUsages = ref([])
const loadingLinkUsages = ref(false)
const modalMode = ref(null)
const scanning = ref(false)
const scanForm = reactive({
  source_dir: 'C:\\Data\\MV101Apps\\MyFlo\\source',
  skip_unused: true,
  include_orphans: false,
  sync_sql: true,
  sql_server: 'localhost',
  sql_database: 'myFLODemo',
  sql_auth_mode: 'windows',
  sql_user: '',
  sql_password: ''
})

const kpiCards = computed(() => {
  if (!scan.value) return []
  return [
    { label: 'Tables', value: Number(scan.value.tables_count || 0).toLocaleString(), sub: `${scan.value.pk_tables_count || 0} with PK` },
    { label: 'Columns', value: Number(scan.value.columns_count || 0).toLocaleString(), sub: 'XML + SQL merged' },
    { label: 'Column Links', value: Number(scan.value.links_count || 0).toLocaleString(), sub: `${scan.value.sql_fk_count || 0} SQL FKs` },
    { label: 'Indexes', value: Number(scan.value.indexes_count || 0).toLocaleString(), sub: `${scan.value.sql_indexes_count || 0} in SQL Server` },
    { label: 'Link Usages', value: Number(scan.value.link_usages_count || 0).toLocaleString(), sub: 'Locate / Range refs' },
    { label: 'Programs', value: Number(scan.value.programs_scanned || 0).toLocaleString(), sub: `${scan.value.programs_skipped_unused || 0} unused skipped` }
  ]
})

const filteredColumns = computed(() => {
  const cols = tableDetail.value?.columns || []
  const q = colSearch.value.trim().toLowerCase()
  if (!q) return cols
  return cols.filter(
    (c) =>
      c.name.toLowerCase().includes(q) ||
      (c.db_column_name || '').toLowerCase().includes(q) ||
      (c.data_type || '').toLowerCase().includes(q) ||
      (c.sql_data_type || '').toLowerCase().includes(q)
  )
})

function filterLinkList(list) {
  const q = connSearch.value.trim().toLowerCase()
  return (list || []).filter((l) => {
    if (connConf.value !== 'all' && l.confidence !== connConf.value) return false
    if (!q) return true
    return (
      l.from_column.toLowerCase().includes(q) ||
      l.to_column.toLowerCase().includes(q) ||
      l.from_table.toLowerCase().includes(q) ||
      l.to_table.toLowerCase().includes(q) ||
      (l.top_programs || []).some((p) => p.toLowerCase().includes(q))
    )
  })
}

const filteredOutgoing = computed(() => filterLinkList(tableDetail.value?.outgoing_links))
const filteredIncoming = computed(() => filterLinkList(tableDetail.value?.incoming_links))

function formatDate(iso) {
  if (!iso) return ''
  try {
    return new Date(iso).toLocaleString()
  } catch {
    return iso
  }
}

function originShort(origin) {
  if (origin === 'both') return 'XML+FK'
  if (origin === 'sql_fk') return 'SQL FK'
  return 'uniPaaS'
}

function originBadgeClass(origin) {
  if (origin === 'both' || origin === 'sql_fk') {
    return 'rounded bg-blue-100 px-1.5 py-0.5 text-[10px] font-bold text-blue-800 dark:bg-blue-950/60 dark:text-blue-300'
  }
  return 'rounded bg-[#ECF7F1] px-1.5 py-0.5 text-[10px] font-bold text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]'
}

function confBadgeClass(conf) {
  if (conf === 'high') return 'rounded-full bg-[#ECF7F1] px-2 py-0.5 text-[10px] font-bold text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]'
  if (conf === 'medium') return 'rounded-full bg-blue-50 px-2 py-0.5 text-[10px] font-bold text-blue-700 dark:bg-blue-950/40 dark:text-blue-300'
  return 'rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-bold text-slate-600 dark:bg-slate-800 dark:text-slate-300'
}

function usageKindLabel(kind) {
  return {
    main: 'Main Source',
    link_query: 'Link Query',
    link_inner: 'Link Inner Join',
    link_outer: 'Link Outer Join',
    link_write: 'Link Write',
    link_create: 'Link Create',
    direct_sql: 'Direct SQL',
    declare: 'Declared Only'
  }[kind] || kind
}

function debounce(fn, ms = 250) {
  let timer = null
  return () => {
    clearTimeout(timer)
    timer = setTimeout(fn, ms)
  }
}

const debouncedLoadTables = debounce(() => { tablePage.value = 1; loadTables() })
const debouncedReloadDetail = debounce(() => { if (selectedTableId.value) loadTableDetail(selectedTableId.value) })
const debouncedLoadLinks = debounce(() => { linkPage.value = 1; loadLinks() })
const debouncedLoadPrograms = debounce(() => { programPage.value = 1; loadPrograms() })

async function loadSummary() {
  loadingSummary.value = true
  try {
    const res = await apiRequest('/api/v1/schema-map/summary')
    scan.value = res.scan
    facets.data_sources = res.facets?.data_sources || []
    facets.folders = res.facets?.folders || []
    Object.assign(capabilities, res.capabilities || {})
    if (res.defaults?.source_dir) scanForm.source_dir = res.defaults.source_dir
    if (res.defaults?.sql_server) scanForm.sql_server = res.defaults.sql_server
    if (res.defaults?.sql_database) scanForm.sql_database = res.defaults.sql_database
  } catch (err) {
    ui.notify(err.message || 'Failed to load schema map summary', 'error')
  } finally {
    loadingSummary.value = false
  }
}

function resetTablePageAndLoad() {
  tablePage.value = 1
  loadTables()
}

async function loadTables() {
  if (!scan.value) return
  loadingTables.value = true
  try {
    const qs = new URLSearchParams({
      q: tableFilters.q,
      data_source: tableFilters.data_source,
      folder: tableFilters.folder,
      has_links: tableFilters.has_links,
      pk_status: tableFilters.pk_status,
      sync_status: tableFilters.sync_status,
      sort: tableFilters.sort,
      page: String(tablePage.value),
      page_size: '40'
    })
    const res = await apiRequest(`/api/v1/schema-map/tables?${qs.toString()}`)
    tables.value = res.items || []
    tablesTotal.value = res.total || 0
    if (!selectedTableId.value && tables.value.length > 0) {
      selectTable(tables.value[0].id)
    }
  } catch (err) {
    ui.notify(err.message || 'Failed to load tables', 'error')
  } finally {
    loadingTables.value = false
  }
}

function pushNavHistory(id, name) {
  if (!id || !name) return
  const existingIdx = navHistory.value.findIndex((item) => item.id === id)
  if (existingIdx !== -1) {
    navHistory.value = navHistory.value.slice(0, existingIdx + 1)
    return
  }
  const next = [...navHistory.value, { id, name }]
  navHistory.value = next.length > 8 ? next.slice(next.length - 8) : next
}

function setTableViewMode(mode) {
  tableViewMode.value = mode
  if (mode !== 'grid') {
    drawerOpen.value = false
  }
  if (mode === 'map' && selectedTableId.value) {
    loadTableGraph(selectedTableId.value)
  }
}

function goBackTable() {
  if (navHistory.value.length <= 1) return
  navHistory.value = navHistory.value.slice(0, -1)
  const prev = navHistory.value[navHistory.value.length - 1]
  selectTable(prev.id, { fromTrail: true, openDrawer: tableViewMode.value === 'grid' })
}

async function selectTable(id, opts = {}) {
  if (!id) return
  selectedTableId.value = id
  colSearch.value = ''
  connSearch.value = ''
  if (opts.openDrawer && tableViewMode.value === 'grid') {
    drawerOpen.value = true
  }
  await Promise.all([loadTableDetail(id), loadTableGraph(id)])
  const resolvedName = tableDetail.value?.table?.name
  if (!opts.fromTrail && resolvedName) {
    pushNavHistory(id, resolvedName)
  }
}

async function loadTableDetail(id) {
  loadingDetail.value = true
  try {
    const qs = new URLSearchParams({
      usage_q: usageFilters.q,
      usage_kind: usageFilters.kind
    })
    tableDetail.value = await apiRequest(`/api/v1/schema-map/tables/${id}?${qs.toString()}`)
  } catch (err) {
    ui.notify(err.message || 'Failed to load table details', 'error')
  } finally {
    loadingDetail.value = false
  }
}

async function loadTableGraph(id) {
  loadingGraph.value = true
  try {
    const maxN = tableViewMode.value === 'map' ? 24 : 14
    tableGraph.value = await apiRequest(`/api/v1/schema-map/tables/${id}/graph?min_confidence=${graphMinConfidence.value}&max_neighbors=${maxN}`)
  } catch {
    tableGraph.value = null
  } finally {
    loadingGraph.value = false
  }
}

async function loadLinks() {
  if (!scan.value) return
  loadingLinks.value = true
  try {
    const qs = new URLSearchParams({
      q: linkFilters.q,
      program: linkFilters.program,
      via: linkFilters.via,
      origin: linkFilters.origin,
      confidence: linkFilters.confidence,
      page: String(linkPage.value),
      page_size: '50'
    })
    const res = await apiRequest(`/api/v1/schema-map/links?${qs.toString()}`)
    linksList.value = res.items || []
    linksTotal.value = res.total || 0
  } catch (err) {
    ui.notify(err.message || 'Failed to load links', 'error')
  } finally {
    loadingLinks.value = false
  }
}

async function loadPrograms() {
  if (!scan.value) return
  try {
    const qs = new URLSearchParams({
      q: programSearch.value,
      page: String(programPage.value),
      page_size: '40'
    })
    const res = await apiRequest(`/api/v1/schema-map/programs?${qs.toString()}`)
    programsList.value = res.items || []
    programsTotal.value = res.total || 0
  } catch (err) {
    ui.notify(err.message || 'Failed to load programs', 'error')
  }
}

async function loadProgramDetail(programId) {
  selectedProgramId.value = programId
  try {
    programDetail.value = await apiRequest(`/api/v1/schema-map/programs/${programId}`)
  } catch (err) {
    ui.notify(err.message || 'Failed to load program details', 'error')
  }
}

function switchMainTab(tab) {
  mainTab.value = tab
  if (tab === 'links' && !linksList.value.length) loadLinks()
  if (tab === 'programs' && !programsList.value.length) loadPrograms()
}

function jumpToTable(tableId) {
  mainTab.value = 'tables'
  selectTable(tableId)
}

function openProgram(programId) {
  mainTab.value = 'programs'
  if (!programsList.value.length) loadPrograms()
  loadProgramDetail(programId)
}

async function openLinkUsagesModal(linkObj) {
  usagesModalLink.value = linkObj
  linkUsages.value = []
  loadingLinkUsages.value = true
  try {
    const res = await apiRequest(`/api/v1/schema-map/links/${linkObj.id}/usages`)
    linkUsages.value = res.items || []
  } catch (err) {
    ui.notify(err.message || 'Failed to load link usages', 'error')
  } finally {
    loadingLinkUsages.value = false
  }
}

function openModal(mode) {
  modalMode.value = mode
  scanForm.sql_password = ''
}

async function submitScanOrSync() {
  scanning.value = true
  try {
    if (modalMode.value === 'scan') {
      const res = await apiRequest('/api/v1/schema-map/scan', {
        method: 'POST',
        timeoutMs: 240000,
        body: {
          source_dir: scanForm.source_dir,
          include_unused: !scanForm.skip_unused,
          include_orphans: scanForm.include_orphans,
          sync_sql: scanForm.sync_sql,
          sql_server: scanForm.sql_server,
          sql_database: scanForm.sql_database,
          sql_auth_mode: scanForm.sql_auth_mode,
          sql_user: scanForm.sql_user,
          sql_password: scanForm.sql_password
        }
      })
      if (res.sql_warning) {
        ui.notify(`XML scanned, SQL sync warning: ${res.sql_warning}`, 'error')
      } else {
        ui.notify('Schema scan completed.', 'success')
      }
    } else {
      await apiRequest('/api/v1/schema-map/sync-sql', {
        method: 'POST',
        timeoutMs: 120000,
        body: {
          sql_server: scanForm.sql_server,
          sql_database: scanForm.sql_database,
          sql_auth_mode: scanForm.sql_auth_mode,
          sql_user: scanForm.sql_user,
          sql_password: scanForm.sql_password
        }
      })
      ui.notify('SQL Server metadata synced.', 'success')
    }
    scanForm.sql_password = ''
    modalMode.value = null
    selectedTableId.value = null
    tableDetail.value = null
    linksList.value = []
    programsList.value = []
    await loadSummary()
    await loadTables()
  } catch (err) {
    ui.notify(err.message || 'Scan failed', 'error')
  } finally {
    scanning.value = false
  }
}

function exportSnapshot() {
  window.location.href = '/api/v1/schema-map/export-json'
}

async function handleImportJson(event) {
  const file = event.target.files?.[0]
  event.target.value = ''
  if (!file) return
  const fd = new FormData()
  fd.append('file', file)
  try {
    await apiRequest('/api/v1/schema-map/import-json', {
      method: 'POST',
      body: fd,
      isFormData: true,
      timeoutMs: 120000
    })
    ui.notify('Schema snapshot imported.', 'success')
    selectedTableId.value = null
    tableDetail.value = null
    linksList.value = []
    programsList.value = []
    await loadSummary()
    await loadTables()
  } catch (err) {
    ui.notify(err.message || 'Snapshot import failed', 'error')
  }
}

onMounted(async () => {
  await loadSummary()
  if (scan.value) {
    await loadTables()
  }
})
</script>
