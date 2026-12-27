import { TriangleAlert } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Card, CardHeader, CardTitle } from "@/components/ui/card";
import type { DatasetWarning } from "@/types/api";
import { formatCount } from "@/utils/format";

const SHOWN = 5;

function positions({ rows, lines, count }: DatasetWarning): string | null {
  const [unit, listed] = rows.length > 0 ? ["Row", rows] : ["Line", lines];
  if (listed.length === 0) return null;
  const more = count - listed.length;
  const numbers = listed.map(formatCount).join(", ");
  return `${unit}${count === 1 ? "" : "s"} ${numbers}${more > 0 ? ` and ${formatCount(more)} more` : ""}`;
}

export function Warnings({ warnings }: { warnings: DatasetWarning[] }) {
  const [all, setAll] = useState(false);
  if (warnings.length === 0) return null;
  const shown = all ? warnings : warnings.slice(0, SHOWN);
  return (
    <Card aria-labelledby="warnings">
      <CardHeader className="flex items-center gap-2">
        <TriangleAlert aria-hidden className="size-4 text-warning" />
        <CardTitle id="warnings">Things to check ({formatCount(warnings.length)})</CardTitle>
      </CardHeader>
      <ul className="divide-y">
        {shown.map((warning, index) => (
          <li key={index} className="px-5 py-3">
            <p className="break-words">
              {warning.column !== null && (
                <span className="font-medium whitespace-pre-wrap">{warning.column}: </span>
              )}
              {warning.message}
            </p>
            <p className="mt-0.5 text-xs break-words text-muted-foreground tabular-nums">
              {positions(warning)}
            </p>
          </li>
        ))}
      </ul>
      {warnings.length > SHOWN && (
        <div className="border-t px-3 py-2">
          <Button variant="ghost" size="sm" aria-expanded={all} onClick={() => setAll(!all)}>
            {all ? "Show fewer" : `Show all ${formatCount(warnings.length)}`}
          </Button>
        </div>
      )}
    </Card>
  );
}
