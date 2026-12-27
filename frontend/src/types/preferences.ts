import { z } from "zod";

export const preferencesSchema = z.object({
  /** Seconds between connection checks. */
  checkInterval: z.union([z.literal(10), z.literal(30), z.literal(60)]),
  timeZone: z.enum(["local", "utc"]),
});

export type Preferences = z.infer<typeof preferencesSchema>;
export type TimeZonePreference = Preferences["timeZone"];

export const DEFAULT_PREFERENCES: Preferences = { checkInterval: 30, timeZone: "local" };
