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

      <div
        v-if="runtime.loaded && !runtime.authStatus.has_users"
        class="mb-4 rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs text-amber-900 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-200"
      >
        <strong>No staff accounts configured yet.</strong>
        Set <code class="font-mono">MYFLO_DEFAULT_ADMIN_EMAIL</code> and
        <code class="font-mono">MYFLO_DEFAULT_ADMIN_PASSWORD</code> in <code class="font-mono">.env</code> and restart the server.
      </div>

      <div
        v-if="resetSuccess"
        class="mb-4 rounded-xl border border-[#A9DFC3] bg-[#ECF7F1] p-3 text-xs text-[#055C3A] dark:border-[#1E332B] dark:bg-[#173026] dark:text-[#72CA9B]"
      >
        Password updated. Sign in with your new password.
      </div>

      <form @submit.prevent="submit" class="space-y-4">
        <div>
          <label class="block text-xs font-semibold mb-1">Username or Email</label>
          <!-- Gene - Dec 15, 2026: Allow both plain usernames and email addresses on login -->
          <input
            v-model="email"
            type="text"
            required
            autocomplete="username"
            placeholder="Username or email"
            class="w-full rounded-xl border border-[#DCEAE2] bg-[#F6FAF8] px-3.5 py-2.5 text-sm focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#0B1411]"
          />
        </div>

        <div>
          <!-- Gene - Dec, 17, 2026: Add inline forgot-password trigger next to password label -->
        <!-- <label class="block text-xs font-semibold mb-1">Password</label> -->
        <div class="flex items-center justify-between mb-1">
          <label class="block text-xs font-semibold">Password</label>
          <button
            type="button"
            @click="openForgotPanel"
            class="text-xs font-semibold text-[#077349] hover:underline dark:text-[#52B667]"
          >
            Forgot password?
          </button>
        </div>
          <div class="relative">
            <input
              v-model="password"
              :type="showPassword ? 'text' : 'password'"
              required
              autocomplete="current-password"
              class="w-full rounded-xl border border-[#DCEAE2] bg-[#F6FAF8] px-3.5 py-2.5 pr-10 text-sm focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#0B1411]"
            />
            <button
              type="button"
              @click="showPassword = !showPassword"
              :aria-label="showPassword ? 'Hide password' : 'Show password'"
              class="absolute right-2.5 top-2.5 rounded p-1 text-[#4B6359] hover:text-[#0A8F5C] dark:text-[#98B3A7]"
            >
              <EyeOff v-if="showPassword" class="h-4 w-4" />
              <Eye v-else class="h-4 w-4" />
            </button>
          </div>
        </div>

        <div v-if="errorMsg" class="rounded-xl bg-red-50 p-3 text-xs text-red-700 dark:bg-red-950/50 dark:text-red-300">
          {{ errorMsg }}
        </div>

        <div v-if="slowNote" class="rounded-xl bg-[#ECF7F1] p-2.5 text-center text-xs text-[#077349] dark:bg-[#173026] dark:text-[#52B667]">
          Connecting to Help Center server...
        </div>

        <button type="submit" :disabled="loading" class="myflo-btn-primary w-full !py-2.5">
          {{ loading ? 'Signing in...' : 'Sign In' }}
        </button>
      </form>

      <!-- Gene - Dec, 17, 2026: Inline self-service password reset request form -->
      <div
        v-if="showForgot"
        class="mt-5 rounded-xl border border-[#DCEAE2] bg-[#F6FAF8] p-4 space-y-3 dark:border-[#1E332B] dark:bg-[#0B1411]"
      >
        <div class="flex items-center justify-between">
          <h2 class="text-xs font-bold text-[#055C3A] dark:text-[#72CA9B]">Reset your password</h2>
          <button
            type="button"
            @click="showForgot = false"
            class="text-[11px] font-semibold text-[#4B6359] hover:underline dark:text-[#98B3A7]"
          >
            Close
          </button>
        </div>
        <!--
        <p class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
          Enter your staff email or username. If a matching account has an email address on file, we will send a one-time reset link.
        </p>
        <form @submit.prevent="submitForgotPassword" class="space-y-2.5">
          <input
            v-model="forgotEmail"
            type="text"
            required
            placeholder="name@myflo.com.au or username"
            class="w-full rounded-xl border border-[#DCEAE2] bg-white px-3 py-2 text-xs focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#111E19]"
          />
        -->
        <!-- Gene - Dec, 17, 2026: Clarify that self-service reset requires an email login -->
        <p class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
          Enter the email address for your staff account. If an active account matches, we will send a one-time reset link. Username-only accounts should ask an administrator for a reset link.
        </p>
        <form @submit.prevent="submitForgotPassword" class="space-y-2.5">
          <input
            v-model="forgotEmail"
            type="email"
            required
            placeholder="name@example.com"
            class="w-full rounded-xl border border-[#DCEAE2] bg-white px-3 py-2 text-xs focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#111E19]"
          />
          <div
            v-if="forgotMsg"
            class="rounded-xl border border-[#A9DFC3] bg-[#ECF7F1] p-2.5 text-xs text-[#055C3A] dark:border-[#1E332B] dark:bg-[#173026] dark:text-[#72CA9B]"
          >
            {{ forgotMsg }}
          </div>
          <div
            v-if="forgotError"
            class="rounded-xl bg-red-50 p-2.5 text-xs text-red-700 dark:bg-red-950/50 dark:text-red-300"
          >
            {{ forgotError }}
          </div>
          <button type="submit" :disabled="forgotLoading" class="myflo-btn-primary w-full !py-2 !text-xs">
            {{ forgotLoading ? 'Sending...' : 'Send Reset Link' }}
          </button>
        </form>
      </div>

      <div v-if="runtime.releaseBadgeText" class="mt-5 border-t border-[#E2EDE7] pt-3 text-center font-mono text-[11px] text-[#4B6359] dark:border-[#1E332B] dark:text-[#98B3A7]">
        {{ runtime.releaseBadgeText }}
      </div>
    </div>
  </div>
</template>

<script setup>
// Gene - Dec 12, 2026: Login submit and redirect logic
// Gene - Dec, 16, 2026: Redirect right after login, refresh search index in background, show diagnostics
import { Eye, EyeOff } from 'lucide-vue-next'
import { onBeforeUnmount, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
// Gene - Dec, 17, 2026: Import API helper for self-service forgot-password endpoint
import { apiRequest } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import { useRuntimeStore } from '@/stores/runtime'
import { useSearchStore } from '@/stores/search'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const runtime = useRuntimeStore()
const search = useSearchStore()

// const email = ref('')
// Gene - Dec, 17, 2026: Pre-fill email and show banner after password reset redirect
const email = ref(String(route.query.email || ''))
const resetSuccess = ref(route.query.reset === '1')
const password = ref('')
const showPassword = ref(false)
const loading = ref(false)
const slowNote = ref(false)
const errorMsg = ref('')
let slowTimer = null

// Gene - Dec, 17, 2026: State and helpers for safe redirect and inline forgot-password request
const showForgot = ref(false)
const forgotEmail = ref('')
const forgotLoading = ref(false)
const forgotMsg = ref('')
const forgotError = ref('')

function safeRedirectPath(raw) {
  const candidate = typeof raw === 'string' ? raw.trim() : ''
  if (!candidate || !candidate.startsWith('/') || candidate.startsWith('//') || candidate.includes('\\')) {
    return '/studio'
  }
  return candidate
}

function openForgotPanel() {
  showForgot.value = !showForgot.value
  forgotMsg.value = ''
  forgotError.value = ''
  if (showForgot.value && !forgotEmail.value && email.value.trim()) {
    forgotEmail.value = email.value.trim()
  }
}

async function submitForgotPassword() {
  forgotLoading.value = true
  forgotMsg.value = ''
  forgotError.value = ''
  try {
    const res = await apiRequest('/api/v1/auth/forgot-password', {
      method: 'POST',
      body: { email: forgotEmail.value.trim() }
    })
    forgotMsg.value = res.message || 'If an account matches that address, a password reset email has been sent.'
  } catch (err) {
    forgotError.value = err.message || 'Could not request a password reset email.'
  } finally {
    forgotLoading.value = false
  }
}

async function submit() {
  loading.value = true
  slowNote.value = false
  errorMsg.value = ''
  resetSuccess.value = false
  slowTimer = setTimeout(() => {
    slowNote.value = true
  }, 2000)
  try {
    await auth.login(email.value, password.value)
    // Gene - Dec, 16, 2026: Refresh search index without delaying Studio navigation
    // await search.loadSearchIndex(true)
    search.loadSearchIndex(true)
    // Gene - Dec, 17, 2026: Ignore external or protocol-relative redirect targets
    // const dest = String(route.query.redirect || '/studio')
    const dest = safeRedirectPath(route.query.redirect)
    router.push(dest)
  } catch (err) {
    errorMsg.value = err.message || 'Sign in failed'
  } finally {
    clearTimeout(slowTimer)
    slowNote.value = false
    loading.value = false
  }
}

onBeforeUnmount(() => {
  if (slowTimer) clearTimeout(slowTimer)
})
</script>
