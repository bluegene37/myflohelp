// Gene - Dec 12, 2026: Vite 4 config with dev API/media proxy and single-port production dist build
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { fileURLToPath, URL } from 'node:url'

export default defineConfig({
  plugins: [vue()],
  // Gene - Dec 14, 2026: Expose safe Vercel build-time metadata for initial staging banner render
  define: {
    __MYFLO_VERCEL__: JSON.stringify(process.env.VERCEL || ''),
    __MYFLO_VERCEL_ENV__: JSON.stringify(process.env.VERCEL_ENV || ''),
    __MYFLO_GIT_BRANCH__: JSON.stringify(process.env.VERCEL_GIT_COMMIT_REF || ''),
    __MYFLO_GIT_SHA__: JSON.stringify((process.env.VERCEL_GIT_COMMIT_SHA || '').slice(0, 7))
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
