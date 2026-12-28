import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

const party = 'http://127.0.0.1:8080'
export default defineConfig({
  base: './',
  plugins: [react()],
  build: { chunkSizeWarningLimit: 1200 },
  server: { proxy: { '/api': party, '/audio': party } },
})
