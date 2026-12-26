<!-- Gene - Dec 17, 2026: Fast keyset-paginated Audit Trail and Email Delivery Logs view -->
<template>
  <div class="space-y-5">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <div>
        <h1 class="text-2xl font-extrabold text-[#10221B] dark:text-[#EDF5F0]">Audit &amp; Email Logs</h1>
        <!-- Gene - Dec, 17, 2026: Use provider-neutral delivery log wording -->
        <!--
        <p class="text-xs text-[#4B6359] dark:text-[#98B3A7]">
          Inspect staff activity, security events, and per-recipient SMTP delivery outcomes.
        </p>
        -->
        <p class="text-xs text-[#4B6359] dark:text-[#98B3A7]">
          Global audit trail across all Studio records, staff activity, security events, and email delivery outcomes.
        </p>
      </div>
      <div class="flex flex-wrap items-center gap-2">
        <button
          v-if="hasActiveTabPermission"
          type="button"
          @click="refreshActiveTab"
          :disabled="loading"
          class="myflo-btn-secondary !text-xs"
        >
          <RefreshCw class="h-3.5 w-3.5" :class="loading ? 'animate-spin' : ''" />
          Refresh
        </button>
        <button
          v-if="hasActiveTabPermission"
          type="button"
          @click="exportCsv"
          :disabled="exporting"
          class="myflo-btn-secondary !text-xs"
        >
          <Download class="h-3.5 w-3.5" />
          {{ exporting ? 'Exporting...' : 'Export CSV' }}
        </button>
        <!-- Gene - Dec, 17, 2026: Support pruning old audit logs or old email logs from header -->
        <!--
        <button
          v-if="activeTab === 'audit' && auth.isSuperAdmin && canViewAudit"
          type="button"
          @click="pruneOldAuditLogs"
          :disabled="pruning"
          class="rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-xs font-semibold text-red-700 hover:bg-red-100 disabled:opacity-50 dark:border-red-900 dark:bg-red-950/40 dark:text-red-300"
        >
          <Trash2 class="inline h-3.5 w-3.5 mr-1 -mt-0.5" />
          {{ pruning ? 'Pruning...' : 'Prune > 90 days' }}
        </button>
        -->
        <button
          v-if="auth.isSuperAdmin && ((activeTab === 'audit' && canViewAudit) || (activeTab === 'email' && canViewEmailLogs))"
          type="button"
          @click="activeTab === 'email' ? pruneOldEmailLogs() : pruneOldAuditLogs()"
          :disabled="pruning"
          class="rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-xs font-semibold text-red-700 hover:bg-red-100 disabled:opacity-50 dark:border-red-900 dark:bg-red-950/40 dark:text-red-300"
        >
          <Trash2 class="inline h-3.5 w-3.5 mr-1 -mt-0.5" />
          {{ pruning ? 'Pruning...' : 'Prune > 90 days' }}
        </button>
      </div>
    </div>

    <div
      v-if="!canViewAudit && !canViewEmailLogs"
      class="rounded-2xl border border-[#E2EDE7] bg-white p-10 text-center text-xs text-[#4B6359] dark:border-[#1E332B] dark:bg-[#121F1A]"
    >
      You do not have permission to view audit or email logs.
    </div>

    <template v-else>
      <!-- Gene - Dec 17, 2026: Tabs -->
      <div class="flex flex-wrap items-center justify-between gap-3 border-b border-[#E2EDE7] pb-2 dark:border-[#1E332B]">
        <div class="flex items-center gap-2">
          <button
            v-if="canViewAudit"
            type="button"
            @click="switchTab('audit')"
            class="inline-flex items-center gap-2 rounded-xl px-3.5 py-2 text-xs font-semibold transition"
            :class="activeTab === 'audit'
              ? 'bg-[#0A8F5C] text-white'
              : 'text-[#4B6359] hover:bg-[#ECF7F1] dark:text-[#98B3A7] dark:hover:bg-[#172821]'"
          >
            <ScrollText class="h-3.5 w-3.5" />
            Audit Trail
          </button>
          <button
            v-if="canViewEmailLogs"
            type="button"
            @click="switchTab('email')"
            class="inline-flex items-center gap-2 rounded-xl px-3.5 py-2 text-xs font-semibold transition"
            :class="activeTab === 'email'
              ? 'bg-[#0A8F5C] text-white'
              : 'text-[#4B6359] hover:bg-[#ECF7F1] dark:text-[#98B3A7] dark:hover:bg-[#172821]'"
          >
            <Mail class="h-3.5 w-3.5" />
            Email Logs
          </button>
        </div>
        <div v-if="activeQueryMs !== null" class="font-mono text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
          Query: {{ activeQueryMs }} ms
        </div>
      </div>

      <!-- Gene - Dec 17, 2026: AUDIT TRAIL TAB -->
      <div v-if="activeTab === 'audit' && canViewAudit" class="space-y-4">
        <div class="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-6 rounded-2xl border border-[#E2EDE7] bg-white p-3 text-xs dark:border-[#1E332B] dark:bg-[#121F1A]">
          <div class="relative lg:col-span-2">
            <Search class="absolute left-3 top-2.5 h-3.5 w-3.5 text-[#4B6359]" />
            <input
              v-model="auditFilters.q"
              type="text"
              placeholder="Search actor, target, summary, IP..."
              class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] pl-8 pr-3 py-1.5 focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#0B1411]"
            />
          </div>
          <select
            v-model="auditFilters.entity_type"
            @change="reloadAudit"
            class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-1.5 dark:border-[#1E332B] dark:bg-[#0B1411]"
          >
            <option value="">All Entities</option>
            <option value="auth">auth</option>
            <option value="article">article</option>
            <option value="user">user</option>
            <option value="access_level">access_level</option>
            <option value="category">category</option>
            <option value="template">template</option>
            <option value="email_template">email_template</option>
            <option value="media">media</option>
            <!-- Gene - Dec 22, 2026: Include newer release note, schema map, and email log entity types -->
            <option value="release_note">release_note</option>
            <option value="dev_playbook">dev_playbook</option>
            <option value="schema_scan">schema_scan</option>
            <option value="schema_scan_folder">schema_scan_folder</option>
            <option value="email_log">email_log</option>
            <option value="import">import</option>
            <option value="settings">settings</option>
            <option value="backup">backup</option>
            <option value="audit_log">audit_log</option>
          </select>
          <select
            v-model="auditFilters.status"
            @change="reloadAudit"
            class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-1.5 dark:border-[#1E332B] dark:bg-[#0B1411]"
          >
            <option value="">All Statuses</option>
            <option value="success">Success</option>
            <option value="failed">Failed</option>
          </select>
          <input
            v-model="auditFilters.date_from"
            type="date"
            aria-label="From date"
            @change="reloadAudit"
            class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-1.5 dark:border-[#1E332B] dark:bg-[#0B1411]"
          />
          <div class="flex items-center gap-1.5">
            <input
              v-model="auditFilters.date_to"
              type="date"
              aria-label="To date"
              @change="reloadAudit"
              class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-1.5 dark:border-[#1E332B] dark:bg-[#0B1411]"
            />
            <button type="button" @click="clearAuditFilters" class="myflo-btn-secondary !px-2.5 !py-1.5 !text-[11px] shrink-0">
              Clear
            </button>
          </div>
        </div>

        <!-- Gene - Dec 22, 2026: Active record filter chip when deep-linked from a Record History drawer -->
        <div
          v-if="auditFilters.entity_id"
          class="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#A9DFC3] bg-[#ECF7F1] px-3.5 py-2 text-xs text-[#077349] dark:border-[#1E332B] dark:bg-[#173026] dark:text-[#72CA9B]"
        >
          <span class="font-semibold">
            Filtered to record:
            <code class="font-mono font-bold">{{ auditFilters.entity_type || 'any' }} #{{ auditFilters.entity_id }}</code>
          </span>
          <button
            type="button"
            @click="clearRecordFilter"
            class="inline-flex items-center gap-1 rounded-lg border border-[#0A8F5C]/30 bg-white/80 px-2 py-0.5 text-[11px] font-semibold text-[#077349] hover:bg-white dark:bg-[#0F1C17] dark:text-[#72CA9B]"
          >
            Clear record filter &times;
          </button>
        </div>

        <div class="overflow-x-auto rounded-2xl border border-[#E2EDE7] bg-white shadow-sm dark:border-[#1E332B] dark:bg-[#121F1A]">
          <table class="w-full text-left text-xs">
            <thead class="border-b border-[#E2EDE7] bg-[#F6FAF8] text-[11px] uppercase tracking-wider text-[#4B6359] dark:border-[#1E332B] dark:bg-[#0F1C17] dark:text-[#98B3A7]">
              <tr>
                <th class="px-4 py-3">Time</th>
                <th class="px-4 py-3">Actor</th>
                <th class="px-4 py-3">Action</th>
                <th class="px-4 py-3">Target</th>
                <th class="px-4 py-3">Summary</th>
                <th class="px-4 py-3">IP</th>
                <th class="px-4 py-3 text-right">Status</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-[#E2EDE7] dark:divide-[#1E332B]">
              <tr v-if="loading && auditItems.length === 0">
                <td colspan="7" class="px-4 py-10 text-center text-[#4B6359]">Loading audit logs...</td>
              </tr>
              <tr v-else-if="auditItems.length === 0">
                <td colspan="7" class="px-4 py-10 text-center text-[#4B6359]">No audit entries match the current filters.</td>
              </tr>
              <template v-for="row in auditItems" :key="row.id">
                <tr
                  tabindex="0"
                  @click="toggleAuditDetail(row.id)"
                  @keydown.enter.prevent="toggleAuditDetail(row.id)"
                  @keydown.space.prevent="toggleAuditDetail(row.id)"
                  class="cursor-pointer transition hover:bg-[#F6FAF8] focus:bg-[#ECF7F1]/70 focus:outline-none dark:hover:bg-[#172821]"
                >
                  <td class="px-4 py-2.5 whitespace-nowrap font-mono text-[11px] text-[#4B6359] dark:text-[#98B3A7]" :title="row.created_at">
                    {{ formatLocalTime(row.created_at) }}
                  </td>
                  <td class="px-4 py-2.5">
                    <div class="font-semibold text-[#10221B] dark:text-[#EDF5F0] truncate max-w-[160px]">
                      {{ row.actor_name || row.actor_email || 'System' }}
                    </div>
                    <div v-if="row.actor_email && row.actor_name" class="text-[11px] text-[#4B6359] dark:text-[#98B3A7] truncate max-w-[160px]">
                      {{ row.actor_email }}
                    </div>
                  </td>
                  <td class="px-4 py-2.5 whitespace-nowrap">
                    <span class="rounded-md px-2 py-0.5 font-mono text-[11px] font-semibold" :class="actionBadgeClass(row)">
                      {{ row.action }}
                    </span>
                  </td>
                  <td class="px-4 py-2.5">
                    <div class="font-medium text-[#10221B] dark:text-[#EDF5F0] truncate max-w-[180px]">
                      {{ row.target_label || row.entity_id || '-' }}
                    </div>
                    <div class="text-[10px] uppercase text-[#4B6359] dark:text-[#98B3A7]">
                      {{ row.entity_type }}{{ row.entity_id ? ` #${row.entity_id}` : '' }}
                    </div>
                  </td>
                  <td class="px-4 py-2.5 text-[#10221B] dark:text-[#EDF5F0] max-w-[260px]" :title="row.summary">
                    <div class="truncate">{{ row.summary }}</div>
                    <span
                      v-if="getAuditChanges(row).length > 0"
                      class="mt-0.5 inline-block rounded-full bg-[#ECF7F1] px-1.5 py-0.2 font-mono text-[10px] font-semibold text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]"
                    >
                      {{ getAuditChanges(row).length }} field{{ getAuditChanges(row).length === 1 ? '' : 's' }}
                    </span>
                  </td>
                  <td class="px-4 py-2.5 whitespace-nowrap font-mono text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
                    {{ row.ip_address || '-' }}
                  </td>
                  <td class="px-4 py-2.5 whitespace-nowrap text-right">
                    <span
                      class="rounded-full px-2 py-0.5 text-[10px] font-bold uppercase"
                      :class="row.status === 'failed'
                        ? 'bg-red-100 text-red-700 dark:bg-red-950/60 dark:text-red-300'
                        : 'bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#52B667]'"
                    >
                      {{ row.status }}
                    </span>
                  </td>
                </tr>
                <tr v-if="expandedAuditId === row.id" class="bg-[#F6FAF8] dark:bg-[#0B1411]">
                  <td colspan="7" class="px-5 py-3 space-y-2.5">
                    <div class="flex flex-wrap items-center justify-between gap-2">
                      <div class="flex flex-wrap gap-4 text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
                        <span><strong>UTC:</strong> <code class="font-mono">{{ row.created_at }}</code></span>
                        <span v-if="row.actor_role"><strong>Role:</strong> {{ row.actor_role }}</span>
                        <span v-if="row.user_agent" class="truncate max-w-xl"><strong>User Agent:</strong> {{ row.user_agent }}</span>
                      </div>
                      <!-- Gene - Dec 22, 2026: Pivot to this exact record's timeline in one click -->
                      <button
                        v-if="row.entity_type && row.entity_id"
                        type="button"
                        @click.stop="filterToRecord(row.entity_type, row.entity_id)"
                        class="myflo-btn-secondary !px-2.5 !py-1 !text-[11px]"
                      >
                        Filter this record
                      </button>
                    </div>
                    <!-- Gene - Dec 22, 2026: Visual Field | Before | After diff table when structured changes exist -->
                    <div
                      v-if="getAuditChanges(row).length > 0"
                      class="overflow-x-auto rounded-xl border border-[#DCEAE2] bg-white dark:border-[#1E332B] dark:bg-[#121F1A]"
                    >
                      <table class="w-full text-left text-[11px]">
                        <thead class="border-b border-[#E2EDE7] bg-[#F6FAF8] text-[10px] uppercase tracking-wider text-[#4B6359] dark:border-[#1E332B] dark:bg-[#0F1C17] dark:text-[#98B3A7]">
                          <tr>
                            <th class="px-3 py-1.5 w-36">Field</th>
                            <th class="px-3 py-1.5">Before</th>
                            <th class="px-3 py-1.5">After</th>
                          </tr>
                        </thead>
                        <tbody class="divide-y divide-[#E2EDE7] dark:divide-[#1E332B]">
                          <tr v-for="(chg, idx) in getAuditChanges(row)" :key="`${row.id}-${chg.field}-${idx}`">
                            <td class="px-3 py-2 align-top font-semibold text-[#10221B] dark:text-[#EDF5F0]">
                              {{ chg.label || chg.field }}
                            </td>
                            <td class="px-3 py-2 align-top">
                              <span
                                v-if="chg.from !== undefined && chg.from !== null && String(chg.from) !== ''"
                                class="inline-block max-w-full break-words rounded bg-red-50 px-1.5 py-0.5 font-mono text-[11px] text-red-800 dark:bg-red-950/50 dark:text-red-200"
                              >
                                {{ chg.from }}
                              </span>
                              <span v-else class="italic text-[#7A9188]">(empty)</span>
                            </td>
                            <td class="px-3 py-2 align-top">
                              <span
                                v-if="chg.to !== undefined && chg.to !== null && String(chg.to) !== ''"
                                class="inline-block max-w-full break-words rounded bg-[#ECF7F1] px-1.5 py-0.5 font-mono text-[11px] text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]"
                              >
                                {{ chg.to }}
                              </span>
                              <span v-else class="italic text-[#7A9188]">(empty)</span>
                            </td>
                          </tr>
                        </tbody>
                      </table>
                    </div>
                    <details :open="getAuditChanges(row).length === 0" class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
                      <summary class="cursor-pointer select-none font-semibold hover:text-[#0A8F5C]">Raw JSON details</summary>
                      <pre class="mt-2 overflow-x-auto rounded-xl border border-[#DCEAE2] bg-white p-3 font-mono text-[11px] text-[#10221B] dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#EDF5F0]">{{ JSON.stringify(row.details || {}, null, 2) }}</pre>
                    </details>
                  </td>
                </tr>
              </template>
            </tbody>
          </table>
        </div>

        <div v-if="auditHasMore" class="flex justify-center">
          <button type="button" @click="loadMoreAudit" :disabled="loadingMore" class="myflo-btn-secondary !text-xs">
            {{ loadingMore ? 'Loading...' : 'Load More Entries' }}
          </button>
        </div>
      </div>

      <!-- Gene - Dec 17, 2026: EMAIL LOGS TAB -->
      <div v-if="activeTab === 'email' && canViewEmailLogs" class="space-y-4">
        <div v-if="emailSummary" class="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div class="rounded-2xl border border-[#E2EDE7] bg-white p-4 dark:border-[#1E332B] dark:bg-[#121F1A]">
            <div class="text-[11px] font-semibold uppercase text-[#4B6359] dark:text-[#98B3A7]">Sent (24h)</div>
            <div class="mt-1 text-2xl font-extrabold text-[#0A8F5C]">{{ emailSummary.sent_24h }}</div>
          </div>
          <div class="rounded-2xl border border-[#E2EDE7] bg-white p-4 dark:border-[#1E332B] dark:bg-[#121F1A]">
            <div class="text-[11px] font-semibold uppercase text-[#4B6359] dark:text-[#98B3A7]">Failed (24h)</div>
            <div class="mt-1 text-2xl font-extrabold" :class="emailSummary.failed_24h > 0 ? 'text-red-600' : 'text-[#10221B] dark:text-[#EDF5F0]'">
              {{ emailSummary.failed_24h }}
            </div>
          </div>
          <div class="rounded-2xl border border-[#E2EDE7] bg-white p-4 dark:border-[#1E332B] dark:bg-[#121F1A]">
            <div class="text-[11px] font-semibold uppercase text-[#4B6359] dark:text-[#98B3A7]">Sent (30d)</div>
            <div class="mt-1 text-2xl font-extrabold text-[#0A8F5C]">{{ emailSummary.sent_30d }}</div>
          </div>
          <div class="rounded-2xl border border-[#E2EDE7] bg-white p-4 dark:border-[#1E332B] dark:bg-[#121F1A]">
            <div class="text-[11px] font-semibold uppercase text-[#4B6359] dark:text-[#98B3A7]">Failed (30d)</div>
            <div class="mt-1 text-2xl font-extrabold" :class="emailSummary.failed_30d > 0 ? 'text-red-600' : 'text-[#10221B] dark:text-[#EDF5F0]'">
              {{ emailSummary.failed_30d }}
            </div>
          </div>
        </div>

        <div class="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-6 rounded-2xl border border-[#E2EDE7] bg-white p-3 text-xs dark:border-[#1E332B] dark:bg-[#121F1A]">
          <div class="relative lg:col-span-2">
            <Search class="absolute left-3 top-2.5 h-3.5 w-3.5 text-[#4B6359]" />
            <input
              v-model="emailFilters.q"
              type="text"
              placeholder="Search recipient, subject, error, sender..."
              class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] pl-8 pr-3 py-1.5 focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#0B1411]"
            />
          </div>
          <select
            v-model="emailFilters.status"
            @change="reloadEmailLogs"
            class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-1.5 dark:border-[#1E332B] dark:bg-[#0B1411]"
          >
            <option value="">All Statuses</option>
            <option value="sent">Sent</option>
            <option value="failed">Failed</option>
          </select>
          <select
            v-model="emailFilters.template_key"
            @change="reloadEmailLogs"
            class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-1.5 dark:border-[#1E332B] dark:bg-[#0B1411]"
          >
            <option value="">All Templates</option>
            <option v-for="tk in templateFilterOptions" :key="tk" :value="tk">{{ tk }}</option>
          </select>
          <input
            v-model="emailFilters.date_from"
            type="date"
            aria-label="Email logs from date"
            @change="reloadEmailLogs"
            class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-1.5 dark:border-[#1E332B] dark:bg-[#0B1411]"
          />
          <div class="flex items-center gap-1.5">
            <input
              v-model="emailFilters.date_to"
              type="date"
              aria-label="Email logs to date"
              @change="reloadEmailLogs"
              class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-1.5 dark:border-[#1E332B] dark:bg-[#0B1411]"
            />
            <button type="button" @click="clearEmailFilters" class="myflo-btn-secondary !px-2.5 !py-1.5 !text-[11px] shrink-0">
              Clear
            </button>
          </div>
        </div>

        <div class="overflow-x-auto rounded-2xl border border-[#E2EDE7] bg-white shadow-sm dark:border-[#1E332B] dark:bg-[#121F1A]">
          <table class="w-full text-left text-xs">
            <thead class="border-b border-[#E2EDE7] bg-[#F6FAF8] text-[11px] uppercase tracking-wider text-[#4B6359] dark:border-[#1E332B] dark:bg-[#0F1C17] dark:text-[#98B3A7]">
              <tr>
                <th class="px-4 py-3">Time</th>
                <th class="px-4 py-3">Status</th>
                <th class="px-4 py-3">Template</th>
                <th class="px-4 py-3">Recipient</th>
                <th class="px-4 py-3">Subject</th>
                <th class="px-4 py-3">Sent By</th>
                <th class="px-4 py-3 text-right">Latency</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-[#E2EDE7] dark:divide-[#1E332B]">
              <tr v-if="loading && emailItems.length === 0">
                <td colspan="7" class="px-4 py-10 text-center text-[#4B6359]">Loading email logs...</td>
              </tr>
              <tr v-else-if="emailItems.length === 0">
                <td colspan="7" class="px-4 py-10 text-center text-[#4B6359]">No email delivery logs match the current filters.</td>
              </tr>
              <template v-for="row in emailItems" :key="row.id">
                <tr
                  tabindex="0"
                  @click="toggleEmailDetail(row.id)"
                  @keydown.enter.prevent="toggleEmailDetail(row.id)"
                  @keydown.space.prevent="toggleEmailDetail(row.id)"
                  class="cursor-pointer transition hover:bg-[#F6FAF8] focus:bg-[#ECF7F1]/70 focus:outline-none dark:hover:bg-[#172821]"
                >
                  <td class="px-4 py-2.5 whitespace-nowrap font-mono text-[11px] text-[#4B6359] dark:text-[#98B3A7]" :title="row.created_at">
                    {{ formatLocalTime(row.created_at) }}
                  </td>
                  <td class="px-4 py-2.5 whitespace-nowrap">
                    <span
                      class="rounded-full px-2 py-0.5 text-[10px] font-bold uppercase"
                      :class="row.status === 'failed'
                        ? 'bg-red-100 text-red-700 dark:bg-red-950/60 dark:text-red-300'
                        : 'bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#52B667]'"
                    >
                      {{ row.status }}
                    </span>
                    <!-- Gene - Dec, 17, 2026: Show latest webhook delivery event when present -->
                    <span
                      v-if="row.delivery_event"
                      class="ml-1.5 rounded-full bg-[#DCEAE2] px-2 py-0.5 text-[10px] font-semibold text-[#182921] dark:bg-[#1E332B] dark:text-[#CFE5DA]"
                    >
                      {{ row.delivery_event }}
                    </span>
                  </td>
                  <td class="px-4 py-2.5 whitespace-nowrap">
                    <span class="rounded bg-slate-100 px-2 py-0.5 font-mono text-[11px] text-slate-700 dark:bg-slate-800 dark:text-slate-200">
                      {{ row.template_key || '-' }}
                    </span>
                  </td>
                  <td class="px-4 py-2.5 font-medium text-[#10221B] dark:text-[#EDF5F0] truncate max-w-[200px]">
                    {{ row.recipient_email }}
                  </td>
                  <td class="px-4 py-2.5 text-[#10221B] dark:text-[#EDF5F0] truncate max-w-[250px]" :title="row.subject">
                    {{ row.subject }}
                  </td>
                  <td class="px-4 py-2.5 text-[#4B6359] dark:text-[#98B3A7] truncate max-w-[160px]">
                    {{ row.actor_name || row.actor_email || '-' }}
                  </td>
                  <td class="px-4 py-2.5 whitespace-nowrap text-right font-mono text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
                    {{ row.duration_ms }} ms
                  </td>
                </tr>
                <tr v-if="expandedEmailId === row.id" class="bg-[#F6FAF8] dark:bg-[#0B1411]">
                  <td colspan="7" class="px-5 py-3 space-y-2.5">
                    <div class="flex flex-wrap gap-4 text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
                      <span><strong>From:</strong> {{ row.from_email || '-' }}</span>
                      <!-- Gene - Dec, 17, 2026: Show Server / API instead of SMTP so Resend API logs fit -->
                      <!-- <span><strong>SMTP:</strong> {{ row.smtp_host ? `${row.smtp_host}:${row.smtp_port}` : '-' }}</span> -->
                      <span><strong>Server / API:</strong> {{ row.smtp_host ? `${row.smtp_host}:${row.smtp_port}` : '-' }}</span>
                      <!-- Gene - Dec, 17, 2026: Show stored provider message ID for Resend webhook tracking -->
                      <span v-if="row.provider_message_id"><strong>Message ID:</strong> <code class="font-mono">{{ row.provider_message_id }}</code></span>
                      <span v-if="row.related_label"><strong>Related:</strong> {{ row.related_label }}</span>
                      <span v-if="row.ip_address"><strong>IP:</strong> {{ row.ip_address }}</span>
                      <span><strong>UTC:</strong> <code class="font-mono">{{ row.created_at }}</code></span>
                    </div>
                    <div
                      v-if="row.error_message"
                      class="rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700 dark:border-red-900 dark:bg-red-950/40 dark:text-red-300"
                    >
                      <!-- <strong>SMTP Error:</strong> {{ row.error_message }} -->
                      <strong>Delivery Error:</strong> {{ row.error_message }}
                    </div>
                    <div v-if="row.body_preview">
                      <div class="text-[11px] font-semibold uppercase text-[#4B6359] dark:text-[#98B3A7] mb-1">
                        Redacted Message Preview
                      </div>
                      <pre class="whitespace-pre-wrap rounded-xl border border-[#DCEAE2] bg-white p-3 font-mono text-[11px] text-[#10221B] dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#EDF5F0]">{{ row.body_preview }}</pre>
                    </div>
                  </td>
                </tr>
              </template>
            </tbody>
          </table>
        </div>

        <div v-if="emailHasMore" class="flex justify-center">
          <button type="button" @click="loadMoreEmailLogs" :disabled="loadingMore" class="myflo-btn-secondary !text-xs">
            {{ loadingMore ? 'Loading...' : 'Load More Entries' }}
          </button>
        </div>
      </div>
    </template>
  </div>
</template>

<script setup>
// Gene - Dec 17, 2026: Studio Audit Trail and Email Delivery Logs view with keyset pagination and CSV export
import { Download, Mail, RefreshCw, ScrollText, Search, Trash2 } from 'lucide-vue-next'
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { apiRequest } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'

const auth = useAuthStore()
const ui = useUiStore()
const route = useRoute()
const router = useRouter()

const canViewAudit = computed(() => auth.hasPermission('audit.view'))
const canViewEmailLogs = computed(() => auth.hasPermission('email_logs.view'))

const activeTab = ref(canViewAudit.value ? 'audit' : 'email')
const hasActiveTabPermission = computed(() =>
  activeTab.value === 'audit' ? canViewAudit.value : canViewEmailLogs.value
)

const loading = ref(false)
const loadingMore = ref(false)
const exporting = ref(false)
const pruning = ref(false)

const auditItems = ref([])
const auditHasMore = ref(false)
const auditNextCursor = ref(null)
const auditQueryMs = ref(null)
const expandedAuditId = ref(null)
const auditFilters = reactive({
  q: '',
  entity_type: '',
  entity_id: '',
  status: '',
  date_from: '',
  date_to: ''
})

const emailItems = ref([])
const emailSummary = ref(null)
const emailHasMore = ref(false)
const emailNextCursor = ref(null)
const emailQueryMs = ref(null)
const expandedEmailId = ref(null)
const emailFilters = reactive({
  q: '',
  status: '',
  template_key: '',
  date_from: '',
  date_to: ''
})

const templateFilterOptions = computed(() => {
  const keys = new Set(['user_reset', 'document_share', 'test_email'])
  for (const item of emailItems.value) {
    if (item.template_key) keys.add(item.template_key)
  }
  return Array.from(keys)
})

const activeQueryMs = computed(() => (activeTab.value === 'audit' ? auditQueryMs.value : emailQueryMs.value))

let auditDebounce = null
let emailDebounce = null

function formatLocalTime(isoStr) {
  if (!isoStr) return '-'
  const d = new Date(isoStr)
  if (Number.isNaN(d.getTime())) return isoStr
  return d.toLocaleString()
}

function actionBadgeClass(row) {
  if (row.status === 'failed' || String(row.action).includes('delete')) {
    return 'bg-red-100 text-red-700 dark:bg-red-950/60 dark:text-red-300'
  }
  if (String(row.action).includes('create') || String(row.action).includes('publish')) {
    return 'bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#52B667]'
  }
  if (String(row.action).includes('update') || String(row.action).includes('status') || String(row.action).includes('rollback')) {
    return 'bg-blue-100 text-blue-800 dark:bg-blue-950/60 dark:text-blue-200'
  }
  return 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-200'
}

function buildQuery(paramsObj) {
  const sp = new URLSearchParams()
  for (const [k, v] of Object.entries(paramsObj)) {
    if (v !== null && v !== undefined && String(v).trim() !== '') {
      sp.set(k, String(v).trim())
    }
  }
  const qs = sp.toString()
  return qs ? `?${qs}` : ''
}

async function fetchAuditLogs(append = false) {
  if (!canViewAudit.value) return
  if (append) loadingMore.value = true
  else loading.value = true
  try {
    const qs = buildQuery({
      ...auditFilters,
      before_id: append ? auditNextCursor.value : null,
      limit: 50
    })
    const res = await apiRequest(`/api/v1/audit-logs${qs}`)
    auditItems.value = append ? [...auditItems.value, ...res.items] : res.items
    auditHasMore.value = Boolean(res.has_more)
    auditNextCursor.value = res.next_cursor ?? null
    auditQueryMs.value = res.query_ms ?? null
  } catch (err) {
    ui.notify(err.message || 'Failed to load audit logs', 'error')
  } finally {
    loading.value = false
    loadingMore.value = false
  }
}

async function fetchEmailLogs(append = false) {
  if (!canViewEmailLogs.value) return
  if (append) loadingMore.value = true
  else loading.value = true
  try {
    const qs = buildQuery({
      ...emailFilters,
      before_id: append ? emailNextCursor.value : null,
      limit: 50
    })
    const res = await apiRequest(`/api/v1/email-logs${qs}`)
    emailItems.value = append ? [...emailItems.value, ...res.items] : res.items
    emailHasMore.value = Boolean(res.has_more)
    emailNextCursor.value = res.next_cursor ?? null
    emailQueryMs.value = res.query_ms ?? null
    if (!append && res.summary) emailSummary.value = res.summary
  } catch (err) {
    ui.notify(err.message || 'Failed to load email logs', 'error')
  } finally {
    loading.value = false
    loadingMore.value = false
  }
}

function reloadAudit() {
  expandedAuditId.value = null
  fetchAuditLogs(false)
}

function loadMoreAudit() {
  if (auditHasMore.value && auditNextCursor.value) fetchAuditLogs(true)
}

function reloadEmailLogs() {
  expandedEmailId.value = null
  fetchEmailLogs(false)
}

function loadMoreEmailLogs() {
  if (emailHasMore.value && emailNextCursor.value) fetchEmailLogs(true)
}

// Gene - Dec 22, 2026: Extract structured field-level change diffs from audit row details
function getAuditChanges(row) {
  return Array.isArray(row?.details?.changes) ? row.details.changes : []
}

function syncAuditQueryParams() {
  const nextQuery = {}
  if (activeTab.value === 'email') {
    nextQuery.tab = 'email'
  } else {
    if (auditFilters.entity_type) nextQuery.entity_type = auditFilters.entity_type
    if (auditFilters.entity_id) nextQuery.entity_id = auditFilters.entity_id
  }
  router.replace({ query: nextQuery }).catch(() => {})
}

function filterToRecord(entityType, entityId) {
  auditFilters.entity_type = String(entityType || '')
  auditFilters.entity_id = String(entityId || '')
  activeTab.value = 'audit'
  syncAuditQueryParams()
  reloadAudit()
}

function clearRecordFilter() {
  auditFilters.entity_id = ''
  syncAuditQueryParams()
  reloadAudit()
}

function clearAuditFilters() {
  auditFilters.q = ''
  auditFilters.entity_type = ''
  auditFilters.entity_id = ''
  auditFilters.status = ''
  auditFilters.date_from = ''
  auditFilters.date_to = ''
  syncAuditQueryParams()
  reloadAudit()
}

function clearEmailFilters() {
  emailFilters.q = ''
  emailFilters.status = ''
  emailFilters.template_key = ''
  emailFilters.date_from = ''
  emailFilters.date_to = ''
  reloadEmailLogs()
}

function toggleAuditDetail(id) {
  expandedAuditId.value = expandedAuditId.value === id ? null : id
}

function toggleEmailDetail(id) {
  expandedEmailId.value = expandedEmailId.value === id ? null : id
}

function switchTab(tab) {
  activeTab.value = tab
  const nextQuery = tab === 'email' ? { tab: 'email' } : {}
  router.replace({ query: nextQuery }).catch(() => {})
  if (tab === 'audit' && auditItems.value.length === 0) fetchAuditLogs(false)
  if (tab === 'email' && emailItems.value.length === 0) fetchEmailLogs(false)
}

function refreshActiveTab() {
  if (activeTab.value === 'audit') reloadAudit()
  else reloadEmailLogs()
}

async function exportCsv() {
  exporting.value = true
  try {
    const isAudit = activeTab.value === 'audit'
    const qs = buildQuery(isAudit ? auditFilters : emailFilters)
    const url = isAudit ? `/api/v1/audit-logs/export${qs}` : `/api/v1/email-logs/export${qs}`
    const resp = await fetch(url, { credentials: 'include' })
    if (!resp.ok) {
      throw new Error(`CSV export failed (${resp.status})`)
    }
    const blob = await resp.blob()
    const objUrl = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = objUrl
    a.download = isAudit ? 'myflo-audit-logs.csv' : 'myflo-email-logs.csv'
    document.body.appendChild(a)
    a.click()
    a.remove()
    URL.revokeObjectURL(objUrl)
    ui.notify('CSV exported')
  } catch (err) {
    ui.notify(err.message || 'CSV export failed', 'error')
  } finally {
    exporting.value = false
  }
}

async function pruneOldAuditLogs() {
  const ok = await ui.confirm({
    title: 'Prune Old Audit Logs?',
    message: 'Delete audit log entries older than 90 days? This action itself will be logged.',
    confirmLabel: 'Prune Logs',
    tone: 'danger'
  })
  if (!ok) return
  pruning.value = true
  try {
    const res = await apiRequest('/api/v1/audit-logs/prune', {
      method: 'POST',
      body: { older_than_days: 90 }
    })
    ui.notify(`Pruned ${res.deleted || 0} old audit log entry(ies)`)
    reloadAudit()
  } catch (err) {
    ui.notify(err.message || 'Failed to prune audit logs', 'error')
  } finally {
    pruning.value = false
  }
}

// Gene - Dec, 17, 2026: Prune email delivery logs older than 90 days
async function pruneOldEmailLogs() {
  const ok = await ui.confirm({
    title: 'Prune Old Email Logs?',
    message: 'Delete email delivery logs older than 90 days? This action itself will be recorded in the audit log.',
    confirmLabel: 'Prune Logs',
    tone: 'danger'
  })
  if (!ok) return
  pruning.value = true
  try {
    const res = await apiRequest('/api/v1/email-logs/prune', {
      method: 'POST',
      body: { older_than_days: 90 }
    })
    ui.notify(`Pruned ${res.deleted || 0} old email log entry(ies)`)
    reloadEmailLogs()
  } catch (err) {
    ui.notify(err.message || 'Failed to prune email logs', 'error')
  } finally {
    pruning.value = false
  }
}

watch(
  () => auditFilters.q,
  () => {
    clearTimeout(auditDebounce)
    auditDebounce = setTimeout(() => reloadAudit(), 250)
  }
)

watch(
  () => emailFilters.q,
  () => {
    clearTimeout(emailDebounce)
    emailDebounce = setTimeout(() => reloadEmailLogs(), 250)
  }
)

watch(
  () => [route.query.tab, route.query.entity_type, route.query.entity_id],
  ([tab, qType, qId]) => {
    if (tab === 'email' && canViewEmailLogs.value) {
      activeTab.value = 'email'
      if (emailItems.value.length === 0) fetchEmailLogs(false)
    } else if (tab !== 'email' && canViewAudit.value) {
      const nextType = typeof qType === 'string' ? qType : ''
      const nextId = typeof qId === 'string' ? qId : ''
      const changedRecord = nextType !== auditFilters.entity_type || nextId !== auditFilters.entity_id
      activeTab.value = 'audit'
      if (changedRecord) {
        auditFilters.entity_type = nextType
        auditFilters.entity_id = nextId
        reloadAudit()
      } else if (auditItems.value.length === 0) {
        fetchAuditLogs(false)
      }
    }
  }
)

onMounted(() => {
  if (typeof route.query.entity_type === 'string') auditFilters.entity_type = route.query.entity_type
  if (typeof route.query.entity_id === 'string') auditFilters.entity_id = route.query.entity_id
  if (route.query.tab === 'email' && canViewEmailLogs.value) {
    activeTab.value = 'email'
    fetchEmailLogs(false)
  } else if (canViewAudit.value) {
    activeTab.value = 'audit'
    fetchAuditLogs(false)
  } else if (canViewEmailLogs.value) {
    activeTab.value = 'email'
    fetchEmailLogs(false)
  }
})

onBeforeUnmount(() => {
  clearTimeout(auditDebounce)
  clearTimeout(emailDebounce)
})
</script>
