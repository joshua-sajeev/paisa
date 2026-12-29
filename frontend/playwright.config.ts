import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  forbidOnly: Boolean(process.env.CI),
  retries: process.env.CI ? 1 : 0,
  workers: process.env.CI ? 1 : undefined,
  reporter: process.env.CI
    ? [["list"], ["html", { open: "never" }]]
    : "list",
  use: {
    baseURL: "http://127.0.0.1:8002",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    ...devices["Desktop Chrome"],
    viewport: { width: 390, height: 844 },
  },
  webServer: {
    command: "cd ../backend && uv run backend-python",
    url: "http://127.0.0.1:8002/health",
    reuseExistingServer: false,
    env: {
      PORT: "8002",
      DB_HOST: "localhost",
      DB_PORT: "5432",
      DB_NAME: "paisa_e2e",
      COOKIE_SECURE: "false",
      LOGIN_RATE_BURST: "30",
      LOGIN_RATE_PER_MINUTE: "30",
    },
    timeout: 30_000,
  },
});
