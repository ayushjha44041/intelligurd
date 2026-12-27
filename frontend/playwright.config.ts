import { defineConfig } from '@playwright/test'

// Needs the API and frontend running, plus E2E_EMAIL / E2E_PASSWORD of an administrator.
export default defineConfig({
  testDir: 'e2e',
  workers: 1,
  use: {
    baseURL: process.env.E2E_BASE_URL ?? 'http://localhost:5173',
    launchOptions: { args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader'] },
  },
})
