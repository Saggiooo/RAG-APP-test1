import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { fileURLToPath } from 'node:url'
import { dirname, resolve } from 'node:path'

const __dirname = dirname(fileURLToPath(import.meta.url))

export default defineConfig({
  plugins: [react()],
  root: __dirname,
  server: { port: 5173 },
  build: { outDir: 'dist', emptyOutDir: true },
  resolve: {
    alias: {
      '@': resolve(__dirname, 'src')
    }
  }
})
