<!-- Gene - Dec 12, 2026: Staff login view for Authoring Studio, Internal Docs, and Developer Docs -->
<template>
  <div class="mx-auto flex min-h-[75vh] max-w-md items-center justify-center px-4">
    <div class="w-full rounded-2xl border border-[#DCEAE2] bg-white p-8 shadow-lg dark:border-[#1E332B] dark:bg-[#121F1A]">
      <div class="mb-6 text-center">
        <img src="/myflo-logo.png" alt="myFLO" class="mx-auto h-9 w-auto" />
        <h1 class="mt-4 text-xl font-bold text-[#10221B] dark:text-[#EDF5F0]">Staff Help Studio Sign In</h1>
        <p class="mt-1 text-xs text-[#4B6359] dark:text-[#98B3A7]">
          Access Internal Support SOPs, Developer Docs, Bulk Converter, and Editor.
        </p>
      </div>

      <form @submit.prevent="submit" class="space-y-4">
        <div>
          <label class="block text-xs font-semibold mb-1">Username or Email</label>
          <!-- Gene - Dec 15, 2026: Allow both plain usernames and email addresses on login -->
          <input
            v-model="email"
            type="text"
            required
            placeholder="Username or email"
            class="w-full rounded-xl border border-[#DCEAE2] bg-[#F6FAF8] px-3.5 py-2.5 text-sm focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#0B1411]"
          />
        </div>

        <div>
          <label class="block text-xs font-semibold mb-1">Password</label>
          <input
            v-model="password"
            type="password"
            required
            class="w-full rounded-xl border border-[#DCEAE2] bg-[#F6FAF8] px-3.5 py-2.5 text-sm focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#0B1411]"
          />
        </div>

        <div v-if="errorMsg" class="rounded-xl bg-red-50 p-3 text-xs text-red-700 dark:bg-red-950/50 dark:text-red-300">
          {{ errorMsg }}
        </div>

        <button type="submit" :disabled="loading" class="myflo-btn-primary w-full !py-2.5">
          {{ loading ? 'Signing in...' : 'Sign In' }}
        </button>
      </form>
    </div>
  </div>
</template>

<script setup>
// Gene - Dec 12, 2026: Login submit and redirect logic
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useSearchStore } from '@/stores/search'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const search = useSearchStore()

const email = ref('')
const password = ref('')
const loading = ref(false)
const errorMsg = ref('')

async function submit() {
  loading.value = true
  errorMsg.value = ''
  try {
    await auth.login(email.value, password.value)
    await search.loadSearchIndex(true)
    const dest = String(route.query.redirect || '/studio')
    router.push(dest)
  } catch (err) {
    errorMsg.value = err.message || 'Sign in failed'
  } finally {
    loading.value = false
  }
}
</script>
