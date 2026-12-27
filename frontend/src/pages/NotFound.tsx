import { Link } from "react-router";

import { PageHeader } from "@/components/shared/PageHeader";
import { Button } from "@/components/ui/button";

export function NotFound() {
  return (
    <>
      <PageHeader title="Page not found" description="There is no page at this address." />
      <Button asChild>
        <Link to="/">Go to the overview</Link>
      </Button>
    </>
  );
}
