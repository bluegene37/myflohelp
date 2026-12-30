<!-- Gene - Dec 30, 2026: Modal for persistent SQLite Broker Monitor telemetry history, durable incident acknowledgments, and webhook/email alert hooks -->
<template>
  <Teleport to="body">
    <div
      v-if="open"
      class="fixed inset-0 z-[72] flex items-center justify-center bg-black/55 p-3 sm:p-5 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
      aria-label="Broker Telemetry History, Incidents, and Alert Hooks"
      @click.self="$emit('close')"
    >
      <div class="flex max-h-[90vh] w-full max-w-5xl flex-col overflow-hidden rounded-2xl border border-[#DCEAE2] bg-white shadow-2xl dark:border-[#1E332B] dark:bg-[#121F1A]">
        <!-- Gene - Dec 30, 2026: Header -->
        <div class="flex flex-wrap items-center justify-between gap-3 border-b border-[#E2EDE7] px-5 py-4 dark:border-[#1E332B]">
          <div class="flex items-center gap-2.5 min-w-0">
            <span class="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-[#ECF7F1] text-[#0A8F5C] dark:bg-[#173026] dark:text-[#72CA9B]">
              <Activity class="h-4 w-4" />
            </span>
            <div class="min-w-0">
              <h2 class="text-base font-extrabold text-[#10221B] dark:text-[#EDF5F0]">
                Broker Telemetry History, Incidents &amp; Alert Hooks
              </h2>
              <p class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
                SQLite minute rollups (14-day retention), durable incident timeline, and Teams/Slack/Email alert delivery.
              </p>
            </div>
          </div>

          <div class="flex items-center gap-2">
            <div class="inline-flex rounded-xl border border-[#E2EDE7] bg-[#F6FAF8] p-0.5 text-xs dark:border-[#1E332B] dark:bg-[#0F1B17]">
              <button
                v-for="t in [
                  { id: 'incidents', label: `Incidents (${incidents.length})` },
                  { id: 'history', label: 'Telemetry History' },
                  { id: 'hooks', label: 'Webhook & Email Hooks' }
                ]"
                :key="t.id"
                type="button"
                @click="switchTab(t.id)"
                class="rounded-lg px-3 py-1 font-semibold transition"
                :class="activeTab === t.id
                  ? 'bg-white text-[#10221B] shadow-sm dark:bg-[#1A2D26] dark:text-[#EDF5F0]'
                  : 'text-[#4B6359] hover:text-[#10221B] dark:text-[#98B3A7]'"
              >
                {{ t.label }}
              </button>
            </div>
            <button
              type="button"
              @click="$emit('close')"
              aria-label="Close telemetry history modal"
              class="rounded-lg p-1.5 text-[#4B6359] hover:bg-[#ECF7F1] dark:text-[#98B3A7] dark:hover:bg-[#172821]"
            >
              <X class="h-4 w-4" />
            </button>
          </div>
        </div>

        <!-- Gene - Dec 30, 2026: Body -->
        <div class="flex-1 overflow-y-auto p-5 space-y-4 text-xs">
          <!-- Gene - Dec 30, 2026: TAB 1: Durable Incidents -->
          <template v-if="activeTab === 'incidents'">
            <div class="flex flex-wrap items-center justify-between gap-2">
              <div class="flex flex-wrap gap-1.5">
                <button
                  v-for="sf in [
                    { id: 'all', label: 'All' },
                    { id: 'active', label: 'Active' },
                    { id: 'open', label: 'Open' },
                    { id: 'acknowledged', label: 'Acknowledged' },
                    { id: 'resolved', label: 'Resolved' }
                  ]"
                  :key="sf.id"
                  type="button"
                  @click="incidentStatus = sf.id; loadIncidents()"
                  class="rounded-full border px-3 py-1 text-[11px] font-semibold transition"
                  :class="incidentStatus === sf.id
                    ? 'border-[#0A8F5C] bg-[#0A8F5C] text-white'
                    : 'border-[#DCEAE2] bg-[#F6FAF8] text-[#4B6359] hover:border-[#0A8F5C] dark:border-[#1E332B] dark:bg-[#0B1411] dark:text-[#98B3A7]'"
                >
                  {{ sf.label }}
                </button>
              </div>
              <button type="button" @click="loadIncidents" class="myflo-btn-secondary !px-2.5 !py-1 !text-[11px]">
                <RefreshCw class="h-3 w-3" :class="loadingIncidents ? 'animate-spin' : ''" />
                Refresh
              </button>
            </div>

            <div v-if="loadingIncidents && !incidents.length" class="p-8 text-center text-[#4B6359]">
              Loading incident timeline...
            </div>
            <div
              v-else-if="!incidents.length"
              class="rounded-xl border border-[#C8E9D7] bg-[#ECF7F1]/70 p-8 text-center font-semibold text-[#077349] dark:border-[#1E332B] dark:bg-[#173026] dark:text-[#72CA9B]"
            >
              No incidents recorded in this status view.
            </div>
            <div v-else class="space-y-2.5">
              <div
                v-for="inc in incidents"
                :key="`inc-${inc.id}`"
                class="rounded-xl border border-[#E2EDE7] bg-[#FCFDFC] p-3.5 space-y-2 dark:border-[#1E332B] dark:bg-[#0F1B17]"
              >
                <div class="flex flex-wrap items-start justify-between gap-2">
                  <div class="space-y-0.5">
                    <div class="flex flex-wrap items-center gap-1.5">
                      <span :class="sevPill(inc.severity)">{{ inc.severity }}</span>
                      <span :class="statusPill(inc.status)">{{ inc.status }}</span>
                      <span class="font-extrabold text-[#0A8F5C] dark:text-[#72CA9B]">{{ inc.app_name }}</span>
                      <span class="font-bold text-[#10221B] dark:text-[#EDF5F0]">{{ inc.rule_name }}</span>
                    </div>
                    <p class="text-[#233E33] dark:text-[#CDE3D7]">{{ inc.message }}</p>
                    <div class="flex flex-wrap items-center gap-x-3 gap-y-0.5 text-[11px] text-[#5D7A6E] dark:text-[#84A396]">
                      <span>First seen: {{ formatTs(inc.first_seen_at) }}</span>
                      <span>&bull; Last seen: {{ formatTs(inc.last_seen_at) }}</span>
                      <span v-if="inc.resolved_at">&bull; Resolved: {{ formatTs(inc.resolved_at) }}</span>
                      <span>&bull; Peak {{ inc.peak_app_count }} req</span>
                      <span v-if="inc.max_elapsed_sec > 0">&bull; Max {{ inc.max_elapsed_sec }}s</span>
                    </div>
                    <div v-if="inc.ack_by_name" class="text-[11px] font-semibold text-[#077349] dark:text-[#72CA9B]">
                      Acknowledged by {{ inc.ack_by_name }}<template v-if="inc.ack_note">: "{{ inc.ack_note }}"</template>
                    </div>
                  </div>

                  <div v-if="inc.status === 'open'" class="flex items-center gap-1.5 shrink-0">
                    <input
                      v-model="ackNotes[inc.id]"
                      type="text"
                      placeholder="Optional note..."
                      class="w-36 rounded-lg border border-[#DCEAE2] bg-white px-2 py-1 text-[11px] dark:border-[#1E332B] dark:bg-[#121F1A]"
                    />
                    <button
                      type="button"
                      @click="ackIncident(inc)"
                      class="myflo-btn-secondary !px-2.5 !py-1 !text-[11px]"
                    >
                      Acknowledge
                    </button>
                  </div>
                </div>
              </div>
            </div>
          </template>

          <!-- Gene - Dec 30, 2026: TAB 2: Persistent SQLite Telemetry History -->
          <template v-else-if="activeTab === 'history'">
            <div class="flex flex-wrap items-center justify-between gap-2">
              <div class="flex items-center gap-1.5">
                <button
                  v-for="hr in [6, 24, 72, 168]"
                  :key="hr"
                  type="button"
                  @click="historyHours = hr; loadHistory()"
                  class="rounded-full border px-3 py-1 text-[11px] font-semibold transition"
                  :class="historyHours === hr
                    ? 'border-[#0A8F5C] bg-[#0A8F5C] text-white'
                    : 'border-[#DCEAE2] bg-[#F6FAF8] text-[#4B6359] hover:border-[#0A8F5C] dark:border-[#1E332B] dark:bg-[#0B1411] dark:text-[#98B3A7]'"
                >
                  {{ hr >= 24 ? `${hr / 24}d` : `${hr}h` }}
                </button>
              </div>
              <button type="button" @click="loadHistory" class="myflo-btn-secondary !px-2.5 !py-1 !text-[11px]">
                <RefreshCw class="h-3 w-3" :class="loadingHistory ? 'animate-spin' : ''" />
                Refresh
              </button>
            </div>

            <div class="grid gap-3 sm:grid-cols-5">
              <div class="rounded-xl border border-[#DCEAE2] bg-[#F8FCFA] p-3 dark:border-[#1E332B] dark:bg-[#0D1814]">
                <div class="text-[10px] font-bold uppercase text-[#4B6359] dark:text-[#98B3A7]">Captured Minutes</div>
                <div class="mt-1 text-xl font-extrabold tabular-nums">{{ historyData.summary?.sample_minutes || 0 }}</div>
              </div>
              <div class="rounded-xl border border-[#DCEAE2] bg-[#F8FCFA] p-3 dark:border-[#1E332B] dark:bg-[#0D1814]">
                <div class="text-[10px] font-bold uppercase text-[#4B6359] dark:text-[#98B3A7]">Avg Throughput</div>
                <div class="mt-1 text-xl font-extrabold tabular-nums text-[#0A8F5C] dark:text-[#72CA9B]">
                  {{ historyData.summary?.avg_rpm || 0 }} /min
                </div>
              </div>
              <div class="rounded-xl border border-[#DCEAE2] bg-[#F8FCFA] p-3 dark:border-[#1E332B] dark:bg-[#0D1814]">
                <div class="text-[10px] font-bold uppercase text-[#4B6359] dark:text-[#98B3A7]">Peak Throughput</div>
                <div class="mt-1 text-xl font-extrabold tabular-nums">{{ historyData.summary?.peak_rpm || 0 }} /min</div>
              </div>
              <div class="rounded-xl border border-[#DCEAE2] bg-[#F8FCFA] p-3 dark:border-[#1E332B] dark:bg-[#0D1814]">
                <div class="text-[10px] font-bold uppercase text-[#4B6359] dark:text-[#98B3A7]">Failure Minutes</div>
                <div class="mt-1 text-xl font-extrabold tabular-nums text-rose-600 dark:text-rose-400">
                  {{ historyData.summary?.failed_minutes || 0 }}
                </div>
              </div>
              <div class="rounded-xl border border-[#DCEAE2] bg-[#F8FCFA] p-3 dark:border-[#1E332B] dark:bg-[#0D1814]">
                <div class="text-[10px] font-bold uppercase text-[#4B6359] dark:text-[#98B3A7]">Max Request</div>
                <div class="mt-1 text-xl font-extrabold tabular-nums text-amber-600 dark:text-amber-400">
                  {{ historyData.summary?.max_elapsed_sec || 0 }}s
                </div>
              </div>
            </div>

            <div v-if="!historyData.points?.length" class="rounded-xl border border-dashed border-[#DCEAE2] p-8 text-center text-[#4B6359] dark:border-[#1E332B] dark:text-[#98B3A7]">
              Telemetry rollups accumulate automatically in SQLite whenever live Broker snapshots are polled.
            </div>
            <div v-else class="overflow-x-auto max-h-80 overflow-y-auto rounded-xl border border-[#E2EDE7] dark:border-[#1E332B]">
              <table class="min-w-full divide-y divide-[#E2EDE7] text-left dark:divide-[#1E332B]">
                <thead class="sticky top-0 bg-[#F6FAF8] text-[10px] font-bold uppercase text-[#4B6359] dark:bg-[#0F1B17] dark:text-[#98B3A7]">
                  <tr>
                    <th class="px-3 py-2">Minute (UTC)</th>
                    <th class="px-3 py-2">RPM</th>
                    <th class="px-3 py-2">Failed / In Use</th>
                    <th class="px-3 py-2">Slow</th>
                    <th class="px-3 py-2">Max Elapsed</th>
                    <th class="px-3 py-2">State</th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-[#EDF4F0] tabular-nums dark:divide-[#1A2B24]">
                  <tr v-for="pt in [...historyData.points].reverse().slice(0, 120)" :key="pt.minute_utc">
                    <td class="px-3 py-1.5 font-mono text-[11px]">{{ formatTs(pt.minute_utc) }}</td>
                    <td class="px-3 py-1.5 font-bold">{{ pt.current_rpm }}</td>
                    <td class="px-3 py-1.5" :class="pt.failed_count + pt.in_use_count > 0 ? 'font-bold text-rose-600' : ''">
                      {{ pt.failed_count }} / {{ pt.in_use_count }}
                    </td>
                    <td class="px-3 py-1.5">{{ pt.long_count }}</td>
                    <td class="px-3 py-1.5">{{ pt.longest_elapsed_sec }}s</td>
                    <td class="px-3 py-1.5">
                      <span
                        class="rounded-full px-2 py-0.5 text-[10px] font-bold uppercase"
                        :class="pt.health_state === 'critical'
                          ? 'bg-rose-100 text-rose-700 dark:bg-rose-950/60 dark:text-rose-300'
                          : pt.health_state === 'warning'
                            ? 'bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300'
                            : 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300'"
                      >
                        {{ pt.health_state }}
                      </span>
                      <span
                        v-for="af in (pt.anomaly_flags || [])"
                        :key="af"
                        class="ml-1 rounded bg-purple-100 px-1.5 py-0.5 text-[9px] font-bold uppercase text-purple-800 dark:bg-purple-950/60 dark:text-purple-300"
                      >
                        {{ af.replace('_', ' ') }}
                      </span>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </template>

          <!-- Gene - Dec 30, 2026: TAB 3: Outbound Webhook & Email Hooks -->
          <template v-else>
            <form @submit.prevent="saveHooks" class="space-y-4">
              <div class="flex items-center justify-between gap-3 rounded-xl border border-[#DCEAE2] bg-[#F8FCFA] p-3.5 dark:border-[#1E332B] dark:bg-[#0D1814]">
                <div>
                  <div class="font-bold text-[#10221B] dark:text-[#EDF5F0]">Automated Outbound Alert Hooks</div>
                  <p class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
                    Delivers Teams/Slack/JSON webhooks and email alerts using existing Studio Email Settings when rules or anomalies fire.
                  </p>
                </div>
                <label class="inline-flex items-center gap-2 font-bold">
                  <input v-model="hooksForm.enabled" :disabled="!hooksCanManage" type="checkbox" class="h-4 w-4 accent-[#0A8F5C]" />
                  <span>{{ hooksForm.enabled ? 'Enabled' : 'Disabled' }}</span>
                </label>
              </div>

              <div class="grid gap-3 sm:grid-cols-2">
                <div class="space-y-1">
                  <label class="font-bold">Minimum Severity</label>
                  <select
                    v-model="hooksForm.min_severity"
                    :disabled="!hooksCanManage"
                    class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]"
                  >
                    <option value="critical">Critical Only</option>
                    <option value="warning">Critical &amp; Warning</option>
                  </select>
                </div>
                <div class="space-y-1">
                  <label class="font-bold">Repeat Cooldown (Minutes)</label>
                  <input
                    v-model.number="hooksForm.cooldown_minutes"
                    :disabled="!hooksCanManage"
                    type="number"
                    min="1"
                    max="1440"
                    class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 font-mono dark:border-[#1E332B] dark:bg-[#0B1411]"
                  />
                </div>
              </div>

              <div class="space-y-1">
                <label class="font-bold">Webhook URL (Teams / Slack / Generic JSON)</label>
                <input
                  v-model="hooksForm.webhook_url"
                  :disabled="!hooksCanManage"
                  type="url"
                  placeholder="https://outlook.office.com/webhook/..."
                  class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 font-mono dark:border-[#1E332B] dark:bg-[#0B1411]"
                />
              </div>

              <div class="space-y-1">
                <label class="font-bold">Email Recipients (comma-separated)</label>
                <input
                  v-model="hooksForm.email_recipients"
                  :disabled="!hooksCanManage"
                  type="text"
                  placeholder="ops@myflo.com.au, oncall@myflo.com.au"
                  class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 font-mono dark:border-[#1E332B] dark:bg-[#0B1411]"
                />
              </div>

              <div v-if="!hooksCanManage" class="text-[11px] text-amber-700 dark:text-amber-300">
                Requires <code>settings.manage</code> permission to modify outbound webhook or email destinations.
              </div>

              <div v-else class="flex flex-wrap items-center justify-between gap-2 pt-2">
                <button
                  type="button"
                  :disabled="testingHooks"
                  @click="sendTestHook"
                  class="myflo-btn-secondary !text-xs disabled:opacity-60"
                >
                  <Send class="h-3.5 w-3.5 text-[#0A8F5C]" />
                  {{ testingHooks ? 'Sending Test...' : 'Send Test Alert' }}
                </button>
                <button
                  type="submit"
                  :disabled="savingHooks"
                  class="myflo-btn-primary !text-xs disabled:opacity-60"
                >
                  {{ savingHooks ? 'Saving...' : 'Save Alert Hooks' }}
                </button>
              </div>
            </form>
          </template>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
// Gene - Dec 30, 2026: Broker telemetry history, incident management, and outbound alert hooks modal controller
import { reactive, ref, watch } from 'vue'
import { Activity, RefreshCw, Send, X } from 'lucide-vue-next'
import { apiRequest } from '@/services/api'
import { useUiStore } from '@/stores/ui'

const props = defineProps({
  open: { type: Boolean, default: false }
})

const emit = defineEmits(['close', 'incidents-changed'])
const ui = useUiStore()

const activeTab = ref('incidents')
const incidentStatus = ref('all')
const loadingIncidents = ref(false)
const incidents = ref([])
const ackNotes = reactive({})

const historyHours = ref(24)
const loadingHistory = ref(false)
const historyData = ref({ summary: {}, points: [] })

const hooksCanManage = ref(false)
const savingHooks = ref(false)
const testingHooks = ref(false)
const hooksForm = reactive({
  enabled: false,
  min_severity: 'critical',
  cooldown_minutes: 15,
  webhook_url: '',
  email_recipients: ''
})

function switchTab(tab) {
  activeTab.value = tab
  if (tab === 'history') loadHistory()
  if (tab === 'hooks') loadHooks()
  if (tab === 'incidents') loadIncidents()
}

async function loadIncidents() {
  loadingIncidents.value = true
  try {
    const res = await apiRequest(`/api/v1/broker-monitor/incidents?status=${incidentStatus.value}&limit=60`)
    incidents.value = res?.items || []
  } catch (err) {
    ui.notify(err?.message || 'Unable to load broker incidents', 'error')
  } finally {
    loadingIncidents.value = false
  }
}

async function ackIncident(inc) {
  try {
    const note = ackNotes[inc.id] || ''
    const res = await apiRequest(`/api/v1/broker-monitor/incidents/${inc.id}/ack`, {
      method: 'POST',
      body: { note }
    })
    inc.status = res.status || 'acknowledged'
    inc.ack_by_name = res.ack_by_name || 'Staff'
    inc.ack_note = note
    ui.notify('Incident acknowledged.', 'success')
    emit('incidents-changed')
  } catch (err) {
    ui.notify(err?.message || 'Unable to acknowledge incident', 'error')
  }
}

async function loadHistory() {
  loadingHistory.value = true
  try {
    historyData.value = await apiRequest(`/api/v1/broker-monitor/history?hours=${historyHours.value}`)
  } catch (err) {
    ui.notify(err?.message || 'Unable to load telemetry history', 'error')
  } finally {
    loadingHistory.value = false
  }
}

async function loadHooks() {
  try {
    const res = await apiRequest('/api/v1/broker-monitor/notifications')
    hooksForm.enabled = Boolean(res?.enabled)
    hooksForm.min_severity = res?.min_severity || 'critical'
    hooksForm.cooldown_minutes = Number(res?.cooldown_minutes || 15)
    hooksForm.webhook_url = res?.webhook_url || ''
    hooksForm.email_recipients = res?.email_recipients || ''
    hooksCanManage.value = Boolean(res?.can_manage)
  } catch {
    hooksCanManage.value = false
  }
}

async function saveHooks() {
  savingHooks.value = true
  try {
    await apiRequest('/api/v1/broker-monitor/notifications', {
      method: 'PUT',
      body: { ...hooksForm }
    })
    ui.notify('Broker alert hooks saved.', 'success')
  } catch (err) {
    ui.notify(err?.message || 'Unable to save alert hooks', 'error')
  } finally {
    savingHooks.value = false
  }
}

async function sendTestHook() {
  testingHooks.value = true
  try {
    const res = await apiRequest('/api/v1/broker-monitor/notifications/test', { method: 'POST' })
    const parts = []
    if (res.webhook_sent) parts.push('webhook sent')
    if (res.webhook_error) parts.push(`webhook error: ${res.webhook_error}`)
    if (res.emails_sent?.length) parts.push(`emailed ${res.emails_sent.length} recipient(s)`)
    if (res.emails_failed?.length) parts.push(`${res.emails_failed.length} email(s) failed`)
    ui.notify(parts.join(', ') || 'Test completed.', res.webhook_error || res.emails_failed?.length ? 'warning' : 'success')
  } catch (err) {
    ui.notify(err?.message || 'Test alert failed', 'error')
  } finally {
    testingHooks.value = false
  }
}

function formatTs(iso) {
  return String(iso || '').replace('T', ' ').slice(0, 19)
}

function sevPill(sev) {
  const base = 'rounded-full px-2 py-0.5 text-[10px] font-extrabold uppercase'
  if (sev === 'critical') return `${base} bg-rose-600 text-white`
  if (sev === 'warning') return `${base} bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300`
  return `${base} bg-sky-100 text-sky-800 dark:bg-sky-950/60 dark:text-sky-300`
}

function statusPill(st) {
  const base = 'rounded-full px-2 py-0.5 text-[10px] font-bold uppercase'
  if (st === 'open') return `${base} bg-rose-100 text-rose-800 dark:bg-rose-950/60 dark:text-rose-300`
  if (st === 'acknowledged') return `${base} bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300`
  return `${base} bg-emerald-100 text-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300`
}

watch(
  () => props.open,
  (isOpen) => {
    if (isOpen) {
      loadIncidents()
      loadHooks()
    }
  }
)
</script>
