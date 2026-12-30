<!-- Gene - Dec 26, 2026: Upgraded live uniPaaS Broker Monitor dashboard with synchronized traffic chart, fleet health, and request inspector -->
<template>
  <div class="min-w-0 space-y-5 overflow-x-hidden">
    <!-- Top Command Header -->
    <div class="flex flex-wrap items-start justify-between gap-4">
      <div class="min-w-0 space-y-1.5">
        <div class="flex flex-wrap items-center gap-2.5">
          <h1 class="text-2xl font-extrabold tracking-tight text-[#10221B] dark:text-[#EDF5F0]">
            Broker Monitor
          </h1>

          <!-- Connection / Polling Live Pill -->
          <span
            class="inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[11px] font-bold ring-1 ring-inset"
            :class="connectionBadge.classes"
          >
            <span class="relative flex h-2 w-2">
              <span
                v-if="connectionBadge.pulse"
                class="absolute inline-flex h-full w-full animate-ping rounded-full opacity-75"
                :class="connectionBadge.dotClass"
              ></span>
              <span class="relative inline-flex h-2 w-2 rounded-full" :class="connectionBadge.dotClass"></span>
            </span>
            {{ connectionBadge.label }}
          </span>

          <!-- Fleet Health Pill -->
          <span
            v-if="snapshot"
            class="inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-bold ring-1 ring-inset"
            :class="healthBadge.classes"
          >
            <component :is="healthBadge.icon" class="h-3.5 w-3.5" />
            {{ healthBadge.label }}
          </span>

          <!-- Gene - Dec 27, 2026: Clickable top-bar Alert Pill that opens the Alert Cause Drawer on screen -->
          <button
            v-if="snapshot"
            type="button"
            data-broker-alert-pill
            @click="brokerAlerts.openDrawer()"
            :title="
              activeScopedAlerts.length > 0
                ? 'Click to inspect what caused the active alert(s)'
                : 'No rule alerts active — click to check sound/desktop alert settings'
            "
            class="inline-flex items-center gap-1.5 rounded-full px-3 py-0.5 text-[11px] font-extrabold ring-1 ring-inset transition hover:shadow-sm"
            :class="
              scopedAlertCounts.critical > 0
                ? 'bg-rose-600 text-white ring-rose-600/30 hover:bg-rose-700'
                : scopedAlertCounts.warning > 0
                  ? 'bg-amber-500 text-white ring-amber-500/30 hover:bg-amber-600'
                  : 'bg-[#F2F7F4] text-[#4B6359] ring-[#DCEAE2] hover:border-[#0A8F5C]/50 hover:text-[#10221B] dark:bg-[#172821] dark:text-[#98B3A7] dark:ring-[#1E332B]'
            "
          >
            <span v-if="activeScopedAlerts.length > 0" class="relative flex h-2 w-2">
              <span class="absolute inline-flex h-full w-full animate-ping rounded-full bg-white opacity-80"></span>
              <span class="relative inline-flex h-2 w-2 rounded-full bg-white"></span>
            </span>
            <BellRing v-else class="h-3 w-3" />
            <span v-if="scopedAlertCounts.critical > 0">
              {{ scopedAlertCounts.critical }} Critical{{ scopedAlertCounts.warning > 0 ? ` · ${scopedAlertCounts.warning} Warn` : '' }} &middot; View Cause
            </span>
            <span v-else-if="scopedAlertCounts.warning > 0">
              {{ scopedAlertCounts.warning }} Warning{{ scopedAlertCounts.warning === 1 ? '' : 's' }} &middot; View Cause
            </span>
            <span v-else>0 Alerts</span>
          </button>
        </div>

        <p class="flex flex-wrap items-center gap-x-2.5 gap-y-1 text-xs text-[#4B6359] dark:text-[#98B3A7]">
          <span v-if="snapshot">
            <strong class="font-semibold text-[#10221B] dark:text-[#EDF5F0]">{{ summary.server_count }}</strong> servers
          </span>
          <span v-if="snapshot" class="text-[#C3D7CC] dark:text-[#284539]">&bull;</span>
          <span v-if="snapshot" class="tabular-nums">
            <strong class="font-semibold text-[#10221B] dark:text-[#EDF5F0]">{{ summary.current_rpm }}</strong> req/min now
          </span>
          <span v-if="lastSyncedLabel" class="text-[#C3D7CC] dark:text-[#284539]">&bull;</span>
          <span v-if="lastSyncedLabel" class="tabular-nums">
            Synced {{ lastSyncedLabel }}
            <span v-if="snapshot?.upstream_latency_ms !== undefined" class="opacity-80">
              ({{ snapshot.upstream_latency_ms }} ms)
            </span>
          </span>
          <span
            v-if="snapshot?.cached && !snapshot?.stale"
            class="rounded bg-[#ECF7F1] px-1.5 py-0.5 text-[10px] font-semibold text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]"
          >
            Cached
          </span>
          <span v-if="!snapshot && !loadError">Connecting to live broker monitor feed on web20...</span>
        </p>
      </div>

      <!-- Right Controls -->
      <div class="flex flex-wrap items-center gap-2">
        <!-- Poll Cadence -->
        <div
          class="inline-flex rounded-xl border border-[#E2EDE7] bg-white p-0.5 shadow-sm dark:border-[#1E332B] dark:bg-[#121F1A]"
          role="group"
          aria-label="Auto-refresh interval"
        >
          <button
            v-for="sec in [10, 30, 60]"
            :key="sec"
            type="button"
            @click="setPollInterval(sec)"
            :class="
              pollIntervalSec === sec
                ? 'bg-gradient-to-r from-[#0A8F5C] to-teal-500 text-white shadow-sm'
                : 'text-[#4B6359] hover:text-[#10221B] dark:text-[#98B3A7] dark:hover:text-[#EDF5F0]'
            "
            class="rounded-lg px-2.5 py-1.5 text-xs font-semibold tabular-nums transition"
          >
            {{ sec }}s
          </button>
        </div>

        <!-- Pause / Resume Polling -->
        <button
          type="button"
          @click="togglePause"
          :title="paused ? 'Resume automatic polling' : 'Pause automatic polling'"
          class="myflo-btn-secondary !px-3 !py-1.5 !text-xs tabular-nums"
        >
          <Play v-if="paused" class="h-3.5 w-3.5 text-[#0A8F5C]" />
          <Pause v-else class="h-3.5 w-3.5 text-[#4B6359] dark:text-[#98B3A7]" />
          <span>{{ paused ? 'Resume' : `Live (${countdownSec}s)` }}</span>
        </button>

        <!-- Force Refresh -->
        <button
          type="button"
          @click="loadSnapshot(true)"
          :disabled="loading"
          title="Force live refresh from web20 broker monitor"
          class="myflo-btn-primary !px-3 !py-1.5 !text-xs"
        >
          <RefreshCw class="h-3.5 w-3.5" :class="{ 'animate-spin': loading }" />
          <span>Refresh</span>
        </button>

        <!-- Gene - Dec 27, 2026: Browser sound & Chrome desktop notification quick toggles -->
        <button
          type="button"
          @click="handleToggleSound"
          :aria-pressed="brokerAlerts.soundEnabled"
          :title="brokerAlerts.soundEnabled ? 'Browser alert sound ON (click to mute)' : 'Browser alert sound muted (click to enable)'"
          aria-label="Toggle alert sound"
          class="myflo-btn-secondary !px-2.5 !py-1.5 !text-xs"
          :class="brokerAlerts.soundEnabled ? '!border-[#0A8F5C]/50 !text-[#077349] dark:!text-[#72CA9B]' : ''"
        >
          <Volume2 v-if="brokerAlerts.soundEnabled" class="h-3.5 w-3.5" />
          <VolumeX v-else class="h-3.5 w-3.5 opacity-70" />
        </button>

        <button
          type="button"
          @click="handleToggleDesktop"
          :aria-pressed="brokerAlerts.desktopEnabled && brokerAlerts.desktopPermission === 'granted'"
          :title="
            brokerAlerts.desktopEnabled && brokerAlerts.desktopPermission === 'granted'
              ? 'Chrome desktop alerts ON (click to turn off)'
              : 'Enable Chrome desktop popup alerts'
          "
          aria-label="Toggle desktop notifications"
          class="myflo-btn-secondary !px-2.5 !py-1.5 !text-xs"
          :class="
            brokerAlerts.desktopEnabled && brokerAlerts.desktopPermission === 'granted'
              ? '!border-[#0A8F5C]/50 !text-[#077349] dark:!text-[#72CA9B]'
              : ''
          "
        >
          <Bell v-if="brokerAlerts.desktopEnabled && brokerAlerts.desktopPermission === 'granted'" class="h-3.5 w-3.5" />
          <BellOff v-else class="h-3.5 w-3.5 opacity-70" />
        </button>

        <!-- Gene - Dec 27, 2026: Manage Broker Monitor alert & warning rules -->
        <button
          type="button"
          @click="rulesModalOpen = true"
          title="Manage alert and warning rules"
          class="myflo-btn-secondary !px-3 !py-1.5 !text-xs"
          :class="
            scopedAlertCounts.critical > 0
              ? '!border-rose-300 !bg-rose-50 !text-rose-700 dark:!border-rose-800 dark:!bg-rose-950/50 dark:!text-rose-300'
              : scopedAlertCounts.warning > 0
                ? '!border-amber-300 !bg-amber-50 !text-amber-800 dark:!border-amber-800 dark:!bg-amber-950/50 dark:!text-amber-300'
                : ''
          "
        >
          <BellRing class="h-3.5 w-3.5" />
          <span>Rules ({{ enabledAlertRulesCount }})</span>
          <span
            v-if="scopedAlertCounts.total > 0"
            class="rounded-full px-1.5 py-0.2 text-[10px] font-extrabold tabular-nums text-white"
            :class="scopedAlertCounts.critical > 0 ? 'bg-rose-600' : 'bg-amber-500'"
          >
            {{ scopedAlertCounts.total }}
          </span>
        </button>

        <!-- Gene - Dec 30, 2026: Persistent SQLite Telemetry History, Incidents, and Webhook/Email Hooks -->
        <button
          type="button"
          @click="historyModalOpen = true"
          title="View SQLite telemetry history, incident timeline, and webhook/email alert hooks"
          class="myflo-btn-secondary !px-3 !py-1.5 !text-xs"
        >
          <Clock class="h-3.5 w-3.5 text-[#0A8F5C]" />
          <span>History &amp; Hooks</span>
          <span
            v-if="Number(snapshot?.open_incidents_count || 0) > 0"
            class="rounded-full bg-rose-600 px-1.5 py-0.2 text-[10px] font-extrabold tabular-nums text-white"
          >
            {{ snapshot.open_incidents_count }}
          </span>
        </button>

        <!-- Quick Link to Broker Triage Playbook -->
        <RouterLink
          v-if="auth.hasMenu('dev_playbook')"
          to="/studio/dev-playbook"
          title="Open Broker Monitor Triage & Engine Restart Flow in Dev Playbook"
          class="myflo-btn-secondary !px-3 !py-1.5 !text-xs"
        >
          <BookMarked class="h-3.5 w-3.5 text-[#0A8F5C]" />
          <span class="hidden sm:inline">Triage Runbook</span>
        </RouterLink>
      </div>
    </div>

    <!-- Partial Warning / Stale Cache Banner -->
    <div
      v-if="snapshot && (snapshot.stale || snapshot.upstream_warning)"
      class="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-amber-300/80 bg-amber-50/90 px-4 py-3 text-xs text-amber-900 dark:border-amber-800/70 dark:bg-amber-950/40 dark:text-amber-200"
    >
      <div class="flex items-start gap-2.5 min-w-0">
        <AlertTriangle class="mt-0.5 h-4 w-4 shrink-0 text-amber-600 dark:text-amber-400" />
        <div class="min-w-0">
          <div class="font-bold">
            {{ snapshot.stale ? 'Showing last cached snapshot while upstream reconnects' : 'Partial upstream notice' }}
          </div>
          <div class="mt-0.5 break-words opacity-90">{{ snapshot.upstream_warning }}</div>
        </div>
      </div>
      <button type="button" @click="loadSnapshot(true)" class="myflo-btn-secondary !px-3 !py-1 !text-xs shrink-0">
        Retry Now
      </button>
    </div>

    <!-- Gene - Dec 30, 2026: Live Traffic Spike / Drop / Failure Burst Anomaly Banner -->
    <div
      v-if="snapshot?.anomalies?.length"
      class="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-rose-300 bg-rose-50/90 px-4 py-3 text-xs text-rose-950 dark:border-rose-800 dark:bg-rose-950/40 dark:text-rose-200"
    >
      <div class="flex items-start gap-2.5 min-w-0">
        <Zap class="mt-0.5 h-4 w-4 shrink-0 text-rose-600 dark:text-rose-400" />
        <div class="min-w-0 space-y-0.5">
          <div class="font-extrabold">
            {{ snapshot.anomalies[0].title }}
          </div>
          <div class="opacity-90">{{ snapshot.anomalies[0].message }}</div>
        </div>
      </div>
      <button
        type="button"
        @click="historyModalOpen = true"
        class="myflo-btn-secondary !px-3 !py-1 !text-xs shrink-0"
      >
        Inspect Incidents
      </button>
    </div>

    <!-- Full Error State (no snapshot loaded yet) -->
    <div
      v-if="!snapshot && loadError"
      class="rounded-2xl border border-rose-200 bg-white p-8 text-center shadow-sm dark:border-rose-900/60 dark:bg-[#121F1A]"
    >
      <div class="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-rose-50 text-rose-600 dark:bg-rose-950/60 dark:text-rose-400">
        <WifiOff class="h-6 w-6" />
      </div>
      <h2 class="mt-3 text-base font-bold text-[#10221B] dark:text-[#EDF5F0]">
        Unable to reach Broker Monitor upstream
      </h2>
      <p class="mx-auto mt-1.5 max-w-xl text-xs text-[#4B6359] dark:text-[#98B3A7]">
        {{ loadError }}
      </p>
      <div class="mt-4 flex items-center justify-center gap-2">
        <button type="button" @click="loadSnapshot(true)" :disabled="loading" class="myflo-btn-primary !text-xs">
          <RefreshCw class="h-3.5 w-3.5" :class="{ 'animate-spin': loading }" />
          Try Again
        </button>
        <RouterLink
          v-if="auth.hasMenu('settings')"
          to="/studio/settings"
          class="myflo-btn-secondary !text-xs"
        >
          Check Settings
        </RouterLink>
      </div>
    </div>

    <!-- Initial Loading Skeleton -->
    <div v-else-if="!snapshot && loading" class="space-y-4">
      <div class="grid gap-3.5 grid-cols-2 sm:grid-cols-3 xl:grid-cols-6">
        <div
          v-for="n in 6"
          :key="n"
          class="h-24 animate-pulse rounded-2xl border border-[#E2EDE7] bg-white dark:border-[#1E332B] dark:bg-[#121F1A]"
        ></div>
      </div>
      <div class="grid gap-5 xl:grid-cols-12">
        <div class="h-80 animate-pulse rounded-2xl border border-[#E2EDE7] bg-white xl:col-span-8 dark:border-[#1E332B] dark:bg-[#121F1A]"></div>
        <div class="h-80 animate-pulse rounded-2xl border border-[#E2EDE7] bg-white xl:col-span-4 dark:border-[#1E332B] dark:bg-[#121F1A]"></div>
      </div>
    </div>

    <!-- Live Dashboard Content -->
    <template v-else-if="snapshot">
      <!-- Row 1: 6 Interactive KPI Cards -->
      <div class="grid gap-3.5 grid-cols-2 sm:grid-cols-3 xl:grid-cols-6">
        <button
          v-for="card in kpiCards"
          :key="card.key"
          type="button"
          @click="handleKpiClick(card.bucket)"
          class="group overflow-hidden rounded-2xl border bg-white text-left shadow-sm transition hover:-translate-y-0.5 hover:shadow-md dark:bg-[#121F1A]"
          :class="[
            card.alertRing
              ? 'border-rose-300 ring-1 ring-rose-400/40 dark:border-rose-700/80 dark:ring-rose-500/30'
              : 'border-[#E2EDE7] hover:border-[#0A8F5C]/60 dark:border-[#1E332B]',
            viewMode === 'table' && activeTab === card.bucket ? 'ring-2 ring-[#0A8F5C]/50' : ''
          ]"
        >
          <div class="h-1 w-full bg-gradient-to-r" :class="card.gradient"></div>
          <div class="p-4">
            <div class="flex items-center justify-between gap-2">
              <span class="truncate text-[11px] font-semibold text-[#4B6359] dark:text-[#98B3A7]">
                {{ card.label }}
              </span>
              <span
                class="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl ring-1 ring-inset"
                :class="card.iconBox"
              >
                <component :is="card.icon" class="h-4 w-4" />
              </span>
            </div>
            <div class="mt-2 flex items-baseline gap-1.5">
              <span class="text-2xl font-extrabold tabular-nums" :class="card.valueClass">
                {{ card.value }}
              </span>
              <span v-if="card.unit" class="text-[11px] font-semibold text-[#4B6359] dark:text-[#98B3A7]">
                {{ card.unit }}
              </span>
            </div>
            <div class="mt-1 truncate text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
              {{ card.sublabel }}
            </div>
          </div>
        </button>
      </div>

      <!-- Row 2A: Server Multi-Select Scope Bar & Dual-Chart Compare Toggle -->
      <section class="min-w-0 rounded-2xl border border-[#E2EDE7] bg-white px-4 py-3 shadow-sm dark:border-[#1E332B] dark:bg-[#121F1A]">
        <div class="flex flex-wrap items-center justify-between gap-2.5">
          <div class="flex flex-wrap items-center gap-1.5">
            <span class="mr-1 text-[11px] font-bold uppercase tracking-wider text-[#4B6359] dark:text-[#98B3A7]">
              Check Hosts:
            </span>
            <button
              type="button"
              @click="selectServerPreset('all')"
              :class="presetBtnClass(activePreset === 'all')"
              class="rounded-full border px-2.5 py-1 text-[11px] font-semibold transition"
            >
              All ({{ servers.length }})
            </button>
            <button
              v-if="webServers.length > 0"
              type="button"
              @click="selectServerPreset('web')"
              :class="presetBtnClass(activePreset === 'web')"
              class="rounded-full border px-2.5 py-1 text-[11px] font-semibold transition"
            >
              Web ({{ webServers.length }})
            </button>
            <button
              v-if="batchServers.length > 0"
              type="button"
              @click="selectServerPreset('batch')"
              :class="presetBtnClass(activePreset === 'batch')"
              class="rounded-full border px-2.5 py-1 text-[11px] font-semibold transition"
            >
              Batch ({{ batchServers.length }})
            </button>
            <button
              v-if="activeNowServers.length > 0 && activeNowServers.length < servers.length"
              type="button"
              @click="selectServerPreset('active')"
              :class="presetBtnClass(activePreset === 'active')"
              class="rounded-full border px-2.5 py-1 text-[11px] font-semibold transition"
            >
              Active Now ({{ activeNowServers.length }})
            </button>
            <button
              v-if="issueServers.length > 0"
              type="button"
              @click="selectServerPreset('issues')"
              :class="
                activePreset === 'issues'
                  ? 'border-rose-500 bg-rose-50 text-rose-700 dark:border-rose-500 dark:bg-rose-950/60 dark:text-rose-300'
                  : 'border-rose-200 bg-rose-50/50 text-rose-700 hover:border-rose-400 dark:border-rose-900/60 dark:bg-rose-950/30 dark:text-rose-300'
              "
              class="rounded-full border px-2.5 py-1 text-[11px] font-semibold transition"
            >
              Issues ({{ issueServers.length }})
            </button>
          </div>

          <div class="flex items-center gap-2">
            <span
              v-if="selectedServers.length > 0"
              class="rounded-full bg-[#ECF7F1] px-2.5 py-0.5 text-[11px] font-bold tabular-nums text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]"
            >
              {{ selectedServers.length }} of {{ servers.length }} selected
            </span>
            <button
              type="button"
              @click="compareMode = !compareMode"
              :aria-pressed="compareMode"
              class="inline-flex items-center gap-1.5 rounded-xl border px-3 py-1.5 text-xs font-semibold transition"
              :class="
                compareMode
                  ? 'border-[#0A8F5C] bg-[#ECF7F1] text-[#077349] dark:border-[#52B667] dark:bg-[#173026] dark:text-[#72CA9B]'
                  : 'border-[#DCEAE2] bg-white text-[#4B6359] hover:border-[#0A8F5C]/60 hover:text-[#10221B] dark:border-[#1E332B] dark:bg-[#0F1B17] dark:text-[#98B3A7] dark:hover:text-[#EDF5F0]'
              "
            >
              <Columns2 class="h-3.5 w-3.5" />
              <span>{{ compareMode ? 'Single Chart View' : 'Compare 2 Charts' }}</span>
            </button>
          </div>
        </div>

        <!-- Multi-Select Checkable Server Chips -->
        <div v-if="servers.length > 0" class="mt-2.5 flex flex-wrap items-center gap-1.5">
          <button
            v-for="srv in servers"
            :key="srv.server_name"
            type="button"
            @click="toggleServerFilter(srv.server_name)"
            :aria-pressed="isServerChecked(srv.server_name)"
            class="inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-medium transition"
            :class="
              isServerChecked(srv.server_name)
                ? selectedServers.length > 0
                  ? 'border-[#0A8F5C] bg-[#ECF7F1] text-[#10221B] ring-1 ring-[#0A8F5C]/25 dark:border-[#52B667] dark:bg-[#173026] dark:text-[#EDF5F0]'
                  : 'border-[#DCEAE2] bg-[#F9FCFA] text-[#10221B] hover:border-[#0A8F5C]/60 dark:border-[#1E332B] dark:bg-[#0F1B17] dark:text-[#EDF5F0]'
                : 'border-[#E2EDE7] bg-white/60 text-[#4B6359] opacity-50 hover:opacity-100 dark:border-[#1E332B] dark:bg-[#0F1B17] dark:text-[#98B3A7]'
            "
          >
            <span
              class="flex h-3.5 w-3.5 items-center justify-center rounded-full border"
              :style="
                isServerChecked(srv.server_name)
                  ? { backgroundColor: serverColor(srv.server_name), borderColor: serverColor(srv.server_name) }
                  : { borderColor: serverColor(srv.server_name) }
              "
            >
              <Check v-if="isServerChecked(srv.server_name)" class="h-2.5 w-2.5 text-white" />
            </span>
            <span class="font-semibold">{{ srv.server_name }}</span>
            <span class="tabular-nums text-[10px] text-[#4B6359] dark:text-[#98B3A7]">{{ srv.latest_rpm }}/m</span>
            <span
              v-if="Number(srv.trend_pct || 0) > 0"
              class="text-[10px] font-bold text-emerald-600 dark:text-emerald-400"
              :title="`15m trend: +${srv.trend_pct}%`"
            >&uarr;</span>
            <span
              v-else-if="Number(srv.trend_pct || 0) < 0"
              class="text-[10px] font-bold text-rose-600 dark:text-rose-400"
              :title="`15m trend: ${srv.trend_pct}%`"
            >&darr;</span>
          </button>
        </div>
      </section>

      <!-- Row 2B (Dual Compare Mode): Two Independent Selectable Charts Side by Side -->
      <div v-if="compareMode" class="space-y-4">
        <div class="grid gap-5 xl:grid-cols-2">
          <BrokerChartPanel
            v-model="primaryChartMode"
            v-model:window-min="trafficWindowMin"
            v-model:time-format="chartTimeFormat"
            title-prefix="Chart A"
            :snapshot="snapshot"
            :selected-servers="selectedServers"
            :server-color-map="serverColorObject"
            compact
            @select-server="toggleServerFilter"
            @select-app="focusAppFilter"
            @inspect-request="openInspector"
          />
          <BrokerChartPanel
            v-model="secondaryChartMode"
            v-model:window-min="trafficWindowMin"
            v-model:time-format="chartTimeFormat"
            title-prefix="Chart B"
            :snapshot="snapshot"
            :selected-servers="selectedServers"
            :server-color-map="serverColorObject"
            compact
            @select-server="toggleServerFilter"
            @select-app="focusAppFilter"
            @inspect-request="openInspector"
          />
        </div>

        <!-- Compact Fleet Health Strip under Dual Charts -->
        <div class="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-7">
          <button
            v-for="srv in servers"
            :key="`strip-${srv.server_name}`"
            type="button"
            @click="toggleServerFilter(srv.server_name)"
            class="rounded-xl border p-3 text-left transition"
            :class="
              selectedServers.includes(srv.server_name)
                ? 'border-[#0A8F5C] bg-[#ECF7F1]/70 ring-1 ring-[#0A8F5C]/30 dark:border-[#52B667] dark:bg-[#173026]/80'
                : 'border-[#E2EDE7] bg-white hover:border-[#0A8F5C]/45 dark:border-[#1E332B] dark:bg-[#121F1A]'
            "
          >
            <div class="flex items-center justify-between gap-1.5">
              <div class="flex items-center gap-1.5 min-w-0">
                <span class="h-2 w-2 shrink-0 rounded-full" :class="serverStatusDot(srv.status)"></span>
                <span class="truncate text-xs font-bold text-[#10221B] dark:text-[#EDF5F0]">{{ srv.server_name }}</span>
              </div>
              <span class="text-xs font-extrabold tabular-nums text-[#10221B] dark:text-[#EDF5F0]">{{ srv.latest_rpm }}/m</span>
            </div>
            <div class="mt-1.5 flex items-center justify-between gap-1 text-[10px] tabular-nums text-[#4B6359] dark:text-[#98B3A7]">
              <span>{{ Number(srv.uptime_pct ?? 100) }}% up</span>
              <span
                v-if="Number(srv.silent_minutes_trailing || 0) >= 5"
                class="font-bold text-rose-600 dark:text-rose-400"
              >
                Silent {{ srv.silent_minutes_trailing }}m
              </span>
              <span
                v-else-if="Number(srv.trend_pct || 0) !== 0"
                :class="Number(srv.trend_pct) > 0 ? 'font-bold text-emerald-600 dark:text-emerald-400' : 'font-bold text-rose-600 dark:text-rose-400'"
              >
                {{ Number(srv.trend_pct) > 0 ? '+' : '' }}{{ srv.trend_pct }}%
              </span>
              <span v-else>Steady</span>
            </div>
          </button>
        </div>
      </div>

      <!-- Row 2B (Single Chart Mode): Selectable Chart Studio + Server Fleet Health Sidebar -->
      <div v-else class="grid gap-5 xl:grid-cols-12">
        <BrokerChartPanel
          v-model="primaryChartMode"
          v-model:window-min="trafficWindowMin"
          v-model:time-format="chartTimeFormat"
          :snapshot="snapshot"
          :selected-servers="selectedServers"
          :server-color-map="serverColorObject"
          class="xl:col-span-8"
          @select-server="toggleServerFilter"
          @select-app="focusAppFilter"
          @inspect-request="openInspector"
        />

        <!-- Server Fleet Health Card -->
        <section class="min-w-0 flex flex-col overflow-hidden rounded-2xl border border-[#E2EDE7] bg-white p-5 shadow-sm xl:col-span-4 dark:border-[#1E332B] dark:bg-[#121F1A]">
          <div class="flex items-center justify-between gap-2">
            <div>
              <h2 class="text-sm font-bold text-[#10221B] dark:text-[#EDF5F0]">Server Fleet Health</h2>
              <p class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
                Click hosts to check/uncheck across charts &amp; tables
              </p>
            </div>
            <button
              v-if="selectedServers.length > 0"
              type="button"
              @click="selectServerPreset('all')"
              class="rounded-lg px-2 py-1 text-[11px] font-semibold text-[#0A8F5C] hover:bg-[#ECF7F1] dark:text-[#52B667] dark:hover:bg-[#173026]"
            >
              Show All
            </button>
          </div>

          <div class="mt-3.5 flex-1 space-y-2 overflow-y-auto pr-1 max-h-[348px]">
            <button
              v-for="srv in servers"
              :key="srv.server_name"
              type="button"
              @click="toggleServerFilter(srv.server_name)"
              class="w-full rounded-xl border p-3 text-left transition"
              :class="
                selectedServers.includes(srv.server_name)
                  ? 'border-[#0A8F5C] bg-[#ECF7F1]/70 ring-1 ring-[#0A8F5C]/30 dark:border-[#52B667] dark:bg-[#173026]/80'
                  : selectedServers.length > 0
                    ? 'border-[#E2EDE7] bg-[#F9FCFA] opacity-60 hover:opacity-100 hover:border-[#0A8F5C]/45 dark:border-[#1E332B] dark:bg-[#0F1B17]'
                    : 'border-[#E2EDE7] bg-[#F9FCFA] hover:border-[#0A8F5C]/45 hover:bg-white dark:border-[#1E332B] dark:bg-[#0F1B17] dark:hover:bg-[#152620]'
              "
            >
              <div class="flex items-center justify-between gap-2">
                <div class="flex min-w-0 items-center gap-2">
                  <span
                    class="h-2.5 w-2.5 shrink-0 rounded-full"
                    :class="serverStatusDot(srv.status)"
                  ></span>
                  <span class="truncate text-xs font-bold text-[#10221B] dark:text-[#EDF5F0]">
                    {{ srv.server_name }}
                  </span>
                  <span
                    class="rounded px-1.5 py-0.5 text-[9px] font-bold uppercase tracking-wider"
                    :class="
                      srv.role === 'batch'
                        ? 'bg-emerald-50 text-emerald-700 dark:bg-emerald-950/70 dark:text-emerald-300'
                        : 'bg-sky-50 text-sky-700 dark:bg-sky-950/70 dark:text-sky-300'
                    "
                  >
                    {{ srv.role }}
                  </span>
                </div>
                <div class="flex items-center gap-1.5 shrink-0 text-right tabular-nums">
                  <span
                    v-if="Number(srv.trend_pct || 0) !== 0"
                    class="rounded px-1 py-0.5 text-[9px] font-bold"
                    :class="
                      Number(srv.trend_pct) > 0
                        ? 'bg-emerald-50 text-emerald-700 dark:bg-emerald-950/70 dark:text-emerald-300'
                        : 'bg-rose-50 text-rose-700 dark:bg-rose-950/70 dark:text-rose-300'
                    "
                    title="Recent 15m vs prior 15m traffic trend"
                  >
                    {{ Number(srv.trend_pct) > 0 ? '+' : '' }}{{ srv.trend_pct }}%
                  </span>
                  <span>
                    <span class="text-xs font-extrabold text-[#10221B] dark:text-[#EDF5F0]">
                      {{ srv.latest_rpm }}
                    </span>
                    <span class="text-[10px] text-[#4B6359] dark:text-[#98B3A7]">/min</span>
                  </span>
                </div>
              </div>

              <!-- Load Bar -->
              <div class="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-[#E6F0EA] dark:bg-[#1B2F27]">
                <div
                  class="h-full rounded-full transition-all duration-300"
                  :style="{
                    width: `${fleetPeakRpm > 0 ? Math.max(srv.latest_rpm > 0 ? 6 : 0, Math.round((srv.latest_rpm / fleetPeakRpm) * 100)) : 0}%`,
                    backgroundColor: serverColor(srv.server_name)
                  }"
                ></div>
              </div>

              <!-- Micro Counters -->
              <div class="mt-2 flex flex-wrap items-center justify-between gap-1.5 text-[10px] tabular-nums">
                <div class="flex flex-wrap items-center gap-1.5">
                  <span
                    v-if="srv.failed > 0"
                    class="rounded bg-rose-100 px-1.5 py-0.5 font-bold text-rose-700 dark:bg-rose-950/70 dark:text-rose-300"
                  >
                    {{ srv.failed }} Fail
                  </span>
                  <span
                    v-if="srv.in_use > 0"
                    class="rounded bg-orange-100 px-1.5 py-0.5 font-bold text-orange-700 dark:bg-orange-950/70 dark:text-orange-300"
                  >
                    {{ srv.in_use }} In Use
                  </span>
                  <span
                    v-if="srv.in_progress > 0"
                    class="rounded bg-sky-100 px-1.5 py-0.5 font-bold text-sky-700 dark:bg-sky-950/70 dark:text-sky-300"
                  >
                    {{ srv.in_progress }} Active
                  </span>
                  <span
                    v-if="srv.long > 0"
                    class="rounded bg-amber-100 px-1.5 py-0.5 font-bold text-amber-700 dark:bg-amber-950/70 dark:text-amber-300"
                  >
                    {{ srv.long }} Slow
                  </span>
                  <span
                    v-if="Number(srv.silent_minutes_trailing || 0) >= 5"
                    class="rounded bg-rose-50 px-1.5 py-0.5 font-bold text-rose-700 dark:bg-rose-950/60 dark:text-rose-300"
                  >
                    Silent {{ srv.silent_minutes_trailing }}m
                  </span>
                  <span
                    v-if="srv.failed === 0 && srv.in_use === 0 && srv.in_progress === 0 && srv.long === 0 && Number(srv.silent_minutes_trailing || 0) < 5"
                    class="text-[#4B6359] dark:text-[#98B3A7]"
                  >
                    {{ Number(srv.uptime_pct ?? 100) }}% up &bull; Peak {{ srv.peak_rpm }}/m
                  </span>
                </div>
                <span class="text-[#4B6359] dark:text-[#98B3A7]">
                  {{ srv.total_window_requests.toLocaleString() }} (2h)
                </span>
              </div>
            </button>

            <div
              v-if="servers.length === 0"
              class="rounded-xl border border-dashed border-[#DCEAE2] p-6 text-center text-xs text-[#4B6359] dark:border-[#1E332B] dark:text-[#98B3A7]"
            >
              No servers reported yet.
            </div>
          </div>
        </section>
      </div>

      <!-- Row 3: Requests Command Center -->
      <section class="min-w-0 overflow-hidden rounded-2xl border border-[#E2EDE7] bg-white shadow-sm dark:border-[#1E332B] dark:bg-[#121F1A]">
        <!-- Filter Toolbar -->
        <div class="border-b border-[#E2EDE7] p-4 dark:border-[#1E332B]">
          <div class="flex flex-wrap items-center justify-between gap-3">
            <div class="flex flex-1 flex-wrap items-center gap-2 min-w-[240px]">
              <!-- Unified Instant Search -->
              <div class="relative flex-1 min-w-[200px] max-w-md">
                <Search class="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#4B6359] dark:text-[#98B3A7]" />
                <input
                  v-model="searchQuery"
                  type="text"
                  placeholder="Filter app, program, server, or response..."
                  aria-label="Filter broker requests"
                  class="w-full rounded-xl border border-[#DCEAE2] bg-[#F6FAF8] py-2 pl-9 pr-8 text-xs text-[#10221B] placeholder-[#6B857A] transition focus:border-[#0A8F5C] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#0A8F5C]/20 dark:border-[#1E332B] dark:bg-[#0F1B17] dark:text-[#EDF5F0] dark:focus:bg-[#121F1A]"
                />
                <button
                  v-if="searchQuery"
                  type="button"
                  @click="searchQuery = ''"
                  aria-label="Clear search"
                  class="absolute right-2.5 top-1/2 -translate-y-1/2 rounded p-0.5 text-[#4B6359] hover:text-[#10221B] dark:text-[#98B3A7]"
                >
                  <X class="h-3.5 w-3.5" />
                </button>
              </div>

              <!-- App Select -->
              <select
                v-model="selectedApp"
                aria-label="Filter by application"
                class="rounded-xl border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 text-xs font-medium text-[#10221B] focus:border-[#0A8F5C] focus:outline-none focus:ring-2 focus:ring-[#0A8F5C]/20 dark:border-[#1E332B] dark:bg-[#0F1B17] dark:text-[#EDF5F0]"
              >
                <option value="">All Apps ({{ uniqueApps.length }})</option>
                <option v-for="app in uniqueApps" :key="app" :value="app">{{ app }}</option>
              </select>

              <!-- Server Select (synced with multi-select host picker above) -->
              <select
                :value="serverSelectValue"
                @change="handleServerDropdownChange($event.target.value)"
                aria-label="Filter by server"
                class="rounded-xl border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 text-xs font-medium text-[#10221B] focus:border-[#0A8F5C] focus:outline-none focus:ring-2 focus:ring-[#0A8F5C]/20 dark:border-[#1E332B] dark:bg-[#0F1B17] dark:text-[#EDF5F0]"
              >
                <option value="">All Servers ({{ servers.length }})</option>
                <option v-if="selectedServers.length > 1" value="__multi__">
                  {{ selectedServers.length }} Servers Checked
                </option>
                <option v-for="srv in servers" :key="srv.server_name" :value="srv.server_name">
                  {{ srv.server_name }}
                </option>
              </select>

              <button
                v-if="hasActiveFilters"
                type="button"
                @click="clearFilters"
                class="inline-flex items-center gap-1 rounded-xl border border-[#DCEAE2] px-2.5 py-2 text-xs font-semibold text-[#0A8F5C] transition hover:bg-[#ECF7F1] dark:border-[#1E332B] dark:text-[#52B667] dark:hover:bg-[#173026]"
              >
                <X class="h-3.5 w-3.5" />
                Clear
              </button>
            </div>

            <!-- Gene - Dec 27, 2026: View Switcher - All 6 Tables vs Single Sortable Table -->
            <div
              class="inline-flex rounded-xl border border-[#E2EDE7] bg-[#F6FAF8] p-0.5 text-xs dark:border-[#1E332B] dark:bg-[#0F1B17]"
              role="group"
              aria-label="Request view mode"
            >
              <button
                type="button"
                @click="viewMode = 'overview'"
                :class="
                  viewMode === 'overview'
                    ? 'bg-white font-semibold text-[#10221B] shadow-sm dark:bg-[#1A2D26] dark:text-[#EDF5F0]'
                    : 'text-[#4B6359] hover:text-[#10221B] dark:text-[#98B3A7]'
                "
                class="rounded-lg px-3 py-1.5 transition"
              >
                All 6 Tables
              </button>
              <button
                type="button"
                @click="viewMode = 'table'"
                :class="
                  viewMode === 'table'
                    ? 'bg-white font-semibold text-[#10221B] shadow-sm dark:bg-[#1A2D26] dark:text-[#EDF5F0]'
                    : 'text-[#4B6359] hover:text-[#10221B] dark:text-[#98B3A7]'
                "
                class="rounded-lg px-3 py-1.5 transition"
              >
                Single Table
              </button>
            </div>
          </div>

          <!-- Bucket Tabs -->
          <div class="mt-3 flex flex-wrap items-center gap-1.5">
            <button
              v-for="tab in bucketTabs"
              :key="tab.key"
              type="button"
              @click="openBucketTab(tab.key)"
              class="inline-flex items-center gap-1.5 rounded-xl border px-3 py-1.5 text-xs font-semibold transition"
              :class="
                viewMode === 'table' && activeTab === tab.key
                  ? 'border-[#0A8F5C] bg-[#0A8F5C] text-white shadow-sm'
                  : 'border-[#E2EDE7] bg-[#F9FCFA] text-[#4B6359] hover:border-[#0A8F5C]/50 hover:text-[#10221B] dark:border-[#1E332B] dark:bg-[#0F1B17] dark:text-[#98B3A7] dark:hover:text-[#EDF5F0]'
              "
            >
              <span>{{ tab.label }}</span>
              <span
                class="rounded-full px-1.5 py-0.2 text-[10px] font-bold tabular-nums"
                :class="
                  viewMode === 'table' && activeTab === tab.key
                    ? 'bg-white/20 text-white'
                    : tab.badgeClass
                "
              >
                {{ tab.count }}
              </span>
            </button>
          </div>
        </div>

        <!-- Gene - Dec 27, 2026: MODE A - Show all 6 scrollable Broker Monitor tables with live alert highlights and per-table Expand/Collapse -->
        <div v-if="viewMode === 'overview'" class="p-4 sm:p-5 space-y-4">
          <!-- Gene - Dec 27, 2026: Live 6-table status and quick-jump bar highlighting failures, contention, slow runs, and batch activity -->
          <div class="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#E2EDE7] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0E1915]">
            <div class="flex flex-wrap items-center gap-1.5">
              <button
                v-for="panel in overviewTables"
                :key="`jump-${panel.key}`"
                type="button"
                @click="scrollToTable(panel.key)"
                class="inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-semibold transition"
                :class="panel.pillClass"
              >
                <span class="relative flex h-2 w-2 shrink-0">
                  <span
                    v-if="panel.pulse"
                    class="absolute inline-flex h-full w-full animate-ping rounded-full opacity-75"
                    :class="panel.dotClass"
                  ></span>
                  <span class="relative inline-flex h-2 w-2 rounded-full" :class="panel.dotClass"></span>
                </span>
                <span>{{ panel.shortTitle }}</span>
                <span class="rounded-full px-1.5 py-0.2 text-[10px] font-bold tabular-nums" :class="panel.countBadgeClass">
                  {{ panel.rows.length }}
                </span>
                <span v-if="panel.jumpMeta" class="hidden sm:inline text-[10px] opacity-85 tabular-nums">
                  {{ panel.jumpMeta }}
                </span>
              </button>
            </div>

            <button
              type="button"
              @click="onlyActiveTables = !onlyActiveTables"
              :aria-pressed="onlyActiveTables"
              class="shrink-0 rounded-lg border px-2.5 py-1 text-[11px] font-semibold transition"
              :class="
                onlyActiveTables
                  ? 'border-[#0A8F5C] bg-[#ECF7F1] text-[#077349] dark:border-[#52B667] dark:bg-[#173026] dark:text-[#72CA9B]'
                  : 'border-[#DCEAE2] bg-white text-[#4B6359] hover:border-[#0A8F5C]/60 hover:text-[#10221B] dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#98B3A7] dark:hover:text-[#EDF5F0]'
              "
            >
              {{ onlyActiveTables ? 'Showing Non-Empty' : 'Hide Empty' }}
            </button>
          </div>

          <div
            v-if="visibleOverviewTables.length === 0"
            class="flex flex-col items-center justify-center rounded-2xl border border-dashed border-[#DCEAE2] px-4 py-8 text-center dark:border-[#1E332B]"
          >
            <CheckCircle2 class="h-7 w-7 text-emerald-500" />
            <p class="mt-2 text-xs font-semibold text-[#10221B] dark:text-[#EDF5F0]">
              All 6 broker tables are currently empty
            </p>
            <button
              type="button"
              @click="onlyActiveTables = false"
              class="mt-2 text-xs font-semibold text-[#0A8F5C] hover:underline dark:text-[#52B667]"
            >
              Show all 6 tables
            </button>
          </div>

          <div v-else class="grid gap-5 xl:grid-cols-2">
            <div
              v-for="panel in visibleOverviewTables"
              :key="panel.key"
              :id="`broker-table-${panel.key}`"
              :data-table-panel="panel.key"
              :data-expanded="isTableExpanded(panel.key) ? 'true' : 'false'"
              :data-alert="panel.hasAlert ? 'true' : 'false'"
              class="min-w-0 flex flex-col overflow-hidden rounded-2xl border bg-[#F9FCFA] transition dark:bg-[#0E1915]"
              :class="[
                panel.cardRingClass,
                isTableExpanded(panel.key) ? 'xl:col-span-2' : '',
                highlightedTableKey === panel.key ? 'ring-2 ring-[#0A8F5C]' : ''
              ]"
            >
              <div class="h-1 w-full bg-gradient-to-r" :class="panel.accentGradient"></div>
              <div
                class="flex flex-wrap items-center justify-between gap-2 border-b border-[#E2EDE7] px-4 py-2.5 dark:border-[#1E332B]"
                :class="panel.headerTintClass"
              >
                <div class="flex items-center gap-2 min-w-0">
                  <span
                    class="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg"
                    :class="panel.iconBoxClass"
                  >
                    <component :is="panel.icon" class="h-4 w-4" />
                  </span>
                  <div class="min-w-0 flex flex-wrap items-center gap-2">
                    <h3 class="truncate text-xs font-bold uppercase tracking-wider text-[#10221B] dark:text-[#EDF5F0]">
                      {{ panel.title }}
                    </h3>
                    <span
                      class="inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-bold tabular-nums"
                      :class="panel.signalClass"
                    >
                      <span
                        v-if="panel.pulse"
                        class="h-1.5 w-1.5 rounded-full animate-pulse"
                        :class="panel.dotClass"
                      ></span>
                      {{ panel.signalLabel }}
                    </span>
                    <span
                      v-if="panel.ruleAlerts.length > 0"
                      class="inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-extrabold tabular-nums text-white"
                      :class="panel.hasCriticalRule ? 'bg-rose-600' : 'bg-amber-500'"
                      :title="panel.ruleAlerts.map((a) => `${a.severity.toUpperCase()}: ${a.ruleName} (${a.appName})`).join('\n')"
                    >
                      <BellRing class="h-2.5 w-2.5" />
                      {{ panel.ruleAlerts.length }} {{ panel.ruleAlerts.length === 1 ? 'Rule' : 'Rules' }}
                    </span>
                  </div>
                </div>
                <div class="flex items-center gap-1.5 shrink-0">
                  <span
                    class="rounded-full px-2 py-0.5 text-[11px] font-bold tabular-nums"
                    :class="panel.countBadgeClass"
                  >
                    {{ panel.rows.length }}
                  </span>
                  <button
                    type="button"
                    @click="toggleTableExpand(panel.key)"
                    :aria-expanded="isTableExpanded(panel.key)"
                    :title="isTableExpanded(panel.key) ? `Collapse ${panel.title}` : `Expand ${panel.title}`"
                    class="inline-flex items-center gap-1 rounded-lg border px-2 py-1 text-[11px] font-semibold transition"
                    :class="
                      isTableExpanded(panel.key)
                        ? 'border-[#0A8F5C] bg-[#ECF7F1] text-[#077349] hover:bg-[#DCF1E6] dark:border-[#52B667] dark:bg-[#173026] dark:text-[#72CA9B]'
                        : 'border-[#DCEAE2] bg-white text-[#0A8F5C] hover:border-[#0A8F5C] hover:bg-[#ECF7F1] dark:border-[#1E332B] dark:bg-[#0F1B17] dark:text-[#52B667] dark:hover:bg-[#173026]'
                    "
                  >
                    <Minimize2 v-if="isTableExpanded(panel.key)" class="h-3 w-3" />
                    <Maximize2 v-else class="h-3 w-3" />
                    <span>{{ isTableExpanded(panel.key) ? 'Collapse' : 'Expand' }}</span>
                  </button>
                </div>
              </div>

              <div v-if="panel.rows.length === 0" class="flex items-center gap-2.5 px-4 py-4 text-xs text-[#4B6359] dark:text-[#98B3A7]">
                <CheckCircle2 class="h-4 w-4 shrink-0 text-emerald-500" />
                <span>{{ hasActiveFilters ? panel.emptyFilteredSubtext : panel.emptySubtext }}</span>
              </div>

              <div
                v-else
                class="overflow-x-auto"
                :class="isTableExpanded(panel.key) ? '' : 'max-h-[300px] overflow-y-auto'"
              >
                <table class="min-w-full divide-y divide-[#E2EDE7] text-left text-xs dark:divide-[#1E332B]">
                  <thead class="sticky top-0 z-10 bg-[#F6FAF8] text-[10px] font-bold uppercase tracking-wider text-[#4B6359] dark:bg-[#0F1B17] dark:text-[#98B3A7]">
                    <tr>
                      <th scope="col" class="whitespace-nowrap px-3.5 py-2.5">App / Program</th>
                      <th scope="col" class="whitespace-nowrap px-3 py-2.5">Server</th>
                      <th scope="col" class="whitespace-nowrap px-3 py-2.5">Time</th>
                      <th scope="col" class="whitespace-nowrap px-3 py-2.5 text-right">Elapsed</th>
                      <th scope="col" class="whitespace-nowrap px-3 py-2.5">Status</th>
                    </tr>
                  </thead>
                  <tbody class="divide-y divide-[#E2EDE7] bg-white dark:divide-[#1E332B] dark:bg-[#121F1A]">
                    <tr
                      v-for="(row, idx) in panel.rows"
                      :key="`${panel.key}-${idx}-${row.bucket}-${row.submitted_at}-${row.app_name}-${row.prog_name}`"
                      @click="openInspector(row)"
                      class="cursor-pointer transition hover:bg-[#F4FAF6] dark:hover:bg-[#172821]"
                      :class="[panel.rowAccentClass, overviewRowHighlightClass(row)]"
                    >
                      <td class="px-3.5 py-2 align-top">
                        <button
                          type="button"
                          @click.stop="openInspector(row)"
                          class="block w-full text-left focus:outline-none"
                        >
                          <div class="font-bold text-xs text-[#0A8F5C] dark:text-[#6AD18D]">
                            {{ row.app_name || '—' }}
                          </div>
                          <div
                            class="mt-0.5 font-mono text-[11px] text-[#4B6359] dark:text-[#98B3A7]"
                            :class="isTableExpanded(panel.key) ? 'break-words' : 'max-w-[220px] truncate'"
                            :title="row.prog_name"
                          >
                            {{ row.prog_name || '—' }}
                          </div>
                          <div
                            v-if="row.response_text && row.response_text !== '-OK'"
                            class="mt-0.5 font-mono text-[10px] font-semibold text-rose-600 dark:text-rose-400"
                            :class="isTableExpanded(panel.key) ? 'break-words' : 'max-w-[220px] truncate'"
                            :title="row.response_text"
                          >
                            {{ row.response_text }}
                          </div>
                          <!-- Gene - Dec 27, 2026: Show matched alert rule badge directly on flagged broker rows -->
                          <div
                            v-if="rowRuleAlert(row)"
                            class="mt-1 flex flex-wrap items-center gap-1"
                          >
                            <span
                              class="inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-[9px] font-extrabold uppercase tracking-wider"
                              :class="ruleSeverityBadgeClass(rowRuleAlert(row).highestSeverity)"
                              :title="rowRuleAlert(row).alerts.map((a) => `${a.ruleName}: ${a.message}`).join('\n')"
                            >
                              <BellRing class="h-2.5 w-2.5 shrink-0" />
                              <span class="max-w-[180px] truncate">{{ rowRuleAlert(row).alerts[0].ruleName }}</span>
                              <span v-if="rowRuleAlert(row).alerts.length > 1">+{{ rowRuleAlert(row).alerts.length - 1 }}</span>
                            </span>
                          </div>
                        </button>
                      </td>
                      <td class="whitespace-nowrap px-3 py-2 align-top">
                        <span
                          class="inline-flex items-center gap-1.5 rounded-full bg-[#F2F7F4] px-2 py-0.5 text-[10px] font-semibold text-[#10221B] dark:bg-[#182A23] dark:text-[#D9EAE1]"
                          :title="row.server_fqdn"
                        >
                          <span class="h-1.5 w-1.5 rounded-full" :style="{ backgroundColor: serverColor(row.server_name) }"></span>
                          {{ row.server_name }}
                        </span>
                      </td>
                      <td class="whitespace-nowrap px-3 py-2 align-top tabular-nums text-[11px] text-[#4B6359] dark:text-[#98B3A7]" :title="row.submitted_at">
                        {{ formatTimeOnly(row.submitted_at) }}
                      </td>
                      <td class="whitespace-nowrap px-3 py-2 align-top text-right tabular-nums">
                        <span class="inline-block rounded-md px-1.5 py-0.5 text-[11px] font-bold" :class="elapsedBadgeClass(row.elapsed_sec)">
                          {{ formatElapsed(row.elapsed_sec) }}
                        </span>
                      </td>
                      <td class="whitespace-nowrap px-3 py-2 align-top">
                        <span class="rounded-full px-2 py-0.5 text-[10px] font-bold" :class="overviewRowBadgeClass(row)">
                          {{ overviewRowBadgeLabel(row) }}
                        </span>
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        </div>

        <!-- MODE B: Full Sortable Request Table -->
        <div v-else class="min-w-0">
          <div v-if="sortedActiveRows.length === 0" class="flex flex-col items-center justify-center px-4 py-14 text-center">
            <CheckCircle2 class="h-9 w-9 text-emerald-500" />
            <p class="mt-2.5 text-sm font-bold text-[#10221B] dark:text-[#EDF5F0]">
              No requests in {{ activeTabLabel }}
            </p>
            <p class="mt-1 text-xs text-[#4B6359] dark:text-[#98B3A7]">
              {{ hasActiveFilters ? 'Try clearing or broadening your search, app, or server filter.' : 'Nothing to display in this bucket right now.' }}
            </p>
          </div>

          <div v-else class="overflow-x-auto">
            <table class="min-w-full divide-y divide-[#E2EDE7] text-left text-xs dark:divide-[#1E332B]">
              <thead class="bg-[#F6FAF8] text-[11px] font-bold uppercase tracking-wider text-[#4B6359] dark:bg-[#0F1B17] dark:text-[#98B3A7]">
                <tr>
                  <th
                    v-for="col in tableColumns"
                    :key="col.key"
                    scope="col"
                    class="whitespace-nowrap px-4 py-3"
                    :class="col.align === 'right' ? 'text-right' : ''"
                  >
                    <button
                      type="button"
                      @click="toggleSort(col.key)"
                      class="inline-flex items-center gap-1 hover:text-[#0A8F5C] dark:hover:text-[#52B667]"
                    >
                      <span>{{ col.label }}</span>
                      <ArrowUp v-if="sortBy === col.key && sortDir === 'asc'" class="h-3 w-3 text-[#0A8F5C]" />
                      <ArrowDown v-else-if="sortBy === col.key && sortDir === 'desc'" class="h-3 w-3 text-[#0A8F5C]" />
                      <ArrowUpDown v-else class="h-3 w-3 opacity-40" />
                    </button>
                  </th>
                  <th scope="col" class="whitespace-nowrap px-4 py-3 text-right">Details</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-[#E2EDE7] bg-white dark:divide-[#1E332B] dark:bg-[#121F1A]">
                <tr
                  v-for="(row, idx) in visibleActiveRows"
                  :key="`tbl-${idx}-${row.bucket}-${row.submitted_at}-${row.app_name}-${row.prog_name}`"
                  @click="openInspector(row)"
                  class="cursor-pointer transition hover:bg-[#F4FAF6] dark:hover:bg-[#172821]"
                >
                  <td class="whitespace-nowrap px-4 py-2.5">
                    <span class="inline-flex items-center gap-1.5 font-bold text-[#0A8F5C] dark:text-[#6AD18D]">
                      {{ row.app_name || '—' }}
                    </span>
                  </td>
                  <td class="max-w-[320px] truncate px-4 py-2.5 font-mono text-[11px] text-[#10221B] dark:text-[#EDF5F0]" :title="row.prog_name">
                    {{ row.prog_name || '—' }}
                  </td>
                  <td class="whitespace-nowrap px-4 py-2.5">
                    <span
                      class="inline-flex items-center gap-1.5 rounded-full bg-[#F2F7F4] px-2.5 py-0.5 text-[11px] font-semibold text-[#10221B] dark:bg-[#182A23] dark:text-[#D9EAE1]"
                      :title="row.server_fqdn"
                    >
                      <span class="h-1.5 w-1.5 rounded-full" :style="{ backgroundColor: serverColor(row.server_name) }"></span>
                      {{ row.server_name }}
                    </span>
                  </td>
                  <td class="whitespace-nowrap px-4 py-2.5 tabular-nums text-[#4B6359] dark:text-[#98B3A7]" :title="row.submitted_at">
                    {{ formatTimeOnly(row.submitted_at) }}
                  </td>
                  <td class="whitespace-nowrap px-4 py-2.5 text-right tabular-nums">
                    <span class="inline-block rounded-md px-2 py-0.5 text-[11px] font-bold" :class="elapsedBadgeClass(row.elapsed_sec)">
                      {{ formatElapsed(row.elapsed_sec) }}
                    </span>
                  </td>
                  <td class="whitespace-nowrap px-4 py-2.5">
                    <div class="flex flex-wrap items-center gap-1.5">
                      <span class="rounded-full px-2 py-0.5 text-[10px] font-bold" :class="statusBadgeClass(row)">
                        {{ formatStatusLabel(row) }}
                      </span>
                      <span
                        v-if="row.response_text && row.response_text !== '-OK'"
                        class="max-w-[180px] truncate rounded bg-rose-50 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-rose-700 dark:bg-rose-950/60 dark:text-rose-300"
                        :title="row.response_text"
                      >
                        {{ row.response_text }}
                      </span>
                    </div>
                  </td>
                  <td class="whitespace-nowrap px-4 py-2.5 text-right">
                    <button
                      type="button"
                      @click.stop="openInspector(row)"
                      class="inline-flex items-center gap-1 rounded-lg border border-[#DCEAE2] px-2 py-1 text-[11px] font-semibold text-[#4B6359] transition hover:border-[#0A8F5C] hover:text-[#0A8F5C] dark:border-[#1E332B] dark:text-[#98B3A7] dark:hover:text-[#6AD18D]"
                    >
                      Inspect
                      <ChevronRight class="h-3 w-3" />
                    </button>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>

          <!-- Table Footer / Pagination -->
          <div
            v-if="sortedActiveRows.length > 0"
            class="flex flex-wrap items-center justify-between gap-2 border-t border-[#E2EDE7] bg-[#F9FCFA] px-4 py-2.5 text-xs text-[#4B6359] dark:border-[#1E332B] dark:bg-[#0F1B17] dark:text-[#98B3A7]"
          >
            <span class="tabular-nums">
              Showing <strong>{{ visibleActiveRows.length }}</strong> of <strong>{{ sortedActiveRows.length }}</strong> requests in {{ activeTabLabel }}
            </span>
            <div v-if="sortedActiveRows.length > visibleLimit" class="flex items-center gap-2">
              <button
                type="button"
                @click="visibleLimit += 50"
                class="rounded-lg border border-[#DCEAE2] bg-white px-2.5 py-1 text-xs font-semibold text-[#10221B] hover:bg-[#ECF7F1] dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#EDF5F0]"
              >
                Show 50 more
              </button>
              <button
                type="button"
                @click="visibleLimit = sortedActiveRows.length"
                class="rounded-lg px-2 py-1 text-xs font-semibold text-[#0A8F5C] hover:underline dark:text-[#52B667]"
              >
                Show all
              </button>
            </div>
          </div>
        </div>
      </section>
    </template>

    <!-- Slide-Over Request & Engine Inspector Drawer -->
    <Teleport to="body">
      <div
        v-if="inspectorRow"
        class="fixed inset-0 z-50 flex justify-end bg-black/45 backdrop-blur-[1px]"
        @click.self="closeInspector"
      >
        <div
          class="flex h-full w-full max-w-xl flex-col border-l border-[#E2EDE7] bg-white shadow-2xl dark:border-[#1E332B] dark:bg-[#101C17]"
          role="dialog"
          aria-modal="true"
          aria-label="Broker request and engine inspector"
        >
          <!-- Drawer Header -->
          <div class="flex items-start justify-between gap-3 border-b border-[#E2EDE7] px-5 py-4 dark:border-[#1E332B]">
            <div class="min-w-0">
              <div class="flex flex-wrap items-center gap-2">
                <h2 class="truncate text-base font-extrabold text-[#10221B] dark:text-[#EDF5F0]">
                  {{ inspectorRow.app_name || 'Unknown Application' }}
                </h2>
                <span class="rounded-full px-2 py-0.5 text-[10px] font-bold" :class="statusBadgeClass(inspectorRow)">
                  {{ formatStatusLabel(inspectorRow) }}
                </span>
              </div>
              <p class="mt-0.5 truncate font-mono text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
                {{ inspectorRow.server_fqdn }}
              </p>
            </div>
            <button
              type="button"
              @click="closeInspector"
              aria-label="Close inspector"
              class="rounded-lg p-1.5 text-[#4B6359] transition hover:bg-[#ECF7F1] hover:text-[#10221B] dark:text-[#98B3A7] dark:hover:bg-[#172821]"
            >
              <X class="h-4 w-4" />
            </button>
          </div>

          <!-- Drawer Body -->
          <div class="flex-1 space-y-5 overflow-y-auto p-5">
            <!-- Selected Request Metadata -->
            <div class="grid grid-cols-2 gap-3 rounded-2xl border border-[#E2EDE7] bg-[#F9FCFA] p-4 text-xs dark:border-[#1E332B] dark:bg-[#0D1713]">
              <div class="col-span-2">
                <div class="text-[10px] font-bold uppercase tracking-wider text-[#4B6359] dark:text-[#98B3A7]">Program</div>
                <div class="mt-0.5 break-all font-mono font-semibold text-[#10221B] dark:text-[#EDF5F0]">
                  {{ inspectorRow.prog_name || '—' }}
                </div>
              </div>
              <div>
                <div class="text-[10px] font-bold uppercase tracking-wider text-[#4B6359] dark:text-[#98B3A7]">Submitted</div>
                <div class="mt-0.5 font-semibold tabular-nums text-[#10221B] dark:text-[#EDF5F0]">
                  {{ formatFullTimestamp(inspectorRow.submitted_at) }}
                </div>
              </div>
              <div>
                <div class="text-[10px] font-bold uppercase tracking-wider text-[#4B6359] dark:text-[#98B3A7]">Elapsed</div>
                <div class="mt-0.5">
                  <span class="inline-block rounded-md px-2 py-0.5 text-xs font-bold tabular-nums" :class="elapsedBadgeClass(inspectorRow.elapsed_sec)">
                    {{ formatElapsed(inspectorRow.elapsed_sec) }}
                  </span>
                </div>
              </div>
              <div>
                <div class="text-[10px] font-bold uppercase tracking-wider text-[#4B6359] dark:text-[#98B3A7]">Bucket</div>
                <div class="mt-0.5 font-semibold text-[#10221B] dark:text-[#EDF5F0]">
                  {{ bucketLabel(inspectorRow.bucket) }}
                </div>
              </div>
              <div>
                <div class="text-[10px] font-bold uppercase tracking-wider text-[#4B6359] dark:text-[#98B3A7]">Response</div>
                <div class="mt-0.5 font-mono font-semibold text-[#10221B] dark:text-[#EDF5F0]">
                  {{ inspectorRow.response_text || '—' }}
                </div>
              </div>
            </div>

            <!-- Gene - Dec 30, 2026: 1-click jump from running/failed Broker program to Database Map, Converted T-SQL, and APIs -->
            <div
              v-if="inspectorProgramMatch?.found && inspectorProgramMatch.program"
              class="rounded-2xl border border-purple-200 bg-purple-50/55 p-4 text-xs space-y-2.5 dark:border-purple-900/60 dark:bg-purple-950/30"
            >
              <div class="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <div class="text-[10px] font-bold uppercase tracking-wider text-purple-800 dark:text-purple-300">
                    Matched uniPaaS Program in Database Map
                  </div>
                  <div class="mt-0.5 font-bold text-[#10221B] dark:text-[#EDF5F0]">
                    #{{ inspectorProgramMatch.program.program_id }} {{ inspectorProgramMatch.program.name }}
                    <span v-if="inspectorProgramMatch.program.folder_name" class="font-normal text-[#4B6359] dark:text-[#98B3A7]">
                      &middot; {{ inspectorProgramMatch.program.folder_name }}
                    </span>
                  </div>
                </div>
                <div class="flex flex-wrap items-center gap-1.5">
                  <RouterLink
                    :to="{ path: '/studio/schema-map', query: { tab: 'programs', prog: String(inspectorProgramMatch.program.program_id) } }"
                    @click="closeInspector"
                    class="myflo-btn-secondary !px-2.5 !py-1 !text-[11px]"
                  >
                    Program Map &rarr;
                  </RouterLink>
                  <RouterLink
                    v-if="inspectorProgramMatch.program.sql_task_count > 0"
                    :to="{ path: '/studio/schema-map', query: { tab: 'sql', prog: String(inspectorProgramMatch.program.program_id) } }"
                    @click="closeInspector"
                    class="myflo-btn-primary !px-2.5 !py-1 !text-[11px]"
                  >
                    Converted T-SQL ({{ inspectorProgramMatch.program.sql_task_count }})
                  </RouterLink>
                </div>
              </div>
              <div v-if="inspectorProgramMatch.tables?.length || inspectorProgramMatch.api_endpoints?.length" class="flex flex-wrap gap-1.5">
                <RouterLink
                  v-for="tbl in inspectorProgramMatch.tables"
                  :key="`ipm-t-${tbl.id}`"
                  :to="{ path: '/studio/schema-map', query: { tab: 'tables', table: String(tbl.id) } }"
                  @click="closeInspector"
                  class="rounded-full border border-blue-200 bg-white px-2 py-0.5 font-mono text-[10px] font-semibold text-blue-800 hover:bg-blue-50 dark:border-blue-900/60 dark:bg-[#121F1A] dark:text-blue-300"
                >
                  {{ tbl.name }}<span v-if="tbl.has_write" class="ml-0.5 text-amber-700 dark:text-amber-300">(W)</span>
                </RouterLink>
                <RouterLink
                  v-for="ep in inspectorProgramMatch.api_endpoints"
                  :key="`ipm-ep-${ep.id}`"
                  :to="{ path: '/studio/api-catalog', query: { endpoint: String(ep.id) } }"
                  @click="closeInspector"
                  class="rounded-full border border-emerald-200 bg-white px-2 py-0.5 font-mono text-[10px] font-semibold text-emerald-800 hover:bg-emerald-50 dark:border-emerald-900/60 dark:bg-[#121F1A] dark:text-emerald-300"
                >
                  {{ ep.http_method }} {{ ep.route }}
                </RouterLink>
              </div>
            </div>

            <!-- Live Engine Details (GetBrokerDetails) -->
            <div class="rounded-2xl border border-[#E2EDE7] bg-white p-4 dark:border-[#1E332B] dark:bg-[#121F1A]">
              <div class="flex items-center justify-between gap-2">
                <div>
                  <h3 class="text-xs font-bold uppercase tracking-wider text-[#10221B] dark:text-[#EDF5F0]">
                    Engine Pool Details
                  </h3>
                  <p class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
                    Live PIDs &amp; request counters for {{ inspectorRow.app_name }} on {{ inspectorRow.server_name }}
                  </p>
                </div>
                <button
                  type="button"
                  @click="loadEngineDetails(inspectorRow)"
                  :disabled="detailsLoading"
                  class="myflo-btn-secondary !px-2.5 !py-1 !text-[11px]"
                >
                  <RefreshCw class="h-3 w-3" :class="{ 'animate-spin': detailsLoading }" />
                  Retry
                </button>
              </div>

              <div v-if="detailsLoading" class="mt-3 space-y-2">
                <div class="h-8 animate-pulse rounded-lg bg-[#EEF5F1] dark:bg-[#182A23]"></div>
                <div class="h-8 animate-pulse rounded-lg bg-[#EEF5F1] dark:bg-[#182A23]"></div>
              </div>

              <div
                v-else-if="engineDetails && engineDetails.available && engineDetails.items.length > 0"
                class="mt-3 overflow-x-auto"
              >
                <table class="min-w-full divide-y divide-[#E2EDE7] text-xs dark:divide-[#1E332B]">
                  <thead class="bg-[#F6FAF8] text-[10px] font-bold uppercase text-[#4B6359] dark:bg-[#0F1B17] dark:text-[#98B3A7]">
                    <tr>
                      <th class="px-2.5 py-2 text-left">PID</th>
                      <th class="px-2 py-2 text-right" title="Current">C</th>
                      <th class="px-2 py-2 text-right" title="Peak">P</th>
                      <th class="px-2 py-2 text-right" title="Max">M</th>
                      <th class="px-2 py-2 text-right" title="Last 24 Hours">24h</th>
                      <th class="px-2 py-2 text-right" title="Failed">F</th>
                      <th class="px-2 py-2 text-right" title="Total">Total</th>
                      <th class="px-2 py-2 text-right">Cmd</th>
                    </tr>
                  </thead>
                  <tbody class="divide-y divide-[#E2EDE7] tabular-nums dark:divide-[#1E332B]">
                    <tr v-for="(eng, i) in engineDetails.items" :key="`${eng.pid}-${i}`">
                      <td class="px-2.5 py-2 font-mono font-bold text-[#10221B] dark:text-[#EDF5F0]">{{ eng.pid }}</td>
                      <td class="px-2 py-2 text-right">{{ eng.current }}</td>
                      <td class="px-2 py-2 text-right">{{ eng.peak }}</td>
                      <td class="px-2 py-2 text-right">{{ eng.max }}</td>
                      <td class="px-2 py-2 text-right">{{ eng.last_24h }}</td>
                      <td class="px-2 py-2 text-right" :class="eng.failed > 0 ? 'font-bold text-rose-600 dark:text-rose-400' : ''">
                        {{ eng.failed }}
                      </td>
                      <td class="px-2 py-2 text-right">{{ eng.total }}</td>
                      <td class="px-2 py-2 text-right">
                        <button
                          type="button"
                          @click="copyText(`taskkill /f /pid ${eng.pid}`, `pid-${eng.pid}`)"
                          class="rounded border border-[#DCEAE2] px-1.5 py-0.5 text-[10px] font-semibold text-[#4B6359] hover:border-[#0A8F5C] hover:text-[#0A8F5C] dark:border-[#1E332B] dark:text-[#98B3A7]"
                          title="Copy single-PID taskkill command"
                        >
                          {{ copiedKey === `pid-${eng.pid}` ? 'Copied' : 'Kill cmd' }}
                        </button>
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>

              <div
                v-else-if="engineDetails && engineDetails.available && engineDetails.items.length === 0"
                class="mt-3 rounded-xl border border-dashed border-[#DCEAE2] p-3 text-xs text-[#4B6359] dark:border-[#1E332B] dark:text-[#98B3A7]"
              >
                No active engine rows returned for {{ inspectorRow.app_name }} on {{ inspectorRow.server_name }}.
              </div>

              <div
                v-else-if="engineDetails && !engineDetails.available"
                class="mt-3 flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50/80 p-3 text-xs text-amber-900 dark:border-amber-900/60 dark:bg-amber-950/35 dark:text-amber-200"
              >
                <AlertTriangle class="mt-0.5 h-4 w-4 shrink-0 text-amber-600 dark:text-amber-400" />
                <div class="min-w-0">
                  <div class="font-semibold">Engine wrapper unavailable</div>
                  <p class="mt-0.5 text-[11px] opacity-90">{{ engineDetails.message }}</p>
                </div>
              </div>
            </div>

            <!-- Related Live Requests for this App -->
            <div class="rounded-2xl border border-[#E2EDE7] bg-white p-4 dark:border-[#1E332B] dark:bg-[#121F1A]">
              <div class="flex items-center justify-between gap-2">
                <h3 class="text-xs font-bold uppercase tracking-wider text-[#10221B] dark:text-[#EDF5F0]">
                  Other Live Activity for {{ inspectorRow.app_name }}
                </h3>
                <span class="rounded-full bg-[#ECF7F1] px-2 py-0.5 text-[10px] font-bold tabular-nums text-[#0A8F5C] dark:bg-[#173026] dark:text-[#72CA9B]">
                  {{ relatedAppRequests.length }}
                </span>
              </div>

              <div v-if="relatedAppRequests.length === 0" class="mt-2.5 text-xs text-[#4B6359] dark:text-[#98B3A7]">
                No other requests for this application in the current snapshot.
              </div>
              <div v-else class="mt-2.5 divide-y divide-[#E2EDE7] max-h-52 overflow-y-auto dark:divide-[#1E332B]">
                <div
                  v-for="(rel, i) in relatedAppRequests.slice(0, 15)"
                  :key="`rel-${i}-${rel.bucket}-${rel.submitted_at}`"
                  class="flex items-center justify-between gap-2 py-2 text-xs"
                >
                  <div class="min-w-0">
                    <div class="truncate font-mono text-[11px] font-semibold text-[#10221B] dark:text-[#EDF5F0]">
                      {{ rel.prog_name || '—' }}
                    </div>
                    <div class="mt-0.5 flex items-center gap-1.5 text-[10px] text-[#4B6359] dark:text-[#98B3A7]">
                      <span>{{ bucketLabel(rel.bucket) }}</span>
                      <span>&bull;</span>
                      <span>{{ rel.server_name }}</span>
                      <span>&bull;</span>
                      <span class="tabular-nums">{{ formatTimeOnly(rel.submitted_at) }}</span>
                    </div>
                  </div>
                  <div class="flex items-center gap-1.5 shrink-0 tabular-nums">
                    <span class="rounded px-1.5 py-0.5 text-[10px] font-bold" :class="elapsedBadgeClass(rel.elapsed_sec)">
                      {{ formatElapsed(rel.elapsed_sec) }}
                    </span>
                    <span class="rounded-full px-1.5 py-0.5 text-[10px] font-bold" :class="statusBadgeClass(rel)">
                      {{ formatStatusLabel(rel) }}
                    </span>
                  </div>
                </div>
              </div>
            </div>

            <!-- Ready-to-Run Diagnostic SQL Snippet -->
            <div class="rounded-2xl border border-[#E2EDE7] bg-white p-4 dark:border-[#1E332B] dark:bg-[#121F1A]">
              <div class="flex items-center justify-between gap-2">
                <div class="flex items-center gap-1.5">
                  <Terminal class="h-3.5 w-3.5 text-[#0A8F5C]" />
                  <h3 class="text-xs font-bold uppercase tracking-wider text-[#10221B] dark:text-[#EDF5F0]">
                    Quick Diagnostic SQL
                  </h3>
                </div>
                <button
                  type="button"
                  @click="copyText(diagnosticSql, 'sql')"
                  class="inline-flex items-center gap-1 rounded-lg border border-[#DCEAE2] px-2.5 py-1 text-[11px] font-semibold text-[#10221B] hover:border-[#0A8F5C] hover:text-[#0A8F5C] dark:border-[#1E332B] dark:text-[#EDF5F0]"
                >
                  <Check v-if="copiedKey === 'sql'" class="h-3 w-3 text-[#0A8F5C]" />
                  <Copy v-else class="h-3 w-3" />
                  <span>{{ copiedKey === 'sql' ? 'Copied' : 'Copy SQL' }}</span>
                </button>
              </div>
              <pre class="mt-2.5 overflow-x-auto rounded-xl bg-[#0E1A15] p-3 font-mono text-[11px] leading-relaxed text-[#D7EFE1]"><code>{{ diagnosticSql }}</code></pre>
            </div>
          </div>

          <!-- Drawer Footer -->
          <div class="flex items-center justify-between gap-2 border-t border-[#E2EDE7] px-5 py-3 dark:border-[#1E332B]">
            <button
              type="button"
              @click="focusFromInspector"
              class="myflo-btn-secondary !px-3 !py-1.5 !text-xs"
            >
              Filter Dashboard to {{ inspectorRow.app_name }}
            </button>
            <button type="button" @click="closeInspector" class="myflo-btn-primary !px-4 !py-1.5 !text-xs">
              Close
            </button>
          </div>
        </div>
      </div>
    </Teleport>
    <!-- Gene - Dec 27, 2026: Clickable Alert Cause Drawer opened from top-bar Alert Pill -->
    <BrokerAlertDrawer
      :open="brokerAlerts.drawerOpen"
      :alerts="activeScopedAlerts"
      :rules-by-id="brokerAlerts.rulesById"
      :snoozed-count="brokerAlerts.snoozedAlertsCount"
      :sound-enabled="brokerAlerts.soundEnabled"
      :desktop-enabled="brokerAlerts.desktopEnabled"
      :desktop-permission="brokerAlerts.desktopPermission"
      :recent-history="brokerAlerts.recentHistory"
      :is-on-monitor-page="true"
      @close="brokerAlerts.closeDrawer()"
      @toggle-sound="handleToggleSound"
      @test-sound="handleTestSound"
      @toggle-desktop="handleToggleDesktop"
      @snooze="brokerAlerts.snoozeAlert($event, 15)"
      @clear-snoozes="brokerAlerts.clearSnoozes()"
      @manage-rules="openRulesFromDrawer"
      @jump-table="jumpFromDrawer"
      @filter-app="filterAppFromDrawer"
      @inspect-row="inspectRowFromDrawer"
    />

    <!-- Gene - Dec 27, 2026: Alert & Warning Rules Manager Modal -->
    <BrokerAlertRulesModal
      :open="rulesModalOpen"
      :rules-payload="brokerAlerts.rulesPayload"
      :match-count-by-rule-id="ruleEvaluation.matchCountByRuleId"
      :saving="brokerAlerts.rulesSaving"
      @close="rulesModalOpen = false"
      @save="saveAlertRules"
      @reset="resetAlertRules"
    />

    <!-- Gene - Dec 30, 2026: Persistent SQLite Telemetry History, Incidents, and Webhook/Email Hooks Modal -->
    <BrokerHistoryIncidentsModal
      :open="historyModalOpen"
      @close="historyModalOpen = false"
      @incidents-changed="loadSnapshot(false)"
    />
  </div>
</template>

<script setup>
// Gene - Dec 26, 2026: Live Broker Monitor Studio view proxying WebBrokerMonitorV2 through FastAPI
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import {
  Activity,
  AlertTriangle,
  ArrowDown,
  ArrowUp,
  ArrowUpDown,
  Bell,
  BellOff,
  BellRing,
  BookMarked,
  Check,
  CheckCircle2,
  ChevronRight,
  Clock,
  Columns2,
  Copy,
  Layers,
  Lock,
  Maximize2,
  Minimize2,
  Pause,
  Play,
  RefreshCw,
  Search,
  Terminal,
  Volume2,
  VolumeX,
  WifiOff,
  X,
  Zap
} from 'lucide-vue-next'
// Gene - Dec 26, 2026: Multi-mode selectable chart panel (Traffic, Up/Down Diff, Server Uptime, Load Share, Top Apps)
import BrokerChartPanel from '@/components/studio/BrokerChartPanel.vue'
// Gene - Dec 27, 2026: Configurable Broker Monitor alert & warning rules engine, cause drawer, and editor modal
import BrokerAlertDrawer from '@/components/studio/BrokerAlertDrawer.vue'
import BrokerAlertRulesModal from '@/components/studio/BrokerAlertRulesModal.vue'
import BrokerHistoryIncidentsModal from '@/components/studio/BrokerHistoryIncidentsModal.vue'
import { brokerRowSignature, evaluateBrokerRules } from '@/utils/brokerAlertRules'
import { apiRequest } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import { useBrokerAlertsStore } from '@/stores/brokerAlerts'
import { useUiStore } from '@/stores/ui'

const auth = useAuthStore()
const brokerAlerts = useBrokerAlertsStore()
const ui = useUiStore()

const snapshot = ref(null)
const loading = ref(false)
const loadError = ref('')
// Gene - Dec 30, 2026: Telemetry history/incidents modal state and Database Map program match for Inspector
const historyModalOpen = ref(false)
const inspectorProgramMatch = ref(null)

// Polling state
const pollIntervalSec = ref(30)
const paused = ref(false)
const countdownSec = ref(30)
let tickTimer = null

// Gene - Dec 26, 2026: Selectable chart modes, compare toggle, and multi-server scope
const primaryChartMode = ref('traffic') // 'traffic' | 'diff' | 'uptime' | 'load' | 'apps'
const secondaryChartMode = ref('diff')
const compareMode = ref(false)
const trafficWindowMin = ref(120) // 30 | 60 | 120
// Gene - Dec 26, 2026: Shared & persisted 24h / 12h time format for chart bottom axis
function loadSavedChartTimeFormat() {
  try {
    const saved = typeof localStorage !== 'undefined' ? localStorage.getItem('myflo_broker_chart_time_format') : null
    return saved === '12h' ? '12h' : '24h'
  } catch {
    return '24h'
  }
}

const chartTimeFormat = ref(loadSavedChartTimeFormat()) // '24h' | '12h'

watch(chartTimeFormat, (val) => {
  try {
    if (typeof localStorage !== 'undefined') {
      localStorage.setItem('myflo_broker_chart_time_format', val === '12h' ? '12h' : '24h')
    }
  } catch {
    // Gene - Dec 26, 2026: Ignore storage quota or restricted iframe errors
  }
})

// Unified filters (synchronized across charts, fleet list, and request tables)
const searchQuery = ref('')
const selectedApp = ref('')
const selectedServers = ref([]) // empty = all servers; non-empty = checked subset

// Request workspace view state
const viewMode = ref('overview') // 'overview' | 'table'
// Gene - Dec 27, 2026: Track optional inline full-width/full-height expansion, non-empty filter, and jump highlight across the 6 tables
const expandedTables = ref({})
const onlyActiveTables = ref(false)
const highlightedTableKey = ref('')
let highlightResetTimer = null
const activeTab = ref('attention') // 'attention' | 'failed' | 'inUse' | 'inProgress' | 'long' | 'autoBatch' | 'latest'
const sortBy = ref('submitted_at')
const sortDir = ref('desc')
const visibleLimit = ref(50)

// Inspector slide-over state
const inspectorRow = ref(null)
const detailsLoading = ref(false)
const engineDetails = ref(null)
const copiedKey = ref('')
let copyResetTimer = null

// Gene - Dec 27, 2026: Alert rules editor modal toggle (state shared via useBrokerAlertsStore)
const rulesModalOpen = ref(false)

// Curated palette with high contrast across light and dark backgrounds
const SERVER_PALETTE = [
  '#0A8F5C', // myFLO Emerald
  '#0EA5E9', // Sky Blue
  '#8B5CF6', // Violet
  '#F59E0B', // Amber
  '#EC4899', // Pink
  '#14B8A6', // Teal
  '#F97316', // Orange
  '#6366F1', // Indigo
  '#22C55E', // Green
  '#EF4444'  // Rose
]

const BUCKET_META = {
  attention: { label: 'All Attention' },
  failed: { label: 'Failed (1h)' },
  inUse: { label: 'App In Use (1h)' },
  inProgress: { label: 'In Progress' },
  long: { label: 'Long (>10s)' },
  autoBatch: { label: 'Auto Batch' },
  latest: { label: 'Latest' }
}

const tableColumns = [
  { key: 'app_name', label: 'App', align: 'left' },
  { key: 'prog_name', label: 'Program', align: 'left' },
  { key: 'server_name', label: 'Server', align: 'left' },
  { key: 'submitted_at', label: 'Time', align: 'left' },
  { key: 'elapsed_sec', label: 'Elapsed', align: 'right' },
  { key: 'status', label: 'Status / Response', align: 'left' }
]

const summary = computed(() => snapshot.value?.summary || {
  failed_count: 0,
  in_use_count: 0,
  in_progress_count: 0,
  long_count: 0,
  auto_batch_count: 0,
  latest_count: 0,
  attention_count: 0,
  longest_in_progress_sec: 0,
  longest_request_sec: 0,
  current_rpm: 0,
  peak_rpm: 0,
  avg_rpm: 0,
  total_window_requests: 0,
  server_count: 0,
  unique_apps: [],
  health_state: 'healthy'
})

const servers = computed(() => snapshot.value?.servers || [])
const uniqueApps = computed(() => summary.value.unique_apps || [])
const trafficSeries = computed(() => snapshot.value?.traffic?.series || [])

const fleetPeakRpm = computed(() => {
  const maxLatest = Math.max(...servers.value.map((s) => Number(s.latest_rpm || 0)), 0)
  return maxLatest > 0 ? maxLatest : Math.max(...servers.value.map((s) => Number(s.peak_rpm || 0)), 1)
})

const serverColorMap = computed(() => {
  const map = new Map()
  const names = new Set()
  for (const s of servers.value) names.add(s.server_name)
  for (const s of trafficSeries.value) names.add(s.server_name)
  const ordered = [...names].sort((a, b) => a.localeCompare(b))
  ordered.forEach((name, idx) => {
    map.set(name, SERVER_PALETTE[idx % SERVER_PALETTE.length])
  })
  return map
})

function serverColor(name) {
  return serverColorMap.value.get(name) || '#0A8F5C'
}

// Gene - Dec 26, 2026: Plain object color map and host group presets for multi-server checking
const serverColorObject = computed(() => Object.fromEntries(serverColorMap.value.entries()))
const webServers = computed(() => servers.value.filter((s) => s.role === 'web').map((s) => s.server_name))
const batchServers = computed(() => servers.value.filter((s) => s.role === 'batch').map((s) => s.server_name))
const activeNowServers = computed(() =>
  servers.value.filter((s) => Number(s.latest_rpm || 0) > 0 || Number(s.in_progress || 0) > 0).map((s) => s.server_name)
)
const issueServers = computed(() =>
  servers.value
    .filter((s) => s.status === 'critical' || s.status === 'warning' || Number(s.silent_minutes_trailing || 0) >= 5)
    .map((s) => s.server_name)
)

const activePreset = computed(() => {
  const sel = selectedServers.value
  if (sel.length === 0) return 'all'
  const selSet = new Set(sel)
  const matches = (list) => list.length > 0 && list.length === selSet.size && list.every((n) => selSet.has(n))
  if (matches(webServers.value)) return 'web'
  if (matches(batchServers.value)) return 'batch'
  if (matches(activeNowServers.value)) return 'active'
  if (matches(issueServers.value)) return 'issues'
  return 'custom'
})

const serverSelectValue = computed(() => {
  if (selectedServers.value.length === 0) return ''
  if (selectedServers.value.length === 1) return selectedServers.value[0]
  return '__multi__'
})

function isServerChecked(name) {
  return selectedServers.value.length === 0 || selectedServers.value.includes(name)
}

function presetBtnClass(active) {
  return active
    ? 'border-[#0A8F5C] bg-[#ECF7F1] text-[#077349] dark:border-[#52B667] dark:bg-[#173026] dark:text-[#72CA9B]'
    : 'border-[#E2EDE7] bg-white text-[#4B6359] hover:border-[#0A8F5C]/50 hover:text-[#10221B] dark:border-[#1E332B] dark:bg-[#0F1B17] dark:text-[#98B3A7] dark:hover:text-[#EDF5F0]'
}

function selectServerPreset(preset) {
  if (preset === 'all') {
    selectedServers.value = []
  } else if (preset === 'web') {
    selectedServers.value = [...webServers.value]
  } else if (preset === 'batch') {
    selectedServers.value = [...batchServers.value]
  } else if (preset === 'active') {
    selectedServers.value = [...activeNowServers.value]
  } else if (preset === 'issues') {
    selectedServers.value = [...issueServers.value]
  }
}

function handleServerDropdownChange(val) {
  if (!val) {
    selectedServers.value = []
  } else if (val !== '__multi__') {
    selectedServers.value = [val]
  }
}

function focusAppFilter(appName) {
  selectedApp.value = appName || ''
  viewMode.value = 'table'
  activeTab.value = 'latest'
}

const connectionBadge = computed(() => {
  if (!snapshot.value && loadError.value) {
    return {
      label: 'Disconnected',
      pulse: false,
      dotClass: 'bg-rose-500',
      classes: 'bg-rose-50 text-rose-700 ring-rose-500/20 dark:bg-rose-950/60 dark:text-rose-300'
    }
  }
  if (snapshot.value?.stale) {
    return {
      label: 'Reconnecting',
      pulse: true,
      dotClass: 'bg-amber-500',
      classes: 'bg-amber-50 text-amber-800 ring-amber-500/25 dark:bg-amber-950/60 dark:text-amber-300'
    }
  }
  if (paused.value) {
    return {
      label: 'Paused',
      pulse: false,
      dotClass: 'bg-slate-400',
      classes: 'bg-slate-100 text-slate-700 ring-slate-400/30 dark:bg-slate-800 dark:text-slate-300'
    }
  }
  return {
    label: 'Live',
    pulse: true,
    dotClass: 'bg-emerald-500',
    classes: 'bg-emerald-50 text-emerald-700 ring-emerald-500/25 dark:bg-emerald-950/60 dark:text-emerald-300'
  }
})

const healthBadge = computed(() => {
  // Gene - Dec 27, 2026: Elevate top Fleet Health pill when any alert rule fires
  if (scopedAlertCounts.value.critical > 0) {
    return {
      label: `Critical Alert (${scopedAlertCounts.value.critical})`,
      icon: AlertTriangle,
      classes: 'bg-rose-50 text-rose-700 ring-rose-500/25 dark:bg-rose-950/60 dark:text-rose-300'
    }
  }
  const state = summary.value.health_state
  if (state === 'critical') {
    return {
      label: 'Failures Detected',
      icon: AlertTriangle,
      classes: 'bg-rose-50 text-rose-700 ring-rose-500/25 dark:bg-rose-950/60 dark:text-rose-300'
    }
  }
  if (scopedAlertCounts.value.warning > 0) {
    return {
      label: `Rule Warnings (${scopedAlertCounts.value.warning})`,
      icon: AlertTriangle,
      classes: 'bg-amber-50 text-amber-800 ring-amber-500/25 dark:bg-amber-950/60 dark:text-amber-300'
    }
  }
  if (state === 'warning') {
    return {
      label: 'Slow Requests Active',
      icon: Clock,
      classes: 'bg-amber-50 text-amber-800 ring-amber-500/25 dark:bg-amber-950/60 dark:text-amber-300'
    }
  }
  return {
    label: 'All Clear',
    icon: CheckCircle2,
    classes: 'bg-[#ECF7F1] text-[#077349] ring-[#0A8F5C]/25 dark:bg-[#173026] dark:text-[#72CA9B]'
  }
})

const lastSyncedLabel = computed(() => {
  const iso = snapshot.value?.fetched_at
  if (!iso) return ''
  const dt = new Date(iso)
  if (Number.isNaN(dt.getTime())) return ''
  return dt.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })
})

const kpiCards = computed(() => [
  {
    key: 'failed',
    bucket: 'failed',
    label: 'Failed (1h)',
    value: summary.value.failed_count,
    sublabel: summary.value.failed_count > 0 ? 'Click to triage errors' : 'No errors last hour',
    icon: AlertTriangle,
    gradient: 'from-rose-500 to-red-500',
    iconBox: 'bg-rose-50 text-rose-600 ring-rose-500/15 dark:bg-rose-950/60 dark:text-rose-400',
    valueClass: summary.value.failed_count > 0 ? 'text-rose-600 dark:text-rose-400' : 'text-[#10221B] dark:text-[#EDF5F0]',
    alertRing: summary.value.failed_count > 0
  },
  {
    key: 'inUse',
    bucket: 'inUse',
    label: 'App In Use (1h)',
    value: summary.value.in_use_count,
    sublabel: 'INF-APP-IN-USE',
    icon: Lock,
    gradient: 'from-orange-400 to-amber-500',
    iconBox: 'bg-orange-50 text-orange-600 ring-orange-500/15 dark:bg-orange-950/60 dark:text-orange-400',
    valueClass: summary.value.in_use_count > 0 ? 'text-orange-600 dark:text-orange-400' : 'text-[#10221B] dark:text-[#EDF5F0]',
    alertRing: summary.value.in_use_count > 0
  },
  {
    key: 'inProgress',
    bucket: 'inProgress',
    label: 'In Progress',
    value: summary.value.in_progress_count,
    sublabel: summary.value.in_progress_count > 0
      ? `Longest: ${summary.value.longest_in_progress_sec}s`
      : 'Idle queue',
    icon: Activity,
    gradient: 'from-sky-400 to-blue-500',
    iconBox: 'bg-sky-50 text-sky-600 ring-sky-500/15 dark:bg-sky-950/60 dark:text-sky-400',
    valueClass: 'text-sky-600 dark:text-sky-400',
    alertRing: false
  },
  {
    key: 'long',
    bucket: 'long',
    label: 'Long (>10s)',
    value: summary.value.long_count,
    sublabel: summary.value.long_count > 0
      ? `Max elapsed: ${summary.value.longest_request_sec}s`
      : 'All under 10s',
    icon: Clock,
    gradient: 'from-amber-400 to-yellow-500',
    iconBox: 'bg-amber-50 text-amber-600 ring-amber-500/15 dark:bg-amber-950/60 dark:text-amber-400',
    valueClass: summary.value.long_count > 0 ? 'text-amber-600 dark:text-amber-400' : 'text-[#10221B] dark:text-[#EDF5F0]',
    alertRing: false
  },
  {
    key: 'autoBatch',
    bucket: 'autoBatch',
    label: 'Auto Batch',
    value: summary.value.auto_batch_count,
    sublabel: 'Scheduled runners',
    icon: Layers,
    gradient: 'from-emerald-500 to-teal-400',
    iconBox: 'bg-emerald-50 text-emerald-600 ring-emerald-500/15 dark:bg-emerald-950/60 dark:text-emerald-400',
    valueClass: 'text-emerald-600 dark:text-emerald-400',
    alertRing: false
  },
  {
    key: 'throughput',
    bucket: 'latest',
    label: 'Throughput',
    value: summary.value.current_rpm,
    unit: 'req/m',
    sublabel: `Peak ${summary.value.peak_rpm} • Avg ${summary.value.avg_rpm}`,
    icon: Zap,
    gradient: 'from-violet-500 to-teal-500',
    iconBox: 'bg-violet-50 text-violet-600 ring-violet-500/15 dark:bg-violet-950/60 dark:text-violet-400',
    valueClass: 'text-[#10221B] dark:text-[#EDF5F0]',
    alertRing: false
  }
])

// Filtering across all 6 buckets (supports multi-server selection)
const hasActiveFilters = computed(() =>
  Boolean(searchQuery.value.trim() || selectedApp.value || selectedServers.value.length > 0)
)

function matchesFilters(row) {
  if (selectedServers.value.length > 0 && !selectedServers.value.includes(row.server_name)) return false
  if (selectedApp.value && row.app_name !== selectedApp.value) return false
  const q = searchQuery.value.trim().toLowerCase()
  if (!q) return true
  return (
    String(row.app_name || '').toLowerCase().includes(q) ||
    String(row.prog_name || '').toLowerCase().includes(q) ||
    String(row.server_name || '').toLowerCase().includes(q) ||
    String(row.server_fqdn || '').toLowerCase().includes(q) ||
    String(row.status || '').toLowerCase().includes(q) ||
    String(row.response_text || '').toLowerCase().includes(q)
  )
}

const filteredBuckets = computed(() => {
  const raw = snapshot.value?.buckets || {}
  return {
    failed: (raw.failed || []).filter(matchesFilters),
    inUse: (raw.inUse || []).filter(matchesFilters),
    inProgress: (raw.inProgress || []).filter(matchesFilters),
    long: (raw.long || []).filter(matchesFilters),
    autoBatch: (raw.autoBatch || []).filter(matchesFilters),
    latest: (raw.latest || []).filter(matchesFilters)
  }
})

// Gene - Dec 27, 2026: Live evaluation of configured alert & warning rules across the 6 filtered tables
const ruleEvaluation = computed(() => evaluateBrokerRules(brokerAlerts.rulesPayload, filteredBuckets.value))
const enabledAlertRulesCount = computed(() => brokerAlerts.enabledRulesCount)
const activeScopedAlerts = computed(() =>
  ruleEvaluation.value.alerts.filter((a) => !brokerAlerts.isSnoozed(a.key))
)
const scopedAlertCounts = computed(() => {
  const list = activeScopedAlerts.value
  return {
    total: list.length,
    critical: list.filter((a) => a.severity === 'critical').length,
    warning: list.filter((a) => a.severity === 'warning').length,
    info: list.filter((a) => a.severity === 'info').length
  }
})

function rowRuleAlert(row) {
  return ruleEvaluation.value.alertsByRowKey[brokerRowSignature(row)] || null
}

function ruleSeverityBadgeClass(severity) {
  if (severity === 'critical') {
    return 'bg-rose-100 text-rose-700 dark:bg-rose-950/70 dark:text-rose-300'
  }
  if (severity === 'info') {
    return 'bg-sky-100 text-sky-700 dark:bg-sky-950/70 dark:text-sky-300'
  }
  return 'bg-amber-100 text-amber-800 dark:bg-amber-950/70 dark:text-amber-300'
}

function openRulesFromDrawer() {
  brokerAlerts.closeDrawer()
  rulesModalOpen.value = true
}

function jumpFromDrawer(tableKey) {
  brokerAlerts.closeDrawer()
  viewMode.value = 'overview'
  scrollToTable(tableKey)
}

function filterAppFromDrawer(appName) {
  brokerAlerts.closeDrawer()
  selectedApp.value = appName || ''
}

function inspectRowFromDrawer(row) {
  brokerAlerts.closeDrawer()
  openInspector(row)
}

function handleToggleSound() {
  brokerAlerts.toggleSound()
  ui.notify(brokerAlerts.soundEnabled ? 'Browser alert sound enabled.' : 'Browser alert sound muted.', 'info')
}

function handleTestSound() {
  const ok = brokerAlerts.testSound('critical')
  if (!ok) {
    ui.notify('Browser audio is unavailable in this environment.', 'warning')
  }
}

async function handleToggleDesktop() {
  const res = await brokerAlerts.toggleDesktopNotifications()
  if (res.permission === 'unsupported') {
    ui.notify('Desktop notifications are not supported by this browser.', 'warning')
  } else if (res.permission === 'denied') {
    ui.notify('Chrome desktop notifications are blocked in browser site settings.', 'warning')
  } else if (res.enabled) {
    ui.notify('Chrome desktop alert popups enabled.', 'success')
  } else {
    ui.notify('Chrome desktop alert popups turned off.', 'info')
  }
}

// Gene - Dec 27, 2026: All 6 Broker Monitor tables with live alert highlights (Failed, App In Use, In Progress, Long >10s, Auto Batch, Latest)
const overviewTables = computed(() => {
  const failedRows = filteredBuckets.value.failed
  const inUseRows = filteredBuckets.value.inUse
  const inProgressRows = filteredBuckets.value.inProgress
  const longRows = filteredBuckets.value.long
  const autoBatchRows = filteredBuckets.value.autoBatch
  const latestRows = filteredBuckets.value.latest

  const maxInProgressSec = Math.max(...inProgressRows.map((r) => Number(r.elapsed_sec || 0)), 0)
  const maxLongSec = Math.max(...longRows.map((r) => Number(r.elapsed_sec || 0)), 0)
  const batchIssueCount = autoBatchRows.filter(
    (r) => String(r.status || '').toUpperCase() === 'FAILED' || Number(r.elapsed_sec || 0) > 10
  ).length
  const latestIssueCount = latestRows.filter(
    (r) => String(r.status || '').toUpperCase() === 'FAILED' || Number(r.elapsed_sec || 0) > 10
  ).length
  const idleGradient = 'from-[#D7E6DD] to-[#E6F0EA] dark:from-[#1D3229] dark:to-[#182A22]'
  const idlePill =
    'border-[#E2EDE7] bg-white text-[#4B6359] hover:border-[#0A8F5C]/50 hover:text-[#10221B] dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#98B3A7] dark:hover:text-[#EDF5F0]'
  const byTable = ruleEvaluation.value.alertsByTable

  const tables = [
    {
      key: 'failed',
      title: 'Failed (1h)',
      shortTitle: 'Failed',
      icon: AlertTriangle,
      rows: failedRows,
      hasAlert: failedRows.length > 0,
      pulse: failedRows.length > 0,
      accentGradient: failedRows.length > 0 ? 'from-rose-500 to-red-500' : idleGradient,
      cardRingClass: failedRows.length > 0
        ? 'border-rose-300 ring-1 ring-rose-400/40 dark:border-rose-700/80 dark:ring-rose-500/30'
        : 'border-[#E2EDE7] dark:border-[#1E332B]',
      headerTintClass: failedRows.length > 0 ? 'bg-rose-50/75 dark:bg-rose-950/35' : 'bg-white dark:bg-[#121F1A]',
      iconBoxClass: 'bg-rose-50 text-rose-600 dark:bg-rose-950/60 dark:text-rose-400',
      dotClass: failedRows.length > 0 ? 'bg-rose-500' : 'bg-emerald-500/70',
      countBadgeClass: failedRows.length > 0
        ? 'bg-rose-600 text-white dark:bg-rose-500'
        : 'bg-[#E6F0EA] text-[#4B6359] dark:bg-[#1A2D26] dark:text-[#98B3A7]',
      signalLabel: failedRows.length > 0 ? 'Action Needed' : 'Clear',
      signalClass: failedRows.length > 0
        ? 'bg-rose-100 text-rose-700 dark:bg-rose-950/80 dark:text-rose-300'
        : 'bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]',
      pillClass: failedRows.length > 0
        ? 'border-rose-300 bg-rose-50 text-rose-700 hover:border-rose-400 dark:border-rose-800 dark:bg-rose-950/50 dark:text-rose-300'
        : idlePill,
      jumpMeta: '',
      rowAccentClass: 'border-l-2 border-l-rose-500',
      emptySubtext: 'Zero failures in the last hour.',
      emptyFilteredSubtext: 'No failed requests match your filters.'
    },
    {
      key: 'inUse',
      title: 'App In Use (1h)',
      shortTitle: 'App In Use',
      icon: Lock,
      rows: inUseRows,
      hasAlert: inUseRows.length > 0,
      pulse: inUseRows.length > 0,
      accentGradient: inUseRows.length > 0 ? 'from-orange-400 to-amber-500' : idleGradient,
      cardRingClass: inUseRows.length > 0
        ? 'border-orange-300 ring-1 ring-orange-400/40 dark:border-orange-700/80 dark:ring-orange-500/30'
        : 'border-[#E2EDE7] dark:border-[#1E332B]',
      headerTintClass: inUseRows.length > 0 ? 'bg-orange-50/75 dark:bg-orange-950/35' : 'bg-white dark:bg-[#121F1A]',
      iconBoxClass: 'bg-orange-50 text-orange-600 dark:bg-orange-950/60 dark:text-orange-400',
      dotClass: inUseRows.length > 0 ? 'bg-orange-500' : 'bg-emerald-500/70',
      countBadgeClass: inUseRows.length > 0
        ? 'bg-orange-500 text-white dark:bg-orange-500'
        : 'bg-[#E6F0EA] text-[#4B6359] dark:bg-[#1A2D26] dark:text-[#98B3A7]',
      signalLabel: inUseRows.length > 0 ? 'Contention' : 'Clear',
      signalClass: inUseRows.length > 0
        ? 'bg-orange-100 text-orange-700 dark:bg-orange-950/80 dark:text-orange-300'
        : 'bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]',
      pillClass: inUseRows.length > 0
        ? 'border-orange-300 bg-orange-50 text-orange-700 hover:border-orange-400 dark:border-orange-800 dark:bg-orange-950/50 dark:text-orange-300'
        : idlePill,
      jumpMeta: '',
      rowAccentClass: 'border-l-2 border-l-orange-500',
      emptySubtext: 'No INF-APP-IN-USE contention in the last hour.',
      emptyFilteredSubtext: 'No App In Use requests match your filters.'
    },
    {
      key: 'inProgress',
      title: 'In Progress',
      shortTitle: 'In Progress',
      icon: Activity,
      rows: inProgressRows,
      hasAlert: maxInProgressSec > 10,
      pulse: inProgressRows.length > 0,
      accentGradient: inProgressRows.length > 0 ? 'from-sky-400 to-blue-500' : idleGradient,
      cardRingClass: maxInProgressSec > 10
        ? 'border-sky-300 ring-1 ring-sky-400/40 dark:border-sky-700/80 dark:ring-sky-500/30'
        : 'border-[#E2EDE7] dark:border-[#1E332B]',
      headerTintClass: inProgressRows.length > 0 ? 'bg-sky-50/65 dark:bg-sky-950/30' : 'bg-white dark:bg-[#121F1A]',
      iconBoxClass: 'bg-sky-50 text-sky-600 dark:bg-sky-950/60 dark:text-sky-400',
      dotClass: inProgressRows.length > 0 ? 'bg-sky-500' : 'bg-slate-400',
      countBadgeClass: inProgressRows.length > 0
        ? 'bg-sky-600 text-white dark:bg-sky-500'
        : 'bg-[#E6F0EA] text-[#4B6359] dark:bg-[#1A2D26] dark:text-[#98B3A7]',
      signalLabel: inProgressRows.length > 0 ? `Running • Max ${formatElapsed(maxInProgressSec)}` : 'Idle',
      signalClass: inProgressRows.length > 0
        ? 'bg-sky-100 text-sky-700 dark:bg-sky-950/80 dark:text-sky-300'
        : 'bg-[#F2F7F4] text-[#4B6359] dark:bg-[#182A23] dark:text-[#98B3A7]',
      pillClass: inProgressRows.length > 0
        ? 'border-sky-300 bg-sky-50 text-sky-700 hover:border-sky-400 dark:border-sky-800 dark:bg-sky-950/50 dark:text-sky-300'
        : idlePill,
      jumpMeta: inProgressRows.length > 0 ? `max ${formatElapsed(maxInProgressSec)}` : '',
      rowAccentClass: 'border-l-2 border-l-sky-500',
      emptySubtext: 'No requests currently executing in the queue.',
      emptyFilteredSubtext: 'No in-progress requests match your filters.'
    },
    {
      key: 'long',
      title: 'Long (>10s)',
      shortTitle: 'Long (>10s)',
      icon: Clock,
      rows: longRows,
      hasAlert: longRows.length > 0,
      pulse: longRows.length > 0,
      accentGradient: longRows.length > 0 ? 'from-amber-400 to-yellow-500' : idleGradient,
      cardRingClass: longRows.length > 0
        ? 'border-amber-300 ring-1 ring-amber-400/45 dark:border-amber-700/80 dark:ring-amber-500/30'
        : 'border-[#E2EDE7] dark:border-[#1E332B]',
      headerTintClass: longRows.length > 0 ? 'bg-amber-50/75 dark:bg-amber-950/35' : 'bg-white dark:bg-[#121F1A]',
      iconBoxClass: 'bg-amber-50 text-amber-600 dark:bg-amber-950/60 dark:text-amber-400',
      dotClass: longRows.length > 0 ? 'bg-amber-500' : 'bg-emerald-500/70',
      countBadgeClass: longRows.length > 0
        ? 'bg-amber-500 text-white dark:bg-amber-500'
        : 'bg-[#E6F0EA] text-[#4B6359] dark:bg-[#1A2D26] dark:text-[#98B3A7]',
      signalLabel: longRows.length > 0 ? `Slow • Max ${formatElapsed(maxLongSec)}` : 'All <10s',
      signalClass: longRows.length > 0
        ? 'bg-amber-100 text-amber-800 dark:bg-amber-950/80 dark:text-amber-300'
        : 'bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]',
      pillClass: longRows.length > 0
        ? 'border-amber-300 bg-amber-50 text-amber-800 hover:border-amber-400 dark:border-amber-800 dark:bg-amber-950/50 dark:text-amber-300'
        : idlePill,
      jumpMeta: longRows.length > 0 ? `max ${formatElapsed(maxLongSec)}` : '',
      rowAccentClass: 'border-l-2 border-l-amber-500',
      emptySubtext: 'All broker requests completing under 10 seconds.',
      emptyFilteredSubtext: 'No slow requests (>10s) match your filters.'
    },
    {
      key: 'autoBatch',
      title: 'Auto Batch',
      shortTitle: 'Auto Batch',
      icon: Layers,
      rows: autoBatchRows,
      hasAlert: batchIssueCount > 0,
      pulse: batchIssueCount > 0,
      accentGradient: batchIssueCount > 0 ? 'from-amber-400 to-emerald-500' : 'from-emerald-500 to-teal-400',
      cardRingClass: batchIssueCount > 0
        ? 'border-amber-300 ring-1 ring-amber-400/40 dark:border-amber-700/80 dark:ring-amber-500/30'
        : 'border-[#E2EDE7] dark:border-[#1E332B]',
      headerTintClass: 'bg-white dark:bg-[#121F1A]',
      iconBoxClass: 'bg-emerald-50 text-emerald-600 dark:bg-emerald-950/60 dark:text-emerald-400',
      dotClass: batchIssueCount > 0 ? 'bg-amber-500' : 'bg-emerald-500',
      countBadgeClass: 'bg-emerald-100 text-emerald-700 dark:bg-emerald-950/70 dark:text-emerald-300',
      signalLabel: batchIssueCount > 0
        ? `${batchIssueCount} Slow/Fail`
        : autoBatchRows.length > 0
          ? 'Batch Active'
          : 'No Batch',
      signalClass: batchIssueCount > 0
        ? 'bg-amber-100 text-amber-800 dark:bg-amber-950/80 dark:text-amber-300'
        : 'bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300',
      pillClass: autoBatchRows.length > 0
        ? 'border-emerald-200 bg-emerald-50/80 text-emerald-700 hover:border-emerald-400 dark:border-emerald-900/70 dark:bg-emerald-950/40 dark:text-emerald-300'
        : idlePill,
      jumpMeta: batchIssueCount > 0 ? `${batchIssueCount} issue` : '',
      rowAccentClass: 'border-l-2 border-l-emerald-500',
      emptySubtext: 'No scheduled tenant batch runners reported in this snapshot.',
      emptyFilteredSubtext: 'No auto batch requests match your filters.'
    },
    {
      key: 'latest',
      title: 'Latest Requests',
      shortTitle: 'Latest',
      icon: Clock,
      rows: latestRows,
      hasAlert: latestIssueCount > 0,
      pulse: false,
      accentGradient: 'from-teal-500 to-cyan-500',
      cardRingClass: 'border-[#E2EDE7] dark:border-[#1E332B]',
      headerTintClass: 'bg-white dark:bg-[#121F1A]',
      iconBoxClass: 'bg-teal-50 text-teal-600 dark:bg-teal-950/60 dark:text-teal-400',
      dotClass: 'bg-teal-500',
      countBadgeClass: 'bg-teal-100 text-teal-700 dark:bg-teal-950/70 dark:text-teal-300',
      signalLabel: latestIssueCount > 0
        ? `${latestIssueCount} Slow/Fail`
        : latestRows.length > 0
          ? 'Recent Feed'
          : 'No Data',
      signalClass: latestIssueCount > 0
        ? 'bg-amber-100 text-amber-800 dark:bg-amber-950/80 dark:text-amber-300'
        : 'bg-teal-50 text-teal-700 dark:bg-teal-950/60 dark:text-teal-300',
      pillClass: latestRows.length > 0
        ? 'border-teal-200 bg-teal-50/80 text-teal-700 hover:border-teal-400 dark:border-teal-900/70 dark:bg-teal-950/40 dark:text-teal-300'
        : idlePill,
      jumpMeta: '',
      rowAccentClass: 'border-l-2 border-l-teal-500',
      emptySubtext: 'No latest broker requests reported in this snapshot.',
      emptyFilteredSubtext: 'No latest requests match your filters.'
    }
  ]

  // Gene - Dec 27, 2026: Attach live rule matches to each table card and elevate styling if a rule fired
  return tables.map((tbl) => {
    const ruleAlerts = byTable[tbl.key] || []
    const hasCriticalRule = ruleAlerts.some((a) => a.severity === 'critical')
    return {
      ...tbl,
      ruleAlerts,
      hasCriticalRule,
      hasAlert: tbl.hasAlert || ruleAlerts.length > 0,
      pulse: tbl.pulse || ruleAlerts.length > 0,
      cardRingClass: hasCriticalRule
        ? 'border-rose-400 ring-2 ring-rose-400/45 dark:border-rose-700 dark:ring-rose-500/35'
        : tbl.cardRingClass
    }
  })
})

const visibleOverviewTables = computed(() =>
  onlyActiveTables.value ? overviewTables.value.filter((t) => t.rows.length > 0) : overviewTables.value
)

function isTableExpanded(key) {
  return Boolean(expandedTables.value[key])
}

function toggleTableExpand(key) {
  expandedTables.value = {
    ...expandedTables.value,
    [key]: !expandedTables.value[key]
  }
}

// Gene - Dec 27, 2026: Jump directly to one of the 6 broker tables and briefly highlight it
function scrollToTable(key) {
  if (onlyActiveTables.value) {
    onlyActiveTables.value = false
  }
  highlightedTableKey.value = key
  if (highlightResetTimer) clearTimeout(highlightResetTimer)
  highlightResetTimer = setTimeout(() => {
    highlightedTableKey.value = ''
  }, 1600)
  if (typeof document !== 'undefined') {
    const el = document.getElementById(`broker-table-${key}`)
    if (el && typeof el.scrollIntoView === 'function') {
      el.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
    }
  }
}

// Gene - Dec 27, 2026: Highlight failed or slow rows inside any table (including Auto Batch and Latest)
function overviewRowHighlightClass(row) {
  const st = String(row.status || '').toUpperCase()
  if (st === 'FAILED' || row.bucket === 'failed') {
    return 'bg-rose-50/40 dark:bg-rose-950/20'
  }
  if (row.bucket === 'inUse') {
    return 'bg-orange-50/40 dark:bg-orange-950/20'
  }
  if (Number(row.elapsed_sec || 0) > 10) {
    return 'bg-amber-50/45 dark:bg-amber-950/20'
  }
  return ''
}

// Gene - Dec 27, 2026: Preserve distinct bucket badges (App In Use, Long >10s) inside the 6 overview tables
function overviewRowBadgeLabel(row) {
  if (row.bucket === 'inUse') return 'App In Use'
  if (row.bucket === 'long') return 'Long >10s'
  return formatStatusLabel(row)
}

function overviewRowBadgeClass(row) {
  if (row.bucket === 'inUse') {
    return 'bg-orange-100 text-orange-700 dark:bg-orange-950/70 dark:text-orange-300'
  }
  if (row.bucket === 'long') {
    return 'bg-amber-100 text-amber-800 dark:bg-amber-950/70 dark:text-amber-300'
  }
  return statusBadgeClass(row)
}

const attentionCombined = computed(() => [
  ...filteredBuckets.value.failed,
  ...filteredBuckets.value.inUse,
  ...filteredBuckets.value.long
])

const bucketTabs = computed(() => [
  {
    key: 'attention',
    label: 'All Attention',
    count: attentionCombined.value.length,
    badgeClass: attentionCombined.value.length > 0
      ? 'bg-rose-100 text-rose-700 dark:bg-rose-950/70 dark:text-rose-300'
      : 'bg-[#E6F0EA] text-[#4B6359] dark:bg-[#1A2D26] dark:text-[#98B3A7]'
  },
  {
    key: 'failed',
    label: 'Failed (1h)',
    count: filteredBuckets.value.failed.length,
    badgeClass: filteredBuckets.value.failed.length > 0
      ? 'bg-rose-100 text-rose-700 dark:bg-rose-950/70 dark:text-rose-300'
      : 'bg-[#E6F0EA] text-[#4B6359] dark:bg-[#1A2D26] dark:text-[#98B3A7]'
  },
  {
    key: 'inUse',
    label: 'App In Use',
    count: filteredBuckets.value.inUse.length,
    badgeClass: filteredBuckets.value.inUse.length > 0
      ? 'bg-orange-100 text-orange-700 dark:bg-orange-950/70 dark:text-orange-300'
      : 'bg-[#E6F0EA] text-[#4B6359] dark:bg-[#1A2D26] dark:text-[#98B3A7]'
  },
  {
    key: 'inProgress',
    label: 'In Progress',
    count: filteredBuckets.value.inProgress.length,
    badgeClass: filteredBuckets.value.inProgress.length > 0
      ? 'bg-sky-100 text-sky-700 dark:bg-sky-950/70 dark:text-sky-300'
      : 'bg-[#E6F0EA] text-[#4B6359] dark:bg-[#1A2D26] dark:text-[#98B3A7]'
  },
  {
    key: 'long',
    label: 'Long (>10s)',
    count: filteredBuckets.value.long.length,
    badgeClass: filteredBuckets.value.long.length > 0
      ? 'bg-amber-100 text-amber-800 dark:bg-amber-950/70 dark:text-amber-300'
      : 'bg-[#E6F0EA] text-[#4B6359] dark:bg-[#1A2D26] dark:text-[#98B3A7]'
  },
  {
    key: 'autoBatch',
    label: 'Auto Batch',
    count: filteredBuckets.value.autoBatch.length,
    badgeClass: 'bg-emerald-100 text-emerald-700 dark:bg-emerald-950/70 dark:text-emerald-300'
  },
  {
    key: 'latest',
    label: 'Latest',
    count: filteredBuckets.value.latest.length,
    badgeClass: 'bg-teal-100 text-teal-700 dark:bg-teal-950/70 dark:text-teal-300'
  }
])

const activeTabLabel = computed(() => BUCKET_META[activeTab.value]?.label || activeTab.value)

const activeRows = computed(() => {
  if (activeTab.value === 'attention') return attentionCombined.value
  return filteredBuckets.value[activeTab.value] || []
})

const sortedActiveRows = computed(() => {
  const list = [...activeRows.value]
  const key = sortBy.value
  const mult = sortDir.value === 'asc' ? 1 : -1
  list.sort((a, b) => {
    if (key === 'elapsed_sec') {
      return (Number(a.elapsed_sec || 0) - Number(b.elapsed_sec || 0)) * mult
    }
    return String(a[key] || '').localeCompare(String(b[key] || '')) * mult
  })
  return list
})

const visibleActiveRows = computed(() => sortedActiveRows.value.slice(0, visibleLimit.value))

watch([activeTab, searchQuery, selectedApp, selectedServers], () => {
  visibleLimit.value = 50
})

// Related requests & diagnostic SQL inside Inspector Drawer
const relatedAppRequests = computed(() => {
  const target = inspectorRow.value
  if (!target || !snapshot.value?.buckets) return []
  const out = []
  const buckets = snapshot.value.buckets
  for (const key of ['failed', 'inUse', 'inProgress', 'long', 'autoBatch', 'latest']) {
    for (const row of buckets[key] || []) {
      if (row.app_name !== target.app_name) continue
      if (
        row.bucket === target.bucket &&
        row.submitted_at === target.submitted_at &&
        row.prog_name === target.prog_name &&
        row.server_name === target.server_name
      ) {
        continue
      }
      out.push(row)
    }
  }
  out.sort((a, b) => String(b.submitted_at || '').localeCompare(String(a.submitted_at || '')))
  return out
})

const diagnosticSql = computed(() => {
  const row = inspectorRow.value
  if (!row) return ''
  const safeApp = String(row.app_name || '').replace(/'/g, "''")
  const rawTs = String(row.submitted_at || '').replace('T', ' ').slice(0, 16)
  const dayPrefix = rawTs ? rawTs.slice(0, 10) : new Date().toISOString().slice(0, 10)
  return [
    `SELECT TOP 100 rqsSubmitted, rqsAppName, rqsProgName, rqsServer, rqsElapsedTime, rqsStatus, rqsResponseText`,
    `FROM dBrokerRequests`,
    `WHERE rqsAppName = '${safeApp}'`,
    `  AND rqsSubmitted >= '${dayPrefix} 00:00'`,
    `ORDER BY rqsSubmitted DESC;`
  ].join('\n')
})

// Actions
async function loadSnapshot(force = false) {
  if (loading.value) return
  loading.value = true
  try {
    const query = force ? '?force=true' : ''
    const data = await apiRequest(`/api/v1/broker-monitor/snapshot${query}`, { timeoutMs: 12000 })
    snapshot.value = data
    // Gene - Dec 27, 2026: Feed live snapshot into shared alerts store for sound, desktop popups, and tab title
    brokerAlerts.ingestSnapshot(data, { notify: true })
    loadError.value = ''
    countdownSec.value = pollIntervalSec.value
  } catch (err) {
    const msg = err?.message || 'Unable to load Broker Monitor data.'
    if (!snapshot.value) {
      loadError.value = msg
    } else {
      ui.notify(msg, 'error')
    }
  } finally {
    loading.value = false
  }
}

async function loadEngineDetails(row) {
  if (!row?.app_name || !row?.server_name) return
  detailsLoading.value = true
  try {
    const params = new URLSearchParams({
      app_name: row.app_name,
      server: row.server_name
    })
    engineDetails.value = await apiRequest(`/api/v1/broker-monitor/details?${params.toString()}`, {
      timeoutMs: 10000
    })
  } catch (err) {
    engineDetails.value = {
      app_name: row.app_name,
      server: row.server_name,
      available: false,
      upstream_status: err?.status || 0,
      message: err?.message || 'Unable to load broker engine details.',
      items: []
    }
  } finally {
    detailsLoading.value = false
  }
}

function openInspector(row) {
  inspectorRow.value = row
  engineDetails.value = null
  inspectorProgramMatch.value = null
  loadEngineDetails(row)
  loadInspectorProgramMatch(row)
}

async function loadInspectorProgramMatch(row) {
  if (!row?.prog_name || !auth.hasMenu('schema_map')) return
  try {
    const res = await apiRequest(`/api/v1/broker-monitor/resolve-program?prog_name=${encodeURIComponent(row.prog_name)}`, {
      timeoutMs: 6000
    })
    if (inspectorRow.value === row && res?.found) {
      inspectorProgramMatch.value = res
    }
  } catch {
    // Gene - Dec 30, 2026: Ignore optional schema resolution errors
  }
}

function closeInspector() {
  inspectorRow.value = null
  engineDetails.value = null
  inspectorProgramMatch.value = null
}

function focusFromInspector() {
  if (!inspectorRow.value) return
  selectedApp.value = inspectorRow.value.app_name || ''
  viewMode.value = 'table'
  activeTab.value = inspectorRow.value.bucket || 'latest'
  closeInspector()
}

function setPollInterval(sec) {
  pollIntervalSec.value = sec
  countdownSec.value = sec
}

function togglePause() {
  paused.value = !paused.value
  if (!paused.value) {
    countdownSec.value = pollIntervalSec.value
    loadSnapshot(false)
  }
}

// Gene - Dec 26, 2026: Solo first server click from All, then allow multi-select toggling; last removal resets to All
function toggleServerFilter(serverName) {
  const current = selectedServers.value
  if (current.length === 0) {
    selectedServers.value = [serverName]
    return
  }
  if (current.includes(serverName)) {
    const next = current.filter((n) => n !== serverName)
    selectedServers.value = next
  } else {
    const next = [...current, serverName]
    selectedServers.value = next.length >= servers.value.length ? [] : next
  }
}

function clearFilters() {
  searchQuery.value = ''
  selectedApp.value = ''
  selectedServers.value = []
}

function openBucketTab(tabKey) {
  activeTab.value = tabKey
  viewMode.value = 'table'
  if (tabKey === 'inProgress' || tabKey === 'long') {
    sortBy.value = 'elapsed_sec'
    sortDir.value = 'desc'
  } else {
    sortBy.value = 'submitted_at'
    sortDir.value = 'desc'
  }
}

function handleKpiClick(bucket) {
  if (!bucket) return
  openBucketTab(bucket)
}

function toggleSort(colKey) {
  if (sortBy.value === colKey) {
    sortDir.value = sortDir.value === 'asc' ? 'desc' : 'asc'
  } else {
    sortBy.value = colKey
    sortDir.value = colKey === 'elapsed_sec' || colKey === 'submitted_at' ? 'desc' : 'asc'
  }
}

async function copyText(text, key) {
  try {
    await navigator.clipboard.writeText(text)
    copiedKey.value = key
    if (copyResetTimer) clearTimeout(copyResetTimer)
    copyResetTimer = setTimeout(() => {
      copiedKey.value = ''
    }, 1800)
    ui.notify('Copied to clipboard.', 'success')
  } catch {
    ui.notify('Unable to access clipboard in this browser.', 'error')
  }
}

// Formatting helpers
function formatMinuteLabel(isoStr) {
  const s = String(isoStr || '')
  const tIdx = s.indexOf('T')
  if (tIdx !== -1 && s.length >= tIdx + 6) {
    return s.slice(tIdx + 1, tIdx + 6)
  }
  return s.slice(-5)
}

function formatTimeOnly(isoStr) {
  const s = String(isoStr || '')
  const tIdx = s.indexOf('T')
  if (tIdx !== -1 && s.length >= tIdx + 9) {
    return s.slice(tIdx + 1, tIdx + 9)
  }
  return s || '—'
}

function formatFullTimestamp(isoStr) {
  const s = String(isoStr || '')
  if (!s) return '—'
  return s.replace('T', ' ').slice(0, 19)
}

function formatElapsed(val) {
  const num = Number(val || 0)
  if (!Number.isFinite(num)) return '0s'
  if (num >= 60) {
    const mins = Math.floor(num / 60)
    const rem = Math.round(num % 60)
    return `${mins}m ${rem}s`
  }
  return `${num}s`
}

function bucketLabel(key) {
  return BUCKET_META[key]?.label || key
}

function elapsedBadgeClass(sec) {
  const n = Number(sec || 0)
  if (n >= 30) return 'bg-rose-100 text-rose-700 dark:bg-rose-950/70 dark:text-rose-300'
  if (n > 10) return 'bg-amber-100 text-amber-800 dark:bg-amber-950/70 dark:text-amber-300'
  if (n >= 4) return 'bg-sky-100 text-sky-700 dark:bg-sky-950/70 dark:text-sky-300'
  return 'bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]'
}

function statusBadgeClass(row) {
  const st = String(row.status || '').toUpperCase()
  if (st === 'FAILED' || row.bucket === 'failed' || row.bucket === 'inUse') {
    return 'bg-rose-100 text-rose-700 dark:bg-rose-950/70 dark:text-rose-300'
  }
  if (st === 'IN_PROGRESS') {
    return Number(row.elapsed_sec || 0) > 10
      ? 'bg-amber-100 text-amber-800 dark:bg-amber-950/70 dark:text-amber-300'
      : 'bg-sky-100 text-sky-700 dark:bg-sky-950/70 dark:text-sky-300'
  }
  return 'bg-emerald-100 text-emerald-700 dark:bg-emerald-950/70 dark:text-emerald-300'
}

function formatStatusLabel(row) {
  const st = String(row.status || '').toUpperCase()
  if (st === 'IN_PROGRESS') return 'In Progress'
  if (st === 'FAILED') return 'Failed'
  if (st === 'DONE') return 'Done'
  return st || 'Unknown'
}

function serverStatusDot(state) {
  if (state === 'critical') return 'bg-rose-500'
  if (state === 'warning') return 'bg-amber-500'
  if (state === 'idle') return 'bg-slate-400'
  return 'bg-emerald-500'
}

function handleVisibilityChange() {
  if (document.visibilityState === 'visible' && !paused.value) {
    loadSnapshot(false)
  }
}

function handleKeydown(e) {
  if (e.key === 'Escape') {
    if (historyModalOpen.value) {
      historyModalOpen.value = false
    } else if (brokerAlerts.drawerOpen) {
      brokerAlerts.closeDrawer()
    } else if (inspectorRow.value) {
      closeInspector()
    }
  }
}

// Gene - Dec 27, 2026: Load, save, and reset shared Broker Monitor alert rules via shared Pinia store
async function saveAlertRules(nextPayload) {
  if (brokerAlerts.rulesSaving) return
  try {
    await brokerAlerts.saveRules(nextPayload)
    if (snapshot.value) {
      brokerAlerts.ingestSnapshot(snapshot.value, { notify: false })
    }
    rulesModalOpen.value = false
    ui.notify('Alert rules saved.', 'success')
  } catch (err) {
    ui.notify(err?.message || 'Unable to save alert rules.', 'error')
  }
}

async function resetAlertRules() {
  if (brokerAlerts.rulesSaving) return
  try {
    await brokerAlerts.resetRules()
    if (snapshot.value) {
      brokerAlerts.ingestSnapshot(snapshot.value, { notify: false })
    }
    ui.notify('Alert rules reset to defaults.', 'success')
  } catch (err) {
    ui.notify(err?.message || 'Unable to reset alert rules.', 'error')
  }
}

onMounted(() => {
  try {
    if (typeof window !== 'undefined' && window.location?.search) {
      const qs = new URLSearchParams(window.location.search)
      const qParam = (qs.get('q') || '').trim()
      if (qParam) {
        searchQuery.value = qParam
      }
    }
  } catch {
    // Gene - Dec 30, 2026: Ignore URL query parse issues
  }
  brokerAlerts.stopBackgroundPolling()
  brokerAlerts.loadRules()
  loadSnapshot(false)
  tickTimer = setInterval(() => {
    if (paused.value || loading.value) return
    if (typeof document !== 'undefined' && document.visibilityState === 'hidden') return
    countdownSec.value -= 1
    if (countdownSec.value <= 0) {
      countdownSec.value = pollIntervalSec.value
      loadSnapshot(false)
    }
  }, 1000)
  document.addEventListener('visibilitychange', handleVisibilityChange)
  window.addEventListener('keydown', handleKeydown)
})

onBeforeUnmount(() => {
  if (tickTimer) clearInterval(tickTimer)
  if (copyResetTimer) clearTimeout(copyResetTimer)
  if (highlightResetTimer) clearTimeout(highlightResetTimer)
  document.removeEventListener('visibilitychange', handleVisibilityChange)
  window.removeEventListener('keydown', handleKeydown)
})
</script>
