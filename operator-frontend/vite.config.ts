/// <reference types="vitest/config" />
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// The operator tool talks only to the vessel's /admin and /testing routes, with an admin token.
// VESSEL_URL points the dev proxy at a vessel other than localhost:8000 (a scratch one).
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5180,
    proxy: Object.fromEntries(['/admin', '/testing'].map(p =>
      [p, { target: process.env.VESSEL_URL || 'http://localhost:8000', changeOrigin: true }])),
  },
  test: { environment: 'node' },
})
