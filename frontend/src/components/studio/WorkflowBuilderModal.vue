<!-- Gene - Dec, 17, 2026: Visual Workflow, Data Chart, and Mermaid diagram builder modal with PNG export -->
<template>
  <Teleport to="body">
    <div
      class="fixed inset-0 z-[85] flex items-center justify-center bg-black/65 p-2 sm:p-4 backdrop-blur-sm"
      @click.self="handleClose"
    >
      <div class="flex h-[92vh] w-full max-w-[1340px] flex-col overflow-hidden rounded-2xl border border-[#DCEAE2] bg-white shadow-2xl dark:border-[#1E332B] dark:bg-[#121F1A]">
        <!-- Top Header -->
        <div class="flex flex-wrap items-center justify-between gap-2 border-b border-[#E2EDE7] bg-[#F6FAF8] px-4 py-2.5 dark:border-[#1E332B] dark:bg-[#0F1B17]">
          <div class="flex flex-wrap items-center gap-2">
            <div class="flex items-center rounded-xl border border-[#DCEAE2] bg-white p-0.5 text-xs dark:border-[#1E332B] dark:bg-[#121F1A]">
              <button
                type="button"
                @click="activeKind = 'workflow'"
                class="inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 font-semibold transition"
                :class="activeKind === 'workflow' ? 'bg-[#0A8F5C] text-white' : 'text-[#4B6359] hover:text-[#10221B] dark:text-[#98B3A7]'"
              >
                <Workflow class="h-3.5 w-3.5" />
                Visual Workflow
              </button>
              <button
                type="button"
                @click="activeKind = 'chart'"
                class="inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 font-semibold transition"
                :class="activeKind === 'chart' ? 'bg-[#0A8F5C] text-white' : 'text-[#4B6359] hover:text-[#10221B] dark:text-[#98B3A7]'"
              >
                <BarChart3 class="h-3.5 w-3.5" />
                Data Chart
              </button>
              <button
                type="button"
                @click="activeKind = 'mermaid'"
                class="inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 font-semibold transition"
                :class="activeKind === 'mermaid' ? 'bg-[#0A8F5C] text-white' : 'text-[#4B6359] hover:text-[#10221B] dark:text-[#98B3A7]'"
              >
                <GitBranch class="h-3.5 w-3.5" />
                Mermaid Code
              </button>
            </div>

            <select
              v-model="selectedTemplateId"
              @change="applySelectedTemplate"
              aria-label="Starter template"
              class="rounded-lg border border-[#DCEAE2] bg-white px-2.5 py-1.5 text-xs font-medium text-[#10221B] focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#EDF5F0]"
            >
              <option value="">Load starter template...</option>
              <option v-for="tpl in activeTemplateList" :key="tpl.id" :value="tpl.id">
                {{ tpl.name }}
              </option>
            </select>
          </div>

          <div class="flex flex-wrap items-center gap-1.5">
            <button
              type="button"
              :disabled="exporting"
              @click="downloadPng"
              class="myflo-btn-secondary !px-2.5 !py-1.5 !text-xs"
            >
              <Download class="h-3.5 w-3.5" />
              Download PNG
            </button>
            <!-- Gene - Dec, 17, 2026: Allow dedicated Workflows manager to hide Insert as PNG and customize Save text
            <button
              type="button"
              :disabled="exporting"
              @click="insertAsPng"
              class="myflo-btn-secondary !px-2.5 !py-1.5 !text-xs"
            >
              <ImagePlus class="h-3.5 w-3.5 text-[#0A8F5C]" />
              Insert as PNG
            </button>
            <button type="button" @click="handleClose" class="myflo-btn-secondary !px-2.5 !py-1.5 !text-xs">
              Cancel
            </button>
            <button type="button" @click="saveDiagram" class="myflo-btn-primary !px-3 !py-1.5 !text-xs">
              <Check class="h-3.5 w-3.5" />
              {{ isEdit ? 'Update Diagram' : 'Insert Diagram' }}
            </button>
            -->
            <button
              v-if="showInsertPng"
              type="button"
              :disabled="exporting"
              @click="insertAsPng"
              class="myflo-btn-secondary !px-2.5 !py-1.5 !text-xs"
            >
              <ImagePlus class="h-3.5 w-3.5 text-[#0A8F5C]" />
              Insert as PNG
            </button>
            <button type="button" @click="handleClose" class="myflo-btn-secondary !px-2.5 !py-1.5 !text-xs">
              Cancel
            </button>
            <button type="button" @click="saveDiagram" class="myflo-btn-primary !px-3 !py-1.5 !text-xs">
              <Check class="h-3.5 w-3.5" />
              {{ saveLabel || (isEdit ? 'Update Diagram' : 'Insert Diagram') }}
            </button>
          </div>
        </div>

        <!-- Tab 1: Visual Workflow Builder -->
        <div v-show="activeKind === 'workflow'" class="flex flex-1 flex-col overflow-hidden">
          <!-- Canvas Mini Toolbar -->
          <div class="flex flex-wrap items-center justify-between gap-2 border-b border-[#E2EDE7] bg-white px-4 py-1.5 text-xs dark:border-[#1E332B] dark:bg-[#121F1A]">
            <div class="flex flex-wrap items-center gap-1.5">
              <button
                type="button"
                @click="toolMode = 'select'; connectSourceId = ''"
                class="inline-flex items-center gap-1 rounded-lg border px-2.5 py-1 font-semibold transition"
                :class="toolMode === 'select'
                  ? 'border-[#0A8F5C] bg-[#ECF7F1] text-[#055C3A] dark:bg-[#173026] dark:text-[#72CA9B]'
                  : 'border-[#DCEAE2] text-[#4B6359] hover:bg-[#F6FAF8] dark:border-[#1E332B] dark:text-[#98B3A7]'"
              >
                <MousePointer2 class="h-3.5 w-3.5" />
                Select
              </button>
              <button
                type="button"
                @click="toolMode = 'connect'; connectSourceId = ''"
                class="inline-flex items-center gap-1 rounded-lg border px-2.5 py-1 font-semibold transition"
                :class="toolMode === 'connect'
                  ? 'border-[#0A8F5C] bg-[#ECF7F1] text-[#055C3A] dark:bg-[#173026] dark:text-[#72CA9B]'
                  : 'border-[#DCEAE2] text-[#4B6359] hover:bg-[#F6FAF8] dark:border-[#1E332B] dark:text-[#98B3A7]'"
              >
                <ArrowRight class="h-3.5 w-3.5" />
                Connect
              </button>

              <span class="mx-0.5 h-4 w-px bg-[#DCEAE2] dark:bg-[#1E332B]"></span>

              <button
                type="button"
                @click="runAutoLayout('LR')"
                class="rounded-lg border border-[#DCEAE2] px-2 py-1 font-medium text-[#10221B] hover:bg-[#F6FAF8] dark:border-[#1E332B] dark:text-[#EDF5F0] dark:hover:bg-[#172821]"
                title="Arrange left to right"
              >
                Auto L&rarr;R
              </button>
              <button
                type="button"
                @click="runAutoLayout('TB')"
                class="rounded-lg border border-[#DCEAE2] px-2 py-1 font-medium text-[#10221B] hover:bg-[#F6FAF8] dark:border-[#1E332B] dark:text-[#EDF5F0] dark:hover:bg-[#172821]"
                title="Arrange top to bottom"
              >
                Auto T&rarr;B
              </button>

              <span class="mx-0.5 h-4 w-px bg-[#DCEAE2] dark:bg-[#1E332B]"></span>

              <button
                type="button"
                :disabled="undoStack.length === 0"
                @click="undo"
                title="Undo (Ctrl+Z)"
                class="rounded-lg border border-[#DCEAE2] p-1 text-[#10221B] hover:bg-[#F6FAF8] disabled:opacity-40 dark:border-[#1E332B] dark:text-[#EDF5F0]"
              >
                <Undo2 class="h-3.5 w-3.5" />
              </button>
              <button
                type="button"
                :disabled="redoStack.length === 0"
                @click="redo"
                title="Redo (Ctrl+Shift+Z)"
                class="rounded-lg border border-[#DCEAE2] p-1 text-[#10221B] hover:bg-[#F6FAF8] disabled:opacity-40 dark:border-[#1E332B] dark:text-[#EDF5F0]"
              >
                <Redo2 class="h-3.5 w-3.5" />
              </button>
              <button
                type="button"
                @click="snapToGrid = !snapToGrid"
                class="inline-flex items-center gap-1 rounded-lg border px-2 py-1 font-medium transition"
                :class="snapToGrid
                  ? 'border-[#0A8F5C] bg-[#ECF7F1] text-[#055C3A] dark:bg-[#173026] dark:text-[#72CA9B]'
                  : 'border-[#DCEAE2] text-[#4B6359] dark:border-[#1E332B] dark:text-[#98B3A7]'"
              >
                <LayoutGrid class="h-3 w-3" />
                Snap
              </button>
            </div>

            <div class="flex items-center gap-1.5">
              <button
                type="button"
                @click="adjustZoom(-0.15)"
                :disabled="zoom <= 0.45"
                class="rounded-lg border border-[#DCEAE2] p-1 hover:bg-[#F6FAF8] disabled:opacity-40 dark:border-[#1E332B]"
                title="Zoom out"
              >
                <ZoomOut class="h-3.5 w-3.5" />
              </button>
              <span class="min-w-[44px] text-center font-mono text-[11px]">{{ Math.round(zoom * 100) }}%</span>
              <button
                type="button"
                @click="adjustZoom(0.15)"
                :disabled="zoom >= 1.6"
                class="rounded-lg border border-[#DCEAE2] p-1 hover:bg-[#F6FAF8] disabled:opacity-40 dark:border-[#1E332B]"
                title="Zoom in"
              >
                <ZoomIn class="h-3.5 w-3.5" />
              </button>
              <button
                type="button"
                @click="fitZoom"
                class="rounded-lg border border-[#DCEAE2] px-2 py-1 text-[11px] font-medium hover:bg-[#F6FAF8] dark:border-[#1E332B]"
              >
                Fit
              </button>
              <button
                type="button"
                @click="clearWorkflow"
                class="rounded-lg border border-red-200 px-2 py-1 text-[11px] font-semibold text-red-700 hover:bg-red-50 dark:border-red-900 dark:text-red-300 dark:hover:bg-red-950/30"
              >
                Clear
              </button>
            </div>
          </div>

          <!-- 3-Column Visual Workspace -->
          <div class="flex flex-1 overflow-hidden">
            <!-- Left Shape Palette -->
            <div class="w-44 shrink-0 overflow-y-auto border-r border-[#E2EDE7] bg-[#F6FAF8] p-3 space-y-2 text-xs dark:border-[#1E332B] dark:bg-[#0F1B17]">
              <div class="text-[10px] font-bold uppercase tracking-wider text-[#4B6359] dark:text-[#98B3A7]">
                Add Shape
              </div>
              <button
                v-for="shape in NODE_SHAPES"
                :key="shape.id"
                type="button"
                @click="addNode(shape)"
                class="flex w-full items-center gap-2 rounded-xl border border-[#DCEAE2] bg-white px-2.5 py-2 text-left font-semibold text-[#10221B] hover:border-[#0A8F5C] hover:bg-[#ECF7F1] dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#EDF5F0] dark:hover:bg-[#173026]"
              >
                <component :is="shapeIcon(shape.id)" class="h-3.5 w-3.5 shrink-0 text-[#0A8F5C]" />
                <span class="truncate">{{ shape.label }}</span>
              </button>

              <div class="pt-2 border-t border-[#E2EDE7] text-[11px] leading-relaxed text-[#4B6359] dark:border-[#1E332B] dark:text-[#98B3A7]">
                Drag any circle on a box edge to connect an arrow.
              </div>
              <div
                v-if="toolMode === 'connect'"
                class="rounded-xl border border-[#A9DFC3] bg-[#ECF7F1] p-2 text-[11px] text-[#055C3A] dark:border-[#1E332B] dark:bg-[#173026] dark:text-[#72CA9B]"
              >
                {{ connectSourceId ? 'Click a target shape to connect arrow.' : 'Click a source shape first.' }}
              </div>
            </div>

            <!-- Center Interactive SVG Stage -->
            <div
              ref="stageContainerRef"
              class="flex-1 overflow-auto bg-[#F0F5F2] p-4 dark:bg-[#08100D]"
              @click.self="clearSelection"
            >
              <div
                class="relative inline-block rounded-xl border border-[#DCEAE2] shadow-sm dark:border-[#1E332B]"
                :class="workflow.background === 'transparent' ? 'bg-white/70 dark:bg-[#121F1A]/70' : 'bg-white dark:bg-[#0F1B17]'"
              >
                <svg
                  ref="stageSvgRef"
                  :width="STAGE_W * zoom"
                  :height="STAGE_H * zoom"
                  :viewBox="`0 0 ${STAGE_W} ${STAGE_H}`"
                  class="block select-none"
                  @pointerdown="onStagePointerDown"
                  @pointermove="onStagePointerMove"
                  @pointerup="onStagePointerUp"
                  @pointercancel="onStagePointerUp"
                >
                  <defs>
                    <pattern id="stage-dot-grid" width="24" height="24" patternUnits="userSpaceOnUse">
                      <circle cx="12" cy="12" r="1.15" :fill="ui.dark ? '#1E332B' : '#DCEAE2'" />
                    </pattern>
                    <marker
                      v-for="ec in EDGE_COLORS"
                      :key="ec.id"
                      :id="`stage-arrow-${ec.id}`"
                      viewBox="0 0 10 10"
                      refX="8.5"
                      refY="5"
                      markerWidth="7"
                      markerHeight="7"
                      orient="auto-start-reverse"
                    >
                      <path d="M 0 1.2 L 9 5 L 0 8.8 z" :fill="ui.dark ? ec.darkStroke : ec.stroke" />
                    </marker>
                  </defs>

                  <rect
                    v-if="workflow.background === 'grid'"
                    x="0"
                    y="0"
                    :width="STAGE_W"
                    :height="STAGE_H"
                    fill="url(#stage-dot-grid)"
                    pointer-events="none"
                  />

                  <text
                    v-if="workflow.title"
                    x="24"
                    y="32"
                    font-size="16"
                    font-weight="700"
                    :fill="ui.dark ? '#EDF5F0' : '#10221B'"
                    pointer-events="none"
                  >
                    {{ workflow.title }}
                  </text>

                  <!-- Edges Layer -->
                  <g>
                    <g
                      v-for="edge in renderedEdges"
                      :key="edge.id"
                      class="cursor-pointer"
                      @pointerdown.stop="selectEdge(edge.id)"
                    >
                      <path
                        :d="edge.geom.path"
                        fill="none"
                        stroke="transparent"
                        stroke-width="16"
                      />
                      <path
                        :d="edge.geom.path"
                        fill="none"
                        :stroke="edge.stroke"
                        :stroke-width="selectedEdgeId === edge.id ? 3.2 : 2.2"
                        :stroke-dasharray="edge.style === 'dashed' ? '6 5' : undefined"
                        stroke-linecap="round"
                        :marker-end="edge.arrow === 'forward' || edge.arrow === 'both' ? `url(#stage-arrow-${edge.color})` : undefined"
                        :marker-start="edge.arrow === 'both' ? `url(#stage-arrow-${edge.color})` : undefined"
                      />
                      <g v-if="edge.label">
                        <rect
                          :x="edge.geom.labelX - edge.pillW / 2"
                          :y="edge.geom.labelY - 11"
                          :width="edge.pillW"
                          height="22"
                          rx="11"
                          ry="11"
                          :fill="ui.dark ? '#121F1A' : '#FFFFFF'"
                          :stroke="edge.stroke"
                          :stroke-width="selectedEdgeId === edge.id ? 2 : 1.3"
                        />
                        <text
                          :x="edge.geom.labelX"
                          :y="edge.geom.labelY + 4"
                          text-anchor="middle"
                          font-size="11"
                          font-weight="600"
                          :fill="ui.dark ? '#EDF5F0' : '#10221B'"
                        >
                          {{ edge.label }}
                        </text>
                      </g>
                    </g>

                    <!-- Live Connect Preview Line -->
                    <path
                      v-if="connectPreviewPath"
                      :d="connectPreviewPath"
                      fill="none"
                      stroke="#0A8F5C"
                      stroke-width="2.2"
                      stroke-dasharray="5 4"
                      marker-end="url(#stage-arrow-emerald)"
                      pointer-events="none"
                    />
                  </g>

                  <!-- Nodes Layer -->
                  <g>
                    <g
                      v-for="n in renderedNodes"
                      :key="n.id"
                      class="cursor-move"
                      @pointerdown.stop="onNodePointerDown($event, n)"
                      @dblclick.stop="focusNodeLabel(n.id)"
                    >
                      <!-- Selection Halo -->
                      <rect
                        v-if="selectedNodeId === n.id || connectSourceId === n.id"
                        :x="n.x - 5"
                        :y="n.y - 5"
                        :width="n.w + 10"
                        :height="n.h + 10"
                        rx="14"
                        ry="14"
                        fill="none"
                        :stroke="connectSourceId === n.id ? '#2563EB' : '#0A8F5C'"
                        stroke-width="2"
                        stroke-dasharray="5 3"
                      />

                      <!-- Shape Geometry -->
                      <rect
                        v-if="n.shape === 'pill'"
                        :x="n.x"
                        :y="n.y"
                        :width="n.w"
                        :height="n.h"
                        :rx="Math.min(n.h / 2, 32)"
                        :ry="Math.min(n.h / 2, 32)"
                        :fill="n.fill"
                        :stroke="n.stroke"
                        stroke-width="2"
                      />
                      <polygon
                        v-else-if="n.shape === 'diamond'"
                        :points="`${n.x + n.w / 2},${n.y} ${n.x + n.w},${n.y + n.h / 2} ${n.x + n.w / 2},${n.y + n.h} ${n.x},${n.y + n.h / 2}`"
                        :fill="n.fill"
                        :stroke="n.stroke"
                        stroke-width="2"
                        stroke-linejoin="round"
                      />
                      <path
                        v-else-if="n.shape === 'doc'"
                        :d="docShapePath(n)"
                        :fill="n.fill"
                        :stroke="n.stroke"
                        stroke-width="2"
                        stroke-linejoin="round"
                      />
                      <g v-else-if="n.shape === 'cylinder'">
                        <path :d="cylinderBodyPath(n)" :fill="n.fill" :stroke="n.stroke" stroke-width="2" />
                        <ellipse
                          :cx="n.x + n.w / 2"
                          :cy="n.y + cylinderRy(n)"
                          :rx="n.w / 2"
                          :ry="cylinderRy(n)"
                          :fill="n.fill"
                          :stroke="n.stroke"
                          stroke-width="2"
                        />
                      </g>
                      <rect
                        v-else-if="n.shape === 'note'"
                        :x="n.x"
                        :y="n.y"
                        :width="n.w"
                        :height="n.h"
                        rx="8"
                        ry="8"
                        :fill="n.fill"
                        :stroke="n.stroke"
                        stroke-width="2"
                        stroke-dasharray="6 4"
                      />
                      <rect
                        v-else
                        :x="n.x"
                        :y="n.y"
                        :width="n.w"
                        :height="n.h"
                        rx="12"
                        ry="12"
                        :fill="n.fill"
                        :stroke="n.stroke"
                        stroke-width="2"
                      />

                      <!-- Wrapped Node Label & Subtitle -->
                      <text
                        v-if="n.labelLines.length"
                        :x="n.x + n.w / 2"
                        :y="n.labelStartY"
                        text-anchor="middle"
                        font-size="13"
                        font-weight="700"
                        :fill="n.textFill"
                        pointer-events="none"
                      >
                        <tspan
                          v-for="(line, idx) in n.labelLines"
                          :key="`l-${idx}`"
                          :x="n.x + n.w / 2"
                          :dy="idx === 0 ? 0 : 16"
                        >
                          {{ line }}
                        </tspan>
                      </text>
                      <text
                        v-if="n.subLines.length"
                        :x="n.x + n.w / 2"
                        :y="n.subStartY"
                        text-anchor="middle"
                        font-size="11"
                        font-weight="500"
                        :fill="n.subFill"
                        pointer-events="none"
                      >
                        <tspan
                          v-for="(line, idx) in n.subLines"
                          :key="`s-${idx}`"
                          :x="n.x + n.w / 2"
                          :dy="idx === 0 ? 0 : 13"
                        >
                          {{ line }}
                        </tspan>
                      </text>

                      <!-- Port Handles (Visible when selected, hovered, or dragging connection) -->
                      <g v-if="selectedNodeId === n.id || hoveredNodeId === n.id || dragState?.type === 'connect'">
                        <circle
                          v-for="port in PORTS"
                          :key="port"
                          :cx="portCoord(n, port).x"
                          :cy="portCoord(n, port).y"
                          r="6"
                          fill="#FFFFFF"
                          stroke="#0A8F5C"
                          stroke-width="2"
                          class="cursor-crosshair"
                          @pointerdown.stop="onPortPointerDown($event, n, port)"
                        />
                      </g>

                      <!-- Corner Resize Handle -->
                      <rect
                        v-if="selectedNodeId === n.id"
                        :x="n.x + n.w - 6"
                        :y="n.y + n.h - 6"
                        width="11"
                        height="11"
                        rx="2"
                        fill="#0A8F5C"
                        stroke="#FFFFFF"
                        stroke-width="1.5"
                        class="cursor-nwse-resize"
                        @pointerdown.stop="onResizePointerDown($event, n)"
                      />
                    </g>
                  </g>
                </svg>
              </div>
            </div>

            <!-- Right Properties Inspector -->
            <div class="w-64 shrink-0 overflow-y-auto border-l border-[#E2EDE7] bg-[#F6FAF8] p-3.5 space-y-3.5 text-xs dark:border-[#1E332B] dark:bg-[#0F1B17]">
              <!-- Selected Node Inspector -->
              <template v-if="selectedNode">
                <div class="flex items-center justify-between">
                  <span class="font-bold uppercase tracking-wider text-[10px] text-[#0A8F5C]">Selected Step</span>
                  <div class="flex items-center gap-1">
                    <button
                      type="button"
                      @click="duplicateSelectedNode"
                      title="Duplicate step"
                      class="rounded p-1 text-[#4B6359] hover:bg-white dark:text-[#98B3A7] dark:hover:bg-[#121F1A]"
                    >
                      <Copy class="h-3.5 w-3.5" />
                    </button>
                    <button
                      type="button"
                      @click="deleteSelected"
                      title="Delete step"
                      class="rounded p-1 text-red-600 hover:bg-red-50 dark:text-red-400 dark:hover:bg-red-950/30"
                    >
                      <Trash2 class="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>

                <div>
                  <label class="block font-semibold mb-1">Label</label>
                  <input
                    ref="nodeLabelInputRef"
                    v-model="selectedNode.label"
                    type="text"
                    maxlength="120"
                    @focus="recordHistorySnapshot"
                    class="w-full rounded-lg border border-[#DCEAE2] bg-white px-2.5 py-1.5 dark:border-[#1E332B] dark:bg-[#121F1A]"
                  />
                </div>
                <div>
                  <!-- Gene - Dec, 17, 2026: Use multi-line description box for node subtitles
                  <label class="block font-semibold mb-1">Subtitle (optional)</label>
                  <input
                    v-model="selectedNode.subtitle"
                    type="text"
                    maxlength="120"
                    placeholder="Short helper text..."
                    @focus="recordHistorySnapshot"
                    class="w-full rounded-lg border border-[#DCEAE2] bg-white px-2.5 py-1.5 dark:border-[#1E332B] dark:bg-[#121F1A]"
                  />
                  -->
                  <label class="block font-semibold mb-1">Description / Subtitle (optional)</label>
                  <textarea
                    v-model="selectedNode.subtitle"
                    rows="2"
                    maxlength="120"
                    placeholder="Short description or step details..."
                    @focus="recordHistorySnapshot"
                    class="w-full rounded-lg border border-[#DCEAE2] bg-white px-2.5 py-1.5 text-xs dark:border-[#1E332B] dark:bg-[#121F1A]"
                  ></textarea>
                </div>

                <div>
                  <label class="block font-semibold mb-1.5">Shape</label>
                  <div class="grid grid-cols-2 gap-1.5">
                    <button
                      v-for="sh in NODE_SHAPES"
                      :key="sh.id"
                      type="button"
                      @click="changeNodeShape(selectedNode, sh)"
                      class="rounded-lg border px-2 py-1 text-left text-[11px] font-medium transition"
                      :class="selectedNode.shape === sh.id
                        ? 'border-[#0A8F5C] bg-[#ECF7F1] text-[#055C3A] dark:bg-[#173026] dark:text-[#72CA9B]'
                        : 'border-[#DCEAE2] bg-white text-[#4B6359] dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#98B3A7]'"
                    >
                      {{ sh.label }}
                    </button>
                  </div>
                </div>

                <div>
                  <label class="block font-semibold mb-1.5">Color</label>
                  <div class="grid grid-cols-4 gap-1.5">
                    <button
                      v-for="col in NODE_COLORS"
                      :key="col.id"
                      type="button"
                      :title="col.label"
                      @click="setNodeColor(selectedNode, col.id)"
                      class="flex h-7 items-center justify-center rounded-lg border-2 transition"
                      :style="{ backgroundColor: col.fill, borderColor: selectedNode.color === col.id ? col.stroke : '#DCEAE2' }"
                    >
                      <Check v-if="selectedNode.color === col.id" class="h-3.5 w-3.5" :style="{ color: col.stroke }" />
                    </button>
                  </div>
                </div>

                <div>
                  <label class="block font-semibold mb-1.5">Box Size</label>
                  <div class="grid grid-cols-3 gap-1.5">
                    <button
                      v-for="sz in [
                        { id: 'S', w: 144, h: 56 },
                        { id: 'M', w: 176, h: 72 },
                        { id: 'L', w: 224, h: 96 }
                      ]"
                      :key="sz.id"
                      type="button"
                      @click="setNodeSize(selectedNode, sz.w, sz.h)"
                      class="rounded-lg border border-[#DCEAE2] bg-white py-1 font-semibold hover:border-[#0A8F5C] dark:border-[#1E332B] dark:bg-[#121F1A]"
                    >
                      {{ sz.id }}
                    </button>
                  </div>
                </div>
              </template>

              <!-- Selected Edge Inspector -->
              <template v-else-if="selectedEdge">
                <div class="flex items-center justify-between">
                  <span class="font-bold uppercase tracking-wider text-[10px] text-[#0A8F5C]">Selected Arrow</span>
                  <button
                    type="button"
                    @click="deleteSelected"
                    title="Delete arrow"
                    class="rounded p-1 text-red-600 hover:bg-red-50 dark:text-red-400 dark:hover:bg-red-950/30"
                  >
                    <Trash2 class="h-3.5 w-3.5" />
                  </button>
                </div>

                <div>
                  <label class="block font-semibold mb-1">Arrow Label (optional)</label>
                  <input
                    v-model="selectedEdge.label"
                    type="text"
                    maxlength="80"
                    placeholder="Yes / No / Approved..."
                    @focus="recordHistorySnapshot"
                    class="w-full rounded-lg border border-[#DCEAE2] bg-white px-2.5 py-1.5 dark:border-[#1E332B] dark:bg-[#121F1A]"
                  />
                </div>

                <div>
                  <label class="block font-semibold mb-1.5">Line Style</label>
                  <div class="grid grid-cols-2 gap-1.5">
                    <button
                      type="button"
                      @click="setEdgeProp(selectedEdge, 'style', 'solid')"
                      class="rounded-lg border py-1 font-semibold"
                      :class="selectedEdge.style === 'solid' ? 'border-[#0A8F5C] bg-[#ECF7F1] text-[#055C3A]' : 'border-[#DCEAE2] bg-white'"
                    >
                      Solid
                    </button>
                    <button
                      type="button"
                      @click="setEdgeProp(selectedEdge, 'style', 'dashed')"
                      class="rounded-lg border py-1 font-semibold"
                      :class="selectedEdge.style === 'dashed' ? 'border-[#0A8F5C] bg-[#ECF7F1] text-[#055C3A]' : 'border-[#DCEAE2] bg-white'"
                    >
                      Dashed
                    </button>
                  </div>
                </div>

                <div>
                  <label class="block font-semibold mb-1.5">Arrowheads</label>
                  <div class="grid grid-cols-3 gap-1.5">
                    <button
                      v-for="ar in [
                        { id: 'forward', label: '->' },
                        { id: 'both', label: '<->' },
                        { id: 'none', label: '--' }
                      ]"
                      :key="ar.id"
                      type="button"
                      @click="setEdgeProp(selectedEdge, 'arrow', ar.id)"
                      class="rounded-lg border py-1 font-mono font-semibold"
                      :class="selectedEdge.arrow === ar.id ? 'border-[#0A8F5C] bg-[#ECF7F1] text-[#055C3A]' : 'border-[#DCEAE2] bg-white'"
                    >
                      {{ ar.label }}
                    </button>
                  </div>
                </div>

                <button
                  type="button"
                  @click="reverseEdge(selectedEdge)"
                  class="w-full rounded-lg border border-[#DCEAE2] bg-white py-1.5 font-semibold hover:border-[#0A8F5C] dark:border-[#1E332B] dark:bg-[#121F1A]"
                >
                  Reverse Direction
                </button>

                <div>
                  <label class="block font-semibold mb-1.5">Color</label>
                  <div class="grid grid-cols-6 gap-1.5">
                    <button
                      v-for="ec in EDGE_COLORS"
                      :key="ec.id"
                      type="button"
                      :title="ec.label"
                      @click="setEdgeProp(selectedEdge, 'color', ec.id)"
                      class="flex h-6 items-center justify-center rounded-md border-2"
                      :style="{ backgroundColor: ec.stroke, borderColor: selectedEdge.color === ec.id ? '#10221B' : 'transparent' }"
                    >
                      <Check v-if="selectedEdge.color === ec.id" class="h-3 w-3 text-white" />
                    </button>
                  </div>
                </div>
              </template>

              <!-- Diagram Settings when nothing is selected -->
              <template v-else>
                <div class="font-bold uppercase tracking-wider text-[10px] text-[#0A8F5C]">Workflow Settings</div>
                <div>
                  <label class="block font-semibold mb-1">Diagram Title</label>
                  <input
                    v-model="workflow.title"
                    type="text"
                    maxlength="120"
                    placeholder="e.g. Order Approval Flow"
                    class="w-full rounded-lg border border-[#DCEAE2] bg-white px-2.5 py-1.5 dark:border-[#1E332B] dark:bg-[#121F1A]"
                  />
                </div>
                <div>
                  <label class="block font-semibold mb-1.5">Background</label>
                  <div class="grid grid-cols-3 gap-1.5">
                    <button
                      v-for="bg in [
                        { id: 'grid', label: 'Grid' },
                        { id: 'plain', label: 'Clean' },
                        { id: 'transparent', label: 'Clear' }
                      ]"
                      :key="bg.id"
                      type="button"
                      @click="workflow.background = bg.id"
                      class="rounded-lg border py-1 font-medium"
                      :class="workflow.background === bg.id ? 'border-[#0A8F5C] bg-[#ECF7F1] text-[#055C3A]' : 'border-[#DCEAE2] bg-white dark:border-[#1E332B] dark:bg-[#121F1A]'"
                    >
                      {{ bg.label }}
                    </button>
                  </div>
                </div>
                <div class="rounded-xl border border-[#DCEAE2] bg-white p-3 space-y-1 text-[11px] text-[#4B6359] dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#98B3A7]">
                  <div><strong>Steps:</strong> {{ workflow.nodes.length }}</div>
                  <div><strong>Arrows:</strong> {{ workflow.edges.length }}</div>
                  <p class="pt-1">Click any step or arrow to rename, recolor, or delete it. Double-click a step to edit its text.</p>
                </div>
              </template>
            </div>
          </div>
        </div>

        <!-- Tab 2: Data Chart Builder -->
        <div v-show="activeKind === 'chart'" class="grid flex-1 grid-cols-1 lg:grid-cols-12 overflow-hidden">
          <div class="lg:col-span-5 overflow-y-auto border-b lg:border-b-0 lg:border-r border-[#E2EDE7] bg-[#F6FAF8] p-4 space-y-3 text-xs dark:border-[#1E332B] dark:bg-[#0F1B17]">
            <div>
              <label class="block font-semibold mb-1">Chart Title</label>
              <input
                v-model="chart.title"
                type="text"
                maxlength="120"
                class="w-full rounded-lg border border-[#DCEAE2] bg-white px-3 py-1.5 dark:border-[#1E332B] dark:bg-[#121F1A]"
              />
            </div>
            <div class="grid grid-cols-2 gap-2.5">
              <div>
                <label class="block font-semibold mb-1">Chart Type</label>
                <select
                  v-model="chart.type"
                  class="w-full rounded-lg border border-[#DCEAE2] bg-white px-2.5 py-1.5 dark:border-[#1E332B] dark:bg-[#121F1A]"
                >
                  <option value="bar">Bar</option>
                  <option value="horizontalBar">Horizontal Bar</option>
                  <option value="line">Line</option>
                  <option value="pie">Pie</option>
                  <option value="doughnut">Doughnut</option>
                </select>
              </div>
              <div>
                <label class="block font-semibold mb-1">Unit (optional)</label>
                <input
                  v-model="chart.unit"
                  type="text"
                  maxlength="16"
                  placeholder="e.g. %, mins, jobs"
                  class="w-full rounded-lg border border-[#DCEAE2] bg-white px-2.5 py-1.5 dark:border-[#1E332B] dark:bg-[#121F1A]"
                />
              </div>
            </div>

            <div class="space-y-2">
              <div class="flex items-center justify-between">
                <label class="font-semibold">Data Series</label>
                <button
                  type="button"
                  @click="addChartRow"
                  class="inline-flex items-center gap-1 rounded-lg border border-[#DCEAE2] bg-white px-2 py-1 text-[11px] font-semibold text-[#0A8F5C] hover:bg-[#ECF7F1] dark:border-[#1E332B] dark:bg-[#121F1A]"
                >
                  <Plus class="h-3 w-3" />
                  Add Row
                </button>
              </div>
              <div
                v-for="(row, idx) in chart.rows"
                :key="idx"
                class="flex items-center gap-1.5 rounded-xl border border-[#DCEAE2] bg-white p-1.5 dark:border-[#1E332B] dark:bg-[#121F1A]"
              >
                <input
                  v-model="row.color"
                  type="color"
                  aria-label="Series color"
                  class="h-7 w-7 shrink-0 cursor-pointer rounded border-0 bg-transparent p-0"
                />
                <input
                  v-model="row.label"
                  type="text"
                  placeholder="Label"
                  class="flex-1 min-w-0 rounded-md border border-[#DCEAE2] bg-[#F6FAF8] px-2 py-1 dark:border-[#1E332B] dark:bg-[#0B1411]"
                />
                <input
                  v-model.number="row.value"
                  type="number"
                  step="any"
                  class="w-20 rounded-md border border-[#DCEAE2] bg-[#F6FAF8] px-2 py-1 font-mono dark:border-[#1E332B] dark:bg-[#0B1411]"
                />
                <button
                  type="button"
                  :disabled="chart.rows.length <= 1"
                  @click="removeChartRow(idx)"
                  class="rounded p-1 text-red-600 hover:bg-red-50 disabled:opacity-40"
                >
                  <Trash2 class="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
          </div>

          <div class="lg:col-span-7 flex flex-col justify-center bg-white p-6 dark:bg-[#121F1A]">
            <div class="relative mx-auto h-[380px] w-full max-w-2xl rounded-2xl border border-[#E2EDE7] bg-white p-4 dark:border-[#1E332B] dark:bg-[#0F1B17]">
              <canvas ref="chartCanvasRef" aria-label="Chart preview"></canvas>
            </div>
          </div>
        </div>

        <!-- Tab 3: Mermaid Code Editor -->
        <div v-show="activeKind === 'mermaid'" class="grid flex-1 grid-cols-1 lg:grid-cols-12 overflow-hidden">
          <div class="lg:col-span-5 flex flex-col border-b lg:border-b-0 lg:border-r border-[#E2EDE7] bg-[#F6FAF8] p-4 space-y-3 text-xs dark:border-[#1E332B] dark:bg-[#0F1B17]">
            <div class="flex flex-wrap gap-1.5">
              <button
                v-for="mt in MERMAID_TEMPLATES"
                :key="mt.id"
                type="button"
                @click="mermaidCode = mt.code"
                class="rounded-lg border border-[#DCEAE2] bg-white px-2.5 py-1 text-[11px] font-semibold text-[#10221B] hover:border-[#0A8F5C] hover:bg-[#ECF7F1] dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#EDF5F0]"
              >
                {{ mt.name }}
              </button>
            </div>
            <textarea
              v-model="mermaidCode"
              spellcheck="false"
              class="flex-1 w-full min-h-[300px] resize-none rounded-xl border border-[#1E332B] bg-[#0F1B17] p-3 font-mono text-xs leading-relaxed text-[#E2EDE7] focus:outline-none"
            ></textarea>
          </div>

          <div class="lg:col-span-7 flex flex-col overflow-auto bg-white p-5 dark:bg-[#121F1A]">
            <div v-if="mermaidError" class="mb-3 rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-700 dark:border-red-900 dark:bg-red-950/40 dark:text-red-300">
              {{ mermaidError }}
            </div>
            <div
              ref="mermaidPreviewRef"
              class="flex flex-1 items-center justify-center rounded-2xl border border-[#E2EDE7] bg-white p-4 dark:border-[#1E332B] dark:bg-[#0F1B17]"
            ></div>
          </div>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
// Gene - Dec, 17, 2026: Interactive workflow diagram canvas, Chart.js editor, and Mermaid preview
import {
  ArrowRight,
  BarChart3,
  Check,
  Circle,
  Copy,
  Database,
  Diamond,
  Download,
  FileText,
  GitBranch,
  ImagePlus,
  LayoutGrid,
  MousePointer2,
  Plus,
  Redo2,
  Square,
  StickyNote,
  Trash2,
  Undo2,
  Workflow,
  ZoomIn,
  ZoomOut
} from 'lucide-vue-next'
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useUiStore } from '@/stores/ui'
import {
  CHART_TEMPLATES,
  EDGE_COLORS,
  MERMAID_TEMPLATES,
  NODE_COLORS,
  NODE_SHAPES,
  WORKFLOW_TEMPLATES,
  autoLayoutNodes,
  computeEdgeGeometry,
  exportSvgElementToPngBlob,
  getEdgeColorPreset,
  getNodeColorPreset,
  getNodePortPoint,
  parseChartSpec,
  parseWorkflowSpec,
  renderChartToCanvas,
  renderWorkflowSvgElement,
  wrapSvgText
} from '@/utils/workflowModel'

const STAGE_W = 1600
const STAGE_H = 1000
const PORTS = ['top', 'right', 'bottom', 'left']

// const props = defineProps({
//   initialKind: { type: String, default: 'workflow' },
//   initialCode: { type: String, default: '' },
//   isEdit: { type: Boolean, default: false }
// })
// Gene - Dec, 17, 2026: Support hiding PNG insert button and customizing Save button text
const props = defineProps({
  initialKind: { type: String, default: 'workflow' },
  initialCode: { type: String, default: '' },
  isEdit: { type: Boolean, default: false },
  showInsertPng: { type: Boolean, default: true },
  saveLabel: { type: String, default: '' }
})

const emit = defineEmits(['close', 'save', 'insert-image'])
const ui = useUiStore()

const activeKind = ref(['workflow', 'chart', 'mermaid'].includes(props.initialKind) ? props.initialKind : 'workflow')
const selectedTemplateId = ref('')
const exporting = ref(false)

// Workflow editor state
const workflow = reactive({
  v: 1,
  title: 'Workflow Diagram',
  background: 'grid',
  nodes: [],
  edges: []
})
const selectedNodeId = ref('')
const selectedEdgeId = ref('')
const hoveredNodeId = ref('')
const toolMode = ref('select')
const connectSourceId = ref('')
const snapToGrid = ref(true)
const zoom = ref(0.85)
const undoStack = ref([])
const redoStack = ref([])
const stageContainerRef = ref(null)
const stageSvgRef = ref(null)
const nodeLabelInputRef = ref(null)
const dragState = ref(null)

// Data chart editor state
const chart = reactive({
  title: 'Monthly Completed Jobs',
  type: 'bar',
  unit: '',
  rows: []
})
const chartCanvasRef = ref(null)
let chartInstance = null
let chartRenderTimer = null

// Mermaid editor state
const mermaidCode = ref(MERMAID_TEMPLATES[0].code)
const mermaidPreviewRef = ref(null)
const mermaidError = ref('')
let mermaidTimer = null

const activeTemplateList = computed(() => {
  if (activeKind.value === 'chart') return CHART_TEMPLATES
  if (activeKind.value === 'mermaid') return MERMAID_TEMPLATES
  return WORKFLOW_TEMPLATES
})

const selectedNode = computed(() => workflow.nodes.find((n) => n.id === selectedNodeId.value) || null)
const selectedEdge = computed(() => workflow.edges.find((e) => e.id === selectedEdgeId.value) || null)

function shapeIcon(shapeId) {
  return {
    pill: Circle,
    rect: Square,
    diamond: Diamond,
    doc: FileText,
    cylinder: Database,
    note: StickyNote
  }[shapeId] || Square
}

function snapVal(val) {
  return snapToGrid.value ? Math.round(val / 16) * 16 : Math.round(val)
}

function cloneWorkflowData() {
  return JSON.parse(
    JSON.stringify({
      title: workflow.title,
      background: workflow.background,
      nodes: workflow.nodes,
      edges: workflow.edges
    })
  )
}

function applyWorkflowData(data) {
  workflow.title = data.title || ''
  workflow.background = data.background || 'grid'
  workflow.nodes = Array.isArray(data.nodes) ? data.nodes : []
  workflow.edges = Array.isArray(data.edges) ? data.edges : []
  if (selectedNodeId.value && !workflow.nodes.some((n) => n.id === selectedNodeId.value)) {
    selectedNodeId.value = ''
  }
  if (selectedEdgeId.value && !workflow.edges.some((e) => e.id === selectedEdgeId.value)) {
    selectedEdgeId.value = ''
  }
}

function recordHistorySnapshot() {
  const snap = cloneWorkflowData()
  const serialized = JSON.stringify(snap)
  const top = undoStack.value[undoStack.value.length - 1]
  if (top && JSON.stringify(top) === serialized) return
  undoStack.value.push(snap)
  if (undoStack.value.length > 40) undoStack.value.shift()
  redoStack.value = []
}

function undo() {
  if (undoStack.value.length === 0) return
  redoStack.value.push(cloneWorkflowData())
  const prev = undoStack.value.pop()
  applyWorkflowData(prev)
}

function redo() {
  if (redoStack.value.length === 0) return
  undoStack.value.push(cloneWorkflowData())
  const next = redoStack.value.pop()
  applyWorkflowData(next)
}

function loadWorkflowSpecObj(spec) {
  workflow.title = spec.title || ''
  workflow.background = spec.background || 'grid'
  workflow.nodes = (spec.nodes || []).map((n) => ({ ...n }))
  workflow.edges = (spec.edges || []).map((e) => ({ ...e }))
  selectedNodeId.value = workflow.nodes[0]?.id || ''
  selectedEdgeId.value = ''
}

function loadChartSpecObj(spec) {
  chart.title = spec.title || ''
  chart.type = spec.type || 'bar'
  chart.unit = spec.unit || ''
  chart.rows = (spec.labels || []).map((lbl, idx) => ({
    label: lbl,
    value: Number(spec.values?.[idx] ?? 0),
    color: spec.colors?.[idx] || '#0A8F5C'
  }))
  if (chart.rows.length === 0) {
    chart.rows = [{ label: 'Item 1', value: 10, color: '#0A8F5C' }]
  }
}

function initFromProps() {
  loadWorkflowSpecObj(WORKFLOW_TEMPLATES[1].spec)
  loadChartSpecObj(CHART_TEMPLATES[0].spec)
  mermaidCode.value = MERMAID_TEMPLATES[0].code

  if (props.initialCode && props.initialCode.trim()) {
    if (activeKind.value === 'workflow') {
      const res = parseWorkflowSpec(props.initialCode)
      if (res.ok) loadWorkflowSpecObj(res.spec)
    } else if (activeKind.value === 'chart') {
      const res = parseChartSpec(props.initialCode)
      if (res.ok) loadChartSpecObj(res.spec)
    } else {
      mermaidCode.value = props.initialCode
    }
  }
}

function applySelectedTemplate() {
  const id = selectedTemplateId.value
  if (!id) return
  if (activeKind.value === 'workflow') {
    const found = WORKFLOW_TEMPLATES.find((t) => t.id === id)
    if (found) {
      recordHistorySnapshot()
      loadWorkflowSpecObj(found.spec)
    }
  } else if (activeKind.value === 'chart') {
    const found = CHART_TEMPLATES.find((t) => t.id === id)
    if (found) loadChartSpecObj(found.spec)
  } else {
    const found = MERMAID_TEMPLATES.find((t) => t.id === id)
    if (found) mermaidCode.value = found.code
  }
  selectedTemplateId.value = ''
}

function cylinderRy(node) {
  return Math.min(12, Math.max(7, node.h * 0.15))
}

function cylinderBodyPath(n) {
  const ry = cylinderRy(n)
  return [
    `M ${n.x} ${n.y + ry}`,
    `L ${n.x} ${n.y + n.h - ry}`,
    `A ${n.w / 2} ${ry} 0 0 0 ${n.x + n.w} ${n.y + n.h - ry}`,
    `L ${n.x + n.w} ${n.y + ry}`,
    'Z'
  ].join(' ')
}

function docShapePath(n) {
  const wave = Math.min(14, n.h * 0.16)
  return [
    `M ${n.x} ${n.y}`,
    `L ${n.x + n.w} ${n.y}`,
    `L ${n.x + n.w} ${n.y + n.h - wave}`,
    `Q ${n.x + n.w * 0.75} ${n.y + n.h - wave * 2} ${n.x + n.w * 0.5} ${n.y + n.h - wave * 0.7}`,
    `Q ${n.x + n.w * 0.25} ${n.y + n.h + wave * 0.5} ${n.x} ${n.y + n.h - wave * 0.7}`,
    'Z'
  ].join(' ')
}

function portCoord(node, port) {
  return getNodePortPoint(node, port)
}

const renderedNodes = computed(() =>
  workflow.nodes.map((n) => {
    const pal = getNodeColorPreset(n.color)
    const maxChars = Math.max(10, Math.floor((n.w - 22) / 7.5))
    const labelLines = wrapSvgText(n.label, maxChars, n.subtitle ? 2 : 3)
    const subLines = n.subtitle ? wrapSvgText(n.subtitle, maxChars + 2, 2) : []
    const totalH = labelLines.length * 16 + (subLines.length ? subLines.length * 13 + 4 : 0)
    const cyCenter = n.shape === 'cylinder' ? n.y + n.h / 2 + 5 : n.y + n.h / 2
    const labelStartY = cyCenter - totalH / 2 + 12
    const subStartY = labelStartY + labelLines.length * 16 + 2
    return {
      ...n,
      fill: ui.dark ? pal.darkFill : pal.fill,
      stroke: ui.dark ? pal.darkStroke : pal.stroke,
      textFill: ui.dark ? pal.darkText : pal.text,
      subFill: ui.dark ? pal.darkSubtext : pal.subtext,
      labelLines,
      subLines,
      labelStartY,
      subStartY
    }
  })
)

const renderedEdges = computed(() => {
  const nodeMap = new Map(workflow.nodes.map((n) => [n.id, n]))
  return workflow.edges
    .map((e) => {
      const fromNode = nodeMap.get(e.from)
      const toNode = nodeMap.get(e.to)
      if (!fromNode || !toNode) return null
      const ec = getEdgeColorPreset(e.color)
      const geom = computeEdgeGeometry(fromNode, toNode, e)
      const pillW = e.label ? Math.max(36, Math.min(200, e.label.length * 7 + 16)) : 0
      return {
        ...e,
        geom,
        stroke: ui.dark ? ec.darkStroke : ec.stroke,
        pillW
      }
    })
    .filter(Boolean)
})

const connectPreviewPath = computed(() => {
  if (!dragState.value || dragState.value.type !== 'connect') return ''
  const { startPt, curPt } = dragState.value
  return `M ${startPt.x} ${startPt.y} L ${curPt.x} ${curPt.y}`
})

function stagePointFromEvent(e) {
  const el = stageSvgRef.value
  if (!el) return { x: 0, y: 0 }
  const rect = el.getBoundingClientRect()
  return {
    x: (e.clientX - rect.left) / zoom.value,
    y: (e.clientY - rect.top) / zoom.value
  }
}

function nextNodeId() {
  let num = workflow.nodes.length + 1
  const ids = new Set(workflow.nodes.map((n) => n.id))
  while (ids.has(`n${num}`)) num += 1
  return `n${num}`
}

function nextEdgeId() {
  let num = workflow.edges.length + 1
  const ids = new Set(workflow.edges.map((e) => e.id))
  while (ids.has(`e${num}`)) num += 1
  return `e${num}`
}

function addNode(shapeDef) {
  recordHistorySnapshot()
  const idx = workflow.nodes.length
  const w = shapeDef.defaultW || 176
  const h = shapeDef.defaultH || 72
  const x = snapVal(96 + (idx % 4) * 56)
  const y = snapVal(96 + Math.floor(idx / 4) * 48 + (idx % 4) * 24)
  const colorMap = {
    pill: 'emerald',
    rect: 'blue',
    diamond: 'amber',
    doc: 'teal',
    cylinder: 'violet',
    note: 'slate'
  }
  const node = {
    id: nextNodeId(),
    shape: shapeDef.id,
    label: shapeDef.label,
    subtitle: '',
    x,
    y,
    w,
    h,
    color: colorMap[shapeDef.id] || 'emerald'
  }
  workflow.nodes.push(node)
  selectedNodeId.value = node.id
  selectedEdgeId.value = ''
}

function clearSelection() {
  selectedNodeId.value = ''
  selectedEdgeId.value = ''
  connectSourceId.value = ''
}

function selectEdge(edgeId) {
  selectedEdgeId.value = edgeId
  selectedNodeId.value = ''
  connectSourceId.value = ''
}

function onStagePointerDown() {
  clearSelection()
}

function onNodePointerDown(e, node) {
  if (toolMode.value === 'connect') {
    if (!connectSourceId.value) {
      connectSourceId.value = node.id
      selectedNodeId.value = node.id
      selectedEdgeId.value = ''
      return
    }
    if (connectSourceId.value !== node.id) {
      recordHistorySnapshot()
      const newEdge = {
        id: nextEdgeId(),
        from: connectSourceId.value,
        to: node.id,
        label: '',
        style: 'solid',
        arrow: 'forward',
        color: 'slate'
      }
      workflow.edges.push(newEdge)
      selectedEdgeId.value = newEdge.id
      selectedNodeId.value = ''
    }
    connectSourceId.value = ''
    return
  }

  selectedNodeId.value = node.id
  selectedEdgeId.value = ''
  const pt = stagePointFromEvent(e)
  dragState.value = {
    type: 'move',
    nodeId: node.id,
    startPt: pt,
    origX: node.x,
    origY: node.y,
    snapshot: cloneWorkflowData(),
    moved: false
  }
  stageSvgRef.value?.setPointerCapture?.(e.pointerId)
}

function onPortPointerDown(e, node, port) {
  const startPt = getNodePortPoint(node, port)
  dragState.value = {
    type: 'connect',
    fromId: node.id,
    fromPort: port,
    startPt,
    curPt: startPt
  }
  stageSvgRef.value?.setPointerCapture?.(e.pointerId)
}

function onResizePointerDown(e, node) {
  selectedNodeId.value = node.id
  selectedEdgeId.value = ''
  dragState.value = {
    type: 'resize',
    nodeId: node.id,
    startPt: stagePointFromEvent(e),
    origW: node.w,
    origH: node.h,
    snapshot: cloneWorkflowData(),
    moved: false
  }
  stageSvgRef.value?.setPointerCapture?.(e.pointerId)
}

function findDropNodeAndPort(pt, excludeId = '') {
  for (let i = workflow.nodes.length - 1; i >= 0; i -= 1) {
    const n = workflow.nodes[i]
    if (n.id === excludeId) continue
    if (pt.x >= n.x - 16 && pt.x <= n.x + n.w + 16 && pt.y >= n.y - 16 && pt.y <= n.y + n.h + 16) {
      let bestPort = 'left'
      let bestDist = Infinity
      for (const port of PORTS) {
        const p = getNodePortPoint(n, port)
        const d = Math.hypot(pt.x - p.x, pt.y - p.y)
        if (d < bestDist) {
          bestDist = d
          bestPort = port
        }
      }
      return { node: n, port: bestPort }
    }
  }
  return null
}

function onStagePointerMove(e) {
  const pt = stagePointFromEvent(e)
  if (!dragState.value) {
    const hit = findDropNodeAndPort(pt)
    hoveredNodeId.value = hit ? hit.node.id : ''
    return
  }

  if (dragState.value.type === 'move') {
    const node = workflow.nodes.find((n) => n.id === dragState.value.nodeId)
    if (!node) return
    const dx = pt.x - dragState.value.startPt.x
    const dy = pt.y - dragState.value.startPt.y
    const nextX = Math.max(8, Math.min(STAGE_W - node.w - 8, snapVal(dragState.value.origX + dx)))
    const nextY = Math.max(8, Math.min(STAGE_H - node.h - 8, snapVal(dragState.value.origY + dy)))
    if (nextX !== node.x || nextY !== node.y) {
      node.x = nextX
      node.y = nextY
      dragState.value.moved = true
    }
  } else if (dragState.value.type === 'resize') {
    const node = workflow.nodes.find((n) => n.id === dragState.value.nodeId)
    if (!node) return
    const dx = pt.x - dragState.value.startPt.x
    const dy = pt.y - dragState.value.startPt.y
    const nextW = Math.max(88, Math.min(480, snapVal(dragState.value.origW + dx)))
    const nextH = Math.max(44, Math.min(300, snapVal(dragState.value.origH + dy)))
    if (nextW !== node.w || nextH !== node.h) {
      node.w = nextW
      node.h = nextH
      dragState.value.moved = true
    }
  } else if (dragState.value.type === 'connect') {
    dragState.value.curPt = pt
  }
}

function onStagePointerUp(e) {
  if (!dragState.value) return
  const ds = dragState.value
  dragState.value = null
  try {
    stageSvgRef.value?.releasePointerCapture?.(e.pointerId)
  } catch {
    // Ignore pointer capture release errors
  }

  if ((ds.type === 'move' || ds.type === 'resize') && ds.moved && ds.snapshot) {
    undoStack.value.push(ds.snapshot)
    if (undoStack.value.length > 40) undoStack.value.shift()
    redoStack.value = []
  } else if (ds.type === 'connect') {
    const drop = findDropNodeAndPort(ds.curPt, ds.fromId)
    if (drop) {
      recordHistorySnapshot()
      const newEdge = {
        id: nextEdgeId(),
        from: ds.fromId,
        to: drop.node.id,
        label: '',
        style: 'solid',
        arrow: 'forward',
        color: 'slate',
        fromPort: ds.fromPort,
        toPort: drop.port
      }
      workflow.edges.push(newEdge)
      selectedEdgeId.value = newEdge.id
      selectedNodeId.value = ''
    }
  }
}

function focusNodeLabel(nodeId) {
  selectedNodeId.value = nodeId
  selectedEdgeId.value = ''
  nextTick(() => {
    nodeLabelInputRef.value?.focus()
    nodeLabelInputRef.value?.select?.()
  })
}

function changeNodeShape(node, shapeDef) {
  recordHistorySnapshot()
  node.shape = shapeDef.id
}

function setNodeColor(node, colorId) {
  recordHistorySnapshot()
  node.color = colorId
}

function setNodeSize(node, w, h) {
  recordHistorySnapshot()
  node.w = w
  node.h = h
}

function duplicateSelectedNode() {
  if (!selectedNode.value) return
  recordHistorySnapshot()
  const src = selectedNode.value
  const copy = {
    ...src,
    id: nextNodeId(),
    x: Math.min(STAGE_W - src.w - 16, src.x + 32),
    y: Math.min(STAGE_H - src.h - 16, src.y + 32)
  }
  workflow.nodes.push(copy)
  selectedNodeId.value = copy.id
}

function setEdgeProp(edge, key, val) {
  recordHistorySnapshot()
  edge[key] = val
}

function reverseEdge(edge) {
  recordHistorySnapshot()
  const oldFrom = edge.from
  const oldFromPort = edge.fromPort
  edge.from = edge.to
  edge.to = oldFrom
  edge.fromPort = edge.toPort
  edge.toPort = oldFromPort
}

function deleteSelected() {
  if (selectedNodeId.value) {
    recordHistorySnapshot()
    const targetId = selectedNodeId.value
    workflow.nodes = workflow.nodes.filter((n) => n.id !== targetId)
    workflow.edges = workflow.edges.filter((e) => e.from !== targetId && e.to !== targetId)
    selectedNodeId.value = ''
  } else if (selectedEdgeId.value) {
    recordHistorySnapshot()
    const targetId = selectedEdgeId.value
    workflow.edges = workflow.edges.filter((e) => e.id !== targetId)
    selectedEdgeId.value = ''
  }
}

function runAutoLayout(direction) {
  if (workflow.nodes.length === 0) return
  recordHistorySnapshot()
  workflow.nodes = autoLayoutNodes(workflow.nodes, workflow.edges, direction)
}

function clearWorkflow() {
  if (workflow.nodes.length === 0 && workflow.edges.length === 0) return
  recordHistorySnapshot()
  workflow.nodes = []
  workflow.edges = []
  selectedNodeId.value = ''
  selectedEdgeId.value = ''
}

function adjustZoom(delta) {
  zoom.value = Math.max(0.45, Math.min(1.6, Number((zoom.value + delta).toFixed(2))))
}

function fitZoom() {
  const el = stageContainerRef.value
  if (!el || workflow.nodes.length === 0) {
    zoom.value = 0.85
    return
  }
  let maxX = 480
  let maxY = 320
  for (const n of workflow.nodes) {
    if (n.x + n.w + 64 > maxX) maxX = n.x + n.w + 64
    if (n.y + n.h + 64 > maxY) maxY = n.y + n.h + 64
  }
  const fitX = (el.clientWidth - 40) / maxX
  const fitY = (el.clientHeight - 40) / maxY
  zoom.value = Math.max(0.45, Math.min(1.2, Number(Math.min(fitX, fitY).toFixed(2))))
}

function addChartRow() {
  const idx = chart.rows.length
  const palette = ['#0A8F5C', '#2563EB', '#D97706', '#E11D48', '#7C3AED', '#0D9488']
  chart.rows.push({
    label: `Item ${idx + 1}`,
    value: 10,
    color: palette[idx % palette.length]
  })
}

function removeChartRow(idx) {
  if (chart.rows.length <= 1) return
  chart.rows.splice(idx, 1)
}

function buildChartSpecObject() {
  return {
    v: 1,
    title: chart.title.trim(),
    type: chart.type,
    unit: chart.unit.trim(),
    labels: chart.rows.map((r, i) => String(r.label || '').trim() || `Item ${i + 1}`),
    values: chart.rows.map((r) => (Number.isFinite(Number(r.value)) ? Number(r.value) : 0)),
    colors: chart.rows.map((r) => r.color || '#0A8F5C')
  }
}

function buildWorkflowSpecObject() {
  const parsed = parseWorkflowSpec({
    v: 1,
    title: workflow.title,
    background: workflow.background,
    nodes: workflow.nodes,
    edges: workflow.edges
  })
  return parsed.ok
    ? parsed.spec
    : { v: 1, title: workflow.title, background: workflow.background, nodes: [], edges: [] }
}

async function refreshChartPreview() {
  if (activeKind.value !== 'chart' || !chartCanvasRef.value) return
  if (chartInstance) {
    chartInstance.destroy()
    chartInstance = null
  }
  try {
    chartInstance = await renderChartToCanvas(chartCanvasRef.value, buildChartSpecObject(), { dark: ui.dark })
  } catch {
    // Ignore transient chart errors while typing
  }
}

async function refreshMermaidPreview() {
  if (activeKind.value !== 'mermaid' || !mermaidPreviewRef.value) return
  const code = mermaidCode.value.trim()
  if (!code) {
    mermaidPreviewRef.value.textContent = ''
    mermaidError.value = ''
    return
  }
  try {
    const { default: mermaid } = await import('mermaid')
    mermaid.initialize({
      startOnLoad: false,
      securityLevel: 'strict',
      theme: ui.dark ? 'dark' : 'default',
      themeVariables: { primaryColor: '#ECF7F1', primaryBorderColor: '#0A8F5C' }
    })
    const { svg } = await mermaid.render(`mmd-prev-${Date.now().toString(36)}`, code)
    mermaidPreviewRef.value.innerHTML = svg
    mermaidError.value = ''
  } catch (err) {
    mermaidError.value = err?.message || 'Unable to parse Mermaid diagram'
  }
}

async function buildCurrentPngBlob() {
  if (activeKind.value === 'workflow') {
    const spec = buildWorkflowSpecObject()
    const svg = renderWorkflowSvgElement(spec, { dark: false, padding: 32, includeBackground: true })
    return exportSvgElementToPngBlob(svg, {
      scale: 2,
      background: spec.background === 'transparent' ? 'transparent' : '#FFFFFF'
    })
  }
  if (activeKind.value === 'chart') {
    if (!chartCanvasRef.value) throw new Error('Chart preview not ready')
    return new Promise((resolve, reject) => {
      chartCanvasRef.value.toBlob((blob) => {
        if (blob) resolve(blob)
        else reject(new Error('Could not render chart PNG'))
      }, 'image/png')
    })
  }
  const svgEl = mermaidPreviewRef.value?.querySelector('svg')
  if (!svgEl) throw new Error('Mermaid preview is empty or invalid')
  return exportSvgElementToPngBlob(svgEl, { scale: 2, background: '#FFFFFF' })
}

function diagramFilenameSlug() {
  const raw = activeKind.value === 'workflow' ? workflow.title : activeKind.value === 'chart' ? chart.title : 'mermaid-diagram'
  return (raw || 'diagram')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '') || 'diagram'
}

async function downloadPng() {
  exporting.value = true
  try {
    const blob = await buildCurrentPngBlob()
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `${diagramFilenameSlug()}.png`
    document.body.appendChild(a)
    a.click()
    a.remove()
    URL.revokeObjectURL(url)
  } catch (err) {
    ui.notify(err.message || 'PNG export failed', 'error')
  } finally {
    exporting.value = false
  }
}

async function insertAsPng() {
  exporting.value = true
  try {
    const blob = await buildCurrentPngBlob()
    const caption =
      (activeKind.value === 'workflow' ? workflow.title : activeKind.value === 'chart' ? chart.title : '') ||
      'Workflow Diagram'
    emit('insert-image', {
      blob,
      filename: `${diagramFilenameSlug()}.png`,
      caption
    })
  } catch (err) {
    ui.notify(err.message || 'PNG export failed', 'error')
  } finally {
    exporting.value = false
  }
}

function saveDiagram() {
  if (activeKind.value === 'workflow') {
    const spec = buildWorkflowSpecObject()
    if (spec.nodes.length === 0) {
      ui.notify('Add at least one step to the workflow before inserting', 'error')
      return
    }
    emit('save', { kind: 'workflow', code: JSON.stringify(spec, null, 2) })
    return
  }
  if (activeKind.value === 'chart') {
    const spec = buildChartSpecObject()
    if (spec.labels.length === 0) {
      ui.notify('Add at least one data row', 'error')
      return
    }
    emit('save', { kind: 'chart', code: JSON.stringify(spec, null, 2) })
    return
  }
  const code = mermaidCode.value.trim()
  if (!code) {
    ui.notify('Enter Mermaid diagram syntax first', 'error')
    return
  }
  emit('save', { kind: 'mermaid', code })
}

function handleClose() {
  emit('close')
}

function handleKeydown(e) {
  const tag = document.activeElement?.tagName
  const editingText = tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT'
  if (e.key === 'Escape') {
    if (connectSourceId.value || selectedNodeId.value || selectedEdgeId.value) {
      clearSelection()
      return
    }
    if (!editingText) handleClose()
    return
  }
  if (editingText || activeKind.value !== 'workflow') return
  if (e.key === 'Delete' || e.key === 'Backspace') {
    if (selectedNodeId.value || selectedEdgeId.value) {
      e.preventDefault()
      deleteSelected()
    }
  } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z') {
    e.preventDefault()
    if (e.shiftKey) redo()
    else undo()
  } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'y') {
    e.preventDefault()
    redo()
  }
}

watch(
  [() => activeKind.value, () => ui.dark, () => chart.title, () => chart.type, () => chart.unit, () => chart.rows],
  () => {
    if (activeKind.value !== 'chart') return
    clearTimeout(chartRenderTimer)
    chartRenderTimer = setTimeout(() => {
      nextTick(refreshChartPreview)
    }, 60)
  },
  { deep: true }
)

watch(
  [() => activeKind.value, () => ui.dark, () => mermaidCode.value],
  () => {
    if (activeKind.value !== 'mermaid') return
    clearTimeout(mermaidTimer)
    mermaidTimer = setTimeout(() => {
      nextTick(refreshMermaidPreview)
    }, 250)
  }
)

onMounted(() => {
  initFromProps()
  window.addEventListener('keydown', handleKeydown)
  nextTick(() => {
    if (activeKind.value === 'chart') refreshChartPreview()
    else if (activeKind.value === 'mermaid') refreshMermaidPreview()
  })
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', handleKeydown)
  clearTimeout(chartRenderTimer)
  clearTimeout(mermaidTimer)
  if (chartInstance) {
    chartInstance.destroy()
    chartInstance = null
  }
})
</script>
