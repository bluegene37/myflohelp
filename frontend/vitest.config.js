// Gene - Dec, 25, 2026: Vitest config matching Vite 4 Vue plugin, @ alias, and build-time globals
import { defineConfig } from 'vitest/config'
import vue from '@vitejs/plugin-vue'
import { fileURLToPath, URL } from 'node:url'

export default defineConfig({
  plugins: [vue()],
  define: {
    __MYFLO_VERSION__: JSON.stringify('1.2.30'),
    __MYFLO_BUILD_NUMBER__: JSON.stringify(30),
    __MYFLO_RELEASED_AT__: JSON.stringify('2026-12-25T00:00:00Z'),
    __MYFLO_COMMIT_SHA__: JSON.stringify('testsha')
  },
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url))
    }
  },
  test: {
    environment: 'happy-dom',
    globals: true,
    clearMocks: true,
    restoreMocks: true
  }
})
