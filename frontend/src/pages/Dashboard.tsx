import { ArrowRight, ClipboardCheck, Play, Table2, Upload } from "lucide-react";
import type { ReactNode } from "react";
import { Link } from "react-router";

import { ErrorState } from "@/components/shared/ErrorState";
import { PageHeader } from "@/components/shared/PageHeader";
import { StatusDot, type Tone } from "@/components/shared/StatusDot";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useSystemInfo, useWorkspaceSummary } from "@/hooks/useApi";
import { usePreferences } from "@/hooks/usePreferences";
import type { Dataset, WorkspaceSummary } from "@/types/api";
import { formatCount, formatDateTime } from "@/utils/format";
import { findPage, whyUnavailable } from "@/utils/navigation";

const statusTones: Record<string, Tone> = {
  ready: "success",
  completed: "success",
  processing: "warning",
  pending: "warning",
  failed: "error",
};

function Status({ value }: { value: string }) {
  return (
    <span className="inline-flex items-center gap-1.5 capitalize">
      <StatusDot tone={statusTones[value] ?? "neutral"} />
      {value}
    </span>
  );
}

function Metric({ label, value }: { label: string; value: ReactNode }) {
  return (
    <div>
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd className="mt-0.5 text-lg font-semibold tabular-nums">{value}</dd>
    </div>
  );
}

function DatasetCard({ dataset }: { dataset: Dataset | null }) {
  return (
    <Card aria-labelledby="current-dataset">
      <CardHeader className="flex items-center justify-between gap-3">
        <CardTitle id="current-dataset">Current dataset</CardTitle>
        <span className="text-xs">
          {dataset ? <Status value={dataset.status} /> : "None loaded"}
        </span>
      </CardHeader>
      <CardContent>
        {dataset ? (
          <>
            <p className="mb-4 truncate font-medium">{dataset.name}</p>
            <dl className="grid grid-cols-3 gap-4">
              <Metric label="Rows" value={formatCount(dataset.rows)} />
              <Metric label="Columns" value={formatCount(dataset.columns)} />
              <Metric label="Missing cells" value={formatCount(dataset.missing_cells)} />
            </dl>
          </>
        ) : (
          <p className="text-muted-foreground">
            Rows, columns and missing values will appear here after a dataset is uploaded.
          </p>
        )}
      </CardContent>
    </Card>
  );
}

function AnalysisCard({ summary }: { summary: WorkspaceSummary }) {
  const { analyses, available_checks } = summary;
  return (
    <Card aria-labelledby="analyses">
      <CardHeader>
        <CardTitle id="analyses">Analyses</CardTitle>
      </CardHeader>
      <CardContent>
        <dl className="grid grid-cols-2 gap-4 sm:grid-cols-4">
          <Metric label="Total" value={formatCount(analyses.total)} />
          <Metric label="Completed" value={formatCount(analyses.completed)} />
          <Metric label="Pending" value={formatCount(analyses.pending)} />
          <Metric label="Available checks" value={formatCount(available_checks)} />
        </dl>
        {analyses.failed > 0 && (
          <p className="mt-4 flex items-center gap-1.5 text-muted-foreground">
            <StatusDot tone="error" />
            {formatCount(analyses.failed)} failed
          </p>
        )}
      </CardContent>
    </Card>
  );
}

interface TableProps {
  title: string;
  empty: string;
  headings: string[];
  rows: { id: string; cells: ReactNode[] }[];
}

function RecentTable({ title, empty, headings, rows }: TableProps) {
  return (
    <Card aria-label={title}>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
      </CardHeader>
      {rows.length === 0 ? (
        <CardContent className="text-muted-foreground">{empty}</CardContent>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left whitespace-nowrap tabular-nums">
            <thead className="border-b text-xs text-muted-foreground">
              <tr>
                {headings.map((heading) => (
                  <th key={heading} scope="col" className="px-5 py-2 font-medium">
                    {heading}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y">
              {rows.map(({ id, cells }) => (
                <tr key={id}>
                  {cells.map((cell, index) => (
                    <td key={headings[index]} className="max-w-64 truncate px-5 py-2.5">
                      {cell}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  );
}

const quickActions = [
  { label: "Upload dataset", icon: Upload, to: "/datasets" },
  { label: "Explore dataset", icon: Table2, to: "/datasets" },
  { label: "Start statistical analysis", icon: Play, to: "/analysis" },
  { label: "Run assumption checks", icon: ClipboardCheck, to: "/assumptions" },
];

function QuickActions() {
  const { data: info } = useSystemInfo();
  return (
    <Card aria-label="Quick actions">
      <CardHeader>
        <CardTitle>Quick actions</CardTitle>
      </CardHeader>
      <ul className="divide-y">
        {quickActions.map(({ label, icon: Icon, to }) => {
          const module = info?.modules.find(({ id }) => id === findPage(to)?.moduleId);
          return (
            <li key={label}>
              <Link to={to} className="flex items-center gap-3 px-5 py-3 transition-colors hover:bg-muted">
                <Icon aria-hidden className="size-4 text-muted-foreground" />
                <span className="flex-1 font-medium">{label}</span>
                {module && !module.available ? (
                  <Badge>{whyUnavailable(module)}</Badge>
                ) : (
                  <ArrowRight aria-hidden className="size-4 text-muted-foreground" />
                )}
              </Link>
            </li>
          );
        })}
      </ul>
    </Card>
  );
}

const steps = [
  ["Describe the question", "Decide what you want to compare or estimate before looking at any p-value."],
  ["Inspect the data", "Check types, missing values and unusual points."],
  ["Weigh the assumptions", "Combine checks and plots with what you know about how the data were collected."],
  ["Read the whole result", "Consider effect size and uncertainty as well as significance."],
] as const;

function GettingStarted() {
  return (
    <Card aria-label="Getting started">
      <CardHeader>
        <CardTitle>Getting started</CardTitle>
      </CardHeader>
      <CardContent>
        <ol className="space-y-4">
          {steps.map(([title, text], index) => (
            <li key={title} className="flex gap-3">
              <span aria-hidden className="w-4 shrink-0 font-medium text-violet tabular-nums">
                {index + 1}
              </span>
              <div>
                <p className="font-medium">{title}</p>
                <p className="text-muted-foreground">{text}</p>
              </div>
            </li>
          ))}
        </ol>
        <Link
          to="/documentation"
          className="mt-4 inline-block font-medium text-accent-foreground hover:underline"
        >
          Read the documentation
        </Link>
      </CardContent>
    </Card>
  );
}

function WorkspaceState() {
  const { data, error, refetch } = useWorkspaceSummary();
  const { timeZone } = usePreferences().preferences;

  if (data) {
    return (
      <div className="space-y-5">
        <div className="grid gap-5 md:grid-cols-2">
          <DatasetCard dataset={data.current_dataset} />
          <AnalysisCard summary={data} />
        </div>
        <RecentTable
          title="Recent datasets"
          empty="No datasets yet."
          headings={["Name", "Rows", "Columns", "Uploaded", "Status"]}
          rows={data.recent_datasets.map((d) => ({
            id: d.id,
            cells: [
              <Link
                key="name"
                to={`/datasets/${d.id}`}
                className="font-medium text-accent-foreground hover:underline"
              >
                {d.name}
              </Link>,
              formatCount(d.rows),
              formatCount(d.columns),
              formatDateTime(d.uploaded_at, timeZone),
              <Status key="status" value={d.status} />,
            ],
          }))}
        />
        <RecentTable
          title="Recent analyses"
          empty="No analyses yet."
          headings={["Name", "Method", "Status", "Date"]}
          rows={data.recent_analyses.map((a) => ({
            id: a.id,
            cells: [
              a.name,
              a.method,
              <Status key="status" value={a.status} />,
              formatDateTime(a.created_at, timeZone),
            ],
          }))}
        />
      </div>
    );
  }
  if (error) return <ErrorState error={error} onRetry={() => void refetch()} />;
  return (
    <p role="status" className="rounded-lg border bg-card p-5 text-muted-foreground">
      Loading workspace
    </p>
  );
}

export function Dashboard() {
  const { data } = useWorkspaceSummary();
  const isEmpty = data?.recent_datasets.length === 0 && data.recent_analyses.length === 0;
  return (
    <>
      <PageHeader title="Statistical Workspace" description="Your statistical analysis environment." />
      <WorkspaceState />
      <div className="mt-5 grid items-start gap-5 md:grid-cols-2">
        <QuickActions />
        {isEmpty && <GettingStarted />}
      </div>
    </>
  );
}
