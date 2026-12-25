// Gene - Dec, 25, 2026: Unit tests for workflow/chart JSON parsing and SVG rendering
import { describe, expect, it } from 'vitest'
import { parseChartSpec, parseWorkflowSpec, renderWorkflowSvgElement } from '@/utils/workflowModel'

describe('utils/workflowModel', () => {
  it('parses valid workflow specs, drops dangling edges, and renders an SVG element', () => {
    const raw = JSON.stringify({
      v: 1,
      title: 'Dispatch Flow',
      nodes: [
        { id: 'start', shape: 'pill', label: 'Start Job', x: 40, y: 40 },
        { id: 'end', shape: 'rect', label: 'Close Job', x: 280, y: 40 }
      ],
      edges: [
        { id: 'e1', from: 'start', to: 'end', label: 'Complete' },
        { id: 'e_bad', from: 'start', to: 'missing_node', label: 'Dangling' }
      ]
    })

    const parsed = parseWorkflowSpec(raw)
    expect(parsed.ok).toBe(true)
    expect(parsed.spec.nodes).toHaveLength(2)
    expect(parsed.spec.edges).toHaveLength(1)
    expect(parsed.spec.edges[0].id).toBe('e1')

    const svg = renderWorkflowSvgElement(parsed.spec, { dark: false, padding: 20 })
    expect(svg.tagName.toLowerCase()).toBe('svg')
    expect(svg.textContent).toContain('Start Job')
    expect(svg.textContent).toContain('Close Job')
  })

  it('rejects malformed or empty workflow and chart specs cleanly', () => {
    expect(parseWorkflowSpec('').ok).toBe(false)
    expect(parseWorkflowSpec('{bad json').ok).toBe(false)
    expect(parseChartSpec('{}').ok).toBe(false)

    const chart = parseChartSpec(
      JSON.stringify({
        title: 'Monthly Tickets',
        type: 'bar',
        labels: ['Jan', 'Feb'],
        values: [12, 18]
      })
    )
    expect(chart.ok).toBe(true)
    expect(chart.spec.labels).toEqual(['Jan', 'Feb'])
    expect(chart.spec.values).toEqual([12, 18])
  })
})
