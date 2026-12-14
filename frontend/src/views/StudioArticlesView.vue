<!-- Gene - Dec 12, 2026: Staff Studio full article inventory manager across statuses and audiences -->
<template>
  <div class="space-y-5">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <div>
        <h1 class="text-2xl font-extrabold text-[#10221B] dark:text-[#EDF5F0]">All Articles</h1>
        <p class="text-xs text-[#4B6359]">Manage Drafts, In Review, Published, Archived, and Triage documents.</p>
      </div>
      <RouterLink to="/studio/editor" class="myflo-btn-primary">+ New Article</RouterLink>
    </div>

    <div class="flex flex-wrap gap-3 rounded-2xl border border-[#E2EDE7] bg-white p-4 text-xs dark:border-[#1E332B] dark:bg-[#121F1A]">
      <select v-model="statusFilter" @change="loadArticles" class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-1.5 dark:border-[#1E332B] dark:bg-[#0B1411]">
        <option value="all">All Statuses</option>
        <option value="published">Published</option>
        <option value="draft">Draft</option>
        <option value="in_review">In Review</option>
        <option value="triage">Triage</option>
        <option value="archived">Archived</option>
      </select>

      <select v-model="audienceFilter" @change="loadArticles" class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-1.5 dark:border-[#1E332B] dark:bg-[#0B1411]">
        <option value="">All Audiences</option>
        <option value="public">Public</option>
        <option value="internal">Internal</option>
        <option value="developer">Developer</option>
      </select>

      <select v-model="categoryFilter" @change="loadArticles" class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-1.5 dark:border-[#1E332B] dark:bg-[#0B1411]">
        <option value="">All Categories</option>
        <option v-for="c in categories" :key="c.slug" :value="c.slug">{{ c.name }}</option>
      </select>
    </div>

    <div class="rounded-2xl border border-[#E2EDE7] bg-white overflow-hidden dark:border-[#1E332B] dark:bg-[#121F1A]">
      <div class="overflow-x-auto">
        <table class="w-full text-left text-xs">
          <thead class="border-b border-[#E2EDE7] bg-[#F6FAF8] text-[#4B6359] dark:border-[#1E332B] dark:bg-[#0F1B17]">
            <tr>
              <th class="p-3">Title</th>
              <th class="p-3">Category</th>
              <th class="p-3">Audience</th>
              <th class="p-3">Status</th>
              <th class="p-3">Views</th>
              <th class="p-3">Updated</th>
              <th class="p-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-[#E2EDE7] dark:divide-[#1E332B]">
            <tr v-for="art in articles" :key="art.id" class="hover:bg-[#F6FAF8]/60 dark:hover:bg-[#172821]">
              <td class="p-3 max-w-sm">
                <RouterLink :to="`/studio/editor/${art.id}`" class="font-bold text-[#10221B] hover:text-[#0A8F5C] dark:text-[#EDF5F0]">
                  {{ art.title }}
                </RouterLink>
                <div class="text-[11px] font-mono text-[#4B6359] truncate">/docs/{{ art.slug }}</div>
              </td>
              <td class="p-3">{{ art.category_name || 'General' }}</td>
              <td class="p-3 uppercase font-semibold">{{ art.audience }}</td>
              <td class="p-3">
                <span class="rounded-full px-2 py-0.5 text-[10px] font-bold uppercase" :class="badgeClass(art.status)">
                  {{ art.status }}
                </span>
              </td>
              <td class="p-3 font-mono">{{ art.view_count }}</td>
              <td class="p-3 text-[#4B6359]">{{ (art.updated_at || '').slice(0, 10) }}</td>
              <td class="p-3 text-right space-x-2 whitespace-nowrap">
                <RouterLink :to="`/docs/${art.slug}`" target="_blank" class="text-[#4B6359] hover:text-[#0A8F5C]">View</RouterLink>
                <RouterLink :to="`/studio/editor/${art.id}`" class="font-semibold text-[#0A8F5C] hover:underline">Edit</RouterLink>
                <button type="button" @click="removeArticle(art)" class="text-red-600 hover:underline">Delete</button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<script setup>
// Gene - Dec 12, 2026: Article list filter and delete actions
import { onMounted, ref } from 'vue'
import { apiRequest } from '@/services/api'
import { useSearchStore } from '@/stores/search'
import { useUiStore } from '@/stores/ui'

const emit = defineEmits(['refresh-counts'])
const ui = useUiStore()
const searchStore = useSearchStore()

const articles = ref([])
const categories = ref([])
const statusFilter = ref('all')
const audienceFilter = ref('')
const categoryFilter = ref('')

function badgeClass(status) {
  return {
    published: 'bg-[#ECF7F1] text-[#0A8F5C]',
    draft: 'bg-blue-100 text-blue-800',
    in_review: 'bg-purple-100 text-purple-800',
    triage: 'bg-amber-100 text-amber-800',
    archived: 'bg-slate-200 text-slate-700'
  }[status] || 'bg-slate-100 text-slate-700'
}

async function loadArticles() {
  const qs = new URLSearchParams({ status: statusFilter.value, limit: '200' })
  if (audienceFilter.value) qs.set('audience', audienceFilter.value)
  if (categoryFilter.value) qs.set('category', categoryFilter.value)
  const res = await apiRequest(`/api/v1/articles?${qs.toString()}`)
  articles.value = res.items || []
}

async function removeArticle(art) {
  if (!confirm(`Delete "${art.title}" permanently?`)) return
  await apiRequest(`/api/v1/articles/${art.id}`, { method: 'DELETE' })
  ui.notify('Article deleted')
  emit('refresh-counts')
  searchStore.loadSearchIndex(true)
  await loadArticles()
}

onMounted(async () => {
  const catRes = await apiRequest('/api/v1/categories')
  categories.value = catRes.items || []
  await loadArticles()
})
</script>
