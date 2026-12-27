import { Trash2 } from "lucide-react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router";

import { ColumnProfiles, MissingValues } from "@/components/datasets/ColumnProfiles";
import { DatasetsGate } from "@/components/datasets/DatasetsGate";
import { PreviewTable } from "@/components/datasets/PreviewTable";
import { Warnings } from "@/components/datasets/Warnings";
import { ErrorState } from "@/components/shared/ErrorState";
import { Loading } from "@/components/shared/Loading";
import { PageHeader } from "@/components/shared/PageHeader";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ConfirmDialog } from "@/components/ui/confirm-dialog";
import { useDataset, useDeleteDataset, useForgetDataset } from "@/hooks/useDatasets";
import { usePreferences } from "@/hooks/usePreferences";
import { ApiError } from "@/services/api";
import type { DatasetDetail } from "@/types/api";
import { cn } from "@/utils/cn";
import { formatBytes, formatCount, formatDateTime } from "@/utils/format";

const VIEWS = [
  { id: "preview", label: "Preview", Content: PreviewTable },
  { id: "columns", label: "Columns", Content: ColumnProfiles },
  { id: "missing", label: "Missing values", Content: MissingValues },
];

const separators: Record<NonNullable<DatasetDetail["delimiter"]>, string> = {
  comma: "Comma",
  semicolon: "Semicolon",
  tab: "Tab",
  pipe: "Vertical bar",
};

/** Shown until the name of the dataset is known. */
const heading = <PageHeader title="Dataset" description="Summary, rows and column profiles." />;

function Summary({ dataset }: { dataset: DatasetDetail }) {
  const { timeZone } = usePreferences().preferences;
  const figures = [
    ["Rows", formatCount(dataset.rows)],
    ["Columns", formatCount(dataset.columns)],
    ["Missing cells", formatCount(dataset.missing_cells)],
    ["File size", formatBytes(dataset.size_bytes)],
  ];
  const facts = [
    ["Uploaded", formatDateTime(dataset.uploaded_at, timeZone)],
    ...(dataset.encoding ? [["Text encoding", dataset.encoding.toUpperCase()]] : []),
    ...(dataset.delimiter ? [["Column separator", separators[dataset.delimiter]]] : []),
    ...(dataset.sheet
      ? [["Worksheet", `${dataset.sheet_name ?? ""} (number ${dataset.sheet})`]]
      : []),
    ["SHA-256 checksum", dataset.sha256],
  ] as [string, string][];
  return (
    <Card aria-label="Summary">
      <dl className="grid grid-cols-2 gap-x-4 gap-y-5 p-5 sm:grid-cols-4">
        {figures.map(([label, value]) => (
          <div key={label}>
            <dt className="text-xs text-muted-foreground">{label}</dt>
            <dd className="mt-0.5 text-xl font-semibold tracking-tight tabular-nums">{value}</dd>
          </div>
        ))}
      </dl>
      <details className="border-t px-5 py-3">
        <summary className="cursor-pointer text-muted-foreground hover:text-foreground">
          File details
        </summary>
        <dl className="mt-3 grid gap-x-4 gap-y-3 pb-2 sm:grid-cols-3">
          {facts.map(([label, value], index) => (
            <div key={label} className={cn(index === facts.length - 1 && "sm:col-span-3")}>
              <dt className="text-xs text-muted-foreground">{label}</dt>
              <dd className="mt-0.5 wrap-anywhere">{value}</dd>
            </div>
          ))}
        </dl>
      </details>
    </Card>
  );
}

function DeleteButton({ dataset }: { dataset: DatasetDetail }) {
  const remove = useDeleteDataset();
  const forget = useForgetDataset();
  const navigate = useNavigate();
  return (
    <ConfirmDialog
      trigger={
        <Button variant="outline">
          <Trash2 aria-hidden />
          Delete
        </Button>
      }
      title="Delete this dataset?"
      confirmLabel={remove.isPending ? "Deleting" : "Delete dataset"}
      pending={remove.isPending}
      error={remove.error?.message}
      onConfirm={() =>
        remove.mutate(dataset.id, {
          onSuccess: () => {
            const left = navigate("/datasets", { replace: true, state: { deleted: dataset.name } });
            void Promise.resolve(left).then(() => forget(dataset.id));
          },
        })
      }
    >
      <p>
        The stored copy of {dataset.name} and its profile will be deleted. This cannot be undone.
        The file you uploaded it from is not affected.
      </p>
    </ConfirmDialog>
  );
}

function DatasetView({ id }: { id: string }) {
  const { data: dataset, error, refetch } = useDataset(id);
  const [params] = useSearchParams();
  const view = VIEWS.find((entry) => entry.id === params.get("view")) ?? VIEWS[0]!;

  if (error instanceof ApiError && ["dataset_not_found", "validation_error"].includes(error.code)) {
    return (
      <>
        <PageHeader
          title="Dataset not found"
          description="There is no dataset at this address. It may have been deleted."
        />
        <Button asChild>
          <Link to="/datasets">Go to your datasets</Link>
        </Button>
      </>
    );
  }
  if (!dataset) {
    return (
      <>
        {heading}
        {error ? (
          <ErrorState error={error} onRetry={() => void refetch()} />
        ) : (
          <Loading label="Loading dataset" />
        )}
      </>
    );
  }
  return (
    <>
      <header className="mb-6 flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h1 className="text-xl font-semibold tracking-tight break-words">{dataset.name}</h1>
          <p className="mt-0.5 text-muted-foreground">
            Stored unchanged on the computer that runs the API.
          </p>
        </div>
        <DeleteButton dataset={dataset} />
      </header>
      <div className="space-y-5">
        <Summary dataset={dataset} />
        <Warnings
          warnings={dataset.warnings}
          lineUnit={dataset.format === "xlsx" ? "Spreadsheet row" : "Line"}
        />
        <nav aria-label="Dataset views" className="flex gap-1 overflow-x-auto border-b">
          {VIEWS.map((entry) => (
            <Link
              key={entry.id}
              to={{ search: `?view=${entry.id}` }}
              replace
              preventScrollReset
              aria-current={entry === view ? "page" : undefined}
              className={cn(
                "-mb-px border-b-2 px-3 py-2 font-medium whitespace-nowrap transition-colors focus-visible:-outline-offset-2",
                entry === view
                  ? "border-primary text-accent-foreground"
                  : "border-transparent text-muted-foreground hover:text-foreground",
              )}
            >
              {entry.label}
            </Link>
          ))}
        </nav>
        <div key={view.id} className="animate-appear">
          <view.Content id={id} />
        </div>
      </div>
    </>
  );
}

export function DatasetPage() {
  const { id = "" } = useParams();
  return (
    <DatasetsGate heading={heading}>
      {/* The key starts another dataset at its first row. */}
      <DatasetView key={id} id={id} />
    </DatasetsGate>
  );
}
