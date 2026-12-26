import { cpSync, copyFileSync } from 'node:fs'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

const PAGES = ['night', 'today', 'desk', 'jobs', 'people', 'tracker', 'agents', 'reports', 'settings', '404']

/* `npm run demo` builds the online demo: one file per page, because GitHub Pages has no router. */
const demo = {
  name: 'demo-pages',
  closeBundle() {
    PAGES.forEach(p => copyFileSync('dist-demo/index.html', `dist-demo/${p}.html`))
    cpSync('demo', 'dist-demo/resumes', { recursive: true, filter: f => !f.endsWith('.json') })
  },
}

export default defineConfig(({ mode }) => ({
  base: mode === 'demo' ? '/night-shift/' : '/',
  plugins: [react(), ...(mode === 'demo' ? [demo] : [])],
  build: { chunkSizeWarningLimit: 900, assetsInlineLimit: 0, outDir: mode === 'demo' ? 'dist-demo' : 'dist' },
  server: { proxy: { '/api': 'http://localhost:8080', '/resume': 'http://localhost:8080' } },
}))
