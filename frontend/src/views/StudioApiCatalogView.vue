<!-- Gene - Dec 29, 2026: Developer and admin categorized API Reference workbench with full parameter and DTO inspection -->
<template>
  <div class="space-y-4">
    <!-- Page Header -->
    <div class="flex flex-wrap items-start justify-between gap-3">
      <div class="space-y-1">
        <div class="flex flex-wrap items-center gap-2">
          <h1 class="text-2xl font-extrabold text-[#10221B] dark:text-[#EDF5F0]">API Reference</h1>
          <span class="rounded-full border border-indigo-200 bg-indigo-50 px-2.5 py-0.5 text-[11px] font-semibold text-indigo-700 dark:border-indigo-900/60 dark:bg-indigo-950/40 dark:text-indigo-300">
            Developers &amp; Admins
          </span>
          <span
            v-if="allTotal > 0"
            class="rounded-full border border-[#C8E9D7] bg-[#ECF7F1] px-2.5 py-0.5 font-mono text-[11px] font-bold text-[#077349] dark:border-[#1E332B] dark:bg-[#173026] dark:text-[#72CA9B]"
          >
            {{ allTotal }} endpoints
          </span>
        </div>
        <p class="text-xs text-[#4B6359] dark:text-[#98B3A7]">
          Categorized myFLO API endpoints across V1, V2, Offline Sync, Job Scheduler, and SignalR with usage notes, auth headers, and full parameter schemas.
        </p>
      </div>

      <div class="flex flex-wrap items-center gap-2">
        <button
          type="button"
          :disabled="loading"
          @click="loadCatalog"
          class="myflo-btn-secondary !text-xs disabled:opacity-60"
        >
          <RefreshCw class="h-3.5 w-3.5" :class="loading ? 'animate-spin' : ''" />
          Refresh
        </button>
        <button
          v-if="canManage && scanEnabled"
          type="button"
          @click="openScanModal"
          class="myflo-btn-secondary !text-xs"
          title="Scan C# ASP.NET Core controllers and DTOs from a local MyfloAPI folder"
        >
          <FolderSearch class="h-3.5 w-3.5" />
          Scan C# API
        </button>
        <button
          v-if="canManage"
          type="button"
          @click="openImportModal"
          class="myflo-btn-secondary !text-xs"
          title="Import an exported API Reference JSON snapshot"
        >
          <Upload class="h-3.5 w-3.5" />
          Import JSON
        </button>
        <a
          :href="openApiExportHref"
          download
          class="myflo-btn-secondary !text-xs"
          title="Download OpenAPI 3.1.0 specification JSON (filtered by active API group/category)"
        >
          <Braces class="h-3.5 w-3.5 text-[#0A8F5C]" />
          OpenAPI 3.1
        </a>
        <button
          type="button"
          @click="openAuditModal"
          class="myflo-btn-secondary !text-xs"
          title="Run API contract drift and deprecation health audit"
        >
          <ShieldCheck class="h-3.5 w-3.5 text-[#0A8F5C]" />
          Contract Audit
        </button>
        <a
          href="/api/v1/api-catalog/export"
          download="myflo-api-catalog-snapshot.json"
          class="myflo-btn-secondary !text-xs"
          title="Download full API Reference snapshot as JSON"
        >
          <Download class="h-3.5 w-3.5" />
          Export JSON
        </a>
        <button
          v-if="canManage"
          type="button"
          :disabled="reseeding"
          @click="restoreDefaults"
          class="myflo-btn-secondary !text-xs disabled:opacity-60"
          title="Restore missing built-in endpoints without overwriting custom edits"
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
          New Endpoint
        </button>
      </div>
    </div>

    <!-- API Version / Group Filter Strip -->
    <div class="flex flex-wrap items-center gap-1.5">
      <button
        v-for="grp in groupTabs"
        :key="grp.id"
        type="button"
        @click="filters.api_group = grp.id; loadCatalog()"
        class="rounded-full border px-3 py-1 text-[11px] font-semibold transition"
        :class="filters.api_group === grp.id
          ? 'border-[#10221B] bg-[#10221B] text-white dark:border-[#72CA9B] dark:bg-[#72CA9B] dark:text-[#0B1411]'
          : 'border-[#DCEAE2] bg-white text-[#4B6359] hover:border-[#0A8F5C] dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#98B3A7]'"
      >
        {{ grp.label }}
        <span class="ml-1 font-mono text-[10px] opacity-80">{{ grp.count }}</span>
      </button>
    </div>

    <!-- Categorized Pill Tabs -->
    <div class="rounded-2xl border border-[#E2EDE7] bg-white p-3 space-y-2.5 dark:border-[#1E332B] dark:bg-[#121F1A]">
      <div class="flex flex-wrap gap-1.5">
        <button
          type="button"
          @click="filters.category = 'all'; loadCatalog()"
          class="inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-[11px] font-semibold transition"
          :class="filters.category === 'all'
            ? 'border-[#0A8F5C] bg-[#0A8F5C] text-white'
            : 'border-[#DCEAE2] bg-[#F6FAF8] text-[#4B6359] hover:border-[#0A8F5C] dark:border-[#1E332B] dark:bg-[#0B1411] dark:text-[#98B3A7]'"
        >
          <Layers class="h-3.5 w-3.5" />
          All Categories
          <span class="font-mono text-[10px] opacity-85">{{ allTotal }}</span>
        </button>

        <button
          v-for="cat in categories"
          :key="cat.slug"
          type="button"
          @click="filters.category = cat.slug; loadCatalog()"
          class="inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-[11px] font-semibold transition"
          :class="filters.category === cat.slug
            ? 'border-[#0A8F5C] bg-[#0A8F5C] text-white'
            : 'border-[#DCEAE2] bg-[#F6FAF8] text-[#4B6359] hover:border-[#0A8F5C] dark:border-[#1E332B] dark:bg-[#0B1411] dark:text-[#98B3A7]'"
        >
          <component :is="categoryIcon(cat.icon)" class="h-3.5 w-3.5 shrink-0" />
          <span>{{ cat.name }}</span>
          <span class="font-mono text-[10px] opacity-85">{{ cat.count }}</span>
        </button>
      </div>

      <div
        v-if="selectedCategoryMeta"
        class="flex items-center gap-2 rounded-xl bg-[#F6FAF8] px-3 py-2 text-[11px] text-[#4B6359] dark:bg-[#0B1411] dark:text-[#98B3A7]"
      >
        <component :is="categoryIcon(selectedCategoryMeta.icon)" class="h-3.5 w-3.5 shrink-0 text-[#0A8F5C]" />
        <span class="font-bold text-[#10221B] dark:text-[#EDF5F0]">{{ selectedCategoryMeta.name }}:</span>
        <span>{{ selectedCategoryMeta.description }}</span>
      </div>
    </div>

    <!-- Search & Facet Filter Bar -->
    <div class="rounded-2xl border border-[#E2EDE7] bg-white p-3.5 text-xs dark:border-[#1E332B] dark:bg-[#121F1A]">
      <div class="flex flex-wrap items-center gap-2">
        <div class="relative w-full sm:w-80 lg:w-96">
          <Search class="absolute left-3 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-[#4B6359] dark:text-[#98B3A7]" />
          <input
            v-model="filters.q"
            @input="debouncedLoad"
            type="text"
            placeholder="Search route, param, DTO, HTML, uniPaaS, or app area..."
            class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] pl-8 pr-7 py-2 text-xs focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#0B1411]"
          />
          <button
            v-if="filters.q"
            type="button"
            @click="filters.q = ''; loadCatalog()"
            aria-label="Clear API search"
            class="absolute right-2 top-1/2 -translate-y-1/2 rounded p-0.5 text-[#5D7A6E] hover:bg-[#E2EDE7] dark:text-[#98B3A7] dark:hover:bg-[#1E332B]"
          >
            <X class="h-3.5 w-3.5" />
          </button>
        </div>

        <select
          v-model="filters.method"
          @change="loadCatalog"
          aria-label="Filter by HTTP method"
          class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 text-[11px] font-semibold dark:border-[#1E332B] dark:bg-[#0B1411]"
        >
          <option value="all">All Methods</option>
          <option v-for="m in availableMethods" :key="m" :value="m">
            {{ m }} ({{ methodCounts[m] || 0 }})
          </option>
        </select>

        <select
          v-model="filters.auth_mode"
          @change="loadCatalog"
          aria-label="Filter by auth mode"
          class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 text-[11px] dark:border-[#1E332B] dark:bg-[#0B1411]"
        >
          <option value="all">All Auth</option>
          <option value="jwt">JWT Bearer ({{ authCounts.jwt || 0 }})</option>
          <option value="custom_auth">Custom Auth ({{ authCounts.custom_auth || 0 }})</option>
          <option value="anonymous">No [Authorize] ({{ authCounts.anonymous || 0 }})</option>
        </select>

        <select
          v-model="filters.controller"
          @change="loadCatalog"
          aria-label="Filter by controller"
          class="max-w-[220px] rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 text-[11px] dark:border-[#1E332B] dark:bg-[#0B1411]"
        >
          <option value="all">All Controllers ({{ controllers.length }})</option>
          <option v-for="ctrl in controllers" :key="ctrl" :value="ctrl">{{ ctrl }}</option>
        </select>

        <!-- Gene - Dec 30, 2026: Filter API endpoints by Where Used surface (uniPaaS, Chips HTML/JS, Offline/Mobile App, External) -->
        <select
          v-model="filters.used_in"
          @change="loadCatalog"
          aria-label="Filter by where used"
          class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 text-[11px] font-semibold dark:border-[#1E332B] dark:bg-[#0B1411]"
        >
          <option value="all">All Used In</option>
          <option value="unipaas">uniPaaS Programs ({{ usageSurfaceCounts.unipaas || 0 }})</option>
          <option value="web">Web HTML / JS ({{ usageSurfaceCounts.web || 0 }})</option>
          <option value="offline_app">Offline Mobile App ({{ usageSurfaceCounts.offline_app || 0 }})</option>
          <option value="mobile_app">Mobile App ({{ usageSurfaceCounts.mobile_app || 0 }})</option>
          <option value="external">External / Utility ({{ usageSurfaceCounts.external || 0 }})</option>
          <option value="verified">Verified in Code ({{ usageSurfaceCounts.verified || 0 }})</option>
          <option value="inferred">Area Match Only ({{ usageSurfaceCounts.inferred || 0 }})</option>
        </select>

        <button
          v-if="hasActiveFilters"
          type="button"
          @click="resetFilters"
          class="inline-flex items-center gap-1 rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-1.5 text-[11px] font-semibold text-[#4B6359] hover:border-[#0A8F5C] hover:text-[#0A8F5C] dark:border-[#1E332B] dark:bg-[#0B1411] dark:text-[#98B3A7]"
        >
          <X class="h-3 w-3" />
          Clear
        </button>

        <span class="ml-auto text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
          Showing <strong class="font-mono text-[#10221B] dark:text-[#EDF5F0]">{{ items.length }}</strong> of {{ allTotal }}
        </span>
      </div>
    </div>

    <!-- Split Master-Detail Workspace -->
    <div class="grid gap-4 lg:grid-cols-12 items-start">
      <!-- Left: Categorized Endpoint List -->
      <section class="lg:col-span-5 rounded-2xl border border-[#E2EDE7] bg-white overflow-hidden dark:border-[#1E332B] dark:bg-[#121F1A]">
        <div class="flex items-center justify-between border-b border-[#E2EDE7] px-4 py-2.5 text-[11px] font-bold uppercase tracking-wider text-[#4B6359] dark:border-[#1E332B] dark:text-[#98B3A7]">
          <span>Endpoints ({{ items.length }})</span>
          <span class="font-normal normal-case">Select an endpoint to inspect params</span>
        </div>

        <div v-if="loading && !items.length" class="p-4 space-y-2.5">
          <div
            v-for="n in 6"
            :key="`api-skel-${n}`"
            class="h-16 animate-pulse rounded-xl bg-[#F6FAF8] dark:bg-[#0B1411]"
          ></div>
        </div>

        <div v-else-if="!items.length" class="p-10 text-center space-y-2 text-xs text-[#4B6359] dark:text-[#98B3A7]">
          <Code2 class="mx-auto h-8 w-8 text-[#0A8F5C]" />
          <div class="font-bold text-sm text-[#10221B] dark:text-[#EDF5F0]">No API endpoints match this filter.</div>
          <p>Try clearing search text or switching category or API version tabs.</p>
        </div>

        <div v-else class="max-h-[72vh] overflow-y-auto divide-y divide-[#EDF4F0] dark:divide-[#1A2B24]">
          <div v-for="group in groupedItems" :key="group.slug">
            <div
              v-if="filters.category === 'all'"
              class="sticky top-0 z-10 flex items-center justify-between border-b border-[#E2EDE7] bg-[#F6FAF8]/95 px-4 py-1.5 backdrop-blur-sm text-[11px] font-bold text-[#10221B] dark:border-[#1E332B] dark:bg-[#0F1B17]/95 dark:text-[#EDF5F0]"
            >
              <span class="inline-flex items-center gap-1.5">
                <component :is="categoryIcon(group.icon)" class="h-3.5 w-3.5 text-[#0A8F5C]" />
                {{ group.name }}
              </span>
              <span class="rounded-full bg-white px-2 py-0.5 font-mono text-[10px] text-[#4B6359] border border-[#DCEAE2] dark:bg-[#121F1A] dark:border-[#1E332B] dark:text-[#98B3A7]">
                {{ group.items.length }}
              </span>
            </div>

            <button
              v-for="ep in group.items"
              :key="ep.id"
              type="button"
              :data-api-endpoint-id="ep.id"
              @click="selectEndpoint(ep.id)"
              class="w-full text-left px-4 py-3 transition border-l-[3px] block"
              :class="selectedId === ep.id
                ? 'border-l-[#0A8F5C] bg-[#ECF7F1]/75 dark:bg-[#162C23]'
                : 'border-l-transparent hover:bg-[#F6FAF8] dark:hover:bg-[#15241E]'"
            >
              <div class="flex items-center gap-2 min-w-0">
                <span :class="methodBadgeClass(ep.http_method)" class="shrink-0">
                  {{ ep.http_method }}
                </span>
                <span
                  class="truncate font-mono text-xs font-semibold text-[#10221B] dark:text-[#EDF5F0]"
                  :class="ep.is_deprecated ? 'line-through opacity-60' : ''"
                  :title="ep.route"
                >
                  {{ ep.route }}
                </span>
              </div>

              <div class="mt-1 flex items-center justify-between gap-2">
                <span class="truncate text-xs font-semibold text-[#233E33] dark:text-[#CDE3D7]">
                  {{ ep.title }}
                </span>
                <span class="shrink-0 rounded bg-[#F0F6F3] px-1.5 py-0.5 font-mono text-[10px] font-semibold text-[#4B6359] dark:bg-[#0B1411] dark:text-[#98B3A7]">
                  {{ ep.api_group_label }}
                </span>
              </div>

              <p v-if="ep.summary" class="mt-0.5 line-clamp-1 text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
                {{ ep.summary }}
              </p>

              <div class="mt-1.5 flex flex-wrap items-center gap-1.5 text-[10px] text-[#5D7A6E] dark:text-[#84A396]">
                <span class="inline-flex items-center gap-1">
                  <Lock v-if="ep.auth_mode !== 'anonymous'" class="h-2.5 w-2.5 text-[#0A8F5C]" />
                  <Unlock v-else class="h-2.5 w-2.5 text-amber-600" />
                  {{ authLabel(ep.auth_mode) }}
                </span>
                <span>&middot;</span>
                <span>{{ ep.param_count }} param{{ ep.param_count === 1 ? '' : 's' }}</span>
                <template v-if="ep.body_field_count > 0">
                  <span>&middot;</span>
                  <span>{{ ep.body_field_count }} body field{{ ep.body_field_count === 1 ? '' : 's' }}</span>
                </template>
                <span
                  v-if="ep.is_deprecated"
                  class="rounded bg-rose-100 px-1.5 py-0.2 font-bold text-rose-700 dark:bg-rose-950/60 dark:text-rose-300"
                >
                  Deprecated
                </span>
                <span
                  v-if="ep.is_custom_edited"
                  class="rounded bg-blue-100 px-1.5 py-0.2 font-semibold text-blue-700 dark:bg-blue-950/60 dark:text-blue-300"
                >
                  Edited
                </span>
              </div>

              <!-- Gene - Dec 30, 2026: Compact Where Used surface indicators on endpoint cards -->
              <div v-if="ep.usage_surfaces?.length" class="mt-1.5 flex flex-wrap items-center gap-1">
                <span
                  v-for="surf in ep.usage_surfaces"
                  :key="`${ep.id}-surf-${surf}`"
                  :class="usageSurfaceChipClass(surf)"
                >
                  {{ usageSurfaceShortLabel(surf) }}
                </span>
              </div>
            </button>
          </div>
        </div>
      </section>

      <!-- Right: Endpoint Detail & All Parameters Inspector -->
      <section class="lg:col-span-7 rounded-2xl border border-[#E2EDE7] bg-white overflow-hidden dark:border-[#1E332B] dark:bg-[#121F1A] lg:sticky lg:top-4">
        <div v-if="detailLoading && !selectedDetail" class="p-8 space-y-4">
          <div class="h-8 w-2/3 animate-pulse rounded-lg bg-[#F6FAF8] dark:bg-[#0B1411]"></div>
          <div class="h-24 animate-pulse rounded-xl bg-[#F6FAF8] dark:bg-[#0B1411]"></div>
          <div class="h-44 animate-pulse rounded-xl bg-[#F6FAF8] dark:bg-[#0B1411]"></div>
        </div>

        <div v-else-if="!selectedDetail" class="p-12 text-center space-y-2 text-xs text-[#4B6359] dark:text-[#98B3A7]">
          <Braces class="mx-auto h-9 w-9 text-[#0A8F5C]" />
          <div class="text-sm font-bold text-[#10221B] dark:text-[#EDF5F0]">Select an API endpoint</div>
          <p>Choose any endpoint from the list to inspect its purpose, required headers, route/query parameters, DTO request body fields, and cURL example.</p>
        </div>

        <div v-else class="max-h-[78vh] overflow-y-auto divide-y divide-[#E2EDE7] dark:divide-[#1E332B]">
          <!-- Detail Header -->
          <div class="p-5 space-y-3">
            <div class="flex flex-wrap items-start justify-between gap-2">
              <div class="flex flex-wrap items-center gap-1.5">
                <span :class="methodBadgeClass(selectedDetail.http_method)" class="!text-xs !px-2.5 !py-1">
                  {{ selectedDetail.http_method }}
                </span>
                <span class="rounded-full bg-[#ECF7F1] border border-[#C8E9D7] px-2.5 py-0.5 text-[10px] font-bold text-[#077349] dark:bg-[#173026] dark:border-[#1E332B] dark:text-[#72CA9B]">
                  {{ selectedDetail.category_name }}
                </span>
                <span class="rounded-full bg-slate-100 px-2.5 py-0.5 font-mono text-[10px] font-bold text-slate-700 dark:bg-slate-800 dark:text-slate-200">
                  {{ selectedDetail.api_group_label }}
                </span>
                <span
                  class="inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[10px] font-bold"
                  :class="selectedDetail.auth_mode === 'anonymous'
                    ? 'bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300'
                    : 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300'"
                >
                  <Lock v-if="selectedDetail.auth_mode !== 'anonymous'" class="h-3 w-3" />
                  <Unlock v-else class="h-3 w-3" />
                  {{ authLabel(selectedDetail.auth_mode) }}
                </span>
                <span
                  v-if="selectedDetail.is_deprecated"
                  class="rounded-full bg-rose-100 px-2.5 py-0.5 text-[10px] font-bold text-rose-700 dark:bg-rose-950/60 dark:text-rose-300"
                >
                  Deprecated
                </span>
              </div>

              <div class="flex items-center gap-1.5 shrink-0">
                <!-- Gene - Dec 30, 2026: Prominent Where Used button opening cross-codebase usage drawer -->
                <button
                  type="button"
                  data-testid="where-used-btn"
                  @click="whereUsedOpen = true"
                  class="inline-flex items-center gap-1.5 rounded-lg border border-[#0A8F5C]/35 bg-[#ECF7F1] px-2.5 py-1.5 text-[11px] font-bold text-[#077349] transition hover:bg-[#0A8F5C] hover:text-white dark:border-[#72CA9B]/35 dark:bg-[#173026] dark:text-[#72CA9B] dark:hover:bg-[#0A8F5C] dark:hover:text-white"
                  title="Show where this API endpoint is used in uniPaaS, Chips HTML/JS, or the Mobile/Offline App"
                >
                  <Compass class="h-3.5 w-3.5" />
                  <span>Where Used</span>
                  <span class="rounded-full bg-white/85 px-1.5 py-0.2 font-mono text-[10px] font-extrabold text-[#077349] dark:bg-[#0B1411] dark:text-[#72CA9B]">
                    {{ selectedDetail.verified_usage_count > 0 ? selectedDetail.verified_usage_count : (selectedDetail.usage_count || 0) }}
                  </span>
                </button>
                <ActionIconButton tooltip="View audit history" variant="neutral" @click="historyEndpoint = selectedDetail">
                  <History class="h-3.5 w-3.5" />
                </ActionIconButton>
                <ActionIconButton
                  v-if="canManage"
                  tooltip="Edit endpoint"
                  variant="primary"
                  @click="openEditModal(selectedDetail)"
                >
                  <SquarePen class="h-3.5 w-3.5" />
                </ActionIconButton>
                <ActionIconButton
                  v-if="canManage"
                  tooltip="Delete endpoint"
                  variant="danger"
                  @click="askDeleteEndpoint(selectedDetail)"
                >
                  <Trash2 class="h-3.5 w-3.5" />
                </ActionIconButton>
              </div>
            </div>

            <!-- Copyable Route Bar -->
            <div class="flex items-center justify-between gap-2 rounded-xl border border-[#DCEAE2] bg-[#F6FAF8] px-3.5 py-2.5 dark:border-[#1E332B] dark:bg-[#0B1411]">
              <code class="font-mono text-sm font-bold text-[#10221B] break-all dark:text-[#EDF5F0]">
                {{ selectedDetail.route }}
              </code>
              <button
                type="button"
                @click="copyText(selectedDetail.route, 'route', 'Route copied')"
                class="shrink-0 inline-flex items-center gap-1 rounded-lg border border-[#DCEAE2] bg-white px-2.5 py-1 text-[11px] font-semibold text-[#4B6359] hover:border-[#0A8F5C] hover:text-[#0A8F5C] dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#98B3A7]"
              >
                <Check v-if="copiedKey === 'route'" class="h-3 w-3 text-[#0A8F5C]" />
                <Copy v-else class="h-3 w-3" />
                {{ copiedKey === 'route' ? 'Copied' : 'Copy' }}
              </button>
            </div>

            <div>
              <h2 class="text-lg font-extrabold text-[#10221B] dark:text-[#EDF5F0]">{{ selectedDetail.title }}</h2>
              <p v-if="selectedDetail.summary" class="mt-1 text-xs leading-relaxed text-[#233E33] dark:text-[#CDE3D7]">
                {{ selectedDetail.summary }}
              </p>
            </div>

            <!-- Source Controller & Action Metadata -->
            <div
              v-if="selectedDetail.controller_name || selectedDetail.source_file"
              class="flex flex-wrap items-center gap-x-4 gap-y-1 text-[11px] text-[#4B6359] dark:text-[#98B3A7]"
            >
              <span v-if="selectedDetail.controller_name">
                Controller:
                <strong class="font-mono text-[#10221B] dark:text-[#EDF5F0]">
                  {{ selectedDetail.controller_name }}<template v-if="selectedDetail.action_name">.{{ selectedDetail.action_name }}</template>
                </strong>
              </span>
              <span v-if="selectedDetail.source_file">
                Source:
                <code class="rounded bg-[#F0F6F3] px-1.5 py-0.5 font-mono text-[10px] dark:bg-[#0B1411]">
                  {{ selectedDetail.source_file }}
                </code>
              </span>
            </div>

            <!-- Gene - Dec 30, 2026: Clickable Where Used summary strip showing product areas & consumer surfaces -->
            <div
              v-if="selectedDetail.usage_areas?.length || selectedDetail.usages?.length"
              class="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#DCEAE2] bg-[#F8FCFA] px-3.5 py-2.5 text-[11px] dark:border-[#1E332B] dark:bg-[#0D1814]"
            >
              <div class="flex flex-wrap items-center gap-1.5 min-w-0">
                <span class="font-bold uppercase tracking-wider text-[10px] text-[#4B6359] dark:text-[#98B3A7]">
                  Used In:
                </span>
                <span
                  v-for="surf in (selectedDetail.usage_surfaces || [])"
                  :key="`det-surf-${surf}`"
                  :class="usageSurfaceChipClass(surf)"
                >
                  {{ usageSurfaceShortLabel(surf) }}
                </span>
                <span
                  v-for="area in (selectedDetail.usage_areas || []).slice(0, 3)"
                  :key="`det-area-${area}`"
                  class="rounded-full border border-[#DCEAE2] bg-white px-2 py-0.5 text-[10px] font-semibold text-[#233E33] dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#CDE3D7]"
                >
                  {{ area }}
                </span>
                <span
                  v-if="(selectedDetail.usage_areas || []).length > 3"
                  class="text-[10px] font-semibold text-[#5D7A6E] dark:text-[#84A396]"
                >
                  +{{ selectedDetail.usage_areas.length - 3 }} more
                </span>
              </div>
              <button
                type="button"
                @click="whereUsedOpen = true"
                class="shrink-0 inline-flex items-center gap-1 font-bold text-[#0A8F5C] hover:underline dark:text-[#72CA9B]"
              >
                Inspect Where Used ({{ selectedDetail.usage_count || 0 }}) &rarr;
              </button>
            </div>

            <!-- Usage Notes Callout -->
            <div
              v-if="selectedDetail.usage_notes"
              class="rounded-xl border border-[#C8E9D7] bg-[#ECF7F1]/60 px-3.5 py-2.5 text-xs text-[#194A35] dark:border-[#1E332B] dark:bg-[#142720] dark:text-[#B9E2CC]"
            >
              <div class="font-bold text-[11px] uppercase tracking-wider text-[#0A8F5C] dark:text-[#72CA9B] mb-0.5">
                Usage Notes
              </div>
              <p class="leading-relaxed whitespace-pre-wrap">{{ selectedDetail.usage_notes }}</p>
            </div>

            <!-- Gene - Dec 30, 2026: Cross-stack links into Database Map programs/tables, Help Guides, and Dev Playbook -->
            <div
              v-if="hasCrossLinks"
              class="rounded-xl border border-indigo-200/80 bg-indigo-50/55 px-3.5 py-2.5 text-[11px] space-y-2 dark:border-indigo-900/60 dark:bg-indigo-950/30"
            >
              <div class="font-bold uppercase tracking-wider text-[10px] text-indigo-800 dark:text-indigo-300">
                Connected Database Map &amp; Docs
              </div>
              <div class="flex flex-wrap items-center gap-1.5">
                <RouterLink
                  v-for="prog in crossLinks.programs"
                  :key="`cl-p-${prog.program_id}`"
                  :to="{ path: '/studio/schema-map', query: { tab: 'programs', prog: String(prog.program_id) } }"
                  class="inline-flex items-center gap-1 rounded-full border border-purple-200 bg-white px-2.5 py-0.5 font-mono text-[10px] font-semibold text-purple-800 hover:bg-purple-50 dark:border-purple-900/60 dark:bg-[#121F1A] dark:text-purple-300"
                >
                  <span>Prog #{{ prog.program_id }}</span>
                  <span class="font-sans">{{ prog.name }}</span>
                </RouterLink>
                <RouterLink
                  v-for="tbl in crossLinks.tables"
                  :key="`cl-t-${tbl.id}`"
                  :to="{ path: '/studio/schema-map', query: { tab: 'tables', table: String(tbl.id) } }"
                  class="inline-flex items-center gap-1 rounded-full border border-blue-200 bg-white px-2.5 py-0.5 font-mono text-[10px] font-semibold text-blue-800 hover:bg-blue-50 dark:border-blue-900/60 dark:bg-[#121F1A] dark:text-blue-300"
                >
                  <span>{{ tbl.name }}</span>
                  <span v-if="tbl.has_write" class="text-amber-700 dark:text-amber-300">(W)</span>
                </RouterLink>
                <RouterLink
                  v-for="g in crossLinks.guides"
                  :key="`cl-g-${g.id}`"
                  :to="`/docs/${g.slug}`"
                  class="inline-flex items-center gap-1 rounded-full border border-emerald-200 bg-white px-2.5 py-0.5 text-[10px] font-semibold text-emerald-800 hover:bg-emerald-50 dark:border-emerald-900/60 dark:bg-[#121F1A] dark:text-emerald-300"
                >
                  <span>Guide: {{ g.title }}</span>
                </RouterLink>
                <RouterLink
                  v-for="pb in crossLinks.playbook"
                  :key="`cl-pb-${pb.id}`"
                  :to="{ path: '/studio/dev-playbook', query: { q: pb.title } }"
                  class="inline-flex items-center gap-1 rounded-full border border-teal-200 bg-white px-2.5 py-0.5 text-[10px] font-semibold text-teal-800 hover:bg-teal-50 dark:border-teal-900/60 dark:bg-[#121F1A] dark:text-teal-300"
                >
                  <span>Playbook: {{ pb.title }}</span>
                </RouterLink>
              </div>
            </div>
          </div>

          <!-- Parameters Section (Grouped by Header / Route / Query / Form / Hub) -->
          <div class="p-5 space-y-4 text-xs">
            <div class="flex items-center justify-between">
              <h3 class="text-xs font-extrabold uppercase tracking-wider text-[#10221B] dark:text-[#EDF5F0]">
                Parameters
              </h3>
              <span class="font-mono text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
                {{ nonBodyParams.length }} parameter{{ nonBodyParams.length === 1 ? '' : 's' }}
              </span>
            </div>

            <div v-if="!paramGroups.length" class="rounded-xl border border-dashed border-[#DCEAE2] p-4 text-center text-[#4B6359] dark:border-[#1E332B] dark:text-[#98B3A7]">
              No headers, path, or query parameters documented for this endpoint.
            </div>

            <div v-for="pg in paramGroups" :key="pg.inKey" class="space-y-1.5">
              <div class="flex items-center gap-2">
                <span :class="paramInBadgeClass(pg.inKey)">{{ pg.label }}</span>
                <span class="font-mono text-[10px] text-[#4B6359] dark:text-[#98B3A7]">{{ pg.items.length }}</span>
              </div>

              <div class="overflow-x-auto rounded-xl border border-[#E2EDE7] dark:border-[#1E332B]">
                <table class="min-w-full divide-y divide-[#E2EDE7] text-left text-[11px] dark:divide-[#1E332B]">
                  <thead class="bg-[#F6FAF8] text-[10px] font-bold uppercase tracking-wider text-[#4B6359] dark:bg-[#0F1B17] dark:text-[#98B3A7]">
                    <tr>
                      <th class="px-3 py-2">Name</th>
                      <th class="px-3 py-2">Type</th>
                      <th class="px-3 py-2">Required</th>
                      <th class="px-3 py-2">Default</th>
                      <th class="px-3 py-2">Description</th>
                    </tr>
                  </thead>
                  <tbody class="divide-y divide-[#EDF4F0] dark:divide-[#1A2B24]">
                    <tr v-for="p in pg.items" :key="`${pg.inKey}-${p.name}`" class="align-top">
                      <td class="px-3 py-2 font-mono font-bold text-[#10221B] whitespace-nowrap dark:text-[#EDF5F0]">
                        {{ p.name }}
                      </td>
                      <td class="px-3 py-2 whitespace-nowrap">
                        <span class="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] text-slate-700 dark:bg-slate-800 dark:text-slate-200">
                          {{ p.type || 'string' }}
                        </span>
                      </td>
                      <td class="px-3 py-2 whitespace-nowrap">
                        <span
                          v-if="p.required"
                          class="rounded-full bg-rose-100 px-2 py-0.5 text-[10px] font-bold text-rose-700 dark:bg-rose-950/60 dark:text-rose-300"
                        >
                          Required
                        </span>
                        <span v-else class="text-[#5D7A6E] dark:text-[#84A396]">Optional</span>
                      </td>
                      <td class="px-3 py-2 font-mono text-[10px] text-[#4B6359] whitespace-nowrap dark:text-[#98B3A7]">
                        {{ p.default || '-' }}
                      </td>
                      <td class="px-3 py-2 text-[#233E33] dark:text-[#CDE3D7]">
                        {{ p.description || '-' }}
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>
          </div>

          <!-- Request Body Schema & All DTO Fields -->
          <div
            v-if="selectedDetail.body_schema_name || selectedDetail.body_fields?.length || selectedDetail.sample_request"
            class="p-5 space-y-3 text-xs"
          >
            <div class="flex flex-wrap items-center justify-between gap-2">
              <div class="flex flex-wrap items-center gap-2">
                <h3 class="text-xs font-extrabold uppercase tracking-wider text-[#10221B] dark:text-[#EDF5F0]">
                  Request Body
                </h3>
                <code
                  v-if="selectedDetail.body_schema_name"
                  class="rounded-md bg-indigo-50 border border-indigo-200 px-2 py-0.5 font-mono text-[11px] font-bold text-indigo-700 dark:bg-indigo-950/50 dark:border-indigo-900 dark:text-indigo-300"
                >
                  {{ selectedDetail.body_schema_name }}
                </code>
                <span v-if="selectedDetail.body_fields?.length" class="font-mono text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
                  {{ selectedDetail.body_fields.length }} field{{ selectedDetail.body_fields.length === 1 ? '' : 's' }}
                </span>
              </div>

              <div v-if="selectedDetail.body_fields?.length && selectedDetail.sample_request" class="inline-flex rounded-lg border border-[#DCEAE2] p-0.5 dark:border-[#1E332B]">
                <button
                  type="button"
                  @click="bodyViewMode = 'table'"
                  class="rounded-md px-2.5 py-1 text-[11px] font-semibold transition"
                  :class="bodyViewMode === 'table' ? 'bg-[#0A8F5C] text-white' : 'text-[#4B6359] dark:text-[#98B3A7]'"
                >
                  Schema Fields
                </button>
                <button
                  type="button"
                  @click="bodyViewMode = 'json'"
                  class="rounded-md px-2.5 py-1 text-[11px] font-semibold transition"
                  :class="bodyViewMode === 'json' ? 'bg-[#0A8F5C] text-white' : 'text-[#4B6359] dark:text-[#98B3A7]'"
                >
                  Sample JSON
                </button>
              </div>
            </div>

            <!-- Body Fields Table (including nested DTO properties) -->
            <div
              v-if="selectedDetail.body_fields?.length && (bodyViewMode === 'table' || !selectedDetail.sample_request)"
              class="overflow-x-auto rounded-xl border border-[#E2EDE7] dark:border-[#1E332B]"
            >
              <table class="min-w-full divide-y divide-[#E2EDE7] text-left text-[11px] dark:divide-[#1E332B]">
                <thead class="bg-[#F6FAF8] text-[10px] font-bold uppercase tracking-wider text-[#4B6359] dark:bg-[#0F1B17] dark:text-[#98B3A7]">
                  <tr>
                    <th class="px-3 py-2">Field</th>
                    <th class="px-3 py-2">Type</th>
                    <th class="px-3 py-2">Constraints</th>
                    <th class="px-3 py-2">Default</th>
                    <th class="px-3 py-2">Notes</th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-[#EDF4F0] dark:divide-[#1A2B24]">
                  <template v-for="bf in selectedDetail.body_fields" :key="`bf-${bf.name}`">
                    <tr class="align-top">
                      <td class="px-3 py-2 font-mono font-bold text-[#10221B] whitespace-nowrap dark:text-[#EDF5F0]">
                        {{ bf.name }}
                      </td>
                      <td class="px-3 py-2 whitespace-nowrap">
                        <span class="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] text-slate-700 dark:bg-slate-800 dark:text-slate-200">
                          {{ bf.type }}
                        </span>
                      </td>
                      <td class="px-3 py-2 whitespace-nowrap space-x-1">
                        <span
                          v-if="bf.required"
                          class="rounded-full bg-rose-100 px-2 py-0.5 text-[10px] font-bold text-rose-700 dark:bg-rose-950/60 dark:text-rose-300"
                        >
                          Required
                        </span>
                        <span
                          v-if="bf.nullable"
                          class="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-600 dark:bg-slate-800 dark:text-slate-300"
                        >
                          Nullable
                        </span>
                        <span v-if="!bf.required && !bf.nullable" class="text-[#5D7A6E] dark:text-[#84A396]">Optional</span>
                      </td>
                      <td class="px-3 py-2 font-mono text-[10px] text-[#4B6359] whitespace-nowrap dark:text-[#98B3A7]">
                        {{ bf.default || '-' }}
                      </td>
                      <td class="px-3 py-2 text-[#233E33] dark:text-[#CDE3D7]">
                        {{ bf.description || '-' }}
                      </td>
                    </tr>
                    <!-- Nested DTO fields -->
                    <tr
                      v-for="sub in (bf.fields || [])"
                      :key="`bf-${bf.name}-${sub.name}`"
                      class="align-top bg-[#FAFDFB] dark:bg-[#0D1713]"
                    >
                      <td class="pl-7 pr-3 py-1.5 font-mono text-[11px] text-[#2B5A45] whitespace-nowrap dark:text-[#98CBB0]">
                        &lfloor; {{ sub.name }}
                      </td>
                      <td class="px-3 py-1.5 whitespace-nowrap">
                        <span class="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] text-slate-700 dark:bg-slate-800 dark:text-slate-200">
                          {{ sub.type }}
                        </span>
                      </td>
                      <td class="px-3 py-1.5 whitespace-nowrap">
                        <span
                          v-if="sub.required"
                          class="rounded-full bg-rose-100 px-2 py-0.5 text-[10px] font-bold text-rose-700 dark:bg-rose-950/60 dark:text-rose-300"
                        >
                          Required
                        </span>
                        <span v-else-if="sub.nullable" class="text-[10px] text-[#5D7A6E] dark:text-[#84A396]">Nullable</span>
                        <span v-else class="text-[10px] text-[#5D7A6E] dark:text-[#84A396]">Optional</span>
                      </td>
                      <td class="px-3 py-1.5 font-mono text-[10px] text-[#4B6359] whitespace-nowrap dark:text-[#98B3A7]">
                        {{ sub.default || '-' }}
                      </td>
                      <td class="px-3 py-1.5 text-[#4B6359] dark:text-[#98B3A7]">
                        {{ sub.description || '-' }}
                      </td>
                    </tr>
                  </template>
                </tbody>
              </table>
            </div>

            <!-- Sample JSON Body -->
            <div
              v-if="selectedDetail.sample_request && (bodyViewMode === 'json' || !selectedDetail.body_fields?.length)"
              class="relative overflow-hidden rounded-xl border border-[#1E332B] bg-[#0B1411]"
            >
              <pre class="max-h-72 overflow-auto p-3.5 pr-20 font-mono text-[11px] leading-relaxed text-[#D8EFE2]">{{ selectedDetail.sample_request }}</pre>
              <button
                type="button"
                @click="copyText(selectedDetail.sample_request, 'json', 'Sample JSON copied')"
                class="absolute right-2.5 top-2.5 inline-flex items-center gap-1 rounded-md border border-white/15 bg-[#172821] px-2.5 py-1 text-[10px] font-semibold text-white hover:bg-[#0A8F5C]"
              >
                <Check v-if="copiedKey === 'json'" class="h-3 w-3" />
                <Copy v-else class="h-3 w-3" />
                {{ copiedKey === 'json' ? 'Copied' : 'Copy JSON' }}
              </button>
            </div>
          </div>

          <!-- Response & Status Codes -->
          <div class="p-5 space-y-2.5 text-xs">
            <h3 class="text-xs font-extrabold uppercase tracking-wider text-[#10221B] dark:text-[#EDF5F0]">
              Response
            </h3>
            <div class="flex flex-wrap items-center gap-2">
              <span
                v-for="code in (selectedDetail.status_codes || [200])"
                :key="`sc-${code}`"
                :class="statusBadgeClass(code)"
              >
                {{ code }} {{ statusText(code) }}
              </span>
            </div>
            <p class="text-xs text-[#233E33] dark:text-[#CDE3D7]">
              {{ selectedDetail.response_shape || 'JSON response' }}
            </p>
          </div>

          <!-- Gene - Dec 30, 2026: Multi-language client request snippet generator (cURL, JS fetch, C#, Flutter Dart, Python, PowerShell) -->
          <div class="p-5 space-y-2.5 text-xs">
            <div class="flex flex-wrap items-center justify-between gap-2">
              <h3 class="text-xs font-extrabold uppercase tracking-wider text-[#10221B] dark:text-[#EDF5F0]">
                Client Request Snippets
              </h3>
              <button
                type="button"
                @click="copyText(activeSnippetCode, 'snippet', `${activeCodegenLabel} snippet copied`)"
                class="inline-flex items-center gap-1 rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-1 text-[11px] font-semibold text-[#4B6359] hover:border-[#0A8F5C] hover:text-[#0A8F5C] dark:border-[#1E332B] dark:bg-[#0B1411] dark:text-[#98B3A7]"
              >
                <Check v-if="copiedKey === 'snippet'" class="h-3 w-3 text-[#0A8F5C]" />
                <Copy v-else class="h-3 w-3" />
                {{ copiedKey === 'snippet' ? 'Copied' : `Copy ${activeCodegenLabel}` }}
              </button>
            </div>
            <div class="flex flex-wrap gap-1">
              <button
                v-for="tgt in CODEGEN_TARGETS"
                :key="tgt.id"
                type="button"
                @click="codegenTarget = tgt.id"
                class="rounded-lg border px-2.5 py-1 text-[11px] font-semibold transition"
                :class="codegenTarget === tgt.id
                  ? 'border-[#0A8F5C] bg-[#0A8F5C] text-white'
                  : 'border-[#DCEAE2] bg-[#F6FAF8] text-[#4B6359] hover:border-[#0A8F5C] dark:border-[#1E332B] dark:bg-[#0B1411] dark:text-[#98B3A7]'"
              >
                {{ tgt.label }}
              </button>
            </div>
            <div class="overflow-hidden rounded-xl border border-[#1E332B] bg-[#0B1411]">
              <pre class="max-h-64 overflow-auto p-3.5 font-mono text-[11px] leading-relaxed text-[#D8EFE2] whitespace-pre-wrap">{{ activeSnippetCode }}</pre>
            </div>
          </div>

          <!-- Gene - Dec 30, 2026: Origin-locked live Try-It test runner (enabled via MYFLO_API_TRY_IT_ENABLED + MYFLO_API_TRY_IT_BASE_URL) -->
          <div v-if="canManage && selectedDetail.http_method !== 'SIGNALR'" class="p-5 space-y-3 text-xs">
            <div class="flex flex-wrap items-center justify-between gap-2">
              <div class="flex items-center gap-2">
                <h3 class="text-xs font-extrabold uppercase tracking-wider text-[#10221B] dark:text-[#EDF5F0]">
                  Interactive Try-It Runner
                </h3>
                <span
                  v-if="tryItEnabled"
                  class="rounded-full bg-[#ECF7F1] px-2 py-0.5 font-mono text-[10px] font-bold text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]"
                >
                  {{ tryItBaseUrl }}
                </span>
                <span
                  v-else
                  class="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-600 dark:bg-slate-800 dark:text-slate-300"
                >
                  Disabled in Settings
                </span>
              </div>
              <button
                v-if="tryItEnabled"
                type="button"
                @click="tryItOpen = !tryItOpen"
                class="myflo-btn-secondary !px-2.5 !py-1 !text-[11px]"
              >
                <Play class="h-3 w-3 text-[#0A8F5C]" />
                {{ tryItOpen ? 'Hide Console' : 'Open Console' }}
              </button>
            </div>

            <p v-if="!tryItEnabled" class="text-[11px] text-[#5D7A6E] dark:text-[#84A396]">
              To send live test calls against a local or staging MyFloAPI server, enable <code class="font-mono">MYFLO_API_TRY_IT_ENABLED</code> and set <code class="font-mono">MYFLO_API_TRY_IT_BASE_URL</code> in Studio Settings.
            </p>

            <div v-else-if="tryItOpen" class="space-y-3 rounded-xl border border-[#DCEAE2] bg-[#F8FCFA] p-3.5 dark:border-[#1E332B] dark:bg-[#0D1814]">
              <div v-if="tryRoutePlaceholders.length" class="space-y-1.5">
                <div class="text-[10px] font-bold uppercase tracking-wider text-[#4B6359] dark:text-[#98B3A7]">Path Parameters</div>
                <div class="grid gap-2 sm:grid-cols-2">
                  <div v-for="rp in tryRoutePlaceholders" :key="`trp-${rp.name}`" class="flex items-center gap-1.5">
                    <span class="w-28 shrink-0 truncate font-mono text-[11px] font-bold">{{ rp.name }}</span>
                    <input
                      v-model="tryForm.pathParams[rp.name]"
                      type="text"
                      :placeholder="rp.type"
                      class="w-full rounded-lg border border-[#DCEAE2] bg-white px-2.5 py-1 font-mono text-[11px] dark:border-[#1E332B] dark:bg-[#121F1A]"
                    />
                  </div>
                </div>
              </div>

              <div v-if="tryQueryParamDefs.length" class="space-y-1.5">
                <div class="text-[10px] font-bold uppercase tracking-wider text-[#4B6359] dark:text-[#98B3A7]">Query Parameters</div>
                <div class="grid gap-2 sm:grid-cols-2">
                  <div v-for="qp in tryQueryParamDefs" :key="`tqp-${qp.name}`" class="flex items-center gap-1.5">
                    <span class="w-28 shrink-0 truncate font-mono text-[11px]">{{ qp.name }}</span>
                    <input
                      v-model="tryForm.queryParams[qp.name]"
                      type="text"
                      :placeholder="qp.default || qp.type || 'optional'"
                      class="w-full rounded-lg border border-[#DCEAE2] bg-white px-2.5 py-1 font-mono text-[11px] dark:border-[#1E332B] dark:bg-[#121F1A]"
                    />
                  </div>
                </div>
              </div>

              <div class="grid gap-2 sm:grid-cols-2">
                <div v-if="selectedDetail.auth_mode !== 'anonymous'" class="space-y-1">
                  <label class="text-[10px] font-bold uppercase tracking-wider text-[#4B6359] dark:text-[#98B3A7]">
                    JWT Bearer Token (session only)
                  </label>
                  <input
                    v-model="tryForm.bearerToken"
                    type="password"
                    autocomplete="off"
                    placeholder="eyJhbGciOi..."
                    class="w-full rounded-lg border border-[#DCEAE2] bg-white px-2.5 py-1.5 font-mono text-[11px] dark:border-[#1E332B] dark:bg-[#121F1A]"
                  />
                </div>
                <div v-for="hp in tryHeaderDefs" :key="`thp-${hp.name}`" class="space-y-1">
                  <label class="text-[10px] font-bold uppercase tracking-wider text-[#4B6359] dark:text-[#98B3A7]">
                    Header: {{ hp.name }}
                  </label>
                  <input
                    v-model="tryForm.headers[hp.name]"
                    type="text"
                    :placeholder="hp.default || hp.name"
                    class="w-full rounded-lg border border-[#DCEAE2] bg-white px-2.5 py-1.5 font-mono text-[11px] dark:border-[#1E332B] dark:bg-[#121F1A]"
                  />
                </div>
              </div>

              <div v-if="['POST', 'PUT', 'PATCH', 'DELETE'].includes(selectedDetail.http_method)" class="space-y-1">
                <label class="text-[10px] font-bold uppercase tracking-wider text-[#4B6359] dark:text-[#98B3A7]">
                  JSON Request Body
                </label>
                <textarea
                  v-model="tryForm.bodyText"
                  rows="5"
                  class="w-full rounded-lg border border-[#DCEAE2] bg-white p-2.5 font-mono text-[11px] dark:border-[#1E332B] dark:bg-[#121F1A]"
                ></textarea>
              </div>

              <div class="flex items-center justify-between gap-2">
                <button
                  type="button"
                  :disabled="tryRunning"
                  @click="executeTryIt"
                  class="myflo-btn-primary !px-3.5 !py-1.5 !text-xs disabled:opacity-60"
                >
                  <Play class="h-3.5 w-3.5" />
                  {{ tryRunning ? 'Sending...' : `Send ${selectedDetail.http_method} Request` }}
                </button>
                <span v-if="tryResult" class="font-mono text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
                  {{ tryResult.elapsed_ms }} ms
                </span>
              </div>

              <div v-if="tryError" class="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-[11px] text-rose-700 dark:border-rose-900/60 dark:bg-rose-950/40 dark:text-rose-300">
                {{ tryError }}
              </div>

              <div v-if="tryResult" class="space-y-2">
                <div class="flex flex-wrap items-center justify-between gap-2">
                  <div class="flex items-center gap-2">
                    <span :class="statusBadgeClass(tryResult.status_code)">
                      HTTP {{ tryResult.status_code }} {{ tryResult.reason_phrase }}
                    </span>
                    <code class="truncate max-w-md font-mono text-[10px] text-[#4B6359] dark:text-[#98B3A7]">
                      {{ tryResult.target_url }}
                    </code>
                  </div>
                  <button
                    type="button"
                    @click="copyText(tryResult.body_text, 'try-resp', 'Response copied')"
                    class="text-[11px] font-semibold text-[#0A8F5C] hover:underline"
                  >
                    Copy Response
                  </button>
                </div>
                <div class="overflow-hidden rounded-xl border border-[#1E332B] bg-[#0B1411]">
                  <pre class="max-h-64 overflow-auto p-3 font-mono text-[11px] leading-relaxed text-[#D8EFE2] whitespace-pre-wrap">{{ tryResult.body_text || '(empty body)' }}</pre>
                </div>
              </div>
            </div>
          </div>

          <!-- Tags & Audit Footer -->
          <div class="p-5 flex flex-wrap items-center justify-between gap-2 text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
            <div class="flex flex-wrap gap-1">
              <button
                v-for="tag in (selectedDetail.tags || [])"
                :key="`tag-${tag}`"
                type="button"
                @click="filters.q = tag; loadCatalog()"
                class="rounded bg-[#ECF7F1] px-2 py-0.5 text-[10px] font-semibold text-[#077349] hover:bg-[#0A8F5C] hover:text-white transition dark:bg-[#173026] dark:text-[#72CA9B]"
              >
                #{{ tag }}
              </button>
            </div>
            <span v-if="selectedDetail.updated_by_name">
              Updated by {{ selectedDetail.updated_by_name }}
            </span>
          </div>
        </div>
      </section>
    </div>

    <!-- Create / Edit Endpoint Modal -->
    <Teleport to="body">
      <div
        v-if="editModalOpen"
        class="fixed inset-0 z-[70] flex items-center justify-center bg-black/55 p-3 sm:p-5 backdrop-blur-sm"
        @click.self="editModalOpen = false"
      >
        <div class="flex max-h-[92vh] w-full max-w-4xl flex-col overflow-hidden rounded-2xl border border-[#DCEAE2] bg-white shadow-2xl dark:border-[#1E332B] dark:bg-[#121F1A]">
          <div class="flex items-center justify-between border-b border-[#E2EDE7] px-5 py-3.5 dark:border-[#1E332B]">
            <h2 class="text-base font-extrabold text-[#10221B] dark:text-[#EDF5F0]">
              {{ editingId ? 'Edit API Endpoint' : 'Add API Endpoint' }}
            </h2>
            <ActionIconButton tooltip="Close" variant="ghost" @click="editModalOpen = false">
              <X class="h-4 w-4" />
            </ActionIconButton>
          </div>

          <form @submit.prevent="saveEndpoint" class="flex-1 overflow-y-auto p-5 space-y-4 text-xs">
            <div class="grid gap-3 sm:grid-cols-12">
              <div class="sm:col-span-3 space-y-1">
                <label class="font-bold text-[#10221B] dark:text-[#EDF5F0]">Method</label>
                <select
                  v-model="form.http_method"
                  class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]"
                >
                  <option v-for="m in ['GET','POST','PUT','PATCH','DELETE','SIGNALR']" :key="m" :value="m">{{ m }}</option>
                </select>
              </div>
              <div class="sm:col-span-9 space-y-1">
                <label class="font-bold text-[#10221B] dark:text-[#EDF5F0]">Route *</label>
                <input
                  v-model="form.route"
                  required
                  type="text"
                  placeholder="/api/v2/offline/jobs/{jobId:int}/reschedule"
                  class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 font-mono dark:border-[#1E332B] dark:bg-[#0B1411]"
                />
              </div>
            </div>

            <div class="grid gap-3 sm:grid-cols-2">
              <div class="space-y-1">
                <label class="font-bold text-[#10221B] dark:text-[#EDF5F0]">Title *</label>
                <input
                  v-model="form.title"
                  required
                  type="text"
                  placeholder="Reschedule Job"
                  class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]"
                />
              </div>
              <div class="space-y-1">
                <label class="font-bold text-[#10221B] dark:text-[#EDF5F0]">Category</label>
                <select
                  v-model="form.category"
                  class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]"
                >
                  <option v-for="cat in categories" :key="cat.slug" :value="cat.slug">{{ cat.name }}</option>
                </select>
              </div>
            </div>

            <div class="grid gap-3 sm:grid-cols-3">
              <div class="space-y-1">
                <label class="font-bold text-[#10221B] dark:text-[#EDF5F0]">API Version / Group</label>
                <select
                  v-model="form.api_group"
                  class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]"
                >
                  <option value="v1">V1</option>
                  <option value="v2">V2</option>
                  <option value="v2-offline">V2 Offline</option>
                  <option value="v2-scheduler">V2 Scheduler</option>
                  <option value="signalr">SignalR</option>
                  <option value="custom">Custom</option>
                </select>
              </div>
              <div class="space-y-1">
                <label class="font-bold text-[#10221B] dark:text-[#EDF5F0]">Authentication</label>
                <select
                  v-model="form.auth_mode"
                  class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]"
                >
                  <option value="jwt">JWT Bearer</option>
                  <option value="custom_auth">Custom Auth</option>
                  <option value="anonymous">No [Authorize]</option>
                </select>
              </div>
              <div class="space-y-1">
                <label class="font-bold text-[#10221B] dark:text-[#EDF5F0]">Controller</label>
                <input
                  v-model="form.controller_name"
                  type="text"
                  placeholder="OfflineJobLifecycleController"
                  class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 font-mono dark:border-[#1E332B] dark:bg-[#0B1411]"
                />
              </div>
            </div>

            <div class="space-y-1">
              <label class="font-bold text-[#10221B] dark:text-[#EDF5F0]">Purpose / Summary</label>
              <textarea
                v-model="form.summary"
                rows="2"
                placeholder="Explain what this API endpoint is used for."
                class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]"
              ></textarea>
            </div>

            <div class="space-y-1">
              <label class="font-bold text-[#10221B] dark:text-[#EDF5F0]">Usage Notes &amp; Caveats</label>
              <textarea
                v-model="form.usage_notes"
                rows="2"
                placeholder="Headers, idempotency behavior, role restrictions, or caching rules."
                class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]"
              ></textarea>
            </div>

            <!-- Parameters Builder -->
            <div class="space-y-2 rounded-xl border border-[#E2EDE7] bg-[#F6FAF8] p-3.5 dark:border-[#1E332B] dark:bg-[#0F1B17]">
              <div class="flex items-center justify-between">
                <span class="font-bold text-[#10221B] dark:text-[#EDF5F0]">Parameters (Header / Route / Query / Form / Body)</span>
                <button type="button" @click="addParamRow" class="myflo-btn-secondary !py-1 !px-2.5 !text-[11px]">
                  <Plus class="h-3 w-3" />
                  Add Parameter
                </button>
              </div>
              <div v-for="(p, idx) in form.params" :key="`fp-${idx}`" class="grid gap-1.5 sm:grid-cols-12 items-center">
                <input v-model="p.name" placeholder="Name" class="sm:col-span-3 rounded border border-[#DCEAE2] bg-white px-2 py-1.5 font-mono dark:border-[#1E332B] dark:bg-[#121F1A]" />
                <select v-model="p.in" class="sm:col-span-2 rounded border border-[#DCEAE2] bg-white px-1.5 py-1.5 dark:border-[#1E332B] dark:bg-[#121F1A]">
                  <option value="header">header</option>
                  <option value="route">route</option>
                  <option value="query">query</option>
                  <option value="form">form</option>
                  <option value="body">body</option>
                  <option value="hub_arg">hub_arg</option>
                </select>
                <input v-model="p.type" placeholder="string" class="sm:col-span-2 rounded border border-[#DCEAE2] bg-white px-2 py-1.5 font-mono dark:border-[#1E332B] dark:bg-[#121F1A]" />
                <input v-model="p.description" placeholder="Description" class="sm:col-span-3 rounded border border-[#DCEAE2] bg-white px-2 py-1.5 dark:border-[#1E332B] dark:bg-[#121F1A]" />
                <label class="sm:col-span-1 inline-flex items-center gap-1 text-[10px]">
                  <input v-model="p.required" type="checkbox" class="accent-[#0A8F5C]" />
                  Req
                </label>
                <button type="button" @click="form.params.splice(idx, 1)" class="sm:col-span-1 text-rose-600 hover:underline text-right">
                  Remove
                </button>
              </div>
            </div>

            <!-- Body Schema & Fields Builder -->
            <div class="space-y-2 rounded-xl border border-[#E2EDE7] bg-[#F6FAF8] p-3.5 dark:border-[#1E332B] dark:bg-[#0F1B17]">
              <div class="flex flex-wrap items-center justify-between gap-2">
                <div class="flex items-center gap-2">
                  <span class="font-bold text-[#10221B] dark:text-[#EDF5F0]">Request Body Fields</span>
                  <input
                    v-model="form.body_schema_name"
                    placeholder="DTO class name (optional)"
                    class="rounded border border-[#DCEAE2] bg-white px-2 py-1 font-mono text-[11px] dark:border-[#1E332B] dark:bg-[#121F1A]"
                  />
                </div>
                <button type="button" @click="addBodyFieldRow" class="myflo-btn-secondary !py-1 !px-2.5 !text-[11px]">
                  <Plus class="h-3 w-3" />
                  Add Body Field
                </button>
              </div>
              <div v-for="(bf, idx) in form.body_fields" :key="`fbf-${idx}`" class="grid gap-1.5 sm:grid-cols-12 items-center">
                <input v-model="bf.name" placeholder="fieldName" class="sm:col-span-3 rounded border border-[#DCEAE2] bg-white px-2 py-1.5 font-mono dark:border-[#1E332B] dark:bg-[#121F1A]" />
                <input v-model="bf.type" placeholder="string" class="sm:col-span-2 rounded border border-[#DCEAE2] bg-white px-2 py-1.5 font-mono dark:border-[#1E332B] dark:bg-[#121F1A]" />
                <input v-model="bf.default" placeholder="Default" class="sm:col-span-2 rounded border border-[#DCEAE2] bg-white px-2 py-1.5 font-mono dark:border-[#1E332B] dark:bg-[#121F1A]" />
                <input v-model="bf.description" placeholder="Notes" class="sm:col-span-3 rounded border border-[#DCEAE2] bg-white px-2 py-1.5 dark:border-[#1E332B] dark:bg-[#121F1A]" />
                <label class="sm:col-span-1 inline-flex items-center gap-1 text-[10px]">
                  <input v-model="bf.required" type="checkbox" class="accent-[#0A8F5C]" />
                  Req
                </label>
                <button type="button" @click="form.body_fields.splice(idx, 1)" class="sm:col-span-1 text-rose-600 hover:underline text-right">
                  Remove
                </button>
              </div>
            </div>

            <div class="grid gap-3 sm:grid-cols-2">
              <div class="space-y-1">
                <label class="font-bold text-[#10221B] dark:text-[#EDF5F0]">Sample JSON Request</label>
                <textarea
                  v-model="form.sample_request"
                  rows="4"
                  class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 font-mono text-[11px] dark:border-[#1E332B] dark:bg-[#0B1411]"
                ></textarea>
              </div>
              <div class="space-y-1">
                <label class="font-bold text-[#10221B] dark:text-[#EDF5F0]">Example cURL</label>
                <textarea
                  v-model="form.curl_example"
                  rows="4"
                  class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 font-mono text-[11px] dark:border-[#1E332B] dark:bg-[#0B1411]"
                ></textarea>
              </div>
            </div>

            <div class="grid gap-3 sm:grid-cols-3">
              <div class="space-y-1">
                <label class="font-bold text-[#10221B] dark:text-[#EDF5F0]">Response Format</label>
                <input
                  v-model="form.response_shape"
                  type="text"
                  class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]"
                />
              </div>
              <div class="space-y-1">
                <label class="font-bold text-[#10221B] dark:text-[#EDF5F0]">Status Codes (comma-separated)</label>
                <input
                  v-model="form.status_codes_text"
                  type="text"
                  placeholder="200, 400, 401"
                  class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 font-mono dark:border-[#1E332B] dark:bg-[#0B1411]"
                />
              </div>
              <div class="space-y-1">
                <label class="font-bold text-[#10221B] dark:text-[#EDF5F0]">Tags (comma-separated)</label>
                <input
                  v-model="form.tags_text"
                  type="text"
                  placeholder="v2, jobs, offline"
                  class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]"
                />
              </div>
            </div>

            <label class="inline-flex items-center gap-2 font-semibold text-[#10221B] dark:text-[#EDF5F0]">
              <input v-model="form.is_deprecated" type="checkbox" class="accent-[#0A8F5C]" />
              Mark endpoint as Deprecated
            </label>

            <!-- Gene - Dec 30, 2026: Manual Where Used editor inside Create/Edit modal -->
            <div class="space-y-2 rounded-xl border border-[#E2EDE7] bg-[#F6FAF8] p-3.5 dark:border-[#1E332B] dark:bg-[#0F1B17]">
              <div class="flex items-center justify-between">
                <span class="font-bold text-[#10221B] dark:text-[#EDF5F0]">Where Used (uniPaaS / HTML / Mobile App / External)</span>
                <button type="button" @click="addUsageRow" class="myflo-btn-secondary !py-1 !px-2.5 !text-[11px]">
                  <Plus class="h-3 w-3" />
                  Add Usage Location
                </button>
              </div>
              <div v-if="!form.usages.length" class="text-[11px] text-[#5D7A6E] dark:text-[#84A396]">
                No usage entries yet. Add where this endpoint is called or run a local Where Used scan.
              </div>
              <div v-for="(u, idx) in form.usages" :key="`fu-${idx}`" class="grid gap-1.5 sm:grid-cols-12 items-center">
                <select v-model="u.source_type" class="sm:col-span-2 rounded border border-[#DCEAE2] bg-white px-1.5 py-1.5 dark:border-[#1E332B] dark:bg-[#121F1A]">
                  <option value="unipaas">uniPaaS</option>
                  <option value="chips_html">HTML</option>
                  <option value="chips_js">JS</option>
                  <option value="offline_app">Offline App</option>
                  <option value="mobile_app">Mobile App</option>
                  <option value="external">External</option>
                </select>
                <input v-model="u.area" placeholder="Area (e.g. Web Portal: Jobs)" class="sm:col-span-3 rounded border border-[#DCEAE2] bg-white px-2 py-1.5 dark:border-[#1E332B] dark:bg-[#121F1A]" />
                <input v-model="u.target" placeholder="Program / File / App Screen *" class="sm:col-span-3 rounded border border-[#DCEAE2] bg-white px-2 py-1.5 font-mono dark:border-[#1E332B] dark:bg-[#121F1A]" />
                <input v-model="u.relation" placeholder="How it is used" class="sm:col-span-3 rounded border border-[#DCEAE2] bg-white px-2 py-1.5 dark:border-[#1E332B] dark:bg-[#121F1A]" />
                <button type="button" @click="form.usages.splice(idx, 1)" class="sm:col-span-1 text-rose-600 hover:underline text-right">
                  Remove
                </button>
              </div>
            </div>

            <div class="flex justify-end gap-2 border-t border-[#E2EDE7] pt-3 dark:border-[#1E332B]">
              <button type="button" @click="editModalOpen = false" class="myflo-btn-secondary !text-xs">Cancel</button>
              <button type="submit" :disabled="saving" class="myflo-btn-primary !text-xs disabled:opacity-60">
                {{ saving ? 'Saving...' : (editingId ? 'Save Changes' : 'Create Endpoint') }}
              </button>
            </div>
          </form>
        </div>
      </div>
    </Teleport>

    <!-- Scan C# API Folder Modal -->
    <Teleport to="body">
      <div
        v-if="scanModalOpen"
        class="fixed inset-0 z-[70] flex items-center justify-center bg-black/55 p-4 backdrop-blur-sm"
        @click.self="scanModalOpen = false"
      >
        <div class="w-full max-w-lg rounded-2xl border border-[#DCEAE2] bg-white p-5 shadow-2xl space-y-4 text-xs dark:border-[#1E332B] dark:bg-[#121F1A]">
          <div class="flex items-center justify-between">
            <h2 class="text-base font-extrabold text-[#10221B] dark:text-[#EDF5F0]">Scan C# MyfloAPI Project</h2>
            <ActionIconButton tooltip="Close" variant="ghost" @click="scanModalOpen = false">
              <X class="h-4 w-4" />
            </ActionIconButton>
          </div>
          <p class="text-[#4B6359] dark:text-[#98B3A7]">
            Scans ASP.NET Core controllers, DTO models, and SignalR hubs to sync routes and parameters. Existing custom notes are preserved unless overwrite is checked.
          </p>
          <div class="space-y-1">
            <label class="font-bold text-[#10221B] dark:text-[#EDF5F0]">MyfloAPI Folder Path</label>
            <input
              v-model="scanForm.source_dir"
              type="text"
              placeholder="C:\myFloAPI"
              class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 font-mono dark:border-[#1E332B] dark:bg-[#0B1411]"
            />
          </div>

          <!-- Gene - Dec 30, 2026: Optional cross-codebase folders for Where Used tracing during scans -->
          <div class="space-y-2.5 rounded-xl border border-[#E2EDE7] bg-[#F8FCFA] p-3 dark:border-[#1E332B] dark:bg-[#0D1814]">
            <div class="font-bold text-[11px] text-[#10221B] dark:text-[#EDF5F0]">
              Where Used Cross-Reference Folders (Optional)
            </div>
            <div class="space-y-1">
              <label class="text-[11px] font-semibold text-[#4B6359] dark:text-[#98B3A7]">Chips Web Folder (HTML / JS)</label>
              <input
                v-model="scanForm.chips_dir"
                type="text"
                placeholder="C:\Data\Websites\Chips"
                class="w-full rounded-lg border border-[#DCEAE2] bg-white px-2.5 py-1.5 font-mono text-[11px] dark:border-[#1E332B] dark:bg-[#0B1411]"
              />
            </div>
            <div class="space-y-1">
              <label class="text-[11px] font-semibold text-[#4B6359] dark:text-[#98B3A7]">uniPaaS Source Folder</label>
              <input
                v-model="scanForm.unipaas_dir"
                type="text"
                placeholder="C:\Data\MV101Apps\MyFlo\source"
                class="w-full rounded-lg border border-[#DCEAE2] bg-white px-2.5 py-1.5 font-mono text-[11px] dark:border-[#1E332B] dark:bg-[#0B1411]"
              />
            </div>
            <div class="space-y-1">
              <label class="text-[11px] font-semibold text-[#4B6359] dark:text-[#98B3A7]">Offline / Mobile App Folder (Flutter)</label>
              <input
                v-model="scanForm.offline_app_dir"
                type="text"
                placeholder="C:\Users\developer1\Documents\Documentation\offlineapp"
                class="w-full rounded-lg border border-[#DCEAE2] bg-white px-2.5 py-1.5 font-mono text-[11px] dark:border-[#1E332B] dark:bg-[#0B1411]"
              />
            </div>
          </div>

          <label class="inline-flex items-center gap-2 text-[#10221B] dark:text-[#EDF5F0]">
            <input v-model="scanForm.overwrite_custom_edits" type="checkbox" class="accent-[#0A8F5C]" />
            Overwrite manually edited summaries and usage notes
          </label>
          <div class="flex flex-wrap justify-end gap-2 pt-2">
            <button type="button" @click="scanModalOpen = false" class="myflo-btn-secondary !text-xs">Cancel</button>
            <button
              type="button"
              :disabled="scanning || scanningUsages"
              @click="runUsageScanOnly"
              class="myflo-btn-secondary !text-xs disabled:opacity-60"
              title="Refresh Where Used mappings on existing endpoints without re-scanning C# controllers"
            >
              <Compass class="h-3.5 w-3.5" />
              {{ scanningUsages ? 'Scanning Where Used...' : 'Where Used Only' }}
            </button>
            <button type="button" :disabled="scanning || scanningUsages" @click="runScan" class="myflo-btn-primary !text-xs disabled:opacity-60">
              <FolderSearch class="h-3.5 w-3.5" />
              {{ scanning ? 'Scanning...' : 'Run Full Scan' }}
            </button>
          </div>
        </div>
      </div>
    </Teleport>

    <!-- Import JSON Snapshot Modal -->
    <Teleport to="body">
      <div
        v-if="importModalOpen"
        class="fixed inset-0 z-[70] flex items-center justify-center bg-black/55 p-4 backdrop-blur-sm"
        @click.self="importModalOpen = false"
      >
        <div class="w-full max-w-lg rounded-2xl border border-[#DCEAE2] bg-white p-5 shadow-2xl space-y-4 text-xs dark:border-[#1E332B] dark:bg-[#121F1A]">
          <div class="flex items-center justify-between">
            <h2 class="text-base font-extrabold text-[#10221B] dark:text-[#EDF5F0]">Import API Snapshot JSON</h2>
            <ActionIconButton tooltip="Close" variant="ghost" @click="importModalOpen = false">
              <X class="h-4 w-4" />
            </ActionIconButton>
          </div>
          <p class="text-[#4B6359] dark:text-[#98B3A7]">
            Upload a JSON snapshot exported from a workstation scan to update this environment without local C# source access.
          </p>
          <input
            type="file"
            accept=".json,application/json"
            @change="onImportFileChange"
            class="block w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 text-xs dark:border-[#1E332B] dark:bg-[#0B1411]"
          />
          <label class="inline-flex items-center gap-2 text-[#10221B] dark:text-[#EDF5F0]">
            <input v-model="importOverwrite" type="checkbox" class="accent-[#0A8F5C]" />
            Overwrite manually edited summaries and usage notes
          </label>
          <div class="flex justify-end gap-2 pt-2">
            <button type="button" @click="importModalOpen = false" class="myflo-btn-secondary !text-xs">Cancel</button>
            <button
              type="button"
              :disabled="!importFile || importing"
              @click="runImport"
              class="myflo-btn-primary !text-xs disabled:opacity-60"
            >
              <Upload class="h-3.5 w-3.5" />
              {{ importing ? 'Importing...' : 'Import Snapshot' }}
            </button>
          </div>
        </div>
      </div>
    </Teleport>

    <!-- Delete Confirmation Dialog -->
    <ConfirmDialog
      :open="Boolean(pendingDelete)"
      title="Delete API Endpoint"
      :message="pendingDelete ? `Delete ${pendingDelete.http_method} ${pendingDelete.route} from API Reference?` : ''"
      confirm-text="Delete"
      variant="danger"
      @cancel="pendingDelete = null"
      @confirm="confirmDeleteEndpoint"
    />

    <!-- Per-Record Audit History Drawer -->
    <RecordHistoryDrawer
      :open="Boolean(historyEndpoint)"
      entity-type="api_catalog"
      :entity-id="historyEndpoint?.id ?? ''"
      :title="historyEndpoint ? `${historyEndpoint.http_method} ${historyEndpoint.route}` : ''"
      :subtitle="historyEndpoint?.title || ''"
      @close="historyEndpoint = null"
    />

    <!-- Gene - Dec 30, 2026: Cross-codebase Where Used Inspector Drawer -->
    <ApiWhereUsedDrawer
      :open="whereUsedOpen"
      :endpoint="selectedDetail"
      :can-manage="canManage"
      @close="whereUsedOpen = false"
      @edit="handleEditFromWhereUsed"
    />

    <!-- Gene - Dec 30, 2026: API Contract & Catalog Health Audit Modal -->
    <ApiContractAuditModal
      :open="auditModalOpen"
      :audit="auditReport"
      :loading="auditLoading"
      @close="auditModalOpen = false"
      @refresh="loadAuditReport"
      @select-endpoint="jumpToAuditedEndpoint"
    />
  </div>
</template>

<script setup>
// Gene - Dec 29, 2026: Developer API Reference master-detail workbench with FTS5 filtering, DTO inspection, and C# scan
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import {
  Braces,
  Briefcase,
  Building2,
  CalendarRange,
  Check,
  ClipboardCheck,
  Code2,
  Compass,
  Copy,
  Cpu,
  CreditCard,
  Download,
  FileSpreadsheet,
  FolderSearch,
  History,
  KeyRound,
  Layers,
  LayoutDashboard,
  Lock,
  Play,
  Plug,
  Plus,
  Radio,
  RefreshCw,
  RotateCcw,
  Search,
  ShieldCheck,
  SquarePen,
  Trash2,
  Unlock,
  Upload,
  WifiOff,
  Wrench,
  X
} from 'lucide-vue-next'
import ActionIconButton from '@/components/shared/ActionIconButton.vue'
import ConfirmDialog from '@/components/shared/ConfirmDialog.vue'
import RecordHistoryDrawer from '@/components/shared/RecordHistoryDrawer.vue'
import ApiWhereUsedDrawer from '@/components/studio/ApiWhereUsedDrawer.vue'
import ApiContractAuditModal from '@/components/studio/ApiContractAuditModal.vue'
import { apiRequest } from '@/services/api'
import { useUiStore } from '@/stores/ui'
import { CODEGEN_TARGETS, extractRoutePlaceholders, generateApiSnippet } from '@/utils/apiCodegen'

const ui = useUiStore()

const loading = ref(false)
const detailLoading = ref(false)
const saving = ref(false)
const scanning = ref(false)
const scanningUsages = ref(false)
const importing = ref(false)
const reseeding = ref(false)

const items = ref([])
const allTotal = ref(0)
const categories = ref([])
const groupCounts = ref({})
const methodCounts = ref({})
const authCounts = ref({})
const usageSurfaceCounts = ref({})
const controllers = ref([])
const canManage = ref(false)
const scanEnabled = ref(false)
const tryItEnabled = ref(false)
const tryItBaseUrl = ref('')
const defaultSourceDir = ref('C:\\myFloAPI')
const defaultChipsDir = ref('C:\\Data\\Websites\\Chips')
const defaultUnipaasDir = ref('C:\\Data\\MV101Apps\\MyFlo\\source')
const defaultOfflineAppDir = ref('C:\\Users\\developer1\\Documents\\Documentation\\offlineapp')

const selectedId = ref(null)
const selectedDetail = ref(null)
const whereUsedOpen = ref(false)
const bodyViewMode = ref('table')
// Gene - Dec 30, 2026: Codegen target, cross-stack links, contract audit state, and Try-It runner state
const codegenTarget = ref('curl')
const crossLinks = ref({ programs: [], tables: [], guides: [], playbook: [] })
const auditModalOpen = ref(false)
const auditLoading = ref(false)
const auditReport = ref(null)
const tryItOpen = ref(false)
const tryRunning = ref(false)
const tryResult = ref(null)
const tryError = ref('')
const tryForm = reactive({
  pathParams: {},
  queryParams: {},
  headers: {},
  bearerToken: '',
  bodyText: ''
})
let initialEndpointParam = null
const copiedKey = ref('')
let copyTimer = null
let searchTimer = null

const filters = reactive({
  q: '',
  category: 'all',
  api_group: 'all',
  method: 'all',
  auth_mode: 'all',
  controller: 'all',
  used_in: 'all'
})

// Modals & drawers
const editModalOpen = ref(false)
const editingId = ref(null)
const editingVersion = ref(null)
const pendingDelete = ref(null)
const historyEndpoint = ref(null)
const scanModalOpen = ref(false)
const scanForm = reactive({
  source_dir: 'C:\\myFloAPI',
  chips_dir: 'C:\\Data\\Websites\\Chips',
  unipaas_dir: 'C:\\Data\\MV101Apps\\MyFlo\\source',
  offline_app_dir: 'C:\\Users\\developer1\\Documents\\Documentation\\offlineapp',
  overwrite_custom_edits: false
})
const importModalOpen = ref(false)
const importFile = ref(null)
const importOverwrite = ref(false)

const form = reactive({
  http_method: 'GET',
  route: '',
  title: '',
  category: 'jobs-field-ops',
  api_group: 'v2',
  controller_name: '',
  action_name: '',
  source_file: '',
  auth_mode: 'jwt',
  summary: '',
  usage_notes: '',
  params: [],
  body_schema_name: '',
  body_fields: [],
  sample_request: '',
  response_shape: 'APIResponseModel JSON (`{ status, message, data }`)',
  status_codes_text: '200',
  curl_example: '',
  tags_text: '',
  usages: [],
  is_deprecated: false
})

const ICON_MAP = {
  KeyRound,
  Briefcase,
  CalendarRange,
  WifiOff,
  Cpu,
  ClipboardCheck,
  Building2,
  LayoutDashboard,
  CreditCard,
  FileSpreadsheet,
  Radio,
  Plug,
  Wrench,
  Code2
}

function categoryIcon(name) {
  return ICON_MAP[name] || Code2
}

const groupTabs = computed(() => {
  const gc = groupCounts.value || {}
  const list = [
    { id: 'all', label: 'All APIs', count: allTotal.value },
    { id: 'v2', label: 'V2', count: gc.v2 || 0 },
    { id: 'v2-offline', label: 'V2 Offline', count: gc['v2-offline'] || 0 },
    { id: 'v2-scheduler', label: 'V2 Scheduler', count: gc['v2-scheduler'] || 0 },
    { id: 'v1', label: 'V1', count: gc.v1 || 0 },
    { id: 'signalr', label: 'SignalR', count: gc.signalr || 0 }
  ]
  if ((gc.custom || 0) > 0) {
    list.push({ id: 'custom', label: 'Custom', count: gc.custom })
  }
  return list
})

const availableMethods = computed(() => {
  const preferred = ['GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'SIGNALR']
  const present = Object.keys(methodCounts.value || {})
  return [...preferred.filter((m) => present.includes(m)), ...present.filter((m) => !preferred.includes(m))]
})

const selectedCategoryMeta = computed(() => {
  if (filters.category === 'all') return null
  return categories.value.find((c) => c.slug === filters.category) || null
})

const hasActiveFilters = computed(() => {
  return Boolean(
    filters.q.trim() ||
    filters.category !== 'all' ||
    filters.api_group !== 'all' ||
    filters.method !== 'all' ||
    filters.auth_mode !== 'all' ||
    filters.controller !== 'all' ||
    filters.used_in !== 'all'
  )
})

const groupedItems = computed(() => {
  if (filters.category !== 'all') {
    const meta = selectedCategoryMeta.value
    return [
      {
        slug: filters.category,
        name: meta?.name || filters.category,
        icon: meta?.icon || 'Code2',
        items: items.value
      }
    ]
  }
  const catMetaBySlug = Object.fromEntries(categories.value.map((c) => [c.slug, c]))
  const map = new Map()
  for (const ep of items.value) {
    const slug = ep.category || 'system-diagnostics'
    if (!map.has(slug)) {
      const meta = catMetaBySlug[slug]
      map.set(slug, {
        slug,
        name: meta?.name || ep.category_name || slug,
        icon: meta?.icon || 'Code2',
        sort: meta?.sort_order ?? 999,
        items: []
      })
    }
    map.get(slug).items.push(ep)
  }
  return [...map.values()].sort((a, b) => a.sort - b.sort)
})

const nonBodyParams = computed(() => {
  const raw = selectedDetail.value?.params || []
  return raw.filter((p) => p.in !== 'body')
})

// Gene - Dec 30, 2026: Dynamic OpenAPI 3.1 download URL, multi-language snippet, and Try-It parameter bindings
const openApiExportHref = computed(() => {
  const qs = new URLSearchParams()
  if (filters.api_group !== 'all') qs.set('api_group', filters.api_group)
  if (filters.category !== 'all') qs.set('category', filters.category)
  const s = qs.toString()
  return `/api/v1/api-catalog/openapi.json${s ? `?${s}` : ''}`
})

const activeCodegenLabel = computed(() => {
  return CODEGEN_TARGETS.find((t) => t.id === codegenTarget.value)?.label || 'cURL'
})

const activeSnippetCode = computed(() => {
  return generateApiSnippet(selectedDetail.value, codegenTarget.value, tryItBaseUrl.value)
})

const hasCrossLinks = computed(() => {
  const cl = crossLinks.value
  return Boolean(
    cl.programs?.length || cl.tables?.length || cl.guides?.length || cl.playbook?.length
  )
})

const tryRoutePlaceholders = computed(() => extractRoutePlaceholders(selectedDetail.value?.route || ''))
const tryQueryParamDefs = computed(() =>
  (selectedDetail.value?.params || []).filter((p) => (p.in || 'query') === 'query' && p.name)
)
const tryHeaderDefs = computed(() =>
  (selectedDetail.value?.params || []).filter(
    (p) => p.in === 'header' && p.name && p.name.toLowerCase() !== 'authorization'
  )
)

const paramGroups = computed(() => {
  const order = [
    { inKey: 'header', label: 'Headers' },
    { inKey: 'route', label: 'Path / Route Params' },
    { inKey: 'query', label: 'Query Params' },
    { inKey: 'form', label: 'Form / File Params' },
    { inKey: 'hub_arg', label: 'SignalR Hub Arguments' }
  ]
  const raw = selectedDetail.value?.params || []
  return order
    .map((o) => ({
      ...o,
      items: raw.filter((p) => (p.in || 'query') === o.inKey)
    }))
    .filter((g) => g.items.length > 0)
})

function methodBadgeClass(method) {
  const m = String(method || 'GET').toUpperCase()
  const base = 'inline-flex items-center justify-center rounded-md px-1.5 py-0.5 font-mono text-[10px] font-extrabold tracking-wide'
  if (m === 'GET') return `${base} bg-emerald-100 text-emerald-800 dark:bg-emerald-950/70 dark:text-emerald-300`
  if (m === 'POST') return `${base} bg-blue-100 text-blue-800 dark:bg-blue-950/70 dark:text-blue-300`
  if (m === 'PATCH') return `${base} bg-amber-100 text-amber-800 dark:bg-amber-950/70 dark:text-amber-300`
  if (m === 'PUT') return `${base} bg-violet-100 text-violet-800 dark:bg-violet-950/70 dark:text-violet-300`
  if (m === 'DELETE') return `${base} bg-rose-100 text-rose-800 dark:bg-rose-950/70 dark:text-rose-300`
  if (m === 'SIGNALR') return `${base} bg-cyan-100 text-cyan-800 dark:bg-cyan-950/70 dark:text-cyan-300`
  return `${base} bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-200`
}

function paramInBadgeClass(inKey) {
  const base = 'rounded-full px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wider'
  if (inKey === 'header') return `${base} bg-indigo-100 text-indigo-800 dark:bg-indigo-950/60 dark:text-indigo-300`
  if (inKey === 'route') return `${base} bg-emerald-100 text-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300`
  if (inKey === 'query') return `${base} bg-blue-100 text-blue-800 dark:bg-blue-950/60 dark:text-blue-300`
  if (inKey === 'form') return `${base} bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300`
  return `${base} bg-cyan-100 text-cyan-800 dark:bg-cyan-950/60 dark:text-cyan-300`
}

function statusBadgeClass(code) {
  const c = Number(code)
  const base = 'rounded-md px-2 py-0.5 font-mono text-[10px] font-bold'
  if (c >= 200 && c < 300) return `${base} bg-emerald-100 text-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300`
  if (c >= 300 && c < 400) return `${base} bg-blue-100 text-blue-800 dark:bg-blue-950/60 dark:text-blue-300`
  if (c >= 400 && c < 500) return `${base} bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300`
  return `${base} bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-200`
}

function statusText(code) {
  const map = {
    101: 'Switching Protocols',
    200: 'OK',
    201: 'Created',
    202: 'Accepted',
    204: 'No Content',
    304: 'Not Modified',
    400: 'Bad Request',
    401: 'Unauthorized',
    403: 'Forbidden',
    404: 'Not Found',
    409: 'Conflict'
  }
  return map[Number(code)] || ''
}

function authLabel(mode) {
  if (mode === 'jwt') return 'JWT Bearer'
  if (mode === 'custom_auth') return 'Custom Auth'
  return 'Public / No [Authorize]'
}

// Gene - Dec 30, 2026: Compact label and styling helpers for Where Used surface pills
function usageSurfaceShortLabel(surf) {
  const map = {
    unipaas: 'uniPaaS',
    chips_html: 'HTML',
    chips_js: 'JS',
    offline_app: 'Offline App',
    mobile_app: 'Mobile App',
    external: 'External'
  }
  return map[surf] || surf
}

function usageSurfaceChipClass(surf) {
  const base = 'rounded px-1.5 py-0.2 text-[9px] font-bold uppercase tracking-wide'
  if (surf === 'unipaas') return `${base} bg-purple-100 text-purple-800 dark:bg-purple-950/60 dark:text-purple-300`
  if (surf === 'chips_html') return `${base} bg-emerald-100 text-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300`
  if (surf === 'chips_js') return `${base} bg-teal-100 text-teal-800 dark:bg-teal-950/60 dark:text-teal-300`
  if (surf === 'offline_app') return `${base} bg-violet-100 text-violet-800 dark:bg-violet-950/60 dark:text-violet-300`
  if (surf === 'mobile_app') return `${base} bg-sky-100 text-sky-800 dark:bg-sky-950/60 dark:text-sky-300`
  return `${base} bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300`
}

function resetFilters() {
  filters.q = ''
  filters.category = 'all'
  filters.api_group = 'all'
  filters.method = 'all'
  filters.auth_mode = 'all'
  filters.controller = 'all'
  filters.used_in = 'all'
  loadCatalog()
}

function debouncedLoad() {
  if (searchTimer) clearTimeout(searchTimer)
  searchTimer = setTimeout(() => {
    loadCatalog()
  }, 220)
}

async function loadCatalog() {
  loading.value = true
  try {
    const params = new URLSearchParams()
    if (filters.q.trim()) params.set('q', filters.q.trim())
    if (filters.category !== 'all') params.set('category', filters.category)
    if (filters.api_group !== 'all') params.set('api_group', filters.api_group)
    if (filters.method !== 'all') params.set('method', filters.method)
    if (filters.auth_mode !== 'all') params.set('auth_mode', filters.auth_mode)
    if (filters.controller !== 'all') params.set('controller', filters.controller)
    if (filters.used_in !== 'all') params.set('used_in', filters.used_in)

    const qs = params.toString()
    const res = await apiRequest(`/api/v1/api-catalog${qs ? `?${qs}` : ''}`)
    items.value = res.items || []
    allTotal.value = Number(res.all_total || 0)
    categories.value = res.categories || []
    groupCounts.value = res.group_counts || {}
    methodCounts.value = res.method_counts || {}
    authCounts.value = res.auth_counts || {}
    usageSurfaceCounts.value = res.usage_surface_counts || {}
    controllers.value = res.controllers || []
    canManage.value = Boolean(res.can_manage)
    scanEnabled.value = Boolean(res.scan_enabled)
    tryItEnabled.value = Boolean(res.try_it_enabled)
    tryItBaseUrl.value = res.try_it_base_url || ''
    if (res.default_source_dir) {
      defaultSourceDir.value = res.default_source_dir
    }
    if (res.default_chips_dir) {
      defaultChipsDir.value = res.default_chips_dir
    }
    if (res.default_unipaas_dir) {
      defaultUnipaasDir.value = res.default_unipaas_dir
    }
    if (res.default_offline_app_dir) {
      defaultOfflineAppDir.value = res.default_offline_app_dir
    }

    if (items.value.length > 0) {
      if (initialEndpointParam && items.value.some((ep) => ep.id === initialEndpointParam)) {
        const targetId = initialEndpointParam
        initialEndpointParam = null
        await selectEndpoint(targetId)
      } else {
        const stillVisible = items.value.some((ep) => ep.id === selectedId.value)
        if (!stillVisible) {
          await selectEndpoint(items.value[0].id)
        }
      }
    } else {
      selectedId.value = null
      selectedDetail.value = null
    }
  } catch (err) {
    ui.notify(err.message || 'Failed to load API Reference.', 'error')
  } finally {
    loading.value = false
  }
}

async function selectEndpoint(id) {
  selectedId.value = id
  detailLoading.value = true
  bodyViewMode.value = 'table'
  tryResult.value = null
  tryError.value = ''
  crossLinks.value = { programs: [], tables: [], guides: [], playbook: [] }
  try {
    const detail = await apiRequest(`/api/v1/api-catalog/${id}`)
    selectedDetail.value = detail
    resetTryItInputs(detail)
    loadCrossLinks(id)
  } catch (err) {
    ui.notify(err.message || 'Failed to load endpoint details.', 'error')
  } finally {
    detailLoading.value = false
  }
}

function resetTryItInputs(detail) {
  tryForm.pathParams = {}
  tryForm.queryParams = {}
  tryForm.headers = {}
  for (const rp of extractRoutePlaceholders(detail?.route || '')) {
    tryForm.pathParams[rp.name] = ''
  }
  for (const p of detail?.params || []) {
    if (p.in === 'query' && p.name) {
      tryForm.queryParams[p.name] = p.default || ''
    } else if (p.in === 'header' && p.name && p.name.toLowerCase() !== 'authorization') {
      tryForm.headers[p.name] = p.default || ''
    }
  }
  tryForm.bodyText = detail?.sample_request || ''
}

async function loadCrossLinks(id) {
  try {
    const res = await apiRequest(`/api/v1/api-catalog/${id}/cross-links`)
    if (selectedId.value !== id) return
    crossLinks.value = {
      programs: Array.isArray(res?.programs) ? res.programs : [],
      tables: Array.isArray(res?.tables) ? res.tables : [],
      guides: Array.isArray(res?.guides) ? res.guides : [],
      playbook: Array.isArray(res?.playbook) ? res.playbook : []
    }
  } catch {
    crossLinks.value = { programs: [], tables: [], guides: [], playbook: [] }
  }
}

async function openAuditModal() {
  auditModalOpen.value = true
  if (!auditReport.value) {
    await loadAuditReport()
  }
}

async function loadAuditReport() {
  auditLoading.value = true
  try {
    auditReport.value = await apiRequest('/api/v1/api-catalog/audit')
  } catch (err) {
    ui.notify(err.message || 'Unable to run API catalog audit.', 'error')
  } finally {
    auditLoading.value = false
  }
}

async function jumpToAuditedEndpoint(endpointId) {
  auditModalOpen.value = false
  if (!items.value.some((ep) => ep.id === endpointId)) {
    filters.q = ''
    filters.category = 'all'
    filters.api_group = 'all'
    filters.method = 'all'
    filters.auth_mode = 'all'
    filters.controller = 'all'
    filters.used_in = 'all'
    initialEndpointParam = endpointId
    await loadCatalog()
  } else {
    await selectEndpoint(endpointId)
  }
}

async function executeTryIt() {
  if (!selectedDetail.value) return
  tryRunning.value = true
  tryError.value = ''
  tryResult.value = null
  try {
    tryResult.value = await apiRequest(`/api/v1/api-catalog/${selectedDetail.value.id}/try`, {
      method: 'POST',
      body: {
        path_params: tryForm.pathParams,
        query_params: tryForm.queryParams,
        headers: tryForm.headers,
        bearer_token: tryForm.bearerToken,
        body_text: tryForm.bodyText
      },
      timeoutMs: 20000
    })
  } catch (err) {
    tryError.value = err.message || 'Try-It request failed.'
  } finally {
    tryRunning.value = false
  }
}

async function copyText(text, key, successMsg) {
  try {
    await navigator.clipboard.writeText(String(text || ''))
    copiedKey.value = key
    if (copyTimer) clearTimeout(copyTimer)
    copyTimer = setTimeout(() => {
      copiedKey.value = ''
    }, 1800)
    ui.notify(successMsg || 'Copied to clipboard.', 'success')
  } catch {
    ui.notify('Clipboard copy failed.', 'error')
  }
}

function addParamRow() {
  form.params.push({ name: '', in: 'query', type: 'string', required: false, default: '', description: '' })
}

function addBodyFieldRow() {
  form.body_fields.push({ name: '', cs_name: '', type: 'string', required: false, nullable: false, default: '', description: '' })
}

function addUsageRow() {
  form.usages.push({
    source_type: 'chips_html',
    area: '',
    target: '',
    file: '',
    symbol: '',
    line: null,
    program_id: null,
    program_public: '',
    program_folder: '',
    relation: '',
    via: '',
    snippet: '',
    inferred: false
  })
}

function handleEditFromWhereUsed(detail) {
  whereUsedOpen.value = false
  if (detail) openEditModal(detail)
}

function openCreateModal() {
  editingId.value = null
  editingVersion.value = null
  Object.assign(form, {
    http_method: 'GET',
    route: '/api/v2/',
    title: '',
    category: filters.category !== 'all' ? filters.category : 'jobs-field-ops',
    api_group: filters.api_group !== 'all' ? filters.api_group : 'v2',
    controller_name: '',
    action_name: '',
    source_file: '',
    auth_mode: 'jwt',
    summary: '',
    usage_notes: '',
    params: [
      { name: 'Authorization', in: 'header', type: 'string', required: true, default: '', description: 'JWT Bearer access token.' },
      { name: 'X-System-ID', in: 'header', type: 'string', required: true, default: '', description: 'Target myFLO tenant system ID.' }
    ],
    body_schema_name: '',
    body_fields: [],
    sample_request: '',
    response_shape: 'APIResponseModel JSON (`{ status, message, data }`)',
    status_codes_text: '200',
    curl_example: '',
    tags_text: '',
    usages: [],
    is_deprecated: false
  })
  editModalOpen.value = true
}

function openEditModal(detail) {
  editingId.value = detail.id
  editingVersion.value = detail.edit_version || 1
  Object.assign(form, {
    http_method: detail.http_method || 'GET',
    route: detail.route || '',
    title: detail.title || '',
    category: detail.category || 'system-diagnostics',
    api_group: detail.api_group || 'v2',
    controller_name: detail.controller_name || '',
    action_name: detail.action_name || '',
    source_file: detail.source_file || '',
    auth_mode: detail.auth_mode || 'jwt',
    summary: detail.summary || '',
    usage_notes: detail.usage_notes || '',
    params: (detail.params || []).map((p) => ({
      name: p.name || '',
      in: p.in || 'query',
      type: p.type || 'string',
      required: Boolean(p.required),
      default: p.default || '',
      description: p.description || ''
    })),
    body_schema_name: detail.body_schema_name || '',
    body_fields: (detail.body_fields || []).map((bf) => ({
      name: bf.name || '',
      cs_name: bf.cs_name || bf.name || '',
      type: bf.type || 'string',
      required: Boolean(bf.required),
      nullable: Boolean(bf.nullable),
      default: bf.default || '',
      description: bf.description || '',
      fields: Array.isArray(bf.fields) ? bf.fields : []
    })),
    sample_request: detail.sample_request || '',
    response_shape: detail.response_shape || '',
    status_codes_text: (detail.status_codes || [200]).join(', '),
    curl_example: detail.curl_example || '',
    tags_text: (detail.tags || []).join(', '),
    usages: (detail.usages || []).map((u) => ({
      source_type: u.source_type || 'external',
      area: u.area || '',
      target: u.target || '',
      file: u.file || '',
      symbol: u.symbol || '',
      line: u.line ?? null,
      program_id: u.program_id ?? null,
      program_public: u.program_public || '',
      program_folder: u.program_folder || '',
      relation: u.relation || '',
      via: u.via || '',
      snippet: u.snippet || '',
      inferred: Boolean(u.inferred)
    })),
    is_deprecated: Boolean(detail.is_deprecated)
  })
  editModalOpen.value = true
}

async function saveEndpoint() {
  saving.value = true
  try {
    const statusCodes = form.status_codes_text
      .split(',')
      .map((s) => Number(s.trim()))
      .filter((n) => Number.isInteger(n) && n >= 100 && n <= 599)
    const tags = form.tags_text
      .split(',')
      .map((t) => t.trim())
      .filter(Boolean)
    const cleanParams = form.params
      .filter((p) => p.name && p.name.trim())
      .map((p) => ({
        name: p.name.trim(),
        in: p.in || 'query',
        type: (p.type || 'string').trim(),
        required: Boolean(p.required),
        default: String(p.default || '').trim(),
        description: String(p.description || '').trim()
      }))
    const cleanBodyFields = form.body_fields
      .filter((bf) => bf.name && bf.name.trim())
      .map((bf) => ({
        name: bf.name.trim(),
        cs_name: (bf.cs_name || bf.name).trim(),
        type: (bf.type || 'string').trim(),
        required: Boolean(bf.required),
        nullable: Boolean(bf.nullable),
        default: String(bf.default || '').trim(),
        description: String(bf.description || '').trim(),
        fields: Array.isArray(bf.fields) ? bf.fields : []
      }))

    const cleanUsages = form.usages
      .filter((u) => u.target && u.target.trim())
      .map((u) => ({
        source_type: u.source_type || 'external',
        area: String(u.area || '').trim(),
        target: u.target.trim(),
        file: String(u.file || '').trim(),
        symbol: String(u.symbol || '').trim(),
        line: u.line ? Number(u.line) : null,
        program_id: u.program_id ? Number(u.program_id) : null,
        program_public: String(u.program_public || '').trim(),
        program_folder: String(u.program_folder || '').trim(),
        relation: String(u.relation || '').trim(),
        via: String(u.via || '').trim(),
        snippet: String(u.snippet || '').trim(),
        inferred: Boolean(u.inferred)
      }))

    const payload = {
      http_method: form.http_method,
      route: form.route.trim(),
      title: form.title.trim(),
      category: form.category,
      api_group: form.api_group,
      controller_name: form.controller_name.trim(),
      action_name: form.action_name.trim(),
      source_file: form.source_file.trim(),
      auth_mode: form.auth_mode,
      summary: form.summary.trim(),
      usage_notes: form.usage_notes.trim(),
      params: cleanParams,
      body_schema_name: form.body_schema_name.trim(),
      body_fields: cleanBodyFields,
      sample_request: form.sample_request,
      response_shape: form.response_shape.trim(),
      status_codes: statusCodes.length ? statusCodes : [200],
      curl_example: form.curl_example,
      tags,
      usages: cleanUsages,
      is_deprecated: Boolean(form.is_deprecated)
    }

    let saved
    if (editingId.value) {
      payload.expected_version = editingVersion.value
      saved = await apiRequest(`/api/v1/api-catalog/${editingId.value}`, { method: 'PATCH', body: payload })
      ui.notify('API endpoint updated.', 'success')
    } else {
      saved = await apiRequest('/api/v1/api-catalog', { method: 'POST', body: payload })
      ui.notify('API endpoint created.', 'success')
    }
    editModalOpen.value = false
    selectedId.value = saved.id
    selectedDetail.value = saved
    await loadCatalog()
  } catch (err) {
    ui.notify(err.message || 'Failed to save API endpoint.', 'error')
  } finally {
    saving.value = false
  }
}

function askDeleteEndpoint(ep) {
  pendingDelete.value = ep
}

async function confirmDeleteEndpoint() {
  if (!pendingDelete.value) return
  const target = pendingDelete.value
  pendingDelete.value = null
  try {
    await apiRequest(`/api/v1/api-catalog/${target.id}`, { method: 'DELETE' })
    ui.notify(`Deleted ${target.http_method} ${target.route}.`, 'success')
    if (selectedId.value === target.id) {
      selectedId.value = null
      selectedDetail.value = null
    }
    await loadCatalog()
  } catch (err) {
    ui.notify(err.message || 'Failed to delete endpoint.', 'error')
  }
}

function openScanModal() {
  scanForm.source_dir = defaultSourceDir.value || 'C:\\myFloAPI'
  scanForm.chips_dir = defaultChipsDir.value || ''
  scanForm.unipaas_dir = defaultUnipaasDir.value || ''
  scanForm.offline_app_dir = defaultOfflineAppDir.value || ''
  scanForm.overwrite_custom_edits = false
  scanModalOpen.value = true
}

async function runScan() {
  if (!scanForm.source_dir.trim()) {
    ui.notify('Enter a valid MyfloAPI directory path.', 'error')
    return
  }
  scanning.value = true
  try {
    const res = await apiRequest('/api/v1/api-catalog/scan', {
      method: 'POST',
      body: {
        source_dir: scanForm.source_dir.trim(),
        chips_dir: scanForm.chips_dir.trim(),
        unipaas_dir: scanForm.unipaas_dir.trim(),
        offline_app_dir: scanForm.offline_app_dir.trim(),
        overwrite_custom_edits: Boolean(scanForm.overwrite_custom_edits)
      },
      timeoutMs: 120000
    })
    scanModalOpen.value = false
    const verifiedU = res.usage_scan?.endpoints_with_verified_usages ?? 0
    ui.notify(
      `Scanned ${res.controllers_scanned} controllers (${res.endpoints_discovered} endpoints, ${verifiedU} with Where Used matches): ${res.created} added, ${res.updated} updated, ${res.preserved_custom_edits} custom edits preserved.`,
      'success'
    )
    await loadCatalog()
    if (selectedId.value) {
      await selectEndpoint(selectedId.value)
    }
  } catch (err) {
    ui.notify(err.message || 'C# API scan failed.', 'error')
  } finally {
    scanning.value = false
  }
}

async function runUsageScanOnly() {
  scanningUsages.value = true
  try {
    const res = await apiRequest('/api/v1/api-catalog/scan-usages', {
      method: 'POST',
      body: {
        chips_dir: scanForm.chips_dir.trim(),
        unipaas_dir: scanForm.unipaas_dir.trim(),
        offline_app_dir: scanForm.offline_app_dir.trim(),
        overwrite_custom_usages: Boolean(scanForm.overwrite_custom_edits)
      },
      timeoutMs: 120000
    })
    scanModalOpen.value = false
    ui.notify(
      `Refreshed Where Used across ${res.updated} endpoints (${res.endpoints_with_verified_usages || 0} verified: ${res.endpoints_in_unipaas || 0} uniPaaS, ${res.endpoints_in_chips || 0} HTML/JS, ${res.endpoints_in_mobile_app || 0} Mobile/Offline App).`,
      'success'
    )
    await loadCatalog()
    if (selectedId.value) {
      await selectEndpoint(selectedId.value)
    }
  } catch (err) {
    ui.notify(err.message || 'Where Used scan failed.', 'error')
  } finally {
    scanningUsages.value = false
  }
}

function openImportModal() {
  importFile.value = null
  importOverwrite.value = false
  importModalOpen.value = true
}

function onImportFileChange(e) {
  importFile.value = e.target?.files?.[0] || null
}

async function runImport() {
  if (!importFile.value) return
  importing.value = true
  try {
    const fd = new FormData()
    fd.append('file', importFile.value)
    const qs = importOverwrite.value ? '?overwrite_custom_edits=true' : ''
    const res = await apiRequest(`/api/v1/api-catalog/import${qs}`, {
      method: 'POST',
      body: fd,
      isFormData: true,
      timeoutMs: 60000
    })
    importModalOpen.value = false
    ui.notify(
      `Imported ${res.imported_total} endpoints (${res.created} added, ${res.updated} updated).`,
      'success'
    )
    await loadCatalog()
  } catch (err) {
    ui.notify(err.message || 'Snapshot import failed.', 'error')
  } finally {
    importing.value = false
  }
}

async function restoreDefaults() {
  reseeding.value = true
  try {
    const res = await apiRequest('/api/v1/api-catalog/reseed', { method: 'POST' })
    ui.notify(`Restored ${res.seeded || 0} missing built-in endpoint(s).`, 'success')
    await loadCatalog()
  } catch (err) {
    ui.notify(err.message || 'Failed to restore defaults.', 'error')
  } finally {
    reseeding.value = false
  }
}

onMounted(() => {
  try {
    if (typeof window !== 'undefined' && window.location?.search) {
      const qs = new URLSearchParams(window.location.search)
      const epRaw = Number(qs.get('endpoint') || 0)
      if (Number.isInteger(epRaw) && epRaw > 0) {
        initialEndpointParam = epRaw
      }
      const qRaw = (qs.get('q') || '').trim()
      if (qRaw) {
        filters.q = qRaw
      }
    }
  } catch {
    // Gene - Dec 30, 2026: Ignore URL parse errors in test environments
  }
  loadCatalog()
})

onBeforeUnmount(() => {
  if (copyTimer) clearTimeout(copyTimer)
  if (searchTimer) clearTimeout(searchTimer)
})
</script>
