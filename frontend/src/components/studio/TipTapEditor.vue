<!-- Gene - Dec 12, 2026: Hybrid TipTap Visual WYSIWYG + Markdown source editor with screenshot upload/paste -->
<template>
  <div class="rounded-2xl border border-[#DCEAE2] bg-white overflow-hidden dark:border-[#1E332B] dark:bg-[#121F1A]">
    <!-- Toolbar -->
    <div class="flex flex-wrap items-center justify-between gap-2 border-b border-[#E2EDE7] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0F1B17]">
      <div class="flex flex-wrap items-center gap-1" v-if="mode === 'visual' && editor">
        <button type="button" @click="editor.chain().focus().toggleHeading({ level: 2 }).run()" :class="btnCls(editor.isActive('heading', { level: 2 }))">H2</button>
        <button type="button" @click="editor.chain().focus().toggleHeading({ level: 3 }).run()" :class="btnCls(editor.isActive('heading', { level: 3 }))">H3</button>
        <button type="button" @click="editor.chain().focus().toggleBold().run()" :class="btnCls(editor.isActive('bold'))">B</button>
        <button type="button" @click="editor.chain().focus().toggleItalic().run()" :class="btnCls(editor.isActive('italic'))">I</button>
        <button type="button" @click="editor.chain().focus().toggleBulletList().run()" :class="btnCls(editor.isActive('bulletList'))">• List</button>
        <button type="button" @click="editor.chain().focus().toggleOrderedList().run()" :class="btnCls(editor.isActive('orderedList'))">1. List</button>
        <button type="button" @click="editor.chain().focus().toggleBlockquote().run()" :class="btnCls(editor.isActive('blockquote'))">Quote</button>
        <button type="button" @click="editor.chain().focus().toggleCodeBlock().run()" :class="btnCls(editor.isActive('codeBlock'))">Code</button>
        <button type="button" @click="editor.chain().focus().insertTable({ rows: 3, cols: 3, withHeaderRow: true }).run()" :class="btnCls(false)">Table</button>
        <button type="button" @click="triggerImagePick" :class="btnCls(false)">+ Image</button>
        <input ref="fileInputRef" type="file" accept="image/*" class="hidden" @change="handleFilePick" />
      </div>
      <div v-else class="text-xs font-medium text-[#4B6359]">
        Markdown Source Mode (supports GFM tables, Mermaid ` ```mermaid `, &amp; `> [!TIP]` callouts)
      </div>

      <div class="flex items-center rounded-lg border border-[#DCEAE2] bg-white p-0.5 text-xs dark:border-[#1E332B] dark:bg-[#121F1A]">
        <button
          type="button"
          @click="switchMode('visual')"
          class="rounded-md px-2.5 py-1 font-semibold transition"
          :class="mode === 'visual' ? 'bg-[#0A8F5C] text-white' : 'text-[#4B6359]'"
        >
          Visual
        </button>
        <button
          type="button"
          @click="switchMode('markdown')"
          class="rounded-md px-2.5 py-1 font-semibold transition"
          :class="mode === 'markdown' ? 'bg-[#0A8F5C] text-white' : 'text-[#4B6359]'"
        >
          Markdown
        </button>
      </div>
    </div>

    <!-- Visual TipTap Surface -->
    <div v-show="mode === 'visual'" class="p-5 prose prose-slate max-w-none dark:prose-invert">
      <EditorContent :editor="editor" />
    </div>

    <!-- Raw Markdown Source Surface -->
    <div v-show="mode === 'markdown'">
      <textarea
        v-model="rawMarkdown"
        @input="$emit('update:modelValue', rawMarkdown)"
        rows="22"
        class="w-full resize-y bg-[#0F1B17] p-5 font-mono text-xs leading-relaxed text-[#E2EDE7] focus:outline-none"
      ></textarea>
    </div>
  </div>
</template>

<script setup>
// Gene - Dec 12, 2026: Bidirectional Markdown <-> TipTap WYSIWYG sync and pasted image upload
import ImageExt from '@tiptap/extension-image'
import LinkExt from '@tiptap/extension-link'
import Placeholder from '@tiptap/extension-placeholder'
import Table from '@tiptap/extension-table'
import TableCell from '@tiptap/extension-table-cell'
import TableHeader from '@tiptap/extension-table-header'
import TableRow from '@tiptap/extension-table-row'
import StarterKit from '@tiptap/starter-kit'
import { EditorContent, useEditor } from '@tiptap/vue-3'
import MarkdownIt from 'markdown-it'
import TurndownService from 'turndown'
import { gfm } from 'turndown-plugin-gfm'
import { onBeforeUnmount, ref, watch } from 'vue'
import { apiRequest } from '@/services/api'
import { useUiStore } from '@/stores/ui'

const props = defineProps({
  modelValue: { type: String, default: '' }
})
const emit = defineEmits(['update:modelValue'])

const ui = useUiStore()
const mode = ref('visual')
const rawMarkdown = ref(props.modelValue || '')
const fileInputRef = ref(null)
let internalUpdate = false

const mdParser = new MarkdownIt({ html: true, linkify: true, breaks: false })
const turndown = new TurndownService({ headingStyle: 'atx', codeBlockStyle: 'fenced' })
turndown.use(gfm)

function btnCls(active) {
  return [
    'rounded-md px-2 py-1 text-xs font-semibold transition',
    active
      ? 'bg-[#0A8F5C] text-white'
      : 'text-[#10221B] hover:bg-[#D4EFE0] dark:text-[#EDF5F0] dark:hover:bg-[#1E332B]'
  ].join(' ')
}

async function uploadImageFile(file) {
  const fd = new FormData()
  fd.append('file', file)
  const res = await apiRequest('/api/v1/media/upload', { method: 'POST', body: fd, isFormData: true })
  return res.url
}

const editor = useEditor({
  content: mdParser.render(props.modelValue || ''),
  extensions: [
    StarterKit,
    ImageExt,
    LinkExt.configure({ openOnClick: false }),
    Table.configure({ resizable: true }),
    TableRow,
    TableHeader,
    TableCell,
    Placeholder.configure({ placeholder: 'Write or paste your guide here — drop screenshots directly into the editor...' })
  ],
  editorProps: {
    handlePaste(view, event) {
      const items = event.clipboardData?.items || []
      for (const item of items) {
        if (item.type.startsWith('image/')) {
          event.preventDefault()
          const file = item.getAsFile()
          if (file) {
            uploadImageFile(file)
              .then((url) => editor.value?.chain().focus().setImage({ src: url }).run())
              .catch((e) => ui.notify(e.message, 'error'))
          }
          return true
        }
      }
      return false
    },
    handleDrop(view, event) {
      const files = event.dataTransfer?.files || []
      const imgFile = Array.from(files).find((f) => f.type.startsWith('image/'))
      if (imgFile) {
        event.preventDefault()
        uploadImageFile(imgFile)
          .then((url) => editor.value?.chain().focus().setImage({ src: url }).run())
          .catch((e) => ui.notify(e.message, 'error'))
        return true
      }
      return false
    }
  },
  onUpdate({ editor: ed }) {
    if (mode.value !== 'visual') return
    internalUpdate = true
    const mdOut = turndown.turndown(ed.getHTML())
    rawMarkdown.value = mdOut
    emit('update:modelValue', mdOut)
    setTimeout(() => { internalUpdate = false }, 0)
  }
})

function switchMode(nextMode) {
  if (nextMode === mode.value) return
  if (nextMode === 'markdown') {
    if (editor.value) {
      rawMarkdown.value = turndown.turndown(editor.value.getHTML())
      emit('update:modelValue', rawMarkdown.value)
    }
  } else if (editor.value) {
    internalUpdate = true
    editor.value.commands.setContent(mdParser.render(rawMarkdown.value || ''), false)
    internalUpdate = false
  }
  mode.value = nextMode
}

function triggerImagePick() {
  fileInputRef.value?.click()
}

async function handleFilePick(e) {
  const file = e.target.files?.[0]
  if (!file) return
  try {
    const url = await uploadImageFile(file)
    editor.value?.chain().focus().setImage({ src: url, alt: file.name }).run()
    ui.notify('Screenshot uploaded and optimized')
  } catch (err) {
    ui.notify(err.message, 'error')
  } finally {
    e.target.value = ''
  }
}

watch(() => props.modelValue, (val) => {
  if (internalUpdate) return
  rawMarkdown.value = val || ''
  if (mode.value === 'visual' && editor.value) {
    editor.value.commands.setContent(mdParser.render(val || ''), false)
  }
})

onBeforeUnmount(() => {
  editor.value?.destroy()
})
</script>
