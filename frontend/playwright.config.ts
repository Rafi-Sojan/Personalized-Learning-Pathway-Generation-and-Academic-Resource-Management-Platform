import { defineConfig, devices } from '@playwright/test'

const port = Number(process.env.ILR_E2E_PORT ?? '5173')
if (!Number.isInteger(port) || port < 1 || port > 65535) {
  throw new Error('ILR_E2E_PORT must be a valid TCP port')
}
const baseURL = `http://127.0.0.1:${port}`

export default defineConfig({
  testDir: './e2e',
  timeout: 30_000,
  use: {
    baseURL,
    trace: 'retain-on-failure',
  },
  webServer: {
    command: `node ./node_modules/vite/bin/vite.js --host 127.0.0.1 --port ${port} --strictPort`,
    url: baseURL,
    reuseExistingServer: !process.env.CI,
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
})
