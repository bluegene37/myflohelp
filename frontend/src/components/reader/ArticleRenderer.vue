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
      v-if="lightboxSrc"
      :src="lightboxSrc"
      :caption="lightboxCaption"
      @close="lightboxSrc = ''"
    />
  </div>
</template>

<script setup>
// Gene - Dec 12, 2026: Mermaid rendering, image lightbox hooks, and code copy triggers
import DOMPurify from 'dompurify'
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { useUiStore } from '@/stores/ui'
import LightboxModal from './LightboxModal.vue'

const props = defineProps({
  html: { type: String, default: '' }
})

const ui = useUiStore()
const containerRef = ref(null)
const lightboxSrc = ref('')
const lightboxCaption = ref('')

const safeHtml = computed(() =>
  DOMPurify.sanitize(props.html || '', {
    ADD_TAGS: ['figure', 'figcaption'],
    ADD_ATTR: ['data-callout', 'loading', 'id', 'class', 'target', 'rel']
  })
)

async function enhanceArticleDom() {
  await nextTick()
  const el = containerRef.value
  if (!el) return

  // 1. Render Mermaid diagrams
  const mermaidNodes = Array.from(el.querySelectorAll('pre.mermaid'))
  if (mermaidNodes.length > 0) {
    // Gene - Dec 14, 2026: Dynamically import Mermaid only when an article actually contains diagrams
    const { default: mermaid } = await import('mermaid')
    mermaid.initialize({
      startOnLoad: false,
      theme: ui.dark ? 'dark' : 'default',
      themeVariables: { primaryColor: '#ECF7F1', primaryBorderColor: '#0A8F5C' }
    })
    for (const node of mermaidNodes) {
      if (!node.dataset.mermaidDone) {
        try {
          const id = `mmd-${Math.random().toString(36).slice(2, 9)}`
          const { svg } = await mermaid.render(id, node.textContent || '')
          const wrapper = document.createElement('div')
          wrapper.className = 'my-5 flex justify-center overflow-x-auto rounded-xl border border-[#E2EDE7] bg-white p-4 dark:border-[#1E332B] dark:bg-[#0F1B17]'
          wrapper.innerHTML = svg
          node.replaceWith(wrapper)
        } catch {
          node.dataset.mermaidDone = 'err'
        }
      }
    }
  }

  // 2. Add copy button on non-mermaid <pre> code blocks
  el.querySelectorAll('pre:not(.mermaid)').forEach((pre) => {
    if (pre.dataset.copyEnhanced) return
    pre.dataset.copyEnhanced = '1'
    pre.classList.add('relative', 'group')
    const btn = document.createElement('button')
    btn.type = 'button'
    btn.textContent = 'Copy'
    btn.className = 'no-print absolute right-2 top-2 rounded-md border border-white/20 bg-slate-800/80 px-2 py-0.5 text-[11px] font-medium text-white opacity-0 transition group-hover:opacity-100 hover:bg-[#0A8F5C]'
    btn.onclick = async () => {
      await navigator.clipboard.writeText(pre.innerText.replace(/Copy$/, '').trim())
      btn.textContent = 'Copied!'
      setTimeout(() => { btn.textContent = 'Copy' }, 1500)
    }
    pre.appendChild(btn)
  })
}

function handleContainerClick(e) {
  const img = e.target.closest('img')
  if (img && img.src) {
    const fig = img.closest('figure')
    const cap = fig?.querySelector('figcaption')?.textContent || img.alt || ''
    lightboxSrc.value = img.src
    lightboxCaption.value = cap
  }
}

watch(() => props.html, enhanceArticleDom)
watch(() => ui.dark, enhanceArticleDom)
onMounted(enhanceArticleDom)
</script>
