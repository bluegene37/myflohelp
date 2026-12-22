<!-- Gene - Dec 14, 2026: Persistent top staging/testing banner with live CSS height tracking -->
<template>
  <div
    v-if="runtime.showStagingBanner"
    ref="bannerRef"
    role="status"
    aria-live="polite"
    class="no-print sticky top-0 z-50 border-b border-amber-400/40 bg-gradient-to-r from-[#78350F] via-[#92400E] to-[#78350F] text-[#FEF3C7] shadow-sm"
  >
    <div class="mx-auto flex max-w-7xl items-center justify-between gap-3 px-4 py-1.5 text-xs sm:px-6">
      <div class="flex flex-wrap items-center gap-2 min-w-0">
        <span class="inline-flex items-center gap-1.5 rounded-full bg-amber-400 px-2 py-0.5 text-[10px] font-extrabold uppercase tracking-wide text-[#451A03] shrink-0">
          <span class="h-1.5 w-1.5 rounded-full bg-[#451A03] animate-pulse"></span>
          {{ runtime.bannerLabel }}
        </span>

        <span class="font-medium leading-snug text-[#FEF3C7]">
          {{ runtime.bannerMessage }}
        </span>

        <!-- Gene - Dec, 22, 2026: removed Vercel and git pills after moving to web20 only
        <span
          v-if="runtime.isVercel"
          class="hidden sm:inline-flex items-center rounded border border-amber-300/40 bg-black/20 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-amber-200"
        >
          Vercel
        </span>

        <span
          v-if="runtime.gitBranch || runtime.gitSha"
          class="hidden md:inline-flex items-center gap-1 rounded border border-amber-300/30 bg-black/20 px-1.5 py-0.5 font-mono text-[10px] text-amber-100"
        >
          <span v-if="runtime.gitBranch">{{ runtime.gitBranch }}</span>
          <span v-if="runtime.gitBranch && runtime.gitSha">@</span>
          <span v-if="runtime.gitSha">{{ runtime.gitSha }}</span>
        </span>
        -->
        <!-- Gene - Dec, 16, 2026: Show current build version in staging banner -->
        <span
          v-if="runtime.releaseBadgeText"
          class="hidden lg:inline-flex items-center rounded border border-amber-300/30 bg-black/20 px-1.5 py-0.5 font-mono text-[10px] text-amber-100"
        >
          {{ runtime.releaseBadgeText }}
        </span>
      </div>

      <button
        type="button"
        @click="runtime.dismissBanner()"
        aria-label="Dismiss staging banner for this session"
        title="Dismiss banner for this session"
        class="shrink-0 rounded-md p-1 text-amber-200 transition hover:bg-white/10 hover:text-white focus:outline-none focus:ring-2 focus:ring-amber-300"
      >
        <X class="h-3.5 w-3.5" />
      </button>
    </div>
  </div>
</template>

<script setup>
// Gene - Dec 14, 2026: Measure staging banner height into --myflo-banner-h so sticky nav and TOC offset cleanly
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { X } from 'lucide-vue-next'
import { useRuntimeStore } from '@/stores/runtime'

const runtime = useRuntimeStore()
const bannerRef = ref(null)
let resizeObs = null

function updateBannerHeight() {
  const h = runtime.showStagingBanner && bannerRef.value ? Math.ceil(bannerRef.value.getBoundingClientRect().height) : 0
  document.documentElement.style.setProperty('--myflo-banner-h', `${h}px`)
}

function attachObserver() {
  if (resizeObs) {
    resizeObs.disconnect()
    resizeObs = null
  }
  if (typeof ResizeObserver !== 'undefined' && bannerRef.value) {
    resizeObs = new ResizeObserver(updateBannerHeight)
    resizeObs.observe(bannerRef.value)
  }
  updateBannerHeight()
}

watch(
  () => runtime.showStagingBanner,
  async () => {
    await nextTick()
    attachObserver()
  }
)

onMounted(() => {
  attachObserver()
})

onBeforeUnmount(() => {
  resizeObs?.disconnect()
  document.documentElement.style.setProperty('--myflo-banner-h', '0px')
})
</script>
