import { defineConfig } from '@playwright/test'

export default defineConfig({
  testDir: './tests',
  timeout: 90000,
  workers: 1,
  use: {
    baseURL: process.env.TEST_URL || 'http://localhost:8080',
    headless: true,
    viewport: {width:1440,height:900},
    trace: 'retain-on-failure',
    launchOptions: {
      executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE,
      args: process.env.PLAYWRIGHT_SINGLE_PROCESS==='1' ? ['--single-process','--disable-gpu','--disable-gpu-compositing','--disable-crash-reporter','--disable-breakpad'] : [],
    },
  },
})
