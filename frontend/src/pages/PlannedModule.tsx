import { Link } from "react-router";

import { PageHeader } from "@/components/shared/PageHeader";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useSystemInfo } from "@/hooks/useApi";
import type { PageInfo } from "@/utils/navigation";

/** Says what a module will do. It has no controls, because none of them would work yet. */
export function PlannedModule({ page }: { page: PageInfo }) {
  const { data: info } = useSystemInfo();
  const phase = info?.modules.find(({ id }) => id === page.moduleId)?.phase;

  return (
    <>
      <PageHeader title={page.label} description={page.description} aside={<Badge>Not available yet</Badge>} />
      <Card className="max-w-3xl" aria-labelledby="planned">
        <CardHeader>
          <CardTitle id="planned">
            {phase === undefined ? "Planned for this page" : `Planned for phase ${phase}`}
          </CardTitle>
        </CardHeader>
        <CardContent>
          <ul className="list-disc space-y-2 pl-4 marker:text-muted-foreground">
            {page.planned?.map((item) => <li key={item}>{item}</li>)}
          </ul>
        </CardContent>
      </Card>
      <p className="mt-5 text-muted-foreground">
        Use Help above to read about the statistical ideas behind this page, or{" "}
        <Link to="/" className="font-medium text-accent-foreground hover:underline">
          return to the overview
        </Link>
        .
      </p>
    </>
  );
}
