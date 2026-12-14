<!-- Gene - Dec 12, 2026: Sticky right-rail "On This Page" scroll-spy table of contents -->
<template>
  <aside v-if="toc.length > 0" class="no-print hidden xl:block w-60 shrink-0">
    <div class="sticky top-[calc(var(--myflo-banner-h,0px)+5rem)] space-y-2 border-l border-[#E2EDE7] pl-4 dark:border-[#1E332B]">
      <div class="text-xs font-bold uppercase tracking-wider text-[#4B6359] dark:text-[#98B3A7]">
        On This Page
      </div>
      <ul class="space-y-1.5 text-xs">
        <li v-for="item in toc" :key="item.id" :class="item.level === 3 ? 'pl-3' : ''">
          <a
            :href="`#${item.id}`"
            class="block leading-snug transition"
            :class="activeId === item.id
              ? 'font-semibold text-[#0A8F5C]'
              : 'text-[#4B6359] hover:text-[#10221B] dark:text-[#98B3A7] dark:hover:text-[#EDF5F0]'"
          >
            {{ item.text }}
          </a>
        </li>
      </ul>
    </div>
  </aside>
</template>

<script setup>
// Gene - Dec 12, 2026: Scroll-spy observer for active heading highlight
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'

const props = defineProps({
  toc: { type: Array, default: () => [] }
})

const activeId = ref('')
let observer = null

function setupObserver() {
  if (observer) observer.disconnect()
  if (!props.toc.length) return
  activeId.value = props.toc[0]?.id || ''

  observer = new IntersectionObserver(
    (entries) => {
      for (const entry of entries) {
        if (entry.isIntersecting) {
          activeId.value = entry.target.id
        }
      }
    },
    { rootMargin: '-90px 0px -65% 0px', threshold: 0.1 }
  )

  setTimeout(() => {
    props.toc.forEach((item) => {
      const el = document.getElementById(item.id)
      if (el) observer.observe(el)
    })
  }, 150)
}

watch(() => props.toc, setupObserver, { deep: true })
onMounted(setupObserver)
onBeforeUnmount(() => observer?.disconnect())
</script>
