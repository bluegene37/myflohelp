// Gene - Dec, 16, 2026: Custom TipTap nodes (Callout, CaptionedImage) and Markdown round-trip helpers
import ImageExt from '@tiptap/extension-image'
import { Node, mergeAttributes } from '@tiptap/vue-3'
import MarkdownIt from 'markdown-it'
import TurndownService from 'turndown'
import { gfm } from 'turndown-plugin-gfm'

export const CalloutNode = Node.create({
  name: 'callout',
  group: 'block',
  content: 'block+',
  defining: true,

  addAttributes() {
    return {
      kind: {
        default: 'tip',
        parseHTML: (el) => (el.getAttribute('data-callout') || 'tip').toLowerCase(),
        renderHTML: (attrs) => ({ 'data-callout': attrs.kind || 'tip' })
      }
    }
  },

  parseHTML() {
    return [
      {
        tag: 'div[data-callout]',
        contentElement: (el) => el.querySelector('.myflo-callout-body') || el
      }
    ]
  },

  renderHTML({ node, HTMLAttributes }) {
    const kind = (node.attrs.kind || 'tip').toLowerCase()
    return [
      'div',
      mergeAttributes(HTMLAttributes, {
        class: `myflo-callout myflo-callout-${kind}`,
        'data-callout': kind
      }),
      0
    ]
  },

  addCommands() {
    return {
      setCallout:
        (kind = 'tip') =>
        ({ commands }) =>
          commands.wrapIn(this.name, { kind }),
      toggleCallout:
        (kind = 'tip') =>
        ({ commands }) =>
          commands.toggleWrap(this.name, { kind })
    }
  }
})

export const CaptionedImage = ImageExt.extend({
  inline: false,
  group: 'block',
  draggable: true,

  addAttributes() {
    return {
      ...this.parent?.(),
      caption: {
        default: '',
        parseHTML: (el) => {
          if (el.tagName === 'FIGURE') {
            return el.querySelector('figcaption')?.textContent?.trim() || el.querySelector('img')?.getAttribute('alt') || ''
          }
          return el.getAttribute('alt') || ''
        }
      }
    }
  },

  parseHTML() {
    return [
      {
        tag: 'figure.myflo-figure',
        getAttrs: (el) => {
          const img = el.querySelector('img')
          if (!img) return false
          const caption = el.querySelector('figcaption')?.textContent?.trim() || img.getAttribute('alt') || ''
          return {
            src: img.getAttribute('src'),
            alt: caption,
            title: img.getAttribute('title'),
            caption
          }
        }
      },
      {
        tag: 'img[src]',
        getAttrs: (el) => {
          if (el.closest('figure.myflo-figure')) return false
          const alt = el.getAttribute('alt') || ''
          return {
            src: el.getAttribute('src'),
            alt,
            title: el.getAttribute('title'),
            caption: alt
          }
        }
      }
    ]
  },

  renderHTML({ HTMLAttributes }) {
    const caption = (HTMLAttributes.caption || HTMLAttributes.alt || '').trim()
    const { caption: _omit, ...imgAttrs } = HTMLAttributes
    imgAttrs.alt = caption
    if (caption) {
      return [
        'figure',
        { class: 'myflo-figure' },
        ['img', mergeAttributes(this.options.HTMLAttributes, imgAttrs)],
        ['figcaption', {}, caption]
      ]
    }
    return ['img', mergeAttributes(this.options.HTMLAttributes, imgAttrs)]
  }
})

const mdParser = new MarkdownIt({ html: true, linkify: true, breaks: false })

const CALLOUT_START_RE = /^\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\]\s*(.*)$/i

function preprocessMarkdown(mdText, forPreview = false) {
  const lines = String(mdText || '').split(/\r?\n/)
  const out = []
  let i = 0
  let inFence = false
  let fenceLang = ''

  while (i < lines.length) {
    const line = lines[i]
    const trimmed = line.trim()

    if (trimmed.startsWith('```')) {
      if (!inFence) {
        inFence = true
        fenceLang = trimmed.slice(3).trim().toLowerCase()
        if (forPreview && fenceLang === 'mermaid') {
          out.push('<pre class="mermaid">')
          i += 1
          continue
        }
      } else {
        inFence = false
        if (forPreview && fenceLang === 'mermaid') {
          out.push('</pre>')
          fenceLang = ''
          i += 1
          continue
        }
        fenceLang = ''
      }
      out.push(line)
      i += 1
      continue
    }

    if (inFence) {
      if (forPreview && fenceLang === 'mermaid') {
        out.push(line.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;'))
      } else {
        out.push(line)
      }
      i += 1
      continue
    }

    if (line.trimStart().startsWith('>')) {
      const bqLines = []
      while (i < lines.length && lines[i].trimStart().startsWith('>')) {
        let content = lines[i].trimStart().slice(1)
        if (content.startsWith(' ')) content = content.slice(1)
        bqLines.push(content)
        i += 1
      }
      const match = bqLines.length > 0 ? CALLOUT_START_RE.exec(bqLines[0].trim()) : null
      if (match) {
        let kind = match[1].toLowerCase()
        if (kind === 'caution') kind = 'warning'
        const firstRest = match[2].trim()
        const bodyLines = (firstRest ? [firstRest] : []).concat(bqLines.slice(1))
        const innerHtml = mdParser.render(bodyLines.join('\n').trim())
        if (forPreview) {
          const label = kind.charAt(0).toUpperCase() + kind.slice(1)
          out.push(
            `<div class="myflo-callout myflo-callout-${kind}" data-callout="${kind}">` +
              `<div class="myflo-callout-title">${label}</div>` +
              `<div class="myflo-callout-body">${innerHtml}</div>` +
            `</div>`
          )
        } else {
          out.push(`<div class="myflo-callout myflo-callout-${kind}" data-callout="${kind}">${innerHtml}</div>`)
        }
      } else {
        bqLines.forEach((bl) => out.push(`> ${bl}`))
      }
      continue
    }

    out.push(line)
    i += 1
  }

  return out.join('\n')
}

function upgradeTaskListsInHtml(html, disabled = false) {
  if (typeof document === 'undefined') return html
  const doc = new DOMParser().parseFromString(`<div>${html}</div>`, 'text/html')
  const root = doc.body.firstElementChild
  if (!root) return html

  root.querySelectorAll('ul').forEach((ul) => {
    const items = Array.from(ul.children).filter((el) => el.tagName === 'LI')
    if (!items.length) return
    const taskMatches = items.map((li) => {
      const target = li.firstElementChild?.tagName === 'P' ? li.firstElementChild : li
      const m = /^\s*\[( |x|X)\]\s+([\s\S]*)$/.exec(target.innerHTML)
      return { li, target, m }
    })
    if (!taskMatches.every((item) => item.m)) return

    ul.setAttribute('data-type', 'taskList')
    taskMatches.forEach(({ li, target, m }) => {
      const checked = m[1].toLowerCase() === 'x'
      li.setAttribute('data-type', 'taskItem')
      li.setAttribute('data-checked', checked ? 'true' : 'false')
      target.innerHTML = m[2]
      const label = doc.createElement('label')
      const cb = doc.createElement('input')
      cb.type = 'checkbox'
      if (checked) cb.checked = true
      if (disabled) cb.disabled = true
      label.appendChild(cb)
      const bodyWrap = doc.createElement('div')
      while (li.firstChild) {
        bodyWrap.appendChild(li.firstChild)
      }
      li.appendChild(label)
      li.appendChild(bodyWrap)
    })
  })

  return root.innerHTML
}

export function markdownToEditorHtml(mdText) {
  const html = mdParser.render(preprocessMarkdown(mdText, false))
  return upgradeTaskListsInHtml(html, false)
}

export function markdownToPreviewHtml(mdText) {
  const html = mdParser.render(preprocessMarkdown(mdText, true))
  const withTasks = upgradeTaskListsInHtml(html, true)
  if (typeof document === 'undefined') return withTasks

  const doc = new DOMParser().parseFromString(`<div>${withTasks}</div>`, 'text/html')
  const root = doc.body.firstElementChild
  if (!root) return withTasks

  root.querySelectorAll('h1, h2, h3, h4').forEach((h) => {
    if (!h.id) {
      h.id = h.textContent
        .toLowerCase()
        .trim()
        .replace(/[^a-z0-9\s-]/g, '')
        .replace(/[\s_-]+/g, '-')
    }
  })

  root.querySelectorAll('img').forEach((img) => {
    const alt = (img.getAttribute('alt') || '').trim()
    const parent = img.parentElement
    if (alt && parent && parent.tagName === 'P' && parent.childNodes.length === 1) {
      const fig = doc.createElement('figure')
      fig.className = 'myflo-figure'
      fig.appendChild(img.cloneNode(true))
      const cap = doc.createElement('figcaption')
      cap.textContent = alt
      fig.appendChild(cap)
      parent.replaceWith(fig)
    }
  })

  return root.innerHTML
}

const turndown = new TurndownService({ headingStyle: 'atx', codeBlockStyle: 'fenced', bulletListMarker: '-' })
turndown.use(gfm)

turndown.addRule('myfloCallout', {
  filter: (node) => node.nodeName === 'DIV' && node.hasAttribute('data-callout'),
  replacement: (content, node) => {
    const kind = (node.getAttribute('data-callout') || 'tip').toUpperCase()
    const lines = content
      .trim()
      .split('\n')
      .map((line) => (line.trim() ? `> ${line}` : '>'))
    return `\n\n> [!${kind}]\n${lines.join('\n')}\n\n`
  }
})

turndown.addRule('myfloFigure', {
  filter: (node) => node.nodeName === 'FIGURE',
  replacement: (_content, node) => {
    const img = node.querySelector('img')
    if (!img) return ''
    const src = img.getAttribute('src') || ''
    const cap = node.querySelector('figcaption')?.textContent?.trim() || img.getAttribute('alt') || ''
    return `\n\n![${cap}](${src})\n\n`
  }
})

turndown.addRule('tiptapTaskItem', {
  filter: (node) => node.nodeName === 'LI' && node.getAttribute('data-type') === 'taskItem',
  replacement: (content, node) => {
    const checked = node.getAttribute('data-checked') === 'true'
    const clean = content
      .replace(/^\n+/, '')
      .replace(/\n+$/, '')
      .replace(/\n/gm, '\n  ')
    return `- [${checked ? 'x' : ' '}] ${clean}\n`
  }
})

turndown.addRule('highlightMark', {
  filter: 'mark',
  // Gene - Dec, 16, 2026: Keep <mark> HTML tags so backend markdown_utils renders highlights cleanly
  // replacement: (content) => `==${content}==`
  replacement: (content) => `<mark>${content}</mark>`
})

turndown.addRule('underlineTag', {
  filter: 'u',
  replacement: (content) => `<u>${content}</u>`
})

export function editorHtmlToMarkdown(html) {
  return turndown.turndown(html || '')
}
