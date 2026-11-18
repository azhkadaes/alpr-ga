import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./tests/browser",
  outputDir: "../../data/integration-verification/browser-results",
  reporter: "list",
  use: {
    baseURL: process.env.ALPR_BROWSER_URL ?? "http://127.0.0.1:15173",
    channel: "chrome",
    headless: true,
    screenshot: "only-on-failure",
  },
});
