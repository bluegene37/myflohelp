// Gene - Dec 14, 2026: Runtime environment and Vercel staging banner state store
// Gene - Dec, 22, 2026: removed Vercel flags; web20 only
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { apiRequest } from '@/services/api'

const DISMISS_STORAGE_KEY = 'myflo_staging_banner_dismissed'

function readBooleanFlag(raw) {
  const val = String(raw ?? '').trim().toLowerCase()
  if (['1', 'true', 'yes', 'on'].includes(val)) return true
  if (['0', 'false', 'no', 'off'].includes(val)) return false
  return null
}

function readSessionDismissed() {
  try {
    return typeof sessionStorage !== 'undefined' && sessionStorage.getItem(DISMISS_STORAGE_KEY) === '1'
  } catch {
    return false
  }
}

export const useRuntimeStore = defineStore('runtime', () => {
  // const buildVercel = typeof __MYFLO_VERCEL__ !== 'undefined' ? Boolean(__MYFLO_VERCEL__) : false
  // const buildVercelEnv = typeof __MYFLO_VERCEL_ENV__ !== 'undefined' ? String(__MYFLO_VERCEL_ENV__ || '') : ''
  // const buildBranch = typeof __MYFLO_GIT_BRANCH__ !== 'undefined' ? String(__MYFLO_GIT_BRANCH__ || '') : ''
  // const buildSha = typeof __MYFLO_GIT_SHA__ !== 'undefined' ? String(__MYFLO_GIT_SHA__ || '') : ''
  // Gene - Dec, 16, 2026: Read build-time release metadata from Vite defines
  const buildVersion = typeof __MYFLO_VERSION__ !== 'undefined' ? String(__MYFLO_VERSION__ || '1.0.0') : '1.0.0'
  const buildNumber = typeof __MYFLO_BUILD_NUMBER__ !== 'undefined' ? Number(__MYFLO_BUILD_NUMBER__ || 0) : 0
  const buildReleasedAt = typeof __MYFLO_RELEASED_AT__ !== 'undefined' ? String(__MYFLO_RELEASED_AT__ || '') : ''
  const buildCommitSha = typeof __MYFLO_COMMIT_SHA__ !== 'undefined' ? String(__MYFLO_COMMIT_SHA__ || '') : ''
  // const hostIsVercel = typeof window !== 'undefined' && window.location.hostname.endsWith('.vercel.app')
  //
  // const initialIsVercel = buildVercel || Boolean(buildVercelEnv) || hostIsVercel
  const viteAppEnv = String(import.meta.env.VITE_APP_ENV || '').trim().toLowerCase()
  // const initialEnv = viteAppEnv || (buildVercelEnv.toLowerCase() === 'preview' ? 'preview' : (initialIsVercel ? 'staging' : 'development'))
  // Gene - Dec, 22, 2026: default initial env without Vercel host/env checks
  const initialEnv = viteAppEnv || 'development'

  const viteBannerOverride = readBooleanFlag(import.meta.env.VITE_STAGING_BANNER)
  const initialBannerEnabled = viteBannerOverride !== null ? viteBannerOverride : initialEnv !== 'production'
  const initialBannerLabel =
    initialEnv === 'preview'
      ? 'PREVIEW ENVIRONMENT'
      : initialEnv === 'staging'
        ? 'STAGING ENVIRONMENT'
        : initialEnv === 'production'
          ? 'PRODUCTION'
          : 'STAGING / TEST MODE'
  // const initialBannerMsg =
  //   String(import.meta.env.VITE_STAGING_BANNER_TEXT || '').trim() ||
  //   (initialIsVercel
  //     ? 'Vercel Testing Deployment — serverless /tmp storage is ephemeral and may reset between cold starts or redeploys.'
  //     : 'Staging / Testing Environment — preview build for internal testing and verification.')
  const initialBannerMsg =
    String(import.meta.env.VITE_STAGING_BANNER_TEXT || '').trim() ||
    'Staging / Testing Environment — preview build for internal testing and verification.'

  const loaded = ref(false)
  const environment = ref(initialEnv)
  // const isVercel = ref(initialIsVercel)
  // const isServerless = ref(initialIsVercel)
  // const ephemeralStorage = ref(initialIsVercel)
  // const gitBranch = ref(buildBranch)
  // const gitSha = ref(buildSha)
  const bannerEnabled = ref(initialBannerEnabled)
  const bannerLabel = ref(initialBannerLabel)
  const bannerMessage = ref(initialBannerMsg)
  const bannerDismissed = ref(readSessionDismissed())
  const capabilities = ref({
    // pdf_export: !initialIsVercel,
    // folder_scan: !initialIsVercel,
    pdf_export: true,
    folder_scan: true,
    docx_export: true,
    // Gene - Dec, 17, 2026: Track whether SMTP email sending is configured
    // Gene - Dec 17, 2026: Track whether email delivery is enabled and which provider is active
    email_configured: false,
    email_enabled: true,
    email_provider: 'smtp',
    // Gene - Dec, 17, 2026: Track whether Resend uses its sandbox @resend.dev sender
    email_sandbox: false
  })
  const site = ref({
    name: 'myFLO Help Center',
    public_base_url: ''
  })
  // Gene - Dec 26, 2026: Track configurable support contact info from /api/v1/runtime
  const support = ref({
    email: 'support@myflo.com.au',
    phone: '02 9146 6210'
  })
  // Gene - Dec, 16, 2026: Track live release info and auth setup status from /api/v1/runtime
  const release = ref({
    version: buildVersion,
    build_number: buildNumber,
    released_at: buildReleasedAt,
    commit_sha: buildCommitSha
  })
  const authStatus = ref({
    has_users: true,
    ephemeral_jwt_secret: false
  })

  // Gene - Dec 26, 2026: Wait until runtime metadata loads before showing staging banner unless explicitly forced via VITE_STAGING_BANNER=true
  const showStagingBanner = computed(
    () => (loaded.value || viteBannerOverride === true) && bannerEnabled.value && !bannerDismissed.value
  )

  const formattedReleaseDate = computed(() => {
    const raw = (release.value.released_at || '').trim()
    if (!raw) return ''
    const dt = new Date(raw)
    if (Number.isNaN(dt.getTime())) return raw
    return new Intl.DateTimeFormat(undefined, {
      day: '2-digit',
      month: 'short',
      year: 'numeric',
      hour: 'numeric',
      minute: '2-digit'
    }).format(dt)
  })

  const releaseBadgeText = computed(() => {
    const ver = `v${release.value.version || '1.0.0'}`
    if (!formattedReleaseDate.value) return ver
    return `${ver} · Released ${formattedReleaseDate.value}`
  })

  async function loadRuntime() {
    try {
      const res = await apiRequest('/api/v1/runtime')
      if (res.environment) environment.value = res.environment
      // Gene - Dec, 22, 2026: stop reading removed Vercel fields from /api/v1/runtime
      // isVercel.value = Boolean(res.is_vercel)
      // isServerless.value = Boolean(res.is_serverless)
      // ephemeralStorage.value = Boolean(res.ephemeral_storage)
      // if (res.git_branch !== undefined) gitBranch.value = res.git_branch || ''
      // if (res.git_sha !== undefined) gitSha.value = res.git_sha || ''
      if (res.release) {
        release.value = { ...release.value, ...res.release }
      }
      if (res.auth_status) {
        authStatus.value = { ...authStatus.value, ...res.auth_status }
      }
      if (res.staging_banner) {
        if (viteBannerOverride === null) {
          bannerEnabled.value = Boolean(res.staging_banner.enabled)
        }
        if (res.staging_banner.label) bannerLabel.value = res.staging_banner.label
        if (res.staging_banner.message && !String(import.meta.env.VITE_STAGING_BANNER_TEXT || '').trim()) {
          bannerMessage.value = res.staging_banner.message
        }
      }
      if (res.capabilities) {
        capabilities.value = { ...capabilities.value, ...res.capabilities }
      }
      // Gene - Dec, 17, 2026: Hydrate site name and public base URL from runtime metadata
      if (res.site) {
        site.value = { ...site.value, ...res.site }
      }
      // Gene - Dec 26, 2026: Hydrate configurable support contact info from runtime metadata
      if (res.support) {
        support.value = { ...support.value, ...res.support }
      }
      loaded.value = true
    } catch {
      // Keep build-time/hostname defaults if runtime metadata endpoint is unavailable
    }
  }

  function dismissBanner() {
    bannerDismissed.value = true
    try {
      sessionStorage.setItem(DISMISS_STORAGE_KEY, '1')
    } catch {
      // Ignore storage errors in restricted contexts
    }
  }

  return {
    loaded,
    environment,
    // isVercel,
    // isServerless,
    // ephemeralStorage,
    // gitBranch,
    // gitSha,
    bannerEnabled,
    bannerLabel,
    bannerMessage,
    bannerDismissed,
    showStagingBanner,
    capabilities,
    site,
    support,
    release,
    authStatus,
    formattedReleaseDate,
    releaseBadgeText,
    loadRuntime,
    dismissBanner
  }
})
