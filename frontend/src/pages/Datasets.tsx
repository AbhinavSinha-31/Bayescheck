import { useState } from "react";
import { Link, useLocation } from "react-router";

import { DatasetsGate } from "@/components/datasets/DatasetsGate";
import { UploadPanel } from "@/components/datasets/UploadPanel";
import { ErrorState } from "@/components/shared/ErrorState";
import { Loading } from "@/components/shared/Loading";
import { PageHeader } from "@/components/shared/PageHeader";
import { Pager } from "@/components/shared/Pager";
import { StatusDot, type Tone } from "@/components/shared/StatusDot";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useDatasets } from "@/hooks/useDatasets";
import { usePreferences } from "@/hooks/usePreferences";
import type { Dataset, DatasetList } from "@/types/api";
import { cn } from "@/utils/cn";
import { formatCount, formatDateTime } from "@/utils/format";

const PAGE_SIZE = 20;

const statuses: Record<Dataset["status"], { label: string; tone: Tone }> = {
  ready: { label: "Ready", tone: "success" },
  processing: { label: "Processing", tone: "warning" },
  failed: { label: "Failed", tone: "error" },
};

/** The API accepts only files with one of the supported extensions, so there always is one. */
const formatOf = (name: string) => name.slice(name.lastIndexOf(".") + 1).toUpperCase();

function DatasetTable({ items }: { items: Dataset[] }) {
  const { timeZone } = usePreferences().preferences;
  return (
    <table className="w-full text-left tabular-nums">
      <thead className="border-b text-xs text-muted-foreground">
        <tr>
          <th scope="col" className="px-5 py-2.5 font-medium">Name</th>
          <th scope="col" className="hidden px-3 py-2.5 font-medium md:table-cell">Format</th>
          <th scope="col" className="hidden px-3 py-2.5 text-right font-medium sm:table-cell">Rows</th>
          <th scope="col" className="hidden px-3 py-2.5 text-right font-medium sm:table-cell">Columns</th>
          <th scope="col" className="hidden px-3 py-2.5 font-medium md:table-cell">Uploaded</th>
          <th scope="col" className="px-5 py-2.5 font-medium">Status</th>
        </tr>
      </thead>
      <tbody className="divide-y">
        {items.map((dataset) => (
          <tr key={dataset.id} className="relative transition-colors hover:bg-muted/60">
            <td className="w-full max-w-0 px-5 py-3">
              <Link
                to={`/datasets/${dataset.id}`}
                // The link covers the whole row, so there is a large target.
                className="block truncate font-medium after:absolute after:inset-0 hover:text-accent-foreground"
              >
                {dataset.name}
              </Link>
              {/* On smaller screens this replaces the columns that are hidden. */}
              <span className="block text-xs text-muted-foreground md:hidden">
                {formatOf(dataset.name)}
                <span className="sm:hidden">
                  , {formatCount(dataset.rows)} rows, {formatCount(dataset.columns)} columns
                </span>
                <span className="block">{formatDateTime(dataset.uploaded_at, timeZone)}</span>
              </span>
            </td>
            <td className="hidden px-3 py-3 md:table-cell">{formatOf(dataset.name)}</td>
            <td className="hidden px-3 py-3 text-right sm:table-cell">{formatCount(dataset.rows)}</td>
            <td className="hidden px-3 py-3 text-right sm:table-cell">
              {formatCount(dataset.columns)}
            </td>
            <td className="hidden px-3 py-3 whitespace-nowrap md:table-cell">
              {formatDateTime(dataset.uploaded_at, timeZone)}
            </td>
            <td className="px-5 py-3">
              <span className="flex items-center gap-1.5">
                <StatusDot tone={statuses[dataset.status].tone} />
                {statuses[dataset.status].label}
              </span>
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

interface ListCardProps {
  list: DatasetList;
  offset: number;
  updating: boolean;
  onOffset: (offset: number) => void;
}

function ListCard({ list, offset, updating, onOffset }: ListCardProps) {
  return (
    <Card aria-labelledby="your-datasets">
      <CardHeader className="flex items-center justify-between gap-3">
        <CardTitle id="your-datasets">Your datasets</CardTitle>
        <span className="text-xs text-muted-foreground tabular-nums">
          {formatCount(list.total)} stored
        </span>
      </CardHeader>
      {list.total === 0 ? (
        <CardContent className="text-muted-foreground">
          No datasets yet. Upload a file to see its rows and a profile of each column.
        </CardContent>
      ) : (
        <div className={cn("transition-opacity", updating && "opacity-60")}>
          <DatasetTable items={list.items} />
        </div>
      )}
      {list.total > PAGE_SIZE && (
        <div className="flex justify-end border-t px-5 py-2">
          <Pager
            label="Datasets"
            offset={offset}
            limit={PAGE_SIZE}
            total={list.total}
            onChange={onOffset}
          />
        </div>
      )}
    </Card>
  );
}

function Explorer() {
  const [offset, setOffset] = useState(0);
  const { data, error, refetch, isPlaceholderData } = useDatasets(offset, PAGE_SIZE);
  // With no data to show, a failed list says more than an upload form that would fail too.
  if (error && !data) return <ErrorState error={error} onRetry={() => void refetch()} />;
  return (
    <div className="space-y-5">
      <UploadPanel limits={data?.limits} />
      {data ? (
        <ListCard list={data} offset={offset} updating={isPlaceholderData} onOffset={setOffset} />
      ) : (
        <Loading label="Loading datasets" />
      )}
    </div>
  );
}

export function Datasets() {
  const { state } = useLocation() as { state: { deleted?: string } | null };
  return (
    <>
      <PageHeader
        title="Dataset Explorer"
        description="Upload a dataset and inspect its structure and quality."
      />
      {state?.deleted && (
        <p role="status" className="mb-5 animate-appear rounded-lg border bg-card px-5 py-3 break-words">
          {state.deleted} and its files were deleted.
        </p>
      )}
      <DatasetsGate>
        <Explorer />
      </DatasetsGate>
    </>
  );
}
