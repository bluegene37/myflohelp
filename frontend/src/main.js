// Gene - Dec 12, 2026: Vue 3 application entrypoint
import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
// import router from './router'
// Gene - Dec, 17, 2026: Recover when a new deploy replaces hashed lazy chunks in an open tab
import router, { recoverFromChunkError } from './router'
import './assets/main.css'

const app = createApp(App)
app.use(createPinia())
app.use(router)
window.addEventListener('vite:preloadError', (event) => {
  window.setTimeout(() => {
    recoverFromChunkError(event?.payload)
  }, 50)
})
app.mount('#app')
