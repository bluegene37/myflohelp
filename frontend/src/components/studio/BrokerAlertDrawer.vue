<!-- Gene - Dec 27, 2026: Slide-over Alert Cause Drawer opened from the top-bar Alert Pill showing triggered rules, exact causes, offending requests, and browser sound/desktop controls -->
<template>
  <Teleport to="body">
    <div
      v-if="open"
      class="fixed inset-0 z-50 flex justify-end bg-black/45 backdrop-blur-[1px]"
      @click.self="$emit('close')"
    >
      <div
        class="flex h-full w-full max-w-2xl flex-col border-l border-[#E2EDE7] bg-white shadow-2xl dark:border-[#1E332B] dark:bg-[#101C17]"
        role="dialog"
        aria-modal="true"
        aria-label="Broker Alert Causes"
        data-alert-cause-drawer
      >
        <!-- Gene - Dec 27, 2026: Drawer header with severity counts -->
        <div
          class="flex items-start justify-between gap-3 border-b border-[#E2EDE7] px-5 py-4 dark:border-[#1E332B]"
          :class="
            criticalCount > 0
              ? 'bg-rose-50/70 dark:bg-rose-950/30'
              : warningCount > 0
                ? 'bg-amber-50/70 dark:bg-amber-950/30'
                : 'bg-white dark:bg-[#101C17]'
          "
        >
          <div class="min-w-0">
            <div class="flex flex-wrap items-center gap-2">
              <BellRing
                class="h-4 w-4 shrink-0"
                :class="
                  criticalCount > 0
                    ? 'text-rose-600 dark:text-rose-400'
                    : warningCount > 0
                      ? 'text-amber-600 dark:text-amber-400'
                      : 'text-[#0A8F5C] dark:text-[#52B667]'
                "
              />
              <h2 class="text-base font-extrabold text-[#10221B] dark:text-[#EDF5F0]">
                Broker Alert Causes
              </h2>
              <span
                v-if="criticalCount > 0"
                class="inline-flex items-center gap-1 rounded-full bg-rose-600 px-2 py-0.5 text-[10px] font-extrabold tabular-nums text-white"
              >
                <span class="h-1.5 w-1.5 rounded-full bg-white animate-pulse"></span>
                {{ criticalCount }} Critical
              </span>
              <span
                v-if="warningCount > 0"
                class="rounded-full bg-amber-500 px-2 py-0.5 text-[10px] font-extrabold tabular-nums text-white"
              >
                {{ warningCount }} Warning
              </span>
              <span
                v-if="alerts.length === 0"
                class="rounded-full bg-[#ECF7F1] px-2 py-0.5 text-[10px] font-bold text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]"
              >
                All Clear
              </span>
            </div>
            <p class="mt-0.5 text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
              Live cause breakdown for each triggered Broker Monitor rule
            </p>
          </div>
          <button
            type="button"
            @click="$emit('close')"
            aria-label="Close alert causes drawer"
            class="rounded-lg p-1.5 text-[#4B6359] transition hover:bg-white/70 hover:text-[#10221B] dark:text-[#98B3A7] dark:hover:bg-[#172821]"
          >
            <X class="h-4 w-4" />
          </button>
        </div>

        <!-- Gene - Dec 27, 2026: Browser sound & Chrome desktop notification controls -->
        <div class="flex flex-wrap items-center justify-between gap-2 border-b border-[#E2EDE7] bg-[#F6FAF8] px-5 py-2.5 text-xs dark:border-[#1E332B] dark:bg-[#0D1713]">
          <div class="flex flex-wrap items-center gap-1.5">
            <button
              type="button"
              @click="$emit('toggle-sound')"
              class="inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-[11px] font-semibold transition"
              :class="
                soundEnabled
                  ? 'border-[#0A8F5C] bg-[#ECF7F1] text-[#077349] dark:border-[#52B667] dark:bg-[#173026] dark:text-[#72CA9B]'
                  : 'border-[#DCEAE2] bg-white text-[#4B6359] dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#98B3A7]'
              "
            >
              <Volume2 v-if="soundEnabled" class="h-3.5 w-3.5" />
              <VolumeX v-else class="h-3.5 w-3.5" />
              <span>Sound: {{ soundEnabled ? 'ON' : 'Muted' }}</span>
            </button>

            <button
              type="button"
              @click="$emit('test-sound')"
              class="rounded-lg border border-[#DCEAE2] bg-white px-2.5 py-1 text-[11px] font-semibold text-[#4B6359] transition hover:border-[#0A8F5C] hover:text-[#0A8F5C] dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#98B3A7]"
            >
              Test Sound
            </button>

            <button
              type="button"
              @click="$emit('toggle-desktop')"
              :disabled="desktopPermission === 'unsupported'"
              class="inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-[11px] font-semibold transition disabled:opacity-50"
              :class="
                desktopEnabled && desktopPermission === 'granted'
                  ? 'border-[#0A8F5C] bg-[#ECF7F1] text-[#077349] dark:border-[#52B667] dark:bg-[#173026] dark:text-[#72CA9B]'
                  : desktopPermission === 'denied'
                    ? 'border-rose-200 bg-rose-50 text-rose-700 dark:border-rose-900 dark:bg-rose-950/40 dark:text-rose-300'
                    : 'border-[#DCEAE2] bg-white text-[#4B6359] dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#98B3A7]'
              "
            >
              <Bell v-if="desktopEnabled && desktopPermission === 'granted'" class="h-3.5 w-3.5" />
              <BellOff v-else class="h-3.5 w-3.5" />
              <span>
                {{
                  desktopPermission === 'unsupported'
                    ? 'Chrome Alerts N/A'
                    : desktopPermission === 'denied'
                      ? 'Chrome Blocked'
                      : desktopEnabled && desktopPermission === 'granted'
                        ? 'Chrome Popup: ON'
                        : 'Enable Chrome Popup'
                }}
              </span>
            </button>
          </div>

          <div class="flex items-center gap-1.5">
            <button
              v-if="isOnMonitorPage"
              type="button"
              @click="$emit('manage-rules')"
              class="rounded-lg border border-[#DCEAE2] bg-white px-2.5 py-1 text-[11px] font-semibold text-[#10221B] transition hover:border-[#0A8F5C] hover:text-[#0A8F5C] dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#EDF5F0]"
            >
              Manage Rules
            </button>
            <button
              v-else
              type="button"
              @click="$emit('open-monitor')"
              class="myflo-btn-primary !px-2.5 !py-1 !text-[11px]"
            >
              <span>Open Broker Monitor</span>
              <ArrowRight class="h-3 w-3" />
            </button>
          </div>
        </div>

        <!-- Gene - Dec 27, 2026: Active alert causes & matching offending requests -->
        <div class="flex-1 space-y-4 overflow-y-auto p-5">
          <div
            v-if="snoozedCount > 0"
            class="flex items-center justify-between gap-2 rounded-xl border border-[#DCEAE2] bg-[#F6FAF8] px-3.5 py-2 text-xs text-[#4B6359] dark:border-[#1E332B] dark:bg-[#0D1713] dark:text-[#98B3A7]"
          >
            <span>{{ snoozedCount }} alert{{ snoozedCount === 1 ? '' : 's' }} snoozed</span>
            <button
              type="button"
              @click="$emit('clear-snoozes')"
              class="font-semibold text-[#0A8F5C] hover:underline dark:text-[#6AD18D]"
            >
              Restore All
            </button>
          </div>

          <div
            v-if="alerts.length === 0"
            class="flex flex-col items-center justify-center rounded-2xl border border-dashed border-[#DCEAE2] px-6 py-12 text-center dark:border-[#1E332B]"
          >
            <CheckCircle2 class="h-10 w-10 text-emerald-500" />
            <p class="mt-3 text-sm font-bold text-[#10221B] dark:text-[#EDF5F0]">
              No active rule alerts right now
            </p>
            <p class="mt-1 max-w-sm text-xs text-[#4B6359] dark:text-[#98B3A7]">
              When a configured rule matches failed, in-use, slow, or batch broker requests, the alert pill lights up and plays a browser chime.
            </p>
          </div>

          <div v-else class="space-y-3.5">
            <article
              v-for="alert in alerts"
              :key="alert.key"
              :data-drawer-alert-id="alert.ruleId"
              :data-severity="alert.severity"
              class="overflow-hidden rounded-2xl border bg-white shadow-sm dark:bg-[#121F1A]"
              :class="
                alert.severity === 'critical'
                  ? 'border-rose-300 ring-1 ring-rose-400/35 dark:border-rose-800/80'
                  : alert.severity === 'info'
                    ? 'border-sky-200 dark:border-sky-900/70'
                    : 'border-amber-300 ring-1 ring-amber-400/35 dark:border-amber-800/80'
              "
            >
              <div
                class="h-1 w-full bg-gradient-to-r"
                :class="
                  alert.severity === 'critical'
                    ? 'from-rose-500 to-red-500'
                    : alert.severity === 'info'
                      ? 'from-sky-400 to-blue-500'
                      : 'from-amber-400 to-orange-500'
                "
              ></div>
              <div class="p-4 space-y-3">
                <div class="flex flex-wrap items-start justify-between gap-2">
                  <div class="min-w-0 flex-1">
                    <div class="flex flex-wrap items-center gap-1.5">
                      <span
                        class="rounded-full px-2 py-0.5 text-[10px] font-extrabold uppercase tracking-wider"
                        :class="severityClass(alert.severity)"
                      >
                        {{ alert.severity }}
                      </span>
                      <span class="font-extrabold text-sm text-[#0A8F5C] dark:text-[#6AD18D]">
                        {{ alert.appName }}
                      </span>
                      <span class="rounded bg-[#F2F7F4] px-1.5 py-0.5 text-[10px] font-bold uppercase text-[#4B6359] dark:bg-[#182A23] dark:text-[#98B3A7]">
                        {{ tableLabel(alert.primaryTable) }}
                      </span>
                    </div>
                    <h3 class="mt-1 text-xs font-bold text-[#10221B] dark:text-[#EDF5F0]">
                      {{ alert.ruleName }}
                    </h3>
                    <p class="mt-0.5 text-xs font-semibold text-[#355246] dark:text-[#C5DDD1]">
                      {{ alert.message }}
                    </p>
                  </div>

                  <button
                    type="button"
                    @click="$emit('snooze', alert.key)"
                    title="Snooze this alert for 15 minutes"
                    class="rounded-lg border border-[#DCEAE2] px-2 py-1 text-[10px] font-semibold text-[#4B6359] transition hover:border-amber-400 hover:text-amber-700 dark:border-[#1E332B] dark:text-[#98B3A7]"
                  >
                    Snooze 15m
                  </button>
                </div>

                <!-- Gene - Dec 27, 2026: Exact cause breakdown (matched rule conditions + observed live metrics) -->
                <div class="rounded-xl border border-[#E2EDE7] bg-[#F9FCFA] p-3 text-[11px] space-y-1.5 dark:border-[#1E332B] dark:bg-[#0D1713]">
                  <div class="flex flex-wrap items-center justify-between gap-2">
                    <span class="font-bold uppercase tracking-wider text-[10px] text-[#4B6359] dark:text-[#98B3A7]">
                      Cause Breakdown
                    </span>
                    <span class="font-semibold tabular-nums text-[#10221B] dark:text-[#EDF5F0]">
                      {{ alert.appCount }} request{{ alert.appCount === 1 ? '' : 's' }} &bull;
                      {{ alert.distinctPrograms }} distinct program{{ alert.distinctPrograms === 1 ? '' : 's' }} &bull;
                      max {{ formatElapsed(alert.maxElapsed) }}
                      <span v-if="alert.servers.length"> &bull; {{ alert.servers.join(', ') }}</span>
                    </span>
                  </div>
                  <div v-if="ruleConditions(alert.ruleId).length > 0" class="flex flex-wrap items-center gap-1.5 pt-0.5">
                    <span
                      v-for="(cond, idx) in ruleConditions(alert.ruleId)"
                      :key="`cause-${alert.key}-${idx}`"
                      class="rounded-md bg-white px-2 py-0.5 font-mono text-[10px] text-[#355246] ring-1 ring-[#DCEAE2] dark:bg-[#121F1A] dark:text-[#B4CFC1] dark:ring-[#1E332B]"
                    >
                      {{ cond.field }} {{ opLabel(cond.op) }} {{ cond.value }}
                    </span>
                  </div>
                </div>

                <!-- Gene - Dec 27, 2026: Exact offending requests that caused this rule to fire -->
                <div v-if="alert.rows && alert.rows.length > 0" class="overflow-hidden rounded-xl border border-[#E2EDE7] dark:border-[#1E332B]">
                  <div class="border-b border-[#E2EDE7] bg-[#F6FAF8] px-3 py-1.5 text-[10px] font-bold uppercase tracking-wider text-[#4B6359] dark:border-[#1E332B] dark:bg-[#0F1B17] dark:text-[#98B3A7]">
                    Matching Requests ({{ alert.rows.length }})
                  </div>
                  <div class="divide-y divide-[#E2EDE7] max-h-44 overflow-y-auto bg-white dark:divide-[#1E332B] dark:bg-[#121F1A]">
                    <button
                      v-for="(row, rIdx) in alert.rows.slice(0, 12)"
                      :key="`cause-row-${alert.key}-${rIdx}-${row.submitted_at}-${row.prog_name}`"
                      type="button"
                      @click="$emit('inspect-row', row)"
                      class="flex w-full items-center justify-between gap-2 px-3 py-2 text-left text-xs transition hover:bg-[#F4FAF6] dark:hover:bg-[#172821]"
                    >
                      <div class="min-w-0 flex-1">
                        <div class="truncate font-mono text-[11px] font-semibold text-[#10221B] dark:text-[#EDF5F0]" :title="row.prog_name">
                          {{ row.prog_name || '—' }}
                        </div>
                        <div class="mt-0.5 flex flex-wrap items-center gap-1.5 text-[10px] text-[#4B6359] dark:text-[#98B3A7]">
                          <span>{{ row.server_name }}</span>
                          <span>&bull;</span>
                          <span class="tabular-nums">{{ formatTimeOnly(row.submitted_at) }}</span>
                          <span v-if="row.response_text && row.response_text !== '-OK'" class="font-mono font-semibold text-rose-600 dark:text-rose-400">
                            &bull; {{ row.response_text }}
                          </span>
                        </div>
                      </div>
                      <span class="shrink-0 rounded-md px-1.5 py-0.5 text-[11px] font-bold tabular-nums" :class="elapsedClass(row.elapsed_sec)">
                        {{ formatElapsed(row.elapsed_sec) }}
                      </span>
                    </button>
                  </div>
                </div>

                <!-- Gene - Dec 27, 2026: Quick drill-down actions -->
                <div class="flex flex-wrap items-center gap-1.5">
                  <button
                    v-if="isOnMonitorPage"
                    type="button"
                    @click="$emit('jump-table', alert.primaryTable)"
                    class="rounded-lg border border-[#DCEAE2] bg-[#F9FCFA] px-2.5 py-1 text-[11px] font-semibold text-[#10221B] transition hover:border-[#0A8F5C] hover:text-[#0A8F5C] dark:border-[#1E332B] dark:bg-[#0F1B17] dark:text-[#EDF5F0]"
                  >
                    Jump to {{ tableLabel(alert.primaryTable) }}
                  </button>
                  <button
                    v-if="isOnMonitorPage"
                    type="button"
                    @click="$emit('filter-app', alert.appName)"
                    class="rounded-lg border border-[#DCEAE2] bg-[#F9FCFA] px-2.5 py-1 text-[11px] font-semibold text-[#10221B] transition hover:border-[#0A8F5C] hover:text-[#0A8F5C] dark:border-[#1E332B] dark:bg-[#0F1B17] dark:text-[#EDF5F0]"
                  >
                    Filter to {{ alert.appName }}
                  </button>
                  <button
                    type="button"
                    @click="copyAlertMessage(alert)"
                    class="inline-flex items-center gap-1 rounded-lg border border-[#DCEAE2] bg-[#F9FCFA] px-2.5 py-1 text-[11px] font-semibold text-[#4B6359] transition hover:border-[#0A8F5C] hover:text-[#0A8F5C] dark:border-[#1E332B] dark:bg-[#0F1B17] dark:text-[#98B3A7]"
                  >
                    <Check v-if="copiedKey === alert.key" class="h-3 w-3 text-[#0A8F5C]" />
                    <Copy v-else class="h-3 w-3" />
                    <span>{{ copiedKey === alert.key ? 'Copied' : 'Copy Message' }}</span>
                  </button>
                </div>
              </div>
            </article>
          </div>

          <!-- Gene - Dec 27, 2026: Recent alert log for this browser session -->
          <div v-if="recentHistory.length > 0" class="rounded-2xl border border-[#E2EDE7] bg-[#F9FCFA] p-4 dark:border-[#1E332B] dark:bg-[#0D1713]">
            <h3 class="text-[11px] font-bold uppercase tracking-wider text-[#4B6359] dark:text-[#98B3A7]">
              Recent Alert Log ({{ recentHistory.length }})
            </h3>
            <div class="mt-2 divide-y divide-[#E2EDE7] max-h-44 overflow-y-auto dark:divide-[#1E332B]">
              <div
                v-for="evt in recentHistory.slice(0, 10)"
                :key="evt.id"
                class="flex items-center justify-between gap-2 py-2 text-[11px]"
              >
                <div class="min-w-0">
                  <span class="font-bold uppercase text-[9px] mr-1.5 rounded px-1.5 py-0.5" :class="severityClass(evt.severity)">
                    {{ evt.severity }}
                  </span>
                  <span class="font-bold text-[#10221B] dark:text-[#EDF5F0]">{{ evt.appName }}</span>
                  <span class="ml-1 text-[#4B6359] dark:text-[#98B3A7]">{{ evt.ruleName }}</span>
                </div>
                <span class="shrink-0 tabular-nums text-[10px] text-[#4B6359] dark:text-[#98B3A7]">
                  {{ formatIsoClock(evt.at) }}
                </span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
// Gene - Dec 27, 2026: Slide-over drawer explaining the exact cause of triggered Broker Monitor alerts
import { computed, ref } from 'vue'
import {
  ArrowRight,
  Bell,
  BellOff,
  BellRing,
  Check,
  CheckCircle2,
  Copy,
  Volume2,
  VolumeX,
  X
} from 'lucide-vue-next'
import { RULE_OP_OPTIONS } from '@/utils/brokerAlertRules'

const props = defineProps({
  open: { type: Boolean, default: false },
  alerts: { type: Array, default: () => [] },
  rulesById: { type: Object, default: () => new Map() },
  snoozedCount: { type: Number, default: 0 },
  soundEnabled: { type: Boolean, default: true },
  desktopEnabled: { type: Boolean, default: false },
  desktopPermission: { type: String, default: 'default' },
  recentHistory: { type: Array, default: () => [] },
  isOnMonitorPage: { type: Boolean, default: true }
})

defineEmits([
  'close',
  'toggle-sound',
  'test-sound',
  'toggle-desktop',
  'snooze',
  'clear-snoozes',
  'manage-rules',
  'jump-table',
  'filter-app',
  'inspect-row',
  'open-monitor'
])

const copiedKey = ref('')

const criticalCount = computed(() => props.alerts.filter((a) => a.severity === 'critical').length)
const warningCount = computed(() => props.alerts.filter((a) => a.severity === 'warning').length)

const TABLE_LABELS = {
  failed: 'Failed (1h)',
  inUse: 'App In Use (1h)',
  inProgress: 'In Progress',
  long: 'Long (>10s)',
  autoBatch: 'Auto Batch',
  latest: 'Latest Requests'
}

function tableLabel(key) {
  return TABLE_LABELS[key] || key
}

function ruleConditions(ruleId) {
  if (!props.rulesById) return []
  const rule = typeof props.rulesById.get === 'function' ? props.rulesById.get(ruleId) : props.rulesById[ruleId]
  return Array.isArray(rule?.conditions) ? rule.conditions : []
}

function opLabel(op) {
  const hit = RULE_OP_OPTIONS.find((o) => o.value === op)
  return hit ? hit.label : op
}

function severityClass(sev) {
  if (sev === 'critical') return 'bg-rose-100 text-rose-700 dark:bg-rose-950/70 dark:text-rose-300'
  if (sev === 'info') return 'bg-sky-100 text-sky-700 dark:bg-sky-950/70 dark:text-sky-300'
  return 'bg-amber-100 text-amber-800 dark:bg-amber-950/70 dark:text-amber-300'
}

function elapsedClass(sec) {
  const n = Number(sec || 0)
  if (n >= 30) return 'bg-rose-100 text-rose-700 dark:bg-rose-950/70 dark:text-rose-300'
  if (n > 10) return 'bg-amber-100 text-amber-800 dark:bg-amber-950/70 dark:text-amber-300'
  return 'bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]'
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

function formatTimeOnly(isoStr) {
  const s = String(isoStr || '')
  const tIdx = s.indexOf('T')
  if (tIdx !== -1 && s.length >= tIdx + 9) {
    return s.slice(tIdx + 1, tIdx + 9)
  }
  return s || '—'
}

function formatIsoClock(isoStr) {
  const dt = new Date(isoStr)
  if (Number.isNaN(dt.getTime())) return ''
  return dt.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })
}

async function copyAlertMessage(alert) {
  try {
    await navigator.clipboard.writeText(alert.message || '')
    copiedKey.value = alert.key
    setTimeout(() => {
      if (copiedKey.value === alert.key) copiedKey.value = ''
    }, 1800)
  } catch {
    // Gene - Dec 27, 2026: Ignore clipboard access denial
  }
}
</script>
