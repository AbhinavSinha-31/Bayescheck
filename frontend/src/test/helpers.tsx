import { QueryClientProvider } from "@tanstack/react-query";
import { act, render } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { vi } from "vitest";

import { App } from "@/App";
import { PreferencesProvider } from "@/hooks/usePreferences";
import { createQueryClient } from "@/services/queryClient";
import type { DatasetDetail, DatasetList, Preview, Profile, WorkspaceSummary } from "@/types/api";

export const emptySummary: WorkspaceSummary = {
  current_dataset: null,
  analyses: { total: 0, pending: 0, completed: 0, failed: 0 },
  available_checks: 0,
  recent_datasets: [],
  recent_analyses: [],
};

export const systemInfo = {
  version: "0.1.0",
  environment: "test",
  python_version: "3.11.0",
  packages: { scipy: "1.2.3" },
  modules: [
    { id: "datasets", name: "Dataset Explorer", phase: 2, available: false },
    { id: "analysis", name: "Statistical Analysis", phase: 3, available: true },
  ],
};

type Reply = () => Response | Promise<Response>;

export const json = (body: unknown, status = 200): Reply => () => Response.json(body, { status });

export const networkFailure: Reply = () => Promise.reject(new TypeError("fetch failed"));

/** What a static host without an API answers: the interface's own page. */
export const interfacePage: Reply = () =>
  new Response("<!doctype html>", { headers: { "Content-Type": "text/html; charset=UTF-8" } });

/** Replaces fetch with fixed replies. Call it again to change them during a test.
 *  Keys are paths, with the method in front unless it is GET. */
export function mockApi(overrides: Record<string, Reply> = {}) {
  const routes: Record<string, Reply> = {
    "/api/v1/health": json({ status: "ok", version: "0.1.0" }),
    "/api/v1/system/info": json(systemInfo),
    "/api/v1/workspace/summary": json(emptySummary),
    ...overrides,
  };
  const fetch = vi.fn(async (path: string, options?: RequestInit) => {
    const method = options?.method ?? "GET";
    const key = method === "GET" ? path : `${method} ${path}`;
    const reply = routes[key];
    if (!reply) throw new Error(`Unexpected request: ${key}`);
    return reply();
  });
  vi.stubGlobal("fetch", fetch);
  return fetch;
}

export function renderApp(path = "/") {
  const client = createQueryClient();
  client.setDefaultOptions({ queries: { ...client.getDefaultOptions().queries, retry: false } });
  return render(
    <QueryClientProvider client={client}>
      <PreferencesProvider>
        <MemoryRouter initialEntries={[path]}>
          <App />
        </MemoryRouter>
      </PreferencesProvider>
    </QueryClientProvider>,
  );
}

export const withDatasets = {
  ...systemInfo,
  modules: systemInfo.modules.map((module) => ({ ...module, available: true })),
};

export const datasetList = (items: DatasetList["items"] = [], total = items.length): DatasetList => ({
  total,
  items,
  limits: {
    max_upload_bytes: 1_000_000,
    max_cells: 5_000_000,
    max_columns: 500,
    max_storage_bytes: 1_000_000_000,
  },
});

export const datasetDetail: DatasetDetail = {
  id: "d1",
  name: "trial.csv",
  rows: 1234,
  columns: 3,
  missing_cells: 56,
  status: "ready",
  uploaded_at: "2026-01-02T03:04:05Z",
  format: "csv",
  size_bytes: 48_600,
  sha256: "abc123",
  encoding: "utf-8",
  delimiter: "semicolon",
  sheet: null,
  sheet_name: null,
  warnings: [],
};

export const preview = (changes: Partial<Preview> = {}): Preview => ({
  offset: 0,
  limit: 50,
  total_rows: 1234,
  columns: [
    { name: "id", kind: "text" },
    { name: "score", kind: "numeric" },
    { name: "note", kind: "text" },
  ],
  rows: [
    { number: 1, cells: ["007", " 1.50", "None"], missing: [], truncated: [] },
    { number: 2, cells: ["008", "NA", ""], missing: [1, 2], truncated: [] },
  ],
  ...changes,
});

const column = {
  count: 10,
  missing: 0,
  missing_percent: 0,
  distinct: 5,
  unavailable: {},
  numeric: null,
  boolean: null,
  datetime: null,
  categorical: null,
  text: null,
};

export const profile: Profile = {
  rows: 10,
  columns: [
    {
      ...column,
      name: "score",
      kind: "numeric",
      count: 2,
      missing: 8,
      missing_percent: 80,
      distinct: 2,
      unavailable: { skewness: "At least 3 values are needed.", kurtosis: "At least 4 values are needed." },
      numeric: {
        mean: 1234.56789,
        std: 0.5,
        min: -2,
        q1: -1,
        median: 0,
        q3: 1,
        max: 2469,
        skewness: null,
        kurtosis: null,
        zeros: 1,
        negatives: 3,
      },
    },
    {
      ...column,
      name: "arm",
      kind: "categorical",
      missing: 1,
      missing_percent: 0.05,
      categorical: {
        top: [
          { value: "control", count: 7, percent: 70 },
          { value: "treated", count: 1, percent: 10 },
        ],
        other_values: 2,
        other_count: 2,
      },
    },
    {
      ...column,
      name: "when",
      kind: "datetime",
      datetime: { earliest: "2026-01-01T01:00+05:30", latest: "2026-01-03", range_seconds: 100_800 },
    },
    {
      ...column,
      name: "ok",
      kind: "boolean",
      boolean: { true_count: 6, true_percent: 60, false_count: 4, false_percent: 40 },
    },
    { ...column, name: "note", kind: "text", text: { shortest: 1, longest: 1200 } },
    { ...column, name: "unused", kind: "empty", count: 0, missing: 10, missing_percent: 100, distinct: 0 },
  ],
};

/** Stands in for XMLHttpRequest. A test decides when the upload advances and how it ends. */
export class FakeUpload {
  static all: FakeUpload[] = [];
  static get last(): FakeUpload {
    const upload = FakeUpload.all.at(-1);
    if (!upload) throw new Error("Nothing was uploaded");
    return upload;
  }

  url = "";
  headers: Record<string, string> = {};
  body: unknown;
  status = 0;
  responseText = "";
  timeout = 0;
  upload: { onprogress?: (event: object) => void; onload?: () => void } = {};
  onload?: () => void;
  onerror?: () => void;
  ontimeout?: () => void;
  onabort?: () => void;

  open(_method: string, url: string) {
    this.url = url;
  }
  setRequestHeader(name: string, value: string) {
    this.headers[name] = value;
  }
  getResponseHeader() {
    return null;
  }
  send(body: unknown) {
    this.body = body;
    FakeUpload.all.push(this);
  }
  abort() {
    this.onabort?.();
  }

  progress(loaded: number, total: number) {
    act(() => this.upload.onprogress?.({ lengthComputable: true, loaded, total }));
  }
  sent() {
    act(() => this.upload.onload?.());
  }
  respond(status: number, body: unknown) {
    this.status = status;
    this.responseText = typeof body === "string" ? body : JSON.stringify(body);
    act(() => this.onload?.());
  }
}

export function mockUploads() {
  FakeUpload.all = [];
  vi.stubGlobal("XMLHttpRequest", FakeUpload);
}
