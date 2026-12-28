import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { emptySummary, interfacePage, json, mockApi, networkFailure, renderApp, systemInfo } from "@/test/helpers";
import { DEFAULT_PREFERENCES } from "@/types/preferences";
import { PAGES } from "@/utils/navigation";

const metric = (label: string) => screen.getByText(label).nextElementSibling;

describe("navigation", () => {
  it.each(PAGES.map((page) => [page.label, page.path]))("%s opens at its address", async (label, path) => {
    mockApi();
    renderApp(path);
    const nav = screen.getByRole("navigation", { name: "Main" });
    const current = within(nav).getAllByRole("link", { current: "page" });
    expect(current).toHaveLength(1);
    expect(current[0]).toHaveTextContent(label);
    expect(document.title).toBe(`${label} · BayesCheck`);
    await screen.findByText("Connected");
  });

  it("shows a not-found page for an unknown address", async () => {
    mockApi();
    renderApp("/nope");
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Page not found");
    await screen.findByText("Connected");
  });

  it("opens help for the current page", async () => {
    mockApi();
    renderApp("/assumptions");
    await userEvent.click(screen.getByRole("button", { name: "Help" }));
    const dialog = screen.getByRole("dialog", { name: "Help: Assumption Checks" });
    expect(within(dialog).getByText(/prove normality/)).toBeInTheDocument();
  });

  it("says whether an unavailable module is switched off or not built yet", async () => {
    mockApi({
      "/api/v1/system/info": json({
        ...systemInfo,
        modules: [
          ...systemInfo.modules,
          { id: "reports", name: "Reports", phase: 8, available: false },
        ],
      }),
    });
    renderApp();
    const nav = screen.getByRole("navigation", { name: "Main" });
    expect(await within(nav).findByRole("link", { name: "Dataset Explorer Off" })).toBeVisible();
    expect(within(nav).getByRole("link", { name: "Reports Phase 8" })).toBeVisible();
    expect(within(nav).getByRole("link", { name: "Statistical Analysis" })).toBeVisible();
    expect(screen.getByText("1 of 3 available")).toBeVisible();
  });
});

describe("overview", () => {
  it("explains an empty workspace", async () => {
    mockApi();
    renderApp();
    expect(await screen.findByText("No datasets yet.")).toBeVisible();
    expect(screen.getByText("No analyses yet.")).toBeVisible();
    expect(screen.getByText("Getting started")).toBeVisible();
    expect(metric("Total")).toHaveTextContent("0");
  });

  it("shows the values the API returned", async () => {
    const dataset = {
      id: "d1",
      name: "trial.csv",
      rows: 12345,
      columns: 7,
      missing_cells: 89,
      status: "ready",
      uploaded_at: "2026-01-02T03:04:05Z",
    };
    mockApi({
      "/api/v1/workspace/summary": json({
        ...emptySummary,
        current_dataset: dataset,
        recent_datasets: [dataset],
        analyses: { total: 6, pending: 1, completed: 3, failed: 2 },
      }),
    });
    renderApp();
    expect(await screen.findByText("2 failed")).toBeVisible();
    expect(metric("Missing cells")).toHaveTextContent("89");
    expect(metric("Completed")).toHaveTextContent("3");
    expect(screen.getByRole("cell", { name: "12,345" })).toBeVisible();
    expect(screen.queryByText("Getting started")).not.toBeInTheDocument();
  });

  it("shows no numbers when the API is down, then recovers", async () => {
    mockApi({
      "/api/v1/health": networkFailure,
      "/api/v1/system/info": networkFailure,
      "/api/v1/workspace/summary": networkFailure,
    });
    renderApp();
    expect(await screen.findByText("Not reachable")).toBeVisible();
    expect(screen.queryByText("Total")).not.toBeInTheDocument();

    mockApi();
    await userEvent.click(await screen.findByRole("button", { name: "Check again" }));
    expect(await screen.findByText("No datasets yet.")).toBeVisible();
    expect(screen.getByText("Connected")).toBeVisible();
  });

  it("recovers by itself when a stopped API starts", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      mockApi({
        "/api/v1/health": networkFailure,
        "/api/v1/system/info": networkFailure,
        "/api/v1/workspace/summary": networkFailure,
      });
      renderApp();
      expect((await screen.findAllByText(/may be stopped or still starting/))[0]).toBeVisible();
      expect(screen.queryByText(/demo/)).not.toBeInTheDocument();
      expect(screen.getByText("Unknown")).toBeVisible();

      mockApi();
      await vi.advanceTimersByTimeAsync(DEFAULT_PREFERENCES.checkInterval * 1000);
      expect(await screen.findByText("Connected")).toBeVisible();
      expect(await screen.findByText("1 of 2 available")).toBeVisible();
      expect(await screen.findByText("No datasets yet.")).toBeVisible();
    } finally {
      vi.useRealTimers();
    }
  });

  it("separates a server fault from an unreachable API", async () => {
    const error = { code: "storage_unavailable", message: "Storage broke.", details: [], request_id: "r1" };
    mockApi({
      "/api/v1/health": json({ error }, 503),
      "/api/v1/workspace/summary": json({ error }, 503),
    });
    renderApp();
    expect(await screen.findByText("Storage or server fault")).toBeVisible();
    expect(await screen.findByText("Request ID: r1")).toBeVisible();
  });

  it("rejects a response with the wrong shape", async () => {
    mockApi({ "/api/v1/workspace/summary": json({ analyses: "many" }) });
    renderApp();
    expect(await screen.findByText(/does not understand/)).toBeVisible();
  });
});

describe("public demo without an API", () => {
  const demo = {
    "/api/v1/health": interfacePage,
    "/api/v1/system/info": interfacePage,
    "/api/v1/workspace/summary": interfacePage,
  };

  it("says that no backend is connected, without asking to wait or try again", async () => {
    mockApi(demo);
    renderApp();
    expect(await screen.findByText(/This public demo has no backend connected/)).toBeVisible();
    expect(await screen.findByText("Not available in this demo")).toBeVisible();
    expect(screen.getByText("Not connected")).toBeVisible();
    expect(screen.queryByText(/not responding|starting|checked again/)).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /again/ })).not.toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(screen.queryByText("Total")).not.toBeInTheDocument();
  });

  it("does not keep checking the connection", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      const fetch = mockApi(demo);
      renderApp();
      await screen.findByText(/no backend connected/);
      await screen.findByText("Not available in this demo");
      const before = fetch.mock.calls.length;
      await vi.advanceTimersByTimeAsync(DEFAULT_PREFERENCES.checkInterval * 3000);
      expect(fetch.mock.calls).toHaveLength(before);
    } finally {
      vi.useRealTimers();
    }
  });

  it("offers the API reference only if there is an API", async () => {
    mockApi(demo);
    const first = renderApp("/documentation");
    expect(await screen.findByText("Not available in this demo")).toBeVisible();
    expect(screen.queryByRole("link", { name: "API reference" })).not.toBeInTheDocument();
    first.unmount();

    mockApi();
    renderApp("/documentation");
    expect(await screen.findByRole("link", { name: "API reference" })).toBeVisible();
  });
});

describe("settings", () => {
  it("saves the time zone, applies it and keeps it", async () => {
    mockApi();
    const first = renderApp("/settings");
    const save = await screen.findByRole("button", { name: "Save preferences" });
    expect(save).toBeDisabled();
    await userEvent.selectOptions(screen.getByLabelText("Time zone"), "utc");
    await userEvent.click(save);
    expect(await screen.findByText("Preferences saved.")).toBeVisible();
    await waitFor(() => expect(screen.getByText(/Last checked .* UTC\./)).toBeVisible());

    first.unmount();
    renderApp("/settings");
    expect(await screen.findByLabelText("Time zone")).toHaveValue("utc");

    await userEvent.click(screen.getByRole("button", { name: "Restore defaults" }));
    expect(screen.getByLabelText("Time zone")).toHaveValue("local");
  });

  it("ignores stored preferences that are not valid", async () => {
    localStorage.setItem("bayescheck.preferences", '{"checkInterval":0,"timeZone":"mars"}');
    mockApi();
    renderApp("/settings");
    expect(await screen.findByLabelText("Connection check")).toHaveValue("30");
    expect(await screen.findByText("1.2.3")).toBeVisible();
  });
});
