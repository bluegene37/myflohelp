<!-- Gene - Dec 12, 2026: Sanitized HTML article renderer with Mermaid diagrams, code copy buttons, and click-to-zoom lightbox -->
<template>
  <div>
    <div
      ref="containerRef"
      class="myflo-article-body prose prose-slate max-w-none dark:prose-invert prose-headings:font-bold prose-a:text-[#0A8F5C] prose-code:text-[#077349] dark:prose-code:text-[#52B667]"
      v-html="safeHtml"
      @click="handleContainerClick"
    ></div>

    <LightboxModal
      v-if="lightboxImages.length > 0"
      :images="lightboxImages"
      :initial-index="lightboxIndex"
      @close="lightboxImages = []"
    />
  </div>
</template>

<script setup>
// Gene - Dec 12, 2026: Mermaid rendering, image lightbox hooks, and code copy triggers
import DOMPurify from 'dompurify'
// Gene - Dec, 17, 2026: Render workflow SVGs and Chart.js blocks with zoom and PNG export
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { useUiStore } from '@/stores/ui'
import {
  exportSvgElementToPngDataUrl,
  parseChartSpec,
  parseWorkflowSpec,
  renderChartToCanvas,
  renderWorkflowSvgElement
} from '@/utils/workflowModel'
import LightboxModal from './LightboxModal.vue'

const props = defineProps({
  html: { type: String, default: '' },
  // Gene - Dec 26, 2026: Enable internal doc-link interception for chromeless Chips embeds
  embedMode: { type: Boolean, default: false }
})
const emit = defineEmits(['navigate-doc'])

const router = useRouter()
const ui = useUiStore()
const containerRef = ref(null)
// Gene - Dec, 16, 2026: Pass full article image gallery to upgraded LightboxModal
// const lightboxSrc = ref('')
// const lightboxCaption = ref('')
const lightboxImages = ref([])
const lightboxIndex = ref(0)
const mountedCharts = []
// Gene - Dec 26, 2026: Guard async Mermaid and Chart.js rendering against stale races and unmount
let enhanceSeq = 0
let isUnmounted = false

function destroyMountedCharts() {
  while (mountedCharts.length > 0) {
    const ch = mountedCharts.pop()
    try {
      ch.destroy()
    } catch {
      // Ignore already-destroyed charts
    }
  }
}

const safeHtml = computed(() =>
  DOMPurify.sanitize(props.html || '', {
    ADD_TAGS: ['figure', 'figcaption', 'input'],
    ADD_ATTR: ['data-callout', 'data-type', 'data-checked', 'loading', 'id', 'class', 'target', 'rel', 'type', 'checked', 'disabled']
  })
)

function slugFilename(title) {
  return (String(title || 'diagram').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '') || 'diagram') + '.png'
}

async function cardToPngDataUrl(kind, card, forDownload = false) {
  if (kind === 'chart') {
    const canvas = card.querySelector('canvas')
    if (!canvas) throw new Error('Chart not ready')
    return canvas.toDataURL('image/png')
  }
  if (kind === 'workflow') {
    const parsed = parseWorkflowSpec(card.dataset.diagramSource || '')
    if (!parsed.ok) throw new Error(parsed.error)
    const darkExport = !forDownload && ui.dark
    const svg = renderWorkflowSvgElement(parsed.spec, { dark: darkExport, padding: 28, includeBackground: true })
    const bg = parsed.spec.background === 'transparent' && forDownload
      ? 'transparent'
      : darkExport
        ? '#0F1B17'
        : '#FFFFFF'
    return exportSvgElementToPngDataUrl(svg, { scale: 2, background: bg })
  }
  const svgEl = card.querySelector('svg')
  if (!svgEl) throw new Error('Diagram preview not ready')
  return exportSvgElementToPngDataUrl(svgEl, {
    scale: 2,
    background: !forDownload && ui.dark ? '#0F1B17' : '#FFFFFF'
  })
}

function buildDiagramCardShell(kind, titleText) {
  const card = document.createElement('div')
  card.className = 'myflo-diagram-card my-5 overflow-hidden rounded-xl border border-[#E2EDE7] bg-white shadow-sm dark:border-[#1E332B] dark:bg-[#0F1B17]'
  card.dataset.diagramKind = kind

  const header = document.createElement('div')
  header.className = 'flex items-center justify-between gap-2 border-b border-[#E2EDE7] bg-[#F6FAF8] px-3 py-1.5 text-xs dark:border-[#1E332B] dark:bg-[#121F1A]'

  const left = document.createElement('div')
  left.className = 'flex items-center gap-2 min-w-0'
  const badge = document.createElement('span')
  badge.className = 'rounded-full bg-[#ECF7F1] px-2 py-0.5 text-[10px] font-bold uppercase text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]'
  badge.textContent = kind === 'chart' ? 'Chart' : kind === 'mermaid' ? 'Mermaid' : 'Workflow'
  const titleEl = document.createElement('span')
  titleEl.className = 'truncate font-semibold text-[#10221B] dark:text-[#EDF5F0]'
  titleEl.textContent = titleText
  left.appendChild(badge)
  left.appendChild(titleEl)

  const actions = document.createElement('div')
  actions.className = 'no-print flex items-center gap-1.5 shrink-0'

  const zoomBtn = document.createElement('button')
  zoomBtn.type = 'button'
  zoomBtn.textContent = 'Zoom'
  zoomBtn.className = 'rounded-md border border-[#DCEAE2] bg-white px-2 py-0.5 text-[11px] font-semibold text-[#10221B] hover:bg-[#ECF7F1] dark:border-[#1E332B] dark:bg-[#0F1B17] dark:text-[#EDF5F0]'
  zoomBtn.onclick = async () => {
    try {
      const src = await cardToPngDataUrl(kind, card, false)
      lightboxImages.value = [{ src, caption: titleText }]
      lightboxIndex.value = 0
    } catch (err) {
      ui.notify(err?.message || 'Unable to zoom diagram', 'error')
    }
  }

  const pngBtn = document.createElement('button')
  pngBtn.type = 'button'
  pngBtn.textContent = 'PNG'
  pngBtn.className = 'rounded-md border border-[#DCEAE2] bg-white px-2 py-0.5 text-[11px] font-semibold text-[#0A8F5C] hover:bg-[#ECF7F1] dark:border-[#1E332B] dark:bg-[#0F1B17]'
  pngBtn.onclick = async () => {
    try {
      const src = await cardToPngDataUrl(kind, card, true)
      const a = document.createElement('a')
      a.href = src
      a.download = slugFilename(titleText)
      document.body.appendChild(a)
      a.click()
      a.remove()
    } catch (err) {
      ui.notify(err?.message || 'Unable to export PNG', 'error')
    }
  }

  actions.appendChild(zoomBtn)
  actions.appendChild(pngBtn)
  header.appendChild(left)
  header.appendChild(actions)

  const body = document.createElement('div')
  body.className = 'p-4 flex justify-center overflow-x-auto'

  card.appendChild(header)
  card.appendChild(body)
  return { card, titleEl, body }
}

async function enhanceArticleDom() {
  const seq = ++enhanceSeq
  await nextTick()
  if (isUnmounted || seq !== enhanceSeq) return
  const el = containerRef.value
  if (!el) return
  destroyMountedCharts()

  // 1. Render workflow, chart, and Mermaid blocks (including theme re-renders)
  const diagramNodes = Array.from(el.querySelectorAll('pre.mermaid, pre.workflow, pre.chart, .myflo-diagram-card[data-diagram-kind]'))
  const hasMermaid = diagramNodes.some(
    (node) => node.classList?.contains('mermaid') || node.dataset?.diagramKind === 'mermaid'
  )
  let mermaidApi = null
  if (hasMermaid) {
    const { default: mermaid } = await import('mermaid')
    if (isUnmounted || seq !== enhanceSeq) return
    // Gene - Dec, 17, 2026: Pin strict securityLevel for Mermaid SVG output
    mermaid.initialize({
      startOnLoad: false,
      securityLevel: 'strict',
      theme: ui.dark ? 'dark' : 'default',
      themeVariables: { primaryColor: '#ECF7F1', primaryBorderColor: '#0A8F5C' }
    })
    mermaidApi = mermaid
  }

  for (const node of diagramNodes) {
    if (isUnmounted || seq !== enhanceSeq) return
    const isExistingCard = node.classList.contains('myflo-diagram-card')
    const kind = isExistingCard
      ? node.dataset.diagramKind
      : node.classList.contains('workflow')
        ? 'workflow'
        : node.classList.contains('chart')
          ? 'chart'
          : 'mermaid'
    const sourceText = isExistingCard ? (node.dataset.diagramSource || '') : (node.textContent || '')

    let titleText = kind === 'chart' ? 'Data Chart' : kind === 'mermaid' ? 'Mermaid Diagram' : 'Workflow Diagram'
    if (kind === 'workflow') {
      const parsed = parseWorkflowSpec(sourceText)
      if (parsed.ok && parsed.spec.title) titleText = parsed.spec.title
    } else if (kind === 'chart') {
      const parsed = parseChartSpec(sourceText)
      if (parsed.ok && parsed.spec.title) titleText = parsed.spec.title
    }

    const { card, body } = buildDiagramCardShell(kind, titleText)
    card.dataset.diagramSource = sourceText

    if (kind === 'workflow') {
      const parsed = parseWorkflowSpec(sourceText)
      if (parsed.ok) {
        body.appendChild(renderWorkflowSvgElement(parsed.spec, { dark: ui.dark, padding: 28 }))
      } else {
        const errEl = document.createElement('div')
        errEl.className = 'text-xs text-red-600 dark:text-red-400'
        errEl.textContent = parsed.error
        body.appendChild(errEl)
      }
      node.replaceWith(card)
      continue
    }

    if (kind === 'chart') {
      const parsed = parseChartSpec(sourceText)
      if (parsed.ok) {
        const wrap = document.createElement('div')
        wrap.className = 'relative h-72 w-full max-w-2xl'
        const canvas = document.createElement('canvas')
        canvas.setAttribute('aria-label', titleText)
        wrap.appendChild(canvas)
        body.appendChild(wrap)
        node.replaceWith(card)
        try {
          const ch = await renderChartToCanvas(canvas, parsed.spec, { dark: ui.dark })
          if (ch) {
            if (isUnmounted || seq !== enhanceSeq) {
              try { ch.destroy() } catch { /* ignore */ }
            } else {
              mountedCharts.push(ch)
            }
          }
        } catch (err) {
          wrap.textContent = err?.message || 'Unable to render chart'
        }
      } else {
        const errEl = document.createElement('div')
        errEl.className = 'text-xs text-red-600 dark:text-red-400'
        errEl.textContent = parsed.error
        body.appendChild(errEl)
        node.replaceWith(card)
      }
      continue
    }

    if (mermaidApi) {
      try {
        const id = `mmd-${Math.random().toString(36).slice(2, 9)}`
        const { svg } = await mermaidApi.render(id, sourceText)
        if (isUnmounted || seq !== enhanceSeq) return
        // Gene - Dec 26, 2026: Sanitize Mermaid SVG output via DOMPurify as defense-in-depth
        body.innerHTML = DOMPurify.sanitize(svg, {
          USE_PROFILES: { svg: true, svgFilters: true },
          ADD_TAGS: ['foreignObject']
        })
        node.replaceWith(card)
      } catch {
        node.dataset.mermaidDone = 'err'
      }
    }
  }

  // 2. Add copy button on non-diagram <pre> code blocks
  el.querySelectorAll('pre:not(.mermaid):not(.workflow):not(.chart)').forEach((pre) => {
    if (pre.dataset.copyEnhanced) return
    pre.dataset.copyEnhanced = '1'
    pre.classList.add('relative', 'group')
    const btn = document.createElement('button')
    btn.type = 'button'
    btn.textContent = 'Copy'
    btn.setAttribute('aria-label', 'Copy code block')
    // Gene - Dec 26, 2026: Keep Copy button reachable for touch and keyboard focus users
    btn.className = 'no-print absolute right-2 top-2 rounded-md border border-white/20 bg-slate-800/80 px-2 py-0.5 text-[11px] font-medium text-white opacity-90 sm:opacity-0 transition group-hover:opacity-100 focus:opacity-100 hover:bg-[#0A8F5C]'
    // btn.onclick = async () => {
    //   await navigator.clipboard.writeText(pre.innerText.replace(/Copy$/, '').trim())
    //   btn.textContent = 'Copied!'
    //   setTimeout(() => { btn.textContent = 'Copy' }, 1500)
    // }
    // Gene - Dec, 25, 2026: guard clipboard copy failures in restricted or non-HTTPS contexts
    btn.onclick = async () => {
      try {
        // Gene - Dec 26, 2026: Read <code> textContent directly so Copy button text is never copied
        const codeEl = pre.querySelector('code')
        const rawCode = codeEl ? (codeEl.textContent || '') : pre.innerText.replace(/Copy$/, '')
        await navigator.clipboard.writeText(rawCode.trim())
        btn.textContent = 'Copied!'
        setTimeout(() => { btn.textContent = 'Copy' }, 1500)
      } catch {
        ui.notify('Copy failed. Select and copy manually.', 'error')
      }
    }
    pre.appendChild(btn)
  })

  // Gene - Dec, 25, 2026: add hover/focus deep-link copy buttons on h2 and h3 section headings
  el.querySelectorAll('h2[id], h3[id]').forEach((heading) => {
    if (heading.dataset.anchorEnhanced) return
    heading.dataset.anchorEnhanced = '1'
    heading.classList.add('group', 'scroll-mt-24')
    const anchorBtn = document.createElement('button')
    anchorBtn.type = 'button'
    anchorBtn.textContent = '#'
    anchorBtn.setAttribute('aria-label', `Copy link to section ${heading.textContent?.trim() || heading.id}`)
    anchorBtn.title = 'Copy section link'
    anchorBtn.className = 'no-print ml-2 inline-flex items-center rounded px-1 text-sm font-mono font-semibold text-[#0A8F5C] opacity-0 transition group-hover:opacity-100 focus:opacity-100 hover:bg-[#ECF7F1] dark:text-[#52B667] dark:hover:bg-[#173026]'
    anchorBtn.onclick = async (ev) => {
      ev.stopPropagation()
      const url = `${window.location.origin}${window.location.pathname}#${heading.id}`
      try {
        window.history.replaceState(null, '', `#${heading.id}`)
      } catch {
        // Ignore history restrictions
      }
      try {
        await navigator.clipboard.writeText(url)
        ui.notify('Section link copied')
      } catch {
        ui.notify('Copy failed. Copy the URL from the address bar.', 'error')
      }
    }
    heading.appendChild(anchorBtn)
  })
}

function handleContainerClick(e) {
  // Gene - Dec 26, 2026: Intercept internal help links for SPA navigation or in-iframe embed navigation
  const anchor = e.target.closest('a[href]')
  if (anchor && !e.ctrlKey && !e.metaKey && !e.shiftKey && !e.altKey && anchor.target !== '_blank') {
    const rawHref = anchor.getAttribute('href') || ''
    if (rawHref.startsWith('#')) {
      const targetEl = document.getElementById(rawHref.slice(1))
      if (targetEl) {
        e.preventDefault()
        targetEl.scrollIntoView({ behavior: 'smooth', block: 'start' })
        return
      }
    } else if (/^\/(docs|category|search|workflows)(\/|$|\?|#)/i.test(rawHref)) {
      e.preventDefault()
      if (props.embedMode) {
        const docMatch = /^\/docs\/([^/?#]+)(?:#(.+))?$/i.exec(rawHref)
        if (docMatch) {
          emit('navigate-doc', decodeURIComponent(docMatch[1]), docMatch[2] || '')
          return
        }
      }
      router.push(rawHref)
      return
    }
  }

  const img = e.target.closest('img')
  if (img && img.src) {
    // Gene - Dec, 16, 2026: Build article image list for prev/next navigation in lightbox
    const allImgs = Array.from(containerRef.value?.querySelectorAll('img') || [])
    const items = allImgs.map((el) => {
      const fig = el.closest('figure')
      const cap = fig?.querySelector('figcaption')?.textContent || el.alt || ''
      return { src: el.src, caption: cap }
    })
    const idx = allImgs.indexOf(img)
    lightboxImages.value = items.length ? items : [{ src: img.src, caption: img.alt || '' }]
    lightboxIndex.value = idx >= 0 ? idx : 0
  }
}

watch(() => props.html, enhanceArticleDom)
watch(() => ui.dark, enhanceArticleDom)
onMounted(enhanceArticleDom)
onBeforeUnmount(() => {
  isUnmounted = true
  destroyMountedCharts()
})
</script>
