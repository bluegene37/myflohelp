// Gene - Dec, 19, 2026: helpers to assemble program T-SQL with params/caller bindings and highlight lines

const SQL_KEYWORDS = [
  'SELECT', 'FROM', 'WHERE', 'JOIN', 'LEFT', 'RIGHT', 'INNER', 'FULL', 'OUTER',
  'CROSS', 'APPLY', 'ON', 'AND', 'OR', 'NOT', 'IN', 'IS', 'NULL', 'LIKE',
  'BETWEEN', 'AS', 'ORDER', 'BY', 'ASC', 'DESC', 'GROUP', 'HAVING', 'DISTINCT',
  'TOP', 'UNION', 'ALL', 'INSERT', 'INTO', 'VALUES', 'UPDATE', 'SET', 'DELETE',
  'IF', 'ELSE', 'BEGIN', 'END', 'DECLARE', 'CASE', 'WHEN', 'THEN', 'EXISTS',
  'CAST', 'CONVERT', 'COALESCE', 'ISNULL', 'LEN', 'LTRIM', 'RTRIM', 'SUBSTRING',
  'CHARINDEX', 'REPLACE', 'DATEADD', 'DATEDIFF', 'DATEFROMPARTS', 'TIMEFROMPARTS',
  'EOMONTH', 'GETDATE', 'SYSDATETIME', 'YEAR', 'MONTH', 'DAY', 'DATEPART',
  'DATENAME', 'CHAR', 'ASCII', 'FORMAT', 'ROUND', 'ABS', 'EXEC', 'EXECUTE',
  'PROCEDURE', 'CREATE', 'ALTER', 'DROP', 'TABLE', 'WITH', 'NOLOCK', 'OPTION',
  'MERGE', 'USING', 'MATCHED', 'NVARCHAR', 'VARCHAR', 'NCHAR', 'DECIMAL',
  'NUMERIC', 'INT', 'BIGINT', 'SMALLINT', 'TINYINT', 'BIT', 'FLOAT', 'REAL',
  'DATE', 'TIME', 'DATETIME', 'DATETIME2', 'VARBINARY', 'MAX', 'OUTPUT', 'GO',
  'RETURN', 'TRY_CAST', 'TRY_CONVERT', 'COUNT', 'SUM', 'MIN', 'AVG',
  'OVER', 'PARTITION', 'ROW_NUMBER', 'RANK', 'DENSE_RANK', 'TRUE', 'FALSE'
]

const KEYWORD_SET = new Set(SQL_KEYWORDS)

export function taskKey(task) {
  return `${task.task_isn}:${task.sort_order}`
}

function escapeHtml(str) {
  return String(str ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;')
}

function isStringOrDateType(sqlType) {
  const upper = String(sqlType || '').toUpperCase()
  return (
    upper.includes('CHAR') ||
    upper.includes('TEXT') ||
    upper.includes('DATE') ||
    upper.includes('TIME') ||
    upper.includes('UNIQUEIDENTIFIER')
  )
}

// function formatLiteralValue(raw, sqlType) {
//   const trimmed = String(raw ?? '').trim()
//   if (!trimmed) return null
//   if (/^null$/i.test(trimmed)) return 'NULL'
//   if (/^'.*'$/.test(trimmed) || /^N'.*'$/i.test(trimmed)) return trimmed
//   if (/^\[.+\]$/.test(trimmed) || /^[A-Za-z_][\w]*\.\[?.+\]?$/.test(trimmed)) return trimmed
//   if (/^@[A-Za-z_][\w]*$/.test(trimmed)) return trimmed
//   if (isStringOrDateType(sqlType)) {
//     const escaped = trimmed.replace(/'/g, "''")
//     const prefix = String(sqlType || '').toUpperCase().startsWith('N') ? 'N' : ''
//     return `${prefix}'${escaped}'`
//   }
//   return trimmed
// }
// Gene - Dec, 19, 2026: leave caller expressions unquoted when previewing caller bindings
function formatLiteralValue(raw, sqlType, isCallerExpr = false) {
  const trimmed = String(raw ?? '').trim()
  if (!trimmed) return null
  if (isCallerExpr) return trimmed
  if (/^null$/i.test(trimmed)) return 'NULL'
  if (/^'.*'$/.test(trimmed) || /^N'.*'$/i.test(trimmed)) return trimmed
  if (/^\[.+\]$/.test(trimmed) || /^[A-Za-z_][\w]*\.\[?.+\]?$/.test(trimmed)) return trimmed
  if (/^@[A-Za-z_][\w]*$/.test(trimmed)) return trimmed
  if (isStringOrDateType(sqlType)) {
    const escaped = trimmed.replace(/'/g, "''")
    const prefix = String(sqlType || '').toUpperCase().startsWith('N') ? 'N' : ''
    return `${prefix}'${escaped}'`
  }
  return trimmed
}

function bindingMapForCaller(activeCaller) {
  const byName = new Map()
  if (!activeCaller || !Array.isArray(activeCaller.arg_bindings)) return byName
  for (const b of activeCaller.arg_bindings) {
    if (!b || !b.param_name) continue
    byName.set(String(b.param_name).toLowerCase(), b)
  }
  return byName
}

// Collect unique params across target tasks, keeping explicit root params ahead of parent/global notes
export function collectUniqueParams(tasks, activeCaller = null) {
  const callerMap = bindingMapForCaller(activeCaller)
  const seen = new Map()
  for (const t of tasks || []) {
    for (const p of t.params || []) {
      const rawName = String(p.name || '').trim()
      if (!rawName) continue
      const norm = rawName.replace(/^@/, '')
      const key = norm.toLowerCase()
      const callerBinding = callerMap.get(key) || null
      if (!seen.has(key)) {
        seen.set(key, {
          name: norm,
          sql_type: p.sql_type || 'NVARCHAR(MAX)',
          is_parameter: Boolean(p.is_parameter),
          source_note: p.source_note || '',
          ordinal: p.ordinal || 0,
          caller_expr: callerBinding ? callerBinding.caller_expr || '' : '',
          source_table: callerBinding ? callerBinding.source_table || '' : '',
          source_column: callerBinding ? callerBinding.source_column || '' : ''
        })
      } else {
        const existing = seen.get(key)
        if (!existing.is_parameter && p.is_parameter) existing.is_parameter = true
        if (!existing.source_note && p.source_note) existing.source_note = p.source_note
        if (existing.sql_type === 'NVARCHAR(MAX)' && p.sql_type && p.sql_type !== 'NVARCHAR(MAX)') {
          existing.sql_type = p.sql_type
        }
        if (!existing.ordinal && p.ordinal) existing.ordinal = p.ordinal
      }
    }
  }
  return Array.from(seen.values()).sort((a, b) => {
    if (a.is_parameter !== b.is_parameter) return a.is_parameter ? -1 : 1
    if (a.is_parameter && a.ordinal && b.ordinal && a.ordinal !== b.ordinal) return a.ordinal - b.ordinal
    const aLocal = Boolean(a.source_note)
    const bLocal = Boolean(b.source_note)
    if (aLocal !== bLocal) return aLocal ? 1 : -1
    return a.name.localeCompare(b.name)
  })
}

// Replace @param tokens outside SQL string literals, comments, and @@ system globals
function replaceParamsInSql(sqlText, valueMap) {
  if (!valueMap.size) return sqlText
  // Gene - Dec 26, 2026: Skip @@ system globals (@@ROWCOUNT, @@IDENTITY) and non-boundary @ tokens
  const tokenRe = /--[^\n]*|\/\*[\s\S]*?\*\/|'(?:''|[^'])*'|@@[A-Za-z_][A-Za-z0-9_]*|(?<![A-Za-z0-9_@])@([A-Za-z_][A-Za-z0-9_]*)/g
  return sqlText.replace(tokenRe, (match, paramName) => {
    if (!paramName) return match
    const replacement = valueMap.get(paramName.toLowerCase())
    return replacement !== undefined ? replacement : match
  })
}

// Replace uniPaaS Direct SQL :N and ':N' placeholders when a concrete value exists
function replaceDirectSqlArgs(sqlText, directArgs, valueMap) {
  if (!Array.isArray(directArgs) || !directArgs.length) return sqlText
  const argByIdx = new Map()
  for (const arg of directArgs) {
    if (!arg || arg.index == null) continue
    let expr = String(arg.expression || '').trim()
    if (!expr) continue
    if (expr.startsWith('@')) {
      const bound = valueMap.get(expr.slice(1).toLowerCase())
      if (bound !== undefined) {
        expr = bound
      } else {
        // Leave unresolved @param placeholders untouched
        continue
      }
    }
    argByIdx.set(String(arg.index), expr)
  }
  if (!argByIdx.size) return sqlText

  // Gene - Dec 26, 2026: Skip SQL comments and ordinary quoted strings (such as '12:30:00') while replacing :N and ':N'
  const tokenRe = /--[^\n]*|\/\*[\s\S]*?\*\/|':(\d+)'|'(?:''|[^'])*'|:(\d+)\b/g
  return sqlText.replace(tokenRe, (match, quotedIdx, bareIdx) => {
    const idx = quotedIdx || bareIdx
    if (!idx) return match
    const val = argByIdx.get(idx)
    if (val === undefined) return match
    if (quotedIdx) {
      // Avoid double-quoting when the incoming value is already a SQL literal
      if (/^N?'.*'$/i.test(val)) return val
      return `'${val.replace(/'/g, "''")}'`
    }
    return val
  })
}

function taskKindLabel(kind) {
  const map = {
    select: 'SELECT',
    direct_sql: 'DIRECT SQL',
    insert: 'INSERT',
    upsert: 'UPSERT',
    non_sql: 'NON-SQL',
    logic_only: 'LOGIC'
  }
  return map[kind] || String(kind || 'LOGIC').toUpperCase()
}

// Gene - Dec 21, 2026: map uniPaaS initial mode codes to readable labels
export function initialModeLabel(code) {
  const map = {
    E: 'Query',
    M: 'Modify',
    C: 'Create',
    D: 'Delete'
  }
  const key = String(code || '').trim().toUpperCase()
  return map[key] || key
}

// Gene - Dec 21, 2026: derive parent/child tree metadata from hierarchy_path for collapsible task trees
export function buildTaskTreeMeta(tasks) {
  const list = Array.isArray(tasks) ? tasks : []
  const byHierarchy = new Map()
  for (const t of list) {
    byHierarchy.set(String(t.hierarchy_path || ''), t)
  }

  const meta = new Map()
  const childrenSet = new Set()

  for (const t of list) {
    const h = String(t.hierarchy_path || '')
    const ancestors = []
    let parentHierarchy = null
    if (h) {
      const parts = h.split('.')
      if (parts.length > 1) {
        for (let i = 1; i < parts.length; i++) {
          const ancH = parts.slice(0, i).join('.')
          if (byHierarchy.has(ancH)) ancestors.push(ancH)
        }
        parentHierarchy = parts.slice(0, -1).join('.')
      } else {
        parentHierarchy = ''
      }
      if (byHierarchy.has('') && !ancestors.includes('')) {
        ancestors.unshift('')
      }
      if (!byHierarchy.has(parentHierarchy)) {
        parentHierarchy = null
      }
    }
    if (parentHierarchy !== null) {
      childrenSet.add(parentHierarchy)
    }
    meta.set(taskKey(t), {
      hierarchy: h,
      parentKey: parentHierarchy !== null ? taskKey(byHierarchy.get(parentHierarchy)) : null,
      parentHierarchy,
      ancestors,
      hasChildren: false
    })
  }

  for (const entry of meta.values()) {
    entry.hasChildren = childrenSet.has(entry.hierarchy)
  }
  return meta
}

// Gene - Dec 26, 2026: Remove redundant leading -- Task header already printed by buildProgramSql
function stripRedundantTaskBanner(rawBody) {
  const trimmed = String(rawBody || '').trimStart()
  if (!trimmed) return ''
  const lines = trimmed.split(/\r?\n/)
  if (
    lines.length >= 3 &&
    /^--\s*-{10,}\s*$/.test(lines[0]) &&
    /^--\s*Task\b/i.test(lines[1]) &&
    /^--\s*-{10,}\s*$/.test(lines[2])
  ) {
    const rest = lines.slice(3).join('\n').trimStart()
    return rest || trimmed
  }
  if (lines.length >= 2 && /^--\s*Task\s+#\d+/i.test(lines[0])) {
    const rest = lines.slice(1).join('\n').trimStart()
    return rest || trimmed
  }
  return String(rawBody || '')
}

export function buildProgramSql({
  program,
  tasks,
  selectedTaskKey = 'all',
  paramValues = {},
  injectValues = false,
  activeCaller = null,
  // Gene - Dec 21, 2026: optionally omit logic-only tasks when viewing All Tasks
  hideLogicOnly = false
}) {
  const allTasks = Array.isArray(tasks) ? tasks : []
  let targetTasks =
    selectedTaskKey === 'all'
      ? allTasks
      : allTasks.filter((t) => taskKey(t) === selectedTaskKey)
  let hiddenLogicCount = 0
  if (selectedTaskKey === 'all' && hideLogicOnly) {
    const filtered = targetTasks.filter((t) => t.has_data_source || t.task_kind !== 'logic_only')
    hiddenLogicCount = targetTasks.length - filtered.length
    targetTasks = filtered
  }

  const uniqueParams = collectUniqueParams(targetTasks, activeCaller)
  const lines = []

  lines.push('-- ============================================================')
  if (program) {
    lines.push(`-- Program: #${program.program_id} ${program.name || ''}`.trimEnd())
    if (program.filename) lines.push(`-- Filename: ${program.filename}`)
    if (program.folder_name) lines.push(`-- Folder: ${program.folder_name}`)
  }
  if (selectedTaskKey === 'all') {
    const sqlCount = allTasks.filter((t) => t.has_data_source).length
    lines.push(`-- Total Tasks: ${allTasks.length} (${sqlCount} with data source / SQL)`)
    if (hiddenLogicCount > 0) {
      lines.push(`-- Showing ${targetTasks.length} SQL tasks (${hiddenLogicCount} logic-only tasks hidden)`)
    }
  } else if (targetTasks[0]) {
    const t = targetTasks[0]
    const pathLabel = t.hierarchy_path ? `#${program?.program_id}.${t.hierarchy_path}` : `#${program?.program_id}`
    lines.push(`-- Target Task: ${pathLabel} ${t.description || ''}`.trimEnd())
  }
  if (activeCaller) {
    lines.push(`-- Caller Context: Called by #${activeCaller.program_id} ${activeCaller.program_name} (${activeCaller.task_path || 'Main'})`)
    for (const b of activeCaller.arg_bindings || []) {
      const target = b.param_name ? `@${b.param_name}` : `arg#${b.arg_index}`
      const expr = b.caller_expr || '(empty)'
      lines.push(`--   ${target} <- ${expr}`)
    }
  }
  lines.push('-- ============================================================')

  const literalMap = new Map()
  for (const p of uniqueParams) {
    const rawVal = paramValues[p.name]
    const isCallerExpr = Boolean(
      activeCaller &&
        p.caller_expr &&
        String(rawVal ?? '').trim() === String(p.caller_expr).trim()
    )
    const formatted = formatLiteralValue(rawVal, p.sql_type, isCallerExpr)
    if (formatted !== null) {
      literalMap.set(p.name.toLowerCase(), formatted)
    }
  }

  if (!injectValues && uniqueParams.length) {
    const rootOrCaller = uniqueParams.filter((p) => p.is_parameter || !p.source_note)
    const localOrParent = uniqueParams.filter((p) => !p.is_parameter && Boolean(p.source_note))

    const emitParamLine = (p) => {
      const val = literalMap.get(p.name.toLowerCase()) ?? 'NULL'
      const notes = []
      if (activeCaller && p.caller_expr) {
        notes.push(`from ${activeCaller.program_name}: ${p.caller_expr}`)
      }
      if (p.source_note) notes.push(p.source_note)
      const comment = notes.length ? ` -- ${notes.join(' | ')}` : ''
      lines.push(`DECLARE @${p.name} ${p.sql_type} = ${val};${comment}`)
    }

    lines.push('')
    if (rootOrCaller.length) {
      lines.push('-- Parameters')
      for (const p of rootOrCaller) emitParamLine(p)
    }
    if (localOrParent.length) {
      if (rootOrCaller.length) lines.push('')
      lines.push('-- Enclosing Task / Global Variables')
      for (const p of localOrParent) emitParamLine(p)
    }
  }

  if (!targetTasks.length) {
    lines.push('')
    lines.push('-- No tasks available for this selection.')
  } else {
    for (const t of targetTasks) {
      lines.push('')
      lines.push('-- ------------------------------------------------------------')
      const pathLabel = t.hierarchy_path ? `#${program?.program_id}.${t.hierarchy_path}` : `#${program?.program_id}`
      const meta = [t.initial_mode, taskKindLabel(t.task_kind), t.main_table].filter(Boolean).join(' | ')
      lines.push(`-- Task ${pathLabel}${t.description ? ` - ${t.description}` : ''}${meta ? ` (${meta})` : ''}`)
      lines.push('-- ------------------------------------------------------------')
      let body = stripRedundantTaskBanner(String(t.sql_text || '').trimEnd())
      if (!body) {
        lines.push('-- No SQL generated for this task.')
      } else {
        if (injectValues) {
          body = replaceParamsInSql(body, literalMap)
          if (t.is_direct_sql) {
            body = replaceDirectSqlArgs(body, t.direct_sql_args, literalMap)
          }
        }
        lines.push(body)
      }
    }
  }

  return lines.join('\n')
}

// Gene - Dec 21, 2026: escape and mark search matches inside raw token text before wrapping in span
function escapeWithSearch(text, needleLower, counter) {
  const raw = String(text ?? '')
  if (!needleLower || !raw) return escapeHtml(raw)
  const lower = raw.toLowerCase()
  let out = ''
  let pos = 0
  let hit = lower.indexOf(needleLower, pos)
  while (hit !== -1) {
    if (hit > pos) {
      out += escapeHtml(raw.slice(pos, hit))
    }
    const end = hit + needleLower.length
    out += `<mark class="sql-find-hit rounded bg-amber-400/35 px-0.5 text-amber-100 ring-1 ring-amber-400/60">${escapeHtml(raw.slice(hit, end))}</mark>`
    counter.hits += 1
    pos = end
    hit = lower.indexOf(needleLower, pos)
  }
  if (pos < raw.length) {
    out += escapeHtml(raw.slice(pos))
  }
  return out
}

export function highlightSqlLines(sql, searchQuery = '') {
  // Gene - Dec 26, 2026: Track multiline /* ... */ comments across lines and distinguish @@ globals from @params
  const tokenRe =
    /(--[^\n]*)|(\/\*[\s\S]*?\*\/)|(\/\*)|('(?:''|[^'])*')|(@@[A-Za-z_][A-Za-z0-9_]*)|((?<![A-Za-z0-9_@])@[A-Za-z_][A-Za-z0-9_]*)|(\[[^\]]+\])|(\b\d+(?:\.\d+)?\b)|(\b[A-Za-z_][A-Za-z0-9_]*\b)/g
  const needleLower = String(searchQuery || '').trim().toLowerCase()
  let inBlockComment = false

  return String(sql || '')
    .split('\n')
    .map((line, idx) => {
      const counter = { hits: 0 }
      let html = ''
      let pos = 0

      if (inBlockComment) {
        const endIdx = line.indexOf('*/')
        if (endIdx === -1) {
          html += `<span class="text-[#789689] italic">${escapeWithSearch(line, needleLower, counter)}</span>`
          return {
            num: idx + 1,
            html: html || ' ',
            matchCount: counter.hits
          }
        }
        const closedPart = line.slice(0, endIdx + 2)
        html += `<span class="text-[#789689] italic">${escapeWithSearch(closedPart, needleLower, counter)}</span>`
        pos = endIdx + 2
        inBlockComment = false
      }

      tokenRe.lastIndex = pos
      let lastIndex = pos
      let m
      while ((m = tokenRe.exec(line)) !== null) {
        if (m.index > lastIndex) {
          html += escapeWithSearch(line.slice(lastIndex, m.index), needleLower, counter)
        }
        const [full, lineComment, blockComment, openBlock, str, sysGlobal, param, bracket, num, word] = m
        if (lineComment) {
          const isHeader = /^--\s*(?:===|---|Task\b|Program:|Caller Context:|Showing\b)/.test(lineComment)
          const cls = isHeader ? 'text-[#72CA9B] font-semibold' : 'text-[#789689] italic'
          html += `<span class="${cls}">${escapeWithSearch(lineComment, needleLower, counter)}</span>`
        } else if (blockComment) {
          html += `<span class="text-[#789689] italic">${escapeWithSearch(blockComment, needleLower, counter)}</span>`
        } else if (openBlock) {
          const rest = line.slice(m.index)
          html += `<span class="text-[#789689] italic">${escapeWithSearch(rest, needleLower, counter)}</span>`
          inBlockComment = true
          lastIndex = line.length
          break
        } else if (str) {
          html += `<span class="text-amber-300">${escapeWithSearch(str, needleLower, counter)}</span>`
        } else if (sysGlobal) {
          html += `<span class="text-cyan-300 font-semibold">${escapeWithSearch(sysGlobal, needleLower, counter)}</span>`
        } else if (param) {
          html += `<span class="text-sky-300 font-semibold">${escapeWithSearch(param, needleLower, counter)}</span>`
        } else if (bracket) {
          // Gene - Dec 21, 2026: mute square brackets so [Table].[Column] names stay crisp
          const inner = bracket.slice(1, -1)
          html += `<span class="text-[#5D7A6E]">[</span><span class="text-[#B7F7D8]">${escapeWithSearch(inner, needleLower, counter)}</span><span class="text-[#5D7A6E]">]</span>`
        } else if (num) {
          html += `<span class="text-orange-300">${escapeWithSearch(num, needleLower, counter)}</span>`
        } else if (word && KEYWORD_SET.has(word.toUpperCase())) {
          html += `<span class="text-purple-300 font-semibold">${escapeWithSearch(word, needleLower, counter)}</span>`
        } else {
          html += escapeWithSearch(full, needleLower, counter)
        }
        lastIndex = tokenRe.lastIndex
      }
      if (lastIndex < line.length) {
        html += escapeWithSearch(line.slice(lastIndex), needleLower, counter)
      }
      return {
        num: idx + 1,
        html: html || ' ',
        matchCount: counter.hits
      }
    })
}
