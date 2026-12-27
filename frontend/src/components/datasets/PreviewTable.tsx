import { useId, useState } from "react";

import { KINDS } from "@/components/datasets/kinds";
import { ErrorState } from "@/components/shared/ErrorState";
import { Loading } from "@/components/shared/Loading";
import { Pager } from "@/components/shared/Pager";
import { Card } from "@/components/ui/card";
import { Select } from "@/components/ui/select";
import { useDataset, usePreview } from "@/hooks/useDatasets";
import type { Preview } from "@/types/api";
import { cn } from "@/utils/cn";
import { formatCount } from "@/utils/format";

const ROW_LIMITS = [25, 50, 100, 500];
// A table of 500 rows by 500 columns would stop the browser from responding.
const COLUMN_LIMIT = 25;

/** A missing cell keeps the text it has in the file, if any, in a style no real value has. */
function MissingCell({ text }: { text: string }) {
  const visible = text.trim();
  return (
    <span className="inline-block rounded-sm border border-dashed border-input bg-muted px-1.5 text-xs text-foreground/70 italic">
      {visible || "blank"}
      {visible && <span className="sr-only"> (missing)</span>}
    </span>
  );
}

function Rows({ preview, columnOffset }: { preview: Preview; columnOffset: number }) {
  const columns = preview.columns.slice(columnOffset, columnOffset + COLUMN_LIMIT);
  return (
    <table className="w-max min-w-full border-separate border-spacing-0 text-left tabular-nums [&_td]:border-b [&_th]:border-b">
      <thead>
        <tr className="[&>th]:sticky [&>th]:top-0 [&>th]:bg-card">
          <th
            scope="col"
            className="left-0 z-20 border-r px-3 py-2 text-right text-xs font-medium text-muted-foreground"
          >
            Row
          </th>
          {columns.map(({ name, kind }) => {
            const { label, icon: Icon } = KINDS[kind];
            return (
              <th
                key={name}
                scope="col"
                className={cn("z-10 px-3 py-2 align-bottom font-medium", kind === "numeric" && "text-right")}
              >
                <span className="block max-w-72 min-w-12 break-words whitespace-pre-wrap">{name}</span>
                <span className="mt-0.5 inline-flex items-center gap-1 text-xs font-normal text-muted-foreground">
                  <Icon aria-hidden className="size-3" />
                  {label}
                </span>
              </th>
            );
          })}
        </tr>
      </thead>
      <tbody>
        {preview.rows.map((row) => {
          const missing = new Set(row.missing);
          const truncated = new Set(row.truncated);
          return (
            <tr key={row.number} className="group">
              <th
                scope="row"
                className="sticky left-0 z-10 border-r bg-card px-3 py-1.5 text-right align-top text-xs leading-5.5 font-normal text-muted-foreground group-hover:bg-muted"
              >
                {formatCount(row.number)}
              </th>
              {columns.map(({ name, kind }, index) => {
                const position = columnOffset + index;
                const text = row.cells[position] ?? "";
                return (
                  <td
                    key={name}
                    className={cn(
                      "px-3 py-1.5 align-top group-hover:bg-muted/60",
                      kind === "numeric" && "text-right",
                    )}
                  >
                    {missing.has(position) ? (
                      <MissingCell text={text} />
                    ) : (
                      <span className="inline-block max-w-72 break-words whitespace-pre-wrap">
                        {text}
                        {truncated.has(position) && (
                          <span className="block text-xs text-muted-foreground">
                            Only the first {formatCount(text.length)} characters are shown
                          </span>
                        )}
                      </span>
                    )}
                  </td>
                );
              })}
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

export function PreviewTable({ id }: { id: string }) {
  const [limit, setLimit] = useState(50);
  const [offset, setOffset] = useState(0);
  const [columnOffset, setColumnOffset] = useState(0);
  const { data, error, refetch, isPlaceholderData } = usePreview(id, offset, limit);
  const isWorkbook = useDataset(id).data?.format === "xlsx";
  const selectId = useId();

  if (error) return <ErrorState error={error} onRetry={() => void refetch()} />;
  if (!data) return <Loading label="Loading rows" rows={8} />;
  return (
    <Card aria-label="Data preview" className="overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 border-b px-5 py-2.5">
        <p className="text-muted-foreground">
          {isWorkbook
            ? "Values are shown as the workbook stores them, without number formats such as currency. Dates are written as year, month, day."
            : "Values are shown exactly as they are in the file."}{" "}
          <span className="whitespace-nowrap">
            Dashed cells like <MissingCell text="" /> count as missing.
          </span>
        </p>
        {data.columns.length > COLUMN_LIMIT && (
          <Pager
            label="Columns"
            offset={columnOffset}
            limit={COLUMN_LIMIT}
            total={data.columns.length}
            onChange={setColumnOffset}
          />
        )}
      </div>
      <div
        role="region"
        aria-label="Rows of the dataset"
        // Lets keyboard users scroll with the arrow keys.
        tabIndex={0}
        aria-busy={isPlaceholderData}
        className={cn(
          "max-h-[70vh] overflow-auto transition-opacity focus-visible:-outline-offset-2",
          isPlaceholderData && "opacity-60",
        )}
      >
        <Rows preview={data} columnOffset={columnOffset} />
      </div>
      <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 border-t px-5 py-2.5">
        <div className="flex items-center gap-2">
          <label htmlFor={selectId} className="text-muted-foreground">
            Rows per page
          </label>
          <Select
            id={selectId}
            value={limit}
            onChange={(event) => {
              const next = Number(event.target.value);
              setLimit(next);
              // Stay on the page that contains the first row now shown.
              setOffset(Math.floor(offset / next) * next);
            }}
          >
            {ROW_LIMITS.map((value) => (
              <option key={value} value={value}>
                {value}
              </option>
            ))}
          </Select>
        </div>
        <Pager
          label="Rows"
          offset={offset}
          limit={limit}
          total={data.total_rows}
          onChange={setOffset}
        />
      </div>
    </Card>
  );
}
