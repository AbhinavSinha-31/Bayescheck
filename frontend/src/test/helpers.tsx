import { QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { vi } from "vitest";

import { App } from "@/App";
import { PreferencesProvider } from "@/hooks/usePreferences";
import { createQueryClient } from "@/services/queryClient";
import type { WorkspaceSummary } from "@/types/api";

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

/** Replaces fetch with fixed replies. Call it again to change them during a test. */
export function mockApi(overrides: Record<string, Reply> = {}) {
  const routes: Record<string, Reply> = {
    "/api/v1/health": json({ status: "ok", version: "0.1.0" }),
    "/api/v1/system/info": json(systemInfo),
    "/api/v1/workspace/summary": json(emptySummary),
    ...overrides,
  };
  vi.stubGlobal(
    "fetch",
    vi.fn(async (path: string) => {
      const reply = routes[path];
      if (!reply) throw new Error(`Unexpected request: ${path}`);
      return reply();
    }),
  );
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
