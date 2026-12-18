/// <reference types="vitest/config" />
import { fileURLToPath } from 'node:url'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig, searchForWorkspaceRoot } from 'vite'

const here = (p: string) => fileURLToPath(new URL(p, import.meta.url))

// Mock mode (`--mode mock`, see .env.mock) imports the samples in /contracts and the model's accuracy file
// directly, so those two folders are added to the dev server's allow list. Nothing else outside web/app is read.
export default defineConfig({
  // Relative base: the build works from any path on the web host (HashRouter needs no rewrite rules).
  base: './',
  // Dev only: FROST_PUBLIC_DIR serves a scratch copy of public/ (e.g. dev-data --out) instead of the export.
  publicDir: process.env.FROST_PUBLIC_DIR || 'public',
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: {
      '@contracts': here('../../contracts'),
      '@model': here('../../services/forecast/model'),
    },
  },
  server: {
    port: 5173,
    fs: {
      allow: [searchForWorkspaceRoot(process.cwd()), here('../../contracts'), here('../../services/forecast/model')],
    },
  },
  build: {
    target: 'es2020',
    chunkSizeWarningLimit: 400,
  },
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
    css: false,
    restoreMocks: true,
  },
})
