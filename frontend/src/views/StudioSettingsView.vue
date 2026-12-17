<!-- Gene - Dec 12, 2026: Admin settings, Gemini AI configuration, RBAC staff users, and portable backup download -->
<!-- Gene - Dec, 16, 2026: Assign customizable access levels to users and restrict user deletion strictly to Super Admin -->
<template>
  <div class="space-y-6">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <div>
        <h1 class="text-2xl font-extrabold text-[#10221B] dark:text-[#EDF5F0]">Settings, Users &amp; Portable Backup</h1>
        <p class="text-xs text-[#4B6359]">Configure optional Google Gemini AI, manage staff accounts &amp; access levels, or download a complete SQLite + media backup.</p>
      </div>
      <RouterLink v-if="auth.isSuperAdmin" to="/studio/access" class="myflo-btn-secondary !text-xs">
        Manage Access Levels &amp; Menus &rarr;
      </RouterLink>
    </div>

    <div
      v-if="runtime.ephemeralStorage"
      class="rounded-2xl border border-amber-300 bg-amber-50 p-4 text-xs text-amber-900 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-200"
    >
      <strong>Vercel Ephemeral Staging Storage:</strong> Changes made in this preview instance are stored in serverless <code class="font-mono">/tmp</code> and persist only for the active warm container. They reset on cold starts or redeploys — use <strong>Download Full Backup (.zip)</strong> below to export test data.
    </div>

    <div class="grid gap-6 lg:grid-cols-2 items-start">
      <!-- Gene - Dec, 17, 2026: Group General/AI and SMTP settings cards in the left column -->
      <div v-if="canManageSettings" class="space-y-6">
        <!-- Site & Gemini AI Settings -->
        <form
          @submit.prevent="saveSettings"
          class="rounded-2xl border border-[#E2EDE7] bg-white p-6 space-y-4 text-xs dark:border-[#1E332B] dark:bg-[#121F1A]"
        >
        <h2 class="text-base font-bold">General &amp; Google Gemini AI Settings</h2>

        <div>
          <label class="block font-semibold mb-1">Help Center Name</label>
          <input v-model="settings.site_name" type="text" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]" />
        </div>
        <div class="grid grid-cols-2 gap-3">
          <div>
            <label class="block font-semibold mb-1">Support Email</label>
            <input v-model="settings.support_email" type="email" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]" />
          </div>
          <div>
            <label class="block font-semibold mb-1">Support Phone</label>
            <input v-model="settings.support_phone" type="text" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]" />
          </div>
        </div>
        <div class="border-t border-[#E2EDE7] pt-3 space-y-3 dark:border-[#1E332B]">
          <div class="flex items-center justify-between">
            <span class="font-bold">Gemini AI Integration</span>
            <span class="rounded-full px-2 py-0.5 font-semibold" :class="settings.gemini_configured ? 'bg-[#ECF7F1] text-[#0A8F5C]' : 'bg-slate-100 text-slate-600'">
              {{ settings.gemini_configured ? `Active (${settings.gemini_key_masked})` : 'Not Configured' }}
            </span>
          </div>
          <div>
            <label class="block font-semibold mb-1">New Gemini API Key (leave blank to keep current)</label>
            <input v-model="newGeminiKey" type="password" placeholder="AIza..." class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 font-mono dark:border-[#1E332B] dark:bg-[#0B1411]" />
          </div>
          <div>
            <label class="block font-semibold mb-1">Gemini Model</label>
            <input v-model="settings.gemini_model" type="text" class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 font-mono dark:border-[#1E332B] dark:bg-[#0B1411]" />
          </div>
        </div>
        <button type="submit" class="myflo-btn-primary">Save Settings</button>
      </form>

      <!-- Gene - Dec, 17, 2026: SMTP email configuration and test-send card -->
      <!-- Gene - Dec 17, 2026: DB-driven email delivery toggle, provider switcher, and Mandrill options -->
      <form
        @submit.prevent="saveEmailSettings"
        class="rounded-2xl border border-[#E2EDE7] bg-white p-6 space-y-4 text-xs dark:border-[#1E332B] dark:bg-[#121F1A]"
      >
        <div class="flex items-center justify-between gap-2">
          <div>
            <h2 class="text-base font-bold">Email Delivery Settings</h2>
            <p class="mt-0.5 text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
              Used for staff password links and sharing guides by email.
            </p>
          </div>
          <div class="flex flex-wrap items-center justify-end gap-2">
            <!-- Gene - Dec 17, 2026: Quick links to Email Templates and Email Delivery Logs -->
            <RouterLink
              v-if="auth.hasMenu('email_templates')"
              to="/studio/email-templates"
              class="text-[11px] font-semibold text-[#0A8F5C] hover:underline"
            >
              Email Templates
            </RouterLink>
            <RouterLink
              v-if="auth.hasMenu('audit_logs')"
              to="/studio/audit-logs?tab=email"
              class="text-[11px] font-semibold text-[#0A8F5C] hover:underline"
            >
              Email Logs
            </RouterLink>
            <span
              class="rounded-full px-2.5 py-0.5 font-semibold"
              :class="emailStatusBadge.cls"
            >
              {{ emailStatusBadge.label }}
            </span>
          </div>
        </div>

        <!-- Gene - Dec 17, 2026: Live ON/OFF email toggle preserving stored credentials -->
        <!-- Gene - Dec, 17, 2026: Show active 1-of-4 provider status in toggle banner -->
        <!--
        <div class="flex items-center justify-between gap-3 rounded-xl border border-[#DCEAE2] bg-[#F6FAF8] px-3.5 py-2.5 dark:border-[#1E332B] dark:bg-[#0B1411]">
          <div>
            <p class="font-semibold text-[#10221B] dark:text-[#EDF5F0]">
              {{ settings.email_enabled ? 'Email Sending Enabled' : 'Email Sending Disabled' }}
            </p>
            <p class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
              Turn off to pause all outgoing emails. Saved settings and keys are kept.
            </p>
          </div>
        -->
        <div class="flex items-center justify-between gap-3 rounded-xl border border-[#DCEAE2] bg-[#F6FAF8] px-3.5 py-2.5 dark:border-[#1E332B] dark:bg-[#0B1411]">
          <div>
            <p class="font-semibold text-[#10221B] dark:text-[#EDF5F0]">
              <template v-if="!settings.email_enabled">Email Sending Disabled (All 4 Off)</template>
              <template v-else-if="settings.email_ready">Email Sending Enabled - Active: {{ savedProviderLabel }}</template>
              <template v-else>Email Sending Enabled - {{ savedProviderLabel }} (needs setup)</template>
            </p>
            <p class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
              <template v-if="settings.email_enabled">
                Only {{ savedProviderLabel }} is used for outgoing emails. The other 3 are off, and their saved keys stay intact.
              </template>
              <template v-else>
                All outgoing emails are paused. Saved settings and keys are kept.
              </template>
            </p>
          </div>
          <button
            type="button"
            role="switch"
            :aria-checked="settings.email_enabled"
            :disabled="togglingEmail"
            @click="toggleEmailEnabled"
            class="relative inline-flex h-6 w-11 shrink-0 items-center rounded-full transition-colors disabled:opacity-60"
            :class="settings.email_enabled ? 'bg-[#0A8F5C]' : 'bg-slate-300 dark:bg-slate-700'"
          >
            <span
              class="inline-block h-4 w-4 transform rounded-full bg-white shadow transition-transform"
              :class="settings.email_enabled ? 'translate-x-6' : 'translate-x-1'"
            />
          </button>
        </div>

        <!-- Gene - Dec 17, 2026: Provider preset switcher (Mandrill, MailChannels, Custom SMTP) -->
        <!-- Gene - Dec, 17, 2026: Add Resend REST API as first email provider option -->
        <!-- Gene - Dec, 17, 2026: Make 1-of-4 email provider selection explicit with Active / Off badges -->
        <!--
        <div>
          <label class="block font-semibold mb-1.5">Email Provider</label>
          <div class="grid grid-cols-2 sm:grid-cols-4 gap-2">
            <button
              v-for="opt in [
                { id: 'resend', label: 'Resend' },
                { id: 'mandrill', label: 'Mandrill' },
                { id: 'mailchannels', label: 'MailChannels' },
                { id: 'smtp', label: 'Custom SMTP' }
              ]"
              :key="opt.id"
              type="button"
              @click="selectEmailProvider(opt.id)"
              class="rounded-lg border px-2.5 py-2 text-center font-semibold transition-colors"
              :class="
                settings.email_provider === opt.id
                  ? 'border-[#0A8F5C] bg-[#ECF7F1] text-[#055C3A] dark:border-[#0A8F5C] dark:bg-[#173026] dark:text-[#72CA9B]'
                  : 'border-[#DCEAE2] bg-[#F6FAF8] text-[#4B6359] hover:border-[#A9DFC3] dark:border-[#1E332B] dark:bg-[#0B1411] dark:text-[#98B3A7]'
              "
            >
              {{ opt.label }}
            </button>
          </div>
        </div>
        -->
        <div>
          <div class="mb-1.5 flex flex-wrap items-center justify-between gap-2">
            <label class="block font-semibold">Active Email Provider (1 of 4)</label>
            <span class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
              Only 1 provider can be enabled at a time. The other 3 stay off.
            </span>
          </div>
          <div role="radiogroup" aria-label="Active Email Provider" class="grid grid-cols-1 sm:grid-cols-2 gap-2">
            <button
              v-for="opt in EMAIL_PROVIDERS"
              :key="opt.id"
              type="button"
              role="radio"
              :aria-checked="savedEmailProvider === opt.id"
              @click="selectEmailProvider(opt.id)"
              class="flex items-center justify-between gap-2 rounded-xl border px-3 py-2.5 text-left transition-all"
              :class="providerCardClass(opt.id)"
            >
              <div class="flex items-center gap-2.5 min-w-0">
                <span
                  class="flex h-4 w-4 shrink-0 items-center justify-center rounded-full border-2"
                  :class="providerDotClass(opt.id)"
                >
                  <span
                    v-if="savedEmailProvider === opt.id || settings.email_provider === opt.id"
                    class="h-1.5 w-1.5 rounded-full"
                    :class="savedEmailProvider === opt.id ? 'bg-white' : 'bg-[#0A8F5C]'"
                  />
                </span>
                <div class="min-w-0">
                  <div class="truncate font-bold text-[#10221B] dark:text-[#EDF5F0]">{{ opt.label }}</div>
                  <div class="truncate text-[10px] text-[#4B6359] dark:text-[#98B3A7]">{{ opt.subtitle }}</div>
                </div>
              </div>
              <span
                class="shrink-0 rounded-full px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide"
                :class="providerCardBadge(opt.id).cls"
              >
                {{ providerCardBadge(opt.id).label }}
              </span>
            </button>
          </div>
          <div
            v-if="hasUnsavedProvider"
            class="mt-2 rounded-lg border border-amber-300 bg-amber-50 px-3 py-2 text-[11px] text-amber-900 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-200"
          >
            Currently saved: <strong>{{ savedProviderLabel }}</strong>. Click <strong>Save &amp; Activate {{ selectedProviderLabel }}</strong> below to switch (the other 3 stay off).
          </div>
        </div>

        <!-- Gene - Dec, 17, 2026: Resend HTTPS API key input and clear button -->
        <div
          v-if="isResend"
          class="rounded-xl border border-[#DCEAE2] bg-[#F6FAF8] p-3.5 space-y-2.5 dark:border-[#1E332B] dark:bg-[#0B1411]"
        >
          <div class="flex items-center justify-between gap-2">
            <label class="font-semibold">Resend API Key</label>
            <button
              v-if="settings.resend_api_key_set"
              type="button"
              :disabled="clearingResendKey"
              @click="clearResendKey"
              class="text-[11px] font-semibold text-red-600 hover:underline disabled:opacity-50 dark:text-red-400"
            >
              Clear saved key
            </button>
          </div>
          <input
            v-model="newResendApiKey"
            type="password"
            autocomplete="new-password"
            :placeholder="
              settings.resend_api_key_set
                ? `Saved (${settings.resend_api_key_masked || 'set'}) - leave blank to keep`
                : 're_...'
            "
            class="w-full rounded-lg border border-[#DCEAE2] bg-white px-3 py-2 font-mono dark:border-[#1E332B] dark:bg-[#121F1A]"
          />
          <p class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
            Create a send-only API key at <code class="font-mono">resend.com/api-keys</code>. Sends over HTTPS with no SMTP ports required.
          </p>
        </div>

        <template v-if="!isResend">
        <div class="grid grid-cols-3 gap-3">
          <div class="col-span-2">
            <label class="block font-semibold mb-1">SMTP Host</label>
            <input
              v-model="settings.smtp_host"
              type="text"
              placeholder="smtp.example.com"
              class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 font-mono dark:border-[#1E332B] dark:bg-[#0B1411]"
            />
          </div>
          <div>
            <label class="block font-semibold mb-1">SMTP Port</label>
            <input
              v-model.number="settings.smtp_port"
              type="number"
              min="1"
              max="65535"
              class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 font-mono dark:border-[#1E332B] dark:bg-[#0B1411]"
            />
          </div>
        </div>

        <div class="flex flex-wrap items-center gap-5">
          <label class="inline-flex items-center gap-2 font-semibold cursor-pointer">
            <input v-model="settings.smtp_use_tls" type="checkbox" @change="onToggleTls" class="rounded border-[#DCEAE2] text-[#0A8F5C]" />
            Use STARTTLS
          </label>
          <label class="inline-flex items-center gap-2 font-semibold cursor-pointer">
            <input v-model="settings.smtp_use_ssl" type="checkbox" @change="onToggleSsl" class="rounded border-[#DCEAE2] text-[#0A8F5C]" />
            Use SSL/TLS
          </label>
        </div>

        <div class="grid grid-cols-2 gap-3">
          <div>
            <label class="block font-semibold mb-1">{{ isMandrill ? 'Mandrill Username' : 'SMTP Username' }}</label>
            <input
              v-model="settings.smtp_username"
              type="text"
              autocomplete="off"
              :placeholder="isMandrill ? 'myflo or Mandrill account name' : 'mailer@example.com'"
              class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 font-mono dark:border-[#1E332B] dark:bg-[#0B1411]"
            />
            <p v-if="isMandrill" class="mt-1 text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
              Optional — if blank, From Email is used for SMTP login.
            </p>
          </div>
          <div>
            <div class="flex items-center justify-between gap-2 mb-1">
              <label class="font-semibold">{{ isMandrill ? 'Mandrill API Key' : 'New SMTP Password' }}</label>
              <button
                v-if="settings.smtp_password_set"
                type="button"
                :disabled="clearingSmtpPassword"
                @click="clearSmtpPassword"
                class="text-[11px] font-semibold text-red-600 hover:underline disabled:opacity-50 dark:text-red-400"
              >
                {{ isMandrill ? 'Clear saved key' : 'Clear saved password' }}
              </button>
            </div>
            <input
              v-model="newSmtpPassword"
              type="password"
              autocomplete="new-password"
              :placeholder="
                settings.smtp_password_set
                  ? `Saved (${settings.smtp_password_masked || 'set'}) — leave blank to keep`
                  : isMandrill
                    ? 'Paste dedicated Mandrill API key'
                    : 'Enter SMTP password'
              "
              class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 font-mono dark:border-[#1E332B] dark:bg-[#0B1411]"
            />
          </div>
        </div>

        <!-- Gene - Dec 17, 2026: Mandrill-specific tags, subaccount, and safe tracking controls -->
        <div
          v-if="isMandrill"
          class="rounded-xl border border-[#DCEAE2] bg-[#F6FAF8] p-3.5 space-y-3 dark:border-[#1E332B] dark:bg-[#0B1411]"
        >
          <p class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
            Use a dedicated send-only Mandrill API key (not your Mailchimp login password). No inbox or Sent folder is accessed.
          </p>
          <div class="grid grid-cols-2 gap-3">
            <div>
              <label class="block font-semibold mb-1">Mandrill Tags</label>
              <input
                v-model="settings.mandrill_tags"
                type="text"
                placeholder="myflohelp"
                class="w-full rounded-lg border border-[#DCEAE2] bg-white px-3 py-1.5 font-mono dark:border-[#1E332B] dark:bg-[#121F1A]"
              />
            </div>
            <div>
              <label class="block font-semibold mb-1">Mandrill Subaccount (optional)</label>
              <input
                v-model="settings.mandrill_subaccount"
                type="text"
                placeholder="help-center"
                class="w-full rounded-lg border border-[#DCEAE2] bg-white px-3 py-1.5 font-mono dark:border-[#1E332B] dark:bg-[#121F1A]"
              />
            </div>
          </div>
          <div class="flex flex-wrap items-center gap-5">
            <label class="inline-flex items-center gap-2 font-semibold cursor-pointer">
              <input v-model="settings.mandrill_track_opens" type="checkbox" class="rounded border-[#DCEAE2] text-[#0A8F5C]" />
              Track opens (non-reset emails)
            </label>
            <label class="inline-flex items-center gap-2 font-semibold cursor-pointer">
              <input v-model="settings.mandrill_track_clicks" type="checkbox" class="rounded border-[#DCEAE2] text-[#0A8F5C]" />
              Track clicks (non-reset emails)
            </label>
          </div>
          <p class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
            Password reset links always send <code class="font-mono">X-MC-Track: none</code> so one-time tokens are never wrapped.
          </p>
        </div>
        </template>

        <div class="grid grid-cols-2 gap-3">
          <div>
            <label class="block font-semibold mb-1">From Email</label>
            <input
              v-model="settings.smtp_from_email"
              type="email"
              placeholder="noreply@example.com"
              class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]"
            />
            <p v-if="isResend" class="mt-1 text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
              Use a verified domain (e.g. <code class="font-mono">noreply@myflo.com.au</code>), or <code class="font-mono">onboarding@resend.dev</code> to test sending to your own Resend email.
            </p>
          </div>
          <div>
            <label class="block font-semibold mb-1">From Name</label>
            <input
              v-model="settings.smtp_from_name"
              type="text"
              placeholder="myFLO Help Center"
              class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]"
            />
          </div>
        </div>

        <!-- Gene - Dec, 17, 2026: Warn when @resend.dev test sender is entered in From Email -->
        <div
          v-if="draftFromIsResendDev"
          class="rounded-xl border border-amber-300 bg-amber-50 p-3 text-[11px] text-amber-900 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-200"
        >
          <template v-if="isResend">
            <strong>Resend test mode:</strong> Addresses on <code class="font-mono">@resend.dev</code> can only send to your own Resend account email (other recipients fail with 403). Verify your domain at <code class="font-mono">resend.com/domains</code> and set a domain address in <strong>From Email</strong>, or switch to another provider.
          </template>
          <template v-else>
            <strong>Invalid sender for {{ selectedProviderLabel }}:</strong> <code class="font-mono">@resend.dev</code> only works with Resend. Enter a sender address for {{ selectedProviderLabel }}.
          </template>
        </div>

        <div>
          <label class="block font-semibold mb-1">Public Site URL (optional)</label>
          <input
            v-model="settings.public_base_url"
            type="url"
            placeholder="https://help.myflo.com.au"
            class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 font-mono dark:border-[#1E332B] dark:bg-[#0B1411]"
          />
          <p class="mt-1 text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
            Base URL used inside email links. Leave blank to use the active browser host.
          </p>
        </div>

        <!-- Gene - Dec, 17, 2026: Dynamic save button and test-send guard aligned with saved active provider -->
        <!--
        <button type="submit" :disabled="savingSmtp" class="myflo-btn-primary">
          {{ savingSmtp ? 'Saving...' : 'Save Email Settings' }}
        </button>

        <div class="border-t border-[#E2EDE7] pt-3 space-y-2 dark:border-[#1E332B]">
          <label class="block font-semibold">Send Test Email</label>
          <div class="flex flex-wrap gap-2">
            <input
              v-model="testEmailTo"
              type="email"
              placeholder="you@example.com"
              class="flex-1 min-w-[180px] rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]"
            />
            <button
              type="button"
              :disabled="sendingTest || !settings.email_ready"
              @click="sendTestEmail"
              class="myflo-btn-secondary !text-xs"
            >
              <Mail class="h-3.5 w-3.5 text-[#0A8F5C]" />
              {{ sendingTest ? 'Sending...' : 'Send Test' }}
            </button>
          </div>
        </div>
        -->
        <!-- Gene - Dec, 17, 2026: Warn on unsaved email field edits and show saved sender on test button -->
        <div
          v-if="hasUnsavedEmailSettings && !hasUnsavedProvider"
          class="rounded-lg border border-amber-300 bg-amber-50 px-3 py-2 text-[11px] text-amber-900 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-200"
        >
          You have unsaved email settings changes. Click <strong>Save Email Settings</strong> before testing or sending.
        </div>

        <button type="submit" :disabled="savingSmtp" class="myflo-btn-primary">
          {{ savingSmtp ? 'Saving...' : (hasUnsavedProvider ? `Save & Activate ${selectedProviderLabel}` : 'Save Email Settings') }}
        </button>

        <!--
        <div class="border-t border-[#E2EDE7] pt-3 space-y-2 dark:border-[#1E332B]">
          <label class="block font-semibold">Send Test Email</label>
          <div class="flex flex-wrap gap-2">
            <input
              v-model="testEmailTo"
              type="email"
              placeholder="you@example.com"
              class="flex-1 min-w-[180px] rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]"
            />
            <button
              type="button"
              :disabled="sendingTest || !settings.email_ready || hasUnsavedProvider"
              @click="sendTestEmail"
              class="myflo-btn-secondary !text-xs"
            >
              <Mail class="h-3.5 w-3.5 text-[#0A8F5C]" />
              {{ sendingTest ? 'Sending...' : 'Send Test' }}
            </button>
          </div>
          <p class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
            <template v-if="hasUnsavedProvider">
              Save to activate {{ selectedProviderLabel }} before sending a test email.
            </template>
            <template v-else-if="!settings.email_enabled">
              Turn on Email Sending above to send a test email.
            </template>
            <template v-else-if="settings.email_ready">
              Sends via {{ savedProviderLabel }} (the only active provider).
            </template>
            <template v-else>
              Finish configuring {{ savedProviderLabel }} and save before testing.
            </template>
          </p>
        </div>
        -->
        <div class="border-t border-[#E2EDE7] pt-3 space-y-2 dark:border-[#1E332B]">
          <label class="block font-semibold">Send Test Email</label>
          <div class="flex flex-wrap gap-2">
            <input
              v-model="testEmailTo"
              type="email"
              placeholder="you@example.com"
              class="flex-1 min-w-[180px] rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]"
            />
            <button
              type="button"
              :disabled="sendingTest || !settings.email_ready || hasUnsavedEmailSettings"
              @click="sendTestEmail"
              class="myflo-btn-secondary !text-xs"
            >
              <Mail class="h-3.5 w-3.5 text-[#0A8F5C]" />
              {{ sendingTest ? 'Sending...' : 'Send Test' }}
            </button>
          </div>
          <p class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
            <template v-if="hasUnsavedProvider">
              Save to activate {{ selectedProviderLabel }} before sending a test email.
            </template>
            <template v-else-if="hasUnsavedEmailSettings">
              Save your updated email settings before sending a test email.
            </template>
            <template v-else-if="!settings.email_enabled">
              Turn on Email Sending above to send a test email.
            </template>
            <template v-else-if="settings.email_ready">
              Sends via {{ savedProviderLabel }} from {{ savedEmailSnapshot.smtp_from_email || 'default sender' }} (the only active provider).
            </template>
            <template v-else>
              Finish configuring {{ savedProviderLabel }} and save before testing.
            </template>
          </p>
        </div>
      </form>
      </div>

      <!-- One-Click Portable Backup & Users -->
      <div class="space-y-6" :class="{ 'lg:col-span-2': !canManageSettings }">
        <div
          v-if="canDownloadBackup"
          class="rounded-2xl border border-[#A9DFC3] bg-[#ECF7F1] p-6 space-y-3 dark:border-[#1E332B] dark:bg-[#173026]"
        >
          <h2 class="text-base font-bold text-[#055C3A] dark:text-[#72CA9B]">Portable Server Migration &amp; Backup</h2>
          <!-- Gene - Dec, 17, 2026: Clarify that secrets and reset tokens are excluded from portable backup ZIP
          <p class="text-xs text-[#354F44] dark:text-[#98B3A7]">
            Downloads a consistent hot SQLite snapshot (<code class="font-mono">myflo_help.db</code>) and all deduplicated screenshots (<code class="font-mono">data/media/</code>) in a single ZIP archive ready to copy to any server.
          </p>
          -->
          <p class="text-xs text-[#354F44] dark:text-[#98B3A7]">
            Downloads a consistent hot SQLite snapshot (<code class="font-mono">myflo_help.db</code>) and all deduplicated screenshots (<code class="font-mono">data/media/</code>) in a single ZIP archive ready to copy to any server. API keys, SMTP/Resend secrets, and active password reset tokens are stripped automatically from the exported copy.
          </p>
          <a href="/api/v1/studio/backup" class="myflo-btn-primary !text-xs">
            Download Full Backup (.zip)
          </a>
        </div>

        <div
          v-if="canViewUsers"
          class="rounded-2xl border border-[#E2EDE7] bg-white p-6 space-y-4 text-xs dark:border-[#1E332B] dark:bg-[#121F1A]"
        >
          <div class="flex flex-wrap items-center justify-between gap-2">
            <h2 class="text-base font-bold">Staff Accounts (Access Levels)</h2>
            <span v-if="!auth.isSuperAdmin" class="rounded-full bg-amber-100 px-2.5 py-0.5 text-[10px] font-bold uppercase text-amber-800 dark:bg-amber-950/60 dark:text-amber-300">
              Only Super Admin can delete users
            </span>
          </div>

          <form v-if="canManageUsers" @submit.prevent="createUser" class="grid grid-cols-2 gap-2">
            <input v-model="newUser.full_name" required type="text" placeholder="Full Name" class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]" />
            <!-- Gene - Dec 15, 2026: Allow usernames or email addresses when creating staff accounts -->
            <input v-model="newUser.email" required type="text" placeholder="Username or Email" class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]" />
            <!-- Gene - Dec, 17, 2026: Support 8-char min passwords and optional welcome invite email
            <input v-model="newUser.password" required minlength="6" type="password" placeholder="Temp Password" class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]" />
            -->
            <input
              v-model="newUser.password"
              :required="!newUser.send_invite"
              minlength="8"
              type="password"
              :placeholder="newUser.send_invite ? 'Optional (invite sent)' : 'Temp Password (min 8)'"
              class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]"
            />
            <div class="flex gap-1.5">
              <!-- Replaced fixed 4-role select with customizable Access Level dropdown
              <select v-model="newUser.role" ...><option value="editor">Editor</option>...</select>
              -->
              <select
                v-model.number="newUser.access_level_id"
                aria-label="New user access level"
                class="flex-1 rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]"
              >
                <option v-for="lvl in assignableLevels" :key="lvl.id" :value="lvl.id">
                  {{ lvl.name }}
                </option>
              </select>
              <button type="submit" class="myflo-btn-primary !px-3 !text-xs">Add</button>
            </div>
            <!-- Gene - Dec, 17, 2026: Optional welcome email toggle when creating a staff user -->
            <label class="col-span-2 flex items-center gap-2 text-[11px] text-[#354F44] dark:text-[#98B3A7]">
              <input v-model="newUser.send_invite" type="checkbox" class="rounded accent-[#0A8F5C]" />
              <span>Send welcome setup link via email (requires an email address above)</span>
            </label>
          </form>

          <!-- Gene - Dec 15, 2026: Inline staff role, password reset, enable/disable, and Super Admin delete controls -->
          <div class="divide-y divide-[#E2EDE7] dark:divide-[#1E332B]">
            <div v-for="u in users" :key="u.id" class="py-2.5 space-y-2">
              <div class="flex flex-wrap items-center justify-between gap-2">
                <div class="min-w-0">
                  <div class="flex flex-wrap items-center gap-2">
                    <span class="font-bold">{{ u.full_name }}</span>
                    <span
                      v-if="u.is_super_admin"
                      class="rounded-full bg-[#0A8F5C] px-2 py-0.5 text-[10px] font-bold uppercase text-white"
                    >
                      Super Admin
                    </span>
                    <span
                      v-if="!u.is_active"
                      class="rounded-full bg-red-100 px-2 py-0.5 text-[10px] font-bold uppercase text-red-700 dark:bg-red-950 dark:text-red-300"
                    >
                      Inactive
                    </span>
                  </div>
                  <div class="text-[#4B6359]">{{ u.email }}</div>
                </div>
                <div class="flex flex-wrap items-center gap-1.5">
                  <select
                    :value="u.access_level_id"
                    :disabled="!canManageUsers || u.id === auth.user?.id || (u.is_super_admin && !auth.isSuperAdmin)"
                    @change="updateUserAccessLevel(u, Number($event.target.value))"
                    aria-label="Access level"
                    class="rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2 py-1 text-[11px] font-semibold disabled:opacity-60 dark:border-[#1E332B] dark:bg-[#0B1411]"
                  >
                    <option
                      v-for="lvl in levels"
                      :key="lvl.id"
                      :value="lvl.id"
                      :disabled="lvl.is_super_admin && !auth.isSuperAdmin"
                    >
                      {{ lvl.name }}
                    </option>
                  </select>
                  <button
                    v-if="canManageUsers"
                    type="button"
                    :disabled="u.is_super_admin && !auth.isSuperAdmin"
                    @click="startResetPassword(u)"
                    class="myflo-btn-secondary !px-2 !py-1 !text-[11px] disabled:opacity-50"
                  >
                    Reset PW
                  </button>
                  <!-- Gene - Dec, 17, 2026: Send one-time password change and sign-in screen link by email -->
                  <button
                    v-if="canManageUsers"
                    type="button"
                    :disabled="!u.is_active || (u.is_super_admin && !auth.isSuperAdmin)"
                    @click="openUserEmailModal(u)"
                    class="myflo-btn-secondary !px-2 !py-1 !text-[11px] disabled:opacity-50"
                    title="Send password setup & login link by email"
                  >
                    <Mail class="h-3 w-3 text-[#0A8F5C]" />
                    Email Link
                  </button>
                  <button
                    v-if="canManageUsers"
                    type="button"
                    :disabled="u.id === auth.user?.id || (u.is_super_admin && !auth.isSuperAdmin)"
                    @click="toggleUserActive(u)"
                    class="myflo-btn-secondary !px-2 !py-1 !text-[11px] disabled:opacity-50"
                  >
                    {{ u.is_active ? 'Disable' : 'Enable' }}
                  </button>
                  <!-- Only Super Admin can delete users -->
                  <button
                    v-if="auth.isSuperAdmin"
                    type="button"
                    :disabled="u.id === auth.user?.id"
                    @click="removeUser(u)"
                    class="rounded-lg border border-red-200 px-2 py-1 text-[11px] font-semibold text-red-700 hover:bg-red-50 disabled:opacity-50 dark:border-red-900 dark:text-red-300 dark:hover:bg-red-950/40"
                  >
                    Delete
                  </button>
                </div>
              </div>
              <form
                v-if="resettingUserId === u.id"
                @submit.prevent="saveUserPassword(u)"
                class="flex flex-wrap items-center gap-2 pt-1"
              >
                <!-- Gene - Dec, 17, 2026: Require 8+ characters when resetting staff passwords
                <input
                  v-model="resetPasswordValue"
                  type="password"
                  required
                  minlength="6"
                  placeholder="New password (min 6 chars)"
                  class="flex-1 min-w-[180px] rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-1.5 text-xs dark:border-[#1E332B] dark:bg-[#0B1411]"
                />
                -->
                <input
                  v-model="resetPasswordValue"
                  type="password"
                  required
                  minlength="8"
                  placeholder="New password (min 8 chars)"
                  class="flex-1 min-w-[180px] rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-2.5 py-1.5 text-xs dark:border-[#1E332B] dark:bg-[#0B1411]"
                />
                <button type="submit" class="myflo-btn-primary !px-2.5 !py-1 !text-[11px]">Save</button>
                <button type="button" @click="cancelResetPassword" class="myflo-btn-secondary !px-2.5 !py-1 !text-[11px]">Cancel</button>
              </form>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- Gene - Dec, 17, 2026: Modal to email a staff user a one-time password change and login link -->
    <Teleport to="body">
      <div
        v-if="emailUserTarget"
        class="fixed inset-0 z-[75] flex items-center justify-center bg-black/55 p-4 backdrop-blur-sm"
        @click.self="closeUserEmailModal"
      >
        <form
          @submit.prevent="submitUserEmailLink"
          class="w-full max-w-md rounded-2xl border border-[#DCEAE2] bg-white p-6 space-y-4 shadow-2xl text-xs dark:border-[#1E332B] dark:bg-[#121F1A]"
        >
          <div class="flex items-start justify-between gap-2">
            <div>
              <h3 class="flex items-center gap-2 text-base font-bold text-[#10221B] dark:text-[#EDF5F0]">
                <Mail class="h-4 w-4 text-[#0A8F5C]" />
                Send Password &amp; Sign-In Link
              </h3>
              <p class="mt-0.5 text-[#4B6359] dark:text-[#98B3A7]">
                {{ emailUserTarget.full_name }} ({{ emailUserTarget.email }})
              </p>
            </div>
            <button
              type="button"
              :disabled="sendingUserEmail"
              @click="closeUserEmailModal"
              class="rounded-lg p-1 text-[#4B6359] hover:bg-[#ECF7F1] dark:text-[#98B3A7]"
              aria-label="Close"
            >
              <X class="h-4 w-4" />
            </button>
          </div>

          <div
            v-if="!emailConfigured"
            class="rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs text-amber-900 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-200"
          >
            {{
              !emailEnabled
                ? 'Email sending is currently disabled in Studio Settings.'
                : 'Email is not configured yet. Configure email settings first before sending links.'
            }}
          </div>

          <div
            v-if="hasEmailLogin(emailUserTarget)"
            class="rounded-xl border border-[#DCEAE2] bg-[#F6FAF8] p-3 dark:border-[#1E332B] dark:bg-[#0B1411]"
          >
            <span class="font-semibold">Recipient:</span>
            <span class="ml-1 font-mono">{{ emailUserTarget.email }}</span>
          </div>

          <div v-else>
            <label class="block font-semibold mb-1">Recipient Email</label>
            <input
              v-model="emailUserRecipient"
              type="email"
              required
              placeholder="staff.member@example.com"
              class="w-full rounded-lg border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 dark:border-[#1E332B] dark:bg-[#0B1411]"
            />
            <p class="mt-1 text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
              This account signs in with username <code class="font-mono">{{ emailUserTarget.email }}</code>. Enter where to deliver the link.
            </p>
          </div>

          <!-- Gene - Dec, 17, 2026: Show active sender, unsaved edits warning, sandbox warning, and live expiry hours -->
          <div
            v-if="emailConfigured"
            class="rounded-xl border border-[#DCEAE2] bg-[#F6FAF8] px-3 py-2 text-[11px] text-[#4B6359] dark:border-[#1E332B] dark:bg-[#0B1411] dark:text-[#98B3A7]"
          >
            <span class="font-semibold text-[#10221B] dark:text-[#EDF5F0]">Sending via:</span>
            <span class="ml-1 font-mono">{{ modalSenderSummary }}</span>
          </div>

          <div
            v-if="canManageSettings && hasUnsavedEmailSettings"
            class="rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs text-amber-900 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-200"
          >
            You have unsaved changes in Email Delivery Settings. Save them first if you want this email to use them.
          </div>

          <div
            v-if="emailConfigured && savedEmailSandbox"
            class="rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs text-amber-900 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-200"
          >
            Resend's <code class="font-mono">@resend.dev</code> test sender only delivers to your own Resend account email. Verify a domain at <code class="font-mono">resend.com/domains</code> and update From Email to email other staff.
          </div>

          <!--
          <p class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
            Sends a one-time link (valid for 24 hours) so this user can change their password and sign in.
          </p>
          -->
          <p class="text-[11px] text-[#4B6359] dark:text-[#98B3A7]">
            Sends a one-time link (valid for {{ settings.reset_expire_hours || 24 }} hours) so this user can change their password and sign in.
          </p>

          <div v-if="emailUserError" class="rounded-xl bg-red-50 p-3 text-xs text-red-700 dark:bg-red-950/50 dark:text-red-300">
            {{ emailUserError }}
          </div>

          <!-- Gene - Dec, 17, 2026: Keep previous footer intact and add Copy One-Time Link support
          <div class="flex justify-end gap-2 pt-1">
            <button type="button" :disabled="sendingUserEmail" @click="closeUserEmailModal" class="myflo-btn-secondary !text-xs">
              Cancel
            </button>
            <button
              type="submit"
              :disabled="sendingUserEmail || !emailConfigured"
              class="myflo-btn-primary !text-xs"
            >
              <Mail class="h-3.5 w-3.5" />
              {{ sendingUserEmail ? 'Sending...' : 'Send Link' }}
            </button>
          </div>
          -->
          <!-- Gene - Dec, 17, 2026: Allow generating and copying a one-time reset link directly -->
          <div
            v-if="generatedResetUrl"
            class="rounded-xl border border-[#A9DFC3] bg-[#ECF7F1] p-3 space-y-2 dark:border-[#1E332B] dark:bg-[#173026]"
          >
            <div class="flex items-center justify-between gap-2">
              <span class="font-semibold text-[#055C3A] dark:text-[#72CA9B]">One-Time Link Ready</span>
              <button
                type="button"
                @click="copyGeneratedResetUrl"
                class="inline-flex items-center gap-1 rounded-lg bg-[#0A8F5C] px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-[#08774D]"
              >
                <Check v-if="copiedResetLink" class="h-3 w-3" />
                <Copy v-else class="h-3 w-3" />
                {{ copiedResetLink ? 'Copied' : 'Copy Link' }}
              </button>
            </div>
            <input
              :value="generatedResetUrl"
              readonly
              @focus="$event.target.select()"
              class="w-full rounded-lg border border-[#DCEAE2] bg-white px-2.5 py-1.5 font-mono text-[11px] dark:border-[#1E332B] dark:bg-[#0B1411]"
            />
          </div>

          <div class="flex flex-wrap items-center justify-between gap-2 pt-1">
            <button
              type="button"
              :disabled="sendingUserEmail || generatingResetLink"
              @click="createResetLinkForModal"
              class="myflo-btn-secondary !text-xs"
            >
              <Link2 class="h-3.5 w-3.5" />
              {{ generatingResetLink ? 'Generating...' : 'Copy One-Time Link' }}
            </button>
            <div class="flex gap-2">
              <button type="button" :disabled="sendingUserEmail || generatingResetLink" @click="closeUserEmailModal" class="myflo-btn-secondary !text-xs">
                Cancel
              </button>
              <button
                type="submit"
                :disabled="sendingUserEmail || generatingResetLink || !emailConfigured"
                class="myflo-btn-primary !text-xs"
              >
                <Mail class="h-3.5 w-3.5" />
                {{ sendingUserEmail ? 'Sending...' : 'Send Link' }}
              </button>
            </div>
          </div>
        </form>
      </div>
    </Teleport>
  </div>
</template>

<script setup>
// Gene - Dec 12, 2026: Admin settings and user creation logic
// Gene - Dec, 16, 2026: Integrate access level dropdowns and Super Admin user deletion guards
// import { computed, onMounted, reactive, ref } from 'vue'
// Gene - Dec, 17, 2026: Add Mail/X icons and unmount cleanup for SMTP settings and user email links
// import { Mail, X } from 'lucide-vue-next'
// Gene - Dec, 17, 2026: Add Copy, Check, Link2 icons for manual one-time reset link generation
import { Check, Copy, Link2, Mail, X } from 'lucide-vue-next'
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { apiRequest } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import { useRuntimeStore } from '@/stores/runtime'
import { useSearchStore } from '@/stores/search'
import { useUiStore } from '@/stores/ui'

const auth = useAuthStore()
const runtime = useRuntimeStore()
const ui = useUiStore()
const searchStore = useSearchStore()

const canManageSettings = computed(() => auth.hasPermission('settings.manage'))
const canDownloadBackup = computed(() => auth.hasPermission('backup.download'))
const canViewUsers = computed(() => auth.hasPermission('users.view'))
const canManageUsers = computed(() => auth.hasPermission('users.manage'))

const settings = reactive({
  site_name: '',
  support_email: '',
  support_phone: '',
  gemini_model: 'gemini-2.5-flash',
  gemini_configured: false,
  gemini_key_masked: '',
  // Gene - Dec, 17, 2026: Track SMTP and public site URL fields in Settings
  // Gene - Dec 17, 2026: Track DB-driven email toggle, provider preset, masked key, and Mandrill options
  public_base_url: '',
  email_enabled: true,
  email_provider: 'smtp',
  email_ready: false,
  smtp_host: '',
  smtp_port: 587,
  smtp_username: '',
  smtp_use_tls: true,
  smtp_use_ssl: false,
  smtp_from_email: '',
  smtp_from_name: '',
  // Gene - Dec, 17, 2026: Track per-provider saved sender addresses
  provider_senders: {},
  smtp_password_set: false,
  smtp_password_masked: '',
  smtp_configured: false,
  // Gene - Dec, 17, 2026: Track saved Resend API key status, sandbox flag, and reset expiry hours
  resend_api_key_set: false,
  resend_api_key_masked: '',
  resend_sandbox: false,
  reset_expire_hours: 24,
  mandrill_tags: 'myflohelp',
  mandrill_subaccount: '',
  mandrill_track_opens: false,
  mandrill_track_clicks: false
})
const settingsLoaded = ref(false)
// Gene - Dec, 17, 2026: Track saved email snapshot so unsaved edits block test sends
const savedEmailProvider = ref('smtp')
const savedEmailSnapshot = reactive({
  email_provider: 'smtp',
  smtp_from_email: '',
  smtp_from_name: '',
  public_base_url: '',
  smtp_host: '',
  smtp_port: 587,
  smtp_username: '',
  smtp_use_tls: true,
  smtp_use_ssl: false,
  mandrill_tags: 'myflohelp',
  mandrill_subaccount: '',
  mandrill_track_opens: false,
  mandrill_track_clicks: false,
  resend_sandbox: false
})
const EMAIL_PROVIDERS = [
  { id: 'resend', label: 'Resend', subtitle: 'HTTPS API (Recommended)' },
  { id: 'mandrill', label: 'Mandrill', subtitle: 'SMTP API key' },
  { id: 'mailchannels', label: 'MailChannels', subtitle: 'SMTP relay' },
  { id: 'smtp', label: 'Custom SMTP', subtitle: 'SMTP server / relay' }
]
const newGeminiKey = ref('')
const newSmtpPassword = ref('')
const newResendApiKey = ref('')
const savingSmtp = ref(false)
const togglingEmail = ref(false)
const clearingSmtpPassword = ref(false)
const clearingResendKey = ref(false)
const testEmailTo = ref('')
const sendingTest = ref(false)
const users = ref([])
const levels = ref([])
// const newUser = reactive({ full_name: '', email: '', password: '', role: 'editor', access_level_id: null })
// Gene - Dec, 17, 2026: Track send_invite option and manual reset link modal state
const newUser = reactive({ full_name: '', email: '', password: '', role: 'editor', access_level_id: null, send_invite: false })
const resettingUserId = ref(null)
const resetPasswordValue = ref('')
const emailUserTarget = ref(null)
const emailUserRecipient = ref('')
const emailUserError = ref('')
const sendingUserEmail = ref(false)
const generatedResetUrl = ref('')
const generatingResetLink = ref(false)
const copiedResetLink = ref(false)

const isResend = computed(() => settings.email_provider === 'resend')
const isMandrill = computed(() => settings.email_provider === 'mandrill')

function providerLabelFor(id) {
  return EMAIL_PROVIDERS.find((p) => p.id === id)?.label || 'SMTP'
}

const savedProviderLabel = computed(() => providerLabelFor(savedEmailProvider.value))
const selectedProviderLabel = computed(() => providerLabelFor(settings.email_provider))
const hasUnsavedProvider = computed(
  () => settingsLoaded.value && settings.email_provider !== savedEmailProvider.value
)

// Gene - Dec, 17, 2026: Track unsaved email fields, draft @resend.dev warning, and modal sender summary
function normStr(val) {
  return String(val ?? '').trim()
}

function normUrl(val) {
  return normStr(val).replace(/\/+$/, '')
}

function syncSavedEmailSnapshot(src) {
  if (!src) return
  if (src.email_provider) {
    savedEmailProvider.value = src.email_provider
    savedEmailSnapshot.email_provider = src.email_provider
  }
  savedEmailSnapshot.smtp_from_email = normStr(src.smtp_from_email)
  savedEmailSnapshot.smtp_from_name = normStr(src.smtp_from_name)
  savedEmailSnapshot.public_base_url = normUrl(src.public_base_url)
  savedEmailSnapshot.smtp_host = normStr(src.smtp_host)
  savedEmailSnapshot.smtp_port = Number(src.smtp_port) || 587
  savedEmailSnapshot.smtp_username = normStr(src.smtp_username)
  savedEmailSnapshot.smtp_use_tls = Boolean(src.smtp_use_tls)
  savedEmailSnapshot.smtp_use_ssl = Boolean(src.smtp_use_ssl)
  savedEmailSnapshot.mandrill_tags = normStr(src.mandrill_tags)
  savedEmailSnapshot.mandrill_subaccount = normStr(src.mandrill_subaccount)
  savedEmailSnapshot.mandrill_track_opens = Boolean(src.mandrill_track_opens)
  savedEmailSnapshot.mandrill_track_clicks = Boolean(src.mandrill_track_clicks)
  savedEmailSnapshot.resend_sandbox = Boolean(src.resend_sandbox)
}

const hasUnsavedEmailSettings = computed(() => {
  if (!settingsLoaded.value) return false
  if (hasUnsavedProvider.value) return true
  if (normStr(settings.smtp_from_email) !== savedEmailSnapshot.smtp_from_email) return true
  if (normStr(settings.smtp_from_name) !== savedEmailSnapshot.smtp_from_name) return true
  if (normUrl(settings.public_base_url) !== savedEmailSnapshot.public_base_url) return true
  if (isResend.value) {
    return newResendApiKey.value.trim().length > 0
  }
  if (normStr(settings.smtp_host) !== savedEmailSnapshot.smtp_host) return true
  if ((Number(settings.smtp_port) || 587) !== savedEmailSnapshot.smtp_port) return true
  if (normStr(settings.smtp_username) !== savedEmailSnapshot.smtp_username) return true
  if (Boolean(settings.smtp_use_tls) !== savedEmailSnapshot.smtp_use_tls) return true
  if (Boolean(settings.smtp_use_ssl) !== savedEmailSnapshot.smtp_use_ssl) return true
  if (normStr(settings.mandrill_tags) !== savedEmailSnapshot.mandrill_tags) return true
  if (normStr(settings.mandrill_subaccount) !== savedEmailSnapshot.mandrill_subaccount) return true
  if (Boolean(settings.mandrill_track_opens) !== savedEmailSnapshot.mandrill_track_opens) return true
  if (Boolean(settings.mandrill_track_clicks) !== savedEmailSnapshot.mandrill_track_clicks) return true
  return newSmtpPassword.value.trim().length > 0
})

const draftFromIsResendDev = computed(() =>
  normStr(settings.smtp_from_email).toLowerCase().endsWith('@resend.dev')
)

const savedEmailSandbox = computed(() => {
  if (canManageSettings.value && settingsLoaded.value) return Boolean(savedEmailSnapshot.resend_sandbox)
  return Boolean(runtime.loaded && runtime.capabilities.email_sandbox)
})

const modalSenderSummary = computed(() => {
  if (canManageSettings.value && settingsLoaded.value) {
    return savedEmailSnapshot.smtp_from_email
      ? `${savedProviderLabel.value} (${savedEmailSnapshot.smtp_from_email})`
      : savedProviderLabel.value
  }
  return providerLabelFor(runtime.capabilities.email_provider)
})

// Gene - Dec, 17, 2026: Reflect saved provider in top status badge instead of unsaved tab clicks
// const emailStatusBadge = computed(() => {
//   if (!settings.email_enabled) {
//     return {
//       label: 'Disabled',
//       cls: 'bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300'
//     }
//   }
//   if (settings.email_ready) {
//     // const names = { mandrill: 'Mandrill', mailchannels: 'MailChannels', smtp: 'SMTP' }
//     // Gene - Dec, 17, 2026: Include Resend in status badge label map
//     const names = { resend: 'Resend', mandrill: 'Mandrill', mailchannels: 'MailChannels', smtp: 'SMTP' }
//     const providerLabel = names[settings.email_provider] || 'SMTP'
//     return {
//       label: `Enabled · ${providerLabel}`,
//       cls: 'bg-[#ECF7F1] text-[#0A8F5C] dark:bg-[#173026] dark:text-[#72CA9B]'
//     }
//   }
//   return {
//     label: 'Not Configured',
//     cls: 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300'
//   }
// })
const emailStatusBadge = computed(() => {
  if (!settings.email_enabled) {
    return {
      label: 'All Off',
      cls: 'bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300'
    }
  }
  if (settings.email_ready) {
    return {
      label: `Active: ${savedProviderLabel.value}`,
      cls: 'bg-[#ECF7F1] text-[#0A8F5C] dark:bg-[#173026] dark:text-[#72CA9B]'
    }
  }
  return {
    label: `${savedProviderLabel.value} - Not Configured`,
    cls: 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300'
  }
})

function providerCardBadge(id) {
  if (savedEmailProvider.value === id) {
    if (!settings.email_enabled) {
      return {
        label: 'Paused',
        cls: 'bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300'
      }
    }
    if (settings.email_ready) {
      return {
        label: 'Active',
        cls: 'bg-[#0A8F5C] text-white'
      }
    }
    return {
      label: 'Needs Setup',
      cls: 'bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300'
    }
  }
  if (settings.email_provider === id) {
    return {
      label: 'Editing',
      cls: 'bg-sky-100 text-sky-800 dark:bg-sky-950/60 dark:text-sky-300'
    }
  }
  return {
    label: 'Off',
    cls: 'bg-slate-100 text-slate-500 dark:bg-slate-800 dark:text-slate-400'
  }
}

function providerCardClass(id) {
  if (savedEmailProvider.value === id) {
    if (settings.email_enabled && settings.email_ready) {
      return 'border-2 border-[#0A8F5C] bg-[#ECF7F1] dark:border-[#0A8F5C] dark:bg-[#173026]'
    }
    return 'border-2 border-amber-400 bg-amber-50/60 dark:border-amber-700 dark:bg-amber-950/20'
  }
  if (settings.email_provider === id) {
    return 'border-2 border-dashed border-[#0A8F5C] bg-[#F6FAF8] dark:border-[#52B667] dark:bg-[#0B1411]'
  }
  return 'border-[#DCEAE2] bg-[#F6FAF8]/60 opacity-70 hover:opacity-100 hover:border-[#A9DFC3] dark:border-[#1E332B] dark:bg-[#0B1411]'
}

function providerDotClass(id) {
  if (savedEmailProvider.value === id) {
    return settings.email_enabled && settings.email_ready
      ? 'border-[#0A8F5C] bg-[#0A8F5C]'
      : 'border-amber-500 bg-amber-500'
  }
  if (settings.email_provider === id) {
    return 'border-[#0A8F5C] bg-transparent'
  }
  return 'border-slate-300 bg-transparent dark:border-slate-600'
}

const emailEnabled = computed(() => {
  if (canManageSettings.value && settingsLoaded.value) return Boolean(settings.email_enabled)
  if (runtime.loaded) return runtime.capabilities.email_enabled !== false
  return true
})

const emailConfigured = computed(() => {
  if (canManageSettings.value && settingsLoaded.value) return Boolean(settings.email_ready)
  if (runtime.loaded) return Boolean(runtime.capabilities.email_configured)
  return true
})

const assignableLevels = computed(() =>
  levels.value.filter((lvl) => auth.isSuperAdmin || !lvl.is_super_admin)
)

async function load() {
  const tasks = []
  if (canManageSettings.value) {
    tasks.push(
      apiRequest('/api/v1/settings').then((sRes) => {
        Object.assign(settings, sRes)
        // if (sRes.email_provider) savedEmailProvider.value = sRes.email_provider
        // Gene - Dec, 17, 2026: Snapshot saved email fields on load
        syncSavedEmailSnapshot(sRes)
        settingsLoaded.value = true
        if (!testEmailTo.value) {
          const userEmail = auth.user?.email || ''
          testEmailTo.value = userEmail.includes('@') ? userEmail : (sRes.support_email || '')
        }
      })
    )
  }
  if (canViewUsers.value) {
    tasks.push(apiRequest('/api/v1/users').then((uRes) => { users.value = uRes.items || [] }))
    tasks.push(
      apiRequest('/api/v1/access-levels').then((aRes) => {
        levels.value = aRes.items || []
        if (!newUser.access_level_id && assignableLevels.value.length) {
          const def = assignableLevels.value.find((l) => l.slug === 'support') || assignableLevels.value[0]
          newUser.access_level_id = def.id
        }
      })
    )
  }
  await Promise.all(tasks)
}

async function saveSettings() {
  const body = {
    site_name: settings.site_name,
    support_email: settings.support_email,
    support_phone: settings.support_phone,
    gemini_model: settings.gemini_model
  }
  if (newGeminiKey.value.trim()) {
    body.gemini_api_key = newGeminiKey.value.trim()
  }
  // Gene - Dec, 17, 2026: Catch API validation or network errors on settings save
  const preserveUnsavedEmail = hasUnsavedEmailSettings.value
  try {
    const updated = await apiRequest('/api/v1/settings', { method: 'PATCH', body })
    // Object.assign(settings, updated)
    // Gene - Dec, 17, 2026: Update general/AI fields without overwriting unsaved email edits
    settings.site_name = updated.site_name
    settings.support_email = updated.support_email
    settings.support_phone = updated.support_phone
    settings.gemini_model = updated.gemini_model
    settings.gemini_configured = updated.gemini_configured
    settings.gemini_key_masked = updated.gemini_key_masked
    settings.smtp_configured = updated.smtp_configured
    settings.email_ready = updated.email_ready
    settings.resend_sandbox = Boolean(updated.resend_sandbox)
    settings.reset_expire_hours = updated.reset_expire_hours || 24
    if (!preserveUnsavedEmail) {
      settings.smtp_from_email = updated.smtp_from_email
      settings.smtp_from_name = updated.smtp_from_name
      // Gene - Dec, 17, 2026: Keep saved per-provider sender overrides in sync
      settings.provider_senders = updated.provider_senders || {}
      syncSavedEmailSnapshot(updated)
    }
    newGeminiKey.value = ''
    await runtime.loadRuntime()
    searchStore.loadSearchIndex(true)
    ui.notify('Settings saved')
  } catch (err) {
    ui.notify(err.message || 'Failed to save settings', 'error')
  }
}

function onToggleTls() {
  if (settings.smtp_use_tls) settings.smtp_use_ssl = false
}

function onToggleSsl() {
  if (settings.smtp_use_ssl) settings.smtp_use_tls = false
}

// Gene - Dec 17, 2026: Provider preset, immediate ON/OFF toggle, and saved credential clearing handlers
/*
function selectEmailProvider(provider) {
  settings.email_provider = provider
  if (provider === 'mandrill') {
    settings.smtp_host = 'smtp.mandrillapp.com'
    settings.smtp_port = 587
    settings.smtp_use_tls = true
    settings.smtp_use_ssl = false
    if (!settings.smtp_from_email) settings.smtp_from_email = 'noreply@myflo.com.au'
    if (!settings.mandrill_tags) settings.mandrill_tags = 'myflohelp'
  } else if (provider === 'mailchannels') {
    settings.smtp_host = 'smtp.mailchannels.net'
    settings.smtp_port = 587
    settings.smtp_use_tls = true
    settings.smtp_use_ssl = false
  }
}
*/
function selectEmailProvider(provider) {
  // Gene - Dec, 17, 2026: Keep per-provider sender overrides when switching presets
  const prev = settings.email_provider
  if (prev && prev !== provider) {
    const currentFrom = normStr(settings.smtp_from_email)
    const currentName = normStr(settings.smtp_from_name)
    const canStoreEmail = Boolean(
      currentFrom && (prev === 'resend' || !currentFrom.toLowerCase().endsWith('@resend.dev'))
    )
    if (canStoreEmail || currentName) {
      settings.provider_senders = {
        ...(settings.provider_senders || {}),
        [prev]: {
          ...(settings.provider_senders?.[prev] || {}),
          ...(canStoreEmail ? { from_email: currentFrom } : {}),
          ...(currentName ? { from_name: currentName } : {})
        }
      }
    }
  }
  settings.email_provider = provider
  const remembered = settings.provider_senders?.[provider]
  const rememberedEmail = normStr(remembered?.from_email)
  const rememberedName = normStr(remembered?.from_name)
  if (rememberedEmail) {
    settings.smtp_from_email = rememberedEmail
  } else if (provider !== 'resend' && normStr(settings.smtp_from_email).toLowerCase().endsWith('@resend.dev')) {
    settings.smtp_from_email = ''
  }
  if (rememberedName) {
    settings.smtp_from_name = rememberedName
  }
  if (provider === 'mandrill') {
    settings.smtp_host = 'smtp.mandrillapp.com'
    settings.smtp_port = 587
    settings.smtp_use_tls = true
    settings.smtp_use_ssl = false
    if (!settings.smtp_from_email) settings.smtp_from_email = 'noreply@myflo.com.au'
    if (!settings.mandrill_tags) settings.mandrill_tags = 'myflohelp'
  } else if (provider === 'mailchannels') {
    settings.smtp_host = 'smtp.mailchannels.net'
    settings.smtp_port = 587
    settings.smtp_use_tls = true
    settings.smtp_use_ssl = false
  }
}

async function toggleEmailEnabled() {
  togglingEmail.value = true
  const nextEnabled = !settings.email_enabled
  try {
    const updated = await apiRequest('/api/v1/settings', {
      method: 'PATCH',
      body: { email_enabled: nextEnabled }
    })
    settings.email_enabled = updated.email_enabled
    settings.smtp_configured = updated.smtp_configured
    settings.email_ready = updated.email_ready
    settings.resend_sandbox = Boolean(updated.resend_sandbox)
    savedEmailSnapshot.resend_sandbox = Boolean(updated.resend_sandbox)
    if (updated.email_provider) {
      savedEmailProvider.value = updated.email_provider
      savedEmailSnapshot.email_provider = updated.email_provider
    }
    settingsLoaded.value = true
    await runtime.loadRuntime()
    // ui.notify(updated.email_enabled ? 'Email sending enabled' : 'Email sending disabled (saved settings kept)')
    ui.notify(
      updated.email_enabled
        ? `Email sending enabled (${savedProviderLabel.value} is active)`
        : 'Email sending disabled (all 4 providers are off)'
    )
  } catch (err) {
    ui.notify(err.message || 'Failed to update email status', 'error')
  } finally {
    togglingEmail.value = false
  }
}

async function clearSmtpPassword() {
  if (!window.confirm('Clear the saved SMTP password / Mandrill API key?')) return
  clearingSmtpPassword.value = true
  try {
    const updated = await apiRequest('/api/v1/settings', {
      method: 'PATCH',
      body: { clear_smtp_password: true }
    })
    settings.smtp_password_set = updated.smtp_password_set
    settings.smtp_password_masked = updated.smtp_password_masked
    settings.smtp_configured = updated.smtp_configured
    settings.email_ready = updated.email_ready
    settings.resend_sandbox = Boolean(updated.resend_sandbox)
    savedEmailSnapshot.resend_sandbox = Boolean(updated.resend_sandbox)
    if (updated.email_provider) {
      savedEmailProvider.value = updated.email_provider
      savedEmailSnapshot.email_provider = updated.email_provider
    }
    newSmtpPassword.value = ''
    await runtime.loadRuntime()
    ui.notify('Saved key / password cleared')
  } catch (err) {
    ui.notify(err.message || 'Failed to clear saved key', 'error')
  } finally {
    clearingSmtpPassword.value = false
  }
}

async function clearResendKey() {
  if (!window.confirm('Clear the saved Resend API key?')) return
  clearingResendKey.value = true
  try {
    const updated = await apiRequest('/api/v1/settings', {
      method: 'PATCH',
      body: { clear_resend_api_key: true }
    })
    settings.resend_api_key_set = updated.resend_api_key_set
    settings.resend_api_key_masked = updated.resend_api_key_masked
    settings.smtp_configured = updated.smtp_configured
    settings.email_ready = updated.email_ready
    settings.resend_sandbox = Boolean(updated.resend_sandbox)
    savedEmailSnapshot.resend_sandbox = Boolean(updated.resend_sandbox)
    if (updated.email_provider) {
      savedEmailProvider.value = updated.email_provider
      savedEmailSnapshot.email_provider = updated.email_provider
    }
    newResendApiKey.value = ''
    await runtime.loadRuntime()
    ui.notify('Saved Resend API key cleared')
  } catch (err) {
    ui.notify(err.message || 'Failed to clear Resend API key', 'error')
  } finally {
    clearingResendKey.value = false
  }
}

async function saveEmailSettings() {
  savingSmtp.value = true
  try {
    // Gene - Dec, 17, 2026: Save shared sender fields plus Resend key or SMTP settings depending on provider
    // const body = {
    //   public_base_url: settings.public_base_url,
    //   email_enabled: Boolean(settings.email_enabled),
    //   email_provider: settings.email_provider,
    //   smtp_host: settings.smtp_host,
    //   smtp_port: Number(settings.smtp_port) || 587,
    //   smtp_username: settings.smtp_username,
    //   smtp_use_tls: Boolean(settings.smtp_use_tls),
    //   smtp_use_ssl: Boolean(settings.smtp_use_ssl),
    //   smtp_from_email: settings.smtp_from_email,
    //   smtp_from_name: settings.smtp_from_name,
    //   mandrill_tags: settings.mandrill_tags,
    //   mandrill_subaccount: settings.mandrill_subaccount,
    //   mandrill_track_opens: Boolean(settings.mandrill_track_opens),
    //   mandrill_track_clicks: Boolean(settings.mandrill_track_clicks)
    // }
    // if (newSmtpPassword.value.trim()) {
    //   body.smtp_password = newSmtpPassword.value.trim()
    // }
    const body = {
      public_base_url: settings.public_base_url,
      email_enabled: Boolean(settings.email_enabled),
      email_provider: settings.email_provider,
      smtp_from_email: settings.smtp_from_email,
      smtp_from_name: settings.smtp_from_name
    }
    if (isResend.value) {
      if (newResendApiKey.value.trim()) {
        body.resend_api_key = newResendApiKey.value.trim()
      }
    } else {
      Object.assign(body, {
        smtp_host: settings.smtp_host,
        smtp_port: Number(settings.smtp_port) || 587,
        smtp_username: settings.smtp_username,
        smtp_use_tls: Boolean(settings.smtp_use_tls),
        smtp_use_ssl: Boolean(settings.smtp_use_ssl),
        mandrill_tags: settings.mandrill_tags,
        mandrill_subaccount: settings.mandrill_subaccount,
        mandrill_track_opens: Boolean(settings.mandrill_track_opens),
        mandrill_track_clicks: Boolean(settings.mandrill_track_clicks)
      })
      if (newSmtpPassword.value.trim()) {
        body.smtp_password = newSmtpPassword.value.trim()
      }
    }
    const switched = settings.email_provider !== savedEmailProvider.value
    const updated = await apiRequest('/api/v1/settings', { method: 'PATCH', body })
    Object.assign(settings, updated)
    // if (updated.email_provider) savedEmailProvider.value = updated.email_provider
    syncSavedEmailSnapshot(updated)
    settingsLoaded.value = true
    newSmtpPassword.value = ''
    newResendApiKey.value = ''
    await runtime.loadRuntime()
    // ui.notify('Email settings saved')
    if (switched) {
      ui.notify(
        updated.email_enabled
          ? `Active email provider switched to ${savedProviderLabel.value} (other 3 are off)`
          : `Saved active provider as ${savedProviderLabel.value} (email sending is paused)`
      )
    } else {
      ui.notify('Email settings saved')
    }
  } catch (err) {
    ui.notify(err.message || 'Failed to save email settings', 'error')
  } finally {
    savingSmtp.value = false
  }
}

async function sendTestEmail() {
  if (!testEmailTo.value.trim()) {
    ui.notify('Enter a recipient email address first', 'error')
    return
  }
  sendingTest.value = true
  try {
    const res = await apiRequest('/api/v1/settings/test-email', {
      method: 'POST',
      body: { to_email: testEmailTo.value.trim() },
      timeoutMs: 30000
    })
    // ui.notify(`Test email sent to ${res.sent_to}`)
    // Gene - Dec, 17, 2026: Show active provider and sender in test email confirmation
    const viaLabel = res.provider ? providerLabelFor(res.provider) : ''
    const senderInfo = viaLabel ? ` via ${viaLabel}${res.from_email ? ` (${res.from_email})` : ''}` : ''
    ui.notify(`Test email sent to ${res.sent_to}${senderInfo}`)
  } catch (err) {
    ui.notify(err.message || 'Failed to send test email', 'error')
  } finally {
    sendingTest.value = false
  }
}

/*
async function createUser() {
  try {
    const selectedLevel = levels.value.find((l) => l.id === newUser.access_level_id)
    await apiRequest('/api/v1/users', {
      method: 'POST',
      body: {
        full_name: newUser.full_name,
        email: newUser.email,
        password: newUser.password,
        role: selectedLevel?.base_role || newUser.role,
        access_level_id: newUser.access_level_id
      }
    })
    newUser.full_name = ''
    newUser.email = ''
    newUser.password = ''
    ui.notify('Staff user created')
    await load()
  } catch (err) {
    ui.notify(err.message || 'Failed to create user', 'error')
  }
}
*/
async function createUser() {
  try {
    // Gene - Dec, 17, 2026: Validate 8-char password when set and pass send_invite flag to backend
    const trimmedPw = newUser.password.trim()
    if (trimmedPw && trimmedPw.length < 8) {
      ui.notify('Password must be at least 8 characters', 'error')
      return
    }
    const selectedLevel = levels.value.find((l) => l.id === newUser.access_level_id)
    const body = {
      full_name: newUser.full_name,
      email: newUser.email,
      role: selectedLevel?.base_role || newUser.role,
      access_level_id: newUser.access_level_id,
      send_invite: Boolean(newUser.send_invite)
    }
    if (trimmedPw) {
      body.password = newUser.password
    }
    const res = await apiRequest('/api/v1/users', {
      method: 'POST',
      body
    })
    newUser.full_name = ''
    newUser.email = ''
    newUser.password = ''
    const invited = newUser.send_invite
    newUser.send_invite = false
    if (invited && res.invite_sent) {
      ui.notify('Staff user created and invite email sent')
    } else if (invited && res.invite_error) {
      ui.notify(`Staff user created, but invite email failed: ${res.invite_error}`, 'error')
    } else {
      ui.notify('Staff user created')
    }
    await load()
  } catch (err) {
    ui.notify(err.message || 'Failed to create user', 'error')
  }
}

// Gene - Dec 15, 2026: Staff management actions for access level updates, activation toggle, password reset, and removal
async function updateUserAccessLevel(user, levelId) {
  try {
    await apiRequest(`/api/v1/users/${user.id}`, {
      method: 'PATCH',
      body: { access_level_id: levelId }
    })
    ui.notify(`Updated access level for ${user.email}`)
    await load()
  } catch (err) {
    ui.notify(err.message || 'Failed to update access level', 'error')
    await load()
  }
}

async function toggleUserActive(user) {
  try {
    await apiRequest(`/api/v1/users/${user.id}`, { method: 'PATCH', body: { is_active: !user.is_active } })
    ui.notify(`${user.is_active ? 'Disabled' : 'Enabled'} ${user.email}`)
    await load()
  } catch (err) {
    ui.notify(err.message || 'Failed to update account status', 'error')
  }
}

function startResetPassword(user) {
  resettingUserId.value = user.id
  resetPasswordValue.value = ''
}

function cancelResetPassword() {
  resettingUserId.value = null
  resetPasswordValue.value = ''
}

async function saveUserPassword(user) {
  try {
    await apiRequest(`/api/v1/users/${user.id}`, { method: 'PATCH', body: { password: resetPasswordValue.value } })
    ui.notify(`Password updated for ${user.email}`)
    cancelResetPassword()
  } catch (err) {
    ui.notify(err.message || 'Failed to reset password', 'error')
  }
}

async function removeUser(user) {
  if (!window.confirm(`Delete staff user "${user.email}"? This cannot be undone.`)) return
  try {
    await apiRequest(`/api/v1/users/${user.id}`, { method: 'DELETE' })
    ui.notify(`Deleted ${user.email}`)
    await load()
  } catch (err) {
    ui.notify(err.message || 'Failed to delete user', 'error')
  }
}

function hasEmailLogin(user) {
  return Boolean(user && typeof user.email === 'string' && /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(user.email.trim()))
}

/*
function openUserEmailModal(user) {
  emailUserTarget.value = user
  emailUserRecipient.value = ''
  emailUserError.value = ''
}

function closeUserEmailModal() {
  if (!sendingUserEmail.value) {
    emailUserTarget.value = null
    emailUserRecipient.value = ''
    emailUserError.value = ''
  }
}
*/
function openUserEmailModal(user) {
  emailUserTarget.value = user
  emailUserRecipient.value = ''
  emailUserError.value = ''
  generatedResetUrl.value = ''
  copiedResetLink.value = false
}

function closeUserEmailModal() {
  if (!sendingUserEmail.value && !generatingResetLink.value) {
    emailUserTarget.value = null
    emailUserRecipient.value = ''
    emailUserError.value = ''
    generatedResetUrl.value = ''
    copiedResetLink.value = false
  }
}

// Gene - Dec, 17, 2026: Generate and copy a one-time reset URL when email is offline or sandboxed
async function copyGeneratedResetUrl() {
  if (!generatedResetUrl.value) return
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(generatedResetUrl.value)
      copiedResetLink.value = true
      ui.notify('Reset link copied to clipboard')
      return
    }
  } catch {
    // Fall back to keeping URL selected in the readonly input below
  }
  ui.notify('Copy the reset link from the box below')
}

async function createResetLinkForModal() {
  if (!emailUserTarget.value) return
  emailUserError.value = ''
  copiedResetLink.value = false
  generatingResetLink.value = true
  try {
    const res = await apiRequest(`/api/v1/users/${emailUserTarget.value.id}/create-reset-link`, {
      method: 'POST',
      body: {}
    })
    generatedResetUrl.value = res.reset_url || ''
    await copyGeneratedResetUrl()
  } catch (err) {
    emailUserError.value = err.message || 'Failed to generate reset link'
  } finally {
    generatingResetLink.value = false
  }
}

async function submitUserEmailLink() {
  if (!emailUserTarget.value) return
  emailUserError.value = ''
  sendingUserEmail.value = true
  try {
    const body = hasEmailLogin(emailUserTarget.value)
      ? {}
      : { recipient_email: emailUserRecipient.value.trim() }
    const res = await apiRequest(`/api/v1/users/${emailUserTarget.value.id}/send-reset-email`, {
      method: 'POST',
      body,
      timeoutMs: 30000
    })
    // ui.notify(`Password & login link sent to ${res.sent_to}`)
    // Gene - Dec, 17, 2026: Show active provider and sender in password link confirmation
    const viaLabel = res.provider ? providerLabelFor(res.provider) : ''
    const senderInfo = viaLabel ? ` via ${viaLabel}${res.from_email ? ` (${res.from_email})` : ''}` : ''
    ui.notify(`Password & login link sent to ${res.sent_to}${senderInfo}`)
    emailUserTarget.value = null
    emailUserRecipient.value = ''
  } catch (err) {
    emailUserError.value = err.message || 'Failed to send email link'
  } finally {
    sendingUserEmail.value = false
  }
}

function handleEscape(e) {
  if (e.key === 'Escape') closeUserEmailModal()
}

// onMounted(load)
onMounted(() => {
  load()
  window.addEventListener('keydown', handleEscape)
})
onBeforeUnmount(() => {
  window.removeEventListener('keydown', handleEscape)
})
</script>
