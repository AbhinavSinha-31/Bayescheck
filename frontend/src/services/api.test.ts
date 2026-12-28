import { afterEach, describe, expect, it, vi } from "vitest";

const page = (status: number) =>
  new Response("<html>", { status, headers: { "Content-Type": "text/html; charset=UTF-8" } });

async function healthError(baseUrl: string, reply: Response) {
  vi.resetModules();
  vi.stubEnv("VITE_API_BASE_URL", baseUrl);
  vi.stubGlobal("fetch", () => Promise.resolve(reply));
  const { api } = await import("@/services/api");
  return api.health().then(
    () => null,
    (error: unknown) => (error as { code: string }).code,
  );
}

describe("a web page instead of an API response", () => {
  afterEach(() => vi.unstubAllEnvs());

  it("means that there is no API if the site itself answered", async () => {
    expect(await healthError("", page(200))).toBe("no_api");
  });

  it.each([
    ["a proxy reports that the API is down", "", 502],
    ["the API has its own address", "https://api.example.org", 200],
    ["the API has its own address and is down", "https://api.example.org", 503],
  ])("means an outage if %s", async (_, baseUrl, status) => {
    expect(await healthError(baseUrl, page(status))).toBe("unreachable");
  });
});
