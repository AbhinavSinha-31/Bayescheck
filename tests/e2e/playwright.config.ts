import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";

import { defineConfig, devices } from "@playwright/test";

// Ports differ from the development defaults, so tests never touch a developer's workspace.
// Dataset tests store files, and other tests expect an empty workspace, so each has its own API.
const EMPTY = { api: 8011, web: 4173 };
const DATASETS = { api: 8012, web: 4174 };
const root = path.resolve(import.meta.dirname, "../..");

const screens = {
  desktop: { ...devices["Desktop Chrome"] },
  tablet: { ...devices["Desktop Chrome"], viewport: { width: 820, height: 1180 } },
  mobile: { ...devices["Pixel 7"] },
};

const api = (port: number) => ({
  // Uses whichever Python environment is active.
  command: `python -m uvicorn app.main:create_app --factory --port ${port}`,
  cwd: path.join(root, "backend"),
  url: `http://127.0.0.1:${port}/api/v1/health`,
  env: {
    BAYESCHECK_ENVIRONMENT: "test",
    BAYESCHECK_LOG_LEVEL: "WARNING",
    BAYESCHECK_DATA_DIR: mkdtempSync(path.join(tmpdir(), "bayescheck-e2e-")),
  },
});

const web = (ports: { api: number; web: number }, command: string) => ({
  command: `${command} --host 127.0.0.1 --port ${ports.web}`,
  cwd: path.join(root, "frontend"),
  url: `http://127.0.0.1:${ports.web}`,
  env: { BAYESCHECK_API_URL: `http://127.0.0.1:${ports.api}` },
});

export default defineConfig({
  testDir: ".",
  forbidOnly: !!process.env.CI,
  retries: 0,
  reporter: "list",
  use: { baseURL: `http://127.0.0.1:${EMPTY.web}`, trace: "retain-on-failure" },
  projects: Object.entries(screens).flatMap(([name, use]) => [
    { name, use, testMatch: "app.spec.ts" },
    {
      name: `datasets-${name}`,
      use: { ...use, baseURL: `http://127.0.0.1:${DATASETS.web}` },
      testMatch: "datasets.spec.ts",
    },
  ]),
  // Started in this order. The second interface only serves the files that the
  // first one built, so Vite's lock against two servers for one project is not needed.
  webServer: [
    api(EMPTY.api),
    api(DATASETS.api),
    web(EMPTY, "npm run build && npm run preview --"),
    web(DATASETS, "npm run preview -- --bypass-lock"),
  ],
});
