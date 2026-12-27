import type { ReactNode } from "react";

import { ErrorState } from "@/components/shared/ErrorState";
import { Loading } from "@/components/shared/Loading";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useSystemInfo } from "@/hooks/useApi";
import { REPOSITORY_URL } from "@/utils/config";

/** Shows dataset features only if the connected API serves them. Public servers do not. */
export function DatasetsGate({ heading, children }: { heading?: ReactNode; children: ReactNode }) {
  const { data: info, error, refetch } = useSystemInfo();
  if (!info) {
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
  if (info.modules.some(({ id, available }) => id === "datasets" && available)) return children;
  return (
    <>
      {heading}
      <Card className="max-w-3xl" aria-labelledby="datasets-off">
        <CardHeader>
          <CardTitle id="datasets-off">Datasets are turned off on this server</CardTitle>
        </CardHeader>
        <CardContent className="space-y-2 text-muted-foreground">
          <p>
            BayesCheck has no user accounts, so a shared server does not accept files. Run it on your
            own computer to upload and explore a dataset. Your files then stay on that computer.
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
