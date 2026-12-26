<!-- Gene - Dec, 17, 2026: Dedicated Staff Studio Workflows & Diagrams workspace -->
<template>
  <div class="space-y-5">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <div>
        <h1 class="text-2xl font-extrabold text-[#10221B] dark:text-[#EDF5F0]">Workflows &amp; Diagrams</h1>
        <p class="text-xs text-[#4B6359] dark:text-[#98B3A7]">
          Build visual workflows with steps, labeled arrows, descriptions, colors, data charts, and Mermaid diagrams.
        </p>
      </div>

      <div class="flex flex-wrap items-center gap-2">
        <button
          type="button"
          @click="showTemplates = !showTemplates"
          class="myflo-btn-secondary !text-xs"
        >
          <LayoutTemplate class="h-3.5 w-3.5 text-[#0A8F5C]" />
          {{ showTemplates ? 'Hide Starter Flows' : 'Starter Flows' }}
        </button>
        <template v-if="canCreateEdit">
          <button type="button" @click="startBlank('workflow')" class="myflo-btn-primary !text-xs">
            <Workflow class="h-3.5 w-3.5" />
            + New Workflow
          </button>
          <button type="button" @click="startBlank('chart')" class="myflo-btn-secondary !text-xs">
            <BarChart3 class="h-3.5 w-3.5 text-[#0A8F5C]" />
            + New Chart
          </button>
          <button type="button" @click="startBlank('mermaid')" class="myflo-btn-secondary !text-xs">
            <GitBranch class="h-3.5 w-3.5 text-[#0A8F5C]" />
            + New Mermaid
          </button>
        </template>
      </div>
    </div>

    <!-- Filters -->
    <div class="flex flex-wrap items-center gap-2.5 rounded-2xl border border-[#E2EDE7] bg-white p-4 text-xs dark:border-[#1E332B] dark:bg-[#121F1A]">
      <input
        v-model="qFilter"
        @input="debouncedLoad"
        type="text"
        placeholder="Search workflow title, description, or tag..."
        class="w-full sm:w-64 rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-1.5 focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#0B1411]"
      />
      <select v-model="statusFilter" @change="loadWorkflows" class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-1.5 dark:border-[#1E332B] dark:bg-[#0B1411]">
        <option value="all">All Statuses</option>
        <option value="published">Published</option>
        <option value="draft">Draft</option>
        <option value="in_review">In Review</option>
        <option value="archived">Archived</option>
      </select>
      <select v-model="audienceFilter" @change="loadWorkflows" class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-1.5 dark:border-[#1E332B] dark:bg-[#0B1411]">
        <option value="">All Audiences</option>
        <option value="public">Public</option>
        <option value="internal">Internal</option>
        <option value="developer">Developer</option>
      </select>
      <select v-model="categoryFilter" @change="loadWorkflows" class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-1.5 dark:border-[#1E332B] dark:bg-[#0B1411]">
        <option value="">All Categories</option>
        <option v-for="c in categories" :key="c.slug" :value="c.slug">{{ c.name }}</option>
      </select>
      <select v-model="kindFilter" class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-1.5 dark:border-[#1E332B] dark:bg-[#0B1411]">
        <option value="all">All Diagram Types</option>
        <option value="workflow">Visual Workflow</option>
        <option value="chart">Data Chart</option>
        <option value="mermaid">Mermaid</option>
      </select>
    </div>

    <!-- Starter Templates Library -->
    <div
      v-if="showTemplates"
      class="rounded-2xl border border-[#C8E9D7] bg-[#F6FAF8] p-4 space-y-3 dark:border-[#1E332B] dark:bg-[#0F1B17]"
    >
      <div class="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 class="text-sm font-bold text-[#055C3A] dark:text-[#72CA9B]">Starter Workflows &amp; Charts</h2>
          <p class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
            Pick any template to open it in the builder, edit steps, arrows, descriptions, and colors, then save as a new workflow.
          </p>
        </div>
        <div class="flex items-center gap-1 text-[11px]">
          <button
            v-for="tk in [
              { id: 'all', label: 'All' },
              { id: 'workflow', label: 'Workflows' },
              { id: 'chart', label: 'Charts' },
              { id: 'mermaid', label: 'Mermaid' }
            ]"
            :key="tk.id"
            type="button"
            @click="templateKindFilter = tk.id"
            class="rounded-lg px-2.5 py-1 font-semibold"
            :class="templateKindFilter === tk.id
              ? 'bg-[#0A8F5C] text-white'
              : 'border border-[#DCEAE2] bg-white text-[#4B6359] dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#98B3A7]'"
          >
            {{ tk.label }}
          </button>
        </div>
      </div>

      <div class="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
        <div
          v-for="tpl in filteredStarterTemplates"
          :key="`${tpl.kind}-${tpl.id}`"
          class="flex flex-col overflow-hidden rounded-xl border border-[#DCEAE2] bg-white dark:border-[#1E332B] dark:bg-[#121F1A]"
        >
          <div class="border-b border-[#E2EDE7] dark:border-[#1E332B]">
            <WorkflowThumbnail :kind="tpl.kind" :code="tpl.code" height-class="h-36" />
          </div>
          <div class="flex flex-1 flex-col p-3 space-y-1.5 text-xs">
            <div class="flex items-center justify-between gap-2">
              <span class="font-bold text-[#10221B] dark:text-[#EDF5F0] truncate">{{ tpl.name }}</span>
              <span class="rounded-full bg-[#ECF7F1] px-2 py-0.5 text-[10px] font-bold uppercase text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]">
                {{ tpl.kind }}
              </span>
            </div>
            <p class="flex-1 text-[11px] text-[#4B6359] dark:text-[#98B3A7] line-clamp-2">{{ tpl.description }}</p>
            <div class="pt-1 flex justify-end">
              <button
                v-if="canCreateEdit"
                type="button"
                @click="useStarterTemplate(tpl)"
                class="myflo-btn-primary !px-2.5 !py-1 !text-[11px]"
              >
                Use Template
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- Saved Workflows Grid -->
    <div v-if="loading" class="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
      <div
        v-for="i in 3"
        :key="i"
        class="h-72 animate-pulse rounded-2xl border border-[#E2EDE7] bg-white dark:border-[#1E332B] dark:bg-[#121F1A]"
      ></div>
    </div>

    <div
      v-else-if="filteredEntries.length === 0"
      class="rounded-2xl border border-dashed border-[#C8E9D7] bg-white p-10 text-center space-y-3 dark:border-[#1E332B] dark:bg-[#121F1A]"
    >
      <Workflow class="mx-auto h-9 w-9 text-[#0A8F5C]" />
      <h2 class="text-base font-bold text-[#10221B] dark:text-[#EDF5F0]">
        {{ items.length === 0 ? 'No saved workflows yet' : 'No workflows match your filters' }}
      </h2>
      <p class="text-xs text-[#4B6359] dark:text-[#98B3A7]">
        Start with one of the Starter Flows above or click + New Workflow to draw from scratch.
      </p>
      <div v-if="canCreateEdit" class="pt-1">
        <button type="button" @click="startBlank('workflow')" class="myflo-btn-primary !text-xs">
          + New Workflow
        </button>
      </div>
    </div>

    <div v-else class="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
      <div
        v-for="entry in filteredEntries"
        :key="entry.item.id"
        class="flex flex-col overflow-hidden rounded-2xl border border-[#E2EDE7] bg-white shadow-sm dark:border-[#1E332B] dark:bg-[#121F1A]"
      >
        <button
          v-if="canCreateEdit"
          type="button"
          @click="openEditFlow(entry)"
          class="block w-full text-left border-b border-[#E2EDE7] hover:opacity-95 transition dark:border-[#1E332B]"
          title="Click to edit diagram"
        >
          <WorkflowThumbnail
            v-if="entry.diagram"
            :kind="entry.diagram.kind"
            :code="entry.diagram.code"
            height-class="h-44"
          />
          <div
            v-else
            class="flex h-44 flex-col items-center justify-center gap-1.5 bg-[#F6FAF8] text-xs text-[#4B6359] dark:bg-[#0B1411]"
          >
            <Workflow class="h-6 w-6 text-[#0A8F5C]" />
            <span>Click to add diagram</span>
          </div>
        </button>
        <RouterLink
          v-else
          :to="`/docs/${entry.item.slug}`"
          class="block border-b border-[#E2EDE7] dark:border-[#1E332B]"
        >
          <WorkflowThumbnail
            v-if="entry.diagram"
            :kind="entry.diagram.kind"
            :code="entry.diagram.code"
            height-class="h-44"
          />
        </RouterLink>

        <div class="flex flex-1 flex-col p-4 space-y-2.5 text-xs">
          <div class="flex flex-wrap items-center justify-between gap-1.5">
            <div class="flex flex-wrap items-center gap-1.5 text-[10px] font-bold uppercase">
              <span class="rounded-full px-2 py-0.5" :class="badgeClass(entry.item.status)">
                {{ entry.item.status }}
              </span>
              <span class="rounded-full bg-[#ECF7F1] px-2 py-0.5 text-[#077349] dark:bg-[#173026] dark:text-[#72CA9B]">
                {{ entry.kind }}
              </span>
              <span class="rounded-full bg-[#F6FAF8] px-2 py-0.5 text-[#4B6359] border border-[#DCEAE2] dark:bg-[#0B1411] dark:border-[#1E332B] dark:text-[#98B3A7]">
                {{ entry.item.audience }}
              </span>
            </div>
            <span class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
              {{ (entry.item.updated_at || '').slice(0, 10) }}
            </span>
          </div>

          <div>
            <h2 class="text-sm font-bold text-[#10221B] dark:text-[#EDF5F0] line-clamp-1">{{ entry.item.title }}</h2>
            <p class="mt-1 text-[11px] text-[#4B6359] dark:text-[#98B3A7] line-clamp-2">
              {{ entry.item.summary || 'No description yet.' }}
            </p>
          </div>

          <div class="flex items-center justify-between text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
            <span>{{ formatStats(entry.diagram, entry.diagramCount) }}</span>
            <span v-if="entry.item.category_name" class="truncate max-w-[140px]">{{ entry.item.category_name }}</span>
          </div>

          <div class="mt-auto flex flex-wrap items-center gap-1.5 border-t border-[#E2EDE7] pt-2.5 text-[11px] dark:border-[#1E332B]">
            <button
              v-if="canCreateEdit"
              type="button"
              @click="openEditFlow(entry)"
              class="myflo-btn-primary !px-2.5 !py-1 !text-[11px]"
            >
              <Pencil class="h-3 w-3" />
              Edit Flow
            </button>
            <!-- Gene - Dec, 22, 2026: Swap secondary workflow text actions for icon buttons with tooltips -->
            <!--
            <button
              v-if="canCreateEdit"
              type="button"
              @click="openDetailsModal(entry.item)"
              class="myflo-btn-secondary !px-2 !py-1 !text-[11px]"
            >
              Details
            </button>
            <RouterLink
              v-if="canCreateEdit"
              :to="`/studio/editor/${entry.item.id}`"
              class="myflo-btn-secondary !px-2 !py-1 !text-[11px]"
            >
              Full Doc
            </RouterLink>
            <RouterLink
              :to="`/docs/${entry.item.slug}`"
              target="_blank"
              rel="noopener noreferrer"
              class="px-1.5 py-1 font-semibold text-[#4B6359] hover:text-[#0A8F5C] dark:text-[#98B3A7]"
            >
              View
            </RouterLink>
            <button
              type="button"
              @click="emailTarget = entry.item"
              class="px-1.5 py-1 font-semibold text-[#4B6359] hover:text-[#0A8F5C] dark:text-[#98B3A7]"
            >
              Email
            </button>
            -->
            <!-- Gene - Dec 22, 2026: Open per-record audit history drawer for this workflow -->
            <!--
            <button
              type="button"
              @click="historyTarget = entry.item"
              class="px-1.5 py-1 font-semibold text-[#4B6359] hover:text-[#0A8F5C] dark:text-[#98B3A7]"
            >
              History
            </button>
            <button
              v-if="canCreateEdit"
              type="button"
              @click="duplicateWorkflow(entry.item)"
              class="px-1.5 py-1 font-semibold text-[#4B6359] hover:text-[#0A8F5C] dark:text-[#98B3A7]"
            >
              Copy
            </button>
            <button
              v-if="canDelete"
              type="button"
              @click="removeWorkflow(entry.item)"
              class="ml-auto px-1.5 py-1 font-semibold text-red-600 hover:underline dark:text-red-400"
            >
              Delete
            </button>
            -->
            <ActionIconButton
              v-if="canCreateEdit"
              variant="neutral"
              tooltip="Edit workflow details"
              @click="openDetailsModal(entry.item)"
            >
              <SlidersHorizontal class="h-3.5 w-3.5" :stroke-width="1.85" />
            </ActionIconButton>
            <ActionIconButton
              v-if="canCreateEdit"
              :to="`/studio/editor/${entry.item.id}`"
              variant="neutral"
              tooltip="Open full document editor"
            >
              <FileText class="h-3.5 w-3.5" :stroke-width="1.85" />
            </ActionIconButton>
            <ActionIconButton
              :to="`/docs/${entry.item.slug}`"
              target="_blank"
              rel="noopener noreferrer"
              variant="neutral"
              tooltip="View live workflow"
            >
              <Eye class="h-3.5 w-3.5" :stroke-width="1.85" />
            </ActionIconButton>
            <ActionIconButton
              variant="info"
              tooltip="Email workflow link"
              @click="emailTarget = entry.item"
            >
              <Mail class="h-3.5 w-3.5" :stroke-width="1.85" />
            </ActionIconButton>
            <ActionIconButton
              variant="neutral"
              tooltip="View audit history"
              @click="historyTarget = entry.item"
            >
              <History class="h-3.5 w-3.5" :stroke-width="1.85" />
            </ActionIconButton>
            <ActionIconButton
              v-if="canCreateEdit"
              variant="neutral"
              tooltip="Duplicate workflow"
              @click="duplicateWorkflow(entry.item)"
            >
              <Copy class="h-3.5 w-3.5" :stroke-width="1.85" />
            </ActionIconButton>
            <ActionIconButton
              v-if="canDelete"
              variant="danger"
              tooltip="Delete workflow"
              class="ml-auto"
              @click="removeWorkflow(entry.item)"
            >
              <Trash2 class="h-3.5 w-3.5" :stroke-width="1.85" />
            </ActionIconButton>
          </div>
        </div>
      </div>
    </div>

    <!-- Visual Workflow / Chart / Mermaid Builder Modal -->
    <WorkflowBuilderModal
      v-if="builderOpen"
      :initial-kind="builderKind"
      :initial-code="builderCode"
      :is-edit="Boolean(editingItem)"
      :show-insert-png="false"
      :save-label="editingItem ? 'Update Flow' : 'Save Flow'"
      @close="closeBuilder"
      @save="handleBuilderSave"
    />

    <!-- Save New Workflow Details Modal -->
    <Teleport to="body">
      <div
        v-if="showSaveModal"
        class="fixed inset-0 z-[95] flex items-center justify-center bg-black/60 p-4 backdrop-blur-sm"
        @click.self="closeSaveModal"
      >
        <form
          @submit.prevent="submitNewWorkflow"
          class="w-full max-w-md rounded-2xl border border-[#DCEAE2] bg-white p-6 space-y-3.5 shadow-2xl text-xs dark:border-[#1E332B] dark:bg-[#121F1A]"
        >
          <div class="flex items-center justify-between">
            <h3 class="text-base font-bold text-[#10221B] dark:text-[#EDF5F0]">Save Workflow</h3>
            <!-- Gene - Dec, 22, 2026: Use close icon with tooltip on modal header -->
            <!-- <button type="button" @click="closeSaveModal" class="rounded p-1 text-[#4B6359] hover:bg-[#F6FAF8]">Close</button> -->
            <ActionIconButton variant="ghost" tooltip="Close" @click="closeSaveModal">
              <X class="h-4 w-4" :stroke-width="2" />
            </ActionIconButton>
          </div>

          <div>
            <label class="block font-semibold mb-1">Workflow Title</label>
            <input
              v-model="saveForm.title"
              type="text"
              required
              maxlength="250"
              placeholder="e.g. Job Dispatch & Billing Workflow"
              class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]"
            />
          </div>

          <div>
            <label class="block font-semibold mb-1">Description</label>
            <textarea
              v-model="saveForm.summary"
              rows="3"
              placeholder="What process or chart does this workflow show?"
              class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]"
            ></textarea>
          </div>

          <div class="grid grid-cols-2 gap-2.5">
            <div>
              <label class="block font-semibold mb-1">Category</label>
              <select v-model="saveForm.category_id" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]">
                <option :value="null">Uncategorized</option>
                <option v-for="c in categories" :key="c.id" :value="c.id">{{ c.name }}</option>
              </select>
            </div>
            <div>
              <label class="block font-semibold mb-1">Audience</label>
              <select v-model="saveForm.audience" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]">
                <option v-for="aud in allowedAudiences" :key="aud" :value="aud">{{ aud }}</option>
              </select>
            </div>
          </div>

          <div>
            <label class="block font-semibold mb-1">Status</label>
            <select v-model="saveForm.status" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]">
              <option value="draft">Draft</option>
              <option value="in_review">In Review</option>
              <option v-if="canPublish" value="published">Published (Visible in Public Menu)</option>
            </select>
          </div>

          <div class="flex justify-end gap-2 pt-2">
            <button type="button" :disabled="savingMeta" @click="closeSaveModal" class="myflo-btn-secondary !text-xs">
              Back to Canvas
            </button>
            <button type="submit" :disabled="savingMeta" class="myflo-btn-primary !text-xs">
              {{ savingMeta ? 'Saving...' : 'Create Workflow' }}
            </button>
          </div>
        </form>
      </div>
    </Teleport>

    <!-- Edit Existing Workflow Metadata Modal -->
    <Teleport to="body">
      <div
        v-if="detailsTarget"
        class="fixed inset-0 z-[95] flex items-center justify-center bg-black/60 p-4 backdrop-blur-sm"
        @click.self="closeDetailsModal"
      >
        <form
          @submit.prevent="submitDetailsUpdate"
          class="w-full max-w-md rounded-2xl border border-[#DCEAE2] bg-white p-6 space-y-3.5 shadow-2xl text-xs dark:border-[#1E332B] dark:bg-[#121F1A]"
        >
          <div class="flex items-center justify-between">
            <h3 class="text-base font-bold text-[#10221B] dark:text-[#EDF5F0]">Edit Workflow Details</h3>
            <!-- Gene - Dec, 22, 2026: Use close icon with tooltip on modal header -->
            <!-- <button type="button" @click="closeDetailsModal" class="rounded p-1 text-[#4B6359] hover:bg-[#F6FAF8]">Close</button> -->
            <ActionIconButton variant="ghost" tooltip="Close" @click="closeDetailsModal">
              <X class="h-4 w-4" :stroke-width="2" />
            </ActionIconButton>
          </div>

          <div>
            <label class="block font-semibold mb-1">Workflow Title</label>
            <input
              v-model="detailsForm.title"
              type="text"
              required
              maxlength="250"
              class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]"
            />
          </div>

          <div>
            <label class="block font-semibold mb-1">Description</label>
            <textarea
              v-model="detailsForm.summary"
              rows="3"
              class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]"
            ></textarea>
          </div>

          <div class="grid grid-cols-2 gap-2.5">
            <div>
              <label class="block font-semibold mb-1">Category</label>
              <select v-model="detailsForm.category_id" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]">
                <option :value="null">Uncategorized</option>
                <option v-for="c in categories" :key="c.id" :value="c.id">{{ c.name }}</option>
              </select>
            </div>
            <div>
              <label class="block font-semibold mb-1">Audience</label>
              <select v-model="detailsForm.audience" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]">
                <option v-for="aud in allowedAudiences" :key="aud" :value="aud">{{ aud }}</option>
              </select>
            </div>
          </div>

          <div>
            <label class="block font-semibold mb-1">Status</label>
            <select v-model="detailsForm.status" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]">
              <option value="draft">Draft</option>
              <option value="in_review">In Review</option>
              <option v-if="canPublish || detailsForm.status === 'published'" value="published">Published</option>
              <option v-if="canPublish || detailsForm.status === 'archived'" value="archived">Archived</option>
            </select>
          </div>

          <div class="flex justify-end gap-2 pt-2">
            <button type="button" :disabled="savingMeta" @click="closeDetailsModal" class="myflo-btn-secondary !text-xs">
              Cancel
            </button>
            <button type="submit" :disabled="savingMeta" class="myflo-btn-primary !text-xs">
              {{ savingMeta ? 'Saving...' : 'Save Details' }}
            </button>
          </div>
        </form>
      </div>
    </Teleport>

    <EmailDocumentModal
      v-if="emailTarget"
      :article="emailTarget"
      @close="emailTarget = null"
    />

    <!-- Gene - Dec 22, 2026: Per-record audit history drawer for workflows -->
    <RecordHistoryDrawer
      :open="Boolean(historyTarget)"
      entity-type="article"
      :entity-id="historyTarget?.id || ''"
      :title="historyTarget?.title || ''"
      :subtitle="historyTarget ? `/docs/${historyTarget.slug}` : ''"
      @close="historyTarget = null"
    />
  </div>
</template>

<script setup>
// import { BarChart3, GitBranch, LayoutTemplate, Pencil, Workflow } from 'lucide-vue-next'
// Gene - Dec, 22, 2026: Icons and tooltip button for workflow card and modal actions
import {
  BarChart3,
  Copy,
  Eye,
  FileText,
  GitBranch,
  History,
  LayoutTemplate,
  Mail,
  Pencil,
  SlidersHorizontal,
  Trash2,
  Workflow,
  X
} from 'lucide-vue-next'
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import ActionIconButton from '@/components/shared/ActionIconButton.vue'
import EmailDocumentModal from '@/components/shared/EmailDocumentModal.vue'
// Gene - Dec 22, 2026: Reusable per-record audit history drawer
import RecordHistoryDrawer from '@/components/shared/RecordHistoryDrawer.vue'
import WorkflowThumbnail from '@/components/shared/WorkflowThumbnail.vue'
import WorkflowBuilderModal from '@/components/studio/WorkflowBuilderModal.vue'
import { apiRequest } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import { useSearchStore } from '@/stores/search'
import { useStudioStore } from '@/stores/studio'
import { useUiStore } from '@/stores/ui'
import {
  CHART_TEMPLATES,
  MERMAID_TEMPLATES,
  WORKFLOW_TEMPLATES,
  countDiagramBlocks,
  extractPrimaryDiagram,
  replacePrimaryDiagram
} from '@/utils/workflowModel'

const emit = defineEmits(['refresh-counts'])
const auth = useAuthStore()
const ui = useUiStore()
const searchStore = useSearchStore()
const studioStore = useStudioStore()

const items = ref([])
const categories = ref([])
const loading = ref(true)
const qFilter = ref('')
const statusFilter = ref('all')
const audienceFilter = ref('')
const categoryFilter = ref('')
const kindFilter = ref('all')
const showTemplates = ref(false)
const templateKindFilter = ref('all')
const emailTarget = ref(null)
// Gene - Dec 22, 2026: Track workflow selected for audit history drawer
const historyTarget = ref(null)
let searchTimer = null

const builderOpen = ref(false)
const builderKind = ref('workflow')
const builderCode = ref('')
const editingItem = ref(null)
const pendingStarter = ref(null)
const pendingDiagram = ref(null)
const showSaveModal = ref(false)
const savingMeta = ref(false)
const detailsTarget = ref(null)

const saveForm = reactive({
  title: '',
  summary: '',
  category_id: null,
  audience: 'public',
  status: 'draft'
})

const detailsForm = reactive({
  title: '',
  summary: '',
  category_id: null,
  audience: 'public',
  status: 'draft'
})

const canCreateEdit = computed(() => auth.hasPermission('articles.create_edit'))
const canPublish = computed(() => auth.hasPermission('articles.publish'))
const canDelete = computed(() => auth.hasPermission('articles.delete'))
const allowedAudiences = computed(() =>
  ['public', 'internal', 'developer'].filter((aud) => auth.hasAudience(aud))
)

const starterTemplates = computed(() => {
  // Gene - Dec, 17, 2026: List myFLO product & business flows before general templates
  const wf = WORKFLOW_TEMPLATES.filter((t) => t.id !== 'blank')
    .slice()
    .sort((a, b) => Number(b.id.startsWith('myflo-')) - Number(a.id.startsWith('myflo-')))
    .map((t) => ({
      id: t.id,
      kind: 'workflow',
      name: t.name,
      description: t.description || `${t.spec.nodes.length} steps and ${t.spec.edges.length} arrows`,
      code: JSON.stringify(t.spec, null, 2)
    }))
  const ch = CHART_TEMPLATES.map((t) => ({
    id: t.id,
    kind: 'chart',
    name: t.name,
    description: `${t.spec.labels.length} data items (${t.spec.type})`,
    code: JSON.stringify(t.spec, null, 2)
  }))
  const mm = MERMAID_TEMPLATES.map((t) => ({
    id: t.id,
    kind: 'mermaid',
    name: `${t.name} (Mermaid)`,
    description: 'Editable Mermaid diagram definition',
    code: t.code
  }))
  // return [...wf, ...ch, ...mm]
  return [...wf, ...ch, ...mm]
})

const filteredStarterTemplates = computed(() =>
  templateKindFilter.value === 'all'
    ? starterTemplates.value
    : starterTemplates.value.filter((t) => t.kind === templateKindFilter.value)
)

const decoratedEntries = computed(() =>
  items.value.map((item) => {
    const diagram = extractPrimaryDiagram(item.content_md)
    const diagramCount = countDiagramBlocks(item.content_md)
    return {
      item,
      diagram,
      diagramCount,
      kind: diagram?.kind || 'workflow'
    }
  })
)

const filteredEntries = computed(() => {
  if (kindFilter.value === 'all') return decoratedEntries.value
  return decoratedEntries.value.filter((e) => e.kind === kindFilter.value)
})

function badgeClass(status) {
  return {
    published: 'bg-[#ECF7F1] text-[#0A8F5C] dark:bg-[#173026] dark:text-[#72CA9B]',
    draft: 'bg-blue-100 text-blue-800 dark:bg-blue-950/60 dark:text-blue-300',
    in_review: 'bg-purple-100 text-purple-800 dark:bg-purple-950/60 dark:text-purple-300',
    archived: 'bg-slate-200 text-slate-700 dark:bg-slate-800 dark:text-slate-300'
  }[status] || 'bg-slate-100 text-slate-700'
}

function formatStats(diagram, totalCount) {
  if (!diagram) return 'No diagram fence yet'
  const suffix = totalCount > 1 ? ` · ${totalCount} diagrams` : ''
  if (diagram.kind === 'workflow') {
    return `${diagram.stats.nodes} steps, ${diagram.stats.edges} arrows${suffix}`
  }
  if (diagram.kind === 'chart') {
    return `${diagram.stats.items} items (${diagram.stats.chartType})${suffix}`
  }
  return `${diagram.stats.lines} lines${suffix}`
}

async function loadWorkflows() {
  loading.value = true
  try {
    const qs = new URLSearchParams({
      is_workflow: 'true',
      status: statusFilter.value,
      include_content: 'true',
      limit: '50'
    })
    if (audienceFilter.value) qs.set('audience', audienceFilter.value)
    if (categoryFilter.value) qs.set('category', categoryFilter.value)
    if (qFilter.value.trim()) qs.set('q', qFilter.value.trim())
    const res = await apiRequest(`/api/v1/articles?${qs.toString()}`)
    items.value = res.items || []
    if (items.value.length === 0 && !qFilter.value.trim() && statusFilter.value === 'all' && !audienceFilter.value && !categoryFilter.value) {
      showTemplates.value = true
    }
  } catch (err) {
    ui.notify(err.message || 'Failed to load workflows', 'error')
  } finally {
    loading.value = false
  }
}

function debouncedLoad() {
  clearTimeout(searchTimer)
  searchTimer = setTimeout(loadWorkflows, 180)
}

function startBlank(kind) {
  editingItem.value = null
  pendingStarter.value = null
  builderKind.value = kind
  if (kind === 'workflow') {
    builderCode.value = JSON.stringify(WORKFLOW_TEMPLATES[1].spec, null, 2)
  } else if (kind === 'chart') {
    builderCode.value = JSON.stringify(CHART_TEMPLATES[0].spec, null, 2)
  } else {
    builderCode.value = MERMAID_TEMPLATES[0].code
  }
  builderOpen.value = true
}

function useStarterTemplate(tpl) {
  editingItem.value = null
  pendingStarter.value = { title: tpl.name, description: tpl.description }
  builderKind.value = tpl.kind
  builderCode.value = tpl.code
  builderOpen.value = true
}

function openEditFlow(entry) {
  editingItem.value = entry.item
  pendingStarter.value = null
  builderKind.value = entry.diagram?.kind || 'workflow'
  builderCode.value = entry.diagram?.code || ''
  builderOpen.value = true
}

function closeBuilder() {
  builderOpen.value = false
  editingItem.value = null
  pendingDiagram.value = null
  showSaveModal.value = false
}

async function handleBuilderSave(payload) {
  if (editingItem.value) {
    try {
      const nextMd = replacePrimaryDiagram(editingItem.value.content_md, payload.kind, payload.code)
      await apiRequest(`/api/v1/articles/${editingItem.value.id}`, {
        method: 'PATCH',
        body: {
          content_md: nextMd,
          expected_version: editingItem.value.edit_version || undefined,
          change_note: 'Updated workflow diagram'
        }
      })
      ui.notify('Workflow updated')
      closeBuilder()
      emit('refresh-counts')
      searchStore.loadSearchIndex(true)
      await loadWorkflows()
    } catch (err) {
      ui.notify(err.message || 'Failed to update workflow', 'error')
    }
    return
  }

  pendingDiagram.value = payload
  const extracted = extractPrimaryDiagram(`\`\`\`${payload.kind}\n${payload.code}\n\`\`\``)
  saveForm.title = extracted?.stats?.title || pendingStarter.value?.title || 'New Workflow'
  saveForm.summary = pendingStarter.value?.description || ''
  saveForm.category_id = categories.value[0]?.id || null
  saveForm.audience = allowedAudiences.value[0] || 'public'
  saveForm.status = canPublish.value ? 'published' : 'draft'
  showSaveModal.value = true
}

function closeSaveModal() {
  if (!savingMeta.value) {
    showSaveModal.value = false
  }
}

async function submitNewWorkflow() {
  if (!pendingDiagram.value || !saveForm.title.trim()) return
  savingMeta.value = true
  try {
    const desc = saveForm.summary.trim()
    const fence = replacePrimaryDiagram('', pendingDiagram.value.kind, pendingDiagram.value.code)
    const contentMd = desc ? `${desc}\n\n${fence}` : fence
    const docType = saveForm.audience === 'internal'
      ? 'internal_sop'
      : saveForm.audience === 'developer'
        ? 'dev_doc'
        : 'how_to'
    await apiRequest('/api/v1/articles', {
      method: 'POST',
      body: {
        title: saveForm.title.trim(),
        summary: desc,
        category_id: saveForm.category_id,
        audience: saveForm.audience,
        doc_type: docType,
        status: saveForm.status,
        is_workflow: true,
        tags: ['workflow', pendingDiagram.value.kind],
        content_md: contentMd,
        change_note: 'Created workflow in Workflows Studio'
      }
    })
    ui.notify(saveForm.status === 'published' ? 'Workflow saved and published' : 'Workflow saved as draft')
    closeBuilder()
    emit('refresh-counts')
    searchStore.loadSearchIndex(true)
    await loadWorkflows()
  } catch (err) {
    ui.notify(err.message || 'Failed to save workflow', 'error')
  } finally {
    savingMeta.value = false
  }
}

function openDetailsModal(item) {
  detailsTarget.value = item
  detailsForm.title = item.title || ''
  detailsForm.summary = item.summary || ''
  detailsForm.category_id = item.category_id || null
  detailsForm.audience = item.audience || 'public'
  detailsForm.status = item.status || 'draft'
}

function closeDetailsModal() {
  if (!savingMeta.value) {
    detailsTarget.value = null
  }
}

async function submitDetailsUpdate() {
  if (!detailsTarget.value || !detailsForm.title.trim()) return
  savingMeta.value = true
  try {
    await apiRequest(`/api/v1/articles/${detailsTarget.value.id}`, {
      method: 'PATCH',
      body: {
        title: detailsForm.title.trim(),
        summary: detailsForm.summary.trim(),
        category_id: detailsForm.category_id,
        audience: detailsForm.audience,
        status: detailsForm.status,
        expected_version: detailsTarget.value.edit_version || undefined,
        change_note: 'Updated workflow details'
      }
    })
    detailsTarget.value = null
    ui.notify('Workflow details updated')
    emit('refresh-counts')
    searchStore.loadSearchIndex(true)
    await loadWorkflows()
  } catch (err) {
    ui.notify(err.message || 'Failed to update workflow details', 'error')
  } finally {
    savingMeta.value = false
  }
}

async function duplicateWorkflow(item) {
  try {
    const copy = await apiRequest(`/api/v1/articles/${item.id}/duplicate`, { method: 'POST' })
    ui.notify(`Created draft copy "${copy.title}"`)
    emit('refresh-counts')
    await loadWorkflows()
  } catch (err) {
    ui.notify(err.message || 'Failed to copy workflow', 'error')
  }
}

async function removeWorkflow(item) {
  const ok = await ui.confirm({
    title: 'Delete Workflow?',
    message: `Permanently delete "${item.title}"? This cannot be undone.`,
    confirmLabel: 'Delete',
    tone: 'danger'
  })
  if (!ok) return
  try {
    await apiRequest(`/api/v1/articles/${item.id}`, { method: 'DELETE' })
    ui.notify('Workflow deleted')
    emit('refresh-counts')
    searchStore.loadSearchIndex(true)
    await loadWorkflows()
  } catch (err) {
    ui.notify(err.message || 'Failed to delete workflow', 'error')
  }
}

onMounted(async () => {
  try {
    const catRes = await apiRequest('/api/v1/categories')
    categories.value = catRes.items || []
  } catch {
    categories.value = []
  }
  await loadWorkflows()
})

onBeforeUnmount(() => clearTimeout(searchTimer))
</script>
