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

export type Dataset = z.infer<typeof datasetSchema>;
export type Analysis = z.infer<typeof analysisSchema>;
export type ModuleStatus = z.infer<typeof moduleSchema>;
export type WorkspaceSummary = z.infer<typeof workspaceSummarySchema>;
