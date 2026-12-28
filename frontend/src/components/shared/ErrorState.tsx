import { CircleAlert, Info } from "lucide-react";

import { Button } from "@/components/ui/button";
import { ApiError, isNoApi } from "@/services/api";

export function ErrorState({ error, onRetry }: { error: Error; onRetry: () => void }) {
  if (isNoApi(error)) {
    return (
      <div className="flex items-start gap-3 rounded-lg border bg-card p-5">
        <Info aria-hidden className="mt-0.5 size-4 shrink-0 text-muted-foreground" />
        <div>
          <p className="font-medium">Not available in this demo</p>
          <p className="text-muted-foreground">
            This information comes from the BayesCheck backend, and the demo has none connected.
          </p>
        </div>
      </div>
    );
  }
  const requestId = error instanceof ApiError ? error.requestId : null;
  return (
    <div role="alert" className="flex flex-wrap items-start gap-3 rounded-lg border bg-card p-5">
      <CircleAlert aria-hidden className="mt-0.5 size-4 shrink-0 text-destructive" />
      <div className="min-w-52 flex-1">
        <p className="font-medium">This information could not be loaded</p>
        <p className="text-muted-foreground">{error.message}</p>
        {requestId && (
          <p className="mt-1 text-xs break-all text-muted-foreground">Request ID: {requestId}</p>
        )}
      </div>
      <Button variant="outline" size="sm" onClick={onRetry}>
        Try again
      </Button>
    </div>
  );
}
