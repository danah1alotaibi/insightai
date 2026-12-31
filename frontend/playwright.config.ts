import { defineConfig } from "@playwright/test";

// Expects the API on :8000; starts the web dev server itself.
export default defineConfig({
  testDir: "./e2e",
  use: {
    baseURL: "http://localhost:5173",
    trace: "retain-on-failure",
    // Optional: point at an already installed Chromium instead of downloading one.
    launchOptions: { executablePath: process.env.CHROMIUM_PATH || undefined },
  },
  webServer: { command: "npm run dev", url: "http://localhost:5173", reuseExistingServer: true },
});
