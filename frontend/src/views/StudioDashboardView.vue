<!-- Gene - Dec 12, 2026: Staff Authoring Studio overview dashboard with KPIs, feedback, and unanswered queries -->
<!-- Gene - Dec, 16, 2026: Added interactive Chart.js analytics charts, dark mode support, and time window controls -->
<template>
  <!-- <div class="space-y-6"> -->
  <!-- Gene - Dec, 25, 2026: prevent mobile horizontal overflow across dashboard grids -->
  <div class="min-w-0 space-y-6 overflow-x-hidden">
    <!-- Header -->
    <!--
    <div class="flex flex-wrap items-center justify-between gap-4">
      <div>
        <h1 class="text-2xl font-extrabold text-[#10221B] dark:text-[#EDF5F0]">Authoring Studio Overview</h1>
        <p class="text-xs text-[#4B6359] dark:text-[#98B3A7]">
          Knowledge base health, search activity trends, archive triage status, and reader feedback.
        </p>
      </div>
      <div class="flex flex-wrap items-center gap-2">
        <button
          type="button"
          @click="studio.loadAnalytics(true, studio.analyticsDays)"
          :disabled="studio.loading"
          title="Refresh dashboard metrics"
          class="myflo-btn-secondary !px-3"
        >
          <RefreshCw class="h-4 w-4" :class="{ 'animate-spin text-[#0A8F5C]': studio.loading }" />
          <span class="hidden sm:inline">Refresh</span>
        </button>
        <RouterLink v-if="auth.hasMenu('import')" to="/studio/import" class="myflo-btn-secondary">Bulk Upload Docs</RouterLink>
        <RouterLink v-if="auth.hasPermission('articles.create_edit')" to="/studio/editor" class="myflo-btn-primary">Create Guide</RouterLink>
      </div>
    </div>
    -->
    <!-- Gene - Dec, 22, 2026: move 7D/14D/30D window picker into header so it drives both trend charts -->
    <div class="flex flex-wrap items-center justify-between gap-4">
      <div>
        <h1 class="text-2xl font-extrabold text-[#10221B] dark:text-[#EDF5F0]">Authoring Studio Overview</h1>
        <p class="text-xs text-[#4B6359] dark:text-[#98B3A7]">
          Knowledge base health, search traffic, authoring pace, category coverage, and reader sentiment.
        </p>
      </div>
      <div class="flex flex-wrap items-center gap-2">
        <div
          class="inline-flex rounded-xl border border-[#E2EDE7] bg-white p-0.5 shadow-sm dark:border-[#1E332B] dark:bg-[#121F1A]"
          role="group"
          aria-label="Trend time window"
        >
          <button
            v-for="d in [7, 14, 30]"
            :key="d"
            type="button"
            @click="changeWindow(d)"
            :class="
              studio.analyticsDays === d
                ? 'bg-gradient-to-r from-[#0A8F5C] to-teal-500 text-white shadow-sm'
                : 'text-[#4B6359] hover:text-[#10221B] dark:text-[#98B3A7] dark:hover:text-[#EDF5F0]'
            "
            class="rounded-lg px-2.5 py-1.5 text-xs font-semibold transition"
          >
            {{ d }}D
          </button>
        </div>
        <button
          type="button"
          @click="studio.loadAnalytics(true, studio.analyticsDays)"
          :disabled="studio.loading"
          title="Refresh dashboard metrics"
          class="myflo-btn-secondary !px-3"
        >
          <RefreshCw class="h-4 w-4" :class="{ 'animate-spin text-[#0A8F5C]': studio.loading }" />
          <span class="hidden sm:inline">Refresh</span>
        </button>
        <RouterLink v-if="auth.hasMenu('import')" to="/studio/import" class="myflo-btn-secondary">Bulk Upload Docs</RouterLink>
        <RouterLink v-if="auth.hasPermission('articles.create_edit')" to="/studio/editor" class="myflo-btn-primary">Create Guide</RouterLink>
      </div>
    </div>

    <!-- Previous plain KPI & two-list layout kept below for reference:
    <div class="grid gap-4 sm:grid-cols-2 xl:grid-cols-4"> ... Published / Triage / Media / Reader Rating ... </div>
    <div class="grid gap-6 lg:grid-cols-2"> ... Recent Feedback / Top Unanswered Search Queries ... </div>
    -->

    <!-- Row 1: KPI Cards -->
    <!--
    <div class="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
      <RouterLink
        to="/studio/articles"
        class="group rounded-2xl border border-[#E2EDE7] bg-white p-5 transition hover:border-[#0A8F5C]/60 hover:shadow-sm dark:border-[#1E332B] dark:bg-[#121F1A]"
      >
        <div class="flex items-center justify-between">
          <span class="text-xs font-semibold text-[#4B6359] dark:text-[#98B3A7]">Published Articles</span>
          <span class="flex h-8 w-8 items-center justify-center rounded-xl bg-[#ECF7F1] text-[#0A8F5C] dark:bg-[#173026] dark:text-[#52B667]">
            <BookOpen class="h-4 w-4" />
          </span>
        </div>
        <div class="mt-2 text-3xl font-extrabold tabular-nums text-[#0A8F5C] dark:text-[#52B667]">
          {{ data.status_counts?.published || 0 }}
        </div>
        <div class="mt-1.5 text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
          Public: {{ data.audience_counts?.public || 0 }} &bull; Int: {{ data.audience_counts?.internal || 0 }} &bull; Dev: {{ data.audience_counts?.developer || 0 }}
        </div>
      </RouterLink>

      <RouterLink
        to="/studio/triage"
        class="group rounded-2xl border border-[#E2EDE7] bg-white p-5 transition hover:border-amber-500/70 hover:shadow-sm dark:border-[#1E332B] dark:bg-[#121F1A]"
      >
        <div class="flex items-center justify-between">
          <span class="text-xs font-semibold text-[#4B6359] dark:text-[#98B3A7]">Pending Import Triage</span>
          <span class="flex h-8 w-8 items-center justify-center rounded-xl bg-amber-50 text-amber-600 dark:bg-amber-950/50 dark:text-amber-400">
            <Inbox class="h-4 w-4" />
          </span>
        </div>
        <div class="mt-2 text-3xl font-extrabold tabular-nums text-amber-600 dark:text-amber-400">
          {{ data.status_counts?.triage || 0 }}
        </div>
        <div class="mt-1.5 text-[11px] font-semibold text-[#0A8F5C] dark:text-[#52B667]">
          Review duplicates &amp; publish &rarr;
        </div>
      </RouterLink>

      <RouterLink
        to="/studio/media"
        class="group rounded-2xl border border-[#E2EDE7] bg-white p-5 transition hover:border-[#0EA5E9]/60 hover:shadow-sm dark:border-[#1E332B] dark:bg-[#121F1A]"
      >
        <div class="flex items-center justify-between">
          <span class="text-xs font-semibold text-[#4B6359] dark:text-[#98B3A7]">Deduplicated Screenshots</span>
          <span class="flex h-8 w-8 items-center justify-center rounded-xl bg-sky-50 text-sky-600 dark:bg-sky-950/50 dark:text-sky-400">
            <ImageIcon class="h-4 w-4" />
          </span>
        </div>
        <div class="mt-2 text-3xl font-extrabold tabular-nums text-[#10221B] dark:text-[#EDF5F0]">
          {{ data.media?.unique_assets || 0 }}
        </div>
        <div class="mt-1.5 text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
          {{ ((data.media?.total_bytes || 0) / 1048576).toFixed(2) }} MB total ({{ data.media?.imported_image_refs || 0 }} doc refs)
        </div>
      </RouterLink>

      <div class="rounded-2xl border border-[#E2EDE7] bg-white p-5 dark:border-[#1E332B] dark:bg-[#121F1A]">
        <div class="flex items-center justify-between">
          <span class="text-xs font-semibold text-[#4B6359] dark:text-[#98B3A7]">Reader Rating &amp; Views</span>
          <span class="flex h-8 w-8 items-center justify-center rounded-xl bg-[#ECF7F1] text-[#0A8F5C] dark:bg-[#173026] dark:text-[#52B667]">
            <Star class="h-4 w-4" />
          </span>
        </div>
        <div class="mt-2 flex items-baseline gap-2">
          <span class="text-3xl font-extrabold tabular-nums text-[#0A8F5C] dark:text-[#52B667]">
            {{ data.feedback?.avg_rating ? `${data.feedback.avg_rating} / 5` : '—' }}
          </span>
          <span
            v-if="data.feedback?.total"
            class="rounded-full bg-[#ECF7F1] px-2 py-0.5 text-[10px] font-bold text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]"
          >
            {{ data.feedback.helpful_rate ?? 0 }}% helpful
          </span>
        </div>
        <div class="mt-1.5 flex items-center gap-3 text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
          <span>{{ data.feedback?.total || 0 }} ratings</span>
          <span>&bull;</span>
          <span class="inline-flex items-center gap-1">
            <Eye class="h-3 w-3" />
            {{ (data.total_views || 0).toLocaleString() }} views
          </span>
        </div>
      </div>
    </div>
    -->
    <!-- Gene - Dec, 22, 2026: add distinct gradient top accent strips and icon colors to KPI cards -->
    <div class="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
      <RouterLink
        to="/studio/articles"
        class="group overflow-hidden rounded-2xl border border-[#E2EDE7] bg-white shadow-sm transition hover:-translate-y-0.5 hover:border-emerald-400/70 hover:shadow-md dark:border-[#1E332B] dark:bg-[#121F1A]"
      >
        <div class="h-1 w-full bg-gradient-to-r from-emerald-500 to-teal-400"></div>
        <div class="p-5">
          <div class="flex items-center justify-between">
            <span class="text-xs font-semibold text-[#4B6359] dark:text-[#98B3A7]">Published Articles</span>
            <span class="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-50 text-emerald-600 ring-1 ring-emerald-500/15 dark:bg-emerald-950/60 dark:text-emerald-400">
              <BookOpen class="h-4 w-4" />
            </span>
          </div>
          <div class="mt-2.5 text-3xl font-extrabold tabular-nums text-emerald-600 dark:text-emerald-400">
            {{ data.status_counts?.published || 0 }}
          </div>
          <!--
          <div class="mt-2 flex flex-wrap items-center gap-1.5 text-[11px] font-medium">
            <span class="text-teal-700 dark:text-teal-300">Public {{ data.audience_counts?.public || 0 }}</span>
            <span class="text-[#C3D7CC] dark:text-[#284539]">&bull;</span>
            <span class="text-orange-600 dark:text-orange-300">Int {{ data.audience_counts?.internal || 0 }}</span>
            <span class="text-[#C3D7CC] dark:text-[#284539]">&bull;</span>
            <span class="text-indigo-600 dark:text-indigo-300">Dev {{ data.audience_counts?.developer || 0 }}</span>
          </div>
          -->
          <!-- Gene - Dec, 25, 2026: show published-only audience counts so the sub-label matches Published Articles -->
          <div class="mt-2 flex flex-wrap items-center gap-1.5 text-[11px] font-medium">
            <span class="text-teal-700 dark:text-teal-300">Public {{ (data.published_audience_counts || data.audience_counts)?.public || 0 }}</span>
            <span class="text-[#C3D7CC] dark:text-[#284539]">&bull;</span>
            <span class="text-orange-600 dark:text-orange-300">Int {{ (data.published_audience_counts || data.audience_counts)?.internal || 0 }}</span>
            <template v-if="auth.hasAudience('developer')">
              <span class="text-[#C3D7CC] dark:text-[#284539]">&bull;</span>
              <span class="text-indigo-600 dark:text-indigo-300">Dev {{ (data.published_audience_counts || data.audience_counts)?.developer || 0 }}</span>
            </template>
          </div>
        </div>
      </RouterLink>

      <RouterLink
        to="/studio/triage"
        class="group overflow-hidden rounded-2xl border border-[#E2EDE7] bg-white shadow-sm transition hover:-translate-y-0.5 hover:border-amber-400/70 hover:shadow-md dark:border-[#1E332B] dark:bg-[#121F1A]"
      >
        <div class="h-1 w-full bg-gradient-to-r from-amber-400 to-orange-500"></div>
        <div class="p-5">
          <div class="flex items-center justify-between">
            <span class="text-xs font-semibold text-[#4B6359] dark:text-[#98B3A7]">Pending Import Triage</span>
            <span class="flex h-9 w-9 items-center justify-center rounded-xl bg-amber-50 text-amber-600 ring-1 ring-amber-500/15 dark:bg-amber-950/60 dark:text-amber-400">
              <Inbox class="h-4 w-4" />
            </span>
          </div>
          <div class="mt-2.5 text-3xl font-extrabold tabular-nums text-amber-600 dark:text-amber-400">
            {{ data.status_counts?.triage || 0 }}
          </div>
          <div class="mt-2 text-[11px] font-semibold text-orange-600 group-hover:underline dark:text-orange-400">
            Review duplicates &amp; publish &rarr;
          </div>
        </div>
      </RouterLink>

      <RouterLink
        to="/studio/media"
        class="group overflow-hidden rounded-2xl border border-[#E2EDE7] bg-white shadow-sm transition hover:-translate-y-0.5 hover:border-sky-400/70 hover:shadow-md dark:border-[#1E332B] dark:bg-[#121F1A]"
      >
        <div class="h-1 w-full bg-gradient-to-r from-sky-400 to-cyan-500"></div>
        <div class="p-5">
          <div class="flex items-center justify-between">
            <span class="text-xs font-semibold text-[#4B6359] dark:text-[#98B3A7]">Deduplicated Screenshots</span>
            <span class="flex h-9 w-9 items-center justify-center rounded-xl bg-sky-50 text-sky-600 ring-1 ring-sky-500/15 dark:bg-sky-950/60 dark:text-sky-400">
              <ImageIcon class="h-4 w-4" />
            </span>
          </div>
          <div class="mt-2.5 text-3xl font-extrabold tabular-nums text-sky-600 dark:text-sky-400">
            {{ data.media?.unique_assets || 0 }}
          </div>
          <div class="mt-2 text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
            {{ ((data.media?.total_bytes || 0) / 1048576).toFixed(2) }} MB total ({{ data.media?.imported_image_refs || 0 }} doc refs)
          </div>
        </div>
      </RouterLink>

      <div class="overflow-hidden rounded-2xl border border-[#E2EDE7] bg-white shadow-sm dark:border-[#1E332B] dark:bg-[#121F1A]">
        <div class="h-1 w-full bg-gradient-to-r from-violet-500 to-fuchsia-500"></div>
        <div class="p-5">
          <div class="flex items-center justify-between">
            <span class="text-xs font-semibold text-[#4B6359] dark:text-[#98B3A7]">Reader Rating &amp; Views</span>
            <span class="flex h-9 w-9 items-center justify-center rounded-xl bg-violet-50 text-violet-600 ring-1 ring-violet-500/15 dark:bg-violet-950/60 dark:text-violet-400">
              <Star class="h-4 w-4" />
            </span>
          </div>
          <div class="mt-2.5 flex items-baseline gap-2">
            <span class="text-3xl font-extrabold tabular-nums text-violet-600 dark:text-violet-400">
              {{ data.feedback?.avg_rating ? `${data.feedback.avg_rating} / 5` : '—' }}
            </span>
            <span
              v-if="data.feedback?.total"
              class="rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-bold text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300"
            >
              {{ data.feedback.helpful_rate ?? 0 }}% helpful
            </span>
          </div>
          <div class="mt-2 flex items-center gap-2.5 text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
            <span>{{ data.feedback?.total || 0 }} ratings</span>
            <span>&bull;</span>
            <span class="inline-flex items-center gap-1">
              <Eye class="h-3 w-3 text-fuchsia-500" />
              {{ (data.total_views || 0).toLocaleString() }} views
            </span>
          </div>
        </div>
      </div>
    </div>

    <!-- Row 2: Activity Trend (8 cols) + Knowledge Base Mix Donut (4 cols) -->
    <!--
    <div class="grid gap-6 xl:grid-cols-12">
      <div class="xl:col-span-8 rounded-2xl border border-[#E2EDE7] bg-white p-5 dark:border-[#1E332B] dark:bg-[#121F1A]">
        <div class="flex flex-wrap items-start justify-between gap-3 mb-4">
          <div>
            <div class="flex items-center gap-2">
              <TrendingUp class="h-4 w-4 text-[#0A8F5C] dark:text-[#52B667]" />
              <h2 class="text-base font-bold text-[#10221B] dark:text-[#EDF5F0]">Search &amp; Authoring Activity</h2>
            </div>
            <p class="mt-0.5 text-xs text-[#4B6359] dark:text-[#98B3A7]">
              Daily search volume, unanswered search gaps, and documentation edits.
            </p>
          </div>
          <div class="flex flex-wrap items-center gap-2">
            <div class="hidden sm:flex items-center gap-1.5 text-[11px]">
              <span class="rounded-lg bg-[#F6FAF8] px-2.5 py-1 font-semibold text-[#10221B] dark:bg-[#0F1B17] dark:text-[#EDF5F0]">
                {{ trend.total_searches || 0 }} searches
              </span>
              <span class="rounded-lg bg-[#ECF7F1] px-2.5 py-1 font-semibold text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]">
                {{ trend.search_hit_rate ?? 100 }}% hit rate
              </span>
              <span class="rounded-lg bg-sky-50 px-2.5 py-1 font-semibold text-sky-700 dark:bg-sky-950/50 dark:text-sky-300">
                {{ trend.total_revisions || 0 }} edits
              </span>
            </div>
            <div class="inline-flex rounded-xl border border-[#E2EDE7] bg-[#F6FAF8] p-0.5 dark:border-[#1E332B] dark:bg-[#0B1411]">
              <button
                v-for="d in [7, 14, 30]"
                :key="d"
                type="button"
                @click="changeWindow(d)"
                :class="
                  studio.analyticsDays === d
                    ? 'bg-[#0A8F5C] text-white shadow-sm'
                    : 'text-[#4B6359] hover:text-[#10221B] dark:text-[#98B3A7] dark:hover:text-[#EDF5F0]'
                "
                class="rounded-lg px-2.5 py-1 text-xs font-semibold transition"
              >
                {{ d }}D
              </button>
            </div>
          </div>
        </div>

        <StudioChart
          type="line"
          :data="activityChartData"
          :options="activityChartOptions"
          height-class="h-72"
          aria-label="Search and authoring activity over time"
        />
      </div>

      <div class="xl:col-span-4 rounded-2xl border border-[#E2EDE7] bg-white p-5 flex flex-col dark:border-[#1E332B] dark:bg-[#121F1A]">
        <div class="flex flex-wrap items-center justify-between gap-2 mb-3">
          <div class="flex items-center gap-2">
            <PieChart class="h-4 w-4 text-[#0A8F5C] dark:text-[#52B667]" />
            <h2 class="text-base font-bold text-[#10221B] dark:text-[#EDF5F0]">Knowledge Base Mix</h2>
          </div>
          <div class="inline-flex rounded-xl border border-[#E2EDE7] bg-[#F6FAF8] p-0.5 dark:border-[#1E332B] dark:bg-[#0B1411]">
            <button
              v-for="tab in mixTabs"
              :key="tab.key"
              type="button"
              @click="mixTab = tab.key"
              :class="
                mixTab === tab.key
                  ? 'bg-[#0A8F5C] text-white shadow-sm'
                  : 'text-[#4B6359] hover:text-[#10221B] dark:text-[#98B3A7] dark:hover:text-[#EDF5F0]'
              "
              class="rounded-lg px-2 py-1 text-[11px] font-semibold transition"
            >
              {{ tab.label }}
            </button>
          </div>
        </div>

        <div v-if="mixTotal === 0" class="flex-1 flex items-center justify-center py-10 text-xs text-[#4B6359] dark:text-[#98B3A7]">
          No articles available for this breakdown yet.
        </div>
        <template v-else>
          <div class="my-1">
            <StudioChart
              type="doughnut"
              :data="mixChartData"
              :options="mixChartOptions"
              height-class="h-48"
              aria-label="Knowledge base article distribution"
            >
              <div class="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
                <span class="text-2xl font-extrabold tabular-nums text-[#10221B] dark:text-[#EDF5F0]">{{ mixTotal }}</span>
                <span class="text-[11px] font-medium text-[#4B6359] dark:text-[#98B3A7]">{{ mixCenterLabel }}</span>
              </div>
            </StudioChart>
          </div>

          <div class="mt-4 grid grid-cols-2 gap-x-3 gap-y-2 border-t border-[#E2EDE7] pt-3 dark:border-[#1E332B]">
            <div
              v-for="item in mixItems"
              :key="item.label"
              class="flex items-center justify-between text-xs"
            >
              <span class="flex items-center gap-1.5 truncate text-[#4B6359] dark:text-[#98B3A7]">
                <span class="h-2.5 w-2.5 shrink-0 rounded-full" :style="{ backgroundColor: item.color }"></span>
                <span class="truncate">{{ item.label }}</span>
              </span>
              <span class="ml-1 font-bold tabular-nums text-[#10221B] dark:text-[#EDF5F0]">
                {{ item.value }}
                <span class="font-normal text-[10px] text-[#4B6359] dark:text-[#98B3A7]">({{ item.pct }}%)</span>
              </span>
            </div>
          </div>
        </template>
      </div>
    </div>
    -->
    <!-- Gene - Dec, 22, 2026: split search trends and authoring edits into separate charts -->
    <div class="grid gap-6 xl:grid-cols-12">
      <!-- Gene - Dec, 25, 2026: add min-w-0 to grid cards so charts shrink properly on 375px screens -->
      <div class="min-w-0 xl:col-span-8 rounded-2xl border border-[#E2EDE7] bg-white p-5 shadow-sm dark:border-[#1E332B] dark:bg-[#121F1A]">
        <div class="mb-4 flex flex-wrap items-start justify-between gap-3">
          <div class="flex items-start gap-2.5">
            <span class="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-cyan-50 text-cyan-600 dark:bg-cyan-950/60 dark:text-cyan-400">
              <TrendingUp class="h-4 w-4" />
            </span>
            <div>
              <h2 class="text-base font-bold text-[#10221B] dark:text-[#EDF5F0]">Search Traffic &amp; Answer Gaps</h2>
              <p class="mt-0.5 text-xs text-[#4B6359] dark:text-[#98B3A7]">
                Daily reader searches compared with zero-result searches.
              </p>
            </div>
          </div>
          <div class="flex flex-wrap items-center gap-1.5 text-[11px]">
            <span class="rounded-lg bg-cyan-50 px-2.5 py-1 font-semibold text-cyan-700 dark:bg-cyan-950/50 dark:text-cyan-300">
              {{ trend.total_searches || 0 }} searches
            </span>
            <span class="rounded-lg bg-emerald-50 px-2.5 py-1 font-semibold text-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-300">
              {{ trend.search_hit_rate ?? 100 }}% hit rate
            </span>
            <span class="rounded-lg bg-rose-50 px-2.5 py-1 font-semibold text-rose-700 dark:bg-rose-950/50 dark:text-rose-300">
              {{ trend.total_zero_searches || 0 }} gaps
            </span>
            <span class="rounded-lg bg-[#F6FAF8] px-2 py-1 font-medium text-[#4B6359] dark:bg-[#0B1411] dark:text-[#98B3A7]">
              Last {{ studio.analyticsDays }}d
            </span>
          </div>
        </div>

        <StudioChart
          type="line"
          :data="searchTrendChartData"
          :options="searchTrendChartOptions"
          height-class="h-72"
          aria-label="Search traffic and unanswered search gaps over time"
        />
      </div>

      <div class="min-w-0 xl:col-span-4 rounded-2xl border border-[#E2EDE7] bg-white p-5 shadow-sm dark:border-[#1E332B] dark:bg-[#121F1A]">
        <div class="mb-4 flex flex-wrap items-start justify-between gap-2">
          <div class="flex items-start gap-2.5">
            <span class="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600 dark:bg-indigo-950/60 dark:text-indigo-400">
              <PenLine class="h-4 w-4" />
            </span>
            <div>
              <h2 class="text-base font-bold text-[#10221B] dark:text-[#EDF5F0]">Authoring Velocity</h2>
              <p class="mt-0.5 text-xs text-[#4B6359] dark:text-[#98B3A7]">
                Daily edits (last {{ studio.analyticsDays }}d)
              </p>
            </div>
          </div>
          <span class="rounded-lg bg-indigo-50 px-2.5 py-1 text-[11px] font-semibold text-indigo-700 dark:bg-indigo-950/50 dark:text-indigo-300">
            {{ trend.total_revisions || 0 }} edits
          </span>
        </div>

        <StudioChart
          type="bar"
          :data="editsChartData"
          :options="editsChartOptions"
          height-class="h-72"
          aria-label="Daily article edits over time"
        />
      </div>
    </div>

    <!-- Gene - Dec, 22, 2026: give Status, Audience, and Doc Type separate charts instead of a tab toggle -->
    <div class="grid gap-6 md:grid-cols-3">
      <div class="min-w-0 flex flex-col rounded-2xl border border-[#E2EDE7] bg-white p-5 shadow-sm dark:border-[#1E332B] dark:bg-[#121F1A]">
        <div class="mb-3 flex items-center gap-2.5">
          <span class="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-emerald-50 text-emerald-600 dark:bg-emerald-950/60 dark:text-emerald-400">
            <Layers class="h-4 w-4" />
          </span>
          <div>
            <h2 class="text-sm font-bold text-[#10221B] dark:text-[#EDF5F0]">Article Status</h2>
            <p class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">Lifecycle breakdown</p>
          </div>
        </div>

        <div v-if="statusTotal === 0" class="flex flex-1 items-center justify-center py-10 text-xs text-[#4B6359] dark:text-[#98B3A7]">
          No articles available yet.
        </div>
        <template v-else>
          <div class="my-1">
            <StudioChart
              type="doughnut"
              :data="statusChartData"
              :options="statusChartOptions"
              height-class="h-48"
              aria-label="Article status breakdown"
            >
              <div class="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
                <span class="text-2xl font-extrabold tabular-nums text-[#10221B] dark:text-[#EDF5F0]">{{ statusTotal }}</span>
                <span class="text-[11px] font-medium text-[#4B6359] dark:text-[#98B3A7]">Total Docs</span>
              </div>
            </StudioChart>
          </div>

          <div class="mt-auto grid grid-cols-2 gap-x-3 gap-y-2 border-t border-[#E2EDE7] pt-3 dark:border-[#1E332B]">
            <div v-for="item in statusItems" :key="item.label" class="flex items-center justify-between text-xs">
              <span class="flex items-center gap-1.5 truncate text-[#4B6359] dark:text-[#98B3A7]">
                <span class="h-2.5 w-2.5 shrink-0 rounded-full" :style="{ backgroundColor: item.color }"></span>
                <span class="truncate">{{ item.label }}</span>
              </span>
              <span class="ml-1 font-bold tabular-nums text-[#10221B] dark:text-[#EDF5F0]">
                {{ item.value }}
                <span class="text-[10px] font-normal text-[#4B6359] dark:text-[#98B3A7]">({{ item.pct }}%)</span>
              </span>
            </div>
          </div>
        </template>
      </div>

      <div class="min-w-0 flex flex-col rounded-2xl border border-[#E2EDE7] bg-white p-5 shadow-sm dark:border-[#1E332B] dark:bg-[#121F1A]">
        <div class="mb-3 flex items-center gap-2.5">
          <span class="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-orange-50 text-orange-600 dark:bg-orange-950/60 dark:text-orange-400">
            <Users class="h-4 w-4" />
          </span>
          <div>
            <h2 class="text-sm font-bold text-[#10221B] dark:text-[#EDF5F0]">Audience Split</h2>
            <p class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">Active guides by reader group</p>
          </div>
        </div>

        <div v-if="audienceTotal === 0" class="flex flex-1 items-center justify-center py-10 text-xs text-[#4B6359] dark:text-[#98B3A7]">
          No active audience data yet.
        </div>
        <template v-else>
          <div class="my-1">
            <StudioChart
              type="polarArea"
              :data="audienceChartData"
              :options="audienceChartOptions"
              height-class="h-48"
              aria-label="Audience distribution polar area chart"
            />
          </div>

          <div class="mt-auto space-y-2 border-t border-[#E2EDE7] pt-3 dark:border-[#1E332B]">
            <div v-for="item in audienceItems" :key="item.label" class="flex items-center justify-between text-xs">
              <span class="flex items-center gap-1.5 truncate text-[#4B6359] dark:text-[#98B3A7]">
                <span class="h-2.5 w-2.5 shrink-0 rounded-full" :style="{ backgroundColor: item.dotColor }"></span>
                <span class="truncate">{{ item.label }}</span>
              </span>
              <span class="ml-1 font-bold tabular-nums text-[#10221B] dark:text-[#EDF5F0]">
                {{ item.value }}
                <span class="text-[10px] font-normal text-[#4B6359] dark:text-[#98B3A7]">({{ item.pct }}%)</span>
              </span>
            </div>
          </div>
        </template>
      </div>

      <div class="min-w-0 flex flex-col rounded-2xl border border-[#E2EDE7] bg-white p-5 shadow-sm dark:border-[#1E332B] dark:bg-[#121F1A]">
        <div class="mb-3 flex items-center gap-2.5">
          <span class="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-fuchsia-50 text-fuchsia-600 dark:bg-fuchsia-950/60 dark:text-fuchsia-400">
            <FileText class="h-4 w-4" />
          </span>
          <div>
            <h2 class="text-sm font-bold text-[#10221B] dark:text-[#EDF5F0]">Document Types</h2>
            <p class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">Active guides by format</p>
          </div>
        </div>

        <div v-if="docTypeTotal === 0" class="flex flex-1 items-center justify-center py-10 text-xs text-[#4B6359] dark:text-[#98B3A7]">
          No document types recorded yet.
        </div>
        <template v-else>
          <div class="my-1">
            <StudioChart
              type="pie"
              :data="docTypeChartData"
              :options="docTypeChartOptions"
              height-class="h-48"
              aria-label="Document type mix pie chart"
            />
          </div>

          <div class="mt-auto grid grid-cols-2 gap-x-3 gap-y-2 border-t border-[#E2EDE7] pt-3 dark:border-[#1E332B]">
            <div v-for="item in docTypeItems" :key="item.label" class="flex items-center justify-between text-xs">
              <span class="flex items-center gap-1.5 truncate text-[#4B6359] dark:text-[#98B3A7]">
                <span class="h-2.5 w-2.5 shrink-0 rounded-full" :style="{ backgroundColor: item.color }"></span>
                <span class="truncate">{{ item.label }}</span>
              </span>
              <span class="ml-1 font-bold tabular-nums text-[#10221B] dark:text-[#EDF5F0]">
                {{ item.value }}
                <span class="text-[10px] font-normal text-[#4B6359] dark:text-[#98B3A7]">({{ item.pct }}%)</span>
              </span>
            </div>
          </div>
        </template>
      </div>
    </div>

    <!-- Row 3: Category Coverage + Top Articles / Rating Breakdown -->
    <!--
    <div class="grid gap-6 lg:grid-cols-2">
      <div class="rounded-2xl border border-[#E2EDE7] bg-white p-5 dark:border-[#1E332B] dark:bg-[#121F1A]">
        <div class="flex flex-wrap items-center justify-between gap-2 mb-4">
          <div>
            <div class="flex items-center gap-2">
              <BarChart3 class="h-4 w-4 text-[#0A8F5C] dark:text-[#52B667]" />
              <h2 class="text-base font-bold text-[#10221B] dark:text-[#EDF5F0]">Coverage by Category</h2>
            </div>
            <p class="mt-0.5 text-xs text-[#4B6359] dark:text-[#98B3A7]">Click any bar to browse guides in that category.</p>
          </div>
          <div class="inline-flex rounded-xl border border-[#E2EDE7] bg-[#F6FAF8] p-0.5 dark:border-[#1E332B] dark:bg-[#0B1411]">
            <button
              type="button"
              @click="categoryMetric = 'articles'"
              :class="
                categoryMetric === 'articles'
                  ? 'bg-[#0A8F5C] text-white shadow-sm'
                  : 'text-[#4B6359] hover:text-[#10221B] dark:text-[#98B3A7]'
              "
              class="rounded-lg px-2.5 py-1 text-[11px] font-semibold transition"
            >
              Articles
            </button>
            <button
              type="button"
              @click="categoryMetric = 'views'"
              :class="
                categoryMetric === 'views'
                  ? 'bg-[#0A8F5C] text-white shadow-sm'
                  : 'text-[#4B6359] hover:text-[#10221B] dark:text-[#98B3A7]'
              "
              class="rounded-lg px-2.5 py-1 text-[11px] font-semibold transition"
            >
              Views
            </button>
          </div>
        </div>

        <div v-if="!topCategories.length" class="py-12 text-center text-xs text-[#4B6359] dark:text-[#98B3A7]">
          No categories found yet.
        </div>
        <StudioChart
          v-else
          type="bar"
          :data="categoryChartData"
          :options="categoryChartOptions"
          height-class="h-64"
          aria-label="Coverage by category"
          @element-click="onCategoryBarClick"
        />
      </div>

      <div class="rounded-2xl border border-[#E2EDE7] bg-white p-5 dark:border-[#1E332B] dark:bg-[#121F1A]">
        <div class="flex flex-wrap items-center justify-between gap-2 mb-4">
          <div>
            <div class="flex items-center gap-2">
              <Eye v-if="rightChartTab === 'top'" class="h-4 w-4 text-[#0A8F5C] dark:text-[#52B667]" />
              <Star v-else class="h-4 w-4 text-amber-500" />
              <h2 class="text-base font-bold text-[#10221B] dark:text-[#EDF5F0]">
                {{ rightChartTab === 'top' ? 'Most Viewed Guides' : 'Reader Rating Distribution' }}
              </h2>
            </div>
            <p class="mt-0.5 text-xs text-[#4B6359] dark:text-[#98B3A7]">
              {{
                rightChartTab === 'top'
                  ? 'Click any bar to open the guide.'
                  : `${data.feedback?.total || 0} ratings · ${data.feedback?.helpful_rate ?? 0}% marked helpful`
              }}
            </p>
          </div>
          <div class="inline-flex rounded-xl border border-[#E2EDE7] bg-[#F6FAF8] p-0.5 dark:border-[#1E332B] dark:bg-[#0B1411]">
            <button
              type="button"
              @click="rightChartTab = 'top'"
              :class="
                rightChartTab === 'top'
                  ? 'bg-[#0A8F5C] text-white shadow-sm'
                  : 'text-[#4B6359] hover:text-[#10221B] dark:text-[#98B3A7]'
              "
              class="rounded-lg px-2.5 py-1 text-[11px] font-semibold transition"
            >
              Top Viewed
            </button>
            <button
              type="button"
              @click="rightChartTab = 'ratings'"
              :class="
                rightChartTab === 'ratings'
                  ? 'bg-[#0A8F5C] text-white shadow-sm'
                  : 'text-[#4B6359] hover:text-[#10221B] dark:text-[#98B3A7]'
              "
              class="rounded-lg px-2.5 py-1 text-[11px] font-semibold transition"
            >
              Ratings
            </button>
          </div>
        </div>

        <template v-if="rightChartTab === 'top'">
          <div v-if="!topArticles.length" class="py-12 text-center text-xs text-[#4B6359] dark:text-[#98B3A7]">
            No guide views recorded yet.
          </div>
          <StudioChart
            v-else
            type="bar"
            :data="topArticlesChartData"
            :options="topArticlesChartOptions"
            height-class="h-64"
            aria-label="Most viewed guides"
            @element-click="onTopArticleBarClick"
          />
        </template>
        <template v-else>
          <div v-if="!data.feedback?.total" class="py-12 text-center text-xs text-[#4B6359] dark:text-[#98B3A7]">
            No reader ratings submitted yet.
          </div>
          <StudioChart
            v-else
            type="bar"
            :data="ratingsChartData"
            :options="ratingsChartOptions"
            height-class="h-64"
            aria-label="Reader rating distribution"
          />
        </template>
      </div>
    </div>
    -->
    <!-- Gene - Dec, 22, 2026: split category articles and category views into two dedicated charts -->
    <div class="grid gap-6 lg:grid-cols-2">
      <div class="min-w-0 rounded-2xl border border-[#E2EDE7] bg-white p-5 shadow-sm dark:border-[#1E332B] dark:bg-[#121F1A]">
        <div class="mb-4 flex items-start gap-2.5">
          <span class="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-teal-50 text-teal-600 dark:bg-teal-950/60 dark:text-teal-400">
            <FolderKanban class="h-4 w-4" />
          </span>
          <div>
            <h2 class="text-base font-bold text-[#10221B] dark:text-[#EDF5F0]">Articles by Category</h2>
            <p class="mt-0.5 text-xs text-[#4B6359] dark:text-[#98B3A7]">
              Published vs unpublished articles. Click any bar to browse.
            </p>
          </div>
        </div>

        <div v-if="!topCategoriesByArticles.length" class="py-14 text-center text-xs text-[#4B6359] dark:text-[#98B3A7]">
          No categories found yet.
        </div>
        <StudioChart
          v-else
          type="bar"
          :data="categoryArticlesChartData"
          :options="categoryArticlesChartOptions"
          height-class="h-72"
          aria-label="Stacked article counts by category"
          @element-click="onCategoryArticleBarClick"
        />
      </div>

      <div class="min-w-0 rounded-2xl border border-[#E2EDE7] bg-white p-5 shadow-sm dark:border-[#1E332B] dark:bg-[#121F1A]">
        <div class="mb-4 flex items-start gap-2.5">
          <span class="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-violet-50 text-violet-600 dark:bg-violet-950/60 dark:text-violet-400">
            <Flame class="h-4 w-4" />
          </span>
          <div>
            <h2 class="text-base font-bold text-[#10221B] dark:text-[#EDF5F0]">Category Reader Views</h2>
            <p class="mt-0.5 text-xs text-[#4B6359] dark:text-[#98B3A7]">
              Total reader views per category. Click any bar to browse.
            </p>
          </div>
        </div>

        <div v-if="!topCategoriesByViews.length || categoryViewsTotal === 0" class="py-14 text-center text-xs text-[#4B6359] dark:text-[#98B3A7]">
          No category views recorded yet.
        </div>
        <StudioChart
          v-else
          type="bar"
          :data="categoryViewsChartData"
          :options="categoryViewsChartOptions"
          height-class="h-72"
          aria-label="Reader views by category"
          @element-click="onCategoryViewsBarClick"
        />
      </div>
    </div>

    <!-- Gene - Dec, 22, 2026: give Most Viewed Guides and Reader Ratings separate side-by-side cards -->
    <div class="grid gap-6 lg:grid-cols-2">
      <div class="min-w-0 rounded-2xl border border-[#E2EDE7] bg-white p-5 shadow-sm dark:border-[#1E332B] dark:bg-[#121F1A]">
        <div class="mb-4 flex items-start gap-2.5">
          <span class="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-sky-50 text-sky-600 dark:bg-sky-950/60 dark:text-sky-400">
            <Eye class="h-4 w-4" />
          </span>
          <div>
            <h2 class="text-base font-bold text-[#10221B] dark:text-[#EDF5F0]">Most Viewed Guides</h2>
            <p class="mt-0.5 text-xs text-[#4B6359] dark:text-[#98B3A7]">Click any bar to open the guide.</p>
          </div>
        </div>

        <div v-if="!topArticles.length" class="py-12 text-center text-xs text-[#4B6359] dark:text-[#98B3A7]">
          No guide views recorded yet.
        </div>
        <StudioChart
          v-else
          type="bar"
          :data="topArticlesChartData"
          :options="topArticlesChartOptions"
          height-class="h-64"
          aria-label="Most viewed guides"
          @element-click="onTopArticleBarClick"
        />
      </div>

      <div class="min-w-0 rounded-2xl border border-[#E2EDE7] bg-white p-5 shadow-sm dark:border-[#1E332B] dark:bg-[#121F1A]">
        <div class="mb-4 flex flex-wrap items-start justify-between gap-2">
          <div class="flex items-start gap-2.5">
            <span class="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-amber-50 text-amber-600 dark:bg-amber-950/60 dark:text-amber-400">
              <Star class="h-4 w-4" />
            </span>
            <div>
              <h2 class="text-base font-bold text-[#10221B] dark:text-[#EDF5F0]">Reader Rating Distribution</h2>
              <p class="mt-0.5 text-xs text-[#4B6359] dark:text-[#98B3A7]">
                {{ data.feedback?.total || 0 }} reader ratings across 1 to 5 stars
              </p>
            </div>
          </div>
          <div v-if="data.feedback?.total" class="flex flex-wrap items-center gap-1.5 text-[11px]">
            <span class="rounded-lg bg-amber-50 px-2 py-0.5 font-semibold text-amber-700 dark:bg-amber-950/50 dark:text-amber-300">
              {{ data.feedback.avg_rating }} / 5
            </span>
            <span class="rounded-lg bg-emerald-50 px-2 py-0.5 font-semibold text-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-300">
              {{ data.feedback.helpful_rate ?? 0 }}% helpful
            </span>
          </div>
        </div>

        <div v-if="!data.feedback?.total" class="py-12 text-center text-xs text-[#4B6359] dark:text-[#98B3A7]">
          No reader ratings submitted yet.
        </div>
        <StudioChart
          v-else
          type="bar"
          :data="ratingsChartData"
          :options="ratingsChartOptions"
          height-class="h-64"
          aria-label="Reader rating distribution"
        />
      </div>
    </div>

    <!-- Row 4: Recent Feedback + Top Unanswered Search Queries -->
    <!--
    <div class="grid gap-6 lg:grid-cols-2">
      <div class="rounded-2xl border border-[#E2EDE7] bg-white p-5 dark:border-[#1E332B] dark:bg-[#121F1A]">
        <div class="flex items-center justify-between mb-3">
          <h2 class="text-base font-bold text-[#10221B] dark:text-[#EDF5F0]">Recent Reader Feedback</h2>
          <span class="text-[11px] font-medium text-[#4B6359] dark:text-[#98B3A7]">
            Latest {{ (data.feedback?.recent || []).length }}
          </span>
        </div>
        <div v-if="!data.feedback?.recent?.length" class="py-6 text-xs text-[#4B6359] dark:text-[#98B3A7]">
          No feedback submitted yet.
        </div>
        <div class="divide-y divide-[#E2EDE7] dark:divide-[#1E332B]">
          <div v-for="fb in data.feedback?.recent || []" :key="fb.id" class="py-2.5 text-xs">
            <div class="flex items-center justify-between gap-2 font-semibold">
              <RouterLink
                :to="`/docs/${fb.article_slug}`"
                class="inline-flex items-center gap-1 text-[#0A8F5C] hover:underline dark:text-[#52B667]"
              >
                <span>{{ fb.article_title }}</span>
                <ArrowUpRight class="h-3 w-3 shrink-0" />
              </RouterLink>
              <span class="shrink-0 rounded-full bg-amber-50 px-2 py-0.5 font-bold text-amber-600 dark:bg-amber-950/50 dark:text-amber-400">
                ★ {{ fb.rating }}/5
              </span>
            </div>
            <p v-if="fb.comment" class="mt-1 text-[#4B6359] dark:text-[#98B3A7]">{{ fb.comment }}</p>
          </div>
        </div>
      </div>

      <div class="rounded-2xl border border-[#E2EDE7] bg-white p-5 dark:border-[#1E332B] dark:bg-[#121F1A]">
        <div class="flex items-center justify-between mb-3">
          <div class="flex items-center gap-2">
            <Search class="h-4 w-4 text-amber-500" />
            <h2 class="text-base font-bold text-[#10221B] dark:text-[#EDF5F0]">Top Unanswered Search Queries</h2>
          </div>
          <RouterLink v-if="auth.hasPermission('articles.create_edit')" to="/studio/editor" class="text-[11px] font-semibold text-[#0A8F5C] hover:underline dark:text-[#52B667]">
            Write missing guide &rarr;
          </RouterLink>
        </div>
        <div v-if="!data.zero_result_searches?.length" class="py-6 text-xs text-[#4B6359] dark:text-[#98B3A7]">
          No zero-result searches logged yet.
        </div>
        <div class="divide-y divide-[#E2EDE7] dark:divide-[#1E332B]">
          <div v-for="z in data.zero_result_searches || []" :key="z.query" class="py-2.5 text-xs">
            <div class="flex items-center justify-between gap-2">
              <span class="font-mono font-semibold text-[#10221B] truncate dark:text-[#EDF5F0]">"{{ z.query }}"</span>
              <span class="shrink-0 rounded-full bg-amber-100 px-2 py-0.5 font-semibold text-amber-800 dark:bg-amber-950/60 dark:text-amber-300">
                {{ z.hits }} searches
              </span>
            </div>
            <div class="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-[#F6FAF8] dark:bg-[#0B1411]">
              <div
                class="h-full rounded-full bg-amber-500 transition-all"
                :style="{ width: `${Math.max(8, Math.round((z.hits / maxZeroHits) * 100))}%` }"
              ></div>
            </div>
          </div>
        </div>
      </div>
    </div>
    -->
    <!-- Gene - Dec, 22, 2026: highlight low-rated guides, color-code rating pills, and add gradient gap bars -->
    <div class="grid gap-6 lg:grid-cols-2">
      <div class="min-w-0 rounded-2xl border border-[#E2EDE7] bg-white p-5 shadow-sm dark:border-[#1E332B] dark:bg-[#121F1A]">
        <div class="mb-3 flex items-center justify-between gap-2">
          <div class="flex items-center gap-2.5">
            <span class="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-rose-50 text-rose-600 dark:bg-rose-950/60 dark:text-rose-400">
              <Sparkles class="h-4 w-4" />
            </span>
            <h2 class="text-base font-bold text-[#10221B] dark:text-[#EDF5F0]">Recent Reader Feedback</h2>
          </div>
          <span class="text-[11px] font-medium text-[#4B6359] dark:text-[#98B3A7]">
            Latest {{ (data.feedback?.recent || []).length }}
          </span>
        </div>

        <div
          v-if="data.feedback?.low_rated?.length"
          class="mb-3 rounded-xl border border-rose-200 bg-rose-50/70 p-3 dark:border-rose-900/60 dark:bg-rose-950/30"
        >
          <div class="mb-1.5 text-[11px] font-bold text-rose-700 dark:text-rose-300">
            Needs attention (below 3.5 ★)
          </div>
          <div class="flex flex-wrap gap-1.5">
            <RouterLink
              v-for="item in data.feedback.low_rated"
              :key="item.id"
              :to="`/docs/${item.slug}`"
              class="inline-flex items-center gap-1 rounded-full border border-rose-200 bg-white px-2.5 py-0.5 text-[11px] font-semibold text-rose-700 transition hover:bg-rose-100 dark:border-rose-800 dark:bg-[#121F1A] dark:text-rose-300 dark:hover:bg-rose-950/60"
            >
              <span class="truncate max-w-[180px]">{{ item.title }}</span>
              <span class="font-bold">({{ item.avg_rating }}★)</span>
            </RouterLink>
          </div>
        </div>

        <div v-if="!data.feedback?.recent?.length" class="py-6 text-xs text-[#4B6359] dark:text-[#98B3A7]">
          No feedback submitted yet.
        </div>
        <div class="divide-y divide-[#E2EDE7] dark:divide-[#1E332B]">
          <div v-for="fb in data.feedback?.recent || []" :key="fb.id" class="py-2.5 text-xs">
            <div class="flex items-center justify-between gap-2 font-semibold">
              <RouterLink
                :to="`/docs/${fb.article_slug}`"
                class="inline-flex items-center gap-1 text-[#0A8F5C] hover:underline dark:text-[#52B667]"
              >
                <span>{{ fb.article_title }}</span>
                <ArrowUpRight class="h-3 w-3 shrink-0" />
              </RouterLink>
              <div class="flex items-center gap-1.5 shrink-0">
                <span
                  v-if="fb.status && fb.status !== 'open'"
                  class="rounded-full px-2 py-0.5 text-[10px] font-bold uppercase"
                  :class="fb.status === 'resolved'
                    ? 'bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]'
                    : 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300'"
                >
                  {{ fb.status }}
                </span>
                <span
                  class="rounded-full px-2 py-0.5 font-bold"
                  :class="ratingBadgeClass(fb.rating)"
                >
                  ★ {{ fb.rating }}/5
                </span>
              </div>
            </div>
            <p v-if="fb.comment" class="mt-1 text-[#4B6359] dark:text-[#98B3A7]">{{ fb.comment }}</p>
            <!-- Gene - Dec 26, 2026: Inline feedback triage actions for editors -->
            <div v-if="auth.hasPermission('articles.create_edit')" class="mt-1.5 flex items-center gap-2 text-[11px]">
              <button
                v-if="(fb.status || 'open') !== 'resolved'"
                type="button"
                @click="triageFeedback(fb, 'resolved')"
                class="font-semibold text-[#0A8F5C] hover:underline"
              >
                Resolve
              </button>
              <button
                v-if="(fb.status || 'open') !== 'dismissed'"
                type="button"
                @click="triageFeedback(fb, 'dismissed')"
                class="font-semibold text-[#4B6359] hover:text-[#10221B] dark:text-[#98B3A7]"
              >
                Dismiss
              </button>
              <button
                v-if="fb.status && fb.status !== 'open'"
                type="button"
                @click="triageFeedback(fb, 'open')"
                class="font-semibold text-amber-700 hover:underline dark:text-amber-300"
              >
                Reopen
              </button>
            </div>
          </div>
        </div>
      </div>

      <div class="min-w-0 rounded-2xl border border-[#E2EDE7] bg-white p-5 shadow-sm dark:border-[#1E332B] dark:bg-[#121F1A]">
        <div class="mb-3 flex items-center justify-between gap-2">
          <div class="flex items-center gap-2.5">
            <span class="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-amber-50 text-amber-600 dark:bg-amber-950/60 dark:text-amber-400">
              <Search class="h-4 w-4" />
            </span>
            <h2 class="text-base font-bold text-[#10221B] dark:text-[#EDF5F0]">Top Unanswered Search Queries</h2>
          </div>
          <RouterLink v-if="auth.hasPermission('articles.create_edit')" to="/studio/editor" class="text-[11px] font-semibold text-[#0A8F5C] hover:underline dark:text-[#52B667]">
            Write missing guide &rarr;
          </RouterLink>
        </div>
        <div v-if="!data.zero_result_searches?.length" class="py-6 text-xs text-[#4B6359] dark:text-[#98B3A7]">
          No zero-result searches logged yet.
        </div>
        <div class="divide-y divide-[#E2EDE7] dark:divide-[#1E332B]">
          <div v-for="z in data.zero_result_searches || []" :key="z.query" class="py-2.5 text-xs">
            <div class="flex items-center justify-between gap-2">
              <span class="font-mono font-semibold text-[#10221B] truncate dark:text-[#EDF5F0]">"{{ z.query }}"</span>
              <div class="flex items-center gap-1.5 shrink-0">
                <span class="rounded-full bg-amber-100 px-2 py-0.5 font-semibold text-amber-800 dark:bg-amber-950/60 dark:text-amber-300">
                  {{ z.hits }} searches
                </span>
                <!-- Gene - Dec 30, 2026: 1-click draft creation from unanswered search queries -->
                <button
                  v-if="auth.hasPermission('articles.create_edit')"
                  type="button"
                  @click="draftFromZeroSearch(z.query)"
                  class="rounded-full border border-[#0A8F5C]/40 bg-[#ECF7F1] px-2 py-0.5 text-[10px] font-bold text-[#077349] transition hover:bg-[#0A8F5C] hover:text-white dark:border-[#72CA9B]/40 dark:bg-[#173026] dark:text-[#72CA9B]"
                  :title="`Start a draft guide for '${z.query}'`"
                >
                  + Draft
                </button>
              </div>
            </div>
            <div class="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-[#F6FAF8] dark:bg-[#0B1411]">
              <div
                class="h-full rounded-full bg-gradient-to-r from-amber-400 via-orange-500 to-rose-500 transition-all"
                :style="{ width: `${Math.max(8, Math.round((z.hits / maxZeroHits) * 100))}%` }"
              ></div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- Gene - Dec 26, 2026: Content Health & Review Queue card wired to /api/v1/studio/content-health -->
    <div
      v-if="contentHealth"
      class="rounded-2xl border border-[#E2EDE7] bg-white p-5 shadow-sm space-y-4 dark:border-[#1E332B] dark:bg-[#121F1A]"
    >
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div class="flex items-center gap-2.5">
          <span class="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-emerald-50 text-emerald-600 dark:bg-emerald-950/60 dark:text-emerald-400">
            <ShieldCheck class="h-4 w-4" />
          </span>
          <div>
            <h2 class="text-base font-bold text-[#10221B] dark:text-[#EDF5F0]">Content Health &amp; Review Queue</h2>
            <p class="text-xs text-[#4B6359] dark:text-[#98B3A7]">
              Overdue guide reviews, broken internal doc links, missing screenshots, and unused media.
            </p>
          </div>
        </div>
        <div class="flex flex-wrap items-center gap-2 text-[11px] font-semibold">
          <span class="rounded-full bg-amber-100 px-2.5 py-1 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300">
            {{ contentHealth.overdue_review_count || 0 }} overdue reviews
          </span>
          <span
            class="rounded-full px-2.5 py-1"
            :class="(contentHealth.articles_with_issues || 0) > 0
              ? 'bg-red-100 text-red-700 dark:bg-red-950/60 dark:text-red-300'
              : 'bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]'"
          >
            {{ contentHealth.articles_with_issues || 0 }} guides with link/media issues
          </span>
          <RouterLink
            v-if="auth.hasMenu('media') && (contentHealth.orphan_media_count || 0) > 0"
            to="/studio/media"
            class="rounded-full bg-sky-100 px-2.5 py-1 text-sky-800 hover:underline dark:bg-sky-950/60 dark:text-sky-300"
          >
            {{ contentHealth.orphan_media_count }} orphan images ({{ ((contentHealth.orphan_media_bytes || 0) / 1048576).toFixed(1) }} MB)
          </RouterLink>
        </div>
      </div>

      <div v-if="!contentHealth.items?.length" class="rounded-xl border border-[#A9DFC3] bg-[#ECF7F1]/70 px-4 py-3 text-xs font-semibold text-[#055C3A] dark:border-[#1E332B] dark:bg-[#173026] dark:text-[#72CA9B]">
        All published guides passed content health checks with no overdue reviews or broken links.
      </div>
      <div v-else class="divide-y divide-[#E2EDE7] dark:divide-[#1E332B]">
        <div
          v-for="item in contentHealth.items.slice(0, 8)"
          :key="item.article_id"
          class="flex flex-wrap items-center justify-between gap-3 py-2.5 text-xs"
        >
          <div class="min-w-0 flex-1">
            <RouterLink :to="`/studio/editor/${item.article_id}`" class="font-bold text-[#10221B] hover:text-[#0A8F5C] dark:text-[#EDF5F0]">
              {{ item.title }}
            </RouterLink>
            <div class="mt-0.5 flex flex-wrap items-center gap-1.5 text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
              <span v-if="item.review_overdue" class="font-semibold text-amber-700 dark:text-amber-300">
                Review due {{ (item.review_due_at || '').slice(0, 10) }}
              </span>
              <span v-for="(iss, iIdx) in (item.issues || []).slice(0, 2)" :key="iIdx" class="truncate max-w-md">
                &bull; {{ iss.message }}
              </span>
            </div>
          </div>
          <div class="flex items-center gap-2 shrink-0">
            <button
              v-if="item.review_overdue && auth.hasPermission('articles.create_edit')"
              type="button"
              @click="markHealthItemReviewed(item)"
              class="myflo-btn-secondary !px-2.5 !py-1 !text-[11px]"
            >
              Mark Reviewed
            </button>
            <RouterLink
              v-if="auth.hasPermission('articles.create_edit')"
              :to="`/studio/editor/${item.article_id}`"
              class="myflo-btn-primary !px-2.5 !py-1 !text-[11px]"
            >
              Edit
            </RouterLink>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
// Gene - Dec 12, 2026: Load Studio analytics metrics
// Gene - Dec, 16, 2026: Share studioStore analytics so login avoids duplicate API calls
// Gene - Dec, 16, 2026: Add interactive Chart.js datasets, color palettes, and navigation handlers
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
// Gene - Dec, 22, 2026: swap dashboard icons for dedicated chart cards
// import {
//   ArrowUpRight,
//   BarChart3,
//   BookOpen,
//   Eye,
//   Image as ImageIcon,
//   Inbox,
//   PieChart,
//   RefreshCw,
//   Search,
//   Star,
//   TrendingUp
// } from 'lucide-vue-next'
import {
  ArrowUpRight,
  BookOpen,
  Eye,
  FileText,
  Flame,
  FolderKanban,
  Image as ImageIcon,
  Inbox,
  Layers,
  PenLine,
  RefreshCw,
  Search,
  ShieldCheck,
  Sparkles,
  Star,
  TrendingUp,
  Users
} from 'lucide-vue-next'
import StudioChart from '@/components/studio/StudioChart.vue'
import { apiRequest } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import { useStudioStore } from '@/stores/studio'
import { useUiStore } from '@/stores/ui'

const router = useRouter()
const auth = useAuthStore()
const studio = useStudioStore()
const ui = useUiStore()
const contentHealth = ref(null)

const data = computed(() => studio.analytics || {})
const trend = computed(() => data.value.activity_trend || {})
const isDark = computed(() => ui.dark)

// Gene - Dec, 22, 2026: drop chart tab toggles so each metric gets its own chart
/*
const mixTab = ref('status')
const categoryMetric = ref('articles')
const rightChartTab = ref('top')

const mixTabs = [
  { key: 'status', label: 'Status' },
  { key: 'audience', label: 'Audience' },
  { key: 'type', label: 'Type' }
]
*/

const chartPalette = computed(() => ({
  tickColor: isDark.value ? '#98B3A7' : '#4B6359',
  gridColor: isDark.value ? 'rgba(152, 179, 167, 0.12)' : 'rgba(75, 99, 89, 0.10)',
  surfaceBorder: isDark.value ? '#121F1A' : '#FFFFFF',
  tooltipBg: isDark.value ? '#0B1411' : '#10221B',
  tooltipBorder: isDark.value ? '#284539' : '#0A8F5C'
}))

function formatShortDate(iso) {
  if (!iso) return ''
  const parsed = new Date(`${iso}T00:00:00Z`)
  if (Number.isNaN(parsed.getTime())) return iso
  return parsed.toLocaleDateString('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' })
}

function truncateLabel(text, max = 22) {
  const s = String(text || '')
  return s.length > max ? `${s.slice(0, max - 1)}...` : s
}

function makeVerticalGradient(ctx, topColor, bottomColor) {
  const { chartArea, ctx: canvasCtx } = ctx.chart
  if (!chartArea) return topColor
  const grad = canvasCtx.createLinearGradient(0, chartArea.top, 0, chartArea.bottom)
  grad.addColorStop(0, topColor)
  grad.addColorStop(1, bottomColor)
  return grad
}

function makeHorizontalGradient(ctx, leftColor, rightColor) {
  const { chartArea, ctx: canvasCtx } = ctx.chart
  if (!chartArea) return leftColor
  const grad = canvasCtx.createLinearGradient(chartArea.left, 0, chartArea.right, 0)
  grad.addColorStop(0, leftColor)
  grad.addColorStop(1, rightColor)
  return grad
}

function changeWindow(days) {
  studio.loadAnalytics(true, days)
}

// Gene - Dec, 22, 2026: replaced tabbed chart configs with 9 separate charts and distinct palettes
/*
// 1. Search & Authoring Activity Area Chart
const activityChartData = computed(() => {
  const dates = trend.value.dates || []
  const searches = trend.value.searches || []
  const zeros = trend.value.zero_searches || []
  const revisions = trend.value.revisions || []

  return {
    labels: dates.map(formatShortDate),
    datasets: [
      {
        label: 'Total Searches',
        data: searches,
        borderColor: '#0A8F5C',
        backgroundColor: (ctx) => makeVerticalGradient(ctx, 'rgba(10, 143, 92, 0.28)', 'rgba(10, 143, 92, 0.0)'),
        borderWidth: 2.5,
        fill: true,
        tension: 0.36,
        pointRadius: dates.length <= 14 ? 2.5 : 0,
        pointHoverRadius: 5,
        pointBackgroundColor: '#0A8F5C'
      },
      {
        label: 'Unanswered Searches',
        data: zeros,
        borderColor: '#F59E0B',
        backgroundColor: (ctx) => makeVerticalGradient(ctx, 'rgba(245, 158, 11, 0.20)', 'rgba(245, 158, 11, 0.0)'),
        borderWidth: 2,
        fill: true,
        tension: 0.36,
        pointRadius: 0,
        pointHoverRadius: 5,
        pointBackgroundColor: '#F59E0B'
      },
      {
        label: 'Article Updates',
        data: revisions,
        borderColor: '#0EA5E9',
        borderWidth: 2,
        borderDash: [5, 4],
        fill: false,
        tension: 0.36,
        pointRadius: dates.length <= 14 ? 2.5 : 0,
        pointHoverRadius: 5,
        pointBackgroundColor: '#0EA5E9'
      }
    ]
  }
})

const activityChartOptions = computed(() => {
  const palette = chartPalette.value
  return {
    interaction: { mode: 'index', intersect: false },
    plugins: {
      legend: {
        position: 'top',
        align: 'end',
        labels: {
          usePointStyle: true,
          pointStyle: 'circle',
          boxWidth: 8,
          boxHeight: 8,
          padding: 16,
          color: palette.tickColor,
          font: { size: 11, weight: '600' }
        }
      },
      tooltip: {
        backgroundColor: palette.tooltipBg,
        borderColor: palette.tooltipBorder,
        borderWidth: 1,
        padding: 10,
        cornerRadius: 10,
        titleFont: { size: 12, weight: '700' },
        bodyFont: { size: 11 }
      }
    },
    scales: {
      x: {
        grid: { display: false },
        border: { display: false },
        ticks: {
          color: palette.tickColor,
          maxTicksLimit: 8,
          font: { size: 11 }
        }
      },
      y: {
        beginAtZero: true,
        border: { display: false },
        grid: { color: palette.gridColor },
        ticks: {
          precision: 0,
          color: palette.tickColor,
          font: { size: 11 }
        }
      }
    }
  }
})

// 2. Knowledge Base Mix Doughnut Chart
const mixRawItems = computed(() => {
  if (mixTab.value === 'status') {
    const sc = data.value.status_counts || {}
    return [
      { label: 'Published', value: sc.published || 0, color: '#0A8F5C' },
      { label: 'Draft', value: sc.draft || 0, color: '#0EA5E9' },
      { label: 'In Review', value: sc.in_review || 0, color: '#8B5CF6' },
      { label: 'Triage', value: sc.triage || 0, color: '#F59E0B' },
      { label: 'Archived', value: sc.archived || 0, color: '#94A3B8' }
    ].filter((item) => item.value > 0)
  }

  if (mixTab.value === 'audience') {
    const ac = data.value.audience_counts || {}
    return [
      { label: 'Public', value: ac.public || 0, color: '#0A8F5C' },
      { label: 'Internal', value: ac.internal || 0, color: '#F59E0B' },
      { label: 'Developer', value: ac.developer || 0, color: '#6366F1' }
    ].filter((item) => item.value > 0)
  }

  const dt = data.value.doc_type_counts || {}
  return [
    { label: 'User Guide', value: dt.user_guide || 0, color: '#0A8F5C' },
    { label: 'How-To', value: dt.how_to || 0, color: '#52B667' },
    { label: 'Release Note', value: dt.release_note || 0, color: '#0EA5E9' },
    { label: 'Internal SOP', value: dt.internal_sop || 0, color: '#F59E0B' },
    { label: 'Dev Doc', value: dt.dev_doc || 0, color: '#6366F1' }
  ].filter((item) => item.value > 0)
})

const mixTotal = computed(() => mixRawItems.value.reduce((acc, item) => acc + item.value, 0))

const mixItems = computed(() => {
  const total = mixTotal.value || 1
  return mixRawItems.value.map((item) => ({
    ...item,
    pct: Math.round((item.value / total) * 100)
  }))
})

const mixCenterLabel = computed(() => (mixTab.value === 'status' ? 'Total Docs' : 'Active Docs'))

const mixChartData = computed(() => ({
  labels: mixItems.value.map((i) => i.label),
  datasets: [
    {
      data: mixItems.value.map((i) => i.value),
      backgroundColor: mixItems.value.map((i) => i.color),
      borderColor: chartPalette.value.surfaceBorder,
      borderWidth: 3,
      hoverOffset: 6
    }
  ]
}))

const mixChartOptions = computed(() => {
  const palette = chartPalette.value
  return {
    cutout: '72%',
    plugins: {
      legend: { display: false },
      tooltip: {
        backgroundColor: palette.tooltipBg,
        borderColor: palette.tooltipBorder,
        borderWidth: 1,
        padding: 10,
        cornerRadius: 10,
        callbacks: {
          label: (ctx) => {
            const total = mixTotal.value || 1
            const val = ctx.parsed || 0
            const pct = Math.round((val / total) * 100)
            return ` ${ctx.label}: ${val} (${pct}%)`
          }
        }
      }
    }
  }
})

// 3. Category Coverage Horizontal Bar Chart
const topCategories = computed(() => {
  const list = data.value.category_breakdown || []
  const sorted = [...list].sort((a, b) =>
    categoryMetric.value === 'views'
      ? (b.views || 0) - (a.views || 0) || (b.article_count || 0) - (a.article_count || 0)
      : (b.article_count || 0) - (a.article_count || 0) || (b.views || 0) - (a.views || 0)
  )
  return sorted.slice(0, 8)
})

const categoryChartData = computed(() => ({
  labels: topCategories.value.map((c) => truncateLabel(c.name, 22)),
  datasets: [
    {
      label: categoryMetric.value === 'views' ? 'Views' : 'Articles',
      data: topCategories.value.map((c) => (categoryMetric.value === 'views' ? c.views || 0 : c.article_count || 0)),
      backgroundColor: (ctx) => makeHorizontalGradient(ctx, '#0A8F5C', '#52B667'),
      borderRadius: 6,
      borderSkipped: false,
      barThickness: 18
    }
  ]
}))

const categoryChartOptions = computed(() => {
  const palette = chartPalette.value
  return {
    indexAxis: 'y',
    onHover: (event, elements) => {
      if (event?.native?.target) {
        event.native.target.style.cursor = elements.length ? 'pointer' : 'default'
      }
    },
    plugins: {
      legend: { display: false },
      tooltip: {
        backgroundColor: palette.tooltipBg,
        borderColor: palette.tooltipBorder,
        borderWidth: 1,
        padding: 10,
        cornerRadius: 10,
        callbacks: {
          title: (items) => {
            const idx = items[0]?.dataIndex ?? 0
            return topCategories.value[idx]?.name || ''
          },
          label: (ctx) => {
            const cat = topCategories.value[ctx.dataIndex]
            if (!cat) return ''
            return ` ${cat.article_count} articles (${cat.published_count} published) · ${cat.views.toLocaleString()} views`
          }
        }
      }
    },
    scales: {
      x: {
        beginAtZero: true,
        border: { display: false },
        grid: { color: palette.gridColor },
        ticks: { precision: 0, color: palette.tickColor, font: { size: 11 } }
      },
      y: {
        border: { display: false },
        grid: { display: false },
        ticks: { color: palette.tickColor, font: { size: 11, weight: '600' } }
      }
    }
  }
})

function onCategoryBarClick({ index }) {
  const cat = topCategories.value[index]
  if (cat?.slug) {
    router.push(`/category/${cat.slug}`)
  }
}

// 4A. Top Viewed Guides Chart
const topArticles = computed(() => (data.value.top_articles || []).slice(0, 7))

const topArticlesChartData = computed(() => ({
  labels: topArticles.value.map((a) => truncateLabel(a.title, 26)),
  datasets: [
    {
      label: 'Views',
      data: topArticles.value.map((a) => a.view_count || 0),
      backgroundColor: (ctx) => makeHorizontalGradient(ctx, '#0E945D', '#0EA5E9'),
      borderRadius: 6,
      borderSkipped: false,
      barThickness: 18
    }
  ]
}))

const topArticlesChartOptions = computed(() => {
  const palette = chartPalette.value
  return {
    indexAxis: 'y',
    onHover: (event, elements) => {
      if (event?.native?.target) {
        event.native.target.style.cursor = elements.length ? 'pointer' : 'default'
      }
    },
    plugins: {
      legend: { display: false },
      tooltip: {
        backgroundColor: palette.tooltipBg,
        borderColor: palette.tooltipBorder,
        borderWidth: 1,
        padding: 10,
        cornerRadius: 10,
        callbacks: {
          title: (items) => {
            const idx = items[0]?.dataIndex ?? 0
            return topArticles.value[idx]?.title || ''
          },
          label: (ctx) => {
            const art = topArticles.value[ctx.dataIndex]
            if (!art) return ''
            return ` ${art.view_count.toLocaleString()} views · ${art.category_name} (${art.audience})`
          }
        }
      }
    },
    scales: {
      x: {
        beginAtZero: true,
        border: { display: false },
        grid: { color: palette.gridColor },
        ticks: { precision: 0, color: palette.tickColor, font: { size: 11 } }
      },
      y: {
        border: { display: false },
        grid: { display: false },
        ticks: { color: palette.tickColor, font: { size: 11, weight: '600' } }
      }
    }
  }
})

function onTopArticleBarClick({ index }) {
  const art = topArticles.value[index]
  if (art?.slug) {
    router.push(`/docs/${art.slug}`)
  }
}

// 4B. Reader Ratings Distribution Chart
const ratingsChartData = computed(() => {
  const dist = data.value.feedback?.rating_distribution || {}
  const stars = ['5', '4', '3', '2', '1']
  return {
    labels: stars.map((s) => `${s} ★`),
    datasets: [
      {
        label: 'Ratings',
        data: stars.map((s) => dist[s] || 0),
        backgroundColor: ['#0A8F5C', '#52B667', '#F59E0B', '#F97316', '#EF4444'],
        borderRadius: 8,
        borderSkipped: false,
        barThickness: 32
      }
    ]
  }
})

const ratingsChartOptions = computed(() => {
  const palette = chartPalette.value
  return {
    plugins: {
      legend: { display: false },
      tooltip: {
        backgroundColor: palette.tooltipBg,
        borderColor: palette.tooltipBorder,
        borderWidth: 1,
        padding: 10,
        cornerRadius: 10,
        callbacks: {
          label: (ctx) => ` ${ctx.parsed.y} ratings`
        }
      }
    },
    scales: {
      x: {
        border: { display: false },
        grid: { display: false },
        ticks: { color: palette.tickColor, font: { size: 12, weight: '700' } }
      },
      y: {
        beginAtZero: true,
        border: { display: false },
        grid: { color: palette.gridColor },
        ticks: { precision: 0, color: palette.tickColor, font: { size: 11 } }
      }
    }
  }
})
*/

function baseTooltip(palette, borderOverride = null) {
  return {
    backgroundColor: palette.tooltipBg,
    borderColor: borderOverride || palette.tooltipBorder,
    borderWidth: 1,
    padding: 10,
    cornerRadius: 10,
    titleFont: { size: 12, weight: '700' },
    bodyFont: { size: 11 }
  }
}

function ratingBadgeClass(rating) {
  const n = Number(rating || 0)
  if (n >= 4) return 'bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300'
  if (n >= 3) return 'bg-amber-50 text-amber-700 dark:bg-amber-950/60 dark:text-amber-300'
  return 'bg-rose-50 text-rose-700 dark:bg-rose-950/60 dark:text-rose-300'
}

// 1. Search Traffic & Answer Gaps (line area chart)
const searchTrendChartData = computed(() => {
  const dates = trend.value.dates || []
  const searches = trend.value.searches || []
  const zeros = trend.value.zero_searches || []

  return {
    labels: dates.map(formatShortDate),
    datasets: [
      {
        label: 'Total Searches',
        data: searches,
        borderColor: '#06B6D4',
        backgroundColor: (ctx) => makeVerticalGradient(ctx, 'rgba(6, 182, 212, 0.28)', 'rgba(6, 182, 212, 0.0)'),
        borderWidth: 2.5,
        fill: true,
        tension: 0.38,
        pointRadius: dates.length <= 14 ? 2.5 : 0,
        pointHoverRadius: 5,
        pointBackgroundColor: '#06B6D4'
      },
      {
        label: 'Unanswered Searches',
        data: zeros,
        borderColor: '#F43F5E',
        backgroundColor: (ctx) => makeVerticalGradient(ctx, 'rgba(244, 63, 94, 0.22)', 'rgba(244, 63, 94, 0.0)'),
        borderWidth: 2,
        fill: true,
        tension: 0.38,
        pointRadius: dates.length <= 14 ? 2 : 0,
        pointHoverRadius: 5,
        pointBackgroundColor: '#F43F5E'
      }
    ]
  }
})

const searchTrendChartOptions = computed(() => {
  const palette = chartPalette.value
  return {
    interaction: { mode: 'index', intersect: false },
    plugins: {
      legend: {
        position: 'top',
        align: 'end',
        labels: {
          usePointStyle: true,
          pointStyle: 'circle',
          boxWidth: 8,
          boxHeight: 8,
          padding: 14,
          color: palette.tickColor,
          font: { size: 11, weight: '600' }
        }
      },
      tooltip: baseTooltip(palette, '#06B6D4')
    },
    scales: {
      x: {
        grid: { display: false },
        border: { display: false },
        ticks: { color: palette.tickColor, maxTicksLimit: 8, font: { size: 11 } }
      },
      y: {
        beginAtZero: true,
        suggestedMax: 4,
        border: { display: false },
        grid: { color: palette.gridColor },
        ticks: { precision: 0, color: palette.tickColor, font: { size: 11 } }
      }
    }
  }
})

// 2. Authoring Velocity (daily edits vertical bar chart)
const editsChartData = computed(() => {
  const dates = trend.value.dates || []
  const revisions = trend.value.revisions || []
  return {
    labels: dates.map(formatShortDate),
    datasets: [
      {
        label: 'Article Edits',
        data: revisions,
        backgroundColor: (ctx) => makeVerticalGradient(ctx, '#6366F1', '#A855F7'),
        borderRadius: 6,
        borderSkipped: false,
        maxBarThickness: 22
      }
    ]
  }
})

const editsChartOptions = computed(() => {
  const palette = chartPalette.value
  return {
    plugins: {
      legend: { display: false },
      tooltip: {
        ...baseTooltip(palette, '#6366F1'),
        callbacks: {
          label: (ctx) => ` ${ctx.parsed.y} edit${ctx.parsed.y === 1 ? '' : 's'}`
        }
      }
    },
    scales: {
      x: {
        grid: { display: false },
        border: { display: false },
        ticks: { color: palette.tickColor, maxTicksLimit: 7, font: { size: 10 } }
      },
      y: {
        beginAtZero: true,
        suggestedMax: 4,
        border: { display: false },
        grid: { color: palette.gridColor },
        ticks: { precision: 0, color: palette.tickColor, font: { size: 11 } }
      }
    }
  }
})

// 3. Article Status (doughnut chart)
const statusRawItems = computed(() => {
  const sc = data.value.status_counts || {}
  return [
    { label: 'Published', value: sc.published || 0, color: '#10B981' },
    { label: 'Draft', value: sc.draft || 0, color: '#0EA5E9' },
    { label: 'In Review', value: sc.in_review || 0, color: '#8B5CF6' },
    { label: 'Triage', value: sc.triage || 0, color: '#F59E0B' },
    { label: 'Archived', value: sc.archived || 0, color: '#94A3B8' }
  ].filter((item) => item.value > 0)
})

const statusTotal = computed(() => statusRawItems.value.reduce((acc, item) => acc + item.value, 0))

const statusItems = computed(() => {
  const total = statusTotal.value || 1
  return statusRawItems.value.map((item) => ({
    ...item,
    pct: Math.round((item.value / total) * 100)
  }))
})

const statusChartData = computed(() => ({
  labels: statusItems.value.map((i) => i.label),
  datasets: [
    {
      data: statusItems.value.map((i) => i.value),
      backgroundColor: statusItems.value.map((i) => i.color),
      borderColor: chartPalette.value.surfaceBorder,
      borderWidth: 3,
      hoverOffset: 6
    }
  ]
}))

const statusChartOptions = computed(() => {
  const palette = chartPalette.value
  return {
    cutout: '70%',
    plugins: {
      legend: { display: false },
      tooltip: {
        ...baseTooltip(palette, '#10B981'),
        callbacks: {
          label: (ctx) => {
            const total = statusTotal.value || 1
            const val = ctx.parsed || 0
            return ` ${ctx.label}: ${val} (${Math.round((val / total) * 100)}%)`
          }
        }
      }
    }
  }
})

// 4. Audience Split (polar area chart)
const audienceRawItems = computed(() => {
  const ac = data.value.audience_counts || {}
  return [
    { label: 'Public', value: ac.public || 0, color: 'rgba(20, 184, 166, 0.72)', dotColor: '#14B8A6' },
    { label: 'Internal', value: ac.internal || 0, color: 'rgba(249, 115, 22, 0.72)', dotColor: '#F97316' },
    { label: 'Developer', value: ac.developer || 0, color: 'rgba(99, 102, 241, 0.72)', dotColor: '#6366F1' }
  ].filter((item) => item.value > 0)
})

const audienceTotal = computed(() => audienceRawItems.value.reduce((acc, item) => acc + item.value, 0))

const audienceItems = computed(() => {
  const total = audienceTotal.value || 1
  return audienceRawItems.value.map((item) => ({
    ...item,
    pct: Math.round((item.value / total) * 100)
  }))
})

const audienceChartData = computed(() => ({
  labels: audienceItems.value.map((i) => i.label),
  datasets: [
    {
      data: audienceItems.value.map((i) => i.value),
      backgroundColor: audienceItems.value.map((i) => i.color),
      borderColor: chartPalette.value.surfaceBorder,
      borderWidth: 2
    }
  ]
}))

const audienceChartOptions = computed(() => {
  const palette = chartPalette.value
  return {
    plugins: {
      legend: { display: false },
      tooltip: {
        ...baseTooltip(palette, '#F97316'),
        callbacks: {
          label: (ctx) => {
            const total = audienceTotal.value || 1
            const val = Number(ctx.raw || 0)
            return ` ${ctx.label}: ${val} (${Math.round((val / total) * 100)}%)`
          }
        }
      }
    },
    scales: {
      r: {
        beginAtZero: true,
        grid: { color: palette.gridColor },
        angleLines: { color: palette.gridColor },
        ticks: { display: false }
      }
    }
  }
})

// 5. Document Types (pie chart)
const docTypeRawItems = computed(() => {
  const dt = data.value.doc_type_counts || {}
  return [
    { label: 'User Guide', value: dt.user_guide || 0, color: '#06B6D4' },
    { label: 'How-To', value: dt.how_to || 0, color: '#10B981' },
    { label: 'Release Note', value: dt.release_note || 0, color: '#3B82F6' },
    { label: 'Internal SOP', value: dt.internal_sop || 0, color: '#F43F5E' },
    { label: 'Dev Doc', value: dt.dev_doc || 0, color: '#A855F7' }
  ].filter((item) => item.value > 0)
})

const docTypeTotal = computed(() => docTypeRawItems.value.reduce((acc, item) => acc + item.value, 0))

const docTypeItems = computed(() => {
  const total = docTypeTotal.value || 1
  return docTypeRawItems.value.map((item) => ({
    ...item,
    pct: Math.round((item.value / total) * 100)
  }))
})

const docTypeChartData = computed(() => ({
  labels: docTypeItems.value.map((i) => i.label),
  datasets: [
    {
      data: docTypeItems.value.map((i) => i.value),
      backgroundColor: docTypeItems.value.map((i) => i.color),
      borderColor: chartPalette.value.surfaceBorder,
      borderWidth: 3,
      hoverOffset: 8
    }
  ]
}))

const docTypeChartOptions = computed(() => {
  const palette = chartPalette.value
  return {
    plugins: {
      legend: { display: false },
      tooltip: {
        ...baseTooltip(palette, '#D946EF'),
        callbacks: {
          label: (ctx) => {
            const total = docTypeTotal.value || 1
            const val = ctx.parsed || 0
            return ` ${ctx.label}: ${val} (${Math.round((val / total) * 100)}%)`
          }
        }
      }
    }
  }
})

// 6. Articles by Category (stacked horizontal bar chart)
const topCategoriesByArticles = computed(() => {
  const list = data.value.category_breakdown || []
  return [...list]
    .sort((a, b) => (b.article_count || 0) - (a.article_count || 0) || (b.views || 0) - (a.views || 0))
    .slice(0, 8)
})

const categoryArticlesChartData = computed(() => ({
  labels: topCategoriesByArticles.value.map((c) => truncateLabel(c.name, 22)),
  datasets: [
    {
      label: 'Published',
      data: topCategoriesByArticles.value.map((c) => c.published_count || 0),
      backgroundColor: '#10B981',
      borderRadius: 5,
      barThickness: 18
    },
    {
      label: 'Draft / Triage',
      data: topCategoriesByArticles.value.map((c) => Math.max(0, (c.article_count || 0) - (c.published_count || 0))),
      backgroundColor: '#F59E0B',
      borderRadius: 5,
      barThickness: 18
    }
  ]
}))

const categoryArticlesChartOptions = computed(() => {
  const palette = chartPalette.value
  return {
    indexAxis: 'y',
    onHover: (event, elements) => {
      if (event?.native?.target) {
        event.native.target.style.cursor = elements.length ? 'pointer' : 'default'
      }
    },
    plugins: {
      legend: {
        position: 'top',
        align: 'end',
        labels: {
          usePointStyle: true,
          pointStyle: 'circle',
          boxWidth: 8,
          boxHeight: 8,
          padding: 12,
          color: palette.tickColor,
          font: { size: 11, weight: '600' }
        }
      },
      tooltip: {
        ...baseTooltip(palette, '#14B8A6'),
        callbacks: {
          title: (items) => {
            const idx = items[0]?.dataIndex ?? 0
            return topCategoriesByArticles.value[idx]?.name || ''
          },
          label: (ctx) => {
            const cat = topCategoriesByArticles.value[ctx.dataIndex]
            if (!cat) return ''
            if (ctx.datasetIndex === 0) {
              return ` Published: ${cat.published_count || 0} of ${cat.article_count || 0}`
            }
            const pending = Math.max(0, (cat.article_count || 0) - (cat.published_count || 0))
            return ` Draft / Triage: ${pending} (${(cat.views || 0).toLocaleString()} views)`
          }
        }
      }
    },
    scales: {
      x: {
        stacked: true,
        beginAtZero: true,
        border: { display: false },
        grid: { color: palette.gridColor },
        ticks: { precision: 0, color: palette.tickColor, font: { size: 11 } }
      },
      y: {
        stacked: true,
        border: { display: false },
        grid: { display: false },
        ticks: { color: palette.tickColor, font: { size: 11, weight: '600' } }
      }
    }
  }
})

function onCategoryArticleBarClick({ index }) {
  const cat = topCategoriesByArticles.value[index]
  if (cat?.slug) {
    router.push(`/category/${cat.slug}`)
  }
}

// 7. Category Reader Views (multi-color vertical column chart)
const CATEGORY_VIEW_COLORS = [
  '#06B6D4',
  '#3B82F6',
  '#6366F1',
  '#8B5CF6',
  '#D946EF',
  '#F43F5E',
  '#F97316',
  '#14B8A6'
]

const topCategoriesByViews = computed(() => {
  const list = data.value.category_breakdown || []
  return [...list]
    .sort((a, b) => (b.views || 0) - (a.views || 0) || (b.article_count || 0) - (a.article_count || 0))
    .slice(0, 8)
})

const categoryViewsTotal = computed(() =>
  topCategoriesByViews.value.reduce((acc, c) => acc + (c.views || 0), 0)
)

const categoryViewsChartData = computed(() => ({
  labels: topCategoriesByViews.value.map((c) => truncateLabel(c.name, 14)),
  datasets: [
    {
      label: 'Views',
      data: topCategoriesByViews.value.map((c) => c.views || 0),
      backgroundColor: topCategoriesByViews.value.map((_, i) => CATEGORY_VIEW_COLORS[i % CATEGORY_VIEW_COLORS.length]),
      borderRadius: 8,
      borderSkipped: false,
      maxBarThickness: 34
    }
  ]
}))

const categoryViewsChartOptions = computed(() => {
  const palette = chartPalette.value
  return {
    onHover: (event, elements) => {
      if (event?.native?.target) {
        event.native.target.style.cursor = elements.length ? 'pointer' : 'default'
      }
    },
    plugins: {
      legend: { display: false },
      tooltip: {
        ...baseTooltip(palette, '#8B5CF6'),
        callbacks: {
          title: (items) => {
            const idx = items[0]?.dataIndex ?? 0
            return topCategoriesByViews.value[idx]?.name || ''
          },
          label: (ctx) => {
            const cat = topCategoriesByViews.value[ctx.dataIndex]
            if (!cat) return ''
            return ` ${(cat.views || 0).toLocaleString()} views · ${cat.article_count || 0} articles`
          }
        }
      }
    },
    scales: {
      x: {
        border: { display: false },
        grid: { display: false },
        ticks: { color: palette.tickColor, font: { size: 10, weight: '600' }, maxRotation: 30, minRotation: 0 }
      },
      y: {
        beginAtZero: true,
        border: { display: false },
        grid: { color: palette.gridColor },
        ticks: { precision: 0, color: palette.tickColor, font: { size: 11 } }
      }
    }
  }
})

function onCategoryViewsBarClick({ index }) {
  const cat = topCategoriesByViews.value[index]
  if (cat?.slug) {
    router.push(`/category/${cat.slug}`)
  }
}

// 8. Most Viewed Guides (ranked horizontal multi-color bar chart)
const TOP_ARTICLE_COLORS = [
  '#0EA5E9',
  '#3B82F6',
  '#6366F1',
  '#8B5CF6',
  '#A855F7',
  '#D946EF',
  '#EC4899'
]

const topArticles = computed(() => (data.value.top_articles || []).slice(0, 7))

const topArticlesChartData = computed(() => ({
  labels: topArticles.value.map((a) => truncateLabel(a.title, 26)),
  datasets: [
    {
      label: 'Views',
      data: topArticles.value.map((a) => a.view_count || 0),
      backgroundColor: topArticles.value.map((_, i) => TOP_ARTICLE_COLORS[i % TOP_ARTICLE_COLORS.length]),
      borderRadius: 6,
      borderSkipped: false,
      barThickness: 18
    }
  ]
}))

const topArticlesChartOptions = computed(() => {
  const palette = chartPalette.value
  return {
    indexAxis: 'y',
    onHover: (event, elements) => {
      if (event?.native?.target) {
        event.native.target.style.cursor = elements.length ? 'pointer' : 'default'
      }
    },
    plugins: {
      legend: { display: false },
      tooltip: {
        ...baseTooltip(palette, '#0EA5E9'),
        callbacks: {
          title: (items) => {
            const idx = items[0]?.dataIndex ?? 0
            return topArticles.value[idx]?.title || ''
          },
          label: (ctx) => {
            const art = topArticles.value[ctx.dataIndex]
            if (!art) return ''
            return ` ${(art.view_count || 0).toLocaleString()} views · ${art.category_name} (${art.audience})`
          }
        }
      }
    },
    scales: {
      x: {
        beginAtZero: true,
        border: { display: false },
        grid: { color: palette.gridColor },
        ticks: { precision: 0, color: palette.tickColor, font: { size: 11 } }
      },
      y: {
        border: { display: false },
        grid: { display: false },
        ticks: { color: palette.tickColor, font: { size: 11, weight: '600' } }
      }
    }
  }
})

function onTopArticleBarClick({ index }) {
  const art = topArticles.value[index]
  if (art?.slug) {
    router.push(`/docs/${art.slug}`)
  }
}

// 9. Reader Rating Distribution (5-tier sentiment vertical bar chart)
const ratingsChartData = computed(() => {
  const dist = data.value.feedback?.rating_distribution || {}
  const stars = ['5', '4', '3', '2', '1']
  return {
    labels: stars.map((s) => `${s} ★`),
    datasets: [
      {
        label: 'Ratings',
        data: stars.map((s) => dist[s] || 0),
        backgroundColor: ['#10B981', '#14B8A6', '#F59E0B', '#F97316', '#F43F5E'],
        borderRadius: 8,
        borderSkipped: false,
        maxBarThickness: 38
      }
    ]
  }
})

const ratingsChartOptions = computed(() => {
  const palette = chartPalette.value
  return {
    plugins: {
      legend: { display: false },
      tooltip: {
        ...baseTooltip(palette, '#F59E0B'),
        callbacks: {
          label: (ctx) => ` ${ctx.parsed.y} rating${ctx.parsed.y === 1 ? '' : 's'}`
        }
      }
    },
    scales: {
      x: {
        border: { display: false },
        grid: { display: false },
        ticks: { color: palette.tickColor, font: { size: 12, weight: '700' } }
      },
      y: {
        beginAtZero: true,
        border: { display: false },
        grid: { color: palette.gridColor },
        ticks: { precision: 0, color: palette.tickColor, font: { size: 11 } }
      }
    }
  }
})

const maxZeroHits = computed(() => {
  const rows = data.value.zero_result_searches || []
  return rows.reduce((max, r) => Math.max(max, r.hits || 0), 1)
})

async function loadContentHealth() {
  try {
    contentHealth.value = await apiRequest('/api/v1/studio/content-health?limit=12')
  } catch {
    contentHealth.value = null
  }
}

async function markHealthItemReviewed(item) {
  const targetId = item.article_id ?? item.id
  if (!targetId) return
  try {
    await apiRequest(`/api/v1/articles/${targetId}/mark-reviewed`, {
      method: 'POST',
      body: { next_review_days: 90 }
    })
    ui.notify(`Marked "${item.title}" reviewed`)
    await loadContentHealth()
  } catch (err) {
    ui.notify(err?.message || 'Unable to mark reviewed', 'error')
  }
}

// Gene - Dec 30, 2026: Open Studio Editor pre-populated from an unanswered search term
function draftFromZeroSearch(rawTerm) {
  const cleaned = String(rawTerm || '').trim()
  if (!cleaned) {
    router.push('/studio/editor')
    return
  }
  const isScreenCode = /^[A-Z0-9_]{3,40}$/.test(cleaned)
  const humanTitle = isScreenCode
    ? `${cleaned} User Guide`
    : cleaned.replace(/\b\w/g, (ch) => ch.toUpperCase())
  const query = { title: humanTitle, tags: cleaned.toLowerCase() }
  if (isScreenCode) {
    query.screen = cleaned
  }
  router.push({ path: '/studio/editor', query })
}

async function triageFeedback(fb, status) {
  try {
    await apiRequest(`/api/v1/studio/feedback/${fb.id}`, {
      method: 'PATCH',
      body: { status }
    })
    fb.status = status
    ui.notify(`Feedback marked ${status}`)
  } catch (err) {
    ui.notify(err?.message || 'Unable to update feedback', 'error')
  }
}

onMounted(() => {
  studio.loadAnalytics()
  loadContentHealth()
})
</script>
