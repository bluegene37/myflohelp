<!-- Gene - Dec 26, 2026: Selectable multi-mode Broker Monitor chart panel (Traffic, Up/Down Diff, Server Uptime, Load Share, Top Apps) -->
<template>
  <section class="min-w-0 flex flex-col overflow-hidden rounded-2xl border border-[#E2EDE7] bg-white p-5 shadow-sm dark:border-[#1E332B] dark:bg-[#121F1A]">
    <!-- Top Row: Chart Mode Selector + Mode Controls -->
    <div class="flex flex-wrap items-center justify-between gap-2.5">
      <div class="flex flex-wrap items-center gap-1.5" role="tablist" aria-label="Broker chart type">
        <span
          v-if="titlePrefix"
          class="mr-1 rounded-md bg-[#ECF7F1] px-2 py-1 text-[10px] font-extrabold uppercase tracking-wider text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]"
        >
          {{ titlePrefix }}
        </span>
        <button
          v-for="tab in CHART_MODES"
          :key="tab.key"
          type="button"
          role="tab"
          :aria-selected="activeMode === tab.key"
          @click="setMode(tab.key)"
          class="inline-flex items-center gap-1.5 rounded-xl border px-2.5 py-1.5 text-xs font-semibold transition"
          :class="
            activeMode === tab.key
              ? 'border-[#0A8F5C] bg-gradient-to-r from-[#0A8F5C] to-teal-500 text-white shadow-sm'
              : 'border-[#E2EDE7] bg-[#F9FCFA] text-[#4B6359] hover:border-[#0A8F5C]/50 hover:text-[#10221B] dark:border-[#1E332B] dark:bg-[#0F1B17] dark:text-[#98B3A7] dark:hover:text-[#EDF5F0]'
          "
        >
          <component :is="tab.icon" class="h-3.5 w-3.5 shrink-0" />
          <span>{{ tab.label }}</span>
        </button>
      </div>

      <!-- Mode-specific sub-controls + time window -->
      <div class="flex flex-wrap items-center gap-2">
        <!-- Traffic sub-mode -->
        <!--
        <div
          v-if="activeMode === 'traffic'"
          class="inline-flex rounded-lg border border-[#E2EDE7] bg-[#F6FAF8] p-0.5 text-[11px] dark:border-[#1E332B] dark:bg-[#0F1B17]"
          role="group"
          aria-label="Traffic chart style"
        >
          <button
            type="button"
            @click="trafficStyle = 'stacked'"
            :class="subBtnClass(trafficStyle === 'stacked')"
            class="rounded-md px-2 py-1 font-semibold transition"
          >
            Stacked
          </button>
          <button
            type="button"
            @click="trafficStyle = 'line'"
            :class="subBtnClass(trafficStyle === 'line')"
            class="rounded-md px-2 py-1 font-semibold transition"
          >
            Lines
          </button>
        </div>
        -->
        <!-- Gene - Dec, 26, 2026: put Lines first to match the new default gradient line style -->
        <div
          v-if="activeMode === 'traffic'"
          class="inline-flex rounded-lg border border-[#E2EDE7] bg-[#F6FAF8] p-0.5 text-[11px] dark:border-[#1E332B] dark:bg-[#0F1B17]"
          role="group"
          aria-label="Traffic chart style"
        >
          <button
            type="button"
            @click="trafficStyle = 'line'"
            :aria-pressed="trafficStyle === 'line'"
            :class="subBtnClass(trafficStyle === 'line')"
            class="rounded-md px-2 py-1 font-semibold transition"
          >
            Lines
          </button>
          <button
            type="button"
            @click="trafficStyle = 'stacked'"
            :aria-pressed="trafficStyle === 'stacked'"
            :class="subBtnClass(trafficStyle === 'stacked')"
            class="rounded-md px-2 py-1 font-semibold transition"
          >
            Stacked
          </button>
        </div>

        <!-- Diff sub-mode -->
        <div
          v-else-if="activeMode === 'diff'"
          class="inline-flex rounded-lg border border-[#E2EDE7] bg-[#F6FAF8] p-0.5 text-[11px] dark:border-[#1E332B] dark:bg-[#0F1B17]"
          role="group"
          aria-label="Diff chart comparison mode"
        >
          <button
            type="button"
            @click="diffStyle = 'minute'"
            :class="subBtnClass(diffStyle === 'minute')"
            class="rounded-md px-2 py-1 font-semibold transition"
          >
            Minute &Delta;
          </button>
          <button
            type="button"
            @click="diffStyle = 'period'"
            :class="subBtnClass(diffStyle === 'period')"
            class="rounded-md px-2 py-1 font-semibold transition"
          >
            This Hr vs Prev Hr
          </button>
        </div>

        <!-- Uptime sub-mode -->
        <div
          v-else-if="activeMode === 'uptime'"
          class="inline-flex rounded-lg border border-[#E2EDE7] bg-[#F6FAF8] p-0.5 text-[11px] dark:border-[#1E332B] dark:bg-[#0F1B17]"
          role="group"
          aria-label="Server uptime visualization"
        >
          <button
            type="button"
            @click="uptimeStyle = 'heartbeat'"
            :class="subBtnClass(uptimeStyle === 'heartbeat')"
            class="rounded-md px-2 py-1 font-semibold transition"
          >
            Heartbeat
          </button>
          <button
            type="button"
            @click="uptimeStyle = 'bars'"
            :class="subBtnClass(uptimeStyle === 'bars')"
            class="rounded-md px-2 py-1 font-semibold transition"
          >
            Active %
          </button>
        </div>

        <!-- Load sub-mode -->
        <div
          v-else-if="activeMode === 'load'"
          class="inline-flex rounded-lg border border-[#E2EDE7] bg-[#F6FAF8] p-0.5 text-[11px] dark:border-[#1E332B] dark:bg-[#0F1B17]"
          role="group"
          aria-label="Load comparison style"
        >
          <button
            type="button"
            @click="loadStyle = 'grouped'"
            :class="subBtnClass(loadStyle === 'grouped')"
            class="rounded-md px-2 py-1 font-semibold transition"
          >
            Now / Avg / Peak
          </button>
          <button
            type="button"
            @click="loadStyle = 'share'"
            :class="subBtnClass(loadStyle === 'share')"
            class="rounded-md px-2 py-1 font-semibold transition"
          >
            Fleet Share
          </button>
        </div>

        <!-- Apps sub-mode -->
        <div
          v-else-if="activeMode === 'apps'"
          class="inline-flex rounded-lg border border-[#E2EDE7] bg-[#F6FAF8] p-0.5 text-[11px] dark:border-[#1E332B] dark:bg-[#0F1B17]"
          role="group"
          aria-label="Apps chart metric"
        >
          <button
            type="button"
            @click="appsStyle = 'volume'"
            :class="subBtnClass(appsStyle === 'volume')"
            class="rounded-md px-2 py-1 font-semibold transition"
          >
            Busiest Apps
          </button>
          <button
            type="button"
            @click="appsStyle = 'slowest'"
            :class="subBtnClass(appsStyle === 'slowest')"
            class="rounded-md px-2 py-1 font-semibold transition"
          >
            Slowest Requests
          </button>
        </div>

        <!-- Time Window Selector (for time-based charts) -->
        <div
          v-if="showWindowPicker"
          class="inline-flex rounded-lg border border-[#E2EDE7] bg-[#F6FAF8] p-0.5 text-[11px] dark:border-[#1E332B] dark:bg-[#0F1B17]"
          role="group"
          aria-label="Time window"
        >
          <button
            v-for="win in [30, 60, 120]"
            :key="win"
            type="button"
            @click="setWindow(win)"
            :class="
              localWindowMin === win
                ? 'bg-[#0A8F5C] text-white shadow-sm'
                : 'text-[#4B6359] hover:text-[#10221B] dark:text-[#98B3A7] dark:hover:text-[#EDF5F0]'
            "
            class="rounded-md px-2 py-1 font-semibold tabular-nums transition"
          >
            {{ win === 120 ? '2h' : `${win}m` }}
          </button>
        </div>
      </div>
    </div>

    <!-- Context Subtitle & Callout Pills -->
    <div class="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs">
      <p class="text-[#4B6359] dark:text-[#98B3A7] tabular-nums">
        <template v-if="activeMode === 'traffic'">
          <strong class="font-semibold text-[#10221B] dark:text-[#EDF5F0]">{{ windowStats.totalRequests.toLocaleString() }}</strong>
          requests over last {{ windowLabel }} &bull; Peak {{ windowStats.peakRpm }}/min &bull; Avg {{ windowStats.avgRpm }}/min
        </template>
        <template v-else-if="activeMode === 'diff' && diffStyle === 'minute'">
          Minute-over-minute surge (<span class="font-semibold text-emerald-600 dark:text-emerald-400">green up</span>)
          and drop (<span class="font-semibold text-rose-600 dark:text-rose-400">red down</span>) across {{ scopeLabel }}
        </template>
        <template v-else-if="activeMode === 'diff' && diffStyle === 'period'">
          Comparing latest {{ periodDiffStats.span }}m vs previous {{ periodDiffStats.span }}m across {{ scopeLabel }}
        </template>
        <template v-else-if="activeMode === 'uptime'">
          Per-minute activity heartbeat and silence detection over last {{ windowLabel }} ({{ scopeLabel }})
        </template>
        <template v-else-if="activeMode === 'load'">
          {{ loadStyle === 'grouped' ? 'Live RPM vs 2h average and peak capacity per host' : 'Total 2h request share across selected hosts' }}
        </template>
        <template v-else-if="activeMode === 'apps'">
          {{ appsStyle === 'volume' ? 'Click any app bar to filter the request workspace' : 'Click any slow request bar to inspect details & SQL' }}
        </template>
      </p>

      <!-- Diff Callout Badges -->
      <div v-if="activeMode === 'diff'" class="flex flex-wrap items-center gap-1.5 text-[11px] font-bold tabular-nums">
        <template v-if="diffStyle === 'minute'">
          <span class="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300">
            <TrendingUp class="h-3 w-3" />
            Max +{{ minuteDiffStats.maxUp }} ({{ minuteDiffStats.maxUpAt || '—' }})
          </span>
          <span class="inline-flex items-center gap-1 rounded-full bg-rose-50 px-2 py-0.5 text-rose-700 dark:bg-rose-950/60 dark:text-rose-300">
            <TrendingDown class="h-3 w-3" />
            Max {{ minuteDiffStats.maxDown }} ({{ minuteDiffStats.maxDownAt || '—' }})
          </span>
          <span class="rounded-full bg-[#F2F7F4] px-2 py-0.5 text-[#4B6359] dark:bg-[#172821] dark:text-[#98B3A7]">
            {{ minuteDiffStats.upCount }} up / {{ minuteDiffStats.downCount }} down
          </span>
        </template>
        <template v-else>
          <span
            class="inline-flex items-center gap-1 rounded-full px-2 py-0.5"
            :class="
              periodDiffStats.netDiff >= 0
                ? 'bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300'
                : 'bg-rose-50 text-rose-700 dark:bg-rose-950/60 dark:text-rose-300'
            "
          >
            <TrendingUp v-if="periodDiffStats.netDiff >= 0" class="h-3 w-3" />
            <TrendingDown v-else class="h-3 w-3" />
            Net {{ periodDiffStats.netDiff >= 0 ? '+' : '' }}{{ periodDiffStats.netPct }}%
            ({{ periodDiffStats.netDiff >= 0 ? '+' : '' }}{{ periodDiffStats.netDiff.toLocaleString() }})
          </span>
          <span class="rounded-full bg-[#F2F7F4] px-2 py-0.5 text-[#4B6359] dark:bg-[#172821] dark:text-[#98B3A7]">
            Now {{ periodDiffStats.currTotal.toLocaleString() }} vs Prev {{ periodDiffStats.prevTotal.toLocaleString() }}
          </span>
        </template>
      </div>
    </div>

    <!-- VISUALIZATION CANVAS AREA -->
    <div class="mt-4 flex-1 min-w-0">
      <!-- 1. TRAFFIC TREND -->
      <template v-if="activeMode === 'traffic'">
        <StudioChart
          v-if="trafficChartData.labels.length > 0 && trafficChartData.datasets.length > 0"
          :key="`traffic-${trafficStyle}`"
          type="line"
          :data="trafficChartData"
          :options="trafficChartOptions"
          :height-class="chartHeightClass"
          aria-label="Broker requests per minute by server"
        />
        <div v-else :class="emptyBoxClass">
          No per-minute traffic points available for the selected servers.
        </div>
      </template>

      <!-- 2. UP / DOWN DIFF (DELTA) -->
      <template v-else-if="activeMode === 'diff'">
        <StudioChart
          v-if="diffChartData.labels.length > 0"
          :key="`diff-${diffStyle}`"
          type="bar"
          :data="diffChartData"
          :options="diffChartOptions"
          :height-class="chartHeightClass"
          aria-label="Broker traffic up and down delta chart"
        />
        <div v-else :class="emptyBoxClass">
          Need at least 2 minutes of traffic data to render the Up / Down Diff chart.
        </div>
      </template>

      <!-- 3A. SERVER UP & DOWN HEARTBEAT TIMELINE -->
      <template v-else-if="activeMode === 'uptime' && uptimeStyle === 'heartbeat'">
        <div v-if="uptimeRows.length === 0" :class="emptyBoxClass">
          No server traffic series available for the selected hosts.
        </div>
        <div v-else class="space-y-3">
          <!-- Legend + Hover Inspector Bar -->
          <div class="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#E2EDE7] bg-[#F6FAF8] px-3 py-2 text-[11px] dark:border-[#1E332B] dark:bg-[#0E1915]">
            <div v-if="hoveredBeat" class="flex flex-wrap items-center gap-2 font-semibold tabular-nums text-[#10221B] dark:text-[#EDF5F0]">
              <span class="inline-block h-2 w-2 rounded-full" :style="{ backgroundColor: serverColor(hoveredBeat.server) }"></span>
              <span>{{ hoveredBeat.server }}</span>
              <span class="text-[#4B6359] dark:text-[#98B3A7]">at {{ hoveredBeat.label }}</span>
              <span
                class="rounded px-1.5 py-0.5 text-[10px] font-bold"
                :class="
                  hoveredBeat.count > 0
                    ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-950/70 dark:text-emerald-300'
                    : 'bg-rose-100 text-rose-700 dark:bg-rose-950/70 dark:text-rose-300'
                "
              >
                {{ hoveredBeat.count }} req/min ({{ hoveredBeat.count > 0 ? 'UP' : 'SILENT' }})
              </span>
              <span
                v-if="hoveredBeat.delta !== null"
                :class="hoveredBeat.delta >= 0 ? 'text-emerald-600 dark:text-emerald-400' : 'text-rose-600 dark:text-rose-400'"
              >
                {{ hoveredBeat.delta >= 0 ? '+' : '' }}{{ hoveredBeat.delta }} vs prev
              </span>
            </div>
            <div v-else class="text-[#4B6359] dark:text-[#98B3A7]">
              Hover any minute block to inspect exact req/min &amp; up/down change
            </div>

            <div class="flex items-center gap-3 text-[10px] font-semibold text-[#4B6359] dark:text-[#98B3A7]">
              <span class="inline-flex items-center gap-1"><span class="h-2.5 w-2.5 rounded-sm bg-[#0A8F5C]"></span>Active</span>
              <span class="inline-flex items-center gap-1"><span class="h-2.5 w-2.5 rounded-sm bg-amber-400"></span>Low Dip</span>
              <span class="inline-flex items-center gap-1"><span class="h-2.5 w-2.5 rounded-sm bg-rose-400/55 dark:bg-rose-500/45"></span>Silent (0)</span>
            </div>
          </div>

          <!-- Heartbeat Rows -->
          <div class="space-y-2 max-h-[260px] overflow-y-auto pr-1" @mouseleave="hoveredBeat = null">
            <div
              v-for="row in uptimeRows"
              :key="row.server_name"
              class="rounded-xl border border-[#E2EDE7] bg-[#F9FCFA] px-3 py-2.5 transition hover:border-[#0A8F5C]/50 dark:border-[#1E332B] dark:bg-[#0F1B17]"
            >
              <div class="flex flex-wrap items-center justify-between gap-2 text-xs">
                <button
                  type="button"
                  @click="$emit('select-server', row.server_name)"
                  class="flex items-center gap-2 text-left hover:text-[#0A8F5C] dark:hover:text-[#6AD18D]"
                >
                  <span class="h-2.5 w-2.5 rounded-full" :style="{ backgroundColor: serverColor(row.server_name) }"></span>
                  <span class="font-bold text-[#10221B] dark:text-[#EDF5F0]">{{ row.server_name }}</span>
                  <span
                    class="rounded-full px-1.5 py-0.5 text-[9px] font-extrabold uppercase tracking-wider"
                    :class="row.badgeClass"
                  >
                    {{ row.badgeLabel }}
                  </span>
                </button>

                <div class="flex flex-wrap items-center gap-2 text-[11px] tabular-nums">
                  <span
                    v-if="row.trend_pct !== 0"
                    class="inline-flex items-center gap-0.5 font-bold"
                    :class="row.trend_pct > 0 ? 'text-emerald-600 dark:text-emerald-400' : 'text-rose-600 dark:text-rose-400'"
                    title="Recent 15m vs previous 15m trend"
                  >
                    <TrendingUp v-if="row.trend_pct > 0" class="h-3 w-3" />
                    <TrendingDown v-else class="h-3 w-3" />
                    {{ row.trend_pct > 0 ? '+' : '' }}{{ row.trend_pct }}%
                  </span>
                  <span class="font-bold text-[#10221B] dark:text-[#EDF5F0]">{{ row.windowUptimePct }}% active</span>
                  <span class="text-[#4B6359] dark:text-[#98B3A7]">
                    {{ row.silent_minutes_trailing > 0 ? `Silent ${row.silent_minutes_trailing}m` : `${row.latest_rpm}/min now` }}
                  </span>
                </div>
              </div>

              <!-- Minute-by-Minute Heartbeat Bars -->
              <div class="mt-2 flex items-end gap-[2px] h-7 w-full">
                <div
                  v-for="(bar, bIdx) in row.bars"
                  :key="`${row.server_name}-${bIdx}`"
                  @mouseenter="hoveredBeat = bar"
                  :title="`${row.server_name} • ${bar.label} • ${bar.count} req/min`"
                  class="flex-1 min-w-[2px] rounded-[2px] transition-opacity hover:opacity-100"
                  :class="bar.colorClass"
                  :style="{ height: `${bar.heightPct}%` }"
                ></div>
              </div>
            </div>
          </div>

          <!-- Axis Endpoints -->
          <div class="flex items-center justify-between px-1 text-[10px] font-semibold tabular-nums text-[#4B6359] dark:text-[#98B3A7]">
            <span>{{ slicedTraffic.minutes.length > 0 ? formatMinuteLabel(slicedTraffic.minutes[0]) : '' }}</span>
            <span>{{ slicedTraffic.minutes.length }} minute blocks</span>
            <span>{{ slicedTraffic.minutes.length > 0 ? formatMinuteLabel(slicedTraffic.minutes[slicedTraffic.minutes.length - 1]) : 'Now' }}</span>
          </div>
        </div>
      </template>

      <!-- 3B. SERVER ACTIVE % HORIZONTAL BAR CHART -->
      <template v-else-if="activeMode === 'uptime' && uptimeStyle === 'bars'">
        <StudioChart
          v-if="uptimeBarData.labels.length > 0"
          key="uptime-bars"
          type="bar"
          :data="uptimeBarData"
          :options="uptimeBarOptions"
          :height-class="chartHeightClass"
          aria-label="Server active percentage chart"
          @element-click="handleUptimeBarClick"
        />
        <div v-else :class="emptyBoxClass">No server activity metrics available.</div>
      </template>

      <!-- 4A. LOAD BALANCE: NOW VS AVG VS PEAK -->
      <template v-else-if="activeMode === 'load' && loadStyle === 'grouped'">
        <StudioChart
          v-if="loadGroupedData.labels.length > 0"
          key="load-grouped"
          type="bar"
          :data="loadGroupedData"
          :options="loadGroupedOptions"
          :height-class="chartHeightClass"
          aria-label="Server current vs average vs peak requests per minute"
          @element-click="handleLoadBarClick"
        />
        <div v-else :class="emptyBoxClass">No server load metrics available.</div>
      </template>

      <!-- 4B. LOAD BALANCE: FLEET SHARE DOUGHNUT -->
      <template v-else-if="activeMode === 'load' && loadStyle === 'share'">
        <div v-if="loadShareItems.length === 0" :class="emptyBoxClass">
          No fleet traffic share available for the selected servers.
        </div>
        <div v-else class="grid items-center gap-4 md:grid-cols-12">
          <div class="md:col-span-5 relative">
            <StudioChart
              key="load-share"
              type="doughnut"
              :data="loadShareChartData"
              :options="loadShareChartOptions"
              height-class="h-60"
              aria-label="Server fleet request share doughnut"
            />
            <div class="pointer-events-none absolute inset-0 flex flex-col items-center justify-center text-center">
              <span class="text-xl font-extrabold tabular-nums text-[#10221B] dark:text-[#EDF5F0]">
                {{ loadShareTotal.toLocaleString() }}
              </span>
              <span class="text-[10px] font-semibold uppercase tracking-wider text-[#4B6359] dark:text-[#98B3A7]">
                Total Reqs
              </span>
            </div>
          </div>

          <div class="md:col-span-7 space-y-1.5 max-h-60 overflow-y-auto pr-1">
            <button
              v-for="item in loadShareItems"
              :key="item.server_name"
              type="button"
              @click="$emit('select-server', item.server_name)"
              class="flex w-full items-center justify-between gap-2 rounded-xl border border-[#E2EDE7] bg-[#F9FCFA] px-3 py-2 text-left text-xs transition hover:border-[#0A8F5C]/50 dark:border-[#1E332B] dark:bg-[#0F1B17]"
            >
              <div class="flex items-center gap-2 min-w-0">
                <span class="h-2.5 w-2.5 shrink-0 rounded-full" :style="{ backgroundColor: item.color }"></span>
                <span class="truncate font-bold text-[#10221B] dark:text-[#EDF5F0]">{{ item.server_name }}</span>
              </div>
              <div class="flex items-center gap-3 shrink-0 tabular-nums">
                <span class="text-[#4B6359] dark:text-[#98B3A7]">{{ item.total.toLocaleString() }}</span>
                <span class="w-12 text-right font-extrabold text-[#10221B] dark:text-[#EDF5F0]">{{ item.pct }}%</span>
              </div>
            </button>
          </div>
        </div>
      </template>

      <!-- 5. TOP APPS & SLOWEST REQUESTS -->
      <template v-else-if="activeMode === 'apps'">
        <StudioChart
          v-if="appsChartData.labels.length > 0"
          :key="`apps-${appsStyle}`"
          type="bar"
          :data="appsChartData"
          :options="appsChartOptions"
          :height-class="chartHeightClass"
          :aria-label="appsStyle === 'volume' ? 'Top active applications chart' : 'Slowest broker requests chart'"
          @element-click="handleAppsBarClick"
        />
        <div v-else :class="emptyBoxClass">
          {{ appsStyle === 'volume' ? 'No application requests found for the selected servers.' : 'No timed requests found for the selected servers.' }}
        </div>
      </template>
    </div>

    <!-- Gene - Dec 26, 2026: Bottom chart footer with 24 hr / 12 hr time axis option -->
    <div
      v-if="showTimeFormatToggle"
      class="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-[#E2EDE7]/80 pt-2.5 text-[11px] dark:border-[#1E332B]"
    >
      <span class="inline-flex items-center gap-1.5 text-[#4B6359] dark:text-[#98B3A7] tabular-nums">
        <Clock class="h-3.5 w-3.5 shrink-0 text-[#0A8F5C] dark:text-[#52B667]" />
        <span v-if="timeRangeLabel">{{ timeRangeLabel }}</span>
        <span v-else>Time axis</span>
      </span>

      <div class="inline-flex items-center gap-1.5">
        <span class="text-[10px] font-semibold uppercase tracking-wider text-[#4B6359] dark:text-[#98B3A7]">
          Time
        </span>
        <div
          class="inline-flex rounded-lg border border-[#E2EDE7] bg-[#F6FAF8] p-0.5 text-[11px] dark:border-[#1E332B] dark:bg-[#0F1B17]"
          role="group"
          aria-label="Chart time format"
        >
          <button
            type="button"
            @click="setTimeFormat('24h')"
            :aria-pressed="localTimeFormat === '24h'"
            :class="
              localTimeFormat === '24h'
                ? 'bg-[#0A8F5C] text-white shadow-sm'
                : 'text-[#4B6359] hover:text-[#10221B] dark:text-[#98B3A7] dark:hover:text-[#EDF5F0]'
            "
            class="rounded-md px-2 py-0.5 font-semibold tabular-nums transition"
          >
            24 hr
          </button>
          <button
            type="button"
            @click="setTimeFormat('12h')"
            :aria-pressed="localTimeFormat === '12h'"
            :class="
              localTimeFormat === '12h'
                ? 'bg-[#0A8F5C] text-white shadow-sm'
                : 'text-[#4B6359] hover:text-[#10221B] dark:text-[#98B3A7] dark:hover:text-[#EDF5F0]'
            "
            class="rounded-md px-2 py-0.5 font-semibold tabular-nums transition"
          >
            12 hr
          </button>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup>
// Gene - Dec 26, 2026: Multi-mode Broker Monitor chart component with Up/Down Diff, Heartbeat Uptime, Load Share, and Top Apps
import { computed, ref, watch } from 'vue'
import {
  Activity,
  BarChart3,
  Clock,
  GitCompareArrows,
  HeartPulse,
  PieChart,
  TrendingDown,
  TrendingUp
} from 'lucide-vue-next'
import StudioChart from '@/components/studio/StudioChart.vue'
import { useUiStore } from '@/stores/ui'

const props = defineProps({
  snapshot: { type: Object, required: true },
  selectedServers: { type: Array, default: () => [] },
  serverColorMap: { type: Object, default: () => ({}) },
  modelValue: { type: String, default: '' },
  initialMode: { type: String, default: 'traffic' },
  windowMin: { type: Number, default: 120 },
  // Gene - Dec 26, 2026: Optional 12h (AM/PM) or 24h clock format for time-axis charts
  timeFormat: { type: String, default: '24h' },
  compact: { type: Boolean, default: false },
  titlePrefix: { type: String, default: '' }
})

const emit = defineEmits(['update:modelValue', 'update:windowMin', 'update:timeFormat', 'select-server', 'select-app', 'inspect-request'])

const ui = useUiStore()

const CHART_MODES = [
  { key: 'traffic', label: 'Traffic', icon: Activity },
  { key: 'diff', label: 'Up / Down Diff', icon: GitCompareArrows },
  { key: 'uptime', label: 'Server Uptime', icon: HeartPulse },
  { key: 'load', label: 'Load Share', icon: PieChart },
  { key: 'apps', label: 'Top Apps', icon: BarChart3 }
]

const internalMode = ref(props.modelValue || props.initialMode || 'traffic')
const localWindowMin = ref(props.windowMin || 120)
// Gene - Dec 26, 2026: Track 24h vs 12h clock formatting for bottom time-axis labels
const localTimeFormat = ref(props.timeFormat === '12h' ? '12h' : '24h')

// const trafficStyle = ref('stacked') // 'stacked' | 'line'
// Gene - Dec, 26, 2026: default traffic chart to gradient lines instead of full stacked fill
const trafficStyle = ref('line') // 'line' | 'stacked'
const diffStyle = ref('minute') // 'minute' | 'period'
const uptimeStyle = ref('heartbeat') // 'heartbeat' | 'bars'
const loadStyle = ref('grouped') // 'grouped' | 'share'
const appsStyle = ref('volume') // 'volume' | 'slowest'
const hoveredBeat = ref(null)

watch(
  () => props.modelValue,
  (val) => {
    if (val) internalMode.value = val
  }
)

watch(
  () => props.windowMin,
  (val) => {
    if (val) localWindowMin.value = val
  }
)

watch(
  () => props.timeFormat,
  (val) => {
    if (val === '12h' || val === '24h') {
      localTimeFormat.value = val
    }
  }
)

const activeMode = computed(() => internalMode.value)
const chartHeightClass = computed(() => (props.compact ? 'h-64' : 'h-72'))
const emptyBoxClass = computed(
  () =>
    `flex ${chartHeightClass.value} items-center justify-center rounded-xl border border-dashed border-[#DCEAE2] px-4 text-center text-xs text-[#4B6359] dark:border-[#1E332B] dark:text-[#98B3A7]`
)

const showWindowPicker = computed(
  () =>
    activeMode.value === 'traffic' ||
    (activeMode.value === 'diff' && diffStyle.value === 'minute') ||
    activeMode.value === 'uptime'
)

// Gene - Dec 26, 2026: Show 24 hr / 12 hr option at the bottom of time-axis charts
const showTimeFormatToggle = computed(
  () =>
    activeMode.value === 'traffic' ||
    activeMode.value === 'diff' ||
    (activeMode.value === 'uptime' && uptimeStyle.value === 'heartbeat')
)

const windowLabel = computed(() => (localWindowMin.value === 120 ? '2 hours' : `${localWindowMin.value} min`))

function setMode(mode) {
  internalMode.value = mode
  hoveredBeat.value = null
  emit('update:modelValue', mode)
}

function setWindow(win) {
  localWindowMin.value = win
  emit('update:windowMin', win)
}

// Gene - Dec 26, 2026: Toggle chart time labels between 24-hour and 12-hour AM/PM clock
function setTimeFormat(fmt) {
  const normalized = fmt === '12h' ? '12h' : '24h'
  localTimeFormat.value = normalized
  hoveredBeat.value = null
  emit('update:timeFormat', normalized)
}

function subBtnClass(active) {
  return active
    ? 'bg-white text-[#10221B] shadow-sm dark:bg-[#1A2D26] dark:text-[#EDF5F0]'
    : 'text-[#4B6359] hover:text-[#10221B] dark:text-[#98B3A7] dark:hover:text-[#EDF5F0]'
}

function serverColor(name) {
  return props.serverColorMap?.[name] || '#0A8F5C'
}

function hexToRgba(hex, alpha) {
  const clean = String(hex || '#0A8F5C').replace('#', '')
  const r = parseInt(clean.slice(0, 2), 16)
  const g = parseInt(clean.slice(2, 4), 16)
  const b = parseInt(clean.slice(4, 6), 16)
  return `rgba(${r}, ${g}, ${b}, ${alpha})`
}

// Gene - Dec, 26, 2026: vertical area gradient for traffic lines, matching the dashboard trend chart
function makeVerticalGradient(ctx, topColor, bottomColor) {
  const { chartArea, ctx: canvasCtx } = ctx?.chart || {}
  if (!chartArea || !canvasCtx) return topColor
  const grad = canvasCtx.createLinearGradient(0, chartArea.top, 0, chartArea.bottom)
  grad.addColorStop(0, topColor)
  grad.addColorStop(1, bottomColor)
  return grad
}

// Gene - Dec 26, 2026: Format minute timestamp in either 24h (HH:MM) or 12h (h:MM AM/PM) clock
function formatMinuteLabel(isoStr) {
  const s = String(isoStr || '')
  const tIdx = s.indexOf('T')
  const hhmm = tIdx !== -1 && s.length >= tIdx + 6 ? s.slice(tIdx + 1, tIdx + 6) : s.slice(-5)
  if (localTimeFormat.value !== '12h') return hhmm
  const match = /^(\d{1,2}):(\d{2})$/.exec(hhmm)
  if (!match) return hhmm
  const hour24 = Number(match[1])
  const mins = match[2]
  if (!Number.isFinite(hour24) || hour24 < 0 || hour24 > 23) return hhmm
  const period = hour24 >= 12 ? 'PM' : 'AM'
  const hour12 = hour24 % 12 === 0 ? 12 : hour24 % 12
  return `${hour12}:${mins} ${period}`
}

// Selected server scope
const selectedSet = computed(() => new Set(props.selectedServers || []))

const scopedSeriesFull = computed(() => {
  const raw = props.snapshot?.traffic?.series || []
  if (selectedSet.value.size === 0) return raw
  return raw.filter((s) => selectedSet.value.has(s.server_name))
})

const scopedServers = computed(() => {
  const raw = props.snapshot?.servers || []
  if (selectedSet.value.size === 0) return raw
  return raw.filter((s) => selectedSet.value.has(s.server_name))
})

const scopeLabel = computed(() => {
  const count = scopedServers.value.length
  const total = (props.snapshot?.servers || []).length
  if (selectedSet.value.size === 0 || count === total) return `all ${total} servers`
  if (count === 1) return scopedServers.value[0]?.server_name || '1 server'
  return `${count} selected servers`
})

const slicedTraffic = computed(() => {
  const minutes = props.snapshot?.traffic?.minutes || []
  const sliceCount = Math.min(minutes.length, localWindowMin.value)
  const startIdx = Math.max(0, minutes.length - sliceCount)
  return {
    minutes: minutes.slice(startIdx),
    series: scopedSeriesFull.value.map((s) => ({
      ...s,
      counts: (s.counts || []).slice(startIdx)
    }))
  }
})

const windowTotals = computed(() => {
  const { minutes, series } = slicedTraffic.value
  const totals = new Array(minutes.length).fill(0)
  for (const s of series) {
    s.counts.forEach((v, i) => {
      totals[i] += Number(v || 0)
    })
  }
  return totals
})

const windowStats = computed(() => {
  const totals = windowTotals.value
  const totalRequests = totals.reduce((acc, v) => acc + v, 0)
  const peakRpm = totals.length > 0 ? Math.max(...totals) : 0
  const avgRpm = totals.length > 0 ? Number((totalRequests / totals.length).toFixed(1)) : 0
  return { totalRequests, peakRpm, avgRpm }
})

// 1. TRAFFIC TREND CHART
/*
const trafficChartData = computed(() => {
  const { minutes, series } = slicedTraffic.value
  const isStacked = trafficStyle.value === 'stacked'
  return {
    labels: minutes.map((m) => formatMinuteLabel(m)),
    datasets: series.map((s) => {
      const color = serverColor(s.server_name)
      return {
        label: s.server_name,
        data: s.counts,
        borderColor: color,
        backgroundColor: isStacked ? hexToRgba(color, 0.55) : hexToRgba(color, 0.12),
        borderWidth: isStacked ? 1.5 : 2,
        fill: isStacked,
        tension: 0.28,
        pointRadius: 0,
        pointHoverRadius: 4,
        pointHitRadius: 10
      }
    })
  }
})
*/
// Gene - Dec, 26, 2026: give Lines mode the same vertical gradient fade used on the dashboard trend chart
const trafficChartData = computed(() => {
  const { minutes, series } = slicedTraffic.value
  const isStacked = trafficStyle.value === 'stacked'
  return {
    labels: minutes.map((m) => formatMinuteLabel(m)),
    datasets: series.map((s) => {
      const color = serverColor(s.server_name)
      return {
        label: s.server_name,
        data: s.counts,
        borderColor: color,
        backgroundColor: isStacked
          ? hexToRgba(color, 0.55)
          : (ctx) => makeVerticalGradient(ctx, hexToRgba(color, 0.28), hexToRgba(color, 0.0)),
        borderWidth: isStacked ? 1.5 : 2.25,
        fill: true,
        tension: isStacked ? 0.28 : 0.36,
        pointRadius: 0,
        pointHoverRadius: 5,
        pointBackgroundColor: color,
        pointHitRadius: 10
      }
    })
  }
})

const trafficChartOptions = computed(() => {
  const isDark = ui.dark
  const isStacked = trafficStyle.value === 'stacked'
  const gridColor = isDark ? 'rgba(152, 179, 167, 0.12)' : 'rgba(16, 34, 27, 0.07)'
  const tickColor = isDark ? '#98B3A7' : '#4B6359'
  return {
    interaction: { mode: 'index', intersect: false },
    animation: { duration: 220 },
    plugins: {
      legend: { display: false },
      tooltip: {
        backgroundColor: isDark ? '#0B1411' : '#10221B',
        titleColor: '#EDF5F0',
        bodyColor: '#D8EBE0',
        borderColor: '#0A8F5C',
        borderWidth: 1,
        padding: 10,
        callbacks: {
          footer(items) {
            if (!items || items.length <= 1) return ''
            const total = items.reduce((acc, item) => acc + Number(item.parsed?.y || 0), 0)
            return `Total: ${total} req/min`
          }
        }
      }
    },
    scales: {
      x: {
        grid: { display: false },
        ticks: { color: tickColor, maxTicksLimit: 10, autoSkip: true, font: { size: 11 } }
      },
      y: {
        stacked: isStacked,
        beginAtZero: true,
        grid: { color: gridColor },
        ticks: { color: tickColor, precision: 0, font: { size: 11 } }
      }
    }
  }
})

// 2. UP / DOWN DIFF CHART (Minute Δ & This Hr vs Prev Hr)
const minuteDiffSeries = computed(() => {
  const { minutes, series } = slicedTraffic.value
  const totals = windowTotals.value
  if (minutes.length < 2) return []
  const out = []
  for (let i = 1; i < minutes.length; i++) {
    const curr = totals[i]
    const prev = totals[i - 1]
    const delta = curr - prev
    const movers = series
      .map((s) => ({ name: s.server_name, d: Number(s.counts[i] || 0) - Number(s.counts[i - 1] || 0) }))
      .filter((m) => m.d !== 0)
      .sort((a, b) => Math.abs(b.d) - Math.abs(a.d))
      .slice(0, 3)
    out.push({
      label: formatMinuteLabel(minutes[i]),
      curr,
      prev,
      delta,
      movers
    })
  }
  return out
})

const minuteDiffStats = computed(() => {
  let maxUp = 0
  let maxUpAt = ''
  let maxDown = 0
  let maxDownAt = ''
  let upCount = 0
  let downCount = 0
  for (const pt of minuteDiffSeries.value) {
    if (pt.delta > 0) {
      upCount += 1
      if (pt.delta > maxUp) {
        maxUp = pt.delta
        maxUpAt = pt.label
      }
    } else if (pt.delta < 0) {
      downCount += 1
      if (pt.delta < maxDown) {
        maxDown = pt.delta
        maxDownAt = pt.label
      }
    }
  }
  return { maxUp, maxUpAt, maxDown, maxDownAt, upCount, downCount }
})

const periodDiffSeries = computed(() => {
  const allMinutes = props.snapshot?.traffic?.minutes || []
  const span = Math.min(60, Math.floor(allMinutes.length / 2))
  if (span < 1) return []
  const allTotals = new Array(allMinutes.length).fill(0)
  for (const s of scopedSeriesFull.value) {
    ;(s.counts || []).forEach((v, i) => {
      allTotals[i] += Number(v || 0)
    })
  }
  const currSlice = allTotals.slice(allTotals.length - span)
  const prevSlice = allTotals.slice(allTotals.length - span * 2, allTotals.length - span)
  const currMins = allMinutes.slice(allMinutes.length - span)
  const prevMins = allMinutes.slice(allMinutes.length - span * 2, allMinutes.length - span)
  return currSlice.map((curr, i) => ({
    label: formatMinuteLabel(currMins[i]),
    prevLabel: formatMinuteLabel(prevMins[i]),
    curr,
    prev: prevSlice[i],
    delta: curr - prevSlice[i]
  }))
})

const periodDiffStats = computed(() => {
  const pts = periodDiffSeries.value
  const currTotal = pts.reduce((acc, p) => acc + p.curr, 0)
  const prevTotal = pts.reduce((acc, p) => acc + p.prev, 0)
  const netDiff = currTotal - prevTotal
  const netPct = prevTotal > 0 ? Number(((netDiff / prevTotal) * 100).toFixed(1)) : currTotal > 0 ? 100 : 0
  return { span: pts.length, currTotal, prevTotal, netDiff, netPct }
})

// Gene - Dec 26, 2026: Display formatted start-to-end time span beside the bottom 24 hr / 12 hr toggle
const timeRangeLabel = computed(() => {
  if (activeMode.value === 'diff' && diffStyle.value === 'period') {
    const pts = periodDiffSeries.value
    if (pts.length === 0) return ''
    const first = pts[0].label
    const last = pts[pts.length - 1].label
    return first === last ? first : `${first} to ${last}`
  }
  const mins = slicedTraffic.value.minutes
  if (mins.length === 0) return ''
  const first = formatMinuteLabel(mins[0])
  const last = formatMinuteLabel(mins[mins.length - 1])
  return first === last ? first : `${first} to ${last}`
})

const diffChartData = computed(() => {
  const pts = diffStyle.value === 'minute' ? minuteDiffSeries.value : periodDiffSeries.value
  return {
    labels: pts.map((p) => p.label),
    datasets: [
      {
        label: diffStyle.value === 'minute' ? 'Minute Change (Δ req/min)' : 'Hour-over-Hour Change (Δ req/min)',
        data: pts.map((p) => p.delta),
        backgroundColor: pts.map((p) =>
          p.delta > 0
            ? 'rgba(10, 143, 92, 0.85)'
            : p.delta < 0
              ? 'rgba(244, 63, 94, 0.82)'
              : 'rgba(148, 163, 184, 0.4)'
        ),
        borderColor: pts.map((p) => (p.delta > 0 ? '#0A8F5C' : p.delta < 0 ? '#E11D48' : '#94A3B8')),
        borderWidth: 1,
        borderRadius: 3
      }
    ]
  }
})

const diffChartOptions = computed(() => {
  const isDark = ui.dark
  const gridColor = isDark ? 'rgba(152, 179, 167, 0.12)' : 'rgba(16, 34, 27, 0.07)'
  const zeroColor = isDark ? 'rgba(237, 245, 240, 0.35)' : 'rgba(16, 34, 27, 0.28)'
  const tickColor = isDark ? '#98B3A7' : '#4B6359'
  const mode = diffStyle.value
  const pts = mode === 'minute' ? minuteDiffSeries.value : periodDiffSeries.value

  return {
    interaction: { mode: 'index', intersect: false },
    animation: { duration: 220 },
    plugins: {
      legend: { display: false },
      tooltip: {
        backgroundColor: isDark ? '#0B1411' : '#10221B',
        titleColor: '#EDF5F0',
        bodyColor: '#D8EBE0',
        borderColor: '#0A8F5C',
        borderWidth: 1,
        padding: 10,
        callbacks: {
          label(ctx) {
            const pt = pts[ctx.dataIndex]
            if (!pt) return ''
            const sign = pt.delta > 0 ? '+' : ''
            if (mode === 'minute') {
              return `Change: ${sign}${pt.delta} req/min (${pt.curr} vs ${pt.prev} prev)`
            }
            return `Diff: ${sign}${pt.delta} req/min (${pt.curr} now vs ${pt.prev} at ${pt.prevLabel})`
          },
          afterLabel(ctx) {
            if (mode !== 'minute') return ''
            const pt = pts[ctx.dataIndex]
            if (!pt || !pt.movers || pt.movers.length === 0) return ''
            return 'Top movers: ' + pt.movers.map((m) => `${m.name} ${m.d > 0 ? '+' : ''}${m.d}`).join(', ')
          }
        }
      }
    },
    scales: {
      x: {
        grid: { display: false },
        ticks: { color: tickColor, maxTicksLimit: 10, autoSkip: true, font: { size: 11 } }
      },
      y: {
        grid: {
          color: (ctx) => (ctx.tick?.value === 0 ? zeroColor : gridColor),
          lineWidth: (ctx) => (ctx.tick?.value === 0 ? 1.5 : 1)
        },
        ticks: {
          color: tickColor,
          precision: 0,
          font: { size: 11 },
          callback: (val) => (Number(val) > 0 ? `+${val}` : `${val}`)
        }
      }
    }
  }
})

// 3. SERVER UP & DOWN (HEARTBEAT + ACTIVE %)
const serverMetaByName = computed(() => {
  const map = new Map()
  for (const s of props.snapshot?.servers || []) {
    map.set(s.server_name, s)
  }
  return map
})

const uptimeRows = computed(() => {
  const { minutes, series } = slicedTraffic.value
  return series.map((s) => {
    const meta = serverMetaByName.value.get(s.server_name) || {}
    const counts = s.counts || []
    const totalMins = counts.length
    const activeMins = counts.filter((c) => Number(c) > 0).length
    const windowUptimePct = totalMins > 0 ? Number(((activeMins / totalMins) * 100).toFixed(1)) : 0
    const maxVal = Math.max(...counts.map((c) => Number(c || 0)), 1)
    const activeAvg = activeMins > 0 ? counts.reduce((a, b) => a + Number(b || 0), 0) / activeMins : 0

    const bars = counts.map((rawVal, idx) => {
      const count = Number(rawVal || 0)
      const prevCount = idx > 0 ? Number(counts[idx - 1] || 0) : null
      const delta = prevCount !== null ? count - prevCount : null
      let colorClass = 'bg-rose-400/50 dark:bg-rose-500/40 opacity-85'
      let heightPct = 28
      if (count > 0) {
        heightPct = Math.max(36, Math.round((count / maxVal) * 100))
        if (activeAvg >= 4 && count < activeAvg * 0.25) {
          colorClass = 'bg-amber-400 dark:bg-amber-500 opacity-90'
        } else if (count >= activeAvg * 0.75) {
          colorClass = 'bg-[#0A8F5C] dark:bg-emerald-500 opacity-95'
        } else {
          colorClass = 'bg-[#52B667] dark:bg-emerald-400/80 opacity-90'
        }
      }
      return {
        server: s.server_name,
        label: formatMinuteLabel(minutes[idx]),
        count,
        delta,
        colorClass,
        heightPct
      }
    })

    const hasErrors = Number(meta.failed || 0) > 0 || Number(meta.in_use || 0) > 0
    const silentTrailing = Number(meta.silent_minutes_trailing || 0)
    let badgeLabel = 'UP'
    let badgeClass = 'bg-emerald-100 text-emerald-700 dark:bg-emerald-950/70 dark:text-emerald-300'
    if (hasErrors) {
      badgeLabel = 'ERRORS'
      badgeClass = 'bg-rose-100 text-rose-700 dark:bg-rose-950/70 dark:text-rose-300'
    } else if (silentTrailing >= 5) {
      badgeLabel = 'QUIET'
      badgeClass = 'bg-rose-50 text-rose-700 dark:bg-rose-950/60 dark:text-rose-300'
    } else if (windowUptimePct < 60) {
      badgeLabel = 'INTERMITTENT'
      badgeClass = 'bg-amber-100 text-amber-800 dark:bg-amber-950/70 dark:text-amber-300'
    }

    return {
      server_name: s.server_name,
      latest_rpm: Number(meta.latest_rpm ?? s.latest_rpm ?? 0),
      trend_pct: Number(meta.trend_pct || 0),
      silent_minutes_trailing: silentTrailing,
      activeMins,
      totalMins,
      windowUptimePct,
      badgeLabel,
      badgeClass,
      bars
    }
  })
})

const uptimeBarData = computed(() => {
  const rows = [...uptimeRows.value].sort((a, b) => b.windowUptimePct - a.windowUptimePct)
  return {
    labels: rows.map((r) => r.server_name),
    datasets: [
      {
        label: 'Active Minutes %',
        data: rows.map((r) => r.windowUptimePct),
        backgroundColor: rows.map((r) =>
          r.windowUptimePct >= 80
            ? 'rgba(10, 143, 92, 0.85)'
            : r.windowUptimePct >= 40
              ? 'rgba(245, 158, 11, 0.85)'
              : 'rgba(244, 63, 94, 0.82)'
        ),
        borderRadius: 6,
        barThickness: 18
      }
    ]
  }
})

const uptimeBarOptions = computed(() => {
  const isDark = ui.dark
  const gridColor = isDark ? 'rgba(152, 179, 167, 0.12)' : 'rgba(16, 34, 27, 0.07)'
  const tickColor = isDark ? '#98B3A7' : '#4B6359'
  const sortedRows = [...uptimeRows.value].sort((a, b) => b.windowUptimePct - a.windowUptimePct)
  return {
    indexAxis: 'y',
    animation: { duration: 220 },
    plugins: {
      legend: { display: false },
      tooltip: {
        backgroundColor: isDark ? '#0B1411' : '#10221B',
        titleColor: '#EDF5F0',
        bodyColor: '#D8EBE0',
        borderColor: '#0A8F5C',
        borderWidth: 1,
        callbacks: {
          label(ctx) {
            const row = sortedRows[ctx.dataIndex]
            if (!row) return `${ctx.parsed.x}%`
            return `Active ${row.activeMins}/${row.totalMins} min (${row.windowUptimePct}%) • Trailing silent: ${row.silent_minutes_trailing}m`
          }
        }
      }
    },
    scales: {
      x: {
        min: 0,
        max: 100,
        grid: { color: gridColor },
        ticks: { color: tickColor, callback: (v) => `${v}%`, font: { size: 11 } }
      },
      y: {
        grid: { display: false },
        ticks: { color: tickColor, font: { size: 11, weight: '600' } }
      }
    }
  }
})

function handleUptimeBarClick({ index }) {
  const sortedRows = [...uptimeRows.value].sort((a, b) => b.windowUptimePct - a.windowUptimePct)
  const hit = sortedRows[index]
  if (hit) emit('select-server', hit.server_name)
}

// 4. LOAD SHARE & CAPACITY COMPARISON
const loadGroupedData = computed(() => ({
  labels: scopedServers.value.map((s) => s.server_name),
  datasets: [
    {
      label: 'Current RPM',
      data: scopedServers.value.map((s) => Number(s.latest_rpm || 0)),
      backgroundColor: 'rgba(10, 143, 92, 0.88)',
      borderRadius: 4
    },
    {
      label: '2h Avg RPM',
      data: scopedServers.value.map((s) => Number(s.avg_rpm || 0)),
      backgroundColor: 'rgba(14, 165, 233, 0.82)',
      borderRadius: 4
    },
    {
      label: '2h Peak RPM',
      data: scopedServers.value.map((s) => Number(s.peak_rpm || 0)),
      backgroundColor: 'rgba(139, 92, 246, 0.72)',
      borderRadius: 4
    }
  ]
}))

const loadGroupedOptions = computed(() => {
  const isDark = ui.dark
  const gridColor = isDark ? 'rgba(152, 179, 167, 0.12)' : 'rgba(16, 34, 27, 0.07)'
  const tickColor = isDark ? '#98B3A7' : '#4B6359'
  return {
    interaction: { mode: 'index', intersect: false },
    animation: { duration: 220 },
    plugins: {
      legend: {
        display: true,
        position: 'top',
        labels: { color: tickColor, boxWidth: 10, font: { size: 11 } }
      },
      tooltip: {
        backgroundColor: isDark ? '#0B1411' : '#10221B',
        titleColor: '#EDF5F0',
        bodyColor: '#D8EBE0',
        borderColor: '#0A8F5C',
        borderWidth: 1
      }
    },
    scales: {
      x: { grid: { display: false }, ticks: { color: tickColor, font: { size: 11 } } },
      y: { beginAtZero: true, grid: { color: gridColor }, ticks: { color: tickColor, precision: 0, font: { size: 11 } } }
    }
  }
})

function handleLoadBarClick({ index }) {
  const hit = scopedServers.value[index]
  if (hit) emit('select-server', hit.server_name)
}

const loadShareTotal = computed(() =>
  scopedServers.value.reduce((acc, s) => acc + Number(s.total_window_requests || 0), 0)
)

const loadShareItems = computed(() => {
  const total = loadShareTotal.value
  return [...scopedServers.value]
    .filter((s) => Number(s.total_window_requests || 0) > 0)
    .sort((a, b) => Number(b.total_window_requests || 0) - Number(a.total_window_requests || 0))
    .map((s) => {
      const val = Number(s.total_window_requests || 0)
      return {
        server_name: s.server_name,
        total: val,
        pct: total > 0 ? Number(((val / total) * 100).toFixed(1)) : 0,
        color: serverColor(s.server_name)
      }
    })
})

const loadShareChartData = computed(() => ({
  labels: loadShareItems.value.map((i) => i.server_name),
  datasets: [
    {
      data: loadShareItems.value.map((i) => i.total),
      backgroundColor: loadShareItems.value.map((i) => i.color),
      borderColor: ui.dark ? '#121F1A' : '#FFFFFF',
      borderWidth: 2,
      hoverOffset: 6
    }
  ]
}))

const loadShareChartOptions = computed(() => ({
  cutout: '64%',
  animation: { duration: 220 },
  plugins: {
    legend: { display: false },
    tooltip: {
      backgroundColor: ui.dark ? '#0B1411' : '#10221B',
      titleColor: '#EDF5F0',
      bodyColor: '#D8EBE0',
      borderColor: '#0A8F5C',
      borderWidth: 1,
      callbacks: {
        label(ctx) {
          const item = loadShareItems.value[ctx.dataIndex]
          return item ? `${item.server_name}: ${item.total.toLocaleString()} (${item.pct}%)` : ''
        }
      }
    }
  }
}))

// 5. TOP APPS & SLOWEST REQUESTS
const scopedBucketRows = computed(() => {
  const buckets = props.snapshot?.buckets || {}
  const all = []
  for (const key of ['failed', 'inUse', 'inProgress', 'long', 'autoBatch', 'latest']) {
    for (const r of buckets[key] || []) {
      if (selectedSet.value.size > 0 && !selectedSet.value.has(r.server_name)) continue
      all.push(r)
    }
  }
  return all
})

const topAppsList = computed(() => {
  const byApp = new Map()
  for (const r of scopedBucketRows.value) {
    const app = r.app_name || 'Unknown'
    let entry = byApp.get(app)
    if (!entry) {
      entry = { app, count: 0, failures: 0, slow: 0, maxElapsed: 0 }
      byApp.set(app, entry)
    }
    entry.count += 1
    if (r.bucket === 'failed' || r.bucket === 'inUse' || r.status === 'FAILED') entry.failures += 1
    if (r.bucket === 'long' || Number(r.elapsed_sec || 0) > 10) entry.slow += 1
    if (Number(r.elapsed_sec || 0) > entry.maxElapsed) entry.maxElapsed = Number(r.elapsed_sec || 0)
  }
  return [...byApp.values()]
    .sort((a, b) => b.count - a.count || b.failures - a.failures)
    .slice(0, 10)
})

const slowestRequestsList = computed(() => {
  const seen = new Set()
  const out = []
  for (const r of scopedBucketRows.value) {
    const sig = `${r.app_name}|${r.prog_name}|${r.server_name}|${r.submitted_at}`
    if (seen.has(sig)) continue
    seen.add(sig)
    if (Number(r.elapsed_sec || 0) > 0) out.push(r)
  }
  return out.sort((a, b) => Number(b.elapsed_sec || 0) - Number(a.elapsed_sec || 0)).slice(0, 10)
})

const appsChartData = computed(() => {
  if (appsStyle.value === 'volume') {
    const list = topAppsList.value
    return {
      labels: list.map((a) => a.app),
      datasets: [
        {
          label: 'Observed Requests',
          data: list.map((a) => a.count),
          backgroundColor: list.map((a) =>
            a.failures > 0
              ? 'rgba(244, 63, 94, 0.85)'
              : a.slow > 0
                ? 'rgba(245, 158, 11, 0.85)'
                : 'rgba(10, 143, 92, 0.85)'
          ),
          borderRadius: 6,
          barThickness: 16
        }
      ]
    }
  }
  const slow = slowestRequestsList.value
  return {
    labels: slow.map((r) => `${r.app_name} • ${String(r.prog_name || '').slice(0, 18)}`),
    datasets: [
      {
        label: 'Elapsed (s)',
        data: slow.map((r) => Number(r.elapsed_sec || 0)),
        backgroundColor: slow.map((r) => {
          const sec = Number(r.elapsed_sec || 0)
          if (sec >= 30) return 'rgba(244, 63, 94, 0.85)'
          if (sec > 10) return 'rgba(245, 158, 11, 0.85)'
          if (sec >= 4) return 'rgba(14, 165, 233, 0.82)'
          return 'rgba(10, 143, 92, 0.85)'
        }),
        borderRadius: 6,
        barThickness: 16
      }
    ]
  }
})

const appsChartOptions = computed(() => {
  const isDark = ui.dark
  const gridColor = isDark ? 'rgba(152, 179, 167, 0.12)' : 'rgba(16, 34, 27, 0.07)'
  const tickColor = isDark ? '#98B3A7' : '#4B6359'
  const isVolume = appsStyle.value === 'volume'
  const appList = topAppsList.value
  const slowList = slowestRequestsList.value

  return {
    indexAxis: 'y',
    animation: { duration: 220 },
    plugins: {
      legend: { display: false },
      tooltip: {
        backgroundColor: isDark ? '#0B1411' : '#10221B',
        titleColor: '#EDF5F0',
        bodyColor: '#D8EBE0',
        borderColor: '#0A8F5C',
        borderWidth: 1,
        callbacks: {
          label(ctx) {
            if (isVolume) {
              const a = appList[ctx.dataIndex]
              return a
                ? `${a.count} requests • ${a.failures} fail • ${a.slow} slow (max ${a.maxElapsed}s)`
                : `${ctx.parsed.x}`
            }
            const r = slowList[ctx.dataIndex]
            return r ? `${r.elapsed_sec}s on ${r.server_name} (${r.prog_name})` : `${ctx.parsed.x}s`
          }
        }
      }
    },
    scales: {
      x: {
        beginAtZero: true,
        grid: { color: gridColor },
        ticks: {
          color: tickColor,
          precision: 0,
          font: { size: 11 },
          callback: (v) => (isVolume ? `${v}` : `${v}s`)
        }
      },
      y: {
        grid: { display: false },
        ticks: { color: tickColor, font: { size: 11 } }
      }
    }
  }
})

function handleAppsBarClick({ index }) {
  if (appsStyle.value === 'volume') {
    const hit = topAppsList.value[index]
    if (hit) emit('select-app', hit.app)
  } else {
    const hit = slowestRequestsList.value[index]
    if (hit) emit('inspect-request', hit)
  }
}
</script>
