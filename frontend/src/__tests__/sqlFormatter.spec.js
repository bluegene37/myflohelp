// Gene - Dec 26, 2026: Unit tests for SQL formatter parameter/arg injection, @@ globals, multiline comments, and banner dedup
import { describe, expect, it } from 'vitest'
import { buildProgramSql, highlightSqlLines } from '@/utils/sqlFormatter'

describe('utils/sqlFormatter', () => {
  it('replaces @params while preserving @@ROWCOUNT / @@IDENTITY and skips comments/strings for Direct SQL :N args', () => {
    const sql = buildProgramSql({
      program: { program_id: 42, name: 'Direct Sync' },
      tasks: [
        {
          task_isn: 1,
          sort_order: 0,
          hierarchy_path: '',
          description: 'Run Direct SQL',
          initial_mode: 'E',
          task_kind: 'direct_sql',
          has_data_source: true,
          is_direct_sql: true,
          params: [
            { name: 'CustCode', sql_type: 'VARCHAR(20)', is_parameter: true, ordinal: 1 }
          ],
          direct_sql_args: [
            { index: 1, expression: '@CustCode' },
            { index: 2, expression: '99' }
          ],
          sql_text: [
            '-- ------------------------------------------------------------',
            '-- Task #42 - Run Direct SQL',
            '-- ------------------------------------------------------------',
            "-- comment :1 and :2 should stay untouched",
            "SELECT @@ROWCOUNT, @@IDENTITY, '12:30:00' AS Cutoff, ':1' AS Code, :2 AS Num",
            'WHERE [CustCode] = @CustCode /* block :1 */'
          ].join('\n')
        }
      ],
      selectedTaskKey: 'all',
      paramValues: { CustCode: 'ACME' },
      injectValues: true
    })

    // Duplicate task header banner should only appear once
    expect((sql.match(/-- Task #42/g) || []).length).toBe(1)
    // System globals must stay intact
    expect(sql).toContain('@@ROWCOUNT')
    expect(sql).toContain('@@IDENTITY')
    // Literal timestamp with :30 / :00 must not be mangled
    expect(sql).toContain("'12:30:00'")
    // Comments containing :1 / :2 must remain unchanged
    expect(sql).toContain('-- comment :1 and :2 should stay untouched')
    expect(sql).toContain('/* block :1 */')
    // Real placeholders and @CustCode should be substituted
    expect(sql).toContain("'ACME' AS Code, 99 AS Num")
    expect(sql).toContain("WHERE [CustCode] = 'ACME'")
  })

  it('highlights multiline /* ... */ comments across lines and distinguishes @@ globals from @params', () => {
    const lines = highlightSqlLines([
      'SELECT /* start comment',
      'SELECT @NotAParam FROM tbl',
      'end */ @@ROWCOUNT, @RealParam'
    ].join('\n'))

    expect(lines).toHaveLength(3)
    // Line 2 inside block comment must not highlight SELECT as keyword or @NotAParam as param
    expect(lines[1].html).toContain('italic')
    expect(lines[1].html).not.toContain('text-purple-300')
    expect(lines[1].html).not.toContain('text-sky-300')
    // Line 3 after closing */ must highlight @@ROWCOUNT as cyan global and @RealParam as sky param
    expect(lines[2].html).toContain('text-cyan-300')
    expect(lines[2].html).toContain('@@ROWCOUNT')
    expect(lines[2].html).toContain('text-sky-300')
    expect(lines[2].html).toContain('@RealParam')
  })
})
