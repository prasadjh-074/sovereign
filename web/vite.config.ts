import { defineConfig } from 'vite'
import tailwind from '@tailwindcss/vite'

export default defineConfig({
  plugins: [tailwind()],
  server: {
    host: process.env.WEB_HOST || '127.0.0.1',
    port: Number(process.env.WEB_PORT || 5173),
    proxy: {'/api': { target: process.env.API_PROXY || 'http://127.0.0.1:8000', ws: true }},
  },
  build: {rollupOptions: {output: {manualChunks: { map: ['maplibre-gl'] }}}},
})
