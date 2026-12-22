// Gene - Dec 12, 2026: Vite 4 config with dev API/media proxy and single-port production dist build
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
// Gene - Dec, 16, 2026: Read version.json at build time for version and release timestamp globals
import fs from 'node:fs'
import { fileURLToPath, URL } from 'node:url'

function readReleaseMetadata() {
  try {
    const raw = fs.readFileSync(new URL('../version.json', import.meta.url), 'utf-8')
    const parsed = JSON.parse(raw)
    return {
      version: String(parsed.version || '1.0.0'),
      build_number: Number(parsed.build_number || 0),
      released_at: String(parsed.released_at || ''),
      commit_sha: String(parsed.commit_sha || '')
    }
  } catch {
    return { version: '1.0.0', build_number: 0, released_at: '', commit_sha: '' }
  }
}

const releaseMeta = readReleaseMetadata()

export default defineConfig({
  plugins: [vue()],
  // Gene - Dec 14, 2026: Expose safe Vercel build-time metadata for initial staging banner render
  define: {
    // Gene - Dec, 22, 2026: drop Vercel build-time defines; deploy targets web20 only
    // __MYFLO_VERCEL__: JSON.stringify(process.env.VERCEL || ''),
    // __MYFLO_VERCEL_ENV__: JSON.stringify(process.env.VERCEL_ENV || ''),
    // __MYFLO_GIT_BRANCH__: JSON.stringify(process.env.VERCEL_GIT_COMMIT_REF || ''),
    // __MYFLO_GIT_SHA__: JSON.stringify((process.env.VERCEL_GIT_COMMIT_SHA || '').slice(0, 7)),
    // Gene - Dec, 16, 2026: Bake release version and timestamp from version.json into SPA bundle
    __MYFLO_VERSION__: JSON.stringify(releaseMeta.version),
    __MYFLO_BUILD_NUMBER__: JSON.stringify(releaseMeta.build_number),
    __MYFLO_RELEASED_AT__: JSON.stringify(releaseMeta.released_at),
    __MYFLO_COMMIT_SHA__: JSON.stringify(releaseMeta.commit_sha)
  },
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url))
    }
  },
  build: {
    rollupOptions: {
      output: {
        // Gene - Dec 14, 2026: Split framework and studio editor dependencies into cacheable chunks
        manualChunks(id) {
          const norm = id.replace(/\\/g, '/')
          if (!norm.includes('/node_modules/')) return
          if (
            norm.includes('/node_modules/vue/') ||
            norm.includes('/node_modules/@vue/') ||
            norm.includes('/node_modules/vue-router/') ||
            norm.includes('/node_modules/pinia/')
          ) {
            return 'vue-vendor'
          }
          if (
            norm.includes('/node_modules/@tiptap/') ||
            norm.includes('/node_modules/prosemirror') ||
            norm.includes('/node_modules/turndown') ||
            norm.includes('/node_modules/diff/')
          ) {
            return 'editor-vendor'
          }
          // Gene - Dec, 16, 2026: Keep Chart.js in a lazy Studio-only chunk
          if (norm.includes('/node_modules/chart.js')) {
            return 'charts-vendor'
          }
        }
      }
    }
  },
  server: {
    port: 5173,
    proxy: {
      '/api': 'http://127.0.0.1:8088',
      '/media': 'http://127.0.0.1:8088'
    }
  }
})
