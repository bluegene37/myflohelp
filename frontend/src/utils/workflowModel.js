// Gene - Dec, 17, 2026: Shared workflow/chart data model, auto-layout, SVG renderer, Chart.js loader, and PNG exporter

export const NODE_SHAPES = [
  { id: 'pill', label: 'Start / End', defaultW: 160, defaultH: 60 },
  { id: 'rect', label: 'Step / Box', defaultW: 176, defaultH: 72 },
  { id: 'diamond', label: 'Decision', defaultW: 152, defaultH: 96 },
  { id: 'doc', label: 'Document', defaultW: 176, defaultH: 80 },
  { id: 'cylinder', label: 'Database', defaultW: 160, defaultH: 84 },
  { id: 'note', label: 'Note / Text', defaultW: 192, defaultH: 72 }
]

export const NODE_COLORS = [
  {
    id: 'emerald',
    label: 'Emerald',
    fill: '#ECF7F1',
    stroke: '#0A8F5C',
    text: '#055C3A',
    subtext: '#2B6E52',
    darkFill: '#112A20',
    darkStroke: '#52B667',
    darkText: '#DDF5E7',
    darkSubtext: '#98CBB0'
  },
  {
    id: 'blue',
    label: 'Blue',
    fill: '#EFF6FF',
    stroke: '#2563EB',
    text: '#1E3A8A',
    subtext: '#2E56B0',
    darkFill: '#13213D',
    darkStroke: '#60A5FA',
    darkText: '#DBEAFE',
    darkSubtext: '#93C5FD'
  },
  {
    id: 'amber',
    label: 'Amber',
    fill: '#FFFBEB',
    stroke: '#D97706',
    text: '#78350F',
    subtext: '#9A5114',
    darkFill: '#2E1E0B',
    darkStroke: '#FBBF24',
    darkText: '#FEF3C7',
    darkSubtext: '#FCD34D'
  },
  {
    id: 'rose',
    label: 'Rose',
    fill: '#FFF1F2',
    stroke: '#E11D48',
    text: '#881337',
    subtext: '#A5274D',
    darkFill: '#33121E',
    darkStroke: '#FB7185',
    darkText: '#FFE4E6',
    darkSubtext: '#FDA4AF'
  },
  {
    id: 'violet',
    label: 'Violet',
    fill: '#F5F3FF',
    stroke: '#7C3AED',
    text: '#4C1D95',
    subtext: '#6535B2',
    darkFill: '#21153A',
    darkStroke: '#A78BFA',
    darkText: '#EDE9FE',
    darkSubtext: '#C4B5FD'
  },
  {
    id: 'teal',
    label: 'Teal',
    fill: '#F0FDFA',
    stroke: '#0D9488',
    text: '#134E4A',
    subtext: '#206C67',
    darkFill: '#0F2A29',
    darkStroke: '#2DD4BF',
    darkText: '#CCFBF1',
    darkSubtext: '#99F6E4'
  },
  {
    id: 'slate',
    label: 'Slate',
    fill: '#F8FAFC',
    stroke: '#64748B',
    text: '#1E293B',
    subtext: '#475569',
    darkFill: '#1B2533',
    darkStroke: '#94A3B8',
    darkText: '#F1F5F9',
    darkSubtext: '#CBD5E1'
  },
  {
    id: 'dark',
    label: 'Charcoal',
    fill: '#10221B',
    stroke: '#0A8F5C',
    text: '#FFFFFF',
    subtext: '#A9DFC3',
    darkFill: '#09110E',
    darkStroke: '#52B667',
    darkText: '#FFFFFF',
    darkSubtext: '#98B3A7'
  }
]

export const EDGE_COLORS = [
  { id: 'slate', label: 'Slate', stroke: '#4B6359', darkStroke: '#98B3A7' },
  { id: 'emerald', label: 'Emerald', stroke: '#0A8F5C', darkStroke: '#52B667' },
  { id: 'blue', label: 'Blue', stroke: '#2563EB', darkStroke: '#60A5FA' },
  { id: 'amber', label: 'Amber', stroke: '#D97706', darkStroke: '#FBBF24' },
  { id: 'rose', label: 'Rose', stroke: '#E11D48', darkStroke: '#FB7185' },
  { id: 'violet', label: 'Violet', stroke: '#7C3AED', darkStroke: '#A78BFA' }
]

const VALID_SHAPES = new Set(NODE_SHAPES.map((s) => s.id))
const VALID_NODE_COLORS = new Set(NODE_COLORS.map((c) => c.id))
const VALID_EDGE_COLORS = new Set(EDGE_COLORS.map((c) => c.id))
const VALID_PORTS = new Set(['top', 'right', 'bottom', 'left'])
const VALID_BG = new Set(['grid', 'plain', 'transparent'])
const VALID_CHART_TYPES = new Set(['bar', 'horizontalBar', 'line', 'pie', 'doughnut'])
const HEX_COLOR_RE = /^#[0-9A-Fa-f]{6}$/
const DEFAULT_CHART_PALETTE = ['#0A8F5C', '#2563EB', '#D97706', '#E11D48', '#7C3AED', '#0D9488']

export const WORKFLOW_TEMPLATES = [
  {
    id: 'blank',
    name: 'Blank Canvas',
    spec: {
      v: 1,
      title: 'Workflow Diagram',
      background: 'grid',
      nodes: [
        { id: 'n1', shape: 'pill', label: 'Start', subtitle: '', x: 80, y: 128, w: 160, h: 60, color: 'emerald' },
        { id: 'n2', shape: 'rect', label: 'Next Step', subtitle: 'Describe action', x: 320, y: 122, w: 176, h: 72, color: 'blue' }
      ],
      edges: [
        { id: 'e1', from: 'n1', to: 'n2', label: '', style: 'solid', arrow: 'forward', color: 'slate', fromPort: 'right', toPort: 'left' }
      ]
    }
  },
  {
    id: 'job-dispatch',
    name: 'Job Dispatch Flow',
    spec: {
      v: 1,
      title: 'myFLO Job Dispatch Workflow',
      background: 'grid',
      nodes: [
        { id: 'n1', shape: 'pill', label: 'New Job Created', subtitle: 'Portal or Office', x: 48, y: 160, w: 160, h: 60, color: 'emerald' },
        { id: 'n2', shape: 'rect', label: 'Open Scheduler', subtitle: 'Pick date range', x: 272, y: 154, w: 176, h: 72, color: 'blue' },
        { id: 'n3', shape: 'diamond', label: 'Tech Free?', subtitle: 'Check capacity', x: 512, y: 142, w: 152, h: 96, color: 'amber' },
        { id: 'n4', shape: 'rect', label: 'Assign & Notify', subtitle: 'Send to mobile app', x: 736, y: 64, w: 176, h: 72, color: 'teal' },
        { id: 'n5', shape: 'note', label: 'Reschedule Slot', subtitle: 'Offer next window', x: 736, y: 232, w: 176, h: 72, color: 'rose' },
        { id: 'n6', shape: 'doc', label: 'Job Completed', subtitle: 'Invoice generated', x: 992, y: 60, w: 176, h: 80, color: 'emerald' }
      ],
      edges: [
        { id: 'e1', from: 'n1', to: 'n2', label: '', style: 'solid', arrow: 'forward', color: 'slate', fromPort: 'right', toPort: 'left' },
        { id: 'e2', from: 'n2', to: 'n3', label: '', style: 'solid', arrow: 'forward', color: 'slate', fromPort: 'right', toPort: 'left' },
        { id: 'e3', from: 'n3', to: 'n4', label: 'Yes', style: 'solid', arrow: 'forward', color: 'emerald', fromPort: 'top', toPort: 'left' },
        { id: 'e4', from: 'n3', to: 'n5', label: 'No', style: 'dashed', arrow: 'forward', color: 'rose', fromPort: 'bottom', toPort: 'left' },
        { id: 'e5', from: 'n4', to: 'n6', label: 'Sync', style: 'solid', arrow: 'forward', color: 'emerald', fromPort: 'right', toPort: 'left' }
      ]
    }
  },
  {
    id: 'approval-flow',
    name: 'Approval Process',
    spec: {
      v: 1,
      title: 'Document Approval Process',
      background: 'grid',
      nodes: [
        { id: 'n1', shape: 'doc', label: 'Draft Guide', subtitle: 'Author edits content', x: 48, y: 152, w: 176, h: 80, color: 'blue' },
        { id: 'n2', shape: 'rect', label: 'Submit Review', subtitle: 'QA & accuracy check', x: 288, y: 156, w: 176, h: 72, color: 'violet' },
        { id: 'n3', shape: 'diamond', label: 'Approved?', subtitle: 'Lead editor sign-off', x: 528, y: 144, w: 152, h: 96, color: 'amber' },
        { id: 'n4', shape: 'pill', label: 'Published Live', subtitle: 'Visible in Help Center', x: 752, y: 80, w: 176, h: 64, color: 'emerald' },
        { id: 'n5', shape: 'note', label: 'Revise Draft', subtitle: 'Address feedback', x: 752, y: 232, w: 176, h: 72, color: 'rose' }
      ],
      edges: [
        { id: 'e1', from: 'n1', to: 'n2', label: 'Ready', style: 'solid', arrow: 'forward', color: 'slate', fromPort: 'right', toPort: 'left' },
        { id: 'e2', from: 'n2', to: 'n3', label: '', style: 'solid', arrow: 'forward', color: 'slate', fromPort: 'right', toPort: 'left' },
        { id: 'e3', from: 'n3', to: 'n4', label: 'Approved', style: 'solid', arrow: 'forward', color: 'emerald', fromPort: 'top', toPort: 'left' },
        { id: 'e4', from: 'n3', to: 'n5', label: 'Changes Needed', style: 'dashed', arrow: 'forward', color: 'rose', fromPort: 'bottom', toPort: 'left' }
      ]
    }
  },
  {
    id: 'support-escalation',
    name: 'Support Escalation',
    spec: {
      v: 1,
      title: 'Support Escalation Path',
      background: 'grid',
      nodes: [
        { id: 'n1', shape: 'pill', label: 'Customer Ticket', subtitle: 'Phone or Email', x: 48, y: 144, w: 168, h: 64, color: 'blue' },
        { id: 'n2', shape: 'rect', label: 'L1 Support Triage', subtitle: 'Check Knowledge Base', x: 272, y: 140, w: 184, h: 72, color: 'teal' },
        { id: 'n3', shape: 'diamond', label: 'Resolved?', subtitle: '', x: 512, y: 128, w: 144, h: 96, color: 'amber' },
        { id: 'n4', shape: 'pill', label: 'Close Ticket', subtitle: 'Send guide link', x: 736, y: 64, w: 168, h: 64, color: 'emerald' },
        { id: 'n5', shape: 'cylinder', label: 'L2 / Dev Queue', subtitle: 'Log bug & escalate', x: 736, y: 208, w: 176, h: 84, color: 'rose' }
      ],
      edges: [
        { id: 'e1', from: 'n1', to: 'n2', label: '', style: 'solid', arrow: 'forward', color: 'slate', fromPort: 'right', toPort: 'left' },
        { id: 'e2', from: 'n2', to: 'n3', label: '', style: 'solid', arrow: 'forward', color: 'slate', fromPort: 'right', toPort: 'left' },
        { id: 'e3', from: 'n3', to: 'n4', label: 'Yes', style: 'solid', arrow: 'forward', color: 'emerald', fromPort: 'top', toPort: 'left' },
        { id: 'e4', from: 'n3', to: 'n5', label: 'Escalate', style: 'solid', arrow: 'forward', color: 'rose', fromPort: 'bottom', toPort: 'left' }
      ]
    }
  },
  {
    id: 'four-step',
    name: '4-Step Onboarding',
    spec: {
      v: 1,
      title: '4-Step Customer Setup',
      background: 'grid',
      nodes: [
        { id: 'n1', shape: 'rect', label: '1. Create Account', subtitle: 'Verify email link', x: 48, y: 128, w: 176, h: 72, color: 'emerald' },
        { id: 'n2', shape: 'rect', label: '2. Configure Site', subtitle: 'Add branch & users', x: 288, y: 128, w: 176, h: 72, color: 'teal' },
        { id: 'n3', shape: 'rect', label: '3. Import Data', subtitle: 'Upload customers', x: 528, y: 128, w: 176, h: 72, color: 'blue' },
        { id: 'n4', shape: 'pill', label: '4. Go Live', subtitle: 'Start scheduling', x: 768, y: 134, w: 160, h: 60, color: 'dark' }
      ],
      edges: [
        { id: 'e1', from: 'n1', to: 'n2', label: '', style: 'solid', arrow: 'forward', color: 'emerald', fromPort: 'right', toPort: 'left' },
        { id: 'e2', from: 'n2', to: 'n3', label: '', style: 'solid', arrow: 'forward', color: 'emerald', fromPort: 'right', toPort: 'left' },
        { id: 'e3', from: 'n3', to: 'n4', label: '', style: 'solid', arrow: 'forward', color: 'emerald', fromPort: 'right', toPort: 'left' }
      ]
    }
  },
  // Gene - Dec, 17, 2026: Expanded multi-flow starter templates with arrows, descriptions, and colors
  {
    id: 'help-center-e2e',
    name: 'Help Center Workflow',
    description: 'Capture docs, review in triage, publish to FTS5, and gather feedback.',
    spec: {
      v: 1,
      title: 'myFLO Help Center Workflow',
      background: 'grid',
      nodes: [
        { id: 'n1', shape: 'pill', label: 'Upload or Scan', subtitle: 'DOCX, MD, PDF, ZIP', x: 40, y: 60, w: 176, h: 64, color: 'emerald' },
        { id: 'n2', shape: 'rect', label: 'Write in TipTap', subtitle: 'Visual, Split, Markdown', x: 40, y: 236, w: 176, h: 72, color: 'teal' },
        { id: 'n3', shape: 'rect', label: 'Triage Queue', subtitle: 'Batch approve or drop', x: 280, y: 56, w: 176, h: 72, color: 'blue' },
        { id: 'n4', shape: 'diamond', label: 'Needs Edits?', subtitle: 'Triage review', x: 520, y: 44, w: 152, h: 96, color: 'amber' },
        { id: 'n6', shape: 'rect', label: 'Draft & Review', subtitle: 'draft -> in_review', x: 508, y: 236, w: 176, h: 72, color: 'slate' },
        { id: 'n7', shape: 'rect', label: 'Publish Doc', subtitle: 'Slug & audience', x: 744, y: 56, w: 176, h: 72, color: 'emerald' },
        { id: 'n8', shape: 'cylinder', label: 'SQLite + FTS5', subtitle: 'Search & diagram text', x: 752, y: 230, w: 160, h: 84, color: 'dark' },
        { id: 'n9', shape: 'doc', label: 'Share & Export', subtitle: 'Help UI, Email, PDF', x: 984, y: 52, w: 176, h: 80, color: 'blue' },
        { id: 'n10', shape: 'rect', label: 'Feedback Loop', subtitle: 'Ratings & search gaps', x: 984, y: 236, w: 176, h: 72, color: 'amber' }
      ],
      edges: [
        { id: 'e1', from: 'n1', to: 'n3', label: 'Import', style: 'solid', arrow: 'forward', color: 'emerald', fromPort: 'right', toPort: 'left' },
        { id: 'e2', from: 'n3', to: 'n4', label: '', style: 'solid', arrow: 'forward', color: 'blue', fromPort: 'right', toPort: 'left' },
        { id: 'e3', from: 'n4', to: 'n6', label: 'Yes', style: 'solid', arrow: 'forward', color: 'amber', fromPort: 'bottom', toPort: 'top' },
        { id: 'e5', from: 'n4', to: 'n7', label: 'Approved', style: 'solid', arrow: 'forward', color: 'emerald', fromPort: 'right', toPort: 'left' },
        { id: 'e6', from: 'n2', to: 'n6', label: 'Edit', style: 'solid', arrow: 'forward', color: 'slate', fromPort: 'right', toPort: 'left' },
        { id: 'e7', from: 'n6', to: 'n7', label: 'Ready', style: 'solid', arrow: 'forward', color: 'emerald', fromPort: 'top', toPort: 'left' },
        { id: 'e8', from: 'n7', to: 'n8', label: 'Index', style: 'solid', arrow: 'forward', color: 'emerald', fromPort: 'bottom', toPort: 'top' },
        { id: 'e9', from: 'n7', to: 'n9', label: 'Live', style: 'solid', arrow: 'forward', color: 'blue', fromPort: 'right', toPort: 'left' },
        { id: 'e10', from: 'n9', to: 'n10', label: 'Metrics', style: 'solid', arrow: 'forward', color: 'amber', fromPort: 'bottom', toPort: 'top' },
        { id: 'e11', from: 'n10', to: 'n2', label: 'Update gaps', style: 'dashed', arrow: 'forward', color: 'emerald', fromPort: 'bottom', toPort: 'bottom' }
      ]
    }
  },
  {
    id: 'staff-onboarding',
    name: 'Staff Onboarding & Recovery',
    description: 'Invite staff, check email domain readiness, fall back to copyable links, and revoke sessions.',
    spec: {
      v: 1,
      title: 'Staff Onboarding & Password Recovery',
      background: 'grid',
      nodes: [
        { id: 's1', shape: 'pill', label: 'Add Staff User', subtitle: 'Studio Settings', x: 40, y: 72, w: 168, h: 62, color: 'emerald' },
        { id: 's2', shape: 'diamond', label: 'Email Ready?', subtitle: 'Domain verified', x: 272, y: 54, w: 152, h: 96, color: 'amber' },
        { id: 's3', shape: 'rect', label: 'Send Invite', subtitle: 'Resend or SMTP', x: 492, y: 66, w: 176, h: 72, color: 'teal' },
        { id: 's4', shape: 'note', label: 'Copy Reset URL', subtitle: 'Offline fallback', x: 492, y: 236, w: 176, h: 72, color: 'rose' },
        { id: 's5', shape: 'doc', label: 'One-Time Link', subtitle: '24h token expiry', x: 740, y: 62, w: 176, h: 80, color: 'blue' },
        { id: 's6', shape: 'rect', label: 'Set 8+ Char PW', subtitle: 'Confirm new password', x: 740, y: 236, w: 176, h: 72, color: 'violet' },
        { id: 's7', shape: 'cylinder', label: 'Revoke Sessions', subtitle: 'Bump token_version', x: 988, y: 60, w: 168, h: 84, color: 'dark' },
        { id: 's8', shape: 'pill', label: 'Sign In Studio', subtitle: 'CLI script backup', x: 988, y: 242, w: 168, h: 62, color: 'emerald' }
      ],
      edges: [
        { id: 'e1', from: 's1', to: 's2', label: '', style: 'solid', arrow: 'forward', color: 'emerald', fromPort: 'right', toPort: 'left' },
        { id: 'e2', from: 's2', to: 's3', label: 'Yes', style: 'solid', arrow: 'forward', color: 'emerald', fromPort: 'right', toPort: 'left' },
        { id: 'e3', from: 's2', to: 's4', label: 'No', style: 'dashed', arrow: 'forward', color: 'rose', fromPort: 'bottom', toPort: 'left' },
        { id: 'e4', from: 's3', to: 's5', label: 'Deliver', style: 'solid', arrow: 'forward', color: 'blue', fromPort: 'right', toPort: 'left' },
        { id: 'e5', from: 's4', to: 's5', label: 'Manual', style: 'dashed', arrow: 'forward', color: 'rose', fromPort: 'right', toPort: 'bottom' },
        { id: 'e6', from: 's5', to: 's6', label: 'Open', style: 'solid', arrow: 'forward', color: 'violet', fromPort: 'bottom', toPort: 'top' },
        { id: 'e7', from: 's6', to: 's7', label: 'Save', style: 'solid', arrow: 'forward', color: 'amber', fromPort: 'right', toPort: 'left' },
        { id: 'e8', from: 's7', to: 's8', label: 'Ready', style: 'solid', arrow: 'forward', color: 'emerald', fromPort: 'bottom', toPort: 'top' }
      ]
    }
  },
  {
    id: 'quote-to-invoice',
    name: 'Quote to Invoice Flow',
    description: 'Convert new inquiries into approved quotes, scheduled jobs, and tracked payments.',
    spec: {
      v: 1,
      title: 'Quote to Invoice Business Flow',
      background: 'grid',
      nodes: [
        { id: 'q1', shape: 'pill', label: 'New Inquiry', subtitle: 'Web, phone, or email', x: 40, y: 140, w: 168, h: 62, color: 'emerald' },
        { id: 'q2', shape: 'rect', label: 'Build Quote', subtitle: 'Scope, hours & rate', x: 268, y: 136, w: 176, h: 72, color: 'blue' },
        { id: 'q3', shape: 'diamond', label: 'Approved?', subtitle: 'Client sign-off', x: 504, y: 124, w: 152, h: 96, color: 'amber' },
        { id: 'q4', shape: 'note', label: 'Revise Quote', subtitle: 'Adjust price or scope', x: 504, y: 296, w: 176, h: 72, color: 'rose' },
        { id: 'q5', shape: 'rect', label: 'Schedule Job', subtitle: 'Assign tech & slot', x: 724, y: 56, w: 176, h: 72, color: 'teal' },
        { id: 'q6', shape: 'doc', label: 'Send Invoice', subtitle: 'Bill completed work', x: 964, y: 56, w: 176, h: 72, color: 'blue' },
        { id: 'q7', shape: 'diamond', label: 'Paid?', subtitle: 'Check settlement', x: 1200, y: 44, w: 152, h: 96, color: 'amber' },
        { id: 'q8', shape: 'pill', label: 'Archive & Close', subtitle: 'Sync to ledger', x: 1200, y: 224, w: 168, h: 62, color: 'emerald' }
      ],
      edges: [
        { id: 'e1', from: 'q1', to: 'q2', label: '', style: 'solid', arrow: 'forward', color: 'emerald', fromPort: 'right', toPort: 'left' },
        { id: 'e2', from: 'q2', to: 'q3', label: 'Send', style: 'solid', arrow: 'forward', color: 'blue', fromPort: 'right', toPort: 'left' },
        { id: 'e3', from: 'q3', to: 'q5', label: 'Yes', style: 'solid', arrow: 'forward', color: 'emerald', fromPort: 'top', toPort: 'left' },
        { id: 'e4', from: 'q3', to: 'q4', label: 'No', style: 'dashed', arrow: 'forward', color: 'rose', fromPort: 'bottom', toPort: 'top' },
        { id: 'e5', from: 'q4', to: 'q2', label: 'Updated', style: 'dashed', arrow: 'forward', color: 'slate', fromPort: 'left', toPort: 'bottom' },
        { id: 'e6', from: 'q5', to: 'q6', label: 'Complete', style: 'solid', arrow: 'forward', color: 'blue', fromPort: 'right', toPort: 'left' },
        { id: 'e7', from: 'q6', to: 'q7', label: '', style: 'solid', arrow: 'forward', color: 'slate', fromPort: 'right', toPort: 'left' },
        { id: 'e8', from: 'q7', to: 'q8', label: 'Paid', style: 'solid', arrow: 'forward', color: 'emerald', fromPort: 'bottom', toPort: 'top' },
        { id: 'e9', from: 'q7', to: 'q6', label: 'Remind', style: 'dashed', arrow: 'forward', color: 'amber', fromPort: 'top', toPort: 'top' }
      ]
    }
  },
  {
    id: 'incident-triage',
    name: 'Incident & Bug Triage',
    description: 'Route reported bugs by severity through hotfix or sprint backlog, QA, and release notes.',
    spec: {
      v: 1,
      title: 'Incident & Bug Triage Flow',
      background: 'grid',
      nodes: [
        { id: 'i1', shape: 'pill', label: 'Issue Reported', subtitle: 'Support or telemetry', x: 40, y: 136, w: 168, h: 62, color: 'rose' },
        { id: 'i2', shape: 'rect', label: 'Reproduce & Log', subtitle: 'Capture steps & logs', x: 268, y: 132, w: 176, h: 72, color: 'blue' },
        { id: 'i3', shape: 'diamond', label: 'High Severity?', subtitle: 'Outage or data risk', x: 504, y: 120, w: 152, h: 96, color: 'amber' },
        { id: 'i4', shape: 'rect', label: 'Hotfix Branch', subtitle: 'Immediate patch', x: 724, y: 48, w: 176, h: 72, color: 'rose' },
        { id: 'i5', shape: 'rect', label: 'Sprint Backlog', subtitle: 'Planned release fix', x: 724, y: 228, w: 176, h: 72, color: 'slate' },
        { id: 'i6', shape: 'rect', label: 'QA Verify', subtitle: 'Test & regression', x: 964, y: 132, w: 176, h: 72, color: 'violet' },
        { id: 'i7', shape: 'rect', label: 'Deploy Release', subtitle: 'Roll out to prod', x: 1204, y: 132, w: 176, h: 72, color: 'emerald' },
        { id: 'i8', shape: 'doc', label: 'Postmortem Note', subtitle: 'Update Help & logs', x: 1204, y: 284, w: 176, h: 80, color: 'teal' }
      ],
      edges: [
        { id: 'e1', from: 'i1', to: 'i2', label: '', style: 'solid', arrow: 'forward', color: 'rose', fromPort: 'right', toPort: 'left' },
        { id: 'e2', from: 'i2', to: 'i3', label: '', style: 'solid', arrow: 'forward', color: 'blue', fromPort: 'right', toPort: 'left' },
        { id: 'e3', from: 'i3', to: 'i4', label: 'Urgent', style: 'solid', arrow: 'forward', color: 'rose', fromPort: 'top', toPort: 'left' },
        { id: 'e4', from: 'i3', to: 'i5', label: 'Normal', style: 'solid', arrow: 'forward', color: 'slate', fromPort: 'bottom', toPort: 'left' },
        { id: 'e5', from: 'i4', to: 'i6', label: 'PR Ready', style: 'solid', arrow: 'forward', color: 'emerald', fromPort: 'right', toPort: 'left' },
        { id: 'e6', from: 'i5', to: 'i6', label: 'Fixed', style: 'solid', arrow: 'forward', color: 'blue', fromPort: 'right', toPort: 'left' },
        { id: 'e7', from: 'i6', to: 'i7', label: 'Pass', style: 'solid', arrow: 'forward', color: 'emerald', fromPort: 'right', toPort: 'left' },
        { id: 'e8', from: 'i6', to: 'i2', label: 'Reopen', style: 'dashed', arrow: 'forward', color: 'rose', fromPort: 'top', toPort: 'top' },
        { id: 'e9', from: 'i7', to: 'i8', label: 'Document', style: 'solid', arrow: 'forward', color: 'teal', fromPort: 'bottom', toPort: 'top' }
      ]
    }
  },
  // Gene - Dec, 17, 2026: Product and business workflow templates derived from myflo.com.au
  {
    id: 'myflo-master-lifecycle',
    name: 'myFLO Master Business Flow',
    description: 'End-to-end myFLO workflow from customer request and quoting to offline mobile execution, invoicing, ERP sync, and asset follow-up.',
    spec: {
      v: 1,
      title: 'myFLO Master Business Flow',
      background: 'grid',
      nodes: [
        { id: 'm1', shape: 'pill', label: 'Lead or Request', subtitle: 'Web, phone, or Portal', x: 40, y: 72, w: 172, h: 62, color: 'emerald' },
        { id: 'm2', shape: 'doc', label: 'Quote & Price Book', subtitle: 'Templates & supplier rates', x: 272, y: 64, w: 180, h: 78, color: 'teal' },
        { id: 'm3', shape: 'diamond', label: 'Quote Approved?', subtitle: 'Client sign-off', x: 512, y: 54, w: 152, h: 96, color: 'amber' },
        { id: 'm4', shape: 'rect', label: 'Schedule & Roster', subtitle: 'Zones, stock & weather', x: 728, y: 66, w: 180, h: 72, color: 'blue' },
        { id: 'm5', shape: 'rect', label: 'Mobile or Contractor', subtitle: 'Offline app, QR, or Portal', x: 968, y: 66, w: 184, h: 72, color: 'teal' },
        { id: 'm6', shape: 'rect', label: 'Forms, Parts & Pay', subtitle: 'Checklists, photos, card', x: 968, y: 236, w: 184, h: 72, color: 'emerald' },
        { id: 'm7', shape: 'doc', label: 'Invoice & Costing', subtitle: 'Timesheets & bills', x: 728, y: 232, w: 180, h: 80, color: 'amber' },
        { id: 'm8', shape: 'cylinder', label: 'Accounting / ERP', subtitle: 'MYOB & back-office sync', x: 500, y: 230, w: 176, h: 84, color: 'dark' },
        { id: 'm9', shape: 'cylinder', label: 'Assets & Compliance', subtitle: 'Site maps & audits', x: 272, y: 230, w: 180, h: 84, color: 'violet' },
        { id: 'm10', shape: 'rect', label: 'Dashboards & Help', subtitle: 'Live KPIs & myFLO Help', x: 40, y: 236, w: 172, h: 72, color: 'slate' }
      ],
      edges: [
        { id: 'e1', from: 'm1', to: 'm2', label: 'CRM', style: 'solid', arrow: 'forward', color: 'emerald', fromPort: 'right', toPort: 'left' },
        { id: 'e2', from: 'm2', to: 'm3', label: 'Send', style: 'solid', arrow: 'forward', color: 'blue', fromPort: 'right', toPort: 'left' },
        { id: 'e3', from: 'm3', to: 'm4', label: 'Yes', style: 'solid', arrow: 'forward', color: 'emerald', fromPort: 'right', toPort: 'left' },
        { id: 'e4', from: 'm3', to: 'm2', label: 'Revise', style: 'dashed', arrow: 'forward', color: 'rose', fromPort: 'top', toPort: 'top' },
        { id: 'e5', from: 'm4', to: 'm5', label: 'Dispatch', style: 'solid', arrow: 'forward', color: 'blue', fromPort: 'right', toPort: 'left' },
        { id: 'e6', from: 'm5', to: 'm6', label: 'Execute', style: 'solid', arrow: 'forward', color: 'emerald', fromPort: 'bottom', toPort: 'top' },
        { id: 'e7', from: 'm6', to: 'm7', label: 'Complete', style: 'solid', arrow: 'forward', color: 'amber', fromPort: 'left', toPort: 'right' },
        { id: 'e8', from: 'm7', to: 'm8', label: 'Sync', style: 'solid', arrow: 'forward', color: 'amber', fromPort: 'left', toPort: 'right' },
        { id: 'e9', from: 'm8', to: 'm9', label: 'Update', style: 'solid', arrow: 'forward', color: 'violet', fromPort: 'left', toPort: 'right' },
        { id: 'e10', from: 'm9', to: 'm10', label: 'Track', style: 'solid', arrow: 'forward', color: 'slate', fromPort: 'left', toPort: 'right' },
        { id: 'e11', from: 'm9', to: 'm4', label: 'Next cycle', style: 'dashed', arrow: 'forward', color: 'rose', fromPort: 'bottom', toPort: 'bottom' }
      ]
    }
  },
  {
    id: 'myflo-sales-onboarding',
    name: 'myFLO Client Rollout Flow',
    description: 'How prospective teams move from demo on myflo.com.au to Business or Enterprise configuration and live rollout.',
    spec: {
      v: 1,
      title: 'myFLO Sales & Client Rollout Flow',
      background: 'grid',
      nodes: [
        { id: 'r1', shape: 'pill', label: 'Demo or Inquiry', subtitle: 'myflo.com.au / 1300 784 660', x: 40, y: 144, w: 180, h: 62, color: 'emerald' },
        { id: 'r2', shape: 'diamond', label: 'Team Size?', subtitle: '6-50 vs 51+ staff', x: 284, y: 126, w: 152, h: 96, color: 'amber' },
        { id: 'r3', shape: 'rect', label: 'myFLO Business', subtitle: 'Master data & portals', x: 500, y: 56, w: 180, h: 72, color: 'emerald' },
        { id: 'r4', shape: 'rect', label: 'myFLO Enterprise', subtitle: 'Multi-dept & custom ERP', x: 500, y: 224, w: 180, h: 72, color: 'violet' },
        { id: 'r5', shape: 'doc', label: 'Tailored Quote', subtitle: 'Office & field headcount', x: 744, y: 136, w: 176, h: 78, color: 'blue' },
        { id: 'r6', shape: 'rect', label: 'Configure Modules', subtitle: 'Forms, ERP, SMS & email', x: 984, y: 140, w: 180, h: 72, color: 'teal' },
        { id: 'r7', shape: 'pill', label: 'Train & Go Live', subtitle: 'Support & Help Center', x: 1228, y: 144, w: 176, h: 62, color: 'dark' }
      ],
      edges: [
        { id: 'e1', from: 'r1', to: 'r2', label: 'Scope', style: 'solid', arrow: 'forward', color: 'emerald', fromPort: 'right', toPort: 'left' },
        { id: 'e2', from: 'r2', to: 'r3', label: '6-50', style: 'solid', arrow: 'forward', color: 'emerald', fromPort: 'top', toPort: 'left' },
        { id: 'e3', from: 'r2', to: 'r4', label: '51+', style: 'solid', arrow: 'forward', color: 'violet', fromPort: 'bottom', toPort: 'left' },
        { id: 'e4', from: 'r3', to: 'r5', label: '', style: 'solid', arrow: 'forward', color: 'blue', fromPort: 'right', toPort: 'left' },
        { id: 'e5', from: 'r4', to: 'r5', label: '', style: 'solid', arrow: 'forward', color: 'violet', fromPort: 'right', toPort: 'left' },
        { id: 'e6', from: 'r5', to: 'r6', label: 'Approved', style: 'solid', arrow: 'forward', color: 'teal', fromPort: 'right', toPort: 'left' },
        { id: 'e7', from: 'r6', to: 'r7', label: 'Launch', style: 'solid', arrow: 'forward', color: 'emerald', fromPort: 'right', toPort: 'left' }
      ]
    }
  },
  {
    id: 'myflo-asset-maintenance',
    name: 'myFLO Asset & Defect Flow',
    description: 'Programmed asset maintenance with QR scanning, site plotting, defect capture, and compliance updates.',
    spec: {
      v: 1,
      title: 'myFLO Asset & Defect Maintenance',
      background: 'grid',
      nodes: [
        { id: 'a1', shape: 'pill', label: 'Maintenance Due', subtitle: 'Programmed or ad-hoc', x: 40, y: 144, w: 172, h: 62, color: 'emerald' },
        { id: 'a2', shape: 'rect', label: 'Scan Asset QR', subtitle: 'Mobile site login', x: 268, y: 140, w: 172, h: 72, color: 'teal' },
        { id: 'a3', shape: 'rect', label: 'Plot & Inspect', subtitle: 'Digital form & photos', x: 496, y: 140, w: 176, h: 72, color: 'blue' },
        { id: 'a4', shape: 'diamond', label: 'Defect Found?', subtitle: 'Compliance check', x: 728, y: 128, w: 152, h: 96, color: 'amber' },
        { id: 'a5', shape: 'note', label: 'Log Defect', subtitle: 'Urgency & site location', x: 944, y: 56, w: 176, h: 72, color: 'rose' },
        { id: 'a6', shape: 'pill', label: 'Create Repair Job', subtitle: 'Quote or work order', x: 1184, y: 60, w: 176, h: 62, color: 'amber' },
        { id: 'a7', shape: 'doc', label: 'Compliance Report', subtitle: 'Audit record saved', x: 944, y: 228, w: 176, h: 78, color: 'emerald' },
        { id: 'a8', shape: 'pill', label: 'Next Service Date', subtitle: 'Reset schedule cycle', x: 1184, y: 236, w: 176, h: 62, color: 'slate' }
      ],
      edges: [
        { id: 'e1', from: 'a1', to: 'a2', label: '', style: 'solid', arrow: 'forward', color: 'emerald', fromPort: 'right', toPort: 'left' },
        { id: 'e2', from: 'a2', to: 'a3', label: '', style: 'solid', arrow: 'forward', color: 'teal', fromPort: 'right', toPort: 'left' },
        { id: 'e3', from: 'a3', to: 'a4', label: 'Submit', style: 'solid', arrow: 'forward', color: 'blue', fromPort: 'right', toPort: 'left' },
        { id: 'e4', from: 'a4', to: 'a5', label: 'Yes', style: 'solid', arrow: 'forward', color: 'rose', fromPort: 'top', toPort: 'left' },
        { id: 'e5', from: 'a5', to: 'a6', label: 'Escalate', style: 'solid', arrow: 'forward', color: 'amber', fromPort: 'right', toPort: 'left' },
        { id: 'e6', from: 'a4', to: 'a7', label: 'Clear', style: 'solid', arrow: 'forward', color: 'emerald', fromPort: 'bottom', toPort: 'left' },
        { id: 'e7', from: 'a7', to: 'a8', label: 'Schedule', style: 'solid', arrow: 'forward', color: 'slate', fromPort: 'right', toPort: 'left' }
      ]
    }
  },
  {
    id: 'myflo-stock-purchasing',
    name: 'myFLO Stock & PO Costing',
    description: 'Manage warehouse materials, supplier price books, purchase orders, bills, and ERP job costing.',
    spec: {
      v: 1,
      title: 'myFLO Materials, Purchase Orders & Job Costing',
      background: 'grid',
      nodes: [
        { id: 'p1', shape: 'pill', label: 'Job Needs Parts', subtitle: 'Materials requested', x: 40, y: 144, w: 168, h: 62, color: 'blue' },
        { id: 'p2', shape: 'diamond', label: 'In Warehouse?', subtitle: 'Stock check', x: 264, y: 126, w: 152, h: 96, color: 'amber' },
        { id: 'p3', shape: 'cylinder', label: 'Allocate Stock', subtitle: 'Deduct warehouse qty', x: 480, y: 52, w: 176, h: 80, color: 'teal' },
        { id: 'p4', shape: 'doc', label: 'Price Book & PO', subtitle: 'Issue purchase order', x: 480, y: 224, w: 176, h: 78, color: 'violet' },
        { id: 'p5', shape: 'rect', label: 'Receive & Bill', subtitle: 'Match supplier bill', x: 716, y: 228, w: 172, h: 70, color: 'blue' },
        { id: 'p6', shape: 'rect', label: 'Log Used Parts', subtitle: 'Recorded in mobile app', x: 944, y: 140, w: 176, h: 72, color: 'emerald' },
        { id: 'p7', shape: 'rect', label: 'Calculate Costing', subtitle: 'Parts, labour & margin', x: 1172, y: 140, w: 176, h: 72, color: 'amber' },
        { id: 'p8', shape: 'cylinder', label: 'ERP / MYOB Sync', subtitle: 'Invoices & supplier bills', x: 1396, y: 134, w: 160, h: 84, color: 'dark' }
      ],
      edges: [
        { id: 'e1', from: 'p1', to: 'p2', label: '', style: 'solid', arrow: 'forward', color: 'blue', fromPort: 'right', toPort: 'left' },
        { id: 'e2', from: 'p2', to: 'p3', label: 'Yes', style: 'solid', arrow: 'forward', color: 'teal', fromPort: 'top', toPort: 'left' },
        { id: 'e3', from: 'p2', to: 'p4', label: 'Order', style: 'dashed', arrow: 'forward', color: 'violet', fromPort: 'bottom', toPort: 'left' },
        { id: 'e4', from: 'p4', to: 'p5', label: 'Deliver', style: 'solid', arrow: 'forward', color: 'blue', fromPort: 'right', toPort: 'left' },
        { id: 'e5', from: 'p3', to: 'p6', label: '', style: 'solid', arrow: 'forward', color: 'teal', fromPort: 'right', toPort: 'left' },
        { id: 'e6', from: 'p5', to: 'p6', label: '', style: 'solid', arrow: 'forward', color: 'blue', fromPort: 'right', toPort: 'left' },
        { id: 'e7', from: 'p6', to: 'p7', label: '', style: 'solid', arrow: 'forward', color: 'emerald', fromPort: 'right', toPort: 'left' },
        { id: 'e8', from: 'p7', to: 'p8', label: 'Post', style: 'solid', arrow: 'forward', color: 'amber', fromPort: 'right', toPort: 'left' }
      ]
    }
  },
  {
    id: 'myflo-field-contractor',
    name: 'myFLO Tech vs Contractor',
    description: 'Route approved jobs to internal crews with offline mobile & weather sync, or assign to external contractors via portal.',
    spec: {
      v: 1,
      title: 'myFLO Internal Crew vs Contractor Dispatch',
      background: 'grid',
      nodes: [
        { id: 'c1', shape: 'pill', label: 'Approved Job', subtitle: 'Ready for scheduling', x: 40, y: 144, w: 168, h: 62, color: 'emerald' },
        { id: 'c2', shape: 'diamond', label: 'Crew Free?', subtitle: 'Roster & qualifications', x: 264, y: 126, w: 152, h: 96, color: 'amber' },
        { id: 'c3', shape: 'rect', label: 'Zones & Weather', subtitle: 'Assign route & slot', x: 476, y: 54, w: 176, h: 72, color: 'blue' },
        { id: 'c4', shape: 'rect', label: 'Mobile App Offline', subtitle: 'QR login, forms & pay', x: 708, y: 54, w: 180, h: 72, color: 'teal' },
        { id: 'c5', shape: 'rect', label: 'Contractor Portal', subtitle: 'Assign subcontractor', x: 476, y: 224, w: 176, h: 72, color: 'violet' },
        { id: 'c6', shape: 'doc', label: 'Contractor Bill', subtitle: 'Status & photos', x: 708, y: 220, w: 180, h: 78, color: 'blue' },
        { id: 'c7', shape: 'rect', label: 'Customer Portal', subtitle: 'Sign-off & alerts', x: 948, y: 140, w: 176, h: 72, color: 'emerald' },
        { id: 'c8', shape: 'pill', label: 'Invoice & Close', subtitle: 'Timesheets synced', x: 1180, y: 144, w: 168, h: 62, color: 'dark' }
      ],
      edges: [
        { id: 'e1', from: 'c1', to: 'c2', label: '', style: 'solid', arrow: 'forward', color: 'emerald', fromPort: 'right', toPort: 'left' },
        { id: 'e2', from: 'c2', to: 'c3', label: 'Internal', style: 'solid', arrow: 'forward', color: 'blue', fromPort: 'top', toPort: 'left' },
        { id: 'e3', from: 'c3', to: 'c4', label: 'Push', style: 'solid', arrow: 'forward', color: 'teal', fromPort: 'right', toPort: 'left' },
        { id: 'e4', from: 'c2', to: 'c5', label: 'Subbie', style: 'dashed', arrow: 'forward', color: 'violet', fromPort: 'bottom', toPort: 'left' },
        { id: 'e5', from: 'c5', to: 'c6', label: 'Update', style: 'solid', arrow: 'forward', color: 'blue', fromPort: 'right', toPort: 'left' },
        { id: 'e6', from: 'c4', to: 'c7', label: 'Sync', style: 'solid', arrow: 'forward', color: 'emerald', fromPort: 'right', toPort: 'left' },
        { id: 'e7', from: 'c6', to: 'c7', label: 'Review', style: 'solid', arrow: 'forward', color: 'violet', fromPort: 'right', toPort: 'left' },
        { id: 'e8', from: 'c7', to: 'c8', label: 'Bill', style: 'solid', arrow: 'forward', color: 'amber', fromPort: 'right', toPort: 'left' }
      ]
    }
  }
]

export const CHART_TEMPLATES = [
  {
    id: 'bar',
    name: 'Monthly Volume (Bar)',
    spec: {
      v: 1,
      title: 'Monthly Completed Jobs',
      type: 'bar',
      unit: 'jobs',
      labels: ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun'],
      values: [120, 148, 165, 190, 215, 240],
      colors: ['#0A8F5C', '#0A8F5C', '#2563EB', '#2563EB', '#0D9488', '#0D9488']
    }
  },
  {
    id: 'horizontalBar',
    name: 'Step Duration (Horizontal)',
    spec: {
      v: 1,
      title: 'Average Step Time',
      type: 'horizontalBar',
      unit: 'mins',
      labels: ['Intake', 'Dispatch', 'On Site', 'Sign-Off', 'Invoice'],
      values: [5, 8, 45, 4, 3],
      colors: ['#0A8F5C', '#2563EB', '#D97706', '#0D9488', '#7C3AED']
    }
  },
  {
    id: 'line',
    name: 'Adoption Trend (Line)',
    spec: {
      v: 1,
      title: 'Weekly Portal Adoption',
      type: 'line',
      unit: '%',
      labels: ['Wk 1', 'Wk 2', 'Wk 3', 'Wk 4', 'Wk 5'],
      values: [32, 46, 58, 71, 86],
      colors: ['#0A8F5C', '#0A8F5C', '#0A8F5C', '#0A8F5C', '#0A8F5C']
    }
  },
  {
    id: 'doughnut',
    name: 'Ticket Share (Doughnut)',
    spec: {
      v: 1,
      title: 'Support Requests by Topic',
      type: 'doughnut',
      unit: '',
      labels: ['Scheduler', 'Invoicing', 'Mobile App', 'Email Setup'],
      values: [38, 27, 21, 14],
      colors: ['#0A8F5C', '#2563EB', '#D97706', '#7C3AED']
    }
  }
]

export const MERMAID_TEMPLATES = [
  {
    id: 'flowchart',
    name: 'Flowchart',
    code: `flowchart LR
  A[Open Screen] --> B{Valid Input?}
  B -->|Yes| C[Save Record]
  B -->|No| D[Show Error]
  C --> E([Done])`
  },
  {
    id: 'sequence',
    name: 'Sequence',
    code: `sequenceDiagram
  participant User
  participant App
  participant API
  User->>App: Click Save
  App->>API: POST /records
  API-->>App: 200 OK
  App-->>User: Show confirmation`
  },
  {
    id: 'timeline',
    name: 'Timeline',
    code: `timeline
  title Rollout Milestones
  Week 1 : Setup & Accounts
  Week 2 : Data Import
  Week 3 : Staff Training
  Week 4 : Go Live`
  },
  {
    id: 'gantt',
    name: 'Gantt',
    code: `gantt
  title Implementation Plan
  dateFormat  YYYY-MM-DD
  section Setup
  Configure Site   :a1, 2026-01-01, 3d
  Import Records   :after a1, 4d
  section Launch
  Staff Training   :2026-01-08, 3d`
  },
  {
    id: 'state',
    name: 'State Diagram',
    code: `stateDiagram-v2
  [*] --> Draft
  Draft --> InReview : Submit
  InReview --> Published : Approve
  InReview --> Draft : Request Changes
  Published --> Archived : Retire`
  },
  {
    id: 'er',
    name: 'Entity Relationship',
    code: `erDiagram
  CUSTOMER ||--o{ JOB : books
  JOB ||--o{ INVOICE : generates
  TECHNICIAN ||--o{ JOB : completes`
  }
]

export function getNodeColorPreset(colorId) {
  return NODE_COLORS.find((c) => c.id === colorId) || NODE_COLORS[0]
}

export function getEdgeColorPreset(colorId) {
  return EDGE_COLORS.find((c) => c.id === colorId) || EDGE_COLORS[0]
}

function clampNum(val, min, max, fallback) {
  const num = Number(val)
  if (!Number.isFinite(num)) return fallback
  return Math.max(min, Math.min(max, num))
}

export function parseWorkflowSpec(raw) {
  let obj = raw
  if (typeof raw === 'string') {
    const trimmed = raw.trim()
    if (!trimmed) {
      return { ok: false, spec: null, error: 'Workflow spec is empty.' }
    }
    try {
      obj = JSON.parse(trimmed)
    } catch (err) {
      return { ok: false, spec: null, error: `Invalid workflow JSON: ${err.message}` }
    }
  }
  if (!obj || typeof obj !== 'object' || Array.isArray(obj)) {
    return { ok: false, spec: null, error: 'Workflow spec must be a JSON object.' }
  }
  if (!Array.isArray(obj.nodes) && obj.v !== 1) {
    return { ok: false, spec: null, error: 'Workflow spec is missing a nodes list.' }
  }

  const title = String(obj.title || '').trim().slice(0, 120)
  const background = VALID_BG.has(obj.background) ? obj.background : 'grid'

  const rawNodes = Array.isArray(obj.nodes) ? obj.nodes : []
  const seenNodeIds = new Set()
  const nodes = []
  rawNodes.forEach((n, idx) => {
    if (!n || typeof n !== 'object') return
    let id = String(n.id || `n${idx + 1}`).trim().slice(0, 64)
    if (!id || seenNodeIds.has(id)) {
      id = `n${idx + 1}_${seenNodeIds.size + 1}`
    }
    seenNodeIds.add(id)
    const shape = VALID_SHAPES.has(n.shape) ? n.shape : 'rect'
    const color = VALID_NODE_COLORS.has(n.color) ? n.color : 'emerald'
    const w = Math.round(clampNum(n.w, 88, 480, 176))
    const h = Math.round(clampNum(n.h, 44, 300, 72))
    const x = Math.round(clampNum(n.x, -2000, 4000, 64 + idx * 40))
    const y = Math.round(clampNum(n.y, -2000, 4000, 64))
    nodes.push({
      id,
      shape,
      label: String(n.label ?? '').trim().slice(0, 120) || 'Step',
      subtitle: String(n.subtitle ?? '').trim().slice(0, 120),
      x,
      y,
      w,
      h,
      color
    })
  })

  const rawEdges = Array.isArray(obj.edges) ? obj.edges : []
  const seenEdgeIds = new Set()
  const edges = []
  rawEdges.forEach((e, idx) => {
    if (!e || typeof e !== 'object') return
    const from = String(e.from || '').trim()
    const to = String(e.to || '').trim()
    if (!seenNodeIds.has(from) || !seenNodeIds.has(to)) return
    let id = String(e.id || `e${idx + 1}`).trim().slice(0, 64)
    if (!id || seenEdgeIds.has(id)) {
      id = `e${idx + 1}_${seenEdgeIds.size + 1}`
    }
    seenEdgeIds.add(id)
    const style = e.style === 'dashed' ? 'dashed' : 'solid'
    const arrow = ['forward', 'both', 'none'].includes(e.arrow) ? e.arrow : 'forward'
    const color = VALID_EDGE_COLORS.has(e.color) ? e.color : 'slate'
    const edgeOut = {
      id,
      from,
      to,
      label: String(e.label ?? '').trim().slice(0, 80),
      style,
      arrow,
      color
    }
    if (VALID_PORTS.has(e.fromPort)) edgeOut.fromPort = e.fromPort
    if (VALID_PORTS.has(e.toPort)) edgeOut.toPort = e.toPort
    edges.push(edgeOut)
  })

  return {
    ok: true,
    error: '',
    spec: {
      v: 1,
      title,
      background,
      nodes,
      edges
    }
  }
}

export function parseChartSpec(raw) {
  let obj = raw
  if (typeof raw === 'string') {
    const trimmed = raw.trim()
    if (!trimmed) {
      return { ok: false, spec: null, error: 'Chart spec is empty.' }
    }
    try {
      obj = JSON.parse(trimmed)
    } catch (err) {
      return { ok: false, spec: null, error: `Invalid chart JSON: ${err.message}` }
    }
  }
  if (!obj || typeof obj !== 'object' || Array.isArray(obj)) {
    return { ok: false, spec: null, error: 'Chart spec must be a JSON object.' }
  }
  if (!Array.isArray(obj.labels) || !Array.isArray(obj.values)) {
    return { ok: false, spec: null, error: 'Chart spec must include labels and values arrays.' }
  }

  const title = String(obj.title || '').trim().slice(0, 120)
  const type = VALID_CHART_TYPES.has(obj.type) ? obj.type : 'bar'
  const unit = String(obj.unit || '').trim().slice(0, 16)
  const count = Math.max(obj.labels.length, obj.values.length)
  const rawColors = Array.isArray(obj.colors) ? obj.colors : []

  const labels = []
  const values = []
  const colors = []
  for (let i = 0; i < count; i += 1) {
    labels.push(String(obj.labels[i] ?? `Item ${i + 1}`).trim().slice(0, 40) || `Item ${i + 1}`)
    const v = Number(obj.values[i])
    values.push(Number.isFinite(v) ? v : 0)
    const c = String(rawColors[i] ?? '').trim()
    colors.push(HEX_COLOR_RE.test(c) ? c.toUpperCase() : DEFAULT_CHART_PALETTE[i % DEFAULT_CHART_PALETTE.length])
  }

  return {
    ok: true,
    error: '',
    spec: {
      v: 1,
      title,
      type,
      unit,
      labels,
      values,
      colors
    }
  }
}

export function wrapSvgText(text, maxCharsPerLine = 22, maxLines = 4) {
  const clean = String(text ?? '').trim()
  if (!clean) return []
  const words = clean.split(/\s+/)
  const lines = []
  let current = ''

  for (const word of words) {
    if (!current) {
      if (word.length <= maxCharsPerLine) {
        current = word
      } else {
        for (let i = 0; i < word.length; i += maxCharsPerLine) {
          lines.push(word.slice(i, i + maxCharsPerLine))
        }
        current = ''
      }
      continue
    }
    if (current.length + 1 + word.length <= maxCharsPerLine) {
      current = `${current} ${word}`
    } else {
      lines.push(current)
      if (word.length <= maxCharsPerLine) {
        current = word
      } else {
        for (let i = 0; i < word.length; i += maxCharsPerLine) {
          lines.push(word.slice(i, i + maxCharsPerLine))
        }
        current = ''
      }
    }
  }
  if (current) lines.push(current)

  if (lines.length <= maxLines) return lines
  const sliced = lines.slice(0, maxLines)
  const last = sliced[maxLines - 1]
  sliced[maxLines - 1] = last.length > maxCharsPerLine - 3 ? `${last.slice(0, Math.max(1, maxCharsPerLine - 3))}...` : `${last}...`
  return sliced
}

export function getNodePortPoint(node, port) {
  const x = Number(node.x) || 0
  const y = Number(node.y) || 0
  const w = Number(node.w) || 160
  const h = Number(node.h) || 72
  if (port === 'top') return { x: x + w / 2, y }
  if (port === 'bottom') return { x: x + w / 2, y: y + h }
  if (port === 'left') return { x, y: y + h / 2 }
  return { x: x + w, y: y + h / 2 }
}

function portDirectionVector(port) {
  if (port === 'top') return { dx: 0, dy: -1 }
  if (port === 'bottom') return { dx: 0, dy: 1 }
  if (port === 'left') return { dx: -1, dy: 0 }
  return { dx: 1, dy: 0 }
}

export function computeEdgeGeometry(fromNode, toNode, edge = {}) {
  if (fromNode.id === toNode.id) {
    const x1 = fromNode.x + fromNode.w * 0.72
    const y1 = fromNode.y
    const x2 = fromNode.x + fromNode.w
    const y2 = fromNode.y + fromNode.h * 0.35
    const c1x = x1 + 12
    const c1y = y1 - 64
    const c2x = x2 + 64
    const c2y = y2 - 18
    return {
      path: `M ${x1} ${y1} C ${c1x} ${c1y}, ${c2x} ${c2y}, ${x2} ${y2}`,
      labelX: 0.125 * x1 + 0.375 * c1x + 0.375 * c2x + 0.125 * x2,
      labelY: 0.125 * y1 + 0.375 * c1y + 0.375 * c2y + 0.125 * y2,
      fromPort: 'top',
      toPort: 'right',
      fromPt: { x: x1, y: y1 },
      toPt: { x: x2, y: y2 }
    }
  }

  const fcx = fromNode.x + fromNode.w / 2
  const fcy = fromNode.y + fromNode.h / 2
  const tcx = toNode.x + toNode.w / 2
  const tcy = toNode.y + toNode.h / 2
  const dx = tcx - fcx
  const dy = tcy - fcy

  let fromPort = VALID_PORTS.has(edge.fromPort) ? edge.fromPort : ''
  let toPort = VALID_PORTS.has(edge.toPort) ? edge.toPort : ''
  if (!fromPort) {
    if (Math.abs(dx) >= Math.abs(dy)) {
      fromPort = dx >= 0 ? 'right' : 'left'
    } else {
      fromPort = dy >= 0 ? 'bottom' : 'top'
    }
  }
  if (!toPort) {
    if (Math.abs(dx) >= Math.abs(dy)) {
      toPort = dx >= 0 ? 'left' : 'right'
    } else {
      toPort = dy >= 0 ? 'top' : 'bottom'
    }
  }

  const fromPt = getNodePortPoint(fromNode, fromPort)
  const toPt = getNodePortPoint(toNode, toPort)
  const dist = Math.hypot(toPt.x - fromPt.x, toPt.y - fromPt.y)
  const offset = Math.max(40, Math.min(140, dist * 0.42))
  const v1 = portDirectionVector(fromPort)
  const v2 = portDirectionVector(toPort)
  const c1x = fromPt.x + v1.dx * offset
  const c1y = fromPt.y + v1.dy * offset
  const c2x = toPt.x + v2.dx * offset
  const c2y = toPt.y + v2.dy * offset

  const labelX = 0.125 * fromPt.x + 0.375 * c1x + 0.375 * c2x + 0.125 * toPt.x
  const labelY = 0.125 * fromPt.y + 0.375 * c1y + 0.375 * c2y + 0.125 * toPt.y

  return {
    path: `M ${fromPt.x} ${fromPt.y} C ${c1x} ${c1y}, ${c2x} ${c2y}, ${toPt.x} ${toPt.y}`,
    labelX,
    labelY,
    fromPort,
    toPort,
    fromPt,
    toPt
  }
}

export function autoLayoutNodes(nodes, edges, direction = 'LR') {
  if (!Array.isArray(nodes) || nodes.length === 0) return []
  const snap = (v) => Math.round(v / 16) * 16
  const outMap = new Map()
  const inDeg = new Map()
  for (const n of nodes) {
    outMap.set(n.id, [])
    inDeg.set(n.id, 0)
  }
  for (const e of edges || []) {
    if (e.from !== e.to && outMap.has(e.from) && inDeg.has(e.to)) {
      outMap.get(e.from).push(e.to)
      inDeg.set(e.to, inDeg.get(e.to) + 1)
    }
  }

  const layerOf = new Map()
  const queue = []
  for (const n of nodes) {
    if ((inDeg.get(n.id) || 0) === 0) {
      layerOf.set(n.id, 0)
      queue.push(n.id)
    }
  }

  const bfsFromSeeds = (seeds) => {
    const q = [...seeds]
    while (q.length > 0) {
      const curr = q.shift()
      const currLayer = layerOf.get(curr) || 0
      for (const nxt of outMap.get(curr) || []) {
        if (!layerOf.has(nxt)) {
          layerOf.set(nxt, currLayer + 1)
          q.push(nxt)
        } else if (layerOf.get(nxt) < currLayer + 1 && currLayer + 1 < nodes.length) {
          layerOf.set(nxt, currLayer + 1)
        }
      }
    }
  }

  bfsFromSeeds(queue)

  // Place disconnected cycle nodes into layers without looping forever
  let fallbackLayer = 0
  for (const v of layerOf.values()) {
    if (v + 1 > fallbackLayer) fallbackLayer = v + 1
  }
  for (const n of nodes) {
    if (!layerOf.has(n.id)) {
      layerOf.set(n.id, fallbackLayer)
      bfsFromSeeds([n.id])
      for (const v of layerOf.values()) {
        if (v + 1 > fallbackLayer) fallbackLayer = v + 1
      }
    }
  }

  const buckets = new Map()
  for (const n of nodes) {
    const lyr = layerOf.get(n.id) || 0
    if (!buckets.has(lyr)) buckets.set(lyr, [])
    buckets.get(lyr).push(n)
  }

  const sortedLayers = Array.from(buckets.keys()).sort((a, b) => a - b)
  const positions = new Map()
  const gapX = 80
  const gapY = 56
  let cursorPrimary = 64

  for (const lyr of sortedLayers) {
    const group = buckets.get(lyr)
    let cursorSecondary = 64
    let maxPrimarySize = 0
    for (const n of group) {
      if (direction === 'TB') {
        positions.set(n.id, { x: snap(cursorSecondary), y: snap(cursorPrimary) })
        cursorSecondary += n.w + gapX
        maxPrimarySize = Math.max(maxPrimarySize, n.h)
      } else {
        positions.set(n.id, { x: snap(cursorPrimary), y: snap(cursorSecondary) })
        cursorSecondary += n.h + gapY
        maxPrimarySize = Math.max(maxPrimarySize, n.w)
      }
    }
    cursorPrimary += maxPrimarySize + (direction === 'TB' ? gapY : gapX)
  }

  return nodes.map((n) => {
    const pos = positions.get(n.id)
    return pos ? { ...n, x: pos.x, y: pos.y } : { ...n }
  })
}

let _svgUidCounter = 0

function svgEl(tag, attrs = {}, text = null) {
  const el = document.createElementNS('http://www.w3.org/2000/svg', tag)
  for (const [k, v] of Object.entries(attrs)) {
    if (v !== undefined && v !== null) {
      el.setAttribute(k, String(v))
    }
  }
  if (text !== null) {
    el.textContent = String(text)
  }
  return el
}

function buildNodeShapeElement(node, palette, dark) {
  const { x, y, w, h, shape } = node
  const fill = dark ? palette.darkFill : palette.fill
  const stroke = dark ? palette.darkStroke : palette.stroke
  const baseAttrs = { fill, stroke, 'stroke-width': 2 }

  if (shape === 'pill') {
    const r = Math.min(h / 2, 32)
    return svgEl('rect', { ...baseAttrs, x, y, width: w, height: h, rx: r, ry: r })
  }
  if (shape === 'diamond') {
    const cx = x + w / 2
    const cy = y + h / 2
    const pts = `${cx},${y} ${x + w},${cy} ${cx},${y + h} ${x},${cy}`
    return svgEl('polygon', { ...baseAttrs, points: pts, 'stroke-linejoin': 'round' })
  }
  if (shape === 'doc') {
    const wave = Math.min(14, h * 0.16)
    const d = [
      `M ${x} ${y}`,
      `L ${x + w} ${y}`,
      `L ${x + w} ${y + h - wave}`,
      `Q ${x + w * 0.75} ${y + h - wave * 2} ${x + w * 0.5} ${y + h - wave * 0.7}`,
      `Q ${x + w * 0.25} ${y + h + wave * 0.5} ${x} ${y + h - wave * 0.7}`,
      'Z'
    ].join(' ')
    return svgEl('path', { ...baseAttrs, d, 'stroke-linejoin': 'round' })
  }
  if (shape === 'cylinder') {
    const ry = Math.min(12, Math.max(7, h * 0.15))
    const g = svgEl('g')
    const bodyD = [
      `M ${x} ${y + ry}`,
      `L ${x} ${y + h - ry}`,
      `A ${w / 2} ${ry} 0 0 0 ${x + w} ${y + h - ry}`,
      `L ${x + w} ${y + ry}`,
      'Z'
    ].join(' ')
    g.appendChild(svgEl('path', { ...baseAttrs, d: bodyD }))
    g.appendChild(svgEl('ellipse', { ...baseAttrs, cx: x + w / 2, cy: y + ry, rx: w / 2, ry }))
    return g
  }
  if (shape === 'note') {
    return svgEl('rect', {
      ...baseAttrs,
      x,
      y,
      width: w,
      height: h,
      rx: 8,
      ry: 8,
      'stroke-dasharray': '6 4'
    })
  }
  return svgEl('rect', { ...baseAttrs, x, y, width: w, height: h, rx: 12, ry: 12 })
}

export function renderWorkflowSvgElement(spec, { dark = false, padding = 32, includeBackground = true } = {}) {
  _svgUidCounter += 1
  const uid = `wf${_svgUidCounter}`
  const fontFamily = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Arial, sans-serif"

  const nodes = Array.isArray(spec?.nodes) ? spec.nodes : []
  const edges = Array.isArray(spec?.edges) ? spec.edges : []
  const title = String(spec?.title || '').trim()
  const background = VALID_BG.has(spec?.background) ? spec.background : 'grid'

  if (nodes.length === 0) {
    const emptySvg = svgEl('svg', {
      xmlns: 'http://www.w3.org/2000/svg',
      width: 480,
      height: 160,
      viewBox: '0 0 480 160'
    })
    if (includeBackground && background !== 'transparent') {
      emptySvg.appendChild(svgEl('rect', {
        x: 0,
        y: 0,
        width: 480,
        height: 160,
        fill: dark ? '#0F1B17' : '#FFFFFF'
      }))
    }
    emptySvg.appendChild(svgEl('text', {
      x: 240,
      y: 84,
      'text-anchor': 'middle',
      fill: dark ? '#98B3A7' : '#4B6359',
      'font-size': 13,
      'font-family': fontFamily
    }, 'Empty workflow diagram'))
    return emptySvg
  }

  let minX = Infinity
  let minY = Infinity
  let maxX = -Infinity
  let maxY = -Infinity
  for (const n of nodes) {
    if (n.x < minX) minX = n.x
    if (n.y < minY) minY = n.y
    if (n.x + n.w > maxX) maxX = n.x + n.w
    if (n.y + n.h > maxY) maxY = n.y + n.h
  }

  const titleHeight = title ? 36 : 0
  const vbX = Math.floor(minX - padding)
  const vbY = Math.floor(minY - padding - titleHeight)
  const vbW = Math.max(240, Math.ceil(maxX - minX + padding * 2))
  const vbH = Math.max(140, Math.ceil(maxY - minY + padding * 2 + titleHeight))

  const svg = svgEl('svg', {
    xmlns: 'http://www.w3.org/2000/svg',
    width: vbW,
    height: vbH,
    viewBox: `${vbX} ${vbY} ${vbW} ${vbH}`
  })

  const defs = svgEl('defs')
  for (const ec of EDGE_COLORS) {
    const stroke = dark ? ec.darkStroke : ec.stroke
    const endMarker = svgEl('marker', {
      id: `${uid}-arrow-end-${ec.id}`,
      viewBox: '0 0 10 10',
      refX: 8.5,
      refY: 5,
      markerWidth: 7,
      markerHeight: 7,
      orient: 'auto-start-reverse'
    })
    endMarker.appendChild(svgEl('path', { d: 'M 0 1.2 L 9 5 L 0 8.8 z', fill: stroke }))
    defs.appendChild(endMarker)
  }

  if (includeBackground && background === 'grid') {
    const pattern = svgEl('pattern', {
      id: `${uid}-dots`,
      width: 24,
      height: 24,
      patternUnits: 'userSpaceOnUse'
    })
    pattern.appendChild(svgEl('circle', {
      cx: 12,
      cy: 12,
      r: 1.1,
      fill: dark ? '#1E332B' : '#DCEAE2'
    }))
    defs.appendChild(pattern)
  }
  svg.appendChild(defs)

  if (includeBackground && background !== 'transparent') {
    svg.appendChild(svgEl('rect', {
      x: vbX,
      y: vbY,
      width: vbW,
      height: vbH,
      fill: dark ? '#0F1B17' : '#FFFFFF'
    }))
    if (background === 'grid') {
      svg.appendChild(svgEl('rect', {
        x: vbX,
        y: vbY,
        width: vbW,
        height: vbH,
        fill: `url(#${uid}-dots)`
      }))
    }
  }

  if (title) {
    svg.appendChild(svgEl('text', {
      x: vbX + padding,
      y: vbY + padding + 14,
      fill: dark ? '#EDF5F0' : '#10221B',
      'font-size': 16,
      'font-weight': 700,
      'font-family': fontFamily
    }, title))
  }

  const nodeMap = new Map(nodes.map((n) => [n.id, n]))
  const edgesLayer = svgEl('g')
  for (const edge of edges) {
    const fromNode = nodeMap.get(edge.from)
    const toNode = nodeMap.get(edge.to)
    if (!fromNode || !toNode) continue
    const geom = computeEdgeGeometry(fromNode, toNode, edge)
    const ec = getEdgeColorPreset(edge.color)
    const stroke = dark ? ec.darkStroke : ec.stroke
    const pathAttrs = {
      d: geom.path,
      fill: 'none',
      stroke,
      'stroke-width': 2.2,
      'stroke-linecap': 'round'
    }
    if (edge.style === 'dashed') {
      pathAttrs['stroke-dasharray'] = '6 5'
    }
    if (edge.arrow === 'forward' || edge.arrow === 'both') {
      pathAttrs['marker-end'] = `url(#${uid}-arrow-end-${ec.id})`
    }
    if (edge.arrow === 'both') {
      pathAttrs['marker-start'] = `url(#${uid}-arrow-end-${ec.id})`
    }
    edgesLayer.appendChild(svgEl('path', pathAttrs))

    if (edge.label) {
      const pillW = Math.max(36, Math.min(200, edge.label.length * 7 + 16))
      const pillH = 22
      edgesLayer.appendChild(svgEl('rect', {
        x: geom.labelX - pillW / 2,
        y: geom.labelY - pillH / 2,
        width: pillW,
        height: pillH,
        rx: 11,
        ry: 11,
        fill: dark ? '#121F1A' : '#FFFFFF',
        stroke,
        'stroke-width': 1.3
      }))
      edgesLayer.appendChild(svgEl('text', {
        x: geom.labelX,
        y: geom.labelY + 4,
        'text-anchor': 'middle',
        fill: dark ? '#EDF5F0' : '#10221B',
        'font-size': 11,
        'font-weight': 600,
        'font-family': fontFamily
      }, edge.label))
    }
  }
  svg.appendChild(edgesLayer)

  const nodesLayer = svgEl('g')
  for (const node of nodes) {
    const palette = getNodeColorPreset(node.color)
    const ng = svgEl('g')
    ng.appendChild(buildNodeShapeElement(node, palette, dark))

    const maxChars = Math.max(10, Math.floor((node.w - 22) / 7.5))
    const labelLines = wrapSvgText(node.label, maxChars, node.subtitle ? 2 : 3)
    const subLines = node.subtitle ? wrapSvgText(node.subtitle, maxChars + 2, 2) : []
    const labelLineH = 16
    const subLineH = 13
    const totalH = labelLines.length * labelLineH + (subLines.length ? subLines.length * subLineH + 4 : 0)
    const cx = node.x + node.w / 2
    // const cyCenter = node.shape === 'cylinder' ? node.y + node.h / 2 + 5 : node.y + node.h / 2
    // Gene - Dec, 25, 2026: shift text slightly upward inside wavy-bottom doc nodes so subtitles stay clear of the border
    const cyCenter =
      node.shape === 'cylinder'
        ? node.y + node.h / 2 + 5
        : node.shape === 'doc'
          ? node.y + node.h / 2 - Math.min(7, node.h * 0.08)
          : node.y + node.h / 2
    let curY = cyCenter - totalH / 2 + 12

    const textFill = dark ? palette.darkText : palette.text
    const subFill = dark ? palette.darkSubtext : palette.subtext

    if (labelLines.length) {
      const textEl = svgEl('text', {
        x: cx,
        y: curY,
        'text-anchor': 'middle',
        fill: textFill,
        'font-size': 13,
        'font-weight': 700,
        'font-family': fontFamily
      })
      labelLines.forEach((line, idx) => {
        textEl.appendChild(svgEl('tspan', { x: cx, dy: idx === 0 ? 0 : labelLineH }, line))
      })
      ng.appendChild(textEl)
      curY += labelLines.length * labelLineH + 2
    }

    if (subLines.length) {
      const subEl = svgEl('text', {
        x: cx,
        y: curY,
        'text-anchor': 'middle',
        fill: subFill,
        'font-size': 11,
        'font-weight': 500,
        'font-family': fontFamily
      })
      subLines.forEach((line, idx) => {
        subEl.appendChild(svgEl('tspan', { x: cx, dy: idx === 0 ? 0 : subLineH }, line))
      })
      ng.appendChild(subEl)
    }

    nodesLayer.appendChild(ng)
  }
  svg.appendChild(nodesLayer)
  return svg
}

function renderSvgToCanvas(svgEl, { scale = 2, background = '#FFFFFF' } = {}) {
  return new Promise((resolve, reject) => {
    try {
      const vb = svgEl.viewBox?.baseVal
      const w = (vb && vb.width) || Number(svgEl.getAttribute('width')) || 800
      const h = (vb && vb.height) || Number(svgEl.getAttribute('height')) || 500
      const clone = svgEl.cloneNode(true)
      clone.setAttribute('width', String(w))
      clone.setAttribute('height', String(h))
      const xml = new XMLSerializer().serializeToString(clone)
      const svgBlob = new Blob([xml], { type: 'image/svg+xml;charset=utf-8' })
      const url = URL.createObjectURL(svgBlob)
      const img = new Image()
      img.onload = () => {
        try {
          const canvas = document.createElement('canvas')
          canvas.width = Math.max(1, Math.round(w * scale))
          canvas.height = Math.max(1, Math.round(h * scale))
          const ctx = canvas.getContext('2d')
          if (background && background !== 'transparent') {
            ctx.fillStyle = background
            ctx.fillRect(0, 0, canvas.width, canvas.height)
          }
          ctx.scale(scale, scale)
          ctx.drawImage(img, 0, 0, w, h)
          URL.revokeObjectURL(url)
          resolve(canvas)
        } catch (err) {
          URL.revokeObjectURL(url)
          reject(err)
        }
      }
      img.onerror = (err) => {
        URL.revokeObjectURL(url)
        reject(err || new Error('Failed to render SVG to image'))
      }
      img.src = url
    } catch (err) {
      reject(err)
    }
  })
}

export async function exportSvgElementToPngDataUrl(svgEl, opts = {}) {
  const canvas = await renderSvgToCanvas(svgEl, opts)
  return canvas.toDataURL('image/png')
}

export async function exportSvgElementToPngBlob(svgEl, opts = {}) {
  const canvas = await renderSvgToCanvas(svgEl, opts)
  return new Promise((resolve, reject) => {
    canvas.toBlob((blob) => {
      if (blob) resolve(blob)
      else reject(new Error('Failed to export PNG blob'))
    }, 'image/png')
  })
}

let _chartRegistered = false
async function loadChartJs() {
  const mod = await import('chart.js')
  const {
    ArcElement,
    BarController,
    BarElement,
    CategoryScale,
    Chart,
    DoughnutController,
    Filler,
    Legend,
    LinearScale,
    LineController,
    LineElement,
    PieController,
    PointElement,
    Title,
    Tooltip
  } = mod
  if (!_chartRegistered) {
    Chart.register(
      BarController,
      LineController,
      PieController,
      DoughnutController,
      BarElement,
      LineElement,
      ArcElement,
      PointElement,
      CategoryScale,
      LinearScale,
      Filler,
      Title,
      Tooltip,
      Legend
    )
    _chartRegistered = true
  }
  return Chart
}

export async function renderChartToCanvas(canvasEl, spec, { dark = false, animation = false } = {}) {
  if (!canvasEl) return null
  const Chart = await loadChartJs()
  const parsed = parseChartSpec(spec)
  if (!parsed.ok) {
    throw new Error(parsed.error)
  }
  const s = parsed.spec
  const chartType = s.type === 'horizontalBar' ? 'bar' : s.type
  const isRadial = s.type === 'pie' || s.type === 'doughnut'
  const isLine = s.type === 'line'
  const textColor = dark ? '#EDF5F0' : '#10221B'
  const mutedColor = dark ? '#98B3A7' : '#4B6359'
  const gridColor = dark ? 'rgba(30, 51, 43, 0.7)' : 'rgba(226, 237, 231, 0.9)'
  const primaryColor = s.colors[0] || '#0A8F5C'

  const dataset = isLine
    ? {
        label: s.title || 'Series',
        data: s.values,
        borderColor: primaryColor,
        backgroundColor: `${primaryColor}28`,
        pointBackgroundColor: s.colors,
        pointBorderColor: '#FFFFFF',
        pointRadius: 4,
        tension: 0.3,
        fill: true
      }
    : {
        label: s.title || 'Value',
        data: s.values,
        backgroundColor: s.colors,
        borderColor: isRadial ? (dark ? '#121F1A' : '#FFFFFF') : s.colors,
        borderWidth: isRadial ? 2 : 0,
        borderRadius: isRadial ? 0 : 6
      }

  const options = {
    responsive: true,
    maintainAspectRatio: false,
    animation,
    indexAxis: s.type === 'horizontalBar' ? 'y' : 'x',
    plugins: {
      title: {
        display: Boolean(s.title),
        text: s.title,
        color: textColor,
        font: { size: 14, weight: 'bold' }
      },
      legend: {
        display: isRadial,
        position: 'bottom',
        labels: { color: textColor, boxWidth: 12, padding: 14 }
      },
      tooltip: {
        callbacks: {
          label(ctx) {
            const val = ctx.parsed?.[s.type === 'horizontalBar' ? 'x' : isRadial ? undefined : 'y'] ?? ctx.raw
            return `${ctx.label}: ${val}${s.unit ? ` ${s.unit}` : ''}`
          }
        }
      }
    }
  }

  if (!isRadial) {
    options.scales = {
      x: {
        ticks: { color: mutedColor },
        grid: { color: gridColor }
      },
      y: {
        beginAtZero: true,
        ticks: { color: mutedColor },
        grid: { color: gridColor }
      }
    }
  }

  return new Chart(canvasEl.getContext('2d'), {
    type: chartType,
    data: { labels: s.labels, datasets: [dataset] },
    options
  })
}

// Gene - Dec, 17, 2026: Extract, count, and replace primary diagram code fences inside Markdown articles
const DIAGRAM_FENCE_RE = /```(workflow|chart|mermaid)[ \t]*\r?\n([\s\S]*?)\r?\n```/i
const DIAGRAM_FENCE_GLOBAL_RE = /```(workflow|chart|mermaid)[ \t]*\r?\n[\s\S]*?\r?\n```/gi

export function extractPrimaryDiagram(contentMd) {
  const m = String(contentMd || '').match(DIAGRAM_FENCE_RE)
  if (!m) return null
  const kind = m[1].toLowerCase()
  const code = m[2]
  if (kind === 'workflow') {
    const parsed = parseWorkflowSpec(code)
    return {
      kind,
      code,
      stats: parsed.ok
        ? { nodes: parsed.spec.nodes.length, edges: parsed.spec.edges.length, title: parsed.spec.title || 'Workflow Diagram' }
        : { nodes: 0, edges: 0, title: 'Workflow Diagram' }
    }
  }
  if (kind === 'chart') {
    const parsed = parseChartSpec(code)
    return {
      kind,
      code,
      stats: parsed.ok
        ? { items: parsed.spec.labels.length, chartType: parsed.spec.type, title: parsed.spec.title || 'Data Chart' }
        : { items: 0, chartType: 'bar', title: 'Data Chart' }
    }
  }
  const lines = code.split(/\r?\n/).filter((l) => l.trim()).length
  return {
    kind: 'mermaid',
    code,
    stats: { lines, title: 'Mermaid Diagram' }
  }
}

export function countDiagramBlocks(contentMd) {
  const matches = String(contentMd || '').match(DIAGRAM_FENCE_GLOBAL_RE)
  return matches ? matches.length : 0
}

export function replacePrimaryDiagram(contentMd, kind, code) {
  const cleanKind = ['workflow', 'chart', 'mermaid'].includes(String(kind || '').toLowerCase())
    ? String(kind).toLowerCase()
    : 'workflow'
  const block = `\`\`\`${cleanKind}\n${String(code || '').trimEnd()}\n\`\`\``
  const src = String(contentMd || '')
  if (DIAGRAM_FENCE_RE.test(src)) {
    return src.replace(DIAGRAM_FENCE_RE, () => block)
  }
  const trimmed = src.trim()
  return trimmed ? `${trimmed}\n\n${block}\n` : `${block}\n`
}
