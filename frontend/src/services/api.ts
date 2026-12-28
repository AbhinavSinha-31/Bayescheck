import type { z } from "zod";

import {
  datasetDetailSchema,
  datasetListSchema,
  errorSchema,
  healthSchema,
  previewSchema,
  profileSchema,
  systemInfoSchema,
  workspaceSummarySchema,
  type DatasetDetail,
  type ErrorDetail,
} from "@/types/api";
import { API_BASE_URL } from "@/utils/config";

const TIMEOUT_MS = 10_000;
// Opening a large dataset again means reading the whole file, possibly while another is processed.
// A workbook at the size limit takes about 20 seconds on a fast computer.
const READ_TIMEOUT_MS = 3 * 60_000;
// Sending, waiting for other uploads, checking every row and calculating the profile.
const UPLOAD_TIMEOUT_MS = 10 * 60_000;

export class ApiError extends Error {
  constructor(
    message: string,
    /** "unreachable" means that no API answered, "no_api" that this site has none. */
    readonly code: string,
    readonly requestId: string | null = null,
    readonly details: ErrorDetail[] = [],
  ) {
    super(message);
    this.name = "ApiError";
  }
}

const unreachable = () =>
  new ApiError(
    "The BayesCheck API is not responding. It may be stopped or still starting. " +
      "The connection is checked again automatically.",
    "unreachable",
  );

const noApi = () =>
  new ApiError("This site has no BayesCheck API connected, so nothing can be loaded.", "no_api");

export const isNoApi = (error: unknown) => error instanceof ApiError && error.code === "no_api";

/** A static host answers unknown addresses with the interface's own page, so if the API should be
 *  on the same address and a web page comes back, there is no API. A stopped API gives an error. */
const isInterfacePage = (response: Response) =>
  !API_BASE_URL &&
  response.ok &&
  (response.headers.get("Content-Type") ?? "").startsWith("text/html");

/** Turns the body of a failed response into an error. */
function failure(body: unknown): ApiError {
  const parsed = errorSchema.safeParse(body);
  if (!parsed.success) return unreachable();
  const { message, code, request_id, details } = parsed.data.error;
  return new ApiError(message, code, request_id, details);
}

function read<T>(body: unknown, schema: z.ZodType<T>, requestId: string | null): T {
  const parsed = schema.safeParse(body);
  if (!parsed.success) {
    throw new ApiError(
      "The API sent a response this version of the interface does not understand. " +
        "Check that both are on the same version.",
      "invalid_response",
      requestId,
    );
  }
  return parsed.data;
}

interface RequestOptions {
  method?: "GET" | "DELETE";
  signal?: AbortSignal;
  timeout?: number;
}

async function send(path: string, { method = "GET", signal, timeout = TIMEOUT_MS }: RequestOptions) {
  const limit = AbortSignal.timeout(timeout);
  let response: Response;
  let body: unknown = null;
  try {
    response = await fetch(`${API_BASE_URL}/api/v1${path}`, {
      method,
      headers: { Accept: "application/json" },
      signal: signal ? AbortSignal.any([signal, limit]) : limit,
    });
    if (isInterfacePage(response)) throw noApi();
    if (response.status !== 204) body = await response.json();
  } catch (error) {
    // Let React Query see its own cancellations. Anything else, including a proxy's non-JSON
    // error page, means the API did not answer.
    if (signal?.aborted || isNoApi(error)) throw error;
    throw unreachable();
  }
  if (!response.ok) throw failure(body);
  return { body, requestId: response.headers.get("X-Request-ID") };
}

async function get<T>(path: string, schema: z.ZodType<T>, signal?: AbortSignal, timeout?: number) {
  const { body, requestId } = await send(path, { signal, timeout });
  return read(body, schema, requestId);
}

export interface ReadingChoices {
  /** Empty means detect. */
  encoding: "" | "utf-8" | "windows-1252" | "latin-1";
  delimiter: "" | "comma" | "semicolon" | "tab" | "pipe";
  /** Number of the worksheet, for workbooks only. Empty means the only visible one. */
  sheet: string;
}

export interface UploadRequest {
  file: File;
  choices: ReadingChoices;
  signal: AbortSignal;
  /** Called with the share that was sent, from 0 to 1. At 1 the server starts to check the file. */
  onProgress: (sent: number) => void;
}

/** Uses XMLHttpRequest because fetch cannot report how much of a file was sent. */
function uploadDataset({ file, choices, signal, onProgress }: UploadRequest) {
  return new Promise<DatasetDetail>((resolve, reject) => {
    const chosen = Object.entries(choices).filter(([, value]) => value !== "");
    const query = new URLSearchParams(chosen as [string, string][]).toString();
    const request = new XMLHttpRequest();
    request.open("POST", `${API_BASE_URL}/api/v1/datasets/upload${query && `?${query}`}`);
    request.timeout = UPLOAD_TIMEOUT_MS;
    request.setRequestHeader("Accept", "application/json");
    request.setRequestHeader("Content-Type", "application/octet-stream");
    request.setRequestHeader("X-Filename", encodeURIComponent(file.name));

    request.upload.onprogress = (event) => {
      // The last step is reported by onload, when everything has really been sent.
      if (event.lengthComputable) onProgress(Math.min(event.loaded / event.total, 0.99));
    };
    request.upload.onload = () => onProgress(1);
    request.onerror = () => reject(unreachable());
    request.ontimeout = () =>
      reject(
        new ApiError("The upload took too long and was stopped. Try again.", "upload_timeout"),
      );
    request.onabort = () => reject(new ApiError("The upload was cancelled.", "cancelled"));
    request.onload = () => {
      try {
        const body: unknown = JSON.parse(request.responseText);
        if (request.status !== 201) throw failure(body);
        resolve(read(body, datasetDetailSchema, request.getResponseHeader("X-Request-ID")));
      } catch (error) {
        reject(error instanceof ApiError ? error : unreachable());
      }
    };
    signal.addEventListener("abort", () => request.abort(), { once: true });
    request.send(file);
  });
}

const datasetPath = (id: string) => `/datasets/${encodeURIComponent(id)}`;

export const api = {
  health: (signal?: AbortSignal) => get("/health", healthSchema, signal),
  systemInfo: (signal?: AbortSignal) => get("/system/info", systemInfoSchema, signal),
  workspaceSummary: (signal?: AbortSignal) =>
    get("/workspace/summary", workspaceSummarySchema, signal),
  datasets: (offset: number, limit: number, signal?: AbortSignal) =>
    get(`/datasets?offset=${offset}&limit=${limit}`, datasetListSchema, signal),
  dataset: (id: string, signal?: AbortSignal) => get(datasetPath(id), datasetDetailSchema, signal),
  preview: (id: string, offset: number, limit: number, signal?: AbortSignal) =>
    get(
      `${datasetPath(id)}/preview?offset=${offset}&limit=${limit}`,
      previewSchema,
      signal,
      READ_TIMEOUT_MS,
    ),
  profile: (id: string, signal?: AbortSignal) =>
    get(`${datasetPath(id)}/profile`, profileSchema, signal, READ_TIMEOUT_MS),
  deleteDataset: async (id: string) => {
    await send(datasetPath(id), { method: "DELETE", timeout: READ_TIMEOUT_MS });
  },
  uploadDataset,
};
