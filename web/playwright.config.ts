import { defineConfig } from "@playwright/test";

// Runs against the production build: `npm run build` first. API_URL must point at a running API.
export default defineConfig({
  testDir: "tests",
  timeout: 60_000,
  workers: 2,
  use: { baseURL: "http://localhost:3000" },
  webServer: {
    command: "npm run start",
    url: "http://localhost:3000",
    reuseExistingServer: true,
    timeout: 120_000,
  },
});
