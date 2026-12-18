<template>
  <div class="mx-auto max-w-lg px-4 py-20 text-center">
    <div class="myflo-card p-8 space-y-5">
      <div class="mx-auto inline-flex h-14 w-14 items-center justify-center rounded-2xl bg-[#ECF7F1] text-[#077349] dark:bg-[#173026] dark:text-[#52B667]">
        <FileQuestion class="h-7 w-7" />
      </div>
      <div class="space-y-2">
        <p class="text-xs font-bold uppercase tracking-wider text-[#077349] dark:text-[#52B667]">Error 404</p>
        <h1 class="text-2xl font-bold text-[#055C3A] dark:text-[#E8F1EC]">Page Not Found</h1>
        <p class="text-sm text-[#4B6359] dark:text-[#98B3A7]">
          The help article or page you are looking for may have moved or been removed.
        </p>
      </div>
      <div class="flex flex-wrap items-center justify-center gap-3 pt-2">
        <RouterLink to="/" class="myflo-btn-primary">
          <Home class="h-4 w-4" />
          Back to Help Center
        </RouterLink>
        <RouterLink to="/studio" class="myflo-btn-secondary">
          Staff Studio
        </RouterLink>
      </div>
    </div>
  </div>
</template>

<script setup>
import { RouterLink } from 'vue-router'
import { FileQuestion, Home } from 'lucide-vue-next'
</script>
