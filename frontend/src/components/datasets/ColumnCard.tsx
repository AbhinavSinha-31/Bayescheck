import type { ReactNode } from "react";

import { Bar } from "@/components/datasets/Bar";
import { KINDS } from "@/components/datasets/kinds";
import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import type { ColumnProfile } from "@/types/api";
import { formatCount, formatDuration, formatNumber, formatPercent } from "@/utils/format";

type Numeric = NonNullable<ColumnProfile["numeric"]>;

const statistics: [keyof Numeric, string][] = [
  ["mean", "Mean"],
  ["std", "Standard deviation"],
  ["min", "Minimum"],
  ["q1", "First quartile"],
  ["median", "Median"],
  ["q3", "Third quartile"],
  ["max", "Maximum"],
  ["skewness", "Skewness"],
  ["kurtosis", "Excess kurtosis"],
  ["zeros", "Zeros"],
  ["negatives", "Negative values"],
];

function Statistic({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="min-w-0">
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd className="mt-0.5 font-medium break-words tabular-nums">{children}</dd>
    </div>
  );
}

/** Draws the five numbers listed below it, so it needs no text alternative. */
function RangePlot({ min, q1, median, q3, max }: Numeric) {
  // Halving first keeps the width of a very large range finite.
  const width = max / 2 - min / 2;
  if (!(width > 0)) return null;
  const at = (value: number) => ((value / 2 - min / 2) / width) * 100;
  return (
    <div aria-hidden className="mb-4">
      <div className="relative mx-px h-5">
        <span className="absolute inset-x-0 top-1/2 h-px bg-input" />
        <span className="absolute inset-y-1 left-0 w-px bg-input" />
        <span className="absolute inset-y-1 right-0 w-px bg-input" />
        <span
          className="absolute inset-y-0.5 min-w-0.5 rounded-sm border border-primary bg-accent"
          style={{ left: `${at(q1)}%`, width: `${at(q3) - at(q1)}%` }}
        />
        <span
          className="absolute inset-y-0 w-0.5 -translate-x-1/2 bg-primary"
          style={{ left: `${at(median)}%` }}
        />
      </div>
      <p className="mt-1 flex justify-between text-xs text-muted-foreground">
        <span>Minimum</span>
        <span>Box: middle half. Line: median.</span>
        <span>Maximum</span>
      </p>
    </div>
  );
}

function NumericDetails({ numeric, unavailable }: { numeric: Numeric } & Pick<ColumnProfile, "unavailable">) {
  return (
    <>
      <RangePlot {...numeric} />
      <dl className="grid grid-cols-2 gap-x-4 gap-y-3 sm:grid-cols-3">
        {statistics.map(([key, label]) => {
          const value = numeric[key];
          return (
            <Statistic key={key} label={label}>
              {value === null ? (
                <>
                  Not available
                  <span className="block text-xs font-normal text-muted-foreground">
                    {unavailable[key]}
                  </span>
                </>
              ) : (
                <span title={String(value)}>{formatNumber(value)}</span>
              )}
            </Statistic>
          );
        })}
      </dl>
    </>
  );
}

interface FrequencyProps {
  value: ReactNode;
  count: number;
  percent: number;
}

function Frequency({ value, count, percent }: FrequencyProps) {
  return (
    <li>
      <div className="mb-1 flex items-baseline justify-between gap-4">
        <span className="line-clamp-2 min-w-0 break-words whitespace-pre-wrap">{value}</span>
        <span className="shrink-0 text-muted-foreground tabular-nums">
          <span className="font-medium text-foreground">{formatCount(count)}</span>{" "}
          ({formatPercent(percent)})
        </span>
      </div>
      <Bar percent={percent} />
    </li>
  );
}

function Details({ column }: { column: ColumnProfile }) {
  const { numeric, boolean, datetime, categorical, text } = column;
  if (numeric) return <NumericDetails numeric={numeric} unavailable={column.unavailable} />;
  if (boolean) {
    return (
      <ul aria-label="Frequencies" className="space-y-3">
        <Frequency value="True" count={boolean.true_count} percent={boolean.true_percent} />
        <Frequency value="False" count={boolean.false_count} percent={boolean.false_percent} />
      </ul>
    );
  }
  if (datetime) {
    return (
      <dl className="grid gap-x-4 gap-y-3 sm:grid-cols-2">
        <Statistic label="Earliest">{datetime.earliest}</Statistic>
        <Statistic label="Latest">{datetime.latest}</Statistic>
        <Statistic label="Range">{formatDuration(datetime.range_seconds)}</Statistic>
      </dl>
    );
  }
  if (categorical) {
    return (
      <>
        <ul aria-label="Most frequent values" className="space-y-3">
          {categorical.top.map(({ value, count, percent }) => (
            <Frequency key={value} value={value} count={count} percent={percent} />
          ))}
        </ul>
        {categorical.other_values > 0 && (
          <p className="mt-3 text-muted-foreground tabular-nums">
            {formatCount(categorical.other_values)} other{" "}
            {categorical.other_values === 1 ? "value occurs" : "values occur"} in{" "}
            {formatCount(categorical.other_count)} {categorical.other_count === 1 ? "row" : "rows"}.
          </p>
        )}
      </>
    );
  }
  if (text) {
    return (
      <dl className="grid grid-cols-2 gap-4">
        <Statistic label="Shortest value">{characters(text.shortest)}</Statistic>
        <Statistic label="Longest value">{characters(text.longest)}</Statistic>
      </dl>
    );
  }
  return <p className="text-muted-foreground">Every value in this column is missing.</p>;
}

const characters = (length: number) =>
  `${formatCount(length)} ${length === 1 ? "character" : "characters"}`;

export function ColumnCard({ column }: { column: ColumnProfile }) {
  const { label, icon: Icon } = KINDS[column.kind];
  return (
    <Card aria-label={`Column ${column.name}`} className="mb-5 break-inside-avoid">
      <div className="flex items-start justify-between gap-3 border-b px-5 py-3.5">
        <h3 className="min-w-0 font-semibold break-words whitespace-pre-wrap">{column.name}</h3>
        <Badge>
          <Icon aria-hidden className="size-3" />
          {label}
        </Badge>
      </div>
      <dl className="grid grid-cols-3 gap-4 border-b px-5 py-4">
        <Statistic label="Values">{formatCount(column.count)}</Statistic>
        <Statistic label="Missing">
          {formatCount(column.missing)}{" "}
          <span className="font-normal text-muted-foreground">
            ({formatPercent(column.missing_percent)})
          </span>
        </Statistic>
        <Statistic label="Distinct">{formatCount(column.distinct)}</Statistic>
      </dl>
      <div className="p-5">
        <Details column={column} />
      </div>
    </Card>
  );
}
