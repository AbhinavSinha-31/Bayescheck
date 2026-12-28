import type { ReactNode } from "react";

import { ErrorState } from "@/components/shared/ErrorState";
import { Loading } from "@/components/shared/Loading";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useSystemInfo } from "@/hooks/useApi";
import { isNoApi } from "@/services/api";
import { REPOSITORY_URL } from "@/utils/config";

/** Shows dataset features only if a connected API serves them. Public sites do not. */
export function DatasetsGate({ heading, children }: { heading?: ReactNode; children: ReactNode }) {
  const { data: info, error, refetch } = useSystemInfo();
  const isDemo = isNoApi(error);
  if (!info && !isDemo) {
    return (
      <>
        {heading}
        {error ? (
          <ErrorState error={error} onRetry={() => void refetch()} />
        ) : (
          <Loading label="Connecting" />
        )}
      </>
    );
  }
  if (info?.modules.some(({ id, available }) => id === "datasets" && available)) return children;
  return (
    <>
      {heading}
      <Card className="max-w-3xl" aria-labelledby="datasets-off">
        <CardHeader>
          <CardTitle id="datasets-off">
            {isDemo
              ? "Datasets are not available in this demo"
              : "Datasets are turned off on this server"}
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-2 text-muted-foreground">
          <p>
            {isDemo
              ? "Reading a file needs the BayesCheck backend, and this public demo has none connected."
              : "There are no user accounts, so a shared server does not accept files."}{" "}
            Run BayesCheck on your own computer to upload and explore a dataset. Your files then stay
            on that computer.
          </p>
          {REPOSITORY_URL && (
            <p>
              <a
                href={REPOSITORY_URL}
                target="_blank"
                rel="noreferrer"
                className="font-medium text-accent-foreground hover:underline"
              >
                Installation instructions on GitHub
              </a>
            </p>
          )}
        </CardContent>
      </Card>
    </>
  );
}
