import { z } from "zod";

// Responses are checked at runtime: a mismatch with the API should be a clear error, not a
// wrong number on the screen.

export const healthSchema = z.object({ status: z.literal("ok"), version: z.string() });

export const moduleSchema = z.object({
  id: z.string(),
  name: z.string(),
  phase: z.number().int(),
  available: z.boolean(),
});

export const systemInfoSchema = z.object({
  version: z.string(),
  environment: z.string(),
  python_version: z.string(),
  packages: z.record(z.string(), z.string()),
  modules: z.array(moduleSchema),
});

export const datasetSchema = z.object({
  id: z.string(),
  name: z.string(),
  rows: z.number().int(),
  columns: z.number().int(),
  missing_cells: z.number().int(),
  status: z.enum(["processing", "ready", "failed"]),
  uploaded_at: z.string(),
});

export const analysisSchema = z.object({
  id: z.string(),
  name: z.string(),
  method: z.string(),
  status: z.enum(["pending", "completed", "failed"]),
  created_at: z.string(),
});

export const workspaceSummarySchema = z.object({
  current_dataset: datasetSchema.nullable(),
  analyses: z.object({
    total: z.number().int(),
    pending: z.number().int(),
    completed: z.number().int(),
    failed: z.number().int(),
  }),
  available_checks: z.number().int(),
  recent_datasets: z.array(datasetSchema),
  recent_analyses: z.array(analysisSchema),
});

export const errorSchema = z.object({
  error: z.object({
    code: z.string(),
    message: z.string(),
    details: z.array(z.object({ field: z.string(), message: z.string() })),
    request_id: z.string().nullable(),
  }),
});

const count = z.number().int();

export const warningSchema = z.object({
  code: z.string(),
  message: z.string(),
  count,
  column: z.string().nullable(),
  rows: z.array(count),
  lines: z.array(count),
});

export const datasetDetailSchema = datasetSchema.extend({
  format: z.string(),
  size_bytes: count,
  sha256: z.string(),
  /** Text files only. */
  encoding: z.string().nullable(),
  delimiter: z.enum(["comma", "semicolon", "tab", "pipe"]).nullable(),
  /** Workbooks only. 1 is the first worksheet. */
  sheet: count.nullable(),
  sheet_name: z.string().nullable(),
  warnings: z.array(warningSchema),
});

export const datasetListSchema = z.object({
  total: count,
  items: z.array(datasetSchema),
  limits: z.object({
    max_upload_bytes: count,
    max_cells: count,
    max_columns: count,
    max_storage_bytes: count,
  }),
});

const kindSchema = z.enum(["numeric", "boolean", "datetime", "categorical", "text", "empty"]);

export const previewSchema = z.object({
  offset: count,
  limit: count,
  total_rows: count,
  columns: z.array(z.object({ name: z.string(), kind: kindSchema })),
  rows: z.array(
    z.object({
      number: count,
      cells: z.array(z.string()),
      missing: z.array(count),
      truncated: z.array(count),
    }),
  ),
});

const statistic = z.number().nullable();

export const columnProfileSchema = z.object({
  name: z.string(),
  kind: kindSchema,
  count,
  missing: count,
  missing_percent: z.number(),
  distinct: count,
  /** Why a statistic is null, by its name. */
  unavailable: z.record(z.string(), z.string()),
  numeric: z
    .object({
      mean: statistic,
      std: statistic,
      min: z.number(),
      q1: z.number(),
      median: z.number(),
      q3: z.number(),
      max: z.number(),
      skewness: statistic,
      kurtosis: statistic,
      zeros: count,
      negatives: count,
    })
    .nullable(),
  boolean: z
    .object({
      true_count: count,
      true_percent: z.number(),
      false_count: count,
      false_percent: z.number(),
    })
    .nullable(),
  datetime: z
    .object({ earliest: z.string(), latest: z.string(), range_seconds: z.number() })
    .nullable(),
  categorical: z
    .object({
      top: z.array(z.object({ value: z.string(), count, percent: z.number() })),
      other_values: count,
      other_count: count,
    })
    .nullable(),
  text: z.object({ shortest: count, longest: count }).nullable(),
});

export const profileSchema = z.object({ rows: count, columns: z.array(columnProfileSchema) });

export type DatasetDetail = z.infer<typeof datasetDetailSchema>;
export type DatasetList = z.infer<typeof datasetListSchema>;
export type DatasetWarning = z.infer<typeof warningSchema>;
export type UploadLimits = DatasetList["limits"];
export type ColumnKind = z.infer<typeof kindSchema>;
export type Preview = z.infer<typeof previewSchema>;
export type ColumnProfile = z.infer<typeof columnProfileSchema>;
export type Profile = z.infer<typeof profileSchema>;
export type ErrorDetail = z.infer<typeof errorSchema>["error"]["details"][number];
export type Dataset = z.infer<typeof datasetSchema>;
export type Analysis = z.infer<typeof analysisSchema>;
export type ModuleStatus = z.infer<typeof moduleSchema>;
export type WorkspaceSummary = z.infer<typeof workspaceSummarySchema>;
