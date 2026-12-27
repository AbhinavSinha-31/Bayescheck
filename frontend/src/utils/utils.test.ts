import { describe, expect, it } from "vitest";

import { APP_VERSION, parseRepositoryUrl } from "@/utils/config";
import { formatDateTime } from "@/utils/format";
import { findPage } from "@/utils/navigation";

import packageJson from "../../package.json";

describe("utilities", () => {
  it("names the time zone in timestamps", () => {
    expect(formatDateTime("2026-01-02T03:04:05Z", "utc")).toBe("2 Jan 2026, 03:04:05 UTC");
  });

  it("finds pages with or without a trailing slash", () => {
    expect(findPage("/reports/")?.label).toBe("Reports");
    expect(findPage("/")?.label).toBe("Overview");
    expect(findPage("/reports/x")).toBeUndefined();
  });

  it("accepts only https repository links", () => {
    expect(parseRepositoryUrl("https://github.com/a/b")).toBe("https://github.com/a/b");
    expect(parseRepositoryUrl("javascript:alert(1)")).toBeNull();
    expect(parseRepositoryUrl("")).toBeNull();
  });

  it("shows the version from package.json", () => {
    expect(APP_VERSION).toBe(packageJson.version);
  });
});
