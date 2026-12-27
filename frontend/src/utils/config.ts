export const APP_VERSION = "0.1.0";

export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/$/, "");

/** Only an https address is accepted, so a typo cannot produce a script link. */
export function parseRepositoryUrl(value: string | undefined): string | null {
  return value?.startsWith("https://") ? value : null;
}

export const REPOSITORY_URL = parseRepositoryUrl(import.meta.env.VITE_GITHUB_URL);
