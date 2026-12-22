import { defineConfig } from '@playwright/test'

export default defineConfig({
  testDir: 'e2e',
  outputDir: 'node_modules/.tmp/e2e',
  workers: 1, // sahte Gemini tek ayarı paylaşıyor
  timeout: 20_000,
  use: {
    baseURL: 'http://localhost:5183',
    channel: 'chrome', // bilgisayardaki Chrome kullanılır, ayrıca tarayıcı inmez
    viewport: { width: 390, height: 844 },
    deviceScaleFactor: 2,
    hasTouch: true,
    isMobile: true,
    locale: 'tr-TR',
  },
  webServer: [
    { command: '../backend/.venv/bin/python -m tests.sahte_sunucu', cwd: '../backend', url: 'http://127.0.0.1:8010/docs' },
    { command: 'npx vite --port 5183 --strictPort', url: 'http://localhost:5183', env: { API_ADRESI: 'http://127.0.0.1:8010' } },
  ],
})
