// Gene - Dec 27, 2026: Broker Monitor alert & warning rule definitions and live evaluation engine
export const RULE_FIELD_OPTIONS = [
  { value: 'table', label: 'Table / Bucket', kind: 'text', placeholder: 'failed, inUse, inProgress, long, autoBatch, latest' },
  { value: 'status', label: 'Status', kind: 'text', placeholder: 'fail, IN_PROGRESS, DONE' },
  { value: 'elapse', label: 'Elapsed (sec)', kind: 'number', placeholder: '0, 1, 100, 1500' },
  { value: 'distinctPrograms', label: 'Distinct Programs (per app)', kind: 'number', placeholder: '1, 2' },
  { value: 'appCount', label: 'App Request Count', kind: 'number', placeholder: '2, 5, 8, 10' },
  { value: 'appName', label: 'App Name', kind: 'text', placeholder: 'HKI, WaterBrothers' },
  { value: 'progName', label: 'Program Name', kind: 'text', placeholder: 'AutoBatchRequester' },
  { value: 'server', label: 'Server Name', kind: 'text', placeholder: 'myfloweb19, myflobatch3' },
  { value: 'response', label: 'Response Text', kind: 'text', placeholder: 'INF-APP-IN-USE, INF-APP-NOT-FOUND' }
]

export const RULE_OP_OPTIONS = [
  { value: 'contains', label: 'contains' },
  { value: 'notContains', label: 'does not contain' },
  { value: 'equals', label: '=' },
  { value: 'notEquals', label: '!=' },
  { value: 'greater', label: '>' },
  { value: 'greaterOrEqual', label: '>=' },
  { value: 'less', label: '<' },
  { value: 'lessOrEqual', label: '<=' },
  { value: 'startsWith', label: 'starts with' },
  { value: 'endsWith', label: 'ends with' }
]

export const RULE_TEMPLATES = [
  {
    label: 'App In Use Contention',
    rule: {
      name: 'Alert (App In Use Contention)',
      enabled: true,
      kind: 'alert',
      severity: 'critical',
      conditions: [
        { field: 'table', op: 'contains', value: 'inUse' },
        { field: 'appCount', op: 'greaterOrEqual', value: '1' }
      ],
      teamsAlertDescriptionEnabled: true,
      teamsAlertDescription: 'INF-APP-IN-USE detected for {appname}.'
    }
  },
  {
    label: 'Auto Batch Failure',
    rule: {
      name: 'Warning (Auto Batch Failure)',
      enabled: true,
      kind: 'alert',
      severity: 'warning',
      conditions: [
        { field: 'table', op: 'contains', value: 'autoBatch' },
        { field: 'status', op: 'contains', value: 'fail' }
      ],
      teamsAlertDescriptionEnabled: true,
      teamsAlertDescription: 'Auto Batch failure on {appname}.'
    }
  },
  {
    label: 'Long Request 60s+',
    rule: {
      name: 'Warning (Long Request 60s+)',
      enabled: true,
      kind: 'alert',
      severity: 'warning',
      conditions: [
        { field: 'table', op: 'contains', value: 'long' },
        { field: 'status', op: 'contains', value: 'IN_PROGRESS' },
        { field: 'elapse', op: 'greater', value: '60' }
      ],
      teamsAlertDescriptionEnabled: true,
      teamsAlertDescription: 'Long running request on {appname} ({maxElapsed}).'
    }
  }
]

// Gene - Dec 27, 2026: Built-in default ruleset matching production Broker Monitor rules JSON (version 1)
export const DEFAULT_BROKER_ALERT_RULES = {
  version: 1,
  rules: [
    {
      id: 'default-failed',
      name: 'Watch out (0 or 1 Elapse)',
      enabled: true,
      kind: 'alert',
      conditions: [
        { field: 'table', op: 'contains', value: 'failed' },
        { field: 'elapse', op: 'lessOrEqual', value: '1' },
        { field: 'distinctPrograms', op: 'greaterOrEqual', value: '1' }
      ],
      severity: 'warning',
      desktop: true,
      sound: true,
      teams: true,
      cooldownMinutes: null,
      checkClientUrlDown: false,
      clientUrlCheckCount: 6,
      clientUrlCheckIntervalSeconds: 20,
      teamsAlertDescriptionEnabled: true,
      teamsAlertDescription: 'watch out for this {appname}.'
    },
    {
      id: 'hoam00e75a8ozgxz',
      name: 'Review Critical (Multiple Programs fail \u2192 0 Elapse)',
      enabled: true,
      kind: 'alert',
      conditions: [
        { field: 'status', op: 'contains', value: 'fail' },
        { field: 'elapse', op: 'lessOrEqual', value: '0' },
        { field: 'distinctPrograms', op: 'greaterOrEqual', value: '2' },
        { field: 'table', op: 'contains', value: 'failed' }
      ],
      severity: 'critical',
      desktop: true,
      sound: true,
      teams: true,
      cooldownMinutes: null,
      checkClientUrlDown: false,
      clientUrlCheckCount: 6,
      clientUrlCheckIntervalSeconds: 20,
      teamsAlertDescriptionEnabled: true,
      teamsAlertDescription: 'Can anyone check {appname}?'
    },
    {
      id: 'hoarmi0oa3gtlexg',
      name: 'Review (Multiple Programs \u2192 Check with the Team)',
      enabled: true,
      kind: 'alert',
      conditions: [
        { field: 'status', op: 'contains', value: 'fail' },
        { field: 'elapse', op: 'greaterOrEqual', value: '1' },
        { field: 'appCount', op: 'greaterOrEqual', value: '10' },
        { field: 'distinctPrograms', op: 'greaterOrEqual', value: '2' },
        { field: 'table', op: 'contains', value: 'failed' }
      ],
      severity: 'warning',
      desktop: true,
      sound: true,
      teams: true,
      cooldownMinutes: null,
      checkClientUrlDown: false,
      clientUrlCheckCount: 6,
      clientUrlCheckIntervalSeconds: 20,
      teamsAlertDescriptionEnabled: true,
      teamsAlertDescription: 'Review {appname}?'
    },
    {
      id: 'hohcsn1j1tf41k32',
      name: 'Review (Long Requests 1500+)',
      enabled: true,
      kind: 'alert',
      conditions: [
        { field: 'elapse', op: 'greater', value: '1500' },
        { field: 'status', op: 'contains', value: 'IN_PROGRESS' },
        { field: 'table', op: 'contains', value: 'long' }
      ],
      severity: 'warning',
      desktop: true,
      sound: true,
      teams: true,
      cooldownMinutes: null,
      checkClientUrlDown: false,
      clientUrlCheckCount: 5,
      clientUrlCheckIntervalSeconds: 60,
      teamsAlertDescriptionEnabled: false,
      teamsAlertDescription: null
    },
    {
      id: 'hoifcnlzak91s0gk',
      name: 'Review (Long Requests 2000+)',
      enabled: true,
      kind: 'alert',
      conditions: [
        { field: 'elapse', op: 'greater', value: '2000' },
        { field: 'status', op: 'contains', value: 'IN_PROGRESS' },
        { field: 'table', op: 'contains', value: 'long' }
      ],
      severity: 'warning',
      desktop: true,
      sound: true,
      teams: true,
      cooldownMinutes: null,
      checkClientUrlDown: false,
      clientUrlCheckCount: 5,
      clientUrlCheckIntervalSeconds: 60,
      teamsAlertDescriptionEnabled: false,
      teamsAlertDescription: null
    },
    {
      id: 'hoifdh9pu8fhrsyq',
      name: 'Review (Long Requests 3000+)',
      enabled: true,
      kind: 'alert',
      conditions: [
        { field: 'elapse', op: 'greater', value: '3000' },
        { field: 'status', op: 'contains', value: 'IN_PROGRESS' },
        { field: 'table', op: 'contains', value: 'long' }
      ],
      severity: 'warning',
      desktop: true,
      sound: true,
      teams: true,
      cooldownMinutes: null,
      checkClientUrlDown: false,
      clientUrlCheckCount: 5,
      clientUrlCheckIntervalSeconds: 60,
      teamsAlertDescriptionEnabled: false,
      teamsAlertDescription: null
    },
    {
      id: 'honmf958by6dzlxd',
      name: 'Review (Multiple Long Requests 100+)',
      enabled: true,
      kind: 'alert',
      conditions: [
        { field: 'elapse', op: 'greater', value: '100' },
        { field: 'status', op: 'contains', value: 'IN_PROGRESS' },
        { field: 'table', op: 'contains', value: 'long' },
        { field: 'appCount', op: 'greaterOrEqual', value: '8' }
      ],
      severity: 'warning',
      desktop: true,
      sound: true,
      teams: true,
      cooldownMinutes: null,
      checkClientUrlDown: false,
      clientUrlCheckCount: 5,
      clientUrlCheckIntervalSeconds: 60,
      teamsAlertDescriptionEnabled: false,
      teamsAlertDescription: null
    },
    {
      id: 'hop24e3xzg2j7c41',
      name: 'Review (Multiple Long Requests 500+)',
      enabled: true,
      kind: 'alert',
      conditions: [
        { field: 'elapse', op: 'greater', value: '500' },
        { field: 'status', op: 'contains', value: 'IN_PROGRESS' },
        { field: 'table', op: 'contains', value: 'long' },
        { field: 'appCount', op: 'greaterOrEqual', value: '5' }
      ],
      severity: 'warning',
      desktop: true,
      sound: true,
      teams: true,
      cooldownMinutes: null,
      checkClientUrlDown: false,
      clientUrlCheckCount: 5,
      clientUrlCheckIntervalSeconds: 60,
      teamsAlertDescriptionEnabled: false,
      teamsAlertDescription: null
    },
    {
      id: 'houflyro5tcmig7j',
      name: 'Review (Multiple Long Requests 800+)',
      enabled: true,
      kind: 'alert',
      conditions: [
        { field: 'elapse', op: 'greater', value: '800' },
        { field: 'status', op: 'contains', value: 'IN_PROGRESS' },
        { field: 'table', op: 'contains', value: 'long' },
        { field: 'appCount', op: 'greaterOrEqual', value: '2' }
      ],
      severity: 'warning',
      desktop: true,
      sound: true,
      teams: true,
      cooldownMinutes: null,
      checkClientUrlDown: false,
      clientUrlCheckCount: 5,
      clientUrlCheckIntervalSeconds: 60,
      teamsAlertDescriptionEnabled: false,
      teamsAlertDescription: null
    }
  ]
}

const TABLE_SEARCH_LABELS = {
  failed: 'failed failed (1h) errors',
  inUse: 'inuse in_use app in use contention',
  inProgress: 'inprogress in_progress in progress active',
  long: 'long long (>10s) slow',
  autoBatch: 'autobatch auto_batch auto batch',
  latest: 'latest latest requests completed'
}

const AGGREGATE_FIELDS = new Set(['appcount', 'distinctprograms'])
const SEVERITY_RANK = { critical: 3, warning: 2, info: 1 }

// Gene - Dec 27, 2026: Build stable row key so triggered rules map directly to rows inside the 6 tables
export function brokerRowSignature(row) {
  return [
    row?.bucket || '',
    row?.submitted_at || '',
    row?.app_name || '',
    row?.prog_name || '',
    row?.server_name || '',
    row?.elapsed_sec ?? ''
  ].join('|')
}

export function cloneRulesPayload(payload) {
  const source = payload && Array.isArray(payload.rules) ? payload : DEFAULT_BROKER_ALERT_RULES
  return JSON.parse(JSON.stringify({ version: source.version || 1, rules: source.rules || [] }))
}

export function createEmptyRule(overrides = {}) {
  const rand = Math.random().toString(36).slice(2, 10)
  return {
    id: `rule-${Date.now().toString(36)}-${rand}`,
    name: '',
    enabled: true,
    kind: 'alert',
    conditions: [{ field: 'table', op: 'contains', value: 'failed' }],
    severity: 'warning',
    desktop: true,
    sound: true,
    teams: true,
    cooldownMinutes: null,
    checkClientUrlDown: false,
    clientUrlCheckCount: 5,
    clientUrlCheckIntervalSeconds: 60,
    teamsAlertDescriptionEnabled: false,
    teamsAlertDescription: null,
    ...overrides
  }
}

function normalizeFieldKey(field) {
  return String(field || '').trim().toLowerCase()
}

function compareConditionValue(actual, op, rawTarget, isNumeric) {
  const opNorm = String(op || '').trim().toLowerCase()
  if (isNumeric) {
    const a = Number(actual)
    const b = Number(rawTarget)
    if (!Number.isFinite(a) || !Number.isFinite(b)) return false
    if (opNorm === 'greater' || opNorm === '>' || opNorm === 'gt') return a > b
    if (opNorm === 'greaterorequal' || opNorm === '>=' || opNorm === 'gte') return a >= b
    if (opNorm === 'less' || opNorm === '<' || opNorm === 'lt') return a < b
    if (opNorm === 'lessorequal' || opNorm === '<=' || opNorm === 'lte') return a <= b
    if (opNorm === 'equals' || opNorm === '==' || opNorm === 'eq') return a === b
    if (opNorm === 'notequals' || opNorm === '!=' || opNorm === 'neq') return a !== b
    if (opNorm === 'contains') return String(a).includes(String(rawTarget).trim())
    if (opNorm === 'notcontains') return !String(a).includes(String(rawTarget).trim())
    return false
  }

  const hay = String(actual ?? '').toLowerCase()
  const needle = String(rawTarget ?? '').trim().toLowerCase()
  if (opNorm === 'contains') return hay.includes(needle)
  if (opNorm === 'notcontains' || opNorm === 'not_contains') return !hay.includes(needle)
  if (opNorm === 'equals' || opNorm === '==' || opNorm === 'eq') return hay === needle
  if (opNorm === 'notequals' || opNorm === '!=' || opNorm === 'neq') return hay !== needle
  if (opNorm === 'startswith' || opNorm === 'starts_with') return hay.startsWith(needle)
  if (opNorm === 'endswith' || opNorm === 'ends_with') return hay.endsWith(needle)
  return false
}

function matchesRowCondition(row, cond) {
  const f = normalizeFieldKey(cond?.field)
  const op = cond?.op
  const val = cond?.value
  if (f === 'table' || f === 'bucket') {
    const bucketKey = String(row?.bucket || '')
    const searchStr = TABLE_SEARCH_LABELS[bucketKey] || bucketKey
    const opNorm = String(op || '').trim().toLowerCase()
    if (opNorm === 'equals' || opNorm === '==' || opNorm === 'eq' || opNorm === 'notequals' || opNorm === '!=' || opNorm === 'neq') {
      return compareConditionValue(bucketKey, op, val, false)
    }
    return compareConditionValue(searchStr, op, val, false)
  }
  if (f === 'status') {
    return compareConditionValue(row?.status || '', op, val, false)
  }
  if (f === 'elapse' || f === 'elapsed' || f === 'elapsed_sec') {
    return compareConditionValue(Number(row?.elapsed_sec || 0), op, val, true)
  }
  if (f === 'appname' || f === 'app_name' || f === 'app') {
    return compareConditionValue(row?.app_name || '', op, val, false)
  }
  if (f === 'progname' || f === 'prog_name' || f === 'program') {
    return compareConditionValue(row?.prog_name || '', op, val, false)
  }
  if (f === 'server' || f === 'servername' || f === 'server_name') {
    const serverText = `${row?.server_name || ''} ${row?.server_fqdn || ''}`.trim()
    return compareConditionValue(serverText, op, val, false)
  }
  if (f === 'response' || f === 'responsetext' || f === 'response_text') {
    return compareConditionValue(row?.response_text || '', op, val, false)
  }
  return false
}

function matchesAggregateCondition(groupStats, cond) {
  const f = normalizeFieldKey(cond?.field)
  if (f === 'appcount' || f === 'app_count') {
    return compareConditionValue(groupStats.appCount, cond?.op, cond?.value, true)
  }
  if (f === 'distinctprograms' || f === 'distinct_programs') {
    return compareConditionValue(groupStats.distinctPrograms, cond?.op, cond?.value, true)
  }
  return false
}

function formatAlertMessage(rule, stats) {
  const maxElapsedLabel =
    stats.maxElapsed >= 60
      ? `${Math.floor(stats.maxElapsed / 60)}m ${Math.round(stats.maxElapsed % 60)}s`
      : `${stats.maxElapsed}s`

  if (rule.teamsAlertDescriptionEnabled && rule.teamsAlertDescription) {
    return String(rule.teamsAlertDescription)
      .replace(/\{appname\}/gi, stats.appName)
      .replace(/\{count\}/gi, String(stats.appCount))
      .replace(/\{appcount\}/gi, String(stats.appCount))
      .replace(/\{programs\}/gi, String(stats.distinctPrograms))
      .replace(/\{distinctprograms\}/gi, String(stats.distinctPrograms))
      .replace(/\{maxelapsed\}/gi, maxElapsedLabel)
      .replace(/\{server\}/gi, stats.servers.join(', '))
  }

  return `${stats.appName}: ${stats.appCount} matching request${stats.appCount === 1 ? '' : 's'} across ${stats.distinctPrograms} program${stats.distinctPrograms === 1 ? '' : 's'} (max ${maxElapsedLabel}).`
}

// Gene - Dec 27, 2026: Format rule conditions into a concise human-readable summary string
export function formatRuleConditionsSummary(rule) {
  const opSymbols = {
    contains: 'contains',
    notContains: '!contains',
    equals: '=',
    notEquals: '!=',
    greater: '>',
    greaterOrEqual: '>=',
    less: '<',
    lessOrEqual: '<=',
    startsWith: 'startsWith',
    endsWith: 'endsWith'
  }
  return (rule?.conditions || [])
    .map((c) => `${c.field} ${opSymbols[c.op] || c.op} ${c.value}`)
    .join(' AND ')
}

// Gene - Dec 27, 2026: Evaluate all enabled rules against live broker buckets and index matches by table and row
export function evaluateBrokerRules(rulesPayload, buckets) {
  const rules = Array.isArray(rulesPayload?.rules) ? rulesPayload.rules : []
  const allRows = []
  for (const key of ['failed', 'inUse', 'inProgress', 'long', 'autoBatch', 'latest']) {
    for (const row of buckets?.[key] || []) {
      allRows.push({ ...row, bucket: row.bucket || key })
    }
  }

  const alerts = []
  const alertsByTable = {
    failed: [],
    inUse: [],
    inProgress: [],
    long: [],
    autoBatch: [],
    latest: []
  }
  const alertsByRowKey = {}
  const matchCountByRuleId = {}

  for (const rule of rules) {
    matchCountByRuleId[rule.id] = 0
    if (!rule || rule.enabled === false) continue
    const conditions = Array.isArray(rule.conditions) ? rule.conditions : []
    if (conditions.length === 0) continue

    const rowConds = []
    const aggConds = []
    for (const c of conditions) {
      if (AGGREGATE_FIELDS.has(normalizeFieldKey(c?.field))) {
        aggConds.push(c)
      } else {
        rowConds.push(c)
      }
    }

    const matchedRows = allRows.filter((row) => rowConds.every((c) => matchesRowCondition(row, c)))
    if (matchedRows.length === 0) continue

    const byApp = new Map()
    for (const row of matchedRows) {
      const displayApp = String(row.app_name || 'Unknown').trim() || 'Unknown'
      const appKey = displayApp.toLowerCase()
      let entry = byApp.get(appKey)
      if (!entry) {
        entry = {
          appName: displayApp,
          rows: [],
          programSet: new Set(),
          programNames: [],
          serverSet: new Set(),
          tableSet: new Set(),
          maxElapsed: 0
        }
        byApp.set(appKey, entry)
      }
      entry.rows.push(row)
      const prog = String(row.prog_name || '').trim()
      if (prog) {
        const progKey = prog.toLowerCase()
        if (!entry.programSet.has(progKey)) {
          entry.programSet.add(progKey)
          entry.programNames.push(prog)
        }
      }
      if (row.server_name) entry.serverSet.add(row.server_name)
      if (row.bucket) entry.tableSet.add(row.bucket)
      const el = Number(row.elapsed_sec || 0)
      if (el > entry.maxElapsed) entry.maxElapsed = el
    }

    for (const entry of byApp.values()) {
      const stats = {
        appName: entry.appName,
        appCount: entry.rows.length,
        distinctPrograms: entry.programSet.size,
        programNames: entry.programNames,
        servers: [...entry.serverSet],
        tables: [...entry.tableSet],
        maxElapsed: entry.maxElapsed
      }
      if (!aggConds.every((c) => matchesAggregateCondition(stats, c))) continue

      const severity = ['critical', 'warning', 'info'].includes(String(rule.severity || '').toLowerCase())
        ? String(rule.severity).toLowerCase()
        : 'warning'

      const alertItem = {
        key: `${rule.id}::${entry.appName.toLowerCase()}`,
        ruleId: rule.id,
        ruleName: rule.name,
        severity,
        kind: rule.kind || 'alert',
        appName: stats.appName,
        appCount: stats.appCount,
        distinctPrograms: stats.distinctPrograms,
        programNames: stats.programNames,
        servers: stats.servers,
        tables: stats.tables,
        primaryTable: stats.tables[0] || 'failed',
        maxElapsed: stats.maxElapsed,
        message: formatAlertMessage(rule, stats),
        rows: entry.rows
      }

      alerts.push(alertItem)
      matchCountByRuleId[rule.id] = (matchCountByRuleId[rule.id] || 0) + 1

      for (const tbl of stats.tables) {
        if (alertsByTable[tbl]) {
          alertsByTable[tbl].push(alertItem)
        }
      }

      for (const row of entry.rows) {
        const sig = brokerRowSignature(row)
        let rowEntry = alertsByRowKey[sig]
        if (!rowEntry) {
          rowEntry = { highestSeverity: severity, alerts: [] }
          alertsByRowKey[sig] = rowEntry
        }
        rowEntry.alerts.push(alertItem)
        if ((SEVERITY_RANK[severity] || 0) > (SEVERITY_RANK[rowEntry.highestSeverity] || 0)) {
          rowEntry.highestSeverity = severity
        }
      }
    }
  }

  alerts.sort((a, b) => {
    const sevDiff = (SEVERITY_RANK[b.severity] || 0) - (SEVERITY_RANK[a.severity] || 0)
    if (sevDiff !== 0) return sevDiff
    if (b.maxElapsed !== a.maxElapsed) return b.maxElapsed - a.maxElapsed
    if (b.appCount !== a.appCount) return b.appCount - a.appCount
    return a.appName.localeCompare(b.appName)
  })

  const counts = {
    total: alerts.length,
    critical: alerts.filter((a) => a.severity === 'critical').length,
    warning: alerts.filter((a) => a.severity === 'warning').length,
    info: alerts.filter((a) => a.severity === 'info').length
  }

  return {
    alerts,
    alertsByTable,
    alertsByRowKey,
    matchCountByRuleId,
    counts
  }
}
