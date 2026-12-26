<!-- Gene - Dec 27, 2026: Modal editor & JSON import/export manager for Broker Monitor alert and warning rules -->
<template>
  <Teleport to="body">
    <div
      v-if="open"
      class="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 backdrop-blur-[1px]"
      @click.self="$emit('close')"
    >
      <div
        class="flex max-h-[90vh] w-full max-w-4xl flex-col overflow-hidden rounded-2xl border border-[#E2EDE7] bg-white shadow-2xl dark:border-[#1E332B] dark:bg-[#101C17]"
        role="dialog"
        aria-modal="true"
        aria-label="Broker Monitor Alert Rules Manager"
      >
        <!-- Gene - Dec 27, 2026: Modal header and Visual / JSON tab switcher -->
        <div class="flex flex-wrap items-center justify-between gap-3 border-b border-[#E2EDE7] px-5 py-4 dark:border-[#1E332B]">
          <div class="flex items-center gap-2.5 min-w-0">
            <span class="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-amber-50 text-amber-600 ring-1 ring-amber-500/20 dark:bg-amber-950/60 dark:text-amber-400">
              <BellRing class="h-4 w-4" />
            </span>
            <div class="min-w-0">
              <h2 class="text-base font-extrabold text-[#10221B] dark:text-[#EDF5F0]">
                Broker Alert &amp; Warning Rules
              </h2>
              <p class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
                Shared team rules evaluated live across all 6 broker tables ({{ draftRules.length }} rules, {{ enabledCount }} enabled)
              </p>
            </div>
          </div>

          <div class="flex items-center gap-2">
            <div
              class="inline-flex rounded-xl border border-[#E2EDE7] bg-[#F6FAF8] p-0.5 text-xs dark:border-[#1E332B] dark:bg-[#0F1B17]"
              role="group"
              aria-label="Rules manager view"
            >
              <button
                type="button"
                @click="activeTab = 'visual'"
                :class="
                  activeTab === 'visual'
                    ? 'bg-white font-semibold text-[#10221B] shadow-sm dark:bg-[#1A2D26] dark:text-[#EDF5F0]'
                    : 'text-[#4B6359] hover:text-[#10221B] dark:text-[#98B3A7]'
                "
                class="rounded-lg px-3 py-1 transition"
              >
                Rules Builder
              </button>
              <button
                type="button"
                @click="openJsonTab"
                :class="
                  activeTab === 'json'
                    ? 'bg-white font-semibold text-[#10221B] shadow-sm dark:bg-[#1A2D26] dark:text-[#EDF5F0]'
                    : 'text-[#4B6359] hover:text-[#10221B] dark:text-[#98B3A7]'
                "
                class="rounded-lg px-3 py-1 transition"
              >
                Import / Export JSON
              </button>
            </div>

            <button
              type="button"
              @click="$emit('close')"
              aria-label="Close alert rules manager"
              class="rounded-lg p-1.5 text-[#4B6359] transition hover:bg-[#ECF7F1] hover:text-[#10221B] dark:text-[#98B3A7] dark:hover:bg-[#172821]"
            >
              <X class="h-4 w-4" />
            </button>
          </div>
        </div>

        <!-- Gene - Dec 27, 2026: Modal body -->
        <div class="flex-1 overflow-y-auto p-5 space-y-4">
          <div
            v-if="errorMsg"
            class="flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs text-rose-700 dark:border-rose-900/60 dark:bg-rose-950/40 dark:text-rose-300"
          >
            <AlertTriangle class="mt-0.5 h-4 w-4 shrink-0" />
            <span>{{ errorMsg }}</span>
          </div>

          <!-- Gene - Dec 27, 2026: Tab 1 - Visual Rules Builder -->
          <template v-if="activeTab === 'visual'">
            <!-- Gene - Dec 27, 2026: Quick actions and starter templates -->
            <div class="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#E2EDE7] bg-[#F6FAF8] px-3.5 py-2.5 dark:border-[#1E332B] dark:bg-[#0D1713]">
              <div class="flex flex-wrap items-center gap-1.5">
                <span class="text-[10px] font-bold uppercase tracking-wider text-[#4B6359] dark:text-[#98B3A7]">
                  Quick Add:
                </span>
                <button
                  v-for="tpl in RULE_TEMPLATES"
                  :key="tpl.label"
                  type="button"
                  @click="startAddFromTemplate(tpl.rule)"
                  class="rounded-full border border-[#DCEAE2] bg-white px-2.5 py-1 text-[11px] font-semibold text-[#4B6359] transition hover:border-[#0A8F5C] hover:text-[#0A8F5C] dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#98B3A7] dark:hover:text-[#6AD18D]"
                >
                  + {{ tpl.label }}
                </button>
              </div>
              <button
                type="button"
                @click="startNewRule"
                class="myflo-btn-primary !px-3 !py-1.5 !text-xs"
              >
                <Plus class="h-3.5 w-3.5" />
                <span>Add Rule</span>
              </button>
            </div>

            <!-- Gene - Dec 27, 2026: Inline add / edit rule form -->
            <div
              v-if="editingRule"
              class="rounded-2xl border-2 border-[#0A8F5C]/50 bg-[#F9FCFA] p-4 space-y-3.5 dark:border-[#52B667]/50 dark:bg-[#0E1915]"
            >
              <div class="flex items-center justify-between gap-2">
                <h3 class="text-xs font-extrabold uppercase tracking-wider text-[#077349] dark:text-[#72CA9B]">
                  {{ editingIndex === -1 ? 'New Alert Rule' : 'Edit Alert Rule' }}
                </h3>
                <button
                  type="button"
                  @click="cancelEdit"
                  class="rounded-lg px-2 py-1 text-xs font-semibold text-[#4B6359] hover:text-[#10221B] dark:text-[#98B3A7]"
                >
                  Cancel
                </button>
              </div>

              <div class="grid gap-3 sm:grid-cols-12">
                <div class="sm:col-span-6">
                  <label class="block text-[11px] font-semibold text-[#4B6359] dark:text-[#98B3A7]">
                    Rule Name
                  </label>
                  <input
                    v-model="editingRule.name"
                    type="text"
                    placeholder="e.g. Critical (App In Use Burst)"
                    class="mt-1 w-full rounded-xl border border-[#DCEAE2] bg-white px-3 py-2 text-xs text-[#10221B] focus:border-[#0A8F5C] focus:outline-none focus:ring-2 focus:ring-[#0A8F5C]/20 dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#EDF5F0]"
                  />
                </div>
                <div class="sm:col-span-3">
                  <label class="block text-[11px] font-semibold text-[#4B6359] dark:text-[#98B3A7]">
                    Severity
                  </label>
                  <select
                    v-model="editingRule.severity"
                    class="mt-1 w-full rounded-xl border border-[#DCEAE2] bg-white px-3 py-2 text-xs font-semibold text-[#10221B] focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#EDF5F0]"
                  >
                    <option value="critical">Critical</option>
                    <option value="warning">Warning</option>
                    <option value="info">Info</option>
                  </select>
                </div>
                <div class="sm:col-span-3 flex items-end">
                  <label class="inline-flex w-full cursor-pointer items-center justify-between rounded-xl border border-[#DCEAE2] bg-white px-3 py-2 text-xs font-semibold text-[#10221B] dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#EDF5F0]">
                    <span>Enabled</span>
                    <input v-model="editingRule.enabled" type="checkbox" class="h-4 w-4 accent-[#0A8F5C]" />
                  </label>
                </div>
              </div>

              <!-- Gene - Dec 27, 2026: Rule conditions list -->
              <div class="space-y-2">
                <div class="flex items-center justify-between gap-2">
                  <span class="text-[11px] font-bold uppercase tracking-wider text-[#4B6359] dark:text-[#98B3A7]">
                    Conditions (ALL must match per app)
                  </span>
                  <button
                    type="button"
                    @click="addCondition"
                    class="inline-flex items-center gap-1 rounded-lg border border-[#DCEAE2] bg-white px-2 py-1 text-[11px] font-semibold text-[#0A8F5C] hover:border-[#0A8F5C] dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#6AD18D]"
                  >
                    <Plus class="h-3 w-3" />
                    Add Condition
                  </button>
                </div>

                <div
                  v-for="(cond, cIdx) in editingRule.conditions"
                  :key="`cond-${cIdx}`"
                  class="grid items-center gap-2 sm:grid-cols-12"
                >
                  <select
                    v-model="cond.field"
                    aria-label="Condition field"
                    class="sm:col-span-4 rounded-xl border border-[#DCEAE2] bg-white px-2.5 py-2 text-xs text-[#10221B] dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#EDF5F0]"
                  >
                    <option v-for="f in RULE_FIELD_OPTIONS" :key="f.value" :value="f.value">
                      {{ f.label }} ({{ f.value }})
                    </option>
                  </select>

                  <select
                    v-model="cond.op"
                    aria-label="Condition operator"
                    class="sm:col-span-3 rounded-xl border border-[#DCEAE2] bg-white px-2.5 py-2 text-xs text-[#10221B] dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#EDF5F0]"
                  >
                    <option v-for="op in RULE_OP_OPTIONS" :key="op.value" :value="op.value">
                      {{ op.label }}
                    </option>
                  </select>

                  <input
                    v-model="cond.value"
                    type="text"
                    :placeholder="fieldPlaceholder(cond.field)"
                    aria-label="Condition value"
                    class="sm:col-span-4 rounded-xl border border-[#DCEAE2] bg-white px-3 py-2 text-xs text-[#10221B] dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#EDF5F0]"
                  />

                  <div class="sm:col-span-1 flex justify-end">
                    <button
                      type="button"
                      @click="removeCondition(cIdx)"
                      :disabled="editingRule.conditions.length <= 1"
                      title="Remove condition"
                      class="rounded-lg p-1.5 text-[#4B6359] transition hover:bg-rose-50 hover:text-rose-600 disabled:opacity-35 dark:text-[#98B3A7] dark:hover:bg-rose-950/50"
                    >
                      <Trash2 class="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>
              </div>

              <!-- Gene - Dec 27, 2026: Optional custom alert message template -->
              <div class="space-y-1.5">
                <label class="inline-flex cursor-pointer items-center gap-2 text-xs font-semibold text-[#10221B] dark:text-[#EDF5F0]">
                  <input
                    v-model="editingRule.teamsAlertDescriptionEnabled"
                    type="checkbox"
                    class="h-3.5 w-3.5 accent-[#0A8F5C]"
                  />
                  <span>Custom alert message (supports <code>{appname}</code>, <code>{count}</code>, <code>{programs}</code>, <code>{maxElapsed}</code>)</span>
                </label>
                <input
                  v-if="editingRule.teamsAlertDescriptionEnabled"
                  v-model="editingRule.teamsAlertDescription"
                  type="text"
                  placeholder="e.g. Can anyone check {appname}?"
                  class="w-full rounded-xl border border-[#DCEAE2] bg-white px-3 py-2 text-xs text-[#10221B] dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#EDF5F0]"
                />
              </div>

              <div class="flex justify-end gap-2 pt-1">
                <button type="button" @click="cancelEdit" class="myflo-btn-secondary !px-3 !py-1.5 !text-xs">
                  Cancel
                </button>
                <button type="button" @click="applyEditingRule" class="myflo-btn-primary !px-3.5 !py-1.5 !text-xs">
                  <Check class="h-3.5 w-3.5" />
                  <span>{{ editingIndex === -1 ? 'Add to List' : 'Update Rule' }}</span>
                </button>
              </div>
            </div>

            <!-- Gene - Dec 27, 2026: Configured alert rules list -->
            <div v-if="draftRules.length === 0" class="rounded-2xl border border-dashed border-[#DCEAE2] p-8 text-center text-xs text-[#4B6359] dark:border-[#1E332B] dark:text-[#98B3A7]">
              No rules configured. Click <strong>Add Rule</strong> or restore defaults.
            </div>

            <div v-else class="space-y-2">
              <div
                v-for="(rule, idx) in draftRules"
                :key="rule.id || idx"
                class="rounded-xl border p-3.5 transition"
                :class="
                  rule.enabled
                    ? 'border-[#E2EDE7] bg-white dark:border-[#1E332B] dark:bg-[#121F1A]'
                    : 'border-[#E2EDE7]/70 bg-[#F6FAF8] opacity-65 dark:border-[#1E332B]/70 dark:bg-[#0D1713]'
                "
              >
                <div class="flex flex-wrap items-start justify-between gap-3">
                  <div class="min-w-0 flex-1 space-y-1.5">
                    <div class="flex flex-wrap items-center gap-2">
                      <label class="inline-flex cursor-pointer items-center">
                        <input
                          type="checkbox"
                          :checked="rule.enabled"
                          @change="toggleRuleEnabled(idx)"
                          :aria-label="`Toggle ${rule.name}`"
                          class="h-4 w-4 accent-[#0A8F5C]"
                        />
                      </label>
                      <span
                        class="rounded-full px-2 py-0.5 text-[10px] font-extrabold uppercase tracking-wider"
                        :class="severityPillClass(rule.severity)"
                      >
                        {{ rule.severity }}
                      </span>
                      <span class="font-bold text-xs text-[#10221B] dark:text-[#EDF5F0]">
                        {{ rule.name }}
                      </span>
                      <span
                        v-if="(matchCountByRuleId?.[rule.id] || 0) > 0"
                        class="rounded-full px-2 py-0.5 text-[10px] font-bold tabular-nums"
                        :class="
                          rule.severity === 'critical'
                            ? 'bg-rose-600 text-white'
                            : 'bg-amber-500 text-white'
                        "
                      >
                        {{ matchCountByRuleId[rule.id] }} active
                      </span>
                    </div>

                    <div class="flex flex-wrap items-center gap-1.5">
                      <span
                        v-for="(c, cIdx) in rule.conditions"
                        :key="`chip-${idx}-${cIdx}`"
                        class="rounded-md bg-[#F2F7F4] px-2 py-0.5 font-mono text-[10px] text-[#355246] dark:bg-[#172821] dark:text-[#B4CFC1]"
                      >
                        {{ c.field }} {{ opLabel(c.op) }} {{ c.value }}
                      </span>
                    </div>

                    <div
                      v-if="rule.teamsAlertDescriptionEnabled && rule.teamsAlertDescription"
                      class="text-[11px] italic text-[#4B6359] dark:text-[#98B3A7]"
                    >
                      Message: &ldquo;{{ rule.teamsAlertDescription }}&rdquo;
                    </div>
                  </div>

                  <div class="flex items-center gap-1 shrink-0">
                    <button
                      type="button"
                      @click="startEditRule(idx)"
                      title="Edit rule"
                      class="rounded-lg border border-[#DCEAE2] px-2 py-1 text-[11px] font-semibold text-[#4B6359] transition hover:border-[#0A8F5C] hover:text-[#0A8F5C] dark:border-[#1E332B] dark:text-[#98B3A7] dark:hover:text-[#6AD18D]"
                    >
                      Edit
                    </button>
                    <button
                      type="button"
                      @click="duplicateRule(idx)"
                      title="Duplicate rule"
                      class="rounded-lg border border-[#DCEAE2] p-1.5 text-[#4B6359] transition hover:border-[#0A8F5C] hover:text-[#0A8F5C] dark:border-[#1E332B] dark:text-[#98B3A7]"
                    >
                      <Copy class="h-3.5 w-3.5" />
                    </button>
                    <button
                      type="button"
                      @click="deleteRule(idx)"
                      title="Delete rule"
                      class="rounded-lg border border-[#DCEAE2] p-1.5 text-[#4B6359] transition hover:border-rose-400 hover:bg-rose-50 hover:text-rose-600 dark:border-[#1E332B] dark:text-[#98B3A7] dark:hover:bg-rose-950/50"
                    >
                      <Trash2 class="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>
              </div>
            </div>
          </template>

          <!-- Gene - Dec 27, 2026: Tab 2 - JSON Import / Export -->
          <template v-else>
            <div class="space-y-3">
              <div class="flex flex-wrap items-center justify-between gap-2">
                <p class="text-xs text-[#4B6359] dark:text-[#98B3A7]">
                  Paste a versioned rules JSON (<code>{"version": 1, "rules": [...]}</code>) to import, or copy the current ruleset.
                </p>
                <div class="flex items-center gap-2">
                  <button
                    type="button"
                    @click="copyJson"
                    class="myflo-btn-secondary !px-3 !py-1.5 !text-xs"
                  >
                    <Check v-if="jsonCopied" class="h-3.5 w-3.5 text-[#0A8F5C]" />
                    <Copy v-else class="h-3.5 w-3.5" />
                    <span>{{ jsonCopied ? 'Copied' : 'Copy JSON' }}</span>
                  </button>
                  <button
                    type="button"
                    @click="applyJsonText"
                    class="myflo-btn-primary !px-3 !py-1.5 !text-xs"
                  >
                    Apply JSON to Draft
                  </button>
                </div>
              </div>

              <textarea
                v-model="jsonText"
                rows="16"
                spellcheck="false"
                aria-label="Broker alert rules JSON"
                class="w-full rounded-xl border border-[#DCEAE2] bg-[#0E1A15] p-3.5 font-mono text-[11px] leading-relaxed text-[#D7EFE1] focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B]"
              ></textarea>
            </div>
          </template>
        </div>

        <!-- Gene - Dec 27, 2026: Modal footer actions -->
        <div class="flex flex-wrap items-center justify-between gap-3 border-t border-[#E2EDE7] bg-[#F9FCFA] px-5 py-3.5 dark:border-[#1E332B] dark:bg-[#0D1713]">
          <button
            type="button"
            @click="$emit('reset')"
            :disabled="saving"
            class="inline-flex items-center gap-1.5 rounded-xl border border-[#DCEAE2] bg-white px-3 py-1.5 text-xs font-semibold text-[#4B6359] transition hover:border-amber-400 hover:text-amber-700 disabled:opacity-50 dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#98B3A7]"
          >
            <RotateCcw class="h-3.5 w-3.5" />
            <span>Reset to Defaults</span>
          </button>

          <div class="flex items-center gap-2">
            <button type="button" @click="$emit('close')" class="myflo-btn-secondary !px-3.5 !py-1.5 !text-xs">
              Cancel
            </button>
            <button
              type="button"
              @click="handleSave"
              :disabled="saving"
              class="myflo-btn-primary !px-4 !py-1.5 !text-xs"
            >
              <Save class="h-3.5 w-3.5" />
              <span>{{ saving ? 'Saving...' : 'Save Rules' }}</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
// Gene - Dec 27, 2026: Visual and JSON editor modal for Broker Monitor alert & warning rules
import { computed, ref, watch } from 'vue'
import {
  AlertTriangle,
  BellRing,
  Check,
  Copy,
  Plus,
  RotateCcw,
  Save,
  Trash2,
  X
} from 'lucide-vue-next'
import {
  cloneRulesPayload,
  createEmptyRule,
  RULE_FIELD_OPTIONS,
  RULE_OP_OPTIONS,
  RULE_TEMPLATES
} from '@/utils/brokerAlertRules'

const props = defineProps({
  open: { type: Boolean, default: false },
  rulesPayload: { type: Object, required: true },
  matchCountByRuleId: { type: Object, default: () => ({}) },
  saving: { type: Boolean, default: false }
})

const emit = defineEmits(['close', 'save', 'reset'])

const activeTab = ref('visual')
const draftVersion = ref(1)
const draftRules = ref([])
const editingIndex = ref(-1)
const editingRule = ref(null)
const jsonText = ref('')
const jsonCopied = ref(false)
const errorMsg = ref('')

const enabledCount = computed(() => draftRules.value.filter((r) => r.enabled !== false).length)

watch(
  () => [props.open, props.rulesPayload],
  ([isOpen]) => {
    if (!isOpen) return
    const cloned = cloneRulesPayload(props.rulesPayload)
    draftVersion.value = cloned.version || 1
    draftRules.value = cloned.rules
    editingRule.value = null
    editingIndex.value = -1
    errorMsg.value = ''
    activeTab.value = 'visual'
    jsonText.value = JSON.stringify({ version: draftVersion.value, rules: draftRules.value }, null, 2)
  },
  { immediate: true }
)

function fieldPlaceholder(field) {
  const hit = RULE_FIELD_OPTIONS.find((f) => f.value === field)
  return hit ? hit.placeholder : 'Value'
}

function opLabel(op) {
  const hit = RULE_OP_OPTIONS.find((o) => o.value === op)
  return hit ? hit.label : op
}

function severityPillClass(severity) {
  if (severity === 'critical') {
    return 'bg-rose-100 text-rose-700 dark:bg-rose-950/70 dark:text-rose-300'
  }
  if (severity === 'info') {
    return 'bg-sky-100 text-sky-700 dark:bg-sky-950/70 dark:text-sky-300'
  }
  return 'bg-amber-100 text-amber-800 dark:bg-amber-950/70 dark:text-amber-300'
}

function startNewRule() {
  errorMsg.value = ''
  editingIndex.value = -1
  editingRule.value = createEmptyRule()
}

function startAddFromTemplate(tplRule) {
  errorMsg.value = ''
  editingIndex.value = -1
  editingRule.value = createEmptyRule(JSON.parse(JSON.stringify(tplRule)))
}

function startEditRule(idx) {
  errorMsg.value = ''
  editingIndex.value = idx
  editingRule.value = JSON.parse(JSON.stringify(draftRules.value[idx]))
}

function cancelEdit() {
  editingRule.value = null
  editingIndex.value = -1
  errorMsg.value = ''
}

function addCondition() {
  if (!editingRule.value) return
  editingRule.value.conditions.push({ field: 'elapse', op: 'greater', value: '10' })
}

function removeCondition(idx) {
  if (!editingRule.value || editingRule.value.conditions.length <= 1) return
  editingRule.value.conditions.splice(idx, 1)
}

function applyEditingRule() {
  errorMsg.value = ''
  const r = editingRule.value
  if (!r) return
  const cleanName = String(r.name || '').trim()
  if (!cleanName) {
    errorMsg.value = 'Please enter a rule name.'
    return
  }
  const cleanConds = (r.conditions || []).map((c) => ({
    field: String(c.field || '').trim(),
    op: String(c.op || '').trim(),
    value: String(c.value ?? '').trim()
  }))
  if (cleanConds.length === 0 || cleanConds.some((c) => !c.field || !c.op || c.value === '')) {
    errorMsg.value = 'Every condition needs a field, operator, and non-empty value.'
    return
  }
  const numericFields = new Set(['elapse', 'distinctPrograms', 'appCount'])
  for (const c of cleanConds) {
    if (numericFields.has(c.field) && !Number.isFinite(Number(c.value))) {
      errorMsg.value = `Condition '${c.field}' requires a numeric value.`
      return
    }
  }
  const cleanRule = {
    ...r,
    name: cleanName,
    conditions: cleanConds,
    teamsAlertDescription: r.teamsAlertDescriptionEnabled && String(r.teamsAlertDescription || '').trim()
      ? String(r.teamsAlertDescription).trim()
      : null
  }
  if (editingIndex.value === -1) {
    draftRules.value.push(cleanRule)
  } else {
    draftRules.value.splice(editingIndex.value, 1, cleanRule)
  }
  editingRule.value = null
  editingIndex.value = -1
}

function toggleRuleEnabled(idx) {
  const target = draftRules.value[idx]
  if (target) target.enabled = !target.enabled
}

function duplicateRule(idx) {
  const src = draftRules.value[idx]
  if (!src) return
  const copy = JSON.parse(JSON.stringify(src))
  copy.id = `rule-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 7)}`
  copy.name = `${copy.name} (Copy)`
  draftRules.value.splice(idx + 1, 0, copy)
}

function deleteRule(idx) {
  draftRules.value.splice(idx, 1)
  if (editingIndex.value === idx) {
    cancelEdit()
  }
}

function openJsonTab() {
  errorMsg.value = ''
  jsonText.value = JSON.stringify({ version: draftVersion.value, rules: draftRules.value }, null, 2)
  activeTab.value = 'json'
}

function applyJsonText() {
  errorMsg.value = ''
  try {
    const parsed = JSON.parse(jsonText.value)
    if (!parsed || typeof parsed !== 'object' || !Array.isArray(parsed.rules)) {
      errorMsg.value = 'JSON must be an object containing a "rules" array.'
      return
    }
    draftVersion.value = Number(parsed.version || 1) || 1
    draftRules.value = parsed.rules
    editingRule.value = null
    editingIndex.value = -1
    activeTab.value = 'visual'
  } catch (err) {
    errorMsg.value = `Invalid JSON: ${err?.message || 'parse error'}`
  }
}

async function copyJson() {
  try {
    await navigator.clipboard.writeText(
      JSON.stringify({ version: draftVersion.value, rules: draftRules.value }, null, 2)
    )
    jsonCopied.value = true
    setTimeout(() => {
      jsonCopied.value = false
    }, 1800)
  } catch {
    errorMsg.value = 'Unable to copy JSON to clipboard.'
  }
}

function handleSave() {
  errorMsg.value = ''
  if (activeTab.value === 'json') {
    applyJsonText()
    if (errorMsg.value) return
  } else if (editingRule.value) {
    applyEditingRule()
    if (errorMsg.value) return
  }
  emit('save', {
    version: draftVersion.value,
    rules: draftRules.value
  })
}
</script>
