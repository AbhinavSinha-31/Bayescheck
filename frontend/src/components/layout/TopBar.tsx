import { ChevronRight, CircleHelp, Menu } from "lucide-react";
import { useState } from "react";
import { Link, useLocation } from "react-router";

import { SidebarContent } from "@/components/layout/Sidebar";
import { Button } from "@/components/ui/button";
import { Sheet } from "@/components/ui/sheet";
import { cn } from "@/utils/cn";
import type { PageInfo } from "@/utils/navigation";

export function TopBar({ page }: { page: PageInfo | undefined }) {
  const [menuOpen, setMenuOpen] = useState(false);
  const [helpOpen, setHelpOpen] = useState(false);
  const { pathname } = useLocation();
  const isChild = page?.child !== undefined && pathname.replace(/\/+$/, "") !== page.path;

  return (
    <header className="sticky top-0 z-30 flex h-14 shrink-0 items-center gap-2 border-b bg-card px-4 sm:px-6">
      <div className="lg:hidden">
        <Sheet
          side="left"
          title="BayesCheck"
          description="Navigation and connection status"
          open={menuOpen}
          onOpenChange={setMenuOpen}
          trigger={
            <Button variant="ghost" size="icon" aria-label="Open navigation" className="-ml-2">
              <Menu />
            </Button>
          }
        >
          <SidebarContent onNavigate={() => setMenuOpen(false)} />
        </Sheet>
      </div>

      <nav aria-label="Breadcrumb" className="min-w-0 flex-1">
        <ol className="flex items-center gap-1.5">
          <li className={cn(isChild && "hidden sm:block")}>
            <Link to="/" className="text-muted-foreground hover:text-foreground">
              Workspace
            </Link>
          </li>
          {isChild && (
            <li className="flex min-w-0 items-center gap-1.5">
              <ChevronRight
                aria-hidden
                className="hidden size-3.5 shrink-0 text-muted-foreground sm:block"
              />
              <Link to={page.path} className="truncate text-muted-foreground hover:text-foreground">
                {page.label}
              </Link>
            </li>
          )}
          <li className="flex min-w-0 items-center gap-1.5" aria-current="page">
            <ChevronRight aria-hidden className="size-3.5 shrink-0 text-muted-foreground" />
            <span className="truncate font-medium">
              {isChild ? page.child : (page?.label ?? "Page not found")}
            </span>
          </li>
        </ol>
      </nav>

      {page && (
        <Sheet
          side="right"
          title={`Help: ${page.label}`}
          description="Questions and answers about this page"
          open={helpOpen}
          onOpenChange={setHelpOpen}
          trigger={
            <Button variant="ghost" size="sm" className="-mr-2">
              <CircleHelp aria-hidden />
              Help
            </Button>
          }
        >
          <div className="space-y-5 p-5">
            {page.help.map(({ question, answer }) => (
              <section key={question}>
                <h3 className="font-medium">{question}</h3>
                <p className="mt-1 text-muted-foreground">{answer}</p>
              </section>
            ))}
            <Link
              to="/documentation"
              onClick={() => setHelpOpen(false)}
              className="inline-block font-medium text-accent-foreground hover:underline"
            >
              Open the documentation
            </Link>
          </div>
        </Sheet>
      )}
    </header>
  );
}
