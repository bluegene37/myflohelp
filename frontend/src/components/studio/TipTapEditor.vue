<!-- Gene - Dec 12, 2026: Hybrid TipTap Visual WYSIWYG + Markdown source editor with screenshot upload/paste -->
<!-- Gene - Dec, 16, 2026: Upgraded to Notion-style studio with slash commands, bubble menu, callouts, checklists, Mermaid, snippets, and split preview -->
<template>
  <div
    :class="fullscreen
      ? 'fixed inset-0 z-[70] flex flex-col bg-white dark:bg-[#121F1A]'
      : 'rounded-2xl border border-[#DCEAE2] bg-white overflow-hidden dark:border-[#1E332B] dark:bg-[#121F1A]'"
  >
    <!-- Primary Toolbar -->
    <div class="flex flex-wrap items-center justify-between gap-2 border-b border-[#E2EDE7] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0F1B17]">
      <div class="flex flex-wrap items-center gap-1" v-if="mode !== 'markdown' && editor">
        <!-- History -->
        <button type="button" @click="editor.chain().focus().undo().run()" :disabled="!editor.can().undo()" title="Undo" :class="iconBtnCls(false)">
          <Undo2 class="h-3.5 w-3.5" />
        </button>
        <button type="button" @click="editor.chain().focus().redo().run()" :disabled="!editor.can().redo()" title="Redo" :class="iconBtnCls(false)">
          <Redo2 class="h-3.5 w-3.5" />
        </button>
        <span class="mx-0.5 h-4 w-px bg-[#DCEAE2] dark:bg-[#1E332B]"></span>

        <!-- Heading Selector -->
        <select
          :value="currentBlockType"
          @change="applyBlockType($event.target.value)"
          aria-label="Text block style"
          class="rounded-md border border-[#DCEAE2] bg-white px-2 py-1 text-xs font-semibold text-[#10221B] focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#EDF5F0]"
        >
          <option value="p">Paragraph</option>
          <option value="h2">Heading 2</option>
          <option value="h3">Heading 3</option>
          <option value="h4">Heading 4</option>
        </select>

        <!-- Inline Formatting -->
        <button type="button" @click="editor.chain().focus().toggleBold().run()" title="Bold" aria-label="Bold" :aria-pressed="editor.isActive('bold')" :class="iconBtnCls(editor.isActive('bold'))">
          <Bold class="h-3.5 w-3.5" />
        </button>
        <button type="button" @click="editor.chain().focus().toggleItalic().run()" title="Italic" aria-label="Italic" :aria-pressed="editor.isActive('italic')" :class="iconBtnCls(editor.isActive('italic'))">
          <Italic class="h-3.5 w-3.5" />
        </button>
        <button type="button" @click="editor.chain().focus().toggleUnderline().run()" title="Underline" aria-label="Underline" :aria-pressed="editor.isActive('underline')" :class="iconBtnCls(editor.isActive('underline'))">
          <UnderlineIcon class="h-3.5 w-3.5" />
        </button>
        <button type="button" @click="editor.chain().focus().toggleStrike().run()" title="Strikethrough" aria-label="Strikethrough" :aria-pressed="editor.isActive('strike')" :class="iconBtnCls(editor.isActive('strike'))">
          <Strikethrough class="h-3.5 w-3.5" />
        </button>
        <button type="button" @click="editor.chain().focus().toggleCode().run()" title="Inline code" aria-label="Inline code" :aria-pressed="editor.isActive('code')" :class="iconBtnCls(editor.isActive('code'))">
          <Code class="h-3.5 w-3.5" />
        </button>
        <button type="button" @click="editor.chain().focus().toggleHighlight().run()" title="Highlight" aria-label="Highlight" :aria-pressed="editor.isActive('highlight')" :class="iconBtnCls(editor.isActive('highlight'))">
          <Highlighter class="h-3.5 w-3.5" />
        </button>

        <!-- Link Popover Trigger -->
        <div class="relative" ref="linkPopoverRef">
          <button type="button" @click="openLinkPopover" title="Add or edit link" :class="iconBtnCls(editor.isActive('link'))">
            <Link2 class="h-3.5 w-3.5" />
          </button>
          <div
            v-if="showLinkPopover"
            class="absolute left-0 top-full z-40 mt-1.5 flex w-72 items-center gap-1.5 rounded-xl border border-[#DCEAE2] bg-white p-2 shadow-xl dark:border-[#1E332B] dark:bg-[#121F1A]"
          >
            <input
              v-model="linkUrl"
              type="url"
              placeholder="https://... or /docs/..."
              @keydown.enter.prevent="applyLink"
              class="flex-1 rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2 py-1 text-xs focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#0B1411]"
            />
            <button type="button" @click="applyLink" class="myflo-btn-primary !px-2.5 !py-1 !text-[11px]">Set</button>
            <button v-if="editor.isActive('link')" type="button" @click="removeLink" class="text-xs text-red-600 px-1">Unlink</button>
          </div>
        </div>

        <span class="mx-0.5 h-4 w-px bg-[#DCEAE2] dark:bg-[#1E332B]"></span>

        <!-- Lists -->
        <button type="button" @click="editor.chain().focus().toggleBulletList().run()" title="Bullet list" aria-label="Bullet list" :aria-pressed="editor.isActive('bulletList')" :class="iconBtnCls(editor.isActive('bulletList'))">
          <List class="h-3.5 w-3.5" />
        </button>
        <button type="button" @click="editor.chain().focus().toggleOrderedList().run()" title="Numbered list" aria-label="Numbered list" :aria-pressed="editor.isActive('orderedList')" :class="iconBtnCls(editor.isActive('orderedList'))">
          <ListOrdered class="h-3.5 w-3.5" />
        </button>
        <button type="button" @click="editor.chain().focus().toggleTaskList().run()" title="Checklist" aria-label="Checklist" :aria-pressed="editor.isActive('taskList')" :class="iconBtnCls(editor.isActive('taskList'))">
          <ListTodo class="h-3.5 w-3.5" />
        </button>

        <!-- Callout Dropdown -->
        <div class="relative" ref="calloutMenuRef">
          <button
            type="button"
            @click="showCalloutMenu = !showCalloutMenu"
            title="Insert callout box"
            :class="iconBtnCls(editor.isActive('callout'))"
          >
            <MessageSquareQuote class="h-3.5 w-3.5" />
            <span class="hidden sm:inline">Callout</span>
          </button>
          <div
            v-if="showCalloutMenu"
            class="absolute left-0 top-full z-40 mt-1.5 w-44 rounded-xl border border-[#DCEAE2] bg-white p-1.5 shadow-xl text-xs dark:border-[#1E332B] dark:bg-[#121F1A]"
          >
            <button
              v-for="k in CALLOUT_KINDS"
              :key="k.kind"
              type="button"
              @click="insertCallout(k.kind)"
              class="flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-left hover:bg-[#ECF7F1] dark:hover:bg-[#172821]"
            >
              <span class="h-2 w-2 rounded-full" :class="k.dot"></span>
              <span class="font-semibold">{{ k.label }}</span>
            </button>
            <button
              v-if="editor.isActive('callout')"
              type="button"
              @click="removeCallout"
              class="mt-1 flex w-full items-center gap-2 border-t border-[#E2EDE7] px-2.5 pt-2 pb-1 text-left font-semibold text-red-600 hover:bg-red-50 dark:border-[#1E332B] dark:hover:bg-red-950/30"
            >
              Remove Callout
            </button>
          </div>
        </div>

        <button type="button" @click="editor.chain().focus().toggleCodeBlock().run()" title="Code block" :class="iconBtnCls(editor.isActive('codeBlock'))">
          <SquareCode class="h-3.5 w-3.5" />
        </button>
        <!-- Gene - Dec, 17, 2026: Open visual workflow, chart, and diagram builder modal -->
        <!--
        <button type="button" @click="insertMermaidBlock" title="Insert Mermaid diagram" :class="iconBtnCls(false)">
          <GitBranch class="h-3.5 w-3.5" />
          <span class="hidden md:inline">Diagram</span>
        </button>
        -->
        <button type="button" @click="openNewDiagram('workflow')" title="Insert visual workflow, chart, or diagram" :class="iconBtnCls(editor.isActive('diagramBlock'))">
          <Workflow class="h-3.5 w-3.5 text-[#0A8F5C]" />
          <span class="hidden md:inline">Workflow</span>
        </button>
        <button type="button" @click="editor.chain().focus().insertTable({ rows: 3, cols: 3, withHeaderRow: true }).run()" title="Insert table" :class="iconBtnCls(editor.isActive('table'))">
          <TableIcon class="h-3.5 w-3.5" />
        </button>

        <!-- Media Upload & Library -->
        <button type="button" @click="triggerImagePick" title="Upload screenshot" :class="iconBtnCls(false)">
          <ImagePlus class="h-3.5 w-3.5" />
        </button>
        <button type="button" @click="showMediaLibrary = true" title="Browse Media Library" :class="iconBtnCls(false)">
          <Images class="h-3.5 w-3.5" />
          <span class="hidden md:inline">Media</span>
        </button>
        <input ref="fileInputRef" type="file" accept="image/*" class="hidden" @change="handleFilePick" />

        <!-- Insert Reusable Snippet -->
        <div class="relative" ref="snippetMenuRef">
          <button
            type="button"
            @click="toggleSnippetMenu"
            title="Insert reusable snippet"
            :class="iconBtnCls(false)"
          >
            <LayoutTemplate class="h-3.5 w-3.5 text-[#0A8F5C]" />
            <span class="hidden sm:inline">Snippet</span>
          </button>
          <div
            v-if="showSnippetMenu"
            class="absolute left-0 top-full z-40 mt-1.5 w-64 max-h-72 overflow-y-auto rounded-xl border border-[#DCEAE2] bg-white p-1.5 shadow-xl text-xs dark:border-[#1E332B] dark:bg-[#121F1A]"
          >
            <div class="px-2 py-1 text-[10px] font-bold uppercase tracking-wider text-[#4B6359]">Reusable Snippets</div>
            <div v-if="snippets.length === 0" class="px-2 py-3 text-[#4B6359]">No snippets available yet.</div>
            <button
              v-for="s in snippets"
              :key="s.id"
              type="button"
              @click="insertSnippet(s)"
              class="block w-full rounded-lg px-2.5 py-1.5 text-left hover:bg-[#ECF7F1] dark:hover:bg-[#172821]"
            >
              <div class="font-semibold text-[#10221B] dark:text-[#EDF5F0]">{{ s.name }}</div>
              <div class="truncate text-[11px] text-[#4B6359] dark:text-[#98B3A7]">{{ s.description }}</div>
            </button>
          </div>
        </div>
      </div>

      <div v-else class="text-xs font-medium text-[#4B6359] dark:text-[#98B3A7]">
        Markdown Mode (GFM tables, <code class="font-mono">```mermaid</code>, &amp; <code class="font-mono">&gt; [!TIP]</code>)
      </div>

      <div class="flex items-center gap-1.5">
        <div class="flex items-center rounded-lg border border-[#DCEAE2] bg-white p-0.5 text-xs dark:border-[#1E332B] dark:bg-[#121F1A]">
          <button
            type="button"
            @click="switchMode('visual')"
            class="rounded-md px-2.5 py-1 font-semibold transition"
            :class="mode === 'visual' ? 'bg-[#0A8F5C] text-white' : 'text-[#4B6359] dark:text-[#98B3A7]'"
          >
            Visual
          </button>
          <button
            type="button"
            @click="switchMode('split')"
            class="hidden md:inline-block rounded-md px-2.5 py-1 font-semibold transition"
            :class="mode === 'split' ? 'bg-[#0A8F5C] text-white' : 'text-[#4B6359] dark:text-[#98B3A7]'"
          >
            Split Preview
          </button>
          <button
            type="button"
            @click="switchMode('markdown')"
            class="rounded-md px-2.5 py-1 font-semibold transition"
            :class="mode === 'markdown' ? 'bg-[#0A8F5C] text-white' : 'text-[#4B6359] dark:text-[#98B3A7]'"
          >
            Markdown
          </button>
        </div>
        <button
          type="button"
          @click="fullscreen = !fullscreen"
          :title="fullscreen ? 'Exit fullscreen' : 'Fullscreen editor'"
          :class="iconBtnCls(fullscreen)"
        >
          <Minimize2 v-if="fullscreen" class="h-3.5 w-3.5" />
          <Maximize2 v-else class="h-3.5 w-3.5" />
        </button>
      </div>
    </div>

    <!-- Contextual Table Bar -->
    <div
      v-if="mode !== 'markdown' && editor && editor.isActive('table')"
      class="flex flex-wrap items-center gap-1.5 border-b border-[#E2EDE7] bg-[#ECF7F1]/70 px-3 py-1.5 text-[11px] dark:border-[#1E332B] dark:bg-[#173026]"
    >
      <span class="font-bold text-[#077349] dark:text-[#52B667] mr-1">Table:</span>
      <button type="button" @click="editor.chain().focus().addRowAfter().run()" class="rounded bg-white px-2 py-0.5 font-medium border border-[#DCEAE2] hover:bg-[#ECF7F1] dark:bg-[#121F1A] dark:border-[#1E332B]">+ Row</button>
      <button type="button" @click="editor.chain().focus().deleteRow().run()" class="rounded bg-white px-2 py-0.5 font-medium border border-[#DCEAE2] hover:bg-[#ECF7F1] dark:bg-[#121F1A] dark:border-[#1E332B]">- Row</button>
      <button type="button" @click="editor.chain().focus().addColumnAfter().run()" class="rounded bg-white px-2 py-0.5 font-medium border border-[#DCEAE2] hover:bg-[#ECF7F1] dark:bg-[#121F1A] dark:border-[#1E332B]">+ Col</button>
      <button type="button" @click="editor.chain().focus().deleteColumn().run()" class="rounded bg-white px-2 py-0.5 font-medium border border-[#DCEAE2] hover:bg-[#ECF7F1] dark:bg-[#121F1A] dark:border-[#1E332B]">- Col</button>
      <button type="button" @click="editor.chain().focus().deleteTable().run()" class="rounded bg-red-50 px-2 py-0.5 font-semibold text-red-700 border border-red-200 hover:bg-red-100 dark:bg-red-950/50 dark:border-red-900 dark:text-red-300">Delete Table</button>
    </div>

    <!-- Contextual Selected Image Caption Bar -->
    <div
      v-if="mode !== 'markdown' && editor && editor.isActive('image')"
      class="flex flex-wrap items-center gap-2 border-b border-[#E2EDE7] bg-[#ECF7F1]/70 px-3 py-1.5 text-xs dark:border-[#1E332B] dark:bg-[#173026]"
    >
      <span class="font-bold text-[#077349] dark:text-[#52B667]">Screenshot Caption:</span>
      <input
        v-model="selectedImageCaption"
        @keydown.enter.prevent="updateImageCaption"
        type="text"
        placeholder="e.g. Figure 1: Job Scheduler filter screen"
        class="flex-1 min-w-[220px] rounded-lg border border-[#DCEAE2] bg-white px-2.5 py-1 text-xs focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#0B1411]"
      />
      <button type="button" @click="updateImageCaption" class="myflo-btn-primary !px-2.5 !py-1 !text-[11px]">Apply Caption</button>
    </div>

    <!-- Editor + Optional Split Live Preview -->
    <div
      :class="[
        fullscreen ? 'flex-1 overflow-hidden' : '',
        mode === 'split' ? 'grid grid-cols-1 lg:grid-cols-2 divide-y lg:divide-y-0 lg:divide-x divide-[#E2EDE7] dark:divide-[#1E332B]' : ''
      ]"
    >
      <!-- Visual / TipTap Pane -->
      <div
        v-show="mode !== 'markdown'"
        class="relative overflow-y-auto p-5 prose prose-slate max-w-none dark:prose-invert"
        :class="fullscreen ? 'h-full' : 'max-h-[68vh]'"
      >
        <BubbleMenu
          v-if="editor"
          :editor="editor"
          :should-show="shouldShowBubble"
          :tippy-options="{ duration: 100 }"
          class="flex items-center gap-0.5 rounded-xl border border-[#DCEAE2] bg-white p-1 shadow-xl dark:border-[#1E332B] dark:bg-[#121F1A]"
        >
          <button type="button" aria-label="Bold" title="Bold" :aria-pressed="editor.isActive('bold')" @click="editor.chain().focus().toggleBold().run()" :class="iconBtnCls(editor.isActive('bold'))"><Bold class="h-3.5 w-3.5" /></button>
          <button type="button" aria-label="Italic" title="Italic" :aria-pressed="editor.isActive('italic')" @click="editor.chain().focus().toggleItalic().run()" :class="iconBtnCls(editor.isActive('italic'))"><Italic class="h-3.5 w-3.5" /></button>
          <button type="button" aria-label="Underline" title="Underline" :aria-pressed="editor.isActive('underline')" @click="editor.chain().focus().toggleUnderline().run()" :class="iconBtnCls(editor.isActive('underline'))"><UnderlineIcon class="h-3.5 w-3.5" /></button>
          <button type="button" aria-label="Strikethrough" title="Strikethrough" :aria-pressed="editor.isActive('strike')" @click="editor.chain().focus().toggleStrike().run()" :class="iconBtnCls(editor.isActive('strike'))"><Strikethrough class="h-3.5 w-3.5" /></button>
          <button type="button" aria-label="Inline code" title="Inline code" :aria-pressed="editor.isActive('code')" @click="editor.chain().focus().toggleCode().run()" :class="iconBtnCls(editor.isActive('code'))"><Code class="h-3.5 w-3.5" /></button>
          <button type="button" aria-label="Highlight" title="Highlight" :aria-pressed="editor.isActive('highlight')" @click="editor.chain().focus().toggleHighlight().run()" :class="iconBtnCls(editor.isActive('highlight'))"><Highlighter class="h-3.5 w-3.5" /></button>
          <button type="button" aria-label="Link" title="Link" :aria-pressed="editor.isActive('link')" @click="openLinkPopover" :class="iconBtnCls(editor.isActive('link'))"><Link2 class="h-3.5 w-3.5" /></button>
        </BubbleMenu>

        <EditorContent :editor="editor" />
        <div class="mt-3 text-[11px] text-[#7B9288]">
          Tip: Type <kbd class="rounded border border-[#DCEAE2] px-1 font-mono dark:border-[#1E332B]">/</kbd> on a new line for headings, callouts, checklists, tables, Mermaid diagrams, or snippets.
        </div>
      </div>

      <!-- Live Reader Preview Pane (Split Mode) -->
      <div
        v-if="mode === 'split'"
        class="overflow-y-auto bg-[#F6FAF8]/50 p-5 dark:bg-[#0B1411]"
        :class="fullscreen ? 'h-full' : 'max-h-[68vh]'"
      >
        <div class="mb-3 flex items-center justify-between border-b border-[#E2EDE7] pb-2 text-[11px] font-bold uppercase tracking-wider text-[#0A8F5C] dark:border-[#1E332B]">
          <span>Live Reader Preview</span>
          <span>{{ wordCount }} words</span>
        </div>
        <ArticleRenderer :html="previewHtml" />
      </div>

      <!-- Raw Markdown Source Pane -->
      <div v-show="mode === 'markdown'" :class="fullscreen ? 'h-full' : ''">
        <textarea
          v-model="rawMarkdown"
          @input="handleMarkdownInput"
          rows="24"
          class="w-full h-full min-h-[460px] resize-y bg-[#0F1B17] p-5 font-mono text-xs leading-relaxed text-[#E2EDE7] focus:outline-none"
        ></textarea>
      </div>
    </div>

    <!-- Slash Command Palette -->
    <Teleport to="body">
      <div
        v-if="slashOpen && filteredSlashItems.length > 0"
        :style="{ top: `${slashPos.top}px`, left: `${slashPos.left}px` }"
        class="fixed z-[90] w-72 max-h-80 overflow-y-auto rounded-xl border border-[#DCEAE2] bg-white p-1.5 shadow-2xl dark:border-[#1E332B] dark:bg-[#121F1A]"
      >
        <div class="px-2 py-1 text-[10px] font-bold uppercase tracking-wider text-[#4B6359]">
          Insert Block
        </div>
        <button
          v-for="(item, idx) in filteredSlashItems"
          :key="item.id"
          type="button"
          @mousedown.prevent="runSlashItem(item)"
          class="flex w-full items-center gap-2.5 rounded-lg px-2.5 py-1.5 text-left text-xs transition"
          :class="idx === slashIndex ? 'bg-[#ECF7F1] text-[#0A8F5C] dark:bg-[#173026] dark:text-[#52B667]' : 'hover:bg-[#F6FAF8] dark:hover:bg-[#172821]'"
        >
          <span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-md bg-[#F6FAF8] text-[#0A8F5C] dark:bg-[#0B1411]">
            <component :is="item.icon" class="h-3.5 w-3.5" />
          </span>
          <span class="min-w-0">
            <div class="font-semibold truncate">{{ item.label }}</div>
            <div class="text-[10px] text-[#4B6359] truncate dark:text-[#98B3A7]">{{ item.hint }}</div>
          </span>
        </button>
      </div>
    </Teleport>

    <!-- <MediaLibraryModal
      v-if="showMediaLibrary"
      @close="showMediaLibrary = false"
      @select="insertMediaAsset"
    /> -->
    <!-- Gene - Dec, 19, 2026: prefill media modal upload category from current article -->
    <MediaLibraryModal
      v-if="showMediaLibrary"
      :default-category-id="categoryId"
      @close="showMediaLibrary = false"
      @select="insertMediaAsset"
    />

    <!-- Gene - Dec, 17, 2026: Visual workflow, data chart, and Mermaid diagram builder modal -->
    <WorkflowBuilderModal
      v-if="diagramModalOpen"
      :initial-kind="diagramInitialKind"
      :initial-code="diagramInitialCode"
      :is-edit="editingDiagramPos !== null"
      @close="closeDiagramModal"
      @save="handleDiagramSave"
      @insert-image="handleDiagramInsertImage"
    />
  </div>
</template>

<script setup>
// Gene - Dec 12, 2026: Bidirectional Markdown <-> TipTap WYSIWYG sync and pasted image upload
// Gene - Dec, 16, 2026: Notion-style slash menu, bubble menu, callouts, checklists, snippets, and live split preview
import Highlight from '@tiptap/extension-highlight'
import LinkExt from '@tiptap/extension-link'
import Placeholder from '@tiptap/extension-placeholder'
import Table from '@tiptap/extension-table'
import TableCell from '@tiptap/extension-table-cell'
import TableHeader from '@tiptap/extension-table-header'
import TableRow from '@tiptap/extension-table-row'
import TaskItem from '@tiptap/extension-task-item'
import TaskList from '@tiptap/extension-task-list'
import Underline from '@tiptap/extension-underline'
import StarterKit from '@tiptap/starter-kit'
import { BubbleMenu, EditorContent, useEditor } from '@tiptap/vue-3'
import {
  BarChart3,
  Bold,
  Code,
  GitBranch,
  Heading2,
  Heading3,
  Highlighter,
  ImagePlus,
  Images,
  Italic,
  LayoutTemplate,
  Link2,
  List,
  ListOrdered,
  ListTodo,
  Maximize2,
  MessageSquareQuote,
  Minimize2,
  Minus,
  Redo2,
  SquareCode,
  Strikethrough,
  Table as TableIcon,
  Underline as UnderlineIcon,
  Undo2,
  Workflow
} from 'lucide-vue-next'
import { computed, defineAsyncComponent, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import ArticleRenderer from '@/components/reader/ArticleRenderer.vue'
import MediaLibraryModal from '@/components/studio/MediaLibraryModal.vue'
// Gene - Dec, 17, 2026: Import interactive DiagramBlockNode and lazy-load WorkflowBuilderModal
const WorkflowBuilderModal = defineAsyncComponent(() => import('@/components/studio/WorkflowBuilderModal.vue'))
import {
  CalloutNode,
  CaptionedImage,
  DiagramBlockNode,
  editorHtmlToMarkdown,
  markdownToEditorHtml,
  markdownToPreviewHtml
} from '@/components/studio/tiptapExtensions'
import { apiRequest } from '@/services/api'
import { useUiStore } from '@/stores/ui'

const CALLOUT_KINDS = [
  { kind: 'tip', label: 'Tip Callout', dot: 'bg-[#0A8F5C]' },
  { kind: 'note', label: 'Note Callout', dot: 'bg-emerald-600' },
  { kind: 'important', label: 'Important Callout', dot: 'bg-teal-700' },
  { kind: 'warning', label: 'Warning Callout', dot: 'bg-amber-500' }
]

// const props = defineProps({
//   modelValue: { type: String, default: '' }
// })
// Gene - Dec, 19, 2026: accept current article categoryId for image uploads
const props = defineProps({
  modelValue: { type: String, default: '' },
  categoryId: { type: Number, default: null }
})
const emit = defineEmits(['update:modelValue'])

const ui = useUiStore()
const mode = ref('visual')
const fullscreen = ref(false)
const rawMarkdown = ref(props.modelValue || '')
const fileInputRef = ref(null)
const showMediaLibrary = ref(false)
const showCalloutMenu = ref(false)
const calloutMenuRef = ref(null)
const showSnippetMenu = ref(false)
const snippetMenuRef = ref(null)
const snippets = ref([])
const snippetsLoaded = ref(false)
const showLinkPopover = ref(false)
const linkPopoverRef = ref(null)
const linkUrl = ref('')
const selectedImageCaption = ref('')
// Gene - Dec, 17, 2026: Track modal state for inserting or editing diagram blocks
const diagramModalOpen = ref(false)
const diagramInitialKind = ref('workflow')
const diagramInitialCode = ref('')
const editingDiagramPos = ref(null)

// Slash menu state
const slashOpen = ref(false)
const slashQuery = ref('')
const slashRange = ref({ from: 0, to: 0 })
const slashPos = ref({ top: 120, left: 120 })
const slashIndex = ref(0)

let internalUpdate = false
let syncTimer = null

const previewHtml = computed(() => markdownToPreviewHtml(rawMarkdown.value))
const wordCount = computed(() => {
  const words = (rawMarkdown.value || '').trim().split(/\s+/).filter(Boolean)
  return words.length
})

const currentBlockType = computed(() => {
  if (!editor.value) return 'p'
  if (editor.value.isActive('heading', { level: 2 })) return 'h2'
  if (editor.value.isActive('heading', { level: 3 })) return 'h3'
  if (editor.value.isActive('heading', { level: 4 })) return 'h4'
  return 'p'
})

const slashItems = computed(() => {
  const base = [
    { id: 'h2', label: 'Heading 2', hint: 'Major section heading', icon: Heading2, action: () => editor.value?.chain().focus().toggleHeading({ level: 2 }).run() },
    { id: 'h3', label: 'Heading 3', hint: 'Sub-section heading', icon: Heading3, action: () => editor.value?.chain().focus().toggleHeading({ level: 3 }).run() },
    { id: 'bullet', label: 'Bullet List', hint: 'Unordered list', icon: List, action: () => editor.value?.chain().focus().toggleBulletList().run() },
    { id: 'ordered', label: 'Numbered List', hint: 'Step-by-step numbers', icon: ListOrdered, action: () => editor.value?.chain().focus().toggleOrderedList().run() },
    { id: 'todo', label: 'Task Checklist', hint: 'Interactive checkboxes', icon: ListTodo, action: () => editor.value?.chain().focus().toggleTaskList().run() },
    { id: 'tip', label: 'Tip Callout', hint: 'Green advice callout box', icon: MessageSquareQuote, action: () => insertCallout('tip') },
    { id: 'note', label: 'Note Callout', hint: 'Important note box', icon: MessageSquareQuote, action: () => insertCallout('note') },
    { id: 'warning', label: 'Warning Callout', hint: 'Amber caution box', icon: MessageSquareQuote, action: () => insertCallout('warning') },
    { id: 'table', label: 'Table (3x3)', hint: 'Structured data table', icon: TableIcon, action: () => editor.value?.chain().focus().insertTable({ rows: 3, cols: 3, withHeaderRow: true }).run() },
    { id: 'code', label: 'Code Block', hint: 'Fenced code snippet', icon: SquareCode, action: () => editor.value?.chain().focus().toggleCodeBlock().run() },
    // { id: 'mermaid', label: 'Mermaid Diagram', hint: 'Flowchart or sequence block', icon: GitBranch, action: insertMermaidBlock },
    // Gene - Dec, 17, 2026: Slash commands for visual workflow, data chart, and Mermaid builder
    { id: 'workflow', label: 'Workflow Diagram', hint: 'Visual flowchart with steps, arrows, and colors', icon: Workflow, action: () => openNewDiagram('workflow') },
    { id: 'chart', label: 'Data Chart', hint: 'Bar, line, pie, or doughnut chart', icon: BarChart3, action: () => openNewDiagram('chart') },
    { id: 'mermaid', label: 'Mermaid Diagram', hint: 'Flowchart, sequence, or timeline code', icon: GitBranch, action: () => openNewDiagram('mermaid') },
    { id: 'upload', label: 'Upload Screenshot', hint: 'Pick image file from computer', icon: ImagePlus, action: triggerImagePick },
    { id: 'media', label: 'Media Library', hint: 'Reuse existing uploaded image', icon: Images, action: () => { showMediaLibrary.value = true } },
    { id: 'divider', label: 'Divider Line', hint: 'Horizontal separator', icon: Minus, action: () => editor.value?.chain().focus().setHorizontalRule().run() }
  ]
  const snippetEntries = snippets.value.map((s) => ({
    id: `snip-${s.id}`,
    label: `Snippet: ${s.name}`,
    hint: s.description || 'Reusable block template',
    icon: LayoutTemplate,
    action: () => insertSnippet(s)
  }))
  return [...base, ...snippetEntries]
})

const filteredSlashItems = computed(() => {
  const q = slashQuery.value.trim().toLowerCase()
  if (!q) return slashItems.value
  return slashItems.value.filter((it) => `${it.label} ${it.hint}`.toLowerCase().includes(q))
})

function iconBtnCls(active) {
  return [
    'inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs font-semibold transition disabled:opacity-40',
    active
      ? 'bg-[#0A8F5C] text-white'
      : 'text-[#10221B] hover:bg-[#D4EFE0] dark:text-[#EDF5F0] dark:hover:bg-[#1E332B]'
  ].join(' ')
}

function shouldShowBubble({ editor: ed, state }) {
  return !state.selection.empty && !ed.isActive('image') && !ed.isActive('codeBlock')
}

async function ensureSnippetsLoaded() {
  if (snippetsLoaded.value) return
  try {
    const res = await apiRequest('/api/v1/templates?kind=snippet')
    snippets.value = res.items || []
    snippetsLoaded.value = true
  } catch {
    // Ignore snippet fetch errors
  }
}

async function uploadImageFile(file) {
  const fd = new FormData()
  fd.append('file', file)
  // Gene - Dec, 19, 2026: attach the article category when uploading from the editor
  if (props.categoryId) {
    fd.append('category_id', String(props.categoryId))
  }
  const res = await apiRequest('/api/v1/media/upload', {
    method: 'POST',
    body: fd,
    isFormData: true,
    timeoutMs: 60000
  })
  return res.url
}

function updateSlashMenuState(ed) {
  if (!ed || mode.value === 'markdown') {
    slashOpen.value = false
    return
  }
  const { state, view } = ed
  const { selection } = state
  if (!selection.empty || ed.isActive('codeBlock')) {
    slashOpen.value = false
    return
  }
  const $from = selection.$from
  const textBefore = $from.parent.textBetween(0, $from.parentOffset, undefined, '\ufffc')
  const match = /(?:^|\s)\/([a-z0-9_-]*)$/i.exec(textBefore)
  if (!match) {
    slashOpen.value = false
    return
  }
  const tokenLen = match[1].length + 1
  slashQuery.value = match[1]
  slashRange.value = { from: $from.pos - tokenLen, to: $from.pos }
  slashIndex.value = 0
  const coords = view.coordsAtPos($from.pos)
  const maxLeft = typeof window !== 'undefined' ? window.innerWidth - 300 : coords.left
  const maxTop = typeof window !== 'undefined' ? window.innerHeight - 330 : coords.bottom + 6
  slashPos.value = {
    top: Math.max(12, Math.min(coords.bottom + 6, maxTop)),
    left: Math.max(12, Math.min(coords.left, maxLeft))
  }
  slashOpen.value = true
}

function runSlashItem(item) {
  if (!editor.value) return
  const range = { ...slashRange.value }
  slashOpen.value = false
  editor.value.chain().focus().deleteRange(range).run()
  item.action()
}

function flushPendingSync() {
  if (syncTimer) {
    clearTimeout(syncTimer)
    syncTimer = null
  }
  if (mode.value !== 'markdown' && editor.value) {
    internalUpdate = true
    const mdOut = editorHtmlToMarkdown(editor.value.getHTML())
    rawMarkdown.value = mdOut
    emit('update:modelValue', mdOut)
    setTimeout(() => { internalUpdate = false }, 0)
  } else {
    emit('update:modelValue', rawMarkdown.value)
  }
}

const editor = useEditor({
  content: markdownToEditorHtml(props.modelValue || ''),
  extensions: [
    StarterKit,
    Underline,
    Highlight,
    TaskList,
    TaskItem.configure({ nested: true }),
    CalloutNode,
    CaptionedImage,
    // Gene - Dec, 17, 2026: Register DiagramBlockNode with click-to-edit callback
    DiagramBlockNode.configure({ onEdit: openDiagramEditor }),
    LinkExt.configure({ openOnClick: false }),
    Table.configure({ resizable: true }),
    TableRow,
    TableHeader,
    TableCell,
    Placeholder.configure({ placeholder: 'Write or type / for headings, callouts, diagrams, or templates...' })
  ],
  editorProps: {
    handleKeyDown(_view, event) {
      if (slashOpen.value && filteredSlashItems.value.length > 0) {
        if (event.key === 'ArrowDown') {
          event.preventDefault()
          slashIndex.value = (slashIndex.value + 1) % filteredSlashItems.value.length
          return true
        }
        if (event.key === 'ArrowUp') {
          event.preventDefault()
          slashIndex.value = (slashIndex.value - 1 + filteredSlashItems.value.length) % filteredSlashItems.value.length
          return true
        }
        if (event.key === 'Enter' || event.key === 'Tab') {
          event.preventDefault()
          const chosen = filteredSlashItems.value[slashIndex.value] || filteredSlashItems.value[0]
          if (chosen) runSlashItem(chosen)
          return true
        }
        if (event.key === 'Escape') {
          event.preventDefault()
          slashOpen.value = false
          return true
        }
      }
      return false
    },
    handlePaste(_view, event) {
      const items = event.clipboardData?.items || []
      for (const item of items) {
        if (item.type.startsWith('image/')) {
          event.preventDefault()
          const file = item.getAsFile()
          if (file) {
            uploadImageFile(file)
              .then((url) => editor.value?.chain().focus().setImage({ src: url, alt: file.name, caption: file.name }).run())
              .catch((e) => ui.notify(e.message, 'error'))
          }
          return true
        }
      }
      return false
    },
    handleDrop(_view, event) {
      // Gene - Dec 26, 2026: Upload all dropped image files sequentially instead of dropping after the first image
      const imgFiles = Array.from(event.dataTransfer?.files || []).filter((f) => f.type.startsWith('image/'))
      if (imgFiles.length > 0) {
        event.preventDefault()
        ;(async () => {
          for (const imgFile of imgFiles) {
            try {
              const url = await uploadImageFile(imgFile)
              editor.value?.chain().focus().setImage({ src: url, alt: imgFile.name, caption: imgFile.name }).run()
            } catch (e) {
              ui.notify(e?.message || `Failed to upload ${imgFile.name}`, 'error')
            }
          }
          flushPendingSync()
        })()
        return true
      }
      return false
    }
  },
  onSelectionUpdate({ editor: ed }) {
    updateSlashMenuState(ed)
    if (ed.isActive('image')) {
      const attrs = ed.getAttributes('image')
      selectedImageCaption.value = attrs.caption || attrs.alt || ''
    }
  },
  onUpdate({ editor: ed }) {
    updateSlashMenuState(ed)
    if (mode.value === 'markdown') return
    clearTimeout(syncTimer)
    syncTimer = setTimeout(() => {
      internalUpdate = true
      const mdOut = editorHtmlToMarkdown(ed.getHTML())
      rawMarkdown.value = mdOut
      emit('update:modelValue', mdOut)
      setTimeout(() => { internalUpdate = false }, 0)
    }, 150)
  }
})

function applyBlockType(val) {
  if (!editor.value) return
  const chain = editor.value.chain().focus()
  if (val === 'p') chain.setParagraph().run()
  else chain.toggleHeading({ level: Number(val.slice(1)) }).run()
}

function openLinkPopover() {
  if (!editor.value) return
  linkUrl.value = editor.value.getAttributes('link').href || ''
  showLinkPopover.value = !showLinkPopover.value
}

function applyLink() {
  if (!editor.value) return
  const href = linkUrl.value.trim()
  if (!href) {
    removeLink()
    return
  }
  editor.value.chain().focus().extendMarkRange('link').setLink({ href }).run()
  showLinkPopover.value = false
}

function removeLink() {
  if (!editor.value) return
  editor.value.chain().focus().extendMarkRange('link').unsetLink().run()
  showLinkPopover.value = false
}

function insertCallout(kind) {
  showCalloutMenu.value = false
  if (!editor.value) return
  if (editor.value.isActive('callout')) {
    editor.value.chain().focus().updateAttributes('callout', { kind }).run()
  } else {
    editor.value.chain().focus().setCallout(kind).run()
  }
}

// Gene - Dec, 16, 2026: Unwrap text out of an active callout block
function removeCallout() {
  showCalloutMenu.value = false
  editor.value?.chain().focus().lift('callout').run()
}

// function insertMermaidBlock() {
//   if (!editor.value) return
//   editor.value
//     .chain()
//     .focus()
//     .setCodeBlock({ language: 'mermaid' })
//     .insertContent('flowchart LR\n  Start[Open Screen] --> Action[Save Record]')
//     .run()
// }
// Gene - Dec, 17, 2026: Open, edit, save, and PNG-upload handlers for WorkflowBuilderModal
function openNewDiagram(kind = 'workflow') {
  diagramInitialKind.value = kind
  diagramInitialCode.value = ''
  editingDiagramPos.value = null
  diagramModalOpen.value = true
}

function openDiagramEditor({ getPos, kind, code }) {
  diagramInitialKind.value = kind || 'workflow'
  diagramInitialCode.value = code || ''
  editingDiagramPos.value = typeof getPos === 'function' ? getPos() : null
  diagramModalOpen.value = true
}

function closeDiagramModal() {
  diagramModalOpen.value = false
  editingDiagramPos.value = null
}

function handleDiagramSave({ kind, code }) {
  if (!editor.value) return
  if (editingDiagramPos.value !== null) {
    const pos = editingDiagramPos.value
    const node = editor.value.state.doc.nodeAt(pos)
    if (node && node.type.name === 'diagramBlock') {
      const tr = editor.value.state.tr.setNodeMarkup(pos, undefined, { kind, code })
      editor.value.view.dispatch(tr)
    } else {
      editor.value.chain().focus().insertContent({ type: 'diagramBlock', attrs: { kind, code } }).run()
    }
  } else {
    editor.value.chain().focus().insertContent({ type: 'diagramBlock', attrs: { kind, code } }).run()
  }
  closeDiagramModal()
  flushPendingSync()
}

async function handleDiagramInsertImage({ blob, filename, caption }) {
  try {
    const file = new File([blob], filename || 'workflow-diagram.png', { type: 'image/png' })
    const url = await uploadImageFile(file)
    if (editingDiagramPos.value !== null && editor.value) {
      const pos = editingDiagramPos.value
      const node = editor.value.state.doc.nodeAt(pos)
      if (node && node.type.name === 'diagramBlock') {
        editor.value
          .chain()
          .focus()
          .setNodeSelection(pos)
          .setImage({ src: url, alt: caption || 'Workflow Diagram', caption: caption || 'Workflow Diagram' })
          .run()
      } else {
        editor.value.chain().focus().setImage({ src: url, alt: caption || 'Workflow Diagram', caption: caption || 'Workflow Diagram' }).run()
      }
    } else {
      editor.value?.chain().focus().setImage({ src: url, alt: caption || 'Workflow Diagram', caption: caption || 'Workflow Diagram' }).run()
    }
    closeDiagramModal()
    flushPendingSync()
    ui.notify('Diagram PNG uploaded and inserted')
  } catch (err) {
    ui.notify(err.message || 'Failed to insert diagram PNG', 'error')
  }
}

async function toggleSnippetMenu() {
  showSnippetMenu.value = !showSnippetMenu.value
  if (showSnippetMenu.value) {
    await ensureSnippetsLoaded()
  }
}

function insertSnippet(snippet) {
  showSnippetMenu.value = false
  if (!editor.value) return
  const html = markdownToEditorHtml(snippet.content_md || '')
  editor.value.chain().focus().insertContent(html).run()
  flushPendingSync()
}

function insertMediaAsset(asset) {
  showMediaLibrary.value = false
  if (!editor.value) return
  const caption = asset.alt_text || 'Screenshot'
  editor.value.chain().focus().setImage({ src: asset.url, alt: caption, caption }).run()
  flushPendingSync()
}

function updateImageCaption() {
  if (!editor.value || !editor.value.isActive('image')) return
  const cap = selectedImageCaption.value.trim()
  editor.value.chain().focus().updateAttributes('image', { alt: cap, caption: cap }).run()
  flushPendingSync()
  ui.notify('Updated image caption')
}

function switchMode(nextMode) {
  if (nextMode === mode.value) return
  if (mode.value !== 'markdown') {
    flushPendingSync()
  }
  if (nextMode !== 'markdown' && mode.value === 'markdown' && editor.value) {
    internalUpdate = true
    editor.value.commands.setContent(markdownToEditorHtml(rawMarkdown.value || ''), false)
    internalUpdate = false
  }
  slashOpen.value = false
  mode.value = nextMode
}

function handleMarkdownInput() {
  emit('update:modelValue', rawMarkdown.value)
}

function triggerImagePick() {
  fileInputRef.value?.click()
}

async function handleFilePick(e) {
  const file = e.target.files?.[0]
  if (!file) return
  try {
    const url = await uploadImageFile(file)
    editor.value?.chain().focus().setImage({ src: url, alt: file.name, caption: file.name }).run()
    flushPendingSync()
    ui.notify('Screenshot uploaded and optimized')
  } catch (err) {
    ui.notify(err.message, 'error')
  } finally {
    e.target.value = ''
  }
}

function handleOutsideClick(e) {
  if (showCalloutMenu.value && calloutMenuRef.value && !calloutMenuRef.value.contains(e.target)) {
    showCalloutMenu.value = false
  }
  if (showSnippetMenu.value && snippetMenuRef.value && !snippetMenuRef.value.contains(e.target)) {
    showSnippetMenu.value = false
  }
  if (showLinkPopover.value && linkPopoverRef.value && !linkPopoverRef.value.contains(e.target)) {
    showLinkPopover.value = false
  }
  if (slashOpen.value) {
    slashOpen.value = false
  }
}

watch(() => props.modelValue, (val) => {
  if (internalUpdate) return
  rawMarkdown.value = val || ''
  if (mode.value !== 'markdown' && editor.value) {
    editor.value.commands.setContent(markdownToEditorHtml(val || ''), false)
  }
})

onMounted(() => {
  ensureSnippetsLoaded()
  document.addEventListener('click', handleOutsideClick)
})

onBeforeUnmount(() => {
  clearTimeout(syncTimer)
  document.removeEventListener('click', handleOutsideClick)
  editor.value?.destroy()
})

defineExpose({ flush: flushPendingSync })
</script>
