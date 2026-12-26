// Gene - Dec 27, 2026: Unit tests for Broker Monitor alert & warning rule evaluation engine
import { describe, expect, it } from 'vitest'
import { DEFAULT_BROKER_ALERT_RULES, evaluateBrokerRules } from '@/utils/brokerAlertRules'

function emptyBuckets() {
  return {
    failed: [],
    inUse: [],
    inProgress: [],
    long: [],
    autoBatch: [],
    latest: []
  }
}

describe('utils/brokerAlertRules', () => {
  it('evaluates Watch out (0 or 1 Elapse) and Review Critical (Multiple Programs fail -> 0 Elapse)', () => {
    const buckets = emptyBuckets()
    buckets.failed = [
      {
        bucket: 'failed',
        submitted_at: '2026-12-27T00:01:00',
        app_name: 'WaterBrothers',
        prog_name: 'ProgA',
        server_name: 'myfloweb19',
        status: 'FAILED',
        elapsed_sec: 0,
        response_text: 'INF-APP-NOT-FOUND'
      },
      {
        bucket: 'failed',
        submitted_at: '2026-12-27T00:01:05',
        app_name: 'WaterBrothers',
        prog_name: 'ProgB',
        server_name: 'myfloweb19',
        status: 'FAILED',
        elapsed_sec: 0,
        response_text: 'INF-APP-NOT-FOUND'
      },
      {
        bucket: 'failed',
        submitted_at: '2026-12-27T00:01:10',
        app_name: 'SingleFailApp',
        prog_name: 'OnlyProg',
        server_name: 'myfloweb17',
        status: 'FAILED',
        elapsed_sec: 1,
        response_text: 'ERR'
      }
    ]

    const result = evaluateBrokerRules(DEFAULT_BROKER_ALERT_RULES, buckets)
    expect(result.counts.critical).toBe(1)
    expect(result.counts.warning).toBe(2)

    // Gene - Dec 27, 2026: Critical rule sorts ahead of warning rules and interpolates {appname}
    expect(result.alerts[0].ruleId).toBe('hoam00e75a8ozgxz')
    expect(result.alerts[0].severity).toBe('critical')
    expect(result.alerts[0].appName).toBe('WaterBrothers')
    expect(result.alerts[0].distinctPrograms).toBe(2)
    expect(result.alerts[0].message).toBe('Can anyone check WaterBrothers?')

    const watchOutSingle = result.alerts.find((a) => a.ruleId === 'default-failed' && a.appName === 'SingleFailApp')
    expect(watchOutSingle).toBeTruthy()
    expect(watchOutSingle.message).toBe('watch out for this SingleFailApp.')
    expect(result.alertsByTable.failed.length).toBe(3)
  })

  it('evaluates Review (Multiple Programs -> Check with the Team) when appCount >= 10, distinctPrograms >= 2, elapse >= 1', () => {
    const buckets = emptyBuckets()
    buckets.failed = Array.from({ length: 10 }, (_, idx) => ({
      bucket: 'failed',
      submitted_at: `2026-12-27T00:02:${String(idx).padStart(2, '0')}`,
      app_name: 'BurstApp',
      prog_name: idx % 2 === 0 ? 'ProgOne' : 'ProgTwo',
      server_name: 'myfloweb19',
      status: 'FAILED',
      elapsed_sec: 3,
      response_text: 'ERR'
    }))

    const result = evaluateBrokerRules(DEFAULT_BROKER_ALERT_RULES, buckets)
    const teamReview = result.alerts.find((a) => a.ruleId === 'hoarmi0oa3gtlexg')
    expect(teamReview).toBeTruthy()
    expect(teamReview.appName).toBe('BurstApp')
    expect(teamReview.appCount).toBe(10)
    expect(teamReview.distinctPrograms).toBe(2)
    expect(teamReview.message).toBe('Review BurstApp?')
  })

  it('evaluates Long Requests 1500+/2000+/3000+ and Multiple Long Requests 100+/500+/800+ rules', () => {
    const buckets = emptyBuckets()
    // Gene - Dec 27, 2026: 1 request at 3200s triggers 1500+, 2000+, 3000+
    buckets.long.push({
      bucket: 'long',
      submitted_at: '2026-12-27T00:00:01',
      app_name: 'VerySlowApp',
      prog_name: 'HugeReport',
      server_name: 'myfloweb19',
      status: 'IN_PROGRESS',
      elapsed_sec: 3200
    })

    // Gene - Dec 27, 2026: 8 requests at 120s trigger Multiple Long 100+ (appCount >= 8)
    for (let i = 0; i < 8; i++) {
      buckets.long.push({
        bucket: 'long',
        submitted_at: `2026-12-27T00:01:${String(i).padStart(2, '0')}`,
        app_name: 'Queue100App',
        prog_name: 'SlowProc',
        server_name: 'myfloweb17',
        status: 'IN_PROGRESS',
        elapsed_sec: 120
      })
    }

    // Gene - Dec 27, 2026: 5 requests at 550s trigger Multiple Long 500+ (appCount >= 5)
    for (let i = 0; i < 5; i++) {
      buckets.long.push({
        bucket: 'long',
        submitted_at: `2026-12-27T00:02:${String(i).padStart(2, '0')}`,
        app_name: 'Queue500App',
        prog_name: 'SlowProc500',
        server_name: 'myfloweb17',
        status: 'IN_PROGRESS',
        elapsed_sec: 550
      })
    }

    // Gene - Dec 27, 2026: 2 requests at 850s trigger Multiple Long 800+ (appCount >= 2)
    for (let i = 0; i < 2; i++) {
      buckets.long.push({
        bucket: 'long',
        submitted_at: `2026-12-27T00:03:${String(i).padStart(2, '0')}`,
        app_name: 'Queue800App',
        prog_name: 'SlowProc800',
        server_name: 'myfloweb19',
        status: 'IN_PROGRESS',
        elapsed_sec: 850
      })
    }

    const result = evaluateBrokerRules(DEFAULT_BROKER_ALERT_RULES, buckets)
    const idsFor = (app) => result.alerts.filter((a) => a.appName === app).map((a) => a.ruleId)

    expect(idsFor('VerySlowApp')).toEqual(
      expect.arrayContaining(['hohcsn1j1tf41k32', 'hoifcnlzak91s0gk', 'hoifdh9pu8fhrsyq'])
    )
    expect(idsFor('Queue100App')).toContain('honmf958by6dzlxd')
    expect(idsFor('Queue500App')).toContain('hop24e3xzg2j7c41')
    expect(idsFor('Queue800App')).toContain('houflyro5tcmig7j')
  })

  it('skips disabled rules and supports custom rules on App In Use and Auto Batch', () => {
    const buckets = emptyBuckets()
    buckets.inUse.push({
      bucket: 'inUse',
      submitted_at: '2026-12-27T00:05:00',
      app_name: 'ETS-WA',
      prog_name: 'AutoBatchRequester',
      server_name: 'myflobatch3',
      status: 'FAILED',
      elapsed_sec: 0,
      response_text: 'INF-APP-IN-USE'
    })

    const customRules = {
      version: 1,
      rules: [
        {
          id: 'disabled-rule',
          name: 'Disabled Rule',
          enabled: false,
          severity: 'critical',
          conditions: [{ field: 'table', op: 'contains', value: 'inUse' }]
        },
        {
          id: 'active-inuse',
          name: 'In Use Alert',
          enabled: true,
          severity: 'critical',
          conditions: [
            { field: 'table', op: 'contains', value: 'inUse' },
            { field: 'response', op: 'contains', value: 'IN-USE' }
          ],
          teamsAlertDescriptionEnabled: true,
          teamsAlertDescription: 'Contention on {appname}'
        }
      ]
    }

    const result = evaluateBrokerRules(customRules, buckets)
    expect(result.alerts.length).toBe(1)
    expect(result.alerts[0].ruleId).toBe('active-inuse')
    expect(result.alerts[0].message).toBe('Contention on ETS-WA')
    expect(result.alertsByTable.inUse.length).toBe(1)
  })
})
