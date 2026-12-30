<!-- Gene - Dec 12, 2026: 3-column modern documentation reader view with exports, lightbox, TOC, and feedback -->
<template>
  <!-- Gene - Dec, 16, 2026: Widen reader container and remove fixed right-rail TOC -->
  <!-- <div class="mx-auto max-w-7xl px-4 py-8 sm:px-6"> -->
  <div class="mx-auto max-w-[1440px] px-4 py-8 sm:px-6">
    <!-- Gene - Dec, 25, 2026: subtle top reading progress bar while reading an article -->
    <div
      v-if="article && !loading"
      aria-hidden="true"
      class="no-print fixed left-0 right-0 top-[calc(var(--myflo-banner-h,0px)+3.75rem)] z-30 h-[3px] bg-transparent pointer-events-none"
    >
      <div
        class="h-full origin-left bg-gradient-to-r from-[#0A8F5C] to-[#52B667] transition-transform duration-100"
        :style="{ transform: `scaleX(${readProgress})` }"
      ></div>
    </div>

    <!-- <div v-if="loading" class="py-16 text-center text-sm text-[#4B6359]">Loading guide...</div> -->
    <!-- Gene - Dec, 25, 2026: skeleton loader matching reader layout while article loads -->
    <div v-if="loading" class="flex gap-6 items-start animate-pulse" aria-label="Loading guide">
      <div class="hidden lg:block w-64 shrink-0 space-y-2.5">
        <div v-for="n in 6" :key="`nav-skel-${n}`" class="h-8 rounded-lg bg-[#E2EDE7] dark:bg-[#1E332B]"></div>
      </div>
      <div class="min-w-0 flex-1 rounded-2xl border border-[#E2EDE7] bg-white p-6 sm:p-9 space-y-4 dark:border-[#1E332B] dark:bg-[#121F1A]">
        <div class="h-4 w-48 rounded bg-[#ECF7F1] dark:bg-[#173026]"></div>
        <div class="h-8 w-3/4 rounded bg-[#E2EDE7] dark:bg-[#1E332B]"></div>
        <div class="h-4 w-2/3 rounded bg-[#EFF5F2] dark:bg-[#172821]"></div>
        <div class="pt-4 space-y-3">
          <div class="h-3.5 w-full rounded bg-[#EFF5F2] dark:bg-[#172821]"></div>
          <div class="h-3.5 w-11/12 rounded bg-[#EFF5F2] dark:bg-[#172821]"></div>
          <div class="h-3.5 w-4/5 rounded bg-[#EFF5F2] dark:bg-[#172821]"></div>
          <div class="h-44 w-full rounded-xl bg-[#ECF7F1]/70 dark:bg-[#173026]/50"></div>
        </div>
      </div>
    </div>

    <div v-else-if="errorMsg" class="mx-auto max-w-lg rounded-2xl border border-[#DCEAE2] bg-white p-8 text-center shadow-sm dark:border-[#1E332B] dark:bg-[#121F1A]">
      <Lock class="mx-auto h-10 w-10 text-[#0A8F5C]" />
      <h2 class="mt-3 text-lg font-bold">{{ errorMsg }}</h2>
      <p class="mt-1 text-sm text-[#4B6359] dark:text-[#98B3A7]">
        Sign in with your myFLO staff account if this is an internal or developer guide.
      </p>
      <div class="mt-5 flex justify-center gap-3">
        <RouterLink to="/" class="myflo-btn-secondary">Back Home</RouterLink>
        <RouterLink v-if="!auth.isAuthenticated" :to="`/login?redirect=${encodeURIComponent(route.fullPath)}`" class="myflo-btn-primary">
          Staff Sign In
        </RouterLink>
      </div>
    </div>

    <div v-else-if="article" class="flex gap-6 items-start">
      <!-- Left Category Sidebar (Collapsible on desktop) -->
      <aside
        v-show="!ui.sidebarCollapsed"
        class="no-print hidden lg:block w-64 shrink-0 sticky top-[calc(var(--myflo-banner-h,0px)+5rem)] max-h-[calc(100vh-var(--myflo-banner-h,0px)-6rem)] overflow-y-auto pr-2"
      >
        <CategorySidebar
          :active-category-slug="article.category_slug || ''"
          :current-slug="article.slug"
        />
      </aside>

      <!-- Mobile Category Drawer -->
      <Teleport to="body">
        <div
          v-if="ui.mobileSidebarOpen"
          class="no-print fixed inset-0 z-50 flex lg:hidden bg-black/50 backdrop-blur-sm"
          @click.self="ui.mobileSidebarOpen = false"
        >
          <div class="h-full w-72 max-w-[85vw] overflow-y-auto border-r border-[#E2EDE7] bg-white p-4 shadow-2xl dark:border-[#1E332B] dark:bg-[#121F1A]">
            <div class="mb-3 flex items-center justify-between border-b border-[#E2EDE7] pb-2.5 dark:border-[#1E332B]">
              <span class="text-xs font-bold uppercase tracking-wider text-[#0A8F5C]">All Guides</span>
              <button
                type="button"
                @click="ui.mobileSidebarOpen = false"
                class="rounded-lg p-1 text-[#4B6359] hover:bg-[#ECF7F1] dark:text-[#98B3A7]"
              >
                <X class="h-4 w-4" />
              </button>
            </div>
            <CategorySidebar
              :active-category-slug="article.category_slug || ''"
              :current-slug="article.slug"
            />
          </div>
        </div>
      </Teleport>

      <!-- Center Article Content (Full-width when right rail is removed) -->
      <article ref="articleRef" class="min-w-0 flex-1 rounded-2xl border border-[#E2EDE7] bg-white p-6 shadow-sm sm:p-9 dark:border-[#1E332B] dark:bg-[#121F1A]">
        <!-- Superseded / Archived Banner -->
        <div
          v-if="article.status === 'archived'"
          class="mb-6 rounded-xl border border-amber-300 bg-amber-50 p-4 text-sm text-amber-900 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-200"
        >
          <strong>Archived Guide:</strong> This document is archived.
          <template v-if="article.superseded_by">
            Please view the latest version:
            <RouterLink :to="`/docs/${article.superseded_by.slug}`" class="font-bold underline ml-1">
              {{ article.superseded_by.title }} &rarr;
            </RouterLink>
          </template>
        </div>

        <!-- Breadcrumb & Action Bar -->
        <div class="no-print mb-5 flex flex-wrap items-center justify-between gap-3">
          <div class="flex flex-wrap items-center gap-1.5 text-xs text-[#4B6359] dark:text-[#98B3A7]">
            <!-- Gene - Dec, 16, 2026: Mobile guides drawer toggle and desktop sidebar collapse button -->
            <button
              type="button"
              @click="ui.mobileSidebarOpen = true"
              class="lg:hidden myflo-btn-secondary !px-2 !py-1 !text-xs mr-1"
              title="Browse guides"
            >
              <Menu class="h-3.5 w-3.5" />
              Guides
            </button>
            <button
              type="button"
              @click="ui.toggleSidebarCollapsed()"
              class="hidden lg:inline-flex items-center rounded-lg border border-[#DCEAE2] p-1 text-[#4B6359] hover:bg-[#ECF7F1] hover:text-[#0A8F5C] mr-1 dark:border-[#1E332B] dark:text-[#98B3A7] dark:hover:bg-[#172821]"
              :title="ui.sidebarCollapsed ? 'Show categories sidebar' : 'Hide categories sidebar for wider view'"
            >
              <PanelLeftOpen v-if="ui.sidebarCollapsed" class="h-3.5 w-3.5" />
              <PanelLeftClose v-else class="h-3.5 w-3.5" />
            </button>

            <RouterLink to="/" class="hover:text-[#0A8F5C]">Help Center</RouterLink>
            <span>/</span>
            <RouterLink
              v-if="article.category_slug"
              :to="`/category/${article.category_slug}`"
              class="hover:text-[#0A8F5C]"
            >
              {{ article.category_name }}
            </RouterLink>
            <span v-if="article.category_slug">/</span>
            <span class="font-medium text-[#10221B] dark:text-[#EDF5F0] truncate max-w-xs">{{ article.title }}</span>
          </div>

          <div class="flex flex-wrap items-center gap-2">
            <!-- Gene - Dec, 16, 2026: Compact header section jumper replaces fixed right-rail On This Page -->
            <div v-if="article.toc?.length" ref="tocMenuRef" class="relative">
              <button
                type="button"
                @click="tocMenuOpen = !tocMenuOpen"
                class="myflo-btn-secondary !px-2.5 !py-1 !text-xs"
                title="Jump to section in this guide"
              >
                <List class="h-3.5 w-3.5 text-[#0A8F5C]" />
                Jump to section
                <ChevronDown class="h-3 w-3" />
              </button>
              <div
                v-if="tocMenuOpen"
                class="absolute right-0 mt-1.5 z-40 w-72 max-h-80 overflow-y-auto rounded-xl border border-[#DCEAE2] bg-white p-2 shadow-xl dark:border-[#1E332B] dark:bg-[#121F1A]"
              >
                <div class="px-2 py-1 text-[10px] font-bold uppercase tracking-wider text-[#4B6359] dark:text-[#98B3A7]">
                  Sections in this guide
                </div>
                <button
                  v-for="item in article.toc"
                  :key="item.id"
                  type="button"
                  @click="jumpToSection(item.id)"
                  class="block w-full rounded-lg px-2.5 py-1.5 text-left text-xs transition hover:bg-[#ECF7F1] hover:text-[#0A8F5C] dark:hover:bg-[#172821]"
                  :class="[
                    item.level === 3 ? 'pl-5' : 'font-semibold',
                    activeSectionId === item.id
                      ? 'bg-[#ECF7F1] text-[#0A8F5C] dark:bg-[#173026] dark:text-[#72CA9B]'
                      : item.level === 3
                        ? 'text-[#4B6359] dark:text-[#98B3A7]'
                        : 'text-[#10221B] dark:text-[#EDF5F0]'
                  ]"
                >
                  {{ item.text }}
                </button>
              </div>
            </div>
            <a
              v-if="runtime.capabilities.pdf_export"
              :href="`/api/v1/articles/${article.slug}/export/pdf`"
              class="myflo-btn-secondary !px-2.5 !py-1 !text-xs"
              title="Download branded PDF"
            >
              <FileDown class="h-3.5 w-3.5 text-[#0A8F5C]" />
              PDF
            </a>
            <a
              v-else
              :href="`/api/v1/articles/${article.slug}/export/print?autoprint=1`"
              target="_blank"
              rel="noopener noreferrer"
              class="myflo-btn-secondary !px-2.5 !py-1 !text-xs"
              title="Open branded print / Save as PDF view"
            >
              <FileDown class="h-3.5 w-3.5 text-[#0A8F5C]" />
              PDF
            </a>
            <a
              :href="`/api/v1/articles/${article.slug}/export/docx`"
              class="myflo-btn-secondary !px-2.5 !py-1 !text-xs"
              title="Download branded Word document"
            >
              <FileText class="h-3.5 w-3.5 text-[#0A8F5C]" />
              Word
            </a>
            <button type="button" @click="printPage" class="myflo-btn-secondary !px-2.5 !py-1 !text-xs">
              <Printer class="h-3.5 w-3.5" />
              Print
            </button>
            <!-- Gene - Dec, 17, 2026: Open popup to email this guide link to one or more recipients -->
            <button
              v-if="auth.isAuthenticated"
              type="button"
              @click="showEmailModal = true"
              class="myflo-btn-secondary !px-2.5 !py-1 !text-xs"
              title="Email guide link"
            >
              <Mail class="h-3.5 w-3.5 text-[#0A8F5C]" />
              Email
            </button>
            <RouterLink
              v-if="auth.canEdit"
              :to="`/studio/editor/${article.id}`"
              class="myflo-btn-primary !px-2.5 !py-1 !text-xs"
            >
              <Edit3 class="h-3.5 w-3.5" />
              Edit
            </RouterLink>
          </div>
        </div>

        <!-- Article Header -->
        <header class="border-b border-[#E2EDE7] pb-6 mb-7 dark:border-[#1E332B]">
          <div class="flex flex-wrap items-center gap-2 mb-3">
            <span class="rounded-full bg-[#ECF7F1] px-2.5 py-0.5 text-xs font-semibold text-[#0A8F5C] dark:bg-[#173026] dark:text-[#52B667]">
              {{ article.doc_type.replace('_', ' ').toUpperCase() }}
            </span>
            <span
              v-if="article.audience !== 'public'"
              class="rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-bold uppercase text-amber-800 dark:bg-amber-950 dark:text-amber-300"
            >
              {{ article.audience }} only
            </span>
            <span
              v-if="article.status !== 'published'"
              class="rounded-full bg-slate-200 px-2.5 py-0.5 text-xs font-semibold uppercase text-slate-700 dark:bg-slate-800 dark:text-slate-200"
            >
              {{ article.status }}
            </span>
            <span class="text-xs text-[#4B6359] dark:text-[#98B3A7]">
              v{{ article.version_label }} &bull; Updated {{ (article.updated_at || '').slice(0, 10) }}
            </span>
            <!-- Gene - Dec, 25, 2026: display estimated reading time in article metadata -->
            <span
              v-if="article.reading_time_minutes"
              class="inline-flex items-center gap-1 text-xs text-[#4B6359] dark:text-[#98B3A7]"
            >
              <Clock class="h-3.5 w-3.5 text-[#0A8F5C]" />
              {{ article.reading_time_minutes }} min read
            </span>
          </div>

          <h1 class="text-2xl font-extrabold tracking-tight text-[#10221B] sm:text-3xl dark:text-[#EDF5F0]">
            {{ article.title }}
          </h1>
          <p v-if="article.summary" class="mt-2 text-base text-[#4B6359] dark:text-[#98B3A7]">
            {{ article.summary }}
          </p>

          <div v-if="article.screen_keys?.length" class="mt-3 flex flex-wrap items-center gap-1.5">
            <span class="text-[11px] font-semibold text-[#4B6359]">Screens:</span>
            <span
              v-for="sk in article.screen_keys"
              :key="sk.screen_key"
              class="rounded bg-[#F6FAF8] border border-[#DCEAE2] px-2 py-0.5 font-mono text-[11px] text-[#077349] dark:border-[#1E332B] dark:bg-[#0B1411] dark:text-[#52B667]"
            >
              {{ sk.screen_key }}
            </span>
          </div>

          <!-- Gene - Dec 30, 2026: Staff-only cross-stack engineering context linking Help screens to Database Map, APIs, and Live Broker -->
          <div
            v-if="hasEngineeringContext"
            class="no-print mt-3 rounded-xl border border-indigo-200/80 bg-indigo-50/55 px-3.5 py-2.5 text-[11px] space-y-2 dark:border-indigo-900/60 dark:bg-indigo-950/30"
          >
            <div class="flex flex-wrap items-center justify-between gap-2">
              <span class="font-bold uppercase tracking-wider text-[10px] text-indigo-800 dark:text-indigo-300">
                Staff Engineering Context
              </span>
              <RouterLink
                v-if="auth.hasMenu('broker_monitor') && article.screen_keys?.[0]?.screen_key"
                :to="{ path: '/studio/broker-monitor', query: { q: article.screen_keys[0].screen_key } }"
                class="font-semibold text-[#0A8F5C] hover:underline dark:text-[#72CA9B]"
              >
                Check Live Broker &rarr;
              </RouterLink>
            </div>
            <div class="flex flex-wrap items-center gap-1.5">
              <RouterLink
                v-for="prog in engineeringContext.programs"
                :key="`eng-p-${prog.program_id}`"
                :to="{ path: '/studio/schema-map', query: { tab: 'programs', prog: String(prog.program_id) } }"
                class="inline-flex items-center gap-1 rounded-full border border-purple-200 bg-white px-2.5 py-0.5 font-mono text-[10px] font-semibold text-purple-800 hover:bg-purple-50 dark:border-purple-900/60 dark:bg-[#121F1A] dark:text-purple-300"
              >
                <span>Prog #{{ prog.program_id }}</span>
                <span class="font-sans">{{ prog.name }}</span>
              </RouterLink>
              <RouterLink
                v-for="tbl in engineeringContext.tables.slice(0, 6)"
                :key="`eng-t-${tbl.id}`"
                :to="{ path: '/studio/schema-map', query: { tab: 'tables', table: String(tbl.id) } }"
                class="inline-flex items-center gap-1 rounded-full border border-blue-200 bg-white px-2.5 py-0.5 font-mono text-[10px] font-semibold text-blue-800 hover:bg-blue-50 dark:border-blue-900/60 dark:bg-[#121F1A] dark:text-blue-300"
              >
                <span>{{ tbl.name }}</span>
                <span v-if="tbl.has_write" class="text-amber-700 dark:text-amber-300">(W)</span>
              </RouterLink>
              <RouterLink
                v-for="ep in engineeringContext.endpoints.slice(0, 5)"
                :key="`eng-ep-${ep.id}`"
                :to="{ path: '/studio/api-catalog', query: { endpoint: String(ep.id) } }"
                class="inline-flex items-center gap-1 rounded-full border border-emerald-200 bg-white px-2.5 py-0.5 font-mono text-[10px] font-semibold text-emerald-800 hover:bg-emerald-50 dark:border-emerald-900/60 dark:bg-[#121F1A] dark:text-emerald-300"
              >
                <span class="font-bold">{{ ep.http_method }}</span>
                <span>{{ ep.route }}</span>
              </RouterLink>
            </div>
          </div>

          <div v-if="article.companion_article" class="no-print mt-4 rounded-xl border border-[#C8E9D7] bg-[#ECF7F1]/70 px-3.5 py-2 text-xs flex items-center justify-between dark:border-[#1E332B] dark:bg-[#173026]">
            <span>
              <strong>Companion Guide:</strong> {{ article.companion_article.title }}
              <span class="ml-1 uppercase text-[10px] font-bold text-[#0A8F5C]">({{ article.companion_article.audience }})</span>
            </span>
            <RouterLink :to="`/docs/${article.companion_article.slug}`" class="font-semibold text-[#0A8F5C] hover:underline">
              Open &rarr;
            </RouterLink>
          </div>
        </header>

        <!-- Body -->
        <ArticleRenderer :html="article.content_html" />

        <!-- Gene - Dec, 25, 2026: category Previous / Next sibling navigation -->
        <nav
          v-if="article.prev_article || article.next_article"
          aria-label="Guide navigation"
          class="no-print mt-10 grid gap-3 border-t border-[#E2EDE7] pt-6 sm:grid-cols-2 dark:border-[#1E332B]"
        >
          <RouterLink
            v-if="article.prev_article"
            :to="`/docs/${article.prev_article.slug}`"
            class="group flex items-center gap-3 rounded-xl border border-[#DCEAE2] bg-[#F6FAF8] p-4 transition hover:border-[#0A8F5C] hover:bg-white dark:border-[#1E332B] dark:bg-[#0F1B17] dark:hover:border-[#52B667]"
          >
            <ArrowLeft class="h-4 w-4 shrink-0 text-[#0A8F5C] transition-transform group-hover:-translate-x-0.5" />
            <div class="min-w-0">
              <div class="text-[10px] font-bold uppercase tracking-wider text-[#4B6359] dark:text-[#98B3A7]">Previous in {{ article.category_name || 'Category' }}</div>
              <div class="truncate text-sm font-bold text-[#10221B] group-hover:text-[#0A8F5C] dark:text-[#EDF5F0]">
                {{ article.prev_article.title }}
              </div>
            </div>
          </RouterLink>
          <div v-else class="hidden sm:block"></div>

          <RouterLink
            v-if="article.next_article"
            :to="`/docs/${article.next_article.slug}`"
            class="group flex items-center justify-end gap-3 rounded-xl border border-[#DCEAE2] bg-[#F6FAF8] p-4 text-right transition hover:border-[#0A8F5C] hover:bg-white dark:border-[#1E332B] dark:bg-[#0F1B17] dark:hover:border-[#52B667]"
          >
            <div class="min-w-0">
              <div class="text-[10px] font-bold uppercase tracking-wider text-[#4B6359] dark:text-[#98B3A7]">Next in {{ article.category_name || 'Category' }}</div>
              <div class="truncate text-sm font-bold text-[#10221B] group-hover:text-[#0A8F5C] dark:text-[#EDF5F0]">
                {{ article.next_article.title }}
              </div>
            </div>
            <ArrowRight class="h-4 w-4 shrink-0 text-[#0A8F5C] transition-transform group-hover:translate-x-0.5" />
          </RouterLink>
        </nav>

        <!-- Gene - Dec, 25, 2026: related guides ranked by shared tags, screen keys, and category -->
        <section
          v-if="article.related_articles?.length"
          class="no-print mt-8 border-t border-[#E2EDE7] pt-6 dark:border-[#1E332B]"
        >
          <h2 class="mb-3 text-sm font-bold uppercase tracking-wider text-[#4B6359] dark:text-[#98B3A7]">
            Related Guides
          </h2>
          <div class="grid gap-3 sm:grid-cols-2">
            <RouterLink
              v-for="rel in article.related_articles"
              :key="rel.id"
              :to="`/docs/${rel.slug}`"
              class="group rounded-xl border border-[#E2EDE7] bg-[#F6FAF8]/70 p-4 transition hover:border-[#0A8F5C] hover:bg-white dark:border-[#1E332B] dark:bg-[#0F1B17]"
            >
              <div class="flex items-center justify-between gap-2">
                <span class="truncate text-xs font-semibold text-[#0A8F5C] dark:text-[#52B667]">{{ rel.category_name }}</span>
                <span
                  v-if="rel.audience !== 'public'"
                  class="shrink-0 rounded px-1.5 py-0.5 text-[9px] font-bold uppercase bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300"
                >
                  {{ rel.audience }}
                </span>
              </div>
              <div class="mt-1 text-sm font-bold text-[#10221B] group-hover:text-[#0A8F5C] dark:text-[#EDF5F0] line-clamp-1">
                {{ rel.title }}
              </div>
              <p v-if="rel.summary" class="mt-0.5 text-xs text-[#4B6359] dark:text-[#98B3A7] line-clamp-2">
                {{ rel.summary }}
              </p>
            </RouterLink>
          </div>
        </section>

        <!-- Feedback -->
        <FeedbackWidget :article-id="article.id" />
      </article>

      <!-- Gene - Dec, 16, 2026: Removed fixed right-rail TOC so screenshots and details have full width -->
      <!-- <RightToc :toc="article.toc || []" /> -->
    </div>

    <EmailDocumentModal
      v-if="showEmailModal && article"
      :article="article"
      @close="showEmailModal = false"
    />
  </div>
</template>

<script setup>
// Gene - Dec 12, 2026: Article reader state and route param watcher
// Gene - Dec, 16, 2026: Added header section jumper, sidebar collapse, and mobile guide drawer
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
// import { ChevronDown, Edit3, FileDown, FileText, List, Lock, Menu, PanelLeftClose, PanelLeftOpen, Printer, X } from 'lucide-vue-next'
// Gene - Dec, 17, 2026: Import Mail icon and document email popup modal
// import { ChevronDown, Edit3, FileDown, FileText, List, Lock, Mail, Menu, PanelLeftClose, PanelLeftOpen, Printer, X } from 'lucide-vue-next'
// Gene - Dec, 25, 2026: add ArrowLeft, ArrowRight, and Clock icons for reading time and prev/next cards
import { ArrowLeft, ArrowRight, ChevronDown, Clock, Edit3, FileDown, FileText, List, Lock, Mail, Menu, PanelLeftClose, PanelLeftOpen, Printer, X } from 'lucide-vue-next'
import EmailDocumentModal from '@/components/shared/EmailDocumentModal.vue'
import { apiRequest } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import { useRuntimeStore } from '@/stores/runtime'
import { useSearchStore } from '@/stores/search'
import { useUiStore } from '@/stores/ui'
import CategorySidebar from '@/components/layout/CategorySidebar.vue'
// import RightToc from '@/components/layout/RightToc.vue'
import ArticleRenderer from '@/components/reader/ArticleRenderer.vue'
import FeedbackWidget from '@/components/reader/FeedbackWidget.vue'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const runtime = useRuntimeStore()
const searchStore = useSearchStore()
const ui = useUiStore()

const article = ref(null)
const loading = ref(true)
const errorMsg = ref('')
const tocMenuOpen = ref(false)
const tocMenuRef = ref(null)
const showEmailModal = ref(false)
// Gene - Dec, 25, 2026: track scroll progress bar and active TOC section on scroll
const articleRef = ref(null)
const readProgress = ref(0)
const activeSectionId = ref('')
// Gene - Dec 30, 2026: Staff engineering cross-links resolved for article screen keys
const engineeringContext = ref({ programs: [], tables: [], endpoints: [] })
const hasEngineeringContext = computed(
  () =>
    (engineeringContext.value.programs?.length || 0) > 0 ||
    (engineeringContext.value.tables?.length || 0) > 0 ||
    (engineeringContext.value.endpoints?.length || 0) > 0
)

async function loadEngineeringContext(loadedArticle) {
  engineeringContext.value = { programs: [], tables: [], endpoints: [] }
  if (!auth.isAuthenticated || !(auth.hasMenu('schema_map') || auth.hasMenu('api_catalog'))) return
  const keys = (loadedArticle?.screen_keys || []).map((s) => s.screen_key).filter(Boolean)
  if (!keys.length) return
  try {
    const res = await apiRequest(`/api/v1/context/engineering?screens=${encodeURIComponent(keys.join(','))}`)
    engineeringContext.value = {
      programs: res?.programs || [],
      tables: res?.tables || [],
      endpoints: res?.endpoints || []
    }
  } catch {
    engineeringContext.value = { programs: [], tables: [], endpoints: [] }
  }
}

function updateScrollSpy() {
  if (!articleRef.value) return
  const rect = articleRef.value.getBoundingClientRect()
  const scrollable = Math.max(1, articleRef.value.offsetHeight - window.innerHeight * 0.65)
  const traveled = Math.max(0, -rect.top + 80)
  readProgress.value = Math.min(1, Math.max(0, traveled / scrollable))

  const tocItems = article.value?.toc || []
  let current = tocItems[0]?.id || ''
  for (const item of tocItems) {
    const heading = document.getElementById(item.id)
    if (heading && heading.getBoundingClientRect().top <= 140) {
      current = item.id
    }
  }
  activeSectionId.value = current
}

function printPage() {
  window.print()
}

function jumpToSection(id) {
  tocMenuOpen.value = false
  const el = document.getElementById(id)
  if (el) {
    el.scrollIntoView({ behavior: 'smooth', block: 'start' })
    window.history.replaceState(null, '', `#${id}`)
  }
}

function handleDocumentClick(e) {
  if (tocMenuOpen.value && tocMenuRef.value && !tocMenuRef.value.contains(e.target)) {
    tocMenuOpen.value = false
  }
}

function handleReaderKeys(e) {
  if (e.key === 'Escape') {
    tocMenuOpen.value = false
    ui.mobileSidebarOpen = false
    return
  }
  // Gene - Dec 26, 2026: Reader keyboard navigation ([ prev, ] next, / quick search) outside text inputs
  if (e.ctrlKey || e.metaKey || e.altKey || showEmailModal.value || searchStore.paletteOpen) return
  const tag = (e.target?.tagName || '').toLowerCase()
  if (tag === 'input' || tag === 'textarea' || tag === 'select' || e.target?.isContentEditable) return
  if (e.key === '/') {
    e.preventDefault()
    searchStore.openPalette()
  } else if (e.key === '[' && article.value?.prev_article?.slug) {
    e.preventDefault()
    router.push(`/docs/${article.value.prev_article.slug}`)
  } else if (e.key === ']' && article.value?.next_article?.slug) {
    e.preventDefault()
    router.push(`/docs/${article.value.next_article.slug}`)
  }
}

async function scrollToRouteHash() {
  const rawHash = (route.hash || '').replace(/^#/, '')
  if (!rawHash) return
  await nextTick()
  const el = document.getElementById(decodeURIComponent(rawHash))
  if (el) {
    el.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }
}

async function loadArticle() {
  // Gene - Dec 26, 2026: Avoid double-fetching right after replacing a redirected slug URL
  if (article.value && article.value.slug === route.params.slug) {
    await scrollToRouteHash()
    return
  }
  loading.value = true
  errorMsg.value = ''
  tocMenuOpen.value = false
  showEmailModal.value = false
  ui.mobileSidebarOpen = false
  try {
    const loaded = await apiRequest(`/api/v1/articles/${encodeURIComponent(route.params.slug)}`)
    article.value = loaded
    document.title = `${loaded.title} — myFLO Help Center`
    readProgress.value = 0
    activeSectionId.value = loaded.toc?.[0]?.id || ''
    loadEngineeringContext(loaded)
    if (loaded.redirected_from && loaded.slug && loaded.slug !== route.params.slug) {
      router.replace({ path: `/docs/${loaded.slug}`, hash: route.hash || undefined })
      ui.notify('Redirected to the updated URL for this guide.', 'info')
    }
    await scrollToRouteHash()
  } catch (err) {
    article.value = null
    errorMsg.value = err.message || 'Unable to load article'
  } finally {
    loading.value = false
  }
}

watch(() => route.params.slug, loadArticle)
onMounted(() => {
  loadArticle()
  document.addEventListener('click', handleDocumentClick)
  window.addEventListener('keydown', handleReaderKeys)
  window.addEventListener('scroll', updateScrollSpy, { passive: true })
})
onBeforeUnmount(() => {
  document.removeEventListener('click', handleDocumentClick)
  window.removeEventListener('keydown', handleReaderKeys)
  window.removeEventListener('scroll', updateScrollSpy)
})
</script>
