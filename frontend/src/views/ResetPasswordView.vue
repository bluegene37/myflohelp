<!-- Gene - Dec, 17, 2026: Staff password change and sign-in screen opened from email links -->
<template>
  <div class="mx-auto flex min-h-[75vh] max-w-md items-center justify-center px-4">
    <div class="w-full rounded-2xl border border-[#DCEAE2] bg-white p-8 shadow-lg dark:border-[#1E332B] dark:bg-[#121F1A]">
      <div class="mb-6 text-center">
        <img src="/myflo-logo.png" alt="myFLO" class="mx-auto h-9 w-auto" />
        <h1 class="mt-4 text-xl font-bold text-[#10221B] dark:text-[#EDF5F0]">Set Your Password</h1>
        <p class="mt-1 text-xs text-[#4B6359] dark:text-[#98B3A7]">
          Choose a new password for your Staff Help Studio account, then sign in.
        </p>
      </div>

      <div v-if="status === 'loading'" class="py-8 text-center text-xs text-[#4B6359] dark:text-[#98B3A7]">
        Checking your reset link...
      </div>

      <div v-else-if="status === 'invalid'" class="space-y-4">
        <div class="flex items-start gap-2.5 rounded-xl border border-red-200 bg-red-50 p-3.5 text-xs text-red-700 dark:border-red-900 dark:bg-red-950/50 dark:text-red-300">
          <AlertCircle class="h-4 w-4 shrink-0 mt-0.5" />
          <div>
            <div class="font-bold">Link cannot be used</div>
            <p class="mt-0.5">{{ invalidMsg }}</p>
            <p class="mt-1">Ask your administrator to send a fresh email link from Studio Settings.</p>
          </div>
        </div>
        <RouterLink to="/login" class="myflo-btn-primary w-full !py-2.5">
          Go to Sign In
        </RouterLink>
      </div>

      <form v-else @submit.prevent="submit" class="space-y-4">
        <div class="rounded-xl border border-[#DCEAE2] bg-[#F6FAF8] p-3 text-xs dark:border-[#1E332B] dark:bg-[#0B1411]">
          <div class="font-bold text-[#10221B] dark:text-[#EDF5F0]">{{ account.full_name || account.email }}</div>
          <div class="mt-0.5 font-mono text-[#4B6359] dark:text-[#98B3A7]">{{ account.email }}</div>
        </div>

        <div>
          <label class="block text-xs font-semibold mb-1">New Password</label>
          <div class="relative">
            <!-- Gene - Dec, 17, 2026: Match backend 8-character minimum password policy
            <input
              v-model="password"
              :type="showPassword ? 'text' : 'password'"
              required
              minlength="6"
              maxlength="128"
              autocomplete="new-password"
              placeholder="At least 6 characters"
              class="w-full rounded-xl border border-[#DCEAE2] bg-[#F6FAF8] px-3.5 py-2.5 pr-10 text-sm focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#0B1411]"
            />
            -->
            <input
              v-model="password"
              :type="showPassword ? 'text' : 'password'"
              required
              minlength="8"
              maxlength="128"
              autocomplete="new-password"
              placeholder="At least 8 characters"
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

        <div>
          <label class="block text-xs font-semibold mb-1">Confirm New Password</label>
          <div class="relative">
            <!-- Gene - Dec, 17, 2026: Match backend 8-character minimum password policy
            <input
              v-model="confirmPassword"
              :type="showConfirm ? 'text' : 'password'"
              required
              minlength="6"
              maxlength="128"
              autocomplete="new-password"
              placeholder="Re-enter your new password"
              class="w-full rounded-xl border border-[#DCEAE2] bg-[#F6FAF8] px-3.5 py-2.5 pr-10 text-sm focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#0B1411]"
            />
            -->
            <input
              v-model="confirmPassword"
              :type="showConfirm ? 'text' : 'password'"
              required
              minlength="8"
              maxlength="128"
              autocomplete="new-password"
              placeholder="Re-enter your new password"
              class="w-full rounded-xl border border-[#DCEAE2] bg-[#F6FAF8] px-3.5 py-2.5 pr-10 text-sm focus:border-[#0A8F5C] focus:outline-none dark:border-[#1E332B] dark:bg-[#0B1411]"
            />
            <button
              type="button"
              @click="showConfirm = !showConfirm"
              :aria-label="showConfirm ? 'Hide confirm password' : 'Show confirm password'"
              class="absolute right-2.5 top-2.5 rounded p-1 text-[#4B6359] hover:text-[#0A8F5C] dark:text-[#98B3A7]"
            >
              <EyeOff v-if="showConfirm" class="h-4 w-4" />
              <Eye v-else class="h-4 w-4" />
            </button>
          </div>
        </div>

        <div v-if="errorMsg" class="rounded-xl bg-red-50 p-3 text-xs text-red-700 dark:bg-red-950/50 dark:text-red-300">
          {{ errorMsg }}
        </div>

        <button type="submit" :disabled="submitting" class="myflo-btn-primary w-full !py-2.5">
          {{ submitting ? 'Updating...' : 'Save Password' }}
        </button>

        <div class="text-center">
          <RouterLink to="/login" class="text-xs text-[#4B6359] hover:text-[#0A8F5C] dark:text-[#98B3A7]">
            Back to Sign In
          </RouterLink>
        </div>
      </form>
    </div>
  </div>
</template>

<script setup>
// Gene - Dec, 17, 2026: Verify one-time token from query string and save the user's new password
import { AlertCircle, Eye, EyeOff } from 'lucide-vue-next'
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { apiRequest } from '@/services/api'
import { useAuthStore } from '@/stores/auth'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const status = ref('loading')
const invalidMsg = ref('')
const token = ref('')
const account = ref({ email: '', full_name: '' })
const password = ref('')
const confirmPassword = ref('')
const showPassword = ref(false)
const showConfirm = ref(false)
const submitting = ref(false)
const errorMsg = ref('')

onMounted(async () => {
  const rawToken = String(route.query.token || '').trim()
  token.value = rawToken
  if (typeof window !== 'undefined' && window.location.search) {
    window.history.replaceState(null, '', '/reset-password')
  }
  if (!rawToken) {
    status.value = 'invalid'
    invalidMsg.value = 'Missing password reset token.'
    return
  }
  try {
    const res = await apiRequest('/api/v1/auth/password-reset/verify', {
      method: 'POST',
      body: { token: rawToken }
    })
    account.value = { email: res.email || '', full_name: res.full_name || '' }
    status.value = 'ready'
  } catch (err) {
    status.value = 'invalid'
    invalidMsg.value = err.message || 'This password link is invalid, expired, or has already been used.'
  }
})

async function submit() {
  errorMsg.value = ''
  // Gene - Dec, 17, 2026: Require at least 8 characters on password reset
  // if (password.value.length < 6 || !password.value.trim()) {
  //   errorMsg.value = 'Password must be at least 6 characters.'
  //   return
  // }
  if (password.value.length < 8 || !password.value.trim()) {
    errorMsg.value = 'Password must be at least 8 characters.'
    return
  }
  if (password.value !== confirmPassword.value) {
    errorMsg.value = 'Passwords do not match.'
    return
  }
  submitting.value = true
  try {
    const res = await apiRequest('/api/v1/auth/password-reset/confirm', {
      method: 'POST',
      body: { token: token.value, password: password.value }
    })
    auth.user = null
    auth.initialized = true
    router.push({
      path: '/login',
      query: { email: res.email || account.value.email, reset: '1' }
    })
  } catch (err) {
    errorMsg.value = err.message || 'Unable to update password.'
  } finally {
    submitting.value = false
  }
}
</script>
