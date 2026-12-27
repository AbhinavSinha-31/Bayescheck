import { useId, useState } from "react";

import { Bar } from "@/components/datasets/Bar";
import { ColumnCard } from "@/components/datasets/ColumnCard";
import { ErrorState } from "@/components/shared/ErrorState";
import { Loading } from "@/components/shared/Loading";
import { Pager } from "@/components/shared/Pager";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useProfile } from "@/hooks/useDatasets";
import { formatCount, formatPercent } from "@/utils/format";

const PAGE_SIZE = 20;

export function ColumnProfiles({ id }: { id: string }) {
  const { data, error, refetch } = useProfile(id);
  const [offset, setOffset] = useState(0);
  const [search, setSearch] = useState("");
  const searchId = useId();

  if (error) return <ErrorState error={error} onRetry={() => void refetch()} />;
  if (!data) return <Loading label="Loading column profiles" rows={6} />;
  const wanted = search.trim().toLowerCase();
  const found = data.columns.filter(({ name }) => name.toLowerCase().includes(wanted));
  return (
    <div className="space-y-5">
      {data.columns.length > PAGE_SIZE && (
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <label htmlFor={searchId} className="text-muted-foreground">
              Find a column
            </label>
            <input
              id={searchId}
              type="search"
              value={search}
              onChange={(event) => {
                setSearch(event.target.value);
                setOffset(0);
              }}
              className="h-8 w-52 rounded-md border border-input bg-card px-2.5"
            />
          </div>
          <Pager
            label="Columns"
            offset={offset}
            limit={PAGE_SIZE}
            total={found.length}
            onChange={setOffset}
          />
        </div>
      )}
      {found.length === 0 && (
        <p className="text-muted-foreground">
          No column has a name like this.{" "}
          <Button variant="outline" size="sm" className="ml-2" onClick={() => setSearch("")}>
            Clear
          </Button>
        </p>
      )}
      {/* Columns of text, not a grid, so that cards of different heights leave no gaps. */}
      <div className="gap-5 xl:columns-2">
        {found.slice(offset, offset + PAGE_SIZE).map((column) => (
          <ColumnCard key={column.name} column={column} />
        ))}
      </div>
      <p className="max-w-prose text-xs text-muted-foreground">
        Missing values are left out of every statistic. The standard deviation divides by n − 1,
        quartiles are interpolated linearly, and skewness and excess kurtosis are adjusted for
        sample size. Percentages of a value refer to the values present. Numbers are rounded to 6
        significant digits.
      </p>
    </div>
  );
}

export function MissingValues({ id }: { id: string }) {
  const { data, error, refetch } = useProfile(id);
  if (error) return <ErrorState error={error} onRetry={() => void refetch()} />;
  if (!data) return <Loading label="Loading missing values" />;
  const affected = data.columns
    .filter(({ missing }) => missing > 0)
    .sort((a, b) => b.missing - a.missing);
  return (
    <Card aria-labelledby="missing">
      <CardHeader>
        <CardTitle id="missing">Missing values by column</CardTitle>
      </CardHeader>
      {affected.length === 0 ? (
        <CardContent className="text-muted-foreground">
          No column has missing values. Blank cells, NA, N/A, NaN and NULL would be counted.
        </CardContent>
      ) : (
        <CardContent>
          <p className="mb-5 text-muted-foreground tabular-nums">
            {formatCount(affected.length)} of {formatCount(data.columns.length)} columns{" "}
            {affected.length === 1 ? "has" : "have"} missing values. Nothing was filled in or
            removed.
          </p>
          <ul className="space-y-4">
            {affected.map(({ name, missing, missing_percent }) => (
              <li key={name}>
                <div className="mb-1 flex items-baseline justify-between gap-4">
                  <span className="min-w-0 font-medium break-words whitespace-pre-wrap">{name}</span>
                  <span className="shrink-0 text-muted-foreground tabular-nums">
                    <span className="font-medium text-foreground">{formatCount(missing)}</span>{" "}
                    ({formatPercent(missing_percent)})
                  </span>
                </div>
                <Bar percent={missing_percent} className="bg-warning" />
              </li>
            ))}
          </ul>
        </CardContent>
      )}
    </Card>
  );
}
