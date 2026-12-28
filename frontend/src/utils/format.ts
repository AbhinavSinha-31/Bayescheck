import type { TimeZonePreference } from "@/types/preferences";

const integers = new Intl.NumberFormat("en");

export function formatCount(value: number): string {
  return integers.format(value);
}

/** Always names the time zone, because a bare timestamp is ambiguous in a shared report. */
export function formatDateTime(value: string | number, zone: TimeZonePreference): string {
  return new Intl.DateTimeFormat("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    timeZone: zone === "utc" ? "UTC" : undefined,
    timeZoneName: "short",
  }).format(new Date(value));
}

const rounded = new Intl.NumberFormat("en", { maximumSignificantDigits: 6 });
const scientific = new Intl.NumberFormat("en", { notation: "scientific", maximumSignificantDigits: 6 });
const sizes = new Intl.NumberFormat("en", { maximumFractionDigits: 1 });

/** Whole numbers are complete. Others are rounded to 6 significant digits. */
export function formatNumber(value: number): string {
  const size = Math.abs(value);
  if (size >= 1e15 || (size > 0 && size < 1e-4)) return scientific.format(value).replace("E", "e");
  return Number.isInteger(value) ? integers.format(value) : rounded.format(value);
}

/** Never shows 0% or 100% unless that is exactly true. */
export function formatPercent(value: number): string {
  if (value > 0 && value < 0.1) return "<0.1%";
  if (value > 99.9 && value < 100) return ">99.9%";
  return `${sizes.format(value)}%`;
}

export function formatBytes(bytes: number): string {
  if (bytes < 1000) return bytes === 1 ? "1 byte" : `${bytes} bytes`;
  const [divisor, unit] = bytes < 1e6 ? [1e3, "kB"] : bytes < 1e9 ? [1e6, "MB"] : [1e9, "GB"];
  return `${sizes.format(bytes / divisor)} ${unit}`;
}

const units = [
  [86_400, "day"],
  [3_600, "hour"],
  [60, "minute"],
] as const;

export function formatDuration(seconds: number): string {
  const parts: string[] = [];
  let rest = seconds;
  for (const [size, unit] of units) {
    const amount = Math.floor(rest / size);
    rest -= amount * size;
    if (amount > 0) parts.push(`${integers.format(amount)} ${unit}${amount === 1 ? "" : "s"}`);
  }
  if (rest > 0 || parts.length === 0) {
    parts.push(`${rounded.format(rest)} second${rest === 1 ? "" : "s"}`);
  }
  return parts.join(" ");
}
