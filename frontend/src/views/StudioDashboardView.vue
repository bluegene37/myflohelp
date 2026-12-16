<!-- Gene - Dec 12, 2026: Staff Authoring Studio overview dashboard with KPIs, feedback, and unanswered queries -->
<!-- Gene - Dec, 16, 2026: Added interactive Chart.js analytics charts, dark mode support, and time window controls -->
<template>
  <div class="space-y-6">
    <!-- Header -->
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

    <!-- Previous plain KPI & two-list layout kept below for reference:
    <div class="grid gap-4 sm:grid-cols-2 xl:grid-cols-4"> ... Published / Triage / Media / Reader Rating ... </div>
    <div class="grid gap-6 lg:grid-cols-2"> ... Recent Feedback / Top Unanswered Search Queries ... </div>
    -->

    <!-- Row 1: KPI Cards -->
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

    <!-- Row 2: Activity Trend (8 cols) + Knowledge Base Mix Donut (4 cols) -->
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

    <!-- Row 3: Category Coverage + Top Articles / Rating Breakdown -->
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

    <!-- Row 4: Recent Feedback + Top Unanswered Search Queries -->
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
              <span class="font-mono font-semibold text-[#10221B] dark:text-[#EDF5F0]">"{{ z.query }}"</span>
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
  </div>
</template>

<script setup>
// Gene - Dec 12, 2026: Load Studio analytics metrics
// Gene - Dec, 16, 2026: Share studioStore analytics so login avoids duplicate API calls
// Gene - Dec, 16, 2026: Add interactive Chart.js datasets, color palettes, and navigation handlers
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import {
  ArrowUpRight,
  BarChart3,
  BookOpen,
  Eye,
  Image as ImageIcon,
  Inbox,
  PieChart,
  RefreshCw,
  Search,
  Star,
  TrendingUp
} from 'lucide-vue-next'
import StudioChart from '@/components/studio/StudioChart.vue'
import { useAuthStore } from '@/stores/auth'
import { useStudioStore } from '@/stores/studio'
import { useUiStore } from '@/stores/ui'

const router = useRouter()
const auth = useAuthStore()
const studio = useStudioStore()
const ui = useUiStore()

const data = computed(() => studio.analytics || {})
const trend = computed(() => data.value.activity_trend || {})
const isDark = computed(() => ui.dark)

const mixTab = ref('status')
const categoryMetric = ref('articles')
const rightChartTab = ref('top')

const mixTabs = [
  { key: 'status', label: 'Status' },
  { key: 'audience', label: 'Audience' },
  { key: 'type', label: 'Type' }
]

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

const maxZeroHits = computed(() => {
  const rows = data.value.zero_result_searches || []
  return rows.reduce((max, r) => Math.max(max, r.hits || 0), 1)
})

onMounted(() => {
  studio.loadAnalytics()
})
</script>
