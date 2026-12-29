<!-- Gene - Dec 12, 2026: Staff Authoring Studio layout with emerald sidebar navigation and triage count badge -->
<!-- Gene - Dec, 16, 2026: Added Templates, Media Library, mobile drawer toggle, shared studio store, and release badge -->
<template>
  <div class="min-h-[calc(100vh-var(--myflo-banner-h,0px))] flex flex-col md:flex-row bg-[#F6FAF8] dark:bg-[#0B1411]">
    <!-- Mobile Studio Top Bar -->
    <div class="flex items-center justify-between border-b border-[#E2EDE7] bg-white px-4 py-2.5 md:hidden dark:border-[#1E332B] dark:bg-[#121F1A]">
      <RouterLink to="/" class="flex items-center gap-2">
        <img src="/myflo-logo.png" alt="myFLO" class="h-5 w-auto" />
        <span class="rounded bg-[#ECF7F1] px-1.5 py-0.5 text-[10px] font-bold uppercase text-[#0A8F5C] dark:bg-[#1A2D26] dark:text-[#52B667]">
          Studio
        </span>
      </RouterLink>
      <button
        type="button"
        @click="mobileOpen = !mobileOpen"
        class="myflo-btn-secondary !px-2.5 !py-1 !text-xs"
      >
        <Menu class="h-4 w-4" />
        Menu
      </button>
    </div>

    <!--
    <aside
      :class="mobileOpen ? 'flex' : 'hidden md:flex'"
      class="w-full md:w-64 shrink-0 border-r border-[#E2EDE7] bg-white flex-col dark:border-[#1E332B] dark:bg-[#121F1A]"
    >
    -->
    <!-- Gene - Dec, 22, 2026: support icon-only collapsed width on desktop -->
    <aside
      :class="[
        mobileOpen ? 'flex' : 'hidden md:flex',
        sidebarCollapsed ? 'md:w-[68px]' : 'md:w-64'
      ]"
      class="w-full shrink-0 border-r border-[#E2EDE7] bg-white flex-col transition-[width] duration-200 dark:border-[#1E332B] dark:bg-[#121F1A]"
    >
      <div class="h-1 w-full myflo-hero-gradient hidden md:block"></div>
      <!--
      <div class="hidden md:flex items-center justify-between border-b border-[#E2EDE7] px-4 py-3.5 dark:border-[#1E332B]">
        <RouterLink to="/" class="flex items-center gap-2">
          <img src="/myflo-logo.png" alt="myFLO" class="h-6 w-auto" />
          <span class="rounded bg-[#ECF7F1] px-1.5 py-0.5 text-[10px] font-bold uppercase text-[#0A8F5C] dark:bg-[#1A2D26] dark:text-[#52B667]">
            Studio
          </span>
        </RouterLink>
      </div>
      -->
      <!-- Gene - Dec, 22, 2026: add sidebar collapse/expand icon button in desktop header -->
      <div
        class="hidden md:flex items-center border-b border-[#E2EDE7] py-3.5 dark:border-[#1E332B]"
        :class="sidebarCollapsed ? 'justify-center px-2' : 'justify-between px-4'"
      >
        <RouterLink v-if="!sidebarCollapsed" to="/" class="flex items-center gap-2 min-w-0">
          <img src="/myflo-logo.png" alt="myFLO" class="h-6 w-auto" />
          <span class="rounded bg-[#ECF7F1] px-1.5 py-0.5 text-[10px] font-bold uppercase text-[#0A8F5C] dark:bg-[#1A2D26] dark:text-[#52B667]">
            Studio
          </span>
        </RouterLink>
        <button
          type="button"
          @click="toggleSidebarCollapsed"
          :title="sidebarCollapsed ? 'Expand sidebar' : 'Collapse sidebar'"
          :aria-label="sidebarCollapsed ? 'Expand sidebar' : 'Collapse sidebar'"
          :aria-expanded="!sidebarCollapsed"
          class="rounded-lg p-1.5 text-[#4B6359] transition hover:bg-[#ECF7F1] hover:text-[#0A8F5C] dark:text-[#98B3A7] dark:hover:bg-[#172821]"
        >
          <PanelLeftOpen v-if="sidebarCollapsed" class="h-4 w-4" />
          <PanelLeftClose v-else class="h-4 w-4" />
        </button>
      </div>

      <!--
      <nav class="flex-1 space-y-1 p-3 text-sm">
        <RouterLink
          v-for="item in navItems"
          :key="item.to"
          :to="item.to"
          @click="mobileOpen = false"
          exact-active-class="bg-[#ECF7F1] text-[#0A8F5C] font-semibold dark:bg-[#1A2D26] dark:text-[#52B667]"
          class="flex items-center justify-between rounded-xl px-3 py-2.5 text-[#4B6359] transition hover:bg-[#F6FAF8] hover:text-[#10221B] dark:text-[#98B3A7] dark:hover:bg-[#172821]"
        >
          <span class="flex items-center gap-2.5">
            <component :is="item.icon" class="h-4 w-4" />
            <span>{{ item.label }}</span>
          </span>
          <span
            v-if="item.badge !== undefined && item.badge > 0"
            class="rounded-full bg-[#0A8F5C] px-2 py-0.5 text-[11px] font-bold text-white"
          >
            {{ item.badge }}
          </span>
        </RouterLink>

        <div v-if="auth.hasPermission('articles.create_edit')" class="pt-4 mt-4 border-t border-[#E2EDE7] dark:border-[#1E332B]">
          <RouterLink
            to="/studio/editor"
            @click="mobileOpen = false"
            class="myflo-btn-primary w-full"
          >
            <PlusCircle class="h-4 w-4" />
            New Article
          </RouterLink>
        </div>
      </nav>
      -->
      <!-- Gene - Dec, 22, 2026: hide nav labels on desktop when sidebar is collapsed -->
      <!--
      <nav :class="sidebarCollapsed ? 'md:px-2' : ''" class="flex-1 space-y-1 p-3 text-sm">
        <RouterLink
          v-for="item in navItems"
          :key="item.to"
          :to="item.to"
          :title="sidebarCollapsed ? (item.badge ? `${item.label} (${item.badge})` : item.label) : undefined"
          :aria-label="item.label"
          @click="mobileOpen = false"
          exact-active-class="bg-[#ECF7F1] text-[#0A8F5C] font-semibold dark:bg-[#1A2D26] dark:text-[#52B667]"
          :class="sidebarCollapsed ? 'justify-between px-3 md:justify-center md:px-0' : 'justify-between px-3'"
          class="relative flex items-center rounded-xl py-2.5 text-[#4B6359] transition hover:bg-[#F6FAF8] hover:text-[#10221B] dark:text-[#98B3A7] dark:hover:bg-[#172821]"
        >
          <span class="flex items-center gap-2.5">
            <component :is="item.icon" class="h-4 w-4 shrink-0" />
            <span :class="sidebarCollapsed ? 'md:hidden' : ''">{{ item.label }}</span>
          </span>
          <span
            v-if="item.badge !== undefined && item.badge > 0"
            :class="sidebarCollapsed ? 'md:hidden' : ''"
            class="rounded-full bg-[#0A8F5C] px-2 py-0.5 text-[11px] font-bold text-white"
          >
            {{ item.badge }}
          </span>
          <span
            v-if="sidebarCollapsed && item.badge !== undefined && item.badge > 0"
            class="hidden md:flex absolute top-1 right-1 min-w-[16px] h-4 items-center justify-center rounded-full bg-[#0A8F5C] px-1 text-[9px] font-bold text-white"
          >
            {{ item.badge }}
          </span>
        </RouterLink>

        <div v-if="auth.hasPermission('articles.create_edit')" class="pt-4 mt-4 border-t border-[#E2EDE7] dark:border-[#1E332B]">
          <RouterLink
            to="/studio/editor"
            :title="sidebarCollapsed ? 'New Article' : undefined"
            aria-label="New Article"
            @click="mobileOpen = false"
            :class="sidebarCollapsed ? 'md:!px-0 md:justify-center' : ''"
            class="myflo-btn-primary w-full"
          >
            <PlusCircle class="h-4 w-4 shrink-0" />
            <span :class="sidebarCollapsed ? 'md:hidden' : ''">New Article</span>
          </RouterLink>
        </div>
      </nav>
      -->
      <!-- Gene - Dec, 26, 2026: organize Studio sidebar into collapsible parent menus with nested submenus -->
      <nav :class="sidebarCollapsed ? 'md:px-2' : ''" class="flex-1 space-y-1 p-3 text-sm">
        <template v-for="entry in navEntries" :key="entry.key">
          <!-- Standalone top-level link (Dashboard) -->
          <RouterLink
            v-if="entry.type === 'link'"
            :to="entry.to"
            :title="sidebarCollapsed ? entry.label : undefined"
            :aria-label="entry.label"
            @click="mobileOpen = false"
            :class="[
              sidebarCollapsed ? 'justify-between px-3 md:justify-center md:px-0' : 'justify-between px-3',
              isItemActive(entry)
                ? 'bg-[#ECF7F1] text-[#0A8F5C] font-semibold dark:bg-[#1A2D26] dark:text-[#52B667]'
                : 'text-[#4B6359] hover:bg-[#F6FAF8] hover:text-[#10221B] dark:text-[#98B3A7] dark:hover:bg-[#172821]'
            ]"
            class="relative flex items-center rounded-xl py-2.5 transition"
          >
            <span class="flex items-center gap-2.5">
              <component :is="entry.icon" class="h-4 w-4 shrink-0" />
              <span :class="sidebarCollapsed ? 'md:hidden' : ''">{{ entry.label }}</span>
            </span>
          </RouterLink>

          <!-- Collapsible parent menu group -->
          <div v-else class="space-y-0.5">
            <button
              type="button"
              @click="toggleGroup(entry.key)"
              :aria-expanded="Boolean(openGroups[entry.key]) && !sidebarCollapsed"
              :aria-controls="`studio-nav-group-${entry.key}`"
              :title="sidebarCollapsed ? groupTooltip(entry) : undefined"
              :aria-label="entry.label"
              :class="[
                sidebarCollapsed ? 'justify-between px-3 md:justify-center md:px-0' : 'justify-between px-3',
                isGroupActive(entry) && (!openGroups[entry.key] || sidebarCollapsed)
                  ? 'bg-[#ECF7F1] text-[#0A8F5C] font-semibold dark:bg-[#1A2D26] dark:text-[#52B667]'
                  : isGroupActive(entry)
                    ? 'text-[#0A8F5C] font-semibold hover:bg-[#F6FAF8] dark:text-[#52B667] dark:hover:bg-[#172821]'
                    : 'text-[#4B6359] hover:bg-[#F6FAF8] hover:text-[#10221B] dark:text-[#98B3A7] dark:hover:bg-[#172821]'
              ]"
              class="relative flex w-full items-center rounded-xl py-2.5 text-left transition"
            >
              <span class="flex items-center gap-2.5 min-w-0">
                <component :is="entry.icon" class="h-4 w-4 shrink-0" />
                <span :class="sidebarCollapsed ? 'md:hidden' : ''" class="truncate">{{ entry.label }}</span>
              </span>

              <span :class="sidebarCollapsed ? 'md:hidden' : ''" class="flex items-center gap-1.5 shrink-0">
                <span
                  v-if="!openGroups[entry.key] && entry.badge > 0"
                  class="rounded-full bg-[#0A8F5C] px-2 py-0.5 text-[11px] font-bold text-white"
                >
                  {{ entry.badge }}
                </span>
                <ChevronDown
                  class="h-3.5 w-3.5 shrink-0 opacity-75 transition-transform duration-150"
                  :class="openGroups[entry.key] ? 'rotate-0' : '-rotate-90'"
                />
              </span>

              <span
                v-if="sidebarCollapsed && entry.badge > 0"
                class="hidden md:flex absolute top-1 right-1 min-w-[16px] h-4 items-center justify-center rounded-full bg-[#0A8F5C] px-1 text-[9px] font-bold text-white"
              >
                {{ entry.badge }}
              </span>
            </button>

            <!-- Nested submenu items -->
            <div
              v-show="openGroups[entry.key]"
              :id="`studio-nav-group-${entry.key}`"
              :class="sidebarCollapsed ? 'md:hidden' : ''"
              class="ml-4 space-y-0.5 border-l border-[#E2EDE7] pl-2.5 py-0.5 dark:border-[#1E332B]"
            >
              <RouterLink
                v-for="child in entry.children"
                :key="child.key"
                :to="child.to"
                :aria-label="child.label"
                @click="mobileOpen = false"
                :class="
                  isItemActive(child)
                    ? 'bg-[#ECF7F1] text-[#0A8F5C] font-semibold dark:bg-[#1A2D26] dark:text-[#52B667]'
                    : 'text-[#4B6359] hover:bg-[#F6FAF8] hover:text-[#10221B] dark:text-[#98B3A7] dark:hover:bg-[#172821]'
                "
                class="flex items-center justify-between rounded-lg px-2.5 py-2 text-[13px] transition"
              >
                <span class="flex items-center gap-2.5 min-w-0">
                  <component :is="child.icon" class="h-3.5 w-3.5 shrink-0" />
                  <span class="truncate">{{ child.label }}</span>
                </span>
                <span
                  v-if="child.badge !== undefined && child.badge > 0"
                  class="rounded-full bg-[#0A8F5C] px-2 py-0.5 text-[10px] font-bold text-white"
                >
                  {{ child.badge }}
                </span>
              </RouterLink>
            </div>
          </div>
        </template>

        <div v-if="auth.hasPermission('articles.create_edit')" class="pt-4 mt-4 border-t border-[#E2EDE7] dark:border-[#1E332B]">
          <RouterLink
            to="/studio/editor"
            :title="sidebarCollapsed ? 'New Article' : undefined"
            aria-label="New Article"
            @click="mobileOpen = false"
            :class="sidebarCollapsed ? 'md:!px-0 md:justify-center' : ''"
            class="myflo-btn-primary w-full"
          >
            <PlusCircle class="h-4 w-4 shrink-0" />
            <span :class="sidebarCollapsed ? 'md:hidden' : ''">New Article</span>
          </RouterLink>
        </div>
      </nav>

      <!--
      <div class="border-t border-[#E2EDE7] p-3 space-y-2 text-xs dark:border-[#1E332B]">
        <div class="flex items-center justify-between px-2">
          <div class="truncate">
            <div class="font-semibold text-[#10221B] dark:text-[#EDF5F0] truncate">{{ auth.user?.full_name }}</div>
            <div class="text-[11px] uppercase text-[#0A8F5C] font-bold">{{ auth.accessLevelName }}</div>
          </div>
          <button
            type="button"
            @click="ui.toggleDark()"
            class="rounded-lg p-1.5 text-[#4B6359] hover:bg-[#ECF7F1] dark:text-[#98B3A7]"
          >
            <Sun v-if="ui.dark" class="h-4 w-4" />
            <Moon v-else class="h-4 w-4" />
          </button>
        </div>
        <div class="flex gap-2">
          <RouterLink to="/" class="myflo-btn-secondary flex-1 !py-1.5 !text-xs">
            <ExternalLink class="h-3.5 w-3.5" />
            Public Site
          </RouterLink>
          <button type="button" @click="handleLogout" class="myflo-btn-secondary !px-2.5 !py-1.5 !text-xs text-red-600">
            <LogOut class="h-3.5 w-3.5" />
          </button>
        </div>
        <div v-if="runtime.releaseBadgeText" class="px-2 pt-1 font-mono text-[10px] text-[#4B6359] dark:text-[#98B3A7]">
          {{ runtime.releaseBadgeText }}
        </div>
      </div>
      -->
      <!-- Gene - Dec, 22, 2026: compact icon-only footer layout when collapsed on desktop -->
      <div :class="sidebarCollapsed ? 'md:px-2' : ''" class="border-t border-[#E2EDE7] p-3 space-y-2 text-xs dark:border-[#1E332B]">
        <div
          :class="sidebarCollapsed ? 'justify-between px-2 md:justify-center md:px-0' : 'justify-between px-2'"
          class="flex items-center"
        >
          <div :class="sidebarCollapsed ? 'md:hidden' : ''" class="truncate">
            <div class="font-semibold text-[#10221B] dark:text-[#EDF5F0] truncate">{{ auth.user?.full_name }}</div>
            <div class="text-[11px] uppercase text-[#0A8F5C] font-bold">{{ auth.accessLevelName }}</div>
          </div>
          <button
            type="button"
            @click="ui.toggleDark()"
            :title="ui.dark ? 'Switch to light mode' : 'Switch to dark mode'"
            :aria-label="ui.dark ? 'Switch to light mode' : 'Switch to dark mode'"
            class="rounded-lg p-1.5 text-[#4B6359] hover:bg-[#ECF7F1] dark:text-[#98B3A7]"
          >
            <Sun v-if="ui.dark" class="h-4 w-4" />
            <Moon v-else class="h-4 w-4" />
          </button>
        </div>
        <div :class="sidebarCollapsed ? 'flex gap-2 md:flex-col md:items-center md:gap-1.5' : 'flex gap-2'">
          <!-- Gene - Dec 26, 2026: Background Jobs Activity Drawer trigger with live running badge -->
          <button
            type="button"
            @click="jobsStore.openDrawer()"
            :title="jobsStore.activeCount ? `Background Jobs (${jobsStore.activeCount} active)` : 'Background Jobs'"
            aria-label="Background Jobs"
            :class="sidebarCollapsed ? 'md:w-full md:!px-0 md:justify-center' : ''"
            class="relative myflo-btn-secondary !px-2.5 !py-1.5 !text-xs"
          >
            <Activity class="h-3.5 w-3.5 shrink-0" :class="jobsStore.hasActive ? 'text-[#0A8F5C] animate-pulse' : ''" />
            <span
              v-if="jobsStore.activeCount > 0"
              class="rounded-full bg-[#0A8F5C] px-1.5 py-0.2 text-[9px] font-bold text-white"
            >
              {{ jobsStore.activeCount }}
            </span>
          </button>
          <RouterLink
            to="/"
            :title="sidebarCollapsed ? 'Public Site' : undefined"
            aria-label="Public Site"
            :class="sidebarCollapsed ? 'md:w-full md:!px-0 md:justify-center' : ''"
            class="myflo-btn-secondary flex-1 !py-1.5 !text-xs"
          >
            <ExternalLink class="h-3.5 w-3.5 shrink-0" />
            <span :class="sidebarCollapsed ? 'md:hidden' : ''">Public Site</span>
          </RouterLink>
          <button
            type="button"
            @click="handleLogout"
            title="Sign out"
            aria-label="Sign out"
            :class="sidebarCollapsed ? 'md:w-full md:!px-0 md:justify-center' : ''"
            class="myflo-btn-secondary !px-2.5 !py-1.5 !text-xs text-red-600"
          >
            <LogOut class="h-3.5 w-3.5 shrink-0" />
          </button>
        </div>
        <!-- Gene - Dec 22, 2026: Link footer version badge to Release Notes for developers and admins -->
        <RouterLink
          v-if="runtime.releaseBadgeText && auth.hasMenu('release_notes')"
          to="/studio/release-notes"
          :class="sidebarCollapsed ? 'md:hidden' : ''"
          class="block px-2 pt-1 font-mono text-[10px] text-[#4B6359] hover:text-[#0A8F5C] hover:underline dark:text-[#98B3A7] dark:hover:text-[#72CA9B]"
          title="View developer & admin Release Notes and Changelog"
        >
          {{ runtime.releaseBadgeText }}
        </RouterLink>
        <div
          v-else-if="runtime.releaseBadgeText"
          :class="sidebarCollapsed ? 'md:hidden' : ''"
          class="px-2 pt-1 font-mono text-[10px] text-[#4B6359] dark:text-[#98B3A7]"
        >
          {{ runtime.releaseBadgeText }}
        </div>
      </div>
    </aside>

    <!-- <div class="flex-1 min-w-0 p-4 sm:p-6 lg:p-8"> -->
    <!-- Gene - Dec, 22, 2026: tighten desktop padding slightly when sidebar is collapsed for extra room -->
    <!--
    <div
      class="flex-1 min-w-0"
      :class="sidebarCollapsed ? 'p-4 sm:p-5 lg:px-6 lg:py-5' : 'p-4 sm:p-6 lg:p-8'"
    >
    -->
    <!-- Gene - Dec, 25, 2026: prevent Studio child charts or wide tables from causing horizontal page scroll on mobile -->
    <div
      class="flex-1 min-w-0 overflow-x-hidden"
      :class="sidebarCollapsed ? 'p-4 sm:p-5 lg:px-6 lg:py-5' : 'p-4 sm:p-6 lg:p-8'"
    >
      <!-- Gene - Dec 27, 2026: Global top-bar Broker Alert Pill visible on other Studio pages when rules fire -->
      <div
        v-if="showGlobalBrokerAlertPill"
        class="mb-4 flex flex-wrap items-center justify-between gap-2 rounded-2xl border px-4 py-2.5 shadow-sm"
        :class="
          brokerAlerts.counts.critical > 0
            ? 'border-rose-300 bg-rose-50/90 dark:border-rose-800/80 dark:bg-rose-950/40'
            : 'border-amber-300 bg-amber-50/90 dark:border-amber-800/80 dark:bg-amber-950/40'
        "
      >
        <button
          type="button"
          data-studio-broker-alert-pill
          @click="brokerAlerts.openDrawer()"
          class="flex min-w-0 flex-1 flex-wrap items-center gap-2 text-left"
        >
          <span
            class="inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[11px] font-extrabold text-white"
            :class="brokerAlerts.counts.critical > 0 ? 'bg-rose-600' : 'bg-amber-500'"
          >
            <span class="relative flex h-2 w-2">
              <span class="absolute inline-flex h-full w-full animate-ping rounded-full bg-white opacity-80"></span>
              <span class="relative inline-flex h-2 w-2 rounded-full bg-white"></span>
            </span>
            <span>
              {{ brokerAlerts.counts.critical > 0 ? `${brokerAlerts.counts.critical} Critical` : `${brokerAlerts.counts.warning} Warning` }}
              Broker Alert{{ brokerAlerts.counts.total === 1 ? '' : 's' }}
            </span>
          </span>
          <span class="truncate text-xs font-semibold text-[#10221B] dark:text-[#EDF5F0]">
            {{ globalBrokerAlertPreview }}
          </span>
          <span class="text-[11px] font-bold text-[#0A8F5C] underline-offset-2 hover:underline dark:text-[#72CA9B]">
            Click to see cause
          </span>
        </button>

        <RouterLink
          to="/studio/broker-monitor"
          class="shrink-0 rounded-lg border border-[#DCEAE2] bg-white px-2.5 py-1 text-[11px] font-semibold text-[#10221B] transition hover:border-[#0A8F5C] hover:text-[#0A8F5C] dark:border-[#1E332B] dark:bg-[#121F1A] dark:text-[#EDF5F0]"
        >
          Open Monitor &rarr;
        </RouterLink>
      </div>

      <RouterView @refresh-counts="loadTriageCount" />
    </div>

    <!-- Gene - Dec 26, 2026: Slide-over Studio Background Jobs Activity drawer -->
    <BackgroundJobsDrawer />

    <!-- Gene - Dec 27, 2026: Global Broker Alert Cause Drawer for Studio pages outside Broker Monitor -->
    <BrokerAlertDrawer
      v-if="auth.hasMenu('broker_monitor') && route.name !== 'studio-broker-monitor'"
      :open="brokerAlerts.drawerOpen"
      :alerts="brokerAlerts.activeAlerts"
      :rules-by-id="brokerAlerts.rulesById"
      :snoozed-count="brokerAlerts.snoozedAlertsCount"
      :sound-enabled="brokerAlerts.soundEnabled"
      :desktop-enabled="brokerAlerts.desktopEnabled"
      :desktop-permission="brokerAlerts.desktopPermission"
      :recent-history="brokerAlerts.recentHistory"
      :is-on-monitor-page="false"
      @close="brokerAlerts.closeDrawer()"
      @toggle-sound="brokerAlerts.toggleSound()"
      @test-sound="brokerAlerts.testSound('critical')"
      @toggle-desktop="brokerAlerts.toggleDesktopNotifications()"
      @snooze="brokerAlerts.snoozeAlert($event, 15)"
      @clear-snoozes="brokerAlerts.clearSnoozes()"
      @open-monitor="openBrokerMonitorFromAlert"
      @inspect-row="openBrokerMonitorFromAlert"
    />
  </div>
</template>

<script setup>
// Gene - Dec 12, 2026: Studio navigation items and triage badge loading
// Gene - Dec, 16, 2026: Share studioStore analytics and include Templates & Media Library routes
// import { computed, onMounted, ref } from 'vue'
// import { useRouter } from 'vue-router'
// Gene - Dec, 22, 2026: watch route changes to auto-collapse sidebar on Database Map
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
// Gene - Dec, 26, 2026: add icons for collapsible parent menu groups and nested log items
import {
  Activity,
  BarChart3,
  // Gene - Dec, 23, 2026: Icon for Dev Playbook menu item
  BookMarked,
  BookOpen,
  // Gene - Dec 29, 2026: Icon for developer API Reference menu item
  Code2,
  ChevronDown,
  Cpu,
  // Gene - Dec 19, 2026: Icon for Database Map menu item
  Database,
  ExternalLink,
  FileClock,
  FileText,
  FolderInput,
  FolderTree,
  // Gene - Dec 22, 2026: Icon for Release Notes & Changelog menu item
  History,
  Images,
  Inbox,
  LayoutTemplate,
  LogOut,
  Mail,
  MailCheck,
  Menu,
  Moon,
  // Gene - Dec, 22, 2026: icons for sidebar collapse and expand
  PanelLeftClose,
  PanelLeftOpen,
  PlusCircle,
  ScrollText,
  // Gene - Dec 26, 2026: Icon for live Broker Monitor menu item
  Server,
  Settings,
  ShieldCheck,
  SlidersHorizontal,
  Sun,
  UploadCloud,
  // Gene - Dec, 17, 2026: Icon for dedicated Studio Workflows menu item
  Workflow
} from 'lucide-vue-next'
import BackgroundJobsDrawer from '@/components/studio/BackgroundJobsDrawer.vue'
// Gene - Dec 27, 2026: Global Broker Alert Cause Drawer & Pinia store for cross-Studio alert pills
import BrokerAlertDrawer from '@/components/studio/BrokerAlertDrawer.vue'
import { useAuthStore } from '@/stores/auth'
import { useBrokerAlertsStore } from '@/stores/brokerAlerts'
import { useJobsStore } from '@/stores/jobs'
import { useRuntimeStore } from '@/stores/runtime'
import { useStudioStore } from '@/stores/studio'
import { useUiStore } from '@/stores/ui'

const auth = useAuthStore()
const brokerAlerts = useBrokerAlertsStore()
const jobsStore = useJobsStore()
const runtime = useRuntimeStore()
const studio = useStudioStore()
const ui = useUiStore()
const router = useRouter()
const route = useRoute()
const mobileOpen = ref(false)
// Gene - Dec, 22, 2026: collapse sidebar on Database Map, expand on other menus, and allow manual toggle
// Gene - Dec 29, 2026: auto-collapse only on Database Map and preserve user expand/collapse state on all other pages
const sidebarCollapsed = ref(false)
const autoCollapsedBySchemaMap = ref(false)

watch(
  () => route.name,
  (name) => {
    if (name === 'studio-schema-map') {
      if (!sidebarCollapsed.value) {
        autoCollapsedBySchemaMap.value = true
      }
      sidebarCollapsed.value = true
    } else if (autoCollapsedBySchemaMap.value) {
      sidebarCollapsed.value = false
      autoCollapsedBySchemaMap.value = false
    }
    // Gene - Dec 27, 2026: Poll broker alerts in background when away from Broker Monitor, pause when Broker Monitor owns polling
    if (auth.hasMenu('broker_monitor')) {
      if (name === 'studio-broker-monitor') {
        brokerAlerts.stopBackgroundPolling()
      } else {
        brokerAlerts.startBackgroundPolling()
      }
    }
  },
  { immediate: true }
)

// Gene - Dec 27, 2026: Show top Studio alert pill on other Studio pages whenever broker alert rules fire
const showGlobalBrokerAlertPill = computed(
  () =>
    auth.hasMenu('broker_monitor') &&
    route.name !== 'studio-broker-monitor' &&
    brokerAlerts.counts.total > 0
)

const globalBrokerAlertPreview = computed(() => {
  const first = brokerAlerts.activeAlerts[0]
  if (!first) return ''
  const extra = brokerAlerts.activeAlerts.length - 1
  return extra > 0 ? `${first.appName}: ${first.message} (+${extra} more)` : `${first.appName}: ${first.message}`
})

function openBrokerMonitorFromAlert() {
  brokerAlerts.closeDrawer()
  router.push('/studio/broker-monitor')
}

function toggleSidebarCollapsed() {
  // Gene - Dec 29, 2026: Clear Database Map auto-collapse flag on manual toggle so user preference sticks across other pages
  autoCollapsedBySchemaMap.value = false
  sidebarCollapsed.value = !sidebarCollapsed.value
}

// Gene - Dec, 16, 2026: Filter sidebar navigation by the signed-in user's access level menus
/*
const navItems = computed(() => {
  // const base = [ ... ]
  // if (auth.isAdmin) { base.push(...) }
  const all = [
    { to: '/studio', label: 'Dashboard', icon: BarChart3, menuKey: 'dashboard' },
    { to: '/studio/import', label: 'Upload & Scan', icon: UploadCloud, menuKey: 'import' },
    { to: '/studio/triage', label: 'Import Triage', icon: Inbox, badge: studio.triageCount, menuKey: 'triage' },
    { to: '/studio/articles', label: 'All Articles', icon: FileText, menuKey: 'articles' },
    // Gene - Dec, 17, 2026: Dedicated Studio Workflows navigation menu item
    { to: '/studio/workflows', label: 'Workflows', icon: Workflow, menuKey: 'workflows' },
    // Gene - Dec 19, 2026: Studio Database Map navigation menu item
    { to: '/studio/schema-map', label: 'Database Map', icon: Database, menuKey: 'schema_map' },
    // Gene - Dec, 23, 2026: Developer and admin Dev Playbook menu item
    { to: '/studio/dev-playbook', label: 'Dev Playbook', icon: BookMarked, menuKey: 'dev_playbook' },
    // Gene - Dec 26, 2026: Live uniPaaS Broker Monitor menu item
    { to: '/studio/broker-monitor', label: 'Broker Monitor', icon: Server, menuKey: 'broker_monitor' },
    { to: '/studio/templates', label: 'Templates', icon: LayoutTemplate, menuKey: 'templates' },
    { to: '/studio/media', label: 'Media Library', icon: Images, menuKey: 'media' },
    { to: '/studio/categories', label: 'Categories', icon: FolderTree, menuKey: 'categories' },
    { to: '/studio/access', label: 'Access & Permissions', icon: ShieldCheck, menuKey: 'access_levels' },
    // Gene - Dec 17, 2026: Add Email Templates and Audit & Email Logs navigation items
    { to: '/studio/email-templates', label: 'Email Templates', icon: Mail, menuKey: 'email_templates' },
    { to: '/studio/audit-logs', label: 'Audit & Email Logs', icon: ScrollText, menuKey: 'audit_logs' },
    // Gene - Dec 22, 2026: Developer and admin only Release Notes & Changelog menu item
    { to: '/studio/release-notes', label: 'Release Notes', icon: History, menuKey: 'release_notes' },
    { to: '/studio/settings', label: 'Settings & Backup', icon: Settings, menuKey: 'settings' }
  ]
  return all.filter((item) => auth.hasMenu(item.menuKey))
})
*/
// Gene - Dec, 26, 2026: group Studio navigation into parent menus with expandable submenus (including Logs)
const NAV_GROUPS_STORAGE_KEY = 'myflo_studio_nav_groups'

function readSavedGroups() {
  try {
    const raw = window.localStorage.getItem(NAV_GROUPS_STORAGE_KEY)
    const parsed = raw ? JSON.parse(raw) : null
    if (parsed && typeof parsed === 'object') return parsed
  } catch {
    // Fall back to default open groups if storage is blocked
  }
  return { content: true, imports: false, ops: false, logs: false, admin: false }
}

const openGroups = ref(readSavedGroups())

function saveOpenGroups() {
  try {
    window.localStorage.setItem(NAV_GROUPS_STORAGE_KEY, JSON.stringify(openGroups.value))
  } catch {
    // Ignore storage write errors in private windows
  }
}

const navEntries = computed(() => {
  const entries = []
  if (auth.hasMenu('dashboard')) {
    entries.push({
      type: 'link',
      key: 'dashboard',
      path: '/studio',
      to: '/studio',
      label: 'Dashboard',
      icon: BarChart3
    })
  }

  const canAudit = auth.hasPermission('audit.view')
  const canEmailLogs = auth.hasPermission('email_logs.view')

  const groups = [
    {
      key: 'content',
      label: 'Content',
      icon: BookOpen,
      children: [
        { key: 'articles', path: '/studio/articles', to: '/studio/articles', label: 'All Articles', icon: FileText, menuKey: 'articles' },
        { key: 'workflows', path: '/studio/workflows', to: '/studio/workflows', label: 'Workflows', icon: Workflow, menuKey: 'workflows' },
        { key: 'categories', path: '/studio/categories', to: '/studio/categories', label: 'Categories', icon: FolderTree, menuKey: 'categories' },
        { key: 'templates', path: '/studio/templates', to: '/studio/templates', label: 'Templates', icon: LayoutTemplate, menuKey: 'templates' },
        { key: 'media', path: '/studio/media', to: '/studio/media', label: 'Media Library', icon: Images, menuKey: 'media' }
      ]
    },
    {
      key: 'imports',
      label: 'Imports',
      icon: FolderInput,
      children: [
        { key: 'import', path: '/studio/import', to: '/studio/import', label: 'Upload & Scan', icon: UploadCloud, menuKey: 'import' },
        { key: 'triage', path: '/studio/triage', to: '/studio/triage', label: 'Import Triage', icon: Inbox, badge: studio.triageCount, menuKey: 'triage' }
      ]
    },
    {
      key: 'ops',
      label: 'Tools & Ops',
      icon: Cpu,
      children: [
        { key: 'broker_monitor', path: '/studio/broker-monitor', to: '/studio/broker-monitor', label: 'Broker Monitor', icon: Server, badge: brokerAlerts.counts.total, menuKey: 'broker_monitor' },
        { key: 'schema_map', path: '/studio/schema-map', to: '/studio/schema-map', label: 'Database Map', icon: Database, menuKey: 'schema_map' },
        { key: 'dev_playbook', path: '/studio/dev-playbook', to: '/studio/dev-playbook', label: 'Dev Playbook', icon: BookMarked, menuKey: 'dev_playbook' },
        // Gene - Dec 29, 2026: Developer API Reference submenu item
        { key: 'api_catalog', path: '/studio/api-catalog', to: '/studio/api-catalog', label: 'API Reference', icon: Code2, menuKey: 'api_catalog' }
      ]
    },
    {
      key: 'logs',
      label: 'Logs',
      icon: ScrollText,
      children: [
        {
          key: 'audit_logs',
          path: '/studio/audit-logs',
          to: '/studio/audit-logs',
          label: 'Audit Logs',
          icon: FileClock,
          menuKey: 'audit_logs',
          queryTab: 'audit',
          visible: canAudit || !canEmailLogs
        },
        {
          key: 'email_logs',
          path: '/studio/audit-logs',
          to: { path: '/studio/audit-logs', query: { tab: 'email' } },
          label: 'Email Logs',
          icon: MailCheck,
          menuKey: 'audit_logs',
          queryTab: 'email',
          visible: canEmailLogs
        },
        {
          key: 'release_notes',
          path: '/studio/release-notes',
          to: '/studio/release-notes',
          label: 'Release Changelogs',
          icon: History,
          menuKey: 'release_notes'
        }
      ]
    },
    {
      key: 'admin',
      label: 'Administration',
      icon: SlidersHorizontal,
      children: [
        { key: 'access_levels', path: '/studio/access', to: '/studio/access', label: 'Access & Permissions', icon: ShieldCheck, menuKey: 'access_levels' },
        { key: 'email_templates', path: '/studio/email-templates', to: '/studio/email-templates', label: 'Email Templates', icon: Mail, menuKey: 'email_templates' },
        { key: 'settings', path: '/studio/settings', to: '/studio/settings', label: 'Settings & Backup', icon: Settings, menuKey: 'settings' }
      ]
    }
  ]

  for (const group of groups) {
    const visibleChildren = group.children.filter(
      (child) => auth.hasMenu(child.menuKey) && child.visible !== false
    )
    if (visibleChildren.length === 0) continue
    const badge = visibleChildren.reduce((sum, child) => sum + Number(child.badge || 0), 0)
    entries.push({
      type: 'group',
      key: group.key,
      label: group.label,
      icon: group.icon,
      badge,
      children: visibleChildren
    })
  }
  return entries
})

function isItemActive(item) {
  const currentPath = route.path.replace(/\/+$/, '') || '/'
  if (currentPath !== item.path) return false
  if (item.queryTab === 'email') {
    return route.query.tab === 'email' || !auth.hasPermission('audit.view')
  }
  if (item.queryTab === 'audit') {
    return route.query.tab !== 'email'
  }
  return true
}

function isGroupActive(group) {
  return group.children.some((child) => isItemActive(child))
}

function groupTooltip(group) {
  const names = group.children.map((c) => c.label).join(', ')
  return group.badge > 0 ? `${group.label} (${group.badge}): ${names}` : `${group.label}: ${names}`
}

function toggleGroup(key) {
  if (sidebarCollapsed.value && !mobileOpen.value) {
    // Gene - Dec 29, 2026: Clear Database Map auto-collapse flag when expanding from a collapsed rail group click
    autoCollapsedBySchemaMap.value = false
    sidebarCollapsed.value = false
    openGroups.value = { ...openGroups.value, [key]: true }
    saveOpenGroups()
    return
  }
  openGroups.value = { ...openGroups.value, [key]: !openGroups.value[key] }
  saveOpenGroups()
}

// Keep the active route's parent group expanded when navigating via links or quick search
watch(
  [() => route.path, () => route.query.tab, navEntries],
  () => {
    for (const entry of navEntries.value) {
      if (entry.type === 'group' && isGroupActive(entry) && !openGroups.value[entry.key]) {
        openGroups.value = { ...openGroups.value, [entry.key]: true }
      }
    }
  },
  { immediate: true }
)

async function loadTriageCount() {
  await studio.loadAnalytics(true)
}

async function handleLogout() {
  jobsStore.reset()
  brokerAlerts.reset()
  await auth.logout()
  router.push('/')
}

// onMounted(() => {
//   studio.loadAnalytics()
// })
// Gene - Dec, 25, 2026: skip analytics fetch when user has neither dashboard nor triage menu access
onMounted(() => {
  if (auth.hasMenu('dashboard') || auth.hasMenu('triage')) {
    studio.loadAnalytics()
  }
  // Gene - Dec 26, 2026: Load active background jobs indicator on Studio boot
  jobsStore.loadJobs({ silent: true })
})

onBeforeUnmount(() => {
  jobsStore.stopPolling()
  brokerAlerts.stopBackgroundPolling()
  brokerAlerts.restoreDocumentTitle()
})
</script>
