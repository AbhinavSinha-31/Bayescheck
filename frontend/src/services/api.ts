import type { z } from "zod";

import { errorSchema, healthSchema, systemInfoSchema, workspaceSummarySchema } from "@/types/api";
import { API_BASE_URL } from "@/utils/config";

const TIMEOUT_MS = 10_000;

export class ApiError extends Error {
  constructor(
    message: string,
    /** "unreachable" means no BayesCheck API answered at all. */
    readonly code: string,
    readonly requestId: string | null = null,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

const unreachable = () =>
  new ApiError(
    "The BayesCheck API is not responding. If it was idle, it can take about a minute to start. " +
      "The connection is checked again automatically.",
    "unreachable",
  );

async function get<T>(path: string, schema: z.ZodType<T>, signal?: AbortSignal): Promise<T> {
  const timeout = AbortSignal.timeout(TIMEOUT_MS);
  let response: Response;
  let body: unknown;
  try {
    response = await fetch(`${API_BASE_URL}/api/v1${path}`, {
      headers: { Accept: "application/json" },
      signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
    });
    body = await response.json();
  } catch (error) {
    // Let React Query see its own cancellations. Anything else, including a proxy's non-JSON
    // error page, means the API did not answer.
    if (signal?.aborted) throw error;
    throw unreachable();
  }

  if (!response.ok) {
    const parsed = errorSchema.safeParse(body);
    if (!parsed.success) throw unreachable();
    const { message, code, request_id } = parsed.data.error;
    throw new ApiError(message, code, request_id);
  }

  const parsed = schema.safeParse(body);
  if (!parsed.success) {
    throw new ApiError(
      "The API sent a response this version of the interface does not understand. " +
        "Check that both are on the same version.",
      "invalid_response",
      response.headers.get("X-Request-ID"),
    );
  }
  return parsed.data;
}

export const api = {
  health: (signal?: AbortSignal) => get("/health", healthSchema, signal),
  systemInfo: (signal?: AbortSignal) => get("/system/info", systemInfoSchema, signal),
  workspaceSummary: (signal?: AbortSignal) =>
    get("/workspace/summary", workspaceSummarySchema, signal),
};
