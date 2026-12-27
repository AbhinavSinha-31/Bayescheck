import { describe, expect, it } from "vitest";

import { APP_VERSION, parseRepositoryUrl } from "@/utils/config";
import {
  formatBytes,
  formatDateTime,
  formatDuration,
  formatNumber,
  formatPercent,
} from "@/utils/format";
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
    expect(findPage("/datasets/d1/")?.label).toBe("Dataset Explorer");
    expect(findPage("/datasets/d1/x")).toBeUndefined();
  });

  it.each([
    [0, "0"],
    [-1234567, "-1,234,567"],
    [9007199254740992, "9.0072e15"],
    [1234.56789, "1,234.57"],
    [0.1 + 0.2, "0.3"],
    [0.00001234, "1.234e-5"],
  ])("shows %d as %s", (value, text) => {
    expect(formatNumber(value)).toBe(text);
  });

  it("does not round a percentage to none or all", () => {
    expect([0, 0.04, 12.34, 99.99, 100].map(formatPercent)).toEqual([
      "0%",
      "<0.1%",
      "12.3%",
      ">99.9%",
      "100%",
    ]);
  });

  it("names sizes and durations", () => {
    expect([1, 999, 48_600, 50_000_000, 1e9].map(formatBytes)).toEqual([
      "1 byte",
      "999 bytes",
      "48.6 kB",
      "50 MB",
      "1 GB",
    ]);
    expect([0, 1.5, 86_400, 100_800, 63_244_861].map(formatDuration)).toEqual([
      "0 seconds",
      "1.5 seconds",
      "1 day",
      "1 day 4 hours",
      "732 days 1 minute 1 second",
    ]);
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
