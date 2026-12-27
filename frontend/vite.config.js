import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react()],
  server: {
    // In AWS, CloudFront routes /api to the API. Locally, Vite does.
    proxy: { '/api': process.env.API_PROXY || 'http://localhost:8000' },
  },
})
