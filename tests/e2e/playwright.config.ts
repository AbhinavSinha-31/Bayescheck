import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";

import { defineConfig, devices } from "@playwright/test";

// Ports differ from the development defaults, so tests never touch a developer's workspace.
const API_PORT = 8011;
const root = path.resolve(import.meta.dirname, "../..");

export default defineConfig({
  testDir: ".",
  forbidOnly: !!process.env.CI,
  retries: 0,
  reporter: "list",
  use: { baseURL: "http://127.0.0.1:4173", trace: "retain-on-failure" },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"] } },
    { name: "tablet", use: { ...devices["Desktop Chrome"], viewport: { width: 820, height: 1180 } } },
    { name: "mobile", use: { ...devices["Pixel 7"] } },
  ],
  webServer: [
    {
      // Uses whichever Python environment is active.
      command: `python -m uvicorn app.main:create_app --factory --port ${API_PORT}`,
      cwd: path.join(root, "backend"),
      url: `http://127.0.0.1:${API_PORT}/api/v1/health`,
      env: {
        BAYESCHECK_ENVIRONMENT: "test",
        BAYESCHECK_LOG_LEVEL: "WARNING",
        BAYESCHECK_DATA_DIR: mkdtempSync(path.join(tmpdir(), "bayescheck-e2e-")),
      },
    },
    {
      command: "npm run build && npm run preview -- --host 127.0.0.1",
      cwd: path.join(root, "frontend"),
      url: "http://127.0.0.1:4173",
      env: { BAYESCHECK_API_URL: `http://127.0.0.1:${API_PORT}` },
    },
  ],
});
