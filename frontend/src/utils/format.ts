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
