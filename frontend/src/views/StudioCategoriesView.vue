<!-- Gene - Dec 12, 2026: Staff Studio Category manager -->
<template>
  <div class="space-y-6">
    <div>
      <h1 class="text-2xl font-extrabold text-[#10221B] dark:text-[#EDF5F0]">Categories &amp; Modules</h1>
      <p class="text-xs text-[#4B6359]">Organize how guides appear on the Help Center home page and left sidebar.</p>
    </div>

    <div class="grid gap-6 lg:grid-cols-3 items-start">
      <form @submit.prevent="createCat" class="rounded-2xl border border-[#E2EDE7] bg-white p-5 space-y-3 text-xs dark:border-[#1E332B] dark:bg-[#121F1A]">
        <h2 class="text-sm font-bold">Add Category</h2>
        <input v-model="newCat.name" required type="text" placeholder="Category Name" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]" />
        <input v-model="newCat.description" type="text" placeholder="Short description" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]" />
        <div class="grid grid-cols-2 gap-2">
          <select v-model="newCat.default_audience" class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]">
            <option value="public">Public</option>
            <option value="internal">Internal</option>
            <option value="developer">Developer</option>
          </select>
          <input v-model.number="newCat.sort_order" type="number" placeholder="Order" class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]" />
        </div>
        <button type="submit" class="myflo-btn-primary w-full">Create Category</button>
      </form>

      <div class="lg:col-span-2 rounded-2xl border border-[#E2EDE7] bg-white overflow-hidden dark:border-[#1E332B] dark:bg-[#121F1A]">
        <table class="w-full text-left text-xs">
          <thead class="border-b border-[#E2EDE7] bg-[#F6FAF8] text-[#4B6359] dark:border-[#1E332B] dark:bg-[#0F1B17]">
            <tr>
              <th class="p-3">Order</th>
              <th class="p-3">Category</th>
              <th class="p-3">Audience</th>
              <th class="p-3">Published</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-[#E2EDE7] dark:divide-[#1E332B]">
            <tr v-for="c in categories" :key="c.id">
              <td class="p-3 font-mono">{{ c.sort_order }}</td>
              <td class="p-3">
                <div class="font-bold">{{ c.name }}</div>
                <div class="text-[11px] text-[#4B6359]">{{ c.description }}</div>
              </td>
              <td class="p-3 uppercase font-semibold">{{ c.default_audience }}</td>
              <td class="p-3 font-mono font-bold text-[#0A8F5C]">{{ c.published_count }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<script setup>
// Gene - Dec 12, 2026: Category listing and creation logic
import { onMounted, reactive, ref } from 'vue'
import { apiRequest } from '@/services/api'
import { useUiStore } from '@/stores/ui'

const ui = useUiStore()
const categories = ref([])
const newCat = reactive({ name: '', description: '', default_audience: 'public', sort_order: 100 })

async function load() {
  const res = await apiRequest('/api/v1/categories')
  categories.value = res.items || []
}

async function createCat() {
  await apiRequest('/api/v1/categories', { method: 'POST', body: newCat })
  newCat.name = ''
  newCat.description = ''
  ui.notify('Category created')
  await load()
}

onMounted(load)
</script>
