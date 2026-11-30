import { readFileSync } from 'node:fs'
import { fileURLToPath, URL } from 'node:url'

import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

const { version } = JSON.parse(readFileSync(new URL('./package.json', import.meta.url), 'utf-8')) as { version: string }

// The coach tools in the browser (specs/design/web-coach-tools.md): their own entry (web.html), built on their own under
// /web/ so nothing of the phone app (Capacitor plugins) ends up in it. Django serves dist-web/ (WHITENOISE_ROOT).
// Develop: `npm run dev:web` with the dev stack on :8080 for the API.
export default defineConfig({
  plugins: [vue()],
  base: '/web/',
  define: { __APP_VERSION__: JSON.stringify(version) },
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  publicDir: false,
  build: {
    outDir: 'dist-web/web',
    emptyOutDir: true,
    // Ionic's core is most of it (about 220 kB gzipped); fine for a desk tool.
    chunkSizeWarningLimit: 1200,
    rollupOptions: { input: fileURLToPath(new URL('./web.html', import.meta.url)) },
  },
  server: {
    port: 5174,
    proxy: { '/api': 'http://localhost:8080' },
  },
})
