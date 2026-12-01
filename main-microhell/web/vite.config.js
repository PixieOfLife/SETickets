import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// Full-stack entry is http://localhost via ngin-nox.
// Vite stays for frontend-only iteration; /api goes through the edge gateway.
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': 'http://127.0.0.1:80',
    },
  },
})
