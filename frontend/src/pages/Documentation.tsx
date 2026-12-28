import { ExternalLink } from "lucide-react";
import { Link } from "react-router";

import { ErrorState } from "@/components/shared/ErrorState";
import { PageHeader } from "@/components/shared/PageHeader";
import { StatusDot } from "@/components/shared/StatusDot";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useSystemInfo } from "@/hooks/useApi";
import { isNoApi } from "@/services/api";
import { API_BASE_URL } from "@/utils/config";
import { PAGES, whyUnavailable } from "@/utils/navigation";

const principles = [
  [
    "Tests give evidence, not proof",
    "A result is described as evidence for or against a hypothesis under stated assumptions. BayesCheck does not say that a test proves an assumption, or that an association is causal.",
  ],
  [
    "Not significant does not mean no effect",
    "The study may have been too small to detect the effect. The confidence interval shows which effect sizes remain compatible with the data.",
  ],
  [
    "One p-value never decides validity",
    "Checks are interpreted together with sample size, plots and study design. Data are not labelled valid or invalid.",
  ],
  [
    "Nothing changes silently",
    "Excluded rows, transformations and missing-value handling are reported with the result they affect.",
  ],
  [
    "Unavailable is shown as unavailable",
    "If a value cannot be computed or loaded, the interface says so. It never shows a placeholder number.",
  ],
] as const;

export function Documentation() {
  const { data: info, error, refetch } = useSystemInfo();
  return (
    <>
      <PageHeader
        title="Documentation"
        description="How BayesCheck works and how to read its results."
        aside={
          !isNoApi(error) && (
            <Button asChild variant="outline">
              <a href={`${API_BASE_URL}/api/docs`} target="_blank" rel="noreferrer">
                API reference <ExternalLink aria-hidden />
              </a>
            </Button>
          )
        }
      />
      <div className="grid items-start gap-5 lg:grid-cols-5">
        <Card className="lg:col-span-3" aria-labelledby="principles">
          <CardHeader>
            <CardTitle id="principles">Principles of interpretation</CardTitle>
          </CardHeader>
          <CardContent>
            <dl className="space-y-5">
              {principles.map(([title, text]) => (
                <div key={title}>
                  <dt className="font-medium">{title}</dt>
                  <dd className="mt-0.5 max-w-prose text-muted-foreground">{text}</dd>
                </div>
              ))}
            </dl>
          </CardContent>
        </Card>
        <div className="lg:col-span-2">
          {error ? (
            <ErrorState error={error} onRetry={() => void refetch()} />
          ) : (
            <Card aria-labelledby="modules">
              <CardHeader>
                <CardTitle id="modules">Modules</CardTitle>
              </CardHeader>
              {info ? (
                <ul className="divide-y">
                  {info.modules.map((module) => (
                    <li key={module.id} className="flex items-center justify-between gap-3 px-5 py-2.5">
                      <Link
                        to={PAGES.find(({ moduleId }) => moduleId === module.id)?.path ?? "/"}
                        className="font-medium hover:underline"
                      >
                        {module.name}
                      </Link>
                      <span className="flex items-center gap-1.5 text-muted-foreground">
                        <StatusDot tone={module.available ? "success" : "neutral"} />
                        {module.available ? "Available" : whyUnavailable(module)}
                      </span>
                    </li>
                  ))}
                </ul>
              ) : (
                <CardContent className="text-muted-foreground">Loading modules</CardContent>
              )}
            </Card>
          )}
        </div>
      </div>
    </>
  );
}
