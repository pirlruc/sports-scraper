import { defineConfig, devices } from "@playwright/test";

const baseURL = process.env.WEB_URL ?? "http://127.0.0.1:5173";

export default defineConfig({
  testDir: "e2e",
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"] } },
    { name: "mobile", testIgnore: /explorer\.spec\.ts|map\.spec\.ts|screens\.spec\.ts/, use: { ...devices["Pixel 7"] } },
  ],
  use: { baseURL },
  webServer: {
    command: "npm run dev -- --host 127.0.0.1 --port 5173",
    url: baseURL,
    reuseExistingServer: true,
  },
});
