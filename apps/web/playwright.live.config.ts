import { defineConfig, devices } from "@playwright/test"

export default defineConfig({
  testDir: "./e2e/live",
  timeout: 45_000,
  use: { ...devices["Desktop Chrome"], baseURL: "http://localhost:5173", trace: "retain-on-failure" },
  webServer: {
    command: "pnpm dev --host localhost --port 5173 --strictPort",
    url: "http://localhost:5173",
    reuseExistingServer: true,
  },
})
