import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 3000,
    // Dev proxy: /api → backend on localhost:8000
    // This matches what nginx does in production
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
        // No rewrite needed: /api/report-issue stays as /api/report-issue
      },
    },
  },
  build: {
    outDir: 'dist',
    // Generate source maps for production debugging
    sourcemap: false,
    // Warn if chunk size > 500kb
    chunkSizeWarningLimit: 500,
  },
  // Environment variable prefix
  envPrefix: 'VITE_',
})
