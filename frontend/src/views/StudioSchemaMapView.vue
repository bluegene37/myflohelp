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
          Inspect uniPaaS tables, inferred Range &amp; Locate column links, SQL Server indexes, primary/foreign keys, program calls, and converted T-SQL queries.
        </p>
        <p v-if="scan" class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
          Last scan: <span class="font-semibold">{{ formatDate(scan.created_at) }}</span>
          <span v-if="scan.duration_ms"> &bull; Rust scan {{ (scan.duration_ms / 1000).toFixed(1) }}s</span>
          <span v-if="scan.sql_synced_at"> &bull; SQL synced {{ formatDate(scan.sql_synced_at) }}</span>
          <span v-if="scan.programs_skipped_unused"> &bull; {{ scan.programs_skipped_unused }} unused programs &amp; {{ scan.subtasks_skipped_unused }} subtasks skipped</span>
        </p>
      </div>

      <div class="flex flex-wrap items-center gap-2">
        <!-- Gene - Dec 30, 2026: Open SQL Index & Schema Health Advisor modal -->
        <button
          v-if="scan"
          type="button"
          @click="openAdvisorModal"
          class="myflo-btn-secondary !text-xs"
          title="Analyze missing join/FK indexes, XML-only indexes, missing PKs, and write hotspots"
        >
          <Sparkles class="h-3.5 w-3.5 text-[#0A8F5C]" />
          Index Advisor
        </button>
        <!-- Gene - Dec, 25, 2026: open side-by-side schema scan diff modal -->
        <button
          v-if="scan"
          type="button"
          @click="showDiffModal = true"
          class="myflo-btn-secondary !text-xs"
        >
          <GitCompare class="h-3.5 w-3.5" />
          Compare Scans
        </button>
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
          <button
            v-if="capabilities.local_scan_enabled && defaultFolder"
            type="button"
            :disabled="scanning"
            @click="triggerQuickScan(defaultFolder)"
            class="myflo-btn-primary !text-xs disabled:opacity-60"
            :title="`Rescan saved folder: ${defaultFolder.source_dir}`"
          >
            <RefreshCw v-if="scanning" class="h-3.5 w-3.5 animate-spin" />
            <ScanSearch v-else class="h-3.5 w-3.5" />
            {{ scanning ? 'Scanning...' : `Scan Now` }}
          </button>
          <button
            type="button"
            @click="showUpdatePanel = !showUpdatePanel"
            :class="capabilities.local_scan_enabled && defaultFolder ? 'myflo-btn-secondary !text-xs' : 'myflo-btn-primary !text-xs'"
          >
            <FolderSync class="h-3.5 w-3.5" />
            Folders &amp; Import
          </button>
        </template>
      </div>
    </div>

    <!-- Gene - Dec 21, 2026: Live snapshot upload progress bar, processing spinner, and persistent result banner -->
    <div
      v-if="snapshotUpload.phase !== 'idle'"
      class="rounded-2xl border p-4 text-xs shadow-sm transition"
      :class="snapshotUpload.phase === 'done'
        ? 'border-[#86D1AE] bg-[#ECF7F1] text-[#055C3A] dark:border-[#245A43] dark:bg-[#132920] dark:text-[#A7F3D0]'
        : snapshotUpload.phase === 'error'
          ? 'border-rose-300 bg-rose-50 text-rose-900 dark:border-rose-800 dark:bg-rose-950/40 dark:text-rose-200'
          : 'border-sky-200 bg-sky-50 text-sky-900 dark:border-sky-900/70 dark:bg-sky-950/30 dark:text-sky-100'"
    >
      <div class="flex flex-wrap items-start justify-between gap-3">
        <div class="flex min-w-0 flex-1 items-start gap-2.5">
          <RefreshCw
            v-if="snapshotUpload.phase === 'uploading' || snapshotUpload.phase === 'processing'"
            class="mt-0.5 h-4 w-4 shrink-0 animate-spin text-[#0A8F5C]"
          />
          <CheckCircle2
            v-else-if="snapshotUpload.phase === 'done'"
            class="mt-0.5 h-4 w-4 shrink-0 text-[#0A8F5C]"
          />
          <AlertCircle
            v-else
            class="mt-0.5 h-4 w-4 shrink-0 text-rose-600 dark:text-rose-400"
          />
          <div class="min-w-0 flex-1 space-y-1">
            <div class="flex flex-wrap items-center gap-2 font-bold">
              <template v-if="snapshotUpload.phase === 'uploading'">
                Uploading {{ snapshotUpload.fileName }} ({{ snapshotUpload.percent }}%)
              </template>
              <template v-else-if="snapshotUpload.phase === 'processing'">
                Upload complete (100%) — Processing &amp; saving snapshot into database...
              </template>
              <template v-else-if="snapshotUpload.phase === 'done'">
                Snapshot uploaded and imported: {{ snapshotUpload.result?.fileName }}
              </template>
              <template v-else>
                Snapshot upload failed: {{ snapshotUpload.fileName }}
              </template>
              <span class="rounded-full bg-black/5 px-2 py-0.5 font-mono text-[10px] font-semibold dark:bg-white/10">
                {{ formatElapsed(snapshotUpload.phase === 'done' ? (snapshotUpload.result?.elapsedSec || snapshotUpload.elapsedSec) : snapshotUpload.elapsedSec) }}
              </span>
            </div>

            <div v-if="snapshotUpload.phase === 'uploading'" class="space-y-1.5">
              <div class="text-[11px] opacity-85">
                Sending {{ formatBytes(snapshotUpload.loadedBytes) }} / {{ formatBytes(snapshotUpload.fileSize) }}. Keep this tab open until import finishes.
              </div>
              <div class="h-2 w-full overflow-hidden rounded-full bg-black/10 dark:bg-white/10">
                <div
                  class="h-full rounded-full bg-[#0A8F5C] transition-all duration-200"
                  :style="{ width: `${snapshotUpload.percent}%` }"
                ></div>
              </div>
            </div>

            <div v-else-if="snapshotUpload.phase === 'processing'" class="space-y-1.5">
              <div class="text-[11px] opacity-85">
                Importing tables, links, programs, and converted SQL tasks for {{ formatBytes(snapshotUpload.fileSize) }}. Large snapshots can take 1–2 minutes.
              </div>
              <div class="h-2 w-full overflow-hidden rounded-full bg-black/10 dark:bg-white/10">
                <div class="h-full w-full animate-pulse rounded-full bg-[#0A8F5C]/80"></div>
              </div>
            </div>

            <div v-else-if="snapshotUpload.phase === 'done' && snapshotUpload.result" class="text-[11px]">
              Imported <strong>{{ snapshotUpload.result.tables.toLocaleString() }}</strong> tables,
              <strong>{{ snapshotUpload.result.links.toLocaleString() }}</strong> links,
              <strong>{{ snapshotUpload.result.programs.toLocaleString() }}</strong> programs, and
              <strong>{{ snapshotUpload.result.sqlTasks.toLocaleString() }}</strong> SQL tasks.
            </div>

            <div v-else-if="snapshotUpload.phase === 'error'" class="text-[11px]">
              {{ snapshotUpload.error }}
            </div>
          </div>
        </div>

        <button
          v-if="!snapshotUpload.active"
          type="button"
          @click="dismissSnapshotUploadBanner"
          class="rounded-lg p-1 opacity-70 hover:bg-black/5 hover:opacity-100 dark:hover:bg-white/10"
          title="Dismiss"
        >
          <X class="h-4 w-4" />
        </button>
      </div>
    </div>

    <!-- Gene - Dec 19, 2026: 2-Way Update Panel (Way 1: Saved Folders 1-Click Scan, Way 2: Import / Export JSON) -->
    <div
      v-if="canScan && showUpdatePanel"
      class="rounded-2xl border border-[#C8E9D7] bg-white p-4 shadow-sm dark:border-[#1E332B] dark:bg-[#121F1A]"
    >
      <div class="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-[#E2EDE7] dark:border-[#1E332B]">
        <div>
          <h2 class="text-sm font-extrabold text-[#10221B] dark:text-[#EDF5F0]">Update Database Map</h2>
          <p class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
            Choose either a saved folder scan or a JSON snapshot import.
          </p>
        </div>
        <button type="button" @click="showUpdatePanel = false" class="rounded-lg p-1 text-[#4B6359] hover:bg-[#ECF7F1] dark:text-[#98B3A7]">
          <X class="h-4 w-4" />
        </button>
      </div>

      <div class="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-12">
        <!-- Way 1: Saved Scan Folders -->
        <div class="lg:col-span-7 space-y-3">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <div class="flex items-center gap-2">
              <span class="rounded-full bg-[#ECF7F1] px-2 py-0.5 text-[10px] font-bold text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]">Way 1</span>
              <h3 class="text-xs font-bold text-[#10221B] dark:text-[#EDF5F0]">Scan a Saved Folder</h3>
            </div>
            <div class="flex flex-wrap items-center gap-1.5">
              <button
                v-if="scan && capabilities.local_scan_enabled"
                type="button"
                @click="openModal('sql')"
                class="myflo-btn-secondary !py-1 !px-2.5 !text-[11px]"
              >
                <RefreshCw class="h-3 w-3 text-[#0A8F5C]" />
                Sync SQL Only
              </button>
              <button
                v-if="capabilities.local_scan_enabled"
                type="button"
                @click="openFolderModal()"
                class="myflo-btn-primary !py-1 !px-2.5 !text-[11px]"
              >
                <FolderPlus class="h-3 w-3" />
                Add Folder
              </button>
            </div>
          </div>

          <div
            v-if="!capabilities.local_scan_enabled"
            class="rounded-xl border border-amber-200 bg-amber-50 p-3 text-[11px] text-amber-800 dark:border-amber-900 dark:bg-amber-950/40 dark:text-amber-300"
          >
            Direct server folder scanning is unavailable in this environment. Use Way 2 (Import JSON Snapshot) instead.
          </div>
          <div
            v-else-if="!savedFolders.length"
            class="rounded-xl border border-dashed border-[#DCEAE2] bg-[#F8FCFA] p-4 text-center text-xs text-[#4B6359] dark:border-[#1E332B] dark:bg-[#0D1714] dark:text-[#98B3A7]"
          >
            No saved folders yet. Add your uniPaaS source folder once, then click Scan anytime to refresh tables, programs, and links.
          </div>
          <div v-else class="space-y-2 max-h-60 overflow-y-auto pr-1">
            <div
              v-for="f in savedFolders"
              :key="f.id"
              class="flex flex-wrap items-center justify-between gap-2 rounded-xl border p-3 text-xs transition dark:bg-[#0D1714]"
              :class="f.is_default ? 'border-[#0A8F5C] bg-[#F4FBF7]' : 'border-[#E2EDE7] bg-[#F8FCFA] dark:border-[#1E332B]'"
            >
              <div class="min-w-0 flex-1 space-y-0.5">
                <div class="flex flex-wrap items-center gap-1.5">
                  <span
                    class="h-2 w-2 rounded-full shrink-0"
                    :class="f.has_datasources_xml ? 'bg-[#0A8F5C]' : (f.path_exists ? 'bg-amber-500' : 'bg-rose-500')"
                    :title="f.has_datasources_xml ? 'Ready (DataSources.xml found)' : (f.path_exists ? 'Missing DataSources.xml' : 'Folder not found')"
                  ></span>
                  <span class="font-bold text-[#10221B] dark:text-[#EDF5F0]">{{ f.name }}</span>
                  <span v-if="f.is_default" class="rounded bg-[#0A8F5C] px-1.5 py-0.5 text-[9px] font-bold text-white">Default</span>
                  <span class="text-[10px] font-semibold" :class="f.has_datasources_xml ? 'text-[#077349] dark:text-[#72CA9B]' : 'text-amber-700 dark:text-amber-400'">
                    {{ f.has_datasources_xml ? 'Ready' : (f.path_exists ? 'Missing DataSources.xml' : 'Unavailable') }}
                  </span>
                </div>
                <div class="truncate font-mono text-[10px] text-[#4B6359] dark:text-[#98B3A7]">{{ f.source_dir }}</div>
                <div class="text-[10px] text-[#4B6359] dark:text-[#98B3A7]">
                  <span v-if="f.sync_sql">SQL: {{ f.sql_server }}/{{ f.sql_database }}</span>
                  <span v-else>XML only</span>
                  <span v-if="f.last_scanned_at"> &bull; Last scan {{ formatDate(f.last_scanned_at) }}</span>
                  <span v-if="f.last_tables_count"> ({{ f.last_tables_count }} tables, {{ f.last_programs_count }} progs)</span>
                </div>
              </div>
              <div class="flex items-center gap-1.5 shrink-0">
                <button
                  v-if="capabilities.local_scan_enabled"
                  type="button"
                  :disabled="scanning || !f.has_datasources_xml"
                  @click="triggerQuickScan(f)"
                  class="myflo-btn-primary !py-1 !px-2.5 !text-[11px] disabled:opacity-45"
                >
                  <RefreshCw v-if="scanningFolderId === f.id" class="h-3 w-3 animate-spin" />
                  <ScanSearch v-else class="h-3 w-3" />
                  Scan
                </button>
                <!-- Gene - Dec 22, 2026: Open per-record audit history drawer for this saved scan folder -->
                <!-- Gene - Dec, 22, 2026: Use shared icon buttons with styled tooltips for saved folders -->
                <!--
                <button
                  type="button"
                  @click="historyFolder = f"
                  class="rounded-lg border border-[#DCEAE2] bg-white p-1.5 text-[#4B6359] hover:bg-[#ECF7F1] hover:text-[#077349] dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#98B3A7]"
                  title="View folder history"
                  aria-label="View folder history"
                >
                  <History class="h-3.5 w-3.5" />
                </button>
                <button
                  v-if="capabilities.local_scan_enabled"
                  type="button"
                  @click="openFolderModal(f)"
                  class="rounded-lg border border-[#DCEAE2] bg-white p-1.5 text-[#4B6359] hover:bg-[#ECF7F1] hover:text-[#077349] dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#98B3A7]"
                  title="Edit folder"
                >
                  <Pencil class="h-3.5 w-3.5" />
                </button>
                <button
                  type="button"
                  @click="deleteSavedFolder(f)"
                  class="rounded-lg border border-[#DCEAE2] bg-white p-1.5 text-[#4B6359] hover:bg-rose-50 hover:text-rose-700 dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#98B3A7]"
                  title="Remove folder"
                >
                  <Trash2 class="h-3.5 w-3.5" />
                </button>
                -->
                <ActionIconButton variant="neutral" tooltip="View folder history" @click="historyFolder = f">
                  <History class="h-3.5 w-3.5" :stroke-width="1.85" />
                </ActionIconButton>
                <ActionIconButton
                  v-if="capabilities.local_scan_enabled"
                  variant="primary"
                  tooltip="Edit folder"
                  @click="openFolderModal(f)"
                >
                  <SquarePen class="h-3.5 w-3.5" :stroke-width="1.85" />
                </ActionIconButton>
                <ActionIconButton variant="danger" tooltip="Remove folder" @click="deleteSavedFolder(f)">
                  <Trash2 class="h-3.5 w-3.5" :stroke-width="1.85" />
                </ActionIconButton>
              </div>
            </div>
          </div>
        </div>

        <!-- Way 2: Import or Export JSON Snapshot -->
        <div class="lg:col-span-5 space-y-3">
          <div class="flex items-center gap-2">
            <span class="rounded-full bg-blue-50 px-2 py-0.5 text-[10px] font-bold text-blue-700 dark:bg-blue-950/50 dark:text-blue-300">Way 2</span>
            <h3 class="text-xs font-bold text-[#10221B] dark:text-[#EDF5F0]">Import or Export Snapshot</h3>
          </div>
          <label
            @dragover.prevent="!snapshotUpload.active && (snapshotDragging = true)"
            @dragleave.prevent="snapshotDragging = false"
            @drop.prevent="handleSnapshotDrop"
            class="flex flex-col items-center justify-center rounded-xl border-2 border-dashed p-5 text-center transition"
            :class="snapshotUpload.active
              ? 'cursor-wait border-[#0A8F5C] bg-[#ECF7F1]/70 dark:bg-[#173026]/60'
              : snapshotDragging
                ? 'cursor-pointer border-[#0A8F5C] bg-[#ECF7F1]'
                : 'cursor-pointer border-[#DCEAE2] bg-[#F8FCFA] hover:border-[#0A8F5C] dark:border-[#1E332B] dark:bg-[#0D1714]'"
          >
            <RefreshCw v-if="snapshotUpload.active" class="h-6 w-6 animate-spin text-[#0A8F5C]" />
            <Upload v-else class="h-6 w-6 text-[#0A8F5C]" />
            <template v-if="snapshotUpload.phase === 'uploading'">
              <span class="mt-2 text-xs font-bold text-[#10221B] dark:text-[#EDF5F0]">
                Uploading {{ snapshotUpload.fileName }} ({{ snapshotUpload.percent }}%)
              </span>
              <span class="mt-0.5 text-[10px] text-[#4B6359] dark:text-[#98B3A7]">
                {{ formatBytes(snapshotUpload.loadedBytes) }} / {{ formatBytes(snapshotUpload.fileSize) }} &bull; {{ formatElapsed(snapshotUpload.elapsedSec) }}
              </span>
              <div class="mt-2 h-1.5 w-full max-w-[220px] overflow-hidden rounded-full bg-black/10 dark:bg-white/10">
                <div class="h-full rounded-full bg-[#0A8F5C] transition-all duration-200" :style="{ width: `${snapshotUpload.percent}%` }"></div>
              </div>
            </template>
            <template v-else-if="snapshotUpload.phase === 'processing'">
              <span class="mt-2 text-xs font-bold text-[#10221B] dark:text-[#EDF5F0]">
                Processing &amp; importing snapshot...
              </span>
              <span class="mt-0.5 text-[10px] text-[#4B6359] dark:text-[#98B3A7]">
                Upload complete (100%) &bull; {{ formatElapsed(snapshotUpload.elapsedSec) }} elapsed
              </span>
              <div class="mt-2 h-1.5 w-full max-w-[220px] overflow-hidden rounded-full bg-black/10 dark:bg-white/10">
                <div class="h-full w-full animate-pulse rounded-full bg-[#0A8F5C]/80"></div>
              </div>
            </template>
            <template v-else>
              <span class="mt-2 text-xs font-bold text-[#10221B] dark:text-[#EDF5F0]">Drop or click to import a JSON snapshot</span>
              <span class="mt-0.5 text-[10px] text-[#4B6359] dark:text-[#98B3A7]">Useful on cloud servers or when sharing a scan from another PC</span>
            </template>
            <input type="file" accept=".json,application/json" class="hidden" :disabled="snapshotUpload.active" @change="handleImportJson" />
          </label>
          <div v-if="scan" class="flex justify-end">
            <button type="button" @click="exportSnapshot" class="myflo-btn-secondary !py-1.5 !px-3 !text-[11px]">
              <Download class="h-3.5 w-3.5" />
              Export Current JSON
            </button>
          </div>
        </div>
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
          @click="showUpdatePanel = true; openFolderModal()"
          class="myflo-btn-primary !text-xs"
        >
          <FolderPlus class="h-3.5 w-3.5" />
          Way 1: Add &amp; Scan a Folder
        </button>
        <label v-if="canScan" class="myflo-btn-secondary !text-xs" :class="snapshotUpload.active ? 'cursor-wait opacity-60' : 'cursor-pointer'">
          <RefreshCw v-if="snapshotUpload.active" class="h-3.5 w-3.5 animate-spin" />
          <Upload v-else class="h-3.5 w-3.5" />
          {{ snapshotUpload.active ? (snapshotUpload.phase === 'processing' ? 'Importing...' : `Uploading ${snapshotUpload.percent}%...`) : 'Way 2: Import JSON Snapshot' }}
          <input type="file" accept=".json,application/json" class="hidden" :disabled="snapshotUpload.active" @change="handleImportJson" />
        </label>
      </div>
    </div>

    <template v-else-if="scan">
      <!-- KPI Strip -->
      <!-- Gene - Dec 21, 2026: include SQL Tasks KPI and make cards clickable shortcuts -->
      <div class="grid grid-cols-2 gap-3 sm:grid-cols-4 xl:grid-cols-7">
        <button
          v-for="kpi in kpiCards"
          :key="kpi.label"
          type="button"
          @click="switchMainTab(kpi.targetTab)"
          class="rounded-xl border border-[#E2EDE7] bg-white px-3.5 py-3 text-left transition hover:border-[#0A8F5C] hover:shadow-sm dark:border-[#1E332B] dark:bg-[#121F1A]"
        >
          <div class="text-[11px] font-medium text-[#4B6359] dark:text-[#98B3A7]">{{ kpi.label }}</div>
          <div class="mt-0.5 text-xl font-extrabold" :class="kpi.accentClass || 'text-[#10221B] dark:text-[#EDF5F0]'">{{ kpi.value }}</div>
          <div class="text-[10px] text-[#4B6359] dark:text-[#98B3A7] truncate">{{ kpi.sub }}</div>
        </button>
      </div>

      <!-- Gene - Dec 22, 2026: Prompt rescan when loaded snapshot predates full per-column program tracking -->
      <div
        v-if="scan && !scan.column_usages_count"
        class="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-2.5 text-xs text-amber-900 dark:border-amber-900/60 dark:bg-amber-950/30 dark:text-amber-200"
      >
        <span>
          This scan predates full per-column program tracking, so unlinked columns only preview matches from converted SQL. Rescan XML to index every program that reads, selects, displays on a form, updates, passes, or queries each column.
        </span>
        <button
          v-if="canScan && capabilities.local_scan_enabled && defaultFolder"
          type="button"
          :disabled="scanning"
          @click="triggerQuickScan(defaultFolder)"
          class="shrink-0 rounded-lg bg-amber-600 px-3 py-1 text-[11px] font-bold text-white hover:bg-amber-700 disabled:opacity-60"
        >
          {{ scanning ? 'Scanning...' : 'Scan Now' }}
        </button>
      </div>

      <!-- Main Tabs & View Mode Toggle -->
      <div class="flex flex-wrap items-center justify-between gap-2 border-b border-[#E2EDE7] pb-2 dark:border-[#1E332B]">
        <div class="flex flex-wrap items-center gap-1.5">
          <!-- Gene - Dec 21, 2026: add dedicated SQL Converter top-level workbench tab -->
          <button
            v-for="tab in [
              { id: 'tables', label: 'Tables & Connections', icon: Table2 },
              { id: 'links', label: 'All Links', icon: Link2 },
              { id: 'programs', label: 'Programs', icon: FileCode2 },
              { id: 'sql', label: 'SQL Converter', icon: Code2 }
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

        <!-- Gene - Dec 19, 2026: Switch between Split List, Card Grid, and Full Map views for Tables and Programs -->
        <div v-if="mainTab === 'tables' || mainTab === 'programs'" class="flex items-center gap-1 rounded-xl border border-[#DCEAE2] bg-[#F6FAF8] p-1 text-xs dark:border-[#1E332B] dark:bg-[#0D1714]">
          <button
            v-for="vm in [
              { id: 'split', label: 'Split List', icon: List },
              { id: 'grid', label: 'Card Grid', icon: LayoutGrid },
              { id: 'map', label: 'Full Map', icon: Network }
            ]"
            :key="vm.id"
            type="button"
            @click="mainTab === 'tables' ? setTableViewMode(vm.id) : setProgramViewMode(vm.id)"
            class="inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 font-semibold transition"
            :class="(mainTab === 'tables' ? tableViewMode : programViewMode) === vm.id
              ? 'bg-white text-[#077349] shadow-sm dark:bg-[#173026] dark:text-[#72CA9B]'
              : 'text-[#4B6359] hover:text-[#0A8F5C] dark:text-[#98B3A7]'"
          >
            <component :is="vm.icon" class="h-3.5 w-3.5" />
            {{ vm.label }}
          </button>
        </div>
      </div>

      <!-- Unified Cross-Entity Breadcrumb Navigation Trail (Tables + Programs) -->
      <div
        v-if="(mainTab === 'tables' || mainTab === 'programs') && navHistory.length > 0"
        class="flex flex-wrap items-center gap-1.5 text-[11px]"
      >
        <button
          v-if="navHistory.length > 1"
          type="button"
          @click="goBackHistory"
          class="inline-flex items-center gap-1 rounded-lg border border-[#DCEAE2] bg-white px-2.5 py-1 font-semibold text-[#4B6359] hover:bg-[#ECF7F1] hover:text-[#077349] dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#98B3A7]"
        >
          <ArrowLeft class="h-3 w-3" />
          Back
        </button>
        <span class="text-[#4B6359] dark:text-[#98B3A7] ml-1">Trail:</span>
        <template v-for="(item, idx) in navHistory" :key="`${item.kind}-${item.id}-${idx}`">
          <span v-if="idx > 0" class="text-[#94A3B8]">&rsaquo;</span>
          <button
            type="button"
            @click="visitHistoryItem(item)"
            class="inline-flex items-center gap-1 rounded-full px-2 py-0.5 transition"
            :class="idx === navHistory.length - 1
              ? 'bg-[#0A8F5C] text-white font-semibold'
              : 'bg-[#ECF7F1] text-[#077349] hover:bg-[#D4EFE0] dark:bg-[#173026] dark:text-[#72CA9B]'"
          >
            <span class="rounded bg-black/10 px-1 text-[9px] font-bold">{{ item.kind === 'program' ? 'P' : (item.kind === 'column' ? 'C' : 'T') }}</span>
            <span :class="item.kind !== 'program' ? 'font-mono' : ''">{{ item.name }}</span>
          </button>
        </template>
      </div>

      <!-- TAB 1A: Card Grid Horizontal Filter Bar & Cards -->
      <div v-if="mainTab === 'tables' && tableViewMode === 'grid'" class="space-y-4">
        <div class="rounded-2xl border border-[#E2EDE7] bg-white p-4 space-y-3 text-xs dark:border-[#1E332B] dark:bg-[#121F1A]">
          <div class="flex flex-wrap items-center gap-2.5">
            <div class="relative w-full sm:w-72">
              <input
                ref="tableGridSearchRef"
                v-model="tableFilters.q"
                @input="debouncedLoadTables"
                type="text"
                placeholder="Search table, physical name, or column..."
                class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 pr-7 focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#0B1411]"
              />
              <button
                v-if="tableFilters.q"
                type="button"
                @click="tableFilters.q = ''; resetTablePageAndLoad()"
                aria-label="Clear table search"
                class="absolute right-2 top-1/2 -translate-y-1/2 rounded p-0.5 text-[#5D7A6E] hover:bg-[#E2EDE7] dark:text-[#98B3A7] dark:hover:bg-[#1E332B]"
              >
                <X class="h-3.5 w-3.5" />
              </button>
            </div>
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

            <div v-if="t.matched_columns?.length" class="space-y-1 pt-0.5 border-t border-[#EEF4F1] dark:border-[#1E332B]">
              <div class="text-[10px] font-semibold uppercase tracking-wide text-[#077349] dark:text-[#72CA9B]">Matched Columns</div>
              <div class="flex flex-wrap gap-1">
                <button
                  v-for="mc in t.matched_columns"
                  :key="`${t.id}-mc-${mc.id}`"
                  type="button"
                  @click.stop="selectColumn(t.id, mc.id, { openDrawer: true })"
                  class="inline-flex items-center gap-1 rounded-full border border-[#0A8F5C]/40 bg-[#ECF7F1] px-2 py-0.5 font-mono text-[10px] font-semibold text-[#077349] transition hover:bg-[#D4EFE0] dark:border-[#2A5E47] dark:bg-[#173026] dark:text-[#72CA9B]"
                  :title="`Jump to ${t.name}.${mc.name}`"
                >
                  <span>{{ mc.name }}</span>
                  <span
                    v-if="mc.program_usage_count > 0"
                    class="rounded px-1 text-[9px] font-sans font-bold"
                    :class="mc.write_program_count > 0 ? 'bg-amber-200/80 text-amber-900 dark:bg-amber-900/60 dark:text-amber-200' : 'bg-purple-100 text-purple-800 dark:bg-purple-900/60 dark:text-purple-200'"
                  >{{ mc.program_usage_count }}p</span>
                  <span
                    v-else-if="mc.outgoing_link_count + mc.incoming_link_count > 0"
                    class="rounded bg-white/80 px-1 text-[9px] font-sans font-bold text-[#077349] dark:bg-[#0D1714] dark:text-[#72CA9B]"
                  >{{ mc.outgoing_link_count + mc.incoming_link_count }}L</span>
                </button>
                <button
                  v-if="t.matched_columns_total > t.matched_columns.length"
                  type="button"
                  @click.stop="colSearch = tableFilters.q; selectTable(t.id, { openDrawer: true }); selectDetailTab('columns')"
                  class="rounded-full px-2 py-0.5 text-[10px] font-semibold text-[#0A8F5C] hover:underline dark:text-[#72CA9B]"
                >
                  +{{ t.matched_columns_total - t.matched_columns.length }} more
                </button>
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

            <!-- Gene - Dec 19, 2026: Clickable top programs using this table -->
            <div v-if="t.top_programs?.length" class="space-y-1 pt-0.5 border-t border-[#EEF4F1] dark:border-[#1E332B]">
              <div class="text-[10px] font-semibold uppercase tracking-wide text-[#4B6359] dark:text-[#98B3A7]">Used By Programs</div>
              <div class="flex flex-wrap gap-1">
                <button
                  v-for="tp in t.top_programs"
                  :key="`${t.id}-tp-${tp.program_id}`"
                  type="button"
                  @click.stop="openProgram(tp.program_id)"
                  class="rounded-full px-2 py-0.5 text-[10px] border transition truncate max-w-[190px]"
                  :class="tp.access_mode === 'W'
                    ? 'border-amber-200 bg-amber-50 text-amber-800 hover:bg-amber-100 dark:border-amber-900 dark:bg-amber-950/40 dark:text-amber-300'
                    : 'border-purple-200 bg-purple-50 text-purple-700 hover:bg-purple-100 dark:border-purple-900/60 dark:bg-purple-950/40 dark:text-purple-300'"
                  :title="`${tp.program_name} (${tp.access_mode === 'W' ? 'WRITE' : 'READ'})`"
                >
                  {{ tp.program_name }}
                </button>
              </div>
            </div>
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
          <!-- <span class="text-[#4B6359] dark:text-[#98B3A7]">
            Page {{ tablePage }} / {{ Math.max(1, Math.ceil(tablesTotal / 40)) }} ({{ tablesTotal.toLocaleString() }} tables)
          </span>
          <button
            type="button"
            :disabled="tablePage * 40 >= tablesTotal"
            @click="tablePage += 1; loadTables()"
            class="myflo-btn-secondary !py-1 !px-3 !text-xs disabled:opacity-40"
          >
            Next
          </button> -->
          <!-- Gene - Dec, 22, 2026: use shared page size constant for table card grid -->
          <span class="text-[#4B6359] dark:text-[#98B3A7]">
            Page {{ tablePage }} / {{ Math.max(1, Math.ceil(tablesTotal / TABLE_PAGE_SIZE)) }} ({{ tablesTotal.toLocaleString() }} tables)
          </span>
          <button
            type="button"
            :disabled="tablePage * TABLE_PAGE_SIZE >= tablesTotal"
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
          <div class="relative w-full sm:w-56">
            <input
              ref="tableMapSearchRef"
              v-model="tableFilters.q"
              @input="debouncedLoadTables"
              type="text"
              placeholder="Filter tables in dropdown..."
              class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 pr-7 focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#0B1411]"
            />
            <button
              v-if="tableFilters.q"
              type="button"
              @click="tableFilters.q = ''; resetTablePageAndLoad()"
              aria-label="Clear table search"
              class="absolute right-2 top-1/2 -translate-y-1/2 rounded p-0.5 text-[#5D7A6E] hover:bg-[#E2EDE7] dark:text-[#98B3A7] dark:hover:bg-[#1E332B]"
            >
              <X class="h-3.5 w-3.5" />
            </button>
          </div>
          <select
            :value="selectedTableId || ''"
            @change="selectTable(Number($event.target.value))"
            class="min-w-[220px] rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 font-mono font-semibold dark:border-[#1E332B] dark:bg-[#0B1411]"
          >
            <option v-for="t in tables" :key="`opt-${t.id}`" :value="t.id">
              {{ t.name }} ({{ t.outgoing_link_count + t.incoming_link_count }} links)
            </option>
          </select>
          <!-- Gene - Dec 22, 2026: Optional column picker in Full Map mode to inspect column-level connections -->
          <select
            v-if="tableDetail?.columns?.length"
            :value="selectedColumnId || ''"
            @change="$event.target.value ? selectColumn(tableDetail.table.id, Number($event.target.value)) : clearColumnFocus()"
            class="min-w-[210px] rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 font-mono text-xs dark:border-[#1E332B] dark:bg-[#0B1411]"
          >
            <option value="">All Columns (Table Map)</option>
            <option v-for="col in tableDetail.columns" :key="`mcol-${col.id}`" :value="col.id">
              {{ col.name }} ({{ (col.outgoing_link_count || 0) + (col.incoming_link_count || 0) }} tbl, {{ col.program_usage_count || 0 }}p)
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
              @click="setTableViewMode('split'); if (selectedColumnId) { columnDetailTab = 'programs' } else { detailTab = 'columns' }"
              class="myflo-btn-secondary !py-1 !px-2.5 !text-[11px]"
            >
              <!-- Gene - Dec, 22, 2026: route through setTableViewMode so paged state resets cleanly -->
              <!-- Previous handler: tableViewMode = 'split'; detailTab = 'columns' -->
              {{ selectedColumnId ? 'Inspect Column Details' : 'Inspect Table Details' }}
            </button>
          </div>
        </div>

        <div class="rounded-2xl border border-[#E2EDE7] bg-white p-4 dark:border-[#1E332B] dark:bg-[#121F1A]">
          <ColumnGraphCanvas
            v-if="selectedColumnId"
            :graph="columnGraph"
            :loading="loadingColumnGraph"
            :scope="columnGraphScope"
            :min-confidence="columnGraphMinConf"
            :program-filter="columnGraphProgFilter"
            :has-full-column-scan="!!(columnGraph?.has_full_column_scan ?? columnDetail?.has_full_column_scan ?? scan?.column_usages_count)"
            :show-callers="columnGraphShowCallers"
            :can-scan="canScan && capabilities.local_scan_enabled && !!defaultFolder"
            :scanning="scanning"
            :expanded="true"
            @update:scope="columnGraphScope = $event; loadColumnGraph(selectedTableId, selectedColumnId)"
            @update:min-confidence="columnGraphMinConf = $event; loadColumnGraph(selectedTableId, selectedColumnId)"
            @update:program-filter="columnGraphProgFilter = $event; loadColumnGraph(selectedTableId, selectedColumnId)"
            @update:show-callers="columnGraphShowCallers = $event; loadColumnGraph(selectedTableId, selectedColumnId)"
            @select-column="handleSelectColumnEvent"
            @select-program="openProgram"
            @open-program-sql="openProgram($event, { tab: 'sql' })"
            @inspect-link="openLinkUsagesModal"
            @open-all-programs="setTableViewMode('split'); columnDetailTab = 'programs'; colProgramView = 'direct'"
            @trigger-scan="triggerQuickScan(defaultFolder)"
          />
          <SchemaGraphCanvas
            v-else
            :graph="tableGraph"
            :loading="loadingGraph"
            :min-confidence="graphMinConfidence"
            :expanded="true"
            @update:min-confidence="graphMinConfidence = $event; loadTableGraph(selectedTableId)"
            @select-table="selectTable"
            @inspect-link="openLinkUsagesModal"
          />
        </div>

        <div v-if="selectedColumnId && columnDetail" class="grid grid-cols-1 gap-4 lg:grid-cols-3">
          <div class="rounded-2xl border border-[#E2EDE7] bg-white p-4 space-y-2.5 dark:border-[#1E332B] dark:bg-[#121F1A]">
            <h3 class="text-xs font-bold uppercase tracking-wide text-[#077349] dark:text-[#72CA9B]">
              Outgoing Table Columns ({{ columnDetail.outgoing_links.length }})
            </h3>
            <div v-if="!columnDetail.outgoing_links.length" class="text-xs text-[#4B6359]">No outgoing column links.</div>
            <div v-else class="grid grid-cols-1 gap-2 max-h-[360px] overflow-y-auto">
              <div
                v-for="l in columnDetail.outgoing_links"
                :key="`mco-${l.id}`"
                class="rounded-xl border border-[#E2EDE7] bg-[#F8FCFA] p-2.5 text-xs space-y-1 dark:border-[#1E332B] dark:bg-[#0D1714]"
              >
                <div class="flex items-center justify-between gap-1">
                  <button type="button" @click="jumpToColumnOrTable(l.to_table_id, l.to_column_id)" class="truncate font-mono font-bold text-[#0A8F5C] hover:underline">
                    &rarr; {{ l.to_table }}.{{ l.to_column }}
                  </button>
                  <span :class="confBadgeClass(l.confidence)">{{ l.confidence }}</span>
                </div>
                <button type="button" @click="openLinkUsagesModal(l)" class="text-[10px] font-semibold text-[#0A8F5C] hover:underline">
                  {{ l.program_count }} prog{{ l.program_count === 1 ? '' : 's' }} ({{ l.via_kinds.join(', ') || 'FK' }})
                </button>
              </div>
            </div>
          </div>
          <div class="rounded-2xl border border-[#E2EDE7] bg-white p-4 space-y-2.5 dark:border-[#1E332B] dark:bg-[#121F1A]">
            <h3 class="text-xs font-bold uppercase tracking-wide text-blue-700 dark:text-blue-300">
              Incoming Table Columns ({{ columnDetail.incoming_links.length }})
            </h3>
            <div v-if="!columnDetail.incoming_links.length" class="text-xs text-[#4B6359]">No incoming column links.</div>
            <div v-else class="grid grid-cols-1 gap-2 max-h-[360px] overflow-y-auto">
              <div
                v-for="l in columnDetail.incoming_links"
                :key="`mci-${l.id}`"
                class="rounded-xl border border-[#E2EDE7] bg-[#F8FCFA] p-2.5 text-xs space-y-1 dark:border-[#1E332B] dark:bg-[#0D1714]"
              >
                <div class="flex items-center justify-between gap-1">
                  <button type="button" @click="jumpToColumnOrTable(l.from_table_id, l.from_column_id)" class="truncate font-mono font-bold text-blue-700 dark:text-blue-300 hover:underline">
                    &larr; {{ l.from_table }}.{{ l.from_column }}
                  </button>
                  <span :class="confBadgeClass(l.confidence)">{{ l.confidence }}</span>
                </div>
                <button type="button" @click="openLinkUsagesModal(l)" class="text-[10px] font-semibold text-[#0A8F5C] hover:underline">
                  {{ l.program_count }} prog{{ l.program_count === 1 ? '' : 's' }} ({{ l.via_kinds.join(', ') || 'FK' }})
                </button>
              </div>
            </div>
          </div>
          <div class="rounded-2xl border border-[#E2EDE7] bg-white p-4 space-y-2.5 dark:border-[#1E332B] dark:bg-[#121F1A]">
            <h3 class="text-xs font-bold uppercase tracking-wide text-purple-700 dark:text-purple-300">
              Programs Using Column ({{ columnDetail.programs_total }})
              <span v-if="columnDetail.caller_programs_total" class="ml-1 font-normal normal-case text-indigo-700 dark:text-indigo-300">
                &bull; {{ columnDetail.caller_programs_total }} caller{{ columnDetail.caller_programs_total === 1 ? '' : 's' }}
              </span>
            </h3>
            <div v-if="!columnDetail.programs.length" class="text-xs text-[#4B6359]">No program usages recorded.</div>
            <div v-else class="grid grid-cols-1 gap-2 max-h-[360px] overflow-y-auto">
              <div
                v-for="p in columnDetail.programs.slice(0, 20)"
                :key="`mcp-${p.program_id}`"
                class="rounded-xl border border-[#E2EDE7] bg-[#F8FCFA] p-2.5 text-xs space-y-1 dark:border-[#1E332B] dark:bg-[#0D1714]"
              >
                <div class="flex items-center justify-between gap-1">
                  <button type="button" @click="openProgram(p.program_id)" class="truncate font-bold text-purple-700 dark:text-purple-300 hover:underline text-left">
                    {{ p.program_name }}
                  </button>
                  <span
                    class="shrink-0 rounded px-1.5 py-0.5 text-[9px] font-bold"
                    :class="p.access_mode === 'W' ? 'bg-amber-100 text-amber-800 dark:bg-amber-950/50 dark:text-amber-300' : 'bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]'"
                  >
                    {{ p.access_mode === 'W' ? 'WRITE' : 'READ' }}
                  </span>
                </div>
                <div class="flex flex-wrap gap-1">
                  <span v-for="uk in p.usage_kinds" :key="uk" :class="colUsageKindBadgeClass(uk)">{{ colUsageKindLabel(uk) }}</span>
                </div>
                <div v-if="p.called_by?.length" class="flex flex-wrap items-center gap-1 pt-0.5 text-[10px]">
                  <span class="font-semibold text-indigo-700 dark:text-indigo-300">Called by:</span>
                  <button
                    v-for="caller in p.called_by.slice(0, 2)"
                    :key="`mcpc-${p.program_id}-${caller.program_id}`"
                    type="button"
                    @click="openProgram(caller.program_id)"
                    class="max-w-[140px] truncate rounded border border-indigo-200 bg-indigo-50 px-1.5 py-0 text-indigo-700 hover:bg-indigo-100 dark:border-indigo-900/60 dark:bg-indigo-950/40 dark:text-indigo-300"
                    :title="caller.program_name"
                  >
                    {{ caller.program_name }}
                  </button>
                  <span v-if="p.called_by_count > 2" class="text-indigo-700 dark:text-indigo-300">+{{ p.called_by_count - 2 }}</span>
                </div>
              </div>
            </div>
          </div>
        </div>
        <div v-else-if="tableDetail" class="grid grid-cols-1 gap-4 lg:grid-cols-3">
          <div class="rounded-2xl border border-[#E2EDE7] bg-white p-4 space-y-2.5 dark:border-[#1E332B] dark:bg-[#121F1A]">
            <h3 class="text-xs font-bold uppercase tracking-wide text-[#077349] dark:text-[#72CA9B]">
              Outgoing Connections ({{ tableDetail.outgoing_links.length }})
            </h3>
            <div v-if="!tableDetail.outgoing_links.length" class="text-xs text-[#4B6359]">No outgoing links.</div>
            <div v-else class="grid grid-cols-1 gap-2 max-h-[360px] overflow-y-auto">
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
            <div v-else class="grid grid-cols-1 gap-2 max-h-[360px] overflow-y-auto">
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

          <!-- Gene - Dec 19, 2026: Linked Programs (Where Used) panel on Table Full Map -->
          <div class="rounded-2xl border border-[#E2EDE7] bg-white p-4 space-y-2.5 dark:border-[#1E332B] dark:bg-[#121F1A]">
            <h3 class="text-xs font-bold uppercase tracking-wide text-purple-700 dark:text-purple-300">
              Linked Programs ({{ (tableGraph?.linked_programs || []).length }})
            </h3>
            <div v-if="!(tableGraph?.linked_programs || []).length" class="text-xs text-[#4B6359]">No program usages recorded.</div>
            <div v-else class="grid grid-cols-1 gap-2 max-h-[360px] overflow-y-auto">
              <div
                v-for="lp in tableGraph.linked_programs"
                :key="`mlp-${lp.program_id}`"
                class="rounded-xl border border-[#E2EDE7] bg-[#F8FCFA] p-2.5 text-xs space-y-1 dark:border-[#1E332B] dark:bg-[#0D1714]"
              >
                <div class="flex items-center justify-between gap-1">
                  <button type="button" @click="openProgram(lp.program_id)" class="truncate font-bold text-purple-700 dark:text-purple-300 hover:underline text-left">
                    {{ lp.program_name }}
                  </button>
                  <span
                    class="shrink-0 rounded px-1.5 py-0.5 text-[9px] font-bold"
                    :class="lp.has_write ? 'bg-amber-100 text-amber-800 dark:bg-amber-950/50 dark:text-amber-300' : 'bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]'"
                  >
                    {{ lp.has_write ? 'WRITE' : 'READ' }}
                  </span>
                </div>
                <div class="text-[10px] text-[#4B6359] dark:text-[#98B3A7] truncate">
                  <span class="font-mono">{{ lp.program_file }}</span><span v-if="lp.program_folder"> &bull; {{ lp.program_folder }}</span>
                </div>
                <div class="text-[10px] text-[#4B6359] dark:text-[#98B3A7]">
                  {{ (lp.usage_kinds || []).map(usageKindLabel).join(', ') }}
                </div>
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
            <div class="relative">
              <input
                ref="tableSearchRef"
                v-model="tableFilters.q"
                @input="debouncedLoadTables"
                type="text"
                placeholder="Search table, physical name, or column..."
                class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 pr-7 focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#0B1411]"
              />
              <button
                v-if="tableFilters.q"
                type="button"
                @click="tableFilters.q = ''; resetTablePageAndLoad()"
                aria-label="Clear table search"
                class="absolute right-2 top-1/2 -translate-y-1/2 rounded p-0.5 text-[#5D7A6E] hover:bg-[#E2EDE7] dark:text-[#98B3A7] dark:hover:bg-[#1E332B]"
              >
                <X class="h-3.5 w-3.5" />
              </button>
            </div>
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
              <!-- <span>Page {{ tablePage }} / {{ Math.max(1, Math.ceil(tablesTotal / 40)) }}</span> -->
              <!-- Gene - Dec, 22, 2026: show loaded count instead of page number in split list -->
              <span v-if="tablesTotal > 0">
                {{ hasMoreTables ? `${tables.length.toLocaleString()} / ${tablesTotal.toLocaleString()}` : 'All shown' }}
              </span>
            </div>
            <div v-if="loadingTables" class="p-6 text-center text-xs text-[#4B6359]">Loading tables...</div>
            <div v-else-if="tables.length === 0 && !(selectedTableId && activeTableSummary)" class="p-6 text-center text-xs text-[#4B6359]">No tables match the current filter.</div>
            <!-- <div v-else class="divide-y divide-[#EEF4F1] max-h-[600px] overflow-y-auto dark:divide-[#1E332B]"> -->
            <!-- Gene - Dec, 22, 2026: lazy-load more tables on scroll -->
            <!-- Gene - Dec 22, 2026: add inline expandable child column tree on each table row -->
            <div
              v-else
              ref="tableListScrollRef"
              @scroll.passive="handleTableListScroll"
              class="divide-y divide-[#EEF4F1] max-h-[640px] overflow-y-auto dark:divide-[#1E332B]"
            >
              <!-- Pinned active table when jumped to from outside the loaded scroll slice -->
              <div
                v-if="selectedTableId && !selectedTableInSplitList && activeTableSummary"
                class="bg-[#ECF7F1]/70 dark:bg-[#173026]/70"
              >
                <div class="flex items-start gap-1 border-l-4 border-l-[#0A8F5C] px-2 py-2.5">
                  <button
                    type="button"
                    @click.stop="toggleTableColumnsExpand(activeTableSummary.id)"
                    class="mt-0.5 shrink-0 rounded p-0.5 text-[#077349] hover:bg-black/5 dark:text-[#72CA9B] dark:hover:bg-white/10"
                    :title="expandedTableId === activeTableSummary.id ? 'Collapse columns' : 'Expand columns'"
                  >
                    <ChevronDown v-if="expandedTableId === activeTableSummary.id" class="h-3.5 w-3.5" />
                    <ChevronRight v-else class="h-3.5 w-3.5" />
                  </button>
                  <button
                    type="button"
                    @click="handleTableRowClick(activeTableSummary.id)"
                    class="min-w-0 flex-1 text-left"
                  >
                    <div class="flex items-center justify-between gap-2">
                      <span class="truncate text-xs font-bold text-[#10221B] dark:text-[#EDF5F0]">{{ activeTableSummary.name }}</span>
                      <span class="shrink-0 rounded-full bg-[#0A8F5C] px-1.5 py-0.5 text-[9px] font-bold text-white">Active</span>
                    </div>
                    <div class="mt-0.5 flex flex-wrap items-center gap-x-2 gap-y-0.5 text-[10px] text-[#4B6359] dark:text-[#98B3A7]">
                      <span>{{ activeTableSummary.data_source || 'N/A' }}</span>
                      <span>&bull; {{ activeTableSummary.column_count }} cols</span>
                      <span>&bull; {{ (activeTableSummary.outgoing_link_count || 0) + (activeTableSummary.incoming_link_count || 0) }} links</span>
                    </div>
                  </button>
                </div>
                <div
                  v-if="expandedTableId === activeTableSummary.id"
                  class="border-t border-[#DCEAE2] bg-[#F8FCFA] px-2 py-2 dark:border-[#1E332B] dark:bg-[#0D1714]"
                >
                  <TableColumnTree
                    :table-id="activeTableSummary.id"
                    :columns="tableColumnsCache[activeTableSummary.id] || []"
                    :loading="loadingTableColsId === activeTableSummary.id"
                    :selected-column-id="selectedTableId === activeTableSummary.id ? selectedColumnId : null"
                    @select-table-overview="handleTableRowClick(activeTableSummary.id)"
                    @select-column="handleSelectColumnEvent"
                  />
                </div>
              </div>

              <div
                v-for="t in tables"
                :key="t.id"
                class="transition"
                :class="selectedTableId === t.id ? 'bg-[#ECF7F1]/70 dark:bg-[#173026]/70' : ''"
              >
                <div
                  class="flex items-start gap-1 px-2 py-2.5 transition hover:bg-[#F6FAF8] dark:hover:bg-[#172821]"
                  :class="selectedTableId === t.id ? 'border-l-4 border-l-[#0A8F5C] bg-[#ECF7F1] dark:bg-[#173026]' : ''"
                >
                  <button
                    type="button"
                    @click.stop="toggleTableColumnsExpand(t.id)"
                    class="mt-0.5 shrink-0 rounded p-0.5 text-[#5D7A6E] hover:bg-black/5 dark:text-[#98B3A7] dark:hover:bg-white/10"
                    :title="expandedTableId === t.id ? 'Collapse columns' : 'Expand columns'"
                  >
                    <ChevronDown v-if="expandedTableId === t.id" class="h-3.5 w-3.5 text-[#077349] dark:text-[#72CA9B]" />
                    <ChevronRight v-else class="h-3.5 w-3.5" />
                  </button>
                  <button
                    type="button"
                    @click="handleTableRowClick(t.id)"
                    class="min-w-0 flex-1 text-left"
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
                <!-- Gene - Dec 22, 2026: Direct-jump matched column chips when searching by column name -->
                <div
                  v-if="t.matched_columns?.length"
                  class="flex flex-wrap items-center gap-1 px-7 pb-2"
                  :class="selectedTableId === t.id ? 'border-l-4 border-l-[#0A8F5C] bg-[#ECF7F1]/70 dark:bg-[#173026]/70' : ''"
                >
                  <button
                    v-for="mc in t.matched_columns"
                    :key="`${t.id}-smc-${mc.id}`"
                    type="button"
                    @click.stop="selectColumn(t.id, mc.id)"
                    class="inline-flex items-center gap-1 rounded-full border border-[#0A8F5C]/40 bg-[#ECF7F1] px-2 py-0.5 font-mono text-[10px] font-semibold text-[#077349] transition hover:bg-[#D4EFE0] dark:border-[#2A5E47] dark:bg-[#173026] dark:text-[#72CA9B]"
                    :title="`Jump to ${t.name}.${mc.name}`"
                  >
                    <span class="max-w-[140px] truncate">{{ mc.name }}</span>
                    <span
                      v-if="mc.program_usage_count > 0"
                      class="rounded px-1 text-[8.5px] font-sans font-bold"
                      :class="mc.write_program_count > 0 ? 'bg-amber-200/80 text-amber-900 dark:bg-amber-900/60 dark:text-amber-200' : 'bg-purple-100 text-purple-800 dark:bg-purple-900/60 dark:text-purple-200'"
                    >{{ mc.program_usage_count }}p</span>
                    <span
                      v-else-if="mc.outgoing_link_count + mc.incoming_link_count > 0"
                      class="rounded bg-white/80 px-1 text-[8.5px] font-sans font-bold text-[#077349] dark:bg-[#0D1714] dark:text-[#72CA9B]"
                    >{{ mc.outgoing_link_count + mc.incoming_link_count }}L</span>
                  </button>
                  <button
                    v-if="t.matched_columns_total > t.matched_columns.length"
                    type="button"
                    @click.stop="expandedTableId = t.id; if (!tableColumnsCache[t.id]) loadTableColumnsForTree(t.id)"
                    class="px-1 text-[10px] font-semibold text-[#0A8F5C] hover:underline dark:text-[#72CA9B]"
                  >
                    +{{ t.matched_columns_total - t.matched_columns.length }} more
                  </button>
                </div>
                <div
                  v-if="expandedTableId === t.id"
                  class="border-t border-[#DCEAE2] bg-[#F8FCFA] px-2 py-2 dark:border-[#1E332B] dark:bg-[#0D1714]"
                >
                  <TableColumnTree
                    :table-id="t.id"
                    :columns="tableColumnsCache[t.id] || []"
                    :loading="loadingTableColsId === t.id"
                    :selected-column-id="selectedTableId === t.id ? selectedColumnId : null"
                    @select-table-overview="handleTableRowClick(t.id)"
                    @select-column="handleSelectColumnEvent"
                  />
                </div>
              </div>
              <!-- Gene - Dec, 22, 2026: inline lazy-load status and click fallback -->
              <div v-if="loadingMoreTables" class="flex items-center justify-center gap-1.5 px-3.5 py-3 text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
                <RefreshCw class="h-3 w-3 animate-spin text-[#0A8F5C]" />
                <span>Loading more tables...</span>
              </div>
              <button
                v-else-if="hasMoreTables"
                type="button"
                @click="loadMoreTables"
                class="w-full px-3.5 py-2.5 text-center text-[11px] font-semibold text-[#0A8F5C] transition hover:bg-[#F6FAF8] dark:text-[#72CA9B] dark:hover:bg-[#172821]"
              >
                Load more ({{ (tablesTotal - tables.length).toLocaleString() }} remaining)
              </button>
              <div
                v-else-if="tables.length > 0"
                class="px-3.5 py-2 text-center text-[10px] text-[#4B6359] dark:text-[#98B3A7]"
              >
                All {{ tablesTotal.toLocaleString() }} table{{ tablesTotal === 1 ? '' : 's' }} shown
              </div>
            </div>
            <!-- Gene - Dec, 22, 2026: removed Prev/Next in split table list; scroll loads more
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
            -->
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
          <!-- Gene - Dec 22, 2026: Column Focus Inspector when a child column is selected -->
          <div v-if="selectedColumnId" class="rounded-2xl border border-[#E2EDE7] bg-white overflow-hidden dark:border-[#1E332B] dark:bg-[#121F1A]" :class="tableViewMode === 'grid' ? '!border-0' : ''">
            <div v-if="loadingColumnDetail && !columnDetail" class="p-10 text-center text-xs text-[#4B6359] dark:text-[#98B3A7]">
              Loading column connections and program usages...
            </div>
            <template v-else-if="columnDetail">
              <!-- Column Header -->
              <div class="border-b border-[#E2EDE7] p-4 space-y-2 dark:border-[#1E332B]">
                <div class="flex flex-wrap items-start justify-between gap-2">
                  <div class="min-w-0 space-y-0.5">
                    <div class="flex flex-wrap items-center gap-1.5 text-sm">
                      <button
                        type="button"
                        @click="clearColumnFocus"
                        class="inline-flex items-center gap-1 font-mono font-bold text-[#0A8F5C] hover:underline"
                      >
                        <ArrowLeft class="h-3.5 w-3.5" />
                        {{ columnDetail.table.name }}
                      </button>
                      <span class="text-[#94A3B8]">&rsaquo;</span>
                      <h2 class="font-mono text-lg font-extrabold text-[#10221B] dark:text-[#EDF5F0]">
                        {{ columnDetail.column.name }}
                      </h2>
                    </div>
                    <p class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
                      <span>#{{ columnDetail.column.ordinal }}</span>
                      <span v-if="columnDetail.column.db_column_name && columnDetail.column.db_column_name !== columnDetail.column.name">
                        &bull; DB: <code class="font-mono">{{ columnDetail.column.db_column_name }}</code>
                      </span>
                      &bull; XML: <code class="font-mono">{{ columnDetail.column.data_type || '-' }}<span v-if="columnDetail.column.size_len">({{ columnDetail.column.size_len }})</span></code>
                      <span v-if="columnDetail.column.sql_data_type"> &bull; SQL: <code class="font-mono text-blue-700 dark:text-blue-300">{{ columnDetail.column.sql_data_type }}</code></span>
                      <span v-if="columnDetail.column.default_value"> &bull; Default: <code class="font-mono">{{ columnDetail.column.default_value }}</code></span>
                    </p>
                    <!-- Gene - Dec 22, 2026: Clickable impact summary strip for links, direct programs, and callers -->
                    <div class="flex flex-wrap items-center gap-1.5 pt-1 text-[10.5px]">
                      <button
                        type="button"
                        @click="columnDetailTab = 'connections'"
                        class="rounded-full border border-[#C8E9D7] bg-[#ECF7F1] px-2 py-0.5 font-semibold text-[#077349] hover:bg-[#D4EFE0] dark:border-[#1E332B] dark:bg-[#173026] dark:text-[#72CA9B]"
                      >
                        {{ columnDetail.outgoing_links.length + columnDetail.incoming_links.length }} table link{{ (columnDetail.outgoing_links.length + columnDetail.incoming_links.length) === 1 ? '' : 's' }}
                      </button>
                      <button
                        type="button"
                        @click="columnDetailTab = 'programs'; colProgramView = 'direct'"
                        class="rounded-full border border-purple-200 bg-purple-50 px-2 py-0.5 font-semibold text-purple-700 hover:bg-purple-100 dark:border-purple-900/60 dark:bg-purple-950/40 dark:text-purple-300"
                      >
                        {{ columnDetail.role_counts?.all ?? columnDetail.programs_total }} direct program{{ (columnDetail.role_counts?.all ?? columnDetail.programs_total) === 1 ? '' : 's' }}
                        <span v-if="columnDetail.role_counts?.write" class="text-amber-700 dark:text-amber-300">({{ columnDetail.role_counts.write }} write)</span>
                      </button>
                      <button
                        type="button"
                        @click="columnDetailTab = 'programs'; colProgramView = 'callers'"
                        class="rounded-full border border-indigo-200 bg-indigo-50 px-2 py-0.5 font-semibold text-indigo-700 hover:bg-indigo-100 dark:border-indigo-900/60 dark:bg-indigo-950/40 dark:text-indigo-300"
                      >
                        {{ columnDetail.caller_programs_total || 0 }} caller{{ (columnDetail.caller_programs_total || 0) === 1 ? '' : 's' }}
                      </button>
                    </div>
                  </div>

                  <div class="flex flex-wrap items-center gap-1.5 text-[11px]">
                    <span v-if="columnDetail.column.is_pk_sql || columnDetail.column.is_pk_xml" class="rounded-full bg-[#ECF7F1] px-2.5 py-0.5 font-bold text-[#077349] border border-[#C8E9D7] dark:bg-[#173026] dark:border-[#1E332B] dark:text-[#72CA9B]">PK</span>
                    <span v-if="columnDetail.column.is_fk_sql" class="rounded-full bg-blue-100 px-2.5 py-0.5 font-bold text-blue-800 dark:bg-blue-950/60 dark:text-blue-300">FK</span>
                    <span v-if="columnDetail.column.nullable" class="rounded-full bg-slate-100 px-2 py-0.5 text-slate-600 dark:bg-slate-800 dark:text-slate-300">NULL</span>
                    <!-- Gene - Dec, 25, 2026: open blast-radius impact checklist for this column -->
                    <button
                      type="button"
                      @click="impactTarget = { tableId: columnDetail.table.id, columnId: columnDetail.column.id, title: `${columnDetail.table.name}.${columnDetail.column.name}` }"
                      class="myflo-btn-secondary !py-1 !px-2 !text-[11px]"
                      title="Open blast-radius impact report for this column"
                    >
                      <AlertTriangle class="h-3 w-3 text-amber-600 dark:text-amber-400" />
                      <span>Impact</span>
                    </button>
                    <!-- Gene - Dec 22, 2026: Copy column name and shareable deep link -->
                    <button
                      type="button"
                      @click="copyText(`${columnDetail.table.name}.${columnDetail.column.name}`, 'Column name', 'col-name')"
                      class="myflo-btn-secondary !py-1 !px-2 !text-[11px]"
                      title="Copy Table.Column name"
                    >
                      <Check v-if="copiedKey === 'col-name'" class="h-3 w-3 text-[#0A8F5C]" />
                      <Copy v-else class="h-3 w-3" />
                      <span>Name</span>
                    </button>
                    <button
                      type="button"
                      @click="copyShareLink('col-link')"
                      class="myflo-btn-secondary !py-1 !px-2 !text-[11px]"
                      title="Copy shareable link to this column"
                    >
                      <Check v-if="copiedKey === 'col-link'" class="h-3 w-3 text-[#0A8F5C]" />
                      <Link v-else class="h-3 w-3" />
                      <span>Link</span>
                    </button>
                    <button
                      type="button"
                      @click="clearColumnFocus"
                      class="myflo-btn-secondary !py-1 !px-2.5 !text-[11px]"
                    >
                      Back to Table
                    </button>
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

                <div
                  v-if="!columnDetail.has_full_column_scan"
                  class="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-[11px] text-amber-900 dark:border-amber-900/60 dark:bg-amber-950/30 dark:text-amber-200"
                >
                  <span>Showing a preview from inferred links and converted SQL. Rescan XML to capture every Form control, Select, Update, Init, Call Arg, SQL Where, and Direct SQL usage.</span>
                  <button
                    v-if="canScan && capabilities.local_scan_enabled && defaultFolder"
                    type="button"
                    :disabled="scanning"
                    @click="triggerQuickScan(defaultFolder)"
                    class="rounded-lg bg-amber-600 px-2.5 py-1 text-[10.5px] font-bold text-white hover:bg-amber-700 disabled:opacity-60"
                  >
                    {{ scanning ? 'Scanning...' : 'Scan Now' }}
                  </button>
                </div>

                <!-- Column Sub-tabs -->
                <div class="flex flex-wrap gap-1.5 pt-1 text-xs">
                  <button
                    v-for="cst in [
                      { id: 'map', label: 'Column Map' },
                      { id: 'connections', label: `Table Connections (${columnDetail.outgoing_links.length + columnDetail.incoming_links.length})` },
                      { id: 'programs', label: `All Programs (${columnDetail.role_counts?.all ?? columnDetail.programs_total})` },
                      { id: 'indexes', label: `Indexes (${columnDetail.indexes.length})` }
                    ]"
                    :key="cst.id"
                    type="button"
                    @click="selectColumnDetailTab(cst.id)"
                    class="rounded-lg px-3 py-1.5 font-semibold transition"
                    :class="columnDetailTab === cst.id
                      ? 'bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]'
                      : 'text-[#4B6359] hover:bg-[#F6FAF8] dark:text-[#98B3A7] dark:hover:bg-[#172821]'"
                  >
                    {{ cst.label }}
                  </button>
                </div>
              </div>

              <!-- Column Sub-tab Content -->
              <div class="p-4">
                <div v-if="columnDetailTab === 'map'">
                  <ColumnGraphCanvas
                    :graph="columnGraph"
                    :loading="loadingColumnGraph"
                    :scope="columnGraphScope"
                    :min-confidence="columnGraphMinConf"
                    :program-filter="columnGraphProgFilter"
                    :has-full-column-scan="!!(columnGraph?.has_full_column_scan ?? columnDetail?.has_full_column_scan ?? scan?.column_usages_count)"
                    :show-callers="columnGraphShowCallers"
                    :can-scan="canScan && capabilities.local_scan_enabled && !!defaultFolder"
                    :scanning="scanning"
                    @update:scope="columnGraphScope = $event; loadColumnGraph(selectedTableId, selectedColumnId)"
                    @update:min-confidence="columnGraphMinConf = $event; loadColumnGraph(selectedTableId, selectedColumnId)"
                    @update:program-filter="columnGraphProgFilter = $event; loadColumnGraph(selectedTableId, selectedColumnId)"
                    @update:show-callers="columnGraphShowCallers = $event; loadColumnGraph(selectedTableId, selectedColumnId)"
                    @select-column="handleSelectColumnEvent"
                    @select-program="openProgram"
                    @open-program-sql="openProgram($event, { tab: 'sql' })"
                    @inspect-link="openLinkUsagesModal"
                    @open-all-programs="columnDetailTab = 'programs'; colProgramView = 'direct'"
                    @trigger-scan="triggerQuickScan(defaultFolder)"
                  />
                </div>

                <div v-else-if="columnDetailTab === 'connections'" class="space-y-5">
                  <div>
                    <h3 class="mb-2 text-xs font-bold uppercase tracking-wide text-[#077349] dark:text-[#72CA9B]">
                      Outgoing Links ({{ columnDetail.outgoing_links.length }})
                    </h3>
                    <div v-if="!columnDetail.outgoing_links.length" class="text-xs text-[#4B6359] dark:text-[#98B3A7]">No outgoing table connections for this column.</div>
                    <div v-else class="overflow-x-auto">
                      <table class="w-full text-left text-xs">
                        <thead class="border-b border-[#E2EDE7] text-[11px] text-[#4B6359] dark:border-[#1E332B] dark:text-[#98B3A7]">
                          <tr>
                            <th class="py-1.5 pr-2">Target Table.Column</th>
                            <th class="py-1.5 pr-2">Origin / Via</th>
                            <th class="py-1.5 pr-2">Confidence</th>
                            <th class="py-1.5">Programs</th>
                          </tr>
                        </thead>
                        <tbody class="divide-y divide-[#EEF4F1] dark:divide-[#1E332B]">
                          <tr v-for="l in columnDetail.outgoing_links" :key="`col-out-${l.id}`">
                            <td class="py-2 pr-2">
                              <button type="button" @click="jumpToColumnOrTable(l.to_table_id, l.to_column_id)" class="font-mono font-semibold text-[#0A8F5C] hover:underline">
                                {{ l.to_table }}.{{ l.to_column }}
                              </button>
                            </td>
                            <td class="py-2 pr-2 text-[11px]">
                              <span :class="originBadgeClass(l.link_origin)">{{ originShort(l.link_origin) }}</span>
                              <span v-if="l.via_kinds?.length" class="ml-1 text-[#4B6359] dark:text-[#98B3A7]">{{ l.via_kinds.join(', ') }}</span>
                            </td>
                            <td class="py-2 pr-2"><span :class="confBadgeClass(l.confidence)">{{ l.confidence }}</span></td>
                            <td class="py-2">
                              <button type="button" @click="openLinkUsagesModal(l)" class="font-semibold text-[#0A8F5C] hover:underline">
                                {{ l.program_count }} prog{{ l.program_count === 1 ? '' : 's' }}
                              </button>
                              <div v-if="l.top_programs?.length" class="max-w-[220px] truncate text-[10px] text-[#4B6359] dark:text-[#98B3A7]">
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
                      Incoming Links ({{ columnDetail.incoming_links.length }})
                    </h3>
                    <div v-if="!columnDetail.incoming_links.length" class="text-xs text-[#4B6359] dark:text-[#98B3A7]">No incoming table connections for this column.</div>
                    <div v-else class="overflow-x-auto">
                      <table class="w-full text-left text-xs">
                        <thead class="border-b border-[#E2EDE7] text-[11px] text-[#4B6359] dark:border-[#1E332B] dark:text-[#98B3A7]">
                          <tr>
                            <th class="py-1.5 pr-2">Source Table.Column</th>
                            <th class="py-1.5 pr-2">Origin / Via</th>
                            <th class="py-1.5 pr-2">Confidence</th>
                            <th class="py-1.5">Programs</th>
                          </tr>
                        </thead>
                        <tbody class="divide-y divide-[#EEF4F1] dark:divide-[#1E332B]">
                          <tr v-for="l in columnDetail.incoming_links" :key="`col-in-${l.id}`">
                            <td class="py-2 pr-2">
                              <button type="button" @click="jumpToColumnOrTable(l.from_table_id, l.from_column_id)" class="font-mono font-semibold text-blue-700 hover:underline dark:text-blue-300">
                                {{ l.from_table }}.{{ l.from_column }}
                              </button>
                            </td>
                            <td class="py-2 pr-2 text-[11px]">
                              <span :class="originBadgeClass(l.link_origin)">{{ originShort(l.link_origin) }}</span>
                              <span v-if="l.via_kinds?.length" class="ml-1 text-[#4B6359] dark:text-[#98B3A7]">{{ l.via_kinds.join(', ') }}</span>
                            </td>
                            <td class="py-2 pr-2"><span :class="confBadgeClass(l.confidence)">{{ l.confidence }}</span></td>
                            <td class="py-2">
                              <button type="button" @click="openLinkUsagesModal(l)" class="font-semibold text-[#0A8F5C] hover:underline">
                                {{ l.program_count }} prog{{ l.program_count === 1 ? '' : 's' }}
                              </button>
                              <div v-if="l.top_programs?.length" class="max-w-[220px] truncate text-[10px] text-[#4B6359] dark:text-[#98B3A7]">
                                {{ l.top_programs.join(', ') }}
                              </div>
                            </td>
                          </tr>
                        </tbody>
                      </table>
                    </div>
                  </div>
                </div>

                <div v-else-if="columnDetailTab === 'programs'" class="space-y-3">
                  <!-- Gene - Dec 22, 2026: Switch between Direct Programs using the column and Calling Programs invoking them -->
                  <div class="flex flex-wrap items-center justify-between gap-2">
                    <div class="inline-flex rounded-xl border border-[#DCEAE2] bg-[#F6FAF8] p-0.5 text-xs dark:border-[#1E332B] dark:bg-[#0D1714]">
                      <button
                        type="button"
                        @click="colProgramView = 'direct'"
                        class="rounded-lg px-3 py-1 font-semibold transition"
                        :class="colProgramView === 'direct'
                          ? 'bg-white text-[#077349] shadow-sm dark:bg-[#173026] dark:text-[#72CA9B]'
                          : 'text-[#4B6359] hover:text-[#0A8F5C] dark:text-[#98B3A7]'"
                      >
                        Direct Programs ({{ columnDetail.role_counts?.all ?? columnDetail.programs_total }})
                      </button>
                      <button
                        type="button"
                        @click="colProgramView = 'callers'"
                        class="rounded-lg px-3 py-1 font-semibold transition"
                        :class="colProgramView === 'callers'
                          ? 'bg-white text-indigo-700 shadow-sm dark:bg-[#1E2240] dark:text-indigo-300'
                          : 'text-[#4B6359] hover:text-indigo-700 dark:text-[#98B3A7]'"
                      >
                        Calling Programs / Called By ({{ columnDetail.caller_programs_total || 0 }})
                      </button>
                    </div>
                  </div>

                  <template v-if="colProgramView === 'direct'">
                    <div class="flex flex-wrap items-center gap-2 text-xs">
                      <input
                        v-model="colUsageFilters.q"
                        @input="debouncedReloadColumnDetail"
                        type="text"
                        placeholder="Filter program, caller, #ID, file, folder, or subtask..."
                        class="w-full sm:w-80 rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-1.5 focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#0B1411]"
                      />
                      <select
                        v-model="colUsageFilters.access"
                        @change="loadColumnDetail(selectedTableId, selectedColumnId)"
                        class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-1.5 dark:border-[#1E332B] dark:bg-[#0B1411]"
                      >
                        <option value="all">All Access</option>
                        <option value="W">WRITE Only</option>
                        <option value="R">READ Only</option>
                      </select>
                      <span class="ml-auto text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
                        Showing {{ columnDetail.programs.length }} of {{ columnDetail.programs_total }}
                      </span>
                    </div>

                    <div class="flex flex-wrap gap-1.5">
                      <button
                        v-for="rp in colRolePills"
                        :key="rp.id"
                        type="button"
                        @click="colUsageFilters.role = rp.id; loadColumnDetail(selectedTableId, selectedColumnId)"
                        class="rounded-full border px-2.5 py-0.5 text-[10.5px] font-semibold transition"
                        :class="colUsageFilters.role === rp.id
                          ? 'border-[#0A8F5C] bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]'
                          : 'border-[#DCEAE2] text-[#4B6359] hover:border-[#0A8F5C] dark:border-[#1E332B] dark:text-[#98B3A7]'"
                      >
                        {{ rp.label }} ({{ rp.count }})
                      </button>
                    </div>

                    <div v-if="!columnDetail.programs.length" class="text-xs text-[#4B6359] dark:text-[#98B3A7]">No programs match this filter.</div>
                    <div v-else class="overflow-x-auto max-h-[520px] overflow-y-auto">
                      <table class="w-full text-left text-xs">
                        <thead class="sticky top-0 bg-white border-b border-[#E2EDE7] text-[11px] text-[#4B6359] dark:bg-[#121F1A] dark:border-[#1E332B] dark:text-[#98B3A7]">
                          <tr>
                            <th class="py-2 pr-3">Program</th>
                            <th class="py-2 pr-3">Called By</th>
                            <th class="py-2 pr-3">Subtasks</th>
                            <th class="py-2 pr-3">Roles</th>
                            <th class="py-2">Access</th>
                          </tr>
                        </thead>
                        <tbody class="divide-y divide-[#EEF4F1] dark:divide-[#1E332B]">
                          <tr v-for="p in columnDetail.programs" :key="`cp-row-${p.program_id}`" class="align-top">
                            <td class="py-2 pr-3">
                              <div class="flex flex-wrap items-center gap-1.5">
                                <button type="button" @click="openProgram(p.program_id)" class="font-semibold text-[#0A8F5C] hover:underline text-left">
                                  {{ p.program_name }}
                                </button>
                                <button
                                  type="button"
                                  @click="openProgram(p.program_id, { tab: 'sql' })"
                                  class="inline-flex items-center gap-0.5 rounded border border-[#C8E9D7] bg-[#ECF7F1] px-1.5 py-0.5 text-[10px] font-semibold text-[#077349] transition hover:bg-[#D4EFE0] dark:border-[#1E332B] dark:bg-[#173026] dark:text-[#72CA9B]"
                                  title="View SQL conversion"
                                >
                                  <Code2 class="h-2.5 w-2.5" />
                                  SQL
                                </button>
                              </div>
                              <div class="font-mono text-[10px] text-[#4B6359] dark:text-[#98B3A7]">
                                {{ p.program_file }}<span v-if="p.program_folder"> &bull; {{ p.program_folder }}</span>
                              </div>
                            </td>
                            <td class="py-2 pr-3">
                              <div v-if="!p.called_by?.length" class="text-[11px] text-[#94A3B8]">-</div>
                              <div v-else class="flex flex-wrap gap-1 max-w-[230px]">
                                <button
                                  v-for="caller in p.called_by.slice(0, 3)"
                                  :key="`cb-${p.program_id}-${caller.program_id}`"
                                  type="button"
                                  @click="openProgram(caller.program_id)"
                                  class="max-w-[160px] truncate rounded-full border border-indigo-200 bg-indigo-50 px-2 py-0.5 text-[10px] font-semibold text-indigo-700 hover:bg-indigo-100 dark:border-indigo-900/60 dark:bg-indigo-950/40 dark:text-indigo-300"
                                  :title="`${caller.program_name} (${caller.program_file})`"
                                >
                                  {{ caller.program_name }}
                                </button>
                                <span
                                  v-if="(p.called_by_count || 0) > 3"
                                  class="rounded-full bg-indigo-100 px-1.5 py-0.5 text-[9.5px] font-bold text-indigo-800 dark:bg-indigo-950/60 dark:text-indigo-300"
                                >
                                  +{{ p.called_by_count - 3 }}
                                </span>
                              </div>
                            </td>
                            <td class="py-2 pr-3 text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
                              <div class="font-semibold text-[#10221B] dark:text-[#EDF5F0]">{{ p.task_count }} task{{ p.task_count === 1 ? '' : 's' }}</div>
                              <div v-if="p.sample_tasks?.length" class="max-w-[240px] truncate text-[10px]" :title="p.sample_tasks.join(' | ')">
                                {{ p.sample_tasks.slice(0, 2).join(', ') }}
                              </div>
                            </td>
                            <td class="py-2 pr-3">
                              <div class="flex flex-wrap gap-1">
                                <span v-for="uk in p.usage_kinds" :key="`${p.program_id}-${uk}`" :class="colUsageKindBadgeClass(uk)">
                                  {{ colUsageKindLabel(uk) }}
                                </span>
                              </div>
                            </td>
                            <td class="py-2">
                              <span
                                class="rounded px-1.5 py-0.5 text-[10px] font-bold"
                                :class="p.access_mode === 'W'
                                  ? 'bg-amber-100 text-amber-800 dark:bg-amber-950/50 dark:text-amber-300'
                                  : 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300'"
                              >
                                {{ p.access_mode === 'W' ? 'WRITE' : 'READ' }}
                              </span>
                            </td>
                          </tr>
                        </tbody>
                      </table>
                    </div>
                  </template>

                  <template v-else>
                    <div class="flex flex-wrap items-center gap-2 text-xs">
                      <input
                        v-model="callerSearch"
                        type="text"
                        placeholder="Filter calling program, #ID, file, folder, or target..."
                        class="w-full sm:w-80 rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-1.5 focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#0B1411]"
                      />
                      <span class="ml-auto text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
                        Showing {{ filteredCallerPrograms.length }} of {{ columnDetail.caller_programs_total || 0 }}
                      </span>
                    </div>

                    <div v-if="!filteredCallerPrograms.length" class="text-xs text-[#4B6359] dark:text-[#98B3A7]">
                      No calling programs found for this column.
                    </div>
                    <div v-else class="overflow-x-auto max-h-[520px] overflow-y-auto">
                      <table class="w-full text-left text-xs">
                        <thead class="sticky top-0 bg-white border-b border-[#E2EDE7] text-[11px] text-[#4B6359] dark:bg-[#121F1A] dark:border-[#1E332B] dark:text-[#98B3A7]">
                          <tr>
                            <th class="py-2 pr-3">Calling Program</th>
                            <th class="py-2 pr-3">Calls Direct Program(s)</th>
                            <th class="py-2">Summary</th>
                          </tr>
                        </thead>
                        <tbody class="divide-y divide-[#EEF4F1] dark:divide-[#1E332B]">
                          <tr v-for="cp in filteredCallerPrograms" :key="`caller-row-${cp.program_id}`" class="align-top">
                            <td class="py-2 pr-3">
                              <div class="flex flex-wrap items-center gap-1.5">
                                <button type="button" @click="openProgram(cp.program_id)" class="font-semibold text-indigo-700 hover:underline text-left dark:text-indigo-300">
                                  {{ cp.program_name }}
                                </button>
                                <span
                                  v-if="cp.is_also_direct"
                                  class="rounded bg-purple-100 px-1.5 py-0.5 text-[9.5px] font-bold text-purple-700 dark:bg-purple-950/50 dark:text-purple-300"
                                >
                                  Also Direct
                                </span>
                                <button
                                  type="button"
                                  @click="openProgram(cp.program_id, { tab: 'sql' })"
                                  class="inline-flex items-center gap-0.5 rounded border border-[#C8E9D7] bg-[#ECF7F1] px-1.5 py-0.5 text-[10px] font-semibold text-[#077349] transition hover:bg-[#D4EFE0] dark:border-[#1E332B] dark:bg-[#173026] dark:text-[#72CA9B]"
                                  title="View SQL conversion"
                                >
                                  <Code2 class="h-2.5 w-2.5" />
                                  SQL
                                </button>
                              </div>
                              <div class="font-mono text-[10px] text-[#4B6359] dark:text-[#98B3A7]">
                                {{ cp.program_file }}<span v-if="cp.program_folder"> &bull; {{ cp.program_folder }}</span>
                              </div>
                            </td>
                            <td class="py-2 pr-3">
                              <div class="flex flex-wrap gap-1">
                                <button
                                  v-for="tgt in cp.called_programs"
                                  :key="`ct-${cp.program_id}-${tgt.program_id}`"
                                  type="button"
                                  @click="openProgram(tgt.program_id)"
                                  class="inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[10px] font-semibold transition"
                                  :class="tgt.access_mode === 'W'
                                    ? 'border-amber-200 bg-amber-50 text-amber-800 hover:bg-amber-100 dark:border-amber-900 dark:bg-amber-950/40 dark:text-amber-300'
                                    : 'border-purple-200 bg-purple-50 text-purple-700 hover:bg-purple-100 dark:border-purple-900/60 dark:bg-purple-950/40 dark:text-purple-300'"
                                >
                                  <span>{{ tgt.program_name }}</span>
                                  <span v-if="tgt.access_mode === 'W'" class="rounded bg-amber-200/80 px-1 text-[8.5px] font-bold dark:bg-amber-900/70">W</span>
                                </button>
                              </div>
                            </td>
                            <td class="py-2 whitespace-nowrap text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
                              <span class="font-semibold text-[#10221B] dark:text-[#EDF5F0]">{{ cp.called_count }}</span> direct
                              <span v-if="cp.called_write_count > 0" class="font-semibold text-amber-700 dark:text-amber-300"> &bull; {{ cp.called_write_count }} write</span>
                            </td>
                          </tr>
                        </tbody>
                      </table>
                    </div>
                  </template>
                </div>

                <div v-else-if="columnDetailTab === 'indexes'" class="space-y-3">
                  <div v-if="!columnDetail.indexes.length" class="text-xs text-[#4B6359] dark:text-[#98B3A7]">This column is not referenced by any index.</div>
                  <div v-else class="overflow-x-auto">
                    <table class="w-full text-left text-xs">
                      <thead class="border-b border-[#E2EDE7] text-[11px] text-[#4B6359] dark:border-[#1E332B] dark:text-[#98B3A7]">
                        <tr>
                          <th class="py-2 pr-3">Index Name</th>
                          <th class="py-2 pr-3">Role in Index</th>
                          <th class="py-2 pr-3">Source</th>
                          <th class="py-2 pr-3">Flags</th>
                          <th class="py-2">Key Columns</th>
                        </tr>
                      </thead>
                      <tbody class="divide-y divide-[#EEF4F1] dark:divide-[#1E332B]">
                        <tr v-for="idx in columnDetail.indexes" :key="`cidx-${idx.id}`" class="align-top">
                          <td class="py-2 pr-3 font-mono font-semibold text-[#10221B] dark:text-[#EDF5F0]">
                            <div>{{ idx.name }}</div>
                            <div v-if="idx.index_type" class="font-sans text-[10px] font-normal text-[#4B6359] dark:text-[#98B3A7]">{{ idx.index_type }}</div>
                          </td>
                          <td class="py-2 pr-3 text-[11px]">
                            <span
                              class="rounded px-1.5 py-0.5 text-[10px] font-bold"
                              :class="idx.column_role === 'key'
                                ? 'bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]'
                                : 'bg-blue-50 text-blue-700 dark:bg-blue-950/50 dark:text-blue-300'"
                            >
                              {{ idx.column_role === 'key' ? `Key #${idx.key_ordinal} ${idx.key_order}` : 'Included' }}
                            </span>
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
                            </div>
                          </td>
                          <td class="py-2 font-mono text-[11px] text-[#10221B] dark:text-[#EDF5F0]">
                            {{ (idx.columns || []).map(c => `${c.name}${c.order === 'DESC' ? ' DESC' : ''}`).join(', ') || '-' }}
                          </td>
                        </tr>
                      </tbody>
                    </table>
                  </div>
                </div>
              </div>
            </template>
          </div>
          <div v-else-if="loadingDetail" class="rounded-2xl border border-[#E2EDE7] bg-white p-10 text-center text-xs text-[#4B6359] dark:border-[#1E332B] dark:bg-[#121F1A]">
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
                  <!-- Gene - Dec, 25, 2026: open blast-radius impact checklist for this table -->
                  <button
                    type="button"
                    @click="impactTarget = { tableId: tableDetail.table.id, columnId: null, title: tableDetail.table.name }"
                    class="myflo-btn-secondary !py-1 !px-2 !text-[11px]"
                    title="Open blast-radius impact report for this table"
                  >
                    <AlertTriangle class="h-3 w-3 text-amber-600 dark:text-amber-400" />
                    <span>Impact</span>
                  </button>
                  <!-- Gene - Dec 22, 2026: Copy table name and shareable deep link -->
                  <button
                    type="button"
                    @click="copyText(tableDetail.table.name, 'Table name', 'tbl-name')"
                    class="myflo-btn-secondary !py-1 !px-2 !text-[11px]"
                    title="Copy table name"
                  >
                    <Check v-if="copiedKey === 'tbl-name'" class="h-3 w-3 text-[#0A8F5C]" />
                    <Copy v-else class="h-3 w-3" />
                    <span>Name</span>
                  </button>
                  <button
                    type="button"
                    @click="copyShareLink('tbl-link')"
                    class="myflo-btn-secondary !py-1 !px-2 !text-[11px]"
                    title="Copy shareable link to this table"
                  >
                    <Check v-if="copiedKey === 'tbl-link'" class="h-3 w-3 text-[#0A8F5C]" />
                    <Link v-else class="h-3 w-3" />
                    <span>Link</span>
                  </button>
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
                    @click="selectDetailTab(st.id)"
                  class="rounded-lg px-3 py-1.5 font-semibold transition"
                  :class="detailTab === st.id
                    ? 'bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]'
                    : 'text-[#4B6359] hover:bg-[#F6FAF8] dark:text-[#98B3A7] dark:hover:bg-[#172821]'"
                >
                  {{ st.label }}
                </button>
              </div>

              <!-- Gene - Dec 30, 2026: Cross-stack APIs, Playbook notes, and missing index pills on Table Detail -->
              <div
                v-if="hasTableCrossLinks"
                class="mt-2 flex flex-wrap items-center gap-1.5 rounded-xl border border-[#DCEAE2] bg-[#F8FCFA] px-3 py-2 text-[11px] dark:border-[#1E332B] dark:bg-[#0D1814]"
              >
                <button
                  v-for="mi in (tableCrossLinks.missing_indexes || []).slice(0, 3)"
                  :key="`tmi-${mi.db_column_name}`"
                  type="button"
                  @click="copyText(mi.ddl, 'CREATE INDEX SQL')"
                  class="inline-flex items-center gap-1 rounded-full border border-amber-300 bg-amber-50 px-2.5 py-0.5 font-mono text-[10px] font-bold text-amber-800 hover:bg-amber-100 dark:border-amber-800 dark:bg-amber-950/50 dark:text-amber-300"
                  :title="`Click to copy: ${mi.ddl}`"
                >
                  <AlertTriangle class="h-2.5 w-2.5" />
                  <span>Missing Index: {{ mi.column_name }}</span>
                </button>
                <RouterLink
                  v-for="ep in (tableCrossLinks.api_endpoints || []).slice(0, 4)"
                  :key="`tep-${ep.id}`"
                  :to="{ path: '/studio/api-catalog', query: { endpoint: String(ep.id) } }"
                  class="inline-flex items-center gap-1 rounded-full border border-emerald-200 bg-white px-2.5 py-0.5 font-mono text-[10px] font-semibold text-emerald-800 hover:bg-emerald-50 dark:border-emerald-900/60 dark:bg-[#121F1A] dark:text-emerald-300"
                >
                  <span class="font-bold">{{ ep.http_method }}</span>
                  <span>{{ ep.route }}</span>
                </RouterLink>
                <RouterLink
                  v-for="pb in (tableCrossLinks.playbook || []).slice(0, 3)"
                  :key="`tpb-${pb.id}`"
                  :to="{ path: '/studio/dev-playbook', query: { q: pb.title } }"
                  class="inline-flex items-center gap-1 rounded-full border border-teal-200 bg-white px-2.5 py-0.5 text-[10px] font-semibold text-teal-800 hover:bg-teal-50 dark:border-teal-900/60 dark:bg-[#121F1A] dark:text-teal-300"
                >
                  <span>Playbook: {{ pb.title }}</span>
                </RouterLink>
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
                        <th class="py-2 pr-3">Connected Tables</th>
                        <th class="py-2">Programs</th>
                      </tr>
                    </thead>
                    <tbody class="divide-y divide-[#EEF4F1] dark:divide-[#1E332B]">
                      <tr v-for="col in filteredColumns" :key="col.id" class="align-top hover:bg-[#F8FCFA] dark:hover:bg-[#172821]/60">
                        <td class="py-2 pr-2 font-mono text-[11px] text-[#4B6359] dark:text-[#98B3A7]">{{ col.ordinal }}</td>
                        <td class="py-2 pr-3">
                          <button
                            type="button"
                            @click="selectColumn(tableDetail.table.id, col.id)"
                            class="text-left font-mono font-semibold text-[#0A8F5C] hover:underline"
                          >
                            {{ col.name }}
                          </button>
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
                        <td class="py-2 pr-3">
                          <div v-if="!col.outgoing_links.length && !col.incoming_links.length" class="text-[11px] text-[#94A3B8]">-</div>
                          <div v-else class="flex flex-wrap gap-1">
                            <button
                              v-for="lnk in col.outgoing_links.slice(0, 4)"
                              :key="`out-${lnk.link_id}`"
                              type="button"
                              @click="jumpToColumnOrTable(lnk.table_id, lnk.column_id)"
                              class="rounded-full border border-[#C8E9D7] bg-[#ECF7F1] px-2 py-0.5 font-mono text-[10px] text-[#077349] hover:bg-[#D4EFE0] dark:border-[#1E332B] dark:bg-[#173026] dark:text-[#72CA9B]"
                              :title="`${lnk.program_count} programs (${lnk.confidence})`"
                            >
                              &rarr; {{ lnk.table }}.{{ lnk.column }}
                            </button>
                            <button
                              v-for="lnk in col.incoming_links.slice(0, 4)"
                              :key="`in-${lnk.link_id}`"
                              type="button"
                              @click="jumpToColumnOrTable(lnk.table_id, lnk.column_id)"
                              class="rounded-full border border-blue-200 bg-blue-50 px-2 py-0.5 font-mono text-[10px] text-blue-700 hover:bg-blue-100 dark:border-blue-900/60 dark:bg-blue-950/40 dark:text-blue-300"
                              :title="`${lnk.program_count} programs (${lnk.confidence})`"
                            >
                              &larr; {{ lnk.table }}.{{ lnk.column }}
                            </button>
                            <button
                              v-if="col.outgoing_links.length + col.incoming_links.length > 8"
                              type="button"
                              @click="selectColumn(tableDetail.table.id, col.id, { tab: 'connections' })"
                              class="text-[10px] font-semibold text-[#0A8F5C] underline px-1"
                            >
                              +{{ col.outgoing_links.length + col.incoming_links.length - 8 }} more
                            </button>
                          </div>
                        </td>
                        <td class="py-2 whitespace-nowrap">
                          <button
                            v-if="(col.program_usage_count || 0) > 0"
                            type="button"
                            @click="selectColumn(tableDetail.table.id, col.id, { tab: 'programs' })"
                            class="inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-semibold transition"
                            :class="(col.write_program_count || 0) > 0
                              ? 'bg-amber-100 text-amber-800 hover:bg-amber-200 dark:bg-amber-950/50 dark:text-amber-300'
                              : 'bg-purple-50 text-purple-700 hover:bg-purple-100 dark:bg-purple-950/40 dark:text-purple-300'"
                          >
                            {{ col.program_usage_count }} prog{{ col.program_usage_count === 1 ? '' : 's' }}
                            <span v-if="(col.write_program_count || 0) > 0" class="text-[9px] font-bold">({{ col.write_program_count }}W)</span>
                          </button>
                          <span v-else class="text-[11px] text-[#94A3B8]">-</span>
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
                          <td class="py-2 pr-2 font-mono font-semibold">
                            <button type="button" @click="jumpToColumnOrTable(l.from_table_id, l.from_column_id)" class="text-[#10221B] hover:text-[#0A8F5C] hover:underline dark:text-[#EDF5F0]">
                              {{ l.from_column }}
                            </button>
                          </td>
                          <td class="py-2 pr-2">
                            <button type="button" @click="jumpToColumnOrTable(l.to_table_id, l.to_column_id)" class="font-mono text-[#0A8F5C] hover:underline font-semibold">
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
                            <button type="button" @click="jumpToColumnOrTable(l.from_table_id, l.from_column_id)" class="font-mono text-blue-700 dark:text-blue-300 hover:underline font-semibold">
                              {{ l.from_table }}.{{ l.from_column }}
                            </button>
                          </td>
                          <td class="py-2 pr-2 font-mono font-semibold">
                            <button type="button" @click="jumpToColumnOrTable(l.to_table_id, l.to_column_id)" class="text-[#10221B] hover:text-[#0A8F5C] hover:underline dark:text-[#EDF5F0]">
                              {{ l.to_column }}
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
                          <!-- Gene - Dec, 19, 2026: add quick View SQL button on table usages -->
                          <div class="flex flex-wrap items-center gap-1.5">
                            <button type="button" @click="openProgram(u.program_id)" class="font-semibold text-[#0A8F5C] hover:underline text-left">
                              {{ u.program_name }}
                            </button>
                            <button
                              type="button"
                              @click="openProgram(u.program_id, { tab: 'sql' })"
                              class="inline-flex items-center gap-0.5 rounded border border-[#C8E9D7] bg-[#ECF7F1] px-1.5 py-0.5 text-[10px] font-semibold text-[#077349] transition hover:bg-[#D4EFE0] dark:border-[#1E332B] dark:bg-[#173026] dark:text-[#72CA9B]"
                              title="View SQL conversion"
                            >
                              <Code2 class="h-2.5 w-2.5" />
                              SQL
                            </button>
                          </div>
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
          <div class="relative w-full sm:w-64">
            <input
              ref="linkSearchRef"
              v-model="linkFilters.q"
              @input="debouncedLoadLinks"
              type="text"
              placeholder="Search table, column, or FK name..."
              class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-1.5 pr-7 dark:border-[#1E332B] dark:bg-[#0B1411]"
            />
            <button
              v-if="linkFilters.q"
              type="button"
              @click="linkFilters.q = ''; linkPage = 1; loadLinks()"
              aria-label="Clear link search"
              class="absolute right-2 top-1/2 -translate-y-1/2 rounded p-0.5 text-[#5D7A6E] hover:bg-[#E2EDE7] dark:text-[#98B3A7] dark:hover:bg-[#1E332B]"
            >
              <X class="h-3.5 w-3.5" />
            </button>
          </div>
          <div class="relative w-full sm:w-56">
            <input
              v-model="linkFilters.program"
              @input="debouncedLoadLinks"
              type="text"
              placeholder="Filter by program name / Prg_ID..."
              class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-1.5 pr-7 dark:border-[#1E332B] dark:bg-[#0B1411]"
            />
            <button
              v-if="linkFilters.program"
              type="button"
              @click="linkFilters.program = ''; linkPage = 1; loadLinks()"
              aria-label="Clear program filter"
              class="absolute right-2 top-1/2 -translate-y-1/2 rounded p-0.5 text-[#5D7A6E] hover:bg-[#E2EDE7] dark:text-[#98B3A7] dark:hover:bg-[#1E332B]"
            >
              <X class="h-3.5 w-3.5" />
            </button>
          </div>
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

      <!-- TAB 3A: Programs Card Grid -->
      <div v-if="mainTab === 'programs' && programViewMode === 'grid'" class="space-y-4">
        <div class="rounded-2xl border border-[#E2EDE7] bg-white p-4 space-y-3 text-xs dark:border-[#1E332B] dark:bg-[#121F1A]">
          <div class="flex flex-wrap items-center gap-2.5">
            <div class="relative w-full sm:w-80">
              <input
                ref="programGridSearchRef"
                v-model="programFilters.q"
                @input="debouncedLoadPrograms"
                type="text"
                placeholder="Search program name, Prg_ID, folder, or table name..."
                class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 pr-7 focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#0B1411]"
              />
              <button
                v-if="programFilters.q"
                type="button"
                @click="programFilters.q = ''; resetProgramPageAndLoad()"
                aria-label="Clear program search"
                class="absolute right-2 top-1/2 -translate-y-1/2 rounded p-0.5 text-[#5D7A6E] hover:bg-[#E2EDE7] dark:text-[#98B3A7] dark:hover:bg-[#1E332B]"
              >
                <X class="h-3.5 w-3.5" />
              </button>
            </div>
            <button
              type="button"
              @click="programFilters.has_tables = programFilters.has_tables === 'yes' ? 'all' : 'yes'; resetProgramPageAndLoad()"
              class="rounded-full px-3 py-1 text-[11px] font-semibold border transition"
              :class="programFilters.has_tables === 'yes'
                ? 'border-[#0A8F5C] bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]'
                : 'border-[#DCEAE2] text-[#4B6359] dark:border-[#1E332B] dark:text-[#98B3A7]'"
            >
              Uses Tables
            </button>
            <button
              type="button"
              @click="programFilters.has_calls = programFilters.has_calls === 'yes' ? 'all' : 'yes'; resetProgramPageAndLoad()"
              class="rounded-full px-3 py-1 text-[11px] font-semibold border transition"
              :class="programFilters.has_calls === 'yes'
                ? 'border-purple-500 bg-purple-50 text-purple-700 dark:bg-purple-950/40 dark:text-purple-300'
                : 'border-[#DCEAE2] text-[#4B6359] dark:border-[#1E332B] dark:text-[#98B3A7]'"
            >
              Links Programs
            </button>
            <button
              type="button"
              @click="programFilters.write_only = programFilters.write_only === 'yes' ? 'all' : 'yes'; resetProgramPageAndLoad()"
              class="rounded-full px-3 py-1 text-[11px] font-semibold border transition"
              :class="programFilters.write_only === 'yes'
                ? 'border-amber-500 bg-amber-50 text-amber-800 dark:bg-amber-950/40 dark:text-amber-300'
                : 'border-[#DCEAE2] text-[#4B6359] dark:border-[#1E332B] dark:text-[#98B3A7]'"
            >
              Writes to DB
            </button>
            <!-- Gene - Dec, 19, 2026: filter programs with generated SQL -->
            <button
              type="button"
              @click="programFilters.has_sql = programFilters.has_sql === 'yes' ? 'all' : 'yes'; resetProgramPageAndLoad()"
              class="rounded-full px-3 py-1 text-[11px] font-semibold border transition"
              :class="programFilters.has_sql === 'yes'
                ? 'border-sky-500 bg-sky-50 text-sky-700 dark:bg-sky-950/40 dark:text-sky-300'
                : 'border-[#DCEAE2] text-[#4B6359] dark:border-[#1E332B] dark:text-[#98B3A7]'"
            >
              Has SQL
            </button>
            <span class="ml-auto text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
              {{ programsTotal.toLocaleString() }} program{{ programsTotal === 1 ? '' : 's' }}
            </span>
          </div>
          <div class="grid grid-cols-1 gap-2 sm:grid-cols-3">
            <select v-model="programFilters.folder" @change="resetProgramPageAndLoad" class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-1.5 text-[11px] dark:border-[#1E332B] dark:bg-[#0B1411]">
              <option value="">All Folders</option>
              <option v-for="f in facets.program_folders" :key="f.raw || '__root__'" :value="f.raw || '__root__'">{{ f.name }} ({{ f.count }})</option>
            </select>
            <select v-model="programFilters.task_type" @change="resetProgramPageAndLoad" class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-1.5 text-[11px] dark:border-[#1E332B] dark:bg-[#0B1411]">
              <option value="all">All Task Types</option>
              <option value="B">Batch (B)</option>
              <option value="O">Online (O)</option>
              <option value="R">Rich Client (R)</option>
              <option value="W">Browser (W)</option>
            </select>
            <select v-model="programFilters.sort" @change="resetProgramPageAndLoad" class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-1.5 text-[11px] dark:border-[#1E332B] dark:bg-[#0B1411]">
              <option value="id">Program ID</option>
              <option value="sql">Most SQL Tasks</option>
              <option value="tables">Most Tables</option>
              <option value="calls">Most Program Calls</option>
              <option value="links">Most Column Links</option>
              <option value="name">Name (A-Z)</option>
            </select>
          </div>
        </div>

        <div v-if="loadingPrograms" class="rounded-2xl border border-[#E2EDE7] bg-white p-10 text-center text-xs text-[#4B6359] dark:border-[#1E332B] dark:bg-[#121F1A]">
          Loading programs...
        </div>
        <div v-else-if="!programsList.length" class="rounded-2xl border border-[#E2EDE7] bg-white p-10 text-center text-xs text-[#4B6359] dark:border-[#1E332B] dark:bg-[#121F1A]">
          No programs match the current filter.
        </div>
        <div v-else class="grid grid-cols-1 gap-3.5 md:grid-cols-2 xl:grid-cols-3">
          <div
            v-for="p in programsList"
            :key="`pcard-${p.program_id}`"
            @click="selectProgram(p.program_id, { openDrawer: true })"
            class="cursor-pointer rounded-2xl border bg-white p-4 space-y-3 transition hover:border-[#0A8F5C] hover:shadow-md dark:bg-[#121F1A]"
            :class="selectedProgramId === p.program_id && programDrawerOpen
              ? 'border-[#0A8F5C] ring-2 ring-[#0A8F5C]/20'
              : 'border-[#E2EDE7] dark:border-[#1E332B]'"
          >
            <div class="flex items-start justify-between gap-2">
              <div class="min-w-0">
                <h3 class="truncate text-sm font-extrabold text-[#10221B] dark:text-[#EDF5F0]">{{ p.name }}</h3>
                <p class="truncate text-[10px] text-[#4B6359] dark:text-[#98B3A7]">
                  <span class="font-mono">{{ p.filename }}</span><span v-if="p.folder_name"> &bull; {{ p.folder_name }}</span>
                </p>
              </div>
              <div class="flex shrink-0 items-center gap-1">
                <!-- Gene - Dec, 19, 2026: open card directly on SQL tab -->
                <button
                  type="button"
                  @click.stop="selectProgram(p.program_id, { openDrawer: true, tab: 'sql' })"
                  class="inline-flex items-center gap-1 rounded border border-sky-200 bg-sky-50 px-1.5 py-0.5 text-[10px] font-semibold text-sky-700 transition hover:bg-sky-100 dark:border-sky-900/60 dark:bg-sky-950/40 dark:text-sky-300"
                  title="View SQL conversion"
                >
                  <Code2 class="h-3 w-3" />
                  <span>{{ p.sql_task_count > 0 ? `SQL (${p.sql_task_count})` : 'View SQL' }}</span>
                </button>
                <span v-if="p.task_type" class="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-bold text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                  {{ taskTypeLabel(p.task_type) }}
                </span>
              </div>
            </div>

            <div class="grid grid-cols-4 gap-1.5 text-center text-[10px]">
              <div class="rounded-lg bg-[#F6FAF8] py-1.5 dark:bg-[#0D1714]">
                <div class="font-bold text-[#077349] dark:text-[#72CA9B]">{{ p.table_count }}</div>
                <div class="text-[#4B6359] dark:text-[#98B3A7]">Tables</div>
              </div>
              <div class="rounded-lg bg-[#F6FAF8] py-1.5 dark:bg-[#0D1714]">
                <div class="font-bold text-[#10221B] dark:text-[#EDF5F0]">{{ p.link_count }}</div>
                <div class="text-[#4B6359] dark:text-[#98B3A7]">Col Links</div>
              </div>
              <div class="rounded-lg bg-[#F6FAF8] py-1.5 dark:bg-[#0D1714]">
                <div class="font-bold text-purple-700 dark:text-purple-300">{{ p.outgoing_call_count }}</div>
                <div class="text-[#4B6359] dark:text-[#98B3A7]">Calls</div>
              </div>
              <div class="rounded-lg bg-[#F6FAF8] py-1.5 dark:bg-[#0D1714]">
                <div class="font-bold text-blue-700 dark:text-blue-300">{{ p.incoming_call_count }}</div>
                <div class="text-[#4B6359] dark:text-[#98B3A7]">Called By</div>
              </div>
            </div>

            <div v-if="p.connected_tables?.length" class="space-y-1">
              <div class="text-[10px] font-semibold uppercase tracking-wide text-[#4B6359] dark:text-[#98B3A7]">Linked Tables</div>
              <div class="flex flex-wrap gap-1">
                <button
                  v-for="ct in p.connected_tables"
                  :key="`${p.program_id}-ct-${ct.table_id}`"
                  type="button"
                  @click.stop="jumpToTable(ct.table_id)"
                  class="rounded-full px-2 py-0.5 font-mono text-[10px] border transition"
                  :class="ct.access_mode === 'W'
                    ? 'border-amber-200 bg-amber-50 text-amber-800 hover:bg-amber-100 dark:border-amber-900 dark:bg-amber-950/40 dark:text-amber-300'
                    : 'border-[#C8E9D7] bg-[#ECF7F1] text-[#077349] hover:bg-[#D4EFE0] dark:border-[#1E332B] dark:bg-[#173026] dark:text-[#72CA9B]'"
                >
                  {{ ct.table_name }}
                </button>
              </div>
            </div>

            <div v-if="p.connected_programs?.length" class="space-y-1 pt-0.5 border-t border-[#EEF4F1] dark:border-[#1E332B]">
              <div class="text-[10px] font-semibold uppercase tracking-wide text-[#4B6359] dark:text-[#98B3A7]">Linked Programs</div>
              <div class="flex flex-wrap gap-1">
                <button
                  v-for="cp in p.connected_programs"
                  :key="`${p.program_id}-cp-${cp.program_id}-${cp.direction}`"
                  type="button"
                  @click.stop="selectProgram(cp.program_id, { openDrawer: true })"
                  class="rounded-full px-2 py-0.5 text-[10px] border transition truncate max-w-[190px]"
                  :class="cp.direction === 'in'
                    ? 'border-blue-200 bg-blue-50 text-blue-700 hover:bg-blue-100 dark:border-blue-900/60 dark:bg-blue-950/40 dark:text-blue-300'
                    : 'border-purple-200 bg-purple-50 text-purple-700 hover:bg-purple-100 dark:border-purple-900/60 dark:bg-purple-950/40 dark:text-purple-300'"
                >
                  {{ cp.direction === 'in' ? '←' : (cp.direction === 'self' ? '↻' : '→') }} {{ cp.program_name }}
                </button>
              </div>
            </div>
            <div v-else-if="!p.connected_tables?.length" class="text-[10px] text-[#94A3B8]">No table or program links detected.</div>
          </div>
        </div>

        <div class="flex items-center justify-between rounded-2xl border border-[#E2EDE7] bg-white px-4 py-2.5 text-xs dark:border-[#1E332B] dark:bg-[#121F1A]">
          <button
            type="button"
            :disabled="programPage <= 1"
            @click="programPage -= 1; loadPrograms()"
            class="myflo-btn-secondary !py-1 !px-3 !text-xs disabled:opacity-40"
          >
            Prev
          </button>
          <!-- <span class="text-[#4B6359] dark:text-[#98B3A7]">
            Page {{ programPage }} / {{ Math.max(1, Math.ceil(programsTotal / 40)) }} ({{ programsTotal.toLocaleString() }} programs)
          </span>
          <button
            type="button"
            :disabled="programPage * 40 >= programsTotal"
            @click="programPage += 1; loadPrograms()"
            class="myflo-btn-secondary !py-1 !px-3 !text-xs disabled:opacity-40"
          >
            Next
          </button> -->
          <!-- Gene - Dec, 22, 2026: use shared page size constant for program card grid -->
          <span class="text-[#4B6359] dark:text-[#98B3A7]">
            Page {{ programPage }} / {{ Math.max(1, Math.ceil(programsTotal / PROGRAM_PAGE_SIZE)) }} ({{ programsTotal.toLocaleString() }} programs)
          </span>
          <button
            type="button"
            :disabled="programPage * PROGRAM_PAGE_SIZE >= programsTotal"
            @click="programPage += 1; loadPrograms()"
            class="myflo-btn-secondary !py-1 !px-3 !text-xs disabled:opacity-40"
          >
            Next
          </button>
        </div>
      </div>

      <!-- TAB 3B: Programs Full Map -->
      <div v-if="mainTab === 'programs' && programViewMode === 'map'" class="space-y-4">
        <div class="flex flex-wrap items-center gap-3 rounded-2xl border border-[#E2EDE7] bg-white p-4 text-xs dark:border-[#1E332B] dark:bg-[#121F1A]">
          <div class="relative w-full sm:w-56">
            <input
              ref="programMapSearchRef"
              v-model="programFilters.q"
              @input="debouncedLoadPrograms"
              type="text"
              placeholder="Filter programs in dropdown..."
              class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 pr-7 focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#0B1411]"
            />
            <button
              v-if="programFilters.q"
              type="button"
              @click="programFilters.q = ''; resetProgramPageAndLoad()"
              aria-label="Clear program search"
              class="absolute right-2 top-1/2 -translate-y-1/2 rounded p-0.5 text-[#5D7A6E] hover:bg-[#E2EDE7] dark:text-[#98B3A7] dark:hover:bg-[#1E332B]"
            >
              <X class="h-3.5 w-3.5" />
            </button>
          </div>
          <select
            :value="selectedProgramId || ''"
            @change="selectProgram(Number($event.target.value))"
            class="min-w-[240px] rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 font-semibold dark:border-[#1E332B] dark:bg-[#0B1411]"
          >
            <option v-for="p in programsList" :key="`popt-${p.program_id}`" :value="p.program_id">
              {{ p.name }} ({{ p.table_count }} tbl, {{ p.outgoing_call_count + p.incoming_call_count }} calls)
            </option>
          </select>
          <div v-if="programDetail" class="flex flex-wrap items-center gap-2 ml-auto text-[11px]">
            <span class="rounded-full bg-[#ECF7F1] px-2.5 py-0.5 font-semibold text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]">
              {{ programDetail.table_summary.length }} tables
            </span>
            <span class="rounded-full bg-purple-50 px-2.5 py-0.5 font-semibold text-purple-700 dark:bg-purple-950/40 dark:text-purple-300">
              {{ programDetail.outgoing_calls.length }} calls
            </span>
            <span class="rounded-full bg-blue-50 px-2.5 py-0.5 font-semibold text-blue-700 dark:bg-blue-950/40 dark:text-blue-300">
              {{ programDetail.incoming_calls.length }} called by
            </span>
            <!-- Gene - Dec, 19, 2026: jump straight to SQL tab from full map toolbar -->
            <button
              type="button"
              @click="setProgramViewMode('split'); selectProgramDetailTab('sql')"
              class="inline-flex items-center gap-1 rounded-lg border border-sky-200 bg-sky-50 px-2.5 py-1 text-[11px] font-semibold text-sky-700 transition hover:bg-sky-100 dark:border-sky-900/60 dark:bg-sky-950/40 dark:text-sky-300"
            >
              <!-- Gene - Dec, 22, 2026: route through setProgramViewMode so paged state resets cleanly -->
              <!-- Previous handler: programViewMode = 'split'; selectProgramDetailTab('sql') -->
              <Code2 class="h-3.5 w-3.5" />
              View SQL{{ programDetail.sql_summary ? ` (${programDetail.sql_summary.sql_tasks})` : '' }}
            </button>
            <button
              type="button"
              @click="setProgramViewMode('split'); programDetailTab = 'tables'"
              class="myflo-btn-secondary !py-1 !px-2.5 !text-[11px]"
            >
              <!-- Gene - Dec, 22, 2026: route through setProgramViewMode so paged state resets cleanly -->
              <!-- Previous handler: programViewMode = 'split'; programDetailTab = 'tables' -->
              Inspect Program Details
            </button>
          </div>
        </div>

        <div class="rounded-2xl border border-[#E2EDE7] bg-white p-4 dark:border-[#1E332B] dark:bg-[#121F1A]">
          <ProgramGraphCanvas
            :graph="programGraph"
            :loading="loadingProgramGraph"
            :scope="programGraphScope"
            :expanded="true"
            @update:scope="programGraphScope = $event; loadProgramGraph(selectedProgramId)"
            @select-table="jumpToTable"
            @select-program="selectProgram"
          />
        </div>

        <div v-if="programDetail" class="grid grid-cols-1 gap-4 lg:grid-cols-3">
          <div class="rounded-2xl border border-[#E2EDE7] bg-white p-4 space-y-2.5 dark:border-[#1E332B] dark:bg-[#121F1A]">
            <h3 class="text-xs font-bold uppercase tracking-wide text-[#077349] dark:text-[#72CA9B]">
              Linked Tables ({{ programDetail.table_summary.length }})
            </h3>
            <div v-if="!programDetail.table_summary.length" class="text-xs text-[#4B6359]">No tables used.</div>
            <div v-else class="space-y-1.5 max-h-[340px] overflow-y-auto">
              <div v-for="ts in programDetail.table_summary" :key="`pmt-${ts.table_id}`" class="flex items-center justify-between gap-2 rounded-xl border border-[#E2EDE7] bg-[#F8FCFA] px-3 py-2 text-xs dark:border-[#1E332B] dark:bg-[#0D1714]">
                <button type="button" @click="jumpToTable(ts.table_id)" class="truncate font-mono font-bold text-[#0A8F5C] hover:underline">{{ ts.table_name }}</button>
                <span class="rounded px-1.5 py-0.5 text-[9px] font-bold shrink-0" :class="ts.has_write ? 'bg-amber-100 text-amber-800 dark:bg-amber-950/50 dark:text-amber-300' : 'bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]'">
                  {{ ts.has_write ? 'WRITE' : 'READ' }}
                </span>
              </div>
            </div>
          </div>
          <div class="rounded-2xl border border-[#E2EDE7] bg-white p-4 space-y-2.5 dark:border-[#1E332B] dark:bg-[#121F1A]">
            <h3 class="text-xs font-bold uppercase tracking-wide text-purple-700 dark:text-purple-300">
              Calls Programs ({{ programDetail.outgoing_calls.length }})
            </h3>
            <div v-if="!programDetail.outgoing_calls.length" class="text-xs text-[#4B6359]">Does not call other programs.</div>
            <div v-else class="space-y-1.5 max-h-[340px] overflow-y-auto">
              <div v-for="(c, idx) in programDetail.outgoing_calls" :key="`pmo-${idx}`" class="rounded-xl border border-[#E2EDE7] bg-[#F8FCFA] px-3 py-2 text-xs dark:border-[#1E332B] dark:bg-[#0D1714]">
                <button type="button" @click="selectProgram(c.program_id)" class="font-bold text-purple-700 dark:text-purple-300 hover:underline text-left">&rarr; {{ c.program_name }}</button>
                <div class="text-[10px] text-[#4B6359] dark:text-[#98B3A7] truncate">{{ callKindLabel(c.call_kind) }} &bull; {{ c.task_path }}</div>
              </div>
            </div>
          </div>
          <div class="rounded-2xl border border-[#E2EDE7] bg-white p-4 space-y-2.5 dark:border-[#1E332B] dark:bg-[#121F1A]">
            <h3 class="text-xs font-bold uppercase tracking-wide text-blue-700 dark:text-blue-300">
              Called By Programs ({{ programDetail.incoming_calls.length }})
            </h3>
            <div v-if="!programDetail.incoming_calls.length" class="text-xs text-[#4B6359]">No callers found.</div>
            <div v-else class="space-y-1.5 max-h-[340px] overflow-y-auto">
              <div v-for="(c, idx) in programDetail.incoming_calls" :key="`pmi-${idx}`" class="rounded-xl border border-[#E2EDE7] bg-[#F8FCFA] px-3 py-2 text-xs dark:border-[#1E332B] dark:bg-[#0D1714]">
                <button type="button" @click="selectProgram(c.program_id)" class="font-bold text-blue-700 dark:text-blue-300 hover:underline text-left">&larr; {{ c.program_name }}</button>
                <div class="text-[10px] text-[#4B6359] dark:text-[#98B3A7] truncate">{{ callKindLabel(c.call_kind) }} &bull; {{ c.task_path }}</div>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- TAB 3C: Programs Split List (+ shared Slide-Over Drawer for Card Grid) -->
      <div v-show="mainTab === 'programs' && (programViewMode === 'split' || (programViewMode === 'grid' && programDrawerOpen))" class="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <div v-show="programViewMode === 'split'" class="lg:col-span-4 space-y-3">
          <div class="rounded-2xl border border-[#E2EDE7] bg-white p-3.5 space-y-2.5 text-xs dark:border-[#1E332B] dark:bg-[#121F1A]">
            <div class="relative">
              <input
                ref="programSearchRef"
                v-model="programFilters.q"
                @input="debouncedLoadPrograms"
                type="text"
                placeholder="Search program name, Prg_ID, folder, or table..."
                class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 pr-7 focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#0B1411]"
              />
              <button
                v-if="programFilters.q"
                type="button"
                @click="programFilters.q = ''; resetProgramPageAndLoad()"
                aria-label="Clear program search"
                class="absolute right-2 top-1/2 -translate-y-1/2 rounded p-0.5 text-[#5D7A6E] hover:bg-[#E2EDE7] dark:text-[#98B3A7] dark:hover:bg-[#1E332B]"
              >
                <X class="h-3.5 w-3.5" />
              </button>
            </div>
            <div class="flex flex-wrap gap-1.5">
              <button
                type="button"
                @click="programFilters.has_tables = programFilters.has_tables === 'yes' ? 'all' : 'yes'; resetProgramPageAndLoad()"
                class="rounded-full px-2.5 py-0.5 text-[11px] font-semibold border transition"
                :class="programFilters.has_tables === 'yes'
                  ? 'border-[#0A8F5C] bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]'
                  : 'border-[#DCEAE2] text-[#4B6359] dark:border-[#1E332B] dark:text-[#98B3A7]'"
              >
                Uses Tables
              </button>
              <button
                type="button"
                @click="programFilters.has_calls = programFilters.has_calls === 'yes' ? 'all' : 'yes'; resetProgramPageAndLoad()"
                class="rounded-full px-2.5 py-0.5 text-[11px] font-semibold border transition"
                :class="programFilters.has_calls === 'yes'
                  ? 'border-purple-500 bg-purple-50 text-purple-700 dark:bg-purple-950/40 dark:text-purple-300'
                  : 'border-[#DCEAE2] text-[#4B6359] dark:border-[#1E332B] dark:text-[#98B3A7]'"
              >
                Links Programs
              </button>
              <button
                type="button"
                @click="programFilters.write_only = programFilters.write_only === 'yes' ? 'all' : 'yes'; resetProgramPageAndLoad()"
                class="rounded-full px-2.5 py-0.5 text-[11px] font-semibold border transition"
                :class="programFilters.write_only === 'yes'
                  ? 'border-amber-500 bg-amber-50 text-amber-800 dark:bg-amber-950/40 dark:text-amber-300'
                  : 'border-[#DCEAE2] text-[#4B6359] dark:border-[#1E332B] dark:text-[#98B3A7]'"
              >
                Writes DB
              </button>
              <!-- Gene - Dec, 19, 2026: filter split list to programs with SQL tasks -->
              <button
                type="button"
                @click="programFilters.has_sql = programFilters.has_sql === 'yes' ? 'all' : 'yes'; resetProgramPageAndLoad()"
                class="rounded-full px-2.5 py-0.5 text-[11px] font-semibold border transition"
                :class="programFilters.has_sql === 'yes'
                  ? 'border-sky-500 bg-sky-50 text-sky-700 dark:bg-sky-950/40 dark:text-sky-300'
                  : 'border-[#DCEAE2] text-[#4B6359] dark:border-[#1E332B] dark:text-[#98B3A7]'"
              >
                Has SQL
              </button>
            </div>
            <div class="grid grid-cols-2 gap-2">
              <select v-model="programFilters.folder" @change="resetProgramPageAndLoad" class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2 py-1.5 text-[11px] dark:border-[#1E332B] dark:bg-[#0B1411]">
                <option value="">All Folders</option>
                <option v-for="f in facets.program_folders" :key="f.raw || '__root__'" :value="f.raw || '__root__'">{{ f.name }} ({{ f.count }})</option>
              </select>
              <select v-model="programFilters.task_type" @change="resetProgramPageAndLoad" class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2 py-1.5 text-[11px] dark:border-[#1E332B] dark:bg-[#0B1411]">
                <option value="all">All Types</option>
                <option value="B">Batch (B)</option>
                <option value="O">Online (O)</option>
                <option value="R">Rich Client (R)</option>
                <option value="W">Browser (W)</option>
              </select>
            </div>
            <select v-model="programFilters.sort" @change="resetProgramPageAndLoad" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2 py-1.5 text-[11px] dark:border-[#1E332B] dark:bg-[#0B1411]">
              <option value="id">Sort: Program ID</option>
              <option value="sql">Sort: Most SQL Tasks</option>
              <option value="tables">Sort: Most Tables</option>
              <option value="calls">Sort: Most Program Calls</option>
              <option value="links">Sort: Most Column Links</option>
              <option value="name">Sort: Name (A-Z)</option>
            </select>
          </div>

          <div class="rounded-2xl border border-[#E2EDE7] bg-white overflow-hidden dark:border-[#1E332B] dark:bg-[#121F1A]">
            <div class="flex items-center justify-between border-b border-[#E2EDE7] px-3.5 py-2 text-[11px] text-[#4B6359] dark:border-[#1E332B] dark:text-[#98B3A7]">
              <span>{{ programsTotal.toLocaleString() }} program{{ programsTotal === 1 ? '' : 's' }}</span>
              <!-- <span>Page {{ programPage }} / {{ Math.max(1, Math.ceil(programsTotal / 40)) }}</span> -->
              <!-- Gene - Dec, 22, 2026: show loaded count instead of page number in split list -->
              <span v-if="programsTotal > 0">
                {{ hasMorePrograms ? `${programsList.length.toLocaleString()} / ${programsTotal.toLocaleString()}` : 'All shown' }}
              </span>
            </div>
            <div v-if="loadingPrograms" class="p-6 text-center text-xs text-[#4B6359]">Loading programs...</div>
            <div v-else-if="!programsList.length" class="p-6 text-center text-xs text-[#4B6359]">No programs match the current filter.</div>
            <!-- <div v-else class="divide-y divide-[#EEF4F1] max-h-[580px] overflow-y-auto dark:divide-[#1E332B]"> -->
            <!-- Gene - Dec, 22, 2026: lazy-load more programs on scroll -->
            <div
              v-else
              ref="programListScrollRef"
              @scroll.passive="handleProgramListScroll"
              class="divide-y divide-[#EEF4F1] max-h-[640px] overflow-y-auto dark:divide-[#1E332B]"
            >
              <button
                v-for="p in programsList"
                :key="p.program_id"
                type="button"
                @click="selectProgram(p.program_id)"
                class="w-full px-3.5 py-2.5 text-left transition hover:bg-[#F6FAF8] dark:hover:bg-[#172821]"
                :class="selectedProgramId === p.program_id ? 'bg-[#ECF7F1] border-l-4 border-l-[#0A8F5C] dark:bg-[#173026]' : ''"
              >
                <div class="flex items-center justify-between gap-2">
                  <span class="truncate text-xs font-bold text-[#10221B] dark:text-[#EDF5F0]">{{ p.name }}</span>
                  <span v-if="p.task_type" class="shrink-0 rounded bg-slate-100 px-1.5 py-0.5 text-[9px] font-bold text-slate-600 dark:bg-slate-800 dark:text-slate-300">{{ p.task_type }}</span>
                </div>
                <div class="mt-0.5 flex flex-wrap items-center gap-x-2 gap-y-0.5 text-[10px] text-[#4B6359] dark:text-[#98B3A7]">
                  <span class="font-mono">{{ p.filename }}</span>
                  <span>&bull; {{ p.table_count }} tbl</span>
                  <!-- Gene - Dec, 19, 2026: show SQL task count in split list rows -->
                  <span v-if="p.sql_task_count > 0" class="font-semibold text-sky-700 dark:text-sky-300">&bull; {{ p.sql_task_count }} SQL</span>
                  <span>&bull; {{ p.outgoing_call_count }} calls</span>
                  <span>&bull; {{ p.incoming_call_count }} in</span>
                  <span v-if="p.folder_name">&bull; {{ p.folder_name }}</span>
                </div>
              </button>
              <!-- Gene - Dec, 22, 2026: inline lazy-load status and click fallback -->
              <div v-if="loadingMorePrograms" class="flex items-center justify-center gap-1.5 px-3.5 py-3 text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
                <RefreshCw class="h-3 w-3 animate-spin text-[#0A8F5C]" />
                <span>Loading more programs...</span>
              </div>
              <button
                v-else-if="hasMorePrograms"
                type="button"
                @click="loadMorePrograms"
                class="w-full px-3.5 py-2.5 text-center text-[11px] font-semibold text-[#0A8F5C] transition hover:bg-[#F6FAF8] dark:text-[#72CA9B] dark:hover:bg-[#172821]"
              >
                Load more ({{ (programsTotal - programsList.length).toLocaleString() }} remaining)
              </button>
              <div
                v-else-if="programsList.length > 0"
                class="px-3.5 py-2 text-center text-[10px] text-[#4B6359] dark:text-[#98B3A7]"
              >
                All {{ programsTotal.toLocaleString() }} program{{ programsTotal === 1 ? '' : 's' }} shown
              </div>
            </div>
            <!-- Gene - Dec, 22, 2026: removed Prev/Next in split program list; scroll loads more
            <div class="flex items-center justify-between border-t border-[#E2EDE7] px-3 py-2 text-[11px] dark:border-[#1E332B]">
              <button type="button" :disabled="programPage <= 1" @click="programPage -= 1; loadPrograms()" class="myflo-btn-secondary !py-1 !px-2.5 !text-[11px] disabled:opacity-40">Prev</button>
              <button type="button" :disabled="programPage * 40 >= programsTotal" @click="programPage += 1; loadPrograms()" class="myflo-btn-secondary !py-1 !px-2.5 !text-[11px] disabled:opacity-40">Next</button>
            </div>
            -->
          </div>
        </div>

        <!-- Program Inspector (inline in Split List, slide-over drawer in Card Grid) -->
        <div
          :class="programViewMode === 'grid'
            ? 'fixed inset-0 z-40 flex justify-end bg-black/45 p-0 sm:p-4'
            : 'lg:col-span-8'"
          @click.self="programViewMode === 'grid' && (programDrawerOpen = false)"
        >
          <div
            :class="programViewMode === 'grid'
              ? `${programDetailTab === 'sql' ? 'max-w-6xl' : 'max-w-4xl'} w-full h-full overflow-y-auto rounded-none sm:rounded-2xl shadow-2xl bg-white dark:bg-[#121F1A] border border-[#E2EDE7] dark:border-[#1E332B]`
              : ''"
          >
            <div v-if="loadingProgramDetail" class="rounded-2xl border border-[#E2EDE7] bg-white p-10 text-center text-xs text-[#4B6359] dark:border-[#1E332B] dark:bg-[#121F1A]">
              Loading program details and links...
            </div>
            <div v-else-if="!programDetail" class="rounded-2xl border border-[#E2EDE7] bg-white p-10 text-center text-xs text-[#4B6359] dark:border-[#1E332B] dark:bg-[#121F1A]">
              Select a program on the left to inspect its visual map, tables, program calls, and column links.
            </div>
            <div v-else class="rounded-2xl border border-[#E2EDE7] bg-white overflow-hidden dark:border-[#1E332B] dark:bg-[#121F1A]" :class="programViewMode === 'grid' ? '!border-0' : ''">
              <!-- Header -->
              <div class="border-b border-[#E2EDE7] p-4 space-y-2 dark:border-[#1E332B]">
                <div class="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <h2 class="text-lg font-extrabold text-[#10221B] dark:text-[#EDF5F0]">{{ programDetail.program.name }}</h2>
                    <p class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
                      <code class="font-mono">{{ programDetail.program.filename }}</code>
                      <span v-if="programDetail.program.task_type"> &bull; {{ taskTypeLabel(programDetail.program.task_type) }}</span>
                      <span v-if="programDetail.program.folder_name"> &bull; Folder: {{ programDetail.program.folder_name }}</span>
                      <span v-if="programDetail.program.public_name"> &bull; Public: {{ programDetail.program.public_name }}</span>
                      <span v-if="programDetail.program.last_modified"> &bull; Modified: {{ programDetail.program.last_modified }}</span>
                    </p>
                  </div>
                  <div class="flex flex-wrap items-center gap-1.5">
                    <!-- Gene - Dec 22, 2026: Copy program name and shareable deep link -->
                    <button
                      type="button"
                      @click="copyText(`#${programDetail.program.program_id} ${programDetail.program.name}`, 'Program name', 'prog-name')"
                      class="myflo-btn-secondary !py-1 !px-2 !text-[11px]"
                      title="Copy program ID and name"
                    >
                      <Check v-if="copiedKey === 'prog-name'" class="h-3 w-3 text-[#0A8F5C]" />
                      <Copy v-else class="h-3 w-3" />
                      <span>Name</span>
                    </button>
                    <button
                      type="button"
                      @click="copyShareLink('prog-link')"
                      class="myflo-btn-secondary !py-1 !px-2 !text-[11px]"
                      title="Copy shareable link to this program"
                    >
                      <Check v-if="copiedKey === 'prog-link'" class="h-3 w-3 text-[#0A8F5C]" />
                      <Link v-else class="h-3 w-3" />
                      <span>Link</span>
                    </button>
                    <button
                      v-if="programViewMode === 'grid'"
                      type="button"
                      @click="programDrawerOpen = false"
                      class="rounded-lg p-1.5 text-[#4B6359] hover:bg-[#ECF7F1] dark:text-[#98B3A7]"
                      title="Close drawer"
                    >
                      <X class="h-4 w-4" />
                    </button>
                  </div>
                </div>

                <!-- Sub-tabs -->
                <!-- Gene - Dec, 19, 2026: add SQL conversion sub-tab -->
                <!--
                <div class="flex flex-wrap gap-1.5 pt-1 text-xs">
                  <button
                    v-for="pst in [
                      { id: 'map', label: 'Map' },
                      { id: 'tables', label: `Tables Touched (${programDetail.table_summary.length})` },
                      { id: 'calls', label: `Program Calls (${programDetail.outgoing_calls.length + programDetail.incoming_calls.length})` },
                      { id: 'links', label: `Column Links (${programDetail.links.length})` }
                    ]"
                    :key="pst.id"
                    type="button"
                    @click="programDetailTab = pst.id"
                    class="rounded-lg px-3 py-1.5 font-semibold transition"
                    :class="programDetailTab === pst.id
                      ? 'bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]'
                      : 'text-[#4B6359] hover:bg-[#F6FAF8] dark:text-[#98B3A7] dark:hover:bg-[#172821]'"
                  >
                    {{ pst.label }}
                  </button>
                </div>
                -->
                <div class="flex flex-wrap gap-1.5 pt-1 text-xs">
                  <button
                    v-for="pst in [
                      { id: 'map', label: 'Map' },
                      { id: 'sql', label: programDetail.sql_summary ? `SQL (${programDetail.sql_summary.sql_tasks})` : 'SQL' },
                      { id: 'tables', label: `Tables Touched (${programDetail.table_summary.length})` },
                      { id: 'calls', label: `Program Calls (${programDetail.outgoing_calls.length + programDetail.incoming_calls.length})` },
                      { id: 'links', label: `Column Links (${programDetail.links.length})` }
                    ]"
                    :key="pst.id"
                    type="button"
                    @click="selectProgramDetailTab(pst.id)"
                    class="rounded-lg px-3 py-1.5 font-semibold transition"
                    :class="programDetailTab === pst.id
                      ? 'bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]'
                      : 'text-[#4B6359] hover:bg-[#F6FAF8] dark:text-[#98B3A7] dark:hover:bg-[#172821]'"
                  >
                    {{ pst.label }}
                  </button>
                </div>

                <!-- Gene - Dec 30, 2026: Bi-directional Program links to API Reference, Help Guides, Draft Screen Guide, and Live Broker -->
                <div
                  v-if="hasProgramCrossLinks"
                  class="mt-2 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-indigo-200/80 bg-indigo-50/55 px-3 py-2 text-[11px] dark:border-indigo-900/60 dark:bg-indigo-950/30"
                >
                  <div class="flex flex-wrap items-center gap-1.5">
                    <RouterLink
                      v-for="ep in (programCrossLinks.api_endpoints || []).slice(0, 5)"
                      :key="`pep-${ep.id}`"
                      :to="{ path: '/studio/api-catalog', query: { endpoint: String(ep.id) } }"
                      class="inline-flex items-center gap-1 rounded-full border border-emerald-200 bg-white px-2.5 py-0.5 font-mono text-[10px] font-semibold text-emerald-800 hover:bg-emerald-50 dark:border-emerald-900/60 dark:bg-[#121F1A] dark:text-emerald-300"
                    >
                      <span class="font-bold">{{ ep.http_method }}</span>
                      <span>{{ ep.route }}</span>
                    </RouterLink>
                    <RouterLink
                      v-for="g in (programCrossLinks.help_guides || [])"
                      :key="`pg-${g.id}`"
                      :to="g.status === 'published' ? `/docs/${g.slug}` : `/studio/editor/${g.id}`"
                      class="inline-flex items-center gap-1 rounded-full border border-blue-200 bg-white px-2.5 py-0.5 text-[10px] font-semibold text-blue-800 hover:bg-blue-50 dark:border-blue-900/60 dark:bg-[#121F1A] dark:text-blue-300"
                    >
                      <span>Help: {{ g.title }}</span>
                    </RouterLink>
                    <RouterLink
                      v-if="programCrossLinks.draft_guide_query"
                      :to="{ path: '/studio/editor', query: programCrossLinks.draft_guide_query }"
                      class="inline-flex items-center gap-1 rounded-full border border-[#0A8F5C]/40 bg-[#ECF7F1] px-2.5 py-0.5 text-[10px] font-bold text-[#077349] hover:bg-[#0A8F5C] hover:text-white dark:border-[#72CA9B]/40 dark:bg-[#173026] dark:text-[#72CA9B]"
                    >
                      <span>+ Draft Screen Help</span>
                    </RouterLink>
                  </div>
                  <RouterLink
                    v-if="programCrossLinks.broker_query"
                    :to="{ path: '/studio/broker-monitor', query: { q: programCrossLinks.broker_query } }"
                    class="shrink-0 font-semibold text-[#0A8F5C] hover:underline dark:text-[#72CA9B]"
                  >
                    Live Broker &rarr;
                  </RouterLink>
                </div>
              </div>

              <div class="p-4">
                <!-- SUB-TAB: Map -->
                <div v-if="programDetailTab === 'map'">
                  <ProgramGraphCanvas
                    :graph="programGraph"
                    :loading="loadingProgramGraph"
                    :scope="programGraphScope"
                    @update:scope="programGraphScope = $event; loadProgramGraph(selectedProgramId)"
                    @select-table="jumpToTable"
                    @select-program="selectProgram"
                  />
                </div>

                <!-- SUB-TAB: SQL -->
                <!-- Gene - Dec 21, 2026: wire table click, scan trigger, and open-workbench events -->
                <div v-else-if="programDetailTab === 'sql'">
                  <ProgramSqlPanel
                    :sql-data="programSqlData"
                    :loading="loadingProgramSql"
                    :initial-caller-id="pendingCallerId"
                    :can-scan="canScan && capabilities.local_scan_enabled && Boolean(defaultFolder)"
                    :scanning="scanning"
                    @open-program="handleSqlOpenProgram"
                    @open-table="handleSqlOpenTable"
                    @trigger-scan="defaultFolder && triggerQuickScan(defaultFolder)"
                    @open-workbench="openSqlWorkbench($event.programId, $event.callerProgramId)"
                  />
                </div>

                <!-- SUB-TAB: Tables Touched -->
                <div v-else-if="programDetailTab === 'tables'" class="space-y-4">
                  <div v-if="programDetail.table_summary.length" class="flex flex-wrap gap-1.5">
                    <button
                      v-for="ts in programDetail.table_summary"
                      :key="`sum-${ts.table_id}`"
                      type="button"
                      @click="jumpToTable(ts.table_id)"
                      class="rounded-full border px-2.5 py-0.5 font-mono text-[10px] font-semibold transition"
                      :class="ts.has_write
                        ? 'border-amber-200 bg-amber-50 text-amber-800 hover:bg-amber-100 dark:border-amber-900 dark:bg-amber-950/40 dark:text-amber-300'
                        : 'border-[#C8E9D7] bg-[#ECF7F1] text-[#077349] hover:bg-[#D4EFE0] dark:border-[#1E332B] dark:bg-[#173026] dark:text-[#72CA9B]'"
                    >
                      {{ ts.table_name }} ({{ ts.has_write ? 'W' : 'R' }})
                    </button>
                  </div>
                  <div v-if="!programDetail.tables.length" class="text-xs text-[#4B6359]">No tables used in this program.</div>
                  <div v-else class="overflow-x-auto max-h-[460px] overflow-y-auto">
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
                            <button type="button" @click="jumpToTable(t.table_id)" class="font-mono font-semibold text-[#0A8F5C] hover:underline">{{ t.table_name }}</button>
                          </td>
                          <td class="py-2 pr-2 text-[11px] text-[#4B6359] dark:text-[#98B3A7]">{{ t.task_path }}</td>
                          <td class="py-2 pr-2 text-[11px]">{{ usageKindLabel(t.usage_kind) }}</td>
                          <td class="py-2">
                            <span
                              class="rounded px-1.5 py-0.5 text-[10px] font-bold"
                              :class="t.access_mode === 'W'
                                ? 'bg-amber-100 text-amber-800 dark:bg-amber-950/50 dark:text-amber-300'
                                : 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300'"
                            >
                              {{ t.access_mode === 'W' ? 'WRITE' : 'READ' }}
                            </span>
                          </td>
                        </tr>
                      </tbody>
                    </table>
                  </div>
                </div>

                <!-- SUB-TAB: Program Calls -->
                <div v-else-if="programDetailTab === 'calls'" class="space-y-5">
                  <div>
                    <h3 class="mb-2 text-xs font-bold uppercase tracking-wide text-purple-700 dark:text-purple-300">
                      Calls &rarr; ({{ programDetail.outgoing_calls.length }})
                    </h3>
                    <div v-if="!programDetail.outgoing_calls.length" class="text-xs text-[#4B6359] dark:text-[#98B3A7]">This program does not call other active programs.</div>
                    <div v-else class="overflow-x-auto max-h-[300px] overflow-y-auto">
                      <table class="w-full text-left text-xs">
                        <thead class="border-b border-[#E2EDE7] text-[11px] text-[#4B6359] dark:border-[#1E332B]">
                          <tr>
                            <th class="py-1.5 pr-2">Target Program</th>
                            <th class="py-1.5 pr-2">Subtask</th>
                            <th class="py-1.5 pr-2">Kind</th>
                            <th class="py-1.5">Args</th>
                          </tr>
                        </thead>
                        <tbody class="divide-y divide-[#EEF4F1] dark:divide-[#1E332B]">
                          <tr v-for="(c, idx) in programDetail.outgoing_calls" :key="`oc-${idx}`">
                            <td class="py-2 pr-2">
                              <div class="flex flex-wrap items-center gap-1.5">
                                <button type="button" @click="selectProgram(c.program_id)" class="font-semibold text-purple-700 dark:text-purple-300 hover:underline text-left">{{ c.program_name }}</button>
                                <!-- Gene - Dec, 19, 2026: open callee SQL with current program preselected as caller -->
                                <button
                                  type="button"
                                  @click="selectProgram(c.program_id, { tab: 'sql', callerProgramId: selectedProgramId })"
                                  class="rounded border border-sky-200 bg-sky-50 px-1.5 py-0.5 text-[10px] font-semibold text-sky-700 hover:bg-sky-100 dark:border-sky-900/60 dark:bg-sky-950/40 dark:text-sky-300"
                                >
                                  SQL
                                </button>
                              </div>
                              <div class="font-mono text-[10px] text-[#4B6359] dark:text-[#98B3A7]">{{ c.program_file }}<span v-if="c.program_folder"> &bull; {{ c.program_folder }}</span></div>
                              <div v-if="c.arg_bindings?.length" class="mt-1 flex flex-wrap gap-1">
                                <span
                                  v-for="(b, bi) in c.arg_bindings"
                                  :key="bi"
                                  class="rounded border border-[#D4E6DC] bg-[#F8FBFA] px-1.5 py-0.5 font-mono text-[9px] text-[#182922] dark:border-[#233A31] dark:bg-[#111D18] dark:text-[#DCEAE4]"
                                >
                                  @{{ b.param_name || `arg${b.arg_index}` }} &lt;- {{ b.caller_expr || '(empty)' }}
                                </span>
                              </div>
                            </td>
                            <td class="py-2 pr-2 text-[11px] text-[#4B6359] dark:text-[#98B3A7]">{{ c.task_path }}</td>
                            <td class="py-2 pr-2">
                              <span class="rounded bg-purple-50 px-1.5 py-0.5 text-[10px] font-semibold text-purple-700 dark:bg-purple-950/40 dark:text-purple-300">{{ callKindLabel(c.call_kind) }}</span>
                            </td>
                            <td class="py-2 font-mono text-[11px]">{{ c.arg_count }}</td>
                          </tr>
                        </tbody>
                      </table>
                    </div>
                  </div>

                  <div>
                    <h3 class="mb-2 text-xs font-bold uppercase tracking-wide text-blue-700 dark:text-blue-300">
                      &larr; Called By ({{ programDetail.incoming_calls.length }})
                    </h3>
                    <div v-if="!programDetail.incoming_calls.length" class="text-xs text-[#4B6359] dark:text-[#98B3A7]">No active programs call this program.</div>
                    <div v-else class="overflow-x-auto max-h-[300px] overflow-y-auto">
                      <table class="w-full text-left text-xs">
                        <thead class="border-b border-[#E2EDE7] text-[11px] text-[#4B6359] dark:border-[#1E332B]">
                          <tr>
                            <th class="py-1.5 pr-2">Caller Program</th>
                            <th class="py-1.5 pr-2">Caller Subtask</th>
                            <th class="py-1.5 pr-2">Kind</th>
                            <th class="py-1.5">Args</th>
                          </tr>
                        </thead>
                        <tbody class="divide-y divide-[#EEF4F1] dark:divide-[#1E332B]">
                          <tr v-for="(c, idx) in programDetail.incoming_calls" :key="`ic-${idx}`">
                            <td class="py-2 pr-2">
                              <div class="flex flex-wrap items-center gap-1.5">
                                <button type="button" @click="selectProgram(c.program_id)" class="font-semibold text-blue-700 dark:text-blue-300 hover:underline text-left">{{ c.program_name }}</button>
                                <!-- Gene - Dec, 19, 2026: quick button to inspect caller SQL -->
                                <button
                                  type="button"
                                  @click="selectProgram(c.program_id, { tab: 'sql' })"
                                  class="rounded border border-sky-200 bg-sky-50 px-1.5 py-0.5 text-[10px] font-semibold text-sky-700 hover:bg-sky-100 dark:border-sky-900/60 dark:bg-sky-950/40 dark:text-sky-300"
                                >
                                  SQL
                                </button>
                              </div>
                              <div class="font-mono text-[10px] text-[#4B6359] dark:text-[#98B3A7]">{{ c.program_file }}<span v-if="c.program_folder"> &bull; {{ c.program_folder }}</span></div>
                              <div v-if="c.arg_bindings?.length" class="mt-1 flex flex-wrap gap-1">
                                <span
                                  v-for="(b, bi) in c.arg_bindings"
                                  :key="bi"
                                  class="rounded border border-[#D4E6DC] bg-[#F8FBFA] px-1.5 py-0.5 font-mono text-[9px] text-[#182922] dark:border-[#233A31] dark:bg-[#111D18] dark:text-[#DCEAE4]"
                                >
                                  @{{ b.param_name || `arg${b.arg_index}` }} &lt;- {{ b.caller_expr || '(empty)' }}
                                </span>
                              </div>
                            </td>
                            <td class="py-2 pr-2 text-[11px] text-[#4B6359] dark:text-[#98B3A7]">{{ c.task_path }}</td>
                            <td class="py-2 pr-2">
                              <span class="rounded bg-blue-50 px-1.5 py-0.5 text-[10px] font-semibold text-blue-700 dark:bg-blue-950/40 dark:text-blue-300">{{ callKindLabel(c.call_kind) }}</span>
                            </td>
                            <td class="py-2 font-mono text-[11px]">{{ c.arg_count }}</td>
                          </tr>
                        </tbody>
                      </table>
                    </div>
                  </div>
                </div>

                <!-- SUB-TAB: Column Links -->
                <div v-else-if="programDetailTab === 'links'">
                  <div v-if="!programDetail.links.length" class="text-xs text-[#4B6359]">No inferred column links in this program.</div>
                  <div v-else class="overflow-x-auto max-h-[460px] overflow-y-auto">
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
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- TAB 4: Dedicated SQL Converter Workbench -->
      <!-- Gene - Dec 21, 2026: Full-width SQL Converter workbench with collapsible program picker -->
      <div
        v-if="mainTab === 'sql'"
        class="grid grid-cols-1 gap-4"
        :class="sqlPickerOpen ? 'lg:grid-cols-[19rem_minmax(0,1fr)] xl:grid-cols-[21rem_minmax(0,1fr)]' : 'grid-cols-1'"
      >
        <div v-if="sqlPickerOpen" class="space-y-3">
          <div class="rounded-2xl border border-[#E2EDE7] bg-white p-3.5 space-y-2.5 text-xs dark:border-[#1E332B] dark:bg-[#121F1A]">
            <div class="relative">
              <input
                ref="sqlSearchRef"
                v-model="programFilters.q"
                @input="debouncedLoadPrograms"
                type="text"
                placeholder="Search #ID, name, Prg_file, or table..."
                class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 pr-7 focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#0B1411]"
              />
              <button
                v-if="programFilters.q"
                type="button"
                @click="programFilters.q = ''; resetProgramPageAndLoad()"
                aria-label="Clear program search"
                class="absolute right-2 top-1/2 -translate-y-1/2 rounded p-0.5 text-[#5D7A6E] hover:bg-[#E2EDE7] dark:text-[#98B3A7] dark:hover:bg-[#1E332B]"
              >
                <X class="h-3.5 w-3.5" />
              </button>
            </div>
            <div class="flex flex-wrap gap-1.5">
              <button
                type="button"
                @click="programFilters.has_sql = programFilters.has_sql === 'yes' ? 'all' : 'yes'; resetProgramPageAndLoad()"
                class="rounded-full px-2.5 py-0.5 text-[11px] font-semibold border transition"
                :class="programFilters.has_sql === 'yes'
                  ? 'border-sky-500 bg-sky-50 text-sky-700 dark:bg-sky-950/40 dark:text-sky-300'
                  : 'border-[#DCEAE2] text-[#4B6359] dark:border-[#1E332B] dark:text-[#98B3A7]'"
              >
                Has SQL
              </button>
              <button
                type="button"
                @click="programFilters.write_only = programFilters.write_only === 'yes' ? 'all' : 'yes'; resetProgramPageAndLoad()"
                class="rounded-full px-2.5 py-0.5 text-[11px] font-semibold border transition"
                :class="programFilters.write_only === 'yes'
                  ? 'border-amber-500 bg-amber-50 text-amber-800 dark:bg-amber-950/40 dark:text-amber-300'
                  : 'border-[#DCEAE2] text-[#4B6359] dark:border-[#1E332B] dark:text-[#98B3A7]'"
              >
                Writes DB
              </button>
            </div>
            <div class="grid grid-cols-1 gap-2">
              <select v-model="programFilters.folder" @change="resetProgramPageAndLoad" class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2 py-1.5 text-[11px] dark:border-[#1E332B] dark:bg-[#0B1411]">
                <option value="">All Folders</option>
                <option v-for="f in facets.program_folders" :key="`sqlf-${f.raw || '__root__'}`" :value="f.raw || '__root__'">{{ f.name }} ({{ f.count }})</option>
              </select>
              <select v-model="programFilters.sort" @change="resetProgramPageAndLoad" class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2 py-1.5 text-[11px] dark:border-[#1E332B] dark:bg-[#0B1411]">
                <option value="id">Sort: Program ID</option>
                <option value="sql">Sort: Most SQL Tasks</option>
                <option value="tables">Sort: Most Tables</option>
                <option value="calls">Sort: Most Program Calls</option>
                <option value="name">Sort: Name (A-Z)</option>
              </select>
            </div>
          </div>

          <div class="rounded-2xl border border-[#E2EDE7] bg-white overflow-hidden dark:border-[#1E332B] dark:bg-[#121F1A]">
            <div class="flex items-center justify-between border-b border-[#E2EDE7] px-3.5 py-2 text-[11px] text-[#4B6359] dark:border-[#1E332B] dark:text-[#98B3A7]">
              <span>{{ programsTotal.toLocaleString() }} program{{ programsTotal === 1 ? '' : 's' }}</span>
              <!-- <span>Page {{ programPage }} / {{ Math.max(1, Math.ceil(programsTotal / 40)) }}</span> -->
              <!-- Gene - Dec, 22, 2026: show loaded count instead of page number in SQL program list -->
              <span v-if="programsTotal > 0">
                {{ hasMorePrograms ? `${programsList.length.toLocaleString()} / ${programsTotal.toLocaleString()}` : 'All shown' }}
              </span>
            </div>
            <div v-if="loadingPrograms" class="p-6 text-center text-xs text-[#4B6359]">Loading programs...</div>
            <div v-else-if="!programsList.length && !(selectedProgramId && activeSqlProgramSummary)" class="p-6 text-center text-xs text-[#4B6359]">No programs match the current filter.</div>
            <!-- <div v-else class="divide-y divide-[#EEF4F1] max-h-[680px] overflow-y-auto dark:divide-[#1E332B]"> -->
            <!-- Gene - Dec, 22, 2026: lazy-load more programs on scroll in SQL Converter -->
            <div
              v-else
              ref="sqlProgramListScrollRef"
              @scroll.passive="handleProgramListScroll"
              class="divide-y divide-[#EEF4F1] max-h-[720px] overflow-y-auto dark:divide-[#1E332B]"
            >
              <!-- Gene - Dec 21, 2026: pin active program with inline child tasks when it is not on the current list page -->
              <div
                v-if="selectedProgramId && !selectedProgramInSqlList && activeSqlProgramSummary"
                class="bg-[#ECF7F1]/70 dark:bg-[#173026]/70"
              >
                <div class="flex items-start gap-1 border-l-4 border-l-[#0A8F5C] px-2 py-2.5">
                  <button
                    type="button"
                    @click.stop="sqlActiveProgramExpanded = !sqlActiveProgramExpanded"
                    class="mt-0.5 shrink-0 rounded p-0.5 text-[#077349] hover:bg-black/5 dark:text-[#72CA9B] dark:hover:bg-white/10"
                    :title="sqlActiveProgramExpanded ? 'Collapse child tasks' : 'Expand child tasks'"
                  >
                    <ChevronDown v-if="sqlActiveProgramExpanded" class="h-3.5 w-3.5" />
                    <ChevronRight v-else class="h-3.5 w-3.5" />
                  </button>
                  <button
                    type="button"
                    @click="handleSqlProgramClick(activeSqlProgramSummary.program_id)"
                    class="min-w-0 flex-1 text-left"
                  >
                    <div class="flex items-center justify-between gap-1.5">
                      <span class="truncate text-xs font-bold text-[#10221B] dark:text-[#EDF5F0]">
                        <span class="font-mono text-[10px] text-[#0A8F5C]">#{{ activeSqlProgramSummary.program_id }}</span>
                        {{ activeSqlProgramSummary.name }}
                      </span>
                      <span class="shrink-0 rounded-full bg-[#0A8F5C] px-1.5 py-0.5 text-[9px] font-bold text-white">
                        Active
                      </span>
                    </div>
                    <div class="mt-0.5 flex flex-wrap items-center gap-x-2 gap-y-0.5 text-[10px] text-[#4B6359] dark:text-[#98B3A7]">
                      <span class="font-mono">{{ activeSqlProgramSummary.filename }}</span>
                      <span v-if="activeSqlProgramSummary.folder_name" class="truncate">&bull; {{ activeSqlProgramSummary.folder_name }}</span>
                    </div>
                  </button>
                </div>
                <div
                  v-if="sqlActiveProgramExpanded"
                  class="border-t border-[#DCEAE2] bg-[#F8FCFA] px-2 py-2 dark:border-[#1E332B] dark:bg-[#0D1714]"
                >
                  <ProgramTaskTree
                    :program-id="activeSqlProgramSummary.program_id"
                    :tasks="programSqlData?.program?.program_id === activeSqlProgramSummary.program_id ? (programSqlData.tasks || []) : []"
                    :loading="loadingProgramSql"
                    v-model:selected-task-key="sqlSelectedTaskKey"
                    v-model:hide-logic-only="sqlHideLogicOnly"
                  />
                </div>
              </div>

              <!-- Gene - Dec 21, 2026: expand selected program's child tasks inline inside the first column -->
              <div
                v-for="p in programsList"
                :key="`sqlp-${p.program_id}`"
                class="transition"
                :class="selectedProgramId === p.program_id ? 'bg-[#ECF7F1]/70 dark:bg-[#173026]/70' : ''"
              >
                <div
                  class="flex items-start gap-1 px-2 py-2.5 transition hover:bg-[#F6FAF8] dark:hover:bg-[#172821]"
                  :class="selectedProgramId === p.program_id ? 'border-l-4 border-l-[#0A8F5C] bg-[#ECF7F1] dark:bg-[#173026]' : ''"
                >
                  <button
                    type="button"
                    @click.stop="selectedProgramId === p.program_id ? (sqlActiveProgramExpanded = !sqlActiveProgramExpanded) : selectProgram(p.program_id, { tab: 'sql' })"
                    class="mt-0.5 shrink-0 rounded p-0.5 text-[#5D7A6E] hover:bg-black/5 dark:text-[#98B3A7] dark:hover:bg-white/10"
                    :title="selectedProgramId === p.program_id && sqlActiveProgramExpanded ? 'Collapse child tasks' : 'Expand child tasks'"
                  >
                    <ChevronDown v-if="selectedProgramId === p.program_id && sqlActiveProgramExpanded" class="h-3.5 w-3.5 text-[#077349] dark:text-[#72CA9B]" />
                    <ChevronRight v-else class="h-3.5 w-3.5" />
                  </button>
                  <button
                    type="button"
                    @click="handleSqlProgramClick(p.program_id)"
                    class="min-w-0 flex-1 text-left"
                  >
                    <div class="flex items-center justify-between gap-1.5">
                      <span class="truncate text-xs font-bold text-[#10221B] dark:text-[#EDF5F0]">
                        <span class="font-mono text-[10px] text-[#4B6359] dark:text-[#98B3A7]">#{{ p.program_id }}</span>
                        {{ p.name }}
                      </span>
                      <span
                        v-if="p.sql_task_count > 0"
                        class="shrink-0 rounded-full bg-sky-50 px-1.5 py-0.5 text-[9px] font-bold text-sky-700 dark:bg-sky-950/50 dark:text-sky-300"
                      >
                        {{ p.sql_task_count }} SQL
                      </span>
                    </div>
                    <div class="mt-0.5 flex flex-wrap items-center gap-x-2 gap-y-0.5 text-[10px] text-[#4B6359] dark:text-[#98B3A7]">
                      <span class="font-mono">{{ p.filename }}</span>
                      <span v-if="p.folder_name" class="truncate">&bull; {{ p.folder_name }}</span>
                    </div>
                  </button>
                </div>
                <div
                  v-if="selectedProgramId === p.program_id && sqlActiveProgramExpanded"
                  class="border-t border-[#DCEAE2] bg-[#F8FCFA] px-2 py-2 dark:border-[#1E332B] dark:bg-[#0D1714]"
                >
                  <ProgramTaskTree
                    :program-id="p.program_id"
                    :tasks="programSqlData?.program?.program_id === p.program_id ? (programSqlData.tasks || []) : []"
                    :loading="loadingProgramSql"
                    v-model:selected-task-key="sqlSelectedTaskKey"
                    v-model:hide-logic-only="sqlHideLogicOnly"
                  />
                </div>
              </div>
              <!-- Gene - Dec, 22, 2026: inline lazy-load status and click fallback -->
              <div v-if="loadingMorePrograms" class="flex items-center justify-center gap-1.5 px-3.5 py-3 text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
                <RefreshCw class="h-3 w-3 animate-spin text-[#0A8F5C]" />
                <span>Loading more programs...</span>
              </div>
              <button
                v-else-if="hasMorePrograms"
                type="button"
                @click="loadMorePrograms"
                class="w-full px-3.5 py-2.5 text-center text-[11px] font-semibold text-[#0A8F5C] transition hover:bg-[#F6FAF8] dark:text-[#72CA9B] dark:hover:bg-[#172821]"
              >
                Load more ({{ (programsTotal - programsList.length).toLocaleString() }} remaining)
              </button>
              <div
                v-else-if="programsList.length > 0"
                class="px-3.5 py-2 text-center text-[10px] text-[#4B6359] dark:text-[#98B3A7]"
              >
                All {{ programsTotal.toLocaleString() }} program{{ programsTotal === 1 ? '' : 's' }} shown
              </div>
            </div>
            <!-- Gene - Dec, 22, 2026: removed Prev/Next in SQL Converter program list; scroll loads more
            <div class="flex items-center justify-between border-t border-[#E2EDE7] px-3 py-2 text-[11px] dark:border-[#1E332B]">
              <button type="button" :disabled="programPage <= 1" @click="programPage -= 1; loadPrograms()" class="myflo-btn-secondary !py-1 !px-2.5 !text-[11px] disabled:opacity-40">Prev</button>
              <button type="button" :disabled="programPage * 40 >= programsTotal" @click="programPage += 1; loadPrograms()" class="myflo-btn-secondary !py-1 !px-2.5 !text-[11px] disabled:opacity-40">Next</button>
            </div>
            -->
          </div>
        </div>

        <div class="min-w-0 space-y-3">
          <!-- Selected Program Compact Header Bar -->
          <div class="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-[#E2EDE7] bg-white px-4 py-3 dark:border-[#1E332B] dark:bg-[#121F1A]">
            <div class="flex min-w-0 items-center gap-2.5">
              <button
                type="button"
                @click="sqlPickerOpen = !sqlPickerOpen"
                class="inline-flex shrink-0 items-center gap-1 rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-1.5 text-[11px] font-semibold text-[#182922] transition hover:bg-[#ECF7F1] dark:border-[#1E332B] dark:bg-[#0B1411] dark:text-[#E5F2EC]"
              >
                <List class="h-3.5 w-3.5" />
                {{ sqlPickerOpen ? 'Hide Programs' : 'Browse Programs' }}
              </button>
              <div v-if="programDetail" class="min-w-0">
                <h2 class="truncate text-sm font-extrabold text-[#10221B] dark:text-[#EDF5F0]">
                  <span class="font-mono text-xs text-[#0A8F5C]">#{{ programDetail.program.program_id }}</span>
                  {{ programDetail.program.name }}
                </h2>
                <p class="truncate text-[10px] text-[#4B6359] dark:text-[#98B3A7]">
                  <code class="font-mono">{{ programDetail.program.filename }}</code>
                  <span v-if="programDetail.program.task_type"> &bull; {{ taskTypeLabel(programDetail.program.task_type) }}</span>
                  <span v-if="programDetail.program.folder_name"> &bull; {{ programDetail.program.folder_name }}</span>
                  <span v-if="programDetail.program.public_name"> &bull; Public: {{ programDetail.program.public_name }}</span>
                </p>
              </div>
              <div v-else class="text-xs text-[#4B6359] dark:text-[#98B3A7]">
                Select a program to inspect its converted T-SQL queries.
              </div>
            </div>

            <div v-if="programDetail" class="flex flex-wrap items-center gap-1.5 text-[11px]">
              <!-- Gene - Dec 22, 2026: Copy shareable link to SQL Converter view -->
              <button
                type="button"
                @click="copyShareLink('sql-link')"
                class="myflo-btn-secondary !py-1 !px-2 !text-[11px]"
                title="Copy shareable link to this program SQL view"
              >
                <Check v-if="copiedKey === 'sql-link'" class="h-3 w-3 text-[#0A8F5C]" />
                <Link v-else class="h-3 w-3" />
                <span>Link</span>
              </button>
              <button
                type="button"
                @click="mainTab = 'programs'; programViewMode = 'split'; selectProgramDetailTab('map'); loadProgramGraph(selectedProgramId)"
                class="myflo-btn-secondary !py-1 !px-2.5 !text-[11px]"
              >
                Program Map
              </button>
              <button
                type="button"
                @click="mainTab = 'programs'; programViewMode = 'split'; selectProgramDetailTab('tables')"
                class="myflo-btn-secondary !py-1 !px-2.5 !text-[11px]"
              >
                Tables ({{ programDetail.table_summary.length }})
              </button>
              <button
                type="button"
                @click="mainTab = 'programs'; programViewMode = 'split'; selectProgramDetailTab('calls')"
                class="myflo-btn-secondary !py-1 !px-2.5 !text-[11px]"
              >
                Calls ({{ programDetail.outgoing_calls.length + programDetail.incoming_calls.length }})
              </button>
            </div>
          </div>

          <ProgramSqlPanel
            :sql-data="programSqlData"
            :loading="loadingProgramSql"
            :initial-caller-id="pendingCallerId"
            :standalone="true"
            :external-tasks-pane="true"
            v-model:selected-task-key="sqlSelectedTaskKey"
            v-model:hide-logic-only="sqlHideLogicOnly"
            :can-scan="canScan && capabilities.local_scan_enabled && Boolean(defaultFolder)"
            :scanning="scanning"
            @open-program="handleSqlOpenProgram"
            @open-table="handleSqlOpenTable"
            @trigger-scan="defaultFolder && triggerQuickScan(defaultFolder)"
          />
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

    <!-- Gene - Dec 19, 2026: Add / Edit Saved Scan Folder Modal with Server Folder Browser -->
    <div v-if="folderModalOpen" class="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4" @click.self="!savingFolder && (folderModalOpen = false)">
      <div class="w-full max-w-xl max-h-[90vh] overflow-y-auto rounded-2xl bg-white p-5 shadow-2xl space-y-4 border border-[#E2EDE7] dark:bg-[#121F1A] dark:border-[#1E332B]">
        <div class="flex items-center justify-between">
          <h3 class="text-base font-extrabold text-[#10221B] dark:text-[#EDF5F0]">
            {{ editingFolderId ? 'Edit Saved Folder' : 'Add Saved Scan Folder' }}
          </h3>
          <button type="button" :disabled="savingFolder" @click="folderModalOpen = false" class="rounded-lg p-1 text-[#4B6359] hover:bg-[#ECF7F1]">
            <X class="h-4 w-4" />
          </button>
        </div>

        <form @submit.prevent="saveFolder" class="space-y-3 text-xs">
          <div>
            <label class="block font-semibold mb-1">Display Name</label>
            <input v-model="folderForm.name" required type="text" placeholder="MyFlo Source XML" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]" />
          </div>
          <div>
            <div class="flex items-center justify-between mb-1">
              <label class="font-semibold">uniPaaS Source Folder Path</label>
              <button type="button" @click="toggleFolderBrowser" class="inline-flex items-center gap-1 text-[11px] font-semibold text-[#0A8F5C] hover:underline">
                <FolderOpen class="h-3.5 w-3.5" />
                {{ browserOpen ? 'Hide Browser' : 'Browse' }}
              </button>
            </div>
            <input v-model="folderForm.source_dir" required type="text" placeholder="C:\Data\MV101Apps\MyFlo\source" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 font-mono dark:border-[#1E332B] dark:bg-[#0B1411]" />
          </div>

          <!-- Inline Safe Server Folder Browser -->
          <div v-if="browserOpen" class="rounded-xl border border-[#DCEAE2] bg-[#F8FCFA] p-3 space-y-2 dark:border-[#1E332B] dark:bg-[#0D1714]">
            <div class="flex flex-wrap items-center justify-between gap-2 text-[11px]">
              <div class="font-mono truncate flex-1">{{ browserState.current_path || 'Loading...' }}</div>
              <div class="flex items-center gap-1.5 shrink-0">
                <button v-if="browserState.parent_path" type="button" @click="loadBrowserPath(browserState.parent_path)" class="rounded border border-[#DCEAE2] bg-white px-2 py-0.5 font-semibold hover:bg-[#ECF7F1] dark:border-[#1E332B] dark:bg-[#121F1A]">Up</button>
                <button
                  type="button"
                  @click="folderForm.source_dir = browserState.current_path; browserOpen = false"
                  class="myflo-btn-primary !py-0.5 !px-2 !text-[10px]"
                >
                  Use This Folder
                </button>
              </div>
            </div>
            <div v-if="browserState.has_datasources_xml" class="text-[10px] font-semibold text-[#077349] dark:text-[#72CA9B]">
              DataSources.xml detected in this folder.
            </div>
            <div v-if="browserLoading" class="py-3 text-center text-[11px] text-[#4B6359]">Loading folders...</div>
            <div v-else-if="!browserState.entries.length" class="py-2 text-[11px] text-[#4B6359]">No subfolders here.</div>
            <div v-else class="max-h-40 overflow-y-auto divide-y divide-[#EEF4F1] rounded-lg border border-[#E2EDE7] bg-white dark:divide-[#1E332B] dark:border-[#1E332B] dark:bg-[#121F1A]">
              <button
                v-for="entry in browserState.entries"
                :key="entry.path"
                type="button"
                @click="loadBrowserPath(entry.path)"
                class="flex w-full items-center justify-between gap-2 px-2.5 py-1.5 text-left hover:bg-[#ECF7F1] dark:hover:bg-[#172821]"
              >
                <span class="inline-flex items-center gap-1.5 truncate font-mono text-[11px]">
                  <FolderOpen class="h-3 w-3 shrink-0 text-[#0A8F5C]" />
                  {{ entry.name }}
                </span>
                <span v-if="entry.has_datasources_xml" class="shrink-0 rounded bg-[#ECF7F1] px-1.5 py-0.5 text-[9px] font-bold text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]">
                  DataSources.xml
                </span>
              </button>
            </div>
          </div>

          <div class="space-y-1.5 pt-1">
            <label class="flex items-center gap-2 cursor-pointer">
              <input v-model="folderForm.skip_unused" type="checkbox" class="rounded accent-[#0A8F5C]" />
              <span>Skip NU / BU / Backup programs and subtasks</span>
            </label>
            <label class="flex items-center gap-2 cursor-pointer">
              <input v-model="folderForm.include_orphans" type="checkbox" class="rounded accent-[#0A8F5C]" />
              <span>Include orphan Prg_*.xml files not listed in Progs.xml</span>
            </label>
            <label class="flex items-center gap-2 cursor-pointer">
              <input v-model="folderForm.sync_sql" type="checkbox" class="rounded accent-[#0A8F5C]" />
              <span>Also sync SQL Server indexes, primary keys &amp; foreign keys</span>
            </label>
            <label class="flex items-center gap-2 cursor-pointer">
              <input v-model="folderForm.is_default" type="checkbox" class="rounded accent-[#0A8F5C]" />
              <span>Set as default folder for the header Scan Now button</span>
            </label>
          </div>

          <div v-if="folderForm.sync_sql" class="space-y-2 rounded-xl border border-[#DCEAE2] bg-[#F8FCFA] p-3 dark:border-[#1E332B] dark:bg-[#0D1714]">
            <div class="grid grid-cols-2 gap-2.5">
              <div>
                <label class="block font-semibold mb-1">SQL Server</label>
                <input v-model="folderForm.sql_server" type="text" required class="w-full rounded-lg border border-[#DCEAE2] bg-white px-2.5 py-1.5 font-mono dark:border-[#1E332B] dark:bg-[#0B1411]" />
              </div>
              <div>
                <label class="block font-semibold mb-1">Database</label>
                <input v-model="folderForm.sql_database" type="text" required class="w-full rounded-lg border border-[#DCEAE2] bg-white px-2.5 py-1.5 font-mono dark:border-[#1E332B] dark:bg-[#0B1411]" />
              </div>
            </div>
            <div>
              <label class="block font-semibold mb-1">Authentication</label>
              <select v-model="folderForm.sql_auth_mode" class="w-full rounded-lg border border-[#DCEAE2] bg-white px-2.5 py-1.5 dark:border-[#1E332B] dark:bg-[#0B1411]">
                <option value="windows">Windows Integrated Auth (-E)</option>
                <option value="sql">SQL Server Login (asks for password on scan)</option>
              </select>
            </div>
            <div v-if="folderForm.sql_auth_mode === 'sql'">
              <label class="block font-semibold mb-1">Username</label>
              <input v-model="folderForm.sql_user" type="text" autocomplete="off" class="w-full rounded-lg border border-[#DCEAE2] bg-white px-2.5 py-1.5 dark:border-[#1E332B] dark:bg-[#0B1411]" />
            </div>
          </div>

          <div class="flex justify-end gap-2 pt-2">
            <button type="button" :disabled="savingFolder" @click="folderModalOpen = false" class="myflo-btn-secondary !text-xs">Cancel</button>
            <button type="submit" :disabled="savingFolder" class="myflo-btn-primary !text-xs disabled:opacity-60">
              {{ savingFolder ? 'Saving...' : (editingFolderId ? 'Save Changes' : 'Add Folder') }}
            </button>
          </div>
        </form>
      </div>
    </div>

    <!-- Gene - Dec 19, 2026: Optional SQL password prompt for saved folders using SQL Login auth -->
    <div v-if="passwordPromptFolder" class="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4" @click.self="!scanning && (passwordPromptFolder = null)">
      <div class="w-full max-w-sm rounded-2xl bg-white p-5 shadow-2xl space-y-3 border border-[#E2EDE7] dark:bg-[#121F1A] dark:border-[#1E332B]">
        <h3 class="text-sm font-extrabold text-[#10221B] dark:text-[#EDF5F0]">SQL Password for "{{ passwordPromptFolder.name }}"</h3>
        <p class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
          Enter the password for <span class="font-mono">{{ passwordPromptFolder.sql_user || 'SQL user' }}</span> on <span class="font-mono">{{ passwordPromptFolder.sql_server }}/{{ passwordPromptFolder.sql_database }}</span>. It is not saved.
        </p>
        <form @submit.prevent="runSavedFolderScan(passwordPromptFolder, sqlPromptPassword)" class="space-y-3 text-xs">
          <input v-model="sqlPromptPassword" type="password" autocomplete="new-password" required class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]" />
          <div class="flex justify-end gap-2">
            <button type="button" :disabled="scanning" @click="passwordPromptFolder = null" class="myflo-btn-secondary !text-xs">Cancel</button>
            <button type="submit" :disabled="scanning" class="myflo-btn-primary !text-xs">Scan Now</button>
          </div>
        </form>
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

    <!-- Gene - Dec 22, 2026: Per-record audit history drawer for saved scan folders -->
    <RecordHistoryDrawer
      :open="Boolean(historyFolder)"
      entity-type="schema_scan_folder"
      :entity-id="historyFolder?.id || ''"
      :title="historyFolder?.name || ''"
      :subtitle="historyFolder?.source_dir || ''"
      @close="historyFolder = null"
    />

    <!-- Gene - Dec, 25, 2026: Lazy-loaded Schema Diff and Impact Report modals -->
    <SchemaDiffModal
      v-if="showDiffModal"
      :open="showDiffModal"
      @close="showDiffModal = false"
    />
    <SchemaImpactModal
      v-if="impactTarget"
      :open="Boolean(impactTarget)"
      :table-id="impactTarget?.tableId"
      :column-id="impactTarget?.columnId"
      :title="impactTarget?.title || ''"
      @close="impactTarget = null"
    />
    <!-- Gene - Dec 30, 2026: SQL Index & Schema Health Advisor modal -->
    <SchemaAdvisorModal
      v-if="showAdvisorModal"
      :open="showAdvisorModal"
      :report="advisorReport"
      :loading="loadingAdvisor"
      @close="showAdvisorModal = false"
      @select-table="jumpFromAdvisorTable"
      @select-column="jumpFromAdvisorColumn"
    />
  </div>
</template>

<script setup>
// Gene - Dec 19, 2026: State and API wiring for the Studio Database Map view
// Gene - Dec 22, 2026: Async-load heavy map/SQL panels, add URL deep-linking, copy helpers, and keyboard shortcuts
import { computed, defineAsyncComponent, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  AlertCircle,
  // Gene - Dec, 25, 2026: icons for Compare Scans and Impact Report actions
  AlertTriangle,
  ArrowLeft,
  Check,
  CheckCircle2,
  // Gene - Dec 21, 2026: chevrons for inline child task expansion in SQL Converter
  ChevronDown,
  ChevronRight,
  // Gene - Dec, 19, 2026: icon for View SQL buttons
  Code2,
  Copy,
  Database,
  Download,
  FileCode2,
  FolderOpen,
  FolderPlus,
  FolderSync,
  GitCompare,
  History,
  LayoutGrid,
  Link,
  Link2,
  List,
  Network,
  Pencil,
  RefreshCw,
  ScanSearch,
  Sparkles,
  // Gene - Dec, 22, 2026: SquarePen and tooltip button for saved folder actions
  SquarePen,
  Table2,
  Trash2,
  Upload,
  X
} from 'lucide-vue-next'
import ActionIconButton from '@/components/shared/ActionIconButton.vue'
const ProgramGraphCanvas = defineAsyncComponent(() => import('@/components/studio/ProgramGraphCanvas.vue'))
// Gene - Dec, 19, 2026: SQL viewer panel inside Database Map program details
const ProgramSqlPanel = defineAsyncComponent(() => import('@/components/studio/ProgramSqlPanel.vue'))
// Gene - Dec 21, 2026: inline child task tree for SQL Converter first column
import ProgramTaskTree from '@/components/studio/ProgramTaskTree.vue'
import SchemaGraphCanvas from '@/components/studio/SchemaGraphCanvas.vue'
// Gene - Dec 22, 2026: Inline child column tree and interactive column impact graph components
const ColumnGraphCanvas = defineAsyncComponent(() => import('@/components/studio/ColumnGraphCanvas.vue'))
// Gene - Dec, 25, 2026: Lazy-load SchemaDiffModal and SchemaImpactModal to keep Database Map lean
const SchemaDiffModal = defineAsyncComponent(() => import('@/components/studio/SchemaDiffModal.vue'))
const SchemaImpactModal = defineAsyncComponent(() => import('@/components/studio/SchemaImpactModal.vue'))
const SchemaAdvisorModal = defineAsyncComponent(() => import('@/components/studio/SchemaAdvisorModal.vue'))
import TableColumnTree from '@/components/studio/TableColumnTree.vue'
// Gene - Dec 22, 2026: Reusable per-record audit history drawer
import RecordHistoryDrawer from '@/components/shared/RecordHistoryDrawer.vue'
import { apiRequest, apiUpload, pollJob } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import { useJobsStore } from '@/stores/jobs'
import { useUiStore } from '@/stores/ui'

const auth = useAuthStore()
const jobsStore = useJobsStore()
const ui = useUiStore()
const route = useRoute()
const router = useRouter()

// Gene - Dec 22, 2026: Refs and helpers for search focus shortcut, copy actions, and URL deep-link sync
const tableSearchRef = ref(null)
const tableGridSearchRef = ref(null)
const tableMapSearchRef = ref(null)
const linkSearchRef = ref(null)
const programSearchRef = ref(null)
const programGridSearchRef = ref(null)
const programMapSearchRef = ref(null)
const sqlSearchRef = ref(null)
const copiedKey = ref('')
// Gene - Dec, 25, 2026: modal state for Schema Diff and Blast-Radius Impact Report
const showDiffModal = ref(false)
const impactTarget = ref(null)
// Gene - Dec 30, 2026: SQL Index Advisor and Table/Program cross-stack ecosystem state
const showAdvisorModal = ref(false)
const loadingAdvisor = ref(false)
const advisorReport = ref(null)
const tableCrossLinks = ref({ missing_indexes: [], api_endpoints: [], playbook: [] })
const programCrossLinks = ref({ api_endpoints: [], help_guides: [], draft_guide_query: null, broker_query: '' })
const hasTableCrossLinks = computed(() =>
  Boolean(
    tableCrossLinks.value.missing_indexes?.length ||
    tableCrossLinks.value.api_endpoints?.length ||
    tableCrossLinks.value.playbook?.length
  )
)
const hasProgramCrossLinks = computed(() =>
  Boolean(
    programCrossLinks.value.api_endpoints?.length ||
    programCrossLinks.value.help_guides?.length ||
    programCrossLinks.value.draft_guide_query ||
    programCrossLinks.value.broker_query
  )
)
let copiedTimer = null
let hydratingFromUrl = false
let tablesHavePreviews = false
let programsHavePreviews = false
let tableDetailSeq = 0
let tableGraphSeq = 0
let columnGraphSeq = 0
let programDetailSeq = 0
let programGraphSeq = 0
let programSqlSeq = 0
// Gene - Dec 26, 2026: Track stale-request sequences, debounce timers, and active async job polling AbortController
let linksSeq = 0
let linkUsagesSeq = 0
let activeJobAbort = null
const activeDebounceTimers = new Set()

const canScan = computed(() => auth.hasPermission('schema_map.scan'))

const loadingSummary = ref(true)
const scan = ref(null)
const facets = reactive({ data_sources: [], folders: [], program_folders: [] })
const capabilities = reactive({ local_scan_enabled: false, scan_root_restricted: false, rust_scanner_available: false, sqlcmd_available: false })

const mainTab = ref('tables')
const detailTab = ref('map')
// Gene - Dec 19, 2026: Table & Program view modes (split list, card grid, full map), drawers, and unified cross-entity trail
const tableViewMode = ref('split')
const drawerOpen = ref(false)
const programViewMode = ref('split')
const programDrawerOpen = ref(false)
const programDetailTab = ref('map')
const navHistory = ref([])

// Gene - Dec 19, 2026: 2-Way Update Panel & Saved Scan Folders state
const showUpdatePanel = ref(false)
const savedFolders = ref([])
// Gene - Dec 22, 2026: Track saved scan folder selected for audit history drawer
const historyFolder = ref(null)
const scanningFolderId = ref(null)
const snapshotDragging = ref(false)
// Gene - Dec 21, 2026: track live snapshot upload progress, processing phase, and completion summary
const snapshotUpload = reactive({
  active: false,
  phase: 'idle', // idle | uploading | processing | done | error
  fileName: '',
  fileSize: 0,
  loadedBytes: 0,
  percent: 0,
  elapsedSec: 0,
  error: '',
  result: null
})
let snapshotUploadTimer = null
const folderModalOpen = ref(false)
const editingFolderId = ref(null)
const savingFolder = ref(false)
const folderForm = reactive({
  name: '',
  source_dir: '',
  skip_unused: true,
  include_orphans: false,
  sync_sql: true,
  sql_server: 'localhost',
  sql_database: 'myFLODemo',
  sql_auth_mode: 'windows',
  sql_user: '',
  is_default: false
})
const browserOpen = ref(false)
const browserLoading = ref(false)
const browserState = reactive({ current_path: '', parent_path: '', has_datasources_xml: false, entries: [] })
const passwordPromptFolder = ref(null)
const sqlPromptPassword = ref('')
const defaultFolder = computed(() => savedFolders.value.find((f) => f.is_default) || savedFolders.value[0] || null)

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
// Gene - Dec, 22, 2026: batch size and lazy-load scroll state for the table list
const TABLE_PAGE_SIZE = 60
const loadingMoreTables = ref(false)
const tablesExhausted = ref(false)
const tableListScrollRef = ref(null)
const hasMoreTables = computed(() => !tablesExhausted.value && tables.value.length < tablesTotal.value)
let tablesRequestSeq = 0
let tablesPagedMode = false
const selectedTableId = ref(null)
const tableDetail = ref(null)
const loadingDetail = ref(false)
const tableGraph = ref(null)
const loadingGraph = ref(false)
const graphMinConfidence = ref('medium')

// Gene - Dec 22, 2026: Expandable table child columns and Column Focus state
const selectedColumnId = ref(null)
const columnDetail = ref(null)
const loadingColumnDetail = ref(false)
const columnGraph = ref(null)
const loadingColumnGraph = ref(false)
const columnDetailTab = ref('map')
const columnGraphScope = ref('all')
const columnGraphMinConf = ref('low')
const columnGraphProgFilter = ref('all')
const columnGraphShowCallers = ref(true)
const colProgramView = ref('direct')
const callerSearch = ref('')
const colUsageFilters = reactive({ q: '', role: 'all', access: 'all' })
const expandedTableId = ref(null)
const tableColumnsCache = reactive({})
const loadingTableColsId = ref(null)
let columnRequestSeq = 0
const selectedTableInSplitList = computed(() =>
  tables.value.some((t) => t.id === selectedTableId.value)
)
const activeTableSummary = computed(() => tableDetail.value?.table || null)
const colRolePills = computed(() => {
  const rc = columnDetail.value?.role_counts || {}
  return [
    { id: 'all', label: 'All', count: rc.all || 0 },
    { id: 'write', label: 'Writes', count: rc.write || 0 },
    { id: 'update', label: 'Updates', count: rc.update || 0 },
    { id: 'form', label: 'Form', count: rc.form || 0 },
    { id: 'call_arg', label: 'Call Arg', count: rc.call_arg || 0 },
    { id: 'sql_where', label: 'SQL Where', count: rc.sql_where || 0 },
    { id: 'filter', label: 'Filters', count: rc.filter || 0 },
    { id: 'link', label: 'Links', count: rc.link || 0 },
    { id: 'init', label: 'Init', count: rc.init || 0 },
    { id: 'expr_ref', label: 'Expr Ref', count: rc.expr_ref || 0 },
    { id: 'direct_sql', label: 'Direct SQL', count: rc.direct_sql || 0 },
    { id: 'called', label: 'Has Callers', count: rc.called || 0 },
    { id: 'select_only', label: 'Select Only', count: rc.select_only || 0 }
  ]
})
const filteredCallerPrograms = computed(() => {
  const list = columnDetail.value?.caller_programs || []
  const q = callerSearch.value.trim().toLowerCase()
  if (!q) return list
  const idTerm = q.startsWith('#') ? q.slice(1).trim() : q
  return list.filter((cp) => {
    const targetsHay = (cp.called_programs || []).map((t) => `${t.program_name} ${t.program_id}`).join(' ')
    const hay = `${cp.program_name || ''} ${cp.program_file || ''} ${cp.program_folder || ''} ${targetsHay}`.toLowerCase()
    return hay.includes(q) || String(cp.program_id) === idTerm
  })
})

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
const programFilters = reactive({
  q: '',
  folder: '',
  task_type: 'all',
  has_tables: 'all',
  has_calls: 'all',
  // Gene - Dec, 19, 2026: filter by converted SQL presence
  has_sql: 'all',
  write_only: 'all',
  // Gene - Dec 21, 2026: default program list sort to ascending program ID
  sort: 'id'
})
const programsList = ref([])
const programsTotal = ref(0)
const programPage = ref(1)
const loadingPrograms = ref(false)
// Gene - Dec, 22, 2026: batch size and lazy-load scroll state for the program lists
const PROGRAM_PAGE_SIZE = 60
const loadingMorePrograms = ref(false)
const programsExhausted = ref(false)
const programListScrollRef = ref(null)
const sqlProgramListScrollRef = ref(null)
const hasMorePrograms = computed(() => !programsExhausted.value && programsList.value.length < programsTotal.value)
let programsRequestSeq = 0
let programsPagedMode = false
const selectedProgramId = ref(null)
const programDetail = ref(null)
const loadingProgramDetail = ref(false)
const programGraph = ref(null)
const loadingProgramGraph = ref(false)
const programGraphScope = ref('all')
// Gene - Dec, 19, 2026: state for program SQL viewer and caller binding preview
const programSqlData = ref(null)
const loadingProgramSql = ref(false)
const pendingCallerId = ref(null)
// Gene - Dec 21, 2026: collapsible left program picker in SQL Converter tab
const sqlPickerOpen = ref(true)
// Gene - Dec 21, 2026: inline task tree state for SQL Converter first column
const sqlSelectedTaskKey = ref('all')
const sqlHideLogicOnly = ref(false)
const sqlActiveProgramExpanded = ref(true)
const selectedProgramInSqlList = computed(() =>
  programsList.value.some((p) => p.program_id === selectedProgramId.value)
)
const activeSqlProgramSummary = computed(() =>
  programSqlData.value?.program || programDetail.value?.program || null
)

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
    { label: 'Tables', value: Number(scan.value.tables_count || 0).toLocaleString(), sub: `${scan.value.pk_tables_count || 0} with PK`, targetTab: 'tables' },
    { label: 'Columns', value: Number(scan.value.columns_count || 0).toLocaleString(), sub: 'XML + SQL merged', targetTab: 'tables' },
    { label: 'Table Links', value: Number(scan.value.links_count || 0).toLocaleString(), sub: `${scan.value.sql_fk_count || 0} SQL FKs`, targetTab: 'links' },
    { label: 'Program Links', value: Number(scan.value.program_calls_count || 0).toLocaleString(), sub: 'Calls & Call By Name', targetTab: 'programs' },
    { label: 'Indexes', value: Number(scan.value.indexes_count || 0).toLocaleString(), sub: `${scan.value.sql_indexes_count || 0} in SQL Server`, targetTab: 'tables' },
    { label: 'Programs', value: Number(scan.value.programs_scanned || 0).toLocaleString(), sub: `${scan.value.programs_skipped_unused || 0} unused skipped`, targetTab: 'programs' },
    // Gene - Dec 21, 2026: SQL Tasks KPI links straight to the SQL Converter workbench
    { label: 'SQL Tasks', value: Number(scan.value.sql_tasks_count || 0).toLocaleString(), sub: 'Converted T-SQL tasks', targetTab: 'sql', accentClass: 'text-sky-700 dark:text-sky-300' }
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

function taskTypeLabel(t) {
  return { B: 'Batch', O: 'Online', R: 'Rich Client', W: 'Browser' }[t] || t
}

function callKindLabel(k) {
  return {
    call_prog: 'Call Program',
    call_by_name: 'Call By Name',
    call_prog_expr: 'CallProg()'
  }[k] || k
}

// Gene - Dec 22, 2026: Labels and badge colors for per-column program usage roles
function colUsageKindLabel(k) {
  return {
    select: 'Select',
    range: 'Range',
    locate: 'Locate',
    link: 'Link',
    init: 'Init',
    update: 'Update',
    form: 'Form',
    call_arg: 'Call Arg',
    sql_where: 'SQL Where',
    expr_ref: 'Expr',
    direct_sql: 'Direct SQL'
  }[k] || k
}

function colUsageKindBadgeClass(k) {
  const base = 'rounded px-1.5 py-0.5 text-[9.5px] font-semibold'
  if (k === 'update') return `${base} bg-amber-100 text-amber-800 dark:bg-amber-950/50 dark:text-amber-300`
  if (k === 'direct_sql') return `${base} bg-sky-100 text-sky-800 dark:bg-sky-950/50 dark:text-sky-300`
  if (k === 'form') return `${base} bg-teal-50 text-teal-700 dark:bg-teal-950/40 dark:text-teal-300`
  if (k === 'call_arg') return `${base} bg-indigo-100 text-indigo-800 dark:bg-indigo-950/50 dark:text-indigo-300`
  if (k === 'sql_where') return `${base} bg-cyan-50 text-cyan-800 dark:bg-cyan-950/40 dark:text-cyan-300`
  if (k === 'link') return `${base} bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]`
  if (k === 'range' || k === 'locate') return `${base} bg-blue-50 text-blue-700 dark:bg-blue-950/40 dark:text-blue-300`
  if (k === 'init') return `${base} bg-indigo-50 text-indigo-700 dark:bg-indigo-950/40 dark:text-indigo-300`
  if (k === 'expr_ref') return `${base} bg-purple-50 text-purple-700 dark:bg-purple-950/40 dark:text-purple-300`
  return `${base} bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300`
}

function debounce(fn, ms = 250) {
  let timer = null
  return () => {
    if (timer) {
      clearTimeout(timer)
      activeDebounceTimers.delete(timer)
    }
    timer = setTimeout(() => {
      activeDebounceTimers.delete(timer)
      timer = null
      fn()
    }, ms)
    activeDebounceTimers.add(timer)
  }
}

// const debouncedLoadTables = debounce(() => { tablePage.value = 1; loadTables() })
// Gene - Dec, 22, 2026: reset scroll and exhausted flag when table search changes
const debouncedLoadTables = debounce(() => { resetTablePageAndLoad() })
const debouncedReloadDetail = debounce(() => { if (selectedTableId.value) loadTableDetail(selectedTableId.value) })
// Gene - Dec 22, 2026: Debounced search reload for Column Focus All Programs tab
const debouncedReloadColumnDetail = debounce(() => {
  if (selectedTableId.value && selectedColumnId.value) {
    loadColumnDetail(selectedTableId.value, selectedColumnId.value)
  }
})
const debouncedLoadLinks = debounce(() => { linkPage.value = 1; loadLinks() })
// const debouncedLoadPrograms = debounce(() => { programPage.value = 1; loadPrograms() })
// Gene - Dec, 22, 2026: reset scroll and exhausted flag when program search changes
const debouncedLoadPrograms = debounce(() => { resetProgramPageAndLoad() })

async function loadSummary() {
  loadingSummary.value = true
  try {
    const res = await apiRequest('/api/v1/schema-map/summary')
    scan.value = res.scan
    facets.data_sources = res.facets?.data_sources || []
    facets.folders = res.facets?.folders || []
    facets.program_folders = res.facets?.program_folders || []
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

// function resetTablePageAndLoad() {
//   tablePage.value = 1
//   loadTables()
// }
//
// async function loadTables() {
//   if (!scan.value) return
//   loadingTables.value = true
//   try {
//     const qs = new URLSearchParams({
//       q: tableFilters.q,
//       data_source: tableFilters.data_source,
//       folder: tableFilters.folder,
//       has_links: tableFilters.has_links,
//       pk_status: tableFilters.pk_status,
//       sync_status: tableFilters.sync_status,
//       sort: tableFilters.sort,
//       page: String(tablePage.value),
//       page_size: '40'
//     })
//     const res = await apiRequest(`/api/v1/schema-map/tables?${qs.toString()}`)
//     tables.value = res.items || []
//     tablesTotal.value = res.total || 0
//     if (!selectedTableId.value && tables.value.length > 0) {
//       selectTable(tables.value[0].id)
//     }
//   } catch (err) {
//     ui.notify(err.message || 'Failed to load tables', 'error')
//   } finally {
//     loadingTables.value = false
//   }
// }
// Gene - Dec, 22, 2026: support scroll lazy loading with dedup and stale-response guards
function resetTablePageAndLoad() {
  tablePage.value = 1
  tablesExhausted.value = false
  tablesPagedMode = false
  if (tableListScrollRef.value) {
    tableListScrollRef.value.scrollTop = 0
  }
  loadTables({ append: false })
}

async function loadTables({ append = false, skipAutoSelect = false } = {}) {
  if (!scan.value) return
  if (append && (loadingTables.value || loadingMoreTables.value || !hasMoreTables.value)) return
  const targetPage = append ? tablePage.value + 1 : tablePage.value
  const requestedPreviews = tableViewMode.value === 'grid'
  const reqId = ++tablesRequestSeq
  if (append) {
    loadingMoreTables.value = true
  } else {
    loadingTables.value = true
    loadingMoreTables.value = false
  }
  try {
    const qs = new URLSearchParams({
      q: tableFilters.q,
      data_source: tableFilters.data_source,
      folder: tableFilters.folder,
      has_links: tableFilters.has_links,
      pk_status: tableFilters.pk_status,
      sync_status: tableFilters.sync_status,
      sort: tableFilters.sort,
      page: String(targetPage),
      page_size: String(TABLE_PAGE_SIZE),
      include_previews: requestedPreviews ? 'true' : 'false'
    })
    const res = await apiRequest(`/api/v1/schema-map/tables?${qs.toString()}`)
    if (reqId !== tablesRequestSeq) return
    const incoming = res.items || []
    tablesTotal.value = res.total || 0
    if (append) {
      const seen = new Set(tables.value.map((t) => t.id))
      const uniqueIncoming = incoming.filter((t) => !seen.has(t.id))
      if (uniqueIncoming.length > 0) {
        tables.value = [...tables.value, ...uniqueIncoming]
      }
      tablePage.value = targetPage
      tablesPagedMode = false
      tablesHavePreviews = tablesHavePreviews && requestedPreviews
      tablesExhausted.value = incoming.length === 0 || tables.value.length >= tablesTotal.value
    } else {
      tables.value = incoming
      tablesPagedMode = targetPage > 1
      tablesHavePreviews = requestedPreviews
      tablesExhausted.value = incoming.length === 0 || incoming.length >= tablesTotal.value
      if (!skipAutoSelect && !selectedTableId.value && tables.value.length > 0) {
        selectTable(tables.value[0].id)
      }
    }
  } catch (err) {
    if (reqId === tablesRequestSeq) {
      ui.notify(err.message || 'Failed to load tables', 'error')
    }
  } finally {
    if (reqId === tablesRequestSeq) {
      if (append) {
        loadingMoreTables.value = false
      } else {
        loadingTables.value = false
      }
    }
  }
}

function loadMoreTables() {
  loadTables({ append: true })
}

function handleTableListScroll(event) {
  if (loadingTables.value || loadingMoreTables.value || !hasMoreTables.value) return
  const el = event?.currentTarget || event?.target || tableListScrollRef.value
  if (!el) return
  if (el.scrollHeight - el.scrollTop - el.clientHeight <= 180) {
    loadMoreTables()
  }
}

function pushNavHistory(kind, id, name, extra = {}) {
  if (!kind || !id || !name) return
  const existingIdx = navHistory.value.findIndex((item) => item.kind === kind && item.id === id)
  if (existingIdx !== -1) {
    navHistory.value = navHistory.value.slice(0, existingIdx + 1)
    return
  }
  const next = [...navHistory.value, { kind, id, name, ...extra }]
  navHistory.value = next.length > 8 ? next.slice(next.length - 8) : next
}

// function setTableViewMode(mode) {
//   tableViewMode.value = mode
//   if (mode !== 'grid') {
//     drawerOpen.value = false
//   }
//   if (mode === 'map' && selectedTableId.value) {
//     loadTableGraph(selectedTableId.value)
//   }
// }
//
// function setProgramViewMode(mode) {
//   programViewMode.value = mode
//   if (mode !== 'grid') {
//     programDrawerOpen.value = false
//   }
//   if (mode === 'map' && selectedProgramId.value) {
//     loadProgramGraph(selectedProgramId.value)
//   }
// }
// Gene - Dec, 22, 2026: reset list batches when switching between paged grid and scrolled split list
function setTableViewMode(mode) {
  tableViewMode.value = mode
  if (mode !== 'grid') {
    drawerOpen.value = false
  }
  if (mode === 'map' && selectedTableId.value) {
    if (selectedColumnId.value) {
      loadColumnGraph(selectedTableId.value, selectedColumnId.value)
    } else {
      loadTableGraph(selectedTableId.value)
    }
  }
  if (mode === 'split' && tablesPagedMode) {
    resetTablePageAndLoad()
  } else if (mode === 'grid' && (tables.value.length > TABLE_PAGE_SIZE || (tables.value.length > 0 && !tablesHavePreviews))) {
    resetTablePageAndLoad()
  }
  syncUrlQuery()
}

function setProgramViewMode(mode) {
  programViewMode.value = mode
  if (mode !== 'grid') {
    programDrawerOpen.value = false
  }
  if (mode === 'map' && selectedProgramId.value) {
    loadProgramGraph(selectedProgramId.value)
  }
  if (mode === 'split' && programsPagedMode) {
    resetProgramPageAndLoad()
  } else if (mode === 'grid' && (programsList.value.length > PROGRAM_PAGE_SIZE || (programsList.value.length > 0 && !programsHavePreviews))) {
    resetProgramPageAndLoad()
  }
  syncUrlQuery()
}

function visitHistoryItem(item) {
  if (item.kind === 'program') {
    mainTab.value = 'programs'
    drawerOpen.value = false
    selectProgram(item.id, { fromTrail: true, openDrawer: programViewMode.value === 'grid' })
  } else if (item.kind === 'column') {
    mainTab.value = 'tables'
    programDrawerOpen.value = false
    selectColumn(item.tableId, item.columnId, { fromTrail: true, openDrawer: tableViewMode.value === 'grid' })
  } else {
    mainTab.value = 'tables'
    programDrawerOpen.value = false
    selectTable(item.id, { fromTrail: true, openDrawer: tableViewMode.value === 'grid' })
  }
}

function goBackHistory() {
  if (navHistory.value.length <= 1) return
  navHistory.value = navHistory.value.slice(0, -1)
  visitHistoryItem(navHistory.value[navHistory.value.length - 1])
}

async function selectTable(id, opts = {}) {
  if (!id) return
  selectedTableId.value = id
  colSearch.value = ''
  connSearch.value = ''
  if (!opts.keepColumn) {
    selectedColumnId.value = null
    columnDetail.value = null
    columnGraph.value = null
  }
  expandedTableId.value = id
  if (opts.openDrawer && tableViewMode.value === 'grid') {
    drawerOpen.value = true
  }
  // Gene - Dec 22, 2026: Skip graph fetch when Table inspector is not viewing the Map tab
  const tasks = [loadTableDetail(id)]
  loadTableCrossLinks(id)
  if (detailTab.value === 'map' || tableViewMode.value === 'map') {
    tasks.push(loadTableGraph(id))
  }
  syncUrlQuery()
  await Promise.all(tasks)
  const resolvedName = tableDetail.value?.table?.name
  if (!opts.fromTrail && !opts.keepColumn && resolvedName) {
    pushNavHistory('table', id, resolvedName)
  }
}

// Gene - Dec 22, 2026: Lazy-load table graph only when entering Map sub-tab and keep URL in sync
function selectDetailTab(tab) {
  detailTab.value = tab
  // Gene - Dec 26, 2026: Match actual API response field center_table_id instead of nonexistent center_table.id
  if (tab === 'map' && selectedTableId.value && tableGraph.value?.center_table_id !== selectedTableId.value) {
    loadTableGraph(selectedTableId.value)
  }
  syncUrlQuery()
}

function selectColumnDetailTab(tab) {
  columnDetailTab.value = tab
  // Gene - Dec 26, 2026: Match actual API response field center_column.column_id
  if (
    tab === 'map' &&
    selectedTableId.value &&
    selectedColumnId.value &&
    columnGraph.value?.center_column?.column_id !== selectedColumnId.value
  ) {
    loadColumnGraph(selectedTableId.value, selectedColumnId.value)
  }
  syncUrlQuery()
}

// Gene - Dec 22, 2026: Inline table column tree expansion, caching, and Column Focus navigation
function handleTableRowClick(tableId) {
  if (selectedTableId.value === tableId && selectedColumnId.value !== null) {
    clearColumnFocus()
    expandedTableId.value = tableId
    return
  }
  selectTable(tableId)
}

async function toggleTableColumnsExpand(tableId) {
  if (expandedTableId.value === tableId) {
    expandedTableId.value = null
    return
  }
  expandedTableId.value = tableId
  if (!tableColumnsCache[tableId]) {
    await loadTableColumnsForTree(tableId)
  }
}

async function loadTableColumnsForTree(tableId) {
  loadingTableColsId.value = tableId
  try {
    const res = await apiRequest(`/api/v1/schema-map/tables/${tableId}/columns`)
    tableColumnsCache[tableId] = res.items || []
  } catch (err) {
    ui.notify(err.message || 'Failed to load table columns', 'error')
  } finally {
    if (loadingTableColsId.value === tableId) {
      loadingTableColsId.value = null
    }
  }
}

function clearColumnFocus() {
  selectedColumnId.value = null
  columnDetail.value = null
  columnGraph.value = null
  if (detailTab.value === 'map' && selectedTableId.value && tableGraph.value?.center_table_id !== selectedTableId.value) {
    loadTableGraph(selectedTableId.value)
  }
  syncUrlQuery()
}

function handleSelectColumnEvent(payload) {
  if (!payload?.tableId || !payload?.columnId) return
  selectColumn(payload.tableId, payload.columnId, { openDrawer: tableViewMode.value === 'grid' })
}

function jumpToColumnOrTable(tableId, columnId) {
  if (!tableId) return
  if (columnId) {
    selectColumn(tableId, columnId, { openDrawer: tableViewMode.value === 'grid' })
  } else {
    selectTable(tableId, { openDrawer: tableViewMode.value === 'grid' })
  }
}

async function selectColumn(tableId, columnId, opts = {}) {
  if (!tableId || !columnId) return
  const switchingTable = selectedTableId.value !== tableId
  const switchingCol = selectedColumnId.value !== columnId || switchingTable
  selectedTableId.value = tableId
  selectedColumnId.value = columnId
  expandedTableId.value = tableId
  if (switchingCol) {
    colUsageFilters.q = ''
    colUsageFilters.role = 'all'
    colUsageFilters.access = 'all'
    colProgramView.value = 'direct'
    callerSearch.value = ''
  }
  if (opts.tab) {
    columnDetailTab.value = opts.tab
  } else if (switchingCol && tableViewMode.value !== 'map') {
    columnDetailTab.value = 'map'
  }
  if (opts.openDrawer && tableViewMode.value === 'grid') {
    drawerOpen.value = true
  }
  // Gene - Dec 22, 2026: Skip column graph fetch when viewing non-Map column sub-tabs
  const tasks = [loadColumnDetail(tableId, columnId)]
  if (columnDetailTab.value === 'map' || tableViewMode.value === 'map') {
    tasks.push(loadColumnGraph(tableId, columnId))
  }
  if (switchingTable || tableDetail.value?.table?.id !== tableId) {
    tasks.push(loadTableDetail(tableId))
  }
  syncUrlQuery()
  await Promise.all(tasks)
  const tblName = columnDetail.value?.table?.name
  const colName = columnDetail.value?.column?.name
  if (!opts.fromTrail && tblName && colName) {
    pushNavHistory('column', `col:${tableId}:${columnId}`, `${tblName}.${colName}`, { tableId, columnId })
  }
}

async function loadColumnDetail(tableId, columnId) {
  const reqId = ++columnRequestSeq
  loadingColumnDetail.value = true
  try {
    const qs = new URLSearchParams({
      usage_q: colUsageFilters.q,
      usage_role: colUsageFilters.role,
      access: colUsageFilters.access
    })
    const res = await apiRequest(`/api/v1/schema-map/tables/${tableId}/columns/${columnId}?${qs.toString()}`)
    if (reqId === columnRequestSeq) {
      columnDetail.value = res
    }
  } catch (err) {
    if (reqId === columnRequestSeq) {
      ui.notify(err.message || 'Failed to load column details', 'error')
    }
  } finally {
    if (reqId === columnRequestSeq) {
      loadingColumnDetail.value = false
    }
  }
}

async function loadColumnGraph(tableId, columnId) {
  if (!tableId || !columnId) return
  const reqId = ++columnGraphSeq
  loadingColumnGraph.value = true
  try {
    const maxTbl = tableViewMode.value === 'map' ? 28 : 16
    const maxPrg = tableViewMode.value === 'map' ? 20 : 14
    const qs = new URLSearchParams({
      scope: columnGraphScope.value,
      min_confidence: columnGraphMinConf.value,
      program_filter: columnGraphProgFilter.value,
      include_callers: columnGraphShowCallers.value ? 'true' : 'false',
      max_tables: String(maxTbl),
      max_programs: String(maxPrg)
    })
    const res = await apiRequest(`/api/v1/schema-map/tables/${tableId}/columns/${columnId}/graph?${qs.toString()}`)
    if (reqId === columnGraphSeq) {
      columnGraph.value = res
    }
  } catch {
    if (reqId === columnGraphSeq) {
      columnGraph.value = null
    }
  } finally {
    if (reqId === columnGraphSeq) {
      loadingColumnGraph.value = false
    }
  }
}

async function loadTableDetail(id) {
  const reqId = ++tableDetailSeq
  loadingDetail.value = true
  try {
    const qs = new URLSearchParams({
      usage_q: usageFilters.q,
      usage_kind: usageFilters.kind
    })
    const res = await apiRequest(`/api/v1/schema-map/tables/${id}?${qs.toString()}`)
    if (reqId !== tableDetailSeq) return
    tableDetail.value = res
    if (res?.columns) {
      tableColumnsCache[id] = res.columns
    }
  } catch (err) {
    if (reqId === tableDetailSeq) {
      ui.notify(err.message || 'Failed to load table details', 'error')
    }
  } finally {
    if (reqId === tableDetailSeq) {
      loadingDetail.value = false
    }
  }
}

async function loadTableGraph(id) {
  const reqId = ++tableGraphSeq
  loadingGraph.value = true
  try {
    const maxN = tableViewMode.value === 'map' ? 24 : 14
    const res = await apiRequest(`/api/v1/schema-map/tables/${id}/graph?min_confidence=${graphMinConfidence.value}&max_neighbors=${maxN}`)
    if (reqId === tableGraphSeq) {
      tableGraph.value = res
    }
  } catch {
    if (reqId === tableGraphSeq) {
      tableGraph.value = null
    }
  } finally {
    if (reqId === tableGraphSeq) {
      loadingGraph.value = false
    }
  }
}

async function loadLinks() {
  if (!scan.value) return
  const reqId = ++linksSeq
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
    if (reqId !== linksSeq) return
    linksList.value = res.items || []
    linksTotal.value = res.total || 0
  } catch (err) {
    if (reqId !== linksSeq) return
    ui.notify(err.message || 'Failed to load links', 'error')
  } finally {
    if (reqId === linksSeq) {
      loadingLinks.value = false
    }
  }
}

// function resetProgramPageAndLoad() {
//   programPage.value = 1
//   loadPrograms()
// }
//
// async function loadPrograms() {
//   if (!scan.value) return
//   loadingPrograms.value = true
//   try {
//     const qs = new URLSearchParams({
//       q: programFilters.q,
//       folder: programFilters.folder,
//       task_type: programFilters.task_type,
//       has_tables: programFilters.has_tables,
//       has_calls: programFilters.has_calls,
//       // Gene - Dec, 19, 2026: forward has_sql filter
//       has_sql: programFilters.has_sql,
//       write_only: programFilters.write_only,
//       sort: programFilters.sort,
//       page: String(programPage.value),
//       page_size: '40'
//     })
//     const res = await apiRequest(`/api/v1/schema-map/programs?${qs.toString()}`)
//     programsList.value = res.items || []
//     programsTotal.value = res.total || 0
//     if (!selectedProgramId.value && programsList.value.length > 0) {
//       selectProgram(programsList.value[0].program_id)
//     }
//   } catch (err) {
//     ui.notify(err.message || 'Failed to load programs', 'error')
//   } finally {
//     loadingPrograms.value = false
//   }
// }
// Gene - Dec, 22, 2026: support scroll lazy loading for Programs and SQL Converter lists
function resetProgramPageAndLoad() {
  programPage.value = 1
  programsExhausted.value = false
  programsPagedMode = false
  if (programListScrollRef.value) {
    programListScrollRef.value.scrollTop = 0
  }
  if (sqlProgramListScrollRef.value) {
    sqlProgramListScrollRef.value.scrollTop = 0
  }
  loadPrograms({ append: false })
}

async function loadPrograms({ append = false, skipAutoSelect = false } = {}) {
  if (!scan.value) return
  if (append && (loadingPrograms.value || loadingMorePrograms.value || !hasMorePrograms.value)) return
  const targetPage = append ? programPage.value + 1 : programPage.value
  const requestedPreviews = programViewMode.value === 'grid' && mainTab.value === 'programs'
  const reqId = ++programsRequestSeq
  if (append) {
    loadingMorePrograms.value = true
  } else {
    loadingPrograms.value = true
    loadingMorePrograms.value = false
  }
  try {
    const qs = new URLSearchParams({
      q: programFilters.q,
      folder: programFilters.folder,
      task_type: programFilters.task_type,
      has_tables: programFilters.has_tables,
      has_calls: programFilters.has_calls,
      has_sql: programFilters.has_sql,
      write_only: programFilters.write_only,
      sort: programFilters.sort,
      page: String(targetPage),
      page_size: String(PROGRAM_PAGE_SIZE),
      include_previews: requestedPreviews ? 'true' : 'false'
    })
    const res = await apiRequest(`/api/v1/schema-map/programs?${qs.toString()}`)
    if (reqId !== programsRequestSeq) return
    const incoming = res.items || []
    programsTotal.value = res.total || 0
    if (append) {
      const seen = new Set(programsList.value.map((p) => p.program_id))
      const uniqueIncoming = incoming.filter((p) => !seen.has(p.program_id))
      if (uniqueIncoming.length > 0) {
        programsList.value = [...programsList.value, ...uniqueIncoming]
      }
      programPage.value = targetPage
      programsPagedMode = false
      programsHavePreviews = programsHavePreviews && requestedPreviews
      programsExhausted.value = incoming.length === 0 || programsList.value.length >= programsTotal.value
    } else {
      programsList.value = incoming
      programsPagedMode = targetPage > 1
      programsHavePreviews = requestedPreviews
      programsExhausted.value = incoming.length === 0 || incoming.length >= programsTotal.value
      if (!skipAutoSelect && !selectedProgramId.value && programsList.value.length > 0) {
        selectProgram(programsList.value[0].program_id)
      }
    }
  } catch (err) {
    if (reqId === programsRequestSeq) {
      ui.notify(err.message || 'Failed to load programs', 'error')
    }
  } finally {
    if (reqId === programsRequestSeq) {
      if (append) {
        loadingMorePrograms.value = false
      } else {
        loadingPrograms.value = false
      }
    }
  }
}

function loadMorePrograms() {
  loadPrograms({ append: true })
}

function handleProgramListScroll(event) {
  if (loadingPrograms.value || loadingMorePrograms.value || !hasMorePrograms.value) return
  const el = event?.currentTarget || event?.target
  if (!el) return
  if (el.scrollHeight - el.scrollTop - el.clientHeight <= 180) {
    loadMorePrograms()
  }
}

// async function selectProgram(programId, opts = {}) {
//   if (!programId) return
//   selectedProgramId.value = programId
//   if (opts.openDrawer && programViewMode.value === 'grid') {
//     programDrawerOpen.value = true
//   }
//   await Promise.all([loadProgramDetail(programId), loadProgramGraph(programId)])
//   const resolvedName = programDetail.value?.program?.name
//   if (!opts.fromTrail && resolvedName) {
//     pushNavHistory('program', programId, resolvedName)
//   }
// }
// Gene - Dec, 19, 2026: support opening straight to SQL tab and preloading caller bindings
async function selectProgram(programId, opts = {}) {
  if (!programId) return
  const switchingProgram = selectedProgramId.value !== programId
  selectedProgramId.value = programId
  if (switchingProgram) {
    programSqlData.value = null
    // Gene - Dec 21, 2026: reset inline SQL child task selection and auto-expand the newly selected program
    sqlSelectedTaskKey.value = 'all'
    sqlActiveProgramExpanded.value = true
  }
  if (opts.tab) {
    programDetailTab.value = opts.tab
  }
  if (opts.callerProgramId !== undefined) {
    pendingCallerId.value = opts.callerProgramId
  } else if (switchingProgram) {
    pendingCallerId.value = null
  }
  if (opts.openDrawer && mainTab.value !== 'sql' && programViewMode.value === 'grid') {
    programDrawerOpen.value = true
  }
  // Gene - Dec 21, 2026: skip graph fetch while browsing in dedicated SQL Converter tab for snappier switching
  // Gene - Dec 22, 2026: also skip graph fetch when Program inspector is viewing non-Map sub-tabs
  const tasks = [loadProgramDetail(programId)]
  loadProgramCrossLinks(programId)
  if (mainTab.value !== 'sql' && (programDetailTab.value === 'map' || programViewMode.value === 'map')) {
    tasks.push(loadProgramGraph(programId))
  }
  if (mainTab.value === 'sql' || programDetailTab.value === 'sql') {
    tasks.push(ensureProgramSqlLoaded(programId))
  }
  syncUrlQuery()
  await Promise.all(tasks)
  const resolvedName = programDetail.value?.program?.name
  if (!opts.fromTrail && resolvedName) {
    pushNavHistory('program', programId, resolvedName)
  }
}

async function selectProgramDetailTab(tab) {
  programDetailTab.value = tab
  if (tab === 'map' && selectedProgramId.value && programGraph.value?.center_program?.program_id !== selectedProgramId.value) {
    loadProgramGraph(selectedProgramId.value)
  }
  if (tab === 'sql' && selectedProgramId.value) {
    await ensureProgramSqlLoaded(selectedProgramId.value)
  }
  syncUrlQuery()
}

async function ensureProgramSqlLoaded(programId) {
  if (!programId) return
  if (programSqlData.value?.program?.program_id === programId) return
  await loadProgramSql(programId)
}

async function loadProgramSql(programId) {
  if (!programId) return
  const reqId = ++programSqlSeq
  loadingProgramSql.value = true
  try {
    const res = await apiRequest(`/api/v1/schema-map/programs/${programId}/sql`)
    if (reqId === programSqlSeq) {
      programSqlData.value = res
    }
  } catch (err) {
    if (reqId === programSqlSeq) {
      programSqlData.value = null
      ui.notify(err.message || 'Failed to load program SQL', 'error')
    }
  } finally {
    if (reqId === programSqlSeq) {
      loadingProgramSql.value = false
    }
  }
}

// Gene - Dec 21, 2026: clicking an already selected SQL program resets to All Tasks and expands its children
function handleSqlProgramClick(programId) {
  if (selectedProgramId.value === programId) {
    sqlSelectedTaskKey.value = 'all'
    sqlActiveProgramExpanded.value = true
    return
  }
  selectProgram(programId, { tab: 'sql' })
}

function handleSqlOpenProgram(payload) {
  if (!payload?.programId) return
  selectProgram(payload.programId, {
    openDrawer: mainTab.value !== 'sql' && programViewMode.value === 'grid',
    tab: payload.tab || 'sql',
    callerProgramId: payload.callerProgramId ?? null
  })
}

// Gene - Dec 21, 2026: jump to referenced table or full SQL Converter workbench from SQL panels
function handleSqlOpenTable(payload) {
  if (!payload?.tableId) return
  jumpToTable(payload.tableId)
}

// function openSqlWorkbench(programId, callerProgramId = null) {
//   if (!programId) return
//   drawerOpen.value = false
//   programDrawerOpen.value = false
//   mainTab.value = 'sql'
//   // Gene - Dec 21, 2026: always expand inline child tasks when jumping straight to SQL Converter
//   sqlActiveProgramExpanded.value = true
//   if (!programsList.value.length) loadPrograms()
//   selectProgram(programId, { tab: 'sql', callerProgramId })
// }
// Gene - Dec, 22, 2026: reset paged program state when jumping to the scrolled SQL list
function openSqlWorkbench(programId, callerProgramId = null) {
  if (!programId) return
  drawerOpen.value = false
  programDrawerOpen.value = false
  mainTab.value = 'sql'
  sqlActiveProgramExpanded.value = true
  if (!programsList.value.length || programsPagedMode) resetProgramPageAndLoad()
  selectProgram(programId, { tab: 'sql', callerProgramId })
}

async function loadProgramDetail(programId) {
  const reqId = ++programDetailSeq
  loadingProgramDetail.value = true
  try {
    const res = await apiRequest(`/api/v1/schema-map/programs/${programId}`)
    if (reqId === programDetailSeq) {
      programDetail.value = res
    }
  } catch (err) {
    if (reqId === programDetailSeq) {
      ui.notify(err.message || 'Failed to load program details', 'error')
    }
  } finally {
    if (reqId === programDetailSeq) {
      loadingProgramDetail.value = false
    }
  }
}

async function loadProgramGraph(programId) {
  if (!programId) return
  const reqId = ++programGraphSeq
  loadingProgramGraph.value = true
  try {
    const maxItems = programViewMode.value === 'map' ? 20 : 14
    const qs = new URLSearchParams({
      scope: programGraphScope.value,
      max_tables: String(maxItems),
      max_programs: String(maxItems)
    })
    const res = await apiRequest(`/api/v1/schema-map/programs/${programId}/graph?${qs.toString()}`)
    if (reqId === programGraphSeq) {
      programGraph.value = res
    }
  } catch {
    if (reqId === programGraphSeq) {
      programGraph.value = null
    }
  } finally {
    if (reqId === programGraphSeq) {
      loadingProgramGraph.value = false
    }
  }
}

// function switchMainTab(tab) {
//   mainTab.value = tab
//   drawerOpen.value = false
//   programDrawerOpen.value = false
//   if (tab === 'links' && !linksList.value.length) loadLinks()
//   if (tab === 'programs' && !programsList.value.length) loadPrograms()
//   // Gene - Dec 21, 2026: load SQL-bearing programs first when entering SQL Converter tab
//   if (tab === 'sql') {
//     sqlActiveProgramExpanded.value = true
//     if (!programsList.value.length) {
//       if ((scan.value?.sql_tasks_count || 0) > 0) {
//         programFilters.has_sql = 'yes'
//       }
//       loadPrograms()
//     } else if (selectedProgramId.value) {
//       ensureProgramSqlLoaded(selectedProgramId.value)
//     } else if (programsList.value.length) {
//       selectProgram(programsList.value[0].program_id, { tab: 'sql' })
//     }
//   }
// }
// Gene - Dec, 22, 2026: reset paged lists back to batch 1 when entering scrolled split or SQL tabs
function switchMainTab(tab) {
  mainTab.value = tab
  drawerOpen.value = false
  programDrawerOpen.value = false
  if (tab === 'tables' && tableViewMode.value === 'split' && tablesPagedMode) {
    resetTablePageAndLoad()
  }
  if (tab === 'links' && !linksList.value.length) loadLinks()
  if (tab === 'programs') {
    if (!programsList.value.length || (programViewMode.value === 'split' && programsPagedMode)) {
      resetProgramPageAndLoad()
    }
  }
  if (tab === 'sql') {
    sqlActiveProgramExpanded.value = true
    if (!programsList.value.length) {
      if ((scan.value?.sql_tasks_count || 0) > 0) {
        programFilters.has_sql = 'yes'
      }
      resetProgramPageAndLoad()
    } else {
      if (programsPagedMode) {
        resetProgramPageAndLoad()
      }
      if (selectedProgramId.value) {
        ensureProgramSqlLoaded(selectedProgramId.value)
      } else if (programsList.value.length) {
        selectProgram(programsList.value[0].program_id, { tab: 'sql' })
      }
    }
  }
  syncUrlQuery()
}

function jumpToTable(tableId) {
  programDrawerOpen.value = false
  mainTab.value = 'tables'
  selectTable(tableId, { openDrawer: tableViewMode.value === 'grid' })
}

// function openProgram(programId) {
//   drawerOpen.value = false
//   mainTab.value = 'programs'
//   if (!programsList.value.length) loadPrograms()
//   selectProgram(programId, { openDrawer: programViewMode.value === 'grid' })
// }
// Gene - Dec, 19, 2026: allow passing target tab or caller id when jumping to a program
// Gene - Dec 21, 2026: open direct SQL jumps inside the dedicated SQL Converter tab
function openProgram(programId, opts = {}) {
  drawerOpen.value = false
  if (opts.tab === 'sql') {
    openSqlWorkbench(programId, opts.callerProgramId ?? null)
    return
  }
  mainTab.value = 'programs'
  if (!programsList.value.length) loadPrograms()
  selectProgram(programId, { openDrawer: programViewMode.value === 'grid', ...opts })
}

// Gene - Dec 19, 2026: Saved scan folder CRUD, browser navigation, and 1-click scan actions
async function loadFolders() {
  try {
    const res = await apiRequest('/api/v1/schema-map/folders')
    savedFolders.value = res.items || []
  } catch {
    savedFolders.value = []
  }
}

function openFolderModal(folder = null) {
  browserOpen.value = false
  if (folder) {
    editingFolderId.value = folder.id
    folderForm.name = folder.name
    folderForm.source_dir = folder.source_dir
    folderForm.skip_unused = !folder.include_unused
    folderForm.include_orphans = !!folder.include_orphans
    folderForm.sync_sql = !!folder.sync_sql
    folderForm.sql_server = folder.sql_server || 'localhost'
    folderForm.sql_database = folder.sql_database || 'myFLODemo'
    folderForm.sql_auth_mode = folder.sql_auth_mode || 'windows'
    folderForm.sql_user = folder.sql_user || ''
    folderForm.is_default = !!folder.is_default
  } else {
    editingFolderId.value = null
    folderForm.name = ''
    folderForm.source_dir = scanForm.source_dir || ''
    folderForm.skip_unused = true
    folderForm.include_orphans = false
    folderForm.sync_sql = true
    folderForm.sql_server = scanForm.sql_server || 'localhost'
    folderForm.sql_database = scanForm.sql_database || 'myFLODemo'
    folderForm.sql_auth_mode = 'windows'
    folderForm.sql_user = ''
    folderForm.is_default = savedFolders.value.length === 0
  }
  folderModalOpen.value = true
}

async function toggleFolderBrowser() {
  browserOpen.value = !browserOpen.value
  if (browserOpen.value) {
    await loadBrowserPath(folderForm.source_dir || '')
  }
}

async function loadBrowserPath(path) {
  browserLoading.value = true
  try {
    const qs = path ? `?path=${encodeURIComponent(path)}` : ''
    const res = await apiRequest(`/api/v1/schema-map/folders/browse${qs}`)
    browserState.current_path = res.current_path || ''
    browserState.parent_path = res.parent_path || ''
    browserState.has_datasources_xml = !!res.has_datasources_xml
    browserState.entries = res.entries || []
  } catch (err) {
    ui.notify(err.message || 'Unable to browse folder', 'error')
  } finally {
    browserLoading.value = false
  }
}

async function saveFolder() {
  savingFolder.value = true
  try {
    const body = {
      name: folderForm.name.trim(),
      source_dir: folderForm.source_dir.trim(),
      include_unused: !folderForm.skip_unused,
      include_orphans: folderForm.include_orphans,
      sync_sql: folderForm.sync_sql,
      sql_server: folderForm.sql_server.trim(),
      sql_database: folderForm.sql_database.trim(),
      sql_auth_mode: folderForm.sql_auth_mode,
      sql_user: folderForm.sql_user.trim(),
      is_default: folderForm.is_default
    }
    if (editingFolderId.value) {
      await apiRequest(`/api/v1/schema-map/folders/${editingFolderId.value}`, { method: 'PUT', body })
      ui.notify('Saved folder updated.', 'success')
    } else {
      await apiRequest('/api/v1/schema-map/folders', { method: 'POST', body })
      ui.notify('Saved folder added.', 'success')
    }
    folderModalOpen.value = false
    await loadFolders()
  } catch (err) {
    ui.notify(err.message || 'Failed to save folder', 'error')
  } finally {
    savingFolder.value = false
  }
}

async function deleteSavedFolder(folder) {
  try {
    await apiRequest(`/api/v1/schema-map/folders/${folder.id}`, { method: 'DELETE' })
    ui.notify(`Removed "${folder.name}".`, 'success')
    await loadFolders()
  } catch (err) {
    ui.notify(err.message || 'Failed to remove folder', 'error')
  }
}

function triggerQuickScan(folder) {
  if (!folder) return
  if (folder.sync_sql && folder.sql_auth_mode === 'sql') {
    sqlPromptPassword.value = ''
    passwordPromptFolder.value = folder
    return
  }
  runSavedFolderScan(folder, '')
}

// async function resetAfterSchemaUpdate() {
//   selectedTableId.value = null
//   tableDetail.value = null
//   tableGraph.value = null
//   selectedProgramId.value = null
//   programDetail.value = null
//   programGraph.value = null
//   // Gene - Dec, 19, 2026: clear cached SQL viewer data after scan or import
//   programSqlData.value = null
//   pendingCallerId.value = null
//   linksList.value = []
//   programsList.value = []
//   navHistory.value = []
//   await Promise.all([loadSummary(), loadFolders()])
//   await loadTables()
//   if (mainTab.value === 'programs' || mainTab.value === 'sql') await loadPrograms()
//   if (mainTab.value === 'links') await loadLinks()
// }
// Gene - Dec, 22, 2026: reset page numbers and exhausted flags after rescan or import
async function resetAfterSchemaUpdate() {
  selectedTableId.value = null
  tableDetail.value = null
  tableGraph.value = null
  // Gene - Dec 22, 2026: Clear Column Focus state and cached inline columns on rescan/import
  selectedColumnId.value = null
  columnDetail.value = null
  columnGraph.value = null
  expandedTableId.value = null
  for (const k of Object.keys(tableColumnsCache)) {
    delete tableColumnsCache[k]
  }
  selectedProgramId.value = null
  programDetail.value = null
  programGraph.value = null
  programSqlData.value = null
  pendingCallerId.value = null
  linksList.value = []
  programsList.value = []
  navHistory.value = []
  tablePage.value = 1
  tablesExhausted.value = false
  tablesPagedMode = false
  programPage.value = 1
  programsExhausted.value = false
  programsPagedMode = false
  linkPage.value = 1
  await Promise.all([loadSummary(), loadFolders()])
  await loadTables({ append: false })
  if (mainTab.value === 'programs' || mainTab.value === 'sql') await loadPrograms({ append: false })
  if (mainTab.value === 'links') await loadLinks()
}

// Gene - Dec 26, 2026: Wait for async_mode=true background job while surfacing live status in the Jobs drawer
async function resolveSchemaJobResult(res) {
  if (!res?.job_id) return res
  if (activeJobAbort) activeJobAbort.abort()
  activeJobAbort = new AbortController()
  await jobsStore.trackJob(res.job || { id: res.job_id, status: res.status || 'queued' })
  const finished = await pollJob(res.job_id, {
    intervalMs: 1200,
    timeoutMs: 600000,
    signal: activeJobAbort.signal
  })
  await jobsStore.loadJobs({ silent: true })
  return finished?.result || {}
}

async function runSavedFolderScan(folder, sqlPassword = '') {
  scanning.value = true
  scanningFolderId.value = folder.id
  passwordPromptFolder.value = null
  sqlPromptPassword.value = ''
  try {
    const initial = await apiRequest(`/api/v1/schema-map/folders/${folder.id}/scan?async_mode=true`, {
      method: 'POST',
      timeoutMs: 30000,
      body: { sql_password: sqlPassword }
    })
    const res = await resolveSchemaJobResult(initial)
    if (res.sql_warning) {
      ui.notify(`XML scanned, SQL sync warning: ${res.sql_warning}`, 'error')
    } else {
      ui.notify(`Scanned "${folder.name}".`, 'success')
    }
    await resetAfterSchemaUpdate()
  } catch (err) {
    if (err?.name !== 'AbortError') {
      ui.notify(err.message || 'Folder scan failed', 'error')
    }
  } finally {
    scanning.value = false
    scanningFolderId.value = null
  }
}

function formatBytes(bytes) {
  const num = Number(bytes || 0)
  if (num >= 1024 * 1024) return `${(num / (1024 * 1024)).toFixed(1)} MB`
  if (num >= 1024) return `${(num / 1024).toFixed(0)} KB`
  return `${num} B`
}

function formatElapsed(sec) {
  const total = Math.max(0, Math.floor(Number(sec || 0)))
  const mins = Math.floor(total / 60)
  const rem = total % 60
  return `${mins}:${String(rem).padStart(2, '0')}`
}

function startSnapshotUploadTimer() {
  stopSnapshotUploadTimer()
  const startedAt = Date.now()
  snapshotUploadTimer = setInterval(() => {
    snapshotUpload.elapsedSec = Math.floor((Date.now() - startedAt) / 1000)
  }, 500)
}

function stopSnapshotUploadTimer() {
  if (snapshotUploadTimer) {
    clearInterval(snapshotUploadTimer)
    snapshotUploadTimer = null
  }
}

function dismissSnapshotUploadBanner() {
  snapshotUpload.phase = 'idle'
  snapshotUpload.error = ''
  snapshotUpload.result = null
}

function handleSnapshotDrop(event) {
  snapshotDragging.value = false
  if (snapshotUpload.active) return
  const file = event.dataTransfer?.files?.[0]
  if (file) importSnapshotFile(file)
}

async function openLinkUsagesModal(linkObj) {
  const reqId = ++linkUsagesSeq
  usagesModalLink.value = linkObj
  linkUsages.value = []
  loadingLinkUsages.value = true
  try {
    const res = await apiRequest(`/api/v1/schema-map/links/${linkObj.id}/usages`)
    if (reqId !== linkUsagesSeq) return
    linkUsages.value = res.items || []
  } catch (err) {
    if (reqId !== linkUsagesSeq) return
    ui.notify(err.message || 'Failed to load link usages', 'error')
  } finally {
    if (reqId === linkUsagesSeq) {
      loadingLinkUsages.value = false
    }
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
      const initial = await apiRequest('/api/v1/schema-map/scan?async_mode=true', {
        method: 'POST',
        timeoutMs: 30000,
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
      scanForm.sql_password = ''
      modalMode.value = null
      const res = await resolveSchemaJobResult(initial)
      if (res.sql_warning) {
        ui.notify(`XML scanned, SQL sync warning: ${res.sql_warning}`, 'error')
      } else {
        ui.notify('Schema scan completed.', 'success')
      }
    } else {
      const initial = await apiRequest('/api/v1/schema-map/sync-sql?async_mode=true', {
        method: 'POST',
        timeoutMs: 30000,
        body: {
          sql_server: scanForm.sql_server,
          sql_database: scanForm.sql_database,
          sql_auth_mode: scanForm.sql_auth_mode,
          sql_user: scanForm.sql_user,
          sql_password: scanForm.sql_password
        }
      })
      scanForm.sql_password = ''
      modalMode.value = null
      await resolveSchemaJobResult(initial)
      ui.notify('SQL Server metadata synced.', 'success')
    }
    await resetAfterSchemaUpdate()
  } catch (err) {
    if (err?.name !== 'AbortError') {
      ui.notify(err.message || 'Scan failed', 'error')
    }
  } finally {
    scanning.value = false
  }
}

// Gene - Dec 26, 2026: Stream snapshot export via fetch + blob so API errors surface as toasts instead of raw JSON navigation
async function exportSnapshot() {
  try {
    const res = await fetch('/api/v1/schema-map/export-json', { credentials: 'include' })
    if (!res.ok) {
      const payload = await res.json().catch(() => ({}))
      throw new Error(payload.detail || `Export failed (HTTP ${res.status})`)
    }
    const blob = await res.blob()
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = 'myflo-schema-map.json'
    document.body.appendChild(a)
    a.click()
    a.remove()
    URL.revokeObjectURL(url)
  } catch (err) {
    ui.notify(err?.message || 'Failed to export schema snapshot.', 'error')
  }
}

async function handleImportJson(event) {
  const file = event.target.files?.[0]
  event.target.value = ''
  if (!file) return
  await importSnapshotFile(file)
}

async function importSnapshotFile(file) {
  if (snapshotUpload.active) return
  const fd = new FormData()
  fd.append('file', file)
  snapshotUpload.active = true
  snapshotUpload.phase = 'uploading'
  snapshotUpload.fileName = file.name || 'snapshot.json'
  snapshotUpload.fileSize = Number(file.size || 0)
  snapshotUpload.loadedBytes = 0
  snapshotUpload.percent = 0
  snapshotUpload.elapsedSec = 0
  snapshotUpload.error = ''
  snapshotUpload.result = null
  startSnapshotUploadTimer()
  try {
    const res = await apiUpload('/api/v1/schema-map/import-json', fd, {
      timeoutMs: 600000,
      onProgress: ({ loaded, total, percent, phase }) => {
        snapshotUpload.loadedBytes = loaded
        if (total > 0) snapshotUpload.fileSize = total
        snapshotUpload.percent = percent
        snapshotUpload.phase = phase
      }
    })
    snapshotUpload.phase = 'done'
    snapshotUpload.percent = 100
    snapshotUpload.result = {
      fileName: file.name || 'snapshot.json',
      fileSize: Number(file.size || 0),
      elapsedSec: snapshotUpload.elapsedSec,
      tables: Number(res?.scan?.tables_count || 0),
      links: Number(res?.scan?.links_count || 0),
      programs: Number(res?.scan?.programs_scanned || 0),
      sqlTasks: Number(res?.scan?.sql_tasks_count || 0)
    }
    ui.notify('Schema snapshot imported.', 'success')
    await resetAfterSchemaUpdate()
  } catch (err) {
    snapshotUpload.phase = 'error'
    snapshotUpload.error = err.message || 'Snapshot import failed'
    ui.notify(snapshotUpload.error, 'error')
  } finally {
    stopSnapshotUploadTimer()
    snapshotUpload.active = false
  }
}

// Gene - Dec 22, 2026: URL deep-linking, clipboard copy helpers, and keyboard shortcuts (/ to search, Esc to close)
function buildUrlQueryObject() {
  const query = {}
  if (mainTab.value !== 'tables') query.tab = mainTab.value
  if (mainTab.value === 'tables') {
    if (tableViewMode.value !== 'split') query.view = tableViewMode.value
    if (selectedTableId.value) query.table = String(selectedTableId.value)
    if (selectedColumnId.value) {
      query.col = String(selectedColumnId.value)
      if (columnDetailTab.value !== 'map') query.sub = columnDetailTab.value
    } else if (detailTab.value !== 'map') {
      query.sub = detailTab.value
    }
  } else if (mainTab.value === 'programs') {
    if (programViewMode.value !== 'split') query.view = programViewMode.value
    if (selectedProgramId.value) query.prog = String(selectedProgramId.value)
    if (programDetailTab.value !== 'map') query.sub = programDetailTab.value
  } else if (mainTab.value === 'sql') {
    if (selectedProgramId.value) query.prog = String(selectedProgramId.value)
  }
  return query
}

function sameQuery(a, b) {
  const keysA = Object.keys(a).sort()
  const keysB = Object.keys(b).sort()
  if (keysA.length !== keysB.length) return false
  return keysA.every((k) => String(a[k] ?? '') === String(b[k] ?? ''))
}

function syncUrlQuery() {
  if (hydratingFromUrl) return
  const nextQuery = buildUrlQueryObject()
  if (sameQuery(route.query, nextQuery)) return
  router.replace({ query: nextQuery }).catch(() => {})
}

async function copyText(text, label, key = '') {
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text)
    } else {
      const ta = document.createElement('textarea')
      ta.value = text
      ta.style.position = 'fixed'
      ta.style.opacity = '0'
      document.body.appendChild(ta)
      ta.select()
      document.execCommand('copy')
      ta.remove()
    }
    if (key) {
      copiedKey.value = key
      clearTimeout(copiedTimer)
      copiedTimer = setTimeout(() => { copiedKey.value = '' }, 1500)
    }
    ui.notify(`${label} copied.`, 'success')
  } catch {
    ui.notify(`Unable to copy ${label.toLowerCase()}.`, 'error')
  }
}

function copyShareLink(key = '') {
  const url = new URL(window.location.href)
  url.search = ''
  const qObj = buildUrlQueryObject()
  for (const [k, v] of Object.entries(qObj)) {
    url.searchParams.set(k, String(v))
  }
  copyText(url.toString(), 'Link', key)
}

function handleSchemaKeydown(e) {
  if (e.defaultPrevented) return
  if (e.key === 'Escape') {
    if (showAdvisorModal.value) { showAdvisorModal.value = false; return }
    if (impactTarget.value) { impactTarget.value = null; return }
    if (showDiffModal.value) { showDiffModal.value = false; return }
    if (usagesModalLink.value) { usagesModalLink.value = null; return }
    if (passwordPromptFolder.value) { passwordPromptFolder.value = null; return }
    if (folderModalOpen.value && !savingFolder.value) { folderModalOpen.value = false; return }
    if (modalMode.value && !scanning.value) { modalMode.value = null; return }
    if (drawerOpen.value) { drawerOpen.value = false; return }
    if (programDrawerOpen.value) { programDrawerOpen.value = false; return }
    return
  }
  if (e.key === '/' && !e.ctrlKey && !e.metaKey && !e.altKey) {
    const tag = (e.target?.tagName || '').toUpperCase()
    if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || e.target?.isContentEditable) return
    const targetRef =
      mainTab.value === 'tables'
        ? (tableViewMode.value === 'grid'
            ? tableGridSearchRef.value
            : tableViewMode.value === 'map'
              ? tableMapSearchRef.value
              : tableSearchRef.value)
        : mainTab.value === 'links'
          ? linkSearchRef.value
          : mainTab.value === 'sql'
            ? sqlSearchRef.value
            : (programViewMode.value === 'grid'
                ? programGridSearchRef.value
                : programViewMode.value === 'map'
                  ? programMapSearchRef.value
                  : programSearchRef.value)
    if (targetRef && typeof targetRef.focus === 'function') {
      e.preventDefault()
      targetRef.focus()
      if (typeof targetRef.select === 'function') targetRef.select()
    }
  }
}

async function hydrateFromRouteQuery() {
  const q = route.query
  const qTab = ['tables', 'links', 'programs', 'sql'].includes(String(q.tab || '')) ? String(q.tab) : 'tables'
  const qView = ['split', 'grid', 'map'].includes(String(q.view || '')) ? String(q.view) : 'split'
  const qSub = typeof q.sub === 'string' ? q.sub : ''
  const parsePosInt = (v) => {
    const n = Number(v)
    return Number.isInteger(n) && n > 0 ? n : null
  }
  const qTable = parsePosInt(q.table)
  const qCol = parsePosInt(q.col)
  const qProg = parsePosInt(q.prog)

  hydratingFromUrl = true
  try {
    mainTab.value = qTab
    if (qTab === 'tables') {
      tableViewMode.value = qView
      if (qTable && qCol && ['map', 'connections', 'programs', 'indexes'].includes(qSub)) {
        columnDetailTab.value = qSub
      } else if (!qCol && ['map', 'columns', 'connections', 'indexes', 'usage'].includes(qSub)) {
        detailTab.value = qSub
      }
      await loadTables({ append: false, skipAutoSelect: Boolean(qTable) })
      if (qTable && qCol) {
        await selectColumn(qTable, qCol, { openDrawer: qView === 'grid', tab: columnDetailTab.value })
      } else if (qTable) {
        await selectTable(qTable, { openDrawer: qView === 'grid' })
      }
    } else if (qTab === 'links') {
      await loadLinks()
    } else if (qTab === 'programs') {
      programViewMode.value = qView
      if (['map', 'sql', 'tables', 'calls', 'links'].includes(qSub)) {
        programDetailTab.value = qSub
      }
      await loadPrograms({ append: false, skipAutoSelect: Boolean(qProg) })
      if (qProg) {
        await selectProgram(qProg, { openDrawer: qView === 'grid', tab: programDetailTab.value })
      }
    } else if (qTab === 'sql') {
      sqlActiveProgramExpanded.value = true
      if ((scan.value?.sql_tasks_count || 0) > 0 && !qProg) {
        programFilters.has_sql = 'yes'
      }
      await loadPrograms({ append: false, skipAutoSelect: Boolean(qProg) })
      if (qProg) {
        await selectProgram(qProg, { tab: 'sql' })
      }
    }
  } finally {
    hydratingFromUrl = false
  }
}

async function openAdvisorModal() {
  showAdvisorModal.value = true
  loadingAdvisor.value = true
  try {
    advisorReport.value = await apiRequest('/api/v1/schema-map/advisor')
  } catch (err) {
    ui.notify(err.message || 'Unable to run SQL Index Advisor', 'error')
  } finally {
    loadingAdvisor.value = false
  }
}

function jumpFromAdvisorTable(tableId) {
  showAdvisorModal.value = false
  jumpToTable(tableId)
}

function jumpFromAdvisorColumn(payload) {
  showAdvisorModal.value = false
  if (payload?.tableId && payload?.columnId) {
    mainTab.value = 'tables'
    selectColumn(payload.tableId, payload.columnId, { openDrawer: tableViewMode.value === 'grid' })
  } else if (payload?.tableId) {
    jumpToTable(payload.tableId)
  }
}

async function loadTableCrossLinks(tableId) {
  tableCrossLinks.value = { missing_indexes: [], api_endpoints: [], playbook: [] }
  try {
    const res = await apiRequest(`/api/v1/schema-map/tables/${tableId}/cross-links`)
    if (selectedTableId.value === tableId && res) {
      tableCrossLinks.value = res
    }
  } catch {
    // Gene - Dec 30, 2026: Ignore optional cross-link lookup failures
  }
}

async function loadProgramCrossLinks(programId) {
  programCrossLinks.value = { api_endpoints: [], help_guides: [], draft_guide_query: null, broker_query: '' }
  try {
    const res = await apiRequest(`/api/v1/schema-map/programs/${programId}/cross-links`)
    if (selectedProgramId.value === programId && res) {
      programCrossLinks.value = res
    }
  } catch {
    // Gene - Dec 30, 2026: Ignore optional cross-link lookup failures
  }
}

onBeforeUnmount(() => {
  stopSnapshotUploadTimer()
  clearTimeout(copiedTimer)
  // Gene - Dec 26, 2026: Cancel pending debounce timers and background job polling when leaving Database Map
  for (const timer of activeDebounceTimers) {
    clearTimeout(timer)
  }
  activeDebounceTimers.clear()
  if (activeJobAbort) {
    activeJobAbort.abort()
    activeJobAbort = null
  }
  window.removeEventListener('keydown', handleSchemaKeydown)
})

onMounted(async () => {
  window.addEventListener('keydown', handleSchemaKeydown)
  await Promise.all([loadSummary(), loadFolders()])
  if (scan.value) {
    await hydrateFromRouteQuery()
  }
})
</script>
